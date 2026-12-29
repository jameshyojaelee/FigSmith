//! Publication encoders over the lowered SVG (feature `export`): SVG, Type-42 PDF, PNG and
//! lossless LZW TIFF (PLOS-PACE step-down 600 → 450 → 300 from the requested rung).

use figsmith_core::auditor::{Target, TargetFormat};
use figsmith_core::error::{Failure, FailureCode};
use figsmith_core::io::document_sha256;
use figsmith_core::schema::{FigSmithDocV1, Preset};
use figsmith_export::figsmith_pdf::{AttributionEntry, PdfMetadata, PdfOptions};
use figsmith_export::raster::{plos_tiff_step_down, PLOS_DPI_LADDER};
use figsmith_export::{
    check_aspect, ArtboardMm, EpsColorSpace, EpsOptions, ExportError, Exporter, RasterOptions,
    RasterTarget, SvgExportOptions,
};

use crate::shaping::Fonts;

/// One encoded publication file.
#[derive(Debug, Clone)]
pub struct Encoded {
    pub bytes: Vec<u8>,
    pub mime: &'static str,
    /// Actual raster DPI that succeeded.
    pub dpi: Option<u32>,
}

/// §1 PDF metadata mapping: Credit.id → asset_id, spdx → license_spdx, history → modifications,
/// notices preserved separately in the description; digest of canonical file bytes.
pub fn pdf_metadata(doc: &FigSmithDocV1) -> PdfMetadata {
    let mut attribution = Vec::new();
    let mut notices = Vec::new();
    for c in doc.attribution.values() {
        attribution.push(AttributionEntry {
            asset_id: c.id.as_str().to_owned(),
            title: c.title.clone(),
            author: c.author.clone(),
            license_spdx: c.spdx.as_str().to_owned(),
            source_url: Some(c.source_url.clone()),
            modifications: c.modifications_history.clone(),
        });
        if !c.notice.is_empty() {
            notices.push(c.notice.clone());
        }
    }
    PdfMetadata {
        title: Some(doc.title.clone()),
        description: if notices.is_empty() {
            None
        } else {
            Some(notices.join("\n"))
        },
        journal_preset: Some(doc.journal_preset.as_str().to_owned()),
        document_sha256: document_sha256(doc).ok(),
        attribution,
        ..PdfMetadata::default()
    }
}

fn fail(e: ExportError) -> Failure {
    let code = match e {
        ExportError::RasterTooLarge { .. } | ExportError::TiffTooLarge { .. } => FailureCode::Limit,
        ExportError::AspectMismatch { .. }
        | ExportError::InvalidSize(_)
        | ExportError::HeightExceeded { .. }
        | ExportError::DpiOutOfRange { .. }
        | ExportError::UnknownPreset(_)
        | ExportError::UnresolvedToken(_) => FailureCode::InvalidInput,
        _ => FailureCode::Io,
    };
    Failure::new(code, "/params/target")
}

fn bleed_mm(doc: &FigSmithDocV1) -> f64 {
    if doc.artboard.bleed_mm.is_finite() && doc.artboard.bleed_mm > 0.0 {
        doc.artboard.bleed_mm
    } else {
        0.0
    }
}

fn artboard(doc: &FigSmithDocV1) -> ArtboardMm {
    let b = bleed_mm(doc);
    ArtboardMm {
        width_mm: doc.artboard.width_mm + 2.0 * b,
        height_mm: doc.artboard.height_mm + 2.0 * b,
    }
}

/// Raster sizing: exact pixel canvas for pixel presets, else `mm × dpi / 25.4`.
fn raster_target(doc: &FigSmithDocV1, dpi: u32) -> RasterTarget {
    match doc.spec().target_px {
        Some([w, h]) if bleed_mm(doc) == 0.0 => RasterTarget::ExactPixels {
            width_px: w,
            height_px: h,
            dpi,
        },
        _ => RasterTarget::Dpi(dpi),
    }
}

/// Encode `svg` (the lowered scene at artboard size) for `target`.
pub fn encode(doc: &FigSmithDocV1, svg: &str, target: Target, fonts: &Fonts) -> Result<Encoded, Failure> {
    let ex = Exporter::new(fonts.bundle.clone());
    let ab = artboard(doc);
    let raster_dpi = || target.dpi.filter(|d| *d > 0).ok_or_else(|| Failure::invalid("/params/target/dpi"));
    match target.format {
        TargetFormat::Svg | TargetFormat::Pdf if target.dpi.is_some() => {
            Err(Failure::invalid("/params/target/dpi"))
        }
        TargetFormat::Svg => {
            let opts = SvgExportOptions {
                width_mm: doc.artboard.width_mm,
                height_mm: doc.artboard.height_mm,
                bleed_mm: bleed_mm(doc),
                outline_text: false,
                metadata: pdf_metadata(doc),
            };
            let s = ex.export_svg(svg, &opts).map_err(fail)?;
            let s = crate::svg_out::inject_motion_hooks(&s, doc);
            Ok(Encoded {
                bytes: s.into_bytes(),
                mime: "image/svg+xml",
                dpi: None,
            })
        }
        TargetFormat::Pdf => {
            let opts = PdfOptions {
                width_mm: doc.artboard.width_mm,
                height_mm: doc.artboard.height_mm,
                bleed_mm: bleed_mm(doc),
                metadata: pdf_metadata(doc),
                ..PdfOptions::default()
            };
            Ok(Encoded {
                bytes: ex.export_pdf(svg, &opts).map_err(fail)?,
                mime: "application/pdf",
                dpi: None,
            })
        }
        TargetFormat::Png => {
            let dpi = raster_dpi()?;
            let out = ex
                .export_png(svg, &RasterOptions::new(ab, raster_target(doc, dpi)))
                .map_err(fail)?;
            Ok(Encoded {
                bytes: out.bytes,
                mime: "image/png",
                dpi: Some(out.dpi),
            })
        }
        TargetFormat::Tiff => {
            let dpi = raster_dpi()?;
            if doc.journal_preset == Preset::PlosPace {
                // Requested rung first, then only lower rungs (§8 target checks).
                let ladder: Vec<u32> = PLOS_DPI_LADDER.iter().copied().filter(|d| *d <= dpi).collect();
                if ladder.is_empty() {
                    return Err(Failure::invalid("/params/target/dpi"));
                }
                let tree = ex.parse(svg).map_err(fail)?;
                let size = tree.size();
                check_aspect(
                    (size.width() as f64, size.height() as f64),
                    (ab.width_mm, ab.height_mm),
                )
                .map_err(fail)?;
                let max = doc.spec().max_bytes.unwrap_or(10_000_000);
                let r = plos_tiff_step_down(&tree, ab, &ladder, max, "FigSmith PLOS-PACE figure")
                    .map_err(fail)?;
                Ok(Encoded {
                    bytes: r.output.bytes,
                    mime: "image/tiff",
                    dpi: Some(r.output.dpi),
                })
            } else {
                let out = ex
                    .export_tiff(svg, &RasterOptions::new(ab, raster_target(doc, dpi)))
                    .map_err(fail)?;
                Ok(Encoded {
                    bytes: out.bytes,
                    mime: "image/tiff",
                    dpi: Some(out.dpi),
                })
            }
        }
    }
}

/// Encode `svg` (the lowered scene at artboard size) into pure-Rust EPSF-3.0 Level 2 bytes
/// (`DeviceRGB` or press-ready `DeviceCMYK`).
pub fn encode_eps(
    doc: &FigSmithDocV1,
    svg: &str,
    cmyk: bool,
    fonts: &Fonts,
) -> Result<Vec<u8>, Failure> {
    let ex = Exporter::new(fonts.bundle.clone());
    let ab = artboard(doc);
    let meta = pdf_metadata(doc);
    let bg_hex = doc.artboard.background_hex.effective_hex(doc.theme.palette_id);
    let bg_rgb = figsmith_core::figsmith_bio::Rgb::from_hex(bg_hex.as_str())
        .map(|c| [c.r, c.g, c.b]);
    let opts = EpsOptions {
        width_mm: ab.width_mm,
        height_mm: ab.height_mm,
        color_space: if cmyk {
            EpsColorSpace::Cmyk
        } else {
            EpsColorSpace::Rgb
        },
        title: Some(doc.title.clone()),
        background: bg_rgb,
        attribution: meta.attribution,
        ..EpsOptions::default()
    };
    ex.export_eps(svg, &opts).map_err(fail)
}

/// Container-level format check on staged bytes (FIG-014 `format_ok`).
pub fn format_ok(target: Target, bytes: &[u8]) -> bool {
    match target.format {
        TargetFormat::Svg => std::str::from_utf8(bytes)
            .map(|s| {
                s.contains("<svg")
                    && !s.contains("foreignObject")
                    && !s.contains("href=\"http")
                    && !s.contains("href='http")
            })
            .unwrap_or(false),
        TargetFormat::Pdf => bytes.starts_with(b"%PDF-"),
        TargetFormat::Png => bytes.starts_with(&[0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A]),
        TargetFormat::Tiff => bytes.starts_with(b"II*\0") || bytes.starts_with(b"MM\0*"),
    }
}

/// sRGB preview PNG with longest edge exactly `edge` px.
pub fn preview_png(doc: &FigSmithDocV1, svg: &str, fonts: &Fonts, edge: u32) -> Result<Vec<u8>, Failure> {
    let ab = artboard(doc);
    let long = ab.width_mm.max(ab.height_mm);
    let (w, h) = if ab.width_mm >= ab.height_mm {
        (edge, ((edge as f64) * ab.height_mm / long).round().max(1.0) as u32)
    } else {
        (((edge as f64) * ab.width_mm / long).round().max(1.0) as u32, edge)
    };
    let dpi = ((edge as f64) * 25.4 / long).round().max(1.0) as u32;
    // Rasterize at an exact canvas whose aspect matches the artboard within rounding.
    let ex = Exporter::new(fonts.bundle.clone());
    let tree = ex.parse(svg).map_err(fail)?;
    let mut opts = RasterOptions::new(
        ab,
        RasterTarget::ExactPixels {
            width_px: w,
            height_px: h,
            dpi,
        },
    );
    opts.background = [0xFF, 0xFF, 0xFF];
    figsmith_export::raster::png_from_tree(&tree, &opts)
        .map(|o| o.bytes)
        .map_err(fail)
}
