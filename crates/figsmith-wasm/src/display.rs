//! Ordered world display list: the single lowering result consumed by both the SVG writer
//! (export) and the §5 `Frame` serializer, so screen and print share one geometry.

use std::collections::BTreeMap;

use figsmith_core::appearance::RichFill;
use figsmith_core::schema::{
    Baseline, BlendMode, HashHex, Id, Mime, MotionHook, PathLineCap, PathLineJoin, TextAlign,
};
use figsmith_core::spatial::Affine;

use crate::geom::Seg;
use crate::recolor::RecolorSpec;

/// Opaque `#RRGGBB` plus alpha.
#[derive(Debug, Clone, PartialEq)]
pub struct Ink {
    pub hex: String,
    pub alpha: f64,
}

impl Ink {
    pub fn solid(hex: impl Into<String>) -> Ink {
        Ink {
            hex: hex.into(),
            alpha: 1.0,
        }
    }
}

/// Vector path in local units (mapped to world by the item's affine).
#[derive(Debug, Clone, PartialEq)]
pub struct PathPrim {
    pub segs: Vec<Seg>,
    pub fill: Option<Ink>,
    /// Gradient or pattern that replaces `fill`, which then holds its flat approximation.
    pub rich: Option<RichFill>,
    pub stroke: Option<Ink>,
    /// Stroke width in local units.
    pub width: f64,
    pub dash: Option<Vec<f64>>,
    pub evenodd: bool,
    pub round: bool,
    pub line_cap: Option<PathLineCap>,
    pub line_join: Option<PathLineJoin>,
}

impl PathPrim {
    pub fn fill(segs: Vec<Seg>, hex: &str) -> PathPrim {
        PathPrim {
            segs,
            fill: Some(Ink::solid(hex)),
            rich: None,
            stroke: None,
            width: 0.0,
            dash: None,
            evenodd: false,
            round: true,
            line_cap: None,
            line_join: None,
        }
    }
    pub fn stroke(segs: Vec<Seg>, hex: &str, width: f64) -> PathPrim {
        PathPrim {
            segs,
            fill: None,
            rich: None,
            stroke: Some(Ink::solid(hex)),
            width,
            dash: None,
            evenodd: false,
            round: true,
            line_cap: None,
            line_join: None,
        }
    }
    pub fn fill_stroke(segs: Vec<Seg>, fill: &str, stroke: &str, width: f64) -> PathPrim {
        PathPrim {
            segs,
            fill: Some(Ink::solid(fill)),
            rich: None,
            stroke: Some(Ink::solid(stroke)),
            width,
            dash: None,
            evenodd: false,
            round: true,
            line_cap: None,
            line_join: None,
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct RunPrim {
    pub text: String,
    pub bold: bool,
    pub italic: bool,
    pub baseline: Baseline,
    pub fill: String,
}

/// Rich typography; the default reproduces plain V1 text.
#[derive(Debug, Clone, PartialEq)]
pub struct TextStyle {
    /// Preferred family ahead of the bundled stack.
    pub family: Option<String>,
    /// Line advance in em.
    pub line_height: f64,
    /// Letter spacing in em.
    pub spacing: f64,
    /// Knockout color and width (local units) painted behind the glyphs.
    pub halo: Option<(String, f64)>,
    /// Guide path in local units and start offset (0..=1).
    pub path: Option<(Vec<Seg>, f64)>,
    /// Emit glyph outlines instead of live text when fonts are available.
    pub outlined: bool,
}

impl Default for TextStyle {
    fn default() -> Self {
        TextStyle {
            family: None,
            line_height: figsmith_core::typeset::DEFAULT_LINE_HEIGHT,
            spacing: 0.0,
            halo: None,
            path: None,
            outlined: false,
        }
    }
}

/// Positioned text (laid-out lines, Arimo then STIX Two Math).
#[derive(Debug, Clone, PartialEq)]
pub struct TextPrim {
    pub lines: Vec<Vec<RunPrim>>,
    /// Font size (em) in local units.
    pub size: f64,
    pub align: TextAlign,
    /// First-baseline alignment anchor in local units.
    pub at: [f64; 2],
    pub style: TextStyle,
}

/// World-space clip region.
#[derive(Debug, Clone, PartialEq)]
pub enum Clip {
    /// Panel frame.
    Polygon(Vec<[f64; 2]>),
    /// Clipping mask or panel shape.
    Path { segs: Vec<Seg>, evenodd: bool },
}

#[derive(Debug, Clone, PartialEq)]
pub enum Item {
    /// Isolated group: opacity, optional world-space clip and blend mode.
    Push {
        opacity: f64,
        clip: Option<Clip>,
        blend: Option<BlendMode>,
    },
    Pop,
    /// Start of a semantic `motionHooks` group emitted on SVG export (no-op in Canvas2D `Frame`).
    MotionStart {
        id: Id,
        hook: MotionHook,
    },
    /// End of a semantic `motionHooks` group.
    MotionEnd,
    Path {
        id: Id,
        m: Affine,
        p: PathPrim,
    },
    Text {
        id: Id,
        m: Affine,
        t: TextPrim,
    },
    /// Icon artwork placed into the local box `(0,0,w,h)`.
    Icon {
        id: Id,
        m: Affine,
        w: f64,
        h: f64,
        digest: Option<HashHex>,
        recolor: Option<RecolorSpec>,
    },
    /// Linked panel media placed into `(0,0,w,h)`.
    Image {
        id: Id,
        m: Affine,
        w: f64,
        h: f64,
        media: Option<(HashHex, Mime, Option<[u32; 2]>)>,
    },
}

impl Item {
    pub fn id(&self) -> Option<&Id> {
        match self {
            Item::Path { id, .. }
            | Item::Text { id, .. }
            | Item::Icon { id, .. }
            | Item::Image { id, .. } => Some(id),
            Item::Push { .. }
            | Item::Pop
            | Item::MotionStart { .. }
            | Item::MotionEnd => None,
        }
    }
    pub fn id_mut(&mut self) -> Option<&mut Id> {
        match self {
            Item::Path { id, .. }
            | Item::Text { id, .. }
            | Item::Icon { id, .. }
            | Item::Image { id, .. } => Some(id),
            Item::Push { .. }
            | Item::Pop
            | Item::MotionStart { .. }
            | Item::MotionEnd => None,
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct DisplayList {
    pub width_mm: f64,
    pub height_mm: f64,
    pub bleed_mm: f64,
    pub background: String,
    pub motion_hooks: BTreeMap<Id, MotionHook>,
    pub items: Vec<Item>,
}
