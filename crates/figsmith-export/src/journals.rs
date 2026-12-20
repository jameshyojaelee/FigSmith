//! Journal / grant / poster submission presets (`Ruling R-18`).
//!
//! Values are transcribed from the verified spec matrix in
//! `docs/research/05-export-auditor-mcp-and-biosuite.md` §1.1 (research date 2026-12-20), with
//! the `R-18` locked overrides: `science-1col = 57 mm`, `science-compact-1col = 55 mm`,
//! `cell-graphical-abstract = 1200x1200 px`, `elsevier-graphical-abstract = 1328x531 px`.
//!
//! The 9 preset families are Nature, Science, Cell / Elsevier, PNAS, eLife, PLOS (PACE),
//! NIH R01, bioRxiv and conference posters. Bare ids (`pnas`, `elife`, `nih-r01`, `biorxiv`)
//! are aliases for the single-column / full-width variant of their family.

use serde::Serialize;

use crate::units::{mm_from_px, MM_PER_INCH};
use crate::ExportFormat;

/// Panel-label letter case.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum LabelCase {
    /// `a, b, c` (Nature).
    Lower,
    /// `A, B, C`.
    Upper,
}

/// Panel-label typography.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
pub struct PanelLabelStyle {
    pub case: LabelCase,
    pub bold: bool,
    /// Recommended size range in points (min, max).
    pub size_pt: (f64, f64),
}

/// PLOS-PACE style raster production rules.
#[derive(Debug, Clone, Copy, PartialEq, Serialize)]
pub struct TiffRules {
    /// Inclusive DPI window.
    pub dpi_min: u32,
    pub dpi_max: u32,
    /// Maximum encoded file size in bytes.
    pub max_bytes: u64,
}

/// A submission target specification.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct JournalSpec {
    /// Preset id, e.g. `nature-2col`.
    pub id: &'static str,
    /// Publisher / venue.
    pub publisher: &'static str,
    /// Artboard width in mm (for pixel presets: the nominal width at `nominal_dpi`).
    pub width_mm: f64,
    /// Allowed width range in mm, when the venue allows a range (PLOS).
    pub width_range_mm: Option<(f64, f64)>,
    /// Maximum artboard height in mm.
    pub max_height_mm: f64,
    /// Exact pixel canvas (graphical abstracts); `None` for physical presets.
    pub canvas_px: Option<(u32, u32)>,
    /// DPI used to relate `canvas_px` to millimetres.
    pub nominal_dpi: u32,
    /// Recommended body font range in points.
    pub font_pt: (f64, f64),
    /// Effective font sizes below this are an error (`FIG-001`).
    pub min_font_pt: f64,
    pub panel_label: PanelLabelStyle,
    /// Minimum raster resolution for photographic content.
    pub min_raster_dpi: u32,
    /// Maximum raster DPI (PLOS rejects > 600; posters capped to avoid RIP OOM).
    pub max_raster_dpi: Option<u32>,
    /// Minimum stroke weight in pt, when specified.
    pub min_stroke_pt: Option<f64>,
    /// Venue forbids outlined text in vector submissions (Nature, Cell, eLife).
    pub editable_text_required: bool,
    /// Preferred export formats, best first.
    pub preferred_formats: &'static [ExportFormat],
    /// PLOS-PACE TIFF rules.
    pub tiff_rules: Option<TiffRules>,
    /// Allowed font families (strict venues only).
    pub allowed_font_families: Option<&'static [&'static str]>,
}

const VECTOR_FIRST: &[ExportFormat] = &[ExportFormat::Pdf, ExportFormat::Svg, ExportFormat::Png];
const PDF_OR_TIFF: &[ExportFormat] = &[ExportFormat::Pdf, ExportFormat::TiffPlosPace];
const PLOS: &[ExportFormat] = &[ExportFormat::TiffPlosPace];
const RASTER_GA: &[ExportFormat] = &[ExportFormat::Png, ExportFormat::TiffPlosPace];

/// PLOS submission cap: 10 MB.
pub const PLOS_MAX_TIFF_BYTES: u64 = 10 * 1000 * 1000;

#[allow(clippy::too_many_arguments)]
const fn spec(
    id: &'static str,
    publisher: &'static str,
    width_mm: f64,
    max_height_mm: f64,
    font_pt: (f64, f64),
    min_font_pt: f64,
    case: LabelCase,
    label_pt: (f64, f64),
    min_raster_dpi: u32,
    editable_text_required: bool,
    preferred_formats: &'static [ExportFormat],
) -> JournalSpec {
    JournalSpec {
        id,
        publisher,
        width_mm,
        width_range_mm: None,
        max_height_mm,
        canvas_px: None,
        nominal_dpi: 300,
        font_pt,
        min_font_pt,
        panel_label: PanelLabelStyle {
            case,
            bold: true,
            size_pt: label_pt,
        },
        min_raster_dpi,
        max_raster_dpi: None,
        min_stroke_pt: None,
        editable_text_required,
        preferred_formats,
        tiff_rules: None,
        allowed_font_families: None,
    }
}

fn nature(id: &'static str, w: f64) -> JournalSpec {
    spec(
        id,
        "Nature Portfolio",
        w,
        247.0,
        (5.0, 7.0),
        5.0,
        LabelCase::Lower,
        (8.0, 8.0),
        300,
        true,
        VECTOR_FIRST,
    )
}

fn science(id: &'static str, w: f64) -> JournalSpec {
    let mut s = spec(
        id,
        "Science (AAAS)",
        w,
        225.0,
        (6.0, 8.0),
        5.0,
        LabelCase::Upper,
        (9.0, 10.0),
        300,
        false,
        VECTOR_FIRST,
    );
    s.min_stroke_pt = Some(0.5);
    s
}

fn cell(id: &'static str, w: f64) -> JournalSpec {
    spec(
        id,
        "Cell Press",
        w,
        234.0,
        (6.0, 8.0),
        6.0,
        LabelCase::Upper,
        (12.0, 12.0),
        300,
        true,
        PDF_OR_TIFF,
    )
}

fn pixel_ga(id: &'static str, publisher: &'static str, w_px: u32, h_px: u32) -> JournalSpec {
    let mut s = spec(
        id,
        publisher,
        mm_from_px(w_px, 300),
        mm_from_px(h_px, 300),
        (8.0, 14.0),
        6.0,
        LabelCase::Upper,
        (12.0, 12.0),
        300,
        false,
        RASTER_GA,
    );
    s.canvas_px = Some((w_px, h_px));
    s
}

/// All presets, in stable order.
pub fn all() -> Vec<JournalSpec> {
    let mut v = vec![
        nature("nature-1col", 89.0),
        nature("nature-2col", 183.0),
        science("science-1col", 57.0),
        science("science-compact-1col", 55.0),
        science("science-2col", 121.0),
        science("science-3col", 184.0),
        cell("cell-1col", 85.0),
        cell("cell-2col", 174.0),
        pixel_ga("cell-graphical-abstract", "Cell Press", 1200, 1200),
        pixel_ga("elsevier-graphical-abstract", "Elsevier", 1328, 531),
        spec(
            "pnas-1col",
            "PNAS",
            87.0,
            225.0,
            (6.0, 12.0),
            6.0,
            LabelCase::Upper,
            (10.0, 12.0),
            300,
            false,
            PDF_OR_TIFF,
        ),
        spec(
            "pnas-2col",
            "PNAS",
            178.0,
            225.0,
            (6.0, 12.0),
            6.0,
            LabelCase::Upper,
            (10.0, 12.0),
            300,
            false,
            PDF_OR_TIFF,
        ),
        spec(
            "elife-1col",
            "eLife",
            90.0,
            200.0,
            (6.0, 8.0),
            6.0,
            LabelCase::Upper,
            (10.0, 10.0),
            300,
            true,
            VECTOR_FIRST,
        ),
        spec(
            "elife-2col",
            "eLife",
            180.0,
            200.0,
            (6.0, 8.0),
            6.0,
            LabelCase::Upper,
            (10.0, 10.0),
            300,
            true,
            VECTOR_FIRST,
        ),
        {
            let mut s = spec(
                "plos-pace",
                "PLOS (PACE)",
                132.1,
                222.3,
                (8.0, 12.0),
                8.0,
                LabelCase::Upper,
                (10.0, 12.0),
                300,
                false,
                PLOS,
            );
            s.width_range_mm = Some((66.8, 190.5));
            s.max_raster_dpi = Some(600);
            s.tiff_rules = Some(TiffRules {
                dpi_min: 300,
                dpi_max: 600,
                max_bytes: PLOS_MAX_TIFF_BYTES,
            });
            s.allowed_font_families =
                Some(&["Arial", "Arimo", "Times", "Times New Roman", "Symbol"]);
            s
        },
        spec(
            "nih-r01-full",
            "NIH R01 / SF424",
            190.5,
            254.0,
            (8.0, 10.0),
            7.0,
            LabelCase::Upper,
            (10.0, 11.0),
            300,
            false,
            VECTOR_FIRST,
        ),
        spec(
            "nih-r01-half",
            "NIH R01 / SF424",
            89.0,
            254.0,
            (8.0, 10.0),
            7.0,
            LabelCase::Upper,
            (10.0, 11.0),
            300,
            false,
            VECTOR_FIRST,
        ),
        spec(
            "biorxiv-1col",
            "bioRxiv",
            89.0,
            230.0,
            (6.0, 8.0),
            6.0,
            LabelCase::Upper,
            (8.0, 10.0),
            300,
            false,
            VECTOR_FIRST,
        ),
        spec(
            "biorxiv-2col",
            "bioRxiv",
            180.0,
            230.0,
            (6.0, 8.0),
            6.0,
            LabelCase::Upper,
            (8.0, 10.0),
            300,
            false,
            VECTOR_FIRST,
        ),
        {
            let mut s = spec(
                "poster-48x36",
                "Conference poster (US 48x36 in)",
                48.0 * MM_PER_INCH,
                36.0 * MM_PER_INCH,
                (24.0, 36.0),
                18.0,
                LabelCase::Upper,
                (36.0, 48.0),
                150,
                false,
                VECTOR_FIRST,
            );
            s.max_raster_dpi = Some(300);
            s
        },
    ];
    v.shrink_to_fit();
    v
}

/// Bare-id aliases -> canonical preset id.
pub const ALIASES: &[(&str, &str)] = &[
    ("pnas", "pnas-1col"),
    ("elife", "elife-1col"),
    ("nih-r01", "nih-r01-full"),
    ("biorxiv", "biorxiv-1col"),
];

/// Look up a preset by id or alias (case-insensitive).
pub fn by_id(id: &str) -> Option<JournalSpec> {
    let id = id.trim().to_ascii_lowercase();
    let canonical = ALIASES
        .iter()
        .find(|(a, _)| *a == id)
        .map(|(_, c)| c.to_string())
        .unwrap_or(id);
    all().into_iter().find(|s| s.id == canonical)
}

impl JournalSpec {
    /// Panel label for the zero-based panel index (`0 -> "a"` or `"A"`, `26 -> "aa"`).
    pub fn panel_label(&self, index: usize) -> String {
        let mut n = index;
        let mut s = Vec::new();
        loop {
            s.push((b'a' + (n % 26) as u8) as char);
            if n < 26 {
                break;
            }
            n = n / 26 - 1;
        }
        let label: String = s.into_iter().rev().collect();
        match self.panel_label.case {
            LabelCase::Lower => label,
            LabelCase::Upper => label.to_ascii_uppercase(),
        }
    }

    /// Raster pixel size of a `width_mm x height_mm` artboard at `dpi`
    /// (`px = round(mm / 25.4 * dpi)`). Pixel presets return their exact canvas.
    pub fn pixel_size(&self, height_mm: f64, dpi: u32) -> (u32, u32) {
        if let Some(px) = self.canvas_px {
            return px;
        }
        (
            crate::units::px_from_mm(self.width_mm, dpi),
            crate::units::px_from_mm(height_mm, dpi),
        )
    }

    /// `true` if `dpi` is inside this venue's raster window.
    pub fn dpi_allowed(&self, dpi: u32) -> bool {
        dpi >= self.min_raster_dpi && self.max_raster_dpi.map(|m| dpi <= m).unwrap_or(true)
    }
}
