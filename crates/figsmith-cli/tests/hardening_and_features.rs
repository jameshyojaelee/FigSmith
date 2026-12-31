//! FigSmith comprehensive security, auditor rigor, and feature regression tests
//! (`P0-FS-1`, `P1-FS-2..5`, `P2-FS-1..2`, `P2-FS-4..6`, Actionable `FIG-001..015` Remediation
//! Hints, and Structured `osi-handoff-v2` Panel Verification Summary).

use std::fs;
use std::sync::{Arc, Mutex};

use base64::Engine as _;
use figsmith_cli::biosuite_client::{
    discover, ingest_osi_handoff_v2_with_options, ingest_osi_handoff_v2_with_summary,
    summarize_document_linked_panels, CalibrationVerificationStatus, CleanDigestStatus,
};
use figsmith_cli::catalog::Catalog;
use figsmith_cli::copilot::{self, CopilotProvider};
use figsmith_cli::engine::{self, CachedSvgInspector, WorkspaceSources};
use figsmith_cli::mcp::FigSmithMcpServer;
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::{atomic_write, create_private_dir, CacheRead, Workspace};
use figsmith_core::auditor::{
    self, apply_fixes, audit, AuditInputs, CheckStatus, LinkedArtInspector, Reason, Rule, Severity,
    Target,
};
use figsmith_core::biosuite::{parse_descriptor, Peer, PrivacyPolicy};
use figsmith_core::commands::Session;
use figsmith_core::schema::{
    id, App, BoxMm, ConnectorKind, ConnectorNode, Corner, Endpoint, Evidence, FigSmithDocV1,
    GroupNode, HashHex, LinkedPanelNode, Media, Mime, Modality, Paint, Panel, Preset, RenderFormat,
    RenderSpec, Route, ScaleBarNode, ScaleUnit, SceneNode, Selector, SelectorKind, ShapeKind,
    ShapeNode, Source,
};
use figsmith_core::spatial::scale_bar_local_box;
use figsmith_core::{sha256_hex, FailureCode};
use serde_json::json;

fn tiny_png(w: u32, h: u32) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    pm.fill(tiny_skia::Color::from_rgba8(0, 114, 178, 255));
    pm.encode_png().unwrap()
}

fn base_doc(preset: Preset) -> FigSmithDocV1 {
    FigSmithDocV1::new_empty(id("hardening-doc"), "Hardening Test Plate", preset, 100.0)
}

#[test]
fn p0_fs_1_rejects_crlf_tokens_symlinks_unknown_fields_and_emits_panel_verification_summary() {
    // 1. CRLF / header smuggling / control chars in BioSuite descriptors must be rejected.
    let pid = std::process::id();
    for bad_tok in [
        "tok\r\nX-Evil: 1",
        "tok\ninjected",
        "tok with spaces",
        "tok\x00null",
        "",
    ] {
        let pstash_json = json!({"port": 47821, "token": bad_tok, "pid": pid});
        assert!(
            parse_descriptor(Peer::Pstash, serde_json::to_vec(&pstash_json).unwrap().as_slice())
                .is_err(),
            "token '{bad_tok:?}' must be rejected for Pstash"
        );
        let sig_json = json!({
            "version": "1",
            "wsUrl": "ws://127.0.0.1:47841/ws",
            "handoffToken": bad_tok,
            "pid": pid
        });
        assert!(
            parse_descriptor(Peer::Sigcurve, serde_json::to_vec(&sig_json).unwrap().as_slice())
                .is_err(),
            "handoffToken '{bad_tok:?}' must be rejected for SigCurve"
        );
    }

    let dir = tempfile::tempdir().unwrap();

    // 2. Symlinked parent directory (`~/.pstash -> real_dir`) rejected by `discover`.
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let real_pstash = dir.path().join("real_pstash");
        fs::create_dir_all(&real_pstash).unwrap();
        let desc = real_pstash.join("ws-bridge.json");
        fs::write(
            &desc,
            format!(r#"{{"port":47821,"token":"safe-token-123","pid":{pid}}}"#),
        )
        .unwrap();
        fs::set_permissions(&desc, fs::Permissions::from_mode(0o600)).unwrap();

        let fake_home = dir.path().join("fake_home");
        fs::create_dir_all(&fake_home).unwrap();
        std::os::unix::fs::symlink(&real_pstash, fake_home.join(".pstash")).unwrap();
        let err = discover(Peer::Pstash, &fake_home).unwrap_err();
        assert_eq!(err.code, FailureCode::Forbidden);
    }

    // 3. Valid `osi-handoff-v2` SVG handoff with `cleanSha256` + `styleContract` -> verified summary!
    let handoff_dir = dir.path().join("handoff_ok");
    fs::create_dir_all(handoff_dir.join("payload")).unwrap();
    let raw_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40"><metadata>strip-me</metadata><rect width="80" height="40" fill="#0072B2"/></svg>"##;
    fs::write(handoff_dir.join("payload/curve.svg"), raw_svg).unwrap();
    let raw_sha = sha256_hex(raw_svg);
    let osi_sanitized =
        figsmith_core::figsmith_svg::osi_canonical::sanitize_osi_svg(raw_svg).unwrap();
    let clean_sha = osi_sanitized.clean_sha256;

    let valid_env = json!({
        "schemaVersion": "osi-handoff-v2",
        "handoffId": "11111111-2222-4333-8444-555555555555",
        "fromApp": "sigcurve",
        "toApp": "figsmith",
        "payloadContract": "osi.panel.svg/1",
        "mimeType": "image/svg+xml",
        "label": "Dose-Response 4PL",
        "artifactId": "01950000-0000-7000-8000-000000000001",
        "fileName": "curve.svg",
        "sizeBytes": raw_svg.len(),
        "rawSha256": raw_sha,
        "cleanSha256": clean_sha,
        "calibration": {
            "status": "measured",
            "umPerPx": 0.25,
            "umPerExportedPx": 0.5,
            "renderedWidthPx": 800,
            "renderedHeightPx": 400
        },
        "styleContract": {
            "paletteId": "okabe-ito",
            "fontFloorPt": 7.0,
            "journalPreset": "nature-2col"
        },
        "provenance": {
            "sourceSha256": raw_sha,
            "rawInputSha256s": [clean_sha]
        },
        "createdAtIso": "2026-12-25T01:00:00Z"
    });
    fs::write(
        handoff_dir.join("envelope.json"),
        serde_json::to_vec_pretty(&valid_env).unwrap(),
    )
    .unwrap();

    let (_env, verified, summary) = ingest_osi_handoff_v2_with_summary(&handoff_dir).unwrap();
    assert!(summary.raw_digest_verified);
    assert_eq!(summary.clean_digest_status, CleanDigestStatus::VerifiedDeclared);
    assert!(summary.firewall_sanitized);
    assert!(summary.stripped_bytes > 0);
    assert_eq!(
        summary.calibration_status,
        CalibrationVerificationStatus::Measured
    );
    assert_eq!(summary.effective_um_per_px, Some(0.5));
    assert_eq!(summary.raw_input_count, 1);

    // Receipt must embed structured verification summary.
    let receipt: serde_json::Value =
        serde_json::from_slice(&fs::read(handoff_dir.join("receipts/figsmith.json")).unwrap())
            .unwrap();
    assert_eq!(receipt["verification"]["cleanDigestStatus"], "verified_declared");

    // 4. Tampered `cleanSha256` must fail with `HashMismatch` on `/cleanSha256`.
    let bad_clean_dir = dir.path().join("handoff_bad_clean");
    fs::create_dir_all(bad_clean_dir.join("payload")).unwrap();
    fs::write(bad_clean_dir.join("payload/curve.svg"), raw_svg).unwrap();
    let mut bad_clean_env = valid_env.clone();
    bad_clean_env["cleanSha256"] = json!("0".repeat(64));
    fs::write(
        bad_clean_dir.join("envelope.json"),
        serde_json::to_vec(&bad_clean_env).unwrap(),
    )
    .unwrap();
    let err = ingest_osi_handoff_v2_with_summary(&bad_clean_dir).unwrap_err();
    assert_eq!(err.code, FailureCode::HashMismatch);
    assert_eq!(err.pointer, "/cleanSha256");

    // 5. Strict cleanSha256 mode rejects omitted `cleanSha256` on SVG contract.
    let no_clean_dir = dir.path().join("handoff_no_clean");
    fs::create_dir_all(no_clean_dir.join("payload")).unwrap();
    fs::write(no_clean_dir.join("payload/curve.svg"), raw_svg).unwrap();
    let mut no_clean_env = valid_env.clone();
    no_clean_env.as_object_mut().unwrap().remove("cleanSha256");
    fs::write(
        no_clean_dir.join("envelope.json"),
        serde_json::to_vec(&no_clean_env).unwrap(),
    )
    .unwrap();
    assert!(
        ingest_osi_handoff_v2_with_options(&no_clean_dir, true, false).is_err(),
        "strict_clean_sha256 must reject omitted cleanSha256 on SVG contracts"
    );

    // 6. Unknown field in `envelope.json` rejected by `#[serde(deny_unknown_fields)]`, and
    // cross-field `calibration` / `styleContract` schema violations rejected.
    let unknown_dir = dir.path().join("handoff_unknown_field");
    fs::create_dir_all(unknown_dir.join("payload")).unwrap();
    fs::write(unknown_dir.join("payload/curve.svg"), raw_svg).unwrap();
    let mut unknown_env = valid_env.clone();
    unknown_env["unexpectedExtraKey"] = json!(true);
    fs::write(
        unknown_dir.join("envelope.json"),
        serde_json::to_vec(&unknown_env).unwrap(),
    )
    .unwrap();
    assert_eq!(
        ingest_osi_handoff_v2_with_summary(&unknown_dir)
            .unwrap_err()
            .code,
        FailureCode::InvalidInput
    );

    for bad_cal_or_style in [
        json!({"calibration": {"status": "refused", "umPerPx": 0.5}}),
        json!({"calibration": {"status": "measured", "umPerPx": null}}),
        json!({"calibration": {"status": "measured", "umPerPx": 0.0}}),
        json!({"calibration": {"status": "measured", "umPerPx": 0.5, "renderedWidthPx": 0}}),
        json!({"styleContract": {"paletteId": "okabe-ito", "fontFloorPt": 5.5}}),
    ] {
        let mut bad_env = valid_env.clone();
        for (k, v) in bad_cal_or_style.as_object().unwrap() {
            bad_env[k] = v.clone();
        }
        assert_eq!(
            figsmith_core::biosuite::verify_osi_handoff_v2_bytes(
                &serde_json::to_vec(&bad_env).unwrap(),
                raw_svg,
                false,
            )
            .unwrap_err()
            .code,
            FailureCode::InvalidInput,
            "invalid calibration/styleContract {bad_cal_or_style} must be rejected"
        );
    }

    // 7. Symlinked `envelope.json`, `payload/`, and `receipts/` are all rejected with `Forbidden`.
    #[cfg(unix)]
    {
        // (a) Symlinked envelope.json
        let sym_env_dir = dir.path().join("handoff_sym_env");
        fs::create_dir_all(sym_env_dir.join("payload")).unwrap();
        fs::write(sym_env_dir.join("payload/curve.svg"), raw_svg).unwrap();
        std::os::unix::fs::symlink(
            handoff_dir.join("envelope.json"),
            sym_env_dir.join("envelope.json"),
        )
        .unwrap();
        assert_eq!(
            ingest_osi_handoff_v2_with_summary(&sym_env_dir)
                .unwrap_err()
                .code,
            FailureCode::Forbidden
        );

        // (b) Symlinked payload/ directory
        let sym_pay_dir = dir.path().join("handoff_sym_payload");
        fs::create_dir_all(&sym_pay_dir).unwrap();
        fs::write(
            sym_pay_dir.join("envelope.json"),
            serde_json::to_vec(&valid_env).unwrap(),
        )
        .unwrap();
        std::os::unix::fs::symlink(handoff_dir.join("payload"), sym_pay_dir.join("payload"))
            .unwrap();
        assert_eq!(
            ingest_osi_handoff_v2_with_summary(&sym_pay_dir)
                .unwrap_err()
                .code,
            FailureCode::Forbidden
        );

        // (c) Symlinked receipts/ directory
        let sym_rec_dir = dir.path().join("handoff_sym_receipts");
        fs::create_dir_all(sym_rec_dir.join("payload")).unwrap();
        fs::write(sym_rec_dir.join("payload/curve.svg"), raw_svg).unwrap();
        fs::write(
            sym_rec_dir.join("envelope.json"),
            serde_json::to_vec(&valid_env).unwrap(),
        )
        .unwrap();
        let victim_dir = dir.path().join("victim_receipts");
        fs::create_dir_all(&victim_dir).unwrap();
        std::os::unix::fs::symlink(&victim_dir, sym_rec_dir.join("receipts")).unwrap();
        assert_eq!(
            ingest_osi_handoff_v2_with_summary(&sym_rec_dir)
                .unwrap_err()
                .code,
            FailureCode::Forbidden
        );
        assert!(
            !victim_dir.join("figsmith.json").exists(),
            "symlinked receipts/ must never be written through"
        );
    }

    // 8. Document-level panel verification summary reflects ingested handoff v2 panel.
    let ws = Workspace::new(dir.path());
    ws.cache_put(&verified.bytes).unwrap();
    fs::write(dir.path().join("curve_src.svg"), raw_svg).unwrap();
    let mut doc = base_doc(Preset::Nature2Col);
    doc.layers[0].roots.push(id("p1"));
    doc.nodes.insert(
        id("p1"),
        SceneNode::LinkedPanel(LinkedPanelNode {
            id: id("p1"),
            name: "Curve".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: id("p1"),
            width_mm: 60.0,
            height_mm: 30.0,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    doc.provenance.insert(
        id("p1"),
        Source {
            selector: Selector {
                app: App::Sigcurve,
                file: "curve_src.svg".into(),
                kind: SelectorKind::Plot,
                key: id("c1"),
                artifact_id: None,
            },
            render: RenderSpec {
                preset: Preset::Nature2Col,
                width_mm: 60.0,
                height_mm: 30.0,
                dpi: 300,
                format: RenderFormat::Svg,
            },
            history: vec![verified.evidence],
        },
    );
    let sources = WorkspaceSources { ws: &ws, doc: &doc };
    let doc_summary = summarize_document_linked_panels(&doc, Some(&sources));
    assert_eq!(doc_summary.total_bound_nodes, 1);
    assert_eq!(doc_summary.handoff_v2_nodes, 1);
    assert_eq!(doc_summary.calibrated_nodes, 1);
    assert_eq!(doc_summary.blocked_tampered_nodes, 0);
}

#[test]
fn p1_fs_2_3_4_and_p2_fs_2_6_auditor_math_row_order_inspector_cvd_strokes_and_remediation_hints() {
    let dir = tempfile::tempdir().unwrap();
    let ws = Workspace::new(dir.path());

    // --- P1-FS-2: Zero / NaN scale bar calibration never silently passes FIG-009 ---
    let mut d_bar = base_doc(Preset::Nature2Col);
    d_bar.layers[0].roots.extend([id("mic"), id("sb")]);
    d_bar.nodes.insert(
        id("mic"),
        SceneNode::LinkedPanel(LinkedPanelNode {
            id: id("mic"),
            name: "Microscopy".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: id("mic"),
            width_mm: 40.0,
            height_mm: 30.0,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let sb = ScaleBarNode {
        id: id("sb"),
        name: "Bar".into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        panel_id: id("mic"),
        length_um: 50.0,
        unit: ScaleUnit::Um,
        corner: Corner::Br,
        inset_mm: [2.0, 2.0],
        ink: Paint::new("stroke").unwrap(),
        stroke_pt: 1.0,
        font_pt: 7.0,
        blend_mode: None,
        visual_role: None,
        editorial_shader: None,
    };
    d_bar.nodes.insert(id("sb"), SceneNode::ScaleBar(sb.clone()));
    let png_bytes = tiny_png(400, 300);
    let png_sha = ws.cache_put(&png_bytes).unwrap();
    fs::write(dir.path().join("mic.png"), &png_bytes).unwrap();
    d_bar.provenance.insert(
        id("mic"),
        Source {
            selector: Selector {
                app: App::Local,
                file: "mic.png".into(),
                kind: SelectorKind::Image,
                key: id("m1"),
                artifact_id: None,
            },
            render: RenderSpec {
                preset: Preset::Nature2Col,
                width_mm: 40.0,
                height_mm: 30.0,
                dpi: 300,
                format: RenderFormat::Png,
            },
            history: vec![Evidence {
                source_sha256: png_sha.clone(),
                raw_input_sha256s: vec![],
                repro_script_sha256: None,
                app_version: "0.3.0".into(),
                modality: Modality::Fluorescence,
                audit: None,
                media: Media {
                    mime: Mime::Png,
                    sha256: png_sha,
                    bytes: png_bytes.len() as u64,
                    native_px: Some([400, 300]),
                    um_per_px: Some(0.0), // Corrupted zero um_per_px!
                    embedded_bar_verified: false,
                },
            }],
        },
    );
    assert!(
        scale_bar_local_box(&d_bar, &sb).is_none(),
        "zero um_per_px must return None from scale_bar_local_box"
    );

    // --- P1-FS-3: 0.05 mm row Y-offset passes FIG-007 LETTER & Resequence keeps left='a', right='b' ---
    let mut d_row = base_doc(Preset::Nature2Col);
    let mk_panel_group = |gid: &str, x: f64, y: f64, letter: &str, visible: bool| {
        SceneNode::Group(GroupNode {
            id: id(gid),
            name: gid.into(),
            visible,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [x, y],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            children: vec![id(&format!("{gid}_box"))],
            panel: Some(Panel {
                letter: letter.into(),
                label_pt: 8.0,
                frame: BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: 60.0,
                    h: 40.0,
                },
                offset_mm: [1.5, 4.0],
            }),
            clip_child_id: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            symbol_ref: None,
            repeat: None,
            boolean_op: None,
            visual_role: None,
            editorial_shader: None,
        })
    };
    let mk_child_shape = |sid: &str| {
        SceneNode::Shape(ShapeNode {
            id: id(sid),
            name: sid.into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [2.0, 2.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: ShapeKind::Rect,
            width_mm: 20.0,
            height_mm: 15.0,
            radius_mm: 0.0,
            fill: Some(Paint::new("#DCE7F3").unwrap()),
            stroke: Some(Paint::new("stroke").unwrap()),
            stroke_pt: 0.75,
            stroke_dash: None,
            corner_radius_mm: None,
            dash: None,
            sides: None,
            inner_radius_ratio: None,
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
        })
    };
    // Panel A at (5.0, 10.05) and Panel B at (95.0, 10.00): 0.05 mm difference <= 0.25 mm GRID!
    d_row.layers[0].roots.extend([id("pa"), id("pb"), id("phidden")]);
    d_row.nodes.insert(id("pa"), mk_panel_group("pa", 5.0, 10.05, "a", true));
    d_row.nodes.insert(id("pa_box"), mk_child_shape("pa_box"));
    d_row.nodes.insert(id("pb"), mk_panel_group("pb", 95.0, 10.00, "b", true));
    d_row.nodes.insert(id("pb_box"), mk_child_shape("pb_box"));
    // Hidden panel with duplicate letter "z" -> P2-FS-2 must exclude hidden panel from CAPTION!
    d_row
        .nodes
        .insert(id("phidden"), mk_panel_group("phidden", 5.0, 60.0, "z", false));
    d_row
        .nodes
        .insert(id("phidden_box"), mk_child_shape("phidden_box"));
    d_row.caption_panel_refs = Some(vec!["a".into(), "b".into()]);

    let rep_aligned = engine::run_audit(&d_row, 0, Target::svg(), &ws, None, false).unwrap();
    assert!(
        rep_aligned.codes(Rule::Fig007).is_empty(),
        "0.05 mm row jitter must NOT fail FIG-007 LETTER: {:?}",
        rep_aligned.codes(Rule::Fig007)
    );
    assert!(
        !rep_aligned.codes(Rule::Fig015).contains(&"CAPTION"),
        "Hidden panel must be excluded from FIG-015 CAPTION: {:?}",
        rep_aligned.codes(Rule::Fig015)
    );

    // Swap letters ("b" on left, "a" on right) and verify Resequence restores "a" on left, "b" on right!
    if let Some(SceneNode::Group(g)) = d_row.nodes.get_mut(&id("pa")) {
        g.panel.as_mut().unwrap().letter = "b".into();
    }
    if let Some(SceneNode::Group(g)) = d_row.nodes.get_mut(&id("pb")) {
        g.panel.as_mut().unwrap().letter = "a".into();
    }
    let rep_swapped = engine::run_audit(&d_row, 0, Target::svg(), &ws, None, false).unwrap();
    let letter_finding = rep_swapped
        .errors
        .iter()
        .find(|f| f.rule == Rule::Fig007 && f.code.as_str() == "LETTER")
        .expect("swapped letters trigger LETTER");
    // Verify actionable remediation hint on FIG-007 finding!
    let rem = letter_finding.remediation.as_ref().expect("remediation hint present");
    assert!(rem.auto_fixable);
    assert_eq!(rem.tool.as_deref(), Some("apply_audit_fixes"));
    assert!(!rem.hint.is_empty());

    let fix_id = letter_finding.fix.as_ref().unwrap().id.clone();
    let mut sess = Session::open(d_row).unwrap();
    let (_, rep_fixed) = apply_fixes(&mut sess, &rep_swapped, &[fix_id], &AuditInputs::default()).unwrap();
    assert!(rep_fixed.codes(Rule::Fig007).is_empty());
    let SceneNode::Group(ga) = &sess.document().nodes[&id("pa")] else { panic!() };
    let SceneNode::Group(gb) = &sess.document().nodes[&id("pb")] else { panic!() };
    assert_eq!(ga.panel.as_ref().unwrap().letter, "a");
    assert_eq!(gb.panel.as_ref().unwrap().letter, "b");

    // --- P1-FS-4: Uninspected linked SVG marks FIG-003 & FIG-008 Incomplete, and CachedSvgInspector
    //     handles single quotes, XML comments, transforms, canonical THIN, and embedded raster boxes ---
    let embedded_png = tiny_png(60, 120); // 1:2 aspect placed in 1:1 sub-box -> STRETCH + LOW_DPI!
    let embedded_b64 = base64::engine::general_purpose::STANDARD.encode(&embedded_png);
    let tricky_svg = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
            <!-- <path stroke-width="0.01" fill="#FF0000"/> <text font-size="1">ignored</text> -->
            <g transform="scale(0.5)">
                <path d="M0 0 L50 50" stroke='#0072B2' stroke-width='0.8' fill='none'/>
            </g>
            <image x="10" y="10" width="50" height="50" href="data:image/png;base64,{embedded_b64}"/>
        </svg>"##
    );
    let svg_sha = ws.cache_put(tricky_svg.as_bytes()).unwrap();
    fs::write(dir.path().join("tricky.svg"), tricky_svg.as_bytes()).unwrap();

    let insp = CachedSvgInspector { ws: &ws };
    let art = insp.inspect(&svg_sha).expect("roxmltree inspector parses SVG");
    // XML comment `font-size="1"` and `stroke-width="0.01"` were skipped!
    assert_eq!(art.min_font_pt, None);
    // Single-quoted `stroke-width='0.8'` (0.8 px = 0.6 pt) * scale(0.5) = 0.3 pt!
    let sw = art.min_stroke_pt.expect("single-quoted stroke-width detected");
    assert!((sw - 0.3).abs() < 1e-6, "expected 0.3 pt effective stroke, got {sw}");
    assert_eq!(art.embedded_raster_boxes.len(), 1);
    assert!((art.embedded_raster_boxes[0].frac_w - 0.5).abs() < 1e-6);

    let mut d_svg = base_doc(Preset::Nature2Col);
    d_svg.layers[0].roots.push(id("svgp"));
    d_svg.nodes.insert(
        id("svgp"),
        SceneNode::LinkedPanel(LinkedPanelNode {
            id: id("svgp"),
            name: "SVG Panel".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: id("svgp"),
            width_mm: 50.0,
            height_mm: 50.0,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    d_svg.provenance.insert(
        id("svgp"),
        Source {
            selector: Selector {
                app: App::Local,
                file: "tricky.svg".into(),
                kind: SelectorKind::Panel,
                key: id("s1"),
                artifact_id: None,
            },
            render: RenderSpec {
                preset: Preset::Nature2Col,
                width_mm: 50.0,
                height_mm: 50.0,
                dpi: 300,
                format: RenderFormat::Svg,
            },
            history: vec![Evidence {
                source_sha256: svg_sha.clone(),
                raw_input_sha256s: vec![],
                repro_script_sha256: None,
                app_version: "0.3.0".into(),
                modality: Modality::Plot,
                audit: None,
                media: Media {
                    mime: Mime::Svg,
                    sha256: svg_sha,
                    bytes: tricky_svg.len() as u64,
                    native_px: None,
                    um_per_px: None,
                    embedded_bar_verified: false,
                },
            }],
        },
    );

    // Without linked_art inspector, BOTH FIG-003 and FIG-008 must report Incomplete(MissingEngine)!
    let rep_no_insp = audit(&d_svg, Target::svg(), &AuditInputs::default()).unwrap();
    assert_eq!(
        (rep_no_insp.check(Rule::Fig003).status, rep_no_insp.check(Rule::Fig003).reason),
        (CheckStatus::Incomplete, Some(Reason::MissingEngine))
    );
    assert_eq!(
        (rep_no_insp.check(Rule::Fig008).status, rep_no_insp.check(Rule::Fig008).reason),
        (CheckStatus::Incomplete, Some(Reason::MissingEngine))
    );

    // With full CLI engine, FIG-008 emits canonical `"THIN"` (never `"THIN_STROKE"`) and FIG-003
    // catches BOTH `"LOW_DPI"` and `"STRETCH"` on the embedded raster!
    let rep_full_svg = engine::run_audit(&d_svg, 0, Target::svg(), &ws, None, false).unwrap();
    assert!(rep_full_svg.codes(Rule::Fig008).contains(&"THIN"));
    assert!(!rep_full_svg.codes(Rule::Fig008).contains(&"THIN_STROKE"));
    assert!(rep_full_svg.codes(Rule::Fig003).contains(&"LOW_DPI"));
    assert!(rep_full_svg.codes(Rule::Fig003).contains(&"STRETCH"));

    // --- P2-FS-6: Red & green Connectors trigger FIG-004 CVD / RED_GREEN ---
    let mut d_conn = base_doc(Preset::Nature2Col);
    d_conn
        .layers[0]
        .roots
        .extend([id("n1"), id("n2"), id("n3"), id("c_red"), id("c_green")]);
    for (nid, x) in [("n1", 10.0), ("n2", 50.0), ("n3", 90.0)] {
        let mut sh = mk_child_shape(nid);
        if let SceneNode::Shape(s) = &mut sh {
            s.origin_mm = [x, 20.0];
            s.fill = Some(Paint::new("#F8F6F1").unwrap()); // neutral stone fill
        }
        d_conn.nodes.insert(id(nid), sh);
    }
    d_conn.nodes.insert(
        id("c_red"),
        SceneNode::Connector(ConnectorNode {
            id: id("c_red"),
            name: "Red Arrow".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint {
                node_id: id("n1"),
                port: id("east"),
            },
            to: Endpoint {
                node_id: id("n2"),
                port: id("west"),
            },
            kind: ConnectorKind::Activation,
            route: Route::Straight,
            stroke: Paint::new("#DC2626").unwrap(),
            stroke_pt: 1.0,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    d_conn.nodes.insert(
        id("c_green"),
        SceneNode::Connector(ConnectorNode {
            id: id("c_green"),
            name: "Green Arrow".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            from: Endpoint {
                node_id: id("n2"),
                port: id("east"),
            },
            to: Endpoint {
                node_id: id("n3"),
                port: id("west"),
            },
            kind: ConnectorKind::Activation,
            route: Route::Straight,
            stroke: Paint::new("#16B826").unwrap(),
            stroke_pt: 1.0,
            bend_mm: None,
            badge: None,
            blend_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let rep_conn = engine::run_audit(&d_conn, 0, Target::svg(), &ws, None, false).unwrap();
    assert!(
        rep_conn.codes(Rule::Fig004).contains(&"RED_GREEN"),
        "Red + green connectors must trigger FIG-004 RED_GREEN: {:?}",
        rep_conn.codes(Rule::Fig004)
    );

    // Every single finding across all test reports carries an actionable `remediation` hint!
    for rep in [&rep_swapped, &rep_full_svg, &rep_conn] {
        for f in rep.all_findings() {
            let r = f
                .remediation
                .as_ref()
                .unwrap_or_else(|| panic!("missing remediation on {:?} {}", f.rule, f.code));
            assert!(
                !r.hint.trim().is_empty(),
                "empty remediation hint on {:?} {}",
                f.rule,
                f.code
            );
            if f.severity != Severity::Info {
                assert!(
                    r.tool.is_some() || r.parameter.is_some(),
                    "error/warning finding {:?} {} must suggest a concrete tool or parameter",
                    f.rule,
                    f.code
                );
            }
        }
    }
    let _ = auditor::PANEL_ROW_TOLERANCE_MM;
}

#[test]
fn p1_fs_5_and_p2_fs_1_4_5_workspace_cache_jsonrpc_copilot_and_tiff_extension() {
    let dir = tempfile::tempdir().unwrap();
    let ws = Workspace::new(dir.path());

    // --- P1-FS-5: Workspace::cache_get & create_private_dir refuse symlinks and enforce 0700 ---
    let h1 = ws.cache_put(b"verified-blob").unwrap();
    assert_eq!(ws.cache_get(&h1), CacheRead::Ok(b"verified-blob".to_vec()));

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let cache_mode = fs::symlink_metadata(ws.cache_dir())
            .unwrap()
            .permissions()
            .mode()
            & 0o777;
        assert_eq!(cache_mode, 0o700, ".figsmith-cache must be 0700");

        let victim = dir.path().join("victim.txt");
        fs::write(&victim, b"secret").unwrap();
        let fake_hash = HashHex::new(sha256_hex(b"secret")).unwrap();
        std::os::unix::fs::symlink(&victim, ws.cache_dir().join(fake_hash.as_str())).unwrap();
        assert_eq!(
            ws.cache_get(&fake_hash),
            CacheRead::Mismatch,
            "symlinked cache entry must be rejected by O_NOFOLLOW"
        );

        let sym_dir = dir.path().join("sym_priv");
        let target_dir = dir.path().join("real_target");
        fs::create_dir_all(&target_dir).unwrap();
        std::os::unix::fs::symlink(&target_dir, &sym_dir).unwrap();
        assert!(
            create_private_dir(&sym_dir).is_err(),
            "create_private_dir must reject symlink leaf"
        );
        assert!(
            create_private_dir(&sym_dir.join("nested")).is_err(),
            "create_private_dir must reject symlink ancestor"
        );

        let nested_priv = dir.path().join("new_parent").join("new_child");
        create_private_dir(&nested_priv).unwrap();
        assert_eq!(
            fs::symlink_metadata(dir.path().join("new_parent"))
                .unwrap()
                .permissions()
                .mode()
                & 0o777,
            0o700
        );
        assert_eq!(
            fs::symlink_metadata(&nested_priv)
                .unwrap()
                .permissions()
                .mode()
                & 0o777,
            0o700
        );
        assert!(
            atomic_write(&sym_dir.join("sub").join("out.bin"), b"nope").is_err(),
            "atomic_write must reject intermediate symlink ancestor before create_dir_all"
        );
        let dangling_sym = dir.path().join("dangling_sym");
        std::os::unix::fs::symlink(dir.path().join("nonexistent_dir"), &dangling_sym).unwrap();
        assert!(
            atomic_write(&dangling_sym.join("sub").join("out.bin"), b"nope").is_err(),
            "atomic_write must reject dangling symlink ancestor before create_dir_all"
        );
    }

    // --- P2-FS-1: JSON-RPC 2.0 strict envelope enforcement ---
    let mut harness = Harness::new(
        Workspace::new(dir.path()),
        Catalog::discover(&[]),
        PrivacyPolicy::default(),
    );
    // Test P2-FS-5 `.tiff` / `.TIFF` extension acceptance first while we own `harness` mutably.
    harness
        .call(
            "create_journal_plate",
            &json!({
                "documentId": "tiff-doc",
                "title": "TIFF Export",
                "preset": "nature-2col",
                "heightMm": 60.0,
                "rows": 1,
                "cols": 1,
                "marginMm": 4.0,
                "gapMm": 4.0
            }),
        )
        .unwrap()
        .unwrap();
    harness
        .call(
            "export_figure",
            &json!({
                "documentId": "tiff-doc",
                "rev": 0,
                "file": "exports/plate.tiff",
                "target": {"format": "tiff", "dpi": 300},
                "allowWarnings": true
            }),
        )
        .unwrap()
        .expect("export_figure must accept standard .tiff extension");
    assert!(dir.path().join("exports/plate.tiff").is_file());

    let srv = FigSmithMcpServer::new(Arc::new(Mutex::new(harness)));
    for malformed in [
        json!({}),
        json!({"method": "ping"}),
        json!({"jsonrpc": "1.0", "id": 1, "method": "ping"}),
        json!({"jsonrpc": "2.0"}),
        json!({"jsonrpc": "2.0", "id": [1, 2], "method": "ping"}),
    ] {
        let (status, body) = srv.handle_jsonrpc_value(&malformed);
        assert_eq!(status, 200);
        assert_eq!(
            body.as_ref().unwrap()["error"]["code"],
            json!(-32600),
            "malformed JSON-RPC {malformed} must return -32600, got {body:?}"
        );
    }
    // Valid JSON-RPC 2.0 notification returns (202, None).
    assert_eq!(
        srv.handle_jsonrpc_value(&json!({"jsonrpc": "2.0", "method": "notifications/initialized"})),
        (202, None)
    );

    // --- P2-FS-4: Copilot secret redaction (including multiple Bearer occurrences), quoted Codex TOML config, and Gemini effort diagnostic ---
    let leaked = "Authorization: Bearer super_secret_tok123 retry Bearer second_secret_tok456 OPENAI_API_KEY=sk-proj-1234567890abcdef key=AIzaSyA1234567890123456789012345";
    let scrubbed = copilot::redact_cli_secrets(leaked);
    assert!(!scrubbed.contains("super_secret_tok123"));
    assert!(!scrubbed.contains("second_secret_tok456"));
    assert!(!scrubbed.contains("sk-proj-1234567890abcdef"));
    assert!(!scrubbed.contains("AIzaSyA1234567890123456789012345"));
    assert_eq!(scrubbed.matches("Bearer [REDACTED]").count(), 2);

    let fake_bins = dir.path().join("fake_bins");
    fs::create_dir_all(&fake_bins).unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        for bin in ["codex", "gemini"] {
            let p = fake_bins.join(bin);
            fs::write(&p, b"#!/bin/sh\nexit 0\n").unwrap();
            fs::set_permissions(&p, fs::Permissions::from_mode(0o755)).unwrap();
        }
        let codex_dry = copilot::run_prompt_with_effort(
            CopilotProvider::Codex,
            "check layout",
            Some("gpt-5"),
            Some("max"),
            PrivacyPolicy::default(),
            true,
            std::slice::from_ref(&fake_bins),
        )
        .unwrap();
        assert!(
            codex_dry
                .args
                .contains(&"model_reasoning_effort=\"xhigh\"".to_string()),
            "Codex TOML override must quote string value: {:?}",
            codex_dry.args
        );

        let gemini_dry = copilot::run_prompt_with_effort(
            CopilotProvider::Gemini,
            "check layout",
            None,
            Some("high"),
            PrivacyPolicy::default(),
            true,
            std::slice::from_ref(&fake_bins),
        )
        .unwrap();
        assert!(
            gemini_dry.stderr.contains("Gemini CLI does not expose a reasoning-effort flag"),
            "Gemini effort drop must emit diagnostic note: {}",
            gemini_dry.stderr
        );
    }
}
