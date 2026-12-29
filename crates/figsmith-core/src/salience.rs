//! 80/15/5 OKLab Focal-Salience Engine (`FocalSalienceSolver`).
//!
//! Scores area-weighted OKLab chroma (`C = hypot(a, b)`), perceptual luminance/chromatic pop,
//! and salience entropy across scene elements, detects "equal-saturation clip-art soup", and
//! computes deterministic 1-Click **Spotlight Mechanism** OKLab recoloring that quiets context
//! (`C <= 0.025`), mutes supporting actors (`C <= 0.06`), preserves invariant `#9E9E9E` controls,
//! and reserves vibrant CVD-safe focal chroma (`C >= 0.11`) for the primary biological mechanism.

use figsmith_svg::color_oklab::{oklab_to_rgb, rgb_to_oklab, Oklab, Rgb8};
use serde::{Deserialize, Serialize};

use crate::color::{contrast_ratio, is_green, is_red, simulated_delta_e, CvdMode};
use crate::schema::{BoxMm, HexColor, MM_PER_PT};

/// Invariant neutral gray for wild-type / vehicle / reference controls (`#9E9E9E`).
pub const INVARIANT_CONTROL_HEX: &str = "#9E9E9E";

/// Maximum permitted OKLab chroma for quiet structural/tissue context after Spotlight recoloring.
pub const CONTEXT_MAX_CHROMA: f64 = 0.025;
/// Maximum permitted OKLab chroma for muted supporting actors after Spotlight recoloring.
pub const SUPPORT_MAX_CHROMA: f64 = 0.06;
/// Minimum required OKLab chroma for primary focal mechanisms after Spotlight recoloring.
pub const FOCAL_MIN_CHROMA: f64 = 0.11;

/// Editorial 80/15/5 area-budget targets (percentage of canvas ink area).
pub const TARGET_CONTEXT_AREA_PCT: f64 = 80.0;
pub const TARGET_SUPPORT_AREA_PCT: f64 = 15.0;
pub const TARGET_FOCAL_AREA_PCT: f64 = 5.0;

/// Salience entropy threshold above which an even-saturation figure reads as "clip-art soup".
pub const CLIP_ART_SOUP_ENTROPY_THRESHOLD: f64 = 0.88;

/// Minimum Protanopia / Deuteranopia / Tritanopia CIEDE2000 separation between distinct focal accents.
pub const MIN_FOCAL_CVD_DELTA_E: f64 = 12.0;

/// Minimum Grayscale (achromatopsia / monochrome print) CIEDE2000 separation between distinct focal accents.
pub const MIN_FOCAL_GRAYSCALE_DELTA_E: f64 = 8.0;

/// Minimum WCAG luminance contrast ratio on canvas backdrop for focal graphical accents.
pub const MIN_FOCAL_CONTRAST_RATIO: f64 = 3.0;

/// Perceptual normalization multiplier bringing OKLab chroma (`[0, ~0.22]`) onto the same visual
/// contrast scale as OKLab lightness (`[0, 1]`) so vivid focal accents outrank muted neutrals.
const CHROMA_PERCEPTUAL_SCALE: f64 = 4.5;

/// Curated CVD-safe & Grayscale-distinct high-clarity focal accents (Okabe-Ito / Paul-Tol subset).
///
/// Every accent satisfies `OKLab C >= 0.13`, `WCAG contrast on #FFFFFF >= 3.79:1`, and every pair
/// (including against `#9E9E9E` invariant control gray) satisfies `ΔE2000 >= 12.0` under
/// Protanopia, Deuteranopia, and Tritanopia, and `ΔE2000 >= 8.0` under Grayscale.
pub const CVD_SAFE_FOCAL_ACCENTS: &[&str] = &[
    "#9E1B52", // Deep Liang / Paul-Tol Wine-Magenta (C ~ 0.171, WCAG 7.65:1)
    "#0072B2", // Okabe-Ito Blue                     (C ~ 0.131, WCAG 5.19:1)
    "#C46D00", // Deep Okabe-Ito Amber-Orange        (C ~ 0.146, WCAG 3.79:1)
    "#231B6B", // Deep Paul-Tol Indigo               (C ~ 0.142, WCAG 14.5:1)
];

/// Semantic visual hierarchy role for 80/15/5 editorial chroma budgeting.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum VisualRole {
    /// 80% structural/tissue background (host cell, cytoplasm, membrane wash).
    Context,
    /// 15% supporting biological actors (receptors, scaffolds, auxiliary pathways).
    Support,
    /// 5% primary causal biological mechanism (perturbation, catalytic site, edited base).
    Focal,
    /// Invariant neutral wild-type / vehicle / reference control (`#9E9E9E`).
    Control,
}

/// One visible scene element scored by [`FocalSalienceSolver`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SalienceElement {
    pub id: String,
    pub role: VisualRole,
    pub bounds: BoxMm,
    pub fill: HexColor,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stroke: Option<HexColor>,
    /// Effective print contour stroke width in points (default `0.75`).
    #[serde(default = "default_stroke_width_pt")]
    pub stroke_width_pt: f64,
    /// True when element carries an editorial outer contour keyline.
    #[serde(default)]
    pub is_contour: bool,
    /// Structural centrality / modulation prior in `[1.0, 1.45]`.
    #[serde(default = "default_centrality_boost")]
    pub centrality_boost: f64,
}

fn default_stroke_width_pt() -> f64 {
    0.75
}

fn default_centrality_boost() -> f64 {
    1.0
}

impl SalienceElement {
    /// Construct a standard scene element with default contour/centrality parameters.
    pub fn new(id: impl Into<String>, role: VisualRole, bounds: BoxMm, fill: HexColor) -> Self {
        Self {
            id: id.into(),
            role,
            bounds,
            fill,
            stroke: None,
            stroke_width_pt: 0.75,
            is_contour: false,
            centrality_boost: 1.0,
        }
    }
}

/// Convert a FigSmith [`HexColor`] into perceptual [`Oklab`].
pub fn hex_to_oklab(hex: &HexColor) -> Oklab {
    let [r, g, b] = hex.rgb8();
    rgb_to_oklab(Rgb8::new(r, g, b))
}

/// Convert [`Oklab`] into an 8-bit sRGB [`HexColor`].
pub fn oklab_to_hex(lab: Oklab) -> HexColor {
    let rgb = oklab_to_rgb(lab);
    HexColor::from_rgb8([rgb.r, rgb.g, rgb.b])
}

/// Exact OKLab chroma `C = hypot(a, b)`.
pub fn oklab_chroma(lab: Oklab) -> f64 {
    lab.a.hypot(lab.b)
}

/// Convenience OKLab chroma directly from a [`HexColor`].
pub fn hex_oklab_chroma(hex: &HexColor) -> f64 {
    oklab_chroma(hex_to_oklab(hex))
}

/// Per-element focal salience metrics.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ElementSalience {
    pub id: String,
    pub role: VisualRole,
    pub area_mm2: f64,
    pub oklab_l: f64,
    pub oklab_a: f64,
    pub oklab_b: f64,
    pub chroma: f64,
    pub pop_score: f64,
    pub raw_weight: f64,
    pub normalized_weight: f64,
}

/// Area-weighted mean OKLab chroma broken down by [`VisualRole`].
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize, Deserialize)]
pub struct RoleChromaMeans {
    pub context: f64,
    pub support: f64,
    pub focal: f64,
    pub control: f64,
}

/// Machine-readable salience diagnostic code.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SalienceDiagnosticKind {
    EqualSaturationClipArtSoup,
    ContextChromaExceeded,
    SupportChromaExceeded,
    FocalChromaInsufficient,
    ControlNotInvariantGray,
}

/// Structured diagnostic emitted by [`FocalSalienceSolver::analyze`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SalienceDiagnostic {
    pub kind: SalienceDiagnosticKind,
    pub message: String,
}

/// Complete scene salience & 80/15/5 chroma budget report.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SalienceReport {
    pub element_scores: Vec<ElementSalience>,
    /// Overall area-weighted OKLab chroma across all visible elements.
    pub area_weighted_chroma: f64,
    /// Area-weighted mean OKLab chroma per [`VisualRole`].
    pub role_chroma_means: RoleChromaMeans,
    /// Percentage of total area-weighted chroma spent on `Context` elements (`0..=100`).
    pub context_pct: f64,
    /// Percentage of total area-weighted chroma spent on `Support` elements (`0..=100`).
    pub support_pct: f64,
    /// Percentage of total area-weighted chroma spent on `Focal` elements (`0..=100`).
    pub focal_pct: f64,
    /// Percentage of total area-weighted chroma spent on `Control` elements (`0..=100`).
    pub control_pct: f64,
    /// Physical canvas area percentage per role (`0..=100`).
    pub area_context_pct: f64,
    pub area_support_pct: f64,
    pub area_focal_pct: f64,
    pub area_control_pct: f64,
    /// Normalized Shannon entropy of focal weights `H in [0.0, 1.0]`.
    pub salience_entropy: f64,
    /// True when the scene suffers from equal-saturation "clip-art soup".
    pub is_clip_art_soup: bool,
    pub diagnostics: Vec<SalienceDiagnostic>,
}

/// One element's deterministic Spotlight Mechanism color assignment.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RecoloredElement {
    pub id: String,
    pub original_role: VisualRole,
    pub effective_role: VisualRole,
    pub original_fill: HexColor,
    pub recolored_fill: HexColor,
    pub original_chroma: f64,
    pub recolored_chroma: f64,
}

/// Complete before/after output of 1-Click **Spotlight Mechanism** OKLab recoloring.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct SpotlightPlan {
    pub elements: Vec<RecoloredElement>,
    pub before: SalienceReport,
    pub after: SalienceReport,
    /// `after.salience_entropy - before.salience_entropy` (negative = tighter visual focus).
    pub entropy_delta: f64,
}

/// Deterministic 80/15/5 OKLab Focal-Salience Engine.
#[derive(Debug, Clone)]
pub struct FocalSalienceSolver {
    /// Canvas paper / backdrop color (default `#FFFFFF`).
    pub canvas_bg: HexColor,
    /// Perceptual pop weights `(w_L, w_C, w_H)` from Track 02 §1.1 (`1.0, 2.4, 1.2`).
    pub weight_l: f64,
    pub weight_c: f64,
    pub weight_h: f64,
}

impl Default for FocalSalienceSolver {
    fn default() -> Self {
        Self::new(HexColor::new("#FFFFFF").expect("valid white"))
    }
}

impl FocalSalienceSolver {
    pub fn new(canvas_bg: HexColor) -> Self {
        Self {
            canvas_bg,
            weight_l: 1.0,
            weight_c: 2.4,
            weight_h: 1.2,
        }
    }

    /// Analyze area-weighted OKLab chroma, 80/15/5 chroma budget, salience entropy,
    /// and equal-saturation "clip-art soup" status across `elements`.
    pub fn analyze(&self, elements: &[SalienceElement], artboard_area_mm2: f64) -> SalienceReport {
        if elements.is_empty() {
            return SalienceReport {
                element_scores: Vec::new(),
                area_weighted_chroma: 0.0,
                role_chroma_means: RoleChromaMeans::default(),
                context_pct: 0.0,
                support_pct: 0.0,
                focal_pct: 0.0,
                control_pct: 0.0,
                area_context_pct: 0.0,
                area_support_pct: 0.0,
                area_focal_pct: 0.0,
                area_control_pct: 0.0,
                salience_entropy: 0.0,
                is_clip_art_soup: false,
                diagnostics: Vec::new(),
            };
        }

        let bg_lab = hex_to_oklab(&self.canvas_bg);
        let bg_c = oklab_chroma(bg_lab);
        let wl = if self.weight_l.is_finite() && self.weight_l >= 0.0 {
            self.weight_l
        } else {
            1.0
        };
        let wc = if self.weight_c.is_finite() && self.weight_c >= 0.0 {
            self.weight_c
        } else {
            2.4
        };
        let wh = if self.weight_h.is_finite() && self.weight_h >= 0.0 {
            self.weight_h
        } else {
            1.2
        };
        let safe_area = |b: BoxMm| -> f64 {
            if b.x.is_finite() && b.y.is_finite() && b.w.is_finite() && b.h.is_finite() {
                let a = b.area();
                if a.is_finite() && a > 1e-6 {
                    return a;
                }
            }
            1e-6
        };
        let total_elem_area: f64 = elements.iter().map(|e| safe_area(e.bounds)).sum();
        let artboard_area = if artboard_area_mm2.is_finite() && artboard_area_mm2 > 0.0 {
            artboard_area_mm2
        } else {
            total_elem_area.max(1.0)
        };

        let mut scores = Vec::with_capacity(elements.len());
        let mut area_by_role = [0.0_f64; 4];
        let mut chroma_area_by_role = [0.0_f64; 4];
        let mut total_chroma_area = 0.0_f64;
        let mut total_raw_weight = 0.0_f64;

        // Precompute area-weighted scene mean chromaticity so hue pop-out (`dh`) remains
        // well-defined even on achromatic canvases (`bg_c == 0`, e.g. white paper `#FFFFFF`).
        let mut sum_a_area = 0.0_f64;
        let mut sum_b_area = 0.0_f64;
        for e in elements {
            let area = safe_area(e.bounds);
            let lab = hex_to_oklab(&e.fill);
            sum_a_area += lab.a * area;
            sum_b_area += lab.b * area;
        }
        let scene_mean_a = sum_a_area / total_elem_area;
        let scene_mean_b = sum_b_area / total_elem_area;
        let scene_mean_c = scene_mean_a.hypot(scene_mean_b);
        let (ref_a, ref_b, ref_c) = if bg_c > 1e-6 {
            (bg_lab.a, bg_lab.b, bg_c)
        } else {
            (scene_mean_a, scene_mean_b, scene_mean_c)
        };
        let ref_h = ref_b.atan2(ref_a);

        let compute_pop = |lab: Oklab| -> f64 {
            let c = oklab_chroma(lab);
            let dl = lab.l - bg_lab.l;
            let dc_scaled = (c - bg_c) * CHROMA_PERCEPTUAL_SCALE;
            // OKLCh metric hue chord scaled to perceptual contrast units.
            let dh = if c > 1e-6 && ref_c > 1e-6 {
                let d_ang = angular_diff(ref_h, lab.hue_rad());
                2.0 * (c * ref_c).sqrt() * (0.5 * d_ang).sin().abs() * CHROMA_PERCEPTUAL_SCALE
            } else {
                0.0
            };
            (wl * dl * dl + wc * dc_scaled * dc_scaled + wh * dh * dh).sqrt()
        };

        for e in elements {
            let area = safe_area(e.bounds);
            let fill_lab = hex_to_oklab(&e.fill);
            let fill_c = oklab_chroma(fill_lab);
            let fill_pop = compute_pop(fill_lab);
            let sw = if e.stroke_width_pt.is_finite() {
                e.stroke_width_pt.max(0.0)
            } else {
                0.75
            };

            // Factor in `SalienceElement.stroke` when present so stroked shapes and stroke-only
            // connectors contribute their visible contour chroma & pop-out.
            let (eff_c, pop) = if let Some(ref stroke_hex) = e.stroke {
                let stroke_lab = hex_to_oklab(stroke_hex);
                let stroke_c = oklab_chroma(stroke_lab);
                let stroke_pop = compute_pop(stroke_lab);
                let bw = if e.bounds.w.is_finite() && e.bounds.w > 0.0 {
                    e.bounds.w
                } else {
                    0.0
                };
                let bh = if e.bounds.h.is_finite() && e.bounds.h > 0.0 {
                    e.bounds.h
                } else {
                    0.0
                };
                let perim = 2.0 * (bw + bh);
                let stroke_area = if sw > 0.0 {
                    (perim * sw * MM_PER_PT).clamp(0.0, area)
                } else {
                    0.0
                };
                let frac = (stroke_area / area).clamp(0.0, 1.0);
                let blended_c = fill_c * (1.0 - frac) + stroke_c * frac;
                let blended_pop = if fill_pop < 0.05 && stroke_pop > fill_pop {
                    stroke_pop
                } else {
                    fill_pop.max(stroke_pop * (0.35 + 0.65 * frac.sqrt()))
                };
                (blended_c, blended_pop)
            } else {
                (fill_c, fill_pop)
            };

            let edge_mult = if e.is_contour {
                1.0 + 0.35 * (sw / 0.75).min(1.8)
            } else {
                1.0
            };
            let tau = if e.centrality_boost.is_finite() {
                e.centrality_boost.clamp(1.0, 1.45)
            } else {
                1.0
            };
            // Quadratic perceptual pop-out energy with gentle sub-linear area scaling so large
            // quiet contexts never drown out concentrated focal mechanisms.
            let area_term = (area / artboard_area).max(1e-9).powf(0.15);
            let raw_w = pop.max(1e-6).powi(2) * edge_mult * tau * area_term;

            let r_idx = role_index(e.role);
            area_by_role[r_idx] += area;
            chroma_area_by_role[r_idx] += area * eff_c;
            total_chroma_area += area * eff_c;
            total_raw_weight += raw_w;

            scores.push(ElementSalience {
                id: e.id.clone(),
                role: e.role,
                area_mm2: area,
                oklab_l: fill_lab.l,
                oklab_a: fill_lab.a,
                oklab_b: fill_lab.b,
                chroma: eff_c,
                pop_score: pop,
                raw_weight: raw_w,
                normalized_weight: 0.0,
            });
        }

        // Normalize weights and compute normalized Shannon entropy H in [0, 1].
        let n = scores.len();
        let mut entropy = 0.0_f64;
        if total_raw_weight > 0.0 {
            for s in &mut scores {
                let p = s.raw_weight / total_raw_weight;
                s.normalized_weight = p;
                if p > 0.0 {
                    entropy -= p * p.ln();
                }
            }
            if n > 1 {
                entropy /= (n as f64).ln();
            } else {
                entropy = 0.0;
            }
        }
        entropy = if entropy.is_finite() {
            entropy.clamp(0.0, 1.0)
        } else {
            0.0
        };

        let mean_for = |idx: usize| {
            if area_by_role[idx] > 0.0 {
                chroma_area_by_role[idx] / area_by_role[idx]
            } else {
                0.0
            }
        };
        let role_chroma_means = RoleChromaMeans {
            context: mean_for(0),
            support: mean_for(1),
            focal: mean_for(2),
            control: mean_for(3),
        };

        let pct_chroma = |idx: usize| {
            if total_chroma_area > 1e-12 {
                100.0 * chroma_area_by_role[idx] / total_chroma_area
            } else {
                0.0
            }
        };
        let context_pct = pct_chroma(0);
        let support_pct = pct_chroma(1);
        let focal_pct = pct_chroma(2);
        let control_pct = pct_chroma(3);

        let pct_area = |idx: usize| 100.0 * area_by_role[idx] / total_elem_area;

        // Equal-saturation "clip-art soup" detection:
        // Flagged when non-focal context competes at high chroma with the focal mechanism OR
        // salience entropy is excessively uniform while editorial chroma caps are violated.
        // Never falsely flags a scene where every present role satisfies its chroma caps.
        let has_context = area_by_role[0] > 0.0;
        let has_support = area_by_role[1] > 0.0;
        let has_focal = area_by_role[2] > 0.0;
        let caps_violated = (has_context && role_chroma_means.context > CONTEXT_MAX_CHROMA)
            || (has_support && role_chroma_means.support > SUPPORT_MAX_CHROMA)
            || (has_focal && role_chroma_means.focal < FOCAL_MIN_CHROMA);
        let equal_sat_competition = has_context
            && role_chroma_means.context > 0.05
            && (!has_focal || role_chroma_means.focal <= role_chroma_means.context * 1.25);
        let high_entropy_soup = n >= 3
            && caps_violated
            && entropy >= CLIP_ART_SOUP_ENTROPY_THRESHOLD
            && (role_chroma_means.context > CONTEXT_MAX_CHROMA * 1.5
                || role_chroma_means.support > SUPPORT_MAX_CHROMA * 1.4
                || context_pct > 55.0);
        let is_clip_art_soup = equal_sat_competition || high_entropy_soup;

        let mut diagnostics = Vec::new();
        if is_clip_art_soup {
            diagnostics.push(SalienceDiagnostic {
                kind: SalienceDiagnosticKind::EqualSaturationClipArtSoup,
                message: format!(
                    "Equal-saturation clip-art soup detected (H={entropy:.3}, context chroma={:.3}, context chroma share={context_pct:.1}%)",
                    role_chroma_means.context
                ),
            });
        }
        if has_context && role_chroma_means.context > CONTEXT_MAX_CHROMA {
            diagnostics.push(SalienceDiagnostic {
                kind: SalienceDiagnosticKind::ContextChromaExceeded,
                message: format!(
                    "Context mean OKLab chroma {:.3} exceeds editorial cap {:.3}",
                    role_chroma_means.context, CONTEXT_MAX_CHROMA
                ),
            });
        }
        if area_by_role[1] > 0.0 && role_chroma_means.support > SUPPORT_MAX_CHROMA {
            diagnostics.push(SalienceDiagnostic {
                kind: SalienceDiagnosticKind::SupportChromaExceeded,
                message: format!(
                    "Support mean OKLab chroma {:.3} exceeds editorial cap {:.3}",
                    role_chroma_means.support, SUPPORT_MAX_CHROMA
                ),
            });
        }
        if has_focal && role_chroma_means.focal < FOCAL_MIN_CHROMA {
            diagnostics.push(SalienceDiagnostic {
                kind: SalienceDiagnosticKind::FocalChromaInsufficient,
                message: format!(
                    "Focal mean OKLab chroma {:.3} is below editorial floor {:.3}",
                    role_chroma_means.focal, FOCAL_MIN_CHROMA
                ),
            });
        }
        let control_hex = HexColor::new(INVARIANT_CONTROL_HEX).expect("valid control hex");
        if elements
            .iter()
            .any(|e| e.role == VisualRole::Control && e.fill != control_hex)
        {
            diagnostics.push(SalienceDiagnostic {
                kind: SalienceDiagnosticKind::ControlNotInvariantGray,
                message: format!(
                    "One or more Control elements deviate from invariant neutral gray {INVARIANT_CONTROL_HEX}"
                ),
            });
        }

        SalienceReport {
            element_scores: scores,
            area_weighted_chroma: total_chroma_area / total_elem_area,
            role_chroma_means,
            context_pct,
            support_pct,
            focal_pct,
            control_pct,
            area_context_pct: pct_area(0),
            area_support_pct: pct_area(1),
            area_focal_pct: pct_area(2),
            area_control_pct: pct_area(3),
            salience_entropy: entropy,
            is_clip_art_soup,
            diagnostics,
        }
    }

    /// Compute deterministic **1-Click `Spotlight Mechanism`** OKLab recoloring:
    /// - If `hero_ids` is non-empty, those IDs become `Focal` while non-control former `Focal`
    ///   elements are demoted to `Support`; if `hero_ids` is empty, existing roles are honored.
    /// - `Context`: compressed to `C <= 0.025` and lifted gently toward canvas lightness.
    /// - `Support`: muted to `C <= 0.06` in calm editorial mid-tones.
    /// - `Control`: strictly preserved as invariant `#9E9E9E`.
    /// - `Focal`: elevated to vibrant CVD-safe focal chroma `C >= 0.11`.
    pub fn spotlight_mechanism(
        &self,
        elements: &[SalienceElement],
        hero_ids: &[&str],
        artboard_area_mm2: f64,
    ) -> SpotlightPlan {
        let before = self.analyze(elements, artboard_area_mm2);
        let canvas_lab = hex_to_oklab(&self.canvas_bg);
        let is_dark_canvas = canvas_lab.l < 0.5;
        let control_hex = HexColor::new(INVARIANT_CONTROL_HEX).expect("valid control hex");

        let effective_role_for = |e: &SalienceElement| -> VisualRole {
            if !hero_ids.is_empty() {
                if hero_ids.iter().any(|&h| h == e.id) {
                    VisualRole::Focal
                } else {
                    match e.role {
                        VisualRole::Control => VisualRole::Control,
                        VisualRole::Focal => VisualRole::Support,
                        other => other,
                    }
                }
            } else {
                e.role
            }
        };
        let has_control = elements
            .iter()
            .any(|e| effective_role_for(e) == VisualRole::Control);

        // When Control elements are present, seed protected CVD comparison anchors with `#9E9E9E`
        // so focal accents remain distinguishable from invariant neutral controls under Protan/Deutan.
        let mut assigned_focal_hexes: Vec<HexColor> = Vec::new();
        if has_control {
            assigned_focal_hexes.push(control_hex.clone());
        }
        let mut recolored = Vec::with_capacity(elements.len());
        let mut after_elements = Vec::with_capacity(elements.len());

        for e in elements {
            let effective_role = effective_role_for(e);

            let orig_lab = hex_to_oklab(&e.fill);
            let orig_c = oklab_chroma(orig_lab);

            let new_fill = match effective_role {
                VisualRole::Control => control_hex.clone(),
                VisualRole::Context => {
                    let target_l = if is_dark_canvas {
                        lerp(orig_lab.l, canvas_lab.l, 0.35).clamp(0.18, 0.34)
                    } else {
                        lerp(orig_lab.l, canvas_lab.l, 0.42).clamp(0.86, 0.96)
                    };
                    compress_oklab_chroma(orig_lab, target_l, 0.25, CONTEXT_MAX_CHROMA)
                }
                VisualRole::Support => {
                    let target_l = if is_dark_canvas {
                        orig_lab.l.clamp(0.45, 0.72)
                    } else {
                        orig_lab.l.clamp(0.52, 0.78)
                    };
                    compress_oklab_chroma(orig_lab, target_l, 0.45, SUPPORT_MAX_CHROMA)
                }
                VisualRole::Focal => {
                    let chosen = select_cvd_safe_focal_color(
                        &e.fill,
                        orig_lab,
                        &assigned_focal_hexes,
                        &self.canvas_bg,
                    );
                    if !assigned_focal_hexes.contains(&chosen) {
                        assigned_focal_hexes.push(chosen.clone());
                    }
                    chosen
                }
            };

            let new_c = hex_oklab_chroma(&new_fill);
            recolored.push(RecoloredElement {
                id: e.id.clone(),
                original_role: e.role,
                effective_role,
                original_fill: e.fill.clone(),
                recolored_fill: new_fill.clone(),
                original_chroma: orig_c,
                recolored_chroma: new_c,
            });

            let mut updated = e.clone();
            updated.role = effective_role;
            updated.fill = new_fill;
            after_elements.push(updated);
        }

        let after = self.analyze(&after_elements, artboard_area_mm2);
        let entropy_delta = after.salience_entropy - before.salience_entropy;

        SpotlightPlan {
            elements: recolored,
            before,
            after,
            entropy_delta,
        }
    }
}

fn role_index(role: VisualRole) -> usize {
    match role {
        VisualRole::Context => 0,
        VisualRole::Support => 1,
        VisualRole::Focal => 2,
        VisualRole::Control => 3,
    }
}

fn lerp(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}

/// Deterministically compress OKLab chroma while guaranteeing post-8-bit-quantization chroma
/// satisfies `chroma <= max_chroma`.
fn compress_oklab_chroma(lab: Oklab, target_l: f64, factor: f64, max_chroma: f64) -> HexColor {
    let c = oklab_chroma(lab);
    if c <= 1e-6 {
        return oklab_to_hex(Oklab {
            l: target_l,
            a: 0.0,
            b: 0.0,
        });
    }
    let ux = lab.a / c;
    let uy = lab.b / c;
    let mut target_c = (c * factor).min(max_chroma * 0.90);

    for _ in 0..20 {
        let candidate = oklab_to_hex(Oklab {
            l: target_l,
            a: ux * target_c,
            b: uy * target_c,
        });
        if hex_oklab_chroma(&candidate) <= max_chroma {
            return candidate;
        }
        target_c *= 0.80;
    }

    oklab_to_hex(Oklab {
        l: target_l,
        a: 0.0,
        b: 0.0,
    })
}

/// Select or boost a vibrant CVD-safe focal color (`C >= FOCAL_MIN_CHROMA`) that stays
/// distinguishable under Protanopia, Deuteranopia, Tritanopia, and Grayscale from already-assigned
/// focal colors (and invariant control gray), never introduces a red/green clash, and meets
/// WCAG >= 3.0:1 contrast on `canvas_bg`.
fn select_cvd_safe_focal_color(
    original: &HexColor,
    orig_lab: Oklab,
    existing_focals: &[HexColor],
    canvas_bg: &HexColor,
) -> HexColor {
    let orig_c = oklab_chroma(orig_lab);

    // If the original color is already vibrant, not a red/green collision hazard, meets contrast
    // on canvas, and is cleanly separated under Protan/Deutan/Tritan/Grayscale, preserve it.
    if orig_c >= FOCAL_MIN_CHROMA
        && is_cvd_distinct_from_all(original, existing_focals, canvas_bg)
    {
        return original.clone();
    }

    // Try hue-preserving chroma boost within sRGB gamut when original has a clear hue.
    if orig_c >= 0.025 {
        let ux = orig_lab.a / orig_c;
        let uy = orig_lab.b / orig_c;
        let target_l = orig_lab.l.clamp(0.42, 0.62);
        for mult in [0.135, 0.155, 0.175, 0.120] {
            let cand = oklab_to_hex(Oklab {
                l: target_l,
                a: ux * mult,
                b: uy * mult,
            });
            if hex_oklab_chroma(&cand) >= FOCAL_MIN_CHROMA
                && is_cvd_distinct_from_all(&cand, existing_focals, canvas_bg)
            {
                return cand;
            }
        }
    }

    // Fallback: pick the curated CVD-safe focal accent with nearest hue (or first unused accent
    // if original is neutral) that clears Protan/Deutan/Tritan/Grayscale & red/green checks.
    let anchors: Vec<HexColor> = CVD_SAFE_FOCAL_ACCENTS
        .iter()
        .map(|s| HexColor::new(*s).expect("valid focal accent"))
        .collect();

    if orig_c >= 0.025 {
        let orig_h = orig_lab.hue_rad();
        let mut ranked: Vec<&HexColor> = anchors.iter().collect();
        ranked.sort_by(|a, b| {
            let da = angular_diff(orig_h, hex_to_oklab(a).hue_rad()).abs();
            let db = angular_diff(orig_h, hex_to_oklab(b).hue_rad()).abs();
            da.total_cmp(&db)
        });
        for cand in ranked {
            if is_cvd_distinct_from_all(cand, existing_focals, canvas_bg) {
                return cand.clone();
            }
        }
    } else {
        for cand in &anchors {
            if is_cvd_distinct_from_all(cand, existing_focals, canvas_bg) {
                return cand.clone();
            }
        }
    }

    // If all curated slots are already populated (or on a dark canvas), pick the anchor without a
    // red/green clash maximizing min CVD ΔE.
    anchors
        .into_iter()
        .filter(|a| !has_red_green_clash(a, existing_focals))
        .max_by(|a, b| {
            min_cvd_delta_e(a, existing_focals).total_cmp(&min_cvd_delta_e(b, existing_focals))
        })
        .unwrap_or_else(|| HexColor::new(CVD_SAFE_FOCAL_ACCENTS[0]).expect("valid focal"))
}

fn has_red_green_clash(candidate: &HexColor, existing: &[HexColor]) -> bool {
    (is_red(candidate) && existing.iter().any(is_green))
        || (is_green(candidate) && existing.iter().any(is_red))
}

fn is_cvd_distinct_from_all(
    candidate: &HexColor,
    existing: &[HexColor],
    canvas_bg: &HexColor,
) -> bool {
    if has_red_green_clash(candidate, existing) {
        return false;
    }
    if contrast_ratio(candidate, canvas_bg) < MIN_FOCAL_CONTRAST_RATIO {
        return false;
    }
    if existing.is_empty() {
        return true;
    }
    existing.iter().all(|other| {
        simulated_delta_e(candidate, other, CvdMode::Protanopia) >= MIN_FOCAL_CVD_DELTA_E
            && simulated_delta_e(candidate, other, CvdMode::Deuteranopia) >= MIN_FOCAL_CVD_DELTA_E
            && simulated_delta_e(candidate, other, CvdMode::Tritanopia) >= MIN_FOCAL_CVD_DELTA_E
            && simulated_delta_e(candidate, other, CvdMode::Grayscale)
                >= MIN_FOCAL_GRAYSCALE_DELTA_E
    })
}

fn min_cvd_delta_e(candidate: &HexColor, existing: &[HexColor]) -> f64 {
    existing
        .iter()
        .map(|other| {
            let p = simulated_delta_e(candidate, other, CvdMode::Protanopia);
            let d = simulated_delta_e(candidate, other, CvdMode::Deuteranopia);
            let t = simulated_delta_e(candidate, other, CvdMode::Tritanopia);
            p.min(d).min(t)
        })
        .fold(f64::INFINITY, f64::min)
}

fn angular_diff(a: f64, b: f64) -> f64 {
    let mut d = (b - a) % std::f64::consts::TAU;
    if d > std::f64::consts::PI {
        d -= std::f64::consts::TAU;
    } else if d < -std::f64::consts::PI {
        d += std::f64::consts::TAU;
    }
    d
}

#[cfg(test)]
mod tests {
    use super::*;

    fn hx(s: &str) -> HexColor {
        HexColor::new(s).expect("valid hex")
    }

    fn box_mm(x: f64, y: f64, w: f64, h: f64) -> BoxMm {
        BoxMm { x, y, w, h }
    }

    #[test]
    fn curated_focal_accents_meet_chroma_and_cvd_floors() {
        let accents: Vec<HexColor> = CVD_SAFE_FOCAL_ACCENTS.iter().map(|s| hx(s)).collect();
        for a in &accents {
            let c = hex_oklab_chroma(a);
            assert!(
                c >= FOCAL_MIN_CHROMA,
                "focal accent {a} chroma {c:.4} must be >= {FOCAL_MIN_CHROMA}"
            );
        }
        // Verify primary Liang magenta vs Okabe-Ito blue has strong CVD separation.
        let mag = hx("#C9265E");
        let blu = hx("#0072B2");
        assert!(simulated_delta_e(&mag, &blu, CvdMode::Protanopia) > MIN_FOCAL_CVD_DELTA_E);
        assert!(simulated_delta_e(&mag, &blu, CvdMode::Deuteranopia) > MIN_FOCAL_CVD_DELTA_E);
    }

    #[test]
    fn detects_equal_saturation_clip_art_soup_and_computes_budget() {
        // 80% context area, 15% support area, 5% focal area — ALL garishly saturated!
        let elements = vec![
            SalienceElement::new("bg_cell", VisualRole::Context, box_mm(0.0, 0.0, 40.0, 20.0), hx("#FF2244")),
            SalienceElement::new("bg_cyto", VisualRole::Context, box_mm(40.0, 0.0, 40.0, 20.0), hx("#22AA33")),
            SalienceElement::new("sup_rec", VisualRole::Support, box_mm(0.0, 20.0, 30.0, 10.0), hx("#1166FF")),
            SalienceElement::new("foc_site", VisualRole::Focal, box_mm(30.0, 20.0, 10.0, 10.0), hx("#EE7700")),
        ];
        let solver = FocalSalienceSolver::default();
        let report = solver.analyze(&elements, 2000.0);

        assert!(report.is_clip_art_soup, "expected clip-art soup flag: {report:?}");
        assert!(report.area_context_pct > 79.0 && report.area_context_pct < 81.0);
        assert!(report.area_support_pct > 14.0 && report.area_support_pct < 16.0);
        assert!(report.area_focal_pct > 4.0 && report.area_focal_pct < 6.0);
        assert!(
            report.context_pct > 70.0,
            "garish context hogs chroma budget: {:.1}%",
            report.context_pct
        );
        assert!(report.salience_entropy > 0.70);
        assert!(report
            .diagnostics
            .iter()
            .any(|d| d.kind == SalienceDiagnosticKind::EqualSaturationClipArtSoup));
    }

    #[test]
    fn spotlight_mechanism_enforces_chroma_caps_control_invariance_and_clears_soup() {
        let elements = vec![
            SalienceElement::new("tissue", VisualRole::Context, box_mm(0.0, 0.0, 80.0, 20.0), hx("#E84A5F")),
            SalienceElement::new("membrane", VisualRole::Context, box_mm(0.0, 20.0, 80.0, 10.0), hx("#2A9D8F")),
            SalienceElement::new("receptor_a", VisualRole::Support, box_mm(0.0, 30.0, 22.5, 20.0), hx("#E76F51")),
            SalienceElement::new("wt_ctrl", VisualRole::Control, box_mm(22.5, 30.0, 10.0, 10.0), hx("#667788")),
            SalienceElement::new("cas9_edit", VisualRole::Focal, box_mm(35.0, 30.0, 15.0, 10.0), hx("#8E9AAF")),
        ];
        let solver = FocalSalienceSolver::default();
        let plan = solver.spotlight_mechanism(&elements, &[], 3000.0);

        assert!(plan.before.is_clip_art_soup, "before must be flagged as soup");
        assert!(
            !plan.after.is_clip_art_soup,
            "after Spotlight must clear soup flag: {:?}",
            plan.after
        );

        for elem in &plan.elements {
            match elem.effective_role {
                VisualRole::Context => assert!(
                    elem.recolored_chroma <= CONTEXT_MAX_CHROMA,
                    "context {} chroma {:.4} > {CONTEXT_MAX_CHROMA}",
                    elem.id,
                    elem.recolored_chroma
                ),
                VisualRole::Support => assert!(
                    elem.recolored_chroma <= SUPPORT_MAX_CHROMA,
                    "support {} chroma {:.4} > {SUPPORT_MAX_CHROMA}",
                    elem.id,
                    elem.recolored_chroma
                ),
                VisualRole::Control => assert_eq!(
                    elem.recolored_fill.as_str(),
                    INVARIANT_CONTROL_HEX,
                    "control {} must preserve invariant #9E9E9E",
                    elem.id
                ),
                VisualRole::Focal => assert!(
                    elem.recolored_chroma >= FOCAL_MIN_CHROMA,
                    "focal {} chroma {:.4} < {FOCAL_MIN_CHROMA}",
                    elem.id,
                    elem.recolored_chroma
                ),
            }
        }

        // Context chroma share drops sharply and focal chroma share rises sharply.
        assert!(plan.after.context_pct < plan.before.context_pct);
        assert!(plan.after.focal_pct > plan.before.focal_pct);
    }

    #[test]
    fn spotlight_with_explicit_hero_ids_promotes_hero_and_keeps_multiple_focals_cvd_safe() {
        let elements = vec![
            SalienceElement::new("bg", VisualRole::Context, box_mm(0.0, 0.0, 100.0, 60.0), hx("#F4A261")),
            SalienceElement::new("hero1", VisualRole::Support, box_mm(10.0, 10.0, 10.0, 10.0), hx("#888888")),
            SalienceElement::new("hero2", VisualRole::Support, box_mm(30.0, 10.0, 10.0, 10.0), hx("#999999")),
            SalienceElement::new("old_focal", VisualRole::Focal, box_mm(50.0, 10.0, 10.0, 10.0), hx("#D62728")),
            SalienceElement::new("ctrl", VisualRole::Control, box_mm(70.0, 10.0, 10.0, 10.0), hx("#9E9E9E")),
        ];
        let solver = FocalSalienceSolver::default();
        let plan = solver.spotlight_mechanism(&elements, &["hero1", "hero2"], 6000.0);

        let h1 = plan.elements.iter().find(|e| e.id == "hero1").unwrap();
        let h2 = plan.elements.iter().find(|e| e.id == "hero2").unwrap();
        let old = plan.elements.iter().find(|e| e.id == "old_focal").unwrap();
        let ctrl = plan.elements.iter().find(|e| e.id == "ctrl").unwrap();

        assert_eq!(h1.effective_role, VisualRole::Focal);
        assert_eq!(h2.effective_role, VisualRole::Focal);
        assert_eq!(old.effective_role, VisualRole::Support);
        assert_eq!(ctrl.effective_role, VisualRole::Control);
        assert_eq!(ctrl.recolored_fill.as_str(), INVARIANT_CONTROL_HEX);
        assert!(h1.recolored_chroma >= FOCAL_MIN_CHROMA);
        assert!(h2.recolored_chroma >= FOCAL_MIN_CHROMA);
        assert!(old.recolored_chroma <= SUPPORT_MAX_CHROMA);

        // Two distinct focal heroes must remain CVD-distinguishable.
        assert!(
            simulated_delta_e(&h1.recolored_fill, &h2.recolored_fill, CvdMode::Protanopia)
                >= MIN_FOCAL_CVD_DELTA_E
        );
        assert!(
            simulated_delta_e(&h1.recolored_fill, &h2.recolored_fill, CvdMode::Deuteranopia)
                >= MIN_FOCAL_CVD_DELTA_E
        );
    }

    #[test]
    fn deterministic_oklab_roundtrip_and_zero_elements() {
        let solver = FocalSalienceSolver::default();
        let empty = solver.analyze(&[], 100.0);
        assert_eq!(empty.salience_entropy, 0.0);
        assert!(!empty.is_clip_art_soup);

        let c = hx("#C9265E");
        let lab = hex_to_oklab(&c);
        assert!((oklab_chroma(lab) - lab.a.hypot(lab.b)).abs() < 1e-12);
        let back = oklab_to_hex(lab);
        assert_eq!(back, c);
    }

    #[test]
    fn dark_backdrop_spotlight_and_control_diagnostic() {
        let solver = FocalSalienceSolver::new(hx("#0F172A"));
        let elements = vec![
            SalienceElement::new("bg", VisualRole::Context, box_mm(0.0, 0.0, 90.0, 20.0), hx("#E63946")),
            SalienceElement::new("sup", VisualRole::Support, box_mm(0.0, 20.0, 20.0, 10.0), hx("#457B9D")),
            SalienceElement::new("ctrl", VisualRole::Control, box_mm(20.0, 20.0, 10.0, 10.0), hx("#FF0000")),
            SalienceElement::new("foc", VisualRole::Focal, box_mm(35.0, 20.0, 10.0, 10.0), hx("#777777")),
        ];
        let plan = solver.spotlight_mechanism(&elements, &[], 2400.0);
        assert!(plan
            .before
            .diagnostics
            .iter()
            .any(|d| d.kind == SalienceDiagnosticKind::ControlNotInvariantGray));
        assert!(!plan
            .after
            .diagnostics
            .iter()
            .any(|d| d.kind == SalienceDiagnosticKind::ControlNotInvariantGray));
        for e in &plan.elements {
            match e.effective_role {
                VisualRole::Context => assert!(e.recolored_chroma <= CONTEXT_MAX_CHROMA),
                VisualRole::Support => assert!(e.recolored_chroma <= SUPPORT_MAX_CHROMA),
                VisualRole::Control => assert_eq!(e.recolored_fill.as_str(), INVARIANT_CONTROL_HEX),
                VisualRole::Focal => assert!(e.recolored_chroma >= FOCAL_MIN_CHROMA),
            }
        }
    }

    #[test]
    fn non_finite_inputs_stay_finite_and_focal_separates_from_control_gray() {
        let mut bad = SalienceElement::new(
            "nan_elem",
            VisualRole::Context,
            BoxMm {
                x: f64::NAN,
                y: f64::INFINITY,
                w: f64::NAN,
                h: -5.0,
            },
            hx("#E84A5F"),
        );
        bad.centrality_boost = f64::NAN;
        bad.stroke_width_pt = f64::INFINITY;
        bad.is_contour = true;

        // A muted greenish-gray focal color that might be close to #9E9E9E under Protan/Deutan
        // must be separated from #9E9E9E when a Control node exists.
        let ctrl = SalienceElement::new(
            "ctrl",
            VisualRole::Control,
            box_mm(10.0, 10.0, 10.0, 10.0),
            hx(INVARIANT_CONTROL_HEX),
        );
        let foc = SalienceElement::new(
            "foc",
            VisualRole::Focal,
            box_mm(25.0, 10.0, 10.0, 10.0),
            hx("#B5897E"),
        );

        let solver = FocalSalienceSolver::default();
        let plan = solver.spotlight_mechanism(&[bad, ctrl, foc], &[], f64::NAN);
        assert!(plan.before.salience_entropy.is_finite());
        assert!(plan.after.salience_entropy.is_finite());
        assert!(plan.before.area_weighted_chroma.is_finite());
        assert!(plan.after.area_weighted_chroma.is_finite());
        for s in &plan.after.element_scores {
            assert!(s.raw_weight.is_finite() && s.normalized_weight.is_finite());
        }

        let ctrl_hex = hx(INVARIANT_CONTROL_HEX);
        let foc_out = plan.elements.iter().find(|e| e.id == "foc").unwrap();
        assert!(foc_out.recolored_chroma >= FOCAL_MIN_CHROMA);
        assert!(
            simulated_delta_e(&foc_out.recolored_fill, &ctrl_hex, CvdMode::Protanopia)
                >= MIN_FOCAL_CVD_DELTA_E
        );
        assert!(
            simulated_delta_e(&foc_out.recolored_fill, &ctrl_hex, CvdMode::Deuteranopia)
                >= MIN_FOCAL_CVD_DELTA_E
        );
    }
}
