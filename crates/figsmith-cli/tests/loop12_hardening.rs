//! Loop 12 regression tests for FigSmith (P0 Clippy/CI, P1-FS-1..3, P2-FS-1..2).

use figsmith_core::biosuite::verify_osi_handoff_v2_bytes;
use figsmith_core::figsmith_svg::osi_canonical::{checked_osi_svg_for_contract, sanitize_osi_svg};
use figsmith_core::svg_inspect::inspect_linked_svg_with_glyphs;
use figsmith_pdf::FontBundle;
use sha2::{Digest, Sha256};

fn b64(bytes: &[u8]) -> String {
    const TABLE: &[u8; 64] =
        b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(bytes.len().div_ceil(3) * 4);
    for chunk in bytes.chunks(3) {
        let b0 = chunk[0];
        let b1 = chunk.get(1).copied().unwrap_or(0);
        let b2 = chunk.get(2).copied().unwrap_or(0);
        out.push(TABLE[(b0 >> 2) as usize] as char);
        out.push(TABLE[(((b0 & 0x03) << 4) | (b1 >> 4)) as usize] as char);
        if chunk.len() > 1 {
            out.push(TABLE[(((b1 & 0x0f) << 2) | (b2 >> 6)) as usize] as char);
        } else {
            out.push('=');
        }
        if chunk.len() > 2 {
            out.push(TABLE[(b2 & 0x3f) as usize] as char);
        } else {
            out.push('=');
        }
    }
    out
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut h = Sha256::new();
    h.update(bytes);
    let d = h.finalize();
    let mut s = String::with_capacity(64);
    for b in d {
        use std::fmt::Write;
        let _ = write!(&mut s, "{b:02x}");
    }
    s
}

fn png_chunk(kind: &[u8; 4], data: &[u8]) -> Vec<u8> {
    let mut crc = 0xFFFF_FFFFu32;
    for &b in kind.iter().chain(data.iter()) {
        let mut c = (crc ^ (b as u32)) & 0xFF;
        for _ in 0..8 {
            c = if (c & 1) != 0 {
                0xEDB8_8320 ^ (c >> 1)
            } else {
                c >> 1
            };
        }
        crc = (crc >> 8) ^ c;
    }
    crc = !crc;
    let mut out = Vec::with_capacity(12 + data.len());
    out.extend_from_slice(&(data.len() as u32).to_be_bytes());
    out.extend_from_slice(kind);
    out.extend_from_slice(data);
    out.extend_from_slice(&crc.to_be_bytes());
    out
}

fn make_solid_png(w: u32, h: u32) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    pm.fill(tiny_skia::Color::from_rgba8(0x22, 0x66, 0xAA, 0xFF));
    pm.encode_png().unwrap()
}

fn make_envelope_bytes(
    id: &str,
    contract: &str,
    file_name: &str,
    payload: &[u8],
    clean_sha: &str,
    cal_json: serde_json::Value,
) -> Vec<u8> {
    let raw_sha = sha256_hex(payload);
    let env = serde_json::json!({
        "artifactId": "0194b1a0-0000-7000-8000-000000000001",
        "calibration": cal_json,
        "cleanSha256": clean_sha,
        "createdAtIso": "2026-12-25T17:00:00Z",
        "fileName": file_name,
        "fromApp": "pixelogy",
        "handoffId": id,
        "label": "Loop 12 raster test",
        "mimeType": "image/svg+xml",
        "payloadContract": contract,
        "provenance": {
            "rawInputSha256s": [raw_sha.clone()],
            "sourceSha256": raw_sha.clone()
        },
        "rawSha256": raw_sha,
        "schemaVersion": "osi-handoff-v2",
        "sizeBytes": payload.len(),
        "toApp": "figsmith"
    });
    serde_json::to_vec(&env).unwrap()
}

#[test]
fn p1_fs_1_svg_raster_calibration_rejects_zero_and_mismatched_multi_image_svgs() {
    let p_main = make_solid_png(16, 12);
    let p_bar = make_solid_png(4, 10);

    // 1. 0 embedded <image> elements under osi.panel.svg-raster/1 -> refused!
    let zero_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="16" height="12"><rect width="16" height="12" fill="#FFFFFF"/></svg>"##;
    let zero_clean = sanitize_osi_svg(zero_svg).unwrap();
    let zero_env = make_envelope_bytes(
        "11111111-1111-4111-8111-111111111111",
        "osi.panel.svg-raster/1",
        "zero.svg",
        zero_svg,
        &zero_clean.clean_sha256,
        serde_json::json!({"status": "measured", "umPerPx": 0.5, "renderedWidthPx": 16, "renderedHeightPx": 12}),
    );
    assert!(
        verify_osi_handoff_v2_bytes(&zero_env, zero_svg, true).is_err(),
        "0-image osi.panel.svg-raster/1 must fail closed"
    );

    // 2. 2 embedded <image> elements (16x12 panel + 4x10 colorbar):
    let two_svg = format!(
        r#"<svg xmlns="http://www.w3.org/2000/svg" width="24" height="12"><image x="0" y="0" width="16" height="12" href="data:image/png;base64,{}"/><image x="18" y="1" width="4" height="10" href="data:image/png;base64,{}"/></svg>"#,
        b64(&p_main),
        b64(&p_bar)
    );
    let two_clean = sanitize_osi_svg(two_svg.as_bytes()).unwrap();
    assert_eq!(two_clean.raster_dimensions.len(), 2);

    // Forged calibration dims (999x12) MUST be rejected even with 2 images
    let bad_env = make_envelope_bytes(
        "22222222-2222-4222-8222-222222222222",
        "osi.panel.svg-raster/1",
        "two_bad.svg",
        two_svg.as_bytes(),
        &two_clean.clean_sha256,
        serde_json::json!({"status": "measured", "umPerPx": 0.5, "renderedWidthPx": 999, "renderedHeightPx": 12}),
    );
    assert!(
        verify_osi_handoff_v2_bytes(&bad_env, two_svg.as_bytes(), true).is_err(),
        "forged renderedWidthPx on 2-image osi.panel.svg-raster/1 must be rejected"
    );

    // Mix-and-match dims (16 from image 1, 10 from image 2) MUST be rejected
    let mix_env = make_envelope_bytes(
        "33333333-3333-4333-8333-333333333333",
        "osi.panel.svg-raster/1",
        "two_mix.svg",
        two_svg.as_bytes(),
        &two_clean.clean_sha256,
        serde_json::json!({"status": "measured", "umPerPx": 0.5, "renderedWidthPx": 16, "renderedHeightPx": 10}),
    );
    assert!(
        verify_osi_handoff_v2_bytes(&mix_env, two_svg.as_bytes(), true).is_err(),
        "mix-and-match dims across 2 images must be rejected"
    );

    // Exact match to primary 16x12 panel MUST succeed
    let ok_env = make_envelope_bytes(
        "44444444-4444-4444-8444-444444444444",
        "osi.panel.svg-raster/1",
        "two_ok.svg",
        two_svg.as_bytes(),
        &two_clean.clean_sha256,
        serde_json::json!({"status": "measured", "umPerPx": 0.5, "renderedWidthPx": 16, "renderedHeightPx": 12}),
    );
    let ok = verify_osi_handoff_v2_bytes(&ok_env, two_svg.as_bytes(), true)
        .expect("2-image osi.panel.svg-raster/1 matching real embedded raster dims should pass");
    assert_eq!(ok.1.media.native_px, Some([16, 12]));
}

#[test]
fn p1_fs_2_isolate_fallback_runs_handles_mixed_and_pure_cdata_safely() {
    let fonts_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../assets/fonts");
    let bundle = FontBundle::from_dir(&fonts_dir).expect("load bundled fonts");

    // Mixed CDATA: must NOT emit literal <tspan> inside <![CDATA[...]]>
    let mixed = r#"<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40"><text x="10" y="20" font-family="Arimo">A<![CDATA[⇌]]>B</text></svg>"#;
    let out_mixed = bundle.isolate_fallback_runs(mixed);
    assert!(
        !out_mixed.contains("<![CDATA["),
        "CDATA must be normalized before wrapping: {out_mixed}"
    );
    assert!(
        out_mixed.contains(r#"A<tspan font-family="STIX Two Math">⇌</tspan>B"#),
        "mixed CDATA math run not isolated: {out_mixed}"
    );
    bundle
        .parse_svg(&out_mixed)
        .expect("rewritten mixed CDATA SVG must parse cleanly");

    // Pure CDATA with math glyph + XML special chars (&, <): isolated AND safely XML-escaped
    let pure = r#"<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40"><text x="10" y="20" font-family="Arimo"><![CDATA[IC50 ⇌ 5 µM & <1]]></text></svg>"#;
    let out_pure = bundle.isolate_fallback_runs(pure);
    assert!(!out_pure.contains("<![CDATA["));
    assert!(out_pure.contains(r#"<tspan font-family="STIX Two Math">⇌</tspan>"#));
    assert!(out_pure.contains("&amp; &lt;1"));
    bundle
        .parse_svg(&out_pure)
        .expect("rewritten pure CDATA SVG must parse cleanly");
}

#[test]
fn p1_fs_3_svg_inspect_strips_inline_css_comments_and_scales_style_rules_by_ctm() {
    // 1. Inline style with CSS block comments must not bypass FIG-001 / FIG-008
    let inline_comment_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
        <text x="10" y="20" style="/* note */ font-size: 4pt; /* color */ fill: #FF0000">Tiny</text>
        <line x1="0" y1="0" x2="50" y2="50" style="/* thin */ stroke-width: 0.1pt; stroke: #00FF00"/>
    </svg>"##;
    let art = inspect_linked_svg_with_glyphs(inline_comment_svg, |_| 0)
        .expect("inspect inline_comment_svg");
    assert!(
        (art.min_font_pt.unwrap() - 4.0).abs() < 1e-6,
        "min_font_pt={:?}",
        art.min_font_pt
    );
    assert!(
        (art.min_stroke_pt.unwrap() - 0.1).abs() < 1e-6,
        "min_stroke_pt={:?}",
        art.min_stroke_pt
    );

    // 2. <style> rule evaluated against matching element's cumulative CTM scale (0.5 * 8pt = 4pt)
    let ctm_style_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
        <style>.lbl { font-size: 8pt; stroke-width: 0.4pt; }</style>
        <g transform="scale(0.5)"><text class="lbl" x="10" y="20">Scaled</text></g>
    </svg>"##;
    let art2 =
        inspect_linked_svg_with_glyphs(ctm_style_svg, |_| 0).expect("inspect ctm_style_svg");
    assert!(
        (art2.min_font_pt.unwrap() - 4.0).abs() < 1e-6,
        "min_font_pt={:?}",
        art2.min_font_pt
    );
    assert!(
        (art2.min_stroke_pt.unwrap() - 0.2).abs() < 1e-6,
        "min_stroke_pt={:?}",
        art2.min_stroke_pt
    );
}

#[test]
fn p2_fs_2_osi_canonical_rejects_pi_internal_doctype_and_16bit_rgba_decoded_bomb() {
    // 1. <?xml-stylesheet?> PI rejected
    let pi_svg = br#"<?xml-stylesheet type="text/css" href="evil.css"?><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="5" height="5"/></svg>"#;
    assert!(checked_osi_svg_for_contract(pi_svg, "osi.panel.svg/1").is_err());

    // 2. Internal DTD subset <!DOCTYPE svg [...]> rejected
    let dtd_svg = br#"<!DOCTYPE svg [<!ELEMENT svg ANY>]><svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="5" height="5"/></svg>"#;
    assert!(checked_osi_svg_for_contract(dtd_svg, "osi.panel.svg/1").is_err());

    // 3. 16-bit RGBA PNG (8 bytes/px) at 4096x2048 = 8.38M pixels (< 32M px) but 67.1 MiB decoded (> 32 MiB) -> rejected!
    let mut ihdr = Vec::with_capacity(13);
    ihdr.extend_from_slice(&4096u32.to_be_bytes());
    ihdr.extend_from_slice(&2048u32.to_be_bytes());
    ihdr.push(16); // 16-bit
    ihdr.push(6); // RGBA (4 channels -> 8 bytes/px -> 67,110,912 decoded bytes > 32 MiB)
    ihdr.push(0);
    ihdr.push(0);
    ihdr.push(0);
    let mut fake_png = Vec::new();
    fake_png.extend_from_slice(b"\x89PNG\r\n\x1a\n");
    fake_png.extend_from_slice(&png_chunk(b"IHDR", &ihdr));
    fake_png.extend_from_slice(&png_chunk(
        b"IDAT",
        &[0x78, 0x9c, 0x03, 0x00, 0x00, 0x00, 0x00, 0x01],
    ));
    fake_png.extend_from_slice(&png_chunk(b"IEND", &[]));
    let bomb_svg = format!(
        r#"<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><image width="10" height="10" href="data:image/png;base64,{}"/></svg>"#,
        b64(&fake_png)
    );
    assert!(
        checked_osi_svg_for_contract(bomb_svg.as_bytes(), "osi.panel.svg-raster/1").is_err(),
        "67 MiB decoded 16-bit RGBA PNG must be rejected by 32 MiB decoded byte ceiling"
    );
}
