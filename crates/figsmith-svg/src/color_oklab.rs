use serde::{Deserialize, Serialize};

/// Perceptual Oklab color coordinates (Björn Ottosson, 2020 — exact closed-form).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Oklab {
    pub l: f64,
    pub a: f64,
    pub b: f64,
}

impl Oklab {
    pub fn chroma(self) -> f64 {
        (self.a * self.a + self.b * self.b).sqrt()
    }

    pub fn hue_rad(self) -> f64 {
        self.b.atan2(self.a)
    }

    /// Hue-dominant distance metric from Dossier 03:
    /// weights lightness lower (0.20) so light/dark shades of the same biological hue cluster together.
    pub fn hue_dominant_dist_sq(self, other: Self) -> f64 {
        let dl = self.l - other.l;
        let da = self.a - other.a;
        let db = self.b - other.b;
        0.20 * dl * dl + da * da + db * db
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Rgb8 {
    pub r: u8,
    pub g: u8,
    pub b: u8,
}

impl Rgb8 {
    pub const fn new(r: u8, g: u8, b: u8) -> Self {
        Self { r, g, b }
    }

    pub fn to_hex(self) -> String {
        format!("#{:02x}{:02x}{:02x}", self.r, self.g, self.b)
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
    let x = x.clamp(0.0, 1.0);
    let y = if x <= 0.0031308 {
        12.92 * x
    } else {
        1.055 * x.powf(1.0 / 2.4) - 0.055
    };
    (y.clamp(0.0, 1.0) * 255.0).round() as u8
}

/// WCAG 2.1 relative luminance in `[0.0, 1.0]`.
pub fn relative_luminance(rgb: Rgb8) -> f64 {
    0.2126 * srgb_to_linear(rgb.r)
        + 0.7152 * srgb_to_linear(rgb.g)
        + 0.0722 * srgb_to_linear(rgb.b)
}

/// WCAG 2.1 contrast ratio in `[1.0, 21.0]`.
pub fn contrast_ratio_srgb(a: Rgb8, b: Rgb8) -> f64 {
    let la = relative_luminance(a);
    let lb = relative_luminance(b);
    let (hi, lo) = if la >= lb { (la, lb) } else { (lb, la) };
    (hi + 0.05) / (lo + 0.05)
}

pub fn rgb_to_oklab(rgb: Rgb8) -> Oklab {
    let r = srgb_to_linear(rgb.r);
    let g = srgb_to_linear(rgb.g);
    let b = srgb_to_linear(rgb.b);

    let l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b;
    let m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b;
    let s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b;

    let l_ = l.cbrt();
    let m_ = m.cbrt();
    let s_ = s.cbrt();

    Oklab {
        l: 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        a: 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        b: 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    }
}

pub fn oklab_to_rgb(lab: Oklab) -> Rgb8 {
    let l_ = lab.l + 0.3963377774 * lab.a + 0.2158037573 * lab.b;
    let m_ = lab.l - 0.1055613458 * lab.a - 0.0638541728 * lab.b;
    let s_ = lab.l - 0.0894841775 * lab.a - 1.2914855480 * lab.b;

    let l = l_ * l_ * l_;
    let m = m_ * m_ * m_;
    let s = s_ * s_ * s_;

    let r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s;
    let g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s;
    let b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s;

    Rgb8::new(linear_to_srgb(r), linear_to_srgb(g), linear_to_srgb(b))
}

/// Detect whether an Oklab color lies in the realistic human skin-tone band
/// (covers fair peach through deep brown, excluding garish neon oranges/reds).
pub fn is_skin_tone_oklab(lab: Oklab) -> bool {
    let c = lab.chroma();
    let h = lab.hue_rad();
    (0.30..=0.90).contains(&lab.l)
        && (0.035..=0.140).contains(&c)
        && lab.a > 0.018
        && lab.b > 0.018
        && (0.52..=1.18).contains(&h)
}

/// Shortest signed angular delta from `from` to `to` in `[-PI, PI]`.
fn signed_angle_diff(from: f64, to: f64) -> f64 {
    let mut d = (to - from) % std::f64::consts::TAU;
    if d > std::f64::consts::PI {
        d -= std::f64::consts::TAU;
    } else if d < -std::f64::consts::PI {
        d += std::f64::consts::TAU;
    }
    d
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum StudioTheme {
    /// Nearest-hue snapping to FigSmith's cohesive BioRender-grade editorial gamut (preserves biological hue identity).
    FigSmithEditorial,
    /// Verified Okabe-Ito colorblind-safe publication palette.
    OkabeItoCvd,
    /// Soft Nature/Cell journal pastel palette.
    NaturePastel,
    /// High-contrast monochrome slate for print/grant budgets.
    MonochromeSlate,
    /// High-contrast dark-slide presentation theme (#111827 backdrop):
    /// inverts dark ink & monochrome silhouettes (#233044 -> #E2E8F0) and lifts dark fills.
    DarkPresentation,
    /// Verbatim original colors (sanitized geometry/strokes only).
    OriginalArtist,
}

impl StudioTheme {
    pub fn is_dark_backdrop(self) -> bool {
        matches!(self, Self::DarkPresentation)
    }

    pub fn is_categorical(self) -> bool {
        matches!(self, Self::OkabeItoCvd | Self::NaturePastel)
    }
}

/// Curated 8-hue FigSmith Editorial Swatch Wheel (unified BioRender-inspired chroma & tone).
const EDITORIAL_WHEEL: &[Rgb8] = &[
    Rgb8::new(0xE0, 0x6A, 0x65), // Coral Red (erythrocytes, vasculature, activation)
    Rgb8::new(0xE8, 0x9C, 0x52), // Warm Amber (lipids, receptors, enzymes)
    Rgb8::new(0xE6, 0xC4, 0x5A), // Editorial Gold (ATP, signaling, highlights)
    Rgb8::new(0x5E, 0xB3, 0x86), // Botanical Sage (chloroplasts, microbes, GFP)
    Rgb8::new(0x47, 0xA3, 0xB8), // Ocean Teal (membranes, vesicles, cytoplasm)
    Rgb8::new(0x5B, 0x8C, 0xD6), // Scientific Cobalt (DNA, antibodies, buffers)
    Rgb8::new(0x8B, 0x7A, 0xCC), // Iris Violet (nuclei, T cells, chromatin)
    Rgb8::new(0xD6, 0x78, 0xA8), // Rose Magenta (cytokines, RNA, stains)
];

/// Luminous 8-hue editorial wheel calibrated for dark presentation slides (#111827).
const DARK_EDITORIAL_WHEEL: &[Rgb8] = &[
    Rgb8::new(0xF0, 0x82, 0x7D), // Luminous Coral
    Rgb8::new(0xF4, 0xB0, 0x6A), // Luminous Amber
    Rgb8::new(0xF2, 0xD5, 0x72), // Luminous Gold
    Rgb8::new(0x73, 0xCB, 0x9D), // Luminous Sage
    Rgb8::new(0x60, 0xC1, 0xD6), // Luminous Teal
    Rgb8::new(0x78, 0xAA, 0xF0), // Luminous Cobalt
    Rgb8::new(0xA8, 0x99, 0xE6), // Luminous Violet
    Rgb8::new(0xE8, 0x90, 0xBD), // Luminous Magenta
];

pub const EDITORIAL_STROKE: Rgb8 = Rgb8::new(0x23, 0x30, 0x44);
pub const DARK_PRESENTATION_STROKE: Rgb8 = Rgb8::new(0xE2, 0xE8, 0xF0);
const DARK_PRESENTATION_CUTOUT: Rgb8 = Rgb8::new(0x1E, 0x29, 0x3B);

const OKABE_ITO_SLOTS: &[Rgb8] = &[
    Rgb8::new(0x00, 0x72, 0xB2), // Blue
    Rgb8::new(0xE6, 0x9F, 0x00), // Orange
    Rgb8::new(0x00, 0x9E, 0x73), // Bluish Green
    Rgb8::new(0xCC, 0x79, 0xA7), // Reddish Purple
    Rgb8::new(0x56, 0xB4, 0xE9), // Sky Blue
    Rgb8::new(0xD5, 0x5E, 0x00), // Vermilion
];

const NATURE_PASTEL_SLOTS: &[Rgb8] = &[
    Rgb8::new(0x6B, 0xA3, 0xBE), // Slate Teal
    Rgb8::new(0xE5, 0x8E, 0x73), // Terracotta Peach
    Rgb8::new(0x88, 0xB9, 0x92), // Soft Sage
    Rgb8::new(0x9A, 0x8C, 0xC4), // Muted Lavender
    Rgb8::new(0xE6, 0xC2, 0x7A), // Sand Gold
    Rgb8::new(0xD4, 0x8C, 0xA4), // Dusty Rose
];

const MONOCHROME_SLOTS: &[Rgb8] = &[
    Rgb8::new(0x47, 0x55, 0x69), // Slate 600
    Rgb8::new(0x64, 0x74, 0x8B), // Slate 500
    Rgb8::new(0x94, 0xA3, 0xB8), // Slate 400
    Rgb8::new(0xCB, 0xD5, 0xE1), // Slate 300
    Rgb8::new(0x33, 0x41, 0x55), // Slate 700
    Rgb8::new(0xE2, 0xE8, 0xF0), // Slate 200
];

#[derive(Debug, Clone)]
pub struct PaletteCluster {
    pub centroid: Oklab,
    pub count: usize,
    pub token: String,
    pub mapped_anchor: Oklab,
}

#[derive(Debug, Clone)]
pub struct PaletteHarmonizer {
    pub theme: StudioTheme,
    pub clusters: Vec<PaletteCluster>,
    pub stroke_color: Rgb8,
    pub preserve_natural_hue: bool,
    /// True when the icon is stroke-only line art (e.g. SciDraw pyramidal neuron),
    /// enabling contrast lift even on very pale gray strokes.
    pub is_stroke_only_art: bool,
}

fn nearest_wheel_anchor(centroid: Oklab, wheel_lab: &[Oklab]) -> Oklab {
    let src_h = centroid.hue_rad();
    let mut best = wheel_lab[0];
    let mut best_dh = f64::INFINITY;
    for &w in wheel_lab {
        let dh = signed_angle_diff(src_h, w.hue_rad()).abs();
        if dh < best_dh {
            best_dh = dh;
            best = w;
        }
    }
    best
}

impl PaletteHarmonizer {
    /// Build a deterministic hue-dominant Oklab palette map from all extracted chromatic colors.
    pub fn fit(colors: &[Rgb8], max_clusters: usize, theme: StudioTheme) -> Self {
        Self::fit_with_options(colors, max_clusters, theme, false, false)
    }

    /// Build a deterministic hue-dominant Oklab palette map with natural-hue protection and
    /// stroke-only contrast-lift awareness.
    pub fn fit_with_options(
        colors: &[Rgb8],
        max_clusters: usize,
        theme: StudioTheme,
        preserve_natural_hue: bool,
        is_stroke_only_art: bool,
    ) -> Self {
        let stroke_color = if theme.is_dark_backdrop() {
            DARK_PRESENTATION_STROKE
        } else {
            EDITORIAL_STROKE
        };

        let mut chromatic: Vec<Oklab> = colors
            .iter()
            .map(|&c| rgb_to_oklab(c))
            .filter(|lab| lab.chroma() >= 0.042)
            .collect();

        if chromatic.is_empty() || max_clusters == 0 || theme == StudioTheme::OriginalArtist {
            return Self {
                theme,
                clusters: Vec::new(),
                stroke_color,
                preserve_natural_hue,
                is_stroke_only_art,
            };
        }

        // Deterministic farthest-point seeding (k-means++ deterministic variant)
        chromatic.sort_by(|a, b| {
            b.chroma()
                .partial_cmp(&a.chroma())
                .unwrap_or(std::cmp::Ordering::Equal)
        });
        let mut centroids: Vec<Oklab> = vec![chromatic[0]];
        while centroids.len() < max_clusters {
            let mut best_idx = None;
            let mut best_dist = 0.0_f64;
            for (idx, &pt) in chromatic.iter().enumerate() {
                let d_min = centroids
                    .iter()
                    .map(|&c| pt.hue_dominant_dist_sq(c))
                    .fold(f64::INFINITY, f64::min);
                if d_min > best_dist {
                    best_dist = d_min;
                    best_idx = Some(idx);
                }
            }
            // Stop splitting if remaining colors are already perceptually close to existing centroids
            if best_dist < 0.0045 {
                break;
            }
            if let Some(i) = best_idx {
                centroids.push(chromatic[i]);
            } else {
                break;
            }
        }

        // 12 deterministic Lloyd iterations
        let mut counts = vec![0usize; centroids.len()];
        for _ in 0..12 {
            let mut sums = vec![(0.0_f64, 0.0_f64, 0.0_f64); centroids.len()];
            counts.fill(0);
            for &pt in &chromatic {
                let mut best = 0;
                let mut best_d = f64::INFINITY;
                for (ci, &c) in centroids.iter().enumerate() {
                    let d = pt.hue_dominant_dist_sq(c);
                    if d < best_d {
                        best_d = d;
                        best = ci;
                    }
                }
                sums[best].0 += pt.l;
                sums[best].1 += pt.a;
                sums[best].2 += pt.b;
                counts[best] += 1;
            }
            for ci in 0..centroids.len() {
                if counts[ci] > 0 {
                    let n = counts[ci] as f64;
                    centroids[ci] = Oklab {
                        l: sums[ci].0 / n,
                        a: sums[ci].1 / n,
                        b: sums[ci].2 / n,
                    };
                }
            }
        }

        // Rank clusters by descending weight so primary = dominant biological color
        let mut pairs: Vec<(Oklab, usize)> = centroids
            .into_iter()
            .zip(counts)
            .filter(|(_, c)| *c > 0)
            .collect();
        pairs.sort_by_key(|a| std::cmp::Reverse(a.1));

        let wheel_lab: Vec<Oklab> = EDITORIAL_WHEEL.iter().map(|&c| rgb_to_oklab(c)).collect();
        let dark_wheel_lab: Vec<Oklab> = DARK_EDITORIAL_WHEEL
            .iter()
            .map(|&c| rgb_to_oklab(c))
            .collect();

        let clusters = pairs
            .into_iter()
            .enumerate()
            .map(|(slot_idx, (centroid, count))| {
                let token = match slot_idx {
                    0 => "--bio-fill-primary".to_string(),
                    1 => "--bio-fill-secondary".to_string(),
                    2 => "--bio-fill-accent".to_string(),
                    k => format!("--bio-slot-{}", k + 1),
                };

                let mapped_anchor = match theme {
                    StudioTheme::OriginalArtist => centroid,
                    StudioTheme::MonochromeSlate => {
                        rgb_to_oklab(MONOCHROME_SLOTS[slot_idx % MONOCHROME_SLOTS.len()])
                    }
                    StudioTheme::OkabeItoCvd | StudioTheme::NaturePastel
                        if preserve_natural_hue =>
                    {
                        // Natural-hue protection: keep natural hue angle (horses stay brown,
                        // sunflowers stay yellow, skin stays natural) with gentle editorial gamut control.
                        let h = centroid.hue_rad();
                        let c = centroid.chroma().clamp(0.042, 0.140);
                        let l = centroid.l.clamp(0.35, 0.88);
                        Oklab {
                            l,
                            a: c * h.cos(),
                            b: c * h.sin(),
                        }
                    }
                    StudioTheme::FigSmithEditorial if preserve_natural_hue => {
                        // Gentle editorial gamut harmonization: nudge hue slightly (<= 9 deg)
                        // toward nearest editorial swatch while keeping natural brown/yellow/skin intact.
                        let nearest = nearest_wheel_anchor(centroid, &wheel_lab);
                        let src_h = centroid.hue_rad();
                        let dh = (signed_angle_diff(src_h, nearest.hue_rad()) * 0.25)
                            .clamp(-0.15, 0.15);
                        let h = src_h + dh;
                        let c = (centroid.chroma() * 0.75 + nearest.chroma() * 0.25).min(0.145);
                        let l = (centroid.l * 0.80 + nearest.l * 0.20).clamp(0.32, 0.88);
                        Oklab {
                            l,
                            a: c * h.cos(),
                            b: c * h.sin(),
                        }
                    }
                    StudioTheme::DarkPresentation if preserve_natural_hue => {
                        let h = centroid.hue_rad();
                        let c = centroid.chroma().clamp(0.045, 0.145);
                        let l = centroid.l.clamp(0.48, 0.88);
                        Oklab {
                            l,
                            a: c * h.cos(),
                            b: c * h.sin(),
                        }
                    }
                    StudioTheme::FigSmithEditorial => nearest_wheel_anchor(centroid, &wheel_lab),
                    StudioTheme::DarkPresentation => nearest_wheel_anchor(centroid, &dark_wheel_lab),
                    StudioTheme::OkabeItoCvd => {
                        rgb_to_oklab(OKABE_ITO_SLOTS[slot_idx % OKABE_ITO_SLOTS.len()])
                    }
                    StudioTheme::NaturePastel => {
                        rgb_to_oklab(NATURE_PASTEL_SLOTS[slot_idx % NATURE_PASTEL_SLOTS.len()])
                    }
                };
                PaletteCluster {
                    centroid,
                    count,
                    token,
                    mapped_anchor,
                }
            })
            .collect();

        Self {
            theme,
            clusters,
            stroke_color,
            preserve_natural_hue,
            is_stroke_only_art,
        }
    }

    /// Enforce minimum light-backdrop ink contrast for faint pale strokes (fixing SciDraw faint gray
    /// lines on `#FFFFFF`) while preserving specular white strokes on filled icons.
    fn lift_light_backdrop_stroke(&self, lab: Oklab) -> Oklab {
        if self.theme.is_dark_backdrop() || self.theme == StudioTheme::OriginalArtist {
            return lab;
        }
        // Preserve intentional pure-white highlight strokes on filled artwork
        if lab.l > 0.94 && !self.is_stroke_only_art && lab.chroma() < 0.04 {
            return lab;
        }
        // Faint pale strokes (L > 0.56) lose contrast on #FFFFFF (WCAG < 3.5:1):
        // smoothly compress [0.56..0.98] -> [0.42..0.54] (WCAG >= 4.4:1 on #FFFFFF)
        if lab.l > 0.56 {
            let t = ((lab.l - 0.56) / 0.42).clamp(0.0, 1.0);
            let lifted_l = 0.42 + t * 0.12;
            if lab.chroma() < 0.05 {
                Oklab {
                    l: lifted_l,
                    a: -0.006,
                    b: -0.018,
                }
            } else {
                Oklab {
                    l: lifted_l.min(0.55),
                    a: lab.a,
                    b: lab.b,
                }
            }
        } else {
            lab
        }
    }

    /// Handle neutral / achromatic / dark-ink colors for both light and dark backdrops.
    fn remap_neutral(&self, input: Rgb8, lab: Oklab, is_stroke: bool) -> (Rgb8, &'static str) {
        if self.theme == StudioTheme::DarkPresentation {
            // Invert dark ink & monochrome silhouettes (#233044 / #000000 -> #E2E8F0 cleanly!)
            if lab.l <= 0.34 {
                let tok = if is_stroke {
                    "--bio-stroke"
                } else {
                    "--bio-fill-primary"
                };
                return (DARK_PRESENTATION_STROKE, tok);
            } else if lab.l < 0.52 {
                let base = rgb_to_oklab(DARK_PRESENTATION_STROKE);
                let t = ((lab.l - 0.34) / 0.18).clamp(0.0, 1.0);
                let out = Oklab {
                    l: (base.l - t * 0.12).clamp(0.76, 0.93),
                    a: base.a,
                    b: base.b,
                };
                let tok = if is_stroke {
                    "--bio-stroke"
                } else {
                    "--bio-fill-secondary"
                };
                return (oklab_to_rgb(out), tok);
            } else if lab.l > 0.91 {
                if !is_stroke && self.clusters.is_empty() {
                    // White interior cutout on an inverted monochrome silhouette -> crisp dark cutout
                    return (DARK_PRESENTATION_CUTOUT, "--bio-neutral");
                }
                return (input, "--bio-highlight");
            } else {
                // Mid-grays lifted slightly so they stay legible on #111827
                let out = Oklab {
                    l: lab.l.max(0.68),
                    a: -0.004,
                    b: -0.012,
                };
                return (oklab_to_rgb(out), "--bio-neutral");
            }
        }

        // Light-backdrop themes (FigSmithEditorial, OkabeItoCvd, NaturePastel, MonochromeSlate)
        if lab.l < 0.36 {
            // Dark ink -> unified crisp studio slate-ink, preserving deep shadows vs mid-dark lines
            let base = rgb_to_oklab(self.stroke_color);
            let out = Oklab {
                l: (base.l + (lab.l - 0.25) * 0.55).clamp(0.16, 0.38),
                a: base.a,
                b: base.b,
            };
            (oklab_to_rgb(out), "--bio-stroke")
        } else if is_stroke {
            if lab.l > 0.94 && !self.is_stroke_only_art {
                (input, "--bio-highlight")
            } else if lab.l > 0.56 {
                let lifted = self.lift_light_backdrop_stroke(lab);
                (oklab_to_rgb(lifted), "--bio-stroke")
            } else {
                let out = Oklab {
                    l: lab.l,
                    a: -0.006,
                    b: -0.018,
                };
                (oklab_to_rgb(out), "--bio-stroke")
            }
        } else if lab.l > 0.91 {
            // Specular white highlight stays crisp white/soft-paper
            (input, "--bio-highlight")
        } else {
            // Mid-gray -> subtly cool/neutralized editorial slate so raw dull grays harmonize
            let out = Oklab {
                l: lab.l,
                a: -0.004,
                b: -0.012,
            };
            (oklab_to_rgb(out), "--bio-neutral")
        }
    }

    fn effective_blend_alpha(&self, preserve_shading_strength: f64) -> f64 {
        let base = preserve_shading_strength.clamp(0.0, 1.0);
        if self.preserve_natural_hue
            && (self.theme.is_categorical() || self.theme == StudioTheme::FigSmithEditorial)
        {
            (base * 0.55).min(0.55)
        } else {
            base
        }
    }

    /// Remap a color forced onto a specific cluster index (prevents multi-cluster rainbow banding inside gradients).
    pub fn remap_with_cluster(
        &self,
        input: Rgb8,
        cluster_idx: usize,
        is_stroke: bool,
        preserve_shading_strength: f64,
    ) -> (Rgb8, &'static str) {
        if self.theme == StudioTheme::OriginalArtist {
            return (input, "--bio-original");
        }
        let lab = rgb_to_oklab(input);
        let chroma = lab.chroma();
        if self.clusters.is_empty() {
            return self.remap_neutral(input, lab, is_stroke);
        }
        if chroma < 0.035 && lab.l > 0.92 {
            return (input, "--bio-highlight");
        }

        let ci = cluster_idx.min(self.clusters.len() - 1);
        let cluster = &self.clusters[ci];
        let dl = (lab.l - cluster.centroid.l) * 0.90;

        let target_l = if self.theme.is_dark_backdrop() {
            if is_stroke && lab.l < 0.45 {
                (cluster.mapped_anchor.l + 0.14).clamp(0.68, 0.90)
            } else {
                (cluster.mapped_anchor.l + dl).clamp(0.42, 0.94)
            }
        } else if is_stroke && lab.l < 0.45 {
            (cluster.mapped_anchor.l * 0.58 + dl * 0.5).clamp(0.22, 0.48)
        } else {
            (cluster.mapped_anchor.l + dl).clamp(0.22, 0.94)
        };

        let anchor_c = cluster.mapped_anchor.chroma();
        let src_c_ratio = if cluster.centroid.chroma() > 1e-4 {
            (chroma / cluster.centroid.chroma()).clamp(0.25, 1.20)
        } else {
            1.0
        };
        let target_c = (anchor_c * src_c_ratio).min(0.155);
        let target_h = cluster.mapped_anchor.hue_rad();
        let target_lab = Oklab {
            l: target_l,
            a: target_c * target_h.cos(),
            b: target_c * target_h.sin(),
        };

        let alpha = self.effective_blend_alpha(preserve_shading_strength);
        let mut final_lab = Oklab {
            l: lab.l * (1.0 - alpha) + target_lab.l * alpha,
            a: lab.a * (1.0 - alpha) + target_lab.a * alpha,
            b: lab.b * (1.0 - alpha) + target_lab.b * alpha,
        };
        if is_stroke {
            final_lab = self.lift_light_backdrop_stroke(final_lab);
        }

        let token: &'static str = match ci {
            0 => "--bio-fill-primary",
            1 => "--bio-fill-secondary",
            2 => "--bio-fill-accent",
            _ => "--bio-fill-slot",
        };
        (oklab_to_rgb(final_lab), token)
    }

    /// Pick the single best cluster index for a list of gradient stops (by highest chroma stop).
    pub fn dominant_cluster_for_colors(&self, colors: &[Rgb8]) -> Option<usize> {
        if self.clusters.is_empty() {
            return None;
        }
        let best_rgb = colors.iter().copied().max_by(|a, b| {
            rgb_to_oklab(*a)
                .chroma()
                .partial_cmp(&rgb_to_oklab(*b).chroma())
                .unwrap_or(std::cmp::Ordering::Equal)
        })?;
        let lab = rgb_to_oklab(best_rgb);
        if lab.chroma() < 0.042 {
            return None;
        }
        let mut best_idx = 0;
        let mut best_d = f64::INFINITY;
        for (i, c) in self.clusters.iter().enumerate() {
            let d = lab.hue_dominant_dist_sq(c.centroid);
            if d < best_d {
                best_d = d;
                best_idx = i;
            }
        }
        Some(best_idx)
    }

    /// Map any color into the harmonized theme while preserving relative lightness shading (ΔL).
    /// Returns `(new_rgb, token_name)`.
    pub fn remap(
        &self,
        input: Rgb8,
        is_stroke: bool,
        preserve_shading_strength: f64,
    ) -> (Rgb8, &'static str) {
        if self.theme == StudioTheme::OriginalArtist {
            return (input, "--bio-original");
        }

        let lab = rgb_to_oklab(input);
        let chroma = lab.chroma();

        // Neutral / Ink / Highlight handling
        let neutral_thresh = if is_stroke || self.theme.is_dark_backdrop() {
            0.048
        } else {
            0.042
        };
        if chroma < neutral_thresh {
            return self.remap_neutral(input, lab, is_stroke);
        }

        if self.clusters.is_empty() {
            let out_lab = if is_stroke {
                self.lift_light_backdrop_stroke(lab)
            } else {
                lab
            };
            return (oklab_to_rgb(out_lab), "--bio-fill-primary");
        }

        // Find nearest cluster
        let mut best_idx = 0;
        let mut best_d = f64::INFINITY;
        for (i, c) in self.clusters.iter().enumerate() {
            let d = lab.hue_dominant_dist_sq(c.centroid);
            if d < best_d {
                best_d = d;
                best_idx = i;
            }
        }
        let cluster = &self.clusters[best_idx];

        // Preserve relative lightness delta ΔL from cluster centroid so 3D/cel shading remains intact!
        let dl = (lab.l - cluster.centroid.l) * 0.90;
        let target_l = if self.theme.is_dark_backdrop() {
            if is_stroke && lab.l < 0.45 {
                (cluster.mapped_anchor.l + 0.14).clamp(0.68, 0.90)
            } else {
                (cluster.mapped_anchor.l + dl).clamp(0.46, 0.92)
            }
        } else if is_stroke && lab.l < 0.45 {
            (cluster.mapped_anchor.l * 0.58 + dl * 0.5).clamp(0.22, 0.48)
        } else {
            (cluster.mapped_anchor.l + dl).clamp(0.24, 0.93)
        };

        // Scale chroma smoothly to match studio editorial gamut without blowing out or muddying
        let anchor_c = cluster.mapped_anchor.chroma();
        let src_c_ratio = if cluster.centroid.chroma() > 1e-4 {
            (chroma / cluster.centroid.chroma()).clamp(0.45, 1.25)
        } else {
            1.0
        };
        let target_c = (anchor_c * src_c_ratio).min(0.155);
        let target_h = cluster.mapped_anchor.hue_rad();

        let target_lab = Oklab {
            l: target_l,
            a: target_c * target_h.cos(),
            b: target_c * target_h.sin(),
        };

        // Blend with original when in `HarmonizePreserveShading` or natural-hue mode
        let alpha = self.effective_blend_alpha(preserve_shading_strength);
        let mut final_lab = Oklab {
            l: lab.l * (1.0 - alpha) + target_lab.l * alpha,
            a: lab.a * (1.0 - alpha) + target_lab.a * alpha,
            b: lab.b * (1.0 - alpha) + target_lab.b * alpha,
        };
        if is_stroke {
            final_lab = self.lift_light_backdrop_stroke(final_lab);
        }

        let token: &'static str = match best_idx {
            0 => "--bio-fill-primary",
            1 => "--bio-fill-secondary",
            2 => "--bio-fill-accent",
            _ => "--bio-fill-slot",
        };
        (oklab_to_rgb(final_lab), token)
    }
}

/// Parse a CSS color string (`#rgb`, `#rrggbb`, `rgb(...)`, named CSS color) into `Rgb8`.
/// Returns `None` for `none`, `transparent`, `url(...)`, or `currentColor`.
pub fn parse_css_rgb(val: &str) -> Option<Rgb8> {
    let v = val.trim();
    if v.is_empty()
        || v.eq_ignore_ascii_case("none")
        || v.eq_ignore_ascii_case("transparent")
        || v.eq_ignore_ascii_case("currentcolor")
        || v.starts_with("url(")
    {
        return None;
    }
    let parsed = csscolorparser::parse(v).ok()?;
    if parsed.a <= 0.01 {
        return None;
    }
    let [r, g, b, _] = parsed.to_rgba8();
    Some(Rgb8::new(r, g, b))
}
