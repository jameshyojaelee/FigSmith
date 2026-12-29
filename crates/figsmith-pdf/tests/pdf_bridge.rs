//! Integration tests for the usvg 0.51 -> krilla 0.8.2 PDF bridge.

use std::io::Read;
use std::path::PathBuf;

use figsmith_pdf::{
    mm_to_pt, svg_str_to_pdf, AttributionEntry, FontBundle, PdfBridgeError, PdfMetadata, PdfOptions,
};

fn fonts() -> FontBundle {
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../assets/fonts");
    FontBundle::from_dir(dir).expect("bundled Arimo + STIX Two Math fonts")
}

/// Every `stream ... endstream` body, zlib-inflated when it is Flate-compressed.
fn streams(pdf: &[u8]) -> Vec<Vec<u8>> {
    let mut out = Vec::new();
    let mut i = 0;
    while let Some(pos) = find(&pdf[i..], b"stream") {
        let start_kw = i + pos;
        // skip "endstream"
        if start_kw >= 3 && &pdf[start_kw - 3..start_kw] == b"end" {
            i = start_kw + 6;
            continue;
        }
        let mut s = start_kw + 6;
        if pdf.get(s) == Some(&b'\r') {
            s += 1;
        }
        if pdf.get(s) == Some(&b'\n') {
            s += 1;
        }
        let Some(end_rel) = find(&pdf[s..], b"endstream") else {
            break;
        };
        let body = &pdf[s..s + end_rel];
        let mut dec = Vec::new();
        if flate2::read::ZlibDecoder::new(body)
            .read_to_end(&mut dec)
            .is_ok()
            && !dec.is_empty()
        {
            out.push(dec);
        } else {
            out.push(body.to_vec());
        }
        i = s + end_rel + 9;
    }
    out
}

fn find(hay: &[u8], needle: &[u8]) -> Option<usize> {
    hay.windows(needle.len()).position(|w| w == needle)
}

/// Substring search that tolerates pdf-writer's compact `/Key/Value` vs `/Key /Value` spacing.
fn contains(hay: &[u8], needle: &str) -> bool {
    let compact = needle.replace(" /", "/");
    find(hay, needle.as_bytes()).is_some() || find(hay, compact.as_bytes()).is_some()
}

fn all_text(pdf: &[u8]) -> Vec<u8> {
    let mut v = pdf.to_vec();
    for s in streams(pdf) {
        v.extend_from_slice(b"\n");
        v.extend_from_slice(&s);
    }
    v
}

fn page_box(pdf: &[u8], key: &str) -> Option<[f64; 4]> {
    let s = String::from_utf8_lossy(pdf);
    let i = s.find(key)?;
    let rest = &s[i + key.len()..];
    let open = rest.find('[')?;
    let close = rest.find(']')?;
    let nums: Vec<f64> = rest[open + 1..close]
        .split_whitespace()
        .map(|t| t.parse().ok())
        .collect::<Option<Vec<_>>>()?;
    (nums.len() == 4).then(|| [nums[0], nums[1], nums[2], nums[3]])
}

fn media_box(pdf: &[u8]) -> [f64; 4] {
    page_box(pdf, "/MediaBox").expect("MediaBox present")
}

/// Collect every Unicode scalar mapped by every `/ToUnicode` CMap (bfchar + bfrange).
fn to_unicode_chars(pdf: &[u8]) -> String {
    let mut chars = String::new();
    for s in streams(pdf) {
        let text = String::from_utf8_lossy(&s);
        if !text.contains("begincmap") {
            continue;
        }
        let hexes: Vec<&str> = text
            .split(['<', '>'])
            .enumerate()
            .filter(|(i, _)| i % 2 == 1)
            .map(|(_, h)| h)
            .collect();
        for h in hexes {
            // destination strings are UTF-16BE; source codes are 4 hex digits too, harmless.
            let units: Vec<u16> = (0..h.len() / 4)
                .filter_map(|k| u16::from_str_radix(&h[k * 4..k * 4 + 4], 16).ok())
                .collect();
            for c in char::decode_utf16(units).flatten() {
                chars.push(c);
            }
        }
    }
    chars
}

const TEXT_SVG: &str = r##"<svg xmlns="http://www.w3.org/2000/svg" width="336" height="227" viewBox="0 0 336 227">
  <rect x="0" y="0" width="336" height="227" fill="#ffffff"/>
  <text x="20" y="60" font-family="Arial, sans-serif" font-size="24" fill="#1a1a1a">FigSmith</text>
  <text x="20" y="120" font-family="Helvetica" font-weight="bold" font-size="20" fill="#2B6CB0">IC50 α→β ⇌</text>
</svg>"##;

#[test]
fn pdf_magic_version_and_eof() {
    let pdf = svg_str_to_pdf(TEXT_SVG, &fonts(), &PdfOptions::default()).unwrap();
    assert!(pdf.starts_with(b"%PDF-1."), "missing %PDF- magic");
    let minor = pdf[7] - b'0';
    assert!(minor >= 4, "PDF version must be >= 1.4, got 1.{minor}");
    let tail = String::from_utf8_lossy(&pdf[pdf.len().saturating_sub(16)..]).to_string();
    assert!(tail.contains("%%EOF"), "missing %%EOF trailer: {tail:?}");
}

#[test]
fn media_box_matches_physical_millimetres() {
    for (w, h) in [(89.0, 60.0), (183.0, 247.0), (57.0, 40.0)] {
        let opts = PdfOptions {
            width_mm: w,
            height_mm: h,
            ..PdfOptions::default()
        };
        let pdf = svg_str_to_pdf(TEXT_SVG, &fonts(), &opts).unwrap();
        let mb = media_box(&pdf);
        assert_eq!((mb[0], mb[1]), (0.0, 0.0));
        assert!(
            (mb[2] - mm_to_pt(w)).abs() < 0.01,
            "width {} vs {}",
            mb[2],
            mm_to_pt(w)
        );
        assert!(
            (mb[3] - mm_to_pt(h)).abs() < 0.01,
            "height {} vs {}",
            mb[3],
            mm_to_pt(h)
        );
    }
    // Independent check of the constant: 89 mm = 3.50394 in = 252.283 pt.
    assert!((mm_to_pt(89.0) - 252.2835).abs() < 1e-3);
}

#[test]
fn editable_type42_text_is_embedded_and_extractable() {
    let pdf = svg_str_to_pdf(TEXT_SVG, &fonts(), &PdfOptions::default()).unwrap();
    if let Ok(path) = std::env::var("FIGSMITH_DUMP_TEXT_PDF") {
        std::fs::write(path, &pdf).unwrap();
    }
    let all = all_text(&pdf);
    assert!(
        contains(&all, "/FontFile2"),
        "TrueType (Type 42) font program not embedded"
    );
    assert!(
        contains(&all, "/CIDFontType2"),
        "expected CIDFontType2 descendant font"
    );
    assert!(contains(&all, "/ToUnicode"), "missing /ToUnicode CMap");
    assert!(
        contains(&all, "Arimo"),
        "Arial/Helvetica must resolve to bundled Arimo"
    );
    assert!(
        contains(&all, "STIXTwoMath"),
        "⇌ (absent from Arimo) must fall back to STIX Two Math"
    );
    assert!(
        contains(&all, "Arimo-Bold"),
        "font-weight=bold must select Arimo-Bold"
    );
    let content_has_text_ops = streams(&pdf).iter().any(|s| {
        let t = String::from_utf8_lossy(s);
        t.contains("BT") && (t.contains("Tj") || t.contains("TJ")) && t.contains("Tf")
    });
    assert!(
        content_has_text_ops,
        "no BT/Tf/Tj text operators in content streams"
    );

    let mapped = to_unicode_chars(&pdf);
    for c in "FigSmithIC50α→β⇌".chars() {
        assert!(
            mapped.contains(c),
            "ToUnicode does not map {c:?}; mapped = {mapped:?}"
        );
    }
}

#[test]
fn outline_text_toggle_removes_fonts() {
    let opts = PdfOptions {
        outline_text: true,
        ..PdfOptions::default()
    };
    let pdf = svg_str_to_pdf(TEXT_SVG, &fonts(), &opts).unwrap();
    let all = all_text(&pdf);
    assert!(
        !contains(&all, "/FontFile"),
        "outlined PDF must not embed font programs"
    );
    let has_bt = streams(&pdf).iter().any(|s| {
        String::from_utf8_lossy(s)
            .split_whitespace()
            .any(|t| t == "BT")
    });
    assert!(!has_bt, "outlined PDF must not contain BT text objects");
    // but glyph geometry is still drawn as path fills
    assert!(streams(&pdf).iter().any(|s| {
        let t = String::from_utf8_lossy(s);
        t.contains(" c\n") || t.contains(" c ") || t.ends_with(" c")
    }));
}

#[test]
fn output_is_byte_deterministic() {
    let f = fonts();
    let opts = PdfOptions {
        metadata: PdfMetadata {
            title: Some("Figure 1".into()),
            ..PdfMetadata::default()
        },
        ..PdfOptions::default()
    };
    let a = svg_str_to_pdf(TEXT_SVG, &f, &opts).unwrap();
    let b = svg_str_to_pdf(TEXT_SVG, &f, &opts).unwrap();
    assert_eq!(a, b, "identical input must yield identical bytes");
}

#[test]
fn xmp_metadata_and_attribution_ledger() {
    let opts = PdfOptions {
        metadata: PdfMetadata {
            title: Some("Hepatocyte LNP uptake".into()),
            journal_preset: Some("nature-2col".into()),
            attribution: vec![
                AttributionEntry {
                    asset_id: "bioicons/hepatocyte".into(),
                    title: "Hepatocyte".into(),
                    author: "Jane Doe".into(),
                    license_spdx: "CC-BY-4.0".into(),
                    source_url: Some("https://bioicons.com".into()),
                    modifications: vec!["recolored".into()],
                },
                AttributionEntry {
                    asset_id: "healthicons/syringe".into(),
                    title: "Syringe".into(),
                    author: "Health Icons".into(),
                    license_spdx: "CC0-1.0".into(),
                    source_url: None,
                    modifications: vec![],
                },
            ],
            ..PdfMetadata::default()
        },
        ..PdfOptions::default()
    };
    let pdf = svg_str_to_pdf(TEXT_SVG, &fonts(), &opts).unwrap();
    let all = all_text(&pdf);
    assert!(contains(&all, "<x:xmpmeta"), "XMP packet missing");
    assert!(contains(&all, "FigSmith"), "creator FigSmith missing");
    assert!(contains(&all, "Hepatocyte LNP uptake"), "title missing");
    assert!(contains(&all, "SPDX:CC-BY-4.0"));
    assert!(contains(&all, "SPDX:CC0-1.0"));
    assert!(contains(&all, "journal-preset:nature-2col"));
    assert!(
        contains(&all, "Jane Doe"),
        "credit line missing from description"
    );
    assert!(
        contains(&all, "figsmith-attribution.json"),
        "ledger file not embedded"
    );
}

fn base64(data: &[u8]) -> String {
    const T: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut s = String::new();
    for c in data.chunks(3) {
        let b = [c[0], *c.get(1).unwrap_or(&0), *c.get(2).unwrap_or(&0)];
        let n = (b[0] as u32) << 16 | (b[1] as u32) << 8 | b[2] as u32;
        s.push(T[(n >> 18) as usize & 63] as char);
        s.push(T[(n >> 12) as usize & 63] as char);
        s.push(if c.len() > 1 {
            T[(n >> 6) as usize & 63] as char
        } else {
            '='
        });
        s.push(if c.len() > 2 {
            T[n as usize & 63] as char
        } else {
            '='
        });
    }
    s
}

fn tiny_png() -> Vec<u8> {
    let mut out = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut out, 4, 4);
        enc.set_color(png::ColorType::Rgb);
        enc.set_depth(png::BitDepth::Eight);
        let mut w = enc.write_header().unwrap();
        let px: Vec<u8> = (0..16).flat_map(|i| [i * 16, 255 - i * 16, 128]).collect();
        w.write_image_data(&px).unwrap();
    }
    out
}

#[test]
fn vector_features_gradients_clips_masks_dashes_images() {
    let svg = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="400" height="300" viewBox="0 0 400 300">
  <defs>
    <linearGradient id="lg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#d62728"/><stop offset="1" stop-color="#1f77b4"/></linearGradient>
    <radialGradient id="rg" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#2ca02c" stop-opacity="0.4"/></radialGradient>
    <clipPath id="cp"><circle cx="300" cy="80" r="50"/></clipPath>
    <mask id="m"><rect x="0" y="200" width="200" height="100" fill="#ffffff" opacity="0.5"/></mask>
    <filter id="blur"><feGaussianBlur stdDeviation="3"/></filter>
  </defs>
  <rect x="10" y="10" width="200" height="80" fill="url(#lg)"/>
  <ellipse cx="300" cy="80" rx="80" ry="60" fill="url(#rg)" clip-path="url(#cp)"/>
  <path d="M10 150 C 60 100, 140 200, 200 150" fill="none" stroke="#333" stroke-width="3" stroke-dasharray="6 3" stroke-linecap="round" stroke-linejoin="bevel"/>
  <g opacity="0.6"><rect x="220" y="140" width="80" height="40" fill="#ff7f0e"/></g>
  <rect x="0" y="200" width="200" height="100" fill="#9467bd" mask="url(#m)"/>
  <image x="250" y="200" width="80" height="80" xlink:href="data:image/png;base64,{}"/>
  <circle cx="360" cy="250" r="20" fill="#17becf" filter="url(#blur)"/>
</svg>"##,
        base64(&tiny_png())
    );
    let tree = fonts().parse_svg(&svg).unwrap();
    fn has_image(g: &usvg::Group) -> bool {
        g.children().iter().any(|n| match n {
            usvg::Node::Image(_) => true,
            usvg::Node::Group(g) => has_image(g),
            _ => false,
        })
    }
    let has_image = has_image(tree.root());
    assert!(has_image, "data: PNG image must be parsed");
    let pdf = svg_str_to_pdf(&svg, &fonts(), &PdfOptions::default()).unwrap();
    let all = all_text(&pdf);
    if let Ok(path) = std::env::var("FIGSMITH_DUMP_PDF") {
        std::fs::write(path, &pdf).unwrap();
    }
    assert!(
        contains(&all, "/ShadingType 2"),
        "linear gradient (axial shading) missing"
    );
    assert!(
        contains(&all, "/ShadingType 3"),
        "radial gradient shading missing"
    );
    assert!(contains(&all, "/SMask"), "mask / opacity soft mask missing");
    assert!(
        contains(&all, "/Subtype /Image"),
        "embedded raster image missing"
    );
    assert!(
        contains(&all, "/FlateDecode"),
        "lossless Flate image/stream missing"
    );
    assert!(
        !contains(&pdf, "/DCTDecode"),
        "PNG input must never become JPEG"
    );
    let content = streams(&pdf)
        .into_iter()
        .map(|s| String::from_utf8_lossy(&s).into_owned())
        .collect::<Vec<_>>()
        .join("\n");
    // pdf-writer emits compact operators, e.g. `[6 3]0 d` and `W\nn`; normalise whitespace.
    let ops: String = content.split_whitespace().collect::<Vec<_>>().join(" ");
    assert!(
        ops.contains("[6 3]0 d") || ops.contains("[6 3] 0 d"),
        "dash pattern not preserved"
    );
    assert!(
        ops.contains(" W n") || ops.contains(" W* n"),
        "clip operator missing"
    );
    assert!(ops.contains(" c "), "cubic Bézier operator missing");
    assert!(ops.contains(" 1 J"), "round line cap missing");
    assert!(ops.contains(" 2 j"), "bevel line join missing");
}

#[test]
fn invalid_page_size_is_rejected() {
    let opts = PdfOptions {
        width_mm: 0.0,
        ..PdfOptions::default()
    };
    let err = svg_str_to_pdf(TEXT_SVG, &fonts(), &opts).unwrap_err();
    assert!(matches!(err, PdfBridgeError::InvalidPageSize { .. }));
}

#[test]
fn external_file_hrefs_are_never_read() {
    let svg = r#"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="10" height="10"><image width="10" height="10" xlink:href="/etc/hosts"/></svg>"#;
    let tree = fonts().parse_svg(svg).unwrap();
    assert!(
        !tree.root().has_children(),
        "file href must not be resolved"
    );
}

#[test]
fn font_bundle_rejects_non_font_bytes() {
    let err = FontBundle::from_faces([("bogus.ttf", b"not a font".to_vec())]).unwrap_err();
    assert!(matches!(err, PdfBridgeError::Font(_)));
    let f = fonts();
    assert!(f.has_family("Arimo"));
    assert!(f.has_family("STIX Two Math"));
    assert_eq!(f.faces().len(), 5, "4 Arimo styles + 1 STIX Two Math");
}

/// usvg 0.51 alone would re-shape a whole span with STIX once STIX covers all of it; the
/// bundle's pre-pass must keep Latin glyphs in Arimo and send only uncovered codepoints to STIX.
#[test]
fn math_fallback_is_per_codepoint_not_per_span() {
    let f = fonts();
    let svg = r#"<svg xmlns="http://www.w3.org/2000/svg" width="200" height="40"><text x="1" y="20" font-family="Helvetica" font-weight="bold">IC50 &#x21CC; K<tspan>&amp;⊣</tspan></text></svg>"#;
    let tree = f.parse_svg(svg).unwrap();
    let primary_len = |name: &str| {
        f.faces()
            .iter()
            .find(|x| x.file_name == name)
            .unwrap()
            .data
            .len()
    };
    let bold = primary_len("Arimo-Bold.ttf");
    let stix = primary_len("STIXTwoMath-Regular.ttf");
    let mut seen = Vec::new();
    fn walk(g: &usvg::Group, t: &usvg::Tree, out: &mut Vec<(String, usize)>) {
        for n in g.children() {
            match n {
                usvg::Node::Group(g) => walk(g, t, out),
                usvg::Node::Text(x) => {
                    for s in x.layouted() {
                        for gl in &s.positioned_glyphs {
                            out.push((gl.text.clone(), t.font(gl.font).unwrap().as_bytes().len()));
                        }
                    }
                }
                _ => {}
            }
        }
    }
    walk(tree.root(), &tree, &mut seen);
    for (text, len) in &seen {
        match text.as_str() {
            "⇌" | "⊣" => assert_eq!(*len, stix, "{text} must come from STIX Two Math"),
            " " => {}
            _ => assert_eq!(*len, bold, "{text} must stay in Arimo-Bold"),
        }
    }
    let chars: String = seen.iter().map(|x| x.0.as_str()).collect();
    assert_eq!(chars.replace(' ', ""), "IC50⇌K&⊣");
}

#[test]
fn c1_m07_trim_box_is_always_emitted_at_zero_bleed_with_sub_0_00005pt_precision() {
    let f = fonts();
    for (w, h) in [(89.0, 60.0), (180.0, 90.0), (183.0, 247.0)] {
        let opts = PdfOptions {
            width_mm: w,
            height_mm: h,
            bleed_mm: 0.0,
            ..PdfOptions::default()
        };
        let pdf = svg_str_to_pdf(TEXT_SVG, &f, &opts).unwrap();
        let mb = media_box(&pdf);
        let tb = page_box(&pdf, "/TrimBox").expect("/TrimBox must be emitted even when bleed_mm == 0");
        assert!(
            page_box(&pdf, "/BleedBox").is_none(),
            "/BleedBox should be omitted when bleed_mm == 0"
        );
        let exp_w = mm_to_pt(w);
        let exp_h = mm_to_pt(h);
        for (label, bx) in [("MediaBox", mb), ("TrimBox", tb)] {
            assert_eq!((bx[0], bx[1]), (0.0, 0.0), "{label} origin for {w}x{h}");
            assert!(
                (bx[2] - exp_w).abs() <= 0.00005,
                "{label} width drift {} vs {exp_w} (diff {})",
                bx[2],
                (bx[2] - exp_w).abs()
            );
            assert!(
                (bx[3] - exp_h).abs() <= 0.00005,
                "{label} height drift {} vs {exp_h} (diff {})",
                bx[3],
                (bx[3] - exp_h).abs()
            );
        }
        if let Some(cb) = page_box(&pdf, "/CropBox") {
            assert!((cb[2] - exp_w).abs() <= 0.00005);
            assert!((cb[3] - exp_h).abs() <= 0.00005);
        }
    }

    // With bleed_mm = 3.0 on 180 x 90 mm: MediaBox & BleedBox = 186x96 mm, TrimBox = [3..183, 3..93]
    let opts_bleed = PdfOptions {
        width_mm: 180.0,
        height_mm: 90.0,
        bleed_mm: 3.0,
        ..PdfOptions::default()
    };
    let pdf_b = svg_str_to_pdf(TEXT_SVG, &f, &opts_bleed).unwrap();
    let mb = media_box(&pdf_b);
    let bb = page_box(&pdf_b, "/BleedBox").expect("/BleedBox present when bleed_mm > 0");
    let tb = page_box(&pdf_b, "/TrimBox").expect("/TrimBox present when bleed_mm > 0");
    let exp_total_w = mm_to_pt(186.0);
    let exp_total_h = mm_to_pt(96.0);
    let exp_b = mm_to_pt(3.0);
    let exp_x1 = mm_to_pt(183.0);
    let exp_y1 = mm_to_pt(93.0);
    assert!((mb[2] - exp_total_w).abs() <= 0.00005);
    assert!((mb[3] - exp_total_h).abs() <= 0.00005);
    assert!((bb[2] - exp_total_w).abs() <= 0.00005);
    assert!((bb[3] - exp_total_h).abs() <= 0.00005);
    assert!((tb[0] - exp_b).abs() <= 0.00005);
    assert!((tb[1] - exp_b).abs() <= 0.00005);
    assert!((tb[2] - exp_x1).abs() <= 0.00005);
    assert!((tb[3] - exp_y1).abs() <= 0.00005);
}
