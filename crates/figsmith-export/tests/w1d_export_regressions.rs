//! Focused regression tests for Wave A W1-D fixes in `figsmith-export`:
//! - `R14-F1`: `flatten_css_tokens` & `illustrator::export_illustrator_svg` never rewrite `var(...)`
//!   inside `<text>`, `<tspan>`, `<title>`, `<desc>`, or XML character data.
//! - `R14-M9`: literal `]]>` in `<text>` survives `clean_svg_from_tree` without XML parse failure.
//! - `C1-F04`: `GcrParams::offset_coated()` uses K-only (100% GCR) for pure black `#000000` and
//!   dark neutral slates (`#111827`, `#1E293B`, `#334155`), enforces `<= 280%` TAC on chromatic
//!   colors, and embeds a valid CMYK ICC v2.1 profile (`APP2 ICC_PROFILE\0`) in CMYK JPEG.
//! - `C1-F05`: EPS renders multi-stop linear/radial gradients as smooth clipped vector bands,
//!   re-composites translucent overlays without erasing underlying curves, and uses K-only black
//!   in CMYK EPS.
//! - `C1-M09` & `C2-MINOR-3`: AI-SVG preserves custom `Georgia` `font-family` on `<text>`, keeps
//!   exact trim dimensions when `bleed_mm > 0`, and strips external CSS `url(http://...)` &
//!   `xml:base` even when `export_illustrator_svg` is called directly.

use std::collections::BTreeMap;
use std::path::PathBuf;

use figsmith_export::cmyk_jpeg::{
    cmyk_jpeg_from_tree, extract_jpeg_icc_profile, rgb_to_cmyk_gcr, GcrParams,
};
use figsmith_export::eps::{eps_string_from_tree, EpsColorSpace, EpsOptions};
use figsmith_export::figsmith_pdf::{FontBundle, PdfMetadata, PdfOptions};
use figsmith_export::icc::cmyk_icc_v2;
use figsmith_export::illustrator::{export_illustrator_svg, IllustratorSvgOptions};
use figsmith_export::svg::{collect_declared_tokens, flatten_css_tokens, SvgExportOptions};
use figsmith_export::{ArtboardMm, Exporter, RasterOptions, RasterTarget};

fn exporter() -> Exporter {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../assets/fonts");
    let mut tokens = BTreeMap::new();
    tokens.insert("ink".to_string(), "#1A1917".to_string());
    Exporter::new(FontBundle::from_dir(dir).expect("bundled OFL fonts")).with_tokens(tokens)
}

#[test]
fn r14_f1_var_expressions_in_text_pass_untouched_across_svg_pdf_and_ai_svg() {
    let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="120" height="60" viewBox="0 0 120 60">
  <title>Covariance var(X, Y) and var(X)</title>
  <desc>Metric: var(expression) --not-a-token: #FF0000;</desc>
  <style>:root { --axis: #222222; } .lbl { fill: var(--axis); }</style>
  <rect x="0" y="0" width="120" height="60" fill="#FFFFFF"/>
  <text class="lbl" x="10" y="22" font-family="Arimo, sans-serif" font-size="8">var(X, Y) = 0.85</text>
  <text x="10" y="38" fill="var(--ink)" font-family="Arimo, sans-serif" font-size="8"><tspan>var(X) = 1.42</tspan></text>
  <text x="10" y="52" style="fill: var(--missing, #333333);" font-family="Arimo, sans-serif" font-size="8">var(expression)</text>
</svg>"##;

    // 1. collect_declared_tokens ignores `--not-a-token` inside <desc>
    let declared = collect_declared_tokens(svg);
    assert_eq!(declared.get("axis").map(String::as_str), Some("#222222"));
    assert!(!declared.contains_key("not-a-token"));

    // 2. flatten_css_tokens rewrites CSS contexts while keeping all XML character data intact
    let flat = flatten_css_tokens(svg, &BTreeMap::from([("ink".into(), "#1A1917".into())]))
        .expect("var() inside <text> must not fail");
    assert!(flat.contains(">var(X, Y) = 0.85<"), "{flat}");
    assert!(flat.contains(">var(X) = 1.42<"), "{flat}");
    assert!(flat.contains(">var(expression)<"), "{flat}");
    assert!(flat.contains("fill=\"#1A1917\""), "{flat}");
    assert!(flat.contains("fill: #333333;"), "{flat}");

    // 3. Full clean SVG export preserves all three scientific strings verbatim
    let ex = exporter();
    let clean_svg = ex
        .export_svg(
            svg,
            &SvgExportOptions {
                width_mm: 120.0,
                height_mm: 60.0,
                bleed_mm: 0.0,
                outline_text: false,
                metadata: PdfMetadata::default(),
            },
        )
        .expect("clean SVG export succeeds");
    assert!(clean_svg.contains("var(X, Y) = 0.85"), "{clean_svg}");
    assert!(clean_svg.contains("var(X) = 1.42"), "{clean_svg}");
    assert!(clean_svg.contains("var(expression)"), "{clean_svg}");

    // 4. PDF export succeeds cleanly
    let pdf = ex
        .export_pdf(
            svg,
            &PdfOptions {
                width_mm: 120.0,
                height_mm: 60.0,
                ..PdfOptions::default()
            },
        )
        .expect("PDF export succeeds with var(X) labels");
    assert!(pdf.starts_with(b"%PDF-"));

    // 5. Direct export_illustrator_svg preserves all scientific var(...) text verbatim
    let ai_svg = export_illustrator_svg(
        svg,
        &IllustratorSvgOptions {
            width_mm: 120.0,
            height_mm: 60.0,
            ..IllustratorSvgOptions::default()
        },
    )
    .expect("AI-SVG export succeeds with var(X) labels");
    let doc = roxmltree::Document::parse(&ai_svg).expect("valid AI-SVG XML");
    let texts: Vec<String> = doc
        .descendants()
        .filter(|n| n.is_element() && n.tag_name().name() == "text")
        .map(|n| {
            n.descendants()
                .filter(|c| c.is_text())
                .filter_map(|c| c.text())
                .collect::<String>()
        })
        .collect();
    assert!(texts.iter().any(|t| t == "var(X, Y) = 0.85"), "{texts:?}");
    assert!(texts.iter().any(|t| t == "var(X) = 1.42"), "{texts:?}");
    assert!(texts.iter().any(|t| t == "var(expression)"), "{texts:?}");
}

#[test]
fn r14_m9_literal_cdata_end_in_text_exports_valid_svg() {
    let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="40" viewBox="0 0 100 40">
  <rect width="100" height="40" fill="#FFFFFF"/>
  <text x="5" y="24" font-family="Arimo, sans-serif" font-size="10" fill="#1A1917">Text with ]]&gt; inside</text>
</svg>"##;
    let ex = exporter();
    let out = ex
        .export_svg(
            svg,
            &SvgExportOptions {
                width_mm: 100.0,
                height_mm: 40.0,
                bleed_mm: 0.0,
                outline_text: false,
                metadata: PdfMetadata::default(),
            },
        )
        .expect("clean SVG export must not fail on ]]> inside <text>");

    let doc = roxmltree::Document::parse(&out).expect("exported SVG must be valid XML 1.0");
    let recovered: String = doc
        .descendants()
        .filter(|n| n.is_element() && n.tag_name().name() == "text")
        .flat_map(|n| n.descendants().filter(|c| c.is_text()).filter_map(|c| c.text()))
        .collect();
    assert_eq!(recovered, "Text with ]]> inside");
}

#[test]
fn c1_f04_cmyk_offset_coated_k_only_black_tac_limit_and_embedded_icc_profile() {
    let coated = GcrParams::offset_coated();
    assert!(coated.max_ink_coverage <= 3.0 && coated.max_ink_coverage >= 2.8 - 1e-9);

    // Pure black #000000 -> strict K-only (0/0/0/100%, TAC = 100%)
    let black = rgb_to_cmyk_gcr(0, 0, 0, coated);
    assert_eq!((black.c, black.m, black.y, black.k), (0.0, 0.0, 0.0, 1.0));
    assert!(black.total_ink_coverage() <= 1.0 + 1e-9);

    // Pure neutral gray #808080 -> strict K-only
    let gray = rgb_to_cmyk_gcr(128, 128, 128, coated);
    assert_eq!((gray.c, gray.m, gray.y), (0.0, 0.0, 0.0));
    assert!(gray.k > 0.45 && gray.k < 0.55);

    // Dark neutral typography / axis strokes (#111827, #1E293B, #334155) -> K-only
    for (hex, r, g, b) in [
        ("#111827", 0x11, 0x18, 0x27),
        ("#1E293B", 0x1E, 0x29, 0x3B),
        ("#334155", 0x33, 0x41, 0x55),
    ] {
        let sep = rgb_to_cmyk_gcr(r, g, b, coated);
        assert_eq!(
            (sep.c, sep.m, sep.y),
            (0.0, 0.0, 0.0),
            "{hex} must separate to K-only, got {sep:?}"
        );
        assert!(sep.k > 0.6 && sep.total_ink_coverage() <= 1.0 + 1e-9);
    }

    // Chromatic colors stay within strict TAC <= max_ink_coverage (280%)
    for (r, g, b) in [
        (0, 0, 32),
        (0, 114, 178),
        (213, 94, 0),
        (0, 158, 115),
        (200, 0, 180),
        (10, 0, 40),
    ] {
        let sep = rgb_to_cmyk_gcr(r, g, b, coated);
        assert!(
            sep.total_ink_coverage() <= coated.max_ink_coverage + 1e-9,
            "TAC exceeded for ({r},{g},{b}): {}",
            sep.total_ink_coverage()
        );
        // Chromatic colors must preserve chromatic ink (not collapsed to gray)
        assert!(sep.c + sep.m + sep.y > 0.0, "({r},{g},{b}) lost chroma");
    }

    // CMYK JPEG embeds a valid ICC v2.1 CMYK output profile in APP2 ICC_PROFILE\0
    let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
      <rect width="16" height="16" fill="#000000"/>
    </svg>"##;
    let ex = exporter();
    let tree = ex.parse(svg).unwrap();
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
    let out = cmyk_jpeg_from_tree(&tree, &opts, 95, coated).unwrap();
    let embedded_icc =
        extract_jpeg_icc_profile(&out.bytes).expect("CMYK JPEG must embed APP2 ICC_PROFILE");
    assert_eq!(embedded_icc, cmyk_icc_v2());
    assert_eq!(&embedded_icc[8..10], &[0x02, 0x10], "ICC v2.1");
    assert_eq!(&embedded_icc[12..16], b"prtr", "Output profile class");
    assert_eq!(&embedded_icc[16..20], b"CMYK", "CMYK data space");
    assert_eq!(&embedded_icc[20..24], b"Lab ", "CIE Lab PCS");
    assert_eq!(&embedded_icc[36..40], b"acsp", "ICC magic signature");
}

#[test]
fn c1_f05_eps_renders_multistop_gradients_preserves_curves_under_alpha_and_uses_k_only_black() {
    let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="180" height="90" viewBox="0 0 180 90">
  <defs>
    <linearGradient id="cbar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0072B2"/>
      <stop offset="50%" stop-color="#009E73"/>
      <stop offset="100%" stop-color="#E69F00"/>
    </linearGradient>
    <radialGradient id="rg" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="#D55E00"/>
    </radialGradient>
  </defs>
  <rect x="0" y="0" width="180" height="90" fill="#FFFFFF"/>
  <!-- 3-stop colorbar -->
  <rect x="10" y="5" width="100" height="10" fill="url(#cbar)"/>
  <!-- Radial gradient disc -->
  <circle cx="150" cy="15" r="10" fill="url(#rg)"/>
  <!-- Arm 1 solid blue survival curve -->
  <path d="M 10 50 L 90 50 L 90 70 L 160 70" fill="none" stroke="#0072B2" stroke-width="1.5"/>
  <!-- Arm 2 16%-opacity orange CI ribbon overlapping Arm 1's blue curve -->
  <rect x="30" y="30" width="80" height="50" fill="#E69F00" fill-opacity="0.16"/>
  <!-- Pure black & dark slate axis strokes -->
  <path d="M 10 80 L 160 80" fill="none" stroke="#111827" stroke-width="0.6"/>
  <path d="M 10 20 L 10 80" fill="none" stroke="#000000" stroke-width="0.6"/>
</svg>"##;
    let ex = exporter();
    let tree = ex.parse(svg).unwrap();

    // 1. RGB EPS: multi-stop linear gradient emits distinct start/mid/end colors (not flat teal)
    let eps_rgb = eps_string_from_tree(&tree, &EpsOptions::new(180.0, 90.0)).unwrap();
    let gsaves = eps_rgb.lines().filter(|l| *l == "gsave").count();
    let grestores = eps_rgb.lines().filter(|l| *l == "grestore").count();
    assert_eq!(gsaves, grestores, "gsave/grestore must stay balanced");
    assert!(
        !eps_rgb.contains("%%DocumentProcessColors: \n"),
        "RGB EPS must not emit empty DocumentProcessColors comment"
    );

    // Distinct RGB colors present across the colorbar ramp (blue left, teal mid, orange right)
    let rgb_colors: Vec<[f64; 3]> = eps_rgb
        .lines()
        .filter_map(|l| {
            let s = l.strip_suffix(" setrgbcolor")?;
            let nums: Vec<f64> = s.split_whitespace().filter_map(|t| t.parse().ok()).collect();
            (nums.len() == 3).then(|| [nums[0], nums[1], nums[2]])
        })
        .collect();
    // Near #0072B2 (0.00, 0.45, 0.70)
    assert!(
        rgb_colors
            .iter()
            .any(|c| c[0] < 0.05 && (c[1] - 0.45).abs() < 0.05 && c[2] > 0.65),
        "linear gradient left blue stop missing"
    );
    // Near #009E73 (0.00, 0.62, 0.45)
    assert!(
        rgb_colors
            .iter()
            .any(|c| c[0] < 0.05 && (c[1] - 0.62).abs() < 0.05 && (c[2] - 0.45).abs() < 0.05),
        "linear gradient middle teal stop missing"
    );
    // Near #E69F00 (0.90, 0.62, 0.00)
    assert!(
        rgb_colors
            .iter()
            .any(|c| c[0] > 0.85 && (c[1] - 0.62).abs() < 0.05 && c[2] < 0.05),
        "linear gradient right orange stop missing"
    );
    // Radial gradient emits concentric arc fills
    assert!(eps_rgb.contains("0 360 arc closepath fill"));

    // Arm 1's curve MUST be re-composited inside Arm 2's 16% orange CI ribbon clip with
    // exact Porter-Duff blend: 0.16 * [230, 159, 0] + 0.84 * [0, 114, 178] = [37, 121, 150]
    let exp_r = 37.0 / 255.0;
    let exp_g = 121.0 / 255.0;
    let exp_b = 150.0 / 255.0;
    assert!(
        rgb_colors.iter().any(|c| {
            (c[0] - exp_r).abs() < 0.01
                && (c[1] - exp_g).abs() < 0.01
                && (c[2] - exp_b).abs() < 0.01
        }),
        "Arm 1 survival curve must be Porter-Duff re-composited under Arm 2's translucent CI ribbon"
    );

    // 2. CMYK EPS: pure black (#000000) and dark slate (#111827) emit K-only setcmykcolor
    let mut cmyk_opts = EpsOptions::new(180.0, 90.0);
    cmyk_opts.color_space = EpsColorSpace::Cmyk;
    let eps_cmyk = eps_string_from_tree(&tree, &cmyk_opts).unwrap();
    assert!(!eps_cmyk.contains("setrgbcolor"));
    assert!(eps_cmyk.contains("0.0000 0.0000 0.0000 1.0000 setcmykcolor\n"));
    // #111827 -> K-only (~0.9073 K, 0 C/M/Y)
    let has_slate_k_only = eps_cmyk.lines().any(|l| {
        l.starts_with("0.0000 0.0000 0.0000 0.90") && l.ends_with(" setcmykcolor")
    });
    assert!(
        has_slate_k_only,
        "#111827 axis stroke must separate to K-only in CMYK EPS"
    );
}

#[test]
fn c1_m09_c2_minor3_illustrator_preserves_georgia_bleed_trim_and_strips_external_css_urls() {
    // 1. Custom `Georgia` font preserved on <text> with modern DEFAULT_FONT_STACK suffix
    let georgia_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="186mm" height="96mm" viewBox="-3 -3 186 96" xml:base="https://evil.example/rebase/">
  <defs>
    <linearGradient id="g1"><stop offset="0%" stop-color="#0072B2"/></linearGradient>
  </defs>
  <style>
    .ext-http { fill: url(http://evil.example/track.svg#p); }
    .ext-esc { stroke: \75\72\6c(https://evil.example/esc); }
    .ext-comment { filter: url("/*not-comment*/http://evil.example/f"); }
    .ok-local { fill: url(#g1); }
  </style>
  <g id="Layer_Main">
    <rect x="-3" y="-3" width="186" height="96" fill="#FFFFFF"/>
    <rect class="ext-http ext-esc ext-comment" x="5" y="5" width="20" height="10"
          style="mask: url(https://evil.example/inline-mask); opacity: 0.9;"
          clip-path="url(file:///etc/passwd)"/>
    <rect class="ok-local" x="30" y="5" width="20" height="10"/>
    <text id="t_georgia_1" x="10" y="30" font-family="'Georgia', Arimo, -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Helvetica Neue', 'STIX Two Math', sans-serif" font-size="4" fill="#1A1917">Custom Georgia 1</text>
    <text id="t_georgia_2" x="10" y="45" font-family="Georgia, Arimo, 'STIX Two Math', 'Liberation Sans', 'DejaVu Sans', Arial, Helvetica, sans-serif" font-size="4" fill="#1A1917">Custom Georgia 2</text>
  </g>
</svg>"##;

    // Caller passes total_w = 186, total_h = 96 (matching render.rs with bleed_mm = 3.0 on 180x90)
    let opts = IllustratorSvgOptions {
        width_mm: 186.0,
        height_mm: 96.0,
        title: "Bleed & Font Test".to_string(),
        journal_preset: Some("nature-2col".to_string()),
        preserve_editable_text: true,
        embed_figsmith_roundtrip_json: None,
        include_inkscape_layer_attrs: true,
    };
    let out = export_illustrator_svg(georgia_svg, &opts).expect("AI-SVG export succeeds");
    let doc = roxmltree::Document::parse(&out).expect("valid AI-SVG XML");
    let root = doc.root_element();

    // Exact trim box preserved (180x90 mm), bleed recorded separately, artboard not shifted by +3
    assert_eq!(root.attribute("width"), Some("180mm"));
    assert_eq!(root.attribute("height"), Some("90mm"));
    assert_eq!(root.attribute("data-trim-box-mm"), Some("0 0 180 90"));
    assert_eq!(root.attribute("data-bleed-mm"), Some("3"));
    let vb: Vec<f64> = root
        .attribute("viewBox")
        .unwrap()
        .split_whitespace()
        .map(|s| s.parse().unwrap())
        .collect();
    assert!((vb[2] - 180.0 * 72.0 / 25.4).abs() < 1e-3, "{vb:?}");
    assert!((vb[3] - 90.0 * 72.0 / 25.4).abs() < 1e-3, "{vb:?}");
    let artboard = doc
        .descendants()
        .find(|n| n.attribute("id") == Some("FigSmith_Artboard"))
        .unwrap();
    assert_eq!(artboard.attribute("transform"), Some("scale(2.834646)"));

    // Georgia font family preserved on BOTH <text> elements
    for tid in ["t_georgia_1", "t_georgia_2"] {
        let t = doc
            .descendants()
            .find(|n| n.attribute("id") == Some(tid))
            .unwrap();
        let ff = t.attribute("font-family").unwrap();
        assert!(
            ff.contains("Georgia"),
            "{tid} lost Georgia font-family: {ff}"
        );
    }

    // External CSS url(...) and xml:base stripped; local url(#g1) preserved
    assert!(!out.contains("evil.example"), "external URL leaked:\n{out}");
    assert!(!out.contains("file:///etc/passwd"), "file:// URL leaked:\n{out}");
    assert!(!out.contains("xml:base"), "xml:base leaked:\n{out}");
    assert!(out.contains("fill=\"url(#g1)\""), "local #g1 ref must be kept:\n{out}");
}
