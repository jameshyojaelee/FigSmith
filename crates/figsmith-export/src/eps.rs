//! Pure-Rust Vector Encapsulated PostScript Level 2 (`*.eps`) exporter.
//!
//! Converts a parsed `usvg 0.51` tree and physical artboard size (`width_mm × height_mm`)
//! directly into standards-compliant EPSF-3.0 / PostScript LanguageLevel 2 output with:
//! - Exact `%%BoundingBox` and `%%HiResBoundingBox` in PostScript points (`mm * 72 / 25.4`)
//! - `%%Creator: FigSmith`, `%%LanguageLevel: 2`, deterministic clean 7-bit ASCII output
//! - Full `usvg::Tree` hierarchy traversal (groups, affine transforms, vector paths,
//!   outlined text glyphs via `Text::flattened()`, nested SVG images, clip paths)
//! - Exact PostScript Y-flip (`0 H translate 1 -1 scale`) from SVG top-down coordinates
//! - Both `DeviceRGB` (`setrgbcolor`) and press-ready `DeviceCMYK` (`setcmykcolor`) modes
//! - Safe rejection of non-finite / non-positive artboard or tree dimensions

use std::fmt::Write as _;

use figsmith_pdf::metadata::normalized_ledger;
use figsmith_pdf::AttributionEntry;
use serde::{Deserialize, Serialize};
use usvg::tiny_skia_path::{PathSegment, Point, Transform};
use usvg::{FillRule, LineCap, LineJoin, Node, Paint, PaintOrder};

use crate::units::mm_to_pt;
use crate::ExportError;

/// Physical artboard dimension ceiling in millimetres (`50 m`), preventing extreme bounding boxes.
pub const MAX_EPS_ARTBOARD_MM: f64 = 50_000.0;
/// Maximum raster image pixel count permitted in EPS Level 2 `colorimage` emission (`64 MP`).
pub const MAX_EPS_IMAGE_PIXELS: u64 = 64_000_000;

/// Output color space for EPS Level 2 paint operators.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EpsColorSpace {
    /// Standard PostScript `DeviceRGB` (`r g b setrgbcolor`).
    #[default]
    Rgb,
    /// Print-journal `DeviceCMYK` (`c m y k setcmykcolor`) via exact GCR RGB→CMYK conversion.
    Cmyk,
}

/// Configuration for [`eps_from_tree`] and [`eps_string_from_tree`].
#[derive(Debug, Clone)]
pub struct EpsOptions {
    /// Physical figure width in millimetres (must be finite and > 0).
    pub width_mm: f64,
    /// Physical figure height in millimetres (must be finite and > 0).
    pub height_mm: f64,
    /// Output color space (`DeviceRGB` or `DeviceCMYK`).
    pub color_space: EpsColorSpace,
    /// Optional DSC `%%Title` comment.
    pub title: Option<String>,
    /// DSC `%%Creator` comment (defaults to `"FigSmith"`).
    pub creator: String,
    /// Clip artwork strictly to the `[0, W] × [0, H]` artboard bounding box (default `true`).
    pub clip_to_artboard: bool,
    /// Optional opaque page background color painted behind the artwork (`None` = transparent).
    /// Also used as the compositing backdrop when flattening SVG opacity for EPS Level 2
    /// (falls back to paper white `[255, 255, 255]` when `None`).
    pub background: Option<[u8; 3]>,
    /// Optional third-party attribution ledger recorded as deterministic DSC comments.
    pub attribution: Vec<AttributionEntry>,
}

impl Default for EpsOptions {
    fn default() -> Self {
        Self {
            width_mm: 89.0,
            height_mm: 60.0,
            color_space: EpsColorSpace::Rgb,
            title: None,
            creator: "FigSmith".to_string(),
            clip_to_artboard: true,
            background: None,
            attribution: Vec::new(),
        }
    }
}

impl EpsOptions {
    /// Convenience constructor with physical artboard dimensions in millimetres.
    pub fn new(width_mm: f64, height_mm: f64) -> Self {
        Self {
            width_mm,
            height_mm,
            ..Self::default()
        }
    }
}

/// Convert a parsed `usvg::Tree` into a standards-compliant EPS Level 2 byte buffer.
pub fn eps_from_tree(tree: &usvg::Tree, opts: &EpsOptions) -> Result<Vec<u8>, ExportError> {
    Ok(eps_string_from_tree(tree, opts)?.into_bytes())
}

/// Convert a parsed `usvg::Tree` into a standards-compliant EPS Level 2 ASCII/UTF-8 string.
pub fn eps_string_from_tree(tree: &usvg::Tree, opts: &EpsOptions) -> Result<String, ExportError> {
    let (w_mm, h_mm) = (opts.width_mm, opts.height_mm);
    if !(w_mm.is_finite()
        && h_mm.is_finite()
        && w_mm > 0.0
        && h_mm > 0.0
        && w_mm <= MAX_EPS_ARTBOARD_MM
        && h_mm <= MAX_EPS_ARTBOARD_MM)
    {
        return Err(ExportError::InvalidSize(format!(
            "{w_mm} x {h_mm} mm (must be finite, > 0, and <= {MAX_EPS_ARTBOARD_MM} mm)"
        )));
    }

    let tree_w = tree.size().width() as f64;
    let tree_h = tree.size().height() as f64;
    if !(tree_w.is_finite() && tree_h.is_finite() && tree_w > 0.0 && tree_h > 0.0) {
        return Err(ExportError::InvalidSize(format!(
            "SVG tree size {tree_w} x {tree_h} is invalid"
        )));
    }

    let w_pt = mm_to_pt(w_mm);
    let h_pt = mm_to_pt(h_mm);
    if !(w_pt.is_finite() && h_pt.is_finite() && w_pt > 0.0 && h_pt > 0.0) {
        return Err(ExportError::InvalidSize(format!("{w_pt} x {h_pt} pt")));
    }

    let bbox_w = w_pt.ceil() as i64;
    let bbox_h = h_pt.ceil() as i64;
    let sx = w_pt / tree_w;
    let sy = h_pt / tree_h;

    let mut out = String::with_capacity(8192);

    // DSC Header (EPSF-3.0 / PostScript LanguageLevel 2)
    out.push_str("%!PS-Adobe-3.0 EPSF-3.0\n");
    let _ = writeln!(out, "%%Creator: {}", sanitize_dsc(&opts.creator));
    if let Some(title) = &opts.title {
        let clean = sanitize_dsc(title);
        if !clean.is_empty() {
            let _ = writeln!(out, "%%Title: {clean}");
        }
    }
    let _ = writeln!(out, "%%BoundingBox: 0 0 {bbox_w} {bbox_h}");
    let _ = writeln!(out, "%%HiResBoundingBox: 0.0000 0.0000 {w_pt:.4} {h_pt:.4}");
    out.push_str("%%LanguageLevel: 2\n");
    out.push_str("%%DocumentData: Clean7Bit\n");
    out.push_str("%%Pages: 1\n");
    match opts.color_space {
        EpsColorSpace::Rgb => {}
        EpsColorSpace::Cmyk => out.push_str("%%DocumentProcessColors: Cyan Magenta Yellow Black\n"),
    }
    out.push_str("%%EndComments\n");

    // Optional deterministic attribution ledger comments
    for entry in normalized_ledger(&opts.attribution) {
        let _ = writeln!(
            out,
            "% FigSmith-Attribution: {}",
            sanitize_dsc(&entry.credit_line())
        );
    }

    out.push_str("%%BeginProlog\n");
    out.push_str("%%EndProlog\n");
    out.push_str("%%Page: 1 1\n");
    out.push_str("gsave\n");

    // Clip to exact physical artboard bounds
    if opts.clip_to_artboard {
        let _ = writeln!(
            out,
            "newpath 0 0 moveto {} 0 lineto {} {} lineto 0 {} lineto closepath clip newpath",
            fmt_ps(w_pt),
            fmt_ps(w_pt),
            fmt_ps(h_pt),
            fmt_ps(h_pt)
        );
    }

    // Optional opaque background fill in PostScript page space
    if let Some(bg) = opts.background {
        emit_color(&mut out, bg, opts.color_space);
        let _ = writeln!(
            out,
            "newpath 0 0 moveto {} 0 lineto {} {} lineto 0 {} lineto closepath fill",
            fmt_ps(w_pt),
            fmt_ps(w_pt),
            fmt_ps(h_pt),
            fmt_ps(h_pt)
        );
    }

    // PostScript Y-flip into SVG top-down coordinates, then scale tree units -> PostScript points
    let _ = writeln!(out, "0 {} translate 1 -1 scale", fmt_ps(h_pt));
    let _ = writeln!(out, "{} {} scale", fmt_ps_precise(sx), fmt_ps_precise(sy));

    let mut ctx = EpsContext {
        color_space: opts.color_space,
        backdrop: opts.background.unwrap_or([255, 255, 255]),
        has_explicit_bg: opts.background.is_some(),
        tree_w: tree_w as f32,
        tree_h: tree_h as f32,
        ctm: Transform::identity(),
        active_clips: Vec::new(),
        drawn: Vec::new(),
        record_drawn: true,
        composite_overlays_emitted: 0,
    };
    emit_group(tree.root(), 1.0, &mut ctx, &mut out)?;

    out.push_str("grestore\n");
    out.push_str("showpage\n");
    out.push_str("%%Trailer\n");
    out.push_str("%%EOF\n");

    Ok(out)
}

/// Maximum number of drawn vector paths tracked for translucent Porter-Duff re-compositing.
const MAX_RECORDED_ITEMS: usize = 4096;
/// Maximum overlapping items re-composited beneath a single translucent fill.
const MAX_OVERLAPS_PER_FILL: usize = 64;
/// Global cap on re-composited overlay draws across one EPS document to prevent O(N^2) bloat.
const MAX_COMPOSITE_OVERLAYS: usize = 1024;
/// Number of smooth vector ramp bands emitted for linear and radial gradients in EPS Level 2.
const GRADIENT_BANDS: usize = 64;

#[derive(Clone)]
struct ActiveClip<'a> {
    ctm: Transform,
    clip: &'a usvg::ClipPath,
}

struct DrawnItem<'a> {
    path: &'a usvg::Path,
    ctm: Transform,
    world_bbox: [f32; 4],
    clips: Vec<ActiveClip<'a>>,
    fill: Option<([u8; 3], FillRule)>,
    stroke: Option<([u8; 3], &'a usvg::Stroke)>,
}

struct EpsContext<'a> {
    color_space: EpsColorSpace,
    backdrop: [u8; 3],
    has_explicit_bg: bool,
    tree_w: f32,
    tree_h: f32,
    ctm: Transform,
    active_clips: Vec<ActiveClip<'a>>,
    drawn: Vec<DrawnItem<'a>>,
    record_drawn: bool,
    composite_overlays_emitted: usize,
}

fn emit_group<'a>(
    group: &'a usvg::Group,
    parent_opacity: f32,
    ctx: &mut EpsContext<'a>,
    out: &mut String,
) -> Result<(), ExportError> {
    let eff_opacity = (parent_opacity * group.opacity().get()).clamp(0.0, 1.0);
    if eff_opacity <= 0.0 {
        return Ok(());
    }

    let has_transform = !group.transform().is_identity();
    let has_clip = group.clip_path().is_some();
    let needs_save = has_transform || has_clip;

    let saved_ctm = ctx.ctm;
    let saved_clips_len = ctx.active_clips.len();

    if needs_save {
        out.push_str("gsave\n");
    }

    if has_transform {
        emit_concat(out, group.transform());
        ctx.ctm = ctx.ctm.pre_concat(group.transform());
    }

    if let Some(cp) = group.clip_path() {
        emit_clip_path(cp, out);
        ctx.active_clips.push(ActiveClip {
            ctm: ctx.ctm,
            clip: cp,
        });
    }

    for child in group.children() {
        emit_node(child, eff_opacity, ctx, out)?;
    }

    ctx.active_clips.truncate(saved_clips_len);
    ctx.ctm = saved_ctm;

    if needs_save {
        out.push_str("grestore\n");
    }
    Ok(())
}

fn emit_node<'a>(
    node: &'a Node,
    opacity: f32,
    ctx: &mut EpsContext<'a>,
    out: &mut String,
) -> Result<(), ExportError> {
    match node {
        Node::Group(g) => emit_group(g, opacity, ctx, out),
        Node::Path(p) => {
            emit_path(p, opacity, ctx, out);
            Ok(())
        }
        Node::Text(t) => {
            // usvg 0.51 pre-computes exact outlined glyph geometry in `flattened()`.
            emit_group(t.flattened(), opacity, ctx, out)
        }
        Node::Image(img) => {
            if !img.is_visible() {
                return Ok(());
            }
            match img.kind() {
                usvg::ImageKind::SVG(sub_tree) => {
                    let sw = sub_tree.size().width() as f64;
                    let sh = sub_tree.size().height() as f64;
                    if !(sw.is_finite() && sh.is_finite() && sw > 0.0 && sh > 0.0) {
                        return Err(ExportError::InvalidSize(format!(
                            "nested SVG image size {sw} x {sh} is invalid"
                        )));
                    }
                    out.push_str("gsave\n");
                    let _ = writeln!(
                        out,
                        "newpath 0 0 moveto {} 0 lineto {} {} lineto 0 {} lineto closepath clip newpath",
                        fmt_ps(sw),
                        fmt_ps(sw),
                        fmt_ps(sh),
                        fmt_ps(sh)
                    );
                    emit_group(sub_tree.root(), opacity, ctx, out)?;
                    out.push_str("grestore\n");
                    Ok(())
                }
                usvg::ImageKind::PNG(data) => {
                    let (pw, ph, rgba) = decode_png_rgba(data.as_slice())?;
                    emit_raster_image(img, pw, ph, &rgba, opacity, ctx, out)
                }
                usvg::ImageKind::JPEG(data) => {
                    let (pw, ph, rgba) = decode_jpeg_rgba(data.as_slice())?;
                    emit_raster_image(img, pw, ph, &rgba, opacity, ctx, out)
                }
                usvg::ImageKind::GIF(data) => {
                    let (pw, ph, rgba) = decode_gif_rgba(data.as_slice())?;
                    emit_raster_image(img, pw, ph, &rgba, opacity, ctx, out)
                }
                usvg::ImageKind::WEBP(data) => {
                    let (pw, ph, rgba) = decode_webp_rgba(data.as_slice())?;
                    emit_raster_image(img, pw, ph, &rgba, opacity, ctx, out)
                }
            }
        }
    }
}

fn check_eps_pixel_budget(w: u32, h: u32) -> Result<usize, ExportError> {
    if w == 0 || h == 0 {
        return Err(ExportError::InvalidSize(format!(
            "raster image dimensions {w}x{h} px must be > 0"
        )));
    }
    let pixels = (w as u64) * (h as u64);
    if pixels > MAX_EPS_IMAGE_PIXELS {
        return Err(ExportError::RasterTooLarge {
            width_px: w,
            height_px: h,
            bytes: pixels.saturating_mul(4),
        });
    }
    Ok((pixels as usize) * 4)
}

fn decode_png_rgba(bytes: &[u8]) -> Result<(u32, u32, Vec<u8>), ExportError> {
    let mut decoder = png::Decoder::new(std::io::Cursor::new(bytes));
    decoder.set_transformations(png::Transformations::EXPAND | png::Transformations::STRIP_16);
    let mut reader = decoder
        .read_info()
        .map_err(|e| ExportError::Png(format!("EPS PNG decode error: {e}")))?;
    let info = reader.info();
    let (w, h) = (info.width, info.height);
    let rgba_len = check_eps_pixel_budget(w, h)?;
    let buf_size = reader
        .output_buffer_size()
        .ok_or_else(|| ExportError::Png("EPS PNG output buffer overflow".to_string()))?;
    let mut buf = vec![0u8; buf_size];
    let frame = reader
        .next_frame(&mut buf)
        .map_err(|e| ExportError::Png(format!("EPS PNG frame error: {e}")))?;
    let raw = &buf[..frame.buffer_size()];
    let mut rgba = Vec::with_capacity(rgba_len);
    match frame.color_type {
        png::ColorType::Rgba => rgba.extend_from_slice(raw),
        png::ColorType::Rgb => {
            for px in raw.as_chunks::<3>().0 {
                rgba.extend_from_slice(&[px[0], px[1], px[2], 255]);
            }
        }
        png::ColorType::GrayscaleAlpha => {
            for px in raw.as_chunks::<2>().0 {
                rgba.extend_from_slice(&[px[0], px[0], px[0], px[1]]);
            }
        }
        png::ColorType::Grayscale => {
            for &g in raw {
                rgba.extend_from_slice(&[g, g, g, 255]);
            }
        }
        png::ColorType::Indexed => {
            return Err(ExportError::Png(
                "unexpanded indexed PNG encountered in EPS export".to_string(),
            ));
        }
    }
    if rgba.len() != rgba_len {
        return Err(ExportError::Png(
            "decoded PNG pixel count did not match header dimensions".to_string(),
        ));
    }
    Ok((w, h, rgba))
}

fn decode_jpeg_rgba(bytes: &[u8]) -> Result<(u32, u32, Vec<u8>), ExportError> {
    let mut decoder = zune_jpeg::JpegDecoder::new(std::io::Cursor::new(bytes));
    decoder
        .decode_headers()
        .map_err(|e| ExportError::Svg(format!("EPS JPEG header decode failed: {e}")))?;
    let (w_usize, h_usize) = decoder
        .dimensions()
        .ok_or_else(|| ExportError::Svg("EPS JPEG missing dimensions".to_string()))?;
    let w = u32::try_from(w_usize)
        .map_err(|_| ExportError::InvalidSize("JPEG width overflow".to_string()))?;
    let h = u32::try_from(h_usize)
        .map_err(|_| ExportError::InvalidSize("JPEG height overflow".to_string()))?;
    let rgba_len = check_eps_pixel_budget(w, h)?;
    let pixels = decoder
        .decode()
        .map_err(|e| ExportError::Svg(format!("EPS JPEG decode failed: {e}")))?;
    let n_px = (w as usize) * (h as usize);
    let mut rgba = Vec::with_capacity(rgba_len);
    if pixels.len() == n_px * 3 {
        for px in pixels.as_chunks::<3>().0 {
            rgba.extend_from_slice(&[px[0], px[1], px[2], 255]);
        }
    } else if pixels.len() == n_px {
        for &g in &pixels {
            rgba.extend_from_slice(&[g, g, g, 255]);
        }
    } else if pixels.len() == n_px * 4 {
        for px in pixels.as_chunks::<4>().0 {
            // CMYK JPEG (0 = full ink or inverted Adobe CMYK): convert conservatively to RGB.
            let c = px[0] as f32 / 255.0;
            let m = px[1] as f32 / 255.0;
            let y = px[2] as f32 / 255.0;
            let k = px[3] as f32 / 255.0;
            let r = (c * k * 255.0).round().clamp(0.0, 255.0) as u8;
            let g = (m * k * 255.0).round().clamp(0.0, 255.0) as u8;
            let b = (y * k * 255.0).round().clamp(0.0, 255.0) as u8;
            rgba.extend_from_slice(&[r, g, b, 255]);
        }
    } else {
        return Err(ExportError::Svg(format!(
            "unexpected JPEG decoded buffer size {} for {w}x{h}",
            pixels.len()
        )));
    }
    Ok((w, h, rgba))
}

fn decode_gif_rgba(bytes: &[u8]) -> Result<(u32, u32, Vec<u8>), ExportError> {
    let mut opts = gif::DecodeOptions::new();
    opts.set_color_output(gif::ColorOutput::RGBA);
    let mut decoder = opts
        .read_info(std::io::Cursor::new(bytes))
        .map_err(|e| ExportError::Svg(format!("EPS GIF decode failed: {e}")))?;
    let w = decoder.width() as u32;
    let h = decoder.height() as u32;
    let rgba_len = check_eps_pixel_budget(w, h)?;
    let frame = decoder
        .read_next_frame()
        .map_err(|e| ExportError::Svg(format!("EPS GIF frame decode failed: {e}")))?
        .ok_or_else(|| ExportError::Svg("EPS GIF contained zero frames".to_string()))?;
    if frame.buffer.len() != rgba_len {
        let mut canvas = vec![0u8; rgba_len];
        let fw = frame.width as usize;
        let fh = frame.height as usize;
        let fx = frame.left as usize;
        let fy = frame.top as usize;
        for row in 0..fh {
            let dy = fy + row;
            if dy >= h as usize {
                break;
            }
            for col in 0..fw {
                let dx = fx + col;
                if dx >= w as usize {
                    break;
                }
                let src = (row * fw + col) * 4;
                let dst = (dy * (w as usize) + dx) * 4;
                if src + 4 <= frame.buffer.len() && dst + 4 <= canvas.len() {
                    canvas[dst..dst + 4].copy_from_slice(&frame.buffer[src..src + 4]);
                }
            }
        }
        return Ok((w, h, canvas));
    }
    Ok((w, h, frame.buffer.to_vec()))
}

fn decode_webp_rgba(bytes: &[u8]) -> Result<(u32, u32, Vec<u8>), ExportError> {
    let mut decoder = image_webp::WebPDecoder::new(std::io::Cursor::new(bytes))
        .map_err(|e| ExportError::Svg(format!("EPS WebP header decode failed: {e}")))?;
    let (w, h) = decoder.dimensions();
    let rgba_len = check_eps_pixel_budget(w, h)?;
    let has_alpha = decoder.has_alpha();
    let out_size = decoder
        .output_buffer_size()
        .ok_or_else(|| ExportError::Svg("EPS WebP output buffer overflow".to_string()))?;
    let mut raw = vec![0u8; out_size];
    decoder
        .read_image(&mut raw)
        .map_err(|e| ExportError::Svg(format!("EPS WebP decode failed: {e}")))?;
    if has_alpha {
        if raw.len() != rgba_len {
            return Err(ExportError::Svg("unexpected WebP RGBA buffer size".to_string()));
        }
        Ok((w, h, raw))
    } else {
        let mut rgba = Vec::with_capacity(rgba_len);
        for px in raw.as_chunks::<3>().0 {
            rgba.extend_from_slice(&[px[0], px[1], px[2], 255]);
        }
        if rgba.len() != rgba_len {
            return Err(ExportError::Svg("unexpected WebP RGB buffer size".to_string()));
        }
        Ok((w, h, rgba))
    }
}

/// Emit a PostScript LanguageLevel 2 `colorimage` block (Clean7Bit `/ASCIIHexDecode`) in either
/// `DeviceRGB` (3 channels) or `DeviceCMYK` (4 channels via exact GCR conversion) (`P1-FS-1`).
fn emit_raster_image(
    img: &usvg::Image,
    px_w: u32,
    px_h: u32,
    rgba: &[u8],
    opacity: f32,
    ctx: &EpsContext<'_>,
    out: &mut String,
) -> Result<(), ExportError> {
    let iw = img.size().width() as f64;
    let ih = img.size().height() as f64;
    if !(iw.is_finite() && ih.is_finite() && iw > 0.0 && ih > 0.0) {
        return Err(ExportError::InvalidSize(format!(
            "raster <image> rendered size {iw} x {ih} is invalid"
        )));
    }
    const HEX: &[u8; 16] = b"0123456789ABCDEF";
    let push_hex_byte = |buf: &mut String, byte: u8, col: &mut usize| {
        buf.push(HEX[(byte >> 4) as usize] as char);
        buf.push(HEX[(byte & 0x0F) as usize] as char);
        *col += 2;
        if *col >= 72 {
            buf.push('\n');
            *col = 0;
        }
    };

    out.push_str("gsave\n");
    let _ = writeln!(
        out,
        "newpath 0 0 moveto {w} 0 lineto {w} {h} lineto 0 {h} lineto closepath clip newpath",
        w = fmt_ps(iw),
        h = fmt_ps(ih)
    );
    let _ = writeln!(
        out,
        "{} {} scale",
        fmt_ps_precise(iw),
        fmt_ps_precise(ih)
    );

    let ncomp = match ctx.color_space {
        EpsColorSpace::Rgb => 3,
        EpsColorSpace::Cmyk => 4,
    };
    let _ = writeln!(
        out,
        "{px_w} {px_h} 8 [{px_w} 0 0 {px_h} 0 0] currentfile /ASCIIHexDecode filter false {ncomp} colorimage"
    );

    let eff_opacity = opacity.clamp(0.0, 1.0);
    let mut col = 0usize;
    for px in rgba.as_chunks::<4>().0 {
        let a = (px[3] as f32 / 255.0) * eff_opacity;
        let rgb = blend_rgb([px[0], px[1], px[2]], a, ctx.backdrop);
        match ctx.color_space {
            EpsColorSpace::Rgb => {
                push_hex_byte(out, rgb[0], &mut col);
                push_hex_byte(out, rgb[1], &mut col);
                push_hex_byte(out, rgb[2], &mut col);
            }
            EpsColorSpace::Cmyk => {
                let (c, m, y, k) = rgb_to_device_cmyk(rgb[0], rgb[1], rgb[2]);
                let c8 = (c * 255.0).round().clamp(0.0, 255.0) as u8;
                let m8 = (m * 255.0).round().clamp(0.0, 255.0) as u8;
                let y8 = (y * 255.0).round().clamp(0.0, 255.0) as u8;
                let k8 = (k * 255.0).round().clamp(0.0, 255.0) as u8;
                push_hex_byte(out, c8, &mut col);
                push_hex_byte(out, m8, &mut col);
                push_hex_byte(out, y8, &mut col);
                push_hex_byte(out, k8, &mut col);
            }
        }
    }
    out.push_str(">\n");
    out.push_str("grestore\n");
    Ok(())
}

fn emit_clip_path_transformed(cp: &usvg::ClipPath, prefix_xform: &Transform, out: &mut String) {
    if let Some(inner) = cp.clip_path() {
        emit_clip_path_transformed(inner, prefix_xform, out);
    }

    out.push_str("newpath\n");
    let base = prefix_xform.pre_concat(cp.transform());
    let count = emit_clip_group_segments(cp.root(), &base, out);
    if count == 0 {
        out.push_str("0 0 moveto 0 0 lineto closepath\n");
    }

    let use_evenodd = clip_uses_evenodd(cp.root());
    if use_evenodd {
        out.push_str("eoclip newpath\n");
    } else {
        out.push_str("clip newpath\n");
    }
}

fn emit_clip_path(cp: &usvg::ClipPath, out: &mut String) {
    emit_clip_path_transformed(cp, &Transform::identity(), out);
}

fn emit_clip_group_segments(group: &usvg::Group, xform: &Transform, out: &mut String) -> usize {
    let mut emitted = 0;
    for child in group.children() {
        match child {
            Node::Path(p) => {
                if !p.is_visible() {
                    continue;
                }
                emitted += emit_path_geometry(p.data(), Some(xform), out);
            }
            Node::Group(g) => {
                let t = xform.pre_concat(g.transform());
                emitted += emit_clip_group_segments(g, &t, out);
            }
            Node::Text(t) => {
                emitted += emit_clip_group_segments(t.flattened(), xform, out);
            }
            Node::Image(_) => {}
        }
    }
    emitted
}

fn clip_uses_evenodd(group: &usvg::Group) -> bool {
    let mut rules = Vec::new();
    collect_clip_rules(group, &mut rules);
    rules.len() == 1 && rules[0] == FillRule::EvenOdd
}

fn collect_clip_rules(group: &usvg::Group, out: &mut Vec<FillRule>) {
    for child in group.children() {
        match child {
            Node::Path(p) => {
                if let Some(f) = p.fill() {
                    out.push(f.rule());
                }
            }
            Node::Group(g) => collect_clip_rules(g, out),
            Node::Text(t) => collect_clip_rules(t.flattened(), out),
            Node::Image(_) => {}
        }
    }
}

/// ID prefixes of the pattern fills FigSmith itself defines (CLI and WASM lowering).
const OWN_PATTERNS: [&str; 2] = ["figsmith-paint-", "fs-paint-"];
/// Beyond this many drawn nodes (tiles × nodes per tile) the fill becomes a flat color.
const MAX_TILES: f64 = 20_000.0;

/// Nodes painted by a group, itself excluded.
fn node_count(group: &usvg::Group) -> usize {
    let inner = |n: &Node| match n {
        Node::Group(g) => node_count(g),
        Node::Text(t) => node_count(t.flattened()),
        Node::Path(_) | Node::Image(_) => 0,
    };
    group.children().iter().map(|n| 1 + inner(n)).sum()
}

/// Paint a FigSmith pattern fill as clipped vector tiles. Returns false for every other paint,
/// which keeps its previous handling.
fn emit_tiled_fill(
    path: &usvg::Path,
    fill: &usvg::Fill,
    opacity: f32,
    ctx: &EpsContext<'_>,
    out: &mut String,
) -> bool {
    let Paint::Pattern(p) = fill.paint() else {
        return false;
    };
    if !OWN_PATTERNS.iter().any(|x| p.id().starts_with(x)) || !path.is_visible() {
        return false;
    }
    let eff_opacity = opacity * fill.opacity().get();
    let (tw, th) = (p.rect().width(), p.rect().height());
    let tileable = tw.is_finite() && th.is_finite() && tw > 1e-6 && th > 1e-6;
    if !tileable || eff_opacity.is_nan() || eff_opacity <= 0.0 {
        return false;
    }
    let Some(b) = p
        .transform()
        .invert()
        .and_then(|inv| path.data().bounds().transform(inv))
    else {
        return false;
    };
    // Tile indices stay in f64 until the budget holds: a cast would saturate on extreme ratios.
    let span = |lo: f32, hi: f32, origin: f32, step: f32| {
        let at = |v: f32| (f64::from(v) - f64::from(origin)) / f64::from(step);
        (at(lo).floor(), at(hi).ceil())
    };
    let (x0, x1) = span(b.left(), b.right(), p.rect().x(), tw);
    let (y0, y1) = span(b.top(), b.bottom(), p.rect().y(), th);
    if ![x0, x1, y0, y1].iter().all(|v| v.is_finite()) || x1 <= x0 || y1 <= y0 {
        return false;
    }
    let drawn = (x1 - x0) * (y1 - y0) * node_count(p.root()).max(1) as f64;
    if !drawn.is_finite() || drawn > MAX_TILES {
        return false;
    }
    let (x0, x1, y0, y1) = (x0 as i64, x1 as i64, y0 as i64, y1 as i64);
    out.push_str("gsave\nnewpath\n");
    emit_path_geometry(path.data(), None, out);
    out.push_str(match fill.rule() {
        FillRule::NonZero => "clip newpath\n",
        FillRule::EvenOdd => "eoclip newpath\n",
    });
    emit_concat(out, p.transform());
    let mut tile_ctx = EpsContext {
        color_space: ctx.color_space,
        backdrop: ctx.backdrop,
        has_explicit_bg: true,
        tree_w: ctx.tree_w,
        tree_h: ctx.tree_h,
        ctm: Transform::identity(),
        active_clips: Vec::new(),
        drawn: Vec::new(),
        record_drawn: false,
        composite_overlays_emitted: MAX_COMPOSITE_OVERLAYS,
    };
    for j in y0..y1 {
        for i in x0..x1 {
            let (tx, ty) = (p.rect().x() + i as f32 * tw, p.rect().y() + j as f32 * th);
            out.push_str("gsave\n");
            emit_concat(out, Transform::from_translate(tx, ty));
            let _ = writeln!(
                out,
                "newpath 0 0 moveto {w} 0 lineto {w} {h} lineto 0 {h} lineto closepath clip newpath",
                w = fmt_ps(tw as f64),
                h = fmt_ps(th as f64)
            );
            if emit_group(p.root(), eff_opacity, &mut tile_ctx, out).is_err() {
                out.push_str("grestore\ngrestore\n");
                return false;
            }
            out.push_str("grestore\n");
        }
    }
    out.push_str("grestore\n");
    true
}

/// Sample a multi-stop SVG gradient at parameter `t` respecting `spread_method`, returning
/// `(rgb, stop_opacity)`.
fn sample_gradient_stops(
    stops: &[usvg::Stop],
    t: f64,
    spread: usvg::SpreadMethod,
) -> ([u8; 3], f32) {
    let t_eff = match spread {
        usvg::SpreadMethod::Pad => t.clamp(0.0, 1.0),
        usvg::SpreadMethod::Repeat => t.rem_euclid(1.0),
        usvg::SpreadMethod::Reflect => {
            let m = t.rem_euclid(2.0);
            if m > 1.0 {
                2.0 - m
            } else {
                m
            }
        }
    };
    let first = &stops[0];
    if t_eff <= first.offset().get() as f64 || stops.len() == 1 {
        let c = first.color();
        return ([c.red, c.green, c.blue], first.opacity().get());
    }
    let last = &stops[stops.len() - 1];
    if t_eff >= last.offset().get() as f64 {
        let c = last.color();
        return ([c.red, c.green, c.blue], last.opacity().get());
    }
    for win in stops.windows(2) {
        let (a, b) = (&win[0], &win[1]);
        let oa = a.offset().get() as f64;
        let ob = b.offset().get() as f64;
        if t_eff <= ob {
            let span = ob - oa;
            let f = if span > 1e-9 {
                ((t_eff - oa) / span).clamp(0.0, 1.0)
            } else {
                1.0
            };
            let ca = a.color();
            let cb = b.color();
            let r = (ca.red as f64 + (cb.red as f64 - ca.red as f64) * f)
                .round()
                .clamp(0.0, 255.0) as u8;
            let g = (ca.green as f64 + (cb.green as f64 - ca.green as f64) * f)
                .round()
                .clamp(0.0, 255.0) as u8;
            let bl = (ca.blue as f64 + (cb.blue as f64 - ca.blue as f64) * f)
                .round()
                .clamp(0.0, 255.0) as u8;
            let op = (a.opacity().get() as f64
                + (b.opacity().get() as f64 - a.opacity().get() as f64) * f)
                .clamp(0.0, 1.0) as f32;
            return ([r, g, bl], op);
        }
    }
    let c = last.color();
    ([c.red, c.green, c.blue], last.opacity().get())
}

/// Emit a multi-band PostScript Level 2 linear gradient clipped to `path` so multi-stop ramps
/// (e.g. scientific colorbars) render smoothly instead of collapsing to a single flat mid-stop.
fn emit_linear_gradient_fill(
    path: &usvg::Path,
    fill: &usvg::Fill,
    lg: &usvg::LinearGradient,
    group_opacity: f32,
    ctx: &EpsContext<'_>,
    out: &mut String,
) -> bool {
    let stops = lg.stops();
    if stops.len() < 2 {
        return false;
    }
    let eff_opacity = (group_opacity * fill.opacity().get()).clamp(0.0, 1.0);
    if eff_opacity <= 0.0 {
        return false;
    }
    let (x1, y1) = (lg.x1() as f64, lg.y1() as f64);
    let (x2, y2) = (lg.x2() as f64, lg.y2() as f64);
    let dx = x2 - x1;
    let dy = y2 - y1;
    let len = dx.hypot(dy);
    if !len.is_finite() || len <= 1e-6 {
        return false;
    }
    let ux = dx / len;
    let uy = dy / len;
    let px = -uy;
    let py = ux;

    let grad_bounds = lg
        .transform()
        .invert()
        .and_then(|inv| path.data().bounds().transform(inv))
        .unwrap_or_else(|| path.data().bounds());
    let corners = [
        (grad_bounds.left() as f64, grad_bounds.top() as f64),
        (grad_bounds.right() as f64, grad_bounds.top() as f64),
        (grad_bounds.right() as f64, grad_bounds.bottom() as f64),
        (grad_bounds.left() as f64, grad_bounds.bottom() as f64),
    ];
    let mut t_min = f64::INFINITY;
    let mut t_max = f64::NEG_INFINITY;
    let mut v_min = f64::INFINITY;
    let mut v_max = f64::NEG_INFINITY;
    for (cx, cy) in corners {
        let rx = cx - x1;
        let ry = cy - y1;
        let t = (rx * ux + ry * uy) / len;
        let v = rx * px + ry * py;
        t_min = t_min.min(t);
        t_max = t_max.max(t);
        v_min = v_min.min(v);
        v_max = v_max.max(v);
    }
    if !(t_min.is_finite() && t_max.is_finite() && v_min.is_finite() && v_max.is_finite()) {
        return false;
    }
    let pad_v = (v_max - v_min).max(len) * 0.05 + 1.0;
    let v0 = v_min - pad_v;
    let v1 = v_max + pad_v;

    out.push_str("gsave\nnewpath\n");
    let seg_count = emit_path_geometry(path.data(), None, out);
    if seg_count == 0 {
        out.push_str("grestore\n");
        return false;
    }
    out.push_str(match fill.rule() {
        FillRule::NonZero => "clip newpath\n",
        FillRule::EvenOdd => "eoclip newpath\n",
    });
    if !lg.transform().is_identity() {
        emit_concat(out, lg.transform());
    }

    let emit_strip = |out: &mut String, ta: f64, tb: f64, t_sample: f64| {
        let (rgb, stop_a) = sample_gradient_stops(stops, t_sample, lg.spread_method());
        let blended = blend_rgb(rgb, (eff_opacity * stop_a).clamp(0.0, 1.0), ctx.backdrop);
        emit_color(out, blended, ctx.color_space);
        let ax = x1 + ta * dx;
        let ay = y1 + ta * dy;
        let bx = x1 + tb * dx;
        let by = y1 + tb * dy;
        let _ = writeln!(
            out,
            "newpath {} {} moveto {} {} lineto {} {} lineto {} {} lineto closepath fill",
            fmt_ps(ax + v0 * px),
            fmt_ps(ay + v0 * py),
            fmt_ps(bx + v0 * px),
            fmt_ps(by + v0 * py),
            fmt_ps(bx + v1 * px),
            fmt_ps(by + v1 * py),
            fmt_ps(ax + v1 * px),
            fmt_ps(ay + v1 * py),
        );
    };

    let overlap = 0.002;
    match lg.spread_method() {
        usvg::SpreadMethod::Pad => {
            if t_min < 0.0 {
                emit_strip(out, t_min - 0.01, overlap, 0.0);
            }
            for i in 0..GRADIENT_BANDS {
                let ta = i as f64 / GRADIENT_BANDS as f64;
                let tb = (i + 1) as f64 / GRADIENT_BANDS as f64;
                let t_mid = 0.5 * (ta + tb);
                let tb_ext = if i + 1 < GRADIENT_BANDS {
                    tb + overlap
                } else {
                    tb
                };
                emit_strip(out, ta, tb_ext, t_mid);
            }
            if t_max > 1.0 {
                emit_strip(out, 1.0 - overlap, t_max + 0.01, 1.0);
            }
        }
        usvg::SpreadMethod::Repeat | usvg::SpreadMethod::Reflect => {
            let lo = t_min.max(-4.0);
            let hi = t_max.min(5.0);
            let span = (hi - lo).max(1e-6);
            let bands = ((span * GRADIENT_BANDS as f64).ceil() as usize).clamp(32, 192);
            let step = span / bands as f64;
            let eps = step * 0.15;
            for i in 0..bands {
                let ta = lo + i as f64 * step;
                let tb = ta + step;
                let t_mid = 0.5 * (ta + tb);
                emit_strip(out, ta, if i + 1 < bands { tb + eps } else { tb }, t_mid);
            }
        }
    }

    out.push_str("grestore\n");
    true
}

/// Emit a multi-ring PostScript Level 2 radial gradient clipped to `path`.
fn emit_radial_gradient_fill(
    path: &usvg::Path,
    fill: &usvg::Fill,
    rg: &usvg::RadialGradient,
    group_opacity: f32,
    ctx: &EpsContext<'_>,
    out: &mut String,
) -> bool {
    let stops = rg.stops();
    if stops.len() < 2 {
        return false;
    }
    let eff_opacity = (group_opacity * fill.opacity().get()).clamp(0.0, 1.0);
    if eff_opacity <= 0.0 {
        return false;
    }
    let (cx, cy, cr) = (rg.cx() as f64, rg.cy() as f64, rg.r().get() as f64);
    let (fx, fy, fr) = (rg.fx() as f64, rg.fy() as f64, rg.fr().get() as f64);
    if !(cx.is_finite() && cy.is_finite() && cr.is_finite() && cr > 1e-6) {
        return false;
    }

    let grad_bounds = rg
        .transform()
        .invert()
        .and_then(|inv| path.data().bounds().transform(inv))
        .unwrap_or_else(|| path.data().bounds());

    out.push_str("gsave\nnewpath\n");
    let seg_count = emit_path_geometry(path.data(), None, out);
    if seg_count == 0 {
        out.push_str("grestore\n");
        return false;
    }
    out.push_str(match fill.rule() {
        FillRule::NonZero => "clip newpath\n",
        FillRule::EvenOdd => "eoclip newpath\n",
    });
    if !rg.transform().is_identity() {
        emit_concat(out, rg.transform());
    }

    // Outer pad backdrop covering the entire clipped shape with the t = 1.0 stop color.
    let (outer_rgb, outer_a) = sample_gradient_stops(stops, 1.0, rg.spread_method());
    let outer_blended = blend_rgb(
        outer_rgb,
        (eff_opacity * outer_a).clamp(0.0, 1.0),
        ctx.backdrop,
    );
    emit_color(out, outer_blended, ctx.color_space);
    let (bl, bt, br, bb) = (
        grad_bounds.left() as f64 - 1.0,
        grad_bounds.top() as f64 - 1.0,
        grad_bounds.right() as f64 + 1.0,
        grad_bounds.bottom() as f64 + 1.0,
    );
    let _ = writeln!(
        out,
        "newpath {} {} moveto {} {} lineto {} {} lineto {} {} lineto closepath fill",
        fmt_ps(bl),
        fmt_ps(bt),
        fmt_ps(br),
        fmt_ps(bt),
        fmt_ps(br),
        fmt_ps(bb),
        fmt_ps(bl),
        fmt_ps(bb),
    );

    // Paint concentric circles outside-in (`t` from 1.0 down to 0.0) so rings seamlessly overlap.
    for i in (1..=GRADIENT_BANDS).rev() {
        let t = i as f64 / GRADIENT_BANDS as f64;
        let t_mid = (i as f64 - 0.5) / GRADIENT_BANDS as f64;
        let r = fr + t * (cr - fr);
        if r <= 1e-6 {
            continue;
        }
        let x = fx + t * (cx - fx);
        let y = fy + t * (cy - fy);
        let (rgb, stop_a) = sample_gradient_stops(stops, t_mid, rg.spread_method());
        let blended = blend_rgb(rgb, (eff_opacity * stop_a).clamp(0.0, 1.0), ctx.backdrop);
        emit_color(out, blended, ctx.color_space);
        let _ = writeln!(
            out,
            "newpath {} {} {} 0 360 arc closepath fill",
            fmt_ps(x),
            fmt_ps(y),
            fmt_ps(r),
        );
    }

    out.push_str("grestore\n");
    true
}

fn emit_gradient_fill(
    path: &usvg::Path,
    fill: &usvg::Fill,
    group_opacity: f32,
    ctx: &EpsContext<'_>,
    out: &mut String,
) -> bool {
    match fill.paint() {
        Paint::LinearGradient(lg) => {
            emit_linear_gradient_fill(path, fill, lg, group_opacity, ctx, out)
        }
        Paint::RadialGradient(rg) => {
            emit_radial_gradient_fill(path, fill, rg, group_opacity, ctx, out)
        }
        _ => false,
    }
}

fn world_bbox_of_path(path: &usvg::Path, ctm: Transform) -> Option<[f32; 4]> {
    let b = path.data().bounds();
    let pad = path
        .stroke()
        .map(|s| s.width().get() * 0.5)
        .filter(|v| v.is_finite() && *v > 0.0)
        .unwrap_or(0.0);
    let corners = [
        Point::from_xy(b.left() - pad, b.top() - pad),
        Point::from_xy(b.right() + pad, b.top() - pad),
        Point::from_xy(b.right() + pad, b.bottom() + pad),
        Point::from_xy(b.left() - pad, b.bottom() + pad),
    ];
    let mut x0 = f32::INFINITY;
    let mut y0 = f32::INFINITY;
    let mut x1 = f32::NEG_INFINITY;
    let mut y1 = f32::NEG_INFINITY;
    for mut p in corners {
        ctm.map_point(&mut p);
        if !(p.x.is_finite() && p.y.is_finite()) {
            return None;
        }
        x0 = x0.min(p.x);
        y0 = y0.min(p.y);
        x1 = x1.max(p.x);
        y1 = y1.max(p.y);
    }
    Some([x0, y0, x1, y1])
}

fn bboxes_overlap(a: [f32; 4], b: [f32; 4]) -> bool {
    a[0] <= b[2] && a[2] >= b[0] && a[1] <= b[3] && a[3] >= b[1]
}

/// Re-composite previously drawn paths that intersect a translucent fill (`0 < alpha < 1`)
/// clipped strictly to the translucent path's vector boundary, using exact Porter-Duff RGB
/// compositing (`blend_rgb(overlay_fg, overlay_alpha, underlying_rgb)`).
///
/// This prevents translucent overlays (such as 16%-opacity Kaplan-Meier confidence ribbons)
/// from erasing underlying survival curves or overlapping ribbons in PostScript Level 2.
fn emit_translucent_recomposite(
    path: &usvg::Path,
    fill_rule: FillRule,
    overlay_fg: [u8; 3],
    overlay_alpha: f32,
    cur_bbox: [f32; 4],
    ctx: &mut EpsContext<'_>,
    out: &mut String,
) {
    if ctx.composite_overlays_emitted >= MAX_COMPOSITE_OVERLAYS || ctx.drawn.is_empty() {
        return;
    }
    let Some(inv_p) = ctx.ctm.invert() else {
        return;
    };

    let mut overlapping: Vec<usize> = ctx
        .drawn
        .iter()
        .enumerate()
        .filter(|(_, item)| bboxes_overlap(item.world_bbox, cur_bbox))
        .map(|(idx, _)| idx)
        .collect();
    if overlapping.is_empty() {
        return;
    }

    // If too many items overlap, prioritize stroked lines/curves over plain filled markers so
    // scientific curves and axes are never erased, while preserving painter's order.
    if overlapping.len() > MAX_OVERLAPS_PER_FILL {
        let stroked: Vec<usize> = overlapping
            .iter()
            .copied()
            .filter(|&idx| ctx.drawn[idx].stroke.is_some())
            .collect();
        if !stroked.is_empty() {
            overlapping = stroked;
        }
        if overlapping.len() > MAX_OVERLAPS_PER_FILL {
            let start = overlapping.len() - MAX_OVERLAPS_PER_FILL;
            overlapping.drain(..start);
        }
    }

    let remaining_budget = MAX_COMPOSITE_OVERLAYS - ctx.composite_overlays_emitted;
    if overlapping.len() > remaining_budget {
        let start = overlapping.len() - remaining_budget;
        overlapping.drain(..start);
    }

    out.push_str("gsave\nnewpath\n");
    let clip_segs = emit_path_geometry(path.data(), None, out);
    if clip_segs == 0 {
        out.push_str("grestore\n");
        return;
    }
    out.push_str(match fill_rule {
        FillRule::NonZero => "clip newpath\n",
        FillRule::EvenOdd => "eoclip newpath\n",
    });

    for idx in overlapping {
        let item = &ctx.drawn[idx];
        out.push_str("gsave\n");
        for ac in &item.clips {
            let clip_prefix = inv_p.pre_concat(ac.ctm);
            emit_clip_path_transformed(ac.clip, &clip_prefix, out);
        }
        let rel = inv_p.pre_concat(item.ctm);
        if !rel.is_identity() {
            emit_concat(out, rel);
        }

        let comp_fill = item
            .fill
            .map(|(rgb, rule)| (blend_rgb(overlay_fg, overlay_alpha, rgb), rule));
        let comp_stroke = item
            .stroke
            .map(|(rgb, stroke)| (blend_rgb(overlay_fg, overlay_alpha, rgb), stroke));

        out.push_str("newpath\n");
        let segs = emit_path_geometry(item.path.data(), None, out);
        if segs > 0 {
            emit_fill_and_stroke_ops(
                item.path.paint_order(),
                comp_fill,
                comp_stroke,
                ctx.color_space,
                out,
            );
            ctx.composite_overlays_emitted += 1;
        }
        out.push_str("grestore\n");
    }

    out.push_str("grestore\n");
}

fn emit_fill_and_stroke_ops(
    paint_order: PaintOrder,
    fill_rgb: Option<([u8; 3], FillRule)>,
    stroke_info: Option<([u8; 3], &usvg::Stroke)>,
    color_space: EpsColorSpace,
    out: &mut String,
) {
    match (paint_order, fill_rgb, stroke_info) {
        (PaintOrder::FillAndStroke, Some((f_rgb, rule)), Some((s_rgb, stroke))) => {
            out.push_str("gsave\n");
            emit_color(out, f_rgb, color_space);
            out.push_str(match rule {
                FillRule::NonZero => "fill\n",
                FillRule::EvenOdd => "eofill\n",
            });
            out.push_str("grestore\n");
            emit_stroke_paint(out, s_rgb, stroke, color_space);
        }
        (PaintOrder::StrokeAndFill, Some((f_rgb, rule)), Some((s_rgb, stroke))) => {
            out.push_str("gsave\n");
            emit_stroke_paint(out, s_rgb, stroke, color_space);
            out.push_str("grestore\n");
            emit_color(out, f_rgb, color_space);
            out.push_str(match rule {
                FillRule::NonZero => "fill\n",
                FillRule::EvenOdd => "eofill\n",
            });
        }
        (_, Some((f_rgb, rule)), None) => {
            emit_color(out, f_rgb, color_space);
            out.push_str(match rule {
                FillRule::NonZero => "fill\n",
                FillRule::EvenOdd => "eofill\n",
            });
        }
        (_, None, Some((s_rgb, stroke))) => {
            emit_stroke_paint(out, s_rgb, stroke, color_space);
        }
        (_, None, None) => {}
    }
}

/// Dominant flat color of a tile too dense to draw.
fn pattern_fallback_rgb(p: &usvg::Pattern) -> Option<[u8; 3]> {
    if !OWN_PATTERNS.iter().any(|x| p.id().starts_with(x)) {
        return None;
    }
    p.root().children().iter().find_map(|n| match n {
        Node::Path(q) => q
            .fill()
            .map(|f| f.paint())
            .or_else(|| q.stroke().map(|s| s.paint()))
            .and_then(paint_to_rgb),
        _ => None,
    })
}

fn emit_path<'a>(
    path: &'a usvg::Path,
    group_opacity: f32,
    ctx: &mut EpsContext<'a>,
    out: &mut String,
) {
    if !path.is_visible() {
        return;
    }

    let world_bbox = world_bbox_of_path(path, ctx.ctm);

    // Check if the fill is a pattern or multi-stop gradient that emits its own clipped vector pass.
    let has_special_fill = path.fill().is_some_and(|f| {
        let a = (group_opacity * f.opacity().get()).clamp(0.0, 1.0);
        a > 0.0
            && (matches!(f.paint(), Paint::Pattern(p) if OWN_PATTERNS.iter().any(|x| p.id().starts_with(x)))
                || matches!(f.paint(), Paint::LinearGradient(lg) if lg.stops().len() >= 2)
                || matches!(f.paint(), Paint::RadialGradient(rg) if rg.stops().len() >= 2))
    });

    let stroke_info = path.stroke().and_then(|s| {
        let a = (group_opacity * s.opacity().get()).clamp(0.0, 1.0);
        if a <= 0.0 {
            return None;
        }
        let width = s.width().get() as f64;
        if !(width.is_finite() && width > 0.0) {
            return None;
        }
        paint_to_rgb(s.paint()).map(|rgb| (blend_rgb(rgb, a, ctx.backdrop), s))
    });

    if has_special_fill {
        let emit_stroke_only = |out: &mut String| {
            if let Some((s_rgb, stroke)) = stroke_info {
                out.push_str("newpath\n");
                if emit_path_geometry(path.data(), None, out) > 0 {
                    emit_stroke_paint(out, s_rgb, stroke, ctx.color_space);
                }
            }
        };
        if path.paint_order() == PaintOrder::StrokeAndFill {
            emit_stroke_only(out);
        }
        if let Some(f) = path.fill() {
            let special_emitted = emit_tiled_fill(path, f, group_opacity, ctx, out)
                || emit_gradient_fill(path, f, group_opacity, ctx, out);
            if !special_emitted {
                // Pattern exceeded tile budget or degenerate gradient: fall back to flat fill.
                let a = (group_opacity * f.opacity().get()).clamp(0.0, 1.0);
                if let Some(rgb) = paint_to_rgb(f.paint()) {
                    let blended = blend_rgb(rgb, a, ctx.backdrop);
                    out.push_str("newpath\n");
                    if emit_path_geometry(path.data(), None, out) > 0 {
                        emit_fill_and_stroke_ops(
                            PaintOrder::FillAndStroke,
                            Some((blended, f.rule())),
                            None,
                            ctx.color_space,
                            out,
                        );
                    }
                }
            }
        }
        if path.paint_order() == PaintOrder::FillAndStroke {
            emit_stroke_only(out);
        }
        // Record stroke (if any) so later translucent overlays preserve it.
        if ctx.record_drawn && ctx.drawn.len() < MAX_RECORDED_ITEMS {
            if let (Some(wb), Some((s_rgb, stroke))) = (world_bbox, stroke_info) {
                ctx.drawn.push(DrawnItem {
                    path,
                    ctm: ctx.ctm,
                    world_bbox: wb,
                    clips: ctx.active_clips.clone(),
                    fill: None,
                    stroke: Some((s_rgb, stroke)),
                });
            }
        }
        return;
    }

    // Standard solid (or fallback) fill + optional stroke.
    let fill_raw = path.fill().and_then(|f| {
        let a = (group_opacity * f.opacity().get()).clamp(0.0, 1.0);
        if a <= 0.0 {
            return None;
        }
        paint_to_rgb(f.paint()).map(|rgb| (rgb, a, f.rule()))
    });

    if fill_raw.is_none() && stroke_info.is_none() {
        return;
    }

    // Detect an opaque full-canvas background fill so subsequent translucent shapes blend against
    // the true page background instead of hardcoded white and don't re-composite the page rect.
    let is_canvas_bg = if let (Some((fg, a, _)), None, Some(wb)) = (fill_raw, stroke_info, world_bbox)
    {
        if ctx.drawn.is_empty()
            && ctx.active_clips.is_empty()
            && a >= 0.999
            && (wb[2] - wb[0]) >= ctx.tree_w * 0.95
            && (wb[3] - wb[1]) >= ctx.tree_h * 0.95
        {
            if !ctx.has_explicit_bg {
                ctx.backdrop = fg;
            }
            true
        } else {
            false
        }
    } else {
        false
    };

    let fill_blended = fill_raw.map(|(rgb, a, rule)| (blend_rgb(rgb, a, ctx.backdrop), rule));
    let is_translucent_fill = fill_raw.is_some_and(|(_, a, _)| a > 0.0 && a < 0.999);

    if is_translucent_fill {
        let (fg, alpha, rule) = fill_raw.unwrap();
        let blended = blend_rgb(fg, alpha, ctx.backdrop);
        let emit_fill_and_recomp = |ctx: &mut EpsContext<'a>, out: &mut String| {
            out.push_str("newpath\n");
            if emit_path_geometry(path.data(), None, out) > 0 {
                emit_color(out, blended, ctx.color_space);
                out.push_str(match rule {
                    FillRule::NonZero => "fill\n",
                    FillRule::EvenOdd => "eofill\n",
                });
                if let Some(wb) = world_bbox {
                    emit_translucent_recomposite(path, rule, fg, alpha, wb, ctx, out);
                }
            }
        };
        let emit_stroke_only = |color_space: EpsColorSpace, out: &mut String| {
            if let Some((s_rgb, stroke)) = stroke_info {
                out.push_str("newpath\n");
                if emit_path_geometry(path.data(), None, out) > 0 {
                    emit_stroke_paint(out, s_rgb, stroke, color_space);
                }
            }
        };
        match path.paint_order() {
            PaintOrder::FillAndStroke => {
                emit_fill_and_recomp(ctx, out);
                emit_stroke_only(ctx.color_space, out);
            }
            PaintOrder::StrokeAndFill => {
                emit_stroke_only(ctx.color_space, out);
                emit_fill_and_recomp(ctx, out);
            }
        }
    } else {
        out.push_str("newpath\n");
        let seg_count = emit_path_geometry(path.data(), None, out);
        if seg_count == 0 {
            return;
        }
        emit_fill_and_stroke_ops(
            path.paint_order(),
            fill_blended,
            stroke_info,
            ctx.color_space,
            out,
        );
    }

    if !is_canvas_bg && ctx.record_drawn && ctx.drawn.len() < MAX_RECORDED_ITEMS {
        if let Some(wb) = world_bbox {
            ctx.drawn.push(DrawnItem {
                path,
                ctm: ctx.ctm,
                world_bbox: wb,
                clips: ctx.active_clips.clone(),
                fill: fill_blended,
                stroke: stroke_info,
            });
        }
    }
}

fn emit_stroke_paint(
    out: &mut String,
    rgb: [u8; 3],
    stroke: &usvg::Stroke,
    color_space: EpsColorSpace,
) {
    emit_color(out, rgb, color_space);
    let width = stroke.width().get() as f64;
    let _ = writeln!(out, "{} setlinewidth", fmt_ps(width));

    let cap = match stroke.linecap() {
        LineCap::Butt => 0,
        LineCap::Round => 1,
        LineCap::Square => 2,
    };
    let _ = writeln!(out, "{cap} setlinecap");

    let join = match stroke.linejoin() {
        LineJoin::Miter | LineJoin::MiterClip => 0,
        LineJoin::Round => 1,
        LineJoin::Bevel => 2,
    };
    let _ = writeln!(out, "{join} setlinejoin");

    let miter = (stroke.miterlimit().get() as f64).max(1.0);
    let _ = writeln!(out, "{} setmiterlimit", fmt_ps(miter));

    match stroke.dasharray() {
        Some(arr) if !arr.is_empty() && arr.iter().all(|&v| v.is_finite() && v >= 0.0) => {
            let sum: f32 = arr.iter().sum();
            if sum > 0.0 {
                out.push('[');
                for (i, &d) in arr.iter().enumerate() {
                    if i > 0 {
                        out.push(' ');
                    }
                    out.push_str(&fmt_ps(d as f64));
                }
                let offset = stroke.dashoffset() as f64;
                let offset = if offset.is_finite() { offset } else { 0.0 };
                let _ = writeln!(out, "] {} setdash", fmt_ps(offset));
            } else {
                out.push_str("[] 0 setdash\n");
            }
        }
        _ => out.push_str("[] 0 setdash\n"),
    }

    out.push_str("stroke\n");
}

/// Emit PostScript path construction operators (`moveto`, `lineto`, `curveto`, `closepath`).
/// Quadratic Béziers are elevated exactly to cubic Béziers.
fn emit_path_geometry(
    path: &usvg::tiny_skia_path::Path,
    xform: Option<&Transform>,
    out: &mut String,
) -> usize {
    let map = |mut p: Point| -> (f64, f64) {
        if let Some(t) = xform {
            t.map_point(&mut p);
        }
        (p.x as f64, p.y as f64)
    };

    let mut cur = (0.0_f64, 0.0_f64);
    let mut sub_start = (0.0_f64, 0.0_f64);
    let mut count = 0usize;

    for seg in path.segments() {
        match seg {
            PathSegment::MoveTo(p) => {
                let (x, y) = map(p);
                if x.is_finite() && y.is_finite() {
                    let _ = writeln!(out, "{} {} moveto", fmt_ps(x), fmt_ps(y));
                    cur = (x, y);
                    sub_start = (x, y);
                    count += 1;
                }
            }
            PathSegment::LineTo(p) => {
                let (x, y) = map(p);
                if x.is_finite() && y.is_finite() {
                    let _ = writeln!(out, "{} {} lineto", fmt_ps(x), fmt_ps(y));
                    cur = (x, y);
                    count += 1;
                }
            }
            PathSegment::QuadTo(p1, p2) => {
                let (x1, y1) = map(p1);
                let (x2, y2) = map(p2);
                if x1.is_finite() && y1.is_finite() && x2.is_finite() && y2.is_finite() {
                    // Exact quadratic -> cubic degree elevation:
                    // C1 = P0 + 2/3 (P1 - P0), C2 = P2 + 2/3 (P1 - P2)
                    let c1x = cur.0 + (2.0 / 3.0) * (x1 - cur.0);
                    let c1y = cur.1 + (2.0 / 3.0) * (y1 - cur.1);
                    let c2x = x2 + (2.0 / 3.0) * (x1 - x2);
                    let c2y = y2 + (2.0 / 3.0) * (y1 - y2);
                    let _ = writeln!(
                        out,
                        "{} {} {} {} {} {} curveto",
                        fmt_ps(c1x),
                        fmt_ps(c1y),
                        fmt_ps(c2x),
                        fmt_ps(c2y),
                        fmt_ps(x2),
                        fmt_ps(y2)
                    );
                    cur = (x2, y2);
                    count += 1;
                }
            }
            PathSegment::CubicTo(p1, p2, p3) => {
                let (x1, y1) = map(p1);
                let (x2, y2) = map(p2);
                let (x3, y3) = map(p3);
                if x1.is_finite()
                    && y1.is_finite()
                    && x2.is_finite()
                    && y2.is_finite()
                    && x3.is_finite()
                    && y3.is_finite()
                {
                    let _ = writeln!(
                        out,
                        "{} {} {} {} {} {} curveto",
                        fmt_ps(x1),
                        fmt_ps(y1),
                        fmt_ps(x2),
                        fmt_ps(y2),
                        fmt_ps(x3),
                        fmt_ps(y3)
                    );
                    cur = (x3, y3);
                    count += 1;
                }
            }
            PathSegment::Close => {
                out.push_str("closepath\n");
                cur = sub_start;
                count += 1;
            }
        }
    }
    count
}

fn emit_concat(out: &mut String, t: Transform) {
    // PostScript `[a b c d e f] concat` computes:
    //   x' = a*x + c*y + e,  y' = b*x + d*y + f
    // which maps 1:1 to tiny-skia's `(sx, ky, kx, sy, tx, ty)`.
    let _ = writeln!(
        out,
        "[{} {} {} {} {} {}] concat",
        fmt_ps_precise(t.sx as f64),
        fmt_ps_precise(t.ky as f64),
        fmt_ps_precise(t.kx as f64),
        fmt_ps_precise(t.sy as f64),
        fmt_ps_precise(t.tx as f64),
        fmt_ps_precise(t.ty as f64),
    );
}

fn paint_to_rgb(paint: &Paint) -> Option<[u8; 3]> {
    match paint {
        Paint::Color(c) => Some([c.red, c.green, c.blue]),
        Paint::LinearGradient(lg) => gradient_fallback_rgb(lg.stops()),
        Paint::RadialGradient(rg) => gradient_fallback_rgb(rg.stops()),
        Paint::Pattern(p) => pattern_fallback_rgb(p),
    }
}

fn gradient_fallback_rgb(stops: &[usvg::Stop]) -> Option<[u8; 3]> {
    if stops.is_empty() {
        return None;
    }
    let mid = &stops[stops.len() / 2];
    let c = mid.color();
    Some([c.red, c.green, c.blue])
}

fn blend_rgb(fg: [u8; 3], alpha: f32, bg: [u8; 3]) -> [u8; 3] {
    if alpha >= 1.0 {
        return fg;
    }
    let a = alpha.clamp(0.0, 1.0);
    let inv = 1.0 - a;
    [
        (fg[0] as f32 * a + bg[0] as f32 * inv).round().clamp(0.0, 255.0) as u8,
        (fg[1] as f32 * a + bg[1] as f32 * inv).round().clamp(0.0, 255.0) as u8,
        (fg[2] as f32 * a + bg[2] as f32 * inv).round().clamp(0.0, 255.0) as u8,
    ]
}

fn emit_color(out: &mut String, rgb: [u8; 3], color_space: EpsColorSpace) {
    match color_space {
        EpsColorSpace::Rgb => {
            let r = rgb[0] as f64 / 255.0;
            let g = rgb[1] as f64 / 255.0;
            let b = rgb[2] as f64 / 255.0;
            let _ = writeln!(out, "{r:.4} {g:.4} {b:.4} setrgbcolor");
        }
        EpsColorSpace::Cmyk => {
            let (c, m, y, k) = rgb_to_device_cmyk(rgb[0], rgb[1], rgb[2]);
            let _ = writeln!(out, "{c:.4} {m:.4} {y:.4} {k:.4} setcmykcolor");
        }
    }
}

/// Coated-offset press DeviceRGB -> DeviceCMYK conversion (100% GCR K-only pure black and dark
/// neutral typography/axis slates, 280% TAC limit; all channels in `0.0..=1.0`).
fn rgb_to_device_cmyk(r: u8, g: u8, b: u8) -> (f64, f64, f64, f64) {
    let cmyk = crate::cmyk_jpeg::rgb_to_cmyk_gcr(r, g, b, crate::cmyk_jpeg::GcrParams::offset_coated());
    (cmyk.c, cmyk.m, cmyk.y, cmyk.k)
}

fn sanitize_dsc(s: &str) -> String {
    s.chars()
        .map(|c| match c {
            '\r' | '\n' => ' ',
            c if c.is_ascii() && !c.is_ascii_control() => c,
            _ => '?',
        })
        .collect::<String>()
        .trim()
        .to_string()
}

fn fmt_ps(v: f64) -> String {
    let v = if !v.is_finite() || v.abs() < 1e-9 {
        0.0
    } else {
        v
    };
    trim_zeros(format!("{v:.4}"))
}

fn fmt_ps_precise(v: f64) -> String {
    let v = if !v.is_finite() || v.abs() < 1e-12 {
        0.0
    } else {
        v
    };
    trim_zeros(format!("{v:.6}"))
}

fn trim_zeros(mut s: String) -> String {
    if s.contains('.') {
        while s.ends_with('0') {
            s.pop();
        }
        if s.ends_with('.') {
            s.pop();
        }
    }
    if s == "-0" {
        return "0".to_string();
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;

    fn parse_svg(svg: &str) -> usvg::Tree {
        let opt = usvg::Options {
            resources_dir: None,
            ..Default::default()
        };
        usvg::Tree::from_str(svg, &opt, &usvg::Resolvers::default()).expect("valid SVG")
    }

    #[test]
    fn emits_valid_epsf3_header_and_exact_bounding_box() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50" viewBox="0 0 100 50">
            <rect x="0" y="0" width="100" height="50" fill="#DE7454"/>
        </svg>"##;
        let tree = parse_svg(svg);
        let mut opts = EpsOptions::new(183.0, 91.5);
        opts.title = Some("Figure 1: Dose-Response".into());

        let eps = eps_string_from_tree(&tree, &opts).unwrap();
        assert!(eps.starts_with("%!PS-Adobe-3.0 EPSF-3.0\n"));
        assert!(eps.contains("%%Creator: FigSmith\n"));
        assert!(eps.contains("%%Title: Figure 1: Dose-Response\n"));
        assert!(eps.contains("%%LanguageLevel: 2\n"));

        let expected_w: f64 = 183.0 * 72.0 / 25.4;
        let expected_h: f64 = 91.5 * 72.0 / 25.4;
        assert!(eps.contains(&format!(
            "%%BoundingBox: 0 0 {} {}\n",
            expected_w.ceil() as i64,
            expected_h.ceil() as i64
        )));
        assert!(eps.contains(&format!(
            "%%HiResBoundingBox: 0.0000 0.0000 {expected_w:.4} {expected_h:.4}\n"
        )));
        // Exact Y-flip present
        assert!(eps.contains("translate 1 -1 scale\n"));
        assert!(eps.contains("setrgbcolor\n"));
        assert!(eps.contains("moveto\n"));
        assert!(eps.contains("lineto\n"));
        assert!(eps.contains("closepath\n"));
        assert!(eps.contains("fill\n"));
        assert!(eps.ends_with("%%EOF\n"));
    }

    #[test]
    fn emits_device_cmyk_mode_and_stroke_styles() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80" viewBox="0 0 120 80">
            <path d="M 10 10 Q 60 70 110 10" fill="none" stroke="#FF0000" stroke-width="2.5"
                  stroke-linecap="round" stroke-linejoin="bevel" stroke-dasharray="4 2" stroke-dashoffset="1"/>
            <path d="M 10 40 C 30 10, 90 10, 110 40 Z" fill="#000000" fill-rule="evenodd"/>
        </svg>"##;
        let tree = parse_svg(svg);
        let mut opts = EpsOptions::new(89.0, 59.333);
        opts.color_space = EpsColorSpace::Cmyk;

        let eps = eps_string_from_tree(&tree, &opts).unwrap();
        assert!(eps.contains("%%DocumentProcessColors: Cyan Magenta Yellow Black\n"));
        // Pure red (#FF0000) => CMYK (0, 1, 1, 0)
        assert!(eps.contains("0.0000 1.0000 1.0000 0.0000 setcmykcolor\n"));
        // Pure black (#000000) => CMYK (0, 0, 0, 1)
        assert!(eps.contains("0.0000 0.0000 0.0000 1.0000 setcmykcolor\n"));
        assert!(!eps.contains("setrgbcolor"));
        // Quadratic curve elevated to curveto
        assert!(eps.contains("curveto\n"));
        assert!(eps.contains("2.5 setlinewidth\n"));
        assert!(eps.contains("1 setlinecap\n"));
        assert!(eps.contains("2 setlinejoin\n"));
        assert!(eps.contains("[4 2] 1 setdash\n"));
        assert!(eps.contains("stroke\n"));
        assert!(eps.contains("eofill\n"));
    }

    #[test]
    fn handles_clip_paths_and_nested_transforms() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
            <defs>
                <clipPath id="c1">
                    <rect x="10" y="10" width="80" height="80"/>
                </clipPath>
            </defs>
            <g transform="translate(5, 10)" clip-path="url(#c1)">
                <rect x="0" y="0" width="100" height="100" fill="#6794B8"/>
            </g>
        </svg>"##;
        let tree = parse_svg(svg);
        let opts = EpsOptions::new(80.0, 80.0);
        let eps = eps_string_from_tree(&tree, &opts).unwrap();
        assert!(eps.contains("gsave\n"));
        assert!(eps.contains("clip newpath\n"));
        assert!(eps.contains("grestore\n"));
        // Balanced gsave / grestore count
        let gsaves = eps.lines().filter(|l| *l == "gsave").count();
        let grestores = eps.lines().filter(|l| *l == "grestore").count();
        assert_eq!(gsaves, grestores);
    }

    #[test]
    fn rejects_nan_infinite_and_non_positive_dimensions() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><rect width="100" height="100" fill="#000"/></svg>"##;
        let tree = parse_svg(svg);
        for (w, h) in [
            (f64::NAN, 50.0),
            (50.0, f64::INFINITY),
            (0.0, 50.0),
            (50.0, -10.0),
            (f64::NEG_INFINITY, 50.0),
            (1e300, 50.0),
            (MAX_EPS_ARTBOARD_MM + 1.0, 50.0),
        ] {
            let err = eps_from_tree(&tree, &EpsOptions::new(w, h)).unwrap_err();
            assert!(matches!(err, ExportError::InvalidSize(_)), "got {err:?}");
        }
    }

    #[test]
    fn deterministic_bytes_across_runs() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="60"><circle cx="50" cy="30" r="20" fill="#52A386" stroke="#1A1917" stroke-width="1.5"/></svg>"##;
        let tree = parse_svg(svg);
        let opts = EpsOptions::new(100.0, 60.0);
        let a = eps_from_tree(&tree, &opts).unwrap();
        let b = eps_from_tree(&tree, &opts).unwrap();
        assert_eq!(a, b);
    }

    fn pattern_eps(pattern: &str, rect: &str) -> String {
        let svg = format!(
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><defs><pattern id="fs-paint-1" patternUnits="userSpaceOnUse" {pattern}</pattern></defs><rect {rect} fill="url(#fs-paint-1)"/></svg>"##
        );
        eps_string_from_tree(&parse_svg(&svg), &EpsOptions::new(100.0, 100.0)).unwrap()
    }

    /// Translations of the tiles, in emission order.
    fn tiles(eps: &str) -> Vec<[f64; 2]> {
        // Each tile saves the state first; the pattern's own transform follows the clip.
        let lines: Vec<&str> = eps.lines().collect();
        lines
            .windows(2)
            .filter(|w| w[0] == "gsave")
            .filter_map(|w| w[1].strip_prefix('[')?.strip_suffix("] concat"))
            .filter_map(|l| {
                let v: Vec<f64> = l.split(' ').map(|n| n.parse().unwrap()).collect();
                (v[..4] == [1.0, 0.0, 0.0, 1.0]).then(|| [v[4], v[5]])
            })
            .collect()
    }

    #[test]
    fn pattern_tiles_start_at_the_pattern_origin() {
        let dot = r##"x="3" y="2" width="10" height="10"><rect width="4" height="4" fill="#0000FF"/>"##;
        let eps = pattern_eps(dot, r#"x="13" y="12" width="20" height="10""#);
        assert_eq!(tiles(&eps), [[13.0, 12.0], [23.0, 12.0]], "{eps}");
    }

    #[test]
    fn degenerate_transparent_and_oversized_patterns_are_not_tiled() {
        let area = r#"width="100" height="100""#;
        let cell = |size: &str, nodes: usize| {
            let r = r##"<rect width="0.4" height="0.4" fill="#0000FF"/>"##.repeat(nodes);
            format!(r#"width="{size}" height="{size}">{r}"#)
        };
        // 100 x 100 tiles fit the budget with two nodes each, not with three.
        assert_eq!(tiles(&pattern_eps(&cell("1", 2), area)).len(), 10_000);
        let dense = pattern_eps(&cell("1", 3), area);
        assert!(tiles(&dense).is_empty() && dense.contains("fill\n"));
        // Tile indices beyond i64 must not wrap into a small count.
        for size in ["0.0000005", "1e-30"] {
            assert!(tiles(&pattern_eps(&cell(size, 1), area)).is_empty(), "{size}");
        }
        let clear = pattern_eps(&cell("1", 1), r#"width="100" height="100" fill-opacity="0""#);
        assert!(tiles(&clear).is_empty() && !clear.contains("0.0000 0.0000 1.0000 setrgbcolor"));
    }
}
