//! Integration tests for FigSmith expanded publication export formats:
//! - Pure-Rust Vector EPS Level 2 (`eps.rs`)
//! - Pure-Rust PowerPoint OOXML (`pptx.rs`)
//! - High-DPI Print JPEG, Press CMYK JPEG, Lossless Static WebP & LaTeX helpers (`cmyk_jpeg.rs`)
//! - Adobe Illustrator-exact 72-dpi SVG (`illustrator.rs`)

use std::collections::BTreeMap;
use std::path::PathBuf;

use figsmith_export::cmyk_jpeg::{
    cmyk_jpeg_from_tree, cmyk_to_rgb, inject_jfif_dpi, jpeg_from_tree, latex_figure_bundle,
    latex_figure_snippet, read_jfif_dpi, rgb_to_cmyk, rgb_to_cmyk_gcr, webp_from_tree, GcrParams,
};
use figsmith_export::eps::{eps_from_tree, eps_string_from_tree, EpsColorSpace, EpsOptions};
use figsmith_export::figsmith_pdf::{AttributionEntry, FontBundle, PdfMetadata};
use figsmith_export::illustrator::{extract_roundtrip_metadata, IllustratorSvgOptions};
use figsmith_export::pptx::{
    fit_into_slide_emu, pptx_from_tree, PptxOptions, DEFAULT_MARGIN_EMU, EMU_PER_INCH,
    SLIDE_16X9_HEIGHT_EMU, SLIDE_16X9_WIDTH_EMU,
};
use figsmith_export::{journals, ArtboardMm, ExportFormat, Exporter, RasterOptions, RasterTarget};

fn test_exporter() -> Exporter {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../assets/fonts");
    let mut tokens = BTreeMap::new();
    tokens.insert("brand-terracotta".to_string(), "#DE7454".to_string());
    tokens.insert("brand-slate".to_string(), "#6794B8".to_string());
    Exporter::new(FontBundle::from_dir(dir).expect("bundled OFL fonts")).with_tokens(tokens)
}

const SCIENTIFIC_FIG: &str = r##"<svg xmlns="http://www.w3.org/2000/svg" width="366" height="240" viewBox="0 0 366 240">
  <defs>
    <clipPath id="plot-area">
      <rect x="30" y="20" width="310" height="190"/>
    </clipPath>
  </defs>
  <rect x="0" y="0" width="366" height="240" fill="#FFFFFF"/>
  <g clip-path="url(#plot-area)">
    <path d="M 40 190 C 110 180, 170 60, 320 40" fill="none" stroke="var(--brand-terracotta)" stroke-width="3" stroke-linecap="round"/>
    <path d="M 40 150 Q 180 120 320 150" fill="none" stroke="var(--brand-slate)" stroke-width="2" stroke-dasharray="6 3"/>
    <circle cx="180" cy="110" r="24" fill="#52A386" fill-opacity="0.8" stroke="#1A1917" stroke-width="1.5"/>
  </g>
  <text x="16" y="26" font-family="Arimo, Arial, sans-serif" font-size="16" font-weight="bold" fill="#1A1917">a</text>
  <text x="40" y="226" font-family="Arimo, Arial, sans-serif" font-size="12" fill="#4B4843">Concentration (uM) IC50</text>
</svg>"##;

fn sample_metadata() -> PdfMetadata {
    PdfMetadata {
        title: Some("Figure 1: Receptor-Ligand Binding Kinetics".into()),
        journal_preset: Some("nature-2col".into()),
        attribution: vec![
            AttributionEntry {
                asset_id: "bioicons/membrane".into(),
                title: "Lipid Bilayer".into(),
                author: "Servier Medical Art".into(),
                license_spdx: "CC-BY-4.0".into(),
                source_url: Some("https://smart.servier.com".into()),
                modifications: vec!["recolored to editorial palette".into()],
            },
            AttributionEntry {
                asset_id: "bioicons/enzyme".into(),
                title: "Kinase".into(),
                author: "DBCLS".into(),
                license_spdx: "CC-BY-4.0".into(),
                source_url: None,
                modifications: vec![],
            },
        ],
        ..PdfMetadata::default()
    }
}

#[test]
fn eps_exports_real_scientific_figure_with_text_outlines_clips_and_cmyk_parity() {
    let exp = test_exporter();
    let tree = exp.parse(SCIENTIFIC_FIG).unwrap();
    let nature2 = journals::by_id("nature-2col").unwrap();
    let height_mm = 120.0;

    let mut rgb_opts = EpsOptions::new(nature2.width_mm, height_mm);
    rgb_opts.title = sample_metadata().title;
    rgb_opts.attribution = sample_metadata().attribution;
    let eps_rgb = eps_string_from_tree(&tree, &rgb_opts).unwrap();

    assert!(eps_rgb.starts_with("%!PS-Adobe-3.0 EPSF-3.0\n"));
    assert!(eps_rgb.contains("%%Creator: FigSmith\n"));
    assert!(eps_rgb.contains("%%LanguageLevel: 2\n"));
    assert!(eps_rgb.contains("clip newpath\n"));
    assert!(eps_rgb.contains("[6 3] 0 setdash\n"));
    assert!(eps_rgb.contains("curveto\n"));
    assert!(eps_rgb.contains("Lipid Bilayer"));
    assert!(eps_rgb.contains("setrgbcolor\n"));

    // Verify balanced gsave/grestore across page + clip + fill/stroke saves and vector text outlines
    let gsaves = eps_rgb.lines().filter(|l| *l == "gsave").count();
    let grestores = eps_rgb.lines().filter(|l| *l == "grestore").count();
    assert_eq!(gsaves, grestores);
    assert!(gsaves >= 3, "expected page + clip + fill/stroke saves");
    // Real Arimo glyphs flattened into vector paths emit many moveto/curveto segments
    assert!(eps_rgb.matches("moveto\n").count() >= 15);

    // CMYK parity check against cmyk_jpeg::rgb_to_cmyk for #DE7454 (222, 116, 84)
    let mut cmyk_opts = rgb_opts.clone();
    cmyk_opts.color_space = EpsColorSpace::Cmyk;
    let eps_cmyk = eps_string_from_tree(&tree, &cmyk_opts).unwrap();
    let (c, m, y, k) = rgb_to_cmyk(0xDE, 0x74, 0x54);
    let expected_op = format!("{c:.4} {m:.4} {y:.4} {k:.4} setcmykcolor\n");
    assert!(
        eps_cmyk.contains(&expected_op),
        "expected {expected_op:?} in CMYK EPS"
    );
    assert!(!eps_cmyk.contains("setrgbcolor"));

    // Byte export matches string export identically
    assert_eq!(eps_from_tree(&tree, &cmyk_opts).unwrap(), eps_cmyk.as_bytes());
}

#[test]
fn pptx_exports_dual_svg_png_and_preserves_aspect_for_all_orientations() {
    let exp = test_exporter();
    let tree = exp.parse(SCIENTIFIC_FIG).unwrap();

    let mut opts = PptxOptions::new(183.0, 120.0);
    opts.png_dpi = 150;
    opts.metadata = sample_metadata();
    opts.notes = Some("Key takeaway: IC50 = 4.2 uM.".into());

    let pptx_a = pptx_from_tree(&tree, &opts).unwrap();
    let pptx_b = pptx_from_tree(&tree, &opts).unwrap();
    // Byte-deterministic across invocations
    assert_eq!(pptx_a.bytes, pptx_b.bytes);
    // Valid ZIP magic header
    assert_eq!(&pptx_a.bytes[..4], b"PK\x03\x04");

    // Aspect ratio preserved to < 0.01%
    let placed_aspect = pptx_a.placement.cx_emu as f64 / pptx_a.placement.cy_emu as f64;
    let target_aspect = 183.0 / 120.0;
    assert!((placed_aspect - target_aspect).abs() / target_aspect < 1e-4);

    assert!((SLIDE_16X9_HEIGHT_EMU as f64 / EMU_PER_INCH - 7.5).abs() < 1e-9);
    // Check extreme orientations (ultra-wide banner, square graphical abstract, tall 1-col)
    for (w, h) in [(240.0, 40.0), (100.0, 100.0), (57.0, 225.0)] {
        let p = fit_into_slide_emu(
            w,
            h,
            SLIDE_16X9_WIDTH_EMU,
            SLIDE_16X9_HEIGHT_EMU,
            DEFAULT_MARGIN_EMU,
        )
        .unwrap();
        let actual = p.cx_emu as f64 / p.cy_emu as f64;
        assert!(
            ((actual / (w / h)) - 1.0).abs() < 1e-4,
            "aspect drifted for {w}x{h}: {actual} vs {}",
            w / h
        );
        assert!(p.x_emu >= DEFAULT_MARGIN_EMU);
        assert!(p.y_emu >= DEFAULT_MARGIN_EMU);
        assert!(p.x_emu + p.cx_emu <= SLIDE_16X9_WIDTH_EMU - DEFAULT_MARGIN_EMU + 1);
        assert!(p.y_emu + p.cy_emu <= SLIDE_16X9_HEIGHT_EMU - DEFAULT_MARGIN_EMU + 1);
    }
}

#[test]
fn print_jpeg_cmyk_jpeg_and_static_webp_from_real_tree() {
    let exp = test_exporter();
    let tree = exp.parse(SCIENTIFIC_FIG).unwrap();
    let opts = RasterOptions::new(
        ArtboardMm {
            width_mm: 91.5,
            height_mm: 60.0,
        },
        RasterTarget::ExactPixels {
            width_px: 183,
            height_px: 120,
            dpi: 300,
        },
    );

    // Standard sRGB YCbCr 4:4:4 JPEG at 300 DPI
    let jpg300 = jpeg_from_tree(&tree, &opts, 92).unwrap();
    assert_eq!(jpg300.width_px, 183);
    assert_eq!(jpg300.height_px, 120);
    assert_eq!(read_jfif_dpi(&jpg300.bytes), Some((300, 300)));

    // Re-tag to 600 DPI cleanly
    let jpg600 = inject_jfif_dpi(&jpg300.bytes, 600).unwrap();
    assert_eq!(read_jfif_dpi(&jpg600), Some((600, 600)));

    // Press-ready 4-channel CMYK JPEG (SWOP 300% TAC)
    let cmyk_jpg = cmyk_jpeg_from_tree(&tree, &opts, 92, GcrParams::offset_coated()).unwrap();
    assert_eq!(read_jfif_dpi(&cmyk_jpg.bytes), Some((300, 300)));
    assert!(cmyk_jpg
        .bytes
        .windows(9)
        .any(|w| w == b"\xFF\xEE\x00\x0EAdobe"));

    // Static lossless WebP (opaque and transparent)
    let webp_opaque = webp_from_tree(&tree, &opts).unwrap();
    assert_eq!(&webp_opaque.bytes[0..4], b"RIFF");
    assert_eq!(&webp_opaque.bytes[8..16], b"WEBPVP8L");

    let mut trans_opts = opts;
    trans_opts.transparent = true;
    let webp_rgba = webp_from_tree(&tree, &trans_opts).unwrap();
    assert_eq!(&webp_rgba.bytes[8..16], b"WEBPVP8L");
}

#[test]
fn cmyk_gcr_profiles_and_latex_bundle_generation() {
    // Check TAC ceilings across press profiles on deep shadows
    for profile in [GcrParams::offset_coated(), GcrParams::newsprint()] {
        for rgb in [(0, 0, 0), (15, 10, 20), (40, 25, 30)] {
            let cmyk = rgb_to_cmyk_gcr(rgb.0, rgb.1, rgb.2, profile);
            assert!(
                cmyk.total_ink_coverage() <= profile.max_ink_coverage + 1e-9,
                "TAC exceeded for {rgb:?}: {}",
                cmyk.total_ink_coverage()
            );
        }
    }
    let (c, m, y, k) = rgb_to_cmyk(82, 163, 134);
    assert_eq!(cmyk_to_rgb(c, m, y, k), (82, 163, 134));

    // LaTeX bundle with attribution credits
    let nature2 = journals::by_id("nature-2col").unwrap();
    let md = sample_metadata();
    let bundle = latex_figure_bundle(
        "fig1_kinetics.eps",
        "Binding kinetics (n=3; 95% CI & p_adj < 0.01).",
        183.0,
        Some(&nature2),
        &md,
    );
    assert!(bundle.contains("\\begin{figure*}[t]"));
    assert!(bundle.contains("\\includegraphics[width=183mm]{fig1_kinetics.eps}"));
    assert!(bundle.contains(r"95\% CI \& p\_adj < 0.01"));
    assert!(bundle.contains("% Third-party asset attribution:"));
    assert!(bundle.contains("Servier Medical Art"));

    // Preset-free LaTeX snippet
    let plain = latex_figure_snippet("supp_fig_S1.pdf", "Supplementary overview", 132.1, None);
    assert!(plain.contains("\\begin{figure}[t]"));
    assert!(plain.contains("\\includegraphics[width=132.1mm]{supp_fig_S1.pdf}"));
    assert!(plain.contains("\\label{fig:supp-fig-s1}"));
}

#[test]
fn exporter_convenience_methods_and_illustrator_svg_roundtrip() {
    let exp = test_exporter();

    // Verify all expanded ExportFormat variants exist and are distinct
    let formats = [
        ExportFormat::Svg,
        ExportFormat::Pdf,
        ExportFormat::Png,
        ExportFormat::TiffPlosPace,
        ExportFormat::IllustratorSvg,
        ExportFormat::Eps,
        ExportFormat::Pptx,
        ExportFormat::Jpeg,
        ExportFormat::Webp,
    ];
    for i in 0..formats.len() {
        for j in (i + 1)..formats.len() {
            assert_ne!(formats[i], formats[j]);
        }
    }

    // Illustrator 72-dpi SVG via Exporter (resolves Exporter tokens + preserves roundtrip JSON)
    let ai_opts = IllustratorSvgOptions {
        width_mm: 183.0,
        height_mm: 120.0,
        title: "Figure 1".into(),
        journal_preset: Some("nature-2col".into()),
        preserve_editable_text: true,
        embed_figsmith_roundtrip_json: Some(r#"{"v":1,"title":"Figure 1"}"#.into()),
        include_inkscape_layer_attrs: true,
    };
    let ai_svg = exp.export_illustrator_svg(SCIENTIFIC_FIG, &ai_opts).unwrap();
    assert!(ai_svg.contains("width=\"183mm\" height=\"120mm\""));
    assert!(ai_svg.contains("#DE7454"));
    assert_eq!(
        extract_roundtrip_metadata(&ai_svg).as_deref(),
        Some(r#"{"v":1,"title":"Figure 1"}"#)
    );

    // EPS, PPTX, JPEG, CMYK JPEG, WebP via Exporter
    let eps_bytes = exp.export_eps(SCIENTIFIC_FIG, &EpsOptions::new(183.0, 120.0)).unwrap();
    assert!(eps_bytes.starts_with(b"%!PS-Adobe-3.0 EPSF-3.0\n"));

    let mut pptx_opts = PptxOptions::new(183.0, 120.0);
    pptx_opts.png_dpi = 150;
    let pptx_out = exp.export_pptx(SCIENTIFIC_FIG, &pptx_opts).unwrap();
    assert_eq!(&pptx_out.bytes[..4], b"PK\x03\x04");

    let r_opts = RasterOptions::new(
        ArtboardMm {
            width_mm: 91.5,
            height_mm: 60.0,
        },
        RasterTarget::ExactPixels {
            width_px: 183,
            height_px: 120,
            dpi: 300,
        },
    );
    let jpg = exp.export_jpeg(SCIENTIFIC_FIG, &r_opts, 92).unwrap();
    assert_eq!(&jpg.bytes[..2], b"\xFF\xD8");
    let cmyk = exp
        .export_cmyk_jpeg(SCIENTIFIC_FIG, &r_opts, 92, GcrParams::offset_coated())
        .unwrap();
    assert_eq!(&cmyk.bytes[..2], b"\xFF\xD8");
    let webp = exp.export_webp(SCIENTIFIC_FIG, &r_opts).unwrap();
    assert_eq!(&webp.bytes[..4], b"RIFF");
}
