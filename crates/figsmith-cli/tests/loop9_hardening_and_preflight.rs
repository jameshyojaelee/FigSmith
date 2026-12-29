//! Loop 9 Feature & Adversarial Hardening Suite for FigSmith:
//! 1. Recursive `additionalProperties: false` & deep `UNKNOWN_ARGUMENT` + `did_you_mean` / `didYouMean`
//!    (`executed: false`) across all 35 MCP tools (top-level, nested objects, arrays, `anyOf`, `oneOf`,
//!    snake_case parameter typos, and JSON-RPC `tools/call` `params` typos).
//! 2. Loopback HTTP & `biosuite_push` security hardening: branchless constant-time Bearer auth,
//!    pre-auth `Host`/`Origin`/CRLF checks (port `0`, leading-zero port `080`, `Origin: null`,
//!    lookalike domains, control bytes), mandatory SHA-256 + `cleanSha256` verification,
//!    `figsmith_svg::firewall` enforcement, PNG IHDR+IEND validation, honest refusal of unimplemented
//!    stub push modes/contracts without advancing `rev` or polluting `.figsmith-cache`, and real
//!    `Branch::commit` scene mutation + replay idempotency.
//! 3. `osi.preflight/1` Journal Preflight Report Exporter across `Nature`, `Science`, `Cell`, and `PLOS`
//!    (`single`, `1.5`, `double` column mm bounds), effective raster DPI floor (including zero-DPI,
//!    `[0, 0]`, `NaN`/`Inf`, and PLOS 600 DPI cap), `>= 7.0 pt` typography floor, Okabe-Ito CVD
//!    pass/fail, `osi-handoff-v2` panel provenance + R-18 redaction, and CLI/MCP `preflight_report`.

use std::fs;
use std::sync::{Arc, Mutex};

use base64::Engine as _;
use clap::Parser;
use figsmith_cli::biosuite_client::ingest_osi_handoff_v2_with_summary;
use figsmith_cli::biosuite_push::{
    constant_time_eq, process_verified_panel_push, validate_loopback_host,
    validate_loopback_origin, verify_bearer_auth_header, PushReplayCache,
};
use figsmith_cli::catalog::Catalog;
use figsmith_cli::cli::{execute, Cli};
use figsmith_cli::engine;
use figsmith_cli::mcp::{check_http_admission, FigSmithMcpServer};
use figsmith_cli::registry::{self, verify_recursive_closed_object_schemas};
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::Workspace;
use figsmith_core::auditor::{AuditInputs, GateStatus, Target, TargetFormat};
use figsmith_core::biosuite::{tokens_equal, PrivacyPolicy};
use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_core::preflight::{
    evaluate_preflight_report, resolve_preflight_preset, ColumnSpan, PreflightOptions,
    PreflightProvenanceStatus, OSI_PREFLIGHT_SCHEMA,
};
use figsmith_core::schema::{
    id, App, FigSmithDocV1, LinkedPanelNode, Paint, Preset, RenderFormat, RenderSpec, Run,
    SceneNode, Selector, SelectorKind, ShapeKind, ShapeNode, Source, TextAlign, TextNode,
};
use figsmith_core::sha256_hex;
use hyper::header::{HeaderMap, HeaderValue, AUTHORIZATION, HOST, ORIGIN};
use serde_json::{json, Value};

fn sample_png_bytes(w: u32, h: u32) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    pm.fill(tiny_skia::Color::from_rgba8(0, 114, 178, 255));
    pm.encode_png().unwrap()
}

fn parse_tool_error(res: rmcp::model::CallToolResult) -> Value {
    assert_eq!(res.is_error, Some(true), "expected MCP tool error, got {res:?}");
    let txt = res.content[0].as_text().unwrap().text.as_str();
    serde_json::from_str(txt).unwrap()
}

// =================================================================================================
// 1. Recursive Closed-Schema & Deep Unknown-Argument Rejection Across All 35 MCP Tools
// =================================================================================================

#[test]
fn loop9_1_all_35_mcp_tools_enforce_recursive_closed_schemas_and_deep_unknown_arg_rejection() {
    let tools = FigSmithMcpServer::tools_list();
    assert_eq!(tools.len(), 38);

    // 1. Every published `tools/list` inputSchema enforces recursive `additionalProperties: false`
    //    at root AND on every nested object / `$defs` / `anyOf` / `oneOf` / `items` sub-schema.
    for tool in &tools {
        let schema_val = serde_json::to_value(&tool.input_schema).unwrap();
        assert_eq!(
            schema_val.get("additionalProperties"),
            Some(&json!(false)),
            "root inputSchema of '{}' must have additionalProperties: false",
            tool.name
        );
        verify_recursive_closed_object_schemas(&schema_val, &tool.name).unwrap_or_else(|e| {
            panic!("tool '{}' has open nested object schema: {e}", tool.name)
        });
    }

    let td = tempfile::tempdir().unwrap();
    let srv = FigSmithMcpServer::new(Arc::new(Mutex::new(Harness::new(
        Workspace::new(td.path()),
        Catalog::discover(&[]),
        PrivacyPolicy::default(),
    ))));

    // 2. Every single one of the 35 tools rejects an injected top-level unknown argument with
    //    `executed: false`, `osiCode: "UNKNOWN_ARGUMENT"`, `unknownArgument`, `didYouMean`, `did_you_mean`.
    for (tool_name, _) in registry::TOOLS {
        let res = srv
            .execute_tool_call(tool_name, &json!({ "__unexpectedArg__": true }))
            .unwrap();
        let err = parse_tool_error(res);
        assert_eq!(err["executed"], json!(false), "tool {tool_name}");
        assert_eq!(err["osiCode"], json!("UNKNOWN_ARGUMENT"), "tool {tool_name}");
        assert_eq!(
            err["unknownArgument"],
            json!("__unexpectedArg__"),
            "tool {tool_name}"
        );
        assert!(err["didYouMean"].is_array(), "tool {tool_name}");
        assert!(err["did_you_mean"].is_array(), "tool {tool_name}");
    }

    // 3. Misspelled optional arguments on zero-required-arg or optional-arg tools NEVER run defaults!
    //    (e.g. `preflight_report` with `preste` instead of `preset`, or `list_journal_presets` with `filter`).
    let _ = srv
        .execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "closed-doc",
                "title": "Closed Schema Test",
                "preset": "nature-1col",
                "heightMm": 90.0,
                "rows": 1,
                "cols": 1,
                "marginMm": 4.0,
                "gapMm": 2.0
            }),
        )
        .unwrap();

    let typo_preflight = parse_tool_error(
        srv.execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "preste": "nature-1.5col"
            }),
        )
        .unwrap(),
    );
    assert_eq!(typo_preflight["executed"], json!(false));
    assert_eq!(typo_preflight["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(typo_preflight["unknownArgument"], json!("preste"));
    assert!(typo_preflight["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("preset")));

    // Snake_case parameter typo (`require_handoff_v2` -> suggests `requireHandoffV2`, `zero_only` -> `zeroOnly`).
    let snake_typo = parse_tool_error(
        srv.execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "require_handoff_v2": true
            }),
        )
        .unwrap(),
    );
    assert_eq!(snake_typo["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert!(snake_typo["didYouMean"]
        .as_array()
        .unwrap()
        .contains(&json!("requireHandoffV2")));

    // 4. Deep nested `anyOf` unknown-argument propagation:
    //    - `create_microplate.binding` (`selector | null`) with typo `artifcatId`
    //    - `configure_motion.citation` (`motionCitation | null`) with typo `titel`
    //    - `add_motion_beat.beat.spotlight` (`motionSpotlight | null`) with typo `nodeIDs`
    //    - `preflight_report.target` (`target | null`) with typo `dpI`
    let err_anyof_selector = parse_tool_error(
        srv.execute_tool_call(
            "create_microplate",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "nodeId": "mp1",
                "layerId": "main",
                "originMm": [5.0, 5.0],
                "format": 6,
                "widthMm": 30.0,
                "wells": [],
                "binding": {
                    "app": "sigcurve",
                    "file": "plate.json",
                    "kind": "plate",
                    "key": "p1",
                    "artifcatId": "bad-typo"
                }
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_anyof_selector["executed"], json!(false));
    assert_eq!(err_anyof_selector["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_anyof_selector["unknownArgument"], json!("artifcatId"));
    assert_eq!(err_anyof_selector["error"]["pointer"], json!("/binding/artifcatId"));
    assert!(err_anyof_selector["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("artifactId")));

    let err_anyof_citation = parse_tool_error(
        srv.execute_tool_call(
            "configure_motion",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "preset": "tweet-16x9",
                "durationS": 10.0,
                "seamlessLoop": false,
                "backdrop": "obsidian",
                "citation": { "titel": "Typo Title", "doi": null }
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_anyof_citation["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_anyof_citation["unknownArgument"], json!("titel"));
    assert!(err_anyof_citation["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("title")));

    let err_anyof_spotlight = parse_tool_error(
        srv.execute_tool_call(
            "add_motion_beat",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "beat": {
                    "id": "b1",
                    "title": "Intro",
                    "caption": "Step 1",
                    "startS": 0.0,
                    "endS": 3.0,
                    "camera": null,
                    "spotlight": { "nodeIDs": ["panel-1"], "dimOpacity": 0.4 }
                }
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_anyof_spotlight["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_anyof_spotlight["unknownArgument"], json!("nodeIDs"));
    assert!(err_anyof_spotlight["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("nodeIds")));

    // 5. Deep nested `oneOf` unknown-argument propagation:
    //    - `update_node.change` (`{"orignMm": [1, 2]}` AND `{"originMm": [1, 2], "extraKey": 1}`)
    //    - `animate_nodes.tracks[0].actions[0]` (`{"kind": "move_to", ..., "dxMM": 5}`)
    //    - `run_reviewer_audit.target` (`{"format": "png", "dpI": 300}`)
    let err_oneof_single_typo = parse_tool_error(
        srv.execute_tool_call(
            "update_node",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "nodeId": "panel-1",
                "change": { "orignMm": [10.0, 20.0] }
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_oneof_single_typo["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_oneof_single_typo["unknownArgument"], json!("orignMm"));
    assert!(
        err_oneof_single_typo["did_you_mean"]
            .as_array()
            .unwrap()
            .contains(&json!("originMm")),
        "expected union oneOf suggestions to include originMm, got {:?}",
        err_oneof_single_typo["did_you_mean"]
    );

    let err_oneof_extra_key = parse_tool_error(
        srv.execute_tool_call(
            "update_node",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "nodeId": "panel-1",
                "change": { "originMm": [10.0, 20.0], "exrta": 1 }
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_oneof_extra_key["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(
        err_oneof_extra_key["unknownArgument"],
        json!("exrta"),
        "must pinpoint the extra key 'exrta' rather than known key 'originMm'"
    );

    let err_oneof_action = parse_tool_error(
        srv.execute_tool_call(
            "animate_nodes",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "tracks": [{
                    "nodeId": "panel-1",
                    "actions": [{
                        "kind": "move_to",
                        "startS": 0.0,
                        "durationS": 1.0,
                        "easing": "linear",
                        "dxMM": 10.0,
                        "dyMm": 5.0
                    }]
                }]
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_oneof_action["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_oneof_action["unknownArgument"], json!("dxMM"));
    assert!(err_oneof_action["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("dxMm")));

    let err_oneof_target = parse_tool_error(
        srv.execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "closed-doc",
                "rev": 0,
                "target": { "format": "png", "dpI": 300 }
            }),
        )
        .unwrap(),
    );
    assert_eq!(err_oneof_target["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(err_oneof_target["unknownArgument"], json!("dpI"));
    assert!(err_oneof_target["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("dpi")));

    // 6. JSON-RPC `tools/call` envelope rejects misspelled `params.argumets` (never runs `{}` default!).
    let (status, rpc_resp) = srv.handle_jsonrpc_value(&json!({
        "jsonrpc": "2.0",
        "id": 99,
        "method": "tools/call",
        "params": {
            "name": "list_journal_presets",
            "argumets": { "unused": 1 }
        }
    }));
    assert_eq!(status, 200);
    let rpc_err = &rpc_resp.unwrap()["error"];
    assert_eq!(rpc_err["code"], json!(-32602));
    assert_eq!(rpc_err["data"]["executed"], json!(false));
    assert_eq!(rpc_err["data"]["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(rpc_err["data"]["unknownArgument"], json!("argumets"));
    assert!(rpc_err["data"]["did_you_mean"]
        .as_array()
        .unwrap()
        .contains(&json!("arguments")));
}

// =================================================================================================
// 2. Loopback Bridge Auth/Origin/CRLF & Verified Panel Push Hardening
// =================================================================================================

#[test]
fn loop9_2_loopback_auth_origin_crlf_and_verified_panel_push_hardening() {
    // 1. Constant-time comparison fixes length XOR u8-truncation bug (e.g. len diff == 256!)
    let tok = "a".repeat(64);
    let padded_256 = format!("{tok}{}", "\0".repeat(256));
    assert!(!constant_time_eq(padded_256.as_bytes(), tok.as_bytes()));
    assert!(!tokens_equal(&padded_256, &tok));
    assert!(constant_time_eq(tok.as_bytes(), tok.as_bytes()));
    assert!(tokens_equal(&tok, &tok));

    // 2. Bearer header validator rejects CRLF, spaces, empty, wrong prefix, and duplicate headers.
    assert!(verify_bearer_auth_header(&[&format!("Bearer {tok}")], &tok));
    assert!(!verify_bearer_auth_header(&[], &tok));
    assert!(!verify_bearer_auth_header(
        &[&format!("Bearer {tok}"), &format!("Bearer {tok}")],
        &tok
    ));
    assert!(!verify_bearer_auth_header(
        &[&format!("Bearer {tok}\r\nX-Injected: 1")],
        &tok
    ));
    assert!(!verify_bearer_auth_header(&["Basic dXNlcjpwYXNz"], &tok));

    // 3. Host & Origin validators block port 0, leading-zero ports, CRLF, userinfo, paths, and lookalikes.
    assert!(validate_loopback_host(&["127.0.0.1:47861"], 47861));
    assert!(validate_loopback_host(&["[::1]:47861"], 47861));
    assert!(!validate_loopback_host(&["127.0.0.1:47861"], 0));
    assert!(!validate_loopback_host(&["127.0.0.1:47861\r\nEvil: 1"], 47861));
    assert!(!validate_loopback_host(&["127.0.0.2:47861"], 47861));

    assert!(validate_loopback_origin(&[]));
    assert!(validate_loopback_origin(&["tauri://localhost"]));
    assert!(validate_loopback_origin(&["figasset://localhost"]));
    assert!(validate_loopback_origin(&["http://127.0.0.1:5173"]));
    assert!(validate_loopback_origin(&["http://[::1]:47861"]));
    for bad_origin in [
        "null",
        "NULL",
        "http://127.0.0.1:0",
        "http://[::1]:0",
        "http://127.0.0.1:080",
        "http://127.0.0.1:65536",
        "http://127.0.0.1:5173/path",
        "http://user@127.0.0.1:5173",
        "http://localhost.evil.com:5173",
        "https://127.0.0.1:5173",
        "http://127.0.0.1:5173\r\nX-Smuggled: 1",
    ] {
        assert!(
            !validate_loopback_origin(&[bad_origin]),
            "Origin '{bad_origin:?}' must be rejected"
        );
    }

    // Verify `mcp::check_http_admission` enforces identical rules on Hyper HeaderMap.
    let mut hm = HeaderMap::new();
    hm.insert(HOST, HeaderValue::from_static("127.0.0.1:47862"));
    hm.insert(ORIGIN, HeaderValue::from_static("http://127.0.0.1:0"));
    hm.insert(
        AUTHORIZATION,
        HeaderValue::from_str(&format!("Bearer {tok}")).unwrap(),
    );
    assert_eq!(
        check_http_admission("127.0.0.1".parse().unwrap(), &hm, 47862, &tok),
        Err(hyper::StatusCode::FORBIDDEN)
    );

    // 4. Verified panel push engine tests:
    let td = tempfile::tempdir().unwrap();
    let mut harness = Harness::new(
        Workspace::new(td.path()),
        Catalog::discover(&[]),
        PrivacyPolicy::default(),
    );
    harness
        .call(
            "create_journal_plate",
            &json!({
                "documentId": "push-doc",
                "title": "Push Hardening",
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

    let raw_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 40"><metadata>strip-me</metadata><rect width="80" height="40" fill="#0072B2"/></svg>"##;
    let raw_svg_b64 = base64::engine::general_purpose::STANDARD.encode(raw_svg);
    let raw_svg_sha = sha256_hex(raw_svg);
    let clean_svg_sha = figsmith_core::figsmith_svg::osi_canonical::sanitize_osi_svg(raw_svg)
        .unwrap()
        .clean_sha256;
    let _ = (sanitize_and_validate, FirewallConfig::default());

    // (a) Unknown field in PushRequest or panel rejected (closed schema)
    let out_unknown_key = process_verified_panel_push(
        serde_json::to_vec(&json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "r-unk",
            "documentId": "push-doc",
            "baseRev": 0,
            "nodeId": "p1",
            "layerId": "main",
            "originMm": [5.0, 5.0],
            "unexpectedField": true,
            "panel": { "bodyBase64": raw_svg_b64, "sha256": raw_svg_sha }
        }))
        .unwrap()
        .as_slice(),
        &replays,
        &h_mutex,
    );
    assert_eq!(out_unknown_key.status_code, 422);

    // (b) Missing SHA-256 rejected (422 INVALID_INPUT)
    let out_no_sha = process_verified_panel_push(
        serde_json::to_vec(&json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "r-nosha",
            "documentId": "push-doc",
            "baseRev": 0,
            "nodeId": "p1",
            "layerId": "main",
            "originMm": [5.0, 5.0],
            "panel": { "bodyBase64": raw_svg_b64 }
        }))
        .unwrap()
        .as_slice(),
        &replays,
        &h_mutex,
    );
    assert_eq!(out_no_sha.status_code, 422);

    // (c) Wrong raw SHA-256 and wrong `cleanSha256` rejected with `HASH_MISMATCH`
    let out_bad_raw_sha = process_verified_panel_push(
        serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "r-badraw",
            "documentId": "push-doc",
            "baseRev": 0,
            "nodeId": "p1",
            "layerId": "main",
            "originMm": [5.0, 5.0],
            "panel": {
                "payloadContract": "osi.panel.svg/1",
                "bodyBase64": raw_svg_b64,
                "rawSha256": "f".repeat(64)
            }
        }))
        .unwrap()
        .as_slice(),
        &replays,
        &h_mutex,
    );
    assert_eq!(out_bad_raw_sha.status_code, 422);
    assert!(out_bad_raw_sha.json_body.contains("HASH_MISMATCH"));

    let out_bad_clean_sha = process_verified_panel_push(
        serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "r-badclean",
            "documentId": "push-doc",
            "baseRev": 0,
            "nodeId": "p1",
            "layerId": "main",
            "originMm": [5.0, 5.0],
            "panel": {
                "payloadContract": "osi.panel.svg/1",
                "bodyBase64": raw_svg_b64,
                "rawSha256": raw_svg_sha,
                "cleanSha256": "e".repeat(64)
            }
        }))
        .unwrap()
        .as_slice(),
        &replays,
        &h_mutex,
    );
    assert_eq!(out_bad_clean_sha.status_code, 422);
    assert!(out_bad_clean_sha.json_body.contains("HASH_MISMATCH"));

    // (d) XSS SVG (`<script>`, `<switch>`, `onload=`) rejected by `figsmith_svg::firewall` with `FORBIDDEN`
    let xss_svg = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10" onload="alert(1)"/><script>alert(1)</script></svg>"#;
    let out_xss = process_verified_panel_push(
        serde_json::to_vec(&json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "r-xss",
            "documentId": "push-doc",
            "baseRev": 0,
            "nodeId": "p1",
            "layerId": "main",
            "originMm": [5.0, 5.0],
            "panel": {
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(xss_svg),
                "sha256": sha256_hex(xss_svg)
            }
        }))
        .unwrap()
        .as_slice(),
        &replays,
        &h_mutex,
    );
    assert_eq!(out_xss.status_code, 422);
    assert!(out_xss.json_body.contains("FORBIDDEN"));

    // (e) Unimplemented push modes (`mode: "replace"`, `osi.plate/1`, missing `bodyBase64`) refused honestly
    //     with zero `rev` bump and zero `.figsmith-cache` writes!
    for (rid, stub_req) in [
        (
            "r-mode",
            json!({
                "protocol": "figsmith-panel-push-v1",
                "mode": "replace",
                "requestId": "r-mode",
                "documentId": "push-doc",
                "baseRev": 0,
                "nodeId": "p1",
                "layerId": "main",
                "originMm": [5.0, 5.0],
                "panel": { "bodyBase64": raw_svg_b64, "sha256": raw_svg_sha }
            }),
        ),
        (
            "r-plate",
            json!({
                "protocol": "osi-handoff-v2",
                "requestId": "r-plate",
                "documentId": "push-doc",
                "baseRev": 0,
                "nodeId": "p1",
                "layerId": "main",
                "originMm": [5.0, 5.0],
                "panel": {
                    "payloadContract": "osi.plate/1",
                    "bodyBase64": base64::engine::general_purpose::STANDARD.encode(b"{}"),
                    "rawSha256": sha256_hex(b"{}")
                }
            }),
        ),
        (
            "r-nob64",
            json!({
                "protocol": "figsmith-panel-push-v1",
                "requestId": "r-nob64",
                "documentId": "push-doc",
                "baseRev": 0,
                "nodeId": "p1",
                "layerId": "main",
                "originMm": [5.0, 5.0],
                "panel": { "file": "some/local.svg", "sha256": raw_svg_sha }
            }),
        ),
    ] {
        let out_stub = process_verified_panel_push(
            &serde_json::to_vec(&stub_req).unwrap(),
            &replays,
            &h_mutex,
        );
        assert_eq!(out_stub.status_code, 422, "stub {rid} must return 422");
        assert!(!out_stub.json_body.contains("\"inserted\""));
    }
    assert_eq!(
        h_mutex.lock().unwrap().branch("push-doc").unwrap().rev,
        0,
        "failed pushes must never increment document rev"
    );
    assert!(
        !td.path().join(".figsmith-cache").exists(),
        "failed pushes must not pollute .figsmith-cache"
    );

    // (f) Truncated PNG (missing IEND) rejected even when SHA-256 of truncated bytes matches!
    let mut trunc_png = sample_png_bytes(64, 64);
    trunc_png.truncate(trunc_png.len() - 6);
    let out_trunc_png = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "r-trunc-png",
            "documentId": "push-doc",
            "baseRev": 0,
            "nodeId": "p-trunc",
            "layerId": "main",
            "originMm": [5.0, 5.0],
            "panel": {
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(&trunc_png),
                "sha256": sha256_hex(&trunc_png)
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(out_trunc_png.status_code, 422);

    // (g) Valid `osi-handoff-v2` SVG push with verified `rawSha256` + `cleanSha256` commits `rev: 1`
    //     and stores ONLY sanitized `clean_xml` in `.figsmith-cache`!
    let valid_push_bytes = serde_json::to_vec(&json!({
        "protocol": "osi-handoff-v2",
        "requestId": "r-ok-svg",
        "documentId": "push-doc",
        "baseRev": 0,
        "nodeId": "pushed-svg-1",
        "layerId": "main",
        "originMm": [6.0, 8.0],
        "panel": {
            "schemaVersion": "osi-handoff-v2",
            "fromApp": "sigcurve",
            "payloadContract": "osi.panel.svg/1",
            "mimeType": "image/svg+xml",
            "bodyBase64": raw_svg_b64,
            "sizeBytes": raw_svg.len(),
            "rawSha256": raw_svg_sha,
            "cleanSha256": clean_svg_sha,
            "widthMm": 70.0,
            "heightMm": 35.0
        }
    }))
    .unwrap();
    let ok_svg = process_verified_panel_push(&valid_push_bytes, &replays, &h_mutex);
    assert_eq!(ok_svg.status_code, 200, "{}", ok_svg.json_body);
    assert!(ok_svg.committed_sync.is_some());
    assert_eq!(h_mutex.lock().unwrap().branch("push-doc").unwrap().rev, 1);
    let cached_clean = fs::read_to_string(td.path().join(".figsmith-cache").join(&clean_svg_sha)).unwrap();
    assert!(!cached_clean.contains("<metadata>"));

    // Idempotent replay returns 200 OK without re-emitting `committed_sync` or bumping `rev`.
    let replay_ok = process_verified_panel_push(&valid_push_bytes, &replays, &h_mutex);
    assert_eq!(replay_ok.status_code, 200);
    assert!(replay_ok.committed_sync.is_none());
    assert_eq!(h_mutex.lock().unwrap().branch("push-doc").unwrap().rev, 1);

    // Valid calibrated PNG push commits `rev: 2`.
    let good_png = sample_png_bytes(600, 400);
    let good_png_sha = sha256_hex(&good_png);
    let ok_png = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "r-ok-png",
            "documentId": "push-doc",
            "baseRev": 1,
            "nodeId": "pushed-png-1",
            "layerId": "main",
            "originMm": [95.0, 8.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.png/1",
                "mimeType": "image/png",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(&good_png),
                "rawSha256": good_png_sha,
                "nativePx": [600, 400],
                "widthMm": 50.8,
                "heightMm": 33.867,
                "calibration": { "status": "measured", "umPerExportedPx": 0.5 }
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(ok_png.status_code, 200, "{}", ok_png.json_body);
    assert_eq!(h_mutex.lock().unwrap().branch("push-doc").unwrap().rev, 2);
}

// =================================================================================================
// 3. `osi.preflight/1` Journal Preflight Report Exporter (Presets, Math, NaN/Zero-DPI/Bleed, CLI/MCP)
// =================================================================================================

#[test]
fn loop9_3_preflight_report_presets_nan_bleed_dpi_font7_okabe_ito_provenance_and_cli_mcp() {
    // 1. Verify all 4 publisher families (`Nature`, `Science`, `Cell`, `PLOS`) cover
    //    `single`, `1.5`, and `double` column mm bounds cleanly.
    let expected_matrix = [
        ("nature-1col", "Nature", ColumnSpan::Single, 89.0, 89.0, 247.0, 7.0),
        ("nature-1.5col", "Nature", ColumnSpan::OneAndHalf, 120.0, 136.0, 247.0, 7.0),
        ("nature-2col", "Nature", ColumnSpan::Double, 183.0, 183.0, 247.0, 7.0),
        ("science-1col", "Science", ColumnSpan::Single, 55.0, 57.0, 225.0, 7.0),
        ("science-1.5col", "Science", ColumnSpan::OneAndHalf, 121.0, 121.0, 225.0, 7.0),
        ("science-3col", "Science", ColumnSpan::Double, 184.0, 184.0, 225.0, 7.0),
        ("cell-1col", "Cell", ColumnSpan::Single, 85.0, 85.0, 234.0, 7.0),
        ("cell-1.5col", "Cell", ColumnSpan::OneAndHalf, 114.0, 114.0, 234.0, 7.0),
        ("cell-2col", "Cell", ColumnSpan::Double, 174.0, 174.0, 234.0, 7.0),
        ("plos-1col", "PLOS", ColumnSpan::Single, 66.8, 83.0, 222.3, 8.0),
        ("plos-1.5col", "PLOS", ColumnSpan::OneAndHalf, 132.1, 132.1, 222.3, 8.0),
        ("plos-2col", "PLOS", ColumnSpan::Double, 190.5, 190.5, 222.3, 8.0),
    ];
    for (slug, journal, span, min_w, max_w, max_h, floor_pt) in expected_matrix {
        let spec = resolve_preflight_preset(slug).unwrap_or_else(|| panic!("missing preset {slug}"));
        assert_eq!(spec.journal, journal);
        assert_eq!(spec.column_span, span);
        assert!((spec.min_width_mm - min_w).abs() < 1e-6);
        assert!((spec.max_width_mm - max_w).abs() < 1e-6);
        assert!((spec.max_height_mm - max_h).abs() < 1e-6);
        assert!((spec.effective_font_floor_pt - floor_pt).abs() < 1e-6);
    }

    let td = tempfile::tempdir().unwrap();
    let ws = Workspace::new(td.path());

    // 2. Build a publication-ready Cell 1.5-col (`114 mm`) figure with:
    //    - Okabe-Ito theme
    //    - 7.5 pt text (>= 7.0 pt floor)
    //    - 300+ DPI PNG panel ingested via verified `osi-handoff-v2`
    let handoff_dir = td.path().join("handoff_panel");
    fs::create_dir_all(handoff_dir.join("payload")).unwrap();
    let hi_png = sample_png_bytes(600, 400); // placed at 40 x 26.667 mm -> ~381 DPI >= 300!
    let hi_sha = sha256_hex(&hi_png);
    fs::write(handoff_dir.join("payload/blot.png"), &hi_png).unwrap();
    fs::write(td.path().join("blot_src.png"), &hi_png).unwrap();
    let env_json = json!({
        "schemaVersion": "osi-handoff-v2",
        "handoffId": "22222222-3333-4444-8555-666666666666",
        "fromApp": "pixelogy",
        "toApp": "figsmith",
        "payloadContract": "osi.panel.png/1",
        "mimeType": "image/png",
        "label": "Western Blot",
        "artifactId": "01950000-0000-7000-8000-000000000099",
        "fileName": "blot.png",
        "sizeBytes": hi_png.len(),
        "rawSha256": hi_sha,
        "calibration": { "status": "measured", "umPerExportedPx": 0.25 },
        "provenance": { "sourceSha256": hi_sha, "rawInputSha256s": [] },
        "createdAtIso": "2026-12-25T10:00:00Z"
    });
    fs::write(
        handoff_dir.join("envelope.json"),
        serde_json::to_vec(&env_json).unwrap(),
    )
    .unwrap();
    let (_env, verified, _sum) = ingest_osi_handoff_v2_with_summary(&handoff_dir).unwrap();
    ws.cache_put(&verified.bytes).unwrap();

    let mut clean_doc = FigSmithDocV1::new_empty(id("cell-15"), "Cell 1.5-Col Study", Preset::Cell2Col, 90.0);
    clean_doc.artboard.width_mm = 114.0; // Cell 1.5-column exact width!
    clean_doc.artboard.bleed_mm = 3.0; // Valid 3 mm bleed -> total 120 x 96 mm
    clean_doc.theme = figsmith_core::schema::PaletteId::OkabeIto.theme();
    clean_doc.layers[0].roots.extend([id("box_a"), id("box_b"), id("lbl_ok"), id("blot1")]);
    clean_doc.nodes.insert(
        id("box_a"),
        SceneNode::Shape(ShapeNode {
            id: id("box_a"),
            name: "Group A".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [6.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: ShapeKind::Rect,
            width_mm: 18.0,
            height_mm: 12.0,
            radius_mm: 1.0,
            fill: Some(Paint::new("slot1").unwrap()), // Okabe-Ito #0072B2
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
        }),
    );
    clean_doc.nodes.insert(
        id("box_b"),
        SceneNode::Shape(ShapeNode {
            id: id("box_b"),
            name: "Group B".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [30.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: ShapeKind::Rect,
            width_mm: 18.0,
            height_mm: 12.0,
            radius_mm: 1.0,
            fill: Some(Paint::new("slot2").unwrap()), // Okabe-Ito #E69F00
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
        }),
    );
    clean_doc.nodes.insert(
        id("lbl_ok"),
        SceneNode::Text(TextNode {
            id: id("lbl_ok"),
            name: "Header".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [6.0, 34.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            runs: vec![Run {
                text: "WT vs KO Blot".into(),
                bold: true,
                italic: false,
                baseline: figsmith_core::schema::Baseline::Normal,
                ink: Paint::new("stroke").unwrap(),
            }],
            font_pt: 7.5,
            align: TextAlign::Left,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            font_family: None,
            box_width_mm: None,
            line_height: None,
            letter_spacing_em: None,
            path_id: None,
            path_offset: None,
            halo_hex: None,
            halo_pt: None,
            outlined: None,
            bio_typeset: None,
            species_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    clean_doc.nodes.insert(
        id("blot1"),
        SceneNode::LinkedPanel(LinkedPanelNode {
            id: id("blot1"),
            name: "Blot".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [60.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: id("blot1"),
            width_mm: 40.0,
            height_mm: 26.667,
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
    clean_doc.provenance.insert(
        id("blot1"),
        Source {
            selector: Selector {
                app: App::Pixelogy,
                file: "blot_src.png".into(),
                kind: SelectorKind::Panel,
                key: id("b1"),
                artifact_id: Some(id("art-99")),
            },
            render: RenderSpec {
                preset: Preset::Cell2Col,
                width_mm: 40.0,
                height_mm: 26.667,
                dpi: 300,
                format: RenderFormat::Png,
            },
            history: vec![verified.evidence],
        },
    );

    let rep_pass = engine::run_preflight_report(
        &clean_doc,
        0,
        Some("cell-1.5col"),
        Target::pdf(),
        PreflightOptions {
            require_handoff_v2: true,
            redact_sensitive: false,
        },
        &ws,
        None,
        false,
    )
    .unwrap();
    assert_eq!(rep_pass.schema_version, OSI_PREFLIGHT_SCHEMA);
    assert!(rep_pass.passed, "expected clean Cell 1.5-col preflight pass: {rep_pass:#?}");
    assert_eq!(rep_pass.status, GateStatus::Pass);
    assert_eq!(rep_pass.dimensions.total_width_with_bleed_mm, Some(120.0));
    assert_eq!(rep_pass.dimensions.total_height_with_bleed_mm, Some(96.0));
    assert!(rep_pass.dimensions.content_within_trim);
    assert!(rep_pass.dimensions.content_within_bleed);

    // Bleed-extending artwork (`x = -2.0 mm` within `bleed_mm = 3.0 mm`) sets `content_within_trim = false`
    // yet passes `content_within_bleed = true` (consistent with `FIG-006`)!
    let mut bleed_art_doc = clean_doc.clone();
    if let Some(SceneNode::Shape(s)) = bleed_art_doc.nodes.get_mut(&id("box_a")) {
        s.origin_mm = [-2.0, 10.0];
    }
    let rep_bleed_art = engine::run_preflight_report(
        &bleed_art_doc,
        0,
        Some("cell-1.5col"),
        Target::pdf(),
        PreflightOptions {
            require_handoff_v2: true,
            redact_sensitive: false,
        },
        &ws,
        None,
        false,
    )
    .unwrap();
    assert!(!rep_bleed_art.dimensions.content_within_trim);
    assert!(rep_bleed_art.dimensions.content_within_bleed);
    assert!(rep_bleed_art.dimensions.passed);
    assert!(rep_bleed_art.passed);
    assert!(rep_pass.raster_dpi.observed_min_effective_dpi.unwrap() >= 380.0);
    assert_eq!(rep_pass.typography.floor_pt, 7.0);
    assert_eq!(rep_pass.typography.observed_min_effective_pt, Some(7.5));
    assert!(rep_pass.cvd_accessibility.uses_okabe_ito_palette);
    assert!(rep_pass.cvd_accessibility.all_colors_okabe_ito_or_neutral);
    assert!(
        rep_pass
            .cvd_accessibility
            .observed_min_protan_deutan_delta_e
            .unwrap()
            >= 12.0
    );
    assert_eq!(
        rep_pass.panel_provenance.status,
        PreflightProvenanceStatus::Verified
    );
    assert_eq!(rep_pass.panel_provenance.handoff_v2_nodes, 1);
    assert!(rep_pass.panel_provenance.items[0].media_sha256.is_some());

    // Under R-18 redaction (`redact_sensitive: true`), SHA-256 digests are omitted!
    let rep_redacted = engine::run_preflight_report(
        &clean_doc,
        0,
        Some("cell-1.5col"),
        Target::pdf(),
        PreflightOptions {
            require_handoff_v2: true,
            redact_sensitive: true,
        },
        &ws,
        None,
        false,
    )
    .unwrap();
    assert!(rep_redacted.panel_provenance.privacy_redacted);
    assert!(rep_redacted.panel_provenance.items[0].media_sha256.is_none());
    assert!(rep_redacted.panel_provenance.items[0].source_sha256.is_none());

    // Same 114 mm document evaluated against `cell-1col` (85 mm) fails dimensions!
    let rep_wrong_col = engine::run_preflight_report(
        &clean_doc,
        0,
        Some("cell-1col"),
        Target::pdf(),
        PreflightOptions::default(),
        &ws,
        None,
        false,
    )
    .unwrap();
    assert!(!rep_wrong_col.dimensions.width_within_bounds);
    assert!(!rep_wrong_col.passed);

    // 6.5 pt text passes journal raw 5 pt min on Nature, YET FAILS `osi.preflight/1` `>= 7.0 pt` floor!
    let mut doc_65pt = clean_doc.clone();
    doc_65pt.artboard.width_mm = 124.0; // valid inside `nature-1.5col` [120, 136] mm!
    if let Some(SceneNode::Text(t)) = doc_65pt.nodes.get_mut(&id("lbl_ok")) {
        t.font_pt = 6.5;
    }
    let rep_font_fail = engine::run_preflight_report(
        &doc_65pt,
        0,
        Some("nature-1.5col"),
        Target::pdf(),
        PreflightOptions::default(),
        &ws,
        None,
        false,
    )
    .unwrap();
    assert!(rep_font_fail.dimensions.passed, "124 mm must fit nature-1.5col [120, 136]");
    assert!(!rep_font_fail.typography.passed);
    assert_eq!(rep_font_fail.typography.below_floor_items.len(), 1);
    assert!(!rep_font_fail.passed);

    // Red + Green shapes fail `cvdAccessibility`!
    let mut doc_rg = clean_doc.clone();
    if let Some(SceneNode::Shape(s)) = doc_rg.nodes.get_mut(&id("box_a")) {
        s.fill = Some(Paint::new("#DC2626").unwrap());
    }
    if let Some(SceneNode::Shape(s)) = doc_rg.nodes.get_mut(&id("box_b")) {
        s.fill = Some(Paint::new("#16A34A").unwrap());
        s.origin_mm = [24.0, 10.0]; // touching box_a!
    }
    let rep_cvd_fail = engine::run_preflight_report(
        &doc_rg,
        0,
        Some("cell-1.5col"),
        Target::pdf(),
        PreflightOptions::default(),
        &ws,
        None,
        false,
    )
    .unwrap();
    assert!(!rep_cvd_fail.cvd_accessibility.passed);
    assert!(!rep_cvd_fail.cvd_accessibility.all_colors_okabe_ito_or_neutral);
    assert!(!rep_cvd_fail.passed);

    // 3. Adversarial `NaN`, `Inf`, negative `bleed_mm`, zero-width panel, and `[0, 0]` zero-DPI PNG
    //    NEVER panic, NEVER emit `NaN` in serialized JSON, and ALWAYS report `passed: false`!
    let mut adv_doc = clean_doc.clone();
    adv_doc.artboard.width_mm = f64::NAN;
    adv_doc.artboard.bleed_mm = -2.5;
    if let Some(SceneNode::Text(t)) = adv_doc.nodes.get_mut(&id("lbl_ok")) {
        t.font_pt = f64::NAN;
    }
    if let Some(SceneNode::LinkedPanel(p)) = adv_doc.nodes.get_mut(&id("blot1")) {
        p.width_mm = 0.0;
    }
    adv_doc.provenance.get_mut(&id("blot1")).unwrap().history[0]
        .media
        .native_px = Some([0, 0]);
    let adv_rep = evaluate_preflight_report(
        &adv_doc,
        resolve_preflight_preset("plos-1.5col").unwrap(),
        Target::raster(TargetFormat::Tiff, 0),
        &AuditInputs::default(),
        PreflightOptions::default(),
    );
    assert!(!adv_rep.passed);
    assert!(!adv_rep.dimensions.passed);
    assert!(!adv_rep.dimensions.bleed_valid);
    assert!(!adv_rep.raster_dpi.passed);
    assert!(!adv_rep.raster_dpi.target_dpi_allowed);
    assert_eq!(adv_rep.raster_dpi.observed_min_effective_dpi, Some(0.0));
    assert!(!adv_rep.typography.passed);
    let adv_serialized = serde_json::to_string(&adv_rep).expect("NaN-free JSON serialization");
    assert!(!adv_serialized.contains("NaN") && !adv_serialized.contains("Infinity"));

    // 4. End-to-end CLI `figsmith preflight-report` test (exit 0 on pass, exit 4 on fail, writes `--out`)
    clean_doc.artboard.bleed_mm = 0.0; // standard 0 bleed for canonical `.figsmith` persistence
    let scene_file = td.path().join("cell_15.figsmith");
    fs::write(
        &scene_file,
        figsmith_core::io::encode_plain(&clean_doc).unwrap(),
    )
    .unwrap();
    let out_report_path = td.path().join("preflight_out.json");

    let code_ok = execute(Cli::parse_from([
        "figsmith",
        "preflight-report",
        scene_file.to_str().unwrap(),
        "--preset",
        "cell-1.5col",
        "--require-handoff-v2",
        "--out",
        out_report_path.to_str().unwrap(),
        "--json",
    ]));
    assert_eq!(code_ok, 0, "clean preflight-report CLI must exit 0");
    let written_rep: Value =
        serde_json::from_slice(&fs::read(&out_report_path).unwrap()).unwrap();
    assert_eq!(written_rep["schemaVersion"], json!("osi.preflight/1"));
    assert_eq!(written_rep["passed"], json!(true));

    let code_fail = execute(Cli::parse_from([
        "figsmith",
        "preflight-report",
        scene_file.to_str().unwrap(),
        "--preset",
        "plos-2col",
        "--json",
    ]));
    assert_eq!(code_fail, 4, "mismatched column width preflight-report CLI must exit 4");
}

// =================================================================================================
// 4. Live `figsmith mcp stdio` & `figsmith mcp http` Closed JSON-RPC `params` & Duplicate-Key Gate
// =================================================================================================

#[test]
fn loop9_4_live_stdio_and_http_closed_jsonrpc_params_and_duplicate_keys() {
    use std::io::{BufRead, BufReader, Read, Write};
    use std::net::{SocketAddr, TcpListener, TcpStream};
    use std::process::{Command, Stdio};
    use std::time::{Duration, Instant};

    let bin = env!("CARGO_BIN_EXE_figsmith");
    let td = tempfile::tempdir().unwrap();

    // A. Live `figsmith mcp stdio` child process must reject `params.argumets` on `tools/call`
    //    and `prompts/get`, `params.extraKey` on `resources/read`, and duplicate JSON keys!
    let mut stdio_child = Command::new(bin)
        .current_dir(td.path())
        .args(["mcp", "stdio"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .expect("spawn figsmith mcp stdio");

    let mut child_in = stdio_child.stdin.take().unwrap();
    let lines_to_send = [
        r#"{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"prosecutor-repro","version":"1.0"}}}"#,
        r#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#,
        r#"{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"list_journal_presets","argumets":{"typo":1}}}"#,
        r#"{"jsonrpc":"2.0","id":3,"method":"prompts/get","params":{"name":"draft_pathway","argumets":{}}}"#,
        r#"{"jsonrpc":"2.0","id":4,"method":"resources/read","params":{"uri":"figsmith://presets/journals","extraKey":true}}"#,
        r#"{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"list_journal_presets","arguments":{},"arguments":{}}}"#,
        r#"{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"list_journal_presets","arguments":{}}}"#,
    ];
    for line in lines_to_send {
        writeln!(child_in, "{line}").unwrap();
    }
    child_in.flush().unwrap();
    drop(child_in);

    let child_out = stdio_child.stdout.take().unwrap();
    let mut responses: Vec<Value> = Vec::new();
    for line in BufReader::new(child_out).lines() {
        let l = line.unwrap();
        if !l.trim().is_empty() {
            responses.push(serde_json::from_str(&l).unwrap());
        }
    }
    let _ = stdio_child.wait();

    let by_id = |target_id: i64| -> &Value {
        responses
            .iter()
            .find(|r| r["id"] == json!(target_id))
            .unwrap_or_else(|| panic!("missing STDIO response id={target_id} in {responses:?}"))
    };
    assert!(by_id(1).get("result").is_some(), "initialize must succeed");

    for (bad_id, bad_key, expected_dym) in [
        (2, "argumets", Some("arguments")),
        (3, "argumets", Some("arguments")),
        (4, "extraKey", None),
    ] {
        let r = by_id(bad_id);
        assert!(
            r.get("result").is_none(),
            "STDIO id={bad_id} must NOT execute defaults: {r}"
        );
        assert_eq!(r["error"]["code"], json!(-32602), "{r}");
        assert_eq!(r["error"]["data"]["executed"], json!(false), "{r}");
        assert_eq!(r["error"]["data"]["osiCode"], json!("UNKNOWN_ARGUMENT"), "{r}");
        assert_eq!(r["error"]["data"]["unknownArgument"], json!(bad_key), "{r}");
        if let Some(exp) = expected_dym {
            assert!(
                r["error"]["data"]["didYouMean"]
                    .as_array()
                    .unwrap()
                    .contains(&json!(exp)),
                "{r}"
            );
            assert!(
                r["error"]["data"]["did_you_mean"]
                    .as_array()
                    .unwrap()
                    .contains(&json!(exp)),
                "{r}"
            );
        }
    }

    // Duplicate key id=5 rejected with -32700 + executed: false
    let r5 = by_id(5);
    assert_eq!(r5["error"]["code"], json!(-32700), "{r5}");
    assert_eq!(r5["error"]["data"]["executed"], json!(false), "{r5}");

    // Valid id=6 still succeeds cleanly!
    assert!(by_id(6).get("result").is_some(), "{:?}", by_id(6));

    // B. Live `figsmith mcp http` child process on ephemeral port must reject `params.argumets`
    //    and duplicate JSON keys BEFORE `StreamableHttpService` executes `{}` defaults!
    let free_port = {
        let l = TcpListener::bind("127.0.0.1:0").unwrap();
        l.local_addr().unwrap().port()
    };
    let tok = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90";
    let mut http_child = Command::new(bin)
        .current_dir(td.path())
        .args([
            "mcp",
            "http",
            "--port",
            &free_port.to_string(),
            "--token",
            tok,
        ])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .expect("spawn figsmith mcp http");

    let addr = SocketAddr::from(([127, 0, 0, 1], free_port));
    let start = Instant::now();
    while TcpStream::connect(addr).is_err() {
        assert!(
            start.elapsed() < Duration::from_secs(5),
            "figsmith mcp http failed to listen on :{free_port}"
        );
        std::thread::sleep(Duration::from_millis(25));
    }

    let post_mcp = |raw_body: &str| -> String {
        let mut s = TcpStream::connect(addr).unwrap();
        s.set_read_timeout(Some(Duration::from_secs(3))).unwrap();
        let req = format!(
            "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{free_port}\r\nAuthorization: Bearer {tok}\r\nAccept: application/json, text/event-stream\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{raw_body}",
            raw_body.len()
        );
        s.write_all(req.as_bytes()).unwrap();
        s.flush().unwrap();
        let mut resp = String::new();
        let _ = s.read_to_string(&mut resp);
        resp
    };

    let http_typo_resp = post_mcp(
        r#"{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"list_journal_presets","argumets":{"typo":1}}}"#,
    );
    let _ = http_child.kill();
    let _ = http_child.wait();

    let (_, http_body) = http_typo_resp
        .split_once("\r\n\r\n")
        .expect("HTTP headers/body split");
    let http_json: Value = serde_json::from_str(http_body.trim()).unwrap();
    assert!(
        http_json.get("result").is_none(),
        "HTTP /mcp must NOT execute defaults on params.argumets: {http_json}"
    );
    assert_eq!(http_json["error"]["code"], json!(-32602));
    assert_eq!(http_json["error"]["data"]["executed"], json!(false));
    assert_eq!(http_json["error"]["data"]["osiCode"], json!("UNKNOWN_ARGUMENT"));
    assert_eq!(http_json["error"]["data"]["unknownArgument"], json!("argumets"));
    assert!(http_json["error"]["data"]["didYouMean"]
        .as_array()
        .unwrap()
        .contains(&json!("arguments")));
}

// =================================================================================================
// 5. PNG Push CRC/Polyglot/APNG Rejection, PHI Ancillary Stripping, & Calibration Dimension Parity
// =================================================================================================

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

#[test]
fn loop9_5_png_push_crc_polyglot_apng_phi_stripping_and_calibration_dimensions() {
    let td = tempfile::tempdir().unwrap();
    let ws = Workspace::new(td.path());
    let mut harness = Harness::new(ws.clone(), Catalog::discover(&[]), PrivacyPolicy::default());
    harness
        .call(
            "create_journal_plate",
            &json!({
                "documentId": "png-hard",
                "title": "PNG Hardening",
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

    // A. Corrupt/polyglot PNG (`PNG_MAGIC + bogus-CRC IHDR + HTML/script + IEND`) -> 422, 0 cache files!
    let mut polyglot = vec![0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A];
    polyglot.extend_from_slice(&13u32.to_be_bytes());
    polyglot.extend_from_slice(b"IHDR");
    polyglot.extend_from_slice(&100u32.to_be_bytes());
    polyglot.extend_from_slice(&100u32.to_be_bytes());
    polyglot.extend_from_slice(&[8, 6, 0, 0, 0]);
    polyglot.extend_from_slice(&0u32.to_be_bytes()); // bogus CRC 0x00000000!
    polyglot.extend_from_slice(b"NOT_A_PNG_CHUNK_<html><script>alert(1)</script></html>");
    polyglot.extend_from_slice(&[0, 0, 0, 0, b'I', b'E', b'N', b'D', 0xAE, 0x42, 0x60, 0x82]);
    let poly_sha = sha256_hex(&polyglot);

    let r_poly = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-polyglot",
            "documentId": "png-hard",
            "baseRev": 0,
            "nodeId": "p_poly",
            "layerId": "main",
            "originMm": [8.0, 8.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.png/1",
                "mimeType": "image/png",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(&polyglot),
                "rawSha256": poly_sha
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(r_poly.status_code, 422, "{}", r_poly.json_body);
    assert_eq!(h_mutex.lock().unwrap().branch("png-hard").unwrap().rev, 0);
    assert!(!ws.cache_dir().exists(), "corrupt polyglot PNG must never touch .figsmith-cache");

    // B. Valid-CRC PNG containing APNG `acTL` chunk -> 422 rejected!
    let base_png = sample_png_bytes(100, 100);
    let iend_offset = base_png.len() - 12;
    let mut apng = Vec::new();
    apng.extend_from_slice(&base_png[..33]); // sig (8) + IHDR chunk (25)
    apng.extend_from_slice(&make_png_chunk(b"acTL", &[0, 0, 0, 2, 0, 0, 0, 0]));
    apng.extend_from_slice(&base_png[33..]);
    let apng_sha = sha256_hex(&apng);
    let r_apng = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-apng",
            "documentId": "png-hard",
            "baseRev": 0,
            "nodeId": "p_apng",
            "layerId": "main",
            "originMm": [8.0, 8.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.png/1",
                "mimeType": "image/png",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(&apng),
                "rawSha256": apng_sha
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(r_apng.status_code, 422, "APNG must be rejected: {}", r_apng.json_body);
    assert_eq!(h_mutex.lock().unwrap().branch("png-hard").unwrap().rev, 0);

    // C. Valid-CRC 100x100 PNG with `calibration.renderedWidthPx: 4000` mismatch -> 422 rejected!
    let base_sha = sha256_hex(&base_png);
    let r_cal_mismatch = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-cal-mismatch",
            "documentId": "png-hard",
            "baseRev": 0,
            "nodeId": "p_cal",
            "layerId": "main",
            "originMm": [8.0, 8.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.png/1",
                "mimeType": "image/png",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(&base_png),
                "rawSha256": base_sha,
                "calibration": {
                    "status": "measured",
                    "umPerPx": 0.5,
                    "renderedWidthPx": 4000,
                    "renderedHeightPx": 100
                }
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(r_cal_mismatch.status_code, 422, "{}", r_cal_mismatch.json_body);
    assert_eq!(h_mutex.lock().unwrap().branch("png-hard").unwrap().rev, 0);

    // D. Valid-CRC 100x100 PNG carrying `tEXt` PHI (`PatientName\0John_Doe_MRN_998877`) + matching
    //    `renderedWidthPx: 100` succeeds ONLY after stripping `tEXt` so zero PHI enters `.figsmith-cache/`!
    let mut phi_png = Vec::new();
    phi_png.extend_from_slice(&base_png[..iend_offset]);
    phi_png.extend_from_slice(&make_png_chunk(b"tEXt", b"PatientName\0John_Doe_MRN_998877"));
    phi_png.extend_from_slice(&base_png[iend_offset..]);
    let phi_raw_sha = sha256_hex(&phi_png);
    let expected_clean_png =
        figsmith_core::figsmith_svg::firewall::validate_and_strip_png(&phi_png).unwrap();
    let expected_clean_png_sha = sha256_hex(&expected_clean_png);
    assert_ne!(phi_raw_sha, expected_clean_png_sha);

    let r_phi_stripped = process_verified_panel_push(
        &serde_json::to_vec(&json!({
            "protocol": "osi-handoff-v2",
            "requestId": "req-phi-strip",
            "documentId": "png-hard",
            "baseRev": 0,
            "nodeId": "p_clean",
            "layerId": "main",
            "originMm": [8.0, 8.0],
            "panel": {
                "fromApp": "pixelogy",
                "payloadContract": "osi.panel.png/1",
                "mimeType": "image/png",
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(&phi_png),
                "rawSha256": phi_raw_sha,
                "cleanSha256": expected_clean_png_sha,
                "calibration": {
                    "status": "measured",
                    "umPerPx": 0.5,
                    "renderedWidthPx": 100,
                    "renderedHeightPx": 100
                }
            }
        }))
        .unwrap(),
        &replays,
        &h_mutex,
    );
    assert_eq!(r_phi_stripped.status_code, 200, "{}", r_phi_stripped.json_body);
    let ack: Value = serde_json::from_str(&r_phi_stripped.json_body).unwrap();
    assert_eq!(ack["status"], json!("inserted"));
    assert_eq!(ack["rev"], json!(1));
    assert_eq!(
        h_mutex
            .lock()
            .unwrap()
            .branch("png-hard")
            .unwrap()
            .doc
            .provenance[&id("p_clean")]
            .current()
            .unwrap()
            .media
            .sha256
            .as_str(),
        expected_clean_png_sha
    );
    let cached_blob = fs::read(ws.cache_dir().join(&expected_clean_png_sha)).unwrap();
    assert!(
        !String::from_utf8_lossy(&cached_blob).contains("John_Doe")
            && !String::from_utf8_lossy(&cached_blob).contains("MRN_998877"),
        "stripped PNG in .figsmith-cache must NEVER contain tEXt PHI"
    );
}

// =================================================================================================
// 6. PLOS Case-Insensitive Target Default, Preset-Override PLOS Encoding, & DPI-400 Gate
// =================================================================================================

#[test]
fn loop9_6_plos_case_insensitive_target_default_preset_override_encode_and_dpi400() {
    let td = tempfile::tempdir().unwrap();
    let ws = Workspace::new(td.path());

    // Build a Nature-1col document widened to 80.0 mm (valid inside `plos-1col` [66.8, 83.0] mm)
    // with >=8.0 pt text so overriding `--preset PLOS-1COL` exercises cross-journal PLOS TIFF encoding!
    let mut doc = FigSmithDocV1::new_empty(id("w80"), "PLOS Override", Preset::Nature1Col, 80.0);
    doc.artboard.width_mm = 80.0;
    doc.theme = figsmith_core::schema::PaletteId::OkabeIto.theme();
    doc.layers[0].roots.push(id("t8"));
    doc.nodes.insert(
        id("t8"),
        SceneNode::Text(TextNode {
            id: id("t8"),
            name: "8pt Label".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [8.0, 14.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            runs: vec![Run {
                text: "PLOS PACE Ready".into(),
                bold: false,
                italic: false,
                baseline: figsmith_core::schema::Baseline::Normal,
                ink: Paint::new("stroke").unwrap(),
            }],
            font_pt: 8.5,
            align: TextAlign::Left,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            font_family: None,
            box_width_mm: None,
            line_height: None,
            letter_spacing_em: None,
            path_id: None,
            path_offset: None,
            halo_hex: None,
            halo_pt: None,
            outlined: None,
            bio_typeset: None,
            species_mode: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );

    let scene_path = td.path().join("w80.figsmith");
    fs::write(&scene_path, figsmith_core::io::encode_plain(&doc).unwrap()).unwrap();
    let out_upper = td.path().join("plos_upper.json");

    // A. CLI `--preset " PLOS-1COL "` must default target to `{"format":"tiff","dpi":300}` and PASS!
    let code = execute(Cli::parse_from([
        "figsmith",
        "preflight-report",
        scene_path.to_str().unwrap(),
        "--preset",
        " PLOS-1COL ",
        "--out",
        out_upper.to_str().unwrap(),
        "--json",
    ]));
    assert_eq!(code, 0, "PLOS-1COL case-insensitive override must pass (exit 0)");
    let rep_upper: Value = serde_json::from_slice(&fs::read(&out_upper).unwrap()).unwrap();
    assert_eq!(rep_upper["evaluatedPreset"]["id"], json!("plos-1col"));
    assert_eq!(rep_upper["target"], json!({"format": "tiff", "dpi": 300}));
    assert_eq!(rep_upper["passed"], json!(true), "{rep_upper}");

    // B. MCP `preflight_report` overriding Nature-1col doc with `"plos-1col"` defaults to TIFF@300
    //    and encodes via `ExportKind::PlosTiff`, whereas `dpi: 400` on `"plos-1col"` sets
    //    `rasterDpi.targetDpiAllowed == false` and `rasterDpi.passed == false`!
    let mut h = Harness::new(ws, Catalog::discover(&[]), PrivacyPolicy::default());
    h.docs
        .insert(id("w80"), figsmith_cli::engine::Branch::open(doc.clone()).unwrap());
    let mcp = FigSmithMcpServer::new(Arc::new(Mutex::new(h)));

    let res_ok = mcp
        .execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "w80",
                "rev": 0,
                "preset": "plos-1col"
            }),
        )
        .unwrap();
    assert_ne!(res_ok.is_error, Some(true));
    let ok_data = &res_ok.structured_content.as_ref().unwrap()["data"];
    assert_eq!(ok_data["target"], json!({"format": "tiff", "dpi": 300}));
    assert_eq!(ok_data["passed"], json!(true), "{ok_data}");

    let res_dpi400 = mcp
        .execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "w80",
                "rev": 0,
                "preset": "plos-1col",
                "target": {"format": "tiff", "dpi": 400}
            }),
        )
        .unwrap();
    let d400 = &res_dpi400.structured_content.as_ref().unwrap()["data"];
    assert_eq!(d400["rasterDpi"]["targetDpiAllowed"], json!(false), "{d400}");
    assert_eq!(d400["rasterDpi"]["passed"], json!(false), "{d400}");
    assert_eq!(d400["passed"], json!(false), "{d400}");
}
