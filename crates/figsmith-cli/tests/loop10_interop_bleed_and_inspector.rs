//! Loop 10 Cross-Studio Interop (`P0-1`, `P0-SEAM-1`, `P0-SEAM-2`), Linked-SVG Physical Unit
//! Scaling (`P0-SEAM-3`), and Print PDF `/TrimBox` + `/BleedBox` + `artboard.bleed_mm` Export
//! Suite (`P0-SEAM-5`).

use std::fs;
use std::sync::Mutex;

use base64::Engine as _;
use figsmith_cli::biosuite_client::ingest_osi_handoff_v2_with_options;
use figsmith_cli::biosuite_push::{process_verified_panel_push, PushReplayCache};
use figsmith_cli::catalog::Catalog;
use figsmith_cli::engine::{self, CachedSvgInspector};
use figsmith_cli::render::{self, ExportKind, Overlay, RenderInputs};
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::Workspace;
use figsmith_core::auditor::{LinkedArtInspector, Rule, Target};
use figsmith_core::biosuite::PrivacyPolicy;
use figsmith_core::figsmith_svg::firewall::validate_and_strip_png;
use figsmith_core::figsmith_svg::osi_canonical::{checked_osi_svg_for_contract, sanitize_osi_svg};
use figsmith_core::schema::{id, FigSmithDocV1, Paint, Preset, SceneNode, ShapeKind, ShapeNode};
use figsmith_core::sha256_hex;
use figsmith_core::spatial::scale_bar_local_box;
use figsmith_pdf::mm_to_pt;
use serde_json::json;

fn sample_png_bytes(w: u32, h: u32) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    pm.fill(tiny_skia::Color::from_rgba8(0, 114, 178, 255));
    pm.encode_png().unwrap()
}

fn make_png_chunk(ctype: &[u8; 4], payload: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(12 + payload.len());
    out.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    out.extend_from_slice(ctype);
    out.extend_from_slice(payload);
    let mut hasher = crc32fast::Hasher::new();
    hasher.update(ctype);
    hasher.update(payload);
    out.extend_from_slice(&hasher.finalize().to_be_bytes());
    out
}

fn extract_pdf_box(pdf: &[u8], box_key: &str) -> [f64; 4] {
    let s = String::from_utf8_lossy(pdf);
    let idx = s
        .find(box_key)
        .unwrap_or_else(|| panic!("expected PDF {box_key} in PDF dictionary"));
    let rest = &s[idx + box_key.len()..];
    let open = rest.find('[').expect("box '['");
    let close = rest.find(']').expect("box ']'");
    let nums: Vec<f64> = rest[open + 1..close]
        .split_whitespace()
        .map(|t| t.parse::<f64>().unwrap())
        .collect();
    assert_eq!(nums.len(), 4, "expected 4 coords in {box_key}");
    [nums[0], nums[1], nums[2], nums[3]]
}

// =================================================================================================
// 1. `P0-1` + `P0-SEAM-1` + `P0-SEAM-2`: 10/10 Cross-Studio `osi-core` SVG `cleanSha256` Parity,
//    PNG CRC/APNG/PHI Stripping in `verify_osi_handoff_v2_bytes`, & `osi.panel.svg-raster/1` `native_px`
// =================================================================================================

#[test]
fn loop10_1_cross_studio_10_of_10_osi_core_svg_cleansha256_parity_png_strip_and_svg_raster_scale_bar() {
    let td = tempfile::tempdir().unwrap();
    let density_png = sample_png_bytes(180, 160);
    let density_b64 = base64::engine::general_purpose::STANDARD.encode(&density_png);

    // 10 representative real cross-studio SVG handoff payloads spanning FlowCyto (F3..F6),
    // pStash (P3..P6b), Pixelogy, SigCurve, and OpenScienceInfra-iOS (`osi.panel.svg/1` & `osi.panel.svg-raster/1`):
    // - self-closing `<rect .../>`, `<circle .../>`, `<line .../>`, `<path .../>`, empty `<g id="gel-glow"/>`
    // - `<style>` rules (`*`, `tag`, `.class`, `#id`) inlined in exact specificity order
    // - `class`, `data-*`, `aria-*`, `on*` harmless stripping; `<metadata>`, `<title>`, `<desc>` removal
    // - `<a href="https://...">` unwrapped to `<g>` / `<tspan>`
    // - interleaved `<text>` / `<tspan>` spaces (`<tspan>Lymphocytes</tspan> <tspan>62.5%</tspan>` and `Hello <tspan>World</tspan>!`)
    // - `<use href="#pt"/>` rewritten to `xlink:href="#pt"` first
    // - `<image href="data:image/png;base64,..."/>` rewritten to `xlink:href="data:image/png;base64,..."` first
    let bundles: Vec<(&str, &str, &str, String)> = vec![
        (
            "F3_flowcyto_svg_contour",
            "flowcyto",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="520" height="420" viewBox="0 0 520 420"><title>Contour</title><defs><clipPath id="plot-clip"><rect x="60" y="30" width="420" height="330"/></clipPath></defs><rect width="520" height="420" fill="#FFFFFF"/><g clip-path="url(#plot-clip)" class="contour-layer" data-gate="lymph"><path d="M90 300 C150 200 280 180 390 290 Z" fill="none" stroke="#0072B2" stroke-width="1.5"/></g><text x="200" y="90" font-family="Arimo" font-size="10"><tspan font-weight="700">Lymphocytes</tspan> <tspan font-weight="500">62.5%</tspan></text></svg>"##.to_owned(),
        ),
        (
            "F4_flowcyto_svg_density_raster",
            "flowcyto",
            "osi.panel.svg-raster/1",
            format!(
                r##"<svg xmlns="http://www.w3.org/2000/svg" width="520" height="420" viewBox="0 0 520 420"><defs><clipPath id="plot-clip"><rect x="60" y="30" width="420" height="330"/></clipPath></defs><rect width="520" height="420" fill="#FFFFFF"/><g clip-path="url(#plot-clip)"><image x="60" y="30" width="420" height="330" href="data:image/png;base64,{density_b64}"/></g><text x="200" y="90" font-family="Arimo" font-size="10"><tspan font-weight="700">CD4+ T</tspan> <tspan font-weight="500">48.1%</tspan></text></svg>"##
            ),
        ),
        (
            "F5_flowcyto_svg_histogram",
            "flowcyto",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="480" height="320" viewBox="0 0 480 320"><style>.axis { stroke: #111827; stroke-width: 1 } text { font-family: Arimo; font-size: 9.5px } #hist-fill { fill: #56B4E9; fill-opacity: 0.45 }</style><rect width="480" height="320" fill="#FFFFFF"/><line class="axis" x1="50" y1="270" x2="450" y2="270"/><path id="hist-fill" d="M50 270 L120 260 L200 110 L290 240 L450 270 Z"/><text x="260" y="80">Hello <tspan font-weight="700">CD4+ T</tspan> 33.2%!</text></svg>"##.to_owned(),
        ),
        (
            "F6_flowcyto_svg_multipanel",
            "flowcyto",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="720" height="340" viewBox="0 0 720 340"><defs><circle id="pt" r="1.5" fill="#0072B2"/></defs><rect width="720" height="340" fill="#FFFFFF"/><g id="panel-1"><use href="#pt" x="95" y="140"/><use href="#pt" x="145" y="190"/></g><g id="panel-2"><use href="#pt" x="420" y="160"/></g></svg>"##.to_owned(),
        ),
        (
            "P3_pstash_svg_circular",
            "pstash",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="480" height="480" viewBox="0 0 480 480"><metadata>pStash Construct Map</metadata><rect width="480" height="480" fill="#FFFFFF"/><circle cx="240" cy="240" r="160" fill="none" stroke="#334155" stroke-width="2"/><path d="M240 80 A160 160 0 0 1 400 240" fill="none" stroke="#009E73" stroke-width="12"/><text x="240" y="240" text-anchor="middle" font-family="Arimo" font-size="12">pUC19 (2686 bp)</text></svg>"##.to_owned(),
        ),
        (
            "P4_pstash_svg_linear",
            "pstash",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="600" height="180" viewBox="0 0 600 180"><rect width="600" height="180" fill="#FFFFFF"/><line x1="40" y1="90" x2="560" y2="90" stroke="#1E293B" stroke-width="2"/><polygon points="100,78 220,78 235,90 220,102 100,102" fill="#E69F00"/><text x="160" y="68" text-anchor="middle" font-family="Arimo" font-size="10">AmpR</text></svg>"##.to_owned(),
        ),
        (
            "P5_pstash_svg_gel_light",
            "pstash",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="360" height="440" viewBox="0 0 360 440"><rect width="360" height="440" fill="#F8FAFC"/><rect x="80" y="120" width="44" height="5" rx="1.5" fill="#1E293B"/><rect x="160" y="195" width="44" height="5" rx="1.5" fill="#1E293B"/><text x="30" y="124" font-family="Arimo" font-size="9.5">3.0 kb</text></svg>"##.to_owned(),
        ),
        (
            "P5b_pstash_svg_gel_dark",
            "pstash",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="360" height="440" viewBox="0 0 360 440"><rect width="360" height="440" fill="#0F172A"/><g id="gel-glow"/><rect x="80" y="120" width="44" height="5" rx="1.5" fill="#E2E8F0"/><text x="30" y="124" font-family="Arimo" font-size="9.5" fill="#F8FAFC">3.0 kb</text></svg>"##.to_owned(),
        ),
        (
            "P6a_pixelogy_svg_lane_profile",
            "pixelogy",
            "osi.panel.svg/1",
            r##"<svg xmlns="http://www.w3.org/2000/svg" width="89.000mm" height="60.000mm" viewBox="0 0 89.000 60.000"><rect width="89.000" height="60.000" fill="#FFFFFF"/><polyline points="8,50 20,48 32,15 44,49 78,50" fill="none" stroke="#0072B2" stroke-width="0.35"/><text x="8" y="8" font-family="Arimo" font-size="2.60" xml:space="preserve">Lane 1  SNR 18.4</text></svg>"##.to_owned(),
        ),
        (
            "P6b_sigcurve_svg_anchor_and_quotes",
            "sigcurve",
            "osi.panel.svg/1",
            r##"<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd"><svg xmlns="http://www.w3.org/2000/svg" width="420" height="300" viewBox="0 0 420 300"><desc>4PL Fit</desc><a href="https://example.org/drop-link"><rect width="420" height="300" fill="#FFFFFF"/><text x="24" y="36" font-family="'Arimo'" font-size="10">EC50 = 4.2 nM &amp; R2 = 0.994</text></a></svg>"##.to_owned(),
        ),
    ];

    for (idx, (slug, from_app, contract, raw_xml)) in bundles.iter().enumerate() {
        let canonical = checked_osi_svg_for_contract(raw_xml.as_bytes(), contract)
            .unwrap_or_else(|e| panic!("bundle {slug} must pass checked_osi_svg_for_contract: {e}"));

        // Verify exact `osi-core::svg_firewall::sanitize_svg` structural invariants:
        assert!(
            canonical
                .clean
                .starts_with("<svg xmlns=\"http://www.w3.org/2000/svg\" xmlns:xlink=\"http://www.w3.org/1999/xlink\""),
            "{slug}: missing canonical root xmlns+xmlns:xlink"
        );
        assert!(
            !canonical.clean.contains("/>"),
            "{slug}: canonical OSI SVG must use explicit </tag> closers, never self-closing />: {}",
            canonical.clean
        );
        assert!(!canonical.clean.contains("<style"));
        assert!(!canonical.clean.contains("<title"));
        assert!(!canonical.clean.contains("<desc"));
        assert!(!canonical.clean.contains("<metadata"));
        assert!(!canonical.clean.contains(" class="));
        assert!(!canonical.clean.contains(" data-"));
        assert!(!canonical.clean.contains("<a "));

        // Idempotence: running `sanitize_osi_svg` a second time produces 0-byte diff & identical `clean_sha256`!
        let second = sanitize_osi_svg(canonical.clean.as_bytes()).unwrap();
        assert_eq!(
            canonical.clean, second.clean,
            "{slug}: canonical SVG must have 0-byte diff on re-sanitization"
        );
        assert_eq!(canonical.clean_sha256, second.clean_sha256);

        // Verify `ingest_osi_handoff_v2_with_options(..., require_declared_clean_sha256 = true, ...)`
        // ACCEPTS all 10/10 bundles with `cleanSha256 = canonical.clean_sha256`!
        let bdir = td.path().join(format!("bundle_{idx}_{slug}"));
        fs::create_dir_all(bdir.join("payload")).unwrap();
        fs::write(bdir.join("payload/panel.svg"), raw_xml.as_bytes()).unwrap();
        let raw_sha = sha256_hex(raw_xml.as_bytes());
        let env = json!({
            "schemaVersion": "osi-handoff-v2",
            "handoffId": format!("00000000-1111-4222-8333-{idx:012}"),
            "fromApp": from_app,
            "toApp": "figsmith",
            "payloadContract": contract,
            "mimeType": "image/svg+xml",
            "label": format!("Panel {slug}"),
            "artifactId": format!("01950000-0000-7000-8000-{idx:012}"),
            "fileName": "panel.svg",
            "sizeBytes": raw_xml.len(),
            "rawSha256": raw_sha,
            "cleanSha256": canonical.clean_sha256,
            "styleContract": {
                "paletteId": "okabe-ito",
                "fontFloorPt": 7.0
            },
            "provenance": {
                "sourceSha256": raw_sha,
                "rawInputSha256s": []
            },
            "createdAtIso": "2026-12-25T11:20:00Z"
        });
        fs::write(bdir.join("envelope.json"), serde_json::to_vec(&env).unwrap()).unwrap();
        let (_parsed_env, verified, summary) =
            ingest_osi_handoff_v2_with_options(&bdir, true, true)
                .unwrap_or_else(|e| panic!("10/10 bundle {slug} failed FigSmith ingest: {e:?}"));
        assert_eq!(verified.clean_sha256, canonical.clean_sha256);
        assert_eq!(
            std::str::from_utf8(&verified.bytes).unwrap(),
            canonical.clean,
            "{slug}: stored clean bytes must have 0-byte diff vs osi-core canonical XML"
        );
        if *contract == "osi.panel.svg-raster/1" {
            assert_eq!(
                verified.evidence.media.native_px,
                Some([180, 160]),
                "osi.panel.svg-raster/1 must populate native_px from embedded raster"
            );
            assert_eq!(summary.native_px, Some([180, 160]));
        }
    }

    // Exact 182-byte `osi-core::svg_firewall::sanitize_svg` golden match (`loop_09_rev-studios.md` P0-3):
    let mixed_in = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 40"><text x="10" y="20">Hello <tspan font-weight="700">World</tspan>!</text></svg>"#;
    let mixed_out = sanitize_osi_svg(mixed_in).unwrap();
    assert_eq!(
        mixed_out.clean,
        r#"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 100 40"><text x="10" y="20">Hello <tspan font-weight="700">World</tspan>!</text></svg>"#
    );
    assert_eq!(mixed_out.clean.len(), 182);

    // Verify interleaved `<tspan>` whitespace survival in F3 & F5!
    let f3_clean = sanitize_osi_svg(bundles[0].3.as_bytes()).unwrap().clean;
    assert!(
        f3_clean.contains("<tspan font-weight=\"700\">Lymphocytes</tspan> <tspan font-weight=\"500\">62.5%</tspan>"),
        "inter-tspan space must survive: {f3_clean}"
    );
    let f5_clean = sanitize_osi_svg(bundles[2].3.as_bytes()).unwrap().clean;
    assert!(
        f5_clean.contains(">Hello <tspan font-weight=\"700\">CD4+ T</tspan> 33.2%!</text>"),
        "mixed text around tspan must survive: {f5_clean}"
    );

    // Verify `verify_osi_handoff_v2_bytes` on `osi.panel.png/1` strips `tEXt` PHI, rejects APNG,
    // and rejects `calibration.renderedWidthPx != PNG IHDR`!
    let base_png = sample_png_bytes(400, 300);
    let iend = base_png.len() - 12;
    let mut phi_png = Vec::new();
    phi_png.extend_from_slice(&base_png[..iend]);
    phi_png.extend_from_slice(&make_png_chunk(b"tEXt", b"PatientName\0Alice_MRN_42"));
    phi_png.extend_from_slice(&base_png[iend..]);
    let phi_raw_sha = sha256_hex(&phi_png);
    let clean_png = validate_and_strip_png(&phi_png).unwrap();
    let clean_png_sha = sha256_hex(&clean_png);

    let png_bad_cal_dir = td.path().join("png_bad_cal");
    fs::create_dir_all(png_bad_cal_dir.join("payload")).unwrap();
    fs::write(png_bad_cal_dir.join("payload/micro.png"), &phi_png).unwrap();
    fs::write(
        png_bad_cal_dir.join("envelope.json"),
        serde_json::to_vec(&json!({
            "schemaVersion": "osi-handoff-v2",
            "handoffId": "99999999-1111-4222-8333-000000000001",
            "fromApp": "pixelogy",
            "toApp": "figsmith",
            "payloadContract": "osi.panel.png/1",
            "mimeType": "image/png",
            "label": "Microscopy",
            "artifactId": "01950000-0000-7000-8000-999999999901",
            "fileName": "micro.png",
            "sizeBytes": phi_png.len(),
            "rawSha256": phi_raw_sha,
            "calibration": {
                "status": "measured",
                "umPerPx": 0.25,
                "renderedWidthPx": 800,
                "renderedHeightPx": 300
            },
            "provenance": { "sourceSha256": phi_raw_sha, "rawInputSha256s": [] },
            "createdAtIso": "2026-12-25T11:20:00Z"
        }))
        .unwrap(),
    )
    .unwrap();
    assert!(
        ingest_osi_handoff_v2_with_options(&png_bad_cal_dir, false, false).is_err(),
        "mismatched calibration.renderedWidthPx must be rejected in verify_osi_handoff_v2_bytes"
    );

    let png_ok_dir = td.path().join("png_ok_stripped");
    fs::create_dir_all(png_ok_dir.join("payload")).unwrap();
    fs::write(png_ok_dir.join("payload/micro.png"), &phi_png).unwrap();
    fs::write(
        png_ok_dir.join("envelope.json"),
        serde_json::to_vec(&json!({
            "schemaVersion": "osi-handoff-v2",
            "handoffId": "99999999-1111-4222-8333-000000000002",
            "fromApp": "pixelogy",
            "toApp": "figsmith",
            "payloadContract": "osi.panel.png/1",
            "mimeType": "image/png",
            "label": "Microscopy",
            "artifactId": "01950000-0000-7000-8000-999999999902",
            "fileName": "micro.png",
            "sizeBytes": phi_png.len(),
            "rawSha256": phi_raw_sha,
            "cleanSha256": clean_png_sha,
            "calibration": {
                "status": "measured",
                "umPerPx": 0.25,
                "renderedWidthPx": 400,
                "renderedHeightPx": 300
            },
            "provenance": { "sourceSha256": phi_raw_sha, "rawInputSha256s": [] },
            "createdAtIso": "2026-12-25T11:20:00Z"
        }))
        .unwrap(),
    )
    .unwrap();
    let (_e, v_png, s_png) =
        ingest_osi_handoff_v2_with_options(&png_ok_dir, true, true).unwrap();
    assert!(s_png.firewall_sanitized);
    assert!(s_png.stripped_bytes > 0);
    assert!(!String::from_utf8_lossy(&v_png.bytes).contains("Alice_MRN_42"));

    // Verify calibrated `ScaleBarNode` attaches cleanly to an `osi.panel.svg-raster/1` microscopy panel!
    let ws = Workspace::new(td.path());
    let mut harness = Harness::new(ws.clone(), Catalog::discover(&[]), PrivacyPolicy::default());
    harness
        .call(
            "create_journal_plate",
            &json!({
                "documentId": "svg-raster-cal",
                "title": "Calibrated SVG-Raster",
                "preset": "nature-2col",
                "heightMm": 100.0,
                "rows": 1,
                "cols": 2,
                "marginMm": 4.0,
                "gapMm": 4.0
            }),
        )
        .unwrap()
        .unwrap();
    let h_mutex = Mutex::new(harness);
    let replays = Mutex::new(PushReplayCache::default());
    let f4_raw = bundles[1].3.as_bytes();
    let f4_clean = checked_osi_svg_for_contract(f4_raw, "osi.panel.svg-raster/1").unwrap();
    let push_res = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-f4-cal",
            "documentId": "svg-raster-cal",
            "baseRev": 0,
            "nodeId": "svg_micro",
            "layerId": "main",
            "originMm": [8.0, 10.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.svg-raster/1",
                "mimeType": "image/svg+xml",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(f4_raw),
                "rawSha256": f4_clean.raw_sha256,
                "cleanSha256": f4_clean.clean_sha256,
                "widthMm": 45.0,
                "heightMm": 40.0,
                "calibration": {
                    "status": "measured",
                    "umPerExportedPx": 0.5,
                    "renderedWidthPx": 180,
                    "renderedHeightPx": 160
                }
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(push_res.status_code, 200, "{}", push_res.json_body);

    // Gate C Regression 1 (`#135`): Pushing an SVG containing `<script>` or `onload=` under
    // `protocol: "osi-handoff-v2"` MUST fail closed (`422 FORBIDDEN`), never strip-and-insert!
    let xss_svg = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><script>alert(1)</script><rect width="10" height="10" onload="alert(1)"/></svg>"#;
    let xss_sanitized = sanitize_osi_svg(xss_svg).unwrap();
    assert!(xss_sanitized.had_active_content);
    assert!(checked_osi_svg_for_contract(xss_svg, "osi.panel.svg/1").is_err());
    let xss_push = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-xss-v2",
            "documentId": "svg-raster-cal",
            "baseRev": 1,
            "nodeId": "xss_v2",
            "layerId": "main",
            "originMm": [8.0, 10.0],
            "panel": {
                "fromApp": "flowcyto",
                "payloadContract": "osi.panel.svg/1",
                "mimeType": "image/svg+xml",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(xss_svg),
                "rawSha256": xss_sanitized.raw_sha256,
                "cleanSha256": xss_sanitized.clean_sha256
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(
        xss_push.status_code, 422,
        "active <script>/onload= must be rejected under osi-handoff-v2: {}",
        xss_push.json_body
    );
    assert!(xss_push.json_body.contains("FORBIDDEN"));

    // Gate C Regression 3 (`#135`): `osi.panel.svg-raster/1` with mismatched
    // `calibration.renderedWidthPx`/`renderedHeightPx` vs embedded 180x160 raster MUST be rejected
    // in both `ingest_osi_handoff_v2_with_options` (`verify-handoff`) and `process_verified_panel_push`!
    let svg_raster_bad_cal_dir = td.path().join("svg_raster_bad_cal");
    fs::create_dir_all(svg_raster_bad_cal_dir.join("payload")).unwrap();
    fs::write(svg_raster_bad_cal_dir.join("payload/micro.svg"), f4_raw).unwrap();
    fs::write(
        svg_raster_bad_cal_dir.join("envelope.json"),
        serde_json::to_vec(&json!({
            "schemaVersion": "osi-handoff-v2",
            "handoffId": "99999999-1111-4222-8333-000000000009",
            "fromApp": "pixelogy",
            "toApp": "figsmith",
            "payloadContract": "osi.panel.svg-raster/1",
            "mimeType": "image/svg+xml",
            "label": "Bad Cal SVG Raster",
            "artifactId": "01950000-0000-7000-8000-999999999909",
            "fileName": "micro.svg",
            "sizeBytes": f4_raw.len(),
            "rawSha256": f4_clean.raw_sha256,
            "cleanSha256": f4_clean.clean_sha256,
            "calibration": {
                "status": "measured",
                "umPerPx": 0.5,
                "renderedWidthPx": 9999,
                "renderedHeightPx": 9999
            },
            "provenance": { "sourceSha256": f4_clean.raw_sha256, "rawInputSha256s": [] },
            "createdAtIso": "2026-12-25T11:20:00Z"
        }))
        .unwrap(),
    )
    .unwrap();
    assert!(
        ingest_osi_handoff_v2_with_options(&svg_raster_bad_cal_dir, true, false).is_err(),
        "mismatched calibration.renderedWidthPx on osi.panel.svg-raster/1 must fail closed"
    );
    let bad_cal_push = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-f4-bad-cal",
            "documentId": "svg-raster-cal",
            "baseRev": 1,
            "nodeId": "svg_micro_bad",
            "layerId": "main",
            "originMm": [8.0, 10.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.svg-raster/1",
                "mimeType": "image/svg+xml",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(f4_raw),
                "rawSha256": f4_clean.raw_sha256,
                "cleanSha256": f4_clean.clean_sha256,
                "calibration": {
                    "status": "measured",
                    "umPerPx": 0.5,
                    "renderedWidthPx": 9999,
                    "renderedHeightPx": 9999
                }
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(bad_cal_push.status_code, 422);

    // Gate C Regression 2 (`#135`): Calling MCP `add_scale_bar` tool directly on the pushed
    // calibrated `osi.panel.svg-raster/1` panel (`svg_micro`) MUST succeed!
    {
        let mut h = h_mutex.lock().unwrap();
        let sb_res = h
            .call(
                "add_scale_bar",
                &json!({
                    "documentId": "svg-raster-cal",
                    "rev": 1,
                    "nodeId": "sb_mcp",
                    "layerId": "main",
                    "panelId": "svg_micro",
                    "lengthUm": 20.0,
                    "unit": "µm",
                    "corner": "br",
                    "insetMm": [3.0, 3.0],
                    "ink": "#111827",
                    "strokePt": 1.0,
                    "fontPt": 7.5
                }),
            )
            .unwrap()
            .expect("MCP add_scale_bar must accept calibrated osi.panel.svg-raster/1 panel");
        assert_eq!(sb_res.json["rev"], json!(2));
    }

    let mut doc = h_mutex
        .lock()
        .unwrap()
        .branch("svg-raster-cal")
        .unwrap()
        .doc
        .clone();
    // Mark modality Microscopy and verify the MCP-inserted `sb_mcp` ScaleBarNode passes `FIG-009`!
    doc.provenance
        .get_mut(&id("svg_micro"))
        .unwrap()
        .history[0]
        .modality = figsmith_core::schema::Modality::Fluorescence;
    let SceneNode::ScaleBar(sb_mcp) = &doc.nodes[&id("sb_mcp")] else {
        panic!("expected SceneNode::ScaleBar from MCP add_scale_bar");
    };
    let sb_box = scale_bar_local_box(&doc, sb_mcp).expect("scale_bar_local_box on svg-raster");
    // 180 px * 0.5 um/px = 90 um total width across 45 mm -> 20 um = 10.0 mm bar!
    assert!((sb_box.w - 10.0).abs() < 1e-6, "expected 10.0 mm scale bar, got {sb_box:?}");
    let audit_rep = engine::run_audit(&doc, 2, Target::pdf(), &ws, None, true).unwrap();
    assert!(
        !audit_rep.codes(Rule::Fig009).contains(&"NO_BAR")
            && !audit_rep.codes(Rule::Fig009).contains(&"BAD_BAR"),
        "calibrated svg-raster with ScaleBarNode must pass FIG-009: {:?}",
        audit_rep.codes(Rule::Fig009)
    );
}

// =================================================================================================
// 2. `P0-SEAM-3`: Linked-SVG Physical `viewBox` Unit Scaling (`mm`, `pt`, `10000`-viewBox, `1e-1`)
// =================================================================================================

#[test]
fn loop10_2_linked_svg_physical_viewbox_unit_scaling_and_scientific_notation() {
    let td = tempfile::tempdir().unwrap();
    let ws = Workspace::new(td.path());
    let insp = CachedSvgInspector { ws: &ws };

    // A. Pixelogy `mm`-viewBox (`width="89.000mm" height="60.000mm" viewBox="0 0 89.000 60.000"`):
    //    `font-size="2.469"` (7.0 pt) and `stroke-width="0.265"` (0.75 pt) MUST measure ~7.0 pt and ~0.75 pt!
    let pixelogy_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="89.000mm" height="60.000mm" viewBox="0 0 89.000 60.000"><rect x="2" y="2" width="85" height="56" fill="none" stroke="#111827" stroke-width="0.265"/><text x="5" y="12" font-family="Arimo" font-size="2.469" fill="#0072B2">Lane 1</text></svg>"##;
    let pix_hash = ws.cache_put(pixelogy_svg).unwrap();
    let pix_art = insp.inspect(&pix_hash).unwrap();
    assert!(
        (pix_art.min_font_pt.unwrap() - 7.0).abs() < 0.02,
        "Pixelogy mm-viewBox 2.469 mm must measure ~7.0 pt (not 1.85 pt!), got {:?}",
        pix_art.min_font_pt
    );
    assert!(
        (pix_art.min_stroke_pt.unwrap() - 0.75).abs() < 0.02,
        "Pixelogy mm-viewBox 0.265 mm must measure ~0.75 pt (not 0.20 pt!), got {:?}",
        pix_art.min_stroke_pt
    );

    // B. BondSmith `pt`-viewBox (`width="120.00pt" height="80.00pt" viewBox="0 0 120.00 80.00"`):
    //    `font-size="7.00"` and `stroke-width="0.60"` MUST measure exact 7.00 pt and 0.60 pt!
    let bondsmith_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="120.00pt" height="80.00pt" viewBox="0 0 120.00 80.00"><line x1="10" y1="40" x2="30" y2="40" stroke="#111827" stroke-width="0.60"/><text x="32" y="43" font-family="Arimo" font-size="7.00" fill="#111827">OH</text></svg>"##;
    let bs_hash = ws.cache_put(bondsmith_svg).unwrap();
    let bs_art = insp.inspect(&bs_hash).unwrap();
    assert!(
        (bs_art.min_font_pt.unwrap() - 7.0).abs() < 1e-6,
        "BondSmith pt-viewBox 7.00 must measure exact 7.00 pt (not 5.25 pt!), got {:?}",
        bs_art.min_font_pt
    );
    assert!(
        (bs_art.min_stroke_pt.unwrap() - 0.60).abs() < 1e-6,
        "BondSmith pt-viewBox 0.60 must measure exact 0.60 pt (not 0.45 pt!), got {:?}",
        bs_art.min_stroke_pt
    );

    // C. Inverse bypass (`width="89mm" height="89mm" viewBox="0 0 10000 10000"` + `font-size="20"`)
    //    and scientific notation (`stroke-width="1e-1"` in pt-viewBox = 0.10 pt) MUST NOT fool FIG-001/FIG-008!
    let micro_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="89mm" viewBox="0 0 10000 10000"><text x="100" y="500" font-family="Arimo" font-size="20">Illegible 0.5pt</text></svg>"##;
    let micro_hash = ws.cache_put(micro_svg).unwrap();
    let micro_art = insp.inspect(&micro_hash).unwrap();
    assert!(
        (micro_art.min_font_pt.unwrap() - 0.5046).abs() < 0.01,
        "10000-viewBox in 89mm with font-size=20 must measure ~0.505 pt, got {:?}",
        micro_art.min_font_pt
    );

    let sci_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="100pt" height="100pt" viewBox="0 0 100 100"><line x1="0" y1="0" x2="50" y2="50" stroke="#111827" stroke-width="1e-1"/></svg>"##;
    let sci_hash = ws.cache_put(sci_svg).unwrap();
    let sci_art = insp.inspect(&sci_hash).unwrap();
    assert!(
        (sci_art.min_stroke_pt.unwrap() - 0.1).abs() < 1e-9,
        "scientific notation 1e-1 in pt-viewBox must measure 0.1 pt (not 1.0 pt!), got {:?}",
        sci_art.min_stroke_pt
    );
}

// =================================================================================================
// 3. `P0-SEAM-5`: True PDF `/TrimBox` & `/BleedBox` + Unclipped `artboard.bleed_mm` Export
// =================================================================================================

#[test]
fn loop10_3_pdf_trimbox_bleedbox_and_unclipped_bleed_export_across_formats() {
    let td = tempfile::tempdir().unwrap();
    let ws = Workspace::new(td.path());

    // Build an 85 x 60 mm Cell 1-col figure with `bleed_mm = 3.0` (total bleed page = 91 x 66 mm)
    // and place a saturated Okabe-Ito blue full-bleed banner right in the bleed margin `[-3, -3, 91 x 10]`!
    let mut doc = FigSmithDocV1::new_empty(id("bleed-fig"), "Full-Bleed Plate", Preset::Cell1Col, 60.0);
    doc.artboard.width_mm = 85.0;
    doc.artboard.bleed_mm = 3.0;
    doc.theme = figsmith_core::schema::PaletteId::OkabeIto.theme();
    doc.layers[0].roots.push(id("bleed_banner"));
    doc.nodes.insert(
        id("bleed_banner"),
        SceneNode::Shape(ShapeNode {
            id: id("bleed_banner"),
            name: "Bleed Banner".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [-3.0, -3.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: ShapeKind::Rect,
            width_mm: 91.0,
            height_mm: 10.0,
            radius_mm: 0.0,
            corner_radius_mm: None,
            sides: None,
            inner_radius_ratio: None,
            fill: Some(Paint::new("#0072B2").unwrap()),
            stroke: None,
            stroke_pt: 0.0,
            stroke_dash: None,
            dash: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );

    let lowered = render::lower(
        &doc,
        &RenderInputs {
            catalog: None,
            workspace: Some(&ws),
            overlay: Overlay::None,
            report: None,
        },
    )
    .unwrap();
    assert!(
        lowered.svg.contains("width=\"91mm\" height=\"66mm\" viewBox=\"-3 -3 91 66\""),
        "lowered SVG must expand viewBox by bleed_mm: {}",
        &lowered.svg[..200]
    );

    // A. PDF export emits exact `/MediaBox [0, 0, 91mm_pt, 66mm_pt]`, `/BleedBox [0, 0, 91mm_pt, 66mm_pt]`,
    //    and `/TrimBox [3mm_pt, 3mm_pt, 88mm_pt, 63mm_pt]`!
    let enc_pdf = render::encode(&doc, &lowered.svg, ExportKind::Pdf, None, false).unwrap();
    assert!(enc_pdf.format_ok);
    let mb = extract_pdf_box(&enc_pdf.bytes, "/MediaBox");
    let bb = extract_pdf_box(&enc_pdf.bytes, "/BleedBox");
    let tb = extract_pdf_box(&enc_pdf.bytes, "/TrimBox");

    let exp_total_w = mm_to_pt(91.0);
    let exp_total_h = mm_to_pt(66.0);
    let exp_b = mm_to_pt(3.0);
    assert!((mb[0]).abs() < 0.02 && (mb[1]).abs() < 0.02);
    assert!((mb[2] - exp_total_w).abs() < 0.02 && (mb[3] - exp_total_h).abs() < 0.02, "{mb:?}");
    assert_eq!(mb, bb, "/BleedBox must match full bleed /MediaBox");
    assert!((tb[0] - exp_b).abs() < 0.02, "TrimBox x0 {} vs {}", tb[0], exp_b);
    assert!((tb[1] - exp_b).abs() < 0.02, "TrimBox y0 {} vs {}", tb[1], exp_b);
    assert!(
        (tb[2] - mm_to_pt(88.0)).abs() < 0.02,
        "TrimBox x1 {} vs {}",
        tb[2],
        mm_to_pt(88.0)
    );
    assert!(
        (tb[3] - mm_to_pt(63.0)).abs() < 0.02,
        "TrimBox y1 {} vs {}",
        tb[3],
        mm_to_pt(63.0)
    );

    // B. Clean SVG export preserves `viewBox="-3.000 -3.000 91.000 66.000"` + `data-trim-box-mm` + `data-bleed-mm`!
    let enc_svg = render::encode(&doc, &lowered.svg, ExportKind::Svg, None, false).unwrap();
    let svg_out = String::from_utf8(enc_svg.bytes).unwrap();
    assert!(
        svg_out.contains("width=\"91.000mm\" height=\"66.000mm\" viewBox=\"-3.000 -3.000 91.000 66.000\""),
        "{}",
        &svg_out[..320]
    );
    assert!(svg_out.contains("data-trim-box-mm=\"0 0 85.000 60.000\" data-bleed-mm=\"3.000\""));

    // C. PNG raster export renders the outer bleed pixel `(2, 2)` (at ~(-2.8mm, -2.8mm) in bleed margin)
    //    in `#0072B2` (`rgb(0, 114, 178)`) — proving bleed artwork is NEVER clipped at trim!
    let enc_png = render::encode(&doc, &lowered.svg, ExportKind::Png, Some(300), false).unwrap();
    let pm = tiny_skia::Pixmap::decode_png(&enc_png.bytes).unwrap();
    let expected_px_w = (91.0_f64 * 300.0 / 25.4).round() as u32;
    let expected_px_h = (66.0_f64 * 300.0 / 25.4).round() as u32;
    assert_eq!((pm.width(), pm.height()), (expected_px_w, expected_px_h));
    let bleed_corner_px = pm.pixel(2, 2).unwrap();
    assert_eq!(
        (bleed_corner_px.red(), bleed_corner_px.green(), bleed_corner_px.blue()),
        (0, 114, 178),
        "top-left bleed margin pixel (2, 2) must carry #0072B2 banner ink, not white trim clip!"
    );

    // D. EPS & TIFF exports also succeed cleanly on full-bleed artboards without AspectMismatch!
    let enc_eps = render::encode(&doc, &lowered.svg, ExportKind::Eps, None, false).unwrap();
    assert!(enc_eps.format_ok);
    let enc_tiff = render::encode(&doc, &lowered.svg, ExportKind::Tiff, Some(300), false).unwrap();
    assert!(enc_tiff.format_ok);
}
