//! Loop 5 EPS raster `<image>` emission (`P1-FS-1`) and CSS token quote-breakout (`P2-FS-3`) tests.

use std::collections::BTreeMap;

use figsmith_export::eps::{eps_string_from_tree, EpsColorSpace, EpsOptions};
use figsmith_export::illustrator::{export_illustrator_svg, IllustratorSvgOptions};
use figsmith_export::svg::flatten_css_tokens;

fn make_2x2_png_base64() -> String {
    let mut buf = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut buf, 2, 2);
        enc.set_color(png::ColorType::Rgba);
        enc.set_depth(png::BitDepth::Eight);
        let mut writer = enc.write_header().unwrap();
        // 4 distinct RGBA pixels (red, blue, green, orange).
        let pixels: [u8; 16] = [
            220, 50, 47, 255, 0, 114, 178, 255, 0, 158, 115, 255, 230, 159, 0, 255,
        ];
        writer.write_image_data(&pixels).unwrap();
    }
    const B64: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::new();
    for chunk in buf.chunks(3) {
        let b0 = chunk[0];
        let b1 = *chunk.get(1).unwrap_or(&0);
        let b2 = *chunk.get(2).unwrap_or(&0);
        out.push(B64[(b0 >> 2) as usize] as char);
        out.push(B64[(((b0 & 0x03) << 4) | (b1 >> 4)) as usize] as char);
        out.push(if chunk.len() > 1 {
            B64[(((b1 & 0x0F) << 2) | (b2 >> 6)) as usize] as char
        } else {
            '='
        });
        out.push(if chunk.len() > 2 {
            B64[(b2 & 0x3F) as usize] as char
        } else {
            '='
        });
    }
    out
}

#[test]
fn p1_fs_1_eps_emits_postscript_colorimage_for_embedded_png_in_rgb_and_cmyk() {
    let b64 = make_2x2_png_base64();
    let svg = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="80" height="60" viewBox="0 0 80 60">
            <rect x="0" y="0" width="80" height="60" fill="#F8F6F1"/>
            <image x="10" y="10" width="40" height="30" href="data:image/png;base64,{b64}"/>
        </svg>"##
    );
    let tree = usvg::Tree::from_str(&svg, &usvg::Options::default(), &usvg::Resolvers::default())
        .expect("usvg parses SVG with embedded PNG");

    // 1. RGB mode -> 3-channel PostScript Level 2 `colorimage`
    let rgb_opts = EpsOptions {
        width_mm: 80.0,
        height_mm: 60.0,
        color_space: EpsColorSpace::Rgb,
        ..EpsOptions::default()
    };
    let eps_rgb = eps_string_from_tree(&tree, &rgb_opts).expect("RGB EPS export succeeds");
    assert!(
        eps_rgb.contains("2 2 8 [2 0 0 2 0 0] currentfile /ASCIIHexDecode filter false 3 colorimage"),
        "RGB EPS must emit 3-channel colorimage operator, got:\n{eps_rgb}"
    );
    // First pixel [220, 50, 47] = DC322F in hex.
    assert!(
        eps_rgb.contains("DC322F0072B2009E73E69F00>"),
        "RGB EPS must contain exact hex pixel stream, got:\n{eps_rgb}"
    );

    // 2. CMYK mode -> 4-channel PostScript Level 2 `colorimage`
    let cmyk_opts = EpsOptions {
        width_mm: 80.0,
        height_mm: 60.0,
        color_space: EpsColorSpace::Cmyk,
        ..EpsOptions::default()
    };
    let eps_cmyk = eps_string_from_tree(&tree, &cmyk_opts).expect("CMYK EPS export succeeds");
    assert!(
        eps_cmyk.contains("2 2 8 [2 0 0 2 0 0] currentfile /ASCIIHexDecode filter false 4 colorimage"),
        "CMYK EPS must emit 4-channel colorimage operator, got:\n{eps_cmyk}"
    );
    // 4 pixels * 4 channels * 2 hex chars = 32 hex chars terminated by `>`.
    let after_op = eps_cmyk
        .split("false 4 colorimage\n")
        .nth(1)
        .expect("CMYK pixel stream follows operator");
    let hex_stream = after_op.split('>').next().unwrap().trim();
    assert_eq!(
        hex_stream.len(),
        32,
        "expected 32 hex chars for 2x2 CMYK image, got '{hex_stream}'"
    );
}

#[test]
fn p2_fs_3_flatten_css_tokens_blocks_quotes_and_attribute_breakout() {
    let mut bad_tokens = BTreeMap::new();
    bad_tokens.insert(
        "ink".to_string(),
        "#000000\" onload=\"alert(1)".to_string(),
    );
    assert!(
        flatten_css_tokens(r#"<svg><rect fill="var(--ink)"/></svg>"#, &bad_tokens).is_err(),
        "double-quote breakout in caller token must be rejected"
    );

    assert!(
        flatten_css_tokens(
            r#"<svg><rect fill="var(--missing, #000' onclick='alert(1))"/></svg>"#,
            &BTreeMap::new()
        )
        .is_err(),
        "single-quote breakout in var() fallback must be rejected"
    );

    let bad_ai_svg = r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 50 50"><rect width="50" height="50" fill="var(--unknown, #000&quot; onload=&quot;1)"/></svg>"#;
    let raw_quote_ai_svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 50 50\"><rect width=\"50\" height=\"50\" fill=\"var(--unknown, #000' onload='1)\"/></svg>";
    assert!(
        export_illustrator_svg(raw_quote_ai_svg, &IllustratorSvgOptions::default()).is_err(),
        "single-quote breakout in Illustrator flatten_css_vars fallback must be rejected"
    );
    let _ = bad_ai_svg;
}
