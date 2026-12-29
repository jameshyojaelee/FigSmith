//! Declarative scientific animation timelines (`FigSmithDocV1.motion`) for FigSmith Motion Studio.
//!
//! Pure Rust, deterministic, zero C FFI; builds for native targets and `wasm32-unknown-unknown`.
//! Existing static `.figsmith` documents omit `"motion"` completely and remain byte-identical.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::auditor::generate_credits;
use crate::canon::has_max_dp;
use crate::error::Failure;
use crate::schema::{nullable, FigSmithDocV1, Id, SceneNode, SceneTree, MAX_ABS_MM};

/// Maximum beats in one motion timeline.
pub const MAX_MOTION_BEATS: usize = 128;
/// Maximum node tracks in one motion timeline.
pub const MAX_MOTION_TRACKS: usize = 4_096;
/// Maximum total actions across all node tracks.
pub const MAX_MOTION_ACTIONS: usize = 16_384;
/// Minimum timeline duration in seconds.
pub const MIN_MOTION_DURATION_S: f64 = 1.0;
/// Maximum timeline duration in seconds.
pub const MAX_MOTION_DURATION_S: f64 = 120.0;

/// Closed set of FigSmith Motion Studio output format presets.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum MotionPreset {
    #[serde(rename = "tweet-16x9")]
    Tweet16x9,
    #[serde(rename = "social-square-1x1")]
    SocialSquare1x1,
    #[serde(rename = "reel-9x16")]
    Reel9x16,
    #[serde(rename = "journal-abstract-16x9")]
    JournalAbstract16x9,
    #[serde(rename = "talk-slide-16x9")]
    TalkSlide16x9,
}

/// Studio presentation backdrop behind the figure during playback and video export.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum MotionBackdrop {
    #[serde(rename = "paper")]
    Paper,
    #[serde(rename = "obsidian")]
    Obsidian,
    #[serde(rename = "warm-desk")]
    WarmDesk,
}

/// Analytical easing curves shared across Rust validation and Web Studio evaluation.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MotionEasing {
    Linear,
    EaseOut,
    EaseInOut,
    Spring,
}

/// Clamp normalized progress `u` cleanly to `[0.0, 1.0]` (non-finite inputs map to `0.0`).
pub fn clamp01(u: f64) -> f64 {
    if !u.is_finite() || u <= 0.0 {
        0.0
    } else if u >= 1.0 {
        1.0
    } else {
        u
    }
}

/// Closed-form C1-settled underdamped harmonic spring (`zeta = 0.72, omega = 11.5`).
///
/// Guarantees exact `f(0) == 0.0`, `f(1) == 1.0`, and zero endpoint slope `f'(1^-) == 0.0`
/// via quadratic tail windowing `(1 - u)^2` on the residual, eliminating velocity kinks at `u = 1`.
/// Non-finite inputs return `0.0`.
pub fn spring_easing(u: f64) -> f64 {
    if !u.is_finite() || u <= 0.0 {
        return 0.0;
    }
    if u >= 1.0 {
        return 1.0;
    }
    const SPRING_ZETA: f64 = 0.72;
    const SPRING_OMEGA: f64 = 11.5;
    let sqrt_term = (1.0 - SPRING_ZETA * SPRING_ZETA).sqrt();
    let omega_d = SPRING_OMEGA * sqrt_term;
    let sin_coeff = SPRING_ZETA / sqrt_term;
    let decay = (-SPRING_ZETA * SPRING_OMEGA * u).exp();
    let angle = omega_d * u;
    let residual = -decay * (angle.cos() + sin_coeff * angle.sin());
    let tail = 1.0 - u;
    1.0 + tail * tail * residual
}

impl MotionEasing {
    /// Evaluate the easing curve at normalized time `u` (spatial channels may overshoot slightly
    /// under [`MotionEasing::Spring`]).
    pub fn eval(self, u: f64) -> f64 {
        let t = clamp01(u);
        match self {
            MotionEasing::Linear => t,
            MotionEasing::EaseOut => {
                let inv = 1.0 - t;
                1.0 - inv * inv * inv
            }
            MotionEasing::EaseInOut => t * t * (3.0 - 2.0 * t),
            MotionEasing::Spring => spring_easing(t),
        }
    }

    /// Evaluate a strictly monotonic `[0.0, 1.0]` progress curve for non-overshooting channels
    /// (`caption_type`, membrane/DNA `draw_connector`, `clip_reveal`, `reveal`, `fade_in`/`fade_out`).
    ///
    /// Maps [`MotionEasing::Spring`] to monotonic cubic `EaseOut` so progress never prematurely
    /// saturates at `u ~= 0.305` or regresses backward near `u ~= 0.781`.
    pub fn eval_monotonic(self, u: f64) -> f64 {
        let t = clamp01(u);
        match self {
            MotionEasing::Linear => t,
            MotionEasing::EaseOut | MotionEasing::Spring => {
                let inv = 1.0 - t;
                (1.0 - inv * inv * inv).clamp(0.0, 1.0)
            }
            MotionEasing::EaseInOut => (t * t * (3.0 - 2.0 * t)).clamp(0.0, 1.0),
        }
    }
}

/// Evaluate quadratic Bézier normal bulge `4 * p * (1 - p) * arc_mm` for `move_to`.
///
/// Uses [`MotionEasing::eval_monotonic`] so `p` stays strictly in `[0.0, 1.0]` and `4 p (1 - p)`
/// stays strictly non-negative across `(0, 1)`, guaranteeing `spring(u)` overshoot never inverts
/// the sign of `arc_mm` or collapses early.
pub fn eval_arc_bulge(easing: MotionEasing, u: f64, arc_mm: f64) -> f64 {
    if !arc_mm.is_finite() || !u.is_finite() {
        return 0.0;
    }
    let p = easing.eval_monotonic(u);
    4.0 * p * (1.0 - p) * arc_mm
}

/// Evaluate channel-appropriate eased progress for `action` at timeline timestamp `t_s`.
///
/// Monotonic channels (`reveal`, `clip_reveal`, `fade_in`, `fade_out`, `draw_connector`,
/// `caption_type`, `focus_spotlight`, `pulse_highlight`, `style_toggle`, `camera_move`) use
/// [`MotionEasing::eval_monotonic`]; spatial channels (`scale_pop`, `slide_in`, `move_to`) use
/// [`MotionEasing::eval`].
pub fn eval_action_progress(action: &MotionAction, t_s: f64) -> f64 {
    let start = action.start_s();
    let dur = action.duration_s();
    if !t_s.is_finite() || !start.is_finite() || !dur.is_finite() || dur <= 0.0 {
        return 0.0;
    }
    let u = (t_s - start) / dur;
    match action {
        MotionAction::ScalePop { .. }
        | MotionAction::SlideIn { .. }
        | MotionAction::MoveTo { .. } => action.easing().eval(u),
        _ => action.easing().eval_monotonic(u),
    }
}

/// Compute a safe per-child stagger step (in seconds) clamped so all `child_count` children
/// complete within `[0, total_duration_s]` and trailing children are never stuck at `opacity = 0`.
pub fn effective_stagger_s(
    start_s: f64,
    action_duration_s: f64,
    total_duration_s: f64,
    child_count: usize,
    requested_stagger_s: f64,
) -> f64 {
    if child_count <= 1
        || !start_s.is_finite()
        || !action_duration_s.is_finite()
        || !total_duration_s.is_finite()
        || !requested_stagger_s.is_finite()
        || requested_stagger_s <= 0.0
    {
        return 0.0;
    }
    let available = (total_duration_s - start_s - action_duration_s).max(0.0);
    let max_step = available / (child_count - 1) as f64;
    requested_stagger_s.min(max_step)
}

/// Supported presentation rendering style targets for `style_toggle`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MotionStyleTarget {
    Editorial,
    Studio,
}

/// Axis-aligned wipe direction for `clip_reveal`.
#[derive(
    Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Default, Serialize, Deserialize,
)]
#[serde(rename_all = "snake_case")]
pub enum ClipRevealDirection {
    #[default]
    LeftToRight,
    RightToLeft,
    BottomToTop,
    TopToBottom,
}

/// Maximum absolute translation or Bézier arc bulge in millimetres for `move_to`.
pub const MAX_MOVE_TO_MM: f64 = 500.0;
/// Maximum per-target stagger step in seconds.
pub const MAX_STAGGER_S: f64 = 30.0;

/// Immutable specification for one [`MotionPreset`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionPresetSpec {
    pub preset: MotionPreset,
    pub label: String,
    pub width_px: u32,
    pub height_px: u32,
    pub fps: u32,
    pub default_duration_s: f64,
    pub default_backdrop: MotionBackdrop,
    /// `[top, right, bottom, left]` safe margins in output pixels.
    pub safe_margins_px: [u32; 4],
}

impl MotionPreset {
    /// All 5 immutable V1 motion presets in canonical presentation order.
    pub const ALL: [MotionPreset; 5] = [
        MotionPreset::Tweet16x9,
        MotionPreset::SocialSquare1x1,
        MotionPreset::Reel9x16,
        MotionPreset::JournalAbstract16x9,
        MotionPreset::TalkSlide16x9,
    ];

    /// Immutable specification for this preset.
    pub fn spec(self) -> MotionPresetSpec {
        match self {
            MotionPreset::Tweet16x9 => MotionPresetSpec {
                preset: self,
                label: "Paper Tweet Thread 16:9".to_owned(),
                width_px: 1920,
                height_px: 1080,
                fps: 30,
                default_duration_s: 15.0,
                default_backdrop: MotionBackdrop::Obsidian,
                safe_margins_px: [64, 96, 108, 96],
            },
            MotionPreset::SocialSquare1x1 => MotionPresetSpec {
                preset: self,
                label: "Square 1:1".to_owned(),
                width_px: 1080,
                height_px: 1080,
                fps: 30,
                default_duration_s: 15.0,
                default_backdrop: MotionBackdrop::Obsidian,
                safe_margins_px: [72, 72, 108, 72],
            },
            MotionPreset::Reel9x16 => MotionPresetSpec {
                preset: self,
                label: "Vertical Reel 9:16".to_owned(),
                width_px: 1080,
                height_px: 1920,
                fps: 30,
                default_duration_s: 20.0,
                default_backdrop: MotionBackdrop::Obsidian,
                safe_margins_px: [180, 144, 320, 72],
            },
            MotionPreset::JournalAbstract16x9 => MotionPresetSpec {
                preset: self,
                label: "Journal Video Abstract".to_owned(),
                width_px: 1920,
                height_px: 1080,
                fps: 30,
                default_duration_s: 30.0,
                default_backdrop: MotionBackdrop::Paper,
                safe_margins_px: [108, 192, 108, 192],
            },
            MotionPreset::TalkSlide16x9 => MotionPresetSpec {
                preset: self,
                label: "Talk Slide Walkthrough".to_owned(),
                width_px: 1920,
                height_px: 1080,
                fps: 30,
                default_duration_s: 20.0,
                default_backdrop: MotionBackdrop::Obsidian,
                safe_margins_px: [54, 96, 54, 96],
            },
        }
    }
}

/// Return all 5 immutable V1 motion preset specifications.
pub fn motion_preset_registry() -> Vec<MotionPresetSpec> {
    MotionPreset::ALL.iter().map(|p| p.spec()).collect()
}

/// Optional manuscript title and DOI rendered in the safe-area footer / credit slate.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionCitation {
    #[serde(deserialize_with = "nullable")]
    pub title: Option<String>,
    #[serde(deserialize_with = "nullable")]
    pub doi: Option<String>,
}

/// Focus spotlight highlighting specific nodes while dimming surroundings.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionSpotlight {
    pub node_ids: Vec<Id>,
    /// Dim opacity for non-focused nodes (`0.1..=1.0`).
    pub dim_opacity: f64,
}

/// Narrative beat defining a time window, caption, optional camera stop and spotlight.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionBeat {
    pub id: Id,
    pub title: String,
    pub caption: String,
    pub start_s: f64,
    pub end_s: f64,
    /// `[centerXmm, centerYmm, zoom]` where `zoom` is in `1.0..=8.0`.
    #[serde(deserialize_with = "nullable")]
    pub camera: Option<[f64; 3]>,
    #[serde(deserialize_with = "nullable")]
    pub spotlight: Option<MotionSpotlight>,
}

/// Closed, internally tagged declarative motion action union (`kind` discriminator).
///
/// Timing fields (`startS`, `durationS`, `easing`) are inlined per variant so `deny_unknown_fields`
/// works strictly without `serde(flatten)`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "snake_case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum MotionAction {
    Reveal {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
    },
    FadeIn {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stagger_s: Option<f64>,
    },
    FadeOut {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        to_opacity: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        scale_end: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        hold_end: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stagger_s: Option<f64>,
    },
    MoveTo {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        dx_mm: f64,
        dy_mm: f64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        from_dx_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        from_dy_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        arc_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        hold_end: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stagger_s: Option<f64>,
    },
    ClipReveal {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        direction: Option<ClipRevealDirection>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stagger_s: Option<f64>,
    },
    DrawConnector {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
    },
    ScalePop {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        from_scale: f64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stagger_s: Option<f64>,
    },
    SlideIn {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        offset_mm: [f64; 2],
    },
    PulseHighlight {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        strength: f64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stagger_s: Option<f64>,
    },
    FocusSpotlight {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        dim_opacity: f64,
    },
    StyleToggle {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        to: MotionStyleTarget,
    },
    CaptionType {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        beat_id: Id,
    },
    CameraMove {
        start_s: f64,
        duration_s: f64,
        easing: MotionEasing,
        camera: [f64; 3],
    },
}

impl MotionAction {
    pub const fn kind_name(&self) -> &'static str {
        match self {
            MotionAction::Reveal { .. } => "reveal",
            MotionAction::FadeIn { .. } => "fade_in",
            MotionAction::FadeOut { .. } => "fade_out",
            MotionAction::MoveTo { .. } => "move_to",
            MotionAction::ClipReveal { .. } => "clip_reveal",
            MotionAction::DrawConnector { .. } => "draw_connector",
            MotionAction::ScalePop { .. } => "scale_pop",
            MotionAction::SlideIn { .. } => "slide_in",
            MotionAction::PulseHighlight { .. } => "pulse_highlight",
            MotionAction::FocusSpotlight { .. } => "focus_spotlight",
            MotionAction::StyleToggle { .. } => "style_toggle",
            MotionAction::CaptionType { .. } => "caption_type",
            MotionAction::CameraMove { .. } => "camera_move",
        }
    }

    pub const fn start_s(&self) -> f64 {
        match *self {
            MotionAction::Reveal { start_s, .. }
            | MotionAction::FadeIn { start_s, .. }
            | MotionAction::FadeOut { start_s, .. }
            | MotionAction::MoveTo { start_s, .. }
            | MotionAction::ClipReveal { start_s, .. }
            | MotionAction::DrawConnector { start_s, .. }
            | MotionAction::ScalePop { start_s, .. }
            | MotionAction::SlideIn { start_s, .. }
            | MotionAction::PulseHighlight { start_s, .. }
            | MotionAction::FocusSpotlight { start_s, .. }
            | MotionAction::StyleToggle { start_s, .. }
            | MotionAction::CaptionType { start_s, .. }
            | MotionAction::CameraMove { start_s, .. } => start_s,
        }
    }

    pub fn set_start_s(&mut self, next: f64) {
        match self {
            MotionAction::Reveal { start_s, .. }
            | MotionAction::FadeIn { start_s, .. }
            | MotionAction::FadeOut { start_s, .. }
            | MotionAction::MoveTo { start_s, .. }
            | MotionAction::ClipReveal { start_s, .. }
            | MotionAction::DrawConnector { start_s, .. }
            | MotionAction::ScalePop { start_s, .. }
            | MotionAction::SlideIn { start_s, .. }
            | MotionAction::PulseHighlight { start_s, .. }
            | MotionAction::FocusSpotlight { start_s, .. }
            | MotionAction::StyleToggle { start_s, .. }
            | MotionAction::CaptionType { start_s, .. }
            | MotionAction::CameraMove { start_s, .. } => *start_s = next,
        }
    }

    pub const fn stagger_s(&self) -> Option<f64> {
        match *self {
            MotionAction::FadeIn { stagger_s, .. }
            | MotionAction::FadeOut { stagger_s, .. }
            | MotionAction::MoveTo { stagger_s, .. }
            | MotionAction::ClipReveal { stagger_s, .. }
            | MotionAction::ScalePop { stagger_s, .. }
            | MotionAction::PulseHighlight { stagger_s, .. } => stagger_s,
            _ => None,
        }
    }

    pub fn clear_stagger_s(&mut self) {
        self.set_stagger_s(None);
    }

    pub fn set_stagger_s(&mut self, next: Option<f64>) {
        match self {
            MotionAction::FadeIn { stagger_s, .. }
            | MotionAction::FadeOut { stagger_s, .. }
            | MotionAction::MoveTo { stagger_s, .. }
            | MotionAction::ClipReveal { stagger_s, .. }
            | MotionAction::ScalePop { stagger_s, .. }
            | MotionAction::PulseHighlight { stagger_s, .. } => *stagger_s = next,
            _ => {}
        }
    }

    pub const fn duration_s(&self) -> f64 {
        match *self {
            MotionAction::Reveal { duration_s, .. }
            | MotionAction::FadeIn { duration_s, .. }
            | MotionAction::FadeOut { duration_s, .. }
            | MotionAction::MoveTo { duration_s, .. }
            | MotionAction::ClipReveal { duration_s, .. }
            | MotionAction::DrawConnector { duration_s, .. }
            | MotionAction::ScalePop { duration_s, .. }
            | MotionAction::SlideIn { duration_s, .. }
            | MotionAction::PulseHighlight { duration_s, .. }
            | MotionAction::FocusSpotlight { duration_s, .. }
            | MotionAction::StyleToggle { duration_s, .. }
            | MotionAction::CaptionType { duration_s, .. }
            | MotionAction::CameraMove { duration_s, .. } => duration_s,
        }
    }

    pub fn end_s(&self) -> f64 {
        self.start_s() + self.duration_s()
    }

    pub const fn easing(&self) -> MotionEasing {
        match *self {
            MotionAction::Reveal { easing, .. }
            | MotionAction::FadeIn { easing, .. }
            | MotionAction::FadeOut { easing, .. }
            | MotionAction::MoveTo { easing, .. }
            | MotionAction::ClipReveal { easing, .. }
            | MotionAction::DrawConnector { easing, .. }
            | MotionAction::ScalePop { easing, .. }
            | MotionAction::SlideIn { easing, .. }
            | MotionAction::PulseHighlight { easing, .. }
            | MotionAction::FocusSpotlight { easing, .. }
            | MotionAction::StyleToggle { easing, .. }
            | MotionAction::CaptionType { easing, .. }
            | MotionAction::CameraMove { easing, .. } => easing,
        }
    }

    /// Logical animation channel for detecting conflicting simultaneous writes.
    const fn channel(&self) -> &'static str {
        match self {
            MotionAction::Reveal { .. } | MotionAction::ClipReveal { .. } => "clip",
            MotionAction::FadeIn { .. } | MotionAction::FadeOut { .. } => "opacity",
            MotionAction::DrawConnector { .. } => "draw",
            MotionAction::ScalePop { .. } => "scale",
            MotionAction::SlideIn { .. } | MotionAction::MoveTo { .. } => "translate",
            MotionAction::PulseHighlight { .. } => "highlight",
            MotionAction::FocusSpotlight { .. } => "spotlight",
            MotionAction::StyleToggle { .. } => "style",
            MotionAction::CaptionType { .. } => "caption",
            MotionAction::CameraMove { .. } => "camera",
        }
    }
}

/// Ordered list of declarative actions attached to one existing scene node.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NodeTrack {
    pub node_id: Id,
    pub actions: Vec<MotionAction>,
}

/// Top-level optional `motion` extension on [`FigSmithDocV1`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Motion {
    /// Always `1`.
    pub version: u8,
    pub preset: MotionPreset,
    /// Total duration in seconds (`1.0..=120.0`).
    pub duration_s: f64,
    pub seamless_loop: bool,
    pub backdrop: MotionBackdrop,
    #[serde(deserialize_with = "nullable")]
    pub citation: Option<MotionCitation>,
    pub beats: Vec<MotionBeat>,
    pub tracks: Vec<NodeTrack>,
}

impl Motion {
    /// Total discrete frame count at the preset's nominal frame rate.
    pub fn frame_count(&self) -> u32 {
        let fps = self.preset.spec().fps as f64;
        (self.duration_s * fps).round().max(0.0) as u32
    }

    /// True if `node_id` is referenced by any track or beat spotlight.
    pub fn references_node(&self, node_id: &Id) -> bool {
        self.tracks.iter().any(|t| &t.node_id == node_id)
            || self.beats.iter().any(|b| {
                b.spotlight
                    .as_ref()
                    .is_some_and(|s| s.node_ids.iter().any(|id| id == node_id))
            })
    }

    /// Return a clone with all references to `doomed` nodes pruned cleanly.
    pub fn without_nodes(&self, doomed: &BTreeSet<Id>) -> Motion {
        let mut next = self.clone();
        next.tracks.retain(|t| !doomed.contains(&t.node_id));
        for beat in &mut next.beats {
            if let Some(sp) = &mut beat.spotlight {
                sp.node_ids.retain(|id| !doomed.contains(id));
                if sp.node_ids.is_empty() {
                    beat.spotlight = None;
                }
            }
        }
        next
    }
}

/// Export-readiness issue severity reported by [`validate_motion`].
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MotionIssueSeverity {
    Error,
    Warning,
}

/// One structural or export-readiness finding from [`validate_motion`].
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionIssue {
    pub severity: MotionIssueSeverity,
    pub code: String,
    pub message: String,
    pub pointer: String,
}

/// Result returned by [`validate_motion`], MCP `validate_motion`, and `figsmith motion validate`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionValidationReport {
    pub valid: bool,
    pub frame_count: u32,
    pub duration_s: f64,
    pub credit_count: usize,
    pub issues: Vec<MotionIssue>,
}

fn check_finite_dp3(p: &str, v: f64) -> Result<(), Failure> {
    if !v.is_finite() || !has_max_dp(v, 3) {
        return Err(Failure::invalid(p));
    }
    Ok(())
}

fn check_finite_dp6(p: &str, v: f64) -> Result<(), Failure> {
    if !v.is_finite() || !has_max_dp(v, 6) {
        return Err(Failure::invalid(p));
    }
    Ok(())
}

fn check_camera(p: &str, cam: [f64; 3]) -> Result<(), Failure> {
    check_finite_dp3(&format!("{p}/0"), cam[0])?;
    check_finite_dp3(&format!("{p}/1"), cam[1])?;
    check_finite_dp6(&format!("{p}/2"), cam[2])?;
    if cam[0].abs() > MAX_ABS_MM || cam[1].abs() > MAX_ABS_MM {
        return Err(Failure::invalid(p));
    }
    if !(1.0..=8.0).contains(&cam[2]) {
        return Err(Failure::invalid(format!("{p}/2")));
    }
    Ok(())
}

/// Basic local DOI syntax check (`10.<4+ digits>/<non-empty-non-whitespace>`), accepting optional
/// `doi:` or `https://doi.org/` prefixes.
pub fn is_valid_doi(raw: &str) -> bool {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return false;
    }
    let body = trimmed
        .strip_prefix("https://doi.org/")
        .or_else(|| trimmed.strip_prefix("http://doi.org/"))
        .or_else(|| trimmed.strip_prefix("doi:"))
        .or_else(|| trimmed.strip_prefix("DOI:"))
        .unwrap_or(trimmed);
    let Some(rest) = body.strip_prefix("10.") else {
        return false;
    };
    let Some((registrant, suffix)) = rest.split_once('/') else {
        return false;
    };
    let prefix_digits = registrant.split('.').next().unwrap_or("");
    prefix_digits.len() >= 4
        && registrant
            .chars()
            .all(|c| c.is_ascii_digit() || c == '.')
        && !suffix.is_empty()
        && !suffix.chars().any(char::is_whitespace)
}

/// Strict structural validation invoked by `schema::validate`.
///
/// Allows empty beats/tracks during interactive authoring while enforcing schema invariants,
/// finite bounded numbers, valid node/beat references, and scientific integrity constraints.
pub fn validate_motion_structural(doc: &FigSmithDocV1, _tree: &SceneTree) -> Result<(), Failure> {
    let Some(m) = &doc.motion else {
        return Ok(());
    };

    if m.version != 1 {
        return Err(Failure::invalid("/motion/version"));
    }
    check_finite_dp6("/motion/durationS", m.duration_s)?;
    if !(MIN_MOTION_DURATION_S..=MAX_MOTION_DURATION_S).contains(&m.duration_s) {
        return Err(Failure::invalid("/motion/durationS"));
    }

    if let Some(cit) = &m.citation {
        if let Some(title) = &cit.title {
            if title.chars().count() > 240 || title.chars().any(char::is_control) {
                return Err(Failure::invalid("/motion/citation/title"));
            }
        }
        if let Some(doi) = &cit.doi {
            if doi.chars().count() > 255 || doi.chars().any(char::is_control) {
                return Err(Failure::invalid("/motion/citation/doi"));
            }
        }
    }

    if m.beats.len() > MAX_MOTION_BEATS {
        return Err(Failure::invalid("/motion/beats"));
    }
    let mut beat_ids = BTreeSet::new();
    let mut prev_end: Option<f64> = None;
    for (i, beat) in m.beats.iter().enumerate() {
        let bp = format!("/motion/beats/{i}");
        if !beat_ids.insert(&beat.id) {
            return Err(Failure::invalid(format!("{bp}/id")));
        }
        if beat.title.chars().count() > 80 || beat.title.chars().any(char::is_control) {
            return Err(Failure::invalid(format!("{bp}/title")));
        }
        if beat.caption.chars().count() > 180
            || beat.caption.chars().any(|c| c.is_control() && c != '\n')
        {
            return Err(Failure::invalid(format!("{bp}/caption")));
        }
        check_finite_dp6(&format!("{bp}/startS"), beat.start_s)?;
        check_finite_dp6(&format!("{bp}/endS"), beat.end_s)?;
        if beat.start_s < 0.0 || beat.start_s >= beat.end_s {
            return Err(Failure::invalid(format!("{bp}/startS")));
        }
        if let Some(pe) = prev_end {
            if beat.start_s < pe - 1e-6 {
                return Err(Failure::invalid(format!("{bp}/startS")));
            }
        }
        prev_end = Some(beat.end_s);
        if beat.end_s > m.duration_s + 1e-6 {
            return Err(Failure::invalid(format!("{bp}/endS")));
        }
        if let Some(cam) = beat.camera {
            check_camera(&format!("{bp}/camera"), cam)?;
        }
        if let Some(sp) = &beat.spotlight {
            check_finite_dp6(&format!("{bp}/spotlight/dimOpacity"), sp.dim_opacity)?;
            if !(0.1..=1.0).contains(&sp.dim_opacity) {
                return Err(Failure::invalid(format!("{bp}/spotlight/dimOpacity")));
            }
            if sp.node_ids.is_empty() {
                return Err(Failure::invalid(format!("{bp}/spotlight/nodeIds")));
            }
            let mut seen_sp = BTreeSet::new();
            for (j, nid) in sp.node_ids.iter().enumerate() {
                if !seen_sp.insert(nid) || !doc.nodes.contains_key(nid) {
                    return Err(Failure::invalid(format!("{bp}/spotlight/nodeIds/{j}")));
                }
            }
        }
    }

    if m.tracks.len() > MAX_MOTION_TRACKS {
        return Err(Failure::invalid("/motion/tracks"));
    }
    let mut track_nodes = BTreeSet::new();
    let mut total_actions = 0usize;
    for (i, tr) in m.tracks.iter().enumerate() {
        let tp = format!("/motion/tracks/{i}");
        if !track_nodes.insert(&tr.node_id) {
            return Err(Failure::invalid(format!("{tp}/nodeId")));
        }
        let Some(node) = doc.nodes.get(&tr.node_id) else {
            return Err(Failure::invalid(format!("{tp}/nodeId")));
        };
        if tr.actions.is_empty() {
            return Err(Failure::invalid(format!("{tp}/actions")));
        }
        total_actions = total_actions.saturating_add(tr.actions.len());
        if total_actions > MAX_MOTION_ACTIONS {
            return Err(Failure::invalid(format!("{tp}/actions")));
        }
        for (j, act) in tr.actions.iter().enumerate() {
            let ap = format!("{tp}/actions/{j}");
            let start = act.start_s();
            let dur = act.duration_s();
            check_finite_dp6(&format!("{ap}/startS"), start)?;
            check_finite_dp6(&format!("{ap}/durationS"), dur)?;
            if start < 0.0 {
                return Err(Failure::invalid(format!("{ap}/startS")));
            }
            if dur <= 0.0 || start + dur > m.duration_s + 1e-6 {
                return Err(Failure::invalid(format!("{ap}/durationS")));
            }
            if let Some(stagger) = act.stagger_s() {
                check_finite_dp6(&format!("{ap}/staggerS"), stagger)?;
                if !(0.0..=MAX_STAGGER_S).contains(&stagger) {
                    return Err(Failure::invalid(format!("{ap}/staggerS")));
                }
                if stagger > 0.0 {
                    if let SceneNode::Group(g) = node {
                        if g.children.len() >= 2 {
                            let last_start = start + (g.children.len() - 1) as f64 * stagger;
                            if !last_start.is_finite()
                                || last_start >= m.duration_s - 1e-6
                                || last_start + dur > m.duration_s + 1e-6
                            {
                                return Err(Failure::invalid(format!("{ap}/staggerS")));
                            }
                        }
                    }
                }
            }
            match act {
                MotionAction::DrawConnector { .. } => {
                    if !matches!(
                        node,
                        SceneNode::Connector(_) | SceneNode::Membrane(_) | SceneNode::Dna(_)
                    ) {
                        return Err(Failure::invalid(format!("{ap}/kind")));
                    }
                }
                MotionAction::ScalePop { from_scale, .. } => {
                    if matches!(node, SceneNode::ScaleBar(_)) {
                        return Err(Failure::invalid(format!("{ap}/kind")));
                    }
                    check_finite_dp6(&format!("{ap}/fromScale"), *from_scale)?;
                    if !(0.05..=4.0).contains(from_scale) {
                        return Err(Failure::invalid(format!("{ap}/fromScale")));
                    }
                }
                MotionAction::SlideIn { offset_mm, .. } => {
                    if matches!(node, SceneNode::ScaleBar(_)) {
                        return Err(Failure::invalid(format!("{ap}/kind")));
                    }
                    check_finite_dp3(&format!("{ap}/offsetMm/0"), offset_mm[0])?;
                    check_finite_dp3(&format!("{ap}/offsetMm/1"), offset_mm[1])?;
                    if offset_mm[0].abs() > MAX_ABS_MM || offset_mm[1].abs() > MAX_ABS_MM {
                        return Err(Failure::invalid(format!("{ap}/offsetMm")));
                    }
                }
                MotionAction::MoveTo {
                    dx_mm,
                    dy_mm,
                    from_dx_mm,
                    from_dy_mm,
                    arc_mm,
                    ..
                } => {
                    if matches!(node, SceneNode::ScaleBar(_)) {
                        return Err(Failure::invalid(format!("{ap}/kind")));
                    }
                    check_finite_dp3(&format!("{ap}/dxMm"), *dx_mm)?;
                    if dx_mm.abs() > MAX_MOVE_TO_MM {
                        return Err(Failure::invalid(format!("{ap}/dxMm")));
                    }
                    check_finite_dp3(&format!("{ap}/dyMm"), *dy_mm)?;
                    if dy_mm.abs() > MAX_MOVE_TO_MM {
                        return Err(Failure::invalid(format!("{ap}/dyMm")));
                    }
                    if let Some(v) = from_dx_mm {
                        check_finite_dp3(&format!("{ap}/fromDxMm"), *v)?;
                        if v.abs() > MAX_MOVE_TO_MM {
                            return Err(Failure::invalid(format!("{ap}/fromDxMm")));
                        }
                    }
                    if let Some(v) = from_dy_mm {
                        check_finite_dp3(&format!("{ap}/fromDyMm"), *v)?;
                        if v.abs() > MAX_MOVE_TO_MM {
                            return Err(Failure::invalid(format!("{ap}/fromDyMm")));
                        }
                    }
                    if let Some(v) = arc_mm {
                        check_finite_dp3(&format!("{ap}/arcMm"), *v)?;
                        if v.abs() > MAX_MOVE_TO_MM {
                            return Err(Failure::invalid(format!("{ap}/arcMm")));
                        }
                    }
                }
                MotionAction::FadeOut {
                    to_opacity,
                    scale_end,
                    ..
                } => {
                    if let Some(v) = to_opacity {
                        check_finite_dp6(&format!("{ap}/toOpacity"), *v)?;
                        if !(0.0..=1.0).contains(v) {
                            return Err(Failure::invalid(format!("{ap}/toOpacity")));
                        }
                    }
                    if let Some(v) = scale_end {
                        check_finite_dp6(&format!("{ap}/scaleEnd"), *v)?;
                        if !(0.05..=2.0).contains(v) {
                            return Err(Failure::invalid(format!("{ap}/scaleEnd")));
                        }
                        if matches!(node, SceneNode::ScaleBar(_)) && (*v - 1.0).abs() > 1e-6 {
                            return Err(Failure::invalid(format!("{ap}/scaleEnd")));
                        }
                    }
                }
                MotionAction::PulseHighlight { strength, .. } => {
                    check_finite_dp6(&format!("{ap}/strength"), *strength)?;
                    if !(0.0..=1.0).contains(strength) {
                        return Err(Failure::invalid(format!("{ap}/strength")));
                    }
                }
                MotionAction::FocusSpotlight { dim_opacity, .. } => {
                    check_finite_dp6(&format!("{ap}/dimOpacity"), *dim_opacity)?;
                    if !(0.1..=1.0).contains(dim_opacity) {
                        return Err(Failure::invalid(format!("{ap}/dimOpacity")));
                    }
                }
                MotionAction::CaptionType { beat_id, .. } => {
                    if !beat_ids.contains(beat_id) {
                        return Err(Failure::invalid(format!("{ap}/beatId")));
                    }
                }
                MotionAction::CameraMove { camera, .. } => {
                    check_camera(&format!("{ap}/camera"), *camera)?;
                }
                MotionAction::Reveal { .. }
                | MotionAction::ClipReveal { .. }
                | MotionAction::FadeIn { .. }
                | MotionAction::StyleToggle { .. } => {}
            }
        }
    }

    Ok(())
}

/// Full structural + export-readiness validation for `validate_motion` MCP tool and CLI.
pub fn validate_motion(doc: &FigSmithDocV1) -> MotionValidationReport {
    let credits = generate_credits(doc);
    let credit_count = doc
        .attribution
        .values()
        .filter(|c| !c.spdx.zero_attribution())
        .count();
    let mut issues = Vec::new();

    let Some(m) = &doc.motion else {
        issues.push(MotionIssue {
            severity: MotionIssueSeverity::Error,
            code: "NO_MOTION".to_owned(),
            message: "Document does not define a motion timeline.".to_owned(),
            pointer: "/motion".to_owned(),
        });
        return MotionValidationReport {
            valid: false,
            frame_count: 0,
            duration_s: 0.0,
            credit_count,
            issues,
        };
    };

    let spec = m.preset.spec();
    let safe_duration_s = if m.duration_s.is_finite() {
        m.duration_s
    } else {
        0.0
    };
    let frame_count = if m.duration_s.is_finite() && m.duration_s >= 0.0 {
        m.frame_count()
    } else {
        0
    };
    let min_frame_s = 1.0 / (spec.fps as f64);

    let tree = match SceneTree::build(doc) {
        Ok(t) => t,
        Err(f) => {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Error,
                code: "INVALID_SCENE".to_owned(),
                message: format!("Base scene tree is invalid ({}).", f.code.as_str()),
                pointer: f.pointer,
            });
            return MotionValidationReport {
                valid: false,
                frame_count,
                duration_s: safe_duration_s,
                credit_count,
                issues,
            };
        }
    };

    if let Err(f) = validate_motion_structural(doc, &tree) {
        issues.push(MotionIssue {
            severity: MotionIssueSeverity::Error,
            code: "STRUCTURAL_INVALID".to_owned(),
            message: format!("Structural motion violation ({}).", f.code.as_str()),
            pointer: f.pointer,
        });
    }

    // Explicit non-finite parameter scan across timeline, beats, tracks, and actions so NaN/Inf
    // can never slip past range comparisons in validate_motion.
    let mut check_fin = |val: f64, ptr: String, label: &str| {
        if !val.is_finite() {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Error,
                code: "NON_FINITE_VALUE".to_owned(),
                message: format!("Motion parameter '{label}' must be a finite number."),
                pointer: ptr,
            });
        }
    };
    check_fin(m.duration_s, "/motion/durationS".to_owned(), "durationS");
    for (bi, beat) in m.beats.iter().enumerate() {
        let bp = format!("/motion/beats/{bi}");
        check_fin(beat.start_s, format!("{bp}/startS"), "beat.startS");
        check_fin(beat.end_s, format!("{bp}/endS"), "beat.endS");
        if let Some(cam) = beat.camera {
            for (ci, c) in cam.iter().enumerate() {
                check_fin(*c, format!("{bp}/camera/{ci}"), "beat.camera");
            }
        }
        if let Some(sp) = &beat.spotlight {
            check_fin(
                sp.dim_opacity,
                format!("{bp}/spotlight/dimOpacity"),
                "spotlight.dimOpacity",
            );
        }
    }
    for (ti, tr) in m.tracks.iter().enumerate() {
        let tp = format!("/motion/tracks/{ti}");
        for (ai, act) in tr.actions.iter().enumerate() {
            let ap = format!("{tp}/actions/{ai}");
            check_fin(act.start_s(), format!("{ap}/startS"), "startS");
            check_fin(act.duration_s(), format!("{ap}/durationS"), "durationS");
            if let Some(st) = act.stagger_s() {
                check_fin(st, format!("{ap}/staggerS"), "staggerS");
            }
            match act {
                MotionAction::ScalePop { from_scale, .. } => {
                    check_fin(*from_scale, format!("{ap}/fromScale"), "fromScale");
                }
                MotionAction::SlideIn { offset_mm, .. } => {
                    check_fin(offset_mm[0], format!("{ap}/offsetMm/0"), "offsetMm[0]");
                    check_fin(offset_mm[1], format!("{ap}/offsetMm/1"), "offsetMm[1]");
                }
                MotionAction::MoveTo {
                    dx_mm,
                    dy_mm,
                    from_dx_mm,
                    from_dy_mm,
                    arc_mm,
                    ..
                } => {
                    check_fin(*dx_mm, format!("{ap}/dxMm"), "dxMm");
                    check_fin(*dy_mm, format!("{ap}/dyMm"), "dyMm");
                    if let Some(v) = from_dx_mm {
                        check_fin(*v, format!("{ap}/fromDxMm"), "fromDxMm");
                    }
                    if let Some(v) = from_dy_mm {
                        check_fin(*v, format!("{ap}/fromDyMm"), "fromDyMm");
                    }
                    if let Some(v) = arc_mm {
                        check_fin(*v, format!("{ap}/arcMm"), "arcMm");
                    }
                }
                MotionAction::FadeOut {
                    to_opacity,
                    scale_end,
                    ..
                } => {
                    if let Some(v) = to_opacity {
                        check_fin(*v, format!("{ap}/toOpacity"), "toOpacity");
                    }
                    if let Some(v) = scale_end {
                        check_fin(*v, format!("{ap}/scaleEnd"), "scaleEnd");
                    }
                }
                MotionAction::PulseHighlight { strength, .. } => {
                    check_fin(*strength, format!("{ap}/strength"), "strength");
                }
                MotionAction::FocusSpotlight { dim_opacity, .. } => {
                    check_fin(*dim_opacity, format!("{ap}/dimOpacity"), "dimOpacity");
                }
                MotionAction::CameraMove { camera, .. } => {
                    for (ci, c) in camera.iter().enumerate() {
                        check_fin(*c, format!("{ap}/camera/{ci}"), "camera");
                    }
                }
                MotionAction::Reveal { .. }
                | MotionAction::ClipReveal { .. }
                | MotionAction::FadeIn { .. }
                | MotionAction::DrawConnector { .. }
                | MotionAction::StyleToggle { .. }
                | MotionAction::CaptionType { .. } => {}
            }
        }
    }

    if m.duration_s.is_finite()
        && ((m.duration_s * (spec.fps as f64)) - (frame_count as f64)).abs() > 1e-3
    {
        issues.push(MotionIssue {
            severity: MotionIssueSeverity::Warning,
            code: "NON_INTEGER_FRAMES".to_owned(),
            message: format!(
                "Duration {:.4} s does not align to an exact frame at {} fps.",
                m.duration_s, spec.fps
            ),
            pointer: "/motion/durationS".to_owned(),
        });
    }

    if m.beats.is_empty() && m.tracks.is_empty() {
        issues.push(MotionIssue {
            severity: MotionIssueSeverity::Error,
            code: "EMPTY_TIMELINE".to_owned(),
            message: "Motion timeline has neither narrative beats nor animated node tracks."
                .to_owned(),
            pointer: "/motion".to_owned(),
        });
    }

    // Mandatory attribution credit room check.
    if !credits.text.is_empty() && m.duration_s < 3.0 {
        issues.push(MotionIssue {
            severity: MotionIssueSeverity::Error,
            code: "INSUFFICIENT_CREDIT_DURATION".to_owned(),
            message:
                "Duration must be at least 3.0 s when non-CC0 attribution credits are required."
                    .to_owned(),
            pointer: "/motion/durationS".to_owned(),
        });
    }

    // DOI syntax warning.
    if let Some(cit) = &m.citation {
        if let Some(doi) = &cit.doi {
            if !doi.trim().is_empty() && !is_valid_doi(doi) {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Warning,
                    code: "INVALID_DOI".to_owned(),
                    message: "Citation DOI does not match standard 10.xxxx/... syntax.".to_owned(),
                    pointer: "/motion/citation/doi".to_owned(),
                });
            }
        }
    }

    // Beat overlap, short duration, caption overflow & camera bounds checks.
    let mut beat_intervals: Vec<(f64, f64, usize)> = Vec::with_capacity(m.beats.len());
    for (i, beat) in m.beats.iter().enumerate() {
        let bp = format!("/motion/beats/{i}");
        beat_intervals.push((beat.start_s, beat.end_s, i));
        if beat.end_s - beat.start_s + 1e-9 < min_frame_s {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Error,
                code: "BEAT_TOO_SHORT".to_owned(),
                message: format!("Beat '{}' spans less than 1 frame.", beat.id),
                pointer: format!("{bp}/endS"),
            });
        }
        if beat.caption.lines().count() > 3 || beat.caption.chars().count() > 140 {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Warning,
                code: "CAPTION_LONG".to_owned(),
                message: format!(
                    "Beat '{}' caption may exceed 3 legible lower-third lines.",
                    beat.id
                ),
                pointer: format!("{bp}/caption"),
            });
        }
        if let Some([cx, cy, _zoom]) = beat.camera {
            let bleed = doc.artboard.bleed_mm;
            if cx < -bleed
                || cx > doc.artboard.width_mm + bleed
                || cy < -bleed
                || cy > doc.artboard.height_mm + bleed
            {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Warning,
                    code: "CAMERA_OUT_OF_BOUNDS".to_owned(),
                    message: format!("Beat '{}' camera center lies outside the artboard.", beat.id),
                    pointer: format!("{bp}/camera"),
                });
            }
        }
    }
    beat_intervals.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.total_cmp(&b.1)));
    for pair in beat_intervals.windows(2) {
        if pair[0].1 > pair[1].0 + 1e-6 {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Error,
                code: "OVERLAPPING_BEATS".to_owned(),
                message: "Narrative beats must not overlap in time.".to_owned(),
                pointer: format!("/motion/beats/{}", pair[1].2),
            });
        }
    }

    // Track & action checks (frame span, hidden nodes, same-channel overlaps, global camera/spotlight/style/caption).
    let diag_mm = doc
        .artboard
        .width_mm
        .hypot(doc.artboard.height_mm)
        .max(1.0);
    let bleed = doc.artboard.bleed_mm;
    let mut global_camera_moves: Vec<(f64, f64, String)> = Vec::new();
    let mut global_spotlights: Vec<(f64, f64, String)> = Vec::new();
    let mut caption_types_by_beat: BTreeMap<&Id, Vec<(f64, f64, String)>> = BTreeMap::new();
    let mut all_camera_moves: Vec<(f64, f64, [f64; 3])> = Vec::new();
    // Expanded per-(node, channel) spans & per-node actions so group `staggerS` expansions are
    // checked for duration overflow, cross-track channel collisions, and seamless-loop continuity.
    type ExpandedChannelSpans = BTreeMap<(Id, &'static str), Vec<(f64, f64, String)>>;
    let mut expanded_channel_spans: ExpandedChannelSpans = BTreeMap::new();
    let mut expanded_node_actions: BTreeMap<Id, (usize, Vec<MotionAction>)> = BTreeMap::new();

    for (ti, tr) in m.tracks.iter().enumerate() {
        let tp = format!("/motion/tracks/{ti}");
        if doc.nodes.contains_key(&tr.node_id) && !tree.effective_visible(doc, &tr.node_id) {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Warning,
                code: "HIDDEN_NODE_ANIMATED".to_owned(),
                message: format!("Animated node '{}' is currently hidden.", tr.node_id),
                pointer: format!("{tp}/nodeId"),
            });
        }

        let target_node = doc.nodes.get(&tr.node_id);
        let mut per_channel: BTreeMap<&'static str, Vec<(f64, f64, usize)>> = BTreeMap::new();
        for (ai, act) in tr.actions.iter().enumerate() {
            let ap = format!("{tp}/actions/{ai}");
            if !act.duration_s().is_finite() || act.duration_s() + 1e-9 < min_frame_s {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Error,
                    code: "ACTION_SHORTER_THAN_FRAME".to_owned(),
                    message: format!(
                        "Action '{}' on '{}' spans less than 1 frame.",
                        act.kind_name(),
                        tr.node_id
                    ),
                    pointer: format!("{ap}/durationS"),
                });
            }
            if m.duration_s.is_finite()
                && act.start_s().is_finite()
                && act.duration_s().is_finite()
                && act.end_s() > m.duration_s + 1e-6
            {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Error,
                    code: "ACTION_EXCEEDS_DURATION".to_owned(),
                    message: format!(
                        "Action '{}' on '{}' ends at {:.3}s, exceeding timeline duration {:.3}s.",
                        act.kind_name(),
                        tr.node_id,
                        act.end_s(),
                        m.duration_s
                    ),
                    pointer: format!("{ap}/durationS"),
                });
            }

            // Expand group staggered actions onto direct children for duration, overlap, and loop checks.
            let stagger = act.stagger_s().unwrap_or(0.0);
            if stagger.is_finite() && stagger > 0.0 {
                if let Some(SceneNode::Group(g)) = target_node {
                    if g.children.len() >= 2 {
                        let last_start = act.start_s() + (g.children.len() - 1) as f64 * stagger;
                        let last_end = last_start + act.duration_s();
                        if m.duration_s.is_finite()
                            && (!last_start.is_finite()
                                || last_start >= m.duration_s - 1e-6
                                || last_end > m.duration_s + 1e-6)
                        {
                            issues.push(MotionIssue {
                                severity: MotionIssueSeverity::Error,
                                code: "ACTION_EXCEEDS_DURATION".to_owned(),
                                message: format!(
                                    "Staggered '{}' on group '{}' ({} children, stagger {:.3}s) overflows timeline duration {:.3}s (last child {:.3}s..{:.3}s).",
                                    act.kind_name(),
                                    tr.node_id,
                                    g.children.len(),
                                    stagger,
                                    m.duration_s,
                                    last_start,
                                    last_end
                                ),
                                pointer: format!("{ap}/staggerS"),
                            });
                        }
                        for (ci, child_id) in g.children.iter().enumerate() {
                            let c_start = act.start_s() + (ci as f64) * stagger;
                            let c_end = c_start + act.duration_s();
                            let mut child_act = act.clone();
                            child_act.set_start_s(c_start);
                            child_act.clear_stagger_s();
                            expanded_channel_spans
                                .entry((child_id.clone(), act.channel()))
                                .or_default()
                                .push((c_start, c_end, ap.clone()));
                            expanded_node_actions
                                .entry(child_id.clone())
                                .or_insert_with(|| (ti, Vec::new()))
                                .1
                                .push(child_act);
                        }
                    } else {
                        expanded_channel_spans
                            .entry((tr.node_id.clone(), act.channel()))
                            .or_default()
                            .push((act.start_s(), act.end_s(), ap.clone()));
                        expanded_node_actions
                            .entry(tr.node_id.clone())
                            .or_insert_with(|| (ti, Vec::new()))
                            .1
                            .push(act.clone());
                    }
                } else {
                    expanded_channel_spans
                        .entry((tr.node_id.clone(), act.channel()))
                        .or_default()
                        .push((act.start_s(), act.end_s(), ap.clone()));
                    expanded_node_actions
                        .entry(tr.node_id.clone())
                        .or_insert_with(|| (ti, Vec::new()))
                        .1
                        .push(act.clone());
                }
            } else {
                expanded_channel_spans
                    .entry((tr.node_id.clone(), act.channel()))
                    .or_default()
                    .push((act.start_s(), act.end_s(), ap.clone()));
                expanded_node_actions
                    .entry(tr.node_id.clone())
                    .or_insert_with(|| (ti, Vec::new()))
                    .1
                    .push(act.clone());
            }

            per_channel
                .entry(act.channel())
                .or_default()
                .push((act.start_s(), act.end_s(), ai));

            match act {
                MotionAction::ScalePop { from_scale, .. } => {
                    if !(0.5..=1.5).contains(from_scale) {
                        issues.push(MotionIssue {
                            severity: MotionIssueSeverity::Warning,
                            code: "EXTREME_SCALE".to_owned(),
                            message: format!(
                                "scale_pop fromScale ({from_scale}) is outside recommended 0.5..=1.5 range."
                            ),
                            pointer: format!("{ap}/fromScale"),
                        });
                    }
                }
                MotionAction::SlideIn { offset_mm, .. } => {
                    if offset_mm[0].hypot(offset_mm[1]) > diag_mm {
                        issues.push(MotionIssue {
                            severity: MotionIssueSeverity::Warning,
                            code: "LARGE_SLIDE_OFFSET".to_owned(),
                            message: "slide_in offset exceeds artboard diagonal.".to_owned(),
                            pointer: format!("{ap}/offsetMm"),
                        });
                    }
                }
                MotionAction::CameraMove { camera, .. } => {
                    let [cx, cy, _] = *camera;
                    if cx < -bleed
                        || cx > doc.artboard.width_mm + bleed
                        || cy < -bleed
                        || cy > doc.artboard.height_mm + bleed
                    {
                        issues.push(MotionIssue {
                            severity: MotionIssueSeverity::Warning,
                            code: "CAMERA_OUT_OF_BOUNDS".to_owned(),
                            message: "camera_move target center lies outside the artboard."
                                .to_owned(),
                            pointer: format!("{ap}/camera"),
                        });
                    }
                    all_camera_moves.push((act.start_s(), act.end_s(), *camera));
                    global_camera_moves.push((act.start_s(), act.end_s(), ap));
                }
                MotionAction::FocusSpotlight { .. } => {
                    global_spotlights.push((act.start_s(), act.end_s(), ap));
                }
                MotionAction::CaptionType { beat_id, .. } => {
                    caption_types_by_beat
                        .entry(beat_id)
                        .or_default()
                        .push((act.start_s(), act.end_s(), ap));
                }
                _ => {}
            }
        }

        for (chan, mut spans) in per_channel {
            spans.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.total_cmp(&b.1)));
            for pair in spans.windows(2) {
                if pair[0].1 > pair[1].0 + 1e-6 {
                    issues.push(MotionIssue {
                        severity: MotionIssueSeverity::Error,
                        code: "OVERLAPPING_ACTIONS".to_owned(),
                        message: format!(
                            "Overlapping '{chan}' actions on node '{}'.",
                            tr.node_id
                        ),
                        pointer: format!("{tp}/actions/{}", pair[1].2),
                    });
                }
            }
        }
    }

    // Check cross-track channel collisions introduced by parent group stagger expansion onto children.
    let direct_track_nodes: BTreeSet<&Id> = m.tracks.iter().map(|tr| &tr.node_id).collect();
    for ((nid, chan), mut spans) in expanded_channel_spans {
        if spans.len() < 2 {
            continue;
        }
        // Only emit if spans originate from distinct tracks (same-track overlaps already emitted above).
        let distinct_sources: BTreeSet<&str> = spans.iter().map(|s| s.2.as_str()).collect();
        if distinct_sources.len() < 2 && direct_track_nodes.contains(&nid) {
            continue;
        }
        spans.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.total_cmp(&b.1)));
        for pair in spans.windows(2) {
            if pair[0].1 > pair[1].0 + 1e-6 {
                let ptr = pair[1].2.clone();
                if !issues
                    .iter()
                    .any(|i| i.code == "OVERLAPPING_ACTIONS" && i.pointer == ptr)
                {
                    issues.push(MotionIssue {
                        severity: MotionIssueSeverity::Error,
                        code: "OVERLAPPING_ACTIONS".to_owned(),
                        message: format!(
                            "Overlapping '{chan}' actions on node '{nid}' (including staggered group expansion)."
                        ),
                        pointer: ptr,
                    });
                }
            }
        }
    }

    // Global exclusive-channel overlaps (StyleToggle is per-node via `per_channel` "style", `#52 #7`).
    for (code, mut list) in [
        ("OVERLAPPING_CAMERA_MOVES", global_camera_moves),
        ("OVERLAPPING_SPOTLIGHTS", global_spotlights),
    ] {
        list.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.total_cmp(&b.1)));
        for pair in list.windows(2) {
            if pair[0].1 > pair[1].0 + 1e-6 {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Error,
                    code: code.to_owned(),
                    message: "Simultaneous global camera/spotlight writes overlap.".to_owned(),
                    pointer: pair[1].2.clone(),
                });
            }
        }
    }
    for mut spans in caption_types_by_beat.into_values() {
        spans.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.total_cmp(&b.1)));
        for pair in spans.windows(2) {
            if pair[0].1 > pair[1].0 + 1e-6 {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Error,
                    code: "OVERLAPPING_CAPTION_TYPES".to_owned(),
                    message: "Simultaneous caption_type actions on the same beat overlap."
                        .to_owned(),
                    pointer: pair[1].2.clone(),
                });
            }
        }
    }

    // Seamless loop boundary continuity simulation between t = 0 and t = durationS
    // (evaluated over expanded per-node actions so staggered group children are covered too).
    if m.seamless_loop {
        for (node_id, (ti, actions)) in &expanded_node_actions {
            let mut sorted: Vec<&MotionAction> = actions.iter().collect();
            sorted.sort_by(|a, b| {
                a.start_s()
                    .total_cmp(&b.start_s())
                    .then_with(|| a.kind_name().cmp(b.kind_name()))
            });

            // Entrance actions hide the node before their startS unless a FadeOut occurs strictly
            // earlier (`fade_out -> fade_in` starts visible at t=0, matching TS evaluator.ts, `#52 #3`).
            let is_entrance = |a: &&MotionAction| {
                matches!(
                    a,
                    MotionAction::FadeIn { .. }
                        | MotionAction::Reveal { .. }
                        | MotionAction::ClipReveal { .. }
                        | MotionAction::DrawConnector { .. }
                        | MotionAction::ScalePop { .. }
                        | MotionAction::SlideIn { .. }
                )
            };
            let first_entrance_start = sorted
                .iter()
                .copied()
                .find(is_entrance)
                .map(|a| a.start_s())
                .unwrap_or(f64::INFINITY);
            let first_fade_out_start = sorted
                .iter()
                .copied()
                .find(|a| matches!(a, MotionAction::FadeOut { .. }))
                .map(|a| a.start_s())
                .unwrap_or(f64::INFINITY);
            let visible_at_0 = !(first_entrance_start < f64::INFINITY
                && first_entrance_start <= first_fade_out_start);
            let opacity_at_0 = if visible_at_0 { 1.0 } else { 0.0 };
            let mut opacity_at_end = opacity_at_0;
            let mut scale_at_end = 1.0_f64;
            let mut tx_0 = 0.0_f64;
            let mut ty_0 = 0.0_f64;
            let mut seen_first_move = false;
            let mut tx_end = 0.0_f64;
            let mut ty_end = 0.0_f64;
            for act in &sorted {
                match act {
                    MotionAction::FadeIn { .. }
                    | MotionAction::Reveal { .. }
                    | MotionAction::ClipReveal { .. }
                    | MotionAction::DrawConnector { .. }
                    | MotionAction::ScalePop { .. }
                    | MotionAction::SlideIn { .. } => {
                        if act.start_s() < m.duration_s {
                            opacity_at_end = 1.0;
                            scale_at_end = 1.0;
                        }
                    }
                    MotionAction::FadeOut {
                        to_opacity,
                        scale_end,
                        hold_end,
                        ..
                    } => {
                        if hold_end.unwrap_or(true) && act.start_s() < m.duration_s {
                            opacity_at_end = to_opacity.unwrap_or(0.0);
                            if let Some(se) = scale_end {
                                scale_at_end = *se;
                            }
                        }
                    }
                    MotionAction::MoveTo {
                        dx_mm,
                        dy_mm,
                        from_dx_mm,
                        from_dy_mm,
                        hold_end,
                        ..
                    } => {
                        if !seen_first_move {
                            seen_first_move = true;
                            tx_0 = from_dx_mm.unwrap_or(0.0);
                            ty_0 = from_dy_mm.unwrap_or(0.0);
                        }
                        if hold_end.unwrap_or(true) && act.start_s() < m.duration_s {
                            tx_end += *dx_mm;
                            ty_end += *dy_mm;
                        }
                    }
                    _ => {}
                }
            }
            let visible_at_end = opacity_at_end >= 0.002;
            if visible_at_0 != visible_at_end
                || (visible_at_0 && (opacity_at_0 - opacity_at_end).abs() > 0.05)
                || (visible_at_0 && visible_at_end && (scale_at_end - 1.0).abs() > 1e-3)
                || (visible_at_0
                    && visible_at_end
                    && (tx_0 - tx_end).abs().max((ty_0 - ty_end).abs()) > 1e-3)
            {
                issues.push(MotionIssue {
                    severity: MotionIssueSeverity::Error,
                    code: "LOOP_DISCONTINUITY".to_owned(),
                    message: format!(
                        "Seamless loop node '{node_id}' has mismatched visibility, opacity, scale, or position between t=0 and t=durationS."
                    ),
                    pointer: format!("/motion/tracks/{ti}"),
                });
            }

            // StyleToggle continuity: start style vs final toggled style.
            let style_toggles: Vec<(f64, MotionStyleTarget)> = sorted
                .iter()
                .filter_map(|a| match *a {
                    MotionAction::StyleToggle { start_s, to, .. } => Some((*start_s, *to)),
                    _ => None,
                })
                .collect();
            if let Some(&(_, end_style)) = style_toggles.last() {
                let start_style = style_toggles
                    .first()
                    .filter(|(s, _)| *s <= 1e-6)
                    .map(|(_, to)| *to);
                if start_style != Some(end_style) {
                    issues.push(MotionIssue {
                        severity: MotionIssueSeverity::Error,
                        code: "LOOP_DISCONTINUITY".to_owned(),
                        message: format!(
                            "Seamless loop node '{node_id}' ends in a different style_toggle state than t=0."
                        ),
                        pointer: format!("/motion/tracks/{ti}"),
                    });
                }
            }
        }

        // Camera continuity: compare resolved camera at t=0 vs t=durationS across beats & CameraMove.
        // Round overview center to 3 dp so odd-thousandth artboards remain matchable by 3-dp cameras (`#52 #3`).
        let overview = [
            crate::canon::round_dp(doc.artboard.width_mm / 2.0, 3),
            crate::canon::round_dp(doc.artboard.height_mm / 2.0, 3),
            1.0,
        ];
        let mut sorted_beats: Vec<&MotionBeat> = m.beats.iter().collect();
        sorted_beats.sort_by(|a, b| {
            a.start_s
                .total_cmp(&b.start_s)
                .then_with(|| a.id.as_str().as_bytes().cmp(b.id.as_str().as_bytes()))
        });
        let cam_0 = sorted_beats
            .first()
            .filter(|b| b.start_s <= 1e-6)
            .and_then(|b| b.camera)
            .unwrap_or(overview);

        let mut last_cam = sorted_beats
            .last()
            .and_then(|b| b.camera)
            .unwrap_or(overview);
        let last_beat_start = sorted_beats.last().map(|b| b.start_s).unwrap_or(0.0);
        all_camera_moves.sort_by(|a, b| a.0.total_cmp(&b.0).then_with(|| a.1.total_cmp(&b.1)));
        if let Some(&(cm_start, _, cm_cam)) = all_camera_moves.last() {
            if cm_start >= last_beat_start - 1e-6 || sorted_beats.is_empty() {
                last_cam = cm_cam;
            }
        }
        let cam_max_diff = (cam_0[0] - last_cam[0])
            .abs()
            .max((cam_0[1] - last_cam[1]).abs())
            .max((cam_0[2] - last_cam[2]).abs());
        if cam_max_diff > 1e-3 {
            issues.push(MotionIssue {
                severity: MotionIssueSeverity::Error,
                code: "LOOP_CAMERA_MISMATCH".to_owned(),
                message: "Seamless loop start and end camera framing must match.".to_owned(),
                pointer: "/motion/seamlessLoop".to_owned(),
            });
        }
    }

    let valid = !issues
        .iter()
        .any(|i| i.severity == MotionIssueSeverity::Error);

    MotionValidationReport {
        valid,
        frame_count,
        duration_s: safe_duration_s,
        credit_count,
        issues,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::canon::parse_strict;
    use crate::commands::{Edit, Session};
    use crate::io::encode_plain;
    use crate::schema::{id, Paint, Preset, ShapeKind, ShapeNode};

    fn sample_doc() -> FigSmithDocV1 {
        let mut doc = FigSmithDocV1::new_empty(id("fig-motion-1"), "Motion Test", Preset::Nature2Col, 100.0);
        doc.nodes.insert(
            id("box-1"),
            SceneNode::Shape(ShapeNode {
                id: id("box-1"),
                name: "box-1".to_owned(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [10.0, 10.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                kind: ShapeKind::Rect,
                width_mm: 30.0,
                height_mm: 20.0,
                radius_mm: 2.0,
                fill: Some(Paint::new("slot1").unwrap()),
                stroke: Some(Paint::new("stroke").unwrap()),
                stroke_pt: 0.75,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
                visual_role: None,
                editorial_shader: None,
            }),
        );
        doc.layers[0].roots.push(id("box-1"));
        doc
    }

    fn sample_motion() -> Motion {
        Motion {
            version: 1,
            preset: MotionPreset::Tweet16x9,
            duration_s: 15.0,
            seamless_loop: false,
            backdrop: MotionBackdrop::Obsidian,
            citation: Some(MotionCitation {
                title: Some("CAR-T Immune Synapse".to_owned()),
                doi: Some("10.1038/s41586-026-00001-1".to_owned()),
            }),
            beats: vec![MotionBeat {
                id: id("beat-1"),
                title: "Context".to_owned(),
                caption: "Overview of receptor engagement.".to_owned(),
                start_s: 0.0,
                end_s: 5.0,
                camera: Some([91.5, 50.0, 1.0]),
                spotlight: Some(MotionSpotlight {
                    node_ids: vec![id("box-1")],
                    dim_opacity: 0.25,
                }),
            }],
            tracks: vec![NodeTrack {
                node_id: id("box-1"),
                actions: vec![
                    MotionAction::FadeIn {
                        start_s: 0.2,
                        duration_s: 0.8,
                        easing: MotionEasing::EaseOut,
                        stagger_s: None,
                    },
                    MotionAction::ScalePop {
                        start_s: 0.2,
                        duration_s: 0.8,
                        easing: MotionEasing::Spring,
                        from_scale: 0.85,
                        stagger_s: None,
                    },
                ],
            }],
        }
    }

    #[test]
    fn preset_registry_matches_frozen_contract() {
        let presets = motion_preset_registry();
        assert_eq!(presets.len(), 5);
        assert_eq!(presets[0].preset, MotionPreset::Tweet16x9);
        assert_eq!(presets[0].width_px, 1920);
        assert_eq!(presets[0].height_px, 1080);
        assert_eq!(presets[0].fps, 30);
        assert_eq!(presets[0].default_duration_s, 15.0);
        assert_eq!(presets[0].default_backdrop, MotionBackdrop::Obsidian);
        assert_eq!(presets[0].safe_margins_px, [64, 96, 108, 96]);

        assert_eq!(presets[3].preset, MotionPreset::JournalAbstract16x9);
        assert_eq!(presets[3].default_duration_s, 30.0);
        assert_eq!(presets[3].default_backdrop, MotionBackdrop::Paper);
    }

    #[test]
    fn motion_omitted_when_none_and_round_trips_canonically() {
        let mut doc = sample_doc();
        let static_bytes = encode_plain(&doc).unwrap();
        let static_str = std::str::from_utf8(&static_bytes).unwrap();
        assert!(!static_str.contains("\"motion\""));

        doc.motion = Some(sample_motion());
        crate::schema::validate(&doc).unwrap();
        let bytes = encode_plain(&doc).unwrap();
        let val = parse_strict(&bytes).unwrap();
        let decoded: FigSmithDocV1 = serde_json::from_value(val).unwrap();
        assert_eq!(decoded, doc);

        // Verify exact camelCase + snake_case wire tags
        let raw_str = std::str::from_utf8(&bytes).unwrap();
        assert!(raw_str.contains("\"tweet-16x9\""));
        assert!(raw_str.contains("\"fade_in\""));
        assert!(raw_str.contains("\"scale_pop\""));
        assert!(raw_str.contains("\"fromScale\""));
        assert!(raw_str.contains("\"ease_out\""));
        assert!(raw_str.contains("\"dimOpacity\""));
    }

    #[test]
    fn rejects_unknown_fields_and_invalid_references() {
        let bad_action = serde_json::json!({
            "kind": "fade_in",
            "startS": 0.0,
            "durationS": 1.0,
            "easing": "ease_out",
            "evil": 1
        });
        assert!(serde_json::from_value::<MotionAction>(bad_action).is_err());

        let mut doc = sample_doc();
        let mut m = sample_motion();
        m.tracks[0].node_id = id("missing-node");
        doc.motion = Some(m);
        let err = crate::schema::validate(&doc).unwrap_err();
        assert_eq!(err.pointer, "/motion/tracks/0/nodeId");

        // draw_connector on non-connector rejected
        let mut m2 = sample_motion();
        m2.tracks[0].actions = vec![MotionAction::DrawConnector {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::EaseOut,
        }];
        doc.motion = Some(m2);
        let err2 = crate::schema::validate(&doc).unwrap_err();
        assert_eq!(err2.pointer, "/motion/tracks/0/actions/0/kind");
    }

    #[test]
    fn validate_motion_reports_ready_empty_loop_and_overlap() {
        let mut doc = sample_doc();
        let no_motion = validate_motion(&doc);
        assert!(!no_motion.valid);
        assert_eq!(no_motion.issues[0].code, "NO_MOTION");

        doc.motion = Some(sample_motion());
        let ok = validate_motion(&doc);
        assert!(ok.valid, "expected valid report, got: {:?}", ok.issues);
        assert_eq!(ok.frame_count, 450);
        assert_eq!(ok.duration_s, 15.0);

        // Seamless loop with unmatched fade_in fails validation
        doc.motion.as_mut().unwrap().seamless_loop = true;
        let loop_bad = validate_motion(&doc);
        assert!(!loop_bad.valid);
        assert!(loop_bad.issues.iter().any(|i| i.code == "LOOP_DISCONTINUITY"));
    }

    #[test]
    fn edit_motion_is_atomic_undoable_and_blocks_orphan_delete() {
        let mut sess = Session::open(sample_doc()).unwrap();
        assert_eq!(sess.rev(), 0);
        sess.apply(
            0,
            &[Edit::Motion {
                motion: Some(sample_motion()),
            }],
        )
        .unwrap();
        assert_eq!(sess.rev(), 1);
        assert!(sess.document().motion.is_some());

        // Non-cascade delete of node referenced by motion is rejected
        assert!(sess.delete_nodes(1, &[id("box-1")], false).is_err());
        assert_eq!(sess.rev(), 1);

        // Undo restores static figure cleanly
        sess.undo(1).unwrap();
        assert_eq!(sess.rev(), 2);
        assert!(sess.document().motion.is_none());
    }

    #[test]
    fn enforces_dp3_mm_non_neg_zero_non_null_motion_and_from_scale_min() {
        // Explicit "motion": null rejected on deserialization
        let doc = sample_doc();
        let mut val = serde_json::to_value(&doc).unwrap();
        val["motion"] = serde_json::Value::Null;
        assert!(serde_json::from_value::<FigSmithDocV1>(val).is_err());

        // -0.0 rejected by has_max_dp
        assert!(!crate::canon::has_max_dp(-0.0, 6));
        assert!(!crate::canon::has_max_dp(-0.0, 3));

        // 4 dp on beat camera mm rejected (3 dp limit)
        let mut d_cam = sample_doc();
        let mut m_cam = sample_motion();
        m_cam.beats[0].camera = Some([91.1234, 50.0, 1.0]);
        d_cam.motion = Some(m_cam);
        assert_eq!(
            crate::schema::validate(&d_cam).unwrap_err().pointer,
            "/motion/beats/0/camera/0"
        );

        // 4 dp on slide_in offsetMm rejected (3 dp limit)
        let mut d_slide = sample_doc();
        let mut m_slide = sample_motion();
        m_slide.tracks[0].actions = vec![MotionAction::SlideIn {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::EaseOut,
            offset_mm: [1.2345, 0.0],
        }];
        d_slide.motion = Some(m_slide);
        assert_eq!(
            crate::schema::validate(&d_slide).unwrap_err().pointer,
            "/motion/tracks/0/actions/0/offsetMm/0"
        );

        // scale_pop fromScale < 0.05 rejected
        let mut d_scale = sample_doc();
        let mut m_scale = sample_motion();
        m_scale.tracks[0].actions = vec![MotionAction::ScalePop {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::Spring,
            from_scale: 0.02,
            stagger_s: None,
        }];
        d_scale.motion = Some(m_scale);
        assert_eq!(
            crate::schema::validate(&d_scale).unwrap_err().pointer,
            "/motion/tracks/0/actions/0/fromScale"
        );
    }

    #[test]
    fn allows_membrane_and_dna_on_draw_connector_and_rejects_unsorted_overlapping_beats() {
        use crate::schema::{ParametricDnaNode, ParametricMembraneNode, Segment, Spine};

        let mut doc = sample_doc();
        let spine = Spine {
            start: [10.0, 20.0],
            segments: vec![Segment {
                c1: [20.0, 20.0],
                c2: [30.0, 20.0],
                end: [40.0, 20.0],
            }],
            closed: false,
        };
        doc.nodes.insert(
            id("mem-1"),
            SceneNode::Membrane(ParametricMembraneNode {
                id: id("mem-1"),
                name: "mem-1".to_owned(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                spine: spine.clone(),
                thickness_mm: 4.0,
                head_radius_mm: 0.8,
                spacing_mm: 2.0,
                head: Paint::new("slot1").unwrap(),
                tail: Paint::new("slot2").unwrap(),
                docks: vec![],
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
            }),
        );
        doc.nodes.insert(
            id("dna-1"),
            SceneNode::Dna(ParametricDnaNode {
                id: id("dna-1"),
                name: "dna-1".to_owned(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 40.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                spine,
                pitch_mm: 8.0,
                amplitude_mm: 2.0,
                phase_deg: 130.0,
                bp_per_turn: 10.5,
                rungs: true,
                strands: [Paint::new("slot1").unwrap(), Paint::new("slot2").unwrap()],
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
            }),
        );
        doc.layers[0].roots.push(id("mem-1"));
        doc.layers[0].roots.push(id("dna-1"));

        let mut m = sample_motion();
        m.tracks.push(NodeTrack {
            node_id: id("mem-1"),
            actions: vec![MotionAction::DrawConnector {
                start_s: 1.0,
                duration_s: 1.5,
                easing: MotionEasing::EaseInOut,
            }],
        });
        m.tracks.push(NodeTrack {
            node_id: id("dna-1"),
            actions: vec![MotionAction::DrawConnector {
                start_s: 2.0,
                duration_s: 1.5,
                easing: MotionEasing::EaseInOut,
            }],
        });
        doc.motion = Some(m);
        crate::schema::validate(&doc).expect("draw_connector valid on Membrane and Dna");

        // Unsorted / overlapping beats rejected structurally
        let mut d_overlap = doc.clone();
        d_overlap.motion.as_mut().unwrap().beats.push(MotionBeat {
            id: id("beat-2"),
            title: "Overlap".to_owned(),
            caption: "Overlaps beat-1".to_owned(),
            start_s: 3.0,
            end_s: 8.0,
            camera: None,
            spotlight: None,
        });
        assert_eq!(
            crate::schema::validate(&d_overlap).unwrap_err().pointer,
            "/motion/beats/1/startS"
        );
    }

    #[test]
    fn edit_remove_prunes_motion_and_credit_count_ignores_zero_attribution() {
        use crate::schema::{Credit, HashHex, License, NormalizationTier};

        let mut doc = sample_doc();
        doc.motion = Some(sample_motion());
        let mut sess = Session::open(doc).unwrap();
        // Low-level Edit::Remove prunes motion cleanly without leaving dangling references
        sess.apply(0, &[Edit::Remove { node_id: id("box-1") }])
            .expect("Edit::Remove must prune motion references");
        let after = sess.document().motion.as_ref().unwrap();
        assert!(after.tracks.is_empty());
        assert!(after.beats[0].spotlight.is_none());

        // credit_count counts ONLY non-zero-attribution credits
        let mut doc_cred = sample_doc();
        doc_cred.motion = Some(sample_motion());
        let h = HashHex::new("a".repeat(64)).unwrap();
        doc_cred.attribution.insert(
            id("c-pd"),
            Credit {
                id: id("c-pd"),
                title: "PD Icon".to_owned(),
                source: "niaid_bioart".to_owned(),
                source_url: "https://example.org/pd".to_owned(),
                author: "NIAID".to_owned(),
                spdx: License::UsGovPd,
                zero_attribution_eligible: true,
                normalization_tier: NormalizationTier::HarmonizeFull,
                sha256_raw: h.clone(),
                sha256_norm: h.clone(),
                sha256_verbatim: h.clone(),
                modifications_history: vec![],
                tags: vec![],
                view_box: [64.0, 64.0],
                ports: vec![],
                notice: String::new(),
            },
        );
        doc_cred.attribution.insert(
            id("c-by"),
            Credit {
                id: id("c-by"),
                title: "CC-BY Icon".to_owned(),
                source: "bioicons".to_owned(),
                source_url: "https://example.org/by".to_owned(),
                author: "Author".to_owned(),
                spdx: License::CcBy4,
                zero_attribution_eligible: false,
                normalization_tier: NormalizationTier::HarmonizeFull,
                sha256_raw: h.clone(),
                sha256_norm: h.clone(),
                sha256_verbatim: h,
                modifications_history: vec![],
                tags: vec![],
                view_box: [64.0, 64.0],
                ports: vec![],
                notice: "Credit Author (CC-BY-4.0)".to_owned(),
            },
        );
        let rep = validate_motion(&doc_cred);
        assert_eq!(rep.credit_count, 1, "only non-zero-attribution credits should be counted");
    }

    #[test]
    fn seamless_loop_validates_entrances_style_toggle_and_camera_move() {
        // 1. ScalePop without FadeOut breaks seamless loop
        let mut doc = sample_doc();
        let mut m = sample_motion();
        m.seamless_loop = true;
        m.beats.clear();
        m.tracks[0].actions = vec![MotionAction::ScalePop {
            start_s: 0.5,
            duration_s: 0.8,
            easing: MotionEasing::Spring,
            from_scale: 0.85,
            stagger_s: None,
        }];
        doc.motion = Some(m);
        let rep_pop = validate_motion(&doc);
        assert!(rep_pop.issues.iter().any(|i| i.code == "LOOP_DISCONTINUITY"));

        // 2. SlideIn paired with FadeOut closes loop cleanly!
        doc.motion.as_mut().unwrap().tracks[0].actions = vec![
            MotionAction::SlideIn {
                start_s: 0.5,
                duration_s: 0.8,
                easing: MotionEasing::EaseOut,
                offset_mm: [0.0, 8.0],
            },
            MotionAction::FadeOut {
                start_s: 14.0,
                duration_s: 0.8,
                easing: MotionEasing::EaseInOut,
                to_opacity: None,
                scale_end: None,
                hold_end: None,
                stagger_s: None,
            },
        ];
        let rep_closed = validate_motion(&doc);
        assert!(rep_closed.valid, "closed slide_in+fade_out loop should pass: {:?}", rep_closed.issues);

        // 3. Unbalanced StyleToggle breaks loop
        doc.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::StyleToggle {
            start_s: 2.0,
            duration_s: 1.0,
            easing: MotionEasing::Linear,
            to: MotionStyleTarget::Studio,
        }];
        let rep_style = validate_motion(&doc);
        assert!(rep_style.issues.iter().any(|i| i.code == "LOOP_DISCONTINUITY"));

        // 4. CameraMove moving away from overview without returning breaks loop
        doc.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::CameraMove {
            start_s: 1.0,
            duration_s: 2.0,
            easing: MotionEasing::EaseInOut,
            camera: [30.0, 30.0, 2.0],
        }];
        let rep_cam = validate_motion(&doc);
        assert!(rep_cam.issues.iter().any(|i| i.code == "LOOP_CAMERA_MISMATCH"));

        // 5. Loop 2 #52 #3: fade_out -> fade_in starts visible and ends visible (valid seamless loop)
        doc.motion.as_mut().unwrap().tracks[0].actions = vec![
            MotionAction::FadeOut {
                start_s: 1.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseInOut,
                to_opacity: None,
                scale_end: None,
                hold_end: None,
                stagger_s: None,
            },
            MotionAction::FadeIn {
                start_s: 6.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseOut,
                stagger_s: None,
            },
        ];
        let rep_out_in = validate_motion(&doc);
        assert!(
            rep_out_in.valid,
            "fade_out -> fade_in seamless loop should pass: {:?}",
            rep_out_in.issues
        );

        // 6. Loop 2 #52 #3: odd-thousandth artboard (112.437 x 44.959) matches 3-dp overview camera
        let mut odd_doc = sample_doc();
        odd_doc.artboard.width_mm = 112.437;
        odd_doc.artboard.height_mm = 44.959;
        let mut odd_m = sample_motion();
        odd_m.seamless_loop = true;
        odd_m.beats.clear();
        odd_m.tracks[0].actions = vec![
            MotionAction::CameraMove {
                start_s: 1.0,
                duration_s: 2.0,
                easing: MotionEasing::EaseInOut,
                camera: [40.0, 20.0, 1.5],
            },
            MotionAction::CameraMove {
                start_s: 4.0,
                duration_s: 2.0,
                easing: MotionEasing::EaseInOut,
                camera: [56.219, 22.48, 1.0],
            },
        ];
        odd_doc.motion = Some(odd_m);
        let rep_odd = validate_motion(&odd_doc);
        assert!(
            rep_odd.valid,
            "odd-thousandth artboard 3-dp camera return should pass: {:?}",
            rep_odd.issues
        );

        // 7. Loop 2 #52 #7: simultaneous StyleToggle on TWO distinct nodes is valid (per-node scoped)
        let mut two_doc = sample_doc();
        let mut box2 = match two_doc.nodes.get(&id("box-1")).unwrap().clone() {
            SceneNode::Shape(s) => s,
            _ => unreachable!(),
        };
        box2.id = id("box-2");
        box2.name = "box-2".to_owned();
        two_doc.nodes.insert(id("box-2"), SceneNode::Shape(box2));
        two_doc.layers[0].roots.push(id("box-2"));
        let mut two_m = sample_motion();
        two_m.beats.clear();
        two_m.tracks = vec![
            NodeTrack {
                node_id: id("box-1"),
                actions: vec![MotionAction::StyleToggle {
                    start_s: 1.0,
                    duration_s: 1.0,
                    easing: MotionEasing::Linear,
                    to: MotionStyleTarget::Editorial,
                }],
            },
            NodeTrack {
                node_id: id("box-2"),
                actions: vec![MotionAction::StyleToggle {
                    start_s: 1.0,
                    duration_s: 1.0,
                    easing: MotionEasing::Linear,
                    to: MotionStyleTarget::Studio,
                }],
            },
        ];
        two_doc.motion = Some(two_m);
        let rep_two = validate_motion(&two_doc);
        assert!(
            rep_two.valid,
            "simultaneous per-node style_toggle on distinct nodes should pass: {:?}",
            rep_two.issues
        );
    }

    #[test]
    fn kinetic_primitives_round_trip_and_enforce_bounds() {
        let mut doc = sample_doc();
        let mut m = sample_motion();
        m.tracks[0].actions = vec![
            MotionAction::ClipReveal {
                start_s: 0.5,
                duration_s: 1.2,
                easing: MotionEasing::EaseOut,
                direction: Some(ClipRevealDirection::BottomToTop),
                stagger_s: Some(0.1),
            },
            MotionAction::MoveTo {
                start_s: 2.0,
                duration_s: 1.5,
                easing: MotionEasing::EaseInOut,
                dx_mm: 24.5,
                dy_mm: 48.25,
                from_dx_mm: Some(-4.0),
                from_dy_mm: Some(0.0),
                arc_mm: Some(12.5),
                hold_end: Some(true),
                stagger_s: Some(0.08),
            },
            MotionAction::FadeOut {
                start_s: 6.0,
                duration_s: 0.8,
                easing: MotionEasing::EaseOut,
                to_opacity: Some(0.2),
                scale_end: Some(0.92),
                hold_end: Some(true),
                stagger_s: None,
            },
        ];
        doc.motion = Some(m);
        crate::schema::validate(&doc).expect("valid kinetic primitives should pass");
        let rep = validate_motion(&doc);
        assert!(rep.valid, "expected valid report, got: {:?}", rep.issues);

        // Canonical JSON round-trip & exact camelCase/snake_case keys
        let bytes = encode_plain(&doc).unwrap();
        let raw = std::str::from_utf8(&bytes).unwrap();
        assert!(raw.contains("\"clip_reveal\""));
        assert!(raw.contains("\"bottom_to_top\""));
        assert!(raw.contains("\"move_to\""));
        assert!(raw.contains("\"dxMm\""));
        assert!(raw.contains("\"dyMm\""));
        assert!(raw.contains("\"fromDxMm\""));
        assert!(raw.contains("\"fromDyMm\""));
        assert!(raw.contains("\"arcMm\""));
        assert!(raw.contains("\"holdEnd\""));
        assert!(raw.contains("\"toOpacity\""));
        assert!(raw.contains("\"scaleEnd\""));
        assert!(raw.contains("\"staggerS\""));
        let decoded: FigSmithDocV1 = serde_json::from_value(parse_strict(&bytes).unwrap()).unwrap();
        assert_eq!(decoded, doc);

        // Backward-compatible minimal JSON deserialization (omitted optional fields stay None)
        let min_move: MotionAction = serde_json::from_value(serde_json::json!({
            "kind": "move_to",
            "startS": 1.0,
            "durationS": 1.0,
            "easing": "ease_out",
            "dxMm": 10.0,
            "dyMm": -5.0
        }))
        .unwrap();
        assert_eq!(min_move.kind_name(), "move_to");
        let min_clip: MotionAction = serde_json::from_value(serde_json::json!({
            "kind": "clip_reveal",
            "startS": 0.0,
            "durationS": 1.0,
            "easing": "linear"
        }))
        .unwrap();
        assert_eq!(min_clip.kind_name(), "clip_reveal");
        let min_fade_out: MotionAction = serde_json::from_value(serde_json::json!({
            "kind": "fade_out",
            "startS": 2.0,
            "durationS": 0.6,
            "easing": "ease_in_out"
        }))
        .unwrap();
        assert_eq!(min_fade_out.kind_name(), "fade_out");

        // Bounds enforcement: |dx_mm| > 500, |dy_mm| > 500, |arc_mm| > 500, scale_end outside 0.05..=2.0, to_opacity > 1.0
        let mut d_dx = doc.clone();
        d_dx.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::MoveTo {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::Linear,
            dx_mm: 500.1,
            dy_mm: 0.0,
            from_dx_mm: None,
            from_dy_mm: None,
            arc_mm: None,
            hold_end: None,
            stagger_s: None,
        }];
        assert_eq!(
            crate::schema::validate(&d_dx).unwrap_err().pointer,
            "/motion/tracks/0/actions/0/dxMm"
        );

        let mut d_arc = doc.clone();
        d_arc.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::MoveTo {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::Linear,
            dx_mm: 10.0,
            dy_mm: 10.0,
            from_dx_mm: None,
            from_dy_mm: None,
            arc_mm: Some(-501.0),
            hold_end: None,
            stagger_s: None,
        }];
        assert_eq!(
            crate::schema::validate(&d_arc).unwrap_err().pointer,
            "/motion/tracks/0/actions/0/arcMm"
        );

        let mut d_scale_end = doc.clone();
        d_scale_end.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::FadeOut {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::Linear,
            to_opacity: Some(0.0),
            scale_end: Some(2.5),
            hold_end: Some(true),
            stagger_s: None,
        }];
        assert_eq!(
            crate::schema::validate(&d_scale_end).unwrap_err().pointer,
            "/motion/tracks/0/actions/0/scaleEnd"
        );

        let mut d_op = doc.clone();
        d_op.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::FadeOut {
            start_s: 0.0,
            duration_s: 1.0,
            easing: MotionEasing::Linear,
            to_opacity: Some(1.2),
            scale_end: None,
            hold_end: None,
            stagger_s: None,
        }];
        assert_eq!(
            crate::schema::validate(&d_op).unwrap_err().pointer,
            "/motion/tracks/0/actions/0/toOpacity"
        );

        // Seamless loop continuity catches unreturned move_to with holdEnd=true, allows holdEnd=false or return move
        let mut d_loop = sample_doc();
        let mut m_loop = sample_motion();
        m_loop.seamless_loop = true;
        m_loop.beats.clear();
        m_loop.tracks[0].actions = vec![MotionAction::MoveTo {
            start_s: 1.0,
            duration_s: 1.0,
            easing: MotionEasing::EaseOut,
            dx_mm: 20.0,
            dy_mm: 0.0,
            from_dx_mm: None,
            from_dy_mm: None,
            arc_mm: Some(5.0),
            hold_end: Some(true),
            stagger_s: None,
        }];
        d_loop.motion = Some(m_loop);
        assert!(validate_motion(&d_loop)
            .issues
            .iter()
            .any(|i| i.code == "LOOP_DISCONTINUITY"));

        // Adding a return move_to closes the loop cleanly
        d_loop.motion.as_mut().unwrap().tracks[0]
            .actions
            .push(MotionAction::MoveTo {
                start_s: 5.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseInOut,
                dx_mm: -20.0,
                dy_mm: 0.0,
                from_dx_mm: None,
                from_dy_mm: None,
                arc_mm: Some(-5.0),
                hold_end: Some(true),
                stagger_s: None,
            });
        let rep_return = validate_motion(&d_loop);
        assert!(rep_return.valid, "return move_to loop should pass: {:?}", rep_return.issues);
    }
}
