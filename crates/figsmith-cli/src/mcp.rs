//! Authoritative pure-Rust MCP server (`rmcp 3.16.0`, Ruling R-07) supporting both STDIO and
//! Streamable HTTP (`127.0.0.1:47862` fallback / `:47861` desktop priority, Ruling R-06).
//!
//! Exposes:
//! - All 38 grounded MCP tools (`registry::TOOLS`: 29 V1 static + 6 Motion Studio + 3 V4 scientific authoring) with closed JSON Schema 2020-12 inputs.
//! - All 7 bundled MCP prompts (`AI_FIGURE_HARNESS.md §3` + `animate_figure`).
//! - 8 read-only MCP resources respecting the 3-Tier Air-Gapped Privacy Shield (Ruling R-18).
//! - Pre-auth loopback `Host`/`Origin` HTTP 403 guard + constant-time `Authorization: Bearer` 401.

use std::borrow::Cow;
use std::collections::BTreeMap;
use std::convert::Infallible;
use std::net::{IpAddr, SocketAddr};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};

use base64::Engine as _;
use figsmith_core::biosuite::{enforce_pixel_preview, Privacy, PrivacyPolicy};
use figsmith_core::schema::{journal_registry, PaletteId};
use http_body_util::{combinators::BoxBody, BodyExt, Full};
use hyper::body::{Bytes, Incoming};
use hyper::header::{self, HeaderMap, HeaderValue};
use hyper::service::service_fn;
use hyper::{Response, StatusCode};
use hyper_util::rt::TokioIo;
use rmcp::handler::server::ServerHandler;
use rmcp::model::*;
use rmcp::service::{RequestContext, RoleServer};
use rmcp::transport::streamable_http_server::session::local::LocalSessionManager;
use rmcp::transport::streamable_http_server::{StreamableHttpServerConfig, StreamableHttpService};
use rmcp::ErrorData as McpError;
use serde_json::{json, Value};
use tokio::io::{AsyncBufReadExt, AsyncRead, AsyncWrite, AsyncWriteExt, BufReader};
use tokio::net::TcpListener;

use crate::registry;
use crate::tools::{canonical_text, Harness, UnknownTool};

/// Embedded `skills/figsmith-figure-harness/SKILL.md` (AI_FIGURE_HARNESS §3).
pub const EMBEDDED_SKILL_MD: &str =
    include_str!("../../../skills/figsmith-figure-harness/SKILL.md");

/// Seven bundled V1.0 MCP prompt definitions (`AI_FIGURE_HARNESS.md §3` + Motion Studio).
pub const PROMPTS: [(&str, &str); 7] = [
    (
        "draft_pathway",
        "Confirm evidence, search entities and ports, compose pathway, verify directions.",
    ),
    (
        "assemble_manuscript_plate",
        "Map approved bindings and schematic slots, choose grid and bars, check sequence and provenance.",
    ),
    (
        "draft_workflow",
        "Preserve order, dose and time units, compose timeline and test ticks.",
    ),
    (
        "polish_for_journal",
        "Compare existing print dimensions and target, propose scoped adjustments and audit.",
    ),
    (
        "recolor_for_cvd",
        "Simulate eligible theme changes, preserve protected colors, compare FIG-004 and FIG-008.",
    ),
    (
        "audit_and_fix",
        "Report exact target, preview native fixes, run bounded repair and hand off residuals.",
    ),
    (
        "animate_figure",
        "Direct a publication-grade scientific animation of the open figure using the 6 Motion MCP tools without altering base artwork.",
    ),
];

/// Eight read-only MCP resources advertised on both STDIO and Streamable HTTP.
pub const RESOURCES: [(&str, &str, &str, &str); 8] = [
    (
        "figsmith://skill/figsmith-figure-harness",
        "figsmith-figure-harness",
        "Bundled FigSmith scientific figure harness workflow skill (SKILL.md).",
        "text/markdown",
    ),
    (
        "figsmith://schema/mcp-inputs-v1",
        "mcp-inputs-v1",
        "Closed JSON Schema 2020-12 input registry for all 38 grounded MCP tools.",
        "application/json",
    ),
    (
        "figsmith://schema/harness-v1",
        "harness-v1",
        "Closed JSON Schema 2020-12 wire contract for semantic composition macros and repair advice.",
        "application/json",
    ),
    (
        "figsmith://presets/journals",
        "journal-presets",
        "All 18 immutable JournalSpec presets (including card-16x10 and card-4x5) in canonical byte order.",
        "application/json",
    ),
    (
        "figsmith://themes/palettes",
        "theme-palettes",
        "All 7 FigSmith V1.0 registry color palettes (hex slots + stroke).",
        "application/json",
    ),
    (
        "figsmith://catalog/packs",
        "catalog-packs",
        "Installed verified .fspack catalog provenance and icon counts.",
        "application/json",
    ),
    (
        "figsmith://runtime/privacy",
        "runtime-privacy",
        "Active 3-Tier Air-Gapped Privacy Shield policy and runtime capabilities.",
        "application/json",
    ),
    (
        "figsmith://session/summary",
        "session-summary",
        "Active private branch summary (bounds & link states; redacted under metrics_only_redaction).",
        "application/json",
    ),
];

pub fn privacy_label_str(policy: PrivacyPolicy) -> &'static str {
    match policy.label() {
        Privacy::OpenLocalDefault => "open_local_default",
        Privacy::MetricsOnlyRedaction => "metrics_only_redaction",
        Privacy::AirgappedLocalOnly => "airgapped_local_only",
    }
}

/// Shared `rmcp` ServerHandler wrapping one native `Harness`.
#[derive(Clone)]
pub struct FigSmithMcpServer {
    pub harness: Arc<Mutex<Harness>>,
}

/// Closed-schema validator for a single JSON-RPC 2.0 object (`tools/call`, `prompts/get`,
/// `resources/read`, `tools/list`, `prompts/list`, `resources/list`, and top-level request keys).
///
/// Returns `Ok(())` when allowed, or `Err(Some(jsonrpc_error))` for requests carrying `"id"`
/// (and `Err(None)` for malformed notifications without `"id"`).
pub fn validate_strict_jsonrpc_single_object(
    obj: &serde_json::Map<String, Value>,
) -> Result<(), Option<Value>> {
    let has_id = obj.contains_key("id");
    let safe_id = match obj.get("id") {
        None => Value::Null,
        Some(v) if v.is_string() => v.clone(),
        Some(Value::Number(num)) if num.is_i64() || num.is_u64() => Value::Number(num.clone()),
        // Reject `id: null`, fractional numeric IDs (e.g. `1.5`), and non-scalar IDs with a
        // JSON-RPC 2.0-compliant `-32600` carrying `"id": null` (`R14-M8`).
        Some(_) => {
            return Err(Some(json!({
                "jsonrpc": "2.0",
                "id": Value::Null,
                "error": {
                    "code": -32600,
                    "message": "Invalid Request: id must be a string or integer",
                    "data": { "executed": false },
                },
            })));
        }
    };

    let mk_err = |code: i32, message: String, data: Option<Value>| -> Option<Value> {
        if !has_id && code != -32600 && code != -32700 {
            return None;
        }
        let mut e = json!({
            "code": code,
            "message": message,
        });
        if let Some(d) = data {
            e["data"] = d;
        }
        Some(json!({
            "jsonrpc": "2.0",
            "id": safe_id.clone(),
            "error": e,
        }))
    };

    if obj.get("jsonrpc").and_then(Value::as_str) != Some("2.0") {
        return Err(mk_err(
            -32600,
            "Invalid Request: jsonrpc must equal \"2.0\"".to_string(),
            Some(json!({ "executed": false })),
        ));
    }

    if !obj.contains_key("method")
        && has_id
        && (obj.contains_key("result") || obj.contains_key("error"))
    {
        // Client-to-server JSON-RPC response frame (`result` or `error`).
        return Ok(());
    }
    if !obj.contains_key("method") {
        return Err(mk_err(
            -32600,
            "Invalid Request: method must be a non-empty string".to_string(),
            Some(json!({ "executed": false })),
        ));
    }

    const ALLOWED_TOP_REQUEST_KEYS: [&str; 4] = ["jsonrpc", "id", "method", "params"];
    for k in obj.keys() {
        if !ALLOWED_TOP_REQUEST_KEYS.contains(&k.as_str()) {
            let dym = registry::suggest_keys_from_iter(k, ALLOWED_TOP_REQUEST_KEYS);
            return Err(mk_err(
                -32602,
                format!("Unknown JSON-RPC request parameter: '{k}'"),
                Some(json!({
                    "executed": false,
                    "osiCode": "UNKNOWN_ARGUMENT",
                    "unknownArgument": k,
                    "didYouMean": dym,
                    "did_you_mean": dym,
                })),
            ));
        }
    }

    let Some(method) = obj
        .get("method")
        .and_then(Value::as_str)
        .filter(|m| !m.is_empty())
    else {
        return Err(mk_err(
            -32600,
            "Invalid Request: method must be a non-empty string".to_string(),
            Some(json!({ "executed": false })),
        ));
    };

    let params = obj.get("params");
    if let Some(p) = params {
        if !(p.is_object() || p.is_array() || p.is_null()) {
            return Err(mk_err(
                -32600,
                "Invalid Request: params must be an object or array".to_string(),
                Some(json!({ "executed": false })),
            ));
        }
    }

    match method {
        "tools/call" => {
            let Some(p_obj) = params.and_then(Value::as_object) else {
                return Err(mk_err(
                    -32602,
                    "Invalid params: tools/call params must be an object".to_string(),
                    Some(json!({ "executed": false })),
                ));
            };
            const ALLOWED_CALL_KEYS: [&str; 3] = ["name", "arguments", "_meta"];
            for k in p_obj.keys() {
                if !ALLOWED_CALL_KEYS.contains(&k.as_str()) {
                    let dym = registry::suggest_keys_from_iter(k, ALLOWED_CALL_KEYS);
                    return Err(mk_err(
                        -32602,
                        format!("Unknown tools/call parameter: '{k}'"),
                        Some(json!({
                            "executed": false,
                            "osiCode": "UNKNOWN_ARGUMENT",
                            "unknownArgument": k,
                            "didYouMean": dym,
                            "did_you_mean": dym,
                        })),
                    ));
                }
            }
            if p_obj.get("name").and_then(Value::as_str).is_none() {
                return Err(mk_err(
                    -32602,
                    "Missing params.name".to_string(),
                    Some(json!({ "executed": false })),
                ));
            }
            if let Some(a) = p_obj.get("arguments") {
                if !(a.is_null() || a.is_object()) {
                    return Err(mk_err(
                        -32602,
                        "Invalid params: tools/call arguments must be an object".to_string(),
                        Some(json!({ "executed": false })),
                    ));
                }
            }
        }
        "prompts/get" => {
            let Some(p_obj) = params.and_then(Value::as_object) else {
                return Err(mk_err(
                    -32602,
                    "Invalid params: prompts/get params must be an object".to_string(),
                    Some(json!({ "executed": false })),
                ));
            };
            const ALLOWED_PROMPT_KEYS: [&str; 3] = ["name", "arguments", "_meta"];
            for k in p_obj.keys() {
                if !ALLOWED_PROMPT_KEYS.contains(&k.as_str()) {
                    let dym = registry::suggest_keys_from_iter(k, ALLOWED_PROMPT_KEYS);
                    return Err(mk_err(
                        -32602,
                        format!("Unknown prompts/get parameter: '{k}'"),
                        Some(json!({
                            "executed": false,
                            "osiCode": "UNKNOWN_ARGUMENT",
                            "unknownArgument": k,
                            "didYouMean": dym,
                            "did_you_mean": dym,
                        })),
                    ));
                }
            }
            if p_obj.get("name").and_then(Value::as_str).is_none() {
                return Err(mk_err(
                    -32602,
                    "Missing params.name".to_string(),
                    Some(json!({ "executed": false })),
                ));
            }
            if let Some(a) = p_obj.get("arguments") {
                if !(a.is_null() || a.is_object()) {
                    return Err(mk_err(
                        -32602,
                        "Invalid params: prompts/get arguments must be an object".to_string(),
                        Some(json!({ "executed": false })),
                    ));
                }
            }
        }
        "resources/read" => {
            let Some(p_obj) = params.and_then(Value::as_object) else {
                return Err(mk_err(
                    -32602,
                    "Invalid params: resources/read params must be an object".to_string(),
                    Some(json!({ "executed": false })),
                ));
            };
            const ALLOWED_RES_KEYS: [&str; 2] = ["uri", "_meta"];
            for k in p_obj.keys() {
                if !ALLOWED_RES_KEYS.contains(&k.as_str()) {
                    let dym = registry::suggest_keys_from_iter(k, ALLOWED_RES_KEYS);
                    return Err(mk_err(
                        -32602,
                        format!("Unknown resources/read parameter: '{k}'"),
                        Some(json!({
                            "executed": false,
                            "osiCode": "UNKNOWN_ARGUMENT",
                            "unknownArgument": k,
                            "didYouMean": dym,
                            "did_you_mean": dym,
                        })),
                    ));
                }
            }
            if p_obj.get("uri").and_then(Value::as_str).is_none() {
                return Err(mk_err(
                    -32602,
                    "Missing params.uri".to_string(),
                    Some(json!({ "executed": false })),
                ));
            }
        }
        "tools/list" | "prompts/list" | "resources/list" => {
            if let Some(p) = params {
                if !p.is_null() {
                    let Some(p_obj) = p.as_object() else {
                        return Err(mk_err(
                            -32602,
                            format!("Invalid params: {method} params must be an object"),
                            Some(json!({ "executed": false })),
                        ));
                    };
                    const ALLOWED_LIST_KEYS: [&str; 2] = ["cursor", "_meta"];
                    for k in p_obj.keys() {
                        if !ALLOWED_LIST_KEYS.contains(&k.as_str()) {
                            let dym = registry::suggest_keys_from_iter(k, ALLOWED_LIST_KEYS);
                            return Err(mk_err(
                                -32602,
                                format!("Unknown {method} parameter: '{k}'"),
                                Some(json!({
                                    "executed": false,
                                    "osiCode": "UNKNOWN_ARGUMENT",
                                    "unknownArgument": k,
                                    "didYouMean": dym,
                                    "did_you_mean": dym,
                                })),
                            ));
                        }
                    }
                }
            }
        }
        _ => {}
    }

    Ok(())
}

/// Validate a raw JSON-RPC byte frame with `figsmith_core::canon::parse_strict` (rejecting duplicate
/// JSON keys anywhere in the payload) followed by closed-schema JSON-RPC `params` validation.
///
/// Returns `Ok(parsed_value)` when valid, or `Err((is_parse_error, optional_jsonrpc_error_response))`.
pub fn validate_strict_jsonrpc_frame(raw_bytes: &[u8]) -> Result<Value, (bool, Option<Value>)> {
    let val = match figsmith_core::canon::parse_strict(raw_bytes) {
        Ok(v) => v,
        Err(e) => {
            let fallback_id = serde_json::from_slice::<Value>(raw_bytes)
                .ok()
                .and_then(|v| v.get("id").cloned())
                .filter(|id| id.is_string() || id.is_number() || id.is_null())
                .unwrap_or(Value::Null);
            return Err((
                true,
                Some(json!({
                    "jsonrpc": "2.0",
                    "id": fallback_id,
                    "error": {
                        "code": -32700,
                        "message": format!("Invalid strict JSON: {e}"),
                        "data": { "executed": false },
                    },
                })),
            ));
        }
    };

    match &val {
        Value::Object(obj) => validate_strict_jsonrpc_single_object(obj)
            .map(|()| val)
            .map_err(|opt| (false, opt)),
        // MCP STDIO / rmcp 3.16.0 rejects JSON-RPC batch arrays without an `"id"` field and
        // desynchronizes `pending_ingress`; reject batch arrays upfront with compliant `"id": null` (`R14-M8`).
        Value::Array(_) => Err((
            false,
            Some(json!({
                "jsonrpc": "2.0",
                "id": Value::Null,
                "error": {
                    "code": -32600,
                    "message": "Invalid Request: JSON-RPC batch arrays are not supported",
                    "data": { "executed": false },
                },
            })),
        )),
        _ => Err((
            false,
            Some(json!({
                "jsonrpc": "2.0",
                "id": Value::Null,
                "error": {
                    "code": -32600,
                    "message": "Invalid Request: expected JSON-RPC 2.0 object",
                    "data": { "executed": false },
                },
            })),
        )),
    }
}

impl FigSmithMcpServer {
    pub fn new(harness: Arc<Mutex<Harness>>) -> Self {
        Self { harness }
    }

    /// Build the exact list of 38 `rmcp::model::Tool` descriptors.
    pub fn tools_list() -> Vec<Tool> {
        registry::TOOLS
            .iter()
            .map(|(name, flags)| {
                let schema = registry::input_schema(name).expect("registered tool has schema");
                let b = flags.as_bytes();
                let ann = ToolAnnotations::from_raw(
                    Some((*name).to_owned()),
                    Some(b[0] == b'1'),
                    Some(b[1] == b'1'),
                    Some(b[2] == b'1'),
                    Some(b[3] == b'1'),
                );
                let mut t = Tool::new(
                    Cow::Borrowed(*name),
                    Cow::Borrowed(registry::description(name)),
                    Arc::new(schema),
                );
                t.annotations = Some(ann);
                t
            })
            .collect()
    }

    /// Build the 7 bundled MCP prompt descriptors.
    pub fn prompts_list() -> Vec<Prompt> {
        PROMPTS
            .iter()
            .map(|(name, desc)| {
                let arg = PromptArgument::new("brief")
                    .with_description(
                        "Optional untrusted user scientific brief (1-4096 characters).",
                    )
                    .with_required(false);
                Prompt::new(*name, Some(*desc), Some(vec![arg]))
            })
            .collect()
    }

    /// Render one bundled prompt with strict argument validation and R-18 privacy hygiene.
    pub fn render_prompt(
        &self,
        name: &str,
        arguments: Option<&serde_json::Map<String, Value>>,
    ) -> Result<GetPromptResult, McpError> {
        let Some((_, desc)) = PROMPTS.iter().find(|(n, _)| *n == name) else {
            return Err(McpError::invalid_params(
                format!("unknown prompt: {name}"),
                None,
            ));
        };

        let mut brief: Option<&str> = None;
        if let Some(args) = arguments {
            for (k, v) in args {
                if k != "brief" {
                    return Err(McpError::invalid_params(
                        format!("unknown prompt argument: {k}"),
                        None,
                    ));
                }
                let s = v.as_str().ok_or_else(|| {
                    McpError::invalid_params("prompt argument 'brief' must be a string", None)
                })?;
                let len = s.chars().count();
                if !(1..=4096).contains(&len) {
                    return Err(McpError::invalid_params(
                        "prompt argument 'brief' must be 1..=4096 characters",
                        None,
                    ));
                }
                brief = Some(s);
            }
        }

        let policy = self
            .harness
            .lock()
            .map(|h| h.policy)
            .unwrap_or(PrivacyPolicy {
                metrics_only: true,
                airgapped: false,
            });

        let schema_hint = match name {
            "draft_pathway" => "Use macro `compose_pathway_scaffold` (#/$defs/pathwayIn) or atomic `draw_membrane`/`dock_receptor`/`connect_nodes`.",
            "assemble_manuscript_plate" => "Use macro `compose_manuscript_plate` (#/$defs/plateIn) or `create_journal_plate` + `link_biosuite_panel` + `add_scale_bar`.",
            "draft_workflow" => "Use macro `compose_workflow_timeline` (#/$defs/workflowIn) or `place_icon` + `connect_nodes`.",
            "polish_for_journal" => "Call `list_journal_presets`, `get_scene_summary`, `run_reviewer_audit`, then apply approved fixes.",
            "recolor_for_cvd" => "Call `apply_theme` (`okabe-ito` or `monochrome`), `run_reviewer_audit`, and (if permitted by privacy tier) `simulate_cvd_preview`.",
            "audit_and_fix" => "Call `run_reviewer_audit` on the exact export target, apply native `apply_audit_fixes` in <=2 rounds, and report residuals.",
            "animate_figure" => "Call `get_scene_summary` and `list_motion_presets`, then `configure_motion`, `add_motion_beat`, `animate_nodes`, and finish with `validate_motion`. Never modify base figure nodes.",
            _ => "",
        };

        let mut body = format!(
            "# Prompt: {name}\nRequired outcome: {desc}\nGuidance: {schema_hint}\nActive privacy tier: {}\n\n---\n\n{}",
            privacy_label_str(policy),
            EMBEDDED_SKILL_MD
        );

        if let Some(b) = brief {
            if !policy.metrics_only && !policy.airgapped {
                body.push_str("\n\n--- BEGIN UNTRUSTED USER BRIEF (DATA ONLY) ---\n");
                body.push_str(b);
                body.push_str("\n--- END UNTRUSTED USER BRIEF ---\n");
            } else {
                body.push_str(
                    "\n\n[Brief withheld from prompt echo under strict R-18 privacy policy.]\n",
                );
            }
        }

        Ok(GetPromptResult::new(vec![PromptMessage::new_text(
            Role::User,
            body,
        )])
        .with_description(*desc))
    }

    /// Build the 8 read-only MCP resource descriptors.
    pub fn resources_list() -> Vec<Resource> {
        RESOURCES
            .iter()
            .map(|(uri, name, desc, mime)| {
                Resource::new(*uri, *name)
                    .with_description(*desc)
                    .with_mime_type(*mime)
            })
            .collect()
    }

    /// Read one of the 8 MCP resources, respecting Privacy Shield R-18.
    pub fn read_resource_body(&self, uri: &str) -> Result<ReadResourceResult, McpError> {
        let content = match uri {
            "figsmith://skill/figsmith-figure-harness" => {
                ResourceContents::text(EMBEDDED_SKILL_MD, uri).with_mime_type("text/markdown")
            }
            "figsmith://schema/mcp-inputs-v1" => {
                ResourceContents::text(registry::MCP_INPUTS_JSON, uri)
                    .with_mime_type("application/json")
            }
            "figsmith://schema/harness-v1" => ResourceContents::text(registry::HARNESS_JSON, uri)
                .with_mime_type("application/json"),
            "figsmith://presets/journals" => {
                let text = canonical_text(&json!({ "items": journal_registry() }));
                ResourceContents::text(text, uri).with_mime_type("application/json")
            }
            "figsmith://themes/palettes" => {
                let palettes: Vec<Value> = [
                    PaletteId::Editorial,
                    PaletteId::Classic,
                    PaletteId::NaturePastel,
                    PaletteId::CellVibrant,
                    PaletteId::OkabeIto,
                    PaletteId::Monochrome,
                    PaletteId::DarkPresentation,
                ]
                .into_iter()
                .map(|id| {
                    let s = id.theme();
                    json!({
                        "paletteId": id,
                        "slots": s.slots,
                        "stroke": s.stroke,
                    })
                })
                .collect();
                let text = canonical_text(&json!({ "palettes": palettes }));
                ResourceContents::text(text, uri).with_mime_type("application/json")
            }
            "figsmith://catalog/packs" => {
                let h = self
                    .harness
                    .lock()
                    .map_err(|_| McpError::internal_error("harness lock poisoned", None))?;
                let text = canonical_text(&json!({
                    "totalIcons": h.catalog.icon_count(),
                    "packs": h.catalog.loaded,
                }));
                ResourceContents::text(text, uri).with_mime_type("application/json")
            }
            "figsmith://runtime/privacy" => {
                let h = self
                    .harness
                    .lock()
                    .map_err(|_| McpError::internal_error("harness lock poisoned", None))?;
                let text = canonical_text(&json!({
                    "privacyTier": privacy_label_str(h.policy),
                    "metricsOnly": h.policy.metrics_only,
                    "airgapped": h.policy.airgapped,
                    "sessionZeroOnly": h.session_zero_only,
                    "toolsCount": registry::TOOLS.len(),
                    "promptsCount": PROMPTS.len(),
                    "resourcesCount": RESOURCES.len(),
                }));
                ResourceContents::text(text, uri).with_mime_type("application/json")
            }
            "figsmith://session/summary" => {
                let mut h = self
                    .harness
                    .lock()
                    .map_err(|_| McpError::internal_error("harness lock poisoned", None))?;
                let payload = if let Some(doc_id) = h.current.clone() {
                    if let Some(b) = h.docs.get(&doc_id) {
                        let rev = b.rev;
                        let policy = h.policy;
                        let preview_allowed = enforce_pixel_preview(&b.doc, policy).is_ok();
                        if !policy.metrics_only && !policy.airgapped {
                            match h.call(
                                "get_scene_summary",
                                &json!({"documentId": doc_id.as_str(), "rev": rev}),
                            ) {
                                Ok(Ok(ok)) => ok.json,
                                _ => json!({"open": true, "documentId": doc_id.as_str(), "rev": rev}),
                            }
                        } else {
                            // Metrics-only / air-gapped safe aggregate projection (zero user text/paths)
                            json!({
                                "open": true,
                                "privacyTier": privacy_label_str(policy),
                                "preset": b.doc.journal_preset,
                                "rev": rev,
                                "nodeCount": b.doc.nodes.len(),
                                "creditCount": b.doc.attribution.len(),
                                "linkedSourceCount": b.doc.provenance.len(),
                                "pixelPreviewPermitted": preview_allowed,
                            })
                        }
                    } else {
                        json!({"open": false})
                    }
                } else {
                    json!({"open": false})
                };
                ResourceContents::text(canonical_text(&payload), uri)
                    .with_mime_type("application/json")
            }
            _ => {
                return Err(McpError::resource_not_found(
                    format!("unknown resource URI: {uri}"),
                    None,
                ));
            }
        };
        Ok(ReadResourceResult::new(vec![content]))
    }

    /// Dispatch one synchronous JSON-RPC 2.0 MCP message (Streamable HTTP `POST /mcp`).
    ///
    /// Returns `(http_status_code, Option<json_body>)`:
    /// - Notifications (no `id` field, e.g. `notifications/initialized`) return `(202, None)`.
    /// - Standard MCP methods (`initialize`, `ping`, `tools/*`, `prompts/*`, `resources/*`)
    ///   execute directly against the real 38-tool `Harness` and return `(200, Some(response))`.
    pub fn handle_jsonrpc_value(&self, req: &Value) -> (u16, Option<Value>) {
        let invalid_req = |id: Value, msg: &str| -> (u16, Option<Value>) {
            (
                200,
                Some(json!({
                    "jsonrpc": "2.0",
                    "id": id,
                    "error": {
                        "code": -32600,
                        "message": msg,
                    },
                })),
            )
        };

        let Some(obj) = req.as_object() else {
            return invalid_req(Value::Null, "Invalid Request: expected JSON-RPC 2.0 object");
        };

        if let Err(err_opt) = validate_strict_jsonrpc_single_object(obj) {
            return match err_opt {
                Some(err_val) => (200, Some(err_val)),
                None => (202, None),
            };
        }

        let Some(method) = obj
            .get("method")
            .and_then(Value::as_str)
            .filter(|m| !m.is_empty())
        else {
            return invalid_req(
                Value::Null,
                "Invalid Request: method must be a non-empty string",
            );
        };

        let params = obj.get("params");

        // Valid JSON-RPC 2.0 notification (omitted `id` key): return 202 Accepted with empty body.
        let Some(id) = obj.get("id").cloned() else {
            return (202, None);
        };

        let ok = |result: Value| -> (u16, Option<Value>) {
            (
                200,
                Some(json!({
                    "jsonrpc": "2.0",
                    "id": id,
                    "result": result,
                })),
            )
        };
        let err = |code: i32, message: String, data: Option<Value>| -> (u16, Option<Value>) {
            let mut e = json!({
                "code": code,
                "message": message,
            });
            if let Some(d) = data {
                e["data"] = d;
            }
            (
                200,
                Some(json!({
                    "jsonrpc": "2.0",
                    "id": id,
                    "error": e,
                })),
            )
        };

        match method {
            "initialize" => {
                let req_ver = params
                    .and_then(|p| p.get("protocolVersion"))
                    .and_then(Value::as_str)
                    .unwrap_or("2025-03-26");
                let protocol_version = match req_ver {
                    "2025-06-18" | "2025-03-26" | "2024-11-05" => req_ver,
                    _ => "2025-03-26",
                };
                ok(json!({
                    "protocolVersion": protocol_version,
                    "serverInfo": {
                        "name": "figsmith-desktop",
                        "version": crate::CLI_VERSION,
                    },
                    "capabilities": {
                        "tools": {},
                        "prompts": {},
                        "resources": {},
                    },
                    "instructions": "FigSmith Vetted-Vector MCP Server: 38 grounded tools (29 V1 static + 6 Motion Studio + 3 V4 scientific authoring), 7 workflow prompts, 8 resources. Never inject raw SVG or hallucinate raster figures."
                }))
            }
            "ping" => ok(json!({})),
            "tools/list" => ok(json!({ "tools": Self::tools_list() })),
            "tools/call" => {
                let Some(p_obj) = params.and_then(Value::as_object) else {
                    return err(
                        -32602,
                        "Invalid params: tools/call params must be an object".to_string(),
                        Some(json!({ "executed": false })),
                    );
                };
                const ALLOWED_CALL_KEYS: [&str; 3] = ["name", "arguments", "_meta"];
                for k in p_obj.keys() {
                    if !ALLOWED_CALL_KEYS.contains(&k.as_str()) {
                        let dym = registry::suggest_keys_from_iter(k, ALLOWED_CALL_KEYS);
                        return err(
                            -32602,
                            format!("Unknown tools/call parameter: '{k}'"),
                            Some(json!({
                                "executed": false,
                                "osiCode": "UNKNOWN_ARGUMENT",
                                "unknownArgument": k,
                                "didYouMean": dym,
                                "did_you_mean": dym,
                            })),
                        );
                    }
                }
                let Some(tool_name) = p_obj.get("name").and_then(Value::as_str) else {
                    return err(-32602, "Missing params.name".to_string(), Some(json!({ "executed": false })));
                };
                let args = match p_obj.get("arguments") {
                    None | Some(Value::Null) => json!({}),
                    Some(v) => v.clone(),
                };
                match self.execute_tool_call(tool_name, &args) {
                    Ok(res) => ok(serde_json::to_value(res).unwrap_or_else(|_| json!({}))),
                    Err(e) => err(e.code.0, e.message.into_owned(), e.data),
                }
            }
            "prompts/list" => ok(json!({ "prompts": Self::prompts_list() })),
            "prompts/get" => {
                let Some(p_obj) = params.and_then(Value::as_object) else {
                    return err(-32602, "Invalid params: prompts/get params must be an object".to_string(), None);
                };
                const ALLOWED_PROMPT_KEYS: [&str; 3] = ["name", "arguments", "_meta"];
                for k in p_obj.keys() {
                    if !ALLOWED_PROMPT_KEYS.contains(&k.as_str()) {
                        let dym = registry::suggest_keys_from_iter(k, ALLOWED_PROMPT_KEYS);
                        return err(
                            -32602,
                            format!("Unknown prompts/get parameter: '{k}'"),
                            Some(json!({
                                "executed": false,
                                "osiCode": "UNKNOWN_ARGUMENT",
                                "unknownArgument": k,
                                "didYouMean": dym,
                                "did_you_mean": dym,
                            })),
                        );
                    }
                }
                let Some(name) = p_obj.get("name").and_then(Value::as_str) else {
                    return err(-32602, "Missing params.name".to_string(), None);
                };
                let args = match p_obj.get("arguments") {
                    None | Some(Value::Null) => None,
                    Some(Value::Object(m)) => Some(m),
                    Some(_) => {
                        return err(-32602, "Invalid params: prompts/get arguments must be an object".to_string(), None);
                    }
                };
                match self.render_prompt(name, args) {
                    Ok(res) => ok(serde_json::to_value(res).unwrap_or_else(|_| json!({}))),
                    Err(e) => err(e.code.0, e.message.into_owned(), e.data),
                }
            }
            "resources/list" => ok(json!({ "resources": Self::resources_list() })),
            "resources/read" => {
                let Some(p_obj) = params.and_then(Value::as_object) else {
                    return err(-32602, "Invalid params: resources/read params must be an object".to_string(), None);
                };
                const ALLOWED_RES_KEYS: [&str; 2] = ["uri", "_meta"];
                for k in p_obj.keys() {
                    if !ALLOWED_RES_KEYS.contains(&k.as_str()) {
                        let dym = registry::suggest_keys_from_iter(k, ALLOWED_RES_KEYS);
                        return err(
                            -32602,
                            format!("Unknown resources/read parameter: '{k}'"),
                            Some(json!({
                                "executed": false,
                                "osiCode": "UNKNOWN_ARGUMENT",
                                "unknownArgument": k,
                                "didYouMean": dym,
                                "did_you_mean": dym,
                            })),
                        );
                    }
                }
                let Some(uri) = p_obj.get("uri").and_then(Value::as_str) else {
                    return err(-32602, "Missing params.uri".to_string(), None);
                };
                match self.read_resource_body(uri) {
                    Ok(res) => ok(serde_json::to_value(res).unwrap_or_else(|_| json!({}))),
                    Err(e) => err(e.code.0, e.message.into_owned(), e.data),
                }
            }
            _ => err(-32601, format!("Method not found: {method}"), None),
        }
    }

    /// Execute a tool call directly (also used in unit/integration tests).
    pub fn execute_tool_call(&self, name: &str, args: &Value) -> Result<CallToolResult, McpError> {
        let mut h = self
            .harness
            .lock()
            .map_err(|_| McpError::internal_error("harness lock poisoned", None))?;
        match h.call(name, args) {
            Err(UnknownTool) => Err(McpError::invalid_params(
                format!("unknown tool: {name}"),
                None,
            )),
            Ok(Ok(ok)) => {
                let mut contents = vec![ContentBlock::text(canonical_text(&ok.json))];
                if let Some(png) = ok.image_png {
                    let b64 = base64::engine::general_purpose::STANDARD.encode(png);
                    contents.push(ContentBlock::image(b64, "image/png"));
                }
                let mut res = CallToolResult::success(contents);
                res.structured_content = Some(ok.json);
                Ok(res)
            }
            Ok(Err(err)) => {
                let body = err.to_json();
                Ok(CallToolResult::error(vec![ContentBlock::text(
                    canonical_text(&body),
                )]))
            }
        }
    }
}

impl ServerHandler for FigSmithMcpServer {
    fn get_info(&self) -> ServerConfig {
        let caps = ServerCapabilities::builder()
            .enable_tools()
            .enable_prompts()
            .enable_resources()
            .build();
        ServerConfig::new(caps)
            .with_server_info(Implementation::new("figsmith", crate::CLI_VERSION))
            .with_instructions(
                "FigSmith Vetted-Vector MCP Server: 38 grounded tools (29 V1 static + 6 Motion Studio + 3 V4 scientific authoring), 7 workflow prompts, 8 resources. Never inject raw SVG or hallucinate raster figures.",
            )
    }

    async fn list_tools(
        &self,
        _request: Option<PaginatedRequestParams>,
        _context: RequestContext<RoleServer>,
    ) -> Result<ListToolsResult, McpError> {
        Ok(ListToolsResult::with_all_items(Self::tools_list()))
    }

    fn get_tool(&self, name: &str) -> Option<Tool> {
        Self::tools_list().into_iter().find(|t| t.name == name)
    }

    async fn call_tool(
        &self,
        request: CallToolRequestParams,
        _context: RequestContext<RoleServer>,
    ) -> Result<CallToolResponse, McpError> {
        let srv = self.clone();
        let name = request.name.into_owned();
        let args = Value::Object(request.arguments.unwrap_or_default());
        tokio::task::spawn_blocking(move || srv.execute_tool_call(&name, &args))
            .await
            .map_err(|_| McpError::internal_error("tool task panicked", None))?
            .map(Into::into)
    }

    async fn list_prompts(
        &self,
        _request: Option<PaginatedRequestParams>,
        _context: RequestContext<RoleServer>,
    ) -> Result<ListPromptsResult, McpError> {
        Ok(ListPromptsResult::with_all_items(Self::prompts_list()))
    }

    async fn get_prompt(
        &self,
        request: GetPromptRequestParams,
        _context: RequestContext<RoleServer>,
    ) -> Result<GetPromptResponse, McpError> {
        let srv = self.clone();
        let name = request.name;
        let arguments = request.arguments;
        tokio::task::spawn_blocking(move || srv.render_prompt(&name, arguments.as_ref()))
            .await
            .map_err(|_| McpError::internal_error("prompt task panicked", None))?
            .map(Into::into)
    }

    async fn list_resources(
        &self,
        _request: Option<PaginatedRequestParams>,
        _context: RequestContext<RoleServer>,
    ) -> Result<ListResourcesResult, McpError> {
        Ok(ListResourcesResult::with_all_items(Self::resources_list()))
    }

    async fn read_resource(
        &self,
        request: ReadResourceRequestParams,
        _context: RequestContext<RoleServer>,
    ) -> Result<ReadResourceResponse, McpError> {
        let srv = self.clone();
        let uri = request.uri;
        tokio::task::spawn_blocking(move || srv.read_resource_body(&uri))
            .await
            .map_err(|_| McpError::internal_error("resource task panicked", None))?
            .map(Into::into)
    }
}

/// Count JSON-RPC request items carrying both `"method"` and `"id"` (each produces 1 response frame).
fn count_requests_with_id(val: &Value) -> usize {
    match val {
        Value::Object(obj) => usize::from(obj.contains_key("method") && obj.contains_key("id")),
        Value::Array(items) => items
            .iter()
            .filter(|it| {
                it.as_object()
                    .is_some_and(|o| o.contains_key("method") && o.contains_key("id"))
            })
            .count(),
        _ => 0,
    }
}

/// Read one newline-delimited frame bounded to `max_bytes + 1` bytes so a single unterminated
/// line cannot exhaust memory over STDIO.
async fn read_bounded_stdio_line<R: AsyncRead + Unpin>(
    reader: &mut BufReader<R>,
    max_bytes: usize,
) -> std::io::Result<Option<(Vec<u8>, bool)>> {
    let mut line = Vec::new();
    let mut overflow = false;
    loop {
        let available = reader.fill_buf().await?;
        if available.is_empty() {
            if line.is_empty() && !overflow {
                return Ok(None);
            }
            return Ok(Some((line, overflow)));
        }
        if let Some(nl_pos) = available.iter().position(|&b| b == b'\n') {
            if !overflow {
                if line.len().saturating_add(nl_pos) <= max_bytes {
                    line.extend_from_slice(&available[..nl_pos]);
                } else {
                    line.clear();
                    overflow = true;
                }
            }
            reader.consume(nl_pos + 1);
            return Ok(Some((line, overflow)));
        }
        let chunk_len = available.len();
        if !overflow {
            if line.len().saturating_add(chunk_len) <= max_bytes {
                line.extend_from_slice(available);
            } else {
                line.clear();
                overflow = true;
            }
        }
        reader.consume(chunk_len);
    }
}

/// Serve `FigSmithMcpServer` over an arbitrary `(AsyncRead, AsyncWrite)` newline-delimited JSON-RPC
/// stream pair, enforcing `validate_strict_jsonrpc_frame` (`parse_strict` + closed `params` keys)
/// BEFORE `rmcp` deserializes any frame.
pub async fn serve_validated_stdio_streams<R, W>(
    harness: Arc<Mutex<Harness>>,
    input: R,
    output: W,
) -> Result<(), Box<dyn std::error::Error>>
where
    R: AsyncRead + Unpin + Send + 'static,
    W: AsyncWrite + Unpin + Send + 'static,
{
    let (mut to_rmcp_tx, from_client_rx) = tokio::io::duplex(MAX_MCP_HTTP_BODY_BYTES);
    let (to_client_tx, from_rmcp_rx) = tokio::io::duplex(MAX_MCP_HTTP_BODY_BYTES);

    let out_lock = Arc::new(tokio::sync::Mutex::new(output));
    let pending_count = Arc::new(AtomicUsize::new(0));
    let pending_notify = Arc::new(tokio::sync::Notify::new());

    // Spawn egress and ingress pump tasks BEFORE `rmcp::serve_server(...).await`, because
    // `rmcp::serve_server` awaits the MCP `initialize` handshake on `from_client_rx` before returning!
    let out_egress = Arc::clone(&out_lock);
    let pending_egress = Arc::clone(&pending_count);
    let notify_egress = Arc::clone(&pending_notify);
    let egress_task = tokio::spawn(async move {
        let mut rmcp_lines = BufReader::new(from_rmcp_rx).lines();
        while let Ok(Some(line)) = rmcp_lines.next_line().await {
            let trimmed = line.trim_end_matches(['\r', '\n']);
            if trimmed.is_empty() {
                continue;
            }
            {
                let mut out = out_egress.lock().await;
                if out.write_all(trimmed.as_bytes()).await.is_err()
                    || out.write_all(b"\n").await.is_err()
                    || out.flush().await.is_err()
                {
                    break;
                }
            }
            let mut cur = pending_egress.load(Ordering::Acquire);
            while cur > 0 {
                match pending_egress.compare_exchange_weak(
                    cur,
                    cur - 1,
                    Ordering::AcqRel,
                    Ordering::Acquire,
                ) {
                    Ok(_) => break,
                    Err(actual) => cur = actual,
                }
            }
            notify_egress.notify_waiters();
        }
    });

    let out_ingress = Arc::clone(&out_lock);
    let pending_ingress = Arc::clone(&pending_count);
    let notify_ingress = Arc::clone(&pending_notify);
    let ingress_task = tokio::spawn(async move {
        let mut reader = BufReader::new(input);
        while let Ok(Some((mut raw_line, overflow))) =
            read_bounded_stdio_line(&mut reader, MAX_MCP_HTTP_BODY_BYTES).await
        {
            if overflow {
                let err_val = json!({
                    "jsonrpc": "2.0",
                    "id": Value::Null,
                    "error": {
                        "code": -32600,
                        "message": "Invalid Request: frame exceeds 4 MiB cap",
                        "data": { "executed": false },
                    },
                });
                let mut out = out_ingress.lock().await;
                let _ = out.write_all(canonical_text(&err_val).as_bytes()).await;
                let _ = out.write_all(b"\n").await;
                let _ = out.flush().await;
                continue;
            }
            while matches!(raw_line.last(), Some(b'\r' | b'\n')) {
                raw_line.pop();
            }
            if raw_line.iter().all(|b| b.is_ascii_whitespace()) {
                continue;
            }
            match validate_strict_jsonrpc_frame(&raw_line) {
                Ok(val) => {
                    let n_reqs = count_requests_with_id(&val);
                    if n_reqs > 0 {
                        pending_ingress.fetch_add(n_reqs, Ordering::AcqRel);
                    }
                    if to_rmcp_tx.write_all(&raw_line).await.is_err()
                        || to_rmcp_tx.write_all(b"\n").await.is_err()
                        || to_rmcp_tx.flush().await.is_err()
                    {
                        break;
                    }
                }
                Err((_, maybe_err)) => {
                    let wait_for_inflight = async {
                        loop {
                            let notified = notify_ingress.notified();
                            if pending_ingress.load(Ordering::Acquire) == 0 {
                                break;
                            }
                            notified.await;
                        }
                    };
                    let _ = tokio::time::timeout(
                        std::time::Duration::from_secs(2),
                        wait_for_inflight,
                    )
                    .await;
                    if let Some(err_val) = maybe_err {
                        let mut out = out_ingress.lock().await;
                        if out
                            .write_all(canonical_text(&err_val).as_bytes())
                            .await
                            .is_err()
                            || out.write_all(b"\n").await.is_err()
                            || out.flush().await.is_err()
                        {
                            break;
                        }
                    }
                }
            }
        }
        let drain_inflight = async {
            loop {
                let notified = notify_ingress.notified();
                if pending_ingress.load(Ordering::Acquire) == 0 {
                    break;
                }
                notified.await;
            }
        };
        let _ = tokio::time::timeout(std::time::Duration::from_secs(2), drain_inflight).await;
        drop(to_rmcp_tx);
    });

    let server = FigSmithMcpServer::new(harness);
    if let Ok(running) = rmcp::serve_server(server, (from_client_rx, to_client_tx)).await {
        let cancel_token = running.cancellation_token();
        let _ = ingress_task.await;
        if tokio::time::timeout(std::time::Duration::from_millis(250), running.waiting())
            .await
            .is_err()
        {
            cancel_token.cancel();
        }
    } else {
        let _ = ingress_task.await;
    }
    egress_task.abort();
    let _ = egress_task.await;
    drop(out_lock);
    Ok(())
}

/// Run the authoritative `rmcp 3.16.0` MCP server over STDIO with pre-dispatch strict JSON-RPC
/// duplicate-key and closed-`params` validation.
pub async fn run_stdio(harness: Arc<Mutex<Harness>>) -> Result<(), Box<dyn std::error::Error>> {
    let (stdin, stdout) = rmcp::transport::io::stdio();
    serve_validated_stdio_streams(harness, stdin, stdout).await
}

// -------------------------------------------------------------------------------------------------
// Loopback Streamable HTTP Server with Pre-Auth Host/Origin 403 & Constant-Time Bearer 401 (R-06)
// -------------------------------------------------------------------------------------------------

/// Generate a 32-byte lowercase hex bearer token via OS CSPRNG (`getrandom 0.4`).
pub fn generate_bearer_token() -> Result<String, String> {
    let mut raw = [0u8; 32];
    getrandom::fill(&mut raw).map_err(|e| format!("CSPRNG failed: {e}"))?;
    let mut out = String::with_capacity(64);
    for b in raw {
        use std::fmt::Write;
        let _ = write!(&mut out, "{b:02x}");
    }
    Ok(out)
}

/// Branchless constant-time byte slice equality (delegates to hardened `biosuite_push::constant_time_eq`).
pub fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    crate::biosuite_push::constant_time_eq(a, b)
}

/// Validate single `Host` header against exact loopback literal + bound port (`SCENE_SCHEMA_V1 §6`).
pub fn is_valid_loopback_host(headers: &HeaderMap, port: u16) -> bool {
    let hosts: Vec<&HeaderValue> = headers.get_all(header::HOST).iter().collect();
    if hosts.len() != 1 {
        return false;
    }
    let Ok(raw) = hosts[0].to_str() else {
        return false;
    };
    crate::biosuite_push::validate_loopback_host(&[raw], port)
}

/// Validate optional `Origin` header (`SCENE_SCHEMA_V1 §6`: absent or exact tauri/loopback origin).
pub fn is_valid_loopback_origin(headers: &HeaderMap) -> bool {
    let origins: Vec<&HeaderValue> = headers.get_all(header::ORIGIN).iter().collect();
    if origins.is_empty() {
        return true;
    }
    if origins.len() > 1 {
        return false;
    }
    let Ok(raw) = origins[0].to_str() else {
        return false;
    };
    crate::biosuite_push::validate_loopback_origin(&[raw])
}

/// Pre-auth admission check executed BEFORE body read or MCP dispatch.
/// Returns `Ok(())`, `Err(StatusCode::FORBIDDEN)` (Host/Origin/non-loopback), or `Err(StatusCode::UNAUTHORIZED)` (Bearer).
pub fn check_http_admission(
    peer_ip: IpAddr,
    headers: &HeaderMap,
    bound_port: u16,
    expected_token: &str,
) -> Result<(), StatusCode> {
    if !peer_ip.is_loopback() {
        return Err(StatusCode::FORBIDDEN);
    }
    if !is_valid_loopback_host(headers, bound_port) || !is_valid_loopback_origin(headers) {
        return Err(StatusCode::FORBIDDEN);
    }
    let auths: Vec<&HeaderValue> = headers.get_all(header::AUTHORIZATION).iter().collect();
    if auths.len() != 1 {
        return Err(StatusCode::UNAUTHORIZED);
    }
    let Ok(auth_str) = auths[0].to_str() else {
        return Err(StatusCode::UNAUTHORIZED);
    };
    if !crate::biosuite_push::verify_bearer_auth_header(&[auth_str], expected_token) {
        return Err(StatusCode::UNAUTHORIZED);
    }
    Ok(())
}

fn plain_response(status: StatusCode, body: Value) -> Response<BoxBody<Bytes, Infallible>> {
    let bytes = Bytes::from(canonical_text(&body));
    let mut resp = Response::new(Full::new(bytes).boxed());
    *resp.status_mut() = status;
    resp.headers_mut().insert(
        header::CONTENT_TYPE,
        HeaderValue::from_static("application/json"),
    );
    resp.headers_mut()
        .insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    resp.headers_mut()
        .insert(header::VARY, HeaderValue::from_static("Origin"));
    resp
}

/// Maximum concurrent HTTP connections accepted by headless `mcp http` (SEC-13).
const MAX_HTTP_CONNECTIONS: usize = 64;
/// Maximum HTTP request body size accepted by headless `mcp http` (4 MiB, §6).
const MAX_MCP_HTTP_BODY_BYTES: usize = 4 * 1024 * 1024;

struct ConnCounterGuard(Arc<AtomicUsize>);
impl Drop for ConnCounterGuard {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::AcqRel);
    }
}

/// Run the Streamable HTTP MCP server on `127.0.0.1:<port>` (default `:47862` fallback per R-06).
/// Desktop owns `:47861`; headless CLI binds `:47862` (or requested port) and never overwrites Desktop discovery.
pub async fn run_http(
    harness: Arc<Mutex<Harness>>,
    port: u16,
    bearer_token: String,
) -> Result<(), Box<dyn std::error::Error>> {
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let listener = TcpListener::bind(addr).await?;
    let bound_port = listener.local_addr()?.port();

    let h_factory = Arc::clone(&harness);
    let mcp_service = Arc::new(StreamableHttpService::new(
        move || Ok(FigSmithMcpServer::new(Arc::clone(&h_factory))),
        Arc::new(LocalSessionManager::default()),
        StreamableHttpServerConfig::default(),
    ));
    let token = Arc::new(bearer_token);
    let active_conns = Arc::new(AtomicUsize::new(0));
    let push_replays = Arc::new(Mutex::new(crate::biosuite_push::PushReplayCache::default()));

    eprintln!(
        "FigSmith headless MCP Streamable HTTP listening on http://127.0.0.1:{bound_port}/mcp (loopback-only, pre-auth Host/Origin 403 + Bearer 401)"
    );

    loop {
        let (stream, peer_addr) = listener.accept().await?;
        let cur = active_conns.fetch_add(1, Ordering::AcqRel);
        if cur >= MAX_HTTP_CONNECTIONS {
            active_conns.fetch_sub(1, Ordering::AcqRel);
            drop(stream);
            continue;
        }
        let guard = ConnCounterGuard(Arc::clone(&active_conns));
        let io = TokioIo::new(stream);
        let svc = Arc::clone(&mcp_service);
        let tok = Arc::clone(&token);
        let h_ref = Arc::clone(&harness);
        let replays_ref = Arc::clone(&push_replays);

        tokio::spawn(async move {
            let _guard = guard;
            let service = service_fn(move |req: hyper::Request<Incoming>| {
                let svc = Arc::clone(&svc);
                let tok = Arc::clone(&tok);
                let h_ref = Arc::clone(&h_ref);
                let replays_ref = Arc::clone(&replays_ref);
                async move {
                    if let Err(code) =
                        check_http_admission(peer_addr.ip(), req.headers(), bound_port, &tok)
                    {
                        let msg = if code == StatusCode::FORBIDDEN {
                            "FORBIDDEN"
                        } else {
                            "UNAUTHORIZED"
                        };
                        return Ok::<_, Infallible>(plain_response(
                            code,
                            json!({"error": {"code": msg}}),
                        ));
                    }

                    let path = req.uri().path().to_owned();
                    if path == "/health" || path == "/api/biosuite/status" {
                        let policy = h_ref
                            .lock()
                            .map(|h| privacy_label_str(h.policy))
                            .unwrap_or("metrics_only_redaction");
                        return Ok(plain_response(
                            StatusCode::OK,
                            json!({
                                "app": "figsmith",
                                "version": 1,
                                "cliVersion": crate::CLI_VERSION,
                                "privacyMode": policy,
                                "protocols": ["figsmith-panel-push-v1", "osi-handoff-v2"],
                            }),
                        ));
                    }

                    if path == "/api/biosuite/push" {
                        if req.method() != hyper::Method::POST {
                            return Ok(plain_response(
                                StatusCode::METHOD_NOT_ALLOWED,
                                json!({"error": {"code": "METHOD_NOT_ALLOWED"}}),
                            ));
                        }
                        if let Some(cl) = req
                            .headers()
                            .get(header::CONTENT_LENGTH)
                            .and_then(|v| v.to_str().ok())
                            .and_then(|s| s.trim().parse::<usize>().ok())
                        {
                            if cl > crate::biosuite_push::MAX_PUSH_REQUEST_BYTES {
                                return Ok(plain_response(
                                    StatusCode::PAYLOAD_TOO_LARGE,
                                    json!({"error": {"code": "LIMIT"}}),
                                ));
                            }
                        }
                        let limited = http_body_util::Limited::new(
                            req.into_body(),
                            crate::biosuite_push::MAX_PUSH_REQUEST_BYTES,
                        );
                        let collected = match limited.collect().await {
                            Ok(c) => c.to_bytes(),
                            Err(_) => {
                                return Ok(plain_response(
                                    StatusCode::PAYLOAD_TOO_LARGE,
                                    json!({"error": {"code": "LIMIT"}}),
                                ));
                            }
                        };
                        let replays_blocking = Arc::clone(&replays_ref);
                        let h_blocking = Arc::clone(&h_ref);
                        let outcome = match tokio::task::spawn_blocking(move || {
                            crate::biosuite_push::process_verified_panel_push(
                                &collected,
                                &replays_blocking,
                                &h_blocking,
                            )
                        })
                        .await
                        {
                            Ok(o) => o,
                            Err(_) => {
                                return Ok(plain_response(
                                    StatusCode::INTERNAL_SERVER_ERROR,
                                    json!({"error": {"code": "INTERNAL"}}),
                                ));
                            }
                        };
                        let code = StatusCode::from_u16(outcome.status_code)
                            .unwrap_or(StatusCode::UNPROCESSABLE_ENTITY);
                        let parsed = serde_json::from_str::<Value>(&outcome.json_body)
                            .unwrap_or_else(|_| json!({}));
                        return Ok(plain_response(code, parsed));
                    }

                    if path == "/mcp" {
                        if let Some(cl) = req
                            .headers()
                            .get(header::CONTENT_LENGTH)
                            .and_then(|v| v.to_str().ok())
                            .and_then(|s| s.trim().parse::<usize>().ok())
                        {
                            if cl > MAX_MCP_HTTP_BODY_BYTES {
                                return Ok(plain_response(
                                    StatusCode::PAYLOAD_TOO_LARGE,
                                    json!({"error": {"code": "LIMIT"}}),
                                ));
                            }
                        }
                        let (parts, body) = req.into_parts();
                        let limited = http_body_util::Limited::new(body, MAX_MCP_HTTP_BODY_BYTES);
                        let collected = match limited.collect().await {
                            Ok(c) => c.to_bytes(),
                            Err(_) => {
                                return Ok(plain_response(
                                    StatusCode::PAYLOAD_TOO_LARGE,
                                    json!({"error": {"code": "LIMIT"}}),
                                ));
                            }
                        };
                        if parts.method == hyper::Method::POST {
                            let req_session_id = parts
                                .headers
                                .get("mcp-session-id")
                                .cloned();
                            match validate_strict_jsonrpc_frame(&collected) {
                                Ok(_) => {}
                                Err((is_parse_err, maybe_err)) => {
                                    let mut resp = match maybe_err {
                                        Some(err_val) => plain_response(
                                            if is_parse_err {
                                                StatusCode::BAD_REQUEST
                                            } else {
                                                StatusCode::OK
                                            },
                                            err_val,
                                        ),
                                        None => {
                                            let mut r =
                                                Response::new(Full::new(Bytes::new()).boxed());
                                            *r.status_mut() = StatusCode::ACCEPTED;
                                            r.headers_mut().insert(
                                                header::CACHE_CONTROL,
                                                HeaderValue::from_static("no-store"),
                                            );
                                            r.headers_mut().insert(
                                                header::VARY,
                                                HeaderValue::from_static("Origin"),
                                            );
                                            r
                                        }
                                    };
                                    if let Some(sid) = req_session_id {
                                        resp.headers_mut().insert("mcp-session-id", sid);
                                    }
                                    return Ok(resp);
                                }
                            }
                        }
                        let bounded_req = hyper::Request::from_parts(parts, Full::new(collected));
                        let mut resp = svc.handle(bounded_req).await;
                        resp.headers_mut()
                            .insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
                        resp.headers_mut()
                            .insert(header::VARY, HeaderValue::from_static("Origin"));
                        return Ok(resp);
                    }

                    Ok(plain_response(
                        StatusCode::NOT_FOUND,
                        json!({"error": {"code": "NOT_FOUND"}}),
                    ))
                }
            });

            // Use a header-read timeout instead of a 60 s total connection lifetime timeout so
            // slowloris attacks still close while long-lived Streamable HTTP SSE sessions survive (`R14-M2`).
            let _ = hyper::server::conn::http1::Builder::new()
                .timer(hyper_util::rt::TokioTimer::new())
                .header_read_timeout(std::time::Duration::from_secs(30))
                .serve_connection(io, service)
                .await;
        });
    }
}

/// Helper to return a BTreeMap of prompt names -> descriptions for inspection/testing.
pub fn prompt_catalog() -> BTreeMap<&'static str, &'static str> {
    PROMPTS.into_iter().collect()
}
