//! Phase 0 P0 & OSI v2 regression suite for FigSmith (`P0-FS-1` through `P0-FS-6`).

use std::fs;
use std::path::PathBuf;

use base64::Engine as _;
use figsmith_cli::biosuite_client::{
    discover, ingest_osi_handoff_v2, is_pid_alive, verify_transfer, Transfer,
};
use figsmith_cli::catalog::Catalog;
use figsmith_cli::engine;
use figsmith_cli::install_agent::{run_install_with_claude_dir, AgentHost, InstallOptions};
use figsmith_cli::mcp::FigSmithMcpServer;
use figsmith_cli::render::{self, Overlay, RenderInputs};
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::Workspace;
use figsmith_core::auditor::{CheckStatus, Rule, Target};
use figsmith_core::biosuite::{Peer, Privacy, PrivacyPolicy};
use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_core::schema::{
    id, App, Evidence, HashHex, Media, Mime, Modality, Preset, RenderFormat, RenderSpec, Selector,
    SelectorKind,
};
use figsmith_core::sha256_hex;
use serde_json::json;

fn tiny_png_bytes(w: u32, h: u32) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    pm.fill(tiny_skia::Color::from_rgba8(0, 114, 178, 255));
    pm.encode_png().unwrap()
}

#[test]
fn p0_fs_1_scopes_linked_panel_css_and_preserves_uniform_aspect_ratio() {
    let dir = tempfile::tempdir().unwrap();
    let ws = Workspace::new(dir.path());

    // Panel A has an unscoped `<style>` that would otherwise leak globally onto sibling panels.
    let svg_a = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"><style>text { fill: #E69F00; } .bar, #mainRect { stroke: #0072B2; }</style><rect id="mainRect" class="bar" width="200" height="100" fill="#56B4E9"/><text x="10" y="20" font-size="10">Panel A</text></svg>"##;
    let svg_b = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><style>text { fill: #009E73; }</style><circle cx="50" cy="50" r="40" fill="#0072B2"/><text x="10" y="20" font-size="10">Panel B</text></svg>"##;
    fs::write(dir.path().join("panel_a.svg"), svg_a).unwrap();
    fs::write(dir.path().join("panel_b.svg"), svg_b).unwrap();

    let mut h = Harness::new(ws.clone(), Catalog::discover(&[]), PrivacyPolicy::default());
    h.call(
        "create_journal_plate",
        &json!({
            "documentId": "p0-css",
            "title": "CSS Scope & Aspect",
            "preset": "nature-2col",
            "heightMm": 120.0,
            "rows": 1,
            "cols": 2,
            "marginMm": 4.0,
            "gapMm": 4.0
        }),
    )
    .unwrap()
    .unwrap();

    // Place 2:1 SVG inside a 1:1 60x60 box -> must preserve aspect uniformly (never stretch 2x!).
    h.call(
        "link_biosuite_panel",
        &json!({
            "documentId": "p0-css",
            "rev": 0,
            "nodeId": "panelA",
            "layerId": "main",
            "originMm": [5.0, 10.0],
            "widthMm": 60.0,
            "heightMm": 60.0,
            "selector": {"app": "local", "file": "panel_a.svg", "kind": "panel", "key": "a"},
            "dpi": 300,
            "format": "svg"
        }),
    )
    .unwrap()
    .unwrap();
    h.call(
        "link_biosuite_panel",
        &json!({
            "documentId": "p0-css",
            "rev": 1,
            "nodeId": "panelB",
            "layerId": "main",
            "originMm": [80.0, 10.0],
            "widthMm": 60.0,
            "heightMm": 60.0,
            "selector": {"app": "local", "file": "panel_b.svg", "kind": "panel", "key": "b"},
            "dpi": 300,
            "format": "svg"
        }),
    )
    .unwrap()
    .unwrap();

    let doc = &h.branch("p0-css").unwrap().doc;
    let inputs = RenderInputs {
        workspace: Some(&h.ws),
        catalog: Some(&h.catalog),
        overlay: Overlay::None,
        report: None,
    };
    let lowered = render::lower(doc, &inputs).unwrap();
    assert!(
        lowered.svg.contains("#panelA text"),
        "Panel A CSS must be scoped to #panelA: {}",
        lowered.svg
    );
    assert!(
        lowered.svg.contains("#panelA #panelA-mainRect"),
        "Panel A internal ID selectors must be prefixed: {}",
        lowered.svg
    );
    assert!(
        lowered.svg.contains("#panelB text"),
        "Panel B CSS must be scoped to #panelB: {}",
        lowered.svg
    );
    assert!(
        lowered.svg.contains("preserveAspectRatio=\"xMidYMid meet\""),
        "Linked SVG must scale uniformly with preserveAspectRatio=xMidYMid meet"
    );
    assert!(
        !lowered.svg.contains("scale(0.3 0.6)"),
        "Non-uniform stretching transform must never be emitted"
    );
}

#[test]
fn p0_fs_2_firewall_blocks_switch_and_metadata_script_and_stores_only_clean_xml() {
    let cfg = FirewallConfig::default();
    let switch_xss = r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><switch><script>alert(1)</script></switch></svg>"#;
    assert!(
        sanitize_and_validate(switch_xss, &cfg).is_err(),
        "<switch><script> must be rejected"
    );

    let meta_xss = r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><metadata><script>alert(1)</script></metadata><rect width="10" height="10"/></svg>"#;
    assert!(
        sanitize_and_validate(meta_xss, &cfg).is_err(),
        "<metadata><script> must be rejected"
    );

    // Benign metadata must be stripped and ONLY clean_xml stored by verify_transfer.
    let raw_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><metadata><title>strip-me-sentinel</title></metadata><rect width="40" height="40" fill="#0072B2"/></svg>"##;
    let raw_bytes = raw_svg.as_bytes();
    let raw_sha = HashHex::new(sha256_hex(raw_bytes)).unwrap();
    let sel = Selector {
        app: App::Sigcurve,
        file: "stats/curve.sigcurve.json".into(),
        kind: SelectorKind::Plot,
        key: id("curve-1"),
        artifact_id: Some(id("art-1")),
    };
    let spec = RenderSpec {
        preset: Preset::Nature2Col,
        width_mm: 60.0,
        height_mm: 40.0,
        dpi: 300,
        format: RenderFormat::Svg,
    };
    let transfer = Transfer {
        request_id: "req-clean".into(),
        selector: sel.clone(),
        render: spec.clone(),
        evidence: Evidence {
            source_sha256: raw_sha.clone(),
            raw_input_sha256s: vec![],
            repro_script_sha256: None,
            app_version: "1.0.0".into(),
            modality: Modality::Plot,
            audit: Some(vec![]),
            media: Media {
                mime: Mime::Svg,
                sha256: raw_sha.clone(),
                bytes: raw_bytes.len() as u64,
                native_px: None,
                um_per_px: None,
                embedded_bar_verified: false,
            },
        },
        body_base64: base64::engine::general_purpose::STANDARD.encode(raw_bytes),
    };
    let verified = verify_transfer(&transfer, &sel, &spec).unwrap();
    let stored = std::str::from_utf8(&verified.bytes).unwrap();
    assert!(
        !stored.contains("strip-me-sentinel") && !stored.contains("<metadata"),
        "Stored bytes must be clean_xml only"
    );
    assert_eq!(verified.raw_sha256, raw_sha.as_str());
    assert_eq!(verified.clean_sha256, verified.evidence.media.sha256.as_str());
    assert_ne!(verified.raw_sha256, verified.clean_sha256);
}

#[test]
fn p0_fs_3_audits_linked_svg_colors_embedded_rasters_and_honest_fig013_scope() {
    let dir = tempfile::tempdir().unwrap();
    let ws = Workspace::new(dir.path());

    // Linked SVG with red + green categorical colors AND a low-DPI embedded raster (`osi.panel.svg-raster/1`).
    let low_png = tiny_png_bytes(64, 64);
    let low_b64 = base64::engine::general_purpose::STANDARD.encode(&low_png);
    let flow_svg = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><image x="0" y="0" width="100" height="100" href="data:image/png;base64,{low_b64}"/><rect x="5" y="5" width="20" height="20" fill="#FF0000"/><rect x="30" y="5" width="20" height="20" fill="#00AA00"/></svg>"##
    );
    fs::write(dir.path().join("flow_density.svg"), &flow_svg).unwrap();
    fs::write(dir.path().join("blot.png"), tiny_png_bytes(600, 400)).unwrap();

    let mut h = Harness::new(ws.clone(), Catalog::discover(&[]), PrivacyPolicy::default());
    h.call(
        "create_journal_plate",
        &json!({
            "documentId": "p0-audit",
            "title": "Linked Audit",
            "preset": "nature-2col",
            "heightMm": 120.0,
            "rows": 1,
            "cols": 2,
            "marginMm": 4.0,
            "gapMm": 4.0
        }),
    )
    .unwrap()
    .unwrap();
    h.call(
        "link_biosuite_panel",
        &json!({
            "documentId": "p0-audit",
            "rev": 0,
            "nodeId": "flowPanel",
            "layerId": "main",
            "originMm": [5.0, 10.0],
            "widthMm": 60.0,
            "heightMm": 60.0,
            "selector": {"app": "local", "file": "flow_density.svg", "kind": "panel", "key": "f1"},
            "dpi": 300,
            "format": "svg"
        }),
    )
    .unwrap()
    .unwrap();
    h.call(
        "link_biosuite_panel",
        &json!({
            "documentId": "p0-audit",
            "rev": 1,
            "nodeId": "blotPanel",
            "layerId": "main",
            "originMm": [75.0, 10.0],
            "widthMm": 50.0,
            "heightMm": 33.333,
            "selector": {"app": "local", "file": "blot.png", "kind": "image", "key": "b1"},
            "dpi": 300,
            "format": "png"
        }),
    )
    .unwrap()
    .unwrap();

    let doc = &h.branch("p0-audit").unwrap().doc;
    let rep = engine::run_audit(doc, 2, Target::svg(), &h.ws, None, false).unwrap();

    // FIG-004 must audit linked SVG colors (never NotApplicable) and catch RED_GREEN.
    assert_eq!(rep.check(Rule::Fig004).status, CheckStatus::Complete);
    assert!(
        rep.codes(Rule::Fig004).contains(&"RED_GREEN"),
        "FIG-004 must catch red/green inside linked SVG panels: {:?}",
        rep.codes(Rule::Fig004)
    );

    // FIG-003 must inspect embedded rasters in `osi.panel.svg-raster/1` SVGs (64 px over 60 mm ~= 27 DPI < 300).
    assert!(
        rep.codes(Rule::Fig003).contains(&"LOW_DPI"),
        "FIG-003 must catch low-DPI embedded raster inside linked SVG: {:?}",
        rep.codes(Rule::Fig003)
    );

    // FIG-013 must disclose cross-panel-only scope rather than overclaiming intra-panel seam screening.
    assert!(
        rep.codes(Rule::Fig013).contains(&"SCOPE_CROSS_PANEL_ONLY"),
        "FIG-013 must emit honest scope info: {:?}",
        rep.codes(Rule::Fig013)
    );

    // Deleting `.figsmith-cache/` immediately forces FIG-004 to `Incomplete` because the sanitized
    // SVG cache digest differs from raw `flow_density.svg` (raw source is never served when digests
    // differ). `blot.png` is byte-identical to its verified media digest (fresh Git checkout case),
    // so FIG-013 remains `Complete` until `blot.png` is also unavailable, at which point FIG-013
    // MUST become `Incomplete` (never Complete / NotApplicable).
    fs::remove_dir_all(h.ws.cache_dir()).unwrap();
    let rep_no_cache = engine::run_audit(doc, 2, Target::svg(), &h.ws, None, false).unwrap();
    assert_eq!(rep_no_cache.check(Rule::Fig004).status, CheckStatus::Incomplete);
    assert_eq!(rep_no_cache.check(Rule::Fig013).status, CheckStatus::Complete);

    fs::remove_file(dir.path().join("blot.png")).unwrap();
    let rep_missing = engine::run_audit(doc, 2, Target::svg(), &h.ws, None, false).unwrap();
    assert_eq!(rep_missing.check(Rule::Fig004).status, CheckStatus::Incomplete);
    assert_eq!(rep_missing.check(Rule::Fig013).status, CheckStatus::Incomplete);
}

#[test]
fn p0_fs_4_pid_liveness_dynamic_port_and_osi_handoff_v2() {
    let dir = tempfile::tempdir().unwrap();
    let pstash_dir = dir.path().join(".pstash");
    fs::create_dir_all(&pstash_dir).unwrap();
    let desc_path = pstash_dir.join("ws-bridge.json");

    // Dead PID (unlikely 999999) must be rejected before returning bearer token.
    let dead_pid = 999_999u32;
    assert!(!is_pid_alive(dead_pid));
    fs::write(
        &desc_path,
        format!(r#"{{"port":47999,"token":"secret-tok","pid":{dead_pid}}}"#),
    )
    .unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&desc_path, fs::Permissions::from_mode(0o600)).unwrap();
    }
    assert!(
        discover(Peer::Pstash, dir.path()).is_err(),
        "Dead peer PID must be refused before returning bearer token"
    );

    // Live PID with dynamic fallback port 47999 must succeed!
    let live_pid = std::process::id();
    assert!(is_pid_alive(live_pid));
    fs::write(
        &desc_path,
        format!(r#"{{"port":47999,"token":"secret-tok","pid":{live_pid}}}"#),
    )
    .unwrap();
    let desc = discover(Peer::Pstash, dir.path()).unwrap();
    assert_eq!(desc.port, 47999);
    assert_eq!(desc.pid, live_pid);

    // osi-handoff-v2 Vault ingestion + clean_xml + umPerExportedPx + receipt write
    let handoff_dir = dir.path().join("Handoff").join("uuid-1");
    fs::create_dir_all(handoff_dir.join("payload")).unwrap();
    let raw_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40"><metadata>strip</metadata><rect width="80" height="40" fill="#0072B2"/></svg>"##;
    fs::write(handoff_dir.join("payload/plot.svg"), raw_svg).unwrap();
    let raw_sha = sha256_hex(raw_svg);
    let env_json = json!({
        "schemaVersion": "osi-handoff-v2",
        "handoffId": "uuid-1",
        "fromApp": "bondsmith",
        "toApp": "figsmith",
        "payloadContract": "osi.panel.svg/1",
        "mimeType": "image/svg+xml",
        "label": "NMR Spectrum",
        "artifactId": "art-nmr-1",
        "fileName": "plot.svg",
        "sizeBytes": raw_svg.len(),
        "rawSha256": raw_sha,
        "calibration": { "umPerPx": 0.5, "umPerExportedPx": 1.0, "status": "measured" },
        "provenance": { "sourceSha256": raw_sha, "rawInputSha256s": [] },
        "createdAtIso": "2026-12-23T15:00:00Z"
    });
    fs::write(
        handoff_dir.join("envelope.json"),
        serde_json::to_vec_pretty(&env_json).unwrap(),
    )
    .unwrap();
    let (env, verified) = ingest_osi_handoff_v2(&handoff_dir).unwrap();
    assert_eq!(env.from_app, "bondsmith");
    assert_eq!(verified.evidence.media.um_per_px, Some(1.0));
    assert!(!String::from_utf8_lossy(&verified.bytes).contains("<metadata"));
    assert!(handoff_dir.join("receipts/figsmith.json").exists());
}

#[test]
fn p0_fs_5_mcp_schema_pruned_unknown_arg_suggestions_and_open_studio_slugs() {
    // 1. Pruned tools/list JSON size must be compact (< 70 KB, ~12k tokens vs previous ~400 KB).
    let tools = FigSmithMcpServer::tools_list();
    assert_eq!(tools.len(), 38);
    let serialized = serde_json::to_string(&tools).unwrap();
    assert!(
        serialized.len() < 70_000,
        "tools/list schema must be pruned under 70 KB (got {} bytes)",
        serialized.len()
    );

    // 2. Closed-schema unknown argument rejection emits OSI UNKNOWN_ARGUMENT + didYouMean.
    let dir = tempfile::tempdir().unwrap();
    let mut h = Harness::new(
        Workspace::new(dir.path()),
        Catalog::discover(&[]),
        PrivacyPolicy::default(),
    );
    let err = h
        .call("search_icons", &json!({"qurey": "receptor", "zeroOnly": false, "limit": 5}))
        .unwrap()
        .unwrap_err();
    let err_json = err.to_json();
    assert_eq!(err_json["executed"], json!(false));
    assert_eq!(err_json["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_json["unknownArgument"], json!("qurey"));
    assert!(
        err_json["didYouMean"]
            .as_array()
            .unwrap()
            .iter()
            .any(|v| v == "query"),
        "expected didYouMean to suggest 'query', got {:?}",
        err_json["didYouMean"]
    );

    // 3. Open studio slug (`bondsmith`, `cytocount`, custom `elisa-lab`) + `vault://` + `artifactId`.
    fs::create_dir_all(dir.path().join("Figures")).unwrap();
    fs::write(
        dir.path().join("Figures/nmr.svg"),
        r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40"><rect width="80" height="40" fill="#0072B2"/></svg>"##,
    )
    .unwrap();
    h.call(
        "create_journal_plate",
        &json!({
            "documentId": "p0-open",
            "title": "Open Slugs",
            "preset": "nature-2col",
            "heightMm": 120.0,
            "rows": 1,
            "cols": 1,
            "marginMm": 4.0,
            "gapMm": 4.0
        }),
    )
    .unwrap()
    .unwrap();
    let res = h
        .call(
            "link_biosuite_panel",
            &json!({
                "documentId": "p0-open",
                "rev": 0,
                "nodeId": "nmrPanel",
                "layerId": "main",
                "originMm": [5.0, 5.0],
                "widthMm": 60.0,
                "heightMm": 30.0,
                "selector": {
                    "app": "bondsmith",
                    "file": "vault://Figures/nmr.svg",
                    "kind": "plot",
                    "key": "nmr-1",
                    "artifactId": "art-nmr-01"
                },
                "dpi": 300,
                "format": "svg"
            }),
        )
        .unwrap();
    assert!(res.is_ok(), "open studio slug + vault:// SVG link must succeed: {:?}", res);
}

#[test]
fn p0_fs_6_install_agent_claude_config_dir_preserves_env_timeout_and_osi_privacy_aliases() {
    // Privacy OSI v2 aliases
    assert_eq!(
        PrivacyPolicy::from_config(Some("summary_only")).label(),
        Privacy::MetricsOnlyRedaction
    );
    assert_eq!(
        PrivacyPolicy::from_config(Some("strict_offline")).label(),
        Privacy::AirgappedLocalOnly
    );

    let dir = tempfile::tempdir().unwrap();
    let claude_teams = dir.path().join(".claude-teams");
    fs::create_dir_all(&claude_teams).unwrap();
    fs::write(
        claude_teams.join(".claude.json"),
        r#"{"mcpServers":{"figsmith":{"command":"/old/bin","args":["mcp"],"env":{"OSI_VAULT":"/tmp/v"},"timeout":45}}}"#,
    )
    .unwrap();
    let codex_dir = dir.path().join(".codex");
    fs::create_dir_all(&codex_dir).unwrap();
    fs::write(
        codex_dir.join("config.toml"),
        "[mcp_servers.figsmith]\ncommand = \"/old/bin\"\nargs = [\"mcp\"]\ntool_timeout_sec = 90\n\n[mcp_servers.figsmith.env]\nOSI_VAULT = \"/tmp/v\"\n",
    )
    .unwrap();

    let opts = InstallOptions {
        targets: vec![AgentHost::ClaudeCode, AgentHost::Codex],
        dry_run: false,
        home_dir: dir.path().to_path_buf(),
        binary_path: PathBuf::from("/usr/local/bin/figsmith"),
    };
    let report = run_install_with_claude_dir(&opts, Some(&claude_teams)).unwrap();
    assert_eq!(report.hosts.len(), 2);

    // Claude Code wrote into CLAUDE_CONFIG_DIR and preserved `env` + `timeout`.
    let claude_cfg: serde_json::Value =
        serde_json::from_slice(&fs::read(claude_teams.join(".claude.json")).unwrap()).unwrap();
    assert_eq!(
        claude_cfg["mcpServers"]["figsmith"]["command"],
        json!("/usr/local/bin/figsmith")
    );
    assert_eq!(
        claude_cfg["mcpServers"]["figsmith"]["env"]["OSI_VAULT"],
        json!("/tmp/v")
    );
    assert_eq!(claude_cfg["mcpServers"]["figsmith"]["timeout"], json!(45));
    assert!(claude_teams.join("skills/figsmith-figure-harness/SKILL.md").exists());

    // Codex preserved `tool_timeout_sec` and `[mcp_servers.figsmith.env]`.
    let codex_cfg = fs::read_to_string(codex_dir.join("config.toml")).unwrap();
    assert!(codex_cfg.contains("/usr/local/bin/figsmith"));
    assert!(codex_cfg.contains("tool_timeout_sec = 90"));
    assert!(codex_cfg.contains("OSI_VAULT = \"/tmp/v\""));

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let mode = fs::metadata(claude_teams.join(".claude.json"))
            .unwrap()
            .permissions()
            .mode()
            & 0o777;
        assert_eq!(mode, 0o600, "config file must be owner-only 0600");
    }
}
