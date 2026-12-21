//! Opt-in live smoke test verifying the REAL desktop loopback bridge (`:47861/mcp` protocol),
//! REAL `pack-core-hero.fspack` (2,020 icons), and REAL local `claude` CLI building a multi-panel
//! scientific figure with zero manual approval prompts and live `McpDocSyncEvent` streaming.
//!
//! Run explicitly with:
//! `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --test live_copilot_mcp_smoke -- --ignored --nocapture`

use figsmith_desktop_lib::bridge::start_loopback_bridge;
use figsmith_desktop_lib::copilot::{
    default_cli_search_dirs, run_copilot_prompt_with_mcp, CopilotPromptRequest, McpLaunchAuth,
};
use figsmith_desktop_lib::privacy::{PrivacyState, PrivacyTier};
use std::fs;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

#[test]
#[ignore]
fn live_claude_builds_sanjana_crispri_workflow_over_desktop_mcp() {
    let dir = tempfile::tempdir().unwrap();
    let runtime_dir = dir.path().join(".figsmith");
    let privacy = PrivacyState::new(PrivacyTier::OpenLocalDefault);
    let mut handle = start_loopback_bridge(runtime_dir.clone(), 0, privacy).unwrap();

    // Load the real 2,020-icon pack just like `FigSmith.app` does at startup.
    let pack_path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../corpus/packs/pack-core-hero.fspack");
    let pack_bytes = fs::read(&pack_path).expect("read pack-core-hero.fspack");
    let icon_count = handle.load_embedded_pack("pack-core-hero.fspack", &pack_bytes);
    println!("Loaded embedded pack: {icon_count} icons");
    assert!(icon_count >= 2000);

    // Pre-sync an unrelated existing document to mimic `showcase-drug-mechanism` being open.
    let existing_doc = figsmith_core::schema::FigSmithDocV1::new_empty(
        figsmith_core::schema::id("showcase-drug-mechanism"),
        "Drug mechanism & viability",
        figsmith_core::schema::Preset::Nature2Col,
        132.0,
    );
    let existing_json =
        String::from_utf8(figsmith_core::io::encode_plain(&existing_doc).unwrap()).unwrap();
    handle.sync_document_from_ui(&existing_json, 0).unwrap();

    type SyncEntry = (String, u32, bool, String);
    let tool_log: Arc<Mutex<Vec<String>>> = Arc::new(Mutex::new(Vec::new()));
    let sync_log: Arc<Mutex<Vec<SyncEntry>>> = Arc::new(Mutex::new(Vec::new()));
    let tl = Arc::clone(&tool_log);
    let sl = Arc::clone(&sync_log);
    handle.set_mcp_callbacks(
        Arc::new(move |ev| {
            println!(
                "  [SYNC] doc={} rev={} created={} tool={}",
                ev.document_id, ev.rev, ev.created, ev.tool
            );
            sl.lock()
                .unwrap()
                .push((ev.document_id, ev.rev, ev.created, ev.doc_json));
        }),
        Arc::new(move |act| {
            println!(
                "  [TOOL] {} ok={} doc={:?} rev={:?}",
                act.tool, act.ok, act.document_id, act.rev
            );
            tl.lock().unwrap().push(format!("{}:{}", act.tool, act.ok));
        }),
    );

    let before = handle.snapshot_doc_revs();
    let req = CopilotPromptRequest {
        provider: "claude".to_string(),
        prompt: "Active document: showcase-drug-mechanism (rev 0) | Title: \"Drug mechanism & viability\" | Preset: nature-2col (183x132 mm) | Layers: main | Nodes: 85 | Style: Editorial Flat (prefer matte fs_ed_* Nature Reviews icons)\nmake Sanjana lab paper like CRISPRi pooled screen workflow diagram".to_string(),
        model: Some("sonnet".to_string()),
        effort: Some("medium".to_string()),
        privacy_tier: Some(PrivacyTier::OpenLocalDefault),
        has_image_attachment: false,
        timeout_ms: Some(240_000),
        active_doc_json: None,
        active_doc_rev: None,
        dry_run: false,
        mode: None,
        motion_brief: None,
    };
    let auth = McpLaunchAuth {
        bearer_token: Some(handle.handoff_token().to_string()),
        runtime_dir: Some(runtime_dir.clone()),
        extra_scrub_secrets: Vec::new(),
    };

    let res = run_copilot_prompt_with_mcp(
        &req,
        PrivacyTier::OpenLocalDefault,
        &handle.info.mcp_http_url,
        None,
        Some(&runtime_dir),
        &default_cli_search_dirs(),
        &auth,
    )
    .unwrap();

    println!("=== CLAUDE EXIT: {:?} (timed_out={}) ===", res.exit_code, res.timed_out);
    println!("=== STDOUT ===\n{}", res.stdout);
    if !res.stderr.trim().is_empty() {
        println!("=== STDERR ===\n{}", res.stderr);
    }

    let modified = handle.collect_modified_docs_since(&before);
    println!("=== MODIFIED DOCS: {} ===", modified.len());
    for m in &modified {
        let doc = figsmith_core::io::decode_plain(m.doc_json.as_bytes()).unwrap();
        println!(
            "  doc={} title={:?} created={} rev={} nodes={} credits={}",
            m.document_id,
            doc.title,
            m.created,
            m.rev,
            doc.nodes.len(),
            doc.attribution.len()
        );
        // Save canonical JSON to optional FIGSMITH_SMOKE_OUT_DIR or tempdir for inspection
        let out_dir = std::env::var("FIGSMITH_SMOKE_OUT_DIR")
            .map(PathBuf::from)
            .unwrap_or_else(|_| dir.path().to_path_buf());
        let _ = fs::create_dir_all(&out_dir);
        let _ = fs::write(
            out_dir.join(format!("live_{}.figsmith", m.document_id)),
            &m.doc_json,
        );
    }

    assert_eq!(res.exit_code, Some(0));
    assert!(!res.timed_out);
    assert!(
        !tool_log.lock().unwrap().is_empty(),
        "Claude must invoke real FigSmith MCP tools"
    );
    assert!(
        !modified.is_empty(),
        "Claude must create/mutate a real FigSmith document"
    );
    // Ensure showcase-drug-mechanism was NOT overwritten!
    assert!(
        !modified
            .iter()
            .any(|m| m.document_id == "showcase-drug-mechanism"),
        "Existing unrelated showcase-drug-mechanism must remain untouched"
    );

    handle.shutdown_and_cleanup();
}
