//! Pure-Rust PowerPoint (`*.pptx`) OOXML exporter with zero external archive dependencies.
//!
//! Builds a standards-compliant Microsoft PowerPoint / Apple Keynote / Google Slides `.pptx`
//! package using an embedded pure-Rust ZIP (STORE + IEEE 802.3 CRC-32) writer that works
//! identically on native targets and `wasm32-unknown-unknown`.
//!
//! Each exported slide embeds **both**:
//! 1. The crisp vector SVG (`ppt/media/image1.svg`) via standard OOXML `<a16:svgBlip>`
//!    (`http://schemas.microsoft.com/office/drawing/2016/SVG/main`) so PowerPoint / Keynote
//!    users can zoom infinitely or run *Convert to Shape*.
//! 2. A high-DPI PNG fallback (`ppt/media/image1.png`) for legacy viewers, sized to fit
//!    cleanly inside a `16:9` widescreen slide (`13.333 × 7.5 in`, exact EMU
//!    `12192000 × 6858000`) while strictly preserving the figure's exact aspect ratio.
//!
//! Speaker notes (`ppt/notesSlides/notesSlide1.xml`) automatically include the figure title,
//! physical dimensions / journal preset, and formatted SPDX / CC-BY attribution credits.

use std::fmt::Write as _;

use figsmith_pdf::metadata::normalized_ledger;
use figsmith_pdf::PdfMetadata;

use crate::raster::{png_from_tree, ArtboardMm, RasterOptions, RasterTarget};
use crate::svg::{clean_svg_from_tree, SvgExportOptions};
use crate::ExportError;

/// Exact OOXML EMU width for a standard 16:9 widescreen slide (`13.3333... in * 914400`).
pub const SLIDE_16X9_WIDTH_EMU: u64 = 12_192_000;
/// Exact OOXML EMU height for a standard 16:9 widescreen slide (`7.5 in * 914400`).
pub const SLIDE_16X9_HEIGHT_EMU: u64 = 6_858_000;
/// Exact EMU per inch (`1 in = 914400 EMU`).
pub const EMU_PER_INCH: f64 = 914_400.0;
/// Default safe slide margin (`0.5 in = 457200 EMU`).
pub const DEFAULT_MARGIN_EMU: u64 = 457_200;
/// Maximum allowed `.pptx` ZIP archive size (512 MiB; strictly below 4 GiB ZIP32 `u32` ceiling).
pub const MAX_PPTX_ARCHIVE_BYTES: usize = 512 * 1024 * 1024;

/// Aspect-ratio-preserving picture placement on a slide in OOXML EMUs.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct SlidePlacement {
    pub x_emu: u64,
    pub y_emu: u64,
    pub cx_emu: u64,
    pub cy_emu: u64,
}

/// Configuration for [`pptx_from_tree`] and [`pptx_from_assets`].
#[derive(Debug, Clone)]
pub struct PptxOptions {
    /// Physical figure width in millimetres (must be finite and > 0).
    pub width_mm: f64,
    /// Physical figure height in millimetres (must be finite and > 0).
    pub height_mm: f64,
    /// DPI used to render the embedded PNG fallback (`ppt/media/image1.png`). Default `300`.
    pub png_dpi: u32,
    /// Slide canvas width in EMU (defaults to [`SLIDE_16X9_WIDTH_EMU`] = `12192000`).
    pub slide_width_emu: u64,
    /// Slide canvas height in EMU (defaults to [`SLIDE_16X9_HEIGHT_EMU`] = `6858000`).
    pub slide_height_emu: u64,
    /// Uniform safe margin around the figure on the slide in EMU (defaults to `457200` = 0.5 in).
    pub margin_emu: u64,
    /// Slide background color RGB8 (defaults to paper white `[255, 255, 255]`).
    pub background: [u8; 3],
    /// If `true`, outline SVG text glyphs into paths inside `ppt/media/image1.svg`.
    /// Default `false` preserves live editable SVG text.
    pub outline_svg_text: bool,
    /// Title, creator, journal preset, and attribution ledger written into core props & speaker notes.
    pub metadata: PdfMetadata,
    /// Optional additional speaker-note text appended to `notesSlide1.xml`.
    pub notes: Option<String>,
}

impl Default for PptxOptions {
    fn default() -> Self {
        Self {
            width_mm: 183.0,
            height_mm: 120.0,
            png_dpi: 300,
            slide_width_emu: SLIDE_16X9_WIDTH_EMU,
            slide_height_emu: SLIDE_16X9_HEIGHT_EMU,
            margin_emu: DEFAULT_MARGIN_EMU,
            background: [255, 255, 255],
            outline_svg_text: false,
            metadata: PdfMetadata::default(),
            notes: None,
        }
    }
}

impl PptxOptions {
    /// Convenience constructor with physical figure size in millimetres.
    pub fn new(width_mm: f64, height_mm: f64) -> Self {
        Self {
            width_mm,
            height_mm,
            ..Self::default()
        }
    }
}

/// Encoded `.pptx` archive and computed slide placement metadata.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PptxOutput {
    pub bytes: Vec<u8>,
    pub placement: SlidePlacement,
    pub png_width_px: u32,
    pub png_height_px: u32,
}

/// Compute centered, aspect-ratio-preserving EMU coordinates fitting `(width_mm, height_mm)`
/// inside `(slide_w_emu, slide_h_emu)` with uniform `margin_emu`. Never stretches artwork.
pub fn fit_into_slide_emu(
    width_mm: f64,
    height_mm: f64,
    slide_w_emu: u64,
    slide_h_emu: u64,
    margin_emu: u64,
) -> Result<SlidePlacement, ExportError> {
    if !(width_mm.is_finite() && height_mm.is_finite() && width_mm > 0.0 && height_mm > 0.0) {
        return Err(ExportError::InvalidSize(format!(
            "{width_mm} x {height_mm} mm"
        )));
    }
    let min_dim = margin_emu.saturating_mul(2);
    if slide_w_emu <= min_dim || slide_h_emu <= min_dim {
        return Err(ExportError::InvalidSize(format!(
            "slide {slide_w_emu}x{slide_h_emu} EMU too small for margin {margin_emu} EMU"
        )));
    }

    let avail_w = (slide_w_emu - min_dim) as f64;
    let avail_h = (slide_h_emu - min_dim) as f64;
    let fig_aspect = width_mm / height_mm;
    let box_aspect = avail_w / avail_h;

    let (cx, cy) = if fig_aspect >= box_aspect {
        let cx = avail_w;
        let cy = (avail_w / fig_aspect).round().max(1.0);
        (cx.round() as u64, cy as u64)
    } else {
        let cy = avail_h;
        let cx = (avail_h * fig_aspect).round().max(1.0);
        (cx as u64, cy.round() as u64)
    };

    let x_emu = (slide_w_emu.saturating_sub(cx)) / 2;
    let y_emu = (slide_h_emu.saturating_sub(cy)) / 2;

    Ok(SlidePlacement {
        x_emu,
        y_emu,
        cx_emu: cx,
        cy_emu: cy,
    })
}

/// Export a parsed `usvg::Tree` directly into a dual-embedded (SVG + high-DPI PNG) `.pptx` file.
pub fn pptx_from_tree(tree: &usvg::Tree, opts: &PptxOptions) -> Result<PptxOutput, ExportError> {
    if !(opts.width_mm.is_finite()
        && opts.height_mm.is_finite()
        && opts.width_mm > 0.0
        && opts.height_mm > 0.0)
    {
        return Err(ExportError::InvalidSize(format!(
            "{} x {} mm",
            opts.width_mm, opts.height_mm
        )));
    }
    if opts.png_dpi == 0 || opts.png_dpi > 2400 {
        return Err(ExportError::DpiOutOfRange {
            dpi: opts.png_dpi,
            min: 1,
            max: 2400,
        });
    }

    let svg_str = clean_svg_from_tree(
        tree,
        &SvgExportOptions {
            width_mm: opts.width_mm,
            height_mm: opts.height_mm,
            bleed_mm: 0.0,
            outline_text: opts.outline_svg_text,
            metadata: opts.metadata.clone(),
        },
    )?;

    let mut raster_opts = RasterOptions::new(
        ArtboardMm {
            width_mm: opts.width_mm,
            height_mm: opts.height_mm,
        },
        RasterTarget::Dpi(opts.png_dpi),
    );
    raster_opts.background = opts.background;
    let png_out = png_from_tree(tree, &raster_opts)?;

    let mut out = pptx_from_assets(svg_str.as_bytes(), &png_out.bytes, opts)?;
    out.png_width_px = png_out.width_px;
    out.png_height_px = png_out.height_px;
    Ok(out)
}

/// Package pre-rendered SVG and PNG bytes into a valid `.pptx` presentation archive.
pub fn pptx_from_assets(
    svg_bytes: &[u8],
    png_bytes: &[u8],
    opts: &PptxOptions,
) -> Result<PptxOutput, ExportError> {
    if svg_bytes.is_empty() {
        return Err(ExportError::Svg("empty SVG payload for PPTX".into()));
    }
    if png_bytes.is_empty() {
        return Err(ExportError::Png("empty PNG payload for PPTX".into()));
    }

    let placement = fit_into_slide_emu(
        opts.width_mm,
        opts.height_mm,
        opts.slide_width_emu,
        opts.slide_height_emu,
        opts.margin_emu,
    )?;

    let mut zip = ZipStoreWriter::new();

    zip.add_file("[Content_Types].xml", content_types_xml().as_bytes())?;
    zip.add_file("_rels/.rels", root_rels_xml().as_bytes())?;
    zip.add_file("docProps/core.xml", core_props_xml(&opts.metadata).as_bytes())?;
    zip.add_file("docProps/app.xml", app_props_xml(&opts.metadata).as_bytes())?;

    zip.add_file(
        "ppt/presentation.xml",
        presentation_xml(opts.slide_width_emu, opts.slide_height_emu).as_bytes(),
    )?;
    zip.add_file(
        "ppt/_rels/presentation.xml.rels",
        presentation_rels_xml().as_bytes(),
    )?;

    zip.add_file("ppt/slideMasters/slideMaster1.xml", slide_master_xml().as_bytes())?;
    zip.add_file(
        "ppt/slideMasters/_rels/slideMaster1.xml.rels",
        slide_master_rels_xml().as_bytes(),
    )?;

    zip.add_file("ppt/slideLayouts/slideLayout1.xml", slide_layout_xml().as_bytes())?;
    zip.add_file(
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels",
        slide_layout_rels_xml().as_bytes(),
    )?;

    zip.add_file("ppt/theme/theme1.xml", theme_xml().as_bytes())?;

    zip.add_file(
        "ppt/slides/slide1.xml",
        slide_xml(placement, opts.background, &opts.metadata).as_bytes(),
    )?;
    zip.add_file("ppt/slides/_rels/slide1.xml.rels", slide_rels_xml().as_bytes())?;

    zip.add_file(
        "ppt/notesSlides/notesSlide1.xml",
        notes_slide_xml(opts).as_bytes(),
    )?;
    zip.add_file(
        "ppt/notesSlides/_rels/notesSlide1.xml.rels",
        notes_slide_rels_xml().as_bytes(),
    )?;

    zip.add_file("ppt/media/image1.png", png_bytes)?;
    zip.add_file("ppt/media/image1.svg", svg_bytes)?;

    Ok(PptxOutput {
        bytes: zip.finish()?,
        placement,
        png_width_px: 0,
        png_height_px: 0,
    })
}

// ---------------------------------------------------------------------------
// OOXML parts
// ---------------------------------------------------------------------------

fn xml_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for c in s.chars() {
        match c {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&apos;"),
            // Strip illegal XML 1.0 control chars other than tab/LF/CR and non-characters
            c if ((c as u32) < 0x20 && !matches!(c, '\t' | '\n' | '\r'))
                || matches!(c, '\u{FFFE}' | '\u{FFFF}') => {}
            c => out.push(c),
        }
    }
    out
}

fn hex_rgb(rgb: [u8; 3]) -> String {
    format!("{:02X}{:02X}{:02X}", rgb[0], rgb[1], rgb[2])
}

fn content_types_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">"#,
        r#"<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>"#,
        r#"<Default Extension="xml" ContentType="application/xml"/>"#,
        r#"<Default Extension="png" ContentType="image/png"/>"#,
        r#"<Default Extension="svg" ContentType="image/svg+xml"/>"#,
        r#"<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>"#,
        r#"<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>"#,
        r#"<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>"#,
        r#"<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>"#,
        r#"<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>"#,
        r#"<Override PartName="/ppt/notesSlides/notesSlide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>"#,
        r#"<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>"#,
        r#"<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>"#,
        r#"</Types>"#,
    )
}

fn root_rels_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">"#,
        r#"<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>"#,
        r#"<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>"#,
        r#"<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>"#,
        r#"</Relationships>"#,
    )
}

fn core_props_xml(md: &PdfMetadata) -> String {
    let title = md.title.as_deref().unwrap_or("FigSmith Figure");
    let desc = md.ledger_text();
    format!(
        concat!(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
            "\n",
            r#"<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">"#,
            r#"<dc:title>{}</dc:title>"#,
            r#"<dc:creator>{}</dc:creator>"#,
            r#"<dc:description>{}</dc:description>"#,
            r#"</cp:coreProperties>"#,
        ),
        xml_escape(title),
        xml_escape(&md.creator),
        xml_escape(&desc),
    )
}

fn app_props_xml(md: &PdfMetadata) -> String {
    format!(
        concat!(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
            "\n",
            r#"<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">"#,
            r#"<Application>{}</Application>"#,
            r#"<Slides>1</Slides>"#,
            r#"<Notes>1</Notes>"#,
            r#"</Properties>"#,
        ),
        xml_escape(&md.creator),
    )
}

fn presentation_xml(cx: u64, cy: u64) -> String {
    format!(
        concat!(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
            "\n",
            r#"<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" "#,
            r#"xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" "#,
            r#"xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">"#,
            r#"<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>"#,
            r#"<p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>"#,
            r#"<p:sldSz cx="{cx}" cy="{cy}"/>"#,
            r#"<p:notesSz cx="6858000" cy="9144000"/>"#,
            r#"</p:presentation>"#,
        ),
        cx = cx,
        cy = cy,
    )
}

fn presentation_rels_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">"#,
        r#"<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>"#,
        r#"<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>"#,
        r#"<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>"#,
        r#"</Relationships>"#,
    )
}

fn slide_master_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" "#,
        r#"xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" "#,
        r#"xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">"#,
        r#"<p:cSld><p:bg><p:bgRef idx="1001"><a:schemeClr val="bg1"/></p:bgRef></p:bg>"#,
        r#"<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"#,
        r#"<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>"#,
        r#"</p:spTree></p:cSld>"#,
        r#"<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>"#,
        r#"<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>"#,
        r#"</p:sldMaster>"#,
    )
}

fn slide_master_rels_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">"#,
        r#"<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>"#,
        r#"<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>"#,
        r#"</Relationships>"#,
    )
}

fn slide_layout_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" "#,
        r#"xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" "#,
        r#"xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">"#,
        r#"<p:cSld name="Blank"><p:spTree>"#,
        r#"<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"#,
        r#"<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>"#,
        r#"</p:spTree></p:cSld>"#,
        r#"<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"#,
        r#"</p:sldLayout>"#,
    )
}

fn slide_layout_rels_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">"#,
        r#"<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>"#,
        r#"</Relationships>"#,
    )
}

fn theme_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="FigSmith Editorial">"#,
        r#"<a:themeElements>"#,
        r#"<a:clrScheme name="FigSmith">"#,
        r#"<a:dk1><a:srgbClr val="1A1917"/></a:dk1>"#,
        r#"<a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>"#,
        r#"<a:dk2><a:srgbClr val="4B4843"/></a:dk2>"#,
        r#"<a:lt2><a:srgbClr val="F8F6F1"/></a:lt2>"#,
        r#"<a:accent1><a:srgbClr val="C85A3A"/></a:accent1>"#,
        r#"<a:accent2><a:srgbClr val="3E6B8E"/></a:accent2>"#,
        r#"<a:accent3><a:srgbClr val="2D7A5F"/></a:accent3>"#,
        r#"<a:accent4><a:srgbClr val="706B63"/></a:accent4>"#,
        r#"<a:accent5><a:srgbClr val="DE7454"/></a:accent5>"#,
        r#"<a:accent6><a:srgbClr val="6794B8"/></a:accent6>"#,
        r#"<a:hlink><a:srgbClr val="3E6B8E"/></a:hlink>"#,
        r#"<a:folHlink><a:srgbClr val="706B63"/></a:folHlink>"#,
        r#"</a:clrScheme>"#,
        r#"<a:fontScheme name="FigSmith">"#,
        r#"<a:majorFont><a:latin typeface="Arimo"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>"#,
        r#"<a:minorFont><a:latin typeface="Arimo"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>"#,
        r#"</a:fontScheme>"#,
        r#"<a:fmtScheme name="FigSmith">"#,
        r#"<a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>"#,
        r#"<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="28575"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>"#,
        r#"<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>"#,
        r#"<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>"#,
        r#"</a:fmtScheme>"#,
        r#"</a:themeElements>"#,
        r#"</a:theme>"#,
    )
}

fn slide_xml(p: SlidePlacement, bg: [u8; 3], md: &PdfMetadata) -> String {
    let title = md.title.as_deref().unwrap_or("FigSmith Figure");
    let descr = xml_escape(title);
    let bg_hex = hex_rgb(bg);
    format!(
        concat!(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
            "\n",
            r#"<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" "#,
            r#"xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" "#,
            r#"xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">"#,
            r#"<p:cSld>"#,
            r#"<p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>"#,
            r#"<p:spTree>"#,
            r#"<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"#,
            r#"<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>"#,
            r#"<p:pic>"#,
            r#"<p:nvPicPr>"#,
            r#"<p:cNvPr id="2" name="FigSmith Figure" descr="{descr}"/>"#,
            r#"<p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>"#,
            r#"<p:nvPr/>"#,
            r#"</p:nvPicPr>"#,
            r#"<p:blipFill>"#,
            r#"<a:blip r:embed="rId2">"#,
            r#"<a:extLst>"#,
            r#"<a:ext uri="{{96DAC541-7B7A-43D3-8B79-37D633B846F1}}">"#,
            r#"<a16:svgBlip xmlns:a16="http://schemas.microsoft.com/office/drawing/2016/SVG/main" r:embed="rId3"/>"#,
            r#"</a:ext>"#,
            r#"</a:extLst>"#,
            r#"</a:blip>"#,
            r#"<a:stretch><a:fillRect/></a:stretch>"#,
            r#"</p:blipFill>"#,
            r#"<p:spPr>"#,
            r#"<a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>"#,
            r#"<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>"#,
            r#"</p:spPr>"#,
            r#"</p:pic>"#,
            r#"</p:spTree>"#,
            r#"</p:cSld>"#,
            r#"<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"#,
            r#"</p:sld>"#,
        ),
        bg_hex = bg_hex,
        descr = descr,
        x = p.x_emu,
        y = p.y_emu,
        cx = p.cx_emu,
        cy = p.cy_emu,
    )
}

fn slide_rels_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">"#,
        r#"<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>"#,
        r#"<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.png"/>"#,
        r#"<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.svg"/>"#,
        r#"<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>"#,
        r#"</Relationships>"#,
    )
}

fn notes_slide_xml(opts: &PptxOptions) -> String {
    let mut lines: Vec<String> = Vec::new();
    if let Some(title) = &opts.metadata.title {
        if !title.trim().is_empty() {
            lines.push(title.trim().to_string());
        }
    }
    let mut spec_line = format!(
        "Generated by {} ({:.1} x {:.1} mm)",
        opts.metadata.creator, opts.width_mm, opts.height_mm
    );
    if let Some(preset) = &opts.metadata.journal_preset {
        let _ = write!(spec_line, " | Preset: {preset}");
    }
    lines.push(spec_line);

    if let Some(extra) = &opts.notes {
        for l in extra.lines() {
            lines.push(l.to_string());
        }
    }

    let ledger = normalized_ledger(&opts.metadata.attribution);
    if !ledger.is_empty() {
        lines.push("Attribution credits:".to_string());
        for entry in ledger {
            lines.push(format!("- {}", entry.credit_line()));
        }
    }

    let mut paragraphs = String::new();
    for line in &lines {
        let _ = write!(
            paragraphs,
            r#"<a:p><a:r><a:rPr lang="en-US" sz="1200"/><a:t>{}</a:t></a:r></a:p>"#,
            xml_escape(line)
        );
    }
    if paragraphs.is_empty() {
        paragraphs.push_str("<a:p><a:endParaRPr lang=\"en-US\"/></a:p>");
    }

    format!(
        concat!(
            r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
            "\n",
            r#"<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" "#,
            r#"xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" "#,
            r#"xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">"#,
            r#"<p:cSld><p:spTree>"#,
            r#"<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>"#,
            r#"<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>"#,
            r#"<p:sp>"#,
            r#"<p:nvSpPr><p:cNvPr id="2" name="Notes Placeholder"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>"#,
            r#"<p:spPr><a:xfrm><a:off x="685800" y="4343400"/><a:ext cx="5486400" cy="4114800"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>"#,
            r#"<p:txBody><a:bodyPr/><a:lstStyle/>{paragraphs}</p:txBody>"#,
            r#"</p:sp>"#,
            r#"</p:spTree></p:cSld>"#,
            r#"<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>"#,
            r#"</p:notes>"#,
        ),
        paragraphs = paragraphs,
    )
}

fn notes_slide_rels_xml() -> &'static str {
    concat!(
        r#"<?xml version="1.0" encoding="UTF-8" standalone="yes"?>"#,
        "\n",
        r#"<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">"#,
        r#"<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide1.xml"/>"#,
        r#"</Relationships>"#,
    )
}

// ---------------------------------------------------------------------------
// Zero-dependency deterministic pure-Rust ZIP STORE + CRC-32 writer
// ---------------------------------------------------------------------------

/// Fixed deterministic DOS timestamp (2026-01-01 00:00:00) so PPTX output is
/// byte-identical across runs and never reads system clocks on WASM.
const FIXED_DOS_TIME: u16 = 0x0000;
const FIXED_DOS_DATE: u16 = ((2026 - 1980) << 9) | (1 << 5) | 1;

struct ZipEntryMeta {
    name: String,
    crc32: u32,
    size: u32,
    local_offset: u32,
}

struct ZipStoreWriter {
    buf: Vec<u8>,
    entries: Vec<ZipEntryMeta>,
    projected_cd_bytes: usize,
}

impl ZipStoreWriter {
    fn new() -> Self {
        Self {
            buf: Vec::with_capacity(32 * 1024),
            entries: Vec::new(),
            projected_cd_bytes: 22, // EOCD record size
        }
    }

    fn check_archive_budget(&self, additional_local: usize, additional_cd: usize) -> Result<(), ExportError> {
        let projected = self
            .buf
            .len()
            .checked_add(additional_local)
            .and_then(|n| n.checked_add(self.projected_cd_bytes))
            .and_then(|n| n.checked_add(additional_cd));
        match projected {
            Some(total) if total <= MAX_PPTX_ARCHIVE_BYTES && total <= u32::MAX as usize => Ok(()),
            _ => Err(ExportError::InvalidSize(format!(
                "PPTX archive exceeds maximum allowed size of {} bytes",
                MAX_PPTX_ARCHIVE_BYTES
            ))),
        }
    }

    fn add_file(&mut self, name: &str, data: &[u8]) -> Result<(), ExportError> {
        let name_bytes = name.as_bytes();
        let name_len = u16::try_from(name_bytes.len())
            .map_err(|_| ExportError::InvalidSize("PPTX entry filename exceeds u16 limit".into()))?;
        if self.entries.len() >= u16::MAX as usize {
            return Err(ExportError::InvalidSize("PPTX entry count exceeds u16 limit".into()));
        }
        let local_bytes = 30usize
            .checked_add(name_bytes.len())
            .and_then(|n| n.checked_add(data.len()))
            .ok_or_else(|| ExportError::InvalidSize("PPTX entry size overflow".into()))?;
        let cd_bytes = 46usize
            .checked_add(name_bytes.len())
            .ok_or_else(|| ExportError::InvalidSize("PPTX central directory overflow".into()))?;
        self.check_archive_budget(local_bytes, cd_bytes)?;

        let local_offset = u32::try_from(self.buf.len())
            .map_err(|_| ExportError::InvalidSize("PPTX archive offset exceeds u32 limit".into()))?;
        let size = u32::try_from(data.len())
            .map_err(|_| ExportError::InvalidSize("PPTX entry size exceeds u32 limit".into()))?;
        let crc = crc32_ieee(data);

        // Local file header (30 bytes + filename)
        self.buf.extend_from_slice(&0x0403_4b50u32.to_le_bytes()); // signature
        self.buf.extend_from_slice(&20u16.to_le_bytes()); // version needed (2.0)
        self.buf.extend_from_slice(&0x0800u16.to_le_bytes()); // UTF-8 filename flag
        self.buf.extend_from_slice(&0u16.to_le_bytes()); // method: STORE (0)
        self.buf.extend_from_slice(&FIXED_DOS_TIME.to_le_bytes());
        self.buf.extend_from_slice(&FIXED_DOS_DATE.to_le_bytes());
        self.buf.extend_from_slice(&crc.to_le_bytes());
        self.buf.extend_from_slice(&size.to_le_bytes()); // compressed size
        self.buf.extend_from_slice(&size.to_le_bytes()); // uncompressed size
        self.buf.extend_from_slice(&name_len.to_le_bytes());
        self.buf.extend_from_slice(&0u16.to_le_bytes()); // extra len
        self.buf.extend_from_slice(name_bytes);
        self.buf.extend_from_slice(data);

        self.projected_cd_bytes = self.projected_cd_bytes.saturating_add(cd_bytes);
        self.entries.push(ZipEntryMeta {
            name: name.to_string(),
            crc32: crc,
            size,
            local_offset,
        });
        Ok(())
    }

    fn finish(mut self) -> Result<Vec<u8>, ExportError> {
        self.check_archive_budget(0, 0)?;
        let cd_offset = u32::try_from(self.buf.len())
            .map_err(|_| ExportError::InvalidSize("PPTX central directory offset exceeds u32 limit".into()))?;
        for e in &self.entries {
            let name_bytes = e.name.as_bytes();
            let name_len = u16::try_from(name_bytes.len())
                .map_err(|_| ExportError::InvalidSize("PPTX entry filename exceeds u16 limit".into()))?;
            // Central directory file header (46 bytes + filename)
            self.buf.extend_from_slice(&0x0201_4b50u32.to_le_bytes()); // signature
            self.buf.extend_from_slice(&20u16.to_le_bytes()); // version made by
            self.buf.extend_from_slice(&20u16.to_le_bytes()); // version needed
            self.buf.extend_from_slice(&0x0800u16.to_le_bytes()); // UTF-8 flag
            self.buf.extend_from_slice(&0u16.to_le_bytes()); // method: STORE
            self.buf.extend_from_slice(&FIXED_DOS_TIME.to_le_bytes());
            self.buf.extend_from_slice(&FIXED_DOS_DATE.to_le_bytes());
            self.buf.extend_from_slice(&e.crc32.to_le_bytes());
            self.buf.extend_from_slice(&e.size.to_le_bytes());
            self.buf.extend_from_slice(&e.size.to_le_bytes());
            self.buf.extend_from_slice(&name_len.to_le_bytes());
            self.buf.extend_from_slice(&0u16.to_le_bytes()); // extra len
            self.buf.extend_from_slice(&0u16.to_le_bytes()); // comment len
            self.buf.extend_from_slice(&0u16.to_le_bytes()); // disk number start
            self.buf.extend_from_slice(&0u16.to_le_bytes()); // internal attrs
            self.buf.extend_from_slice(&0u32.to_le_bytes()); // external attrs
            self.buf.extend_from_slice(&e.local_offset.to_le_bytes());
            self.buf.extend_from_slice(name_bytes);
        }
        let cd_end = u32::try_from(self.buf.len())
            .map_err(|_| ExportError::InvalidSize("PPTX central directory exceeds u32 limit".into()))?;
        let cd_size = cd_end.saturating_sub(cd_offset);
        let count = u16::try_from(self.entries.len())
            .map_err(|_| ExportError::InvalidSize("PPTX entry count exceeds u16 limit".into()))?;

        // End of central directory record (22 bytes)
        self.buf.extend_from_slice(&0x0605_4b50u32.to_le_bytes());
        self.buf.extend_from_slice(&0u16.to_le_bytes()); // disk number
        self.buf.extend_from_slice(&0u16.to_le_bytes()); // cd start disk
        self.buf.extend_from_slice(&count.to_le_bytes());
        self.buf.extend_from_slice(&count.to_le_bytes());
        self.buf.extend_from_slice(&cd_size.to_le_bytes());
        self.buf.extend_from_slice(&cd_offset.to_le_bytes());
        self.buf.extend_from_slice(&0u16.to_le_bytes()); // comment len

        Ok(self.buf)
    }
}

/// Standard IEEE 802.3 CRC-32 (`0xEDB88320` reflected polynomial).
pub(crate) fn crc32_ieee(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in data {
        crc ^= byte as u32;
        for _ in 0..8 {
            let mask = (crc & 1).wrapping_neg();
            crc = (crc >> 1) ^ (0xEDB8_8320 & mask);
        }
    }
    !crc
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use figsmith_pdf::AttributionEntry;

    use super::*;

    fn parse_zip_store(bytes: &[u8]) -> BTreeMap<String, Vec<u8>> {
        // Locate EOCD
        let eocd = bytes
            .windows(4)
            .rposition(|w| w == 0x0605_4b50u32.to_le_bytes())
            .expect("EOCD signature");
        let total_entries = u16::from_le_bytes([bytes[eocd + 10], bytes[eocd + 11]]) as usize;
        let cd_offset = u32::from_le_bytes([
            bytes[eocd + 16],
            bytes[eocd + 17],
            bytes[eocd + 18],
            bytes[eocd + 19],
        ]) as usize;

        let mut out = BTreeMap::new();
        let mut pos = cd_offset;
        for _ in 0..total_entries {
            assert_eq!(&bytes[pos..pos + 4], &0x0201_4b50u32.to_le_bytes());
            let crc = u32::from_le_bytes(bytes[pos + 16..pos + 20].try_into().unwrap());
            let size = u32::from_le_bytes(bytes[pos + 24..pos + 28].try_into().unwrap()) as usize;
            let name_len = u16::from_le_bytes(bytes[pos + 28..pos + 30].try_into().unwrap()) as usize;
            let extra_len = u16::from_le_bytes(bytes[pos + 30..pos + 32].try_into().unwrap()) as usize;
            let comment_len =
                u16::from_le_bytes(bytes[pos + 32..pos + 34].try_into().unwrap()) as usize;
            let local_off =
                u32::from_le_bytes(bytes[pos + 42..pos + 46].try_into().unwrap()) as usize;
            let name = std::str::from_utf8(&bytes[pos + 46..pos + 46 + name_len])
                .unwrap()
                .to_string();

            assert_eq!(&bytes[local_off..local_off + 4], &0x0403_4b50u32.to_le_bytes());
            let l_name_len =
                u16::from_le_bytes(bytes[local_off + 26..local_off + 28].try_into().unwrap())
                    as usize;
            let l_extra_len =
                u16::from_le_bytes(bytes[local_off + 28..local_off + 30].try_into().unwrap())
                    as usize;
            let data_start = local_off + 30 + l_name_len + l_extra_len;
            let data = bytes[data_start..data_start + size].to_vec();
            assert_eq!(crc32_ieee(&data), crc, "CRC mismatch for {name}");
            out.insert(name, data);

            pos += 46 + name_len + extra_len + comment_len;
        }
        out
    }

    #[test]
    fn crc32_matches_standard_check_vector() {
        assert_eq!(crc32_ieee(b"123456789"), 0xCBF4_3926);
    }

    #[test]
    fn fit_into_slide_preserves_exact_aspect_ratio_without_stretching() {
        // Wide figure (3:1)
        let wide = fit_into_slide_emu(
            180.0,
            60.0,
            SLIDE_16X9_WIDTH_EMU,
            SLIDE_16X9_HEIGHT_EMU,
            DEFAULT_MARGIN_EMU,
        )
        .unwrap();
        let wide_ratio = wide.cx_emu as f64 / wide.cy_emu as f64;
        assert!((wide_ratio - 3.0).abs() < 1e-5);
        assert!(wide.x_emu + wide.cx_emu <= SLIDE_16X9_WIDTH_EMU);
        assert!(wide.y_emu + wide.cy_emu <= SLIDE_16X9_HEIGHT_EMU);

        // Tall portrait figure (1:2)
        let tall = fit_into_slide_emu(
            89.0,
            178.0,
            SLIDE_16X9_WIDTH_EMU,
            SLIDE_16X9_HEIGHT_EMU,
            DEFAULT_MARGIN_EMU,
        )
        .unwrap();
        let tall_ratio = tall.cx_emu as f64 / tall.cy_emu as f64;
        assert!((tall_ratio - 0.5).abs() < 1e-5);
        assert_eq!(tall.x_emu * 2 + tall.cx_emu, SLIDE_16X9_WIDTH_EMU);
    }

    #[test]
    fn pptx_from_tree_contains_all_ooxml_parts_svg_blip_png_and_credits() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="183" height="100" viewBox="0 0 183 100">
            <rect x="0" y="0" width="183" height="100" fill="#F8F6F1"/>
            <circle cx="91.5" cy="50" r="35" fill="#C85A3A"/>
        </svg>"##;
        let tree = usvg::Tree::from_str(
            svg,
            &usvg::Options {
                resources_dir: None,
                ..Default::default()
            },
            &usvg::Resolvers::default(),
        )
        .unwrap();

        let mut opts = PptxOptions::new(183.0, 100.0);
        opts.png_dpi = 150;
        opts.metadata.title = Some("Figure 2: Pathway Kinetics".into());
        opts.metadata.journal_preset = Some("nature-2col".into());
        opts.metadata.attribution.push(AttributionEntry {
            asset_id: "bioicons/ribosome".into(),
            title: "Ribosome".into(),
            author: "Ada Lovelace".into(),
            license_spdx: "CC-BY-4.0".into(),
            source_url: Some("https://bioicons.com".into()),
            modifications: vec!["recolored".into()],
        });

        let out = pptx_from_tree(&tree, &opts).unwrap();
        assert!(out.png_width_px > 0 && out.png_height_px > 0);

        let entries = parse_zip_store(&out.bytes);
        let required = [
            "[Content_Types].xml",
            "_rels/.rels",
            "docProps/core.xml",
            "docProps/app.xml",
            "ppt/presentation.xml",
            "ppt/_rels/presentation.xml.rels",
            "ppt/slideMasters/slideMaster1.xml",
            "ppt/slideMasters/_rels/slideMaster1.xml.rels",
            "ppt/slideLayouts/slideLayout1.xml",
            "ppt/slideLayouts/_rels/slideLayout1.xml.rels",
            "ppt/theme/theme1.xml",
            "ppt/slides/slide1.xml",
            "ppt/slides/_rels/slide1.xml.rels",
            "ppt/notesSlides/notesSlide1.xml",
            "ppt/notesSlides/_rels/notesSlide1.xml.rels",
            "ppt/media/image1.png",
            "ppt/media/image1.svg",
        ];
        for path in required {
            assert!(entries.contains_key(path), "missing PPTX entry: {path}");
        }

        // Every XML and rels entry must be strictly well-formed XML
        for (name, data) in &entries {
            if name.ends_with(".xml") || name.ends_with(".rels") || name.ends_with(".svg") {
                let text = std::str::from_utf8(data).expect("UTF-8 XML");
                roxmltree::Document::parse(text)
                    .unwrap_or_else(|e| panic!("invalid XML in {name}: {e}"));
            }
        }

        // Verify PNG magic signature
        assert_eq!(&entries["ppt/media/image1.png"][..8], b"\x89PNG\r\n\x1a\n");

        // Verify SVG blip in slide1.xml + exact 16:9 widescreen dimensions in presentation.xml
        let slide_xml = std::str::from_utf8(&entries["ppt/slides/slide1.xml"]).unwrap();
        assert!(slide_xml.contains("a16:svgBlip"));
        assert!(slide_xml.contains("http://schemas.microsoft.com/office/drawing/2016/SVG/main"));
        assert!(slide_xml.contains(r#"noChangeAspect="1""#));

        let pres_xml = std::str::from_utf8(&entries["ppt/presentation.xml"]).unwrap();
        assert!(pres_xml.contains(r#"cx="12192000" cy="6858000""#));

        // Verify title and attribution credits in notesSlide1.xml
        let notes_xml = std::str::from_utf8(&entries["ppt/notesSlides/notesSlide1.xml"]).unwrap();
        assert!(notes_xml.contains("Figure 2: Pathway Kinetics"));
        assert!(notes_xml.contains("Ribosome"));
        assert!(notes_xml.contains("Ada Lovelace"));
        assert!(notes_xml.contains("CC-BY-4.0"));
    }

    #[test]
    fn zip_store_writer_rejects_archives_exceeding_512_mib_budget() {
        let zip = ZipStoreWriter::new();
        let err = zip
            .check_archive_budget(MAX_PPTX_ARCHIVE_BYTES + 1, 64)
            .unwrap_err();
        assert!(matches!(err, ExportError::InvalidSize(_)));
    }
}
