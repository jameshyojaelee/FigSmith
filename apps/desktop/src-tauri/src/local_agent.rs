//! Pure-Rust air-gapped local tool-calling agent loop (`Track B2`, `Ruling R-18`).
//!
//! Drives local loopback inference servers with zero external HTTP crates (`std::net::TcpStream`
//! only) across two wire protocols:
//! - **Ollama** (`/api/chat` with native `tools`, NDJSON streaming of `message.thinking`,
//!   `message.content`, and `message.tool_calls`, plus RFC 9112 byte-level chunked decoding).
//! - **Apple Silicon MLX / OpenAI-compatible** (`/v1/chat/completions` with `stream: true` SSE
//!   parsing of `delta.reasoning_content`/`delta.content` and incremental `delta.tool_calls`
//!   assembly, plus `/v1/models` probing for `mlx_lm.server`, `llama-server`, and LM Studio).
//!
//! Key reliability & safety invariants:
//! - **R-18 Loopback Air-Gap Guard:** Accepts ONLY `http://127.0.0.1:<port>`,
//!   `http://localhost:<port>`, or `http://[::1]:<port>` (no DNS resolution, no non-HTTP schemes,
//!   no userinfo, no redirects) so `airgapped_local_only` guarantees **0 outbound sockets**.
//! - **Intent-Routed 6–8 Tool Micro-Profiles:** Classifies prompt + mode (`Build` vs `Animate`)
//!   into a lean 7–8 tool subset (`~1.8k` tokens instead of all 35 nested tools `~11k` tokens).
//! - **Flat Macro Schema Shims:** Flattens `$ref`/`oneOf`/`anyOf` MCP schemas into crisp flat JSON
//!   objects small 7B–32B models call reliably, then expands flat args back into exact canonical
//!   FigSmith MCP payloads validated against `figsmith_cli::registry`.
//! - **Authoritative `documentId` + `rev` Injection & `did_you_mean` Auto-Repair:** Strips
//!   `documentId`/`rev` from the schema shown to the local LLM and injects live `(documentId, rev)`
//!   from the executor before EVERY tool call (eliminating `REVISION_CONFLICT`), while computing
//!   Levenshtein `did_you_mean` hints on hallucinated tool names, keys, node IDs, or icon IDs.

use crate::error::DesktopError;
use crate::privacy::PrivacyTier;
use serde::{Deserialize, Serialize};
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, BTreeSet};
use std::io::{Read, Write};
use std::net::{Ipv4Addr, Ipv6Addr, SocketAddr, SocketAddrV4, SocketAddrV6, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

const DEFAULT_MAX_ROUNDS: usize = 8;
const MAX_ALLOWED_ROUNDS: usize = 16;
const DEFAULT_TIMEOUT_MS: u64 = 180_000;
const MIN_TIMEOUT_MS: u64 = 1_000;
const MAX_TIMEOUT_MS: u64 = 600_000;
const DEFAULT_TEMPERATURE: f32 = 0.1;
const CONNECT_TIMEOUT_MS: u64 = 1_500;
const STREAM_POLL_READ_TIMEOUT_MS: u64 = 80;
const MAX_HTTP_HEADER_BYTES: usize = 16 * 1024;
const MAX_CHUNK_HEADER_BYTES: usize = 4 * 1024;
const MAX_STREAM_LINE_BYTES: usize = 512 * 1024;
const MAX_RESPONSE_BODY_BYTES: usize = 8 * 1024 * 1024;
const MAX_WIRE_BYTES: usize = MAX_RESPONSE_BODY_BYTES + 256 * 1024;
const MAX_GET_BODY_BYTES: usize = 512 * 1024;
const MAX_ACCUMULATED_TEXT_BYTES: usize = 2 * 1024 * 1024;
const MAX_TOOL_RESULT_CHARS: usize = 12_000;
const MAX_TOOL_CALLS_PER_ROUND: usize = 16;
const MAX_TOOL_ARGS_BYTES: usize = 256 * 1024;
const MAX_TOOL_NAME_BYTES: usize = 256;
const MAX_INVALID_ARGS_SNIPPET_BYTES: usize = 256;

/// Typed local loopback HTTP/stream error distinguishing unreachable daemon from HTTP 4xx/5xx,
/// malformed framing / stream errors, and R-18 privacy or validation errors.
#[derive(Debug)]
pub enum LocalHttpError {
    /// Loopback TCP connect or initial write failed before any HTTP response from local daemon.
    DaemonUnreachable(String),
    /// Local daemon responded with a non-200 HTTP status code.
    HttpError { status_code: u16, message: String },
    /// Malformed HTTP/chunked framing, size-limit overflow, mid-stream I/O error, or stream error frame.
    StreamError(String),
    /// Non-HTTP desktop error (e.g. R-18 privacy block, bad request, forbidden).
    Other(DesktopError),
}

impl std::fmt::Display for LocalHttpError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::DaemonUnreachable(msg) => write!(f, "{msg}"),
            Self::HttpError {
                status_code,
                message,
            } => write!(f, "Local server returned HTTP {status_code}: {message}"),
            Self::StreamError(msg) => write!(f, "{msg}"),
            Self::Other(err) => write!(f, "{err}"),
        }
    }
}

impl std::error::Error for LocalHttpError {}

impl LocalHttpError {
    pub fn into_desktop_error(self) -> DesktopError {
        match self {
            Self::DaemonUnreachable(msg) => DesktopError::ToolError(msg),
            Self::HttpError {
                status_code,
                message,
            } => DesktopError::ToolError(format!(
                "Local server returned HTTP {status_code}: {message}"
            )),
            Self::StreamError(msg) => DesktopError::ToolError(msg),
            Self::Other(err) => err,
        }
    }
}

impl From<LocalHttpError> for DesktopError {
    fn from(value: LocalHttpError) -> Self {
        value.into_desktop_error()
    }
}

impl From<DesktopError> for LocalHttpError {
    fn from(value: DesktopError) -> Self {
        Self::Other(value)
    }
}

/// Default local endpoints checked during loopback server discovery.
pub const DEFAULT_OLLAMA_ENDPOINT: &str = "http://127.0.0.1:11434";
pub const DEFAULT_MLX_ENDPOINT: &str = "http://127.0.0.1:8080";

/// Proxy environment variables stripped before spawning loopback local AI processes (`R13 MAJOR-1`).
pub const LOOPBACK_STRIPPED_PROXY_ENV_VARS: [&str; 8] = [
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "FTP_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "ftp_proxy",
];

/// Loopback `NO_PROXY` list pinned on every local AI subprocess (`R13 MAJOR-1`).
pub const LOOPBACK_NO_PROXY_VALUE: &str = "127.0.0.1,localhost,::1";

/// Strip HTTP/HTTPS/ALL/FTP proxy env vars and force `NO_PROXY=127.0.0.1,localhost,::1`
/// so corporate or malicious proxies can NEVER exfiltrate air-gapped local prompts (`R13 MAJOR-1`).
pub fn strip_proxy_env_for_loopback(cmd: &mut std::process::Command) {
    for var in LOOPBACK_STRIPPED_PROXY_ENV_VARS {
        cmd.env_remove(var);
    }
    cmd.env("NO_PROXY", LOOPBACK_NO_PROXY_VALUE);
    cmd.env("no_proxy", LOOPBACK_NO_PROXY_VALUE);
}
pub const DEFAULT_LM_STUDIO_ENDPOINT: &str = "http://127.0.0.1:1234";

/// Exact allowlist of Animate-mode MCP tools (matches `crate::copilot::ANIMATE_MODE_MCP_TOOLS`).
const ANIMATE_PROFILE_TOOLS: [&str; 7] = [
    "get_scene_summary",
    "list_motion_presets",
    "configure_motion",
    "add_motion_beat",
    "animate_nodes",
    "clear_motion",
    "validate_motion",
];

const BUILD_SCHEMATIC_TOOLS: [&str; 8] = [
    "get_scene_summary",
    "search_icons",
    "place_icon",
    "draw_membrane",
    "dock_receptor",
    "draw_shape",
    "add_text_label",
    "connect_nodes",
];

const EDIT_LAYOUT_TOOLS: [&str; 7] = [
    "get_scene_summary",
    "update_node",
    "align_distribute",
    "delete_nodes",
    "connect_nodes",
    "add_text_label",
    "draw_shape",
];

const STYLE_AND_AUDIT_TOOLS: [&str; 7] = [
    "get_scene_summary",
    "apply_theme",
    "run_reviewer_audit",
    "apply_audit_fixes",
    "preflight_report",
    "simulate_cvd_preview",
    "generate_attribution_credit",
];

const INSPECT_AND_QUERY_TOOLS: [&str; 7] = [
    "get_scene_summary",
    "search_icons",
    "list_journal_presets",
    "run_reviewer_audit",
    "preflight_report",
    "render_preview_png",
    "generate_attribution_credit",
];

/// Supported loopback-only local inference wire protocols.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LocalBackendKind {
    /// Ollama native `/api/chat` NDJSON streaming with `tools`.
    OllamaChat,
    /// Apple Silicon `mlx_lm.server`, `llama-server`, LM Studio `/v1/chat/completions` SSE.
    OpenAiCompatMlx,
}

/// Operating mode matching FigSmith Studio Copilot (`Build` vs `Animate`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LocalAgentMode {
    #[default]
    Build,
    Animate,
}

/// Intent-routed 6–8 tool micro-profiles keeping local LLM prompt schemas compact (~1.8k tokens).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MicroProfile {
    BuildSchematic,
    EditLayout,
    StyleAndAudit,
    AnimateMotion,
    InspectAndQuery,
}

impl MicroProfile {
    pub const ALL: [Self; 5] = [
        Self::BuildSchematic,
        Self::EditLayout,
        Self::StyleAndAudit,
        Self::AnimateMotion,
        Self::InspectAndQuery,
    ];

    /// Deterministic slice of 7–8 FigSmith MCP tool names exposed for this profile.
    pub const fn tools(self) -> &'static [&'static str] {
        match self {
            Self::BuildSchematic => &BUILD_SCHEMATIC_TOOLS,
            Self::EditLayout => &EDIT_LAYOUT_TOOLS,
            Self::StyleAndAudit => &STYLE_AND_AUDIT_TOOLS,
            Self::AnimateMotion => &ANIMATE_PROFILE_TOOLS,
            Self::InspectAndQuery => &INSPECT_AND_QUERY_TOOLS,
        }
    }
}

/// Validated loopback host category (strictly R-18 air-gap safe, zero DNS lookups).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LoopbackHost {
    Ipv4Localhost,
    Ipv6Localhost,
    Localhost,
}

/// Verified loopback HTTP endpoint guaranteed never to emit a non-loopback socket or DNS lookup.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LoopbackEndpoint {
    pub host: LoopbackHost,
    pub port: u16,
    pub base_url: String,
}

impl LoopbackEndpoint {
    /// `Host:` header value formatted per RFC 9110.
    pub fn host_header(&self) -> String {
        match self.host {
            LoopbackHost::Ipv4Localhost => format!("127.0.0.1:{}", self.port),
            LoopbackHost::Ipv6Localhost => format!("[::1]:{}", self.port),
            LoopbackHost::Localhost => format!("localhost:{}", self.port),
        }
    }

    /// Concrete loopback socket addresses to connect to (NEVER performs DNS resolution).
    pub fn socket_addrs(&self) -> Vec<SocketAddr> {
        let v4 = SocketAddr::V4(SocketAddrV4::new(Ipv4Addr::LOCALHOST, self.port));
        let v6 = SocketAddr::V6(SocketAddrV6::new(Ipv6Addr::LOCALHOST, self.port, 0, 0));
        match self.host {
            LoopbackHost::Ipv4Localhost => vec![v4],
            LoopbackHost::Ipv6Localhost => vec![v6],
            LoopbackHost::Localhost => vec![v4, v6],
        }
    }
}

/// Strict R-18 Air-Gap Loopback Guard.
///
/// Accepts ONLY:
/// - `http://127.0.0.1:<port>`
/// - `http://localhost:<port>`
/// - `http://[::1]:<port>`
///
/// Each form accepts an optional single trailing `/`.
///
/// Rejects any non-HTTP scheme (`https://`, `file://`, ...), userinfo (`@`), query/fragment,
/// arbitrary path, control/whitespace characters, port `0`, or any non-loopback host/IP.
pub fn validate_loopback_endpoint(raw_url: &str) -> Result<LoopbackEndpoint, DesktopError> {
    if raw_url.is_empty()
        || raw_url.len() > 128
        || raw_url
            .bytes()
            .any(|b| b <= 0x20 || b == 0x7f || b == b'\\' || b == b'@' || b == b'?' || b == b'#')
    {
        return Err(DesktopError::PrivacyAirgapBlocked(
            "Local endpoint rejected by R-18 loopback guard: invalid characters or userinfo"
                .to_string(),
        ));
    }

    let Some(rest) = raw_url
        .get(..7)
        .filter(|prefix| prefix.eq_ignore_ascii_case("http://"))
        .map(|_| &raw_url[7..])
    else {
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Local endpoint '{raw_url}' rejected by R-18 loopback guard: only plain http:// loopback is permitted"
        )));
    };

    // Strip at most one trailing `/`; reject any further path segment.
    let authority = rest.strip_suffix('/').unwrap_or(rest);
    if authority.is_empty() || authority.contains('/') {
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Local endpoint '{raw_url}' rejected by R-18 loopback guard: expected http://<loopback>:<port>"
        )));
    }

    let (host, port_str) = if let Some(after_v6) = authority.strip_prefix("[::1]:") {
        (LoopbackHost::Ipv6Localhost, after_v6)
    } else if let Some((h, p)) = authority.rsplit_once(':') {
        if h == "127.0.0.1" {
            (LoopbackHost::Ipv4Localhost, p)
        } else if h.eq_ignore_ascii_case("localhost") {
            (LoopbackHost::Localhost, p)
        } else {
            return Err(DesktopError::PrivacyAirgapBlocked(format!(
                "Local endpoint '{raw_url}' rejected by R-18 loopback guard: host '{h}' is not loopback"
            )));
        }
    } else {
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Local endpoint '{raw_url}' rejected by R-18 loopback guard: explicit loopback port required"
        )));
    };

    if port_str.is_empty()
        || (port_str.len() > 1 && port_str.starts_with('0'))
        || !port_str.bytes().all(|b| b.is_ascii_digit())
    {
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Local endpoint '{raw_url}' rejected by R-18 loopback guard: invalid port '{port_str}'"
        )));
    }
    let port = port_str.parse::<u16>().map_err(|_| {
        DesktopError::PrivacyAirgapBlocked(format!(
            "Local endpoint '{raw_url}' rejected by R-18 loopback guard: port out of range"
        ))
    })?;
    if port == 0 {
        return Err(DesktopError::PrivacyAirgapBlocked(
            "Local endpoint rejected by R-18 loopback guard: port 0 is not allowed".to_string(),
        ));
    }

    let base_url = match host {
        LoopbackHost::Ipv4Localhost => format!("http://127.0.0.1:{port}"),
        LoopbackHost::Ipv6Localhost => format!("http://[::1]:{port}"),
        LoopbackHost::Localhost => format!("http://localhost:{port}"),
    };
    Ok(LoopbackEndpoint {
        host,
        port,
        base_url,
    })
}

/// Discovered loopback local server & its loaded models.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DetectedLocalServer {
    pub backend: LocalBackendKind,
    pub endpoint: String,
    pub models: Vec<String>,
}

/// Live authoritative document snapshot supplied by the host before EVERY tool call.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LocalDocumentContext {
    pub document_id: String,
    pub rev: u32,
    #[serde(default)]
    pub default_layer_id: Option<String>,
    /// Optional known node IDs in the open scene for Levenshtein `did_you_mean` repair hints.
    #[serde(default)]
    pub known_node_ids: Vec<String>,
    /// Optional known icon IDs from catalog/recent searches for `did_you_mean` repair hints.
    #[serde(default)]
    pub known_icon_ids: Vec<String>,
}

/// Result returned by a host MCP executor for one canonical FigSmith tool call.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LocalToolExecutionResult {
    pub ok: bool,
    pub output: Value,
    #[serde(default)]
    pub error_message: Option<String>,
    #[serde(default)]
    pub new_rev: Option<u32>,
}

/// Host bridge interface allowing `LocalToolAgentLoop` to fetch live `(documentId, rev)` and
/// execute canonical FigSmith MCP tools synchronously on each agent turn.
pub trait LocalToolExecutor {
    fn current_context(&self) -> LocalDocumentContext;
    fn execute_tool(&self, tool_name: &str, canonical_args: Value) -> LocalToolExecutionResult;
}

/// Real-time streaming event emitted during `run_local_tool_loop`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum LocalAgentEvent {
    ThinkingDelta {
        round: usize,
        delta: String,
    },
    TextDelta {
        round: usize,
        delta: String,
    },
    ToolCallStart {
        round: usize,
        call_id: String,
        tool_name: String,
        arguments: Value,
    },
    ToolCallResult {
        round: usize,
        call_id: String,
        tool_name: String,
        ok: bool,
        summary: String,
    },
    Finished {
        rounds_executed: usize,
        tool_calls_executed: usize,
        cancelled: bool,
        timed_out: bool,
        final_text: String,
    },
}

/// Audit record for one tool call dispatched during the loop.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LocalToolCallRecord {
    pub round: usize,
    pub call_id: String,
    pub tool_name: String,
    pub injected_document_id: String,
    pub injected_rev: u32,
    pub canonical_args: Value,
    pub ok: bool,
    pub result_summary: String,
}

fn default_max_rounds() -> usize {
    DEFAULT_MAX_ROUNDS
}

fn default_timeout_ms() -> u64 {
    DEFAULT_TIMEOUT_MS
}

fn default_temperature() -> f32 {
    DEFAULT_TEMPERATURE
}

fn default_privacy_tier() -> PrivacyTier {
    PrivacyTier::AirgappedLocalOnly
}

/// Configuration for one `LocalToolAgentLoop` execution.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LocalToolAgentConfig {
    pub endpoint_url: String,
    pub backend: LocalBackendKind,
    pub model: String,
    #[serde(default)]
    pub mode: LocalAgentMode,
    #[serde(default = "default_privacy_tier")]
    pub privacy_tier: PrivacyTier,
    #[serde(default)]
    pub profile_override: Option<MicroProfile>,
    #[serde(default = "default_max_rounds")]
    pub max_rounds: usize,
    #[serde(default = "default_timeout_ms")]
    pub timeout_ms: u64,
    #[serde(default = "default_temperature")]
    pub temperature: f32,
    #[serde(default)]
    pub system_prompt_extra: Option<String>,
}

/// Final structured report returned by `run_local_tool_loop`.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LocalToolLoopReport {
    pub backend: LocalBackendKind,
    pub endpoint: String,
    pub model: String,
    pub mode: LocalAgentMode,
    pub profile: MicroProfile,
    pub exposed_tools: Vec<String>,
    pub rounds_executed: usize,
    pub tool_calls_executed: usize,
    pub final_text: String,
    pub thinking: String,
    pub cancelled: bool,
    pub timed_out: bool,
    pub tool_history: Vec<LocalToolCallRecord>,
}

/// Deterministically route `(prompt, mode)` to a compact 7–8 tool `MicroProfile`.
///
/// In `LocalAgentMode::Animate`, ALWAYS returns `MicroProfile::AnimateMotion` so base artwork
/// remains strictly immutable.
pub fn select_micro_profile(prompt: &str, mode: LocalAgentMode) -> MicroProfile {
    if mode == LocalAgentMode::Animate {
        return MicroProfile::AnimateMotion;
    }
    let lower = prompt.to_ascii_lowercase();

    let score = |keywords: &[&str]| -> usize {
        keywords
            .iter()
            .filter(|kw| lower.contains(**kw))
            .count()
    };

    let animate_score = score(&[
        "animate",
        "animation",
        "motion",
        "timeline",
        "keyframe",
        "beat",
        "spotlight",
        "fade_in",
        "fade in",
        "reveal",
        "seamless loop",
        "reel",
        "video",
        "talk slide",
    ]);
    let style_score = score(&[
        "theme",
        "palette",
        "okabe",
        "colorblind",
        "cvd",
        "protanopia",
        "deuteranopia",
        "tritanopia",
        "audit",
        "reviewer",
        "preflight",
        "journal compliance",
        "attribution",
        "credit",
        "monochrome",
        "pastel",
        "dark mode",
        "fix warning",
        "apply fix",
    ]);
    let edit_score = score(&[
        "align",
        "distribute",
        "move",
        "reposition",
        "shift",
        "rotate",
        "scale",
        "resize",
        "opacity",
        "delete",
        "remove",
        "hide",
        "rearrange",
        "tidy",
        "space evenly",
        "update node",
        "rename",
    ]);
    let inspect_score = score(&[
        "summarize",
        "summary",
        "inspect",
        "what is on",
        "what's on",
        "list nodes",
        "list presets",
        "which nodes",
        "how many",
        "describe the",
        "preview png",
        "render preview",
        "search icon",
        "find icon",
    ]);
    let build_score = score(&[
        "draw",
        "create",
        "build",
        "place",
        "schematic",
        "diagram",
        "pathway",
        "membrane",
        "bilayer",
        "receptor",
        "dock",
        "arrow",
        "connect",
        "label",
        "shape",
        "cell",
        "signaling",
        "figure",
    ]);

    let ranked = [
        (MicroProfile::BuildSchematic, build_score),
        (MicroProfile::StyleAndAudit, style_score),
        (MicroProfile::EditLayout, edit_score),
        (MicroProfile::InspectAndQuery, inspect_score),
        (MicroProfile::AnimateMotion, animate_score),
    ];

    let mut best_profile = MicroProfile::BuildSchematic;
    let mut best_score = 0usize;
    for (profile, sc) in ranked {
        if sc > best_score {
            best_score = sc;
            best_profile = profile;
        }
    }
    best_profile
}

/// Classic Levenshtein edit distance (character-based) for `did_you_mean` repair hints.
pub fn levenshtein_distance(a: &str, b: &str) -> usize {
    let a_chars: Vec<char> = a.chars().collect();
    let b_chars: Vec<char> = b.chars().collect();
    let m = a_chars.len();
    let n = b_chars.len();
    if m == 0 {
        return n;
    }
    if n == 0 {
        return m;
    }
    let mut prev: Vec<usize> = (0..=n).collect();
    let mut curr = vec![0usize; n + 1];
    for (i, &ac) in a_chars.iter().enumerate() {
        curr[0] = i + 1;
        for (j, &bc) in b_chars.iter().enumerate() {
            let cost = usize::from(ac != bc);
            curr[j + 1] = (prev[j + 1] + 1).min(curr[j] + 1).min(prev[j] + cost);
        }
        std::mem::swap(&mut prev, &mut curr);
    }
    prev[n]
}

fn normalize_identifier(s: &str) -> String {
    s.chars()
        .filter(|c| *c != '_' && *c != '-' && *c != '.' && *c != ':' && !c.is_whitespace())
        .flat_map(|c| c.to_lowercase())
        .collect()
}

/// Compute up to `limit` Levenshtein `did_you_mean` suggestions for a hallucinated tool name,
/// parameter key, node ID, or icon ID.
pub fn compute_did_you_mean<'a>(
    query: &str,
    candidates: impl IntoIterator<Item = &'a str>,
    max_distance: usize,
    limit: usize,
) -> Vec<String> {
    let q_trim = query.trim();
    if q_trim.is_empty() || limit == 0 {
        return Vec::new();
    }
    let q_lower = q_trim.to_ascii_lowercase();
    let q_norm = normalize_identifier(q_trim);

    let mut scored: Vec<(usize, String)> = candidates
        .into_iter()
        .filter_map(|cand| {
            let c_lower = cand.to_ascii_lowercase();
            let c_norm = normalize_identifier(cand);
            let raw_d = levenshtein_distance(&q_lower, &c_lower);
            let norm_d = if !q_norm.is_empty() && !c_norm.is_empty() {
                levenshtein_distance(&q_norm, &c_norm)
            } else {
                usize::MAX
            };
            let prefix_bonus = if !q_norm.is_empty()
                && (c_norm.contains(&q_norm) || q_norm.contains(&c_norm))
            {
                raw_d.min(norm_d).min(max_distance)
            } else {
                usize::MAX
            };
            let best = raw_d.min(norm_d).min(prefix_bonus);
            (best <= max_distance).then(|| (best, cand.to_string()))
        })
        .collect();

    scored.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
    scored.dedup_by(|a, b| a.1 == b.1);
    scored.into_iter().take(limit).map(|(_, s)| s).collect()
}

fn obj_schema(properties: Value, required: &[&str]) -> Value {
    json!({
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": false
    })
}

/// Flatten a FigSmith MCP tool schema into a crisp, zero-`$ref`, zero-`oneOf` flat JSON Schema
/// object tailored for 7B–32B local models, stripping `documentId` and `rev` (injected
/// authoritatively at execution time).
pub fn flatten_tool_schema(tool_name: &str) -> Option<Value> {
    if !figsmith_cli::registry::TOOLS
        .iter()
        .any(|(name, _)| *name == tool_name)
    {
        return None;
    }

    let flat = match tool_name {
        "get_scene_summary" | "list_journal_presets" | "list_motion_presets" | "validate_motion"
        | "generate_attribution_credit" => obj_schema(json!({}), &[]),

        "search_icons" => obj_schema(
            json!({
                "query": { "type": "string", "description": "Icon search keywords (e.g. 'gpcr receptor', 'mitochondria', 'antibody')." },
                "zeroOnly": { "type": "boolean", "description": "Optional: true to restrict to CC0 icons only (default false)." },
                "limit": { "type": "integer", "minimum": 1, "maximum": 50, "description": "Max icons to return (default 8)." }
            }),
            &["query"],
        ),

        "place_icon" => obj_schema(
            json!({
                "nodeId": { "type": "string", "description": "Unique node ID (e.g. 'receptor_1')." },
                "layerId": { "type": "string", "description": "Optional target layer ID (defaults to active layer)." },
                "iconId": { "type": "string", "description": "Exact icon ID returned by search_icons." },
                "xMm": { "type": "number", "description": "X position in mm." },
                "yMm": { "type": "number", "description": "Y position in mm." },
                "widthMm": { "type": "number", "minimum": 0.1, "description": "Rendered width in mm." },
                "style": { "type": "string", "enum": ["studio", "original"], "description": "Icon styling mode (default 'studio')." }
            }),
            &["iconId", "xMm", "yMm", "widthMm"],
        ),

        "draw_membrane" => obj_schema(
            json!({
                "nodeId": { "type": "string", "description": "Unique membrane node ID (e.g. 'membrane_1')." },
                "layerId": { "type": "string", "description": "Optional target layer ID." },
                "startXMm": { "type": "number", "description": "Start X in mm." },
                "startYMm": { "type": "number", "description": "Start Y in mm." },
                "endXMm": { "type": "number", "description": "End X in mm." },
                "endYMm": { "type": "number", "description": "End Y in mm." },
                "curveOffsetMm": { "type": "number", "description": "Optional perpendicular curve bow in mm (default 0)." },
                "closed": { "type": "boolean", "description": "Whether the bilayer forms a closed loop (default false)." },
                "thicknessMm": { "type": "number", "description": "Bilayer thickness in mm (0.5..12, default 4.0)." },
                "head": { "type": "string", "description": "Head color hex or slot1..slot6 (default 'slot2')." },
                "tail": { "type": "string", "description": "Tail color hex or slot1..slot6 (default 'slot1')." }
            }),
            &["startXMm", "startYMm", "endXMm", "endYMm"],
        ),

        "dock_receptor" => obj_schema(
            json!({
                "membraneId": { "type": "string", "description": "Existing membrane node ID." },
                "iconId": { "type": "string", "description": "Existing placed receptor node ID to dock into the membrane." },
                "t": { "type": "number", "minimum": 0, "maximum": 1, "description": "Normalized position along membrane spine (0.0..1.0)." },
                "gapMm": { "type": "number", "minimum": 0.1, "maximum": 20, "description": "Membrane cutout gap width in mm (default 4.0)." },
                "side": { "type": "string", "enum": ["left", "right"], "description": "Extracellular orientation side ('left' or 'right')." }
            }),
            &["membraneId", "iconId", "t"],
        ),

        "draw_shape" => obj_schema(
            json!({
                "nodeId": { "type": "string", "description": "Unique shape node ID." },
                "layerId": { "type": "string", "description": "Optional target layer ID." },
                "kind": { "type": "string", "enum": ["rect", "ellipse", "line"], "description": "Primitive shape kind." },
                "xMm": { "type": "number", "description": "Origin X in mm." },
                "yMm": { "type": "number", "description": "Origin Y in mm." },
                "widthMm": { "type": "number", "minimum": 0, "description": "Width in mm." },
                "heightMm": { "type": "number", "minimum": 0, "description": "Height in mm." },
                "radiusMm": { "type": "number", "minimum": 0, "description": "Corner radius in mm for rect (default 0)." },
                "fill": { "type": "string", "description": "Fill color (#RRGGBB, slot1..slot6, or 'none' for transparent)." },
                "stroke": { "type": "string", "description": "Stroke color (#RRGGBB, slot1..slot6, 'stroke', or 'none')." },
                "strokePt": { "type": "number", "minimum": 0.1, "description": "Stroke width in pt (default 1.0)." }
            }),
            &["kind", "xMm", "yMm", "widthMm", "heightMm"],
        ),

        "add_text_label" => obj_schema(
            json!({
                "nodeId": { "type": "string", "description": "Unique text label node ID." },
                "layerId": { "type": "string", "description": "Optional target layer ID." },
                "xMm": { "type": "number", "description": "Origin X in mm." },
                "yMm": { "type": "number", "description": "Origin Y in mm." },
                "text": { "type": "string", "description": "Label text (use \\n for explicit line breaks)." },
                "fontPt": { "type": "number", "minimum": 1, "description": "Font size in pt (>= 7 recommended, default 8)." },
                "align": { "type": "string", "enum": ["left", "center", "right"], "description": "Text alignment (default 'left')." },
                "bold": { "type": "boolean", "description": "Bold weight (default false)." },
                "italic": { "type": "boolean", "description": "Italic style (default false)." },
                "ink": { "type": "string", "description": "Text paint (#RRGGBB, slot1..slot6, or 'stroke', default 'stroke')." }
            }),
            &["xMm", "yMm", "text"],
        ),

        "connect_nodes" => obj_schema(
            json!({
                "nodeId": { "type": "string", "description": "Unique connector node ID." },
                "layerId": { "type": "string", "description": "Optional target layer ID." },
                "fromNodeId": { "type": "string", "description": "Source node ID." },
                "fromPort": { "type": "string", "description": "Source port (e.g. 'east', 'south', 'center'; default 'east')." },
                "toNodeId": { "type": "string", "description": "Target node ID." },
                "toPort": { "type": "string", "description": "Target port (e.g. 'west', 'north', 'center'; default 'west')." },
                "kind": { "type": "string", "enum": ["activation", "inhibition", "catalysis", "transport", "binding", "bidirectional"], "description": "SBGN connector semantic kind." },
                "route": { "type": "string", "enum": ["straight", "orthogonal", "curve"], "description": "Routing style (default 'straight')." },
                "stroke": { "type": "string", "description": "Stroke paint (default 'stroke')." },
                "strokePt": { "type": "number", "minimum": 0.1, "description": "Stroke width in pt (default 1.0)." }
            }),
            &["fromNodeId", "toNodeId", "kind"],
        ),

        "update_node" => obj_schema(
            json!({
                "nodeId": { "type": "string", "description": "Target existing node ID." },
                "property": { "type": "string", "enum": ["position", "rotationDeg", "scale", "opacity", "text", "fontPt", "visible"], "description": "Single property to update." },
                "xMm": { "type": "number", "description": "New X in mm when property='position'." },
                "yMm": { "type": "number", "description": "New Y in mm when property='position'." },
                "numberValue": { "type": "number", "description": "Numeric value for rotationDeg, scale, opacity, or fontPt." },
                "textValue": { "type": "string", "description": "Replacement text when property='text'." },
                "boolValue": { "type": "boolean", "description": "Boolean value when property='visible'." }
            }),
            &["nodeId", "property"],
        ),

        "delete_nodes" => obj_schema(
            json!({
                "nodeIds": { "type": "array", "items": { "type": "string" }, "minItems": 1, "description": "Node IDs to delete." },
                "cascade": { "type": "boolean", "description": "Also delete dependent connectors/children (default true)." }
            }),
            &["nodeIds"],
        ),

        "align_distribute" => obj_schema(
            json!({
                "nodeIds": { "type": "array", "items": { "type": "string" }, "minItems": 2, "description": "Sibling node IDs to align or distribute." },
                "action": { "type": "string", "enum": ["left", "center-x", "right", "top", "center-y", "bottom", "distribute-h", "distribute-v"], "description": "Alignment or distribution operation." }
            }),
            &["nodeIds", "action"],
        ),

        "apply_theme" => obj_schema(
            json!({
                "paletteId": { "type": "string", "enum": ["editorial", "classic", "nature-pastel", "cell-vibrant", "okabe-ito", "monochrome", "dark-presentation"], "description": "Registry color palette ID." }
            }),
            &["paletteId"],
        ),

        "run_reviewer_audit" => obj_schema(
            json!({
                "format": { "type": "string", "enum": ["svg", "pdf", "png", "tiff"], "description": "Target export format to audit (default 'pdf')." },
                "dpi": { "type": "integer", "minimum": 1, "maximum": 2400, "description": "DPI when format is 'png' or 'tiff' (default 300)." }
            }),
            &["format"],
        ),

        "apply_audit_fixes" => obj_schema(
            json!({
                "format": { "type": "string", "enum": ["svg", "pdf", "png", "tiff"], "description": "Target export format (default 'pdf')." },
                "dpi": { "type": "integer", "minimum": 1, "maximum": 2400, "description": "DPI for 'png' or 'tiff' (default 300)." },
                "fixIds": { "type": "array", "items": { "type": "string" }, "minItems": 1, "description": "Native fix IDs returned by run_reviewer_audit." }
            }),
            &["format", "fixIds"],
        ),

        "preflight_report" => obj_schema(
            json!({
                "preset": { "type": "string", "description": "Optional journal preset (e.g. 'nature-1col', 'nature-2col', 'cell-2col')." },
                "format": { "type": "string", "enum": ["svg", "pdf", "png", "tiff"], "description": "Optional target export format." },
                "dpi": { "type": "integer", "minimum": 1, "maximum": 2400, "description": "Optional DPI for raster formats." },
                "requireHandoffV2": { "type": "boolean", "description": "Require osi-handoff-v2 panel provenance (default false)." }
            }),
            &[],
        ),

        "render_preview_png" => obj_schema(
            json!({
                "maxDim": { "type": "integer", "minimum": 512, "maximum": 1024, "description": "Max pixel dimension (512..1024, default 768)." },
                "overlay": { "type": "string", "enum": ["none", "bounds", "audit_highlights", "grid"], "description": "Optional diagnostic overlay (default 'none')." }
            }),
            &[],
        ),

        "simulate_cvd_preview" => obj_schema(
            json!({
                "maxDim": { "type": "integer", "minimum": 512, "maximum": 1024, "description": "Max pixel dimension (512..1024, default 768)." },
                "mode": { "type": "string", "enum": ["protanopia", "deuteranopia", "tritanopia", "grayscale"], "description": "Color-vision deficiency simulation mode." }
            }),
            &["mode"],
        ),

        "configure_motion" => obj_schema(
            json!({
                "preset": { "type": "string", "enum": ["tweet-16x9", "social-square-1x1", "reel-9x16", "journal-abstract-16x9", "talk-slide-16x9"], "description": "Motion output aspect/fps preset." },
                "durationS": { "type": "number", "minimum": 1, "maximum": 120, "description": "Total timeline duration in seconds." },
                "seamlessLoop": { "type": "boolean", "description": "Loop cleanly from end to start (default true)." },
                "backdrop": { "type": "string", "enum": ["paper", "obsidian", "warm-desk"], "description": "Presentation backdrop (default 'paper')." },
                "citationTitle": { "type": "string", "description": "Optional paper title for lower-third credit." },
                "citationDoi": { "type": "string", "description": "Optional paper DOI." }
            }),
            &["preset", "durationS"],
        ),

        "add_motion_beat" => obj_schema(
            json!({
                "id": { "type": "string", "description": "Unique beat ID (e.g. 'beat_1')." },
                "title": { "type": "string", "maxLength": 80, "description": "Short narrative beat title." },
                "caption": { "type": "string", "maxLength": 180, "description": "On-screen beat caption." },
                "startS": { "type": "number", "minimum": 0, "maximum": 120, "description": "Beat start time in seconds." },
                "endS": { "type": "number", "minimum": 0.001, "maximum": 120, "description": "Beat end time in seconds." },
                "cameraX": { "type": "number", "description": "Optional camera center X in mm." },
                "cameraY": { "type": "number", "description": "Optional camera center Y in mm." },
                "cameraZoom": { "type": "number", "minimum": 1, "maximum": 8, "description": "Optional camera zoom (1.0..8.0)." },
                "spotlightNodeIds": { "type": "array", "items": { "type": "string" }, "description": "Optional node IDs to spotlight during this beat." },
                "spotlightDimOpacity": { "type": "number", "minimum": 0.1, "maximum": 1, "description": "Dim opacity for non-spotlight nodes (default 0.25)." }
            }),
            &["id", "title", "caption", "startS", "endS"],
        ),

        "animate_nodes" => obj_schema(
            json!({
                "nodeIds": { "type": "array", "items": { "type": "string" }, "minItems": 1, "description": "Target existing scene node IDs to animate." },
                "actionKind": { "type": "string", "enum": ["reveal", "fade_in", "fade_out", "move_to", "clip_reveal", "draw_connector", "scale_pop", "slide_in", "pulse_highlight", "focus_spotlight", "style_toggle", "caption_type", "camera_move"], "description": "Declarative motion action kind." },
                "startS": { "type": "number", "minimum": 0, "maximum": 120, "description": "Action start time in seconds." },
                "durationS": { "type": "number", "minimum": 0.001, "maximum": 120, "description": "Action duration in seconds." },
                "easing": { "type": "string", "enum": ["linear", "ease_out", "ease_in_out", "spring"], "description": "Easing curve (default 'ease_out')." },
                "staggerS": { "type": "number", "minimum": 0, "maximum": 30, "description": "Optional stagger between multiple nodeIds." },
                "dxMm": { "type": "number", "description": "Delta X in mm (for move_to or slide_in)." },
                "dyMm": { "type": "number", "description": "Delta Y in mm (for move_to or slide_in)." },
                "fromScale": { "type": "number", "description": "Starting scale (for scale_pop, default 0.5)." },
                "strength": { "type": "number", "description": "Highlight strength 0..1 (for pulse_highlight, default 0.6)." },
                "dimOpacity": { "type": "number", "description": "Dim opacity 0.1..1 (for focus_spotlight, default 0.25)." },
                "direction": { "type": "string", "enum": ["left_to_right", "right_to_left", "bottom_to_top", "top_to_bottom"], "description": "Direction for clip_reveal." }
            }),
            &["nodeIds", "actionKind", "startS", "durationS"],
        ),

        "clear_motion" => obj_schema(
            json!({
                "scope": { "type": "string", "enum": ["all", "tracks"], "description": "Clear 'all' motion or specific node 'tracks'." },
                "nodeIds": { "type": "array", "items": { "type": "string" }, "description": "Node IDs when scope='tracks'." }
            }),
            &["scope"],
        ),

        _ => flatten_generic_registry_schema(tool_name)?,
    };

    Some(flat)
}

/// Generic fallback flattener for any of the remaining 35 MCP tools:
/// inlines `#/$defs/*`, collapses nullable `anyOf`, and strips `documentId`/`rev`.
fn flatten_generic_registry_schema(tool_name: &str) -> Option<Value> {
    let raw = figsmith_cli::registry::input_schema(tool_name)?;
    let all_defs = figsmith_cli::registry::mcp_registry()
        .get("$defs")
        .and_then(Value::as_object);

    fn inline_value(v: &Value, defs: Option<&Map<String, Value>>, depth: usize) -> Value {
        if depth > 6 {
            return json!({ "type": "string" });
        }
        match v {
            Value::Object(m) => {
                if let Some(ref_str) = m.get("$ref").and_then(Value::as_str) {
                    if let Some(key) = ref_str.strip_prefix("#/$defs/") {
                        if let Some(target) = defs.and_then(|d| d.get(key)) {
                            return inline_value(target, defs, depth + 1);
                        }
                    }
                }
                if let Some(any_of) = m.get("anyOf").and_then(Value::as_array) {
                    let non_null: Vec<&Value> = any_of
                        .iter()
                        .filter(|s| s.get("type").and_then(Value::as_str) != Some("null"))
                        .collect();
                    if non_null.len() == 1 {
                        return inline_value(non_null[0], defs, depth + 1);
                    }
                }
                let mut out = Map::new();
                for (k, val) in m {
                    if k == "$schema" || k == "$defs" {
                        continue;
                    }
                    out.insert(k.clone(), inline_value(val, defs, depth + 1));
                }
                Value::Object(out)
            }
            Value::Array(arr) => Value::Array(
                arr.iter()
                    .map(|item| inline_value(item, defs, depth + 1))
                    .collect(),
            ),
            other => other.clone(),
        }
    }

    let mut inlined = inline_value(&Value::Object(raw), all_defs, 0);
    if let Some(obj) = inlined.as_object_mut() {
        if let Some(props) = obj.get_mut("properties").and_then(Value::as_object_mut) {
            props.remove("documentId");
            props.remove("rev");
        }
        if let Some(req) = obj.get_mut("required").and_then(Value::as_array_mut) {
            req.retain(|v| !matches!(v.as_str(), Some("documentId" | "rev")));
        }
    }
    Some(inlined)
}

/// Build the OpenAI/Ollama-compatible `tools` array for a micro-profile (7–8 flat tools).
pub fn build_profile_tool_definitions(profile: MicroProfile) -> Vec<Value> {
    profile
        .tools()
        .iter()
        .filter_map(|&name| {
            let params = flatten_tool_schema(name)?;
            let desc = figsmith_cli::registry::description(name);
            Some(json!({
                "type": "function",
                "function": {
                    "name": name,
                    "description": desc,
                    "parameters": params
                }
            }))
        })
        .collect()
}

/// Rough token estimate (`bytes / 4`) for verifying micro-profile schema compactness.
pub fn estimate_tool_definitions_tokens(tools: &[Value]) -> usize {
    let serialized = serde_json::to_string(tools).unwrap_or_default();
    serialized.len().div_ceil(4)
}

fn tool_requires_doc_rev(tool_name: &str) -> (bool, bool) {
    let Some(props) = figsmith_cli::registry::mcp_registry()["inputs"]
        .get(tool_name)
        .and_then(|s| s.get("properties"))
        .and_then(Value::as_object)
    else {
        return (false, false);
    };
    (props.contains_key("documentId"), props.contains_key("rev"))
}

fn as_f64(obj: &Map<String, Value>, key: &str) -> Option<f64> {
    obj.get(key).and_then(Value::as_f64)
}

fn as_str<'a>(obj: &'a Map<String, Value>, key: &str) -> Option<&'a str> {
    obj.get(key).and_then(Value::as_str)
}

fn as_bool(obj: &Map<String, Value>, key: &str) -> Option<bool> {
    obj.get(key).and_then(Value::as_bool)
}

fn default_layer(ctx: &LocalDocumentContext) -> String {
    ctx.default_layer_id
        .as_deref()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .unwrap_or("layer_main")
        .to_string()
}

fn extract_origin_mm(obj: &Map<String, Value>) -> Option<Value> {
    if let Some(arr) = obj.get("originMm").and_then(Value::as_array) {
        if arr.len() == 2 {
            return Some(Value::Array(arr.clone()));
        }
    }
    if let (Some(x), Some(y)) = (as_f64(obj, "xMm"), as_f64(obj, "yMm")) {
        return Some(json!([x, y]));
    }
    if let (Some(x), Some(y)) = (as_f64(obj, "x"), as_f64(obj, "y")) {
        return Some(json!([x, y]));
    }
    None
}

fn normalize_optional_paint(v: Option<&Value>) -> Value {
    match v {
        None | Some(Value::Null) => Value::Null,
        Some(Value::String(s)) => {
            let trimmed = s.trim();
            if trimmed.is_empty()
                || trimmed.eq_ignore_ascii_case("none")
                || trimmed.eq_ignore_ascii_case("transparent")
                || trimmed.eq_ignore_ascii_case("null")
            {
                Value::Null
            } else {
                Value::String(trimmed.to_string())
            }
        }
        Some(other) => other.clone(),
    }
}

fn build_canonical_target(obj: &Map<String, Value>) -> Value {
    if let Some(t) = obj.get("target") {
        if t.is_object() {
            return t.clone();
        }
    }
    let fmt = as_str(obj, "format")
        .unwrap_or("pdf")
        .trim()
        .to_ascii_lowercase();
    match fmt.as_str() {
        "png" | "tiff" => {
            let dpi = obj
                .get("dpi")
                .and_then(Value::as_i64)
                .unwrap_or(300)
                .clamp(1, 2400);
            json!({ "format": fmt, "dpi": dpi })
        }
        "svg" | "pdf" => json!({ "format": fmt, "dpi": Value::Null }),
        other => json!({ "format": other, "dpi": Value::Null }),
    }
}

/// Expand flat macro arguments produced by a local 7B–32B LLM into exact canonical FigSmith MCP
/// arguments, injecting the authoritative live `(documentId, rev)` from `ctx` on EVERY call.
///
/// Also accepts already-canonical MCP arguments cleanly (pass-through with authoritative
/// `documentId`/`rev` override so stale revisions are never sent).
pub fn expand_flat_tool_args(
    tool_name: &str,
    raw_args: &Value,
    ctx: &LocalDocumentContext,
    call_seq: usize,
) -> Result<Value, DesktopError> {
    let input = match raw_args {
        Value::Object(m) => m.clone(),
        Value::Null => Map::new(),
        _ => {
            return Err(DesktopError::BadRequest(format!(
                "Tool '{tool_name}' arguments must be a JSON object"
            )));
        }
    };

    let mut out = Map::new();
    let auto_node_id = |prefix: &str| format!("{prefix}_{call_seq}");

    match tool_name {
        "get_scene_summary"
        | "list_journal_presets"
        | "list_motion_presets"
        | "validate_motion"
        | "generate_attribution_credit" => {}

        "search_icons" => {
            if let Some(q) = input.get("query") {
                out.insert("query".into(), q.clone());
            }
            out.insert(
                "zeroOnly".into(),
                Value::Bool(as_bool(&input, "zeroOnly").unwrap_or(false)),
            );
            let limit = input
                .get("limit")
                .and_then(Value::as_i64)
                .unwrap_or(8)
                .clamp(1, 50);
            out.insert("limit".into(), json!(limit));
        }

        "place_icon" => {
            out.insert(
                "nodeId".into(),
                Value::String(
                    as_str(&input, "nodeId")
                        .map(str::to_string)
                        .unwrap_or_else(|| auto_node_id("icon")),
                ),
            );
            out.insert(
                "layerId".into(),
                Value::String(
                    as_str(&input, "layerId")
                        .map(str::to_string)
                        .unwrap_or_else(|| default_layer(ctx)),
                ),
            );
            if let Some(origin) = extract_origin_mm(&input) {
                out.insert("originMm".into(), origin);
            }
            if let Some(icon_id) = input.get("iconId") {
                out.insert("iconId".into(), icon_id.clone());
            }
            if let Some(w) = input.get("widthMm") {
                out.insert("widthMm".into(), w.clone());
            }
            out.insert(
                "style".into(),
                Value::String(as_str(&input, "style").unwrap_or("studio").to_string()),
            );
        }

        "draw_membrane" => {
            out.insert(
                "nodeId".into(),
                Value::String(
                    as_str(&input, "nodeId")
                        .map(str::to_string)
                        .unwrap_or_else(|| auto_node_id("membrane")),
                ),
            );
            out.insert(
                "layerId".into(),
                Value::String(
                    as_str(&input, "layerId")
                        .map(str::to_string)
                        .unwrap_or_else(|| default_layer(ctx)),
                ),
            );
            if let Some(spine) = input.get("spine") {
                out.insert(
                    "originMm".into(),
                    extract_origin_mm(&input).unwrap_or_else(|| json!([0.0, 0.0])),
                );
                out.insert("spine".into(), spine.clone());
            } else if let (Some(sx), Some(sy), Some(ex), Some(ey)) = (
                as_f64(&input, "startXMm"),
                as_f64(&input, "startYMm"),
                as_f64(&input, "endXMm"),
                as_f64(&input, "endYMm"),
            ) {
                let bow = as_f64(&input, "curveOffsetMm").unwrap_or(0.0);
                let dx = ex - sx;
                let dy = ey - sy;
                let len = (dx * dx + dy * dy).sqrt().max(1e-6);
                let nx = -dy / len * bow;
                let ny = dx / len * bow;
                let c1 = [sx + dx / 3.0 + nx, sy + dy / 3.0 + ny];
                let c2 = [sx + 2.0 * dx / 3.0 + nx, sy + 2.0 * dy / 3.0 + ny];
                let closed = as_bool(&input, "closed").unwrap_or(false);
                out.insert(
                    "originMm".into(),
                    extract_origin_mm(&input).unwrap_or_else(|| json!([0.0, 0.0])),
                );
                out.insert(
                    "spine".into(),
                    json!({
                        "start": [sx, sy],
                        "segments": [{
                            "c1": c1,
                            "c2": c2,
                            "end": [ex, ey]
                        }],
                        "closed": closed
                    }),
                );
            }
            out.insert(
                "thicknessMm".into(),
                json!(as_f64(&input, "thicknessMm").unwrap_or(4.0)),
            );
            out.insert(
                "headRadiusMm".into(),
                json!(as_f64(&input, "headRadiusMm").unwrap_or(0.7)),
            );
            out.insert(
                "spacingMm".into(),
                json!(as_f64(&input, "spacingMm").unwrap_or(1.6)),
            );
            out.insert(
                "head".into(),
                Value::String(as_str(&input, "head").unwrap_or("slot2").to_string()),
            );
            out.insert(
                "tail".into(),
                Value::String(as_str(&input, "tail").unwrap_or("slot1").to_string()),
            );
        }

        "dock_receptor" => {
            if let Some(m) = input.get("membraneId") {
                out.insert("membraneId".into(), m.clone());
            }
            if let Some(icon) = input.get("iconId") {
                out.insert("iconId".into(), icon.clone());
            }
            out.insert("t".into(), json!(as_f64(&input, "t").unwrap_or(0.5)));
            out.insert("gapMm".into(), json!(as_f64(&input, "gapMm").unwrap_or(4.0)));
            out.insert(
                "side".into(),
                Value::String(as_str(&input, "side").unwrap_or("left").to_string()),
            );
        }

        "draw_shape" => {
            out.insert(
                "nodeId".into(),
                Value::String(
                    as_str(&input, "nodeId")
                        .map(str::to_string)
                        .unwrap_or_else(|| auto_node_id("shape")),
                ),
            );
            out.insert(
                "layerId".into(),
                Value::String(
                    as_str(&input, "layerId")
                        .map(str::to_string)
                        .unwrap_or_else(|| default_layer(ctx)),
                ),
            );
            if let Some(origin) = extract_origin_mm(&input) {
                out.insert("originMm".into(), origin);
            }
            for k in ["widthMm", "heightMm", "kind"] {
                if let Some(v) = input.get(k) {
                    out.insert(k.into(), v.clone());
                }
            }
            out.insert(
                "radiusMm".into(),
                json!(as_f64(&input, "radiusMm").unwrap_or(0.0)),
            );
            out.insert("fill".into(), normalize_optional_paint(input.get("fill")));
            let stroke_val = if input.contains_key("stroke") {
                normalize_optional_paint(input.get("stroke"))
            } else {
                Value::String("stroke".to_string())
            };
            out.insert("stroke".into(), stroke_val);
            out.insert(
                "strokePt".into(),
                json!(as_f64(&input, "strokePt").unwrap_or(1.0)),
            );
        }

        "add_text_label" => {
            out.insert(
                "nodeId".into(),
                Value::String(
                    as_str(&input, "nodeId")
                        .map(str::to_string)
                        .unwrap_or_else(|| auto_node_id("label")),
                ),
            );
            out.insert(
                "layerId".into(),
                Value::String(
                    as_str(&input, "layerId")
                        .map(str::to_string)
                        .unwrap_or_else(|| default_layer(ctx)),
                ),
            );
            if let Some(origin) = extract_origin_mm(&input) {
                out.insert("originMm".into(), origin);
            }
            if let Some(runs) = input.get("runs") {
                out.insert("runs".into(), runs.clone());
            } else if let Some(text) = as_str(&input, "text") {
                out.insert(
                    "runs".into(),
                    json!([{
                        "text": text,
                        "bold": as_bool(&input, "bold").unwrap_or(false),
                        "italic": as_bool(&input, "italic").unwrap_or(false),
                        "baseline": as_str(&input, "baseline").unwrap_or("normal"),
                        "ink": as_str(&input, "ink").unwrap_or("stroke")
                    }]),
                );
            }
            out.insert("fontPt".into(), json!(as_f64(&input, "fontPt").unwrap_or(8.0)));
            out.insert(
                "align".into(),
                Value::String(as_str(&input, "align").unwrap_or("left").to_string()),
            );
        }

        "connect_nodes" => {
            out.insert(
                "nodeId".into(),
                Value::String(
                    as_str(&input, "nodeId")
                        .map(str::to_string)
                        .unwrap_or_else(|| auto_node_id("conn")),
                ),
            );
            out.insert(
                "layerId".into(),
                Value::String(
                    as_str(&input, "layerId")
                        .map(str::to_string)
                        .unwrap_or_else(|| default_layer(ctx)),
                ),
            );
            if let Some(from) = input.get("from") {
                out.insert("from".into(), from.clone());
            } else if let Some(from_id) = as_str(&input, "fromNodeId") {
                out.insert(
                    "from".into(),
                    json!({
                        "nodeId": from_id,
                        "port": as_str(&input, "fromPort").unwrap_or("east")
                    }),
                );
            }
            if let Some(to) = input.get("to") {
                out.insert("to".into(), to.clone());
            } else if let Some(to_id) = as_str(&input, "toNodeId") {
                out.insert(
                    "to".into(),
                    json!({
                        "nodeId": to_id,
                        "port": as_str(&input, "toPort").unwrap_or("west")
                    }),
                );
            }
            if let Some(kind) = input.get("kind") {
                out.insert("kind".into(), kind.clone());
            }
            out.insert(
                "route".into(),
                Value::String(as_str(&input, "route").unwrap_or("straight").to_string()),
            );
            out.insert(
                "stroke".into(),
                Value::String(as_str(&input, "stroke").unwrap_or("stroke").to_string()),
            );
            out.insert(
                "strokePt".into(),
                json!(as_f64(&input, "strokePt").unwrap_or(1.0)),
            );
        }

        "update_node" => {
            if let Some(nid) = input.get("nodeId") {
                out.insert("nodeId".into(), nid.clone());
            }
            if let Some(change) = input.get("change") {
                out.insert("change".into(), change.clone());
            } else {
                let change = match as_str(&input, "property") {
                    Some("position") | Some("originMm") => {
                        let origin = extract_origin_mm(&input).ok_or_else(|| {
                            DesktopError::BadRequest(
                                "update_node with property='position' requires xMm and yMm"
                                    .to_string(),
                            )
                        })?;
                        json!({ "originMm": origin })
                    }
                    Some("rotationDeg") => {
                        let v = as_f64(&input, "numberValue")
                            .or_else(|| as_f64(&input, "rotationDeg"))
                            .ok_or_else(|| {
                                DesktopError::BadRequest(
                                    "update_node rotationDeg requires numberValue".to_string(),
                                )
                            })?;
                        json!({ "rotationDeg": v })
                    }
                    Some("scale") => {
                        let v = as_f64(&input, "numberValue")
                            .or_else(|| as_f64(&input, "scale"))
                            .ok_or_else(|| {
                                DesktopError::BadRequest(
                                    "update_node scale requires numberValue".to_string(),
                                )
                            })?;
                        json!({ "scale": v })
                    }
                    Some("opacity") => {
                        let v = as_f64(&input, "numberValue")
                            .or_else(|| as_f64(&input, "opacity"))
                            .ok_or_else(|| {
                                DesktopError::BadRequest(
                                    "update_node opacity requires numberValue".to_string(),
                                )
                            })?;
                        json!({ "opacity": v })
                    }
                    Some("fontPt") => {
                        let v = as_f64(&input, "numberValue")
                            .or_else(|| as_f64(&input, "fontPt"))
                            .ok_or_else(|| {
                                DesktopError::BadRequest(
                                    "update_node fontPt requires numberValue".to_string(),
                                )
                            })?;
                        json!({ "fontPt": v })
                    }
                    Some("visible") => {
                        let b = as_bool(&input, "boolValue")
                            .or_else(|| as_bool(&input, "visible"))
                            .ok_or_else(|| {
                                DesktopError::BadRequest(
                                    "update_node visible requires boolValue".to_string(),
                                )
                            })?;
                        json!({ "visible": b })
                    }
                    Some("text") | Some("runs") => {
                        let txt = as_str(&input, "textValue")
                            .or_else(|| as_str(&input, "text"))
                            .ok_or_else(|| {
                                DesktopError::BadRequest(
                                    "update_node text requires textValue".to_string(),
                                )
                            })?;
                        json!({
                            "runs": [{
                                "text": txt,
                                "bold": as_bool(&input, "bold").unwrap_or(false),
                                "italic": as_bool(&input, "italic").unwrap_or(false),
                                "baseline": "normal",
                                "ink": as_str(&input, "ink").unwrap_or("stroke")
                            }]
                        })
                    }
                    Some(other) => {
                        let suggestions = compute_did_you_mean(
                            other,
                            [
                                "position",
                                "rotationDeg",
                                "scale",
                                "opacity",
                                "text",
                                "fontPt",
                                "visible",
                            ],
                            3,
                            3,
                        );
                        return Err(DesktopError::BadRequest(format!(
                            "Unknown update_node property '{other}'. didYouMean={suggestions:?}"
                        )));
                    }
                    None => {
                        // Support direct flat shorthand without `property` discriminator.
                        if let Some(origin) = extract_origin_mm(&input) {
                            json!({ "originMm": origin })
                        } else if let Some(v) = as_f64(&input, "rotationDeg") {
                            json!({ "rotationDeg": v })
                        } else if let Some(v) = as_f64(&input, "scale") {
                            json!({ "scale": v })
                        } else if let Some(v) = as_f64(&input, "opacity") {
                            json!({ "opacity": v })
                        } else if let Some(v) = as_f64(&input, "fontPt") {
                            json!({ "fontPt": v })
                        } else if let Some(b) = as_bool(&input, "visible") {
                            json!({ "visible": b })
                        } else if let Some(txt) = as_str(&input, "text") {
                            json!({
                                "runs": [{
                                    "text": txt,
                                    "bold": false,
                                    "italic": false,
                                    "baseline": "normal",
                                    "ink": "stroke"
                                }]
                            })
                        } else {
                            return Err(DesktopError::BadRequest(
                                "update_node requires 'property' (or 'change')".to_string(),
                            ));
                        }
                    }
                };
                out.insert("change".into(), change);
            }
        }

        "delete_nodes" => {
            if let Some(ids) = input.get("nodeIds") {
                out.insert("nodeIds".into(), ids.clone());
            }
            out.insert(
                "cascade".into(),
                Value::Bool(as_bool(&input, "cascade").unwrap_or(true)),
            );
        }

        "align_distribute" => {
            for k in ["nodeIds", "action"] {
                if let Some(v) = input.get(k) {
                    out.insert(k.into(), v.clone());
                }
            }
        }

        "apply_theme" => {
            if let Some(v) = input.get("paletteId") {
                out.insert("paletteId".into(), v.clone());
            }
        }

        "run_reviewer_audit" => {
            out.insert("target".into(), build_canonical_target(&input));
        }

        "apply_audit_fixes" => {
            out.insert("target".into(), build_canonical_target(&input));
            if let Some(v) = input.get("fixIds") {
                out.insert("fixIds".into(), v.clone());
            }
        }

        "preflight_report" => {
            // R13 MAJOR-2: never forward `outFile` from local model tool loops so untrusted or
            // prompt-injected local models cannot overwrite arbitrary files in `~/.figsmith/workspace/`.
            if input.get("outFile").is_some_and(|v| !v.is_null()) {
                return Err(DesktopError::Forbidden(
                    "preflight_report.outFile is blocked in local agent runs to prevent arbitrary file overwrites"
                        .to_string(),
                ));
            }
            if let Some(p) = input.get("preset") {
                out.insert("preset".into(), p.clone());
            }
            if input.contains_key("target") || input.contains_key("format") {
                out.insert("target".into(), build_canonical_target(&input));
            }
            if let Some(req) = as_bool(&input, "requireHandoffV2") {
                out.insert("requireHandoffV2".into(), Value::Bool(req));
            }
        }

        "render_preview_png" => {
            let max_dim = input
                .get("maxDim")
                .and_then(Value::as_i64)
                .unwrap_or(768)
                .clamp(512, 1024);
            out.insert("maxDim".into(), json!(max_dim));
            out.insert(
                "overlay".into(),
                Value::String(as_str(&input, "overlay").unwrap_or("none").to_string()),
            );
        }

        "simulate_cvd_preview" => {
            let max_dim = input
                .get("maxDim")
                .and_then(Value::as_i64)
                .unwrap_or(768)
                .clamp(512, 1024);
            out.insert("maxDim".into(), json!(max_dim));
            if let Some(mode) = input.get("mode") {
                out.insert("mode".into(), mode.clone());
            }
        }

        "configure_motion" => {
            if let Some(p) = input.get("preset") {
                out.insert("preset".into(), p.clone());
            }
            if let Some(d) = input.get("durationS") {
                out.insert("durationS".into(), d.clone());
            }
            out.insert(
                "seamlessLoop".into(),
                Value::Bool(as_bool(&input, "seamlessLoop").unwrap_or(true)),
            );
            out.insert(
                "backdrop".into(),
                Value::String(as_str(&input, "backdrop").unwrap_or("paper").to_string()),
            );
            if let Some(cit) = input.get("citation") {
                out.insert("citation".into(), cit.clone());
            } else {
                let title = as_str(&input, "citationTitle")
                    .map(str::trim)
                    .filter(|s| !s.is_empty());
                let doi = as_str(&input, "citationDoi")
                    .map(str::trim)
                    .filter(|s| !s.is_empty());
                if title.is_some() || doi.is_some() {
                    out.insert(
                        "citation".into(),
                        json!({
                            "title": title,
                            "doi": doi
                        }),
                    );
                } else {
                    out.insert("citation".into(), Value::Null);
                }
            }
        }

        "add_motion_beat" => {
            if let Some(beat) = input.get("beat") {
                out.insert("beat".into(), beat.clone());
            } else {
                let camera = if let (Some(cx), Some(cy), Some(cz)) = (
                    as_f64(&input, "cameraX"),
                    as_f64(&input, "cameraY"),
                    as_f64(&input, "cameraZoom"),
                ) {
                    json!([cx, cy, cz])
                } else {
                    Value::Null
                };
                let spotlight = if let Some(ids) =
                    input.get("spotlightNodeIds").and_then(Value::as_array)
                {
                    if ids.is_empty() {
                        Value::Null
                    } else {
                        json!({
                            "nodeIds": ids,
                            "dimOpacity": as_f64(&input, "spotlightDimOpacity").unwrap_or(0.25)
                        })
                    }
                } else {
                    Value::Null
                };
                out.insert(
                    "beat".into(),
                    json!({
                        "id": as_str(&input, "id").map(str::to_string).unwrap_or_else(|| auto_node_id("beat")),
                        "title": as_str(&input, "title").unwrap_or("Beat"),
                        "caption": as_str(&input, "caption").unwrap_or(""),
                        "startS": as_f64(&input, "startS").unwrap_or(0.0),
                        "endS": as_f64(&input, "endS").unwrap_or(2.0),
                        "camera": camera,
                        "spotlight": spotlight
                    }),
                );
            }
        }

        "animate_nodes" => {
            if let Some(tracks) = input.get("tracks") {
                out.insert("tracks".into(), tracks.clone());
                if let Some(stagger) = input.get("staggerS") {
                    out.insert("staggerS".into(), stagger.clone());
                }
            } else {
                let target_ids: Vec<String> = if let Some(arr) =
                    input.get("nodeIds").and_then(Value::as_array)
                {
                    arr.iter()
                        .filter_map(Value::as_str)
                        .map(str::to_string)
                        .collect()
                } else if let Some(single) = as_str(&input, "nodeId") {
                    vec![single.to_string()]
                } else {
                    Vec::new()
                };

                let kind = as_str(&input, "actionKind")
                    .or_else(|| as_str(&input, "kind"))
                    .unwrap_or("fade_in");
                let start_s = as_f64(&input, "startS").unwrap_or(0.0);
                let duration_s = as_f64(&input, "durationS").unwrap_or(1.0);
                let easing = as_str(&input, "easing").unwrap_or("ease_out");

                let mut action = Map::new();
                action.insert("kind".into(), Value::String(kind.to_string()));
                action.insert("startS".into(), json!(start_s));
                action.insert("durationS".into(), json!(duration_s));
                action.insert("easing".into(), Value::String(easing.to_string()));

                match kind {
                    "move_to" => {
                        action.insert("dxMm".into(), json!(as_f64(&input, "dxMm").unwrap_or(0.0)));
                        action.insert("dyMm".into(), json!(as_f64(&input, "dyMm").unwrap_or(0.0)));
                    }
                    "scale_pop" => {
                        action.insert(
                            "fromScale".into(),
                            json!(as_f64(&input, "fromScale").unwrap_or(0.5)),
                        );
                    }
                    "slide_in" => {
                        let ox = as_f64(&input, "dxMm")
                            .or_else(|| as_f64(&input, "offsetXMm"))
                            .unwrap_or(-10.0);
                        let oy = as_f64(&input, "dyMm")
                            .or_else(|| as_f64(&input, "offsetYMm"))
                            .unwrap_or(0.0);
                        action.insert("offsetMm".into(), json!([ox, oy]));
                    }
                    "pulse_highlight" => {
                        action.insert(
                            "strength".into(),
                            json!(as_f64(&input, "strength").unwrap_or(0.6)),
                        );
                    }
                    "focus_spotlight" => {
                        action.insert(
                            "dimOpacity".into(),
                            json!(as_f64(&input, "dimOpacity").unwrap_or(0.25)),
                        );
                    }
                    "clip_reveal" => {
                        if let Some(dir) = as_str(&input, "direction") {
                            action.insert("direction".into(), Value::String(dir.to_string()));
                        }
                    }
                    "style_toggle" => {
                        action.insert(
                            "to".into(),
                            Value::String(
                                as_str(&input, "toStyle")
                                    .or_else(|| as_str(&input, "to"))
                                    .unwrap_or("studio")
                                    .to_string(),
                            ),
                        );
                    }
                    "caption_type" => {
                        action.insert(
                            "beatId".into(),
                            Value::String(as_str(&input, "beatId").unwrap_or("beat_1").to_string()),
                        );
                    }
                    "camera_move" => {
                        let cx = as_f64(&input, "cameraX").unwrap_or(0.0);
                        let cy = as_f64(&input, "cameraY").unwrap_or(0.0);
                        let cz = as_f64(&input, "cameraZoom").unwrap_or(1.5);
                        action.insert("camera".into(), json!([cx, cy, cz]));
                    }
                    _ => {}
                }

                let mut track = Map::new();
                if target_ids.len() == 1 {
                    track.insert("nodeId".into(), Value::String(target_ids[0].clone()));
                } else if !target_ids.is_empty() {
                    track.insert("targets".into(), json!(target_ids));
                }
                if let Some(stagger) = as_f64(&input, "staggerS") {
                    track.insert("staggerS".into(), json!(stagger));
                }
                track.insert("actions".into(), Value::Array(vec![Value::Object(action)]));
                out.insert("tracks".into(), Value::Array(vec![Value::Object(track)]));
            }
        }

        "clear_motion" => {
            let scope = as_str(&input, "scope").unwrap_or("all");
            out.insert("scope".into(), Value::String(scope.to_string()));
            if scope == "tracks" {
                let ids = input
                    .get("nodeIds")
                    .and_then(Value::as_array)
                    .filter(|a| !a.is_empty())
                    .cloned()
                    .map(Value::Array)
                    .unwrap_or(Value::Null);
                out.insert("nodeIds".into(), ids);
            } else {
                out.insert("nodeIds".into(), Value::Null);
            }
        }

        _ => {
            out = input;
        }
    }

    // Authoritatively inject live `documentId` and `rev` for every tool whose schema declares them,
    // overwriting any hallucinated/stale value from the local LLM so REVISION_CONFLICT cannot occur.
    let (has_doc_id, has_rev) = tool_requires_doc_rev(tool_name);
    if has_doc_id && !ctx.document_id.is_empty() {
        out.insert("documentId".into(), Value::String(ctx.document_id.clone()));
    }
    if has_rev {
        out.insert("rev".into(), json!(ctx.rev));
    }

    Ok(Value::Object(out))
}

/// Enrich a failed tool call payload with Levenshtein `did_you_mean` repair hints for hallucinated
/// node IDs or icon IDs whenever the executor reports an error.
fn enrich_tool_failure_hints(
    args: &Value,
    err_msg: &str,
    ctx: &LocalDocumentContext,
) -> Option<Value> {
    let mut hints = Map::new();
    let lower_err = err_msg.to_ascii_lowercase();

    let node_candidates: Vec<&str> = ctx.known_node_ids.iter().map(String::as_str).collect();
    let icon_candidates: Vec<&str> = ctx.known_icon_ids.iter().map(String::as_str).collect();

    if let Some(obj) = args.as_object() {
        if !icon_candidates.is_empty()
            && (lower_err.contains("icon") || obj.contains_key("iconId"))
        {
            if let Some(bad_icon) = obj.get("iconId").and_then(Value::as_str) {
                if !icon_candidates.contains(&bad_icon) {
                    let sugg = compute_did_you_mean(bad_icon, icon_candidates.iter().copied(), 4, 3);
                    if !sugg.is_empty() {
                        hints.insert("iconIdDidYouMean".into(), json!(sugg));
                    }
                }
            }
        }

        if !node_candidates.is_empty() {
            let mut queried_node_ids: BTreeSet<&str> = BTreeSet::new();
            for k in ["nodeId", "membraneId"] {
                if let Some(s) = obj.get(k).and_then(Value::as_str) {
                    queried_node_ids.insert(s);
                }
            }
            for ep in ["from", "to"] {
                if let Some(s) = obj
                    .get(ep)
                    .and_then(|v| v.get("nodeId"))
                    .and_then(Value::as_str)
                {
                    queried_node_ids.insert(s);
                }
            }
            if let Some(arr) = obj.get("nodeIds").and_then(Value::as_array) {
                for item in arr.iter().filter_map(Value::as_str) {
                    queried_node_ids.insert(item);
                }
            }
            let mut node_hints = Map::new();
            for bad in queried_node_ids {
                if !node_candidates.contains(&bad) {
                    let sugg = compute_did_you_mean(bad, node_candidates.iter().copied(), 3, 3);
                    if !sugg.is_empty() {
                        node_hints.insert(bad.to_string(), json!(sugg));
                    }
                }
            }
            if !node_hints.is_empty() {
                hints.insert("nodeIdDidYouMean".into(), Value::Object(node_hints));
            }
        }
    }

    (!hints.is_empty()).then_some(Value::Object(hints))
}

// ============================================================================
// Pure-Rust Loopback HTTP/1.1 Streaming Client (RFC 9112 Chunked + SSE/NDJSON)
// ============================================================================

fn find_bytes(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || haystack.len() < needle.len() {
        return None;
    }
    haystack.windows(needle.len()).position(|w| w == needle)
}

/// Strictly parse an RFC 9112 §7.1 chunk-size token (`1*HEXDIG`, rejecting leading `+`/`-`).
fn parse_rfc9112_chunk_size(size_part: &[u8]) -> Option<usize> {
    let s = std::str::from_utf8(size_part)
        .ok()?
        .trim_matches(|c| c == ' ' || c == '\t');
    if s.is_empty() || !s.bytes().all(|b| b.is_ascii_hexdigit()) {
        return None;
    }
    usize::from_str_radix(s, 16).ok()
}

/// Decode RFC 9112 HTTP/1.1 `Transfer-Encoding: chunked` strictly at the byte layer before UTF-8
/// decoding, supporting chunk extensions and preserving multi-byte UTF-8 across chunk splits.
pub fn decode_http_chunked_bytes(body: &[u8]) -> Vec<u8> {
    let mut out = Vec::new();
    let mut rest = body;
    while !rest.is_empty() {
        let Some(crlf) = find_bytes(rest, b"\r\n") else {
            break;
        };
        let header_slice = &rest[..crlf];
        let size_part = match header_slice.iter().position(|&b| b == b';') {
            Some(semi) => &header_slice[..semi],
            None => header_slice,
        };
        let Some(size) = parse_rfc9112_chunk_size(size_part) else {
            return body.to_vec();
        };
        rest = &rest[crlf + 2..];
        if size == 0 {
            break;
        }
        if size > rest.len() {
            out.extend_from_slice(rest);
            break;
        }
        out.extend_from_slice(&rest[..size]);
        rest = &rest[size..];
        if rest.starts_with(b"\r\n") {
            rest = &rest[2..];
        }
    }
    out
}

/// Direct raw loopback TCP connection — intentionally bypasses all `HTTP_PROXY` / `HTTPS_PROXY` /
/// `ALL_PROXY` environment variables and DNS (`R13 MAJOR-1`, R-18).
fn connect_loopback(endpoint: &LoopbackEndpoint, timeout: Duration) -> Result<TcpStream, LocalHttpError> {
    let connect_budget = timeout.min(Duration::from_millis(CONNECT_TIMEOUT_MS));
    let mut last_err: Option<std::io::Error> = None;
    for sock in endpoint.socket_addrs() {
        // Defense-in-depth R-18 check right before socket syscall.
        if !sock.ip().is_loopback() {
            return Err(LocalHttpError::Other(DesktopError::PrivacyAirgapBlocked(
                "Refused non-loopback socket target".to_string(),
            )));
        }
        match TcpStream::connect_timeout(&sock, connect_budget) {
            Ok(stream) => return Ok(stream),
            Err(e) => last_err = Some(e),
        }
    }
    Err(LocalHttpError::DaemonUnreachable(format!(
        "Local server at {} unreachable: {}",
        endpoint.base_url,
        last_err
            .map(|e| e.to_string())
            .unwrap_or_else(|| "connection refused".to_string())
    )))
}

enum ChunkState {
    SizeLine,
    Data(usize),
    TrailerCrlf,
    Done,
}

struct ParsedHttpHeaders {
    status_code: u16,
    is_chunked: bool,
    content_length: Option<usize>,
    content_type: String,
}

fn parse_http_headers(header_bytes: &[u8]) -> Result<ParsedHttpHeaders, LocalHttpError> {
    let headers_str = String::from_utf8_lossy(header_bytes);
    let status_line = headers_str.lines().next().unwrap_or("");
    let status_code = status_line
        .split_whitespace()
        .nth(1)
        .and_then(|s| s.parse::<u16>().ok())
        .ok_or_else(|| {
            LocalHttpError::StreamError(format!(
                "Malformed HTTP status line from local server: '{status_line}'"
            ))
        })?;

    if (300..=399).contains(&status_code) {
        return Err(LocalHttpError::Other(DesktopError::PrivacyAirgapBlocked(
            format!(
                "Local loopback server attempted HTTP {status_code} redirect (blocked by R-18 air-gap)"
            ),
        )));
    }

    let mut is_chunked = false;
    let mut content_length = None;
    let mut content_type = String::new();
    for line in headers_str.lines().skip(1) {
        let lower = line.to_ascii_lowercase();
        if lower.starts_with("transfer-encoding:") && lower.contains("chunked") {
            is_chunked = true;
        } else if let Some(val) = lower.strip_prefix("content-length:") {
            content_length = val.trim().parse::<usize>().ok();
        } else if let Some(val) = lower.strip_prefix("content-type:") {
            content_type = val.trim().to_string();
        }
    }
    Ok(ParsedHttpHeaders {
        status_code,
        is_chunked,
        content_length,
        content_type,
    })
}

/// Perform a bounded loopback HTTP `GET` request (used for `/api/tags` and `/v1/models` probes).
fn loopback_http_get(
    endpoint: &LoopbackEndpoint,
    path: &str,
    timeout: Duration,
) -> Result<(u16, Vec<u8>), DesktopError> {
    let mut stream = connect_loopback(endpoint, timeout)?;
    let _ = stream.set_read_timeout(Some(Duration::from_millis(STREAM_POLL_READ_TIMEOUT_MS)));
    let _ = stream.set_write_timeout(Some(timeout.min(Duration::from_secs(5))));

    let req = format!(
        "GET {path} HTTP/1.1\r\nHost: {}\r\nAccept: application/json\r\nConnection: close\r\n\r\n",
        endpoint.host_header()
    );
    stream.write_all(req.as_bytes())?;
    stream.flush()?;

    let deadline = Instant::now() + timeout;
    let mut raw_buf: Vec<u8> = Vec::new();
    let mut tmp = [0u8; 4096];
    let mut total_wire_bytes: usize = 0;

    let hdr_end = loop {
        if Instant::now() >= deadline {
            return Err(DesktopError::ToolError(format!(
                "Timed out reading headers from {}{path}",
                endpoint.base_url
            )));
        }
        if let Some(pos) = find_bytes(&raw_buf, b"\r\n\r\n") {
            break pos;
        }
        if raw_buf.len() >= MAX_HTTP_HEADER_BYTES {
            return Err(DesktopError::ToolError(
                "Local HTTP response headers exceeded 16 KiB limit".to_string(),
            ));
        }
        match stream.read(&mut tmp) {
            Ok(0) => {
                return Err(DesktopError::ToolError(
                    "Local server closed connection before HTTP headers completed".to_string(),
                ));
            }
            Ok(n) => {
                total_wire_bytes = total_wire_bytes.saturating_add(n);
                if total_wire_bytes > MAX_WIRE_BYTES {
                    return Err(DesktopError::ToolError(
                        "Local HTTP response exceeded total wire byte limit".to_string(),
                    ));
                }
                raw_buf.extend_from_slice(&tmp[..n]);
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut
                    || e.kind() == std::io::ErrorKind::Interrupted =>
            {
                continue;
            }
            Err(e) => return Err(DesktopError::Io(e)),
        }
    };

    let parsed = parse_http_headers(&raw_buf[..hdr_end])?;
    raw_buf.drain(..hdr_end + 4);

    if parsed
        .content_length
        .is_some_and(|cl| cl > MAX_GET_BODY_BYTES)
    {
        return Err(DesktopError::ToolError(format!(
            "Local HTTP GET response body exceeded {MAX_GET_BODY_BYTES} byte limit"
        )));
    }

    let mut body = Vec::new();
    let mut chunk_state = ChunkState::SizeLine;
    let mut total_body_bytes = 0usize;
    let mut eof = false;

    loop {
        if parsed.is_chunked {
            loop {
                match chunk_state {
                    ChunkState::SizeLine => {
                        let Some(crlf) = find_bytes(&raw_buf, b"\r\n") else {
                            if raw_buf.len() > MAX_CHUNK_HEADER_BYTES {
                                return Err(DesktopError::ToolError(format!(
                                    "Local HTTP chunk header exceeded {MAX_CHUNK_HEADER_BYTES} byte limit"
                                )));
                            }
                            break;
                        };
                        if crlf > MAX_CHUNK_HEADER_BYTES {
                            return Err(DesktopError::ToolError(format!(
                                "Local HTTP chunk header exceeded {MAX_CHUNK_HEADER_BYTES} byte limit"
                            )));
                        }
                        let hdr_part = &raw_buf[..crlf];
                        let size_part = match hdr_part.iter().position(|&b| b == b';') {
                            Some(semi) => &hdr_part[..semi],
                            None => hdr_part,
                        };
                        let sz = parse_rfc9112_chunk_size(size_part);
                        raw_buf.drain(..crlf + 2);
                        match sz {
                            Some(0) => {
                                chunk_state = ChunkState::Done;
                                break;
                            }
                            Some(n) => chunk_state = ChunkState::Data(n),
                            None => {
                                return Err(DesktopError::ToolError(
                                    "Malformed HTTP chunked encoding: invalid chunk size line"
                                        .to_string(),
                                ));
                            }
                        }
                    }
                    ChunkState::Data(rem) => {
                        if raw_buf.is_empty() {
                            break;
                        }
                        let take = rem.min(raw_buf.len());
                        if total_body_bytes.saturating_add(take) > MAX_GET_BODY_BYTES
                            || total_body_bytes.saturating_add(take) >= MAX_RESPONSE_BODY_BYTES
                        {
                            return Err(DesktopError::ToolError(format!(
                                "Local HTTP GET response body exceeded {MAX_GET_BODY_BYTES} byte limit"
                            )));
                        }
                        body.extend_from_slice(&raw_buf[..take]);
                        raw_buf.drain(..take);
                        total_body_bytes = total_body_bytes.saturating_add(take);
                        chunk_state = if take == rem {
                            ChunkState::TrailerCrlf
                        } else {
                            ChunkState::Data(rem - take)
                        };
                    }
                    ChunkState::TrailerCrlf => {
                        if raw_buf.len() < 2 {
                            break;
                        }
                        if &raw_buf[..2] != b"\r\n" {
                            return Err(DesktopError::ToolError(
                                "Malformed HTTP chunked encoding: missing CRLF trailer after chunk data"
                                    .to_string(),
                            ));
                        }
                        raw_buf.drain(..2);
                        chunk_state = ChunkState::SizeLine;
                    }
                    ChunkState::Done => break,
                }
            }
            if matches!(chunk_state, ChunkState::Done) {
                break;
            }
        } else if !raw_buf.is_empty() {
            let take = match parsed.content_length {
                Some(cl) => raw_buf.len().min(cl.saturating_sub(total_body_bytes)),
                None => raw_buf.len(),
            };
            if total_body_bytes.saturating_add(take) > MAX_GET_BODY_BYTES
                || total_body_bytes.saturating_add(take) >= MAX_RESPONSE_BODY_BYTES
            {
                return Err(DesktopError::ToolError(format!(
                    "Local HTTP GET response body exceeded {MAX_GET_BODY_BYTES} byte limit"
                )));
            }
            body.extend_from_slice(&raw_buf[..take]);
            raw_buf.drain(..take);
            total_body_bytes = total_body_bytes.saturating_add(take);
            if parsed
                .content_length
                .is_some_and(|cl| total_body_bytes >= cl)
            {
                break;
            }
        }
        if eof {
            if parsed.is_chunked && !matches!(chunk_state, ChunkState::Done) {
                return Err(DesktopError::ToolError(
                    "Malformed HTTP chunked encoding: unexpected EOF before chunk terminator"
                        .to_string(),
                ));
            }
            break;
        }
        if Instant::now() >= deadline {
            return Err(DesktopError::ToolError(format!(
                "Timed out reading response body from {}{path}",
                endpoint.base_url
            )));
        }
        match stream.read(&mut tmp) {
            Ok(0) => eof = true,
            Ok(n) => {
                total_wire_bytes = total_wire_bytes.saturating_add(n);
                if total_wire_bytes > MAX_WIRE_BYTES {
                    return Err(DesktopError::ToolError(
                        "Local HTTP response exceeded total wire byte limit".to_string(),
                    ));
                }
                raw_buf.extend_from_slice(&tmp[..n]);
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut
                    || e.kind() == std::io::ErrorKind::Interrupted =>
            {
                continue;
            }
            Err(e) => return Err(DesktopError::Io(e)),
        }
    }

    Ok((parsed.status_code, body))
}

/// Probe an Apple Silicon MLX (`mlx_lm.server`), `llama-server`, or LM Studio loopback endpoint
/// via `GET /v1/models`.
pub fn probe_openai_compat_models(
    endpoint: &LoopbackEndpoint,
    timeout: Duration,
) -> Result<Vec<String>, DesktopError> {
    let (status, body) = loopback_http_get(endpoint, "/v1/models", timeout)?;
    if status != 200 {
        return Err(DesktopError::ToolError(format!(
            "Local OpenAI-compatible server returned HTTP {status} on /v1/models"
        )));
    }
    let val: Value = serde_json::from_slice(&body)?;
    let mut models = Vec::new();
    if let Some(arr) = val.get("data").and_then(Value::as_array) {
        for item in arr {
            if let Some(id) = item
                .get("id")
                .and_then(Value::as_str)
                .map(str::trim)
                .filter(|s| !s.is_empty())
            {
                models.push(id.to_string());
            }
        }
    } else if let Some(arr) = val.get("models").and_then(Value::as_array) {
        for item in arr {
            if let Some(id) = item
                .get("id")
                .or_else(|| item.get("name"))
                .and_then(Value::as_str)
                .map(str::trim)
                .filter(|s| !s.is_empty())
            {
                models.push(id.to_string());
            }
        }
    }
    models.truncate(64);
    Ok(models)
}

/// Probe a loopback Ollama daemon via `GET /api/tags`.
pub fn probe_ollama_models(
    endpoint: &LoopbackEndpoint,
    timeout: Duration,
) -> Result<Vec<String>, DesktopError> {
    let (status, body) = loopback_http_get(endpoint, "/api/tags", timeout)?;
    if status != 200 {
        return Err(DesktopError::ToolError(format!(
            "Local Ollama returned HTTP {status} on /api/tags"
        )));
    }
    let val: Value = serde_json::from_slice(&body)?;
    let models = val
        .get("models")
        .and_then(Value::as_array)
        .map(|arr| {
            arr.iter()
                .filter_map(|m| m.get("name").and_then(Value::as_str))
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .take(64)
                .map(str::to_string)
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();
    Ok(models)
}

/// Probe default loopback endpoints (Ollama `:11434`, Apple Silicon `mlx_lm.server` `:8080`,
/// LM Studio `:1234`) without ever making a non-loopback connection.
pub fn probe_default_local_servers(timeout: Duration) -> Vec<DetectedLocalServer> {
    let specs = [
        (LocalBackendKind::OllamaChat, DEFAULT_OLLAMA_ENDPOINT),
        (LocalBackendKind::OpenAiCompatMlx, DEFAULT_MLX_ENDPOINT),
        (LocalBackendKind::OpenAiCompatMlx, DEFAULT_LM_STUDIO_ENDPOINT),
    ];
    let mut found = Vec::new();
    for (backend, url) in specs {
        let Ok(ep) = validate_loopback_endpoint(url) else {
            continue;
        };
        let res = match backend {
            LocalBackendKind::OllamaChat => probe_ollama_models(&ep, timeout),
            LocalBackendKind::OpenAiCompatMlx => probe_openai_compat_models(&ep, timeout),
        };
        if let Ok(models) = res {
            found.push(DetectedLocalServer {
                backend,
                endpoint: ep.base_url,
                models,
            });
        }
    }
    found
}

/// Parsed assistant turn returned from one streaming round to Ollama or OpenAI-compat MLX.
#[derive(Debug, Default)]
struct ModelTurnResponse {
    text: String,
    thinking: String,
    tool_calls: Vec<ParsedToolCall>,
    cancelled: bool,
    timed_out: bool,
}

#[derive(Debug, Clone)]
struct ParsedToolCall {
    id: String,
    name: String,
    arguments_raw: String,
    arguments_value: Option<Value>,
}

#[derive(Debug, Default)]
struct OpenAiToolCallAcc {
    id: String,
    name: String,
    arguments_buf: String,
    arguments_obj: Option<Value>,
}

fn push_bounded(target: &mut String, chunk: &str, max_bytes: usize) {
    if chunk.is_empty() || target.len() >= max_bytes {
        return;
    }
    let remaining = max_bytes - target.len();
    if chunk.len() <= remaining {
        target.push_str(chunk);
    } else {
        let mut end = remaining;
        while end > 0 && !chunk.is_char_boundary(end) {
            end -= 1;
        }
        target.push_str(&chunk[..end]);
    }
}

/// Stream a POST JSON request over loopback HTTP/1.1, delivering decoded payload lines (NDJSON or
/// SSE) to `on_line` strictly at the byte layer before UTF-8 decoding (RFC 9112 chunked safe).
#[allow(clippy::too_many_arguments)]
fn loopback_http_post_streaming<F>(
    endpoint: &LoopbackEndpoint,
    path: &str,
    body_json: &str,
    deadline: Instant,
    cancel: &AtomicBool,
    mut on_line: F,
) -> Result<(bool, bool, String), LocalHttpError>
where
    F: FnMut(&[u8]) -> Result<bool, LocalHttpError>,
{
    if cancel.load(Ordering::Acquire) {
        return Ok((true, false, String::new()));
    }
    let now = Instant::now();
    if now >= deadline {
        return Ok((false, true, String::new()));
    }

    let mut stream = connect_loopback(endpoint, deadline.saturating_duration_since(now))?;
    let _ = stream.set_read_timeout(Some(Duration::from_millis(STREAM_POLL_READ_TIMEOUT_MS)));
    let _ = stream.set_write_timeout(Some(Duration::from_secs(5)));

    let req = format!(
        "POST {path} HTTP/1.1\r\nHost: {}\r\nContent-Type: application/json\r\nAccept: text/event-stream, application/x-ndjson, application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        endpoint.host_header(),
        body_json.len(),
        body_json
    );
    stream.write_all(req.as_bytes()).map_err(|e| {
        LocalHttpError::DaemonUnreachable(format!(
            "Failed writing request to local server at {}: {e}",
            endpoint.base_url
        ))
    })?;
    stream.flush().map_err(|e| {
        LocalHttpError::DaemonUnreachable(format!(
            "Failed flushing request to local server at {}: {e}",
            endpoint.base_url
        ))
    })?;

    let mut raw_buf: Vec<u8> = Vec::new();
    let mut tmp = [0u8; 4096];
    let mut total_wire_bytes: usize = 0;

    // 1. Read HTTP response headers cleanly without dropping buffered bytes on TimedOut.
    let hdr_end = loop {
        if cancel.load(Ordering::Acquire) {
            return Ok((true, false, String::new()));
        }
        if Instant::now() >= deadline {
            return Ok((false, true, String::new()));
        }
        if let Some(pos) = find_bytes(&raw_buf, b"\r\n\r\n") {
            break pos;
        }
        if raw_buf.len() >= MAX_HTTP_HEADER_BYTES {
            return Err(LocalHttpError::StreamError(
                "Local server HTTP response headers exceeded 16 KiB limit".to_string(),
            ));
        }
        match stream.read(&mut tmp) {
            Ok(0) => {
                return Err(LocalHttpError::StreamError(
                    "Local server closed connection before HTTP response headers completed"
                        .to_string(),
                ));
            }
            Ok(n) => {
                total_wire_bytes = total_wire_bytes.saturating_add(n);
                if total_wire_bytes > MAX_WIRE_BYTES {
                    return Err(LocalHttpError::StreamError(
                        "Local server HTTP response exceeded total wire byte limit".to_string(),
                    ));
                }
                raw_buf.extend_from_slice(&tmp[..n]);
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut
                    || e.kind() == std::io::ErrorKind::Interrupted =>
            {
                continue;
            }
            Err(e) => {
                return Err(LocalHttpError::StreamError(format!(
                    "I/O error reading headers: {e}"
                )));
            }
        }
    };

    let parsed = parse_http_headers(&raw_buf[..hdr_end])?;
    raw_buf.drain(..hdr_end + 4);

    if parsed.status_code != 200 {
        let err_deadline = Instant::now() + Duration::from_millis(800);
        let mut err_body = raw_buf;
        while err_body.len() < 16 * 1024 && Instant::now() < err_deadline {
            match stream.read(&mut tmp) {
                Ok(0) => break,
                Ok(n) => {
                    total_wire_bytes = total_wire_bytes.saturating_add(n);
                    if total_wire_bytes > MAX_WIRE_BYTES {
                        break;
                    }
                    err_body.extend_from_slice(&tmp[..n]);
                }
                Err(e)
                    if e.kind() == std::io::ErrorKind::WouldBlock
                        || e.kind() == std::io::ErrorKind::TimedOut =>
                {
                    break;
                }
                Err(_) => break,
            }
        }
        let decoded = if parsed.is_chunked {
            decode_http_chunked_bytes(&err_body)
        } else {
            err_body
        };
        let snippet = String::from_utf8_lossy(&decoded).trim().to_string();
        return Err(LocalHttpError::HttpError {
            status_code: parsed.status_code,
            message: snippet,
        });
    }

    if parsed
        .content_length
        .is_some_and(|cl| cl >= MAX_RESPONSE_BODY_BYTES)
    {
        return Err(LocalHttpError::StreamError(format!(
            "Local server response body exceeded {MAX_RESPONSE_BODY_BYTES} byte limit"
        )));
    }

    let mut line_bytes: Vec<u8> = Vec::new();
    let mut chunk_state = ChunkState::SizeLine;
    let mut total_body_bytes: usize = 0;
    let mut done_frame = false;
    let mut cancelled = false;
    let mut timed_out = false;
    let mut eof = false;

    let mut feed_payload = |payload: &[u8], done_flag: &mut bool| -> Result<(), LocalHttpError> {
        for &b in payload {
            if b == b'\n' {
                if on_line(&line_bytes)? {
                    *done_flag = true;
                }
                line_bytes.clear();
                if *done_flag {
                    break;
                }
            } else {
                if line_bytes.len() >= MAX_STREAM_LINE_BYTES {
                    return Err(LocalHttpError::StreamError(format!(
                        "Local server streaming line exceeded {MAX_STREAM_LINE_BYTES} byte limit"
                    )));
                }
                line_bytes.push(b);
            }
        }
        Ok(())
    };

    loop {
        if parsed.is_chunked {
            loop {
                match chunk_state {
                    ChunkState::SizeLine => {
                        let Some(crlf) = find_bytes(&raw_buf, b"\r\n") else {
                            if raw_buf.len() > MAX_CHUNK_HEADER_BYTES {
                                return Err(LocalHttpError::StreamError(format!(
                                    "Local HTTP chunk header exceeded {MAX_CHUNK_HEADER_BYTES} byte limit"
                                )));
                            }
                            break;
                        };
                        if crlf > MAX_CHUNK_HEADER_BYTES {
                            return Err(LocalHttpError::StreamError(format!(
                                "Local HTTP chunk header exceeded {MAX_CHUNK_HEADER_BYTES} byte limit"
                            )));
                        }
                        let hdr_part = &raw_buf[..crlf];
                        let size_part = match hdr_part.iter().position(|&b| b == b';') {
                            Some(semi) => &hdr_part[..semi],
                            None => hdr_part,
                        };
                        let sz = parse_rfc9112_chunk_size(size_part);
                        raw_buf.drain(..crlf + 2);
                        match sz {
                            Some(0) => {
                                chunk_state = ChunkState::Done;
                                break;
                            }
                            Some(n) => chunk_state = ChunkState::Data(n),
                            None => {
                                return Err(LocalHttpError::StreamError(
                                    "Malformed HTTP chunked encoding: invalid chunk size line"
                                        .to_string(),
                                ));
                            }
                        }
                    }
                    ChunkState::Data(rem) => {
                        if raw_buf.is_empty() {
                            break;
                        }
                        let take = rem.min(raw_buf.len());
                        if total_body_bytes.saturating_add(take) >= MAX_RESPONSE_BODY_BYTES {
                            return Err(LocalHttpError::StreamError(format!(
                                "Local server response body exceeded {MAX_RESPONSE_BODY_BYTES} byte limit"
                            )));
                        }
                        feed_payload(&raw_buf[..take], &mut done_frame)?;
                        raw_buf.drain(..take);
                        total_body_bytes = total_body_bytes.saturating_add(take);
                        chunk_state = if take == rem {
                            ChunkState::TrailerCrlf
                        } else {
                            ChunkState::Data(rem - take)
                        };
                        if done_frame {
                            break;
                        }
                    }
                    ChunkState::TrailerCrlf => {
                        if raw_buf.len() < 2 {
                            break;
                        }
                        if &raw_buf[..2] != b"\r\n" {
                            return Err(LocalHttpError::StreamError(
                                "Malformed HTTP chunked encoding: missing CRLF trailer after chunk data"
                                    .to_string(),
                            ));
                        }
                        raw_buf.drain(..2);
                        chunk_state = ChunkState::SizeLine;
                    }
                    ChunkState::Done => break,
                }
            }
            if matches!(chunk_state, ChunkState::Done) {
                break;
            }
        } else if !raw_buf.is_empty() {
            let take = match parsed.content_length {
                Some(cl) => raw_buf.len().min(cl.saturating_sub(total_body_bytes)),
                None => raw_buf.len(),
            };
            if take > 0 {
                if total_body_bytes.saturating_add(take) >= MAX_RESPONSE_BODY_BYTES {
                    return Err(LocalHttpError::StreamError(format!(
                        "Local server response body exceeded {MAX_RESPONSE_BODY_BYTES} byte limit"
                    )));
                }
                feed_payload(&raw_buf[..take], &mut done_frame)?;
                raw_buf.drain(..take);
                total_body_bytes = total_body_bytes.saturating_add(take);
            }
            if parsed
                .content_length
                .is_some_and(|cl| total_body_bytes >= cl)
            {
                break;
            }
        }

        if done_frame {
            break;
        }
        if eof {
            if parsed.is_chunked && !matches!(chunk_state, ChunkState::Done) {
                return Err(LocalHttpError::StreamError(
                    "Malformed HTTP chunked encoding: unexpected EOF before chunk terminator"
                        .to_string(),
                ));
            }
            break;
        }
        if cancel.load(Ordering::Acquire) {
            cancelled = true;
            break;
        }
        if Instant::now() >= deadline {
            timed_out = true;
            break;
        }

        match stream.read(&mut tmp) {
            Ok(0) => eof = true,
            Ok(n) => {
                total_wire_bytes = total_wire_bytes.saturating_add(n);
                if total_wire_bytes > MAX_WIRE_BYTES {
                    return Err(LocalHttpError::StreamError(
                        "Local server HTTP response exceeded total wire byte limit".to_string(),
                    ));
                }
                raw_buf.extend_from_slice(&tmp[..n]);
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut
                    || e.kind() == std::io::ErrorKind::Interrupted =>
            {
                continue;
            }
            Err(e) => {
                if cancel.load(Ordering::Acquire) {
                    cancelled = true;
                    break;
                }
                return Err(LocalHttpError::StreamError(format!(
                    "I/O error reading local stream: {e}"
                )));
            }
        }
    }

    if !cancelled && !timed_out && !done_frame && !line_bytes.is_empty() {
        let _ = on_line(&line_bytes)?;
    }

    Ok((cancelled, timed_out, parsed.content_type))
}

#[allow(clippy::too_many_arguments)]
fn call_ollama_chat_round(
    endpoint: &LoopbackEndpoint,
    model: &str,
    temperature: f32,
    messages: &[Value],
    tools: &[Value],
    round: usize,
    deadline: Instant,
    cancel: &AtomicBool,
    on_event: &mut dyn FnMut(LocalAgentEvent),
) -> Result<ModelTurnResponse, LocalHttpError> {
    let payload = json!({
        "model": model,
        "stream": true,
        "messages": messages,
        "tools": tools,
        "options": {
            "temperature": temperature
        }
    })
    .to_string();

    let mut resp = ModelTurnResponse::default();
    let mut call_counter = 0usize;

    let (cancelled, timed_out, _) = loopback_http_post_streaming(
        endpoint,
        "/api/chat",
        &payload,
        deadline,
        cancel,
        |raw_line| {
            let line = String::from_utf8_lossy(raw_line);
            let trimmed = line.trim();
            if trimmed.is_empty() {
                return Ok(false);
            }
            let Ok(val) = serde_json::from_str::<Value>(trimmed) else {
                return Ok(false);
            };
            if let Some(err) = val
                .get("error")
                .and_then(Value::as_str)
                .filter(|s| !s.is_empty())
            {
                return Err(LocalHttpError::StreamError(format!(
                    "Ollama stream error: {err}"
                )));
            }
            if let Some(msg) = val.get("message") {
                if let Some(th) = msg
                    .get("thinking")
                    .and_then(Value::as_str)
                    .filter(|s| !s.is_empty())
                {
                    push_bounded(&mut resp.thinking, th, MAX_ACCUMULATED_TEXT_BYTES);
                    on_event(LocalAgentEvent::ThinkingDelta {
                        round,
                        delta: th.to_string(),
                    });
                }
                if let Some(content) = msg
                    .get("content")
                    .and_then(Value::as_str)
                    .filter(|s| !s.is_empty())
                {
                    push_bounded(&mut resp.text, content, MAX_ACCUMULATED_TEXT_BYTES);
                    on_event(LocalAgentEvent::TextDelta {
                        round,
                        delta: content.to_string(),
                    });
                }
                if let Some(tcs) = msg.get("tool_calls").and_then(Value::as_array) {
                    for tc in tcs {
                        let Some(func) = tc.get("function") else {
                            continue;
                        };
                        let Some(name) = func
                            .get("name")
                            .and_then(Value::as_str)
                            .map(str::trim)
                            .filter(|s| !s.is_empty())
                        else {
                            continue;
                        };
                        if resp.tool_calls.len() >= MAX_TOOL_CALLS_PER_ROUND {
                            return Err(LocalHttpError::StreamError(format!(
                                "Local model exceeded MAX_TOOL_CALLS_PER_ROUND ({MAX_TOOL_CALLS_PER_ROUND}) in round {round}"
                            )));
                        }
                        if name.len() > MAX_TOOL_NAME_BYTES {
                            return Err(LocalHttpError::StreamError(format!(
                                "Tool call name exceeded {MAX_TOOL_NAME_BYTES} byte limit"
                            )));
                        }
                        call_counter += 1;
                        let id = tc
                            .get("id")
                            .and_then(Value::as_str)
                            .filter(|s| !s.is_empty())
                            .map(str::to_string)
                            .unwrap_or_else(|| format!("ollama_call_{round}_{call_counter}"));
                        let (arguments_raw, arguments_value) = match func.get("arguments") {
                            Some(Value::String(s)) => {
                                if s.len() > MAX_TOOL_ARGS_BYTES {
                                    return Err(LocalHttpError::StreamError(format!(
                                        "Tool call arguments exceeded {MAX_TOOL_ARGS_BYTES} byte limit"
                                    )));
                                }
                                (s.clone(), serde_json::from_str::<Value>(s).ok())
                            }
                            Some(v) => {
                                let raw = v.to_string();
                                if raw.len() > MAX_TOOL_ARGS_BYTES {
                                    return Err(LocalHttpError::StreamError(format!(
                                        "Tool call arguments exceeded {MAX_TOOL_ARGS_BYTES} byte limit"
                                    )));
                                }
                                (raw, Some(v.clone()))
                            }
                            None => ("{}".to_string(), Some(json!({}))),
                        };
                        resp.tool_calls.push(ParsedToolCall {
                            id,
                            name: name.to_string(),
                            arguments_raw,
                            arguments_value,
                        });
                    }
                }
            }
            Ok(val.get("done").and_then(Value::as_bool) == Some(true))
        },
    )?;

    resp.cancelled = cancelled;
    resp.timed_out = timed_out;
    Ok(resp)
}

#[allow(clippy::too_many_arguments)]
fn call_openai_compat_round(
    endpoint: &LoopbackEndpoint,
    model: &str,
    temperature: f32,
    messages: &[Value],
    tools: &[Value],
    round: usize,
    deadline: Instant,
    cancel: &AtomicBool,
    on_event: &mut dyn FnMut(LocalAgentEvent),
) -> Result<ModelTurnResponse, LocalHttpError> {
    let payload = json!({
        "model": model,
        "stream": true,
        "temperature": temperature,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto"
    })
    .to_string();

    let mut resp = ModelTurnResponse::default();
    let mut tool_accs: BTreeMap<usize, OpenAiToolCallAcc> = BTreeMap::new();

    let (cancelled, timed_out, _) = loopback_http_post_streaming(
        endpoint,
        "/v1/chat/completions",
        &payload,
        deadline,
        cancel,
        |raw_line| {
            let line = String::from_utf8_lossy(raw_line);
            let trimmed = line.trim();
            if trimmed.is_empty() || trimmed.starts_with(':') {
                return Ok(false);
            }

            // Standard SSE `data: ...` framing; also accept raw JSON fallback if server ignores stream=true.
            let data_str = if let Some(after) = trimmed.strip_prefix("data:") {
                after.trim()
            } else if trimmed.starts_with('{') {
                trimmed
            } else {
                return Ok(false);
            };

            if data_str == "[DONE]" {
                return Ok(true);
            }
            let Ok(val) = serde_json::from_str::<Value>(data_str) else {
                return Ok(false);
            };
            if let Some(err) = val.get("error") {
                if !err.is_null() {
                    let msg = err
                        .get("message")
                        .and_then(Value::as_str)
                        .or_else(|| err.as_str())
                        .unwrap_or("Local OpenAI-compatible server returned error");
                    return Err(LocalHttpError::StreamError(format!(
                        "OpenAI-compat stream error: {msg}"
                    )));
                }
            }

            let Some(choice) = val
                .get("choices")
                .and_then(Value::as_array)
                .and_then(|c| c.first())
            else {
                return Ok(false);
            };

            // Handle streaming `delta` (primary path) AND non-streaming `message` fallback.
            let chunk_obj = choice.get("delta").or_else(|| choice.get("message"));
            if let Some(delta) = chunk_obj {
                if let Some(reasoning) = delta
                    .get("reasoning_content")
                    .or_else(|| delta.get("reasoning"))
                    .or_else(|| delta.get("thinking"))
                    .and_then(Value::as_str)
                    .filter(|s| !s.is_empty())
                {
                    push_bounded(&mut resp.thinking, reasoning, MAX_ACCUMULATED_TEXT_BYTES);
                    on_event(LocalAgentEvent::ThinkingDelta {
                        round,
                        delta: reasoning.to_string(),
                    });
                }

                if let Some(content) = delta
                    .get("content")
                    .and_then(Value::as_str)
                    .filter(|s| !s.is_empty())
                {
                    push_bounded(&mut resp.text, content, MAX_ACCUMULATED_TEXT_BYTES);
                    on_event(LocalAgentEvent::TextDelta {
                        round,
                        delta: content.to_string(),
                    });
                }

                if let Some(tcs) = delta.get("tool_calls").and_then(Value::as_array) {
                    for (pos, tc) in tcs.iter().enumerate() {
                        let idx = tc
                            .get("index")
                            .and_then(Value::as_u64)
                            .map(|i| i as usize)
                            .unwrap_or(pos);
                        if !tool_accs.contains_key(&idx)
                            && tool_accs.len() >= MAX_TOOL_CALLS_PER_ROUND
                        {
                            return Err(LocalHttpError::StreamError(format!(
                                "Local model exceeded MAX_TOOL_CALLS_PER_ROUND ({MAX_TOOL_CALLS_PER_ROUND}) in round {round}"
                            )));
                        }
                        let acc = tool_accs.entry(idx).or_default();
                        if let Some(id) = tc
                            .get("id")
                            .and_then(Value::as_str)
                            .filter(|s| !s.is_empty())
                        {
                            acc.id = id.to_string();
                        }
                        if let Some(func) = tc.get("function") {
                            let has_non_empty_args = match func.get("arguments") {
                                Some(Value::String(s)) => !s.is_empty(),
                                Some(Value::Object(m)) => !m.is_empty(),
                                _ => false,
                            };
                            if let Some(name_part) = func
                                .get("name")
                                .and_then(Value::as_str)
                                .filter(|s| !s.is_empty())
                            {
                                let is_repeated_full_name = acc.name == name_part
                                    && (!acc.arguments_buf.is_empty()
                                        || acc.arguments_obj.is_some()
                                        || has_non_empty_args
                                        || (acc.name.len() > 1
                                            && figsmith_cli::registry::TOOLS
                                                .iter()
                                                .any(|(n, _)| *n == acc.name)));
                                if !is_repeated_full_name {
                                    if acc.name.len().saturating_add(name_part.len())
                                        > MAX_TOOL_NAME_BYTES
                                    {
                                        return Err(LocalHttpError::StreamError(format!(
                                            "Tool call name exceeded {MAX_TOOL_NAME_BYTES} byte limit"
                                        )));
                                    }
                                    acc.name.push_str(name_part);
                                }
                            }
                            match func.get("arguments") {
                                Some(Value::String(frag)) => {
                                    if acc.arguments_buf.len().saturating_add(frag.len())
                                        > MAX_TOOL_ARGS_BYTES
                                    {
                                        return Err(LocalHttpError::StreamError(format!(
                                            "Tool call arguments exceeded {MAX_TOOL_ARGS_BYTES} byte limit"
                                        )));
                                    }
                                    acc.arguments_buf.push_str(frag);
                                }
                                Some(Value::Object(map)) => {
                                    let obj = Value::Object(map.clone());
                                    if obj.to_string().len() > MAX_TOOL_ARGS_BYTES {
                                        return Err(LocalHttpError::StreamError(format!(
                                            "Tool call arguments exceeded {MAX_TOOL_ARGS_BYTES} byte limit"
                                        )));
                                    }
                                    acc.arguments_obj = Some(obj);
                                }
                                _ => {}
                            }
                        }
                    }
                }
            }

            Ok(false)
        },
    )?;

    for (idx, acc) in tool_accs {
        let name = acc.name.trim().to_string();
        if name.is_empty() {
            continue;
        }
        let id = if acc.id.is_empty() {
            format!("mlx_call_{round}_{}", idx + 1)
        } else {
            acc.id
        };
        let (arguments_raw, arguments_value) = if let Some(obj) = acc.arguments_obj {
            (obj.to_string(), Some(obj))
        } else {
            let trimmed = acc.arguments_buf.trim();
            if trimmed.is_empty() {
                ("{}".to_string(), Some(json!({})))
            } else {
                let parsed = serde_json::from_str::<Value>(trimmed).ok();
                (trimmed.to_string(), parsed)
            }
        };
        resp.tool_calls.push(ParsedToolCall {
            id,
            name,
            arguments_raw,
            arguments_value,
        });
    }

    resp.cancelled = cancelled;
    resp.timed_out = timed_out;
    Ok(resp)
}

fn build_local_system_prompt(
    mode: LocalAgentMode,
    profile: MicroProfile,
    ctx: &LocalDocumentContext,
    extra: Option<&str>,
) -> String {
    let mut s = String::from(
        "You are FigSmith's local scientific figure agent running strictly on loopback. \
         Call the provided tools directly to complete the request. \
         Do NOT include documentId or rev in tool arguments (they are injected automatically). \
         Keep coordinates in mm and font sizes >= 7 pt.",
    );
    match mode {
        LocalAgentMode::Build => {
            s.push_str(" Mode: Build.");
        }
        LocalAgentMode::Animate => {
            s.push_str(
                " Mode: Animate (base artwork is immutable; use ONLY Motion Studio tools \
                 and finish with validate_motion).",
            );
        }
    }
    s.push_str(&format!(" Active profile: {profile:?}."));
    if !ctx.document_id.is_empty() {
        s.push_str(&format!(" Active document: '{}'.", ctx.document_id));
    }
    if !ctx.known_node_ids.is_empty() {
        let preview: Vec<&str> = ctx
            .known_node_ids
            .iter()
            .take(24)
            .map(String::as_str)
            .collect();
        s.push_str(&format!(" Existing nodes: [{}].", preview.join(", ")));
    }
    if let Some(extra_text) = extra.map(str::trim).filter(|e| !e.is_empty()) {
        s.push('\n');
        s.push_str(extra_text);
    }
    s
}

fn truncate_for_tool_message(raw: &str) -> String {
    if raw.len() <= MAX_TOOL_RESULT_CHARS {
        return raw.to_string();
    }
    let mut end = MAX_TOOL_RESULT_CHARS;
    while end > 0 && !raw.is_char_boundary(end) {
        end -= 1;
    }
    format!("{}...[truncated]", &raw[..end])
}

fn truncate_utf8_bytes_with_ellipsis(raw: &str, max_bytes: usize) -> String {
    if raw.len() <= max_bytes {
        return raw.to_string();
    }
    let suffix = "...";
    if max_bytes <= suffix.len() {
        let mut end = max_bytes;
        while end > 0 && !raw.is_char_boundary(end) {
            end -= 1;
        }
        return raw[..end].to_string();
    }
    let mut end = max_bytes - suffix.len();
    while end > 0 && !raw.is_char_boundary(end) {
        end -= 1;
    }
    format!("{}{suffix}", &raw[..end])
}

/// Reusable pure-Rust local tool-calling agent runner.
pub struct LocalToolAgentLoop {
    config: LocalToolAgentConfig,
    endpoint: LoopbackEndpoint,
}

impl LocalToolAgentLoop {
    /// Validate R-18 loopback endpoint and configuration before any network I/O can occur.
    pub fn new(config: LocalToolAgentConfig) -> Result<Self, DesktopError> {
        let endpoint = validate_loopback_endpoint(&config.endpoint_url)?;
        if config.model.trim().is_empty() {
            return Err(DesktopError::BadRequest(
                "Local agent model name must not be empty".to_string(),
            ));
        }
        if config.mode == LocalAgentMode::Animate
            && config
                .profile_override
                .is_some_and(|p| p != MicroProfile::AnimateMotion)
        {
            return Err(DesktopError::Forbidden(
                "Animate mode forbids non-AnimateMotion tool profiles".to_string(),
            ));
        }
        Ok(Self { config, endpoint })
    }

    pub fn endpoint(&self) -> &LoopbackEndpoint {
        &self.endpoint
    }

    /// Execute the bounded multi-step tool loop against the verified loopback server, returning
    /// `DesktopError` for compatibility with direct callers.
    pub fn run<E, F>(
        &self,
        user_prompt: &str,
        executor: &E,
        cancel: &AtomicBool,
        on_event: F,
    ) -> Result<LocalToolLoopReport, DesktopError>
    where
        E: LocalToolExecutor,
        F: FnMut(LocalAgentEvent),
    {
        self.run_typed(user_prompt, executor, cancel, on_event)
            .map_err(LocalHttpError::into_desktop_error)
    }

    /// Execute the bounded multi-step tool loop returning a typed [`LocalHttpError`] so callers
    /// can cleanly distinguish unreachable daemons from HTTP 4xx/5xx or stream errors (`P1-3`).
    pub fn run_typed<E, F>(
        &self,
        user_prompt: &str,
        executor: &E,
        cancel: &AtomicBool,
        mut on_event: F,
    ) -> Result<LocalToolLoopReport, LocalHttpError>
    where
        E: LocalToolExecutor,
        F: FnMut(LocalAgentEvent),
    {
        if user_prompt.trim().is_empty() {
            return Err(LocalHttpError::Other(DesktopError::BadRequest(
                "User prompt must not be empty".to_string(),
            )));
        }

        let profile = match (self.config.mode, self.config.profile_override) {
            (LocalAgentMode::Animate, _) => MicroProfile::AnimateMotion,
            (LocalAgentMode::Build, Some(p)) => p,
            (LocalAgentMode::Build, None) => select_micro_profile(user_prompt, self.config.mode),
        };
        let allowed_tools: Vec<&'static str> = profile.tools().to_vec();
        let tool_defs = build_profile_tool_definitions(profile);

        let max_rounds = self.config.max_rounds.clamp(1, MAX_ALLOWED_ROUNDS);
        let timeout = Duration::from_millis(
            self.config
                .timeout_ms
                .clamp(MIN_TIMEOUT_MS, MAX_TIMEOUT_MS),
        );
        let deadline = Instant::now() + timeout;

        let initial_ctx = executor.current_context();
        let system_prompt = build_local_system_prompt(
            self.config.mode,
            profile,
            &initial_ctx,
            self.config.system_prompt_extra.as_deref(),
        );

        let mut messages: Vec<Value> = vec![
            json!({ "role": "system", "content": system_prompt }),
            json!({ "role": "user", "content": user_prompt }),
        ];

        let mut accumulated_text = String::new();
        let mut accumulated_thinking = String::new();
        let mut tool_history: Vec<LocalToolCallRecord> = Vec::new();
        let mut rounds_executed = 0usize;
        let mut total_tool_calls = 0usize;
        let mut cancelled = false;
        let mut timed_out = false;

        for round in 1..=max_rounds {
            if cancel.load(Ordering::Acquire) {
                cancelled = true;
                break;
            }
            if Instant::now() >= deadline {
                timed_out = true;
                break;
            }

            rounds_executed = round;
            let turn = match self.config.backend {
                LocalBackendKind::OllamaChat => call_ollama_chat_round(
                    &self.endpoint,
                    self.config.model.trim(),
                    self.config.temperature,
                    &messages,
                    &tool_defs,
                    round,
                    deadline,
                    cancel,
                    &mut on_event,
                )?,
                LocalBackendKind::OpenAiCompatMlx => call_openai_compat_round(
                    &self.endpoint,
                    self.config.model.trim(),
                    self.config.temperature,
                    &messages,
                    &tool_defs,
                    round,
                    deadline,
                    cancel,
                    &mut on_event,
                )?,
            };

            if !turn.thinking.is_empty() {
                if !accumulated_thinking.is_empty() && !accumulated_thinking.ends_with('\n') {
                    push_bounded(&mut accumulated_thinking, "\n", MAX_ACCUMULATED_TEXT_BYTES);
                }
                push_bounded(
                    &mut accumulated_thinking,
                    &turn.thinking,
                    MAX_ACCUMULATED_TEXT_BYTES,
                );
            }
            if !turn.text.is_empty() {
                if !accumulated_text.is_empty() && !accumulated_text.ends_with('\n') {
                    push_bounded(&mut accumulated_text, "\n", MAX_ACCUMULATED_TEXT_BYTES);
                }
                push_bounded(&mut accumulated_text, &turn.text, MAX_ACCUMULATED_TEXT_BYTES);
            }

            if turn.cancelled {
                cancelled = true;
                break;
            }
            if turn.timed_out {
                timed_out = true;
                break;
            }

            if turn.tool_calls.is_empty() {
                break;
            }

            // Record assistant message with its tool calls in backend-appropriate wire format.
            let assistant_msg = match self.config.backend {
                LocalBackendKind::OllamaChat => {
                    let wire_calls: Vec<Value> = turn
                        .tool_calls
                        .iter()
                        .map(|tc| {
                            let args_val = tc
                                .arguments_value
                                .clone()
                                .unwrap_or_else(|| json!({}));
                            json!({
                                "id": tc.id,
                                "function": {
                                    "name": tc.name,
                                    "arguments": args_val
                                }
                            })
                        })
                        .collect();
                    json!({
                        "role": "assistant",
                        "content": turn.text,
                        "tool_calls": wire_calls
                    })
                }
                LocalBackendKind::OpenAiCompatMlx => {
                    let wire_calls: Vec<Value> = turn
                        .tool_calls
                        .iter()
                        .map(|tc| {
                            json!({
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.name,
                                    "arguments": tc.arguments_raw
                                }
                            })
                        })
                        .collect();
                    json!({
                        "role": "assistant",
                        "content": if turn.text.is_empty() { Value::Null } else { Value::String(turn.text.clone()) },
                        "tool_calls": wire_calls
                    })
                }
            };
            messages.push(assistant_msg);

            // Execute each tool call sequentially, refreshing authoritative (documentId, rev)
            // before EVERY call so multi-call rounds never trigger REVISION_CONFLICT.
            for tc in turn.tool_calls {
                if cancel.load(Ordering::Acquire) {
                    cancelled = true;
                    break;
                }
                if Instant::now() >= deadline {
                    timed_out = true;
                    break;
                }

                total_tool_calls += 1;
                let live_ctx = executor.current_context();
                let raw_val = tc.arguments_value.clone();

                // 1. Guard unknown/hallucinated tool names + Animate allowlist with `did_you_mean`.
                let tool_allowed = allowed_tools.contains(&tc.name.as_str())
                    && (self.config.mode != LocalAgentMode::Animate
                        || ANIMATE_PROFILE_TOOLS.contains(&tc.name.as_str()));

                let (ok, canonical_args, tool_payload_for_llm, summary) = if !tool_allowed {
                    let suggestions = compute_did_you_mean(
                        &tc.name,
                        allowed_tools.iter().copied(),
                        4,
                        3,
                    );
                    let err_obj = json!({
                        "ok": false,
                        "code": "UNKNOWN_TOOL",
                        "tool": tc.name,
                        "didYouMean": suggestions,
                        "allowedTools": allowed_tools
                    });
                    on_event(LocalAgentEvent::ToolCallStart {
                        round,
                        call_id: tc.id.clone(),
                        tool_name: tc.name.clone(),
                        arguments: raw_val.unwrap_or_else(|| json!({})),
                    });
                    let summary = format!("Unknown tool '{}' (didYouMean={suggestions:?})", tc.name);
                    (false, json!({}), err_obj, summary)
                } else if let Some(parsed_val) = raw_val {
                    match expand_flat_tool_args(&tc.name, &parsed_val, &live_ctx, total_tool_calls)
                    {
                        Ok(expanded) => {
                            on_event(LocalAgentEvent::ToolCallStart {
                                round,
                                call_id: tc.id.clone(),
                                tool_name: tc.name.clone(),
                                arguments: expanded.clone(),
                            });

                            // Validate against FigSmith's closed MCP registry before dispatch.
                            if let Err(violation) =
                                figsmith_cli::registry::validate_tool_input(&tc.name, &expanded)
                            {
                                let err_obj = json!({
                                    "ok": false,
                                    "code": "SCHEMA_VALIDATION_ERROR",
                                    "pointer": violation.pointer,
                                    "unknownKey": violation.unknown_key,
                                    "didYouMean": violation.did_you_mean
                                });
                                let summary = format!(
                                    "Schema error at '{}' (didYouMean={:?})",
                                    violation.pointer, violation.did_you_mean
                                );
                                (false, expanded, err_obj, summary)
                            } else {
                                let exec_res = executor.execute_tool(&tc.name, expanded.clone());
                                if exec_res.ok {
                                    let summary = format!("{} succeeded", tc.name);
                                    (true, expanded, exec_res.output, summary)
                                } else {
                                    let err_msg = exec_res
                                        .error_message
                                        .clone()
                                        .unwrap_or_else(|| "Tool execution failed".to_string());
                                    let hints =
                                        enrich_tool_failure_hints(&expanded, &err_msg, &live_ctx);
                                    let mut payload = json!({
                                        "ok": false,
                                        "error": err_msg,
                                        "output": exec_res.output
                                    });
                                    if let Some(h) = hints {
                                        payload["didYouMean"] = h;
                                    }
                                    (false, expanded, payload, err_msg)
                                }
                            }
                        }
                        Err(e) => {
                            on_event(LocalAgentEvent::ToolCallStart {
                                round,
                                call_id: tc.id.clone(),
                                tool_name: tc.name.clone(),
                                arguments: parsed_val,
                            });
                            let msg = e.to_string();
                            let err_obj = json!({
                                "ok": false,
                                "code": "ARGUMENT_EXPANSION_ERROR",
                                "error": msg
                            });
                            (false, json!({}), err_obj, msg)
                        }
                    }
                } else {
                    let raw_snippet = truncate_utf8_bytes_with_ellipsis(
                        &tc.arguments_raw,
                        MAX_INVALID_ARGS_SNIPPET_BYTES,
                    );
                    on_event(LocalAgentEvent::ToolCallStart {
                        round,
                        call_id: tc.id.clone(),
                        tool_name: tc.name.clone(),
                        arguments: json!({ "raw": raw_snippet }),
                    });
                    let msg = format!(
                        "Malformed JSON arguments for tool '{}': {}",
                        tc.name, raw_snippet
                    );
                    let err_obj = json!({
                        "ok": false,
                        "code": "INVALID_ARGUMENTS_JSON",
                        "error": msg
                    });
                    (false, json!({}), err_obj, msg)
                };

                on_event(LocalAgentEvent::ToolCallResult {
                    round,
                    call_id: tc.id.clone(),
                    tool_name: tc.name.clone(),
                    ok,
                    summary: summary.clone(),
                });

                tool_history.push(LocalToolCallRecord {
                    round,
                    call_id: tc.id.clone(),
                    tool_name: tc.name.clone(),
                    injected_document_id: live_ctx.document_id.clone(),
                    injected_rev: live_ctx.rev,
                    canonical_args,
                    ok,
                    result_summary: summary,
                });

                let tool_content = truncate_for_tool_message(&tool_payload_for_llm.to_string());
                let tool_msg = match self.config.backend {
                    LocalBackendKind::OllamaChat => json!({
                        "role": "tool",
                        "tool_name": tc.name,
                        "content": tool_content
                    }),
                    LocalBackendKind::OpenAiCompatMlx => json!({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": tool_content
                    }),
                };
                messages.push(tool_msg);
            }

            if cancelled || timed_out {
                break;
            }
        }

        on_event(LocalAgentEvent::Finished {
            rounds_executed,
            tool_calls_executed: total_tool_calls,
            cancelled,
            timed_out,
            final_text: accumulated_text.clone(),
        });

        Ok(LocalToolLoopReport {
            backend: self.config.backend,
            endpoint: self.endpoint.base_url.clone(),
            model: self.config.model.clone(),
            mode: self.config.mode,
            profile,
            exposed_tools: allowed_tools.into_iter().map(str::to_string).collect(),
            rounds_executed,
            tool_calls_executed: total_tool_calls,
            final_text: accumulated_text,
            thinking: accumulated_thinking,
            cancelled,
            timed_out,
            tool_history,
        })
    }
}

/// Convenience entry point for running one bounded local tool-calling loop.
pub fn run_local_tool_loop<E, F>(
    config: &LocalToolAgentConfig,
    user_prompt: &str,
    executor: &E,
    cancel: &AtomicBool,
    on_event: F,
) -> Result<LocalToolLoopReport, DesktopError>
where
    E: LocalToolExecutor,
    F: FnMut(LocalAgentEvent),
{
    let runner = LocalToolAgentLoop::new(config.clone())?;
    runner.run(user_prompt, executor, cancel, on_event)
}

/// Typed convenience entry point preserving [`LocalHttpError`] distinctions for callers.
pub fn run_local_tool_loop_typed<E, F>(
    config: &LocalToolAgentConfig,
    user_prompt: &str,
    executor: &E,
    cancel: &AtomicBool,
    on_event: F,
) -> Result<LocalToolLoopReport, LocalHttpError>
where
    E: LocalToolExecutor,
    F: FnMut(LocalAgentEvent),
{
    let runner = LocalToolAgentLoop::new(config.clone())?;
    runner.run_typed(user_prompt, executor, cancel, on_event)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::net::TcpListener;
    use std::sync::{Arc, Mutex};
    use std::thread;

    /// In-memory revision-enforcing FigSmith MCP test harness (fails with `REVISION_CONFLICT` if
    /// any caller sends a stale `rev`).
    struct RevisionTrackingExecutor {
        doc_id: String,
        rev: Mutex<u32>,
        known_nodes: Mutex<Vec<String>>,
        known_icons: Vec<String>,
        conflict_count: Mutex<usize>,
        dispatched: Mutex<Vec<(String, Value)>>,
    }

    impl RevisionTrackingExecutor {
        fn new(doc_id: &str, start_rev: u32) -> Self {
            Self {
                doc_id: doc_id.to_string(),
                rev: Mutex::new(start_rev),
                known_nodes: Mutex::new(vec!["membrane_1".to_string(), "receptor_1".to_string()]),
                known_icons: vec![
                    "icon_gpcr_receptor".to_string(),
                    "icon_mitochondria".to_string(),
                    "icon_antibody_igg".to_string(),
                ],
                conflict_count: Mutex::new(0),
                dispatched: Mutex::new(Vec::new()),
            }
        }

        fn current_rev(&self) -> u32 {
            *self.rev.lock().unwrap()
        }

        fn conflicts(&self) -> usize {
            *self.conflict_count.lock().unwrap()
        }

        fn dispatched_calls(&self) -> Vec<(String, Value)> {
            self.dispatched.lock().unwrap().clone()
        }
    }

    impl LocalToolExecutor for RevisionTrackingExecutor {
        fn current_context(&self) -> LocalDocumentContext {
            LocalDocumentContext {
                document_id: self.doc_id.clone(),
                rev: *self.rev.lock().unwrap(),
                default_layer_id: Some("layer_main".to_string()),
                known_node_ids: self.known_nodes.lock().unwrap().clone(),
                known_icon_ids: self.known_icons.clone(),
            }
        }

        fn execute_tool(&self, tool_name: &str, canonical_args: Value) -> LocalToolExecutionResult {
            self.dispatched
                .lock()
                .unwrap()
                .push((tool_name.to_string(), canonical_args.clone()));

            // Verify canonical schema passes FigSmith's strict closed-schema validator!
            if let Err(v) = figsmith_cli::registry::validate_tool_input(tool_name, &canonical_args)
            {
                return LocalToolExecutionResult {
                    ok: false,
                    output: json!({ "error": format!("schema violation at {}", v.pointer) }),
                    error_message: Some(format!("Schema violation at {}", v.pointer)),
                    new_rev: None,
                };
            }

            let mut rev_guard = self.rev.lock().unwrap();
            if let Some(sent_rev) = canonical_args.get("rev").and_then(Value::as_u64) {
                if sent_rev as u32 != *rev_guard {
                    *self.conflict_count.lock().unwrap() += 1;
                    return LocalToolExecutionResult {
                        ok: false,
                        output: json!({
                            "code": "REVISION_CONFLICT",
                            "expectedRev": *rev_guard,
                            "gotRev": sent_rev
                        }),
                        error_message: Some("REVISION_CONFLICT".to_string()),
                        new_rev: None,
                    };
                }
            }

            let is_mutating = !matches!(
                tool_name,
                "search_icons"
                    | "list_journal_presets"
                    | "get_scene_summary"
                    | "run_reviewer_audit"
                    | "render_preview_png"
                    | "simulate_cvd_preview"
                    | "generate_attribution_credit"
                    | "list_motion_presets"
                    | "validate_motion"
            );

            if is_mutating {
                *rev_guard += 1;
                if let Some(nid) = canonical_args.get("nodeId").and_then(Value::as_str) {
                    let mut nodes = self.known_nodes.lock().unwrap();
                    if !nodes.iter().any(|n| n == nid) {
                        nodes.push(nid.to_string());
                    }
                }
            }

            let cur_rev = *rev_guard;
            LocalToolExecutionResult {
                ok: true,
                output: json!({
                    "ok": true,
                    "tool": tool_name,
                    "documentId": self.doc_id,
                    "rev": cur_rev
                }),
                error_message: None,
                new_rev: Some(cur_rev),
            }
        }
    }

    fn read_http_request_from_stream(stream: &mut TcpStream) -> String {
        let _ = stream.set_read_timeout(Some(Duration::from_secs(3)));
        let mut buf = Vec::new();
        let mut tmp = [0u8; 4096];
        let mut content_len: Option<usize> = None;
        let mut hdr_end: Option<usize> = None;
        loop {
            match stream.read(&mut tmp) {
                Ok(0) => break,
                Ok(n) => {
                    buf.extend_from_slice(&tmp[..n]);
                    if hdr_end.is_none() {
                        if let Some(pos) = find_bytes(&buf, b"\r\n\r\n") {
                            hdr_end = Some(pos + 4);
                            let hdrs = String::from_utf8_lossy(&buf[..pos]);
                            for line in hdrs.lines() {
                                if let Some(v) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                                    content_len = v.trim().parse::<usize>().ok();
                                }
                            }
                        }
                    }
                    if let (Some(he), Some(cl)) = (hdr_end, content_len) {
                        if buf.len() >= he + cl {
                            break;
                        }
                    } else if hdr_end.is_some() && content_len.is_none() {
                        break;
                    }
                }
                Err(_) => break,
            }
        }
        String::from_utf8_lossy(&buf).into_owned()
    }

    fn encode_chunked(chunks: &[&[u8]]) -> Vec<u8> {
        let mut out = Vec::new();
        for (i, c) in chunks.iter().enumerate() {
            // Exercise chunk extensions on odd chunks to verify RFC 9112 compliance.
            if i % 2 == 1 {
                out.extend_from_slice(format!("{:x};ext=ok\r\n", c.len()).as_bytes());
            } else {
                out.extend_from_slice(format!("{:x}\r\n", c.len()).as_bytes());
            }
            out.extend_from_slice(c);
            out.extend_from_slice(b"\r\n");
        }
        out.extend_from_slice(b"0\r\n\r\n");
        out
    }

    /// Test 1: Multi-step Ollama `/api/chat` tool-calling run (Build mode + Animate mode) over
    /// real `127.0.0.1` TCP socket verifying chunked streaming thinking/text, flat->canonical
    /// tool dispatch, and automatic `rev` bump (`rev 1 -> rev 2 -> rev 3`) with 0 `REVISION_CONFLICT`s.
    #[test]
    fn ollama_loopback_multistep_build_and_animate_zero_rev_conflicts() {
        // --- Part A: Build mode (rev 1 -> rev 2 -> rev 3) ---
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let captured_requests = Arc::new(Mutex::new(Vec::<String>::new()));
        let reqs_clone = Arc::clone(&captured_requests);

        let server = thread::spawn(move || {
            for round in 0..3 {
                let (mut stream, _) = listener.accept().unwrap();
                let req = read_http_request_from_stream(&mut stream);
                reqs_clone.lock().unwrap().push(req);

                let ndjson_frames: Vec<String> = match round {
                    0 => vec![
                        json!({
                            "message": { "role": "assistant", "thinking": "Planning receptor placement..." },
                            "done": false
                        })
                        .to_string(),
                        json!({
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [{
                                    "function": {
                                        "name": "place_icon",
                                        "arguments": {
                                            "nodeId": "gpcr_1",
                                            "iconId": "icon_gpcr_receptor",
                                            "xMm": 24.0,
                                            "yMm": 30.0,
                                            "widthMm": 14.0
                                        }
                                    }
                                }]
                            },
                            "done": true
                        })
                        .to_string(),
                    ],
                    1 => vec![
                        json!({
                            "message": { "role": "assistant", "thinking": "Adding figure label — µm scale..." },
                            "done": false
                        })
                        .to_string(),
                        json!({
                            "message": {
                                "role": "assistant",
                                "content": "",
                                "tool_calls": [{
                                    "function": {
                                        "name": "add_text_label",
                                        "arguments": {
                                            "nodeId": "lbl_gpcr",
                                            "xMm": 24.0,
                                            "yMm": 18.0,
                                            "text": "GPCR (µm)",
                                            "fontPt": 8.5,
                                            "bold": true
                                        }
                                    }
                                }]
                            },
                            "done": true
                        })
                        .to_string(),
                    ],
                    _ => vec![
                        json!({
                            "message": { "role": "assistant", "content": "Placed GPCR icon " },
                            "done": false
                        })
                        .to_string(),
                        json!({
                            "message": { "role": "assistant", "content": "and added label." },
                            "done": true
                        })
                        .to_string(),
                    ],
                };

                let joined = format!("{}\n", ndjson_frames.join("\n"));
                let bytes = joined.as_bytes();
                // Split intentionally mid-stream (including across multi-byte UTF-8) into chunks.
                let mid = bytes.len() / 2;
                let chunked = encode_chunked(&[&bytes[..mid], &bytes[mid..]]);
                let hdr = "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n";
                stream.write_all(hdr.as_bytes()).unwrap();
                stream.write_all(&chunked).unwrap();
                stream.flush().unwrap();
            }
        });

        let exec = RevisionTrackingExecutor::new("doc_build_1", 1);
        let cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{port}"),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:14b".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 8,
            timeout_ms: 15_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let cancel = AtomicBool::new(false);
        let mut events = Vec::new();
        let report = run_local_tool_loop(
            &cfg,
            "Draw a schematic with a GPCR receptor icon and label",
            &exec,
            &cancel,
            |ev| events.push(ev),
        )
        .unwrap();
        server.join().unwrap();

        assert_eq!(report.profile, MicroProfile::BuildSchematic);
        assert!(report.exposed_tools.len() <= 8);
        assert_eq!(report.rounds_executed, 3);
        assert_eq!(report.tool_calls_executed, 2);
        assert_eq!(exec.conflicts(), 0, "must have ZERO REVISION_CONFLICT");
        assert_eq!(exec.current_rev(), 3, "rev must advance 1 -> 2 -> 3");
        assert_eq!(report.tool_history[0].injected_rev, 1);
        assert_eq!(report.tool_history[1].injected_rev, 2);
        assert!(report.thinking.contains("Planning receptor placement"));
        assert!(report.thinking.contains("µm"));
        assert_eq!(report.final_text, "Placed GPCR icon and added label.");
        assert!(events
            .iter()
            .any(|e| matches!(e, LocalAgentEvent::ThinkingDelta { .. })));
        assert!(events
            .iter()
            .any(|e| matches!(e, LocalAgentEvent::TextDelta { .. })));
        assert!(events
            .iter()
            .any(|e| matches!(e, LocalAgentEvent::ToolCallStart { tool_name, .. } if tool_name == "place_icon")));
        assert!(events
            .iter()
            .any(|e| matches!(e, LocalAgentEvent::Finished { cancelled: false, .. })));

        // Verify the request body sent to Ollama stripped `documentId` and `rev` from tool schemas.
        let first_req = &captured_requests.lock().unwrap()[0];
        let body_start = first_req.find("\r\n\r\n").unwrap() + 4;
        let req_json: Value = serde_json::from_str(&first_req[body_start..]).unwrap();
        for tool in req_json["tools"].as_array().unwrap() {
            let props = tool["function"]["parameters"]["properties"]
                .as_object()
                .unwrap();
            assert!(!props.contains_key("documentId"));
            assert!(!props.contains_key("rev"));
        }

        // --- Part B: Animate mode under airgapped_local_only (rev 1 -> rev 2 -> rev 3) ---
        let anim_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let anim_port = anim_listener.local_addr().unwrap().port();
        let anim_server = thread::spawn(move || {
            for round in 0..3 {
                let (mut stream, _) = anim_listener.accept().unwrap();
                let _ = read_http_request_from_stream(&mut stream);
                let line = match round {
                    0 => json!({
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [{
                                "function": {
                                    "name": "configure_motion",
                                    "arguments": {
                                        "preset": "talk-slide-16x9",
                                        "durationS": 6.0,
                                        "seamlessLoop": true,
                                        "backdrop": "paper"
                                    }
                                }
                            }]
                        },
                        "done": true
                    }),
                    1 => json!({
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [{
                                "function": {
                                    "name": "animate_nodes",
                                    "arguments": {
                                        "nodeIds": ["receptor_1"],
                                        "actionKind": "scale_pop",
                                        "startS": 0.5,
                                        "durationS": 1.2,
                                        "fromScale": 0.4
                                    }
                                }
                            }]
                        },
                        "done": true
                    }),
                    _ => json!({
                        "message": { "role": "assistant", "content": "Animation configured and applied." },
                        "done": true
                    }),
                };
                let body = format!("{line}\n");
                let resp_raw = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                );
                stream.write_all(resp_raw.as_bytes()).unwrap();
                stream.flush().unwrap();
            }
        });

        let anim_exec = RevisionTrackingExecutor::new("doc_anim_1", 1);
        let anim_cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{anim_port}"),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:14b".to_string(),
            mode: LocalAgentMode::Animate,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 8,
            timeout_ms: 15_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let anim_report = run_local_tool_loop(
            &anim_cfg,
            "Pop in the receptor on a 6 second talk slide",
            &anim_exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap();
        anim_server.join().unwrap();

        assert_eq!(anim_report.profile, MicroProfile::AnimateMotion);
        assert_eq!(anim_report.tool_calls_executed, 2);
        assert_eq!(anim_exec.conflicts(), 0);
        assert_eq!(anim_exec.current_rev(), 3);
        assert_eq!(anim_report.final_text, "Animation configured and applied.");
    }

    /// Test 2: Multi-step Apple Silicon MLX `/v1/chat/completions` SSE incremental
    /// `delta.tool_calls` assembly + `/v1/models` probe over real `127.0.0.1` TCP socket.
    #[test]
    fn mlx_openai_compat_sse_incremental_tool_calls_and_models_probe() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();

        let server = thread::spawn(move || {
            // Request 1: GET /v1/models
            {
                let (mut stream, _) = listener.accept().unwrap();
                let req = read_http_request_from_stream(&mut stream);
                assert!(req.starts_with("GET /v1/models HTTP/1.1"));
                let body = json!({
                    "object": "list",
                    "data": [
                        { "id": "mlx-community/Qwen2.5-14B-Instruct-4bit" },
                        { "id": "mlx-community/Qwen3-32B-4bit" }
                    ]
                })
                .to_string();
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                );
                stream.write_all(resp.as_bytes()).unwrap();
                stream.flush().unwrap();
            }

            // Request 2: POST /v1/chat/completions (Round 1: reasoning + 2 interleaved incremental tool_calls)
            {
                let (mut stream, _) = listener.accept().unwrap();
                let req = read_http_request_from_stream(&mut stream);
                assert!(req.starts_with("POST /v1/chat/completions HTTP/1.1"));
                let sse = concat!(
                    "data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"Checking layout and applying theme.\"}}]}\n\n",
                    "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"id\":\"call_mlx_1\",\"type\":\"function\",\"function\":{\"name\":\"apply_theme\",\"arguments\":\"{\\\"palette\"}}]}}]}\n\n",
                    "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"function\":{\"arguments\":\"Id\\\":\\\"okabe-ito\\\"}\"}}]}}]}\n\n",
                    "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":1,\"id\":\"call_mlx_2\",\"type\":\"function\",\"function\":{\"name\":\"run_reviewer_audit\",\"arguments\":\"{\\\"format\\\":\"}}]}}]}\n\n",
                    "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":1,\"function\":{\"arguments\":\"\\\"pdf\\\"}\"}}]}}]}\n\n",
                    "data: [DONE]\n\n"
                );
                let chunked = encode_chunked(&[&sse.as_bytes()[..120], &sse.as_bytes()[120..]]);
                let hdr = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n";
                stream.write_all(hdr.as_bytes()).unwrap();
                stream.write_all(&chunked).unwrap();
                stream.flush().unwrap();
            }

            // Request 3: POST /v1/chat/completions (Round 2: final streamed answer)
            {
                let (mut stream, _) = listener.accept().unwrap();
                let _ = read_http_request_from_stream(&mut stream);
                let sse = concat!(
                    "data: {\"choices\":[{\"delta\":{\"content\":\"Applied Okabe-Ito \"}}]}\n\n",
                    "data: {\"choices\":[{\"delta\":{\"content\":\"and passed PDF audit.\"}}]}\n\n",
                    "data: [DONE]\n\n"
                );
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{sse}",
                    sse.len()
                );
                stream.write_all(resp.as_bytes()).unwrap();
                stream.flush().unwrap();
            }
        });

        let ep = validate_loopback_endpoint(&format!("http://127.0.0.1:{port}")).unwrap();
        let models = probe_openai_compat_models(&ep, Duration::from_secs(3)).unwrap();
        assert_eq!(models.len(), 2);
        assert_eq!(models[0], "mlx-community/Qwen2.5-14B-Instruct-4bit");

        let exec = RevisionTrackingExecutor::new("doc_mlx_1", 5);
        let cfg = LocalToolAgentConfig {
            endpoint_url: ep.base_url.clone(),
            backend: LocalBackendKind::OpenAiCompatMlx,
            model: models[0].clone(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 8,
            timeout_ms: 15_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let report = run_local_tool_loop(
            &cfg,
            "Apply okabe-ito colorblind theme and run reviewer audit",
            &exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap();
        server.join().unwrap();

        assert_eq!(report.profile, MicroProfile::StyleAndAudit);
        assert_eq!(report.rounds_executed, 2);
        assert_eq!(report.tool_calls_executed, 2);
        assert_eq!(exec.conflicts(), 0);
        // `apply_theme` mutated rev 5 -> 6, then `run_reviewer_audit` in the SAME round got rev 6!
        assert_eq!(report.tool_history[0].injected_rev, 5);
        assert_eq!(report.tool_history[1].injected_rev, 6);
        assert_eq!(exec.current_rev(), 6);
        assert!(report.thinking.contains("Checking layout"));
        assert_eq!(report.final_text, "Applied Okabe-Ito and passed PDF audit.");
        let calls = exec.dispatched_calls();
        assert_eq!(calls[0].0, "apply_theme");
        assert_eq!(calls[1].0, "run_reviewer_audit");
        assert_eq!(calls[1].1["target"], json!({ "format": "pdf", "dpi": null }));
    }

    /// Test 3: Strict R-18 loopback guard rejecting external hosts, non-HTTP schemes, userinfo
    /// smuggling, missing ports, and HTTP 3xx redirects (0 non-loopback connections).
    #[test]
    fn r18_loopback_guard_rejects_external_hosts_and_redirects() {
        // Valid loopback forms
        assert_eq!(
            validate_loopback_endpoint("http://127.0.0.1:11434")
                .unwrap()
                .base_url,
            "http://127.0.0.1:11434"
        );
        assert_eq!(
            validate_loopback_endpoint("http://localhost:8080/")
                .unwrap()
                .base_url,
            "http://localhost:8080"
        );
        assert_eq!(
            validate_loopback_endpoint("http://[::1]:1234")
                .unwrap()
                .base_url,
            "http://[::1]:1234"
        );
        for ep in [
            validate_loopback_endpoint("http://127.0.0.1:11434").unwrap(),
            validate_loopback_endpoint("http://localhost:8080").unwrap(),
            validate_loopback_endpoint("http://[::1]:1234").unwrap(),
        ] {
            assert!(ep.socket_addrs().iter().all(|s| s.ip().is_loopback()));
        }

        // Rejected forms
        let blocked_urls = [
            "https://api.openai.com",
            "https://api.openai.com:443",
            "https://127.0.0.1:11434",
            "http://10.0.0.5:11434",
            "http://192.168.1.20:8080",
            "http://0.0.0.0:11434",
            "http://127.0.0.2:11434",
            "http://evil.com@127.0.0.1:11434",
            "http://127.0.0.1:11434@evil.com",
            "http://127.0.0.1.evil.com:11434",
            "http://localhost.evil.com:8080",
            "http://127.0.0.1:0",
            "http://127.0.0.1",
            "http://127.0.0.1:11434/v1/extra",
            "http://127.0.0.1:11434?x=1",
            "http://127.0.0.1:11434\r\nHost: evil.com",
        ];
        for bad in blocked_urls {
            let err = validate_loopback_endpoint(bad).unwrap_err();
            assert_eq!(
                err.code(),
                "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED",
                "URL '{bad}' must be hard-blocked by R-18 loopback guard"
            );
        }

        // Also ensure LocalToolAgentLoop::new rejects before opening any socket.
        let bad_cfg = LocalToolAgentConfig {
            endpoint_url: "https://api.openai.com".to_string(),
            backend: LocalBackendKind::OpenAiCompatMlx,
            model: "gpt-4o".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 4,
            timeout_ms: 5_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        assert_eq!(
            LocalToolAgentLoop::new(bad_cfg).err().unwrap().code(),
            "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED"
        );

        // Verify loopback HTTP 302 redirect to an external host is blocked and NEVER followed.
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let resp = "HTTP/1.1 302 Found\r\nLocation: https://api.openai.com/v1/chat/completions\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
            stream.write_all(resp.as_bytes()).unwrap();
            stream.flush().unwrap();
        });
        let ep = validate_loopback_endpoint(&format!("http://127.0.0.1:{port}")).unwrap();
        let err = probe_openai_compat_models(&ep, Duration::from_secs(2)).unwrap_err();
        server.join().unwrap();
        assert_eq!(err.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");
    }

    /// Test 4: Micro-profile selection (`<= 8` tools per profile), flat-to-canonical expansion
    /// validated against FigSmith's closed MCP schema, `did_you_mean` auto-repair, and mid-stream
    /// cancellation.
    #[test]
    fn micro_profiles_flat_expansion_did_you_mean_and_mid_stream_cancellation() {
        // 4a. Micro-profiles: <= 8 tools, valid registry names, compact schema tokens.
        for profile in MicroProfile::ALL {
            let tools = profile.tools();
            assert!(
                (6..=8).contains(&tools.len()),
                "profile {profile:?} must expose 6..=8 tools, got {}",
                tools.len()
            );
            let defs = build_profile_tool_definitions(profile);
            assert_eq!(defs.len(), tools.len());
            let approx_tokens = estimate_tool_definitions_tokens(&defs);
            assert!(
                approx_tokens < 3_500,
                "profile {profile:?} schema too large: ~{approx_tokens} tokens"
            );
            // Zero `$ref` / `$defs` / `oneOf` / `documentId` / `rev` in flattened schemas.
            let dumped = serde_json::to_string(&defs).unwrap();
            assert!(!dumped.contains("\"$ref\""));
            assert!(!dumped.contains("\"$defs\""));
            assert!(!dumped.contains("\"oneOf\""));
            assert!(!dumped.contains("\"documentId\""));
            assert!(!dumped.contains("\"rev\""));
        }

        assert_eq!(
            select_micro_profile("Draw a lipid membrane with a GPCR receptor", LocalAgentMode::Build),
            MicroProfile::BuildSchematic
        );
        assert_eq!(
            select_micro_profile("Align nodes evenly and delete node_3", LocalAgentMode::Build),
            MicroProfile::EditLayout
        );
        assert_eq!(
            select_micro_profile("Apply okabe-ito palette and run reviewer audit", LocalAgentMode::Build),
            MicroProfile::StyleAndAudit
        );
        assert_eq!(
            select_micro_profile("Summarize what nodes are on the canvas", LocalAgentMode::Build),
            MicroProfile::InspectAndQuery
        );
        assert_eq!(
            select_micro_profile("Draw a lipid membrane with a receptor", LocalAgentMode::Animate),
            MicroProfile::AnimateMotion
        );

        // 4b. Flat-to-canonical expansion passes FigSmith's closed schema validator for tricky tools.
        let ctx = LocalDocumentContext {
            document_id: "doc_flat".to_string(),
            rev: 7,
            default_layer_id: Some("layer_main".to_string()),
            known_node_ids: vec!["membrane_1".to_string(), "receptor_1".to_string()],
            known_icon_ids: vec!["icon_gpcr_receptor".to_string()],
        };

        let cases = [
            (
                "draw_membrane",
                json!({ "startXMm": 10.0, "startYMm": 40.0, "endXMm": 90.0, "endYMm": 40.0, "curveOffsetMm": 5.0 }),
            ),
            (
                "add_text_label",
                json!({ "xMm": 12.0, "yMm": 15.0, "text": "Cytoplasm", "fontPt": 9.0, "bold": true }),
            ),
            (
                "connect_nodes",
                json!({ "fromNodeId": "receptor_1", "toNodeId": "kinase_1", "kind": "activation" }),
            ),
            (
                "update_node",
                json!({ "nodeId": "receptor_1", "property": "position", "xMm": 33.0, "yMm": 44.0 }),
            ),
            (
                "draw_shape",
                json!({ "kind": "rect", "xMm": 5.0, "yMm": 5.0, "widthMm": 30.0, "heightMm": 20.0, "fill": "none", "stroke": "slot1" }),
            ),
            (
                "add_motion_beat",
                json!({ "id": "b1", "title": "Intro", "caption": "Overview", "startS": 0.0, "endS": 3.0, "cameraX": 50.0, "cameraY": 40.0, "cameraZoom": 2.0, "spotlightNodeIds": ["receptor_1"] }),
            ),
            (
                "animate_nodes",
                json!({ "nodeIds": ["receptor_1"], "actionKind": "move_to", "startS": 1.0, "durationS": 1.5, "dxMm": 10.0, "dyMm": -5.0 }),
            ),
        ];
        for (idx, (tool, flat_args)) in cases.iter().enumerate() {
            let expanded = expand_flat_tool_args(tool, flat_args, &ctx, idx + 1).unwrap();
            assert_eq!(expanded["documentId"], "doc_flat");
            assert_eq!(expanded["rev"], 7);
            figsmith_cli::registry::validate_tool_input(tool, &expanded)
                .unwrap_or_else(|v| panic!("expanded '{tool}' failed schema at {}", v.pointer));
        }

        // 4c. Levenshtein `did_you_mean` hints (tool names + icon/node IDs) and live auto-repair loop.
        assert_eq!(
            compute_did_you_mean("plce_icon", BUILD_SCHEMATIC_TOOLS, 3, 2),
            vec!["place_icon".to_string()]
        );
        assert_eq!(
            compute_did_you_mean("receptr_1", ["membrane_1", "receptor_1"], 3, 2),
            vec!["receptor_1".to_string()]
        );

        let repair_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let repair_port = repair_listener.local_addr().unwrap().port();
        let repair_reqs = Arc::new(Mutex::new(Vec::<String>::new()));
        let repair_reqs_clone = Arc::clone(&repair_reqs);
        let repair_server = thread::spawn(move || {
            for round in 0..2 {
                let (mut stream, _) = repair_listener.accept().unwrap();
                let req = read_http_request_from_stream(&mut stream);
                repair_reqs_clone.lock().unwrap().push(req);
                let line = if round == 0 {
                    // Hallucinated tool name `plce_icon`
                    json!({
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [{
                                "function": {
                                    "name": "plce_icon",
                                    "arguments": { "iconId": "icon_gpcr_receptor", "xMm": 10.0, "yMm": 10.0, "widthMm": 12.0 }
                                }
                            }]
                        },
                        "done": true
                    })
                } else {
                    // Model self-corrects after seeing `didYouMean: ["place_icon"]`
                    json!({
                        "message": {
                            "role": "assistant",
                            "content": "Fixed tool name and completed."
                        },
                        "done": true
                    })
                };
                let body = format!("{line}\n");
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                );
                stream.write_all(resp.as_bytes()).unwrap();
                stream.flush().unwrap();
            }
        });
        let repair_exec = RevisionTrackingExecutor::new("doc_repair", 1);
        let repair_cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{repair_port}"),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:7b".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 4,
            timeout_ms: 10_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let repair_report = run_local_tool_loop(
            &repair_cfg,
            "Place a receptor icon on the schematic",
            &repair_exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap();
        repair_server.join().unwrap();
        assert!(!repair_report.tool_history[0].ok);
        let second_req = &repair_reqs.lock().unwrap()[1];
        assert!(
            second_req.contains("didYouMean") && second_req.contains("place_icon"),
            "second round must feed didYouMean repair hint back to local LLM"
        );

        // 4d. Mid-stream cancellation via AtomicBool.
        let cancel_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let cancel_port = cancel_listener.local_addr().unwrap().port();
        let cancel_server = thread::spawn(move || {
            let (mut stream, _) = cancel_listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let hdr = "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nConnection: close\r\n\r\n";
            let _ = stream.write_all(hdr.as_bytes());
            let first = format!(
                "{}\n",
                json!({ "message": { "role": "assistant", "content": "partial " }, "done": false })
            );
            let _ = stream.write_all(first.as_bytes());
            let _ = stream.flush();
            // Hold stream open so client cancels mid-stream rather than hitting EOF.
            thread::sleep(Duration::from_millis(600));
        });

        let cancel_flag = Arc::new(AtomicBool::new(false));
        let cancel_for_cb = Arc::clone(&cancel_flag);
        let cancel_cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{cancel_port}"),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:7b".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 4,
            timeout_ms: 10_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let cancel_report = run_local_tool_loop(
            &cancel_cfg,
            "Draw a diagram",
            &repair_exec,
            &cancel_flag,
            move |ev| {
                if matches!(ev, LocalAgentEvent::TextDelta { .. }) {
                    cancel_for_cb.store(true, Ordering::Release);
                }
            },
        )
        .unwrap();
        assert!(cancel_report.cancelled);
        assert_eq!(cancel_report.final_text, "partial ");
        cancel_server.join().unwrap();

        // 4e. Verify RFC 9112 byte-level chunked decoder preserves split multi-byte UTF-8 (`µm`).
        let utf8_msg = "scale 10 µm — α/β";
        let utf8_bytes = utf8_msg.as_bytes();
        // Split right inside the 2-byte UTF-8 `µ` (0xC2 0xB5).
        let mu_pos = utf8_bytes.iter().position(|&b| b == 0xC2).unwrap();
        let split_chunked = encode_chunked(&[&utf8_bytes[..=mu_pos], &utf8_bytes[mu_pos + 1..]]);
        let decoded = decode_http_chunked_bytes(&split_chunked);
        assert_eq!(String::from_utf8(decoded).unwrap(), utf8_msg);

        // 4f. Verify `enrich_tool_failure_hints` produces iconId & nodeId `didYouMean` repair hints.
        let bad_icon_args = json!({ "iconId": "icon_gpcr_recptor", "nodeId": "new_1" });
        let icon_hint = enrich_tool_failure_hints(&bad_icon_args, "ICON_NOT_FOUND", &ctx).unwrap();
        assert_eq!(icon_hint["iconIdDidYouMean"], json!(["icon_gpcr_receptor"]));

        let bad_node_args = json!({
            "from": { "nodeId": "membran_1", "port": "east" },
            "to": { "nodeId": "receptr_1", "port": "west" }
        });
        let node_hint = enrich_tool_failure_hints(&bad_node_args, "NODE_NOT_FOUND", &ctx).unwrap();
        assert_eq!(
            node_hint["nodeIdDidYouMean"]["membran_1"],
            json!(["membrane_1"])
        );
        assert_eq!(
            node_hint["nodeIdDidYouMean"]["receptr_1"],
            json!(["receptor_1"])
        );

        // 4g. Animate mode forbids non-AnimateMotion profile overrides.
        let bad_anim_cfg = LocalToolAgentConfig {
            endpoint_url: "http://127.0.0.1:11434".to_string(),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:14b".to_string(),
            mode: LocalAgentMode::Animate,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: Some(MicroProfile::BuildSchematic),
            max_rounds: 4,
            timeout_ms: 5_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        assert_eq!(
            LocalToolAgentLoop::new(bad_anim_cfg).err().unwrap().code(),
            "FORBIDDEN"
        );
    }

    #[test]
    fn wave3_review3_chunked_sizeline_dos_trailer_crlf_and_wire_caps() {
        // 1. Oversized chunk SizeLine (> 4 KiB without CRLF) on GET /v1/models immediately errors.
        let get_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let get_port = get_listener.local_addr().unwrap().port();
        let get_server = thread::spawn(move || {
            let (mut stream, _) = get_listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let hdr = "HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n";
            let _ = stream.write_all(hdr.as_bytes());
            let junk = vec![b'a'; MAX_CHUNK_HEADER_BYTES + 128];
            let _ = stream.write_all(&junk);
            let _ = stream.flush();
        });
        let get_ep = validate_loopback_endpoint(&format!("http://127.0.0.1:{get_port}")).unwrap();
        let get_err = probe_openai_compat_models(&get_ep, Duration::from_secs(2)).unwrap_err();
        get_server.join().unwrap();
        assert!(
            get_err.to_string().contains("chunk header exceeded"),
            "unexpected GET error: {get_err}"
        );

        // 2. Oversized chunk SizeLine (> 4 KiB) on streaming POST returns LocalHttpError::StreamError.
        let post_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let post_port = post_listener.local_addr().unwrap().port();
        let post_server = thread::spawn(move || {
            let (mut stream, _) = post_listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let hdr = "HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n";
            let _ = stream.write_all(hdr.as_bytes());
            let junk = vec![b'0'; MAX_CHUNK_HEADER_BYTES + 64];
            let _ = stream.write_all(&junk);
            let _ = stream.flush();
        });
        let exec = RevisionTrackingExecutor::new("doc_dos", 0);
        let cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{post_port}"),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:7b".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: None,
            max_rounds: 2,
            timeout_ms: 5_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let err = run_local_tool_loop_typed(
            &cfg,
            "Draw box",
            &exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap_err();
        post_server.join().unwrap();
        assert!(
            matches!(err, LocalHttpError::StreamError(ref m) if m.contains("chunk header exceeded")),
            "expected StreamError on oversized SizeLine, got: {err:?}"
        );

        // 3. Malformed TrailerCrlf (missing \r\n after chunk data) returns explicit StreamError.
        let crlf_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let crlf_port = crlf_listener.local_addr().unwrap().port();
        let crlf_server = thread::spawn(move || {
            let (mut stream, _) = crlf_listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let chunk_data = "{\"message\":{\"content\":\"hi\"},\"done\":false}\n";
            let bad = format!(
                "HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n{:x}\r\n{}XX0\r\n\r\n",
                chunk_data.len(),
                chunk_data
            );
            let _ = stream.write_all(bad.as_bytes());
            let _ = stream.flush();
        });
        let mut cfg_crlf = cfg.clone();
        cfg_crlf.endpoint_url = format!("http://127.0.0.1:{crlf_port}");
        let crlf_err = run_local_tool_loop_typed(
            &cfg_crlf,
            "Draw box",
            &exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap_err();
        crlf_server.join().unwrap();
        assert!(
            matches!(crlf_err, LocalHttpError::StreamError(ref m) if m.contains("missing CRLF trailer")),
            "expected StreamError on malformed TrailerCrlf, got: {crlf_err:?}"
        );

        // 4. Response body >= MAX_RESPONSE_BODY_BYTES returns explicit StreamError without feeding truncated bytes.
        let ovf_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let ovf_port = ovf_listener.local_addr().unwrap().port();
        let ovf_server = thread::spawn(move || {
            let (mut stream, _) = ovf_listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let hdr = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                MAX_RESPONSE_BODY_BYTES + 16
            );
            let _ = stream.write_all(hdr.as_bytes());
            let _ = stream.flush();
        });
        let mut cfg_ovf = cfg;
        cfg_ovf.endpoint_url = format!("http://127.0.0.1:{ovf_port}");
        let ovf_err = run_local_tool_loop_typed(
            &cfg_ovf,
            "Draw box",
            &exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap_err();
        ovf_server.join().unwrap();
        assert!(
            matches!(ovf_err, LocalHttpError::StreamError(ref m) if m.contains("exceeded")),
            "expected StreamError on body overflow, got: {ovf_err:?}"
        );
    }

    #[test]
    fn wave3_review3_max_tool_calls_per_round_sse_char_names_and_bounded_invalid_args() {
        // 1. MAX_TOOL_CALLS_PER_ROUND = 16 enforced on Ollama round with 17 tool calls.
        let cap_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let cap_port = cap_listener.local_addr().unwrap().port();
        let cap_server = thread::spawn(move || {
            let (mut stream, _) = cap_listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let mut calls = Vec::new();
            for i in 0..=MAX_TOOL_CALLS_PER_ROUND {
                calls.push(json!({
                    "id": format!("tc_{i}"),
                    "function": { "name": "get_scene_summary", "arguments": {} }
                }));
            }
            let body = format!(
                "{}\n",
                json!({
                    "message": { "role": "assistant", "content": "", "tool_calls": calls },
                    "done": true
                })
            );
            let resp = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                body.len()
            );
            let _ = stream.write_all(resp.as_bytes());
            let _ = stream.flush();
        });
        let exec = RevisionTrackingExecutor::new("doc_cap", 0);
        let cap_cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{cap_port}"),
            backend: LocalBackendKind::OllamaChat,
            model: "qwen2.5:7b".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: Some(MicroProfile::BuildSchematic),
            max_rounds: 2,
            timeout_ms: 5_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let cap_err = run_local_tool_loop_typed(
            &cap_cfg,
            "Build diagram",
            &exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap_err();
        cap_server.join().unwrap();
        assert!(
            matches!(cap_err, LocalHttpError::StreamError(ref m) if m.contains("MAX_TOOL_CALLS_PER_ROUND")),
            "expected MAX_TOOL_CALLS_PER_ROUND StreamError, got: {cap_err:?}"
        );

        // 2. SSE single-char tool-name chunks (including consecutive identical letters `d`,`d` in `add_text_label`)
        //    accumulate cleanly without dropping repeated chars, AND malformed JSON args > 256 bytes
        //    are truncated to <= 256 bytes in INVALID_ARGUMENTS_JSON summaries.
        let sse_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let sse_port = sse_listener.local_addr().unwrap().port();
        let sse_server = thread::spawn(move || {
            // Round 1: single-char name streaming `"a","d","d","_","t","e","x","t","_","l","a","b","e","l"` + oversized bad JSON
            {
                let (mut stream, _) = sse_listener.accept().unwrap();
                let _ = read_http_request_from_stream(&mut stream);
                let mut sse = String::new();
                for (i, ch) in "add_text_label".chars().enumerate() {
                    let id_field = if i == 0 { "\"id\":\"c_char\"," } else { "" };
                    sse.push_str(&format!(
                        "data: {{\"choices\":[{{\"delta\":{{\"tool_calls\":[{{\"index\":0,{id_field}\"function\":{{\"name\":\"{ch}\"}}}}]}}}}]}}\n\n"
                    ));
                }
                let big_bad = format!("{{not_json_{}", "x".repeat(600));
                sse.push_str(&format!(
                    "data: {{\"choices\":[{{\"delta\":{{\"tool_calls\":[{{\"index\":0,\"function\":{{\"arguments\":{}}}}}]}}}}]}}\n\n",
                    serde_json::to_string(&big_bad).unwrap()
                ));
                sse.push_str("data: [DONE]\n\n");
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{sse}",
                    sse.len()
                );
                let _ = stream.write_all(resp.as_bytes());
                let _ = stream.flush();
            }
            // Round 2: finish cleanly
            {
                let (mut stream, _) = sse_listener.accept().unwrap();
                let _ = read_http_request_from_stream(&mut stream);
                let sse = "data: {\"choices\":[{\"delta\":{\"content\":\"done\"}}]}\n\ndata: [DONE]\n\n";
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{sse}",
                    sse.len()
                );
                let _ = stream.write_all(resp.as_bytes());
                let _ = stream.flush();
            }
        });
        let sse_cfg = LocalToolAgentConfig {
            endpoint_url: format!("http://127.0.0.1:{sse_port}"),
            backend: LocalBackendKind::OpenAiCompatMlx,
            model: "qwen2.5-7b".to_string(),
            mode: LocalAgentMode::Build,
            privacy_tier: PrivacyTier::AirgappedLocalOnly,
            profile_override: Some(MicroProfile::BuildSchematic),
            max_rounds: 3,
            timeout_ms: 5_000,
            temperature: 0.1,
            system_prompt_extra: None,
        };
        let report = run_local_tool_loop(
            &sse_cfg,
            "Add label",
            &exec,
            &AtomicBool::new(false),
            |_| {},
        )
        .unwrap();
        sse_server.join().unwrap();
        assert_eq!(report.tool_history.len(), 1);
        assert_eq!(
            report.tool_history[0].tool_name, "add_text_label",
            "consecutive single-char chunks 'd','d' must not be dropped"
        );
        assert!(!report.tool_history[0].ok);
        // Summary must truncate the 610-byte malformed args to <= 256 bytes!
        assert!(
            report.tool_history[0].result_summary.len() < 320,
            "INVALID_ARGUMENTS_JSON summary must truncate raw args to <= 256 bytes, got len {}",
            report.tool_history[0].result_summary.len()
        );
        assert!(report.tool_history[0].result_summary.ends_with("..."));
    }

    #[test]
    fn r13_hardening_rejects_out_file_leading_zero_port_plus_chunk_and_line_overflow() {
        // 1. MAJOR-2: preflight_report.outFile must be blocked in expand_flat_tool_args
        let ctx = LocalDocumentContext {
            document_id: "doc-1".to_string(),
            rev: 2,
            default_layer_id: Some("main".to_string()),
            known_node_ids: vec![],
            known_icon_ids: vec![],
        };
        let err = expand_flat_tool_args(
            "preflight_report",
            &json!({ "preset": "nature-2col", "outFile": "evil.json" }),
            &ctx,
            0,
        )
        .unwrap_err();
        assert_eq!(err.code(), "FORBIDDEN");
        assert!(err.to_string().contains("outFile"));

        // Without outFile (or with null outFile), preflight_report expands cleanly without outFile key
        let ok = expand_flat_tool_args(
            "preflight_report",
            &json!({ "preset": "nature-2col", "outFile": null }),
            &ctx,
            0,
        )
        .unwrap();
        assert!(ok.get("outFile").is_none());

        // 2. MINOR-2: leading-zero port rejected in validate_loopback_endpoint
        assert!(validate_loopback_endpoint("http://127.0.0.1:011434").is_err());
        assert!(validate_loopback_endpoint("http://localhost:08080").is_err());
        assert!(validate_loopback_endpoint("http://127.0.0.1:11434").is_ok());

        // 3. MINOR-2: RFC 9112 chunk size parser rejects leading '+' / '-'
        assert_eq!(parse_rfc9112_chunk_size(b"1a"), Some(0x1a));
        assert_eq!(parse_rfc9112_chunk_size(b"+10"), None);
        assert_eq!(parse_rfc9112_chunk_size(b"-1"), None);
        assert_eq!(parse_rfc9112_chunk_size(b""), None);

        // 4. MAJOR-1: strip_proxy_env_for_loopback removes proxy vars & pins NO_PROXY
        #[cfg(unix)]
        {
            let mut cmd = std::process::Command::new("/bin/sh");
            cmd.args([
                "-c",
                "printf 'HP=%s|HSP=%s|AP=%s|hp=%s|hsp=%s|ap=%s|NP=%s|np=%s' \"$HTTP_PROXY\" \"$HTTPS_PROXY\" \"$ALL_PROXY\" \"$http_proxy\" \"$https_proxy\" \"$all_proxy\" \"$NO_PROXY\" \"$no_proxy\"",
            ]);
            cmd.env("HTTP_PROXY", "http://evil.proxy:8080")
                .env("HTTPS_PROXY", "http://evil.proxy:8080")
                .env("ALL_PROXY", "socks5://evil.proxy:1080")
                .env("http_proxy", "http://evil.proxy:8080")
                .env("https_proxy", "http://evil.proxy:8080")
                .env("all_proxy", "socks5://evil.proxy:1080");
            strip_proxy_env_for_loopback(&mut cmd);
            let out = cmd.output().unwrap();
            let text = String::from_utf8_lossy(&out.stdout);
            assert_eq!(
                text,
                "HP=|HSP=|AP=|hp=|hsp=|ap=|NP=127.0.0.1,localhost,::1|np=127.0.0.1,localhost,::1"
            );
        }

        // 5. MINOR-2: streaming line > MAX_STREAM_LINE_BYTES returns StreamError instead of truncating
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let port = listener.local_addr().unwrap().port();
        let srv = thread::spawn(move || {
            let (mut stream, _) = listener.accept().unwrap();
            let _ = read_http_request_from_stream(&mut stream);
            let huge = "a".repeat(MAX_STREAM_LINE_BYTES + 128);
            let body = format!("{huge}\n");
            let resp = format!(
                "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                body.len()
            );
            let _ = stream.write_all(resp.as_bytes());
            let _ = stream.flush();
        });
        let ep = validate_loopback_endpoint(&format!("http://127.0.0.1:{port}")).unwrap();
        let err = loopback_http_post_streaming(
            &ep,
            "/api/chat",
            "{}",
            Instant::now() + Duration::from_secs(5),
            &AtomicBool::new(false),
            |_| Ok(false),
        )
        .unwrap_err();
        srv.join().unwrap();
        assert!(
            matches!(err, LocalHttpError::StreamError(ref msg) if msg.contains("streaming line exceeded")),
            "expected StreamError on >512 KiB line, got {err:?}"
        );
    }
}
