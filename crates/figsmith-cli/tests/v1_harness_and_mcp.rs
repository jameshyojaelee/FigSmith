//! Comprehensive V1.0 integration test suite for `figsmith-cli`:
//! - All 34 grounded MCP tools (28 static + 6 Motion Studio, zero stubs) + 7 prompts + 8 resources + HTTP 403/401 firewall
//! - All 3 semantic composition macros (`plate`, `pathway`, `workflow`)
//! - 2-round Reviewer #2 `audit -> apply_audit_fixes -> re-audit` convergence + repair advice
//! - Real `pack-core-hero.fspack` ontology/wet-lab search (`treg`, `cas9`, `lnp`, `aav`, `96-well`)
//! - Real SVG, Type-42 PDF, PNG, and PLOS-PACE LZW TIFF export + `.figsmith`/`.figsmithz` round-trip
//! - 3-Tier Air-Gapped Privacy Shield (`PRIVACY_PIXEL_REDACTED`, `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`)
//! - `install-agent --dry-run` + sandboxed `.bak` round-trip across all 9 AI host targets
//! - CLI surface (`doctor`, `git-init`, `copilot detect/run`, `resolve_privacy_policy`)

use std::fs;
use std::net::{IpAddr, Ipv4Addr};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use figsmith_cli::catalog::Catalog;
use figsmith_cli::cli::{execute, resolve_privacy_policy, run_git_init, Cli};
use figsmith_cli::copilot::{self, CopilotProvider};
use figsmith_cli::harness;
use figsmith_cli::install_agent::{self, AgentHost, InstallOptions};
use figsmith_cli::mcp::{
    check_http_admission, constant_time_eq, generate_bearer_token, FigSmithMcpServer, PROMPTS,
    RESOURCES,
};
use figsmith_cli::registry;
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::Workspace;

use clap::Parser;
use figsmith_core::auditor::{GateStatus, Target, TargetFormat};
use figsmith_core::biosuite::PrivacyPolicy;
use figsmith_core::FailureCode;
use hyper::header::{HeaderMap, HeaderValue, AUTHORIZATION, HOST, ORIGIN};
use serde_json::{json, Value};

fn hero_pack_path() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../corpus/packs/pack-core-hero.fspack")
}

fn make_harness(dir: &Path, policy: PrivacyPolicy) -> Harness {
    let catalog = Catalog::discover(&[hero_pack_path()]);
    assert!(
        catalog.icon_count() >= 800,
        "expected pack-core-hero.fspack with >= 800 icons, got {}",
        catalog.icon_count()
    );
    Harness::new(Workspace::new(dir), catalog, policy)
}

fn make_mcp(dir: &Path, policy: PrivacyPolicy) -> FigSmithMcpServer {
    FigSmithMcpServer::new(Arc::new(Mutex::new(make_harness(dir, policy))))
}

/// Minimal valid 128x128 RGB PNG encoded via tiny-skia for linked-panel / scale-bar tests.
fn sample_png_bytes(w: u32, h: u32) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).expect("pixmap");
    pm.fill(tiny_skia::Color::from_rgba8(30, 64, 175, 255));
    pm.encode_png().expect("encode png")
}

fn ok_json(res: rmcp::model::CallToolResult) -> Value {
    assert_ne!(res.is_error, Some(true), "expected tool success, got: {res:?}");
    res.structured_content
        .expect("structured_content present on tool success")
}

fn err_json(res: rmcp::model::CallToolResult) -> Value {
    assert_eq!(res.is_error, Some(true), "expected tool error, got: {res:?}");
    let text = res.content[0]
        .as_text()
        .expect("error block is text")
        .text
        .as_str();
    serde_json::from_str(text).expect("valid ToolError JSON")
}

// -------------------------------------------------------------------------------------------------
// 1. MCP Registry: 34 Tools, 7 Prompts, 8 Resources, HTTP 403/401 Admission Guard
// -------------------------------------------------------------------------------------------------

#[test]
fn t01_mcp_advertises_exact_34_tools_7_prompts_8_resources() {
    let tools = FigSmithMcpServer::tools_list();
    assert_eq!(tools.len(), 38);
    let prompts = FigSmithMcpServer::prompts_list();
    assert_eq!(prompts.len(), 7);
    assert_eq!(PROMPTS.len(), 7);
    let resources = FigSmithMcpServer::resources_list();
    assert_eq!(resources.len(), 8);
    assert_eq!(RESOURCES.len(), 8);

    // Every tool schema is closed (`additionalProperties: false`) and carries annotations.
    for t in &tools {
        assert_eq!(t.input_schema.get("additionalProperties"), Some(&json!(false)));
        assert!(t.annotations.is_some());
    }
}

#[test]
fn t02_mcp_prompts_render_validate_args_and_withhold_brief_under_privacy() {
    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());

    for (name, _) in PROMPTS {
        let mut args = serde_json::Map::new();
        args.insert("brief".into(), json!("MAPK phosphorylation in CD8 T cells"));
        let res = srv.render_prompt(name, Some(&args)).expect("prompt ok");
        assert_eq!(res.messages.len(), 1);
        let text = res.messages[0].content.as_text().unwrap().text.as_str();
        assert!(text.contains("MAPK phosphorylation in CD8 T cells"));
        assert!(text.contains("FigSmith figure workflow"));
    }

    // Unknown prompt and unknown argument fail closed
    assert!(srv.render_prompt("nonexistent", None).is_err());
    let mut bad_args = serde_json::Map::new();
    bad_args.insert("evil".into(), json!("x"));
    assert!(srv.render_prompt("draft_pathway", Some(&bad_args)).is_err());

    // Under metrics_only_redaction, untrusted brief is withheld from echo
    let restricted = make_mcp(
        td.path(),
        PrivacyPolicy {
            metrics_only: true,
            airgapped: false,
        },
    );
    let mut args = serde_json::Map::new();
    args.insert("brief".into(), json!("PATIENT-CONFIDENTIAL-ID-99"));
    let res = restricted
        .render_prompt("draft_pathway", Some(&args))
        .expect("prompt ok");
    let text = res.messages[0].content.as_text().unwrap().text.as_str();
    assert!(!text.contains("PATIENT-CONFIDENTIAL-ID-99"));
    assert!(text.contains("withheld"));
}

#[test]
fn t03_mcp_resources_read_all_8_and_respect_privacy_redaction() {
    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());
    for (uri, _, _, _) in RESOURCES {
        let r = srv.read_resource_body(uri).expect(uri);
        assert_eq!(r.contents.len(), 1);
    }
    assert!(srv.read_resource_body("figsmith://unknown/foo").is_err());

    // Open a doc and verify session summary under metrics_only_redaction omits user text
    let srv_m = make_mcp(
        td.path(),
        PrivacyPolicy {
            metrics_only: true,
            airgapped: false,
        },
    );
    let _ = srv_m
        .execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "sec1", "title": "Secret Cohort", "preset": "nature-1col",
                "heightMm": 80, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap();
    let res = srv_m.read_resource_body("figsmith://session/summary").unwrap();
    let body = serde_json::to_string(&res.contents[0]).unwrap();
    assert!(!body.contains("Secret Cohort"));
    assert!(body.contains("metrics_only_redaction"));
}

#[test]
fn t04_mcp_http_pre_auth_host_origin_403_and_bearer_401() {
    let token = generate_bearer_token().unwrap();
    assert_eq!(token.len(), 64);
    assert!(constant_time_eq(token.as_bytes(), token.as_bytes()));
    assert!(!constant_time_eq(b"aaaa", b"aaab"));

    let lo = IpAddr::V4(Ipv4Addr::LOCALHOST);
    let ext = IpAddr::V4(Ipv4Addr::new(192, 168, 1, 10));

    // Non-loopback peer -> 403
    let mut h = HeaderMap::new();
    h.insert(HOST, HeaderValue::from_static("127.0.0.1:47862"));
    h.insert(
        AUTHORIZATION,
        HeaderValue::from_str(&format!("Bearer {token}")).unwrap(),
    );
    assert_eq!(
        check_http_admission(ext, &h, 47862, &token),
        Err(hyper::StatusCode::FORBIDDEN)
    );

    // Valid loopback Host + Bearer -> Ok
    assert_eq!(check_http_admission(lo, &h, 47862, &token), Ok(()));

    // Forged Host -> 403 (even BEFORE wrong bearer!)
    let mut bad_host = HeaderMap::new();
    bad_host.insert(HOST, HeaderValue::from_static("evil.example:47862"));
    assert_eq!(
        check_http_admission(lo, &bad_host, 47862, &token),
        Err(hyper::StatusCode::FORBIDDEN)
    );

    // Forged Origin (`null`, `localhost.evil.com`) -> 403
    for bad_o in ["null", "http://localhost.evil.com:47862", "https://attacker.tld"] {
        let mut ho = h.clone();
        ho.insert(ORIGIN, HeaderValue::from_str(bad_o).unwrap());
        assert_eq!(
            check_http_admission(lo, &ho, 47862, &token),
            Err(hyper::StatusCode::FORBIDDEN),
            "origin {bad_o}"
        );
    }

    // Valid tauri/localhost Origin -> Ok
    for good_o in ["tauri://localhost", "http://127.0.0.1:5173", "http://localhost:47861"] {
        let mut ho = h.clone();
        ho.insert(ORIGIN, HeaderValue::from_str(good_o).unwrap());
        assert_eq!(check_http_admission(lo, &ho, 47862, &token), Ok(()), "origin {good_o}");
    }

    // Missing or wrong bearer -> 401
    let mut no_auth = HeaderMap::new();
    no_auth.insert(HOST, HeaderValue::from_static("127.0.0.1:47862"));
    assert_eq!(
        check_http_admission(lo, &no_auth, 47862, &token),
        Err(hyper::StatusCode::UNAUTHORIZED)
    );
    no_auth.insert(AUTHORIZATION, HeaderValue::from_static("Bearer deadbeef"));
    assert_eq!(
        check_http_admission(lo, &no_auth, 47862, &token),
        Err(hyper::StatusCode::UNAUTHORIZED)
    );
}

// -------------------------------------------------------------------------------------------------
// 2. Real pack-core-hero.fspack Search (Wet-Lab Synonyms + Zero-Attribution Mode)
// -------------------------------------------------------------------------------------------------

#[test]
fn t05_search_real_pack_core_hero_wetlab_synonyms_and_zero_only() {
    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());

    for term in ["treg", "cas9", "lnp", "aav", "96-well"] {
        let res = ok_json(
            srv.execute_tool_call(
                "search_icons",
                &json!({"query": term, "zeroOnly": false, "limit": 10}),
            )
            .unwrap(),
        );
        let items = res["data"]["items"].as_array().unwrap();
        assert!(!items.is_empty(), "expected hits for wet-lab synonym '{term}'");
    }

    // Zero-only returns strictly CC0-1.0 / PDM-1.0 / US-Gov-PD (0% CC-BY)
    let za = ok_json(
        srv.execute_tool_call(
            "search_icons",
            &json!({"query": "receptor", "zeroOnly": true, "limit": 20}),
        )
        .unwrap(),
    );
    let items = za["data"]["items"].as_array().unwrap();
    assert!(!items.is_empty());
    for it in items {
        let spdx = it["spdx"].as_str().unwrap();
        assert!(
            matches!(spdx, "CC0-1.0" | "PDM-1.0" | "US-Gov-PD"),
            "zeroOnly leaked {spdx}"
        );
    }
}

// -------------------------------------------------------------------------------------------------
// 3. Exercise ALL 34 Grounded MCP Tools End-to-End (Zero Stubs!)
// -------------------------------------------------------------------------------------------------

#[test]
fn t06_all_34_mcp_tools_execute_real_logic_end_to_end() {
    let td = tempfile::tempdir().unwrap();
    // Seed a real PNG image in workspace for link_biosuite_panel + add_scale_bar + refresh_linked_panels
    fs::create_dir_all(td.path().join("img")).unwrap();
    fs::write(td.path().join("img/micro.png"), sample_png_bytes(400, 300)).unwrap();

    let srv = make_mcp(td.path(), PrivacyPolicy::default());
    let mut called: Vec<&'static str> = Vec::new();

    // 1. list_journal_presets
    let p = ok_json(srv.execute_tool_call("list_journal_presets", &json!({})).unwrap());
    assert_eq!(p["data"]["items"].as_array().unwrap().len(), 18);
    called.push("list_journal_presets");

    // 2. search_icons
    let s = ok_json(
        srv.execute_tool_call("search_icons", &json!({"query": "niaid_651", "zeroOnly": true, "limit": 5}))
            .unwrap(),
    );
    assert_eq!(s["data"]["items"][0]["iconId"], "niaid_651");
    called.push("search_icons");

    // 3. create_journal_plate
    let c = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "doc28", "title": "All 28 Tools Test", "preset": "nature-2col",
                "heightMm": 120, "rows": 1, "cols": 2, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    let mut rev = c["rev"].as_u64().unwrap() as u32;
    called.push("create_journal_plate");

    // 4. get_scene_summary
    let sum = ok_json(
        srv.execute_tool_call("get_scene_summary", &json!({"documentId": "doc28", "rev": rev}))
            .unwrap(),
    );
    assert_eq!(sum["data"]["preset"], "nature-2col");
    called.push("get_scene_summary");

    // 5. place_icon (receptor with membrane_mid port)
    let r = ok_json(
        srv.execute_tool_call(
            "place_icon",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "rec1", "layerId": "main",
                "originMm": [20, 20], "iconId": "niaid_651", "widthMm": 10, "style": "studio"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("place_icon");

    // 6. draw_membrane
    let r = ok_json(
        srv.execute_tool_call(
            "draw_membrane",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "mem1", "layerId": "main",
                "originMm": [10, 35],
                "spine": {"start": [0, 0], "segments": [{"c1": [20, -2], "c2": [40, -2], "end": [60, 0]}], "closed": false},
                "thicknessMm": 2.4, "headRadiusMm": 0.4, "spacingMm": 1.0,
                "head": "slot1", "tail": "slot4"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("draw_membrane");

    // 7. dock_receptor
    let r = ok_json(
        srv.execute_tool_call(
            "dock_receptor",
            &json!({
                "documentId": "doc28", "rev": rev, "membraneId": "mem1", "iconId": "rec1",
                "t": 0.5, "gapMm": 8.0, "side": "left"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("dock_receptor");

    // 8. draw_dna
    let r = ok_json(
        srv.execute_tool_call(
            "draw_dna",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "dna1", "layerId": "main",
                "originMm": [15, 70],
                "spine": {"start": [0, 0], "segments": [{"c1": [15, 0], "c2": [30, 0], "end": [45, 0]}], "closed": false},
                "pitchMm": 10, "amplitudeMm": 2.0, "rungs": true, "strands": ["slot1", "slot2"]
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("draw_dna");

    // 9. create_microplate (6-well inline, exact <=6 dp values per §1)
    let vals = [0.0, 0.15, 0.3, 0.45, 0.6, 0.75];
    let wells: Vec<Value> = vals
        .into_iter()
        .map(|v| json!({"value": v, "status": "ok", "fill": "slot1"}))
        .collect();
    let r = ok_json(
        srv.execute_tool_call(
            "create_microplate",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "plate1", "layerId": "main",
                "originMm": [100, 14], "format": 6, "widthMm": 32, "wells": wells, "binding": null
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("create_microplate");

    // 10. draw_labware
    let r = ok_json(
        srv.execute_tool_call(
            "draw_labware",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "tube1", "layerId": "main",
                "originMm": [140, 14], "widthMm": 10, "heightMm": 22, "kind": "tube",
                "fraction": 0.65, "liquid": "slot2"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("draw_labware");

    // 11. draw_shape
    let r = ok_json(
        srv.execute_tool_call(
            "draw_shape",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "box1", "layerId": "main",
                "originMm": [158, 14], "widthMm": 16, "heightMm": 12, "kind": "rect",
                "radiusMm": 2, "fill": "slot5", "stroke": "stroke", "strokePt": 0.75
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("draw_shape");

    // 12. add_text_label
    let r = ok_json(
        srv.execute_tool_call(
            "add_text_label",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "lbl1", "layerId": "main",
                "originMm": [15, 92],
                "runs": [{"text": "Signal Transduction", "bold": true, "italic": false, "baseline": "normal", "ink": "stroke"}],
                "fontPt": 7, "align": "left"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("add_text_label");

    // 13. connect_nodes
    let r = ok_json(
        srv.execute_tool_call(
            "connect_nodes",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "conn1", "layerId": "main",
                "from": {"nodeId": "plate1", "port": "east"},
                "to": {"nodeId": "tube1", "port": "west"},
                "kind": "activation", "route": "straight", "stroke": "stroke", "strokePt": 0.75
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("connect_nodes");

    // 14. link_biosuite_panel (local PNG)
    let r = ok_json(
        srv.execute_tool_call(
            "link_biosuite_panel",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "img1", "layerId": "main",
                "originMm": [100, 56], "widthMm": 32, "heightMm": 24,
                "selector": {"app": "local", "file": "img/micro.png", "kind": "image", "key": "micro"},
                "dpi": 300, "format": "png"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("link_biosuite_panel");

    // 15. refresh_linked_panels
    let r = ok_json(
        srv.execute_tool_call(
            "refresh_linked_panels",
            &json!({"documentId": "doc28", "rev": rev, "nodeIds": null}),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    assert_eq!(r["data"]["items"].as_array().unwrap().len(), 1);
    called.push("refresh_linked_panels");

    // 16. add_scale_bar (uncalibrated local PNG rejects cleanly with INVALID_INPUT; verify calibration gate works!)
    let sb_err = err_json(
        srv.execute_tool_call(
            "add_scale_bar",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "bar1", "layerId": "main",
                "panelId": "img1", "lengthUm": 20, "unit": "µm", "corner": "br",
                "insetMm": [2, 2], "ink": "#FFFFFF", "strokePt": 1.0, "fontPt": 6.5
            }),
        )
        .unwrap(),
    );
    assert_eq!(sb_err["error"]["code"], "INVALID_INPUT");
    // Now set calibration on the source evidence and verify add_scale_bar succeeds!
    {
        let mut h = srv.harness.lock().unwrap();
        let b = h.docs.get_mut("doc28").unwrap();
        b.doc.provenance.get_mut("img1").unwrap().history[0]
            .media
            .um_per_px = Some(0.25);
    }
    let r = ok_json(
        srv.execute_tool_call(
            "add_scale_bar",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "bar1", "layerId": "main",
                "panelId": "img1", "lengthUm": 20, "unit": "µm", "corner": "br",
                "insetMm": [2, 2], "ink": "#FFFFFF", "strokePt": 1.0, "fontPt": 6.5
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("add_scale_bar");

    // 17. update_node
    let r = ok_json(
        srv.execute_tool_call(
            "update_node",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "box1",
                "change": {"opacity": 0.85}
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("update_node");

    // 18. align_distribute
    let r = ok_json(
        srv.execute_tool_call(
            "align_distribute",
            &json!({
                "documentId": "doc28", "rev": rev,
                "nodeIds": ["plate1", "tube1", "box1"], "action": "top"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("align_distribute");

    // 19. apply_theme
    let r = ok_json(
        srv.execute_tool_call(
            "apply_theme",
            &json!({"documentId": "doc28", "rev": rev, "paletteId": "okabe-ito"}),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("apply_theme");

    // 20. delete_nodes (remove bar1 + img1 so subsequent SVG export/audit has clean vector state)
    let r = ok_json(
        srv.execute_tool_call(
            "delete_nodes",
            &json!({"documentId": "doc28", "rev": rev, "nodeIds": ["img1"], "cascade": true}),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    called.push("delete_nodes");

    // 21. run_reviewer_audit
    let aud = ok_json(
        srv.execute_tool_call(
            "run_reviewer_audit",
            &json!({"documentId": "doc28", "rev": rev, "target": {"format": "svg", "dpi": null}}),
        )
        .unwrap(),
    );
    assert_eq!(aud["data"]["checks"].as_array().unwrap().len(), 15);
    called.push("run_reviewer_audit");

    // 22. apply_audit_fixes (add an undersized label first so we get a real native font_floor fix!)
    let r = ok_json(
        srv.execute_tool_call(
            "add_text_label",
            &json!({
                "documentId": "doc28", "rev": rev, "nodeId": "tiny_lbl", "layerId": "main",
                "originMm": [100, 95],
                "runs": [{"text": "Tiny", "bold": false, "italic": false, "baseline": "normal", "ink": "stroke"}],
                "fontPt": 3.5, "align": "left"
            }),
        )
        .unwrap(),
    );
    rev = r["rev"].as_u64().unwrap() as u32;
    let aud2 = ok_json(
        srv.execute_tool_call(
            "run_reviewer_audit",
            &json!({"documentId": "doc28", "rev": rev, "target": {"format": "svg", "dpi": null}}),
        )
        .unwrap(),
    );
    let fix_id = aud2["data"]["errors"]
        .as_array()
        .unwrap()
        .iter()
        .find_map(|f| f["fix"]["id"].as_str())
        .expect("FIG-001 native font_floor fix present")
        .to_owned();
    let fx = ok_json(
        srv.execute_tool_call(
            "apply_audit_fixes",
            &json!({
                "documentId": "doc28", "rev": rev,
                "target": {"format": "svg", "dpi": null},
                "fixIds": [fix_id]
            }),
        )
        .unwrap(),
    );
    rev = fx["rev"].as_u64().unwrap() as u32;
    called.push("apply_audit_fixes");

    // 23. render_preview_png
    let prev = srv
        .execute_tool_call(
            "render_preview_png",
            &json!({"documentId": "doc28", "rev": rev, "maxDim": 512, "overlay": "audit_highlights"}),
        )
        .unwrap();
    assert_eq!(prev.content.len(), 2, "preview returns JSON + PNG image block");
    let _ = ok_json(prev);
    called.push("render_preview_png");

    // 24. simulate_cvd_preview
    let cvd = srv
        .execute_tool_call(
            "simulate_cvd_preview",
            &json!({"documentId": "doc28", "rev": rev, "maxDim": 512, "mode": "deuteranopia"}),
        )
        .unwrap();
    assert_eq!(cvd.content.len(), 2);
    let _ = ok_json(cvd);
    called.push("simulate_cvd_preview");

    // 25. generate_attribution_credit
    let cr = ok_json(
        srv.execute_tool_call(
            "generate_attribution_credit",
            &json!({"documentId": "doc28", "rev": rev}),
        )
        .unwrap(),
    );
    assert!(cr["data"]["ids"]
        .as_array()
        .unwrap()
        .iter()
        .any(|v| v == "niaid_651"));
    called.push("generate_attribution_credit");

    // 26. save_document (both plain .figsmith and portable .figsmithz)
    let _ = ok_json(
        srv.execute_tool_call(
            "save_document",
            &json!({"documentId": "doc28", "rev": rev, "file": "out/doc28.figsmith", "portable": false}),
        )
        .unwrap(),
    );
    let _ = ok_json(
        srv.execute_tool_call(
            "save_document",
            &json!({"documentId": "doc28", "rev": rev, "file": "out/doc28.figsmithz", "portable": true}),
        )
        .unwrap(),
    );
    called.push("save_document");

    // 27. open_document (true disk round-trip in fresh sessions for both .figsmith and .figsmithz!)
    let srv_reopen = make_mcp(td.path(), PrivacyPolicy::default());
    let op = ok_json(
        srv_reopen
            .execute_tool_call("open_document", &json!({"file": "out/doc28.figsmith"}))
            .unwrap(),
    );
    assert_eq!(op["documentId"], "doc28");
    let srv_reopen_zip = make_mcp(td.path(), PrivacyPolicy::default());
    let op_zip = ok_json(
        srv_reopen_zip
            .execute_tool_call("open_document", &json!({"file": "out/doc28.figsmithz"}))
            .unwrap(),
    );
    assert_eq!(op_zip["documentId"], "doc28");
    called.push("open_document");

    // 28. export_figure (SVG + PDF + PLOS/standard TIFF!)
    let ex_svg = ok_json(
        srv.execute_tool_call(
            "export_figure",
            &json!({
                "documentId": "doc28", "rev": rev, "file": "out/doc28.svg",
                "target": {"format": "svg", "dpi": null}, "allowWarnings": true
            }),
        )
        .unwrap(),
    );
    assert!(ex_svg["data"]["bytes"].as_u64().unwrap() > 100);
    let ex_pdf = ok_json(
        srv.execute_tool_call(
            "export_figure",
            &json!({
                "documentId": "doc28", "rev": rev, "file": "out/doc28.pdf",
                "target": {"format": "pdf", "dpi": null}, "allowWarnings": true
            }),
        )
        .unwrap(),
    );
    assert!(ex_pdf["data"]["bytes"].as_u64().unwrap() > 500);
    assert!(fs::read(td.path().join("out/doc28.pdf")).unwrap().starts_with(b"%PDF-"));
    let ex_tif = ok_json(
        srv.execute_tool_call(
            "export_figure",
            &json!({
                "documentId": "doc28", "rev": rev, "file": "out/doc28.tif",
                "target": {"format": "tiff", "dpi": 300}, "allowWarnings": true
            }),
        )
        .unwrap(),
    );
    assert!(ex_tif["data"]["bytes"].as_u64().unwrap() > 500);
    let tif_bytes = fs::read(td.path().join("out/doc28.tif")).unwrap();
    assert!(tif_bytes.starts_with(b"II*\0") || tif_bytes.starts_with(b"MM\0*"));
    called.push("export_figure");

    // 29. list_motion_presets
    let m_presets = ok_json(srv.execute_tool_call("list_motion_presets", &json!({})).unwrap());
    assert_eq!(m_presets["data"]["items"].as_array().unwrap().len(), 5);
    called.push("list_motion_presets");

    // 30. configure_motion
    let m_cfg = ok_json(
        srv.execute_tool_call(
            "configure_motion",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "preset": "tweet-16x9",
                "durationS": 15.0,
                "seamlessLoop": false,
                "backdrop": "obsidian",
                "citation": {"title": "Test Motion Study", "doi": "10.1038/s41586-026-00001-1"}
            }),
        )
        .unwrap(),
    );
    assert_eq!(m_cfg["data"]["frameCount"], json!(450));
    rev = m_cfg["rev"].as_u64().unwrap() as u32;
    called.push("configure_motion");

    // 31. add_motion_beat
    let m_beat = ok_json(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "beat": {
                    "id": "beat-1",
                    "title": "Overview",
                    "caption": "Initial pathway context.",
                    "startS": 0.0,
                    "endS": 6.0,
                    "camera": [91.5, 50.0, 1.0],
                    "spotlight": {"nodeIds": ["panel-1"], "dimOpacity": 0.25}
                }
            }),
        )
        .unwrap(),
    );
    assert_eq!(m_beat["data"]["beatId"], json!("beat-1"));
    assert_eq!(m_beat["data"]["beatCount"], json!(1));
    rev = m_beat["rev"].as_u64().unwrap() as u32;
    called.push("add_motion_beat");

    // 32. animate_nodes
    let m_anim = ok_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "tracks": [{
                    "nodeId": "panel-1",
                    "actions": [
                        {"kind": "fade_in", "startS": 0.2, "durationS": 0.8, "easing": "ease_out"},
                        {"kind": "scale_pop", "startS": 0.2, "durationS": 0.8, "easing": "spring", "fromScale": 0.85}
                    ]
                }]
            }),
        )
        .unwrap(),
    );
    assert_eq!(m_anim["data"]["actionCount"], json!(2));
    rev = m_anim["rev"].as_u64().unwrap() as u32;
    called.push("animate_nodes");

    // 33. validate_motion
    let m_val = ok_json(
        srv.execute_tool_call("validate_motion", &json!({"documentId": "doc28", "rev": rev}))
            .unwrap(),
    );
    assert_eq!(m_val["data"]["valid"], json!(true));
    assert_eq!(m_val["data"]["frameCount"], json!(450));
    called.push("validate_motion");

    // Verify animated document round-trips through plain .figsmith and get_scene_summary reports motion
    let _ = ok_json(
        srv.execute_tool_call(
            "save_document",
            &json!({"documentId": "doc28", "rev": rev, "file": "out/doc28_motion.figsmith", "portable": false}),
        )
        .unwrap(),
    );
    let srv_reopen_motion = make_mcp(td.path(), PrivacyPolicy::default());
    let op_m = ok_json(
        srv_reopen_motion
            .execute_tool_call("open_document", &json!({"file": "out/doc28_motion.figsmith"}))
            .unwrap(),
    );
    assert_eq!(op_m["data"]["motion"]["preset"], json!("tweet-16x9"));
    assert_eq!(op_m["data"]["motion"]["beatCount"], json!(1));
    assert_eq!(op_m["data"]["motion"]["trackCount"], json!(1));

    // 34. clear_motion (tracks then all)
    let m_clr_tracks = ok_json(
        srv.execute_tool_call(
            "clear_motion",
            &json!({"documentId": "doc28", "rev": rev, "scope": "tracks", "nodeIds": ["panel-1"]}),
        )
        .unwrap(),
    );
    assert_eq!(m_clr_tracks["data"]["removedTracks"], json!(1));
    rev = m_clr_tracks["rev"].as_u64().unwrap() as u32;
    let m_clr_all = ok_json(
        srv.execute_tool_call(
            "clear_motion",
            &json!({"documentId": "doc28", "rev": rev, "scope": "all", "nodeIds": null}),
        )
        .unwrap(),
    );
    assert_eq!(m_clr_all["data"]["removedBeats"], json!(1));
    rev = m_clr_all["rev"].as_u64().unwrap() as u32;
    called.push("clear_motion");

    // 35. preflight_report (`osi.preflight/1`)
    let preflight = ok_json(
        srv.execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "preset": "nature-2col",
                "target": {"format": "pdf", "dpi": null},
                "outFile": "out/doc28.preflight.json",
                "requireHandoffV2": false
            }),
        )
        .unwrap(),
    );
    assert_eq!(preflight["data"]["schemaVersion"], json!("osi.preflight/1"));
    assert_eq!(preflight["data"]["evaluatedPreset"]["id"], json!("nature-2col"));
    assert!(td.path().join("out/doc28.preflight.json").exists());
    called.push("preflight_report");

    // 36. add_data_plot (V4 scientific data-bound plot)
    let dp = ok_json(
        srv.execute_tool_call(
            "add_data_plot",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "nodeId": "plot_v4",
                "layerId": "main",
                "originMm": [10, 48],
                "widthMm": 52,
                "heightMm": 28,
                "plotKind": "scatter",
                "title": "Dose response",
                "xLabel": "Dose",
                "yLabel": "Signal",
                "series": [{
                    "id": "ctrl",
                    "label": "Ctrl",
                    "color": "#0072B2",
                    "points": [{"x": 1, "y": 10}, {"x": 2, "y": 22}, {"x": 3, "y": 31}]
                }]
            }),
        )
        .unwrap(),
    );
    rev = dp["rev"].as_u64().unwrap() as u32;
    called.push("add_data_plot");

    // 37. add_protein (V4 parametric protein ribbon)
    let mini_pdb = "\
ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 85.00           C\n\
ATOM      2  CA  GLY A   2       3.800   0.000   0.000  1.00 90.00           C\n\
ATOM      3  CA  VAL A   3       7.600   1.200   0.500  1.00 92.00           C\n\
ATOM      4  CA  LEU A   4      11.400   0.400   1.200  1.00 88.00           C\n\
END\n";
    let prot = ok_json(
        srv.execute_tool_call(
            "add_protein",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "nodeId": "prot_v4",
                "layerId": "main",
                "originMm": [68, 48],
                "widthMm": 36,
                "heightMm": 24,
                "pdbOrCif": mini_pdb,
                "format": "pdb",
                "renderStyle": "cartoon_ribbon",
                "colorMode": "secondary_structure"
            }),
        )
        .unwrap(),
    );
    rev = prot["rev"].as_u64().unwrap() as u32;
    called.push("add_protein");

    // 38. add_vector_path (V4 vector Bézier path)
    let vp = ok_json(
        srv.execute_tool_call(
            "add_vector_path",
            &json!({
                "documentId": "doc28",
                "rev": rev,
                "nodeId": "vpath_v4",
                "layerId": "main",
                "originMm": [110, 50],
                "anchors": [{"x": 0, "y": 0}, {"x": 25, "y": 10}, {"x": 40, "y": 2}],
                "closed": false,
                "fill": null,
                "stroke": "#0F172A",
                "strokePt": 1.0
            }),
        )
        .unwrap(),
    );
    let _rev = vp["rev"].as_u64().unwrap() as u32;
    called.push("add_vector_path");

    // Verify we actually exercised all 38 unique registered tools!
    let unique: std::collections::BTreeSet<&str> = called.into_iter().collect();
    let registered: std::collections::BTreeSet<&str> = registry::TOOLS.iter().map(|(n, _)| *n).collect();
    assert_eq!(unique, registered, "must exercise all 38 grounded MCP tools");

    // Unknown tool produces JSON-RPC -32602 InvalidParams protocol error (`R14-M8`), not domain failure
    let unk = srv.execute_tool_call("raw_svg_inject", &json!({})).unwrap_err();
    assert_eq!(unk.code, rmcp::model::ErrorCode::INVALID_PARAMS);
}

// -------------------------------------------------------------------------------------------------
// 4. All 3 Semantic Composition Macros (`plate`, `pathway`, `workflow`)
// -------------------------------------------------------------------------------------------------

#[test]
fn t07_compose_manuscript_plate_macro() {
    let td = tempfile::tempdir().unwrap();
    let mut h = make_harness(td.path(), PrivacyPolicy::default());
    let req = json!({
        "v": 1,
        "macro": "compose_manuscript_plate",
        "documentId": "mac_plate",
        "rev": null,
        "preset": "nature-2col",
        "heightMm": 100,
        "marginMm": 3,
        "gapMm": 2,
        "target": {"format": "pdf", "dpi": null},
        "zeroOnly": true,
        "content": {
            "kind": "plate",
            "rows": 1,
            "cols": 2,
            "badgePt": null,
            "slots": [
                {"id": "a", "content": {"kind": "empty"}},
                {"id": "b", "content": {
                    "kind": "workflow",
                    "flow": "horizontal",
                    "timeUnit": "h",
                    "steps": [
                        {"id": "s1", "iconId": "niaid_651", "label": "Bind", "time": 0, "dose": null},
                        {"id": "s2", "iconId": "niaid_765", "label": "Signal", "time": 2, "dose": "10 nM"}
                    ]
                }}
            ]
        }
    });
    let res = harness::compose(&mut h, &req);
    assert_eq!(res["ok"], json!(true), "plate compose failed: {res}");
    assert_eq!(res["widthMm"].as_f64(), Some(183.0));
    assert!(h.branch("mac_plate").is_ok());
}

#[test]
fn t08_compose_pathway_scaffold_macro_with_docked_receptor_and_phospho() {
    let td = tempfile::tempdir().unwrap();
    let mut h = make_harness(td.path(), PrivacyPolicy::default());
    let req = json!({
        "v": 1,
        "macro": "compose_pathway_scaffold",
        "documentId": "mac_path",
        "rev": null,
        "preset": "nature-2col",
        "heightMm": 120,
        "marginMm": 3,
        "gapMm": 2,
        "target": {"format": "svg", "dpi": null},
        "zeroOnly": true,
        "content": {
            "kind": "pathway",
            "nodes": [
                {"id": "lig", "iconId": "niaid_967", "label": "Ligand", "band": "extracellular"},
                {"id": "rec", "iconId": "niaid_651", "label": "Receptor", "band": "membrane"},
                {"id": "kin", "iconId": "niaid_765", "label": "Kinase", "band": "cytoplasm"},
                {"id": "tf", "iconId": "niaid_873", "label": "TF", "band": "nucleus"}
            ],
            "edges": [
                {"id": "e1", "from": "lig", "to": "rec", "kind": "binding", "phosphorylation": false},
                {"id": "e2", "from": "rec", "to": "kin", "kind": "activation", "phosphorylation": true},
                {"id": "e3", "from": "kin", "to": "tf", "kind": "activation", "phosphorylation": false}
            ]
        }
    });
    let res = harness::compose(&mut h, &req);
    assert_eq!(res["ok"], json!(true), "pathway compose failed: {res}");
    assert_eq!(res["strictBanner"], json!(false));
    let b = h.branch("mac_path").unwrap();
    assert!(b.doc.nodes.values().any(|n| matches!(n, figsmith_core::schema::SceneNode::Membrane(m) if !m.docks.is_empty())));
}

#[test]
fn t09_compose_workflow_timeline_macro_with_time_axis_and_doses() {
    let td = tempfile::tempdir().unwrap();
    let mut h = make_harness(td.path(), PrivacyPolicy::default());
    let req = json!({
        "v": 1,
        "macro": "compose_workflow_timeline",
        "documentId": "mac_wf",
        "rev": null,
        "preset": "cell-2col",
        "heightMm": 84,
        "marginMm": 3,
        "gapMm": 2,
        "target": {"format": "png", "dpi": 300},
        "zeroOnly": true,
        "content": {
            "kind": "workflow",
            "flow": "auto",
            "timeUnit": "d",
            "steps": [
                {"id": "s1", "iconId": "fs_studio_c57bl_6_mouse", "label": "Prime", "time": 0, "dose": "5 ug"},
                {"id": "s2", "iconId": "niaid_505", "label": "Boost", "time": 14, "dose": "5 ug"},
                {"id": "s3", "iconId": "fs_studio_confocal_microscope", "label": "Readout", "time": 28, "dose": null}
            ]
        }
    });
    let res = harness::compose(&mut h, &req);
    assert_eq!(res["ok"], json!(true), "workflow compose failed: {res}");
    assert_eq!(res["items"].as_array().unwrap().len(), 3);
}

// -------------------------------------------------------------------------------------------------
// 5. 2-Round Reviewer #2 Audit -> Apply Fixes -> Re-Audit Convergence
// -------------------------------------------------------------------------------------------------

#[test]
fn t10_two_round_reviewer_audit_repair_loop_converges_to_zero_errors() {
    let td = tempfile::tempdir().unwrap();
    let mut h = make_harness(td.path(), PrivacyPolicy::default());
    let _ = h
        .call(
            "create_journal_plate",
            &json!({
                "documentId": "rep1", "title": "Repair Convergence", "preset": "nature-2col",
                "heightMm": 100, "rows": 1, "cols": 2, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap()
        .unwrap();
    // Inject 2 repairable violations: undersized 3.0 pt label (FIG-001) + hairline 0.15 pt stroke (FIG-008)
    let _ = h
        .call(
            "add_text_label",
            &json!({
                "documentId": "rep1", "rev": 0, "nodeId": "small_txt", "layerId": "main",
                "originMm": [10, 30],
                "runs": [{"text": "Tiny Axis", "bold": false, "italic": false, "baseline": "normal", "ink": "stroke"}],
                "fontPt": 3.0, "align": "left"
            }),
        )
        .unwrap()
        .unwrap();
    let _ = h
        .call(
            "draw_shape",
            &json!({
                "documentId": "rep1", "rev": 1, "nodeId": "thin_box", "layerId": "main",
                "originMm": [40, 30], "widthMm": 20, "heightMm": 14, "kind": "rect",
                "radiusMm": 1, "fill": "slot1", "stroke": "stroke", "strokePt": 0.15
            }),
        )
        .unwrap()
        .unwrap();

    let target = Target {
        format: TargetFormat::Svg,
        dpi: None,
    };
    // Verify disposable repair advice validates against harness schema
    let pre_rep = h.audit_branch("rep1", target).unwrap();
    assert!(!pre_rep.errors.is_empty());
    let advice = harness::repairs(&h, &h.branch("rep1").unwrap().doc, &pre_rep);
    registry::validate_harness("repairs", &advice).expect("repairs advice matches schema");

    // Run bounded <= 2 round native repair loop and assert convergence!
    let run = harness::repair_loop(&mut h, "rep1", target).unwrap();
    assert!(run.rounds >= 1 && run.rounds <= 2);
    assert!(run.final_report.errors.len() < run.initial.errors.len());
    assert_eq!(run.final_report.errors.len(), 0);
    assert!(matches!(run.final_report.status, GateStatus::Pass | GateStatus::Review));
}

// -------------------------------------------------------------------------------------------------
// 6. Privacy Shield Redaction & Air-Gap Blocking (Ruling R-18)
// -------------------------------------------------------------------------------------------------

#[test]
fn t11_metrics_only_redaction_blocks_previews_with_privacy_pixel_redacted() {
    let td = tempfile::tempdir().unwrap();
    fs::create_dir_all(td.path().join("img")).unwrap();
    fs::write(td.path().join("img/blot.png"), sample_png_bytes(320, 240)).unwrap();

    let srv = make_mcp(
        td.path(),
        PrivacyPolicy {
            metrics_only: true,
            airgapped: false,
        },
    );
    let c = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "priv1", "title": "Blot Figure", "preset": "nature-1col",
                "heightMm": 90, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    let rev = c["rev"].as_u64().unwrap() as u32;
    let l = ok_json(
        srv.execute_tool_call(
            "link_biosuite_panel",
            &json!({
                "documentId": "priv1", "rev": rev, "nodeId": "p1", "layerId": "main",
                "originMm": [8, 12], "widthMm": 40, "heightMm": 30,
                "selector": {"app": "local", "file": "img/blot.png", "kind": "image", "key": "blot"},
                "dpi": 300, "format": "png"
            }),
        )
        .unwrap(),
    );
    let rev = l["rev"].as_u64().unwrap() as u32;

    let e1 = err_json(
        srv.execute_tool_call(
            "render_preview_png",
            &json!({"documentId": "priv1", "rev": rev, "maxDim": 512, "overlay": "none"}),
        )
        .unwrap(),
    );
    assert_eq!(e1["error"]["code"], "PRIVACY_PIXEL_REDACTED");

    let e2 = err_json(
        srv.execute_tool_call(
            "simulate_cvd_preview",
            &json!({"documentId": "priv1", "rev": rev, "maxDim": 512, "mode": "protanopia"}),
        )
        .unwrap(),
    );
    assert_eq!(e2["error"]["code"], "PRIVACY_PIXEL_REDACTED");
}

#[test]
fn t12_copilot_airgap_blocks_cloud_clis_and_allows_local_ollama() {
    let td = tempfile::tempdir().unwrap();
    let bin_dir = td.path().join("bin");
    fs::create_dir_all(&bin_dir).unwrap();
    for name in ["claude", "codex", "gemini", "ollama"] {
        let p = bin_dir.join(name);
        fs::write(&p, "#!/bin/sh\necho ok\n").unwrap();
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&p, fs::Permissions::from_mode(0o755)).unwrap();
        }
    }

    let airgap = PrivacyPolicy {
        metrics_only: false,
        airgapped: true,
    };
    let det = copilot::detect_providers(airgap, std::slice::from_ref(&bin_dir));
    assert_eq!(det.providers.len(), 4);
    for p in &det.providers {
        assert!(!p.allowed_under_privacy);
        if p.is_cloud {
            assert_eq!(p.blocked_reason, Some("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED"));
        } else {
            // `ollama run` CLI is blocked under `airgapped_local_only` because it auto-pulls remote models (`R13-MAJOR-1`).
            assert_eq!(p.blocked_reason, Some("PRIVACY_AIRGAP_OLLAMA_CLI_BLOCKED"));
        }
    }

    for provider in [
        CopilotProvider::Claude,
        CopilotProvider::Codex,
        CopilotProvider::Gemini,
        CopilotProvider::Ollama,
    ] {
        let err = copilot::run_prompt(
            provider,
            "Draft a TCR pathway",
            None,
            airgap,
            true,
            std::slice::from_ref(&bin_dir),
        )
        .unwrap_err();
        assert_eq!(err.code, FailureCode::PrivacyAirgapCloudCliBlocked);
    }

    // Under non-airgapped local default, local ollama dry-run is allowed and flag injection is still rejected.
    let local_open = PrivacyPolicy::default();
    let ok = copilot::run_prompt(
        CopilotProvider::Ollama,
        "Draft a TCR pathway",
        Some("qwen2.5:14b"),
        local_open,
        true,
        std::slice::from_ref(&bin_dir),
    )
    .expect("ollama allowed under non-airgapped local default");
    assert!(ok.dry_run);
    assert_eq!(ok.args, vec!["run", "qwen2.5:14b"]);

    // Flag injection in model name is rejected
    let bad_m = copilot::run_prompt(
        CopilotProvider::Ollama,
        "hi",
        Some("--evil-flag"),
        local_open,
        true,
        std::slice::from_ref(&bin_dir),
    )
    .unwrap_err();
    assert_eq!(bad_m.code, FailureCode::InvalidInput);
}

#[test]
fn t13_privacy_policy_fails_closed_on_malformed_values() {
    assert!(!resolve_privacy_policy(Some("open_local_default")).metrics_only);
    assert!(resolve_privacy_policy(Some("metrics_only_redaction")).metrics_only);
    assert!(resolve_privacy_policy(Some("airgapped_local_only")).airgapped);
    // Unrecognized value MUST fail closed to at least metrics_only_redaction
    assert!(resolve_privacy_policy(Some("permissive_yolo")).metrics_only);
}

// -------------------------------------------------------------------------------------------------
// 7. install-agent --dry-run + Sandboxed .bak Round-Trip Across All 9 Host Targets
// -------------------------------------------------------------------------------------------------

#[test]
fn t14_install_agent_dry_run_writes_nothing_across_all_9_hosts() {
    let td = tempfile::tempdir().unwrap();
    let opts = InstallOptions {
        targets: AgentHost::ALL.to_vec(),
        dry_run: true,
        home_dir: td.path().to_path_buf(),
        binary_path: PathBuf::from("/usr/local/bin/figsmith"),
    };
    let rep = install_agent::run_install(&opts).expect("dry-run succeeds");
    assert!(rep.dry_run);
    assert_eq!(rep.hosts.len(), 9);
    // Directory must remain completely empty after dry-run
    assert_eq!(fs::read_dir(td.path()).unwrap().count(), 0);
}

#[test]
fn t15_install_agent_sandboxed_roundtrip_all_9_hosts_and_non_destructive_bak() {
    let td = tempfile::tempdir().unwrap();
    let home = td.path();

    // Seed pre-existing configs for Claude Code (JSON) and Codex (TOML with comments!)
    fs::write(
        home.join(".claude.json"),
        "{\"mcpServers\":{\"existing\":{\"command\":\"/bin/echo\",\"args\":[]}}}\n",
    )
    .unwrap();
    fs::create_dir_all(home.join(".codex")).unwrap();
    fs::write(
        home.join(".codex/config.toml"),
        "# user codex comment\nmodel = \"o3\"\n\n[mcp_servers.other]\ncommand = \"/bin/true\"\n",
    )
    .unwrap();

    let opts = InstallOptions {
        targets: AgentHost::ALL.to_vec(),
        dry_run: false,
        home_dir: home.to_path_buf(),
        binary_path: PathBuf::from("/opt/figsmith/bin/figsmith"),
    };
    let rep = install_agent::run_install(&opts).expect("install all 9 hosts");
    assert_eq!(rep.hosts.len(), 9);

    // 1. Pre-existing files got non-destructive `.bak` backups & preserved unrelated entries
    assert!(home.join(".claude.json.bak").exists());
    let claude_json: Value =
        serde_json::from_str(&fs::read_to_string(home.join(".claude.json")).unwrap()).unwrap();
    assert_eq!(claude_json["mcpServers"]["existing"]["command"], "/bin/echo");
    assert_eq!(
        claude_json["mcpServers"]["figsmith"]["command"],
        "/opt/figsmith/bin/figsmith"
    );

    assert!(home.join(".codex/config.toml.bak").exists());
    let codex_toml = fs::read_to_string(home.join(".codex/config.toml")).unwrap();
    assert!(codex_toml.contains("# user codex comment"));
    assert!(codex_toml.contains("[mcp_servers.other]"));
    assert!(codex_toml.contains("[mcp_servers.figsmith]"));

    // 2. VS Code registers all 38 tool names
    let vscode_json: Value = serde_json::from_str(
        &fs::read_to_string(home.join(".copilot/mcp-config.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(
        vscode_json["mcpServers"]["figsmith"]["tools"]
            .as_array()
            .unwrap()
            .len(),
        38
    );

    // 3. Ollama registers airgapped_local_only bridge profile
    let ollama_json: Value = serde_json::from_str(
        &fs::read_to_string(home.join(".figsmith/ollama-mcp.json")).unwrap(),
    )
    .unwrap();
    assert_eq!(ollama_json["privacy"], "airgapped_local_only");

    // 4. Claude Desktop skill ZIP + canonical SKILL.md + install-manifest.json exist
    assert!(home.join(".figsmith/figsmith-figure-harness.zip").exists());
    assert!(home
        .join(".figsmith/skills/figsmith-figure-harness/SKILL.md")
        .exists());
    assert!(home.join(".figsmith/install-manifest.json").exists());
    assert!(home
        .join(".gemini/config/skills/figsmith-figure-harness/SKILL.md")
        .exists());
    assert!(home
        .join(".agents/skills/figsmith-figure-harness/SKILL.md")
        .exists());

    // 5. Re-running with identical options is 100% idempotent ("unchanged", zero extra .bak!)
    let rep2 = install_agent::run_install(&opts).expect("idempotent re-run");
    for h in &rep2.hosts {
        for c in &h.components {
            assert_eq!(c.action, "unchanged", "expected unchanged for {}", c.path);
        }
    }
    assert!(!home.join(".claude.json.1.bak").exists());

    // 6. Changing binary path creates `.1.bak` without ever overwriting `.bak`!
    let opts3 = InstallOptions {
        binary_path: PathBuf::from("/opt/figsmith/v2/figsmith"),
        ..opts
    };
    let _ = install_agent::run_install(&opts3).expect("second update");
    assert!(home.join(".claude.json.bak").exists());
    assert!(home.join(".claude.json.1.bak").exists());
}

#[test]
#[cfg(unix)]
fn t16_install_agent_refuses_symlink_targets() {
    let td = tempfile::tempdir().unwrap();
    let target = td.path().join("outside.json");
    fs::write(&target, "{}").unwrap();
    std::os::unix::fs::symlink(&target, td.path().join(".claude.json")).unwrap();

    let opts = InstallOptions {
        targets: vec![AgentHost::ClaudeCode],
        dry_run: false,
        home_dir: td.path().to_path_buf(),
        binary_path: PathBuf::from("/usr/local/bin/figsmith"),
    };
    assert!(install_agent::run_install(&opts).is_err());
}

// -------------------------------------------------------------------------------------------------
// 8. CLI Subcommand Smoke Tests (`info`, `doctor`, `git-init`, `search`, `audit`, `export`)
// -------------------------------------------------------------------------------------------------

#[test]
fn t17_cli_git_init_creates_cache_ignore_and_diff_attributes() {
    let td = tempfile::tempdir().unwrap();
    let res = run_git_init(td.path()).unwrap();
    assert!(res["gitignore"].as_str().unwrap().ends_with(".gitignore"));
    let gi = fs::read_to_string(td.path().join(".gitignore")).unwrap();
    assert!(gi.contains(".figsmith-cache/"));
    let ga = fs::read_to_string(td.path().join(".gitattributes")).unwrap();
    assert!(ga.contains("*.figsmith text eol=lf diff=json"));
}

#[test]
fn t18_cli_doctor_search_audit_and_export_on_real_template() {
    let td = tempfile::tempdir().unwrap();
    let pack = hero_pack_path();
    let tpl = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../corpus/templates/workflows/workflow_mouse_immunization_timeline.figsmith");
    let local_fig = td.path().join("fig.figsmith");
    fs::copy(&tpl, &local_fig).unwrap();

    // doctor --json
    let cli = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "doctor",
        "--json",
    ]);
    assert_eq!(execute(cli), 0);

    // search
    let cli = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "search",
        "cas9",
        "--zero-only",
        "--json",
    ]);
    assert_eq!(execute(cli), 0);

    // export SVG + PDF via CLI
    let out_svg = td.path().join("abstract.svg");
    let cli = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "export",
        local_fig.to_str().unwrap(),
        "--out",
        out_svg.to_str().unwrap(),
        "--allow-warnings",
        "--json",
    ]);
    assert_eq!(execute(cli), 0);
    assert!(fs::read_to_string(&out_svg).unwrap().contains("<svg"));

    let out_pdf = td.path().join("abstract.pdf");
    let cli = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "export",
        local_fig.to_str().unwrap(),
        "--out",
        out_pdf.to_str().unwrap(),
        "--allow-warnings",
    ]);
    assert_eq!(execute(cli), 0);
    assert!(fs::read(&out_pdf).unwrap().starts_with(b"%PDF-"));
}

#[test]
fn t19_cli_audit_exits_4_on_blocking_error_and_0_after_fix() {
    let td = tempfile::tempdir().unwrap();
    let pack = hero_pack_path();
    // Create a minimal scene with a 3 pt label (FIG-001 error!)
    let mut h = make_harness(td.path(), PrivacyPolicy::default());
    let _ = h
        .call(
            "create_journal_plate",
            &json!({
                "documentId": "aud1", "title": "CLI Audit", "preset": "nature-1col",
                "heightMm": 80, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap()
        .unwrap();
    let _ = h
        .call(
            "add_text_label",
            &json!({
                "documentId": "aud1", "rev": 0, "nodeId": "bad_lbl", "layerId": "main",
                "originMm": [8, 25],
                "runs": [{"text": "Micro", "bold": false, "italic": false, "baseline": "normal", "ink": "stroke"}],
                "fontPt": 3.0, "align": "left"
            }),
        )
        .unwrap()
        .unwrap();
    let _ = h
        .call(
            "save_document",
            &json!({"documentId": "aud1", "rev": 1, "file": "broken.figsmith", "portable": false}),
        )
        .unwrap()
        .unwrap();

    let fig_path = td.path().join("broken.figsmith");
    let cli_fail = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "audit",
        fig_path.to_str().unwrap(),
        "--format",
        "svg",
        "--json",
    ]);
    assert_eq!(execute(cli_fail), 4, "blocking FIG-001 error must exit 4");

    // Re-run with `--fix` -> native auto-repair resolves FIG-001 -> exits 0!
    let cli_fix = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "audit",
        fig_path.to_str().unwrap(),
        "--format",
        "svg",
        "--fix",
        "--json",
    ]);
    assert_eq!(execute(cli_fix), 0, "repaired figure must exit 0");
}

// -------------------------------------------------------------------------------------------------
// 9. Live Loopback HTTP Server, PLOS-PACE TIFF, Compose/Copilot/Install-Agent CLI & Schema Checks
// -------------------------------------------------------------------------------------------------

#[test]
fn t20_live_loopback_http_server_enforces_403_401_and_200_over_tcp() {
    let td = tempfile::tempdir().unwrap();
    let h = Arc::new(Mutex::new(make_harness(td.path(), PrivacyPolicy::default())));
    let token = generate_bearer_token().unwrap();
    let tok_srv = token.clone();

    // Pick a free ephemeral loopback port
    let probe = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = probe.local_addr().unwrap().port();
    drop(probe);

    std::thread::spawn(move || {
        let rt = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap();
        let _ = rt.block_on(figsmith_cli::mcp::run_http(h, port, tok_srv));
    });

    // Wait briefly for server bind
    let mut stream = None;
    for _ in 0..40 {
        if let Ok(s) = std::net::TcpStream::connect(("127.0.0.1", port)) {
            stream = Some(s);
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(25));
    }
    drop(stream.expect("HTTP server bound on loopback"));

    let send_raw = |raw_req: &str| -> String {
        use std::io::{Read, Write};
        let mut s = std::net::TcpStream::connect(("127.0.0.1", port)).unwrap();
        s.set_read_timeout(Some(std::time::Duration::from_secs(3))).unwrap();
        s.write_all(raw_req.as_bytes()).unwrap();
        let mut resp = String::new();
        let _ = s.read_to_string(&mut resp);
        resp
    };

    // 1. Forged Host -> 403 Forbidden
    let r403 = send_raw("GET /health HTTP/1.1\r\nHost: evil.com:47862\r\nConnection: close\r\n\r\n");
    assert!(r403.starts_with("HTTP/1.1 403"), "got: {r403}");

    // 2. Missing Bearer -> 401 Unauthorized
    let r401 = send_raw(&format!("GET /health HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\n\r\n"));
    assert!(r401.starts_with("HTTP/1.1 401"), "got: {r401}");

    // 3. Valid loopback Host + Bearer -> 200 OK with no-store
    let r200 = send_raw(&format!(
        "GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"
    ));
    assert!(r200.starts_with("HTTP/1.1 200"), "got: {r200}");
    assert!(r200.to_ascii_lowercase().contains("cache-control: no-store"));
    assert!(r200.contains("\"app\":\"figsmith\""));
}

#[test]
fn t21_plos_pace_lzw_tiff_export_and_attribution_sidecar() {
    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());
    let c = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "plos1", "title": "PLOS Assay", "preset": "plos-pace",
                "heightMm": 90, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    let rev = c["rev"].as_u64().unwrap() as u32;
    // Place a CC-BY-4.0 icon so <file>.ATTRIBUTION.md sidecar is emitted!
    let p = ok_json(
        srv.execute_tool_call(
            "place_icon",
            &json!({
                "documentId": "plos1", "rev": rev, "nodeId": "ic1", "layerId": "main",
                "originMm": [20, 20], "iconId": "niaid_556", "widthMm": 16, "style": "studio"
            }),
        )
        .unwrap(),
    );
    let rev = p["rev"].as_u64().unwrap() as u32;
    let ex = ok_json(
        srv.execute_tool_call(
            "export_figure",
            &json!({
                "documentId": "plos1", "rev": rev, "file": "out/fig_plos.tif",
                "target": {"format": "tiff", "dpi": 300}, "allowWarnings": true
            }),
        )
        .unwrap(),
    );
    assert!(ex["data"]["bytes"].as_u64().unwrap() > 1000);
    assert!(ex["data"]["bytes"].as_u64().unwrap() <= 10_000_000);
    assert!(td.path().join("out/fig_plos.tif").exists());
    let sidecar = td.path().join("out/fig_plos.tif.ATTRIBUTION.md");
    assert!(sidecar.exists(), "CC-BY icon must emit ATTRIBUTION.md sidecar");
    assert!(fs::read_to_string(&sidecar).unwrap().contains("CC-BY-4.0"));
}

#[test]
fn t22_cli_compose_workflow_writes_valid_canonical_figsmith() {
    let td = tempfile::tempdir().unwrap();
    let pack = hero_pack_path();
    let req_path = td.path().join("wf_req.json");
    let out_fig = td.path().join("composed.figsmith");
    fs::write(
        &req_path,
        serde_json::to_string_pretty(&json!({
            "v": 1,
            "macro": "compose_workflow_timeline",
            "documentId": "cli_wf",
            "rev": null,
            "preset": "nature-2col",
            "heightMm": 80,
            "marginMm": 3,
            "gapMm": 2,
            "target": {"format": "svg", "dpi": null},
            "zeroOnly": true,
            "content": {
                "kind": "workflow",
                "flow": "horizontal",
                "timeUnit": "h",
                "steps": [
                    {"id": "s1", "iconId": "niaid_651", "label": "Treat", "time": 0, "dose": "5 nM"},
                    {"id": "s2", "iconId": "niaid_765", "label": "Assay", "time": 4, "dose": null}
                ]
            }
        }))
        .unwrap(),
    )
    .unwrap();

    let cli = Cli::parse_from([
        "figsmith",
        "--pack",
        pack.to_str().unwrap(),
        "--workspace",
        td.path().to_str().unwrap(),
        "compose",
        "workflow",
        "--input",
        req_path.to_str().unwrap(),
        "--out",
        out_fig.to_str().unwrap(),
        "--json",
    ]);
    assert_eq!(execute(cli), 0);
    let raw = fs::read(&out_fig).unwrap();
    assert!(raw.starts_with(b"{"));
    assert!(figsmith_core::io::load_any(&raw).is_ok());
}

#[test]
fn t23_cli_install_agent_and_copilot_detect_subcommands() {
    let td = tempfile::tempdir().unwrap();
    let cli_inst = Cli::parse_from([
        "figsmith",
        "install-agent",
        "--target",
        "all",
        "--dry-run",
        "--home-dir",
        td.path().to_str().unwrap(),
        "--json",
    ]);
    assert_eq!(execute(cli_inst), 0);
    assert_eq!(fs::read_dir(td.path()).unwrap().count(), 0);

    let cli_cop = Cli::parse_from([
        "figsmith",
        "--privacy",
        "airgapped_local_only",
        "copilot",
        "detect",
        "--json",
    ]);
    assert_eq!(execute(cli_cop), 0);

    let cli_info = Cli::parse_from(["figsmith", "info", "--json"]);
    assert_eq!(execute(cli_info), 0);
}

#[test]
fn t24_cc_by_3_icon_sets_strict_banner_true_in_attribution_credit() {
    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());
    let c = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "by3", "title": "Servier CC-BY-3.0 Banner", "preset": "nature-1col",
                "heightMm": 80, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    let rev = c["rev"].as_u64().unwrap() as u32;
    let p = ok_json(
        srv.execute_tool_call(
            "place_icon",
            &json!({
                "documentId": "by3", "rev": rev, "nodeId": "ab1", "layerId": "main",
                "originMm": [10, 15], "iconId": "bioicons_servier_servier_antibody_1", "widthMm": 16, "style": "studio"
            }),
        )
        .unwrap(),
    );
    let rev = p["rev"].as_u64().unwrap() as u32;
    let cr = ok_json(
        srv.execute_tool_call(
            "generate_attribution_credit",
            &json!({"documentId": "by3", "rev": rev}),
        )
        .unwrap(),
    );
    assert_eq!(cr["data"]["strictBanner"], json!(true));
    assert!(cr["data"]["text"].as_str().unwrap().contains("CC-BY-3.0"));
}

#[test]
fn t25_stale_revision_returns_revision_conflict_with_current_rev() {
    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());
    let _ = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "revdoc", "title": "Rev Conflict", "preset": "nature-1col",
                "heightMm": 80, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    let _ = ok_json(
        srv.execute_tool_call(
            "draw_shape",
            &json!({
                "documentId": "revdoc", "rev": 0, "nodeId": "s1", "layerId": "main",
                "originMm": [10, 15], "widthMm": 10, "heightMm": 10, "kind": "rect",
                "radiusMm": 1, "fill": "slot1", "stroke": "stroke", "strokePt": 0.75
            }),
        )
        .unwrap(),
    );
    // Re-submit rev 0 -> must fail with REVISION_CONFLICT and currentRev = 1
    let err = err_json(
        srv.execute_tool_call(
            "draw_shape",
            &json!({
                "documentId": "revdoc", "rev": 0, "nodeId": "s2", "layerId": "main",
                "originMm": [25, 15], "widthMm": 10, "heightMm": 10, "kind": "rect",
                "radiusMm": 1, "fill": "slot2", "stroke": "stroke", "strokePt": 0.75
            }),
        )
        .unwrap(),
    );
    assert_eq!(err["error"]["code"], "REVISION_CONFLICT");
    assert_eq!(err["error"]["currentRev"], json!(1));
}

#[test]
fn t26_motion_cli_validate_and_r18_summary_redaction() {
    use clap::Parser;
    use figsmith_cli::cli::{execute, Cli};

    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(
        td.path(),
        PrivacyPolicy {
            metrics_only: true,
            airgapped: false,
        },
    );
    let created = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "priv_motion", "title": "Confidential Assay", "preset": "nature-1col",
                "heightMm": 80, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    // R-18: layer names are redacted under metrics_only_redaction
    assert_eq!(created["data"]["layers"][0]["name"], json!("layer-1"));
    assert_eq!(created["data"]["motion"], Value::Null);

    let mut rev = created["rev"].as_u64().unwrap() as u32;
    let cfg = ok_json(
        srv.execute_tool_call(
            "configure_motion",
            &json!({
                "documentId": "priv_motion",
                "rev": rev,
                "preset": "social-square-1x1",
                "durationS": 10.0,
                "seamlessLoop": false,
                "backdrop": "paper",
                "citation": null
            }),
        )
        .unwrap(),
    );
    rev = cfg["rev"].as_u64().unwrap() as u32;
    let anim = ok_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "priv_motion",
                "rev": rev,
                "tracks": [{
                    "nodeId": "panel-1",
                    "actions": [{"kind": "reveal", "startS": 0.0, "durationS": 1.0, "easing": "linear"}]
                }]
            }),
        )
        .unwrap(),
    );
    rev = anim["rev"].as_u64().unwrap() as u32;
    let summary = ok_json(
        srv.execute_tool_call("get_scene_summary", &json!({"documentId": "priv_motion", "rev": rev}))
            .unwrap(),
    );
    assert_eq!(summary["data"]["layers"][0]["name"], json!("layer-1"));
    assert_eq!(summary["data"]["motion"]["preset"], json!("social-square-1x1"));
    assert_eq!(summary["data"]["motion"]["trackCount"], json!(1));

    // Write valid animated file & static file and run `figsmith motion validate` CLI subcommand
    let valid_path = td.path().join("animated.figsmith");
    let static_path = td.path().join("static.figsmith");
    {
        let h = srv.harness.lock().unwrap();
        let animated_doc = &h.branch("priv_motion").unwrap().doc;
        fs::write(&valid_path, figsmith_core::io::encode_plain(animated_doc).unwrap()).unwrap();
        let mut static_doc = animated_doc.clone();
        static_doc.motion = None;
        fs::write(&static_path, figsmith_core::io::encode_plain(&static_doc).unwrap()).unwrap();
    }

    let cli_ok = Cli::try_parse_from([
        "figsmith",
        "motion",
        "validate",
        valid_path.to_str().unwrap(),
        "--json",
    ])
    .unwrap();
    assert_eq!(execute(cli_ok), 0);

    let cli_missing = Cli::try_parse_from([
        "figsmith",
        "motion",
        "validate",
        static_path.to_str().unwrap(),
        "--json",
    ])
    .unwrap();
    assert_eq!(execute(cli_missing), 4);
}

#[test]
fn t27_motion_mcp_error_paths_and_cli_binary_validate() {
    use std::process::Command;

    let td = tempfile::tempdir().unwrap();
    let srv = make_mcp(td.path(), PrivacyPolicy::default());
    let created = ok_json(
        srv.execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "merr", "title": "Motion Error Paths", "preset": "nature-2col",
                "heightMm": 100, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap(),
    );
    let mut rev = created["rev"].as_u64().unwrap() as u32;

    // 1. add_motion_beat / animate_nodes before configure_motion fail with NOT_FOUND
    let e_beat_early = err_json(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "beat": {"id": "b1", "title": "T", "caption": "C", "startS": 0.0, "endS": 3.0, "camera": null, "spotlight": null}
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_beat_early["error"]["code"], "NOT_FOUND");

    let e_anim_early = err_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "tracks": [{"nodeId": "panel-1", "actions": [{"kind": "fade_in", "startS": 0.0, "durationS": 1.0, "easing": "ease_out"}]}]
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_anim_early["error"]["code"], "NOT_FOUND");

    // 2. Integer schema rejects `.0` float; camera zoom outside [1, 8] rejected; oneOf error points at failing field
    let e_int_float = err_json(
        srv.execute_tool_call(
            "configure_motion",
            &json!({
                "documentId": "merr",
                "rev": 0.0,
                "preset": "tweet-16x9",
                "durationS": 10.0,
                "seamlessLoop": false,
                "backdrop": "obsidian",
                "citation": null
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_int_float["error"]["code"], "INVALID_INPUT");

    // Configure motion properly
    let cfg = ok_json(
        srv.execute_tool_call(
            "configure_motion",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "preset": "tweet-16x9",
                "durationS": 10.0,
                "seamlessLoop": false,
                "backdrop": "obsidian",
                "citation": null
            }),
        )
        .unwrap(),
    );
    rev = cfg["rev"].as_u64().unwrap() as u32;

    // 3. Stale rev returns REVISION_CONFLICT BEFORE node/beat validation
    let e_stale = err_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "merr",
                "rev": 0,
                "tracks": [{"nodeId": "does-not-exist", "actions": [{"kind": "fade_in", "startS": 0.0, "durationS": 1.0, "easing": "ease_out"}]}]
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_stale["error"]["code"], "REVISION_CONFLICT");
    assert_eq!(e_stale["error"]["currentRev"], json!(rev));

    // 4. Camera zoom > 8 rejected by prefixItems schema
    let e_zoom = err_json(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "beat": {"id": "b1", "title": "Zoom", "caption": "C", "startS": 0.0, "endS": 4.0, "camera": [50.0, 50.0, 12.0], "spotlight": null}
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_zoom["error"]["code"], "INVALID_INPUT");

    // 5. Discriminator-filtered oneOf error reports exact field pointer (`#52 #5`)
    let e_oneof = err_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "tracks": [{"nodeId": "panel-1", "actions": [{"kind": "fade_in", "startS": 0.0, "durationS": -1.0, "easing": "ease_out"}]}]
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_oneof["error"]["code"], "INVALID_INPUT");
    let e_oneof_str = e_oneof.to_string();
    assert!(
        e_oneof_str.contains("/tracks/0/actions/0/durationS"),
        "expected discriminator-filtered pointer to /tracks/0/actions/0/durationS, got: {e_oneof_str}"
    );

    // Unknown action `kind` must report `/tracks/0/actions/0/kind` (not `dimOpacity`)
    let e_unknown_kind = err_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "tracks": [{"nodeId": "panel-1", "actions": [{"kind": "slide_out", "startS": 0.0, "durationS": 1.0, "easing": "linear"}]}]
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_unknown_kind["error"]["pointer"], json!("/tracks/0/actions/0/kind"));

    // Target format discriminator (`svg` with non-null `dpi`) must report `/target/dpi`
    let e_target_dpi = err_json(
        srv.execute_tool_call(
            "run_reviewer_audit",
            &json!({"documentId": "merr", "rev": rev, "target": {"format": "svg", "dpi": 300}}),
        )
        .unwrap(),
    );
    assert_eq!(e_target_dpi["error"]["pointer"], json!("/target/dpi"));

    // Stale rev on `place_icon` must return REVISION_CONFLICT BEFORE unknown icon lookup (`#52 #6`)
    let e_place_stale = err_json(
        srv.execute_tool_call(
            "place_icon",
            &json!({
                "documentId": "merr", "rev": 0, "nodeId": "ic_stale", "layerId": "main",
                "originMm": [10, 10], "iconId": "nonexistent_icon_xyz", "widthMm": 10, "style": "studio"
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_place_stale["error"]["code"], "REVISION_CONFLICT");
    assert_eq!(e_place_stale["error"]["currentRev"], json!(rev));

    // Shared CLI pixel-sniff detects whitespace-obfuscated data URI & raw base64 PNG header (`#53 #11`)
    assert!(copilot::prompt_contains_embedded_pixels("look at da ta : image / png;base64,abc"));
    assert!(copilot::prompt_contains_embedded_pixels("inline base64,iVBORw0KGgoAAAANS"));
    assert!(!copilot::prompt_contains_embedded_pixels("draw a TCR pathway with 3 steps"));

    // 6. Add beat, upsert same beat, reject overlapping beat, reject shrinking durationS below beat
    let b1 = ok_json(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "beat": {"id": "b1", "title": "Intro", "caption": "First", "startS": 0.0, "endS": 6.0, "camera": [91.5, 50.0, 1.0], "spotlight": null}
            }),
        )
        .unwrap(),
    );
    rev = b1["rev"].as_u64().unwrap() as u32;

    // Upsert b1
    let b1_up = ok_json(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "beat": {"id": "b1", "title": "Intro Updated", "caption": "First", "startS": 0.0, "endS": 6.0, "camera": [91.5, 50.0, 1.0], "spotlight": null}
            }),
        )
        .unwrap(),
    );
    assert_eq!(b1_up["data"]["beatCount"], json!(1));
    rev = b1_up["rev"].as_u64().unwrap() as u32;

    // Overlapping b2 fails
    let e_overlap = err_json(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "beat": {"id": "b2", "title": "Overlap", "caption": "Bad", "startS": 4.0, "endS": 8.0, "camera": null, "spotlight": null}
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_overlap["error"]["code"], "INVALID_INPUT");

    // Shrinking durationS below beat endS fails
    let e_shrink = err_json(
        srv.execute_tool_call(
            "configure_motion",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "preset": "tweet-16x9",
                "durationS": 4.0,
                "seamlessLoop": false,
                "backdrop": "obsidian",
                "citation": null
            }),
        )
        .unwrap(),
    );
    assert_eq!(e_shrink["error"]["code"], "INVALID_INPUT");

    // 7. clear_motion invalid scope:"all"+nodeIds rejected; scope:"tracks"+nodeIds:null clears tracks only
    let e_clear_all = err_json(
        srv.execute_tool_call(
            "clear_motion",
            &json!({"documentId": "merr", "rev": rev, "scope": "all", "nodeIds": ["panel-1"]}),
        )
        .unwrap(),
    );
    assert_eq!(e_clear_all["error"]["code"], "INVALID_INPUT");

    let cleared_tracks = ok_json(
        srv.execute_tool_call(
            "clear_motion",
            &json!({"documentId": "merr", "rev": rev, "scope": "tracks", "nodeIds": null}),
        )
        .unwrap(),
    );
    assert_eq!(cleared_tracks["data"]["removedBeats"], json!(0));
    rev = cleared_tracks["rev"].as_u64().unwrap() as u32;

    // 8. Spawn real `figsmith` binary for `motion validate` across valid plain, .figsmithz,
    //    structurally-invalid motion (exit 4 + MotionValidationReport), and corrupt/missing (exit 1).
    let bin = env!("CARGO_BIN_EXE_figsmith");
    let anim = ok_json(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "merr",
                "rev": rev,
                "tracks": [{"nodeId": "panel-1", "actions": [{"kind": "fade_in", "startS": 0.2, "durationS": 0.8, "easing": "ease_out"}]}]
            }),
        )
        .unwrap(),
    );
    rev = anim["rev"].as_u64().unwrap() as u32;
    let _ = ok_json(
        srv.execute_tool_call(
            "save_document",
            &json!({"documentId": "merr", "rev": rev, "file": "ok.figsmith", "portable": false}),
        )
        .unwrap(),
    );
    let _ = ok_json(
        srv.execute_tool_call(
            "save_document",
            &json!({"documentId": "merr", "rev": rev, "file": "ok.figsmithz", "portable": true}),
        )
        .unwrap(),
    );

    // Plain valid -> exit 0 + valid:true JSON
    let out_plain = Command::new(bin)
        .args(["motion", "validate", td.path().join("ok.figsmith").to_str().unwrap(), "--json"])
        .output()
        .unwrap();
    assert_eq!(out_plain.status.code(), Some(0));
    let j_plain: Value = serde_json::from_slice(&out_plain.stdout).unwrap();
    assert_eq!(j_plain["valid"], json!(true));
    assert_eq!(j_plain["frameCount"], json!(300));

    // Portable .figsmithz valid -> exit 0
    let out_zip = Command::new(bin)
        .args(["motion", "validate", td.path().join("ok.figsmithz").to_str().unwrap(), "--json"])
        .output()
        .unwrap();
    assert_eq!(out_zip.status.code(), Some(0));
    let j_zip: Value = serde_json::from_slice(&out_zip.stdout).unwrap();
    assert_eq!(j_zip["valid"], json!(true));

    // Structurally invalid motion (dangling track nodeId + seamlessLoop mismatch) -> exit 4 + full report
    let mut bad_doc_val: Value =
        serde_json::from_slice(&fs::read(td.path().join("ok.figsmith")).unwrap()).unwrap();
    bad_doc_val["motion"]["seamlessLoop"] = json!(true);
    bad_doc_val["motion"]["tracks"][0]["nodeId"] = json!("ghost-node");
    let bad_motion_path = td.path().join("bad_motion.figsmith");
    fs::write(&bad_motion_path, serde_json::to_vec(&bad_doc_val).unwrap()).unwrap();
    let out_bad = Command::new(bin)
        .args(["motion", "validate", bad_motion_path.to_str().unwrap(), "--json"])
        .output()
        .unwrap();
    assert_eq!(out_bad.status.code(), Some(4));
    let j_bad: Value = serde_json::from_slice(&out_bad.stdout).unwrap();
    assert_eq!(j_bad["valid"], json!(false));
    let codes: Vec<&str> = j_bad["issues"]
        .as_array()
        .unwrap()
        .iter()
        .filter_map(|i| i["code"].as_str())
        .collect();
    assert!(codes.contains(&"STRUCTURAL_INVALID"), "got codes: {codes:?}");

    // Missing file -> exit 1
    let out_missing = Command::new(bin)
        .args(["motion", "validate", td.path().join("no_such.figsmith").to_str().unwrap(), "--json"])
        .output()
        .unwrap();
    assert_eq!(out_missing.status.code(), Some(1));
}
