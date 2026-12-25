//! Publication-grade vector and raster export pipeline for FigSmith.
//!
//! Supports clean standalone SVG, Type-42 editable-text PDF (`figsmith-pdf`),
//! high-DPI PNG, and PLOS-PACE flat RGB8 LZW TIFF (`<= 10 MB`), backed by the
//! two unmodified `SIL OFL-1.1` font families (`Arimo` and `STIX Two Math`, Ruling R-04).
//!
//! The input boundary is the *lowered* figure: an SVG document (theme tokens may still be
//! `var(--token)` references) plus a physical artboard size, usually taken from a
//! [`journals::JournalSpec`]. [`Exporter`] turns that into every submission format.

pub use figsmith_pdf;

pub mod cmyk_jpeg;
pub mod eps;
pub mod icc;
pub mod illustrator;
pub mod journals;
pub mod pptx;
pub mod raster;
pub mod svg;
pub mod units;

use std::collections::BTreeMap;

use figsmith_pdf::{FontBundle, PdfMetadata, PdfOptions};
use serde::{Deserialize, Serialize};
use thiserror::Error;

pub use cmyk_jpeg::{Cmyk, GcrParams};
pub use eps::{EpsColorSpace, EpsOptions};
pub use illustrator::IllustratorSvgOptions;
pub use journals::{JournalSpec, LabelCase};
pub use pptx::{PptxOptions, PptxOutput, SlidePlacement};
pub use raster::{ArtboardMm, RasterOptions, RasterOutput, RasterTarget, StepDownResult};
pub use svg::SvgExportOptions;

/// The two unmodified `SIL OFL-1.1` bundled font families (`Ruling R-04`).
pub const BUNDLED_FONT_FAMILIES: [&str; 2] = ["Arimo", "STIX Two Math"];

/// Supported publication export formats.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExportFormat {
    Svg,
    Pdf,
    Png,
    TiffPlosPace,
    IllustratorSvg,
    Eps,
    Pptx,
    Jpeg,
    Webp,
}

/// Export pipeline errors.
#[derive(Debug, Error)]
pub enum ExportError {
    #[error("PDF export error: {0}")]
    Pdf(#[from] figsmith_pdf::PdfBridgeError),
    #[error("SVG export error: {0}")]
    Svg(String),
    #[error("unresolved CSS token: {0}")]
    UnresolvedToken(String),
    #[error("invalid artboard size: {0}")]
    InvalidSize(String),
    #[error("raster {width_px}x{height_px} px ({bytes} RGBA bytes) exceeds the 32768 px / 1 GiB ceiling")]
    RasterTooLarge {
        width_px: u32,
        height_px: u32,
        bytes: u64,
    },
    #[error("DPI {dpi} outside the allowed {min}..={max} window")]
    DpiOutOfRange { dpi: u32, min: u32, max: u32 },
    #[error("TIFF exceeds {max_bytes} bytes at every DPI step: {attempts:?}")]
    TiffTooLarge {
        attempts: Vec<(u32, u64)>,
        max_bytes: u64,
    },
    #[error("TIFF encoding error: {0}")]
    Tiff(String),
    #[error("PNG encoding error: {0}")]
    Png(String),
    #[error("unknown journal preset: {0}")]
    UnknownPreset(String),
    /// Figure aspect differs from the target canvas by more than [`ASPECT_TOLERANCE`]; FigSmith
    /// never silently stretches artwork (`FIG-003` treats > 2% stretch as an error).
    #[error("figure aspect {figure_aspect:.4} does not match target aspect {target_aspect:.4} (would stretch artwork)")]
    AspectMismatch {
        figure_aspect: f64,
        target_aspect: f64,
    },
    /// Artboard taller than the venue allows (`FIG-006`); never silently clamped.
    #[error("height {height_mm:.3} mm exceeds {preset} maximum of {max_height_mm:.3} mm")]
    HeightExceeded {
        preset: String,
        height_mm: f64,
        max_height_mm: f64,
    },
}

/// Maximum relative aspect-ratio difference tolerated between a figure and its output canvas
/// (0.5%; absorbs pixel rounding, catches real stretching).
pub const ASPECT_TOLERANCE: f64 = 0.005;

/// Error unless `figure` (w, h) and `target` (w, h) have the same aspect within tolerance.
pub fn check_aspect(figure: (f64, f64), target: (f64, f64)) -> Result<(), ExportError> {
    let fa = figure.0 / figure.1;
    let ta = target.0 / target.1;
    if !(fa.is_finite() && ta.is_finite()) || ((fa / ta) - 1.0).abs() > ASPECT_TOLERANCE {
        return Err(ExportError::AspectMismatch {
            figure_aspect: fa,
            target_aspect: ta,
        });
    }
    Ok(())
}

fn tree_wh(tree: &usvg::Tree) -> (f64, f64) {
    (tree.size().width() as f64, tree.size().height() as f64)
}

/// Create an empty in-memory `fontdb 0.24` database ready to receive unmodified OFL-1.1 fonts.
pub fn new_export_font_db() -> fontdb::Database {
    figsmith_pdf::empty_font_database()
}

/// Render an already-parsed `usvg 0.51` tree into a `tiny-skia` pixmap via `resvg 0.51`.
pub fn render_tree_to_pixmap(tree: &usvg::Tree, pixmap: &mut tiny_skia::Pixmap) {
    resvg::render(tree, tiny_skia::Transform::identity(), &mut pixmap.as_mut());
}

/// Deterministic multi-format exporter bound to one font bundle.
#[derive(Debug, Clone)]
pub struct Exporter {
    fonts: FontBundle,
    tokens: BTreeMap<String, String>,
}

impl Exporter {
    /// New exporter using `fonts` (normally Arimo + STIX Two Math).
    pub fn new(fonts: FontBundle) -> Self {
        Self {
            fonts,
            tokens: BTreeMap::new(),
        }
    }

    /// Theme tokens (`--name` -> literal) substituted for `var(--name)` before parsing.
    pub fn with_tokens(mut self, tokens: BTreeMap<String, String>) -> Self {
        self.tokens = tokens;
        self
    }

    pub fn fonts(&self) -> &FontBundle {
        &self.fonts
    }

    /// Flatten tokens and parse with the bundled fonts (no filesystem access).
    pub fn parse(&self, svg: &str) -> Result<usvg::Tree, ExportError> {
        let flat = svg::flatten_css_tokens(svg, &self.tokens)?;
        Ok(self.fonts.parse_svg(&flat)?)
    }

    /// Clean SVG at physical size (including `opts.bleed_mm` margin when `bleed_mm > 0.0`).
    pub fn export_svg(&self, svg: &str, opts: &SvgExportOptions) -> Result<String, ExportError> {
        let tree = self.parse(svg)?;
        let b = if opts.bleed_mm.is_finite() && opts.bleed_mm > 0.0 {
            opts.bleed_mm
        } else {
            0.0
        };
        check_aspect(tree_wh(&tree), (opts.width_mm + 2.0 * b, opts.height_mm + 2.0 * b))?;
        svg::clean_svg_from_tree(&tree, opts)
    }

    /// Adobe Illustrator-exact 72-dpi PostScript-pt SVG (prevents 96→72 DPI shrink).
    pub fn export_illustrator_svg(
        &self,
        svg: &str,
        opts: &IllustratorSvgOptions,
    ) -> Result<String, ExportError> {
        let flat = if self.tokens.is_empty() {
            svg.to_string()
        } else {
            svg::flatten_css_tokens(svg, &self.tokens)?
        };
        illustrator::export_illustrator_svg(&flat, opts).map_err(ExportError::Svg)
    }

    /// Pure-Rust Vector Encapsulated PostScript Level 2 (`*.eps`, DeviceRGB or DeviceCMYK).
    pub fn export_eps(&self, svg: &str, opts: &EpsOptions) -> Result<Vec<u8>, ExportError> {
        let tree = self.parse(svg)?;
        check_aspect(tree_wh(&tree), (opts.width_mm, opts.height_mm))?;
        eps::eps_from_tree(&tree, opts)
    }

    /// Pure-Rust PowerPoint OOXML (`*.pptx`) embedding dual SVG + high-DPI PNG fallback.
    pub fn export_pptx(&self, svg: &str, opts: &PptxOptions) -> Result<PptxOutput, ExportError> {
        let tree = self.parse(svg)?;
        check_aspect(tree_wh(&tree), (opts.width_mm, opts.height_mm))?;
        pptx::pptx_from_tree(&tree, opts)
    }

    /// Vector PDF (editable Type-42 text unless `opts.outline_text`; honors `opts.bleed_mm`).
    pub fn export_pdf(&self, svg: &str, opts: &PdfOptions) -> Result<Vec<u8>, ExportError> {
        let tree = self.parse(svg)?;
        let b = if opts.bleed_mm.is_finite() && opts.bleed_mm > 0.0 {
            opts.bleed_mm
        } else {
            0.0
        };
        check_aspect(tree_wh(&tree), (opts.width_mm + 2.0 * b, opts.height_mm + 2.0 * b))?;
        Ok(figsmith_pdf::svg_tree_to_pdf(&tree, opts)?)
    }

    /// PNG with `pHYs` DPI + `sRGB`.
    pub fn export_png(&self, svg: &str, opts: &RasterOptions) -> Result<RasterOutput, ExportError> {
        let tree = self.parse(svg)?;
        Self::check_raster_aspect(&tree, opts)?;
        raster::png_from_tree(&tree, opts)
    }

    /// High-DPI baseline print JPEG (4:4:4 YCbCr) with exact JFIF APP0 DPI metadata.
    pub fn export_jpeg(
        &self,
        svg: &str,
        opts: &RasterOptions,
        quality: u8,
    ) -> Result<RasterOutput, ExportError> {
        let tree = self.parse(svg)?;
        Self::check_raster_aspect(&tree, opts)?;
        cmyk_jpeg::jpeg_from_tree(&tree, opts, quality)
    }

    /// Press-ready 4-channel Adobe CMYK JPEG (`APP14 transform = 0`) with GCR/UCR & TAC limiting.
    pub fn export_cmyk_jpeg(
        &self,
        svg: &str,
        opts: &RasterOptions,
        quality: u8,
        gcr: GcrParams,
    ) -> Result<RasterOutput, ExportError> {
        let tree = self.parse(svg)?;
        Self::check_raster_aspect(&tree, opts)?;
        cmyk_jpeg::cmyk_jpeg_from_tree(&tree, opts, quality, gcr)
    }

    /// Lossless static WebP (`VP8L`) with exact pixel dimensions.
    pub fn export_webp(
        &self,
        svg: &str,
        opts: &RasterOptions,
    ) -> Result<RasterOutput, ExportError> {
        let tree = self.parse(svg)?;
        Self::check_raster_aspect(&tree, opts)?;
        cmyk_jpeg::webp_from_tree(&tree, opts)
    }

    /// Flattened RGB8 LZW+Predictor=2 TIFF with sRGB ICC.
    pub fn export_tiff(
        &self,
        svg: &str,
        opts: &RasterOptions,
    ) -> Result<RasterOutput, ExportError> {
        let tree = self.parse(svg)?;
        Self::check_raster_aspect(&tree, opts)?;
        raster::tiff_from_tree(&tree, opts, "FigSmith publication figure")
    }

    /// PLOS-PACE TIFF with the deterministic `600 -> 450 -> 300 DPI` step-down under
    /// `max_bytes` (use [`journals::PLOS_MAX_TIFF_BYTES`] for submission).
    pub fn export_plos_tiff(
        &self,
        svg: &str,
        artboard: ArtboardMm,
        max_bytes: u64,
    ) -> Result<StepDownResult, ExportError> {
        let tree = self.parse(svg)?;
        check_aspect(tree_wh(&tree), (artboard.width_mm, artboard.height_mm))?;
        raster::plos_tiff_step_down(
            &tree,
            artboard,
            &raster::PLOS_DPI_LADDER,
            max_bytes,
            "FigSmith PLOS-PACE figure",
        )
    }

    fn check_raster_aspect(tree: &usvg::Tree, opts: &RasterOptions) -> Result<(), ExportError> {
        let target = match opts.target {
            RasterTarget::ExactPixels {
                width_px,
                height_px,
                ..
            } => (width_px as f64, height_px as f64),
            RasterTarget::Dpi(_) => (opts.artboard.width_mm, opts.artboard.height_mm),
        };
        check_aspect(tree_wh(tree), target)
    }

    /// Artboard for a preset at `height_mm` (pixel presets use their exact canvas and ignore
    /// it). Heights above the venue maximum are an error, never clamped.
    pub fn artboard_for(preset: &JournalSpec, height_mm: f64) -> Result<ArtboardMm, ExportError> {
        match preset.canvas_px {
            Some((w, h)) => Ok(ArtboardMm {
                width_mm: units::mm_from_px(w, preset.nominal_dpi),
                height_mm: units::mm_from_px(h, preset.nominal_dpi),
            }),
            None => {
                if !(height_mm.is_finite() && height_mm > 0.0) {
                    return Err(ExportError::InvalidSize(format!("height {height_mm} mm")));
                }
                if height_mm > preset.max_height_mm + 1e-9 {
                    return Err(ExportError::HeightExceeded {
                        preset: preset.id.to_string(),
                        height_mm,
                        max_height_mm: preset.max_height_mm,
                    });
                }
                Ok(ArtboardMm {
                    width_mm: preset.width_mm,
                    height_mm,
                })
            }
        }
    }

    /// Artboard at the preset's column width whose height follows the figure's own aspect
    /// ratio (so nothing is stretched). Errors if that height exceeds the venue maximum.
    pub fn artboard_for_figure(
        &self,
        preset: &JournalSpec,
        svg: &str,
    ) -> Result<ArtboardMm, ExportError> {
        let (w, h) = tree_wh(&self.parse(svg)?);
        match preset.canvas_px {
            Some(_) => Self::artboard_for(preset, 0.0),
            None => Self::artboard_for(preset, preset.width_mm * h / w),
        }
    }

    /// Raster target for a preset: exact canvas for graphical abstracts, else `dpi`.
    pub fn raster_target_for(preset: &JournalSpec, dpi: u32) -> RasterTarget {
        match preset.canvas_px {
            Some((w, h)) => RasterTarget::ExactPixels {
                width_px: w,
                height_px: h,
                dpi: preset.nominal_dpi,
            },
            None => RasterTarget::Dpi(dpi),
        }
    }

    /// PDF options for a preset (journal id recorded in XMP keywords).
    pub fn pdf_options_for(
        preset: &JournalSpec,
        height_mm: f64,
        mut metadata: PdfMetadata,
    ) -> Result<PdfOptions, ExportError> {
        let a = Self::artboard_for(preset, height_mm)?;
        metadata.journal_preset = Some(preset.id.to_string());
        Ok(PdfOptions {
            width_mm: a.width_mm,
            height_mm: a.height_mm,
            metadata,
            ..PdfOptions::default()
        })
    }
}
