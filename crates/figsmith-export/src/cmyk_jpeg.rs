//! High-DPI print JPEG (sRGB YCbCr 4:4:4 & press-ready Adobe CMYK 4:4:4:4),
//! lossless static WebP (`VP8L`), exact GCR/UCR RGB→CMYK conversion, and LaTeX
//! figure-caption bundle helpers — 100% pure Rust with zero external codec dependencies.
//!
//! - **Print JPEG**: ITU-T T.81 baseline sequential DCT (4:4:4 chroma for crisp figure lines
//!   and typography, never blurred by 4:2:0 subsampling) with exact JFIF APP0 DPI metadata
//!   (`units = 1`, `Xdensity = Ydensity = dpi`) so journal submission portals read exact
//!   `300 / 600 DPI`. Also supports 4-channel Adobe CMYK JPEG (`APP14 transform = 0`).
//! - **Static WebP**: RFC 9649 lossless `RIFF/WEBP/VP8L` supporting opaque RGB8 and
//!   transparent RGBA8 with automatic 0-bit/1-bit simple prefix coding on constant/bi-level
//!   channels.
//! - **CMYK GCR/UCR**: Exact mathematical RGB→CMYK (`rgb_to_cmyk`) plus configurable Gray
//!   Component Replacement, Under-Color Removal, and Total Area Coverage (TAC) clamping for
//!   offset press profiles (`rgb_to_cmyk_gcr`).
//! - **LaTeX Helpers**: Publication-ready `\begin{figure}` / `\begin{figure*}` snippets with
//!   proper escaping, physical `\includegraphics[width=..mm]`, sanitized `\label{fig:...}`,
//!   and optional SPDX attribution comments.

use std::f64::consts::PI;
use std::fmt::Write as _;

use figsmith_pdf::metadata::normalized_ledger;
use figsmith_pdf::PdfMetadata;
use serde::{Deserialize, Serialize};

use crate::journals::JournalSpec;
use crate::raster::{flatten_rgb8, render_pixmap, straight_rgba8, RasterOptions, RasterOutput};
use crate::ExportError;

// ---------------------------------------------------------------------------
// Exact GCR / UCR RGB <-> CMYK print conversion
// ---------------------------------------------------------------------------

/// Normalized CMYK ink channels, each in `0.0..=1.0`.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct Cmyk {
    pub c: f64,
    pub m: f64,
    pub y: f64,
    pub k: f64,
}

impl Cmyk {
    /// Convert normalized `[0.0, 1.0]` channels to 8-bit `[0, 255]` ink values.
    pub fn to_u8(self) -> [u8; 4] {
        [
            (self.c * 255.0).round().clamp(0.0, 255.0) as u8,
            (self.m * 255.0).round().clamp(0.0, 255.0) as u8,
            (self.y * 255.0).round().clamp(0.0, 255.0) as u8,
            (self.k * 255.0).round().clamp(0.0, 255.0) as u8,
        ]
    }

    /// Convert channels to percentages (`0.0..=100.0`).
    pub fn to_percent(self) -> [f64; 4] {
        [self.c * 100.0, self.m * 100.0, self.y * 100.0, self.k * 100.0]
    }

    /// Total ink coverage (TAC) as a fraction (`0.0..=4.0`, where `3.0` = 300%).
    pub fn total_ink_coverage(self) -> f64 {
        self.c + self.m + self.y + self.k
    }
}

/// Parameters for Gray Component Replacement (GCR), Under-Color Removal (UCR),
/// and Total Area Coverage (TAC) ink limiting.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct GcrParams {
    /// Fraction of the achromatic neutral component replaced by black ink K (`0.0..=1.0`).
    pub black_generation: f64,
    /// Fraction of cyan/magenta/yellow removed under generated black ink (`0.0..=1.0`).
    pub ucr_amount: f64,
    /// Maximum total ink sum `C + M + Y + K` (`1.0..=4.0`; e.g., `3.0` = 300% SWOP coated).
    pub max_ink_coverage: f64,
}

impl Default for GcrParams {
    fn default() -> Self {
        Self::standard()
    }
}

impl GcrParams {
    /// Exact mathematical RGB→CMYK with full GCR/UCR and no ink ceiling (`TAC = 400%`).
    pub const fn standard() -> Self {
        Self {
            black_generation: 1.0,
            ucr_amount: 1.0,
            max_ink_coverage: 4.0,
        }
    }

    /// Commercial coated offset press profile (SWOP / ISO Coated journal print:
    /// 100% GCR K-only pure neutrals & dark neutral text/strokes, strict 280% TAC limit).
    pub const fn offset_coated() -> Self {
        Self {
            black_generation: 1.0,
            ucr_amount: 1.0,
            max_ink_coverage: 2.8,
        }
    }

    /// Uncoated / newsprint profile (K-only pure neutrals, 240% TAC limit to prevent ink set-off).
    pub const fn newsprint() -> Self {
        Self {
            black_generation: 1.0,
            ucr_amount: 1.0,
            max_ink_coverage: 2.4,
        }
    }
}

/// Exact standard GCR RGB (`0..=255`) → CMYK (`0.0..=1.0`) conversion.
///
/// Returns `(c, m, y, k)` where:
/// - `k = 1 - max(r, g, b) / 255`
/// - `c = (1 - r/255 - k) / (1 - k)` (and `0` when `k == 1`)
pub fn rgb_to_cmyk(r: u8, g: u8, b: u8) -> (f64, f64, f64, f64) {
    let out = rgb_to_cmyk_gcr(r, g, b, GcrParams::standard());
    (out.c, out.m, out.y, out.k)
}

/// Returns `true` for dark near-neutral slate typography/axis colors (e.g. `#0F172A`, `#111827`,
/// `#1E293B`, `#334155`, `#1A1917`, `#4B4843`) that should separate to K-only black in commercial
/// press profiles so small text and hairlines never suffer 4-plate registration fringing.
fn is_dark_near_neutral(r: u8, g: u8, b: u8) -> bool {
    let max_c = r.max(g).max(b);
    let min_c = r.min(g).min(b);
    let chroma = max_c - min_c;
    max_c <= 90 && chroma <= 36 && (chroma as f64) <= 0.70 * (max_c as f64)
}

/// Tunable GCR / UCR RGB → CMYK conversion with Total Area Coverage (TAC) clamping.
///
/// - Pure neutral grays/blacks (`R == G == B`, whenever `black_generation > 0`) always separate
///   to K-only (`C = M = Y = 0`, `K = 1 - R/255`, `TAC <= 100%`).
/// - Under press-limited profiles (`max_ink_coverage < 4.0`, e.g. `GcrParams::offset_coated()`),
///   dark near-neutral text/axis slates (`#111827`, `#1E293B`, `#334155`) also snap to K-only
///   black to prevent 3/4-plate misregistration on fine typography and ticks.
/// - Chromatic colors apply GCR/UCR and enforce `C + M + Y + K <= max_ink_coverage`.
pub fn rgb_to_cmyk_gcr(r: u8, g: u8, b: u8, params: GcrParams) -> Cmyk {
    let std_p = GcrParams::standard();
    let bg = if params.black_generation.is_finite() {
        params.black_generation.clamp(0.0, 1.0)
    } else {
        std_p.black_generation
    };
    let ucr = if params.ucr_amount.is_finite() {
        params.ucr_amount.clamp(0.0, 1.0)
    } else {
        std_p.ucr_amount
    };
    let tac = if params.max_ink_coverage.is_finite() {
        params.max_ink_coverage.clamp(1.0, 4.0)
    } else {
        std_p.max_ink_coverage
    };

    // Pure neutral gray/black (R == G == B) -> strict K-only (100% GCR, TAC <= 100%).
    if bg > 0.0 && r == g && g == b {
        let k = (1.0 - (r as f64 / 255.0)).clamp(0.0, 1.0).min(tac);
        return Cmyk {
            c: 0.0,
            m: 0.0,
            y: 0.0,
            k,
        };
    }

    // Press-profile dark near-neutral slates (e.g. #111827, #1E293B, #334155) -> K-only black.
    if bg > 0.0 && tac < 4.0 - 1e-9 && is_dark_near_neutral(r, g, b) {
        let lum = (0.2126 * r as f64 + 0.7152 * g as f64 + 0.0722 * b as f64) / 255.0;
        let k = (1.0 - lum).clamp(0.0, 1.0).min(tac);
        return Cmyk {
            c: 0.0,
            m: 0.0,
            y: 0.0,
            k,
        };
    }

    let c0 = 1.0 - (r as f64 / 255.0);
    let m0 = 1.0 - (g as f64 / 255.0);
    let y0 = 1.0 - (b as f64 / 255.0);

    let k_max = c0.min(m0).min(y0);
    let k = (k_max * bg).clamp(0.0, 1.0);

    let (mut c, mut m, mut y) = if k >= 1.0 - 1e-12 {
        (0.0, 0.0, 0.0)
    } else {
        let denom = 1.0 - k;
        let c_full = ((c0 - k) / denom).clamp(0.0, 1.0);
        let m_full = ((m0 - k) / denom).clamp(0.0, 1.0);
        let y_full = ((y0 - k) / denom).clamp(0.0, 1.0);
        (
            (c0 * (1.0 - ucr) + c_full * ucr).clamp(0.0, 1.0),
            (m0 * (1.0 - ucr) + m_full * ucr).clamp(0.0, 1.0),
            (y0 * (1.0 - ucr) + y_full * ucr).clamp(0.0, 1.0),
        )
    };

    let k = k.min(tac);
    let total = c + m + y + k;
    if total > tac {
        let cmy_sum = c + m + y;
        if cmy_sum > 1e-12 {
            let scale = ((tac - k).max(0.0) / cmy_sum).clamp(0.0, 1.0);
            c *= scale;
            m *= scale;
            y *= scale;
        }
    }

    Cmyk { c, m, y, k }
}

/// Inverse CMYK (`0.0..=1.0`) → sRGB (`0..=255`) conversion.
pub fn cmyk_to_rgb(c: f64, m: f64, y: f64, k: f64) -> (u8, u8, u8) {
    let c = c.clamp(0.0, 1.0);
    let m = m.clamp(0.0, 1.0);
    let y = y.clamp(0.0, 1.0);
    let k = k.clamp(0.0, 1.0);
    let r = ((1.0 - c) * (1.0 - k) * 255.0).round().clamp(0.0, 255.0) as u8;
    let g = ((1.0 - m) * (1.0 - k) * 255.0).round().clamp(0.0, 255.0) as u8;
    let b = ((1.0 - y) * (1.0 - k) * 255.0).round().clamp(0.0, 255.0) as u8;
    (r, g, b)
}

// ---------------------------------------------------------------------------
// High-DPI Print JPEG (YCbCr 4:4:4 & Adobe CMYK 4:4:4:4) + JFIF APP0 DPI
// ---------------------------------------------------------------------------

/// Render a `usvg::Tree` and encode a high-DPI baseline print JPEG (4:4:4 YCbCr) with
/// exact JFIF APP0 `Xdensity`/`Ydensity` DPI metadata (`quality` clamped to `1..=100`).
pub fn jpeg_from_tree(
    tree: &usvg::Tree,
    opts: &RasterOptions,
    quality: u8,
) -> Result<RasterOutput, ExportError> {
    let (w, h) = opts.target.pixel_size(opts.artboard);
    let dpi = opts.target.dpi();
    validate_jpeg_dims_and_dpi(w, h, dpi)?;
    let pixmap = render_pixmap(tree, w, h)?;
    let rgb = flatten_rgb8(&pixmap, opts.background);
    drop(pixmap);
    let bytes = encode_jpeg_rgb8(&rgb, w, h, dpi, quality)?;
    Ok(RasterOutput {
        bytes,
        width_px: w,
        height_px: h,
        dpi,
    })
}

/// Render a `usvg::Tree` and encode a press-ready 4-channel Adobe CMYK JPEG (`APP14 transform = 0`,
/// inverted Photoshop CMYK convention) with JFIF APP0 DPI metadata.
pub fn cmyk_jpeg_from_tree(
    tree: &usvg::Tree,
    opts: &RasterOptions,
    quality: u8,
    gcr: GcrParams,
) -> Result<RasterOutput, ExportError> {
    let (w, h) = opts.target.pixel_size(opts.artboard);
    let dpi = opts.target.dpi();
    validate_jpeg_dims_and_dpi(w, h, dpi)?;
    let pixmap = render_pixmap(tree, w, h)?;
    let rgb = flatten_rgb8(&pixmap, opts.background);
    drop(pixmap);
    let bytes = encode_jpeg_cmyk8(&rgb, w, h, dpi, quality, gcr)?;
    Ok(RasterOutput {
        bytes,
        width_px: w,
        height_px: h,
        dpi,
    })
}

/// Encode packed RGB8 pixels into a baseline sequential DCT JPEG (4:4:4 YCbCr) with exact
/// JFIF 1.01 APP0 DPI header.
pub fn encode_jpeg_rgb8(
    rgb: &[u8],
    width_px: u32,
    height_px: u32,
    dpi: u32,
    quality: u8,
) -> Result<Vec<u8>, ExportError> {
    validate_jpeg_dims_and_dpi(width_px, height_px, dpi)?;
    crate::raster::check_raster_budget(width_px, height_px)?;
    let expected_len = (width_px as usize)
        .checked_mul(height_px as usize)
        .and_then(|px| px.checked_mul(3))
        .ok_or_else(|| ExportError::InvalidSize("RGB buffer size overflow".into()))?;
    if rgb.len() != expected_len {
        return Err(ExportError::InvalidSize("RGB buffer length mismatch".into()));
    }
    let q = quality.clamp(1, 100);
    let luma_q = scale_qtable(&STD_LUMA_QTABLE, q);
    let chroma_q = scale_qtable(&STD_CHROMA_QTABLE, q);

    let mut out = Vec::with_capacity((expected_len / 6).saturating_add(1024));
    // SOI
    out.extend_from_slice(&[0xFF, 0xD8]);
    // APP0 JFIF 1.01 with exact DPI
    write_jfif_app0(&mut out, dpi as u16);
    // DQT (0 = luminance, 1 = chrominance)
    write_dqt(&mut out, 0, &luma_q);
    write_dqt(&mut out, 1, &chroma_q);
    // SOF0 (Baseline DCT, 3 components, 4:4:4 sampling)
    write_sof0(&mut out, width_px as u16, height_px as u16, &[(1, 0x11, 0), (2, 0x11, 1), (3, 0x11, 1)]);
    // DHT (Annex K standard tables)
    write_dht(&mut out, 0x00, &DC_LUMA_BITS, &DC_LUMA_VALS);
    write_dht(&mut out, 0x10, &AC_LUMA_BITS, &AC_LUMA_VALS);
    write_dht(&mut out, 0x01, &DC_CHROMA_BITS, &DC_CHROMA_VALS);
    write_dht(&mut out, 0x11, &AC_CHROMA_BITS, &AC_CHROMA_VALS);
    // SOS
    write_sos(&mut out, &[(1, 0x00), (2, 0x11), (3, 0x11)]);

    let dc_luma = build_huff_table(&DC_LUMA_BITS, &DC_LUMA_VALS);
    let ac_luma = build_huff_table(&AC_LUMA_BITS, &AC_LUMA_VALS);
    let dc_chroma = build_huff_table(&DC_CHROMA_BITS, &DC_CHROMA_VALS);
    let ac_chroma = build_huff_table(&AC_CHROMA_BITS, &AC_CHROMA_VALS);
    let cos_table = build_dct_cos_table();

    let mut bw = JpegBitWriter::new(&mut out);
    let (mut prev_y, mut prev_cb, mut prev_cr) = (0i32, 0i32, 0i32);
    let w = width_px as usize;
    let h = height_px as usize;

    let mut y_blk = [0.0f64; 64];
    let mut cb_blk = [0.0f64; 64];
    let mut cr_blk = [0.0f64; 64];

    for by in (0..h).step_by(8) {
        for bx in (0..w).step_by(8) {
            for dy in 0..8 {
                let sy = (by + dy).min(h - 1);
                for dx in 0..8 {
                    let sx = (bx + dx).min(w - 1);
                    let idx = (sy * w + sx) * 3;
                    let r = rgb[idx] as f64;
                    let g = rgb[idx + 1] as f64;
                    let b = rgb[idx + 2] as f64;
                    let bi = dy * 8 + dx;
                    y_blk[bi] = 0.299 * r + 0.587 * g + 0.114 * b - 128.0;
                    cb_blk[bi] = -0.168736 * r - 0.331264 * g + 0.5 * b;
                    cr_blk[bi] = 0.5 * r - 0.418688 * g - 0.081312 * b;
                }
            }
            prev_y = encode_block(&y_blk, &cos_table, &luma_q, prev_y, &dc_luma, &ac_luma, &mut bw);
            prev_cb = encode_block(&cb_blk, &cos_table, &chroma_q, prev_cb, &dc_chroma, &ac_chroma, &mut bw);
            prev_cr = encode_block(&cr_blk, &cos_table, &chroma_q, prev_cr, &dc_chroma, &ac_chroma, &mut bw);
        }
    }
    bw.flush();
    // EOI
    out.extend_from_slice(&[0xFF, 0xD9]);
    Ok(out)
}

/// Encode packed RGB8 pixels into a 4-channel press-ready Adobe CMYK baseline JPEG
/// (EXIF APP1 DPI + Adobe APP14 `transform = 0`, inverted CMYK convention; omits JFIF APP0
/// per JFIF 1.02 §4 which restricts JFIF to 1- and 3-component frames).
pub fn encode_jpeg_cmyk8(
    rgb: &[u8],
    width_px: u32,
    height_px: u32,
    dpi: u32,
    quality: u8,
    gcr: GcrParams,
) -> Result<Vec<u8>, ExportError> {
    if !gcr.black_generation.is_finite()
        || !gcr.ucr_amount.is_finite()
        || !gcr.max_ink_coverage.is_finite()
    {
        return Err(ExportError::InvalidSize("GcrParams fields must be finite".into()));
    }
    validate_jpeg_dims_and_dpi(width_px, height_px, dpi)?;
    crate::raster::check_raster_budget(width_px, height_px)?;
    let expected_len = (width_px as usize)
        .checked_mul(height_px as usize)
        .and_then(|px| px.checked_mul(3))
        .ok_or_else(|| ExportError::InvalidSize("RGB buffer size overflow".into()))?;
    if rgb.len() != expected_len {
        return Err(ExportError::InvalidSize("RGB buffer length mismatch".into()));
    }
    let q = quality.clamp(1, 100);
    let luma_q = scale_qtable(&STD_LUMA_QTABLE, q);

    let mut out = Vec::with_capacity((expected_len / 6).saturating_add(9216));
    out.extend_from_slice(&[0xFF, 0xD8]);
    write_exif_dpi_app1(&mut out, dpi);
    let icc = crate::icc::cmyk_icc_v2();
    write_icc_profile_app2(&mut out, &icc);
    write_adobe_app14_cmyk(&mut out);
    write_dqt(&mut out, 0, &luma_q);
    write_sof0(
        &mut out,
        width_px as u16,
        height_px as u16,
        &[(1, 0x11, 0), (2, 0x11, 0), (3, 0x11, 0), (4, 0x11, 0)],
    );
    write_dht(&mut out, 0x00, &DC_LUMA_BITS, &DC_LUMA_VALS);
    write_dht(&mut out, 0x10, &AC_LUMA_BITS, &AC_LUMA_VALS);
    write_sos(&mut out, &[(1, 0x00), (2, 0x00), (3, 0x00), (4, 0x00)]);

    let dc_luma = build_huff_table(&DC_LUMA_BITS, &DC_LUMA_VALS);
    let ac_luma = build_huff_table(&AC_LUMA_BITS, &AC_LUMA_VALS);
    let cos_table = build_dct_cos_table();

    let mut bw = JpegBitWriter::new(&mut out);
    let mut prev = [0i32; 4];
    let w = width_px as usize;
    let h = height_px as usize;
    let mut blks = [[0.0f64; 64]; 4];

    for by in (0..h).step_by(8) {
        for bx in (0..w).step_by(8) {
            for dy in 0..8 {
                let sy = (by + dy).min(h - 1);
                for dx in 0..8 {
                    let sx = (bx + dx).min(w - 1);
                    let idx = (sy * w + sx) * 3;
                    let cmyk = rgb_to_cmyk_gcr(rgb[idx], rgb[idx + 1], rgb[idx + 2], gcr);
                    let bi = dy * 8 + dx;
                    // Adobe CMYK JPEG stores inverted ink channels: 0% ink -> 255, 100% ink -> 0
                    blks[0][bi] = (1.0 - cmyk.c) * 255.0 - 128.0;
                    blks[1][bi] = (1.0 - cmyk.m) * 255.0 - 128.0;
                    blks[2][bi] = (1.0 - cmyk.y) * 255.0 - 128.0;
                    blks[3][bi] = (1.0 - cmyk.k) * 255.0 - 128.0;
                }
            }
            for ch in 0..4 {
                prev[ch] = encode_block(&blks[ch], &cos_table, &luma_q, prev[ch], &dc_luma, &ac_luma, &mut bw);
            }
        }
    }
    bw.flush();
    out.extend_from_slice(&[0xFF, 0xD9]);
    Ok(out)
}

/// Inject or update the JFIF APP0 DPI header (`units = 1` dots/inch, `Xdensity = Ydensity = dpi`)
/// in any valid JPEG byte stream so journal systems report exact print resolution.
pub fn inject_jfif_dpi(jpeg: &[u8], dpi: u32) -> Result<Vec<u8>, ExportError> {
    if dpi == 0 || dpi > u16::MAX as u32 {
        return Err(ExportError::DpiOutOfRange {
            dpi,
            min: 1,
            max: u16::MAX as u32,
        });
    }
    if jpeg.len() < 2 || jpeg[0] != 0xFF || jpeg[1] != 0xD8 {
        return Err(ExportError::InvalidSize("not a valid JPEG SOI stream".into()));
    }
    let dpi16 = dpi as u16;
    let mut out = jpeg.to_vec();

    // Scan marker segments before SOS (0xFFDA) for an existing JFIF APP0
    let mut pos = 2usize;
    while pos + 4 <= out.len() {
        if out[pos] != 0xFF {
            break;
        }
        while pos < out.len() && out[pos] == 0xFF {
            pos += 1;
        }
        if pos >= out.len() {
            break;
        }
        let marker = out[pos];
        pos += 1;
        if marker == 0xDA || marker == 0xD9 {
            break;
        }
        if (0xD0..=0xD8).contains(&marker) || marker == 0x01 {
            continue;
        }
        if pos + 2 > out.len() {
            break;
        }
        let seg_len = u16::from_be_bytes([out[pos], out[pos + 1]]) as usize;
        if seg_len < 2 || pos + seg_len > out.len() {
            break;
        }
        if marker == 0xE0 && seg_len >= 16 && &out[pos + 2..pos + 7] == b"JFIF\0" {
            out[pos + 9] = 1; // density units = dots per inch
            let be = dpi16.to_be_bytes();
            out[pos + 10] = be[0];
            out[pos + 11] = be[1];
            out[pos + 12] = be[0];
            out[pos + 13] = be[1];
            return Ok(out);
        }
        pos += seg_len;
    }

    // No existing JFIF APP0 found — insert one immediately after SOI
    let mut patched = Vec::with_capacity(jpeg.len() + 18);
    patched.extend_from_slice(&[0xFF, 0xD8]);
    write_jfif_app0(&mut patched, dpi16);
    patched.extend_from_slice(&jpeg[2..]);
    Ok(patched)
}

/// Read `(x_dpi, y_dpi)` from a JPEG's JFIF APP0 header (`units == 1`) or EXIF APP1 IFD0
/// (`ResolutionUnit == 2`, used by JFIF-free 4-channel Adobe CMYK JPEGs).
pub fn read_jfif_dpi(jpeg: &[u8]) -> Option<(u16, u16)> {
    if jpeg.len() < 20 || jpeg[0] != 0xFF || jpeg[1] != 0xD8 {
        return None;
    }
    let mut exif_dpi: Option<(u16, u16)> = None;
    let mut pos = 2usize;
    while pos + 4 <= jpeg.len() {
        if jpeg[pos] != 0xFF {
            break;
        }
        while pos < jpeg.len() && jpeg[pos] == 0xFF {
            pos += 1;
        }
        if pos >= jpeg.len() {
            break;
        }
        let marker = jpeg[pos];
        pos += 1;
        if marker == 0xDA || marker == 0xD9 {
            break;
        }
        if (0xD0..=0xD8).contains(&marker) || marker == 0x01 {
            continue;
        }
        if pos + 2 > jpeg.len() {
            break;
        }
        let seg_len = u16::from_be_bytes([jpeg[pos], jpeg[pos + 1]]) as usize;
        if seg_len < 2 || pos + seg_len > jpeg.len() {
            break;
        }
        if marker == 0xE0 && seg_len >= 16 && &jpeg[pos + 2..pos + 7] == b"JFIF\0" {
            if jpeg[pos + 9] == 1 {
                let xd = u16::from_be_bytes([jpeg[pos + 10], jpeg[pos + 11]]);
                let yd = u16::from_be_bytes([jpeg[pos + 12], jpeg[pos + 13]]);
                return Some((xd, yd));
            }
            return None;
        }
        if marker == 0xE1 && seg_len >= 16 && &jpeg[pos + 2..pos + 8] == b"Exif\0\0" {
            if let Some(d) = parse_exif_dpi(&jpeg[pos + 8..pos + seg_len]) {
                exif_dpi = Some(d);
            }
        }
        pos += seg_len;
    }
    exif_dpi
}

fn parse_exif_dpi(tiff: &[u8]) -> Option<(u16, u16)> {
    if tiff.len() < 8 {
        return None;
    }
    let be = match &tiff[0..2] {
        b"MM" => true,
        b"II" => false,
        _ => return None,
    };
    let r16 = |off: usize| -> Option<u16> {
        let s = tiff.get(off..off + 2)?;
        Some(if be {
            u16::from_be_bytes([s[0], s[1]])
        } else {
            u16::from_le_bytes([s[0], s[1]])
        })
    };
    let r32 = |off: usize| -> Option<u32> {
        let s = tiff.get(off..off + 4)?;
        Some(if be {
            u32::from_be_bytes([s[0], s[1], s[2], s[3]])
        } else {
            u32::from_le_bytes([s[0], s[1], s[2], s[3]])
        })
    };
    if r16(2)? != 42 {
        return None;
    }
    let ifd0 = r32(4)? as usize;
    let count = r16(ifd0)? as usize;
    let mut x_dpi: Option<u16> = None;
    let mut y_dpi: Option<u16> = None;
    let mut unit: u16 = 2; // EXIF default is inches
    for i in 0..count.min(64) {
        let e = ifd0 + 2 + i * 12;
        if e + 12 > tiff.len() {
            break;
        }
        let tag = r16(e)?;
        let ty = r16(e + 2)?;
        let cnt = r32(e + 4)?;
        match tag {
            0x011A | 0x011B if ty == 5 && cnt == 1 => {
                let off = r32(e + 8)? as usize;
                let num = r32(off)?;
                let den = r32(off + 4)?;
                if let Some(q) = num.checked_div(den) {
                    let v = q.min(u16::MAX as u32) as u16;
                    if tag == 0x011A {
                        x_dpi = Some(v);
                    } else {
                        y_dpi = Some(v);
                    }
                }
            }
            0x0128 if ty == 3 && cnt == 1 => {
                unit = r16(e + 8)?;
            }
            _ => {}
        }
    }
    if unit == 2 {
        Some((x_dpi?, y_dpi?))
    } else {
        None
    }
}

fn write_exif_dpi_app1(out: &mut Vec<u8>, dpi: u32) {
    // Big-endian TIFF inside EXIF APP1: 8-byte header + 2-byte count + 3*12 IFD0 + 4-byte nextIFD
    // + 16 bytes for two RATIONAL values (XResolution, YResolution) = 64 bytes TIFF, +6 "Exif\0\0" = 70 bytes.
    let mut tiff = Vec::with_capacity(64);
    tiff.extend_from_slice(b"MM");
    tiff.extend_from_slice(&42u16.to_be_bytes());
    tiff.extend_from_slice(&8u32.to_be_bytes()); // IFD0 offset = 8
    tiff.extend_from_slice(&3u16.to_be_bytes()); // 3 entries
    let x_off: u32 = 8 + 2 + 3 * 12 + 4; // 50
    let y_off: u32 = x_off + 8; // 58
    // 0x011A XResolution (RATIONAL, count=1, offset=50)
    tiff.extend_from_slice(&0x011Au16.to_be_bytes());
    tiff.extend_from_slice(&5u16.to_be_bytes());
    tiff.extend_from_slice(&1u32.to_be_bytes());
    tiff.extend_from_slice(&x_off.to_be_bytes());
    // 0x011B YResolution (RATIONAL, count=1, offset=58)
    tiff.extend_from_slice(&0x011Bu16.to_be_bytes());
    tiff.extend_from_slice(&5u16.to_be_bytes());
    tiff.extend_from_slice(&1u32.to_be_bytes());
    tiff.extend_from_slice(&y_off.to_be_bytes());
    // 0x0128 ResolutionUnit (SHORT, count=1, value=2 inches)
    tiff.extend_from_slice(&0x0128u16.to_be_bytes());
    tiff.extend_from_slice(&3u16.to_be_bytes());
    tiff.extend_from_slice(&1u32.to_be_bytes());
    tiff.extend_from_slice(&2u16.to_be_bytes());
    tiff.extend_from_slice(&0u16.to_be_bytes());
    // Next IFD offset = 0
    tiff.extend_from_slice(&0u32.to_be_bytes());
    // XResolution & YResolution RATIONALs: dpi / 1
    tiff.extend_from_slice(&dpi.to_be_bytes());
    tiff.extend_from_slice(&1u32.to_be_bytes());
    tiff.extend_from_slice(&dpi.to_be_bytes());
    tiff.extend_from_slice(&1u32.to_be_bytes());

    let seg_len = (2 + 6 + tiff.len()) as u16;
    out.extend_from_slice(&[0xFF, 0xE1]);
    out.extend_from_slice(&seg_len.to_be_bytes());
    out.extend_from_slice(b"Exif\0\0");
    out.extend_from_slice(&tiff);
}

fn validate_jpeg_dims_and_dpi(w: u32, h: u32, dpi: u32) -> Result<(), ExportError> {
    if w == 0 || h == 0 || w > u16::MAX as u32 || h > u16::MAX as u32 {
        return Err(ExportError::InvalidSize(format!(
            "JPEG dimensions {w}x{h} outside 1..=65535"
        )));
    }
    if dpi == 0 || dpi > u16::MAX as u32 {
        return Err(ExportError::DpiOutOfRange {
            dpi,
            min: 1,
            max: u16::MAX as u32,
        });
    }
    Ok(())
}

fn write_jfif_app0(out: &mut Vec<u8>, dpi: u16) {
    out.extend_from_slice(&[0xFF, 0xE0]);
    out.extend_from_slice(&16u16.to_be_bytes());
    out.extend_from_slice(b"JFIF\0");
    out.extend_from_slice(&[1, 1]); // JFIF 1.01
    out.push(1); // units = dots per inch
    out.extend_from_slice(&dpi.to_be_bytes()); // Xdensity
    out.extend_from_slice(&dpi.to_be_bytes()); // Ydensity
    out.extend_from_slice(&[0, 0]); // no thumbnail
}

fn write_adobe_app14_cmyk(out: &mut Vec<u8>) {
    out.extend_from_slice(&[0xFF, 0xEE]);
    out.extend_from_slice(&14u16.to_be_bytes());
    out.extend_from_slice(b"Adobe");
    out.extend_from_slice(&100u16.to_be_bytes()); // version 100
    out.extend_from_slice(&0u16.to_be_bytes()); // flags0
    out.extend_from_slice(&0u16.to_be_bytes()); // flags1
    out.push(0); // transform = 0 (raw CMYK for 4-component frame)
}

/// Write an ICC profile into JPEG `APP2` (`0xFF 0xE2`) `ICC_PROFILE\0` chunk(s) per ICC.1 Annex B.4.
fn write_icc_profile_app2(out: &mut Vec<u8>, icc: &[u8]) {
    if icc.is_empty() {
        return;
    }
    const HEADER_ID: &[u8; 12] = b"ICC_PROFILE\0";
    // Max APP2 payload = 65535 - 2 (len) - 12 (id) - 2 (seq/total) = 65519 bytes.
    const MAX_CHUNK: usize = 65_519;
    let total_chunks = icc.len().div_ceil(MAX_CHUNK);
    debug_assert!(total_chunks <= 255);
    for (idx, chunk) in icc.chunks(MAX_CHUNK).enumerate() {
        let seg_len = (2 + HEADER_ID.len() + 2 + chunk.len()) as u16;
        out.extend_from_slice(&[0xFF, 0xE2]);
        out.extend_from_slice(&seg_len.to_be_bytes());
        out.extend_from_slice(HEADER_ID);
        out.push((idx + 1) as u8);
        out.push(total_chunks as u8);
        out.extend_from_slice(chunk);
    }
}

/// Extract the reassembled ICC profile bytes from JPEG `APP2` (`ICC_PROFILE\0`) marker segments.
pub fn extract_jpeg_icc_profile(jpeg: &[u8]) -> Option<Vec<u8>> {
    if jpeg.len() < 4 || jpeg[0] != 0xFF || jpeg[1] != 0xD8 {
        return None;
    }
    const HEADER_ID: &[u8; 12] = b"ICC_PROFILE\0";
    let mut chunks: Vec<(u8, &[u8])> = Vec::new();
    let mut expected_total: Option<u8> = None;
    let mut pos = 2usize;
    while pos + 4 <= jpeg.len() {
        if jpeg[pos] != 0xFF {
            break;
        }
        while pos < jpeg.len() && jpeg[pos] == 0xFF {
            pos += 1;
        }
        if pos >= jpeg.len() {
            break;
        }
        let marker = jpeg[pos];
        pos += 1;
        if marker == 0xDA || marker == 0xD9 {
            break;
        }
        if (0xD0..=0xD8).contains(&marker) || marker == 0x01 {
            continue;
        }
        if pos + 2 > jpeg.len() {
            break;
        }
        let seg_len = u16::from_be_bytes([jpeg[pos], jpeg[pos + 1]]) as usize;
        if seg_len < 2 || pos + seg_len > jpeg.len() {
            break;
        }
        if marker == 0xE2 && seg_len >= 16 && &jpeg[pos + 2..pos + 14] == HEADER_ID {
            let seq = jpeg[pos + 14];
            let total = jpeg[pos + 15];
            if seq >= 1 && total >= seq {
                expected_total = Some(total);
                chunks.push((seq, &jpeg[pos + 16..pos + seg_len]));
            }
        }
        pos += seg_len;
    }
    let total = expected_total?;
    if chunks.len() != total as usize {
        return None;
    }
    chunks.sort_by_key(|(seq, _)| *seq);
    let mut out = Vec::new();
    for (idx, (seq, data)) in chunks.into_iter().enumerate() {
        if seq as usize != idx + 1 {
            return None;
        }
        out.extend_from_slice(data);
    }
    Some(out)
}

fn write_dqt(out: &mut Vec<u8>, table_id: u8, qtable_zigzag: &[u8; 64]) {
    out.extend_from_slice(&[0xFF, 0xDB]);
    out.extend_from_slice(&67u16.to_be_bytes());
    out.push(table_id & 0x0F); // 8-bit precision (0 << 4) | table_id
    out.extend_from_slice(qtable_zigzag);
}

fn write_sof0(out: &mut Vec<u8>, width: u16, height: u16, components: &[(u8, u8, u8)]) {
    out.extend_from_slice(&[0xFF, 0xC0]);
    let len = 8 + 3 * components.len() as u16;
    out.extend_from_slice(&len.to_be_bytes());
    out.push(8); // 8-bit precision
    out.extend_from_slice(&height.to_be_bytes());
    out.extend_from_slice(&width.to_be_bytes());
    out.push(components.len() as u8);
    for &(id, sampling, qid) in components {
        out.extend_from_slice(&[id, sampling, qid]);
    }
}

fn write_dht(out: &mut Vec<u8>, tc_th: u8, bits: &[u8; 16], vals: &[u8]) {
    out.extend_from_slice(&[0xFF, 0xC4]);
    let len = (2 + 1 + 16 + vals.len()) as u16;
    out.extend_from_slice(&len.to_be_bytes());
    out.push(tc_th);
    out.extend_from_slice(bits);
    out.extend_from_slice(vals);
}

fn write_sos(out: &mut Vec<u8>, components: &[(u8, u8)]) {
    out.extend_from_slice(&[0xFF, 0xDA]);
    let len = (6 + 2 * components.len()) as u16;
    out.extend_from_slice(&len.to_be_bytes());
    out.push(components.len() as u8);
    for &(id, td_ta) in components {
        out.extend_from_slice(&[id, td_ta]);
    }
    out.extend_from_slice(&[0, 63, 0]); // Ss=0, Se=63, AhAl=0
}

fn scale_qtable(base_natural: &[u8; 64], quality: u8) -> [u8; 64] {
    let q = quality.clamp(1, 100) as u32;
    let scale = if q < 50 { 5000 / q } else { 200 - 2 * q };
    let mut zigzag = [1u8; 64];
    for i in 0..64 {
        let natural_idx = ZIGZAG[i];
        let v = ((base_natural[natural_idx] as u32 * scale + 50) / 100).clamp(1, 255);
        zigzag[i] = v as u8;
    }
    zigzag
}

fn build_dct_cos_table() -> [[f64; 8]; 8] {
    let mut t = [[0.0f64; 8]; 8];
    let inv_sqrt8 = 1.0 / (8.0f64).sqrt();
    for (u, row) in t.iter_mut().enumerate() {
        let alpha = if u == 0 { inv_sqrt8 } else { 0.5 };
        for (x, cell) in row.iter_mut().enumerate() {
            *cell = alpha * (((2 * x + 1) * u) as f64 * PI / 16.0).cos();
        }
    }
    t
}

fn fdct_8x8(block: &[f64; 64], cos: &[[f64; 8]; 8]) -> [f64; 64] {
    let mut tmp = [0.0f64; 64];
    // 1D DCT along rows
    for y in 0..8 {
        let row = y * 8;
        for u in 0..8 {
            let mut sum = 0.0;
            for x in 0..8 {
                sum += block[row + x] * cos[u][x];
            }
            tmp[row + u] = sum;
        }
    }
    // 1D DCT along columns
    let mut out = [0.0f64; 64];
    for u in 0..8 {
        for v in 0..8 {
            let mut sum = 0.0;
            for y in 0..8 {
                sum += tmp[y * 8 + u] * cos[v][y];
            }
            out[v * 8 + u] = sum;
        }
    }
    out
}

fn build_huff_table(bits: &[u8; 16], vals: &[u8]) -> [(u16, u8); 256] {
    let mut table = [(0u16, 0u8); 256];
    let mut code: u32 = 0;
    let mut k = 0usize;
    for (len_idx, &count) in bits.iter().enumerate() {
        let bit_len = (len_idx + 1) as u8;
        for _ in 0..count {
            let sym = vals[k] as usize;
            table[sym] = (code as u16, bit_len);
            code += 1;
            k += 1;
        }
        code <<= 1;
    }
    table
}

fn jpeg_category_and_bits(val: i32) -> (u8, u16) {
    if val == 0 {
        return (0, 0);
    }
    let abs_v = val.unsigned_abs();
    let cat = (32 - abs_v.leading_zeros()).min(11) as u8;
    let bits = if val > 0 {
        val as u16
    } else {
        (val + ((1i32 << cat) - 1)) as u16
    };
    (cat, bits)
}

fn encode_block(
    block: &[f64; 64],
    cos: &[[f64; 8]; 8],
    qtable_zigzag: &[u8; 64],
    prev_dc: i32,
    dc_table: &[(u16, u8); 256],
    ac_table: &[(u16, u8); 256],
    bw: &mut JpegBitWriter<'_>,
) -> i32 {
    let dct = fdct_8x8(block, cos);
    let mut zz = [0i32; 64];
    for i in 0..64 {
        let coeff = dct[ZIGZAG[i]] / qtable_zigzag[i] as f64;
        zz[i] = (coeff.round() as i32).clamp(-1023, 1023);
    }

    // DC coefficient (differential)
    let dc = zz[0];
    let diff = dc - prev_dc;
    let (dc_cat, dc_bits) = jpeg_category_and_bits(diff);
    let (h_code, h_len) = dc_table[dc_cat as usize];
    bw.write_bits(h_code as u32, h_len);
    if dc_cat > 0 {
        bw.write_bits(dc_bits as u32, dc_cat);
    }

    // AC coefficients (run-length encoded)
    let mut last_nz = 63usize;
    while last_nz > 0 && zz[last_nz] == 0 {
        last_nz -= 1;
    }
    if last_nz == 0 {
        let (eob_code, eob_len) = ac_table[0x00];
        bw.write_bits(eob_code as u32, eob_len);
        return dc;
    }

    let mut i = 1usize;
    while i <= last_nz {
        let mut zero_run = 0usize;
        while i <= last_nz && zz[i] == 0 {
            zero_run += 1;
            i += 1;
        }
        while zero_run >= 16 {
            let (zrl_code, zrl_len) = ac_table[0xF0];
            bw.write_bits(zrl_code as u32, zrl_len);
            zero_run -= 16;
        }
        let (cat, bits) = jpeg_category_and_bits(zz[i]);
        let rs = ((zero_run as u8) << 4) | cat;
        let (ac_code, ac_len) = ac_table[rs as usize];
        bw.write_bits(ac_code as u32, ac_len);
        bw.write_bits(bits as u32, cat);
        i += 1;
    }

    if last_nz < 63 {
        let (eob_code, eob_len) = ac_table[0x00];
        bw.write_bits(eob_code as u32, eob_len);
    }

    dc
}

struct JpegBitWriter<'a> {
    out: &'a mut Vec<u8>,
    bit_buf: u32,
    bit_count: u8,
}

impl<'a> JpegBitWriter<'a> {
    fn new(out: &'a mut Vec<u8>) -> Self {
        Self {
            out,
            bit_buf: 0,
            bit_count: 0,
        }
    }

    #[inline]
    fn write_bits(&mut self, bits: u32, count: u8) {
        if count == 0 {
            return;
        }
        let mask = (1u32 << count) - 1;
        self.bit_buf = (self.bit_buf << count) | (bits & mask);
        self.bit_count += count;
        while self.bit_count >= 8 {
            self.bit_count -= 8;
            let byte = ((self.bit_buf >> self.bit_count) & 0xFF) as u8;
            self.out.push(byte);
            if byte == 0xFF {
                self.out.push(0x00); // JPEG byte stuffing
            }
        }
    }

    fn flush(&mut self) {
        if self.bit_count > 0 {
            let pad = 8 - self.bit_count;
            let ones = (1u32 << pad) - 1;
            self.write_bits(ones, pad);
        }
    }
}

/// Zig-zag scan order mapping `zigzag_index -> natural_row_major_index`.
const ZIGZAG: [usize; 64] = [
    0, 1, 8, 16, 9, 2, 3, 10,
    17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34,
    27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36,
    29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46,
    53, 60, 61, 54, 47, 55, 62, 63,
];

/// ITU-T T.81 Table K.1 standard luminance quantization table (natural order).
const STD_LUMA_QTABLE: [u8; 64] = [
    16, 11, 10, 16, 24, 40, 51, 61,
    12, 12, 14, 19, 26, 58, 60, 55,
    14, 13, 16, 24, 40, 57, 69, 56,
    14, 17, 22, 29, 51, 87, 80, 62,
    18, 22, 37, 56, 68, 109, 103, 77,
    24, 35, 55, 64, 81, 104, 113, 92,
    49, 64, 78, 87, 103, 121, 120, 101,
    72, 92, 95, 98, 112, 100, 103, 99,
];

/// ITU-T T.81 Table K.2 standard chrominance quantization table (natural order).
const STD_CHROMA_QTABLE: [u8; 64] = [
    17, 18, 24, 47, 99, 99, 99, 99,
    18, 21, 26, 66, 99, 99, 99, 99,
    24, 26, 56, 99, 99, 99, 99, 99,
    47, 66, 99, 99, 99, 99, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99,
];

// ITU-T T.81 Annex K standard Huffman tables (K.3, K.4, K.5, K.6)
const DC_LUMA_BITS: [u8; 16] = [0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0];
const DC_LUMA_VALS: [u8; 12] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

const DC_CHROMA_BITS: [u8; 16] = [0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0];
const DC_CHROMA_VALS: [u8; 12] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11];

const AC_LUMA_BITS: [u8; 16] = [0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 125];
const AC_LUMA_VALS: [u8; 162] = [
    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12,
    0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61, 0x07,
    0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xA1, 0x08,
    0x23, 0x42, 0xB1, 0xC1, 0x15, 0x52, 0xD1, 0xF0,
    0x24, 0x33, 0x62, 0x72, 0x82, 0x09, 0x0A, 0x16,
    0x17, 0x18, 0x19, 0x1A, 0x25, 0x26, 0x27, 0x28,
    0x29, 0x2A, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39,
    0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49,
    0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59,
    0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69,
    0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79,
    0x7A, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
    0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98,
    0x99, 0x9A, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7,
    0xA8, 0xA9, 0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6,
    0xB7, 0xB8, 0xB9, 0xBA, 0xC2, 0xC3, 0xC4, 0xC5,
    0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xD2, 0xD3, 0xD4,
    0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA, 0xE1, 0xE2,
    0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xEA,
    0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8,
    0xF9, 0xFA,
];

const AC_CHROMA_BITS: [u8; 16] = [0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 119];
const AC_CHROMA_VALS: [u8; 162] = [
    0x00, 0x01, 0x02, 0x03, 0x11, 0x04, 0x05, 0x21,
    0x31, 0x06, 0x12, 0x41, 0x51, 0x07, 0x61, 0x71,
    0x13, 0x22, 0x32, 0x81, 0x08, 0x14, 0x42, 0x91,
    0xA1, 0xB1, 0xC1, 0x09, 0x23, 0x33, 0x52, 0xF0,
    0x15, 0x62, 0x72, 0xD1, 0x0A, 0x16, 0x24, 0x34,
    0xE1, 0x25, 0xF1, 0x17, 0x18, 0x19, 0x1A, 0x26,
    0x27, 0x28, 0x29, 0x2A, 0x35, 0x36, 0x37, 0x38,
    0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48,
    0x49, 0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58,
    0x59, 0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68,
    0x69, 0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78,
    0x79, 0x7A, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87,
    0x88, 0x89, 0x8A, 0x92, 0x93, 0x94, 0x95, 0x96,
    0x97, 0x98, 0x99, 0x9A, 0xA2, 0xA3, 0xA4, 0xA5,
    0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xB2, 0xB3, 0xB4,
    0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xBA, 0xC2, 0xC3,
    0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xD2,
    0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA,
    0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9,
    0xEA, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8,
    0xF9, 0xFA,
];

// ---------------------------------------------------------------------------
// Pure-Rust Lossless Static WebP (RIFF / WEBP / VP8L, RFC 9649)
// ---------------------------------------------------------------------------

/// Render a `usvg::Tree` and encode a lossless static WebP (`VP8L`) image.
/// Honors `opts.transparent` (RGBA8 when true, opaque RGB8 composited over `opts.background` otherwise).
pub fn webp_from_tree(tree: &usvg::Tree, opts: &RasterOptions) -> Result<RasterOutput, ExportError> {
    let (w, h) = opts.target.pixel_size(opts.artboard);
    if w == 0 || h == 0 || w > 16_384 || h > 16_384 {
        return Err(ExportError::InvalidSize(format!(
            "WebP VP8L dimensions {w}x{h} outside 1..=16384"
        )));
    }
    let pixmap = render_pixmap(tree, w, h)?;
    let bytes = if opts.transparent {
        encode_webp_lossless(&straight_rgba8(&pixmap), 4, w, h)?
    } else {
        encode_webp_lossless(&flatten_rgb8(&pixmap, opts.background), 3, w, h)?
    };
    Ok(RasterOutput {
        bytes,
        width_px: w,
        height_px: h,
        dpi: opts.target.dpi(),
    })
}

/// Encode packed RGB8 (`channels = 3`) or straight RGBA8 (`channels = 4`) as a lossless
/// RFC 9649 static WebP (`RIFF....WEBPVP8L...`).
pub fn encode_webp_lossless(
    data: &[u8],
    channels: u8,
    width_px: u32,
    height_px: u32,
) -> Result<Vec<u8>, ExportError> {
    if !matches!(channels, 3 | 4) {
        return Err(ExportError::InvalidSize(format!(
            "WebP expects 3 (RGB8) or 4 (RGBA8) channels, got {channels}"
        )));
    }
    if width_px == 0 || height_px == 0 || width_px > 16_384 || height_px > 16_384 {
        return Err(ExportError::InvalidSize(format!(
            "WebP VP8L dimensions {width_px}x{height_px} outside 1..=16384"
        )));
    }
    crate::raster::check_raster_budget(width_px, height_px)?;
    let pixel_count = (width_px as usize)
        .checked_mul(height_px as usize)
        .ok_or_else(|| ExportError::InvalidSize("WebP pixel count overflow".into()))?;
    let stride = channels as usize;
    let expected_len = pixel_count
        .checked_mul(stride)
        .ok_or_else(|| ExportError::InvalidSize("WebP buffer size overflow".into()))?;
    if data.len() != expected_len {
        return Err(ExportError::InvalidSize("WebP pixel buffer length mismatch".into()));
    }

    // Collect distinct channel values (up to 3) for compact VP8L simple prefix coding.
    let mut g_uniq = DistinctTracker::new();
    let mut r_uniq = DistinctTracker::new();
    let mut b_uniq = DistinctTracker::new();
    let mut a_uniq = DistinctTracker::new();

    for px in data.chunks_exact(stride) {
        r_uniq.push(px[0]);
        g_uniq.push(px[1]);
        b_uniq.push(px[2]);
        a_uniq.push(if stride == 4 { px[3] } else { 255 });
    }

    let alpha_is_used = if stride == 4 {
        !matches!(a_uniq.mode(), ChannelCoding::Single(255))
    } else {
        false
    };

    let g_mode = g_uniq.mode();
    let r_mode = r_uniq.mode();
    let b_mode = b_uniq.mode();
    let a_mode = a_uniq.mode();

    let mut bw = LsbBitWriter::with_capacity(pixel_count * stride + 128);
    // VP8L 5-byte header
    bw.write_bits(0x2F, 8);
    bw.write_bits(width_px - 1, 14);
    bw.write_bits(height_px - 1, 14);
    bw.write_bits(u32::from(alpha_is_used), 1);
    bw.write_bits(0, 3); // version = 0

    // No transforms, no color cache, no meta prefix
    bw.write_bits(0, 1);
    bw.write_bits(0, 1);
    bw.write_bits(0, 1);

    // 5 prefix code definitions: Green (280), Red (256), Blue (256), Alpha (256), Distance (40)
    write_vp8l_prefix_code(&mut bw, g_mode, true);
    write_vp8l_prefix_code(&mut bw, r_mode, false);
    write_vp8l_prefix_code(&mut bw, b_mode, false);
    write_vp8l_prefix_code(&mut bw, a_mode, false);
    write_vp8l_prefix_code(&mut bw, ChannelCoding::Single(0), false); // Distance (unused)

    // Literal pixel stream in VP8L order: Green, Red, Blue, Alpha
    for px in data.chunks_exact(stride) {
        let r = px[0];
        let g = px[1];
        let b = px[2];
        let a = if stride == 4 { px[3] } else { 255 };
        write_vp8l_symbol(&mut bw, g_mode, g);
        write_vp8l_symbol(&mut bw, r_mode, r);
        write_vp8l_symbol(&mut bw, b_mode, b);
        write_vp8l_symbol(&mut bw, a_mode, a);
    }

    let payload = bw.finish();
    let payload_len = payload.len() as u32;
    let pad = payload.len() & 1;
    let riff_size = 4 + 8 + payload_len + pad as u32;

    let mut webp = Vec::with_capacity(12 + 8 + payload.len() + pad);
    webp.extend_from_slice(b"RIFF");
    webp.extend_from_slice(&riff_size.to_le_bytes());
    webp.extend_from_slice(b"WEBP");
    webp.extend_from_slice(b"VP8L");
    webp.extend_from_slice(&payload_len.to_le_bytes());
    webp.extend_from_slice(&payload);
    if pad == 1 {
        webp.push(0);
    }
    Ok(webp)
}

#[derive(Clone, Copy)]
enum ChannelCoding {
    Single(u8),
    Pair(u8, u8),
    Flat8Bit,
}

struct DistinctTracker {
    count: u8,
    vals: [u8; 2],
}

impl DistinctTracker {
    fn new() -> Self {
        Self {
            count: 0,
            vals: [0, 0],
        }
    }

    #[inline]
    fn push(&mut self, v: u8) {
        match self.count {
            0 => {
                self.vals[0] = v;
                self.count = 1;
            }
            1 => {
                if self.vals[0] != v {
                    self.vals[1] = v;
                    self.count = 2;
                }
            }
            2 if self.vals[0] != v && self.vals[1] != v => {
                self.count = 3;
            }
            _ => {}
        }
    }

    fn mode(&self) -> ChannelCoding {
        match self.count {
            0 => ChannelCoding::Single(0),
            1 => ChannelCoding::Single(self.vals[0]),
            2 => ChannelCoding::Pair(self.vals[0], self.vals[1]),
            _ => ChannelCoding::Flat8Bit,
        }
    }
}

fn write_vp8l_prefix_code(bw: &mut LsbBitWriter, mode: ChannelCoding, is_green: bool) {
    match mode {
        ChannelCoding::Single(s0) => {
            bw.write_bits(1, 1); // simple code
            bw.write_bits(0, 1); // num_symbols - 1 = 0 (1 symbol)
            if s0 <= 1 {
                bw.write_bits(0, 1); // is_first_8bits = 0
                bw.write_bits(s0 as u32, 1);
            } else {
                bw.write_bits(1, 1); // is_first_8bits = 1
                bw.write_bits(s0 as u32, 8);
            }
        }
        ChannelCoding::Pair(s0, s1) => {
            bw.write_bits(1, 1); // simple code
            bw.write_bits(1, 1); // num_symbols - 1 = 1 (2 symbols)
            if s0 <= 1 {
                bw.write_bits(0, 1);
                bw.write_bits(s0 as u32, 1);
            } else {
                bw.write_bits(1, 1);
                bw.write_bits(s0 as u32, 8);
            }
            bw.write_bits(s1 as u32, 8);
        }
        ChannelCoding::Flat8Bit => {
            // Normal prefix code where all 256 literal symbols (0..=255) have code length 8.
            // kCodeLengthCodeOrder = [17, 18, 0, 1, 2, 3, 4, 5, 16, 6, 7, 8, ...]
            // index 8 = symbol 16 (repeat prev non-zero 3..=6 times), index 11 = symbol 8 (length 8).
            bw.write_bits(0, 1); // normal code
            bw.write_bits(12 - 4, 4); // num_code_lengths = 12 (indices 0..=11)
            for idx in 0..12 {
                // Canonical 1-bit codes: symbol 8 -> bit 0, symbol 16 -> bit 1.
                let cl = if idx == 8 || idx == 11 { 1 } else { 0 };
                bw.write_bits(cl, 3);
            }
            if is_green {
                // Green alphabet has 280 symbols; stop reading after exactly 44 code-length
                // tokens (1 + 42 + 1 = 44 tokens covering symbols 0..256; 256..280 stay 0).
                bw.write_bits(1, 1); // use_max_symbol = 1
                bw.write_bits(2, 3); // length_nbits = 2 + 2*2 = 6
                bw.write_bits(42, 6); // max_symbol = 2 + 42 = 44 tokens
            } else {
                bw.write_bits(0, 1); // use_max_symbol = 0 -> full 256 symbols
            }
            // Emit 256 lengths of 8: 1 + 42*6 + 3 = 256
            bw.write_bits(0, 1); // symbol 8 -> length 8 (count = 1)
            for _ in 0..42 {
                bw.write_bits(1, 1); // symbol 16
                bw.write_bits(3, 2); // repeat 3 + 3 = 6 times
            }
            bw.write_bits(1, 1); // symbol 16
            bw.write_bits(0, 2); // repeat 3 + 0 = 3 times -> total 256
        }
    }
}

#[inline]
fn write_vp8l_symbol(bw: &mut LsbBitWriter, mode: ChannelCoding, sym: u8) {
    match mode {
        ChannelCoding::Single(_) => {} // 0 bits
        ChannelCoding::Pair(s0, _) => {
            bw.write_bits(u32::from(sym != s0), 1);
        }
        ChannelCoding::Flat8Bit => {
            // Complete 8-bit canonical code: MSB-first symbol `sym` reversed for LSB-first stream
            bw.write_bits(sym.reverse_bits() as u32, 8);
        }
    }
}

struct LsbBitWriter {
    out: Vec<u8>,
    bit_buf: u64,
    bit_count: u8,
}

impl LsbBitWriter {
    fn with_capacity(cap: usize) -> Self {
        Self {
            out: Vec::with_capacity(cap),
            bit_buf: 0,
            bit_count: 0,
        }
    }

    #[inline]
    fn write_bits(&mut self, bits: u32, count: u8) {
        if count == 0 {
            return;
        }
        let mask = (1u64 << count) - 1;
        self.bit_buf |= ((bits as u64) & mask) << self.bit_count;
        self.bit_count += count;
        while self.bit_count >= 8 {
            self.out.push((self.bit_buf & 0xFF) as u8);
            self.bit_buf >>= 8;
            self.bit_count -= 8;
        }
    }

    fn finish(mut self) -> Vec<u8> {
        if self.bit_count > 0 {
            self.out.push((self.bit_buf & 0xFF) as u8);
        }
        self.out
    }
}

// ---------------------------------------------------------------------------
// LaTeX figure & caption bundle helpers
// ---------------------------------------------------------------------------

/// Escape LaTeX special characters in caption text so generated snippets compile cleanly.
pub fn escape_latex(text: &str) -> String {
    let mut out = String::with_capacity(text.len() + 16);
    for c in text.chars() {
        match c {
            '\\' => out.push_str(r"\textbackslash{}"),
            '{' => out.push_str(r"\{"),
            '}' => out.push_str(r"\}"),
            '$' => out.push_str(r"\$"),
            '&' => out.push_str(r"\&"),
            '#' => out.push_str(r"\#"),
            '%' => out.push_str(r"\%"),
            '_' => out.push_str(r"\_"),
            '^' => out.push_str(r"\textasciicircum{}"),
            '~' => out.push_str(r"\textasciitilde{}"),
            c => out.push(c),
        }
    }
    out
}

/// Generate a publication-ready LaTeX `\begin{figure}[t]...\end{figure}` snippet.
///
/// Automatically promotes multi-column presets (`*-2col`, `*-3col`, `nih-r01-full`) to
/// `\begin{figure*}[t]...\end{figure*}`, formats physical width cleanly (`183mm` / `132.1mm`),
/// escapes LaTeX characters in `caption`, and synthesizes a clean `\label{fig:...}`.
pub fn latex_figure_snippet(
    filename: &str,
    caption: &str,
    width_mm: f64,
    preset: Option<&JournalSpec>,
) -> String {
    let env = if preset.is_some_and(is_multicolumn_preset) {
        "figure*"
    } else {
        "figure"
    };

    let width_str = format_mm(if width_mm.is_finite() && width_mm > 0.0 {
        width_mm
    } else {
        preset.map(|p| p.width_mm).unwrap_or(89.0)
    });

    let label = sanitize_latex_label(filename);
    let safe_filename = sanitize_latex_filename(filename);
    let escaped_caption = escape_latex(caption);

    let mut out = String::with_capacity(256 + escaped_caption.len());
    if let Some(p) = preset {
        let _ = writeln!(
            out,
            "% FigSmith LaTeX snippet | Preset: {} ({}, max height {}mm)",
            p.id.replace(['\r', '\n'], " "),
            p.publisher.replace(['\r', '\n'], " "),
            format_mm(p.max_height_mm)
        );
    }
    let _ = writeln!(out, "\\begin{{{env}}}[t]");
    out.push_str("  \\centering\n");
    let _ = writeln!(
        out,
        "  \\includegraphics[width={width_str}mm]{{{safe_filename}}}"
    );
    let _ = writeln!(out, "  \\caption{{{escaped_caption}}}");
    let _ = writeln!(out, "  \\label{{fig:{label}}}");
    let _ = writeln!(out, "\\end{{{env}}}");
    out
}

/// Generate a LaTeX figure snippet plus commented SPDX / CC-BY attribution credits from `metadata`.
pub fn latex_figure_bundle(
    filename: &str,
    caption: &str,
    width_mm: f64,
    preset: Option<&JournalSpec>,
    metadata: &PdfMetadata,
) -> String {
    let mut out = latex_figure_snippet(filename, caption, width_mm, preset);
    let ledger = normalized_ledger(&metadata.attribution);
    if !ledger.is_empty() {
        out.push_str("% Third-party asset attribution:\n");
        for entry in ledger {
            let line = entry.credit_line().replace(['\r', '\n'], " ");
            let _ = writeln!(out, "%   - {line}");
        }
    }
    out
}

fn is_multicolumn_preset(spec: &JournalSpec) -> bool {
    spec.id.contains("2col") || spec.id.contains("3col") || spec.id == "nih-r01-full"
}

fn format_mm(mm: f64) -> String {
    let rounded = (mm * 100.0).round() / 100.0;
    if (rounded - rounded.round()).abs() < 1e-6 {
        format!("{}", rounded.round() as i64)
    } else {
        let mut s = format!("{rounded:.2}");
        while s.ends_with('0') {
            s.pop();
        }
        if s.ends_with('.') {
            s.pop();
        }
        s
    }
}

fn sanitize_latex_filename(filename: &str) -> String {
    let mut clean: String = filename
        .chars()
        .filter(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | '/' | '-'))
        .collect();
    while clean.contains("..") {
        clean = clean.replace("..", "");
    }
    let trimmed = clean.trim_matches('/');
    if trimmed.is_empty() {
        "figure.pdf".to_string()
    } else {
        trimmed.to_string()
    }
}

fn sanitize_latex_label(filename: &str) -> String {
    let base = filename
        .rsplit(['/', '\\'])
        .next()
        .unwrap_or(filename);
    let stem = base.rsplit_once('.').map(|(s, _)| s).unwrap_or(base);
    let mut out = String::new();
    let mut prev_dash = false;
    for c in stem.chars() {
        if c.is_ascii_alphanumeric() {
            out.push(c.to_ascii_lowercase());
            prev_dash = false;
        } else if !prev_dash && !out.is_empty() {
            out.push('-');
            prev_dash = true;
        }
    }
    while out.ends_with('-') {
        out.pop();
    }
    if out.is_empty() {
        "figure".to_string()
    } else {
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::journals;
    use crate::raster::{ArtboardMm, RasterTarget};

    fn parse_svg(svg: &str) -> usvg::Tree {
        usvg::Tree::from_str(
            svg,
            &usvg::Options {
                resources_dir: None,
                ..Default::default()
            },
            &usvg::Resolvers::default(),
        )
        .unwrap()
    }

    fn base64_encode(input: &[u8]) -> String {
        const TABLE: &[u8; 64] =
            b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        let mut out = String::with_capacity(input.len().div_ceil(3) * 4);
        for chunk in input.chunks(3) {
            let b0 = chunk[0] as u32;
            let b1 = if chunk.len() > 1 { chunk[1] as u32 } else { 0 };
            let b2 = if chunk.len() > 2 { chunk[2] as u32 } else { 0 };
            let n = (b0 << 16) | (b1 << 8) | b2;
            out.push(TABLE[((n >> 18) & 63) as usize] as char);
            out.push(TABLE[((n >> 12) & 63) as usize] as char);
            out.push(if chunk.len() > 1 {
                TABLE[((n >> 6) & 63) as usize] as char
            } else {
                '='
            });
            out.push(if chunk.len() > 2 {
                TABLE[(n & 63) as usize] as char
            } else {
                '='
            });
        }
        out
    }

    /// Verify our encoded JPEG or WebP decodes cleanly through `usvg` + `resvg`
    /// (`zune-jpeg` / `image-webp` decoders bundled inside `resvg`).
    fn decode_via_resvg(mime: &str, bytes: &[u8], w: u32, h: u32) -> tiny_skia::Pixmap {
        let b64 = base64_encode(bytes);
        let svg = format!(
            r#"<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><image width="{w}" height="{h}" href="data:{mime};base64,{b64}"/></svg>"#
        );
        let tree = parse_svg(&svg);
        let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
        resvg::render(&tree, tiny_skia::Transform::identity(), &mut pm.as_mut());
        pm
    }

    #[test]
    fn rgb_to_cmyk_exact_primaries_and_roundtrip() {
        assert_eq!(rgb_to_cmyk(0, 0, 0), (0.0, 0.0, 0.0, 1.0));
        assert_eq!(rgb_to_cmyk(255, 255, 255), (0.0, 0.0, 0.0, 0.0));
        assert_eq!(rgb_to_cmyk(255, 0, 0), (0.0, 1.0, 1.0, 0.0));
        assert_eq!(rgb_to_cmyk(0, 255, 0), (1.0, 0.0, 1.0, 0.0));
        assert_eq!(rgb_to_cmyk(0, 0, 255), (1.0, 1.0, 0.0, 0.0));
        assert_eq!(rgb_to_cmyk(0, 255, 255), (1.0, 0.0, 0.0, 0.0));

        // Round-trip arbitrary editorial colors
        for (r, g, b) in [(222, 116, 84), (103, 148, 184), (82, 163, 134), (26, 25, 23)] {
            let (c, m, y, k) = rgb_to_cmyk(r, g, b);
            assert_eq!(cmyk_to_rgb(c, m, y, k), (r, g, b));
        }

        // Offset coated uses K-only (100% GCR) for pure black (#000000 -> 0/0/0/100%, TAC = 100%)
        let coated = rgb_to_cmyk_gcr(0, 0, 0, GcrParams::offset_coated());
        assert_eq!((coated.c, coated.m, coated.y, coated.k), (0.0, 0.0, 0.0, 1.0));
        assert!(coated.total_ink_coverage() <= 1.0 + 1e-9);
        assert_eq!(coated.to_u8(), [0, 0, 0, 255]);
        assert!((coated.to_percent()[3] - 100.0).abs() < 1e-9);
    }

    #[test]
    fn jpeg_from_tree_writes_exact_dpi_and_decodes_cleanly() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24" viewBox="0 0 32 24">
            <rect x="0" y="0" width="16" height="24" fill="#DE7454"/>
            <rect x="16" y="0" width="16" height="24" fill="#3E6B8E"/>
        </svg>"##;
        let tree = parse_svg(svg);
        let opts = RasterOptions::new(
            ArtboardMm {
                width_mm: 32.0,
                height_mm: 24.0,
            },
            RasterTarget::ExactPixels {
                width_px: 32,
                height_px: 24,
                dpi: 600,
            },
        );
        let out = jpeg_from_tree(&tree, &opts, 95).unwrap();
        assert_eq!(&out.bytes[..2], &[0xFF, 0xD8]);
        assert_eq!(&out.bytes[out.bytes.len() - 2..], &[0xFF, 0xD9]);
        assert_eq!(read_jfif_dpi(&out.bytes), Some((600, 600)));

        // Re-patch to 300 DPI via inject_jfif_dpi
        let patched = inject_jfif_dpi(&out.bytes, 300).unwrap();
        assert_eq!(read_jfif_dpi(&patched), Some((300, 300)));

        // Verify real decoder (zune-jpeg via resvg) decodes our JPEG to accurate colors!
        let decoded = decode_via_resvg("image/jpeg", &out.bytes, 32, 24);
        let left = decoded.pixel(4, 12).unwrap();
        let right = decoded.pixel(28, 12).unwrap();
        assert!((left.red() as i32 - 0xDE).abs() <= 4, "left={left:?}");
        assert!((left.green() as i32 - 0x74).abs() <= 4, "left={left:?}");
        assert!((left.blue() as i32 - 0x54).abs() <= 4, "left={left:?}");
        assert!((right.red() as i32 - 0x3E).abs() <= 4, "right={right:?}");
        assert!((right.green() as i32 - 0x6B).abs() <= 4, "right={right:?}");
        assert!((right.blue() as i32 - 0x8E).abs() <= 4, "right={right:?}");
    }

    #[test]
    fn cmyk_jpeg_emits_adobe_app14_and_exif_dpi_without_jfif_app0() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16" fill="#C85A3A"/></svg>"##;
        let tree = parse_svg(svg);
        let opts = RasterOptions::new(
            ArtboardMm {
                width_mm: 20.0,
                height_mm: 20.0,
            },
            RasterTarget::ExactPixels {
                width_px: 16,
                height_px: 16,
                dpi: 300,
            },
        );
        let out = cmyk_jpeg_from_tree(&tree, &opts, 92, GcrParams::offset_coated()).unwrap();
        // JFIF 1.02 §4 forbids JFIF APP0 on 4-component CMYK frames; DPI lives in EXIF APP1
        assert!(!out.bytes.windows(7).any(|w| w == b"\xFF\xE0\x00\x10JFIF\0"));
        assert!(out.bytes.windows(10).any(|w| w == b"\xFF\xE1\x00\x4AExif\0\0"));
        assert_eq!(read_jfif_dpi(&out.bytes), Some((300, 300)));
        // Adobe APP14 marker present (9 bytes: FF EE 00 0E "Adobe")
        assert!(out.bytes.windows(9).any(|w| w == b"\xFF\xEE\x00\x0EAdobe"));
        // Decodes cleanly via resvg / zune-jpeg
        let decoded = decode_via_resvg("image/jpeg", &out.bytes, 16, 16);
        let px = decoded.pixel(8, 8).unwrap();
        assert_eq!(px.alpha(), 255);

        // Non-finite GcrParams never propagate NaN into channels or encode silent mid-gray
        let nan_gcr = GcrParams {
            black_generation: f64::NAN,
            ucr_amount: f64::INFINITY,
            max_ink_coverage: f64::NEG_INFINITY,
        };
        let cmyk = rgb_to_cmyk_gcr(200, 90, 60, nan_gcr);
        assert!(cmyk.c.is_finite() && cmyk.m.is_finite() && cmyk.y.is_finite() && cmyk.k.is_finite());
        assert!(encode_jpeg_cmyk8(&vec![128u8; 16 * 16 * 3], 16, 16, 300, 90, nan_gcr).is_err());
    }

    #[test]
    fn webp_lossless_roundtrips_exact_pixels_for_rgb_and_rgba() {
        // Multi-color gradient exercising full 8-bit flat prefix code + alpha
        let w = 17u32;
        let h = 13u32;
        let mut rgba = Vec::with_capacity((w * h * 4) as usize);
        for y in 0..h {
            for x in 0..w {
                rgba.push((x * 15) as u8);
                rgba.push((y * 19) as u8);
                rgba.push(((x + y) * 7) as u8);
                rgba.push(255);
            }
        }
        let webp = encode_webp_lossless(&rgba, 4, w, h).unwrap();
        assert_eq!(&webp[0..4], b"RIFF");
        assert_eq!(&webp[8..16], b"WEBPVP8L");

        // Decode with real image-webp decoder inside resvg and assert bit-exact RGB match!
        let decoded = decode_via_resvg("image/webp", &webp, w, h);
        for y in 0..h {
            for x in 0..w {
                let p = decoded.pixel(x, y).unwrap();
                assert_eq!(p.red(), (x * 15) as u8, "r mismatch at ({x},{y})");
                assert_eq!(p.green(), (y * 19) as u8, "g mismatch at ({x},{y})");
                assert_eq!(p.blue(), ((x + y) * 7) as u8, "b mismatch at ({x},{y})");
                assert_eq!(p.alpha(), 255);
            }
        }
    }

    #[test]
    fn latex_figure_snippet_formats_width_preset_and_escapes() {
        let nature2 = journals::by_id("nature-2col").unwrap();
        let tex = latex_figure_snippet(
            "figures/Fig1_DoseResponse.pdf",
            "Dose-response curve showing 50% inhibition & IC_50 ($n = 6$).",
            183.0,
            Some(&nature2),
        );
        assert!(tex.contains("\\begin{figure*}[t]"));
        assert!(tex.contains("\\includegraphics[width=183mm]{figures/Fig1_DoseResponse.pdf}"));
        assert!(tex.contains(r"50\% inhibition \& IC\_50 (\$n = 6\$)."));
        assert!(tex.contains("\\label{fig:fig1-doseresponse}"));
        assert!(tex.contains("\\end{figure*}"));

        // Single-column preset uses non-starred figure environment
        let nature1 = journals::by_id("nature-1col").unwrap();
        let tex1 = latex_figure_snippet("fig2.eps", "Panel A", 89.0, Some(&nature1));
        assert!(tex1.contains("\\begin{figure}[t]"));
        assert!(tex1.contains("\\includegraphics[width=89mm]{fig2.eps}"));
        assert!(tex1.contains("\\end{figure}"));
    }

    #[test]
    fn latex_figure_snippet_blocks_filename_command_injection_and_traversal() {
        let tex = latex_figure_snippet(
            "../../fig.pdf}\\write18{id}%#\n{",
            "Caption",
            89.0,
            None,
        );
        assert!(tex.contains("\\includegraphics[width=89mm]{fig.pdfwrite18id}"));
        assert!(!tex.contains(".."));
        assert!(!tex.contains("\\write18"));
        assert!(!tex.contains('%'));
        assert!(!tex.contains('#'));
    }

    #[test]
    fn jpeg_encoders_enforce_raster_budget_and_read_jfif_skips_standalone_markers() {
        // Huge dimensions exceed raster budget before integer multiplication
        let err_rgb = encode_jpeg_rgb8(&[], 40_000, 40_000, 300, 90).unwrap_err();
        assert!(matches!(err_rgb, ExportError::RasterTooLarge { .. }));
        let err_cmyk =
            encode_jpeg_cmyk8(&[], 40_000, 40_000, 300, 90, GcrParams::standard()).unwrap_err();
        assert!(matches!(err_cmyk, ExportError::RasterTooLarge { .. }));

        // Standalone TEM (0xFF 0x01) + RST0 (0xFF 0xD0) markers before APP0
        let mut jpeg = vec![0xFF, 0xD8, 0xFF, 0x01, 0xFF, 0xD0];
        write_jfif_app0(&mut jpeg, 600);
        jpeg.extend_from_slice(&[0xFF, 0xD9]);
        assert_eq!(read_jfif_dpi(&jpeg), Some((600, 600)));
    }
}
