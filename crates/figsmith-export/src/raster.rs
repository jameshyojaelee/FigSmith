//! Print raster export: `resvg 0.51` + `tiny-skia 0.12` rendering, PLOS-PACE TIFF
//! (`tiff 0.11`) and physical-DPI PNG (`png 0.18`).
//!
//! TIFF: single page, flattened opaque **RGB8** (`SamplesPerPixel = 3`, no `ExtraSamples`),
//! LZW (`Compression = 5`) + horizontal differencing (`Predictor = 2`), `XResolution` /
//! `YResolution = dpi/1` with `ResolutionUnit = 2` (inch), and the clean-room sRGB ICC v2.1
//! profile in tag `34675` written with field type `UNDEFINED` (7).
//!
//! PNG: `pHYs` = `round(dpi / 0.0254)` px/m, `sRGB` chunk (perceptual). Opaque RGB8 by
//! default; RGBA8 (straight alpha) when a transparent background is requested.

use std::borrow::Cow;
use std::io::Cursor;

use tiff::encoder::colortype::RGB8;
use tiff::encoder::{Compression, Predictor, Rational, TiffEncoder, TiffValue};
use tiff::tags::{ResolutionUnit, Tag, Type};

use crate::units::{dpi_to_ppm, px_from_mm};
use crate::ExportError;

/// Hard per-side pixel ceiling (tiny-skia / RIP safety).
pub const MAX_PIXELS_PER_SIDE: u32 = 32_768;
/// Hard ceiling on the RGBA working buffer (1 GiB).
pub const MAX_RGBA_BYTES: u64 = 1 << 30;

/// Physical artboard size.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ArtboardMm {
    pub width_mm: f64,
    pub height_mm: f64,
}

/// How to size the raster.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum RasterTarget {
    /// `px = round(mm / 25.4 * dpi)` per axis.
    Dpi(u32),
    /// Exact pixel canvas (graphical abstracts), tagged with `dpi` for physical size.
    ExactPixels {
        width_px: u32,
        height_px: u32,
        dpi: u32,
    },
}

impl RasterTarget {
    /// Tagged resolution.
    pub fn dpi(&self) -> u32 {
        match *self {
            RasterTarget::Dpi(d) => d,
            RasterTarget::ExactPixels { dpi, .. } => dpi,
        }
    }

    /// Output pixel dimensions for an artboard.
    pub fn pixel_size(&self, artboard: ArtboardMm) -> (u32, u32) {
        match *self {
            RasterTarget::Dpi(d) => (
                px_from_mm(artboard.width_mm, d),
                px_from_mm(artboard.height_mm, d),
            ),
            RasterTarget::ExactPixels {
                width_px,
                height_px,
                ..
            } => (width_px, height_px),
        }
    }
}

/// Raster options shared by TIFF and PNG.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct RasterOptions {
    pub artboard: ArtboardMm,
    pub target: RasterTarget,
    /// Opaque background composited under the artwork (default journal print white).
    pub background: [u8; 3],
    /// PNG only: keep alpha instead of flattening (ignored for TIFF, which is always flat).
    pub transparent: bool,
}

impl RasterOptions {
    pub fn new(artboard: ArtboardMm, target: RasterTarget) -> Self {
        Self {
            artboard,
            target,
            background: [255, 255, 255],
            transparent: false,
        }
    }
}

/// An encoded raster.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RasterOutput {
    pub bytes: Vec<u8>,
    pub width_px: u32,
    pub height_px: u32,
    pub dpi: u32,
}

/// Refuse sizes that would exceed the per-side or 1 GiB RGBA ceilings, before allocating.
pub fn check_raster_budget(width_px: u32, height_px: u32) -> Result<(), ExportError> {
    let bytes = width_px as u64 * height_px as u64 * 4;
    if width_px == 0
        || height_px == 0
        || width_px > MAX_PIXELS_PER_SIDE
        || height_px > MAX_PIXELS_PER_SIDE
        || bytes > MAX_RGBA_BYTES
    {
        return Err(ExportError::RasterTooLarge {
            width_px,
            height_px,
            bytes,
        });
    }
    Ok(())
}

/// Render the whole tree, stretched to exactly `width_px x height_px`.
pub fn render_pixmap(
    tree: &usvg::Tree,
    width_px: u32,
    height_px: u32,
) -> Result<tiny_skia::Pixmap, ExportError> {
    check_raster_budget(width_px, height_px)?;
    let mut pixmap =
        tiny_skia::Pixmap::new(width_px, height_px).ok_or(ExportError::RasterTooLarge {
            width_px,
            height_px,
            bytes: width_px as u64 * height_px as u64 * 4,
        })?;
    let sx = width_px as f32 / tree.size().width();
    let sy = height_px as f32 / tree.size().height();
    resvg::render(
        tree,
        tiny_skia::Transform::from_scale(sx, sy),
        &mut pixmap.as_mut(),
    );
    Ok(pixmap)
}

/// Composite premultiplied RGBA onto an opaque background -> packed RGB8 (no alpha).
pub fn flatten_rgb8(pixmap: &tiny_skia::Pixmap, bg: [u8; 3]) -> Vec<u8> {
    let mut out = Vec::with_capacity(pixmap.width() as usize * pixmap.height() as usize * 3);
    for px in pixmap.data().as_chunks::<4>().0 {
        let inv = 255 - px[3] as u32;
        for c in 0..3 {
            // premultiplied: out = src + bg * (1 - a)
            let v = px[c] as u32 + (bg[c] as u32 * inv + 127) / 255;
            out.push(v.min(255) as u8);
        }
    }
    out
}

/// Straight (demultiplied) RGBA8.
pub fn straight_rgba8(pixmap: &tiny_skia::Pixmap) -> Vec<u8> {
    pixmap
        .pixels()
        .iter()
        .flat_map(|p| {
            let c = p.demultiply();
            [c.red(), c.green(), c.blue(), c.alpha()]
        })
        .collect()
}

/// TIFF tag value written with field type `UNDEFINED` (7), as ICC.1 requires for tag 34675.
struct UndefinedBytes<'a>(&'a [u8]);

impl TiffValue for UndefinedBytes<'_> {
    const BYTE_LEN: u8 = 1;
    const FIELD_TYPE: Type = Type::UNDEFINED;
    fn count(&self) -> usize {
        self.0.len()
    }
    fn data(&self) -> Cow<'_, [u8]> {
        Cow::Borrowed(self.0)
    }
}

/// Encode packed RGB8 as a PLOS-PACE TIFF.
pub fn encode_tiff_rgb8(
    rgb: &[u8],
    width_px: u32,
    height_px: u32,
    dpi: u32,
    description: &str,
) -> Result<Vec<u8>, ExportError> {
    let terr = |e: tiff::TiffError| ExportError::Tiff(e.to_string());
    if rgb.len() != width_px as usize * height_px as usize * 3 {
        return Err(ExportError::Tiff("RGB buffer size mismatch".into()));
    }
    let icc = crate::icc::srgb_icc_v2();
    let mut out = Vec::new();
    {
        let mut enc = TiffEncoder::new(Cursor::new(&mut out))
            .map_err(terr)?
            .with_compression(Compression::Lzw)
            .with_predictor(Predictor::Horizontal);
        let mut img = enc.new_image::<RGB8>(width_px, height_px).map_err(terr)?;
        img.resolution(ResolutionUnit::Inch, Rational { n: dpi, d: 1 });
        img.encoder()
            .write_tag(
                Tag::Software,
                concat!("FigSmith ", env!("CARGO_PKG_VERSION")),
            )
            .map_err(terr)?;
        if !description.is_empty() {
            img.encoder()
                .write_tag(Tag::ImageDescription, description)
                .map_err(terr)?;
        }
        img.encoder()
            .write_tag(Tag::IccProfile, UndefinedBytes(&icc))
            .map_err(terr)?;
        img.write_data(rgb).map_err(terr)?;
    }
    Ok(out)
}

/// Encode a PNG with `pHYs` + `sRGB`. `channels` is 3 (RGB8) or 4 (straight RGBA8).
pub fn encode_png(
    data: &[u8],
    channels: u8,
    width_px: u32,
    height_px: u32,
    dpi: u32,
) -> Result<Vec<u8>, ExportError> {
    let perr = |e: png::EncodingError| ExportError::Png(e.to_string());
    let mut out = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut out, width_px, height_px);
        enc.set_color(match channels {
            4 => png::ColorType::Rgba,
            _ => png::ColorType::Rgb,
        });
        enc.set_depth(png::BitDepth::Eight);
        enc.set_source_srgb(png::SrgbRenderingIntent::Perceptual);
        let ppm = dpi_to_ppm(dpi);
        enc.set_pixel_dims(Some(png::PixelDimensions {
            xppu: ppm,
            yppu: ppm,
            unit: png::Unit::Meter,
        }));
        let mut w = enc.write_header().map_err(perr)?;
        w.write_image_data(data).map_err(perr)?;
        w.finish().map_err(perr)?;
    }
    Ok(out)
}

/// Render + encode a TIFF.
pub fn tiff_from_tree(
    tree: &usvg::Tree,
    opts: &RasterOptions,
    description: &str,
) -> Result<RasterOutput, ExportError> {
    let (w, h) = opts.target.pixel_size(opts.artboard);
    let pixmap = render_pixmap(tree, w, h)?;
    let rgb = flatten_rgb8(&pixmap, opts.background);
    drop(pixmap);
    let dpi = opts.target.dpi();
    Ok(RasterOutput {
        bytes: encode_tiff_rgb8(&rgb, w, h, dpi, description)?,
        width_px: w,
        height_px: h,
        dpi,
    })
}

/// Render + encode a PNG.
pub fn png_from_tree(tree: &usvg::Tree, opts: &RasterOptions) -> Result<RasterOutput, ExportError> {
    let (w, h) = opts.target.pixel_size(opts.artboard);
    let pixmap = render_pixmap(tree, w, h)?;
    let dpi = opts.target.dpi();
    let bytes = if opts.transparent {
        encode_png(&straight_rgba8(&pixmap), 4, w, h, dpi)?
    } else {
        encode_png(&flatten_rgb8(&pixmap, opts.background), 3, w, h, dpi)?
    };
    Ok(RasterOutput {
        bytes,
        width_px: w,
        height_px: h,
        dpi,
    })
}

/// Default PLOS step-down ladder (all inside PACE's 300-600 DPI window).
pub const PLOS_DPI_LADDER: [u32; 3] = [600, 450, 300];

/// Result of [`plos_tiff_step_down`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StepDownResult {
    pub output: RasterOutput,
    /// `(dpi, encoded_bytes)` for every attempt, in order.
    pub attempts: Vec<(u32, u64)>,
}

/// Deterministic `600 -> 450 -> 300 DPI` step-down: returns the first TIFF whose encoded size
/// is `<= max_bytes` (never lossy compression). Errors if even the last rung is too large.
pub fn plos_tiff_step_down(
    tree: &usvg::Tree,
    artboard: ArtboardMm,
    ladder: &[u32],
    max_bytes: u64,
    description: &str,
) -> Result<StepDownResult, ExportError> {
    let mut attempts = Vec::new();
    for &dpi in ladder {
        if !(300..=600).contains(&dpi) {
            return Err(ExportError::DpiOutOfRange {
                dpi,
                min: 300,
                max: 600,
            });
        }
        let opts = RasterOptions::new(artboard, RasterTarget::Dpi(dpi));
        let out = tiff_from_tree(tree, &opts, description)?;
        let len = out.bytes.len() as u64;
        attempts.push((dpi, len));
        if len <= max_bytes {
            return Ok(StepDownResult {
                output: out,
                attempts,
            });
        }
    }
    Err(ExportError::TiffTooLarge {
        attempts,
        max_bytes,
    })
}
