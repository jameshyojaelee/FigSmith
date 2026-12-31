//! `FigSmithDocV1` canonical scene AST, journal/palette registries and full semantic
//! validation, transcribed from `docs/SCENE_SCHEMA_V1.md` §§1–4.
//!
//! Closed records use `deny_unknown_fields`; required-nullable keys use [`nullable`] so a
//! missing key is rejected instead of silently becoming `None`. `Base & Pose` is inlined per
//! variant (no `serde(flatten)`, which §1 forbids alongside `deny_unknown_fields`).

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::canon::has_max_dp;
use crate::error::{Failure, FailureCode};
pub use crate::salience::VisualRole;

/// Literal persisted `schemaVersion` (`"figsmith-v" + SCENE_SCHEMA_VERSION`).
pub const SCHEMA_VERSION_LITERAL: &str = "figsmith-v1.0.0";
/// Maximum scene depth (§3).
pub const MAX_DEPTH: usize = 64;
/// Absolute geometry bound in mm (§1).
pub const MAX_ABS_MM: f64 = 100_000.0;
/// Largest persisted integer (§1).
pub const MAX_INT: u64 = 2_147_483_647;
/// 1 pt in mm (§1).
pub const MM_PER_PT: f64 = 25.4 / 72.0;
/// SBS plate aspect width/height (§3).
pub const PLATE_ASPECT: f64 = 127.76 / 85.48;
/// Maximum total data points across all series inside a single [`DataBoundPlotNode`] (OOM guard).
pub const MAX_DATA_PLOT_POINTS: usize = 20_000;
/// Default typography size in points for [`DataBoundPlotNode`].
pub const DEFAULT_DATA_PLOT_FONT_PT: f64 = 7.5;

/// Deserialize a required-but-nullable key: missing key is an error, `null` is `None`.
pub fn nullable<'de, D, T>(d: D) -> Result<Option<T>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    Option::<T>::deserialize(d)
}

/// Deserialize an optional non-nullable top-level `motion` block: omitted key becomes `None`
/// via `#[serde(default)]`, while explicit `"motion": null` is rejected to preserve one canonical
/// wire representation.
fn non_null_motion<'de, D>(d: D) -> Result<Option<crate::motion::Motion>, D::Error>
where
    D: Deserializer<'de>,
{
    crate::motion::Motion::deserialize(d).map(Some)
}

/// Deserialize an optional key whose explicit `null` is rejected, so every document has exactly
/// one canonical wire form (used by all Pro Illustrator additions with `#[serde(default)]`).
fn non_null<'de, D, T>(d: D) -> Result<Option<T>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    T::deserialize(d).map(Some)
}

/// Deserialize an optional *and* nullable key, keeping "absent" (`None`) distinct from an
/// explicit `null` (`Some(None)`) so canonical bytes round-trip.
fn optional_nullable<'de, D, T>(d: D) -> Result<Option<Option<T>>, D::Error>
where
    D: Deserializer<'de>,
    T: Deserialize<'de>,
{
    Option::<T>::deserialize(d).map(Some)
}

fn is_false(b: &bool) -> bool {
    !*b
}

/// Supported V4 editorial shader identifiers (`editorial_shaders.rs`).
pub fn is_valid_editorial_shader(s: &str) -> bool {
    matches!(s, "ambient_contact" | "rim_bevel" | "stipple")
}

/// Supported V4 `TextNode.species_mode` values (`bio_typeset.rs`).
pub fn is_valid_species_mode(s: &str) -> bool {
    matches!(
        s.to_ascii_lowercase().as_str(),
        "auto" | "human_hgnc" | "human" | "hgnc" | "mouse_mgi" | "mouse" | "mgi" | "bacterial" | "prokaryotic"
    )
}

/// `#RRGGBB` in either case (used for optional V2 tint overrides).
fn is_valid_tint_hex(s: &str) -> bool {
    let b = s.as_bytes();
    b.len() == 7 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit())
}

// ---------------------------------------------------------------------------------------------
// Validated string newtypes
// ---------------------------------------------------------------------------------------------

macro_rules! string_newtype {
    ($(#[$m:meta])* $name:ident, $what:literal, $check:expr) => {
        $(#[$m])*
        #[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
        #[serde(try_from = "String", into = "String")]
        pub struct $name(String);

        impl TryFrom<String> for $name {
            type Error = String;
            fn try_from(s: String) -> Result<Self, String> {
                let check: fn(&str) -> bool = $check;
                if check(&s) {
                    Ok(Self(s))
                } else {
                    Err(concat!("invalid ", $what).to_owned())
                }
            }
        }
        impl std::str::FromStr for $name {
            type Err = String;
            fn from_str(s: &str) -> Result<Self, Self::Err> {
                Self::try_from(s.to_owned())
            }
        }
        impl From<$name> for String {
            fn from(v: $name) -> String {
                v.0
            }
        }
        impl $name {
            /// Validate and wrap.
            pub fn new(s: impl Into<String>) -> Result<Self, String> {
                Self::try_from(s.into())
            }
            pub fn as_str(&self) -> &str {
                &self.0
            }
        }
        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str(&self.0)
            }
        }
        impl std::borrow::Borrow<str> for $name {
            fn borrow(&self) -> &str {
                &self.0
            }
        }
    };
}

/// `^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$`
pub fn is_valid_id(s: &str) -> bool {
    let b = s.as_bytes();
    !b.is_empty()
        && b.len() <= 128
        && b[0].is_ascii_alphanumeric()
        && b[1..]
            .iter()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'.' | b':' | b'-'))
}

/// 64 lowercase hex digits.
pub fn is_valid_hash(s: &str) -> bool {
    s.len() == 64
        && s.bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
}

/// `#RRGGBB` uppercase.
pub fn is_valid_hex_color(s: &str) -> bool {
    let b = s.as_bytes();
    b.len() == 7
        && b[0] == b'#'
        && b[1..]
            .iter()
            .all(|c| c.is_ascii_digit() || (b'A'..=b'F').contains(c))
}

/// `fontFamily`: 1..=64 ASCII characters safe inside a quoted CSS family name and an XML attribute
/// (same alphabet as the Web Studio).
pub fn is_valid_font_family(s: &str) -> bool {
    let n = s.chars().count();
    (1..=64).contains(&n)
        && !s.trim().is_empty()
        && s.chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, ' ' | '-' | '_' | '.' | '+'))
}

fn is_valid_paint(s: &str) -> bool {
    is_valid_hex_color(s)
        || s == "stroke"
        || matches!(s, "slot1" | "slot2" | "slot3" | "slot4" | "slot5" | "slot6")
}

string_newtype!(
    /// Stable document/node/layer/credit identifier.
    Id,
    "id",
    is_valid_id
);
string_newtype!(
    /// Lowercase SHA-256 hex digest.
    HashHex,
    "hash",
    is_valid_hash
);
string_newtype!(
    /// Opaque sRGB `#RRGGBB` (uppercase).
    HexColor,
    "hex color",
    is_valid_hex_color
);
string_newtype!(
    /// `Hex | slot1..slot6 | stroke`.
    Paint,
    "paint",
    is_valid_paint
);

impl HexColor {
    /// Encoded sRGB bytes.
    pub fn rgb8(&self) -> [u8; 3] {
        let p = |i: usize| u8::from_str_radix(&self.0[i..i + 2], 16).unwrap_or(0);
        [p(1), p(3), p(5)]
    }
    pub fn from_rgb8(rgb: [u8; 3]) -> Self {
        Self(format!("#{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2]))
    }
}

impl Paint {
    pub fn hex(c: &HexColor) -> Self {
        Self(c.0.clone())
    }
}

/// Convenience: build an [`Id`] from a literal known to be valid (panics otherwise).
pub fn id(s: &str) -> Id {
    Id::new(s).expect("valid id literal")
}

pub type Point = [f64; 2];

// ---------------------------------------------------------------------------------------------
// Literal enums
// ---------------------------------------------------------------------------------------------

macro_rules! literal_enum {
    ($(#[$m:meta])* $name:ident { $($var:ident = $lit:literal),+ $(,)? }) => {
        $(#[$m])*
        #[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
        pub enum $name { $(#[serde(rename = $lit)] $var),+ }
        impl $name {
            pub const ALL: &'static [$name] = &[$($name::$var),+];
            pub fn as_str(self) -> &'static str { match self { $($name::$var => $lit),+ } }
            pub fn parse(s: &str) -> Option<Self> { match s { $($lit => Some($name::$var),)+ _ => None } }
        }
        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { f.write_str(self.as_str()) }
        }
    };
}

literal_enum!(
    /// Journal preset IDs (§2), listed in registry order.
    Preset {
        Nature1Col = "nature-1col",
        Nature2Col = "nature-2col",
        Science1Col = "science-1col",
        ScienceCompact1Col = "science-compact-1col",
        Science2Col = "science-2col",
        Science3Col = "science-3col",
        Cell1Col = "cell-1col",
        Cell2Col = "cell-2col",
        CellGraphicalAbstract = "cell-graphical-abstract",
        ElsevierGraphicalAbstract = "elsevier-graphical-abstract",
        Pnas = "pnas",
        Elife = "elife",
        PlosPace = "plos-pace",
        NihR01 = "nih-r01",
        Biorxiv = "biorxiv",
        Poster48x36 = "poster-48x36",
        Card16x10 = "card-16x10",
        Card4x5 = "card-4x5",
    }
);
literal_enum!(LabelCase { Lower = "lower", Upper = "upper" });
literal_enum!(
    PaletteId {
        Editorial = "editorial",
        Classic = "classic",
        NaturePastel = "nature-pastel",
        CellVibrant = "cell-vibrant",
        OkabeIto = "okabe-ito",
        Monochrome = "monochrome",
        DarkPresentation = "dark-presentation",
    }
);
literal_enum!(ArtboardUnit { Mm = "mm" });
literal_enum!(Background {
    White = "#FFFFFF",
    Slate = "#0F172A",
    Obsidian = "#0D1017",
    Transparent = "transparent",
});
literal_enum!(SchemaVersion { V1 = "figsmith-v1.0.0" });
literal_enum!(
    PaintSlot {
        Slot1 = "slot1",
        Slot2 = "slot2",
        Slot3 = "slot3",
        Slot4 = "slot4",
        Slot5 = "slot5",
        Slot6 = "slot6",
        Stroke = "stroke",
    }
);
literal_enum!(IconStyle { Studio = "studio", Original = "original" });
literal_enum!(Side { Left = "left", Right = "right" });
literal_enum!(Baseline { Normal = "normal", Sub = "sub", Super = "super" });
literal_enum!(
    WellStatus {
        Ok = "ok",
        Missing = "missing",
        Overflow = "overflow",
        Undetermined = "undetermined",
    }
);
literal_enum!(
    MicroplateColorEncoding {
        Categorical = "categorical",
        Continuous = "continuous",
    }
);
literal_enum!(
    LabwareKind {
        Tube = "tube",
        Flask = "flask",
        Beaker = "beaker",
        Syringe = "syringe",
        Dish = "dish",
    }
);
literal_enum!(
    ConnectorKind {
        Activation = "activation",
        Inhibition = "inhibition",
        Catalysis = "catalysis",
        Transport = "transport",
        Binding = "binding",
        Bidirectional = "bidirectional",
        Stimulation = "stimulation",
        Modulation = "modulation",
        NecessaryStimulation = "necessary_stimulation",
    }
);
literal_enum!(
    Route {
        Straight = "straight",
        Orthogonal = "orthogonal",
        Curve = "curve",
        AutoOrthogonal = "auto_orthogonal",
        AutoOrganic = "auto_organic",
    }
);
/// Alias matching the V4 connector routing contract (`AutoOrthogonal`, `AutoOrganic`).
pub type ConnectorRouting = Route;

literal_enum!(
    /// Curve-preserving live 2D boolean operation on a [`GroupNode`] (`figsmith-geom`).
    BooleanOpKind {
        Unite = "unite",
        Subtract = "subtract",
        Intersect = "intersect",
        Exclude = "exclude",
    }
);

impl BooleanOpKind {
    pub fn to_geom(self) -> figsmith_geom::BooleanOp {
        match self {
            BooleanOpKind::Unite => figsmith_geom::BooleanOp::Unite,
            BooleanOpKind::Subtract => figsmith_geom::BooleanOp::Subtract,
            BooleanOpKind::Intersect => figsmith_geom::BooleanOp::Intersect,
            BooleanOpKind::Exclude => figsmith_geom::BooleanOp::Exclude,
        }
    }
}

/// Variable-width stroke profile stop along a [`VectorPathNode`] (`t ∈ [0.0, 1.0]`).
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WidthStopSpec {
    pub t: f64,
    pub left_mm: f64,
    pub right_mm: f64,
}

impl WidthStopSpec {
    pub fn to_geom(self) -> figsmith_geom::WidthStop {
        figsmith_geom::WidthStop {
            t: self.t,
            left_mm: self.left_mm,
            right_mm: self.right_mm,
        }
    }
}
literal_enum!(TextAlign { Left = "left", Center = "center", Right = "right" });
literal_enum!(ShapeKind {
    Rect = "rect",
    Ellipse = "ellipse",
    Line = "line",
    Polygon = "polygon",
    Star = "star",
    Callout = "callout",
    Bracket = "bracket",
});
/// Alias matching the Pro Vector expansion contract (`BrushKind` == `ShapeKind`).
pub type BrushKind = ShapeKind;
literal_enum!(ArtboardGuideAxis { X = "x", Y = "y" });
literal_enum!(StrokeMarker {
    None = "none",
    Arrow = "arrow",
    Tbar = "tbar",
    Circle = "circle",
    Diamond = "diamond",
});
literal_enum!(PathLineCap {
    Butt = "butt",
    Round = "round",
    Square = "square",
});
literal_enum!(PathLineJoin {
    Miter = "miter",
    Round = "round",
    Bevel = "bevel",
});
literal_enum!(StrokeDash { Solid = "solid", Dashed = "dashed", Dotted = "dotted" });
literal_enum!(
    /// CSS-safe blend keywords (Pro Illustrator §1.1).
    BlendMode {
        Normal = "normal",
        Multiply = "multiply",
        Screen = "screen",
        Overlay = "overlay",
        Darken = "darken",
        Lighten = "lighten",
    }
);
literal_enum!(
    PatternKind {
        Hatch45 = "hatch45",
        Hatch135 = "hatch135",
        Crosshatch = "crosshatch",
        Dots = "dots",
        Horizontal = "horizontal",
        Vertical = "vertical",
    }
);
literal_enum!(PanelClipShape { Rect = "rect", Circle = "circle", RoundedRect = "rounded_rect" });
literal_enum!(FillRule { Nonzero = "nonzero", Evenodd = "evenodd" });
literal_enum!(ScaleUnit { Nm = "nm", Um = "\u{b5}m", Mm = "mm" });
literal_enum!(Corner { Tl = "tl", Tr = "tr", Bl = "bl", Br = "br" });
literal_enum!(
    License {
        Cc0 = "CC0-1.0",
        Pdm = "PDM-1.0",
        UsGovPd = "US-Gov-PD",
        Mit = "MIT",
        Bsd2 = "BSD-2-Clause",
        Bsd3 = "BSD-3-Clause",
        CcBy3 = "CC-BY-3.0",
        CcBy4 = "CC-BY-4.0",
    }
);
literal_enum!(
    NormalizationTier {
        HarmonizeFull = "HarmonizeFull",
        HarmonizePreserveShading = "HarmonizePreserveShading",
        CompositeMultiSlot = "CompositeMultiSlot",
        PreserveVerbatimSanitized = "PreserveVerbatimSanitized",
    }
);
/// Open OSI v2 studio / producer slug (`P0-FS-5`). Supports built-in studios (`pstash`,
/// `flowcyto`, `sigcurve`, `pixelogy`, `bondsmith`, `cytocount`, `lab-skills`, `local`) plus any
/// valid lowercase hyphenated slug `^[a-z0-9][a-z0-9-]{0,63}$`.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub enum App {
    Pstash,
    Flowcyto,
    Sigcurve,
    Pixelogy,
    Bondsmith,
    Cytocount,
    LabSkills,
    Local,
    Other(String),
}

impl App {
    pub fn as_str(&self) -> &str {
        match self {
            App::Pstash => "pstash",
            App::Flowcyto => "flowcyto",
            App::Sigcurve => "sigcurve",
            App::Pixelogy => "pixelogy",
            App::Bondsmith => "bondsmith",
            App::Cytocount => "cytocount",
            App::LabSkills => "lab-skills",
            App::Local => "local",
            App::Other(s) => s.as_str(),
        }
    }

    pub fn from_slug(s: &str) -> Result<Self, String> {
        let ok = !s.is_empty()
            && s.len() <= 64
            && s.as_bytes()[0].is_ascii_lowercase().then_some(()).or_else(|| s.as_bytes()[0].is_ascii_digit().then_some(())).is_some()
            && s.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-');
        if !ok {
            return Err(format!("invalid studio slug '{s}'"));
        }
        Ok(match s {
            "pstash" => App::Pstash,
            "flowcyto" => App::Flowcyto,
            "sigcurve" => App::Sigcurve,
            "pixelogy" => App::Pixelogy,
            "bondsmith" => App::Bondsmith,
            "cytocount" => App::Cytocount,
            "lab-skills" => App::LabSkills,
            "local" => App::Local,
            other => App::Other(other.to_owned()),
        })
    }
}

impl Serialize for App {
    fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        s.serialize_str(self.as_str())
    }
}

impl<'de> Deserialize<'de> for App {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let s = String::deserialize(d)?;
        App::from_slug(&s).map_err(serde::de::Error::custom)
    }
}
literal_enum!(
    SelectorKind {
        Map = "map",
        Gate = "gate",
        Plot = "plot",
        Plate = "plate",
        Panel = "panel",
        Image = "image",
    }
);
literal_enum!(
    Mime {
        Svg = "image/svg+xml",
        Png = "image/png",
        Json = "application/json",
    }
);
literal_enum!(
    Modality {
        Plot = "plot",
        Map = "map",
        Plate = "plate",
        Blot = "blot",
        Fluorescence = "fluorescence",
        Brightfield = "brightfield",
        Histology = "histology",
        Em = "em",
        SpatialIf = "spatial_if",
        Other = "other",
    }
);
literal_enum!(UpstreamSeverity { Error = "error", Warning = "warning" });
literal_enum!(RenderFormat { Svg = "svg", Png = "png", Plate = "plate" });

impl License {
    /// Zero-attribution eligibility is recomputed from the first three licenses only (§4).
    pub fn zero_attribution(self) -> bool {
        matches!(self, License::Cc0 | License::Pdm | License::UsGovPd)
    }
    /// CC-BY family requiring a license URL in the notice.
    pub fn is_by(self) -> bool {
        matches!(self, License::CcBy3 | License::CcBy4)
    }
}

impl Modality {
    /// Microscopy modalities that require a scale bar (FIG-009).
    pub fn is_microscopy(self) -> bool {
        matches!(
            self,
            Modality::Fluorescence
                | Modality::Brightfield
                | Modality::Histology
                | Modality::Em
                | Modality::SpatialIf
        )
    }
}

// ---------------------------------------------------------------------------------------------
// Journal registry (§2)
// ---------------------------------------------------------------------------------------------

/// Immutable V1 journal spec (§2 `JournalSpec`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct JournalSpec {
    pub id: Preset,
    pub width_mm: f64,
    pub max_height_mm: f64,
    pub safe_height_mm: f64,
    #[serde(deserialize_with = "nullable")]
    pub target_px: Option<[u32; 2]>,
    pub min_font_pt: f64,
    pub body_pt: f64,
    pub label_pt: f64,
    pub label_case: LabelCase,
    pub min_dpi: u32,
    pub target_dpi: u32,
    #[serde(deserialize_with = "nullable")]
    pub max_dpi: Option<u32>,
    #[serde(deserialize_with = "nullable")]
    pub max_bytes: Option<u64>,
}

impl Preset {
    /// The single immutable JournalSpec for this preset.
    pub fn spec(self) -> JournalSpec {
        use Preset::*;
        let base =
            |id, w: f64, max: f64, safe: f64, min: f64, body: f64, case, label: f64| JournalSpec {
                id,
                width_mm: w,
                max_height_mm: max,
                safe_height_mm: safe,
                target_px: None,
                min_font_pt: min,
                body_pt: body,
                label_pt: label,
                label_case: case,
                min_dpi: 300,
                target_dpi: 600,
                max_dpi: None,
                max_bytes: None,
            };
        let lo = LabelCase::Lower;
        let up = LabelCase::Upper;
        match self {
            Nature1Col => base(self, 89.0, 247.0, 170.0, 5.0, 7.0, lo, 8.0),
            Nature2Col => base(self, 183.0, 247.0, 170.0, 5.0, 7.0, lo, 8.0),
            Science1Col => base(self, 57.0, 225.0, 220.0, 5.0, 7.0, up, 9.0),
            ScienceCompact1Col => base(self, 55.0, 225.0, 220.0, 5.0, 7.0, up, 9.0),
            Science2Col => base(self, 121.0, 225.0, 220.0, 5.0, 7.0, up, 9.0),
            Science3Col => base(self, 184.0, 225.0, 220.0, 5.0, 7.0, up, 9.0),
            Cell1Col => base(self, 85.0, 234.0, 200.0, 6.0, 7.0, up, 12.0),
            Cell2Col => base(self, 174.0, 234.0, 200.0, 6.0, 7.0, up, 12.0),
            CellGraphicalAbstract => JournalSpec {
                target_px: Some([1200, 1200]),
                target_dpi: 300,
                ..base(self, 101.6, 101.6, 101.6, 6.0, 7.0, up, 12.0)
            },
            ElsevierGraphicalAbstract => JournalSpec {
                target_px: Some([1328, 531]),
                target_dpi: 300,
                ..base(self, 112.437, 44.958, 44.958, 6.0, 7.0, up, 10.0)
            },
            Pnas => base(self, 178.0, 225.0, 225.0, 6.0, 8.0, up, 10.0),
            Elife => base(self, 180.0, 200.0, 200.0, 6.0, 7.0, up, 10.0),
            PlosPace => JournalSpec {
                min_dpi: 300,
                target_dpi: 600,
                max_dpi: Some(600),
                max_bytes: Some(10_000_000),
                ..base(self, 132.1, 222.3, 222.3, 8.0, 10.0, up, 10.0)
            },
            NihR01 => JournalSpec {
                target_dpi: 300,
                ..base(self, 190.5, 254.0, 254.0, 7.0, 9.0, up, 10.0)
            },
            Biorxiv => base(self, 180.0, 230.0, 230.0, 6.0, 7.0, up, 9.0),
            Poster48x36 => JournalSpec {
                min_dpi: 150,
                target_dpi: 300,
                max_dpi: Some(300),
                ..base(self, 1219.2, 914.4, 914.4, 18.0, 30.0, up, 36.0)
            },
            Card16x10 => JournalSpec {
                min_dpi: 150,
                target_dpi: 254,
                ..base(self, 180.0, 112.5, 112.5, 8.0, 12.0, up, 18.0)
            },
            Card4x5 => JournalSpec {
                min_dpi: 150,
                target_dpi: 254,
                ..base(self, 120.0, 150.0, 150.0, 8.0, 12.0, up, 18.0)
            },
        }
    }

    /// Presets whose artboard width spans a permitted `[min_mm, max_mm]` range rather than a
    /// single fixed column width (currently `plos-pace`: `66.8..=190.5 mm`).
    pub fn width_range_mm(self) -> Option<(f64, f64)> {
        match self {
            Preset::PlosPace => Some((66.8, 190.5)),
            _ => None,
        }
    }

    /// Presets whose artboard height is fixed (pixel presets and the poster).
    pub fn fixed_height(self) -> bool {
        matches!(
            self,
            Preset::CellGraphicalAbstract
                | Preset::ElsevierGraphicalAbstract
                | Preset::Poster48x36
                | Preset::Card16x10
                | Preset::Card4x5
        )
    }

    /// Presets with a monochrome (NIH gray) check in FIG-004.
    pub fn monochrome_check(self) -> bool {
        matches!(self, Preset::NihR01)
    }

    /// Nature, Cell and NIH escalate FIG-004 to error.
    pub fn strict_color(self) -> bool {
        matches!(
            self,
            Preset::Nature1Col
                | Preset::Nature2Col
                | Preset::Cell1Col
                | Preset::Cell2Col
                | Preset::CellGraphicalAbstract
                | Preset::NihR01
        )
    }

    /// Default artboard for this preset: width, maximum height, zero bleed, white.
    pub fn default_artboard(self) -> Artboard {
        let s = self.spec();
        Artboard {
            unit: ArtboardUnit::Mm,
            width_mm: s.width_mm,
            height_mm: s.max_height_mm,
            bleed_mm: 0.0,
            background_hex: Background::White,
            guides: Vec::new(),
        }
    }
}

/// All journal specs in byte order of their IDs (MCP `list_journal_presets`).
pub fn journal_registry() -> Vec<JournalSpec> {
    let mut v: Vec<JournalSpec> = Preset::ALL.iter().map(|p| p.spec()).collect();
    v.sort_by(|a, b| a.id.as_str().as_bytes().cmp(b.id.as_str().as_bytes()));
    v
}

impl PaletteId {
    /// Registry theme for this palette (§2 palette table).
    pub fn theme(self) -> Theme {
        let (slots, stroke): ([&str; 6], &str) = match self {
            PaletteId::Editorial => (
                ["47A3B8", "5B8CD6", "E06A65", "E89C52", "5EB386", "8B7ACC"],
                "233044",
            ),
            PaletteId::Classic => (
                ["67B7D1", "87CFA4", "E98B89", "F2BE68", "A694D6", "D778A1"],
                "233044",
            ),
            PaletteId::NaturePastel => (
                ["6BA3BE", "E58E73", "88B992", "9A8CC4", "E6C27A", "D48CA4"],
                "233044",
            ),
            PaletteId::CellVibrant => (
                ["0077BB", "EE7733", "009988", "CC3311", "663399", "33BBEE"],
                "172033",
            ),
            PaletteId::OkabeIto => (
                ["0072B2", "E69F00", "009E73", "CC79A7", "56B4E9", "D55E00"],
                "111827",
            ),
            PaletteId::Monochrome => (
                ["475569", "64748B", "94A3B8", "CBD5E1", "334155", "E2E8F0"],
                "111827",
            ),
            PaletteId::DarkPresentation => (
                ["60C1D6", "78AAF0", "F0827D", "F4B06A", "73CB9D", "A899E6"],
                "E2E8F0",
            ),
        };
        let h = |s: &str| HexColor(format!("#{s}"));
        Theme {
            palette_id: self,
            slots: [
                h(slots[0]),
                h(slots[1]),
                h(slots[2]),
                h(slots[3]),
                h(slots[4]),
                h(slots[5]),
            ],
            stroke: h(stroke),
        }
    }
}

// ---------------------------------------------------------------------------------------------
// Document records (§2)
// ---------------------------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ArtboardGuide {
    pub id: Id,
    pub axis: ArtboardGuideAxis,
    pub pos_mm: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Artboard {
    pub unit: ArtboardUnit,
    pub width_mm: f64,
    pub height_mm: f64,
    pub bleed_mm: f64,
    pub background_hex: Background,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub guides: Vec<ArtboardGuide>,
}

impl Background {
    pub fn is_transparent(self) -> bool {
        matches!(self, Background::Transparent)
    }
    pub fn hex(self) -> HexColor {
        match self {
            Background::Transparent => HexColor("#FFFFFF".to_owned()),
            _ => HexColor(self.as_str().to_owned()),
        }
    }
    /// Reference canvas color for contrast & dark-mode adaptation (resolves `Transparent`
    /// against `DarkPresentation` -> `#0D1017` obsidian, light palettes -> `#FFFFFF`).
    pub fn effective_hex(self, palette: PaletteId) -> HexColor {
        match self {
            Background::Transparent if palette == PaletteId::DarkPresentation => {
                HexColor("#0D1017".to_owned())
            }
            Background::Transparent => HexColor("#FFFFFF".to_owned()),
            _ => HexColor(self.as_str().to_owned()),
        }
    }
}

/// Stable semantic motion hook attached to a scene node for SVG DOM / Motion Studio playback.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MotionHook {
    /// Theme- and order-independent key (`^[a-z0-9][a-z0-9._-]{0,63}$`).
    pub key: String,
    /// Semantic motion role (`subject`, `flow`, `reveal`, `pulse`, `emphasis`, `bar`, `label`, etc.).
    pub role: String,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub origin_mm: Option<Point>,
}

pub fn is_valid_motion_token(s: &str) -> bool {
    let b = s.as_bytes();
    !b.is_empty()
        && b.len() <= 64
        && (b[0].is_ascii_lowercase() || b[0].is_ascii_digit())
        && b[1..]
            .iter()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || matches!(c, b'.' | b'_' | b'-'))
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Theme {
    pub palette_id: PaletteId,
    pub slots: [HexColor; 6],
    pub stroke: HexColor,
}

impl Theme {
    /// Resolve a paint against this theme.
    pub fn resolve(&self, p: &Paint) -> HexColor {
        match p.as_str() {
            "slot1" => self.slots[0].clone(),
            "slot2" => self.slots[1].clone(),
            "slot3" => self.slots[2].clone(),
            "slot4" => self.slots[3].clone(),
            "slot5" => self.slots[4].clone(),
            "slot6" => self.slots[5].clone(),
            "stroke" => self.stroke.clone(),
            hex => HexColor(hex.to_owned()),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Layer {
    pub id: Id,
    pub name: String,
    pub visible: bool,
    pub locked: bool,
    pub roots: Vec<Id>,
}

/// Secondary artboard (Pro Illustrator §6.1).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ArtboardSpec {
    pub id: Id,
    pub name: String,
    pub preset: Preset,
    pub origin_mm: Point,
    pub width_mm: f64,
    pub height_mm: f64,
    pub bleed_mm: f64,
    pub background_hex: Background,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub guides: Option<Vec<ArtboardGuide>>,
}

/// Live symbol definition (Pro Illustrator §6.2).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SymbolDef {
    pub id: Id,
    pub name: String,
    pub width_mm: f64,
    pub height_mm: f64,
    pub nodes: BTreeMap<Id, SceneNode>,
    pub root_ids: Vec<Id>,
}

/// The canonical V1 scene document.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FigSmithDocV1 {
    pub schema_version: SchemaVersion,
    pub document_id: Id,
    pub title: String,
    pub journal_preset: Preset,
    pub artboard: Artboard,
    pub theme: Theme,
    pub layers: Vec<Layer>,
    pub nodes: BTreeMap<Id, SceneNode>,
    pub attribution: BTreeMap<Id, Credit>,
    pub provenance: BTreeMap<Id, Source>,
    #[serde(deserialize_with = "nullable")]
    pub caption_panel_refs: Option<Vec<String>>,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "non_null_motion"
    )]
    pub motion: Option<crate::motion::Motion>,
    /// Additional artboards; [`FigSmithDocV1::artboard`] stays artboard 0 at `[0, 0]`.
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "non_null"
    )]
    pub artboards: Option<Vec<ArtboardSpec>>,
    /// Live symbol definitions referenced by [`GroupNode::symbol_ref`].
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "non_null"
    )]
    pub symbols: Option<BTreeMap<Id, SymbolDef>>,
    /// Stable semantic SVG motion annotations preserved through export (`data-motion-key`, `data-motion-role`).
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "non_null"
    )]
    pub motion_hooks: Option<BTreeMap<Id, MotionHook>>,
}

impl FigSmithDocV1 {
    /// A new empty document matching the §9 fixture shape (one empty `main` layer).
    pub fn new_empty(document_id: Id, title: &str, preset: Preset, height_mm: f64) -> Self {
        let mut artboard = preset.default_artboard();
        artboard.height_mm = height_mm;
        Self {
            schema_version: SchemaVersion::V1,
            document_id,
            title: title.to_owned(),
            journal_preset: preset,
            artboard,
            theme: PaletteId::Editorial.theme(),
            layers: vec![Layer {
                id: id("main"),
                name: "Main".to_owned(),
                visible: true,
                locked: false,
                roots: Vec::new(),
            }],
            nodes: BTreeMap::new(),
            attribution: BTreeMap::new(),
            provenance: BTreeMap::new(),
            caption_panel_refs: None,
            motion: None,
            artboards: None,
            symbols: None,
            motion_hooks: None,
        }
    }

    pub fn spec(&self) -> JournalSpec {
        self.journal_preset.spec()
    }

    pub fn node(&self, id: &str) -> Option<&SceneNode> {
        self.nodes.get(id)
    }

    pub fn symbol(&self, id: &Id) -> Option<&SymbolDef> {
        self.symbols.as_ref()?.get(id)
    }

    /// Every persisted node: the page plus all symbol definitions.
    pub fn all_nodes(&self) -> impl Iterator<Item = (&Id, &SceneNode)> {
        self.nodes.iter().chain(
            self.symbols
                .iter()
                .flat_map(|m| m.values())
                .flat_map(|d| d.nodes.iter()),
        )
    }
}

// ---------------------------------------------------------------------------------------------
// Scene nodes (§3)
// ---------------------------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Segment {
    pub c1: Point,
    pub c2: Point,
    pub end: Point,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Spine {
    pub start: Point,
    pub segments: Vec<Segment>,
    pub closed: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Endpoint {
    pub node_id: Id,
    pub port: Id,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Run {
    pub text: String,
    pub bold: bool,
    pub italic: bool,
    pub baseline: Baseline,
    pub ink: Paint,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Dock {
    pub icon_id: Id,
    pub t: f64,
    pub gap_mm: f64,
    pub side: Side,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Well {
    #[serde(deserialize_with = "nullable")]
    pub value: Option<f64>,
    pub status: WellStatus,
    #[serde(deserialize_with = "nullable")]
    pub fill: Option<Paint>,
}

/// `Box = {x, y, w, h}` in mm.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BoxMm {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

impl BoxMm {
    pub fn max_x(&self) -> f64 {
        self.x + self.w
    }
    pub fn max_y(&self) -> f64 {
        self.y + self.h
    }
    pub fn area(&self) -> f64 {
        self.w.max(0.0) * self.h.max(0.0)
    }
    pub fn union(&self, o: &BoxMm) -> BoxMm {
        let x0 = self.x.min(o.x);
        let y0 = self.y.min(o.y);
        let x1 = self.max_x().max(o.max_x());
        let y1 = self.max_y().max(o.max_y());
        BoxMm {
            x: x0,
            y: y0,
            w: x1 - x0,
            h: y1 - y0,
        }
    }
    pub fn intersection_area(&self, o: &BoxMm) -> f64 {
        let w = self.max_x().min(o.max_x()) - self.x.max(o.x);
        let h = self.max_y().min(o.max_y()) - self.y.max(o.y);
        if w <= 0.0 || h <= 0.0 {
            0.0
        } else {
            w * h
        }
    }
    /// True when the closed boxes touch or overlap.
    pub fn touches(&self, o: &BoxMm) -> bool {
        self.x <= o.max_x() && o.x <= self.max_x() && self.y <= o.max_y() && o.y <= self.max_y()
    }
    pub fn center(&self) -> Point {
        [self.x + self.w / 2.0, self.y + self.h / 2.0]
    }
    pub fn contains_point(&self, p: Point) -> bool {
        p[0] >= self.x && p[0] <= self.max_x() && p[1] >= self.y && p[1] <= self.max_y()
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Panel {
    pub frame: BoxMm,
    pub letter: String,
    pub label_pt: f64,
    pub offset_mm: Point,
}

/// One gradient color stop (Pro Illustrator §1.2).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GradientStop {
    pub offset: f64,
    pub color: Paint,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub opacity: Option<f64>,
}

/// Linear or radial gradient fill. Radial coordinates are relative to the node's local bounds.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "snake_case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum FillGradient {
    Linear {
        /// 0 = left to right, 90 = top to bottom.
        angle_deg: f64,
        stops: Vec<GradientStop>,
    },
    Radial {
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        cx: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        cy: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fx: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fy: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        r: Option<f64>,
        stops: Vec<GradientStop>,
    },
}

impl FillGradient {
    pub fn stops(&self) -> &[GradientStop] {
        match self {
            FillGradient::Linear { stops, .. } | FillGradient::Radial { stops, .. } => stops,
        }
    }
}

/// Tiled pattern fill (Pro Illustrator §1.3).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FillPattern {
    pub kind: PatternKind,
    pub color: Paint,
    /// Absent and explicit `null` both mean "no background" but are kept distinct on the wire.
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "optional_nullable"
    )]
    pub background: Option<Option<Paint>>,
    pub spacing_mm: f64,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub stroke_pt: Option<f64>,
}

/// Additional appearance-stack stroke (Pro Illustrator §1.4).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExtraStroke {
    pub stroke: Paint,
    pub stroke_pt: f64,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub dash: Option<Vec<f64>>,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub opacity: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub under_fill: Option<bool>,
}

/// Rectangle normalized to a panel's box.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NormRect {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

/// Magnified source region of a zoom inset (Pro Illustrator §2.2).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ZoomSource {
    pub panel_id: Id,
    pub rect_norm: NormRect,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub show_callout_lines: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub stroke: Option<Paint>,
    #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
    pub stroke_pt: Option<f64>,
}

/// Parametric repeat of a group's content (Pro Illustrator §6.3).
///
/// Conventions shared with the Web Studio, all in the group's own coordinate frame:
/// * `Radial`: item `i` sits at angle `start + 360·i/count` (0 = east, clockwise) on `radiusMm`
///   around the group origin and is rotated by that angle unless `rotateItems` is `false`.
/// * `Grid`: `gapXMm`/`gapYMm` are the column/row *pitch* (origin to origin).
/// * `Path`: items replace the group's origin and are spread by arc length over the target's
///   outline: `i/count` when it is closed, `i/(count-1)` when open.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(
    tag = "kind",
    rename_all = "snake_case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum RepeatSpec {
    Radial {
        count: u32,
        radius_mm: f64,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        start_angle_deg: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        rotate_items: Option<bool>,
    },
    Grid {
        rows: u32,
        cols: u32,
        gap_x_mm: f64,
        gap_y_mm: f64,
    },
    Path {
        path_id: Id,
        count: u32,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        align_tangent: Option<bool>,
    },
}

macro_rules! node_struct {
    ($(#[$doc:meta])* $name:ident, pose { $($(#[$fm:meta])* $f:ident : $t:ty),* $(,)? }) => {
        $(#[$doc])*
        #[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
        #[serde(rename_all = "camelCase", deny_unknown_fields)]
        pub struct $name {
            pub id: Id,
            pub name: String,
            pub visible: bool,
            pub locked: bool,
            pub opacity: f64,
            pub credit_ids: Vec<Id>,
            pub origin_mm: Point,
            pub rotation_deg: f64,
            pub scale: f64,
            #[serde(default, skip_serializing_if = "is_false")]
            pub flip_x: bool,
            #[serde(default, skip_serializing_if = "is_false")]
            pub flip_y: bool,
            #[serde(default, skip_serializing_if = "is_false")]
            pub shadow: bool,
            #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
            pub blend_mode: Option<BlendMode>,
            #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
            pub scale_x: Option<f64>,
            #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
            pub scale_y: Option<f64>,
            #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
            pub skew_x_deg: Option<f64>,
            #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
            pub skew_y_deg: Option<f64>,
            #[serde(default, skip_serializing_if = "Option::is_none")]
            pub visual_role: Option<VisualRole>,
            #[serde(default, skip_serializing_if = "Option::is_none")]
            pub editorial_shader: Option<String>,
            $($(#[$fm])* pub $f: $t,)*
        }
    };
    ($(#[$doc:meta])* $name:ident, nopose { $($(#[$fm:meta])* $f:ident : $t:ty),* $(,)? }) => {
        $(#[$doc])*
        #[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
        #[serde(rename_all = "camelCase", deny_unknown_fields)]
        pub struct $name {
            pub id: Id,
            pub name: String,
            pub visible: bool,
            pub locked: bool,
            pub opacity: f64,
            pub credit_ids: Vec<Id>,
            #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
            pub blend_mode: Option<BlendMode>,
            #[serde(default, skip_serializing_if = "Option::is_none")]
            pub visual_role: Option<VisualRole>,
            #[serde(default, skip_serializing_if = "Option::is_none")]
            pub editorial_shader: Option<String>,
            $($(#[$fm])* pub $f: $t,)*
        }
    };
}

node_struct!(
    /// Catalog icon placement.
    IconNode, pose {
        icon_id: Id,
        width_mm: f64,
        style: IconStyle,
        overrides: BTreeMap<PaintSlot, HexColor>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        tint_hex: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        tint_amount: Option<f64>,
    }
);
node_struct!(
    /// Parametric phospholipid bilayer along a cubic spine.
    ParametricMembraneNode, pose {
        spine: Spine,
        thickness_mm: f64,
        head_radius_mm: f64,
        spacing_mm: f64,
        head: Paint,
        tail: Paint,
        docks: Vec<Dock>,
    }
);
node_struct!(
    /// Parametric B-DNA double helix.
    ParametricDnaNode,
    pose {
        spine: Spine,
        pitch_mm: f64,
        amplitude_mm: f64,
        phase_deg: f64,
        bp_per_turn: f64,
        rungs: bool,
        strands: [Paint; 2],
    }
);
/// Declared OKLab continuous ramp endpoints for `MicroplateNode` (`colorEncoding: "continuous"`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ColorRamp {
    pub low: HexColor,
    pub high: HexColor,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub min: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub max: Option<f64>,
}

node_struct!(
    /// SBS microplate, optionally bound to a SigCurve plate snapshot.
    MicroplateNode, pose {
        format: u32,
        width_mm: f64,
        wells: Vec<Well>,
        #[serde(deserialize_with = "nullable")]
        source_id: Option<Id>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        color_encoding: Option<MicroplateColorEncoding>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        color_ramp: Option<ColorRamp>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        show_colorbar: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        units: Option<String>,
    }
);
node_struct!(
    /// Generic labware silhouette.
    LabwareNode,
    pose {
        kind: LabwareKind,
        width_mm: f64,
        height_mm: f64,
        fraction: f64,
        liquid: Paint,
    }
);
node_struct!(
    /// SBGN-style connector between two sibling ports (no pose; derived in world space).
    ConnectorNode,
    nopose {
        from: Endpoint,
        to: Endpoint,
        kind: ConnectorKind,
        route: Route,
        stroke: Paint,
        stroke_pt: f64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        bend_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        badge: Option<String>,
    }
);
node_struct!(
    /// Rich text label (explicit LF breaks; wraps only when `boxWidthMm` is set).
    TextNode, pose {
        runs: Vec<Run>,
        font_pt: f64,
        align: TextAlign,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        font_family: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        box_width_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        line_height: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        letter_spacing_em: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        path_id: Option<Id>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        path_offset: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        halo_hex: Option<HexColor>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        halo_pt: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        outlined: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        bio_typeset: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        species_mode: Option<String>,
    }
);

impl TextNode {
    /// Parse `species_mode` into a `bio_typeset::SpeciesMode` (default `Auto`).
    pub fn parsed_species_mode(&self) -> crate::bio_typeset::SpeciesMode {
        match self
            .species_mode
            .as_deref()
            .map(|s| s.to_ascii_lowercase())
            .as_deref()
        {
            Some("human_hgnc" | "human" | "hgnc") => crate::bio_typeset::SpeciesMode::HumanHgnc,
            Some("mouse_mgi" | "mouse" | "mgi") => crate::bio_typeset::SpeciesMode::MouseMgi,
            Some("bacterial" | "prokaryotic") => crate::bio_typeset::SpeciesMode::Bacterial,
            _ => crate::bio_typeset::SpeciesMode::Auto,
        }
    }

    /// Return styled runs after applying `BioTypesetLexer` when `bio_typeset == Some(true)`.
    pub fn effective_runs(&self) -> Vec<Run> {
        if self.bio_typeset != Some(true) {
            return self.runs.clone();
        }
        let species = self.parsed_species_mode();
        let mut out = Vec::new();
        for r in &self.runs {
            if r.italic || r.baseline != Baseline::Normal {
                out.push(r.clone());
            } else {
                let lexer = crate::bio_typeset::BioTypesetLexer::new(species)
                    .with_ink(r.ink.clone())
                    .with_bold(r.bold);
                out.extend(lexer.typeset(&r.text));
            }
        }
        out
    }
}
/// Single cubic Bézier anchor on a [`VectorPathNode`] (coordinates in mm relative to `origin_mm`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PathAnchor {
    pub x: f64,
    pub y: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub in_x: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub in_y: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub out_x: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub out_y: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub smooth: Option<bool>,
}

/// Extra contour of a compound [`VectorPathNode`] (Pro Illustrator §3).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SubPath {
    pub anchors: Vec<PathAnchor>,
    pub closed: bool,
}

node_struct!(
    /// Closed primitive shape (rect, ellipse, line, polygon, star, callout, bracket).
    ShapeNode, pose {
        kind: ShapeKind,
        width_mm: f64,
        height_mm: f64,
        radius_mm: f64,
        #[serde(deserialize_with = "nullable")]
        fill: Option<Paint>,
        #[serde(deserialize_with = "nullable")]
        stroke: Option<Paint>,
        stroke_pt: f64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        stroke_dash: Option<StrokeDash>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        corner_radius_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        dash: Option<Vec<f64>>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        sides: Option<u32>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        inner_radius_ratio: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fill_gradient: Option<FillGradient>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fill_pattern: Option<FillPattern>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        extra_strokes: Option<Vec<ExtraStroke>>,
    }
);
/// Alias matching the Pro Vector expansion contract (`BrushNode` == `ShapeNode`).
pub type BrushNode = ShapeNode;

node_struct!(
    /// Editable cubic Bézier vector path (Pen / Pencil / Pathfinder / Illustrator round-trip).
    VectorPathNode, pose {
        anchors: Vec<PathAnchor>,
        closed: bool,
        #[serde(deserialize_with = "nullable")]
        fill: Option<Paint>,
        #[serde(deserialize_with = "nullable")]
        stroke: Option<Paint>,
        stroke_pt: f64,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        dash: Option<Vec<f64>>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        line_cap: Option<PathLineCap>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        line_join: Option<PathLineJoin>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        marker_start: Option<StrokeMarker>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        marker_end: Option<StrokeMarker>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fill_gradient: Option<FillGradient>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fill_pattern: Option<FillPattern>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        extra_strokes: Option<Vec<ExtraStroke>>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        subpaths: Option<Vec<SubPath>>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        fill_rule: Option<FillRule>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        width_profile: Option<Vec<WidthStopSpec>>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        nib_angle_deg: Option<f64>,
    }
);
/// Alias matching the Pro Vector expansion contract.
pub type VectorPath = VectorPathNode;

impl VectorPathNode {
    /// The primary contour followed by every compound `subpaths` contour.
    pub fn contours(&self) -> impl Iterator<Item = (&[PathAnchor], bool)> {
        std::iter::once((self.anchors.as_slice(), self.closed)).chain(
            self.subpaths
                .iter()
                .flatten()
                .map(|sp| (sp.anchors.as_slice(), sp.closed)),
        )
    }

    pub fn is_evenodd(&self) -> bool {
        self.fill_rule == Some(FillRule::Evenodd)
    }

    /// Exact tight local bounding box (mm) over all contours, solving `B'(t) = 0` per axis.
    pub fn local_bounds(&self) -> Option<BoxMm> {
        self.contours()
            .filter_map(|(anchors, closed)| contour_bounds(anchors, closed))
            .reduce(|a, b| a.union(&b))
    }
}

fn contour_bounds(anchors: &[PathAnchor], closed: bool) -> Option<BoxMm> {
    if anchors.is_empty() {
        return None;
    }
    let mut min_x = f64::INFINITY;
    let mut min_y = f64::INFINITY;
    let mut max_x = f64::NEG_INFINITY;
    let mut max_y = f64::NEG_INFINITY;
    let mut include = |x: f64, y: f64| {
        min_x = min_x.min(x);
        min_y = min_y.min(y);
        max_x = max_x.max(x);
        max_y = max_y.max(y);
    };
    for a in anchors {
        include(a.x, a.y);
    }
    let n = anchors.len();
    let seg_count = if closed && n >= 2 { n } else { n.saturating_sub(1) };
    for i in 0..seg_count {
        let a = &anchors[i];
        let b = &anchors[(i + 1) % n];
        let p0 = [a.x, a.y];
        let c1 = [a.out_x.unwrap_or(a.x), a.out_y.unwrap_or(a.y)];
        let c2 = [b.in_x.unwrap_or(b.x), b.in_y.unwrap_or(b.y)];
        let p3 = [b.x, b.y];
        for axis in 0..2 {
            // Derivative of cubic Bézier: 3 * (at^2 + 2bt + c) = 0
            let qa = -p0[axis] + 3.0 * c1[axis] - 3.0 * c2[axis] + p3[axis];
            let qb = 2.0 * (p0[axis] - 2.0 * c1[axis] + c2[axis]);
            let qc = c1[axis] - p0[axis];
            let mut roots = [f64::NAN; 2];
            let mut rcount = 0usize;
            if qa.abs() < 1e-12 {
                if qb.abs() > 1e-12 {
                    roots[0] = -qc / qb;
                    rcount = 1;
                }
            } else {
                let disc = qb * qb - 4.0 * qa * qc;
                if disc >= 0.0 {
                    let s = disc.sqrt();
                    roots[0] = (-qb - s) / (2.0 * qa);
                    roots[1] = (-qb + s) / (2.0 * qa);
                    rcount = 2;
                }
            }
            for &t in &roots[..rcount] {
                if t > 0.0 && t < 1.0 {
                    let pt = cubic_point(p0, c1, c2, p3, t);
                    include(pt[0], pt[1]);
                }
            }
        }
    }
    Some(BoxMm {
        x: min_x,
        y: min_y,
        w: (max_x - min_x).max(0.0),
        h: (max_y - min_y).max(0.0),
    })
}

node_struct!(
    /// BioSuite (or local raster) linked panel.
    LinkedPanelNode,
    pose {
        source_id: Id,
        width_mm: f64,
        height_mm: f64,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        crop_rect: Option<NormRect>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        clip_shape: Option<PanelClipShape>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        clip_radius_mm: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        zoom_source: Option<ZoomSource>,
    }
);
node_struct!(
    /// Group, optionally a lettered panel frame.
    GroupNode, pose {
        children: Vec<Id>,
        #[serde(deserialize_with = "nullable")]
        panel: Option<Panel>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        clip_child_id: Option<Id>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        symbol_ref: Option<Id>,
        #[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]
        repeat: Option<RepeatSpec>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        boolean_op: Option<BooleanOpKind>,
    }
);

node_struct!(
    /// Pure-Rust 3D-to-2D PDB / mmCIF / AlphaFold parametric protein projector node (`V4`).
    ParametricProteinNode,
    pose {
        width_mm: f64,
        height_mm: f64,
        pdb_or_cif: String,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        format: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        render_style: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        color_mode: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        camera_quat: Option<[f64; 4]>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        zoom: Option<f64>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        pinned_residues: Option<Vec<String>>,
    }
);

impl ParametricProteinNode {
    /// Build a `figsmith_bio::protein::ProteinSpec` from this node's parameters.
    pub fn to_protein_spec(&self) -> Result<figsmith_bio::protein::ProteinSpec, String> {
        use figsmith_bio::protein::{
            CameraProjection, ProteinColorMode, ProteinRenderStyle, ProteinSpec, StructureFormat,
        };
        let format = match self.format.as_deref() {
            None => None,
            Some("pdb" | "PDB") => Some(StructureFormat::Pdb),
            Some("mmcif" | "cif" | "MMCIF" | "CIF") => Some(StructureFormat::MmCif),
            Some(other) => return Err(format!("unknown protein format '{other}'")),
        };
        let style = match self.render_style.as_deref() {
            None | Some("cartoon_ribbon") => ProteinRenderStyle::CartoonRibbon,
            Some("goodsell_silhouette") => ProteinRenderStyle::GoodsellSilhouette,
            Some("backbone_tube") => ProteinRenderStyle::BackboneTube,
            Some("surface_dots") => ProteinRenderStyle::SurfaceDots,
            Some(other) => return Err(format!("unknown protein render_style '{other}'")),
        };
        let color_mode = match self.color_mode.as_deref() {
            None | Some("secondary_structure") => ProteinColorMode::SecondaryStructure,
            Some("alphafold_plddt") => ProteinColorMode::AlphaFoldPlddt,
            Some("chain") => ProteinColorMode::Chain,
            Some("hydrophobicity") => ProteinColorMode::Hydrophobicity,
            Some("monochrome") => ProteinColorMode::Monochrome,
            Some(other) => return Err(format!("unknown protein color_mode '{other}'")),
        };
        let mut cam = CameraProjection::identity();
        if let Some(q) = self.camera_quat {
            cam.quat = q;
        }
        if let Some(z) = self.zoom {
            cam.zoom = z;
        }
        let mut spec = ProteinSpec::new(self.pdb_or_cif.clone())
            .with_style(style)
            .with_color_mode(color_mode)
            .with_camera(cam);
        spec.format = format;
        if let Some(anchors) = &self.pinned_residues {
            spec.anchor_queries = anchors.clone();
        }
        Ok(spec)
    }
}

literal_enum!(
    /// Supported pure-Rust scientific plot types for [`DataBoundPlotNode`].
    DataPlotKind {
        Scatter = "scatter",
        Volcano = "volcano",
        DotPlot = "dot_plot",
        ViolinBox = "violin_box",
        KaplanMeier = "kaplan_meier",
        DoseResponse = "dose_response",
        BarPoints = "bar_points",
    }
);

literal_enum!(
    /// Marker geometry for [`DataPlotSeries`].
    DataPlotShape {
        Circle = "circle",
        Square = "square",
        Triangle = "triangle",
        Diamond = "diamond",
    }
);

/// Single observation inside a [`DataPlotSeries`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DataPlotPoint {
    pub x: f64,
    pub y: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub size: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub highlight: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub y_low: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub y_high: Option<f64>,
}

/// Named plotted data series inside a [`DataBoundPlotNode`].
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DataPlotSeries {
    pub id: String,
    pub label: String,
    pub color: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub shape: Option<DataPlotShape>,
    pub points: Vec<DataPlotPoint>,
}

/// Optional vertical (`"x"`) or horizontal (`"y"`) threshold / reference line on a plot.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DataPlotRefLine {
    pub axis: String,
    pub value: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub label: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub dashed: Option<bool>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub color: Option<String>,
}

node_struct!(
    /// Pure-Rust publication-grade live data-bound plot node (`type: "data_plot"`).
    DataBoundPlotNode,
    pose {
        width_mm: f64,
        height_mm: f64,
        plot_kind: DataPlotKind,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        title: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        x_label: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        y_label: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        show_individuals: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        show_legend: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        show_trend: Option<bool>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        x_range: Option<[f64; 2]>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        y_range: Option<[f64; 2]>,
        series: Vec<DataPlotSeries>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        reference_lines: Option<Vec<DataPlotRefLine>>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        source_file: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        source_sha256: Option<String>,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        font_size_pt: Option<f64>,
    }
);

impl DataBoundPlotNode {
    /// Effective typography size in points (defaults to `7.5 pt`).
    pub fn effective_font_size_pt(&self) -> f64 {
        self.font_size_pt.unwrap_or(DEFAULT_DATA_PLOT_FONT_PT)
    }

    /// Whether individual points are overlaid (defaults to `true`).
    pub fn effective_show_individuals(&self) -> bool {
        self.show_individuals.unwrap_or(true)
    }

    /// Whether the legend strip is rendered (defaults to `true`).
    pub fn effective_show_legend(&self) -> bool {
        self.show_legend.unwrap_or(true)
    }

    /// Whether an OLS linear trend line is overlaid (defaults to `false`).
    pub fn effective_show_trend(&self) -> bool {
        self.show_trend.unwrap_or(false)
    }

    /// Total number of points across all series in this plot node.
    pub fn total_points(&self) -> usize {
        self.series.iter().map(|s| s.points.len()).sum()
    }
}
node_struct!(
    /// Calibrated scale bar attached to a linked panel (no pose).
    ScaleBarNode,
    nopose {
        panel_id: Id,
        length_um: f64,
        unit: ScaleUnit,
        corner: Corner,
        inset_mm: Point,
        ink: Paint,
        stroke_pt: f64,
        font_pt: f64,
    }
);

/// Canonical scene node variants (§3 + Pro Vector `vector_path`), internally tagged by `type`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum SceneNode {
    #[serde(rename = "icon")]
    Icon(IconNode),
    #[serde(rename = "parametric_membrane")]
    Membrane(ParametricMembraneNode),
    #[serde(rename = "parametric_dna")]
    Dna(ParametricDnaNode),
    #[serde(rename = "parametric_protein")]
    ParametricProtein(ParametricProteinNode),
    #[serde(rename = "data_plot")]
    DataPlot(DataBoundPlotNode),
    #[serde(rename = "microplate")]
    Microplate(MicroplateNode),
    #[serde(rename = "labware")]
    Labware(LabwareNode),
    #[serde(rename = "connector")]
    Connector(ConnectorNode),
    #[serde(rename = "text")]
    Text(TextNode),
    #[serde(rename = "shape")]
    Shape(ShapeNode),
    #[serde(rename = "vector_path")]
    VectorPath(VectorPathNode),
    #[serde(rename = "linked_panel")]
    LinkedPanel(LinkedPanelNode),
    #[serde(rename = "group")]
    Group(GroupNode),
    #[serde(rename = "scale_bar")]
    ScaleBar(ScaleBarNode),
}

macro_rules! each_node {
    ($node:expr, $n:ident => $e:expr) => {
        match $node {
            SceneNode::Icon($n) => $e,
            SceneNode::Membrane($n) => $e,
            SceneNode::Dna($n) => $e,
            SceneNode::ParametricProtein($n) => $e,
            SceneNode::DataPlot($n) => $e,
            SceneNode::Microplate($n) => $e,
            SceneNode::Labware($n) => $e,
            SceneNode::Connector($n) => $e,
            SceneNode::Text($n) => $e,
            SceneNode::Shape($n) => $e,
            SceneNode::VectorPath($n) => $e,
            SceneNode::LinkedPanel($n) => $e,
            SceneNode::Group($n) => $e,
            SceneNode::ScaleBar($n) => $e,
        }
    };
}

macro_rules! each_posed {
    ($node:expr, $n:ident => $e:expr, $none:expr) => {
        match $node {
            SceneNode::Icon($n) => $e,
            SceneNode::Membrane($n) => $e,
            SceneNode::Dna($n) => $e,
            SceneNode::ParametricProtein($n) => $e,
            SceneNode::DataPlot($n) => $e,
            SceneNode::Microplate($n) => $e,
            SceneNode::Labware($n) => $e,
            SceneNode::Text($n) => $e,
            SceneNode::Shape($n) => $e,
            SceneNode::VectorPath($n) => $e,
            SceneNode::LinkedPanel($n) => $e,
            SceneNode::Group($n) => $e,
            SceneNode::Connector(_) | SceneNode::ScaleBar(_) => $none,
        }
    };
}

/// `Pose = {originMm, rotationDeg, scale}` plus optional non-uniform scale and shear.
///
/// Effective axis scales are `scale * scaleX.unwrap_or(1)` and `scale * scaleY.unwrap_or(1)`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Pose {
    pub origin_mm: Point,
    pub rotation_deg: f64,
    pub scale: f64,
    pub scale_x: Option<f64>,
    pub scale_y: Option<f64>,
    pub skew_x_deg: Option<f64>,
    pub skew_y_deg: Option<f64>,
}

impl Pose {
    /// Pose without non-uniform scale or shear.
    pub fn uniform(origin_mm: Point, rotation_deg: f64, scale: f64) -> Pose {
        Pose {
            origin_mm,
            rotation_deg,
            scale,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
        }
    }

    /// True when only the uniform V1 `scale` applies.
    pub fn is_uniform(&self) -> bool {
        self.scale_x.is_none()
            && self.scale_y.is_none()
            && self.skew_x_deg.is_none()
            && self.skew_y_deg.is_none()
    }

    /// Smallest linear magnification of this pose: `scale` when uniform, else the minimum
    /// singular value, so audits of squeezed type and strokes stay conservative.
    pub fn min_scale(&self) -> f64 {
        if self.is_uniform() {
            self.scale
        } else {
            crate::spatial::pose_affine(self).singular_values().0
        }
    }
}

impl SceneNode {
    pub fn id(&self) -> &Id {
        each_node!(self, n => &n.id)
    }
    pub fn name(&self) -> &str {
        each_node!(self, n => &n.name)
    }
    pub fn visible(&self) -> bool {
        each_node!(self, n => n.visible)
    }
    pub fn locked(&self) -> bool {
        each_node!(self, n => n.locked)
    }
    pub fn opacity(&self) -> f64 {
        each_node!(self, n => n.opacity)
    }
    pub fn credit_ids(&self) -> &[Id] {
        each_node!(self, n => &n.credit_ids)
    }
    /// Blend mode, with the no-op `normal` reported as `None`.
    pub fn blend_mode(&self) -> Option<BlendMode> {
        each_node!(self, n => n.blend_mode).filter(|b| *b != BlendMode::Normal)
    }
    /// Optional V4 80/15/5 focal-salience visual role.
    pub fn visual_role(&self) -> Option<VisualRole> {
        each_node!(self, n => n.visual_role)
    }
    /// Optional V4 filter-free editorial shader name (`"ambient_contact" | "rim_bevel" | "stipple"`).
    pub fn editorial_shader(&self) -> Option<&str> {
        each_node!(self, n => n.editorial_shader.as_deref())
    }
    pub fn set_visible(&mut self, v: bool) {
        each_node!(self, n => n.visible = v)
    }
    pub fn set_locked(&mut self, v: bool) {
        each_node!(self, n => n.locked = v)
    }
    pub fn set_opacity(&mut self, v: f64) {
        each_node!(self, n => n.opacity = v)
    }
    /// Wire tag of this variant.
    pub fn type_name(&self) -> &'static str {
        match self {
            SceneNode::Icon(_) => "icon",
            SceneNode::Membrane(_) => "parametric_membrane",
            SceneNode::Dna(_) => "parametric_dna",
            SceneNode::ParametricProtein(_) => "parametric_protein",
            SceneNode::DataPlot(_) => "data_plot",
            SceneNode::Microplate(_) => "microplate",
            SceneNode::Labware(_) => "labware",
            SceneNode::Connector(_) => "connector",
            SceneNode::Text(_) => "text",
            SceneNode::Shape(_) => "shape",
            SceneNode::VectorPath(_) => "vector_path",
            SceneNode::LinkedPanel(_) => "linked_panel",
            SceneNode::Group(_) => "group",
            SceneNode::ScaleBar(_) => "scale_bar",
        }
    }
    pub fn pose(&self) -> Option<Pose> {
        each_posed!(self, n => Some(Pose {
            origin_mm: n.origin_mm,
            rotation_deg: n.rotation_deg,
            scale: n.scale,
            scale_x: n.scale_x,
            scale_y: n.scale_y,
            skew_x_deg: n.skew_x_deg,
            skew_y_deg: n.skew_y_deg,
        }), None)
    }
    pub fn set_pose(&mut self, p: Pose) -> bool {
        each_posed!(self, n => {
            n.origin_mm = p.origin_mm;
            n.rotation_deg = p.rotation_deg;
            n.scale = p.scale;
            n.scale_x = p.scale_x;
            n.scale_y = p.scale_y;
            n.skew_x_deg = p.skew_x_deg;
            n.skew_y_deg = p.skew_y_deg;
            true
        }, false)
    }
    pub fn flip_x(&self) -> bool {
        each_posed!(self, n => n.flip_x, false)
    }
    pub fn flip_y(&self) -> bool {
        each_posed!(self, n => n.flip_y, false)
    }
    pub fn shadow(&self) -> bool {
        each_posed!(self, n => n.shadow, false)
    }
    pub fn set_flip_x(&mut self, v: bool) -> bool {
        each_posed!(self, n => { n.flip_x = v; true }, false)
    }
    pub fn set_flip_y(&mut self, v: bool) -> bool {
        each_posed!(self, n => { n.flip_y = v; true }, false)
    }
    pub fn set_shadow(&mut self, v: bool) -> bool {
        each_posed!(self, n => { n.shadow = v; true }, false)
    }
    /// Connectors and scale bars derive geometry and have no pose.
    pub fn is_derived(&self) -> bool {
        matches!(self, SceneNode::Connector(_) | SceneNode::ScaleBar(_))
    }
    pub fn children(&self) -> &[Id] {
        match self {
            SceneNode::Group(g) => &g.children,
            _ => &[],
        }
    }
}

// ---------------------------------------------------------------------------------------------
// Attribution and provenance (§4)
// ---------------------------------------------------------------------------------------------

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CreditPort {
    pub name: Id,
    pub x: f64,
    pub y: f64,
}

/// Credit ledger record. Manifest snake_case is preserved exactly (plus `viewBox`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Credit {
    pub id: Id,
    pub title: String,
    pub source: String,
    pub source_url: String,
    pub author: String,
    pub spdx: License,
    pub zero_attribution_eligible: bool,
    pub normalization_tier: NormalizationTier,
    pub sha256_raw: HashHex,
    pub sha256_norm: HashHex,
    pub sha256_verbatim: HashHex,
    pub modifications_history: Vec<String>,
    pub tags: Vec<String>,
    #[serde(rename = "viewBox")]
    pub view_box: [f64; 2],
    pub ports: Vec<CreditPort>,
    pub notice: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Selector {
    pub app: App,
    pub file: String,
    pub kind: SelectorKind,
    pub key: Id,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub artifact_id: Option<Id>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Media {
    pub mime: Mime,
    pub sha256: HashHex,
    pub bytes: u64,
    #[serde(deserialize_with = "nullable")]
    pub native_px: Option<[u32; 2]>,
    #[serde(deserialize_with = "nullable")]
    pub um_per_px: Option<f64>,
    pub embedded_bar_verified: bool,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct UpstreamFinding {
    pub code: Id,
    pub severity: UpstreamSeverity,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Evidence {
    pub source_sha256: HashHex,
    pub raw_input_sha256s: Vec<HashHex>,
    #[serde(deserialize_with = "nullable")]
    pub repro_script_sha256: Option<HashHex>,
    pub app_version: String,
    pub modality: Modality,
    #[serde(deserialize_with = "nullable")]
    pub audit: Option<Vec<UpstreamFinding>>,
    pub media: Media,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RenderSpec {
    pub preset: Preset,
    pub width_mm: f64,
    pub height_mm: f64,
    pub dpi: u32,
    pub format: RenderFormat,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Source {
    pub selector: Selector,
    pub render: RenderSpec,
    pub history: Vec<Evidence>,
}

impl Source {
    /// The last history entry drives the figure (§4).
    pub fn current(&self) -> Option<&Evidence> {
        self.history.last()
    }
}

/// §4 / OSI v2 producer/selector-kind registry (`P0-FS-5`: open studio slugs + local SVG panels).
pub fn selector_kind_allowed(app: &App, kind: SelectorKind) -> bool {
    match app {
        App::Pstash => matches!(kind, SelectorKind::Map | SelectorKind::Panel),
        App::Flowcyto => matches!(kind, SelectorKind::Gate | SelectorKind::Plot | SelectorKind::Panel),
        App::Sigcurve => matches!(kind, SelectorKind::Plot | SelectorKind::Plate | SelectorKind::Panel),
        App::Pixelogy => matches!(kind, SelectorKind::Panel | SelectorKind::Image),
        App::Bondsmith => matches!(kind, SelectorKind::Map | SelectorKind::Plot | SelectorKind::Panel | SelectorKind::Image),
        App::Cytocount => matches!(kind, SelectorKind::Plot | SelectorKind::Plate | SelectorKind::Panel | SelectorKind::Image),
        App::LabSkills => matches!(kind, SelectorKind::Plot | SelectorKind::Plate | SelectorKind::Panel | SelectorKind::Image),
        App::Local => matches!(kind, SelectorKind::Image | SelectorKind::Panel | SelectorKind::Plot | SelectorKind::Map | SelectorKind::Gate),
        App::Other(_) => true,
    }
}

/// Workspace-relative path rules shared by selectors and save/export files (§4, §7 `$defs.file`).
/// Accepts relative paths and OSI v2 `vault://<relative>` URIs while strictly forbidding `..`,
/// backslashes, NUL bytes, double slashes, or any other URI/drive `:` prefix (`P0-FS-5`).
pub fn is_valid_workspace_file(s: &str) -> bool {
    if s.is_empty() || s.len() > 1024 {
        return false;
    }
    let rel = s.strip_prefix("vault://").unwrap_or(s);
    if rel.is_empty() || rel.starts_with('/') || rel.ends_with('/') {
        return false;
    }
    if rel.contains('\\') || rel.contains('\0') || rel.contains(':') || rel.contains("//") {
        return false;
    }
    rel.split('/').all(|c| !c.is_empty() && c != "." && c != "..")
}

// ---------------------------------------------------------------------------------------------
// Scene tree walk (§3)
// ---------------------------------------------------------------------------------------------

/// Where a node is attached.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub enum ParentRef {
    /// Root of the given layer (all layer roots share the page as their sibling scope).
    Layer(Id),
    Group(Id),
}

impl ParentRef {
    /// Sibling scope key: the page for layer roots, else the group ID.
    pub fn scope(&self) -> Option<&Id> {
        match self {
            ParentRef::Layer(_) => None,
            ParentRef::Group(g) => Some(g),
        }
    }
}

/// Resolved paint traversal: back-to-front, depth-first.
#[derive(Debug, Clone, Default)]
pub struct SceneTree {
    /// Node IDs in paint order (preorder, groups before their children).
    pub order: Vec<Id>,
    pub parent: BTreeMap<Id, ParentRef>,
    pub layer_of: BTreeMap<Id, Id>,
    pub depth: BTreeMap<Id, usize>,
}

impl SceneTree {
    pub fn build(doc: &FigSmithDocV1) -> Result<SceneTree, Failure> {
        let mut t = SceneTree::default();
        let mut seen: BTreeSet<Id> = BTreeSet::new();
        for (li, layer) in doc.layers.iter().enumerate() {
            for (ri, root) in layer.roots.iter().enumerate() {
                let ptr = format!("/layers/{li}/roots/{ri}");
                t.visit(
                    doc,
                    root,
                    ParentRef::Layer(layer.id.clone()),
                    &layer.id,
                    1,
                    &mut seen,
                    &ptr,
                )?;
            }
        }
        if let Some(orphan) = doc.nodes.keys().find(|k| !seen.contains(*k)) {
            return Err(Failure::invalid(format!("/nodes/{orphan}")));
        }
        Ok(t)
    }

    #[allow(clippy::too_many_arguments)]
    fn visit(
        &mut self,
        doc: &FigSmithDocV1,
        nid: &Id,
        parent: ParentRef,
        layer: &Id,
        depth: usize,
        seen: &mut BTreeSet<Id>,
        ptr: &str,
    ) -> Result<(), Failure> {
        if depth > MAX_DEPTH {
            return Err(Failure::new(FailureCode::Limit, ptr));
        }
        let node = doc.nodes.get(nid).ok_or_else(|| Failure::invalid(ptr))?;
        if !seen.insert(nid.clone()) {
            // Occurs twice (duplicate placement or cycle).
            return Err(Failure::invalid(ptr));
        }
        self.order.push(nid.clone());
        self.parent.insert(nid.clone(), parent);
        self.layer_of.insert(nid.clone(), layer.clone());
        self.depth.insert(nid.clone(), depth);
        for (ci, child) in node.children().iter().enumerate() {
            let cptr = format!("/nodes/{nid}/children/{ci}");
            self.visit(
                doc,
                child,
                ParentRef::Group(nid.clone()),
                layer,
                depth + 1,
                seen,
                &cptr,
            )?;
        }
        Ok(())
    }

    /// Ancestor groups from the node's parent up to the root.
    pub fn ancestors(&self, nid: &Id) -> Vec<Id> {
        let mut out = Vec::new();
        let mut cur = self.parent.get(nid);
        while let Some(ParentRef::Group(g)) = cur {
            out.push(g.clone());
            cur = self.parent.get(g);
        }
        out
    }

    /// Effective visibility: AND over node, ancestors and layer.
    pub fn effective_visible(&self, doc: &FigSmithDocV1, nid: &Id) -> bool {
        let Some(n) = doc.nodes.get(nid) else {
            return false;
        };
        if !n.visible() {
            return false;
        }
        for a in self.ancestors(nid) {
            if !doc.nodes.get(&a).map(|g| g.visible()).unwrap_or(false) {
                return false;
            }
        }
        let layer = self.layer_of.get(nid);
        doc.layers
            .iter()
            .find(|l| Some(&l.id) == layer)
            .map(|l| l.visible)
            .unwrap_or(false)
    }

    /// Effective lock: OR over node, ancestors and layer.
    pub fn effective_locked(&self, doc: &FigSmithDocV1, nid: &Id) -> bool {
        let Some(n) = doc.nodes.get(nid) else {
            return false;
        };
        if n.locked() {
            return true;
        }
        for a in self.ancestors(nid) {
            if doc.nodes.get(&a).map(|g| g.locked()).unwrap_or(false) {
                return true;
            }
        }
        let layer = self.layer_of.get(nid);
        doc.layers
            .iter()
            .find(|l| Some(&l.id) == layer)
            .map(|l| l.locked)
            .unwrap_or(false)
    }

    /// Effective opacity: product over the node and its ancestors.
    pub fn effective_opacity(&self, doc: &FigSmithDocV1, nid: &Id) -> f64 {
        let mut o = doc.nodes.get(nid).map(|n| n.opacity()).unwrap_or(0.0);
        for a in self.ancestors(nid) {
            o *= doc.nodes.get(&a).map(|g| g.opacity()).unwrap_or(0.0);
        }
        o
    }

    pub fn same_scope(&self, a: &Id, b: &Id) -> bool {
        match (self.parent.get(a), self.parent.get(b)) {
            (Some(pa), Some(pb)) => pa.scope() == pb.scope(),
            _ => false,
        }
    }
}

// ---------------------------------------------------------------------------------------------
// Semantic validation (§§1–4)
// ---------------------------------------------------------------------------------------------

/// Standard ports on every anchorable node (§3).
pub const STANDARD_PORTS: [&str; 4] = ["north", "east", "south", "west"];

/// Panel badge letter sequence: `a..z, aa..` (or uppercase equivalents).
pub fn panel_letter(index: usize, case: LabelCase) -> String {
    // bijective base-26: 0 -> a, 25 -> z, 26 -> aa
    let mut n = index + 1;
    let mut s = Vec::new();
    while n > 0 {
        n -= 1;
        s.push(b'a' + (n % 26) as u8);
        n /= 26;
    }
    s.reverse();
    let out = String::from_utf8(s).unwrap_or_default();
    match case {
        LabelCase::Lower => out,
        LabelCase::Upper => out.to_ascii_uppercase(),
    }
}

fn is_letter_label(s: &str) -> bool {
    !s.is_empty()
        && s.len() <= 4
        && (s.bytes().all(|c| c.is_ascii_lowercase()) || s.bytes().all(|c| c.is_ascii_uppercase()))
}

struct V<'a> {
    /// Node namespace being checked: the page, or a symbol wrapped as a one-layer document.
    doc: &'a FigSmithDocV1,
    /// The persisted document, which owns the ledgers and the symbol table.
    root: &'a FigSmithDocV1,
}

type VResult = Result<(), Failure>;

fn fail(ptr: impl Into<String>) -> Failure {
    Failure::invalid(ptr)
}

impl<'a> V<'a> {
    fn finite(&self, p: &str, v: f64) -> VResult {
        if v.is_finite() {
            Ok(())
        } else {
            Err(fail(p))
        }
    }
    /// Absolute mm coordinate: ≤3 dp, |v| ≤ 100000.
    fn coord(&self, p: &str, v: f64) -> VResult {
        self.finite(p, v)?;
        if v.abs() > MAX_ABS_MM || !has_max_dp(v, 3) {
            return Err(fail(p));
        }
        Ok(())
    }
    fn point(&self, p: &str, v: Point) -> VResult {
        self.coord(&format!("{p}/0"), v[0])?;
        self.coord(&format!("{p}/1"), v[1])
    }
    /// mm length in [lo, hi] (inclusive) with ≤3 dp.
    fn mm(&self, p: &str, v: f64, lo: f64, hi: f64, positive: bool) -> VResult {
        self.coord(p, v)?;
        if v < lo || v > hi || (positive && v <= 0.0) {
            return Err(fail(p));
        }
        Ok(())
    }
    fn pt(&self, p: &str, v: f64) -> VResult {
        self.finite(p, v)?;
        if v <= 0.0 || v > 10_000.0 || !has_max_dp(v, 3) {
            return Err(fail(p));
        }
        Ok(())
    }
    fn unit(&self, p: &str, v: f64) -> VResult {
        self.finite(p, v)?;
        if !(0.0..=1.0).contains(&v) || !has_max_dp(v, 6) {
            return Err(fail(p));
        }
        Ok(())
    }
    fn deg(&self, p: &str, v: f64) -> VResult {
        self.finite(p, v)?;
        if !(-180.0..180.0).contains(&v) || !has_max_dp(v, 3) {
            return Err(fail(p));
        }
        Ok(())
    }
    fn other(&self, p: &str, v: f64) -> VResult {
        self.finite(p, v)?;
        if !has_max_dp(v, 6) {
            return Err(fail(p));
        }
        Ok(())
    }
    fn int(&self, p: &str, v: u64) -> VResult {
        if v > MAX_INT {
            return Err(fail(p));
        }
        Ok(())
    }

    /// Finite number in [lo, hi] (exclusive of `lo` when `above`) with ≤`dp` decimals.
    fn range(&self, p: &str, v: f64, lo: f64, hi: f64, above: bool, dp: u32) -> VResult {
        self.finite(p, v)?;
        if v < lo || v > hi || (above && v <= lo) || !has_max_dp(v, dp) {
            return Err(fail(p));
        }
        Ok(())
    }
    /// Short display name without control characters.
    fn name(&self, p: &str, v: &str) -> VResult {
        if v.chars().count() > 120 || v.chars().any(|c| c.is_control()) {
            return Err(fail(p));
        }
        Ok(())
    }

    fn guides(&self, p: &str, guides: &[ArtboardGuide]) -> VResult {
        if guides.len() > 256 {
            return Err(fail(p));
        }
        let mut ids = BTreeSet::new();
        for (i, g) in guides.iter().enumerate() {
            if !ids.insert(&g.id) {
                return Err(fail(format!("{p}/{i}/id")));
            }
            self.coord(&format!("{p}/{i}/posMm"), g.pos_mm)?;
        }
        Ok(())
    }

    fn norm_rect(&self, p: &str, r: &NormRect) -> VResult {
        self.unit(&format!("{p}/x"), r.x)?;
        self.unit(&format!("{p}/y"), r.y)?;
        self.range(&format!("{p}/w"), r.w, 0.0, 1.0, true, 6)?;
        self.range(&format!("{p}/h"), r.h, 0.0, 1.0, true, 6)?;
        if r.x + r.w > 1.0001 {
            return Err(fail(format!("{p}/w")));
        }
        if r.y + r.h > 1.0001 {
            return Err(fail(format!("{p}/h")));
        }
        Ok(())
    }

    fn gradient(&self, p: &str, g: &FillGradient) -> VResult {
        match g {
            FillGradient::Linear { angle_deg, .. } => {
                self.range(&format!("{p}/angleDeg"), *angle_deg, -180.0, 360.0, false, 3)?;
            }
            FillGradient::Radial {
                cx, cy, fx, fy, r, ..
            } => {
                for (k, v) in [("cx", cx), ("cy", cy), ("fx", fx), ("fy", fy)] {
                    if let Some(v) = v {
                        self.unit(&format!("{p}/{k}"), *v)?;
                    }
                }
                if let Some(r) = r {
                    self.range(&format!("{p}/r"), *r, 0.0, 1.0, true, 6)?;
                }
            }
        }
        let stops = g.stops();
        if !(2..=16).contains(&stops.len()) {
            return Err(fail(format!("{p}/stops")));
        }
        for (i, s) in stops.iter().enumerate() {
            self.unit(&format!("{p}/stops/{i}/offset"), s.offset)?;
            if i > 0 && s.offset < stops[i - 1].offset {
                return Err(fail(format!("{p}/stops/{i}/offset")));
            }
            if let Some(o) = s.opacity {
                self.unit(&format!("{p}/stops/{i}/opacity"), o)?;
            }
        }
        Ok(())
    }

    /// Rich appearance fields shared by `Shape` and `VectorPath`.
    fn appearance(
        &self,
        p: &str,
        gradient: &Option<FillGradient>,
        pattern: &Option<FillPattern>,
        extra: &Option<Vec<ExtraStroke>>,
    ) -> VResult {
        if let Some(g) = gradient {
            self.gradient(&format!("{p}/fillGradient"), g)?;
        }
        if let Some(f) = pattern {
            self.range(
                &format!("{p}/fillPattern/spacingMm"),
                f.spacing_mm,
                0.0,
                20.0,
                true,
                3,
            )?;
            if let Some(v) = f.stroke_pt {
                self.pt(&format!("{p}/fillPattern/strokePt"), v)?;
            }
        }
        let extra = extra.as_deref().unwrap_or_default();
        if extra.len() > 8 {
            return Err(fail(format!("{p}/extraStrokes")));
        }
        for (i, e) in extra.iter().enumerate() {
            let ep = format!("{p}/extraStrokes/{i}");
            self.pt(&format!("{ep}/strokePt"), e.stroke_pt)?;
            if let Some(o) = e.opacity {
                self.unit(&format!("{ep}/opacity"), o)?;
            }
            let dash = e.dash.as_deref().unwrap_or_default();
            if dash.len() > 16 {
                return Err(fail(format!("{ep}/dash")));
            }
            for (j, d) in dash.iter().enumerate() {
                self.range(&format!("{ep}/dash/{j}"), *d, 0.001, 1000.0, false, 3)?;
            }
        }
        Ok(())
    }

    fn anchors(&self, p: &str, anchors: &[PathAnchor]) -> VResult {
        if anchors.len() < 2 || anchors.len() > 4096 {
            return Err(fail(p));
        }
        for (i, a) in anchors.iter().enumerate() {
            let ap = format!("{p}/{i}");
            self.coord(&format!("{ap}/x"), a.x)?;
            self.coord(&format!("{ap}/y"), a.y)?;
            for (k, v) in [
                ("inX", a.in_x),
                ("inY", a.in_y),
                ("outX", a.out_x),
                ("outY", a.out_y),
            ] {
                if let Some(v) = v {
                    self.coord(&format!("{ap}/{k}"), v)?;
                }
            }
        }
        Ok(())
    }

    /// A `Shape` or `VectorPath` in this namespace, else on the page (symbols may follow page
    /// paths).
    fn guide_path(&self, p: &str, id: &Id) -> VResult {
        match self.doc.nodes.get(id).or_else(|| self.root.nodes.get(id)) {
            Some(SceneNode::Shape(_) | SceneNode::VectorPath(_)) => Ok(()),
            _ => Err(fail(p)),
        }
    }

    fn repeat(&self, p: &str, r: &RepeatSpec) -> VResult {
        match r {
            RepeatSpec::Radial {
                count,
                radius_mm,
                start_angle_deg,
                ..
            } => {
                if !(2..=64).contains(count) {
                    return Err(fail(format!("{p}/count")));
                }
                self.mm(&format!("{p}/radiusMm"), *radius_mm, 0.0, MAX_ABS_MM, false)?;
                if let Some(a) = start_angle_deg {
                    self.range(&format!("{p}/startAngleDeg"), *a, -180.0, 360.0, false, 3)?;
                }
            }
            RepeatSpec::Grid {
                rows,
                cols,
                gap_x_mm,
                gap_y_mm,
            } => {
                if !(1..=32).contains(rows) {
                    return Err(fail(format!("{p}/rows")));
                }
                if !(1..=32).contains(cols) || rows * cols > 256 {
                    return Err(fail(format!("{p}/cols")));
                }
                self.mm(&format!("{p}/gapXMm"), *gap_x_mm, -1000.0, 1000.0, false)?;
                self.mm(&format!("{p}/gapYMm"), *gap_y_mm, -1000.0, 1000.0, false)?;
            }
            RepeatSpec::Path { path_id, count, .. } => {
                self.guide_path(&format!("{p}/pathId"), path_id)?;
                if !(2..=64).contains(count) {
                    return Err(fail(format!("{p}/count")));
                }
            }
        }
        Ok(())
    }

    fn base(&self, p: &str, key: &Id, n: &SceneNode) -> VResult {
        if n.id() != key {
            return Err(fail(format!("{p}/id")));
        }
        self.unit(&format!("{p}/opacity"), n.opacity())?;
        if let Some(shader) = n.editorial_shader() {
            if !is_valid_editorial_shader(shader) {
                return Err(fail(format!("{p}/editorialShader")));
            }
        }
        let cids = n.credit_ids();
        for (i, c) in cids.iter().enumerate() {
            if !self.root.attribution.contains_key(c) {
                return Err(fail(format!("{p}/creditIds/{i}")));
            }
            if i > 0 && cids[i - 1].as_str().as_bytes() >= c.as_str().as_bytes() {
                return Err(fail(format!("{p}/creditIds/{i}")));
            }
        }
        if let Some(pose) = n.pose() {
            self.point(&format!("{p}/originMm"), pose.origin_mm)?;
            self.deg(&format!("{p}/rotationDeg"), pose.rotation_deg)?;
            self.other(&format!("{p}/scale"), pose.scale)?;
            if pose.scale <= 0.0 || pose.scale > 10_000.0 {
                return Err(fail(format!("{p}/scale")));
            }
            for (k, v) in [("scaleX", pose.scale_x), ("scaleY", pose.scale_y)] {
                if let Some(v) = v {
                    self.range(&format!("{p}/{k}"), v, 0.0, 1000.0, true, 6)?;
                }
            }
            for (k, v) in [("skewXDeg", pose.skew_x_deg), ("skewYDeg", pose.skew_y_deg)] {
                if let Some(v) = v {
                    self.range(&format!("{p}/{k}"), v, -80.0, 80.0, false, 3)?;
                }
            }
            // Two shears together can flatten or mirror the node; keep the Web Studio's bound.
            if let (Some(x), Some(y)) = (pose.skew_x_deg, pose.skew_y_deg) {
                if 1.0 - x.to_radians().tan() * y.to_radians().tan() <= 0.05 {
                    return Err(fail(p));
                }
            }
        }
        Ok(())
    }

    fn spine(&self, p: &str, s: &Spine) -> Result<f64, Failure> {
        if s.segments.is_empty() || s.segments.len() > 256 {
            return Err(fail(format!("{p}/segments")));
        }
        self.point(&format!("{p}/start"), s.start)?;
        for (i, seg) in s.segments.iter().enumerate() {
            self.point(&format!("{p}/segments/{i}/c1"), seg.c1)?;
            self.point(&format!("{p}/segments/{i}/c2"), seg.c2)?;
            self.point(&format!("{p}/segments/{i}/end"), seg.end)?;
        }
        let len = spine_arc_length(s);
        if len <= 0.0 {
            return Err(fail(p));
        }
        if s.closed {
            let last = s.segments.last().map(|x| x.end).unwrap_or(s.start);
            if last != s.start {
                return Err(fail(format!("{p}/closed")));
            }
        }
        Ok(len)
    }

    fn node(&self, tree: &SceneTree, key: &Id, n: &SceneNode) -> VResult {
        let p = format!("/nodes/{key}");
        self.base(&p, key, n)?;
        let doc = self.doc;
        match n {
            SceneNode::Icon(x) => {
                if !x.credit_ids.contains(&x.icon_id) {
                    return Err(fail(format!("{p}/creditIds")));
                }
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, true)?;
                if let Some(hex) = &x.tint_hex {
                    if !is_valid_tint_hex(hex) {
                        return Err(fail(format!("{p}/tintHex")));
                    }
                }
                if let Some(amt) = x.tint_amount {
                    self.other(&format!("{p}/tintAmount"), amt)?;
                    if !(0.0..=0.25).contains(&amt) {
                        return Err(fail(format!("{p}/tintAmount")));
                    }
                }
            }
            SceneNode::Membrane(x) => {
                let len = self.spine(&format!("{p}/spine"), &x.spine)?;
                self.mm(&format!("{p}/thicknessMm"), x.thickness_mm, 0.5, 12.0, true)?;
                self.mm(
                    &format!("{p}/headRadiusMm"),
                    x.head_radius_mm,
                    0.1,
                    2.0,
                    true,
                )?;
                self.mm(&format!("{p}/spacingMm"), x.spacing_mm, 0.2, 6.0, true)?;
                let dia = 2.0 * x.head_radius_mm;
                if dia > x.thickness_mm + 1e-9 || dia > x.spacing_mm + 1e-9 {
                    return Err(fail(format!("{p}/headRadiusMm")));
                }
                let mut icons = BTreeSet::new();
                let mut intervals: Vec<(f64, f64, usize)> = Vec::new();
                for (i, d) in x.docks.iter().enumerate() {
                    let dp = format!("{p}/docks/{i}");
                    self.unit(&format!("{dp}/t"), d.t)?;
                    self.mm(&format!("{dp}/gapMm"), d.gap_mm, 0.1, 60.0, true)?;
                    match doc.nodes.get(&d.icon_id) {
                        Some(
                            SceneNode::Icon(_)
                            | SceneNode::Group(_)
                            | SceneNode::Shape(_)
                            | SceneNode::VectorPath(_),
                        ) if tree.same_scope(&d.icon_id, key) => {}
                        _ => return Err(fail(format!("{dp}/iconId"))),
                    }
                    if !icons.insert(d.icon_id.clone()) {
                        return Err(fail(format!("{dp}/iconId")));
                    }
                    let c = d.t * len;
                    let (a, b) = (c - d.gap_mm / 2.0, c + d.gap_mm / 2.0);
                    if !x.spine.closed && (a < 0.0 || b > len) {
                        return Err(fail(format!("{dp}/gapMm")));
                    }
                    if d.gap_mm >= len {
                        return Err(fail(format!("{dp}/gapMm")));
                    }
                    intervals.push((a, b, i));
                }
                // Reject overlapping gaps (wrap closed curves).
                for i in 0..intervals.len() {
                    for j in (i + 1)..intervals.len() {
                        let (a0, b0, _) = intervals[i];
                        let (a1, b1, k) = intervals[j];
                        let overlap = |s0: f64, e0: f64, s1: f64, e1: f64| s0 < e1 && s1 < e0;
                        let mut hit = overlap(a0, b0, a1, b1);
                        if x.spine.closed {
                            hit |= overlap(a0 + len, b0 + len, a1, b1)
                                || overlap(a0 - len, b0 - len, a1, b1);
                        }
                        if hit {
                            return Err(fail(format!("{p}/docks/{k}")));
                        }
                    }
                }
            }
            SceneNode::Dna(x) => {
                self.spine(&format!("{p}/spine"), &x.spine)?;
                if x.spine.closed {
                    return Err(fail(format!("{p}/spine/closed")));
                }
                self.mm(&format!("{p}/pitchMm"), x.pitch_mm, 1.0, 40.0, true)?;
                self.mm(&format!("{p}/amplitudeMm"), x.amplitude_mm, 0.1, 10.0, true)?;
                if x.phase_deg != 130.0 {
                    return Err(fail(format!("{p}/phaseDeg")));
                }
                if x.bp_per_turn != 10.5 {
                    return Err(fail(format!("{p}/bpPerTurn")));
                }
            }
            SceneNode::ParametricProtein(x) => {
                const MAX_PDB_OR_CIF_BYTES: usize = 16_000_000;
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, true)?;
                self.mm(&format!("{p}/heightMm"), x.height_mm, 0.0, MAX_ABS_MM, true)?;
                let has_illegal_xml_ctrl = x
                    .pdb_or_cif
                    .bytes()
                    .any(|b| b < 0x20 && b != b'\t' && b != b'\n' && b != b'\r');
                if x.pdb_or_cif.trim().is_empty()
                    || x.pdb_or_cif.len() > MAX_PDB_OR_CIF_BYTES
                    || has_illegal_xml_ctrl
                {
                    return Err(fail(format!("{p}/pdbOrCif")));
                }
                if let Some(q) = x.camera_quat {
                    for (i, v) in q.iter().enumerate() {
                        self.finite(&format!("{p}/cameraQuat/{i}"), *v)?;
                    }
                    let norm_sq: f64 = q.iter().map(|v| v * v).sum();
                    let norm = norm_sq.sqrt();
                    if !norm_sq.is_finite() || !norm.is_finite() || norm <= 1e-9 {
                        return Err(fail(format!("{p}/cameraQuat")));
                    }
                }
                if let Some(z) = x.zoom {
                    self.finite(&format!("{p}/zoom"), z)?;
                    if !(0.05..=20.0).contains(&z) {
                        return Err(fail(format!("{p}/zoom")));
                    }
                }
                if x.to_protein_spec().is_err() {
                    return Err(fail(p));
                }
            }
            SceneNode::DataPlot(x) => {
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, true)?;
                self.mm(&format!("{p}/heightMm"), x.height_mm, 0.0, MAX_ABS_MM, true)?;
                if let Some(pt) = x.font_size_pt {
                    self.pt(&format!("{p}/fontSizePt"), pt)?;
                }
                for (field, val) in [
                    ("title", &x.title),
                    ("xLabel", &x.x_label),
                    ("yLabel", &x.y_label),
                ] {
                    if let Some(s) = val {
                        if s.chars().count() > 256 || s.chars().any(|c| c.is_control()) {
                            return Err(fail(format!("{p}/{field}")));
                        }
                    }
                }
                if let Some(sf) = &x.source_file {
                    if sf.chars().count() > 1024 || sf.chars().any(|c| c.is_control()) {
                        return Err(fail(format!("{p}/sourceFile")));
                    }
                }
                if let Some(sha) = &x.source_sha256 {
                    if sha.len() != 64 || !sha.bytes().all(|b| b.is_ascii_hexdigit()) {
                        return Err(fail(format!("{p}/sourceSha256")));
                    }
                }
                for (field, rng) in [("xRange", x.x_range), ("yRange", x.y_range)] {
                    if let Some([lo, hi]) = rng {
                        self.finite(&format!("{p}/{field}/0"), lo)?;
                        self.finite(&format!("{p}/{field}/1"), hi)?;
                        if lo >= hi {
                            return Err(fail(format!("{p}/{field}")));
                        }
                    }
                }
                if x.series.len() > 64 {
                    return Err(fail(format!("{p}/series")));
                }
                let mut total_points = 0usize;
                for (si, s) in x.series.iter().enumerate() {
                    let sp = format!("{p}/series/{si}");
                    if !is_valid_id(&s.id) {
                        return Err(fail(format!("{sp}/id")));
                    }
                    if s.label.chars().count() > 256 || s.label.chars().any(|c| c.is_control()) {
                        return Err(fail(format!("{sp}/label")));
                    }
                    if !is_valid_tint_hex(&s.color) {
                        return Err(fail(format!("{sp}/color")));
                    }
                    total_points = total_points.saturating_add(s.points.len());
                    if total_points > MAX_DATA_PLOT_POINTS {
                        return Err(fail(format!("{p}/series")));
                    }
                    for (pi, pt) in s.points.iter().enumerate() {
                        let pp = format!("{sp}/points/{pi}");
                        self.finite(&format!("{pp}/x"), pt.x)?;
                        self.finite(&format!("{pp}/y"), pt.y)?;
                        if let Some(sz) = pt.size {
                            self.finite(&format!("{pp}/size"), sz)?;
                            if sz < 0.0 {
                                return Err(fail(format!("{pp}/size")));
                            }
                        }
                        if let Some(yl) = pt.y_low {
                            self.finite(&format!("{pp}/yLow"), yl)?;
                        }
                        if let Some(yh) = pt.y_high {
                            self.finite(&format!("{pp}/yHigh"), yh)?;
                        }
                        if let (Some(yl), Some(yh)) = (pt.y_low, pt.y_high) {
                            if yl > yh {
                                return Err(fail(format!("{pp}/yHigh")));
                            }
                        }
                        if let Some(lbl) = &pt.label {
                            if lbl.chars().count() > 256 || lbl.chars().any(|c| c.is_control()) {
                                return Err(fail(format!("{pp}/label")));
                            }
                        }
                    }
                }
                if let Some(ref_lines) = &x.reference_lines {
                    if ref_lines.len() > 64 {
                        return Err(fail(format!("{p}/referenceLines")));
                    }
                    for (ri, rl) in ref_lines.iter().enumerate() {
                        let rp = format!("{p}/referenceLines/{ri}");
                        if rl.axis != "x" && rl.axis != "y" {
                            return Err(fail(format!("{rp}/axis")));
                        }
                        self.finite(&format!("{rp}/value"), rl.value)?;
                        if let Some(lbl) = &rl.label {
                            if lbl.chars().count() > 256 || lbl.chars().any(|c| c.is_control()) {
                                return Err(fail(format!("{rp}/label")));
                            }
                        }
                        if let Some(c) = &rl.color {
                            if !is_valid_tint_hex(c) {
                                return Err(fail(format!("{rp}/color")));
                            }
                        }
                    }
                }
            }
            SceneNode::Microplate(x) => {
                if ![6, 12, 24, 48, 96, 384].contains(&x.format) {
                    return Err(fail(format!("{p}/format")));
                }
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, true)?;
                if x.wells.len() != x.format as usize {
                    return Err(fail(format!("{p}/wells")));
                }
                for (i, w) in x.wells.iter().enumerate() {
                    let wp = format!("{p}/wells/{i}/value");
                    match (w.status, w.value) {
                        (WellStatus::Ok, Some(v)) => {
                            self.other(&wp, v)?;
                            if v.abs() > 1e9 {
                                return Err(fail(wp));
                            }
                        }
                        (WellStatus::Ok, None) => return Err(fail(wp)),
                        (_, Some(_)) => return Err(fail(wp)),
                        (_, None) => {}
                    }
                }
                if let Some(ramp) = &x.color_ramp {
                    if let Some(mn) = ramp.min {
                        self.other(&format!("{p}/colorRamp/min"), mn)?;
                    }
                    if let Some(mx) = ramp.max {
                        self.other(&format!("{p}/colorRamp/max"), mx)?;
                    }
                    if let (Some(mn), Some(mx)) = (ramp.min, ramp.max) {
                        if mn >= mx {
                            return Err(fail(format!("{p}/colorRamp/max")));
                        }
                    }
                }
                if let Some(units) = &x.units {
                    if units.chars().count() > 64 || units.chars().any(|c| c.is_control()) {
                        return Err(fail(format!("{p}/units")));
                    }
                }
                if let Some(sid) = &x.source_id {
                    if sid != key {
                        return Err(fail(format!("{p}/sourceId")));
                    }
                    let src = self
                        .root
                        .provenance
                        .get(sid)
                        .ok_or_else(|| fail(format!("{p}/sourceId")))?;
                    if src.selector.app != App::Sigcurve
                        || src.selector.kind != SelectorKind::Plate
                        || src.render.format != RenderFormat::Plate
                    {
                        return Err(fail(format!("/provenance/{sid}/selector")));
                    }
                }
            }
            SceneNode::Labware(x) => {
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, true)?;
                self.mm(&format!("{p}/heightMm"), x.height_mm, 0.0, MAX_ABS_MM, true)?;
                self.unit(&format!("{p}/fraction"), x.fraction)?;
            }
            SceneNode::Connector(x) => {
                self.pt(&format!("{p}/strokePt"), x.stroke_pt)?;
                if let Some(bend) = x.bend_mm {
                    self.other(&format!("{p}/bendMm"), bend)?;
                    if !(-120.0..=120.0).contains(&bend) {
                        return Err(fail(format!("{p}/bendMm")));
                    }
                }
                if let Some(badge) = &x.badge {
                    if badge.chars().count() > 24 || badge.chars().any(|c| c.is_control()) {
                        return Err(fail(format!("{p}/badge")));
                    }
                }
                if x.from.node_id == x.to.node_id && x.from.port == x.to.port {
                    return Err(fail(format!("{p}/to")));
                }
                for (end, e) in [("from", &x.from), ("to", &x.to)] {
                    let ep = format!("{p}/{end}");
                    let target = doc
                        .nodes
                        .get(&e.node_id)
                        .ok_or_else(|| fail(format!("{ep}/nodeId")))?;
                    if target.is_derived() || &e.node_id == key {
                        return Err(fail(format!("{ep}/nodeId")));
                    }
                    if !tree.same_scope(&e.node_id, key) {
                        return Err(fail(format!("{ep}/nodeId")));
                    }
                    if !node_has_port(self.root, target, e.port.as_str()) {
                        return Err(fail(format!("{ep}/port")));
                    }
                }
            }
            SceneNode::Text(x) => {
                self.pt(&format!("{p}/fontPt"), x.font_pt)?;
                if x.runs.is_empty()
                    || x.runs.len() > 256
                    || x.runs.iter().all(|r| r.text.is_empty())
                {
                    return Err(fail(format!("{p}/runs")));
                }
                for (i, r) in x.runs.iter().enumerate() {
                    if r.text.chars().count() > 4096 {
                        return Err(fail(format!("{p}/runs/{i}/text")));
                    }
                }
                if let Some(f) = &x.font_family {
                    if !is_valid_font_family(f) {
                        return Err(fail(format!("{p}/fontFamily")));
                    }
                }
                if let Some(w) = x.box_width_mm {
                    self.mm(&format!("{p}/boxWidthMm"), w, 0.0, MAX_ABS_MM, true)?;
                }
                if let Some(v) = x.line_height {
                    self.range(&format!("{p}/lineHeight"), v, 0.8, 3.0, false, 6)?;
                }
                if let Some(v) = x.letter_spacing_em {
                    self.range(&format!("{p}/letterSpacingEm"), v, -0.2, 1.0, false, 6)?;
                }
                if let Some(id) = &x.path_id {
                    self.guide_path(&format!("{p}/pathId"), id)?;
                }
                if let Some(v) = x.path_offset {
                    self.unit(&format!("{p}/pathOffset"), v)?;
                }
                if let Some(v) = x.halo_pt {
                    self.pt(&format!("{p}/haloPt"), v)?;
                }
                if let Some(sm) = &x.species_mode {
                    if !is_valid_species_mode(sm) {
                        return Err(fail(format!("{p}/speciesMode")));
                    }
                }
            }
            SceneNode::Shape(x) => {
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, false)?;
                self.mm(
                    &format!("{p}/heightMm"),
                    x.height_mm,
                    0.0,
                    MAX_ABS_MM,
                    false,
                )?;
                self.mm(
                    &format!("{p}/radiusMm"),
                    x.radius_mm,
                    0.0,
                    MAX_ABS_MM,
                    false,
                )?;
                self.finite(&format!("{p}/strokePt"), x.stroke_pt)?;
                if !(0.0..=10_000.0).contains(&x.stroke_pt) || !has_max_dp(x.stroke_pt, 3) {
                    return Err(fail(format!("{p}/strokePt")));
                }
                match x.kind {
                    ShapeKind::Line => {
                        if x.width_mm == 0.0 && x.height_mm == 0.0 {
                            return Err(fail(format!("{p}/widthMm")));
                        }
                    }
                    _ => {
                        if x.width_mm <= 0.0 || x.height_mm <= 0.0 {
                            return Err(fail(format!("{p}/widthMm")));
                        }
                    }
                }
                if x.radius_mm > 0.0
                    && (!matches!(x.kind, ShapeKind::Rect | ShapeKind::Callout)
                        || x.radius_mm > x.width_mm.min(x.height_mm) / 2.0)
                {
                    return Err(fail(format!("{p}/radiusMm")));
                }
                if let Some(cr) = x.corner_radius_mm {
                    self.mm(&format!("{p}/cornerRadiusMm"), cr, 0.0, MAX_ABS_MM, false)?;
                    if x.width_mm > 0.0
                        && x.height_mm > 0.0
                        && cr > x.width_mm.min(x.height_mm) / 2.0
                    {
                        return Err(fail(format!("{p}/cornerRadiusMm")));
                    }
                }
                if let Some(dash) = &x.dash {
                    if dash.is_empty() || dash.len() > 64 {
                        return Err(fail(format!("{p}/dash")));
                    }
                    let mut any_pos = false;
                    for (i, &dv) in dash.iter().enumerate() {
                        self.mm(&format!("{p}/dash/{i}"), dv, 0.0, MAX_ABS_MM, false)?;
                        if dv > 0.0 {
                            any_pos = true;
                        }
                    }
                    if !any_pos {
                        return Err(fail(format!("{p}/dash")));
                    }
                }
                if let Some(sides) = x.sides {
                    if !(3..=64).contains(&sides) {
                        return Err(fail(format!("{p}/sides")));
                    }
                }
                if let Some(ratio) = x.inner_radius_ratio {
                    self.other(&format!("{p}/innerRadiusRatio"), ratio)?;
                    if ratio <= 0.0 || ratio >= 1.0 {
                        return Err(fail(format!("{p}/innerRadiusRatio")));
                    }
                }
                self.appearance(&p, &x.fill_gradient, &x.fill_pattern, &x.extra_strokes)?;
                let visible_stroke = (x.stroke.is_some() && x.stroke_pt > 0.0)
                    || x.extra_strokes.as_ref().is_some_and(|e| !e.is_empty());
                let ok = match x.kind {
                    ShapeKind::Line => visible_stroke,
                    _ => {
                        x.fill.is_some()
                            || x.fill_gradient.is_some()
                            || x.fill_pattern.is_some()
                            || visible_stroke
                    }
                };
                if !ok {
                    return Err(fail(format!("{p}/stroke")));
                }
            }
            SceneNode::VectorPath(x) => {
                self.anchors(&format!("{p}/anchors"), &x.anchors)?;
                let subs = x.subpaths.as_deref().unwrap_or_default();
                if subs.len() > 64 {
                    return Err(fail(format!("{p}/subpaths")));
                }
                for (i, sp) in subs.iter().enumerate() {
                    self.anchors(&format!("{p}/subpaths/{i}/anchors"), &sp.anchors)?;
                }
                self.finite(&format!("{p}/strokePt"), x.stroke_pt)?;
                if !(0.0..=10_000.0).contains(&x.stroke_pt) || !has_max_dp(x.stroke_pt, 3) {
                    return Err(fail(format!("{p}/strokePt")));
                }
                if let Some(dash) = &x.dash {
                    if dash.is_empty() || dash.len() > 64 {
                        return Err(fail(format!("{p}/dash")));
                    }
                    let mut any_pos = false;
                    for (i, &dv) in dash.iter().enumerate() {
                        self.mm(&format!("{p}/dash/{i}"), dv, 0.0, MAX_ABS_MM, false)?;
                        if dv > 0.0 {
                            any_pos = true;
                        }
                    }
                    if !any_pos {
                        return Err(fail(format!("{p}/dash")));
                    }
                }
                self.appearance(&p, &x.fill_gradient, &x.fill_pattern, &x.extra_strokes)?;
                if let Some(profile) = &x.width_profile {
                    if profile.len() < 2 || profile.len() > 128 {
                        return Err(fail(format!("{p}/widthProfile")));
                    }
                    for (i, st) in profile.iter().enumerate() {
                        self.finite(&format!("{p}/widthProfile/{i}/t"), st.t)?;
                        self.finite(&format!("{p}/widthProfile/{i}/leftMm"), st.left_mm)?;
                        self.finite(&format!("{p}/widthProfile/{i}/rightMm"), st.right_mm)?;
                        if !(0.0..=1.0).contains(&st.t) || st.left_mm < 0.0 || st.right_mm < 0.0 {
                            return Err(fail(format!("{p}/widthProfile/{i}")));
                        }
                        if i > 0 && st.t < profile[i - 1].t {
                            return Err(fail(format!("{p}/widthProfile/{i}/t")));
                        }
                    }
                }
                if let Some(angle) = x.nib_angle_deg {
                    self.finite(&format!("{p}/nibAngleDeg"), angle)?;
                    if !(-180.0..=180.0).contains(&angle) {
                        return Err(fail(format!("{p}/nibAngleDeg")));
                    }
                }
                let visible_stroke = (x.stroke.is_some() && x.stroke_pt > 0.0)
                    || x.extra_strokes.as_ref().is_some_and(|e| !e.is_empty());
                if x.fill.is_none()
                    && x.fill_gradient.is_none()
                    && x.fill_pattern.is_none()
                    && !visible_stroke
                {
                    return Err(fail(format!("{p}/stroke")));
                }
            }
            SceneNode::LinkedPanel(x) => {
                self.mm(&format!("{p}/widthMm"), x.width_mm, 0.0, MAX_ABS_MM, true)?;
                self.mm(&format!("{p}/heightMm"), x.height_mm, 0.0, MAX_ABS_MM, true)?;
                if &x.source_id != key || !self.root.provenance.contains_key(&x.source_id) {
                    return Err(fail(format!("{p}/sourceId")));
                }
                let src = &self.root.provenance[&x.source_id];
                if src.selector.kind == SelectorKind::Plate {
                    return Err(fail(format!("/provenance/{key}/selector/kind")));
                }
                if let Some(c) = &x.crop_rect {
                    self.norm_rect(&format!("{p}/cropRect"), c)?;
                }
                if let Some(r) = x.clip_radius_mm {
                    self.mm(&format!("{p}/clipRadiusMm"), r, 0.0, MAX_ABS_MM, false)?;
                }
                if let Some(z) = &x.zoom_source {
                    let zp = format!("{p}/zoomSource");
                    if !matches!(doc.nodes.get(&z.panel_id), Some(SceneNode::LinkedPanel(_))) {
                        return Err(fail(format!("{zp}/panelId")));
                    }
                    self.norm_rect(&format!("{zp}/rectNorm"), &z.rect_norm)?;
                    if let Some(v) = z.stroke_pt {
                        self.pt(&format!("{zp}/strokePt"), v)?;
                    }
                }
            }
            SceneNode::Group(x) => {
                if let Some(panel) = &x.panel {
                    let pp = format!("{p}/panel");
                    self.point(&format!("{pp}/frame"), [panel.frame.x, panel.frame.y])?;
                    self.mm(
                        &format!("{pp}/frame/w"),
                        panel.frame.w,
                        0.0,
                        MAX_ABS_MM,
                        true,
                    )?;
                    self.mm(
                        &format!("{pp}/frame/h"),
                        panel.frame.h,
                        0.0,
                        MAX_ABS_MM,
                        true,
                    )?;
                    self.pt(&format!("{pp}/labelPt"), panel.label_pt)?;
                    self.point(&format!("{pp}/offsetMm"), panel.offset_mm)?;
                    if !is_letter_label(&panel.letter) {
                        return Err(fail(format!("{pp}/letter")));
                    }
                    // Panel frames are non-nested.
                    for a in tree.ancestors(key) {
                        if let Some(SceneNode::Group(g)) = doc.nodes.get(&a) {
                            if g.panel.is_some() {
                                return Err(fail(pp));
                            }
                        }
                    }
                }
                if let Some(c) = &x.clip_child_id {
                    if !x.children.contains(c)
                        || !matches!(
                            doc.nodes.get(c),
                            Some(SceneNode::Shape(_) | SceneNode::VectorPath(_))
                        )
                    {
                        return Err(fail(format!("{p}/clipChildId")));
                    }
                }
                if let Some(sym) = &x.symbol_ref {
                    if self.root.symbol(sym).is_none() {
                        return Err(fail(format!("{p}/symbolRef")));
                    }
                }
                if let Some(rep) = &x.repeat {
                    self.repeat(&format!("{p}/repeat"), rep)?;
                }
            }
            SceneNode::ScaleBar(x) => {
                let target = doc.nodes.get(&x.panel_id);
                if !matches!(target, Some(SceneNode::LinkedPanel(_)))
                    || !tree.same_scope(&x.panel_id, key)
                {
                    return Err(fail(format!("{p}/panelId")));
                }
                self.other(&format!("{p}/lengthUm"), x.length_um)?;
                if x.length_um <= 0.0 || x.length_um > 1e9 {
                    return Err(fail(format!("{p}/lengthUm")));
                }
                for (i, v) in x.inset_mm.iter().enumerate() {
                    self.mm(&format!("{p}/insetMm/{i}"), *v, 0.0, MAX_ABS_MM, false)?;
                }
                self.pt(&format!("{p}/strokePt"), x.stroke_pt)?;
                self.pt(&format!("{p}/fontPt"), x.font_pt)?;
            }
        }
        Ok(())
    }

    fn credit(&self, key: &Id, c: &Credit) -> VResult {
        let p = format!("/attribution/{key}");
        if &c.id != key {
            return Err(fail(format!("{p}/id")));
        }
        for (i, v) in c.view_box.iter().enumerate() {
            self.other(&format!("{p}/viewBox/{i}"), *v)?;
            if *v <= 0.0 {
                return Err(fail(format!("{p}/viewBox/{i}")));
            }
        }
        for (i, port) in c.ports.iter().enumerate() {
            self.other(&format!("{p}/ports/{i}/x"), port.x)?;
            self.other(&format!("{p}/ports/{i}/y"), port.y)?;
        }
        let mut names = BTreeSet::new();
        if !c.ports.iter().all(|pt| names.insert(pt.name.clone())) {
            return Err(fail(format!("{p}/ports")));
        }
        if !sorted_unique(&c.tags) {
            return Err(fail(format!("{p}/tags")));
        }
        Ok(())
    }

    fn source(&self, key: &Id, s: &Source) -> VResult {
        let p = format!("/provenance/{key}");
        let owned = self.root.all_nodes().any(|(id, n)| {
            id == key
                && match n {
                    SceneNode::LinkedPanel(lp) => &lp.source_id == key,
                    SceneNode::Microplate(mp) => mp.source_id.as_ref() == Some(key),
                    _ => false,
                }
        });
        if !owned {
            return Err(fail(p));
        }
        if !is_valid_workspace_file(&s.selector.file) {
            return Err(fail(format!("{p}/selector/file")));
        }
        if !selector_kind_allowed(&s.selector.app, s.selector.kind) {
            return Err(fail(format!("{p}/selector/kind")));
        }
        let r = &s.render;
        self.mm(
            &format!("{p}/render/widthMm"),
            r.width_mm,
            0.0,
            MAX_ABS_MM,
            true,
        )?;
        self.mm(
            &format!("{p}/render/heightMm"),
            r.height_mm,
            0.0,
            MAX_ABS_MM,
            true,
        )?;
        if r.dpi == 0 || r.dpi > 2400 {
            return Err(fail(format!("{p}/render/dpi")));
        }
        let format_ok = matches!(
            (s.selector.kind, r.format),
            (SelectorKind::Plate, RenderFormat::Plate)
                | (SelectorKind::Image, RenderFormat::Png | RenderFormat::Svg)
                | (SelectorKind::Panel, RenderFormat::Png | RenderFormat::Svg)
                | (
                    SelectorKind::Map | SelectorKind::Gate | SelectorKind::Plot,
                    RenderFormat::Svg
                )
        );
        if !format_ok {
            return Err(fail(format!("{p}/render/format")));
        }
        if s.history.is_empty() {
            return Err(fail(format!("{p}/history")));
        }
        for (i, e) in s.history.iter().enumerate() {
            let ep = format!("{p}/history/{i}");
            if !sorted_unique_hash(&e.raw_input_sha256s) {
                return Err(fail(format!("{ep}/rawInputSha256s")));
            }
            let m = &e.media;
            self.int(&format!("{ep}/media/bytes"), m.bytes)?;
            match m.mime {
                Mime::Png => {
                    match m.native_px {
                        Some([w, h]) if w > 0 && h > 0 => {}
                        _ => return Err(fail(format!("{ep}/media/nativePx"))),
                    }
                    if let Some(u) = m.um_per_px {
                        self.other(&format!("{ep}/media/umPerPx"), u)?;
                        if u <= 0.0 {
                            return Err(fail(format!("{ep}/media/umPerPx")));
                        }
                    }
                }
                Mime::Svg => {
                    if let Some([w, h]) = m.native_px {
                        if w == 0 || h == 0 {
                            return Err(fail(format!("{ep}/media/nativePx")));
                        }
                    }
                    if let Some(u) = m.um_per_px {
                        self.other(&format!("{ep}/media/umPerPx"), u)?;
                        if u <= 0.0 {
                            return Err(fail(format!("{ep}/media/umPerPx")));
                        }
                    }
                }
                Mime::Json => {
                    if m.native_px.is_some() || m.um_per_px.is_some() {
                        return Err(fail(format!("{ep}/media/nativePx")));
                    }
                }
            }
            let mime_ok = matches!(
                (r.format, m.mime),
                (RenderFormat::Svg, Mime::Svg)
                    | (RenderFormat::Png, Mime::Png)
                    | (RenderFormat::Plate, Mime::Json)
            );
            if !mime_ok {
                return Err(fail(format!("{ep}/media/mime")));
            }
            if m.embedded_bar_verified && m.mime != Mime::Png {
                return Err(fail(format!("{ep}/media/embeddedBarVerified")));
            }
        }
        Ok(())
    }
}

fn sorted_unique(v: &[String]) -> bool {
    v.windows(2).all(|w| w[0].as_bytes() < w[1].as_bytes())
}

fn sorted_unique_hash(v: &[HashHex]) -> bool {
    v.windows(2).all(|w| w[0].as_str() < w[1].as_str())
}

/// Whether `node` exposes the named anchor port (standard four, or icon manifest ports).
pub fn node_has_port(doc: &FigSmithDocV1, node: &SceneNode, port: &str) -> bool {
    if node.is_derived() {
        return false;
    }
    if STANDARD_PORTS.contains(&port) {
        return true;
    }
    if let SceneNode::Icon(ic) = node {
        if let Some(credit) = doc.attribution.get(&ic.icon_id) {
            return credit.ports.iter().any(|p| p.name.as_str() == port);
        }
    }
    if let SceneNode::ParametricProtein(prot) = node {
        if let Some(pinned) = &prot.pinned_residues {
            if pinned.iter().any(|r| r == port) {
                return true;
            }
        }
        if let Ok(spec) = prot.to_protein_spec() {
            if let Ok(proj) = figsmith_bio::protein::project_protein(&spec, prot.width_mm, prot.height_mm) {
                if proj.ports.iter().any(|rp| rp.id == port || rp.query == port) {
                    return true;
                }
            }
        }
    }
    false
}

/// Cubic Bézier evaluation.
pub fn cubic_point(p0: Point, c1: Point, c2: Point, p3: Point, t: f64) -> Point {
    let u = 1.0 - t;
    let a = u * u * u;
    let b = 3.0 * u * u * t;
    let c = 3.0 * u * t * t;
    let d = t * t * t;
    [
        a * p0[0] + b * c1[0] + c * c2[0] + d * p3[0],
        a * p0[1] + b * c1[1] + c * c2[1] + d * p3[1],
    ]
}

/// Arc length of a spine (64 chords per segment; deterministic).
pub fn spine_arc_length(s: &Spine) -> f64 {
    let mut len = 0.0;
    let mut p0 = s.start;
    for seg in &s.segments {
        let mut prev = p0;
        for i in 1..=64 {
            let q = cubic_point(p0, seg.c1, seg.c2, seg.end, i as f64 / 64.0);
            len += ((q[0] - prev[0]).powi(2) + (q[1] - prev[1]).powi(2)).sqrt();
            prev = q;
        }
        p0 = seg.end;
    }
    len
}

/// Validate the base document against §§1–4 (excluding `motion`).
pub fn validate_without_motion(doc: &FigSmithDocV1) -> Result<SceneTree, Failure> {
    let v = V { doc, root: doc };
    // Artboard
    let a = &doc.artboard;
    v.mm("/artboard/widthMm", a.width_mm, 0.0, MAX_ABS_MM, true)?;
    v.mm("/artboard/heightMm", a.height_mm, 0.0, MAX_ABS_MM, true)?;
    v.mm("/artboard/bleedMm", a.bleed_mm, 0.0, MAX_ABS_MM, false)?;
    v.guides("/artboard/guides", &a.guides)?;
    if doc.title.chars().count() > 4096 {
        return Err(fail("/title"));
    }
    if doc.layers.is_empty() {
        return Err(fail("/layers"));
    }
    let mut layer_ids = BTreeSet::new();
    for (i, l) in doc.layers.iter().enumerate() {
        if !layer_ids.insert(l.id.clone()) {
            return Err(fail(format!("/layers/{i}/id")));
        }
    }
    if let Some(refs) = &doc.caption_panel_refs {
        for (i, r) in refs.iter().enumerate() {
            if !is_letter_label(r) {
                return Err(fail(format!("/captionPanelRefs/{i}")));
            }
        }
    }
    let tree = SceneTree::build(doc)?;
    for (k, n) in &doc.nodes {
        v.node(&tree, k, n)?;
    }
    validate_artboards(&v, doc)?;
    validate_symbols(doc)?;
    // Ledger contains referenced records only.
    let referenced: BTreeSet<&Id> = doc
        .all_nodes()
        .flat_map(|(_, n)| n.credit_ids().iter())
        .collect();
    for (k, c) in &doc.attribution {
        v.credit(k, c)?;
        if !referenced.contains(k) {
            return Err(fail(format!("/attribution/{k}")));
        }
    }
    for (k, s) in &doc.provenance {
        v.source(k, s)?;
    }
    // Nested instances multiply; refuse documents whose expanded scene exceeds the budgets.
    if let Some(x) = crate::instances::expand(doc)? {
        SceneTree::build(&x.doc).map_err(|f| Failure::new(f.code, "/nodes"))?;
    }
    Ok(tree)
}

fn validate_artboards(v: &V, doc: &FigSmithDocV1) -> VResult {
    let boards = doc.artboards.as_deref().unwrap_or_default();
    if boards.len() > 64 {
        return Err(fail("/artboards"));
    }
    let mut ids = BTreeSet::new();
    for (i, b) in boards.iter().enumerate() {
        let p = format!("/artboards/{i}");
        if !ids.insert(&b.id) {
            return Err(fail(format!("{p}/id")));
        }
        v.name(&format!("{p}/name"), &b.name)?;
        v.point(&format!("{p}/originMm"), b.origin_mm)?;
        v.mm(&format!("{p}/widthMm"), b.width_mm, 0.0, MAX_ABS_MM, true)?;
        v.mm(&format!("{p}/heightMm"), b.height_mm, 0.0, MAX_ABS_MM, true)?;
        v.mm(&format!("{p}/bleedMm"), b.bleed_mm, 0.0, MAX_ABS_MM, false)?;
        v.guides(
            &format!("{p}/guides"),
            b.guides.as_deref().unwrap_or_default(),
        )?;
    }
    Ok(())
}

/// Symbol definitions obey every node rule, inside their own namespace.
fn validate_symbols(doc: &FigSmithDocV1) -> VResult {
    let Some(symbols) = &doc.symbols else {
        return Ok(());
    };
    for (key, def) in symbols {
        let sp = format!("/symbols/{key}");
        if &def.id != key {
            return Err(fail(format!("{sp}/id")));
        }
        let mut scope = FigSmithDocV1::new_empty(
            doc.document_id.clone(),
            "",
            doc.journal_preset,
            doc.artboard.height_mm,
        );
        scope.nodes = def.nodes.clone();
        scope.layers[0].roots = def.root_ids.clone();
        let v = V {
            doc: &scope,
            root: doc,
        };
        v.name(&format!("{sp}/name"), &def.name)?;
        v.mm(&format!("{sp}/widthMm"), def.width_mm, 0.0, MAX_ABS_MM, true)?;
        v.mm(&format!("{sp}/heightMm"), def.height_mm, 0.0, MAX_ABS_MM, true)?;
        let check = || -> VResult {
            let tree = SceneTree::build(&scope)?;
            scope.nodes.iter().try_for_each(|(k, n)| v.node(&tree, k, n))
        };
        check().map_err(|mut f| {
            if let Some(rest) = f.pointer.strip_prefix("/layers/0/roots") {
                f.pointer = format!("{sp}/rootIds{rest}");
            } else if f.pointer.starts_with("/nodes") {
                f.pointer = format!("{sp}{}", f.pointer);
            }
            f
        })?;
    }
    // Reject recursion: depth-first over symbol → symbol references. `order` lists definitions
    // after everything they place.
    fn visit<'a>(
        symbols: &'a BTreeMap<Id, SymbolDef>,
        def: &'a SymbolDef,
        open: &mut Vec<&'a Id>,
        done: &mut BTreeSet<&'a Id>,
        order: &mut Vec<&'a SymbolDef>,
    ) -> VResult {
        open.push(&def.id);
        for (nid, n) in &def.nodes {
            let SceneNode::Group(g) = n else { continue };
            let Some(next) = g.symbol_ref.as_ref().and_then(|r| symbols.get(r)) else {
                continue;
            };
            if open.contains(&&next.id) {
                return Err(fail(format!("/symbols/{}/nodes/{nid}/symbolRef", def.id)));
            }
            if !done.contains(&next.id) {
                visit(symbols, next, open, done, order)?;
            }
        }
        open.pop();
        done.insert(&def.id);
        order.push(def);
        Ok(())
    }
    let mut done = BTreeSet::new();
    let mut order = Vec::new();
    for def in symbols.values() {
        if !done.contains(&def.id) {
            visit(symbols, def, &mut Vec::new(), &mut done, &mut order)?;
        }
    }
    // Unused definitions count too, as in the Web Studio.
    match crate::instances::oversized_symbol(&order) {
        Some(id) => Err(Failure::new(FailureCode::Limit, format!("/symbols/{id}"))),
        None => Ok(()),
    }
}

fn validate_motion_hooks(doc: &FigSmithDocV1) -> VResult {
    let Some(hooks) = &doc.motion_hooks else {
        return Ok(());
    };
    let mut keys = BTreeSet::new();
    for (nid, h) in hooks {
        let p = format!("/motionHooks/{nid}");
        if !doc.nodes.contains_key(nid) {
            return Err(fail(p));
        }
        if !is_valid_motion_token(&h.key) || !keys.insert(h.key.as_str()) {
            return Err(fail(format!("{p}/key")));
        }
        if !is_valid_motion_token(&h.role) {
            return Err(fail(format!("{p}/role")));
        }
        if let Some([ox, oy]) = h.origin_mm {
            if !(ox.is_finite() && oy.is_finite() && ox.abs() <= MAX_ABS_MM && oy.abs() <= MAX_ABS_MM)
            {
                return Err(fail(format!("{p}/originMm")));
            }
        }
    }
    Ok(())
}

/// Validate an entire document against §§1–4 including `motion`. Returns the first violation
/// (stable order: header, layers, tree, nodes by ID, attribution by ID, provenance by ID, motion).
pub fn validate(doc: &FigSmithDocV1) -> Result<SceneTree, Failure> {
    let tree = validate_without_motion(doc)?;
    validate_motion_hooks(doc)?;
    crate::motion::validate_motion_structural(doc, &tree)?;
    Ok(tree)
}

#[cfg(test)]
mod schema_v4_regression_tests {
    use super::*;

    fn minimal_pdb() -> String {
        "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 80.00           C  \n"
            .to_owned()
    }

    fn doc_with_node(node: SceneNode) -> FigSmithDocV1 {
        let mut doc = FigSmithDocV1::new_empty(id("d1"), "Test", Preset::Nature1Col, 80.0);
        let nid = node.id().clone();
        doc.nodes.insert(nid.clone(), node);
        doc.layers[0].roots.push(nid);
        doc
    }

    #[test]
    fn parametric_protein_wire_parity_and_validation_bounds() {
        let node = ParametricProteinNode {
            id: id("p1"),
            name: "Prot".into(),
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
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
            width_mm: 40.0,
            height_mm: 40.0,
            pdb_or_cif: minimal_pdb(),
            format: Some("pdb".into()),
            render_style: Some("cartoon_ribbon".into()),
            color_mode: Some("secondary_structure".into()),
            camera_quat: Some([1.0, 0.0, 0.0, 0.0]),
            zoom: Some(1.0),
            pinned_residues: None,
        };

        // Wire serialization MUST emit originMm and creditIds even when zero/empty, and NEVER xMm/yMm
        let val = serde_json::to_value(SceneNode::ParametricProtein(node.clone())).unwrap();
        assert!(val.get("originMm").is_some(), "originMm must always serialize");
        assert!(val.get("creditIds").is_some(), "creditIds must always serialize");
        assert!(val.get("xMm").is_none(), "xMm must not be serialized");
        assert!(val.get("yMm").is_none(), "yMm must not be serialized");

        // Valid finite quaternion passes
        assert!(validate(&doc_with_node(SceneNode::ParametricProtein(node.clone()))).is_ok());

        // Overflowing 1e200 quaternion whose squared norm overflows f64::INFINITY is rejected
        let mut overflow_q = node.clone();
        overflow_q.camera_quat = Some([1.0e200, 0.0, 0.0, 0.0]);
        assert!(validate(&doc_with_node(SceneNode::ParametricProtein(overflow_q))).is_err());

        // Zero-norm quaternion rejected
        let mut zero_q = node.clone();
        zero_q.camera_quat = Some([0.0, 0.0, 0.0, 0.0]);
        assert!(validate(&doc_with_node(SceneNode::ParametricProtein(zero_q))).is_err());

        // Zoom bounds [0.05, 20.0]
        for bad_z in [0.04, 20.01, 100.0] {
            let mut bad = node.clone();
            bad.zoom = Some(bad_z);
            assert!(validate(&doc_with_node(SceneNode::ParametricProtein(bad))).is_err());
        }
        for ok_z in [0.05, 20.0] {
            let mut ok = node.clone();
            ok.zoom = Some(ok_z);
            assert!(validate(&doc_with_node(SceneNode::ParametricProtein(ok))).is_ok());
        }

        // Illegal XML 1.0 control char in pdb_or_cif rejected
        let mut ctrl = node.clone();
        ctrl.pdb_or_cif.push('\x07');
        assert!(validate(&doc_with_node(SceneNode::ParametricProtein(ctrl))).is_err());

        // VectorPathNode width_profile (2..=128 monotonic) and nib_angle_deg [-180, 180]
        let base_vp = VectorPathNode {
            id: id("vp1"),
            name: "Path".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [5.0, 5.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
            anchors: vec![
                PathAnchor {
                    x: 0.0,
                    y: 0.0,
                    in_x: None,
                    in_y: None,
                    out_x: None,
                    out_y: None,
                    smooth: None,
                },
                PathAnchor {
                    x: 10.0,
                    y: 0.0,
                    in_x: None,
                    in_y: None,
                    out_x: None,
                    out_y: None,
                    smooth: None,
                },
            ],
            closed: false,
            fill: None,
            stroke: Some(Paint::new("#1E293B").unwrap()),
            stroke_pt: 1.0,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            dash: None,
            line_cap: None,
            line_join: None,
            marker_start: None,
            marker_end: None,
            subpaths: None,
            fill_rule: None,
            width_profile: Some(vec![
                WidthStopSpec {
                    t: 0.0,
                    left_mm: 0.2,
                    right_mm: 0.2,
                },
                WidthStopSpec {
                    t: 1.0,
                    left_mm: 0.8,
                    right_mm: 0.8,
                },
            ]),
            nib_angle_deg: Some(45.0),
        };
        assert!(validate(&doc_with_node(SceneNode::VectorPath(base_vp.clone()))).is_ok());

        let mut single_stop = base_vp.clone();
        single_stop.width_profile = Some(vec![WidthStopSpec {
            t: 0.5,
            left_mm: 0.3,
            right_mm: 0.3,
        }]);
        assert!(validate(&doc_with_node(SceneNode::VectorPath(single_stop))).is_err());

        let mut non_mono = base_vp.clone();
        non_mono.width_profile = Some(vec![
            WidthStopSpec {
                t: 0.6,
                left_mm: 0.3,
                right_mm: 0.3,
            },
            WidthStopSpec {
                t: 0.2,
                left_mm: 0.3,
                right_mm: 0.3,
            },
        ]);
        assert!(validate(&doc_with_node(SceneNode::VectorPath(non_mono))).is_err());

        let mut bad_nib = base_vp;
        bad_nib.nib_angle_deg = Some(181.0);
        assert!(validate(&doc_with_node(SceneNode::VectorPath(bad_nib))).is_err());
    }
}
