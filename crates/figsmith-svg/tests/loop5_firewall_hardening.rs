//! Loop 5 SVG security firewall hardening tests (`P0-FS-2`).

use base64::Engine as _;
use figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig, FirewallError};

fn make_png_with_text_chunk(w: u32, h: u32, text_payload: &[u8]) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    pm.fill(tiny_skia::Color::from_rgba8(0, 114, 178, 255));
    let clean = pm.encode_png().unwrap();

    // Splice a valid `tEXt` chunk right before `IEND` (last 12 bytes of a standard PNG).
    let iend_pos = clean.len() - 12;
    assert_eq!(&clean[iend_pos + 4..iend_pos + 8], b"IEND");

    let mut out = Vec::with_capacity(clean.len() + 12 + text_payload.len());
    out.extend_from_slice(&clean[..iend_pos]);
    out.extend_from_slice(&(text_payload.len() as u32).to_be_bytes());
    out.extend_from_slice(b"tEXt");
    out.extend_from_slice(text_payload);
    let mut crc = crc32fast::Hasher::new();
    crc.update(b"tEXt");
    crc.update(text_payload);
    out.extend_from_slice(&crc.finalize().to_be_bytes());
    out.extend_from_slice(&clean[iend_pos..]);
    out
}

/// Minimal valid 1x1 baseline grayscale JPEG (125 bytes, decodable by `zune_jpeg`).
fn minimal_1x1_jpeg() -> Vec<u8> {
    vec![
        0xFF, 0xD8, // SOI
        0xFF, 0xE0, 0x00, 0x10, b'J', b'F', b'I', b'F', 0x00, 0x01, 0x01, 0x01, 0x00, 0x48, 0x00,
        0x48, 0x00, 0x00, // APP0 JFIF
        0xFF, 0xDB, 0x00, 0x43, 0x00, // DQT
        16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57,
        69, 56, 14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64,
        81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99,
        0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01, 0x00, 0x01, 0x01, 0x01, 0x11, 0x00, // SOF0 1x1
        0xFF, 0xC4, 0x00, 0x14, 0x00, // DHT DC table 0 (1 symbol = 0x00 at length 1 -> bit '0')
        1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x00,
        0xFF, 0xC4, 0x00, 0x14, 0x10, // DHT AC table 0 (1 symbol = 0x00 EOB at length 1 -> bit '0')
        1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x00,
        0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F, 0x00, // SOS
        0x3F, // DC=0 ('0'), AC=EOB ('0'), padded with 1s
        0xFF, 0xD9, // EOI
    ]
}

#[test]
fn p0_fs_2_blocks_namespaced_script_and_event_handlers_inside_metadata_and_comments() {
    let cfg = FirewallConfig::default();

    // 1. Namespace-prefixed <svg:script> and <xhtml:iframe> inside <metadata> / uppercase <METADATA>.
    let ns_script = r#"<svg xmlns="http://www.w3.org/2000/svg" xmlns:svg="http://www.w3.org/2000/svg"><metadata><svg:script>alert(1)</svg:script></metadata><rect width="10" height="10"/></svg>"#;
    assert!(matches!(
        sanitize_and_validate(ns_script, &cfg),
        Err(FirewallError::ForbiddenElement(_))
    ));

    let upper_meta_iframe = r#"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xhtml="http://www.w3.org/1999/xhtml"><METADATA><xhtml:iframe src="https://evil.example"/></METADATA><rect width="10" height="10"/></svg>"#;
    assert!(matches!(
        sanitize_and_validate(upper_meta_iframe, &cfg),
        Err(FirewallError::ForbiddenElement(_))
    ));

    // 2. Inline event handler `onload=` / `svg:onclick=` inside <metadata> and <i:pgf>.
    let meta_onload = r#"<svg xmlns="http://www.w3.org/2000/svg"><metadata><x onload="alert(1)"/></metadata><rect width="10" height="10"/></svg>"#;
    assert!(matches!(
        sanitize_and_validate(meta_onload, &cfg),
        Err(FirewallError::UnsafeUriOrHandler { .. })
    ));

    let pgf_onclick = r#"<svg xmlns="http://www.w3.org/2000/svg" xmlns:i="http://ns.adobe.com/AdobeIllustrator/10.0/"><i:pgf><x i:onclick = 'alert(1)'/></i:pgf><rect width="10" height="10"/></svg>"#;
    assert!(matches!(
        sanitize_and_validate(pgf_onclick, &cfg),
        Err(FirewallError::UnsafeUriOrHandler { .. })
    ));

    // 3. Commented-out `<metadata>` MUST NOT erase a subsequent `<style>` block or decoy `<use>` bomb.
    let comment_style_erasure = r#"<svg xmlns="http://www.w3.org/2000/svg"><!-- <metadata> --><style>@import "https://evil.example/leak.css";</style><!-- </metadata> --><rect width="10" height="10"/></svg>"#;
    assert!(
        sanitize_and_validate(comment_style_erasure, &cfg).is_err(),
        "commented <metadata> must never erase active <style> block"
    );

    // 4. `<use>` or `<style>` or nested `<metadata>` inside `<metadata>` must fail closed.
    let meta_use = r##"<svg xmlns="http://www.w3.org/2000/svg"><metadata><use href="#a"/></metadata><rect id="a" width="10" height="10"/></svg>"##;
    assert!(sanitize_and_validate(meta_use, &cfg).is_err());

    let nested_meta = r#"<svg xmlns="http://www.w3.org/2000/svg"><metadata><metadata></metadata><script>alert(1)</script></metadata><rect width="10" height="10"/></svg>"#;
    assert!(sanitize_and_validate(nested_meta, &cfg).is_err());

    // 5. Benign Dublin Core metadata with attributes ending in `on=` (`version=`, `description=`) passes cleanly.
    let benign_dc = r#"<svg xmlns="http://www.w3.org/2000/svg"><metadata version="1.0"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" description=" benign scientific diagram "/></metadata><rect width="10" height="10"/></svg>"#;
    let clean = sanitize_and_validate(benign_dc, &cfg).expect("benign RDF metadata must pass");
    assert!(!clean.clean_xml.contains("<metadata"));
}

#[test]
fn p0_fs_2_decodes_bounds_and_strips_metadata_from_embedded_png_and_jpeg_uris() {
    let cfg = FirewallConfig {
        allow_embedded_raster: true,
        ..Default::default()
    };

    // 1. Non-PNG payload masquerading as `data:image/png;base64,PHNjcmlwdD4=` (`<script>`) rejected.
    let fake_png = r#"<svg xmlns="http://www.w3.org/2000/svg"><image width="10" height="10" href="data:image/png;base64,PHNjcmlwdD4="/></svg>"#;
    assert!(matches!(
        sanitize_and_validate(fake_png, &cfg),
        Err(FirewallError::EmbeddedRasterDisallowed(_))
    ));

    // 2. Decompression-bomb PNG header (`10000 x 10000 = 100 MP > 64 MP`) rejected before full decode.
    let mut bomb_png = make_png_with_text_chunk(2, 2, b"Comment\0ok");
    // Overwrite IHDR width/height to 10000x10000 and recompute IHDR CRC32.
    bomb_png[16..20].copy_from_slice(&10_000u32.to_be_bytes());
    bomb_png[20..24].copy_from_slice(&10_000u32.to_be_bytes());
    let mut ihdr_crc = crc32fast::Hasher::new();
    ihdr_crc.update(&bomb_png[12..29]);
    bomb_png[29..33].copy_from_slice(&ihdr_crc.finalize().to_be_bytes());
    let bomb_svg = format!(
        r#"<svg xmlns="http://www.w3.org/2000/svg"><image width="10" height="10" href="data:image/png;base64,{}"/></svg>"#,
        base64::engine::general_purpose::STANDARD.encode(&bomb_png)
    );
    assert!(matches!(
        sanitize_and_validate(&bomb_svg, &cfg),
        Err(FirewallError::EmbeddedRasterDisallowed(_))
    ));

    // 3. Valid PNG with `tEXt` metadata (`Author\0/Users/alice/secret_sample.tif`) -> accepted & stripped!
    let secret_marker = b"Author\0/Users/alice/secret_sample.tif";
    let png_with_meta = make_png_with_text_chunk(4, 4, secret_marker);
    assert!(png_with_meta
        .windows(secret_marker.len())
        .any(|w| w == secret_marker));
    let png_svg = format!(
        r#"<svg xmlns="http://www.w3.org/2000/svg"><image width="10" height="10" href="data:image/png;base64,{}"/></svg>"#,
        base64::engine::general_purpose::STANDARD.encode(&png_with_meta)
    );
    let sanitized_png = sanitize_and_validate(&png_svg, &cfg).expect("valid PNG data URI accepted");
    let start = sanitized_png
        .clean_xml
        .find("data:image/png;base64,")
        .unwrap()
        + "data:image/png;base64,".len();
    let end = sanitized_png.clean_xml[start..].find('"').unwrap() + start;
    let decoded_png = base64::engine::general_purpose::STANDARD
        .decode(&sanitized_png.clean_xml[start..end])
        .unwrap();
    assert!(
        !decoded_png.windows(4).any(|w| w == b"tEXt")
            && !decoded_png
                .windows(b"secret_sample".len())
                .any(|w| w == b"secret_sample"),
        "PNG tEXt metadata chunk must be stripped from clean_xml"
    );
    assert!(tiny_skia::Pixmap::decode_png(&decoded_png).is_ok());

    // 4. Valid JPEG with `COM` (0xFE) and `APP1` EXIF (0xE1) metadata -> accepted & stripped!
    let base_jpg = minimal_1x1_jpeg();
    let mut jpg_with_meta = Vec::new();
    jpg_with_meta.extend_from_slice(&base_jpg[..2]); // SOI
    let com_payload = b"HostPath:/Users/alice/patient_42.jpg";
    jpg_with_meta.extend_from_slice(&[0xFF, 0xFE]);
    jpg_with_meta.extend_from_slice(&((com_payload.len() + 2) as u16).to_be_bytes());
    jpg_with_meta.extend_from_slice(com_payload);
    let exif_payload = b"Exif\0\0SecretInstrumentSerial";
    jpg_with_meta.extend_from_slice(&[0xFF, 0xE1]);
    jpg_with_meta.extend_from_slice(&((exif_payload.len() + 2) as u16).to_be_bytes());
    jpg_with_meta.extend_from_slice(exif_payload);
    jpg_with_meta.extend_from_slice(&base_jpg[2..]);

    let jpg_svg = format!(
        r#"<svg xmlns="http://www.w3.org/2000/svg"><image width="10" height="10" href="data:image/jpeg;base64,{}"/></svg>"#,
        base64::engine::general_purpose::STANDARD.encode(&jpg_with_meta)
    );
    let sanitized_jpg =
        sanitize_and_validate(&jpg_svg, &cfg).expect("valid JPEG data URI accepted");
    let jstart = sanitized_jpg
        .clean_xml
        .find("data:image/jpeg;base64,")
        .unwrap()
        + "data:image/jpeg;base64,".len();
    let jend = sanitized_jpg.clean_xml[jstart..].find('"').unwrap() + jstart;
    let decoded_jpg = base64::engine::general_purpose::STANDARD
        .decode(&sanitized_jpg.clean_xml[jstart..jend])
        .unwrap();
    assert!(
        !decoded_jpg
            .windows(b"patient_42".len())
            .any(|w| w == b"patient_42")
            && !decoded_jpg
                .windows(b"SecretInstrumentSerial".len())
                .any(|w| w == b"SecretInstrumentSerial"),
        "JPEG COM and APP1 EXIF segments must be stripped from clean_xml"
    );
    let mut jdec = zune_jpeg::JpegDecoder::new(std::io::Cursor::new(&decoded_jpg));
    assert!(jdec.decode().is_ok());
}
