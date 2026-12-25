//! Integration tests for the FigSmith export engine.

use std::collections::{BTreeMap, HashMap};
use std::path::PathBuf;

use figsmith_export::figsmith_pdf::{AttributionEntry, FontBundle, PdfMetadata};
use figsmith_export::journals::{self, LabelCase, PLOS_MAX_TIFF_BYTES};
use figsmith_export::raster::{self, PLOS_DPI_LADDER};
use figsmith_export::units::{dpi_to_ppm, mm_to_pt, px_from_mm};
use figsmith_export::{
    ArtboardMm, ExportError, Exporter, RasterOptions, RasterTarget, SvgExportOptions,
};

fn exporter() -> Exporter {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../assets/fonts");
    let mut tokens = BTreeMap::new();
    tokens.insert("palette-membrane".to_string(), "#2B6CB0".to_string());
    Exporter::new(FontBundle::from_dir(dir).unwrap()).with_tokens(tokens)
}

/// A 336 x 227 px (= 88.9 x 60.06 mm) figure exercising CSS classes, tokens, foreignObject,
/// non-scaling-stroke and text.
const FIG: &str = r##"<svg xmlns="http://www.w3.org/2000/svg" width="336" height="227" viewBox="0 0 336 227">
  <style>
    :root { --ink-primary: #1A1A1A; }
    .membrane { fill: var(--palette-membrane); fill-opacity: 0.85; }
    .label { font-family: Arial, sans-serif; font-size: 14px; fill: var(--ink-primary); }
  </style>
  <rect x="0" y="0" width="336" height="227" fill="#FFFFFF"/>
  <rect x="0" y="0" width="168" height="113" fill="#D62728"/>
  <g id="panel-a">
    <ellipse class="membrane" cx="250" cy="60" rx="60" ry="40"/>
    <path d="M10 200 L 320 200" stroke="var(--missing-token, #333333)" stroke-width="2" vector-effect="non-scaling-stroke"/>
    <text class="label" x="20" y="150" font-weight="bold">a</text>
    <text class="label" x="40" y="150">Hepatocyte IC₅₀ α→β</text>
  </g>
  <foreignObject x="0" y="0" width="50" height="50"><div xmlns="http://www.w3.org/1999/xhtml">html</div></foreignObject>
</svg>"##;

/// Plain figure with the given intrinsic aspect (w x h px) and a red top-left quadrant.
fn rect_svg(w: u32, h: u32) -> String {
    format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="#FFFFFF"/><rect width="{}" height="{}" fill="#D62728"/><text x="10" y="{}" font-family="Arial" font-size="24">Graphical abstract</text></svg>"##,
        w / 2,
        h / 2,
        h - 20
    )
}

fn ledger() -> PdfMetadata {
    PdfMetadata {
        title: Some("Figure 1".into()),
        attribution: vec![AttributionEntry {
            asset_id: "bioicons/hepatocyte".into(),
            title: "Hepatocyte".into(),
            author: "Jane Doe".into(),
            license_spdx: "CC-BY-4.0".into(),
            source_url: Some("https://bioicons.com".into()),
            modifications: vec!["recolored to theme".into()],
        }],
        ..PdfMetadata::default()
    }
}

// ---------------------------------------------------------------- presets

#[test]
fn r18_locked_preset_values() {
    assert_eq!(journals::by_id("science-1col").unwrap().width_mm, 57.0);
    assert_eq!(
        journals::by_id("science-compact-1col").unwrap().width_mm,
        55.0
    );
    assert_eq!(
        journals::by_id("cell-graphical-abstract")
            .unwrap()
            .canvas_px,
        Some((1200, 1200))
    );
    assert_eq!(
        journals::by_id("elsevier-graphical-abstract")
            .unwrap()
            .canvas_px,
        Some((1328, 531))
    );
}

#[test]
fn every_requested_preset_id_resolves_with_dossier_widths() {
    let expected: &[(&str, f64)] = &[
        ("nature-1col", 89.0),
        ("nature-2col", 183.0),
        ("science-1col", 57.0),
        ("science-compact-1col", 55.0),
        ("science-2col", 121.0),
        ("science-3col", 184.0),
        ("cell-1col", 85.0),
        ("cell-2col", 174.0),
        ("pnas", 87.0),
        ("elife", 90.0),
        ("plos-pace", 132.1),
        ("nih-r01", 190.5),
        ("biorxiv", 89.0),
        ("poster-48x36", 1219.2),
    ];
    for (id, w) in expected {
        let s = journals::by_id(id).unwrap_or_else(|| panic!("missing preset {id}"));
        assert!((s.width_mm - w).abs() < 1e-9, "{id}: {} != {w}", s.width_mm);
    }
    assert!(journals::by_id("cell-graphical-abstract").is_some());
    assert!(journals::by_id("elsevier-graphical-abstract").is_some());
    assert!(journals::by_id("no-such-journal").is_none());
    // ids unique
    let all = journals::all();
    let mut ids: Vec<_> = all.iter().map(|s| s.id).collect();
    ids.sort();
    ids.dedup();
    assert_eq!(ids.len(), all.len());
}

#[test]
fn panel_label_casing_and_font_ranges() {
    let nature = journals::by_id("nature-2col").unwrap();
    assert_eq!(nature.panel_label.case, LabelCase::Lower);
    assert_eq!(
        (0..3).map(|i| nature.panel_label(i)).collect::<Vec<_>>(),
        ["a", "b", "c"]
    );
    assert_eq!(nature.font_pt, (5.0, 7.0));
    assert!(nature.editable_text_required);
    let cell = journals::by_id("cell-2col").unwrap();
    assert_eq!(
        (0..3).map(|i| cell.panel_label(i)).collect::<Vec<_>>(),
        ["A", "B", "C"]
    );
    assert_eq!(cell.panel_label.size_pt, (12.0, 12.0));
    assert_eq!(cell.panel_label(26), "AA");
    let plos = journals::by_id("plos-pace").unwrap();
    let rules = plos.tiff_rules.unwrap();
    assert_eq!(
        (rules.dpi_min, rules.dpi_max, rules.max_bytes),
        (300, 600, 10_000_000)
    );
    assert!(plos.dpi_allowed(600) && !plos.dpi_allowed(601) && !plos.dpi_allowed(299));
}

// ---------------------------------------------------------------- SVG

#[test]
fn clean_svg_flattens_tokens_and_strips_editor_hazards() {
    let ex = exporter();
    let out = ex
        .export_svg(
            FIG,
            &SvgExportOptions {
                width_mm: 89.0,
                height_mm: 60.0,
                bleed_mm: 0.0,
                outline_text: false,
                metadata: ledger(),
            },
        )
        .unwrap();
    assert!(
        out.contains(r#"width="89.000mm" height="60.000mm" viewBox="0 0 89.000 60.000""#),
        "{}",
        &out[..300]
    );
    for bad in [
        "<foreignObject",
        "<style",
        "class=",
        "var(",
        "vector-effect",
        "non-scaling-stroke",
    ] {
        assert!(!out.contains(bad), "clean SVG still contains {bad}");
    }
    let lower = out.to_ascii_lowercase();
    assert!(
        lower.contains("#2b6cb0"),
        "token --palette-membrane not flattened to explicit colour"
    );
    assert!(lower.contains("#333333"), "var() fallback not applied");
    assert!(
        lower.contains("#1a1a1a"),
        ":root declared token not applied"
    );
    assert!(out.contains("<text"), "editable text expected");
    assert!(out.contains("<metadata"));
    assert!(out.contains("https://spdx.org/licenses/CC-BY-4.0.html"));
    assert!(out.contains("Jane Doe"));
    assert!(out.contains("recolored to theme"));

    // Round trip: re-parse; physical size must be 89 x 60 mm (usvg: 1 mm = 96/25.4 px).
    let tree = ex.fonts().parse_svg(&out).unwrap();
    let px_per_mm = 96.0 / 25.4;
    assert!((tree.size().width() as f64 - 89.0 * px_per_mm).abs() < 0.01);
    assert!((tree.size().height() as f64 - 60.0 * px_per_mm).abs() < 0.01);
    // and must render identically-sized via resvg
    let png = raster::png_from_tree(
        &tree,
        &RasterOptions::new(
            ArtboardMm {
                width_mm: 89.0,
                height_mm: 60.0,
            },
            RasterTarget::Dpi(150),
        ),
    )
    .unwrap();
    assert_eq!(
        (png.width_px, png.height_px),
        (px_from_mm(89.0, 150), px_from_mm(60.0, 150))
    );
}

#[test]
fn clean_svg_outline_mode_has_no_text_elements() {
    let out = exporter()
        .export_svg(
            FIG,
            &SvgExportOptions {
                width_mm: 89.0,
                height_mm: 60.0,
                bleed_mm: 0.0,
                outline_text: true,
                metadata: PdfMetadata::default(),
            },
        )
        .unwrap();
    assert!(
        !out.contains("<text"),
        "outline_text must convert glyphs to paths"
    );
    assert!(out.matches("<path").count() > 5);
}

#[test]
fn unresolved_token_without_fallback_is_an_error() {
    let svg = r#"<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10" fill="var(--nope)"/></svg>"#;
    let err = exporter()
        .export_svg(
            svg,
            &SvgExportOptions {
                width_mm: 10.0,
                height_mm: 10.0,
                bleed_mm: 0.0,
                outline_text: false,
                metadata: PdfMetadata::default(),
            },
        )
        .unwrap_err();
    assert!(matches!(err, ExportError::UnresolvedToken(t) if t == "--nope"));
}

// ---------------------------------------------------------------- PDF

#[test]
fn pdf_via_exporter_uses_preset_physical_size() {
    let preset = journals::by_id("nature-2col").unwrap();
    let ex = exporter();
    // Height follows the figure's own aspect at the 183 mm column width: 183 * 227/336.
    let art = ex.artboard_for_figure(&preset, FIG).unwrap();
    let expected_h = 183.0 * 227.0 / 336.0;
    assert!((art.height_mm - expected_h).abs() < 1e-6);
    let opts = Exporter::pdf_options_for(&preset, art.height_mm, ledger()).unwrap();
    let pdf = ex.export_pdf(FIG, &opts).unwrap();
    assert!(pdf.starts_with(b"%PDF-"));
    let s = String::from_utf8_lossy(&pdf);
    let i = s.find("/MediaBox").unwrap();
    let nums: Vec<f64> = s[i..]
        .split(['[', ']'])
        .nth(1)
        .unwrap()
        .split_whitespace()
        .map(|t| t.parse().unwrap())
        .collect();
    assert!((nums[2] - mm_to_pt(183.0)).abs() < 0.01, "{nums:?}");
    assert!((nums[3] - mm_to_pt(expected_h)).abs() < 0.01, "{nums:?}");
    assert!(s.contains("journal-preset:nature-2col"));
}

// ---------------------------------------------------------------- TIFF

struct Ifd {
    entries: HashMap<u16, (u16, u32, u32)>, // tag -> (type, count, value_or_offset)
}

fn parse_tiff_ifd(b: &[u8]) -> Ifd {
    assert_eq!(&b[0..4], b"II*\0", "little-endian classic TIFF header");
    let rd16 = |o: usize| u16::from_le_bytes([b[o], b[o + 1]]);
    let rd32 = |o: usize| u32::from_le_bytes([b[o], b[o + 1], b[o + 2], b[o + 3]]);
    let ifd = rd32(4) as usize;
    let n = rd16(ifd) as usize;
    let mut entries = HashMap::new();
    for i in 0..n {
        let e = ifd + 2 + i * 12;
        let tag = rd16(e);
        let ty = rd16(e + 2);
        let count = rd32(e + 4);
        let val = if ty == 3 && count == 1 {
            rd16(e + 8) as u32
        } else {
            rd32(e + 8)
        };
        entries.insert(tag, (ty, count, val));
    }
    let next = rd32(ifd + 2 + n * 12);
    assert_eq!(next, 0, "single page TIFF (no further IFDs)");
    Ifd { entries }
}

fn small_artboard() -> ArtboardMm {
    ArtboardMm {
        width_mm: 88.9,
        height_mm: 60.06,
    }
}

#[test]
fn plos_tiff_is_flat_rgb8_lzw_predictor2_with_dpi_and_icc() {
    let out = exporter()
        .export_tiff(
            FIG,
            &RasterOptions::new(small_artboard(), RasterTarget::Dpi(300)),
        )
        .unwrap();
    let b = &out.bytes;
    let ifd = parse_tiff_ifd(b);
    let get = |t: u16| {
        ifd.entries
            .get(&t)
            .copied()
            .unwrap_or_else(|| panic!("tag {t} missing"))
    };
    assert_eq!(get(256).2, px_from_mm(88.9, 300), "ImageWidth");
    assert_eq!(get(257).2, px_from_mm(60.06, 300), "ImageLength");
    assert_eq!(get(259).2, 5, "Compression = LZW");
    assert_eq!(get(317).2, 2, "Predictor = horizontal differencing");
    assert_eq!(get(277).2, 3, "SamplesPerPixel = 3 (RGB, no alpha)");
    assert_eq!(get(262).2, 2, "PhotometricInterpretation = RGB");
    assert!(
        !ifd.entries.contains_key(&338),
        "ExtraSamples (alpha) must be absent"
    );
    assert_eq!(get(296).2, 2, "ResolutionUnit = inch");
    // BitsPerSample: 3 SHORTs -> offset to [8, 8, 8]
    let (_, bps_count, bps_off) = get(258);
    assert_eq!(bps_count, 3);
    let o = bps_off as usize;
    assert_eq!(&b[o..o + 6], &[8, 0, 8, 0, 8, 0]);
    for tag in [282u16, 283] {
        let (ty, _, off) = get(tag);
        assert_eq!(ty, 5, "RATIONAL");
        let o = off as usize;
        let n = u32::from_le_bytes(b[o..o + 4].try_into().unwrap());
        let d = u32::from_le_bytes(b[o + 4..o + 8].try_into().unwrap());
        assert_eq!(n as f64 / d as f64, 300.0, "X/YResolution = 300 dpi");
    }
    let (icc_ty, icc_len, icc_off) = get(34675);
    assert_eq!(icc_ty, 7, "ICC tag must be UNDEFINED (7)");
    let o = icc_off as usize;
    assert_eq!(&b[o + 36..o + 40], b"acsp");
    assert_eq!(u32::from_be_bytes(b[o..o + 4].try_into().unwrap()), icc_len);

    // Decode and verify pixels survive LZW + predictor exactly.
    let mut dec = tiff::decoder::Decoder::new(std::io::Cursor::new(b.as_slice())).unwrap();
    assert_eq!(dec.colortype().unwrap(), tiff::ColorType::RGB(8));
    let img = match dec.read_image().unwrap() {
        tiff::decoder::DecodingResult::U8(v) => v,
        _ => panic!("expected 8-bit"),
    };
    let w = out.width_px as usize;
    let px = |x: usize, y: usize| &img[(y * w + x) * 3..(y * w + x) * 3 + 3];
    assert_eq!(px(5, 5), &[0xD6, 0x27, 0x28], "red panel pixel");
    assert_eq!(
        px(w - 3, out.height_px as usize - 3),
        &[255, 255, 255],
        "white background"
    );
}

#[test]
fn graphical_abstract_presets_are_exact_pixels() {
    let ex = exporter();
    for (id, w, h) in [
        ("cell-graphical-abstract", 1200, 1200),
        ("elsevier-graphical-abstract", 1328, 531),
    ] {
        let p = journals::by_id(id).unwrap();
        let opts = RasterOptions::new(
            Exporter::artboard_for(&p, 0.0).unwrap(),
            Exporter::raster_target_for(&p, 300),
        );
        let png = ex.export_png(&rect_svg(w, h), &opts).unwrap();
        assert_eq!((png.width_px, png.height_px), (w, h), "{id}");
        let d = png::Decoder::new(std::io::Cursor::new(png.bytes.clone()))
            .read_info()
            .unwrap();
        assert_eq!((d.info().width, d.info().height), (w, h), "{id} decoded");
    }
}

#[test]
fn ram_guard_rejects_poster_at_600_dpi_before_allocating() {
    let p = journals::by_id("poster-48x36").unwrap();
    let opts = RasterOptions::new(
        Exporter::artboard_for(&p, 914.4).unwrap(),
        RasterTarget::Dpi(600),
    );
    match exporter().export_tiff(&rect_svg(480, 360), &opts) {
        Err(ExportError::RasterTooLarge {
            width_px,
            height_px,
            bytes,
        }) => {
            assert_eq!((width_px, height_px), (28_800, 21_600));
            assert!(bytes > 1 << 30);
        }
        other => panic!("expected RasterTooLarge, got {other:?}"),
    }
}

#[test]
fn plos_step_down_600_450_300_is_deterministic() {
    let ex = exporter();
    let tree = ex.parse(FIG).unwrap();
    let a = small_artboard();
    let sizes: Vec<u64> = PLOS_DPI_LADDER
        .iter()
        .map(|&d| {
            raster::tiff_from_tree(
                &tree,
                &RasterOptions::new(a, RasterTarget::Dpi(d)),
                "FigSmith PLOS-PACE figure",
            )
            .unwrap()
            .bytes
            .len() as u64
        })
        .collect();
    assert!(sizes[0] > sizes[1] && sizes[1] > sizes[2], "{sizes:?}");

    // Real cap: tiny figure fits at 600 DPI on the first rung.
    let r = ex.export_plos_tiff(FIG, a, PLOS_MAX_TIFF_BYTES).unwrap();
    assert_eq!(r.output.dpi, 600);
    assert_eq!(r.attempts.len(), 1);

    // Cap between the 450 and 600 sizes -> steps down exactly once.
    let r = ex.export_plos_tiff(FIG, a, sizes[1]).unwrap();
    assert_eq!(r.output.dpi, 450);
    assert_eq!(r.attempts, vec![(600, sizes[0]), (450, sizes[1])]);

    // Cap below the 300 size -> error listing all three attempts, never lossy fallback.
    match ex.export_plos_tiff(FIG, a, sizes[2] - 1) {
        Err(ExportError::TiffTooLarge { attempts, .. }) => {
            assert_eq!(
                attempts.iter().map(|x| x.0).collect::<Vec<_>>(),
                vec![600, 450, 300]
            )
        }
        other => panic!("expected TiffTooLarge, got {other:?}"),
    }

    // DPI outside PACE window is refused.
    let err = raster::plos_tiff_step_down(&tree, a, &[1200], u64::MAX, "").unwrap_err();
    assert!(matches!(err, ExportError::DpiOutOfRange { dpi: 1200, .. }));
}

// ---------------------------------------------------------------- PNG

fn png_chunks(b: &[u8]) -> Vec<([u8; 4], Vec<u8>)> {
    assert_eq!(&b[..8], b"\x89PNG\r\n\x1a\n");
    let mut i = 8;
    let mut out = Vec::new();
    while i + 8 <= b.len() {
        let len = u32::from_be_bytes(b[i..i + 4].try_into().unwrap()) as usize;
        let ty: [u8; 4] = b[i + 4..i + 8].try_into().unwrap();
        out.push((ty, b[i + 8..i + 8 + len].to_vec()));
        i += 12 + len;
    }
    out
}

#[test]
fn png_has_phys_dpi_and_srgb_chunks() {
    let ex = exporter();
    for dpi in [300u32, 600] {
        let out = ex
            .export_png(
                FIG,
                &RasterOptions::new(small_artboard(), RasterTarget::Dpi(dpi)),
            )
            .unwrap();
        let chunks = png_chunks(&out.bytes);
        let ihdr = &chunks[0];
        assert_eq!(&ihdr.0, b"IHDR");
        assert_eq!(ihdr.1[8], 8, "bit depth");
        assert_eq!(ihdr.1[9], 2, "colour type RGB (opaque)");
        let phys = chunks.iter().find(|c| &c.0 == b"pHYs").expect("pHYs chunk");
        let x = u32::from_be_bytes(phys.1[0..4].try_into().unwrap());
        let y = u32::from_be_bytes(phys.1[4..8].try_into().unwrap());
        assert_eq!((x, y, phys.1[8]), (dpi_to_ppm(dpi), dpi_to_ppm(dpi), 1));
        assert!(chunks.iter().any(|c| &c.0 == b"sRGB"), "sRGB chunk");
    }
    assert_eq!(dpi_to_ppm(300), 11811);
    assert_eq!(dpi_to_ppm(600), 23622);

    let mut opts = RasterOptions::new(small_artboard(), RasterTarget::Dpi(150));
    opts.transparent = true;
    let out = ex.export_png(FIG, &opts).unwrap();
    assert_eq!(
        png_chunks(&out.bytes)[0].1[9],
        6,
        "colour type RGBA when transparent"
    );
}

#[test]
fn raster_outputs_are_byte_deterministic() {
    let ex = exporter();
    let o = RasterOptions::new(small_artboard(), RasterTarget::Dpi(300));
    assert_eq!(
        ex.export_tiff(FIG, &o).unwrap(),
        ex.export_tiff(FIG, &o).unwrap()
    );
    assert_eq!(
        ex.export_png(FIG, &o).unwrap(),
        ex.export_png(FIG, &o).unwrap()
    );
}

// ---------------------------------------------------------------- no silent distortion

#[test]
fn aspect_mismatch_and_over_height_are_errors_not_silent_distortion() {
    let ex = exporter();
    // 336x227 figure onto a square page would stretch it.
    let opts = figsmith_export::figsmith_pdf::PdfOptions {
        width_mm: 89.0,
        height_mm: 89.0,
        ..Default::default()
    };
    assert!(matches!(
        ex.export_pdf(FIG, &opts),
        Err(ExportError::AspectMismatch { .. })
    ));
    let sq = RasterOptions::new(
        ArtboardMm {
            width_mm: 50.0,
            height_mm: 50.0,
        },
        RasterTarget::Dpi(300),
    );
    assert!(matches!(
        ex.export_png(FIG, &sq),
        Err(ExportError::AspectMismatch { .. })
    ));
    let p = journals::by_id("cell-graphical-abstract").unwrap();
    let ga = RasterOptions::new(
        Exporter::artboard_for(&p, 0.0).unwrap(),
        Exporter::raster_target_for(&p, 300),
    );
    assert!(matches!(
        ex.export_tiff(FIG, &ga),
        Err(ExportError::AspectMismatch { .. })
    ));
    // Nature allows 247 mm; 300 mm is refused, never clamped.
    let nature = journals::by_id("nature-1col").unwrap();
    match Exporter::artboard_for(&nature, 300.0) {
        Err(ExportError::HeightExceeded {
            height_mm,
            max_height_mm,
            ..
        }) => {
            assert_eq!((height_mm, max_height_mm), (300.0, 247.0))
        }
        other => panic!("expected HeightExceeded, got {other:?}"),
    }
    // A very tall figure at column width also exceeds the maximum.
    assert!(matches!(
        ex.artboard_for_figure(&nature, &rect_svg(100, 400)),
        Err(ExportError::HeightExceeded { .. })
    ));
}

/// Clean SVG must be idempotent and render like its source. `clean1` has an mm width and a
/// mm viewBox (non-identity root transform), so re-exporting it exercises that path.
#[test]
fn clean_svg_round_trip_is_visually_idempotent() {
    let ex = exporter();
    let (w, h) = (336.0 * 25.4 / 96.0, 227.0 * 25.4 / 96.0); // 88.9 x 60.06 mm, true size
    let o = SvgExportOptions {
        width_mm: w,
        height_mm: h,
        bleed_mm: 0.0,
        outline_text: true,
        metadata: PdfMetadata::default(),
    };
    // `vector-effect="non-scaling-stroke"` is intentionally baked into a normal stroke by the
    // exporter (editors mishandle it), so the visual comparison uses a source without it.
    let src = FIG.replace(r#" vector-effect="non-scaling-stroke""#, "");
    let clean1 = ex.export_svg(&src, &o).unwrap();
    let clean2 = ex.export_svg(&clean1, &o).unwrap();
    let render = |svg: &str| {
        let tree = ex.parse(svg).unwrap();
        let p = raster::render_pixmap(&tree, px_from_mm(w, 150), px_from_mm(h, 150)).unwrap();
        raster::flatten_rgb8(&p, [255, 255, 255])
    };
    let (r0, r1, r2) = (render(&src), render(&clean1), render(&clean2));
    assert_eq!(r0.len(), r1.len());
    // Edge anti-aliasing may shift on a handful of pixels (glyph outlines are baked to paths
    // at 8-digit precision and re-composed with the mm root matrix), so require: <= 0.05% of
    // pixels differ by more than 2/255, and mean absolute error < 0.05/255.
    let stats = |a: &[u8], b: &[u8]| {
        let px = a.len() / 3;
        let off = a
            .chunks(3)
            .zip(b.chunks(3))
            .filter(|(p, q)| p.iter().zip(q.iter()).any(|(x, y)| x.abs_diff(*y) > 2))
            .count();
        let mae = a
            .iter()
            .zip(b)
            .map(|(x, y)| x.abs_diff(*y) as f64)
            .sum::<f64>()
            / a.len() as f64;
        (off as f64 / px as f64, mae)
    };
    for (name, a, b) in [
        ("source vs clean1", &r0, &r1),
        ("clean1 vs clean2", &r1, &r2),
    ] {
        let (frac, mae) = stats(a, b);
        assert!(frac <= 0.0005, "{name}: {:.4}% pixels differ", frac * 100.0);
        assert!(mae < 0.05, "{name}: mean abs error {mae}");
    }
    let wpx = px_from_mm(w, 150) as usize;
    let at = |v: &[u8], x: usize, y: usize| v[(y * wpx + x) * 3..(y * wpx + x) * 3 + 3].to_vec();
    assert_eq!(
        at(&r2, 10, 10),
        vec![0xD6, 0x27, 0x28],
        "red panel survives two round trips"
    );
}
