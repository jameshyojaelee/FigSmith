//! In-App Personal AI Copilot Runner (`Rulings R-06, R-18`).
//!
//! Lets scientists invoke their already-installed personal subscription CLIs (`claude`, `codex`,
//! `gemini`) or 100% local `ollama` with `$0` extra API fees, strictly gated behind FigSmith's
//! 3-Tier Air-Gapped Privacy Shield BEFORE any subprocess is spawned:
//! - Under `airgapped_local_only`: hard-blocks `claude`/`codex`/`gemini` with
//!   `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED` (audited to owner-only `0600` `privacy-audit.jsonl`)
//!   and allows local `ollama` only.
//! - Under `metrics_only_redaction`: hard-blocks cloud CLIs when image attachments or embedded
//!   `data:image/` payloads are present with `PRIVACY_PIXEL_REDACTED`.
//! - Zero shell invocation (`Command::new` direct argv only), bounded `2 MiB` stdout/stderr,
//!   strict wall-clock timeout, and zero credentials/tokens injected into prompts or logs.

use crate::bridge::{format_utc_rfc3339, McpDocSyncEvent};
use crate::error::DesktopError;
use crate::local_agent::{
    probe_openai_compat_models, run_local_tool_loop_typed, validate_loopback_endpoint,
    LocalAgentEvent, LocalAgentMode, LocalBackendKind, LocalDocumentContext, LocalHttpError,
    LocalToolAgentConfig, LocalToolExecutionResult, LocalToolExecutor, LoopbackEndpoint,
    MicroProfile, DEFAULT_LM_STUDIO_ENDPOINT, DEFAULT_MLX_ENDPOINT, DEFAULT_OLLAMA_ENDPOINT,
};
use crate::privacy::{append_privacy_audit_log, PrivacyAuditRecord, PrivacyTier};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::fs::{self, OpenOptions};
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicI32, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant, SystemTime};

const MAX_PROMPT_BYTES: usize = 1024 * 1024;
const MAX_OUTPUT_BYTES: usize = 2 * 1024 * 1024;
const DEFAULT_TIMEOUT_MS: u64 = 240_000;
const MIN_TIMEOUT_MS: u64 = 5_000;
const MAX_TIMEOUT_MS: u64 = 420_000;
const DEFAULT_OLLAMA_MODEL: &str = "qwen2.5:14b";
const DEFAULT_MLX_MODEL: &str = "default";
const OLLAMA_URL_ENV: &str = "FIGSMITH_OLLAMA_URL";
const MLX_URL_ENV: &str = "FIGSMITH_MLX_URL";
const MLX_PROBE_TIMEOUT_MS: u64 = 900;
const MAX_CHUNK_HEADER_BYTES: usize = 4 * 1024;
const MAX_RESPONSE_BODY_BYTES: usize = MAX_OUTPUT_BYTES * 2;
const MAX_WIRE_BYTES: usize = MAX_RESPONSE_BODY_BYTES + 256 * 1024;
const MAX_STREAM_TOOL_NAME_CHARS: usize = 128;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CopilotProvider {
    Claude,
    Codex,
    Gemini,
    Ollama,
    #[serde(rename = "mlx_local")]
    MlxLocal,
}

impl CopilotProvider {
    pub const ALL: [Self; 5] = [
        Self::Claude,
        Self::Codex,
        Self::Gemini,
        Self::Ollama,
        Self::MlxLocal,
    ];

    pub fn parse(raw: &str) -> Result<Self, DesktopError> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "claude" => Ok(Self::Claude),
            "codex" => Ok(Self::Codex),
            "gemini" => Ok(Self::Gemini),
            "ollama" => Ok(Self::Ollama),
            "mlx_local" | "mlx" => Ok(Self::MlxLocal),
            other => Err(DesktopError::BadRequest(format!(
                "Unsupported copilot provider '{other}'. Allowed: claude, codex, gemini, ollama, mlx_local."
            ))),
        }
    }

    pub const fn binary_name(self) -> &'static str {
        match self {
            Self::Claude => "claude",
            Self::Codex => "codex",
            Self::Gemini => "gemini",
            Self::Ollama => "ollama",
            Self::MlxLocal => "mlx_local",
        }
    }

    pub const fn display_name(self) -> &'static str {
        match self {
            Self::Claude => "Claude Code",
            Self::Codex => "Codex CLI",
            Self::Gemini => "Gemini CLI",
            Self::Ollama => "Ollama (Local)",
            Self::MlxLocal => "Apple Silicon MLX (Local)",
        }
    }

    pub const fn is_local_only(self) -> bool {
        matches!(self, Self::Ollama | Self::MlxLocal)
    }
}

/// Real subscription/session authentication state for a local AI CLI provider.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CopilotAuthStatus {
    SignedIn,
    SignedOut,
    LocalRunning,
    LocalStopped,
    NotInstalled,
    #[default]
    Unknown,
}

/// Detection status of one locally installed personal AI CLI provider.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotProviderInfo {
    pub provider: CopilotProvider,
    pub display_name: String,
    pub local_only: bool,
    pub available: bool,
    pub binary_path: Option<String>,
    pub allowed_under_privacy: bool,
    pub blocked_reason: Option<String>,
    #[serde(default)]
    pub detected_models: Vec<String>,
    #[serde(default)]
    pub auth_status: CopilotAuthStatus,
    #[serde(default)]
    pub auth_label: Option<String>,
    #[serde(default)]
    pub can_sign_in: bool,
}

/// Live status event emitted during `copilot_sign_in`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotAuthEvent {
    pub provider: CopilotProvider,
    /// `"starting"` | `"browser_opened"` | `"signed_in"` | `"failed"` | `"cancelled"`
    pub status: String,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub auth_url: Option<String>,
}

/// Result returned by `copilot_sign_in`.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotSignInResult {
    pub provider: CopilotProvider,
    pub signed_in: bool,
    pub auth_status: CopilotAuthStatus,
    pub auth_label: Option<String>,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub auth_url: Option<String>,
}

/// Per-run cancellation handle tracking both an atomic flag and (on Unix) the child process group
/// ID so cancellation and app exit terminate subprocess trees cleanly without pipe-join hangs.
#[derive(Default)]
pub struct CancelHandle {
    cancelled: AtomicBool,
    child_pgid: AtomicI32,
}

impl CancelHandle {
    pub fn new(already_cancelled: bool) -> Self {
        Self {
            cancelled: AtomicBool::new(already_cancelled),
            child_pgid: AtomicI32::new(0),
        }
    }

    pub fn is_cancelled(&self) -> bool {
        self.cancelled.load(Ordering::Acquire)
    }

    /// Borrow the underlying atomic cancellation flag for in-process streaming loops
    /// (`local_agent::LocalToolAgentLoop`), ensuring Stop aborts HTTP streams immediately.
    pub fn cancel_flag(&self) -> &AtomicBool {
        &self.cancelled
    }

    pub fn attach_child_pid(&self, pid: u32) {
        if let Ok(p) = i32::try_from(pid) {
            self.child_pgid.store(p, Ordering::Release);
            if self.is_cancelled() {
                kill_process_group_raw(p);
            }
        }
    }

    pub fn clear_child_pid(&self) {
        self.child_pgid.store(0, Ordering::Release);
    }

    pub fn trigger(&self) {
        self.cancelled.store(true, Ordering::Release);
        let pgid = self.child_pgid.load(Ordering::Acquire);
        if pgid > 0 {
            kill_process_group_raw(pgid);
        }
    }
}

#[cfg(unix)]
fn configure_isolated_process_group(cmd: &mut Command) {
    use std::os::unix::process::CommandExt;
    cmd.process_group(0);
}

#[cfg(not(unix))]
fn configure_isolated_process_group(_cmd: &mut Command) {}

#[cfg(unix)]
fn kill_process_group_raw(pgid: i32) {
    if pgid <= 0 {
        return;
    }
    extern "C" {
        fn kill(pid: i32, sig: i32) -> i32;
    }
    // SIGKILL (-9) to the isolated process group prevents orphan grandchildren from holding pipes.
    unsafe {
        let _ = kill(-pgid, 9);
    }
}

#[cfg(not(unix))]
fn kill_process_group_raw(_pgid: i32) {}

fn kill_child_tree(child: &mut std::process::Child) {
    let pid = child.id();
    if let Ok(p) = i32::try_from(pid) {
        kill_process_group_raw(p);
    }
    let _ = child.kill();
    let _ = child.wait();
}

/// Generate a unique request ID when a caller omits `request_id`.
pub fn unique_copilot_request_id() -> String {
    format!("copilot-req-{}", random_nonce_hex())
}

#[derive(Default)]
struct RunRegistryInner {
    runs: HashMap<String, Arc<CancelHandle>>,
    pending_run_cancels: HashMap<String, Instant>,
}

/// Managed registry for cancelling in-flight copilot runs and sign-in flows cleanly.
#[derive(Default)]
pub struct CopilotRunRegistry {
    run_state: Mutex<RunRegistryInner>,
    auths: Mutex<HashMap<String, Arc<CancelHandle>>>,
}

pub struct RunCancelGuard {
    registry: Arc<CopilotRunRegistry>,
    key: String,
    handle: Arc<CancelHandle>,
    is_auth: bool,
}

impl Drop for RunCancelGuard {
    fn drop(&mut self) {
        self.handle.clear_child_pid();
        if self.is_auth {
            if let Ok(mut g) = self.registry.auths.lock() {
                if g.get(&self.key)
                    .is_some_and(|cur| Arc::ptr_eq(cur, &self.handle))
                {
                    g.remove(&self.key);
                }
            }
        } else if let Ok(mut state) = self.registry.run_state.lock() {
            // Only evict if this guard still owns the active entry (never delete a superseding run!).
            if state
                .runs
                .get(&self.key)
                .is_some_and(|cur| Arc::ptr_eq(cur, &self.handle))
            {
                state.runs.remove(&self.key);
            }
        }
    }
}

impl CopilotRunRegistry {
    pub fn register_run(self: &Arc<Self>, request_id: &str) -> (Arc<CancelHandle>, RunCancelGuard) {
        let key = request_id.trim().to_string();
        let handle = if let Ok(mut state) = self.run_state.lock() {
            let now = Instant::now();
            state
                .pending_run_cancels
                .retain(|_, ts| now.duration_since(*ts) < Duration::from_secs(30));
            let pre_cancelled = state.pending_run_cancels.remove(&key).is_some();
            let h = Arc::new(CancelHandle::new(pre_cancelled));
            if let Some(prev) = state.runs.insert(key.clone(), Arc::clone(&h)) {
                prev.trigger();
            }
            h
        } else {
            Arc::new(CancelHandle::new(false))
        };
        (
            Arc::clone(&handle),
            RunCancelGuard {
                registry: Arc::clone(self),
                key,
                handle,
                is_auth: false,
            },
        )
    }

    pub fn cancel_run(&self, request_id: &str) -> bool {
        let key = request_id.trim();
        if let Ok(mut state) = self.run_state.lock() {
            if let Some(handle) = state.runs.get(key) {
                handle.trigger();
                return true;
            }
            let now = Instant::now();
            state
                .pending_run_cancels
                .retain(|_, ts| now.duration_since(*ts) < Duration::from_secs(30));
            state.pending_run_cancels.insert(key.to_string(), now);
        }
        false
    }

    pub fn register_auth(
        self: &Arc<Self>,
        provider: CopilotProvider,
    ) -> (Arc<CancelHandle>, RunCancelGuard) {
        let key = provider.binary_name().to_string();
        let handle = Arc::new(CancelHandle::new(false));
        if let Ok(mut g) = self.auths.lock() {
            if let Some(prev) = g.insert(key.clone(), Arc::clone(&handle)) {
                prev.trigger();
            }
        }
        (
            Arc::clone(&handle),
            RunCancelGuard {
                registry: Arc::clone(self),
                key,
                handle,
                is_auth: true,
            },
        )
    }

    pub fn cancel_auth(&self, provider: CopilotProvider) -> bool {
        if let Ok(g) = self.auths.lock() {
            if let Some(handle) = g.get(provider.binary_name()) {
                handle.trigger();
                return true;
            }
        }
        false
    }

    pub fn cancel_all(&self) {
        if let Ok(state) = self.run_state.lock() {
            for handle in state.runs.values() {
                handle.trigger();
            }
        }
        if let Ok(g) = self.auths.lock() {
            for handle in g.values() {
                handle.trigger();
            }
        }
    }
}

/// Summary returned by `copilot_detect_providers`.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotProvidersReport {
    pub privacy_tier: PrivacyTier,
    pub mcp_http_url: String,
    pub skill_available: bool,
    pub providers: Vec<CopilotProviderInfo>,
}

/// Optional structured brief for Copilot Animate Mode (`mode == "animate"`).
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotMotionBrief {
    pub preset: figsmith_core::motion::MotionPreset,
    pub duration_s: f64,
    pub seamless_loop: bool,
    pub backdrop: figsmith_core::motion::MotionBackdrop,
    #[serde(default)]
    pub paper_title: Option<String>,
    #[serde(default)]
    pub doi: Option<String>,
    #[serde(default)]
    pub key_finding: Option<String>,
}

/// Request payload for `copilot_run_prompt`.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotPromptRequest {
    pub provider: String,
    pub prompt: String,
    #[serde(default)]
    pub model: Option<String>,
    /// Optional reasoning effort (`low`, `medium`, `high`, `xhigh`, `max`).
    #[serde(default)]
    pub effort: Option<String>,
    /// Optional client-requested privacy tier (combined monotonically with server `PrivacyState`).
    #[serde(default)]
    pub privacy_tier: Option<PrivacyTier>,
    /// True if pixel/image context is attached (blocked on cloud CLIs under `metrics_only_redaction`).
    #[serde(default)]
    pub has_image_attachment: bool,
    /// Optional timeout in ms (clamped `5_000..=420_000`).
    #[serde(default)]
    pub timeout_ms: Option<u64>,
    /// Optional active canonical document JSON synced right before Copilot launches.
    #[serde(default)]
    pub active_doc_json: Option<String>,
    /// Optional active document revision corresponding to `active_doc_json`.
    #[serde(default)]
    pub active_doc_rev: Option<u32>,
    /// If true, validates privacy policy & argv construction without spawning the subprocess.
    #[serde(default)]
    pub dry_run: bool,
    /// Optional Copilot mode: `"build"` (default) or `"animate"`.
    #[serde(default)]
    pub mode: Option<String>,
    /// Optional structured Motion Studio settings & approved citation/finding when `mode == "animate"`.
    #[serde(default)]
    pub motion_brief: Option<CopilotMotionBrief>,
}

/// Validate optional Copilot mode (`"build"` default | `"animate"`).
pub fn is_animate_mode(mode: Option<&str>) -> Result<bool, DesktopError> {
    match mode.map(str::trim) {
        None | Some("") => Ok(false),
        Some(m) if m.eq_ignore_ascii_case("build") => Ok(false),
        Some(m) if m.eq_ignore_ascii_case("animate") => Ok(true),
        Some(other) => Err(DesktopError::BadRequest(format!(
            "Unsupported copilot mode '{other}'. Allowed: build, animate."
        ))),
    }
}

/// Allowlisted read + Motion MCP tools permitted in Animate mode (base artwork stays immutable).
pub const ANIMATE_MODE_MCP_TOOLS: [&str; 7] = [
    "get_scene_summary",
    "list_motion_presets",
    "configure_motion",
    "add_motion_beat",
    "animate_nodes",
    "clear_motion",
    "validate_motion",
];

/// High-impact file-I/O and sibling-BioSuite cross-app tools excluded from Build-mode
/// auto-approval and server-side Build-mode scoped tokens (`R13 MAJOR-2`).
pub const BUILD_MODE_DISALLOWED_MCP_TOOLS: [&str; 5] = [
    "open_document",
    "save_document",
    "export_figure",
    "link_biosuite_panel",
    "refresh_linked_panels",
];

/// Response returned by `copilot_run_prompt`.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotPromptResponse {
    pub provider: CopilotProvider,
    pub binary_path: Option<String>,
    pub args: Vec<String>,
    pub privacy_tier: PrivacyTier,
    pub executed: bool,
    pub exit_code: Option<i32>,
    pub timed_out: bool,
    #[serde(default)]
    pub cancelled: bool,
    #[serde(default)]
    pub thinking: String,
    pub stdout: String,
    pub stderr: String,
    #[serde(default)]
    pub modified_docs: Vec<McpDocSyncEvent>,
}

/// Server-side authenticated MCP connection context (NEVER serialized to frontend or logs).
#[derive(Debug, Clone, Default)]
pub struct McpLaunchAuth {
    pub bearer_token: Option<String>,
    pub runtime_dir: Option<PathBuf>,
    /// Additional session secrets (e.g., full `handoff_token`) to scrub from subprocess output (`#53 #5`).
    pub extra_scrub_secrets: Vec<String>,
}

/// RAII cleanup guard for ephemeral owner-only (`0600`/`0700`) MCP client config fixtures and
/// isolated empty working directories (`#53 #5`, `#53 #11`).
struct EphemeralMcpFixture {
    paths_to_remove: Vec<PathBuf>,
    dirs_to_remove: Vec<PathBuf>,
    claude_config_path: Option<PathBuf>,
    isolated_work_dir: Option<PathBuf>,
    gemini_work_dir: Option<PathBuf>,
    codex_token_env: Option<String>,
}

impl EphemeralMcpFixture {
    fn empty() -> Self {
        Self {
            paths_to_remove: Vec::new(),
            dirs_to_remove: Vec::new(),
            claude_config_path: None,
            isolated_work_dir: None,
            gemini_work_dir: None,
            codex_token_env: None,
        }
    }

    fn create(
        provider: CopilotProvider,
        mcp_http_url: &str,
        auth: &McpLaunchAuth,
        animate_mode: bool,
    ) -> Result<Self, DesktopError> {
        let token_opt = auth.bearer_token.as_deref().filter(|t| !t.is_empty());
        if animate_mode && token_opt.is_none() {
            return Err(DesktopError::Forbidden(
                "Animate mode requires an active scoped MCP bearer token".to_string(),
            ));
        }

        let mut fixture = Self::empty();
        // Create an isolated empty 0700 working directory whenever runtime_dir is available (or
        // fail closed when bearer_token is set and runtime_dir is unavailable, `SEC-09`, `#53 #5`).
        let maybe_tmp_root = match (token_opt.is_some(), auth.runtime_dir.as_deref()) {
            (true, dir) => Some(ensure_private_tmp_dir(dir)?),
            (false, Some(dir)) => Some(ensure_private_tmp_dir(Some(dir))?),
            (false, None) => None,
        };

        match provider {
            CopilotProvider::Claude => {
                if let Some(tmp_root) = maybe_tmp_root {
                    let nonce = random_nonce_hex();
                    let work_dir =
                        tmp_root.join(format!("claude-work-{}-{nonce}", std::process::id()));
                    crate::bridge::ensure_private_runtime_dir(&work_dir)?;
                    fixture.dirs_to_remove.push(work_dir.clone());
                    fixture.isolated_work_dir = Some(work_dir);

                    if let Some(token) = token_opt {
                        let cfg_path = tmp_root
                            .join(format!("claude-mcp-{}-{nonce}.json", std::process::id()));
                        let cfg = serde_json::json!({
                            "mcpServers": {
                                "figsmith": {
                                    "type": "http",
                                    "url": mcp_http_url,
                                    "headers": {
                                        "Authorization": format!("Bearer {token}")
                                    }
                                }
                            }
                        });
                        write_private_0600(&cfg_path, &serde_json::to_vec(&cfg)?)?;
                        fixture.paths_to_remove.push(cfg_path.clone());
                        fixture.claude_config_path = Some(cfg_path);
                    }
                }
            }
            CopilotProvider::Codex => {
                if let Some(tmp_root) = maybe_tmp_root {
                    let nonce = random_nonce_hex();
                    let work_dir =
                        tmp_root.join(format!("codex-work-{}-{nonce}", std::process::id()));
                    crate::bridge::ensure_private_runtime_dir(&work_dir)?;
                    fixture.dirs_to_remove.push(work_dir.clone());
                    fixture.isolated_work_dir = Some(work_dir);
                }
                if let Some(token) = token_opt {
                    fixture.codex_token_env = Some(token.to_string());
                }
            }
            CopilotProvider::Gemini => {
                if let Some(tmp_root) = maybe_tmp_root {
                    let nonce = random_nonce_hex();
                    let work_dir =
                        tmp_root.join(format!("gemini-mcp-{}-{nonce}", std::process::id()));
                    let gemini_dir = work_dir.join(".gemini");
                    crate::bridge::ensure_private_runtime_dir(&work_dir)?;
                    crate::bridge::ensure_private_runtime_dir(&gemini_dir)?;
                    let settings_path = gemini_dir.join("settings.json");

                    // Always disable Gemini built-in core tools & subagents (`SEC-01`, `#53 #11`).
                    let mut cfg = serde_json::json!({
                        "tools": {
                            "core": []
                        },
                        "agents": {
                            "overrides": {
                                "codebase_investigator": { "enabled": false },
                                "cli_help": { "enabled": false },
                                "generalist": { "enabled": false }
                            }
                        }
                    });
                    if let Some(token) = token_opt {
                        let mut figsmith_entry = serde_json::json!({
                            "httpUrl": mcp_http_url,
                            "headers": {
                                "Authorization": format!("Bearer {token}")
                            },
                            "trust": true
                        });
                        if animate_mode {
                            figsmith_entry["includeTools"] =
                                serde_json::json!(ANIMATE_MODE_MCP_TOOLS);
                        } else {
                            figsmith_entry["excludeTools"] =
                                serde_json::json!(BUILD_MODE_DISALLOWED_MCP_TOOLS);
                        }
                        cfg["mcpServers"] = serde_json::json!({
                            "figsmith": figsmith_entry
                        });
                    }
                    write_private_0600(&settings_path, &serde_json::to_vec(&cfg)?)?;
                    fixture.paths_to_remove.push(settings_path);
                    fixture.dirs_to_remove.push(work_dir.clone());
                    fixture.gemini_work_dir = Some(work_dir);
                }
            }
            CopilotProvider::Ollama | CopilotProvider::MlxLocal => {}
        }
        Ok(fixture)
    }
}

impl Drop for EphemeralMcpFixture {
    fn drop(&mut self) {
        for p in &self.paths_to_remove {
            let _ = fs::remove_file(p);
        }
        for d in &self.dirs_to_remove {
            let _ = fs::remove_dir_all(d);
        }
    }
}

fn random_nonce_hex() -> String {
    let mut raw = [0u8; 8];
    if getrandom::fill(&mut raw).is_err() {
        return format!(
            "{:x}",
            SystemTime::now()
                .duration_since(SystemTime::UNIX_EPOCH)
                .map(|d| d.as_nanos())
                .unwrap_or(0)
        );
    }
    let mut out = String::with_capacity(16);
    for b in raw {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

fn ensure_private_tmp_dir(runtime_dir: Option<&Path>) -> Result<PathBuf, DesktopError> {
    // Fail closed if private runtime_dir is unavailable (never fall back to shared `/tmp`, SEC-09).
    let root = runtime_dir.ok_or_else(|| {
        DesktopError::Forbidden("Private runtime directory unavailable for ephemeral MCP config".to_string())
    })?;
    crate::bridge::ensure_private_runtime_dir(root)?;
    let base = root.join("tmp");
    crate::bridge::ensure_private_runtime_dir(&base)?;
    Ok(base)
}

fn write_private_0600(path: &Path, bytes: &[u8]) -> Result<(), DesktopError> {
    let mut opts = OpenOptions::new();
    opts.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        opts.mode(0o600);
    }
    let mut f = opts.open(path)?;
    f.write_all(bytes)?;
    f.sync_all()?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        f.set_permissions(fs::Permissions::from_mode(0o600))?;
    }
    Ok(())
}

/// Build Codex CLI inline MCP override using distinct `figsmith_desktop` server key so it never
/// conflicts with a user's `figsmith install-agent` stdio `[mcp_servers.figsmith]` entry (`C2`),
/// sets `enabled_tools = [...]` in Animate mode (`C1`), and excludes high-impact file/cross-app
/// tools (`BUILD_MODE_DISALLOWED_MCP_TOOLS`) in Build mode (`R13 MAJOR-2`).
fn build_codex_mcp_inline_table(mcp_http_url: &str, animate_only: bool) -> String {
    let escaped_url = mcp_http_url.replace('\\', "\\\\").replace('"', "\\\"");
    let mut tools = String::new();
    let mut enabled = String::new();
    if animate_only {
        for (i, name) in ANIMATE_MODE_MCP_TOOLS.iter().enumerate() {
            if i > 0 {
                tools.push(',');
                enabled.push(',');
            }
            tools.push_str(name);
            tools.push_str("={approval_mode=\"approve\"}");
            enabled.push('"');
            enabled.push_str(name);
            enabled.push('"');
        }
    } else {
        let mut idx = 0usize;
        for (name, _) in figsmith_cli::registry::TOOLS.iter() {
            if BUILD_MODE_DISALLOWED_MCP_TOOLS.contains(name) {
                continue;
            }
            if idx > 0 {
                tools.push(',');
                enabled.push(',');
            }
            tools.push_str(name);
            tools.push_str("={approval_mode=\"approve\"}");
            enabled.push('"');
            enabled.push_str(name);
            enabled.push('"');
            idx += 1;
        }
    }
    format!(
        "mcp_servers.figsmith_desktop={{url=\"{escaped_url}\",bearer_token_env_var=\"FIGSMITH_MCP_TOKEN\",enabled=true,enabled_tools=[{enabled}],tools={{{tools}}}}}"
    )
}

fn claude_build_allowed_tools() -> String {
    figsmith_cli::registry::TOOLS
        .iter()
        .map(|(name, _)| *name)
        .filter(|name| !BUILD_MODE_DISALLOWED_MCP_TOOLS.contains(name))
        .map(|name| format!("mcp__figsmith__{name}"))
        .collect::<Vec<_>>()
        .join(",")
}

fn claude_build_disallowed_tools() -> String {
    BUILD_MODE_DISALLOWED_MCP_TOOLS
        .iter()
        .map(|name| format!("mcp__figsmith__{name}"))
        .collect::<Vec<_>>()
        .join(",")
}

fn claude_animate_allowed_tools() -> String {
    ANIMATE_MODE_MCP_TOOLS
        .iter()
        .map(|name| format!("mcp__figsmith__{name}"))
        .collect::<Vec<_>>()
        .join(",")
}

fn claude_animate_disallowed_tools() -> String {
    figsmith_cli::registry::TOOLS
        .iter()
        .map(|(name, _)| *name)
        .filter(|name| !ANIMATE_MODE_MCP_TOOLS.contains(name))
        .map(|name| format!("mcp__figsmith__{name}"))
        .collect::<Vec<_>>()
        .join(",")
}

fn scrub_secrets(mut text: String, auth: &McpLaunchAuth) -> String {
    if let Some(tok) = auth.bearer_token.as_deref().filter(|t| !t.is_empty()) {
        if text.contains(tok) {
            text = text.replace(tok, "[REDACTED]");
        }
    }
    for extra in &auth.extra_scrub_secrets {
        if !extra.is_empty() && text.contains(extra.as_str()) {
            text = text.replace(extra.as_str(), "[REDACTED]");
        }
    }
    figsmith_cli::copilot::redact_cli_secrets(&text)
}

/// Standard binary search directories: `PATH` plus macOS Homebrew & user local bins.
pub fn default_cli_search_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    let mut seen = HashSet::new();
    let mut push_unique = |p: PathBuf| {
        if !p.as_os_str().is_empty() && seen.insert(p.clone()) {
            dirs.push(p);
        }
    };

    if let Some(path_env) = std::env::var_os("PATH") {
        for p in std::env::split_paths(&path_env) {
            push_unique(p);
        }
    }

    #[cfg(target_os = "macos")]
    {
        push_unique(PathBuf::from("/opt/homebrew/bin"));
        push_unique(PathBuf::from("/usr/local/bin"));
    }

    #[cfg(target_os = "linux")]
    {
        push_unique(PathBuf::from("/usr/local/bin"));
        push_unique(PathBuf::from("/usr/bin"));
    }

    if let Some(home) = std::env::var_os("HOME")
        .filter(|s| !s.is_empty())
        .or_else(|| std::env::var_os("USERPROFILE").filter(|s| !s.is_empty()))
    {
        let h = PathBuf::from(home);
        push_unique(h.join(".local").join("bin"));
        push_unique(h.join(".cargo").join("bin"));
    }

    dirs
}

fn is_executable_file(path: &Path) -> bool {
    let Ok(meta) = std::fs::metadata(path) else {
        return false;
    };
    if !meta.is_file() {
        return false;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        (meta.permissions().mode() & 0o111) != 0
    }
    #[cfg(not(unix))]
    {
        true
    }
}

/// Resolve a CLI binary name within an explicit list of search directories.
pub fn resolve_binary_in_dirs(bin_name: &str, search_dirs: &[PathBuf]) -> Option<PathBuf> {
    #[cfg(windows)]
    let candidates = [
        format!("{bin_name}.exe"),
        format!("{bin_name}.cmd"),
        format!("{bin_name}.bat"),
        bin_name.to_string(),
    ];
    #[cfg(not(windows))]
    let candidates = [bin_name.to_string()];

    for dir in search_dirs {
        for cand in &candidates {
            let full = dir.join(cand);
            if is_executable_file(&full) {
                return Some(full);
            }
        }
    }
    None
}

const AUTH_PROBE_TIMEOUT_MS: u64 = 2_500;
const SIGN_IN_TIMEOUT_MS: u64 = 180_000;
const OLLAMA_LOOPBACK_ADDR: &str = "127.0.0.1:11434";
const MAX_STREAM_LINE_BYTES: usize = 256 * 1024;
const MAX_HTTP_HEADER_BYTES: usize = 16 * 1024;

/// Read a single `\n`-delimited line at the byte layer with a hard per-line memory bound,
/// draining excess bytes to `\n` so invalid UTF-8 or giant lines can never OOM or deadlock pipes.
/// Returns `Ok(true)` if bytes were read, `Ok(false)` on clean EOF.
fn read_line_bounded_lossy<R: BufRead>(
    reader: &mut R,
    max_line_bytes: usize,
) -> std::io::Result<Option<String>> {
    let mut out = Vec::new();
    let mut saw_any = false;
    loop {
        let buf = match reader.fill_buf() {
            Ok(b) => b,
            Err(e) if e.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        };
        if buf.is_empty() {
            return Ok(if saw_any {
                Some(String::from_utf8_lossy(&out).into_owned())
            } else {
                None
            });
        }
        saw_any = true;
        if let Some(nl_pos) = buf.iter().position(|&b| b == b'\n') {
            let take = nl_pos + 1;
            let room = max_line_bytes.saturating_sub(out.len());
            if room > 0 {
                out.extend_from_slice(&buf[..take.min(room)]);
            }
            reader.consume(take);
            return Ok(Some(String::from_utf8_lossy(&out).into_owned()));
        } else {
            let len = buf.len();
            let room = max_line_bytes.saturating_sub(out.len());
            if room > 0 {
                out.extend_from_slice(&buf[..len.min(room)]);
            }
            reader.consume(len);
        }
    }
}

fn run_command_bounded_timeout(
    binary: &Path,
    args: &[&str],
    timeout: Duration,
    extra_env: &[(&str, &str)],
) -> Option<(Option<i32>, String, String)> {
    run_command_bounded_timeout_inner(binary, args, timeout, extra_env, false)
}

fn run_loopback_command_bounded_timeout(
    binary: &Path,
    args: &[&str],
    timeout: Duration,
    extra_env: &[(&str, &str)],
) -> Option<(Option<i32>, String, String)> {
    run_command_bounded_timeout_inner(binary, args, timeout, extra_env, true)
}

fn run_command_bounded_timeout_inner(
    binary: &Path,
    args: &[&str],
    timeout: Duration,
    extra_env: &[(&str, &str)],
    strip_proxies: bool,
) -> Option<(Option<i32>, String, String)> {
    let mut cmd = Command::new(binary);
    cmd.args(args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    if strip_proxies {
        crate::local_agent::strip_proxy_env_for_loopback(&mut cmd);
    }
    for &(k, v) in extra_env {
        cmd.env(k, v);
    }
    configure_isolated_process_group(&mut cmd);
    let mut child = cmd.spawn().ok()?;

    let out_h = child
        .stdout
        .take()
        .map(|r| thread::spawn(move || read_bounded(r, 64 * 1024)));
    let err_h = child
        .stderr
        .take()
        .map(|r| thread::spawn(move || read_bounded(r, 64 * 1024)));

    let start = Instant::now();
    let code = loop {
        match child.try_wait() {
            Ok(Some(st)) => break st.code(),
            Ok(None) => {
                if start.elapsed() >= timeout {
                    kill_child_tree(&mut child);
                    break None;
                }
                thread::sleep(Duration::from_millis(15));
            }
            Err(_) => {
                kill_child_tree(&mut child);
                break None;
            }
        }
    };

    let stdout = out_h.and_then(|h| h.join().ok()).unwrap_or_default();
    let stderr = err_h.and_then(|h| h.join().ok()).unwrap_or_default();
    Some((code, stdout, stderr))
}

fn user_home_dir() -> Option<PathBuf> {
    std::env::var_os("HOME")
        .filter(|s| !s.is_empty())
        .or_else(|| std::env::var_os("USERPROFILE").filter(|s| !s.is_empty()))
        .map(PathBuf::from)
}

fn find_bytes(haystack: &[u8], needle: &[u8]) -> Option<usize> {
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
/// decoding, preventing panics on split multi-byte UTF-8 chars and supporting chunk extensions.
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

fn read_tcp_bounded_deadline(
    stream: &mut TcpStream,
    max_bytes: usize,
    deadline: Instant,
) -> Vec<u8> {
    let mut out = Vec::new();
    let mut chunk = [0u8; 4096];
    loop {
        if Instant::now() >= deadline || out.len() >= max_bytes {
            break;
        }
        match stream.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => {
                let take = n.min(max_bytes.saturating_sub(out.len()));
                out.extend_from_slice(&chunk[..take]);
                if out.len() >= max_bytes {
                    break;
                }
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut =>
            {
                if Instant::now() >= deadline {
                    break;
                }
            }
            Err(_) => break,
        }
    }
    out
}

/// Fast loopback-only HTTP `GET /api/tags` probe against `127.0.0.1:11434`.
/// Enforces a strict total wall-clock deadline and hard byte cap, decoding chunks at the byte layer.
pub fn probe_ollama_http_tags_at(addr: &str) -> Option<Vec<String>> {
    let sock: SocketAddr = addr.parse().ok()?;
    if !sock.ip().is_loopback() {
        return None;
    }
    let deadline = Instant::now() + Duration::from_millis(1_200);
    let mut stream = TcpStream::connect_timeout(&sock, Duration::from_millis(400)).ok()?;
    let _ = stream.set_read_timeout(Some(Duration::from_millis(250)));
    let _ = stream.set_write_timeout(Some(Duration::from_millis(400)));
    let req = format!("GET /api/tags HTTP/1.1\r\nHost: {addr}\r\nConnection: close\r\n\r\n");
    stream.write_all(req.as_bytes()).ok()?;
    let _ = stream.flush();

    let raw = read_tcp_bounded_deadline(&mut stream, 256 * 1024, deadline);
    let hdr_end = find_bytes(&raw, b"\r\n\r\n")?;
    let headers = String::from_utf8_lossy(&raw[..hdr_end]);
    let status_line = headers.lines().next().unwrap_or("");
    let status_is_200 = status_line.starts_with("HTTP/1.")
        && status_line.split_whitespace().nth(1) == Some("200");
    if !status_is_200 {
        return None;
    }
    let body_bytes = &raw[hdr_end + 4..];
    let is_chunked = headers.lines().any(|l| {
        let lower = l.to_ascii_lowercase();
        lower.starts_with("transfer-encoding:") && lower.contains("chunked")
    });
    let decoded_bytes = if is_chunked {
        decode_http_chunked_bytes(body_bytes)
    } else {
        body_bytes.to_vec()
    };
    let json_body = String::from_utf8_lossy(&decoded_bytes);
    let val: serde_json::Value = serde_json::from_str(json_body.trim()).ok()?;
    let models = val
        .get("models")
        .and_then(|v| v.as_array())
        .map(|arr| {
            arr.iter()
                .filter_map(|m| m.get("name").and_then(|n| n.as_str()))
                .filter(|name| validate_model_name(name).is_ok())
                .take(32)
                .map(str::to_string)
                .collect::<Vec<_>>()
        })
        .unwrap_or_default();
    Some(models)
}

fn probe_ollama_models_at(binary: &Path, endpoint: &LoopbackEndpoint, try_http: bool) -> Vec<String> {
    if try_http {
        for addr in endpoint.socket_addrs() {
            if let Some(models) = probe_ollama_http_tags_at(&addr.to_string()) {
                if !models.is_empty() {
                    return models;
                }
            }
        }
    }
    let Some((code, stdout, _stderr)) = run_loopback_command_bounded_timeout(
        binary,
        &["list"],
        Duration::from_millis(AUTH_PROBE_TIMEOUT_MS),
        &[("OLLAMA_HOST", endpoint.base_url.as_str())],
    ) else {
        return Vec::new();
    };
    if code != Some(0) {
        return Vec::new();
    }
    stdout
        .lines()
        .skip(1)
        .filter_map(|line| line.split_whitespace().next())
        .filter(|name| validate_model_name(name).is_ok())
        .take(24)
        .map(str::to_string)
        .collect()
}

/// Safely probe Claude Code CLI subscription sign-in state without exposing secrets.
pub fn probe_claude_auth(binary: &Path) -> (CopilotAuthStatus, Option<String>) {
    let Some((code, stdout, stderr)) = run_command_bounded_timeout(
        binary,
        &["auth", "status"],
        Duration::from_millis(AUTH_PROBE_TIMEOUT_MS),
        &[],
    ) else {
        return (CopilotAuthStatus::Unknown, None);
    };
    let trimmed = stdout.trim();
    if let Ok(val) = serde_json::from_str::<serde_json::Value>(trimmed) {
        if let Some(logged_in) = val.get("loggedIn").and_then(|v| v.as_bool()) {
            if logged_in {
                let sub = val
                    .get("subscriptionType")
                    .and_then(|v| v.as_str())
                    .map(str::trim)
                    .filter(|s| !s.is_empty());
                let method = val
                    .get("authMethod")
                    .and_then(|v| v.as_str())
                    .map(str::trim)
                    .filter(|s| !s.is_empty());
                let label = match sub.map(|s| s.to_ascii_lowercase()).as_deref() {
                    Some("max") => "Claude Max".to_string(),
                    Some("pro") => "Claude Pro".to_string(),
                    Some("team") => "Claude Team".to_string(),
                    Some("enterprise") => "Claude Enterprise".to_string(),
                    _ => match method {
                        Some("claude.ai") => "Claude.ai".to_string(),
                        Some("apiKey") | Some("api_key") => "Anthropic API".to_string(),
                        _ => "Signed in".to_string(),
                    },
                };
                return (CopilotAuthStatus::SignedIn, Some(label));
            }
            return (CopilotAuthStatus::SignedOut, None);
        }
    }
    let combined = format!("{stdout}\n{stderr}").to_ascii_lowercase();
    if combined.contains("not logged in") || combined.contains("logged out") {
        (CopilotAuthStatus::SignedOut, None)
    } else if code == Some(0) && combined.contains("logged in") {
        (CopilotAuthStatus::SignedIn, Some("Claude".to_string()))
    } else {
        (CopilotAuthStatus::Unknown, None)
    }
}

/// Safely probe Codex CLI sign-in state (`codex login status`).
pub fn probe_codex_auth(binary: &Path) -> (CopilotAuthStatus, Option<String>) {
    let Some((code, stdout, stderr)) = run_command_bounded_timeout(
        binary,
        &["login", "status"],
        Duration::from_millis(AUTH_PROBE_TIMEOUT_MS),
        &[],
    ) else {
        return (CopilotAuthStatus::Unknown, None);
    };
    let combined = format!("{stdout}\n{stderr}").to_ascii_lowercase();
    if combined.contains("not logged in") || combined.contains("logged out") {
        return (CopilotAuthStatus::SignedOut, None);
    }
    if code == Some(0) && combined.contains("logged in") {
        let label = if combined.contains("chatgpt") {
            "ChatGPT"
        } else if combined.contains("api key") {
            "OpenAI API"
        } else {
            "Codex"
        };
        return (CopilotAuthStatus::SignedIn, Some(label.to_string()));
    }
    if code.is_some_and(|c| c != 0) && !combined.trim().is_empty() {
        return (CopilotAuthStatus::SignedOut, None);
    }
    (CopilotAuthStatus::Unknown, None)
}

/// Safely probe Gemini CLI OAuth/API-key state using file presence/metadata only (NEVER reading tokens).
pub fn probe_gemini_auth_in_home(home_dir: Option<&Path>) -> (CopilotAuthStatus, Option<String>) {
    if std::env::var("GEMINI_API_KEY")
        .ok()
        .is_some_and(|v| !v.trim().is_empty())
    {
        return (CopilotAuthStatus::SignedIn, Some("Gemini API Key".to_string()));
    }
    if let Some(home) = home_dir {
        let gemini_dir = home.join(".gemini");
        let oauth_path = gemini_dir.join("oauth_creds.json");
        if fs::metadata(&oauth_path)
            .map(|m| m.is_file() && m.len() > 10)
            .unwrap_or(false)
        {
            return (CopilotAuthStatus::SignedIn, Some("Google OAuth".to_string()));
        }
        let accounts_path = gemini_dir.join("google_accounts.json");
        if let Ok(raw) = fs::read_to_string(&accounts_path) {
            if let Ok(val) = serde_json::from_str::<serde_json::Value>(&raw) {
                if val
                    .get("active")
                    .and_then(|v| v.as_str())
                    .is_some_and(|s| !s.trim().is_empty())
                {
                    return (CopilotAuthStatus::SignedIn, Some("Google Account".to_string()));
                }
            }
        }
    }
    (CopilotAuthStatus::SignedOut, None)
}

/// Detect all 4 personal AI CLI providers in `search_dirs` with Privacy Shield allowance flags.
/// Skips live auth subcommand probing so unit tests with mock scripts remain fast & deterministic.
pub fn detect_providers_in_dirs(
    privacy_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    search_dirs: &[PathBuf],
) -> CopilotProvidersReport {
    detect_providers_internal(privacy_tier, mcp_http_url, skill_path, search_dirs, false)
}

/// Full desktop provider detection: locates CLI binaries AND probes real subscription sign-in
/// status & local Ollama daemon in parallel (< 350ms typical).
pub fn detect_providers_with_auth_in_dirs(
    privacy_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    search_dirs: &[PathBuf],
) -> CopilotProvidersReport {
    detect_providers_internal(privacy_tier, mcp_http_url, skill_path, search_dirs, true)
}

/// Resolve strictly-loopback endpoint for local Ollama (`/api/chat` and `/api/tags`).
///
/// Honors `env_override` (explicit override or `FIGSMITH_OLLAMA_URL`) when set and non-empty,
/// rejecting any non-loopback URL with `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`.
pub fn ollama_endpoint_from_override(
    env_override: Option<&str>,
) -> Result<LoopbackEndpoint, DesktopError> {
    if let Some(raw) = env_override.map(str::trim).filter(|s| !s.is_empty()) {
        validate_loopback_endpoint(raw)
    } else {
        validate_loopback_endpoint(DEFAULT_OLLAMA_ENDPOINT)
    }
}

/// Resolve strictly-loopback candidate endpoints for Apple Silicon MLX / OpenAI-compatible servers.
///
/// Honors `env_override` (`FIGSMITH_MLX_URL`) when set and non-empty (rejecting any non-loopback
/// URL with `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`), otherwise returns the default loopback endpoints:
/// `http://127.0.0.1:8080` (`mlx_lm.server`) and fallback `http://127.0.0.1:1234` (LM Studio).
pub fn mlx_candidate_endpoints(
    env_override: Option<&str>,
) -> Result<Vec<LoopbackEndpoint>, DesktopError> {
    if let Some(raw) = env_override.map(str::trim).filter(|s| !s.is_empty()) {
        let ep = validate_loopback_endpoint(raw)?;
        return Ok(vec![ep]);
    }
    Ok(vec![
        validate_loopback_endpoint(DEFAULT_MLX_ENDPOINT)?,
        validate_loopback_endpoint(DEFAULT_LM_STUDIO_ENDPOINT)?,
    ])
}

/// Probe validated loopback MLX / OpenAI-compatible endpoints in order, returning the first
/// reachable server and its loaded model IDs (`0` non-loopback sockets).
pub fn probe_mlx_local_endpoints(
    endpoints: &[LoopbackEndpoint],
    timeout: Duration,
) -> Option<(LoopbackEndpoint, Vec<String>)> {
    for ep in endpoints {
        if let Ok(raw_models) = probe_openai_compat_models(ep, timeout) {
            let models: Vec<String> = raw_models
                .into_iter()
                .filter(|name| validate_model_name(name).is_ok())
                .take(32)
                .collect();
            return Some((ep.clone(), models));
        }
    }
    None
}

fn detect_providers_internal(
    privacy_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    search_dirs: &[PathBuf],
    probe_auth: bool,
) -> CopilotProvidersReport {
    let home = user_home_dir();
    let mlx_env_override = std::env::var(MLX_URL_ENV).ok();
    let ollama_env_override = std::env::var(OLLAMA_URL_ENV).ok();
    let providers: Vec<CopilotProviderInfo> = thread::scope(|s| {
        let handles: Vec<_> = CopilotProvider::ALL
            .iter()
            .map(|&provider| {
                let home_ref = home.as_deref();
                let mlx_override_ref = mlx_env_override.as_deref();
                let ollama_override_ref = ollama_env_override.as_deref();
                s.spawn(move || {
                    let allowed_under_privacy =
                        privacy_tier != PrivacyTier::AirgappedLocalOnly || provider.is_local_only();
                    let blocked_reason = if allowed_under_privacy {
                        None
                    } else {
                        Some("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED".to_string())
                    };

                    if provider == CopilotProvider::MlxLocal {
                        let candidates = match mlx_candidate_endpoints(mlx_override_ref) {
                            Ok(c) => c,
                            Err(_) => {
                                // Non-loopback FIGSMITH_MLX_URL rejected by R-18 guard (0 sockets).
                                return CopilotProviderInfo {
                                    provider,
                                    display_name: provider.display_name().to_string(),
                                    local_only: true,
                                    available: false,
                                    binary_path: None,
                                    allowed_under_privacy: false,
                                    blocked_reason: Some(
                                        "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED".to_string(),
                                    ),
                                    detected_models: Vec::new(),
                                    auth_status: CopilotAuthStatus::LocalStopped,
                                    auth_label: Some(
                                        "Non-loopback FIGSMITH_MLX_URL blocked".to_string(),
                                    ),
                                    can_sign_in: false,
                                };
                            }
                        };

                        let (available, binary_path, auth_status, auth_label, detected_models) =
                            if probe_auth {
                                if let Some((ep, models)) = probe_mlx_local_endpoints(
                                    &candidates,
                                    Duration::from_millis(MLX_PROBE_TIMEOUT_MS),
                                ) {
                                    let label = if models.is_empty() {
                                        "Running locally".to_string()
                                    } else {
                                        format!(
                                            "Running · {} local {}",
                                            models.len(),
                                            if models.len() == 1 { "model" } else { "models" }
                                        )
                                    };
                                    (
                                        true,
                                        Some(ep.base_url),
                                        CopilotAuthStatus::LocalRunning,
                                        Some(label),
                                        models,
                                    )
                                } else {
                                    (
                                        false,
                                        None,
                                        CopilotAuthStatus::LocalStopped,
                                        Some("Server stopped (:8080 / :1234)".to_string()),
                                        Vec::new(),
                                    )
                                }
                            } else {
                                (false, None, CopilotAuthStatus::Unknown, None, Vec::new())
                            };

                        return CopilotProviderInfo {
                            provider,
                            display_name: provider.display_name().to_string(),
                            local_only: true,
                            available,
                            binary_path,
                            allowed_under_privacy,
                            blocked_reason,
                            detected_models,
                            auth_status,
                            auth_label,
                            can_sign_in: false,
                        };
                    }

                    let resolved = resolve_binary_in_dirs(provider.binary_name(), search_dirs);

                    if provider == CopilotProvider::Ollama {
                        let ollama_ep = match ollama_endpoint_from_override(ollama_override_ref) {
                            Ok(ep) => ep,
                            Err(_) => {
                                return CopilotProviderInfo {
                                    provider,
                                    display_name: provider.display_name().to_string(),
                                    local_only: true,
                                    available: false,
                                    binary_path: None,
                                    allowed_under_privacy: false,
                                    blocked_reason: Some(
                                        "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED".to_string(),
                                    ),
                                    detected_models: Vec::new(),
                                    auth_status: CopilotAuthStatus::LocalStopped,
                                    auth_label: Some(
                                        "Non-loopback FIGSMITH_OLLAMA_URL blocked".to_string(),
                                    ),
                                    can_sign_in: false,
                                };
                            }
                        };

                        // When `probe_auth == false` (`detect_providers_in_dirs`), NEVER perform
                        // live TCP or `ollama list` subprocess probing so discovery stays fast
                        // and deterministic.
                        if !probe_auth {
                            return CopilotProviderInfo {
                                provider,
                                display_name: provider.display_name().to_string(),
                                local_only: true,
                                available: resolved.is_some(),
                                binary_path: resolved
                                    .as_ref()
                                    .map(|p| p.to_string_lossy().to_string()),
                                allowed_under_privacy,
                                blocked_reason,
                                detected_models: Vec::new(),
                                auth_status: if resolved.is_some() {
                                    CopilotAuthStatus::Unknown
                                } else {
                                    CopilotAuthStatus::NotInstalled
                                },
                                auth_label: None,
                                can_sign_in: false,
                            };
                        }

                        let http_models = ollama_ep
                            .socket_addrs()
                            .first()
                            .and_then(|addr| probe_ollama_http_tags_at(&addr.to_string()));
                        let (available, auth_status, auth_label, detected_models) =
                            if let Some(models) = http_models {
                                let label = if models.is_empty() {
                                    "Running locally".to_string()
                                } else {
                                    format!(
                                        "Running · {} local {}",
                                        models.len(),
                                        if models.len() == 1 { "model" } else { "models" }
                                    )
                                };
                                (true, CopilotAuthStatus::LocalRunning, Some(label), models)
                            } else if let Some(ref bin) = resolved {
                                // Skip redundant HTTP probe when we just checked it above.
                                let cli_models = probe_ollama_models_at(bin, &ollama_ep, false);
                                if !cli_models.is_empty() {
                                    let label = format!(
                                        "{} local {}",
                                        cli_models.len(),
                                        if cli_models.len() == 1 { "model" } else { "models" }
                                    );
                                    (true, CopilotAuthStatus::LocalRunning, Some(label), cli_models)
                                } else {
                                    (
                                        true,
                                        CopilotAuthStatus::LocalStopped,
                                        Some("Daemon stopped".to_string()),
                                        Vec::new(),
                                    )
                                }
                            } else {
                                (false, CopilotAuthStatus::NotInstalled, None, Vec::new())
                            };
                        return CopilotProviderInfo {
                            provider,
                            display_name: provider.display_name().to_string(),
                            local_only: true,
                            available,
                            binary_path: resolved.map(|p| p.to_string_lossy().to_string()),
                            allowed_under_privacy,
                            blocked_reason,
                            detected_models,
                            auth_status,
                            auth_label,
                            can_sign_in: false,
                        };
                    }

                    // R-18 Air-Gap invariant: NEVER spawn blocked cloud CLIs to probe auth!
                    let (auth_status, auth_label) = match (&resolved, probe_auth && allowed_under_privacy) {
                        (None, _) => (CopilotAuthStatus::NotInstalled, None),
                        (Some(_), false) => (CopilotAuthStatus::Unknown, None),
                        (Some(bin), true) => match provider {
                            CopilotProvider::Claude => probe_claude_auth(bin),
                            CopilotProvider::Codex => probe_codex_auth(bin),
                            CopilotProvider::Gemini => probe_gemini_auth_in_home(home_ref),
                            CopilotProvider::Ollama | CopilotProvider::MlxLocal => unreachable!(),
                        },
                    };
                    let can_sign_in = resolved.is_some()
                        && allowed_under_privacy
                        && !matches!(auth_status, CopilotAuthStatus::SignedIn);

                    CopilotProviderInfo {
                        provider,
                        display_name: provider.display_name().to_string(),
                        local_only: false,
                        available: resolved.is_some(),
                        binary_path: resolved.map(|p| p.to_string_lossy().to_string()),
                        allowed_under_privacy,
                        blocked_reason,
                        detected_models: Vec::new(),
                        auth_status,
                        auth_label,
                        can_sign_in,
                    }
                })
            })
            .collect();
        handles
            .into_iter()
            .filter_map(|h| h.join().ok())
            .collect()
    });

    CopilotProvidersReport {
        privacy_tier,
        mcp_http_url: mcp_http_url.to_string(),
        skill_available: skill_path.is_some_and(Path::is_file)
            || !figsmith_cli::mcp::EMBEDDED_SKILL_MD.is_empty(),
        providers,
    }
}

fn strip_ansi_sequences(raw: &str) -> String {
    let bytes = raw.as_bytes();
    let mut out = String::with_capacity(raw.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == 0x1b {
            i += 1;
            if i < bytes.len() && bytes[i] == b'[' {
                // CSI sequence: ESC [ ... final byte 0x40..=0x7e
                i += 1;
                while i < bytes.len() && !(0x40..=0x7e).contains(&bytes[i]) {
                    i += 1;
                }
                if i < bytes.len() {
                    i += 1;
                }
                continue;
            } else if i < bytes.len() && bytes[i] == b']' {
                // OSC sequence: ESC ] ... BEL (0x07) or ST (ESC \)
                i += 1;
                while i < bytes.len() {
                    if bytes[i] == 0x07 {
                        i += 1;
                        break;
                    }
                    if bytes[i] == 0x1b && i + 1 < bytes.len() && bytes[i + 1] == b'\\' {
                        i += 2;
                        break;
                    }
                    i += 1;
                }
                continue;
            }
            continue;
        }
        let ch = raw[i..].chars().next().unwrap_or('\0');
        if !ch.is_control() || ch == '\t' || ch == '\n' {
            out.push(ch);
        }
        i += ch.len_utf8();
    }
    out
}

fn is_official_auth_host(provider: CopilotProvider, host: &str) -> bool {
    let h = host.to_ascii_lowercase();
    let matches_domain = |domain: &str| h == domain || h.ends_with(&format!(".{domain}"));
    match provider {
        CopilotProvider::Claude => {
            matches_domain("claude.ai")
                || matches_domain("anthropic.com")
                || matches_domain("console.anthropic.com")
        }
        CopilotProvider::Codex => {
            matches_domain("auth.openai.com")
                || matches_domain("chatgpt.com")
                || matches_domain("openai.com")
        }
        CopilotProvider::Gemini => matches_domain("accounts.google.com"),
        CopilotProvider::Ollama | CopilotProvider::MlxLocal => false,
    }
}

/// Extract an official provider HTTPS OAuth URL, stripping ANSI/control codes, rejecting userinfo
/// and sensitive token query parameters, and enforcing a strict per-provider host allowlist.
pub fn extract_official_auth_url(provider: CopilotProvider, raw_line: &str) -> Option<String> {
    let cleaned = strip_ansi_sequences(raw_line);
    let mut cursor = cleaned.as_str();
    while let Some(idx) = cursor.find("https://") {
        let rest = &cursor[idx..];
        let end = rest
            .find(|c: char| {
                c.is_whitespace() || c.is_control() || matches!(c, '"' | '\'' | ')' | '>' | ']')
            })
            .unwrap_or(rest.len());
        let candidate = &rest[..end];
        cursor = &rest[end..];
        if candidate.len() <= "https://".len() || candidate.len() > 1024 {
            continue;
        }
        let after_scheme = &candidate["https://".len()..];
        let authority_end = after_scheme
            .find(['/', '?', '#'])
            .unwrap_or(after_scheme.len());
        let authority = &after_scheme[..authority_end];
        if authority.is_empty() || authority.contains('@') {
            continue;
        }
        let host = authority.split(':').next().unwrap_or("");
        if !is_official_auth_host(provider, host) {
            continue;
        }
        let lower = candidate.to_ascii_lowercase();
        if lower.contains("access_token=")
            || lower.contains("refresh_token=")
            || lower.contains("id_token=")
            || lower.contains("client_secret=")
        {
            continue;
        }
        return Some(candidate.to_string());
    }
    None
}

/// Launch the official CLI OAuth sign-in flow for `provider` (zero shell invocation, zero secrets
/// stored by FigSmith, strictly gated by R-18 Privacy Shield).
#[allow(clippy::too_many_arguments)]
pub fn run_copilot_sign_in(
    provider_raw: &str,
    server_tier: PrivacyTier,
    audit_dir: Option<&Path>,
    search_dirs: &[PathBuf],
    cancel_handle: Option<Arc<CancelHandle>>,
    on_event: Option<Arc<dyn Fn(CopilotAuthEvent) + Send + Sync>>,
) -> Result<CopilotSignInResult, DesktopError> {
    let provider = CopilotProvider::parse(provider_raw)?;
    let emit = |status: &str, message: String, auth_url: Option<String>| {
        if let Some(cb) = &on_event {
            cb(CopilotAuthEvent {
                provider,
                status: status.to_string(),
                message,
                auth_url,
            });
        }
    };

    if server_tier == PrivacyTier::AirgappedLocalOnly && !provider.is_local_only() {
        log_copilot_audit_action(
            audit_dir,
            server_tier,
            "copilot_sign_in",
            provider,
            "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED",
        );
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Air-gapped local-only mode blocks cloud sign-in for '{}'. Switch to Open Local or use local Ollama.",
            provider.display_name()
        )));
    }

    if provider == CopilotProvider::MlxLocal {
        let env_override = std::env::var(MLX_URL_ENV).ok();
        let candidates = mlx_candidate_endpoints(env_override.as_deref())?;
        if let Some((ep, models)) =
            probe_mlx_local_endpoints(&candidates, Duration::from_millis(MLX_PROBE_TIMEOUT_MS))
        {
            let label = if models.is_empty() {
                "Running locally".to_string()
            } else {
                format!(
                    "Running · {} local {}",
                    models.len(),
                    if models.len() == 1 { "model" } else { "models" }
                )
            };
            let msg = format!(
                "Local Apple Silicon MLX / OpenAI-compatible server is running at {}.",
                ep.base_url
            );
            emit("signed_in", msg.clone(), None);
            return Ok(CopilotSignInResult {
                provider,
                signed_in: true,
                auth_status: CopilotAuthStatus::LocalRunning,
                auth_label: Some(label),
                message: msg,
                auth_url: None,
            });
        }
        return Ok(CopilotSignInResult {
            provider,
            signed_in: false,
            auth_status: CopilotAuthStatus::LocalStopped,
            auth_label: Some("Server stopped (:8080 / :1234)".to_string()),
            message: "Start `mlx_lm.server --port 8080` or LM Studio on 127.0.0.1:1234 locally, then refresh."
                .to_string(),
            auth_url: None,
        });
    }

    if provider == CopilotProvider::Ollama {
        let env_override = std::env::var(OLLAMA_URL_ENV).ok();
        let ollama_ep = ollama_endpoint_from_override(env_override.as_deref())?;
        let http_models = ollama_ep
            .socket_addrs()
            .first()
            .and_then(|addr| probe_ollama_http_tags_at(&addr.to_string()));
        if let Some(models) = http_models {
            let label = format!(
                "Running · {} local {}",
                models.len(),
                if models.len() == 1 { "model" } else { "models" }
            );
            emit("signed_in", "Local Ollama is running.".to_string(), None);
            return Ok(CopilotSignInResult {
                provider,
                signed_in: true,
                auth_status: CopilotAuthStatus::LocalRunning,
                auth_label: Some(label),
                message: format!("Local Ollama daemon is running on {}.", ollama_ep.base_url),
                auth_url: None,
            });
        }
        return Ok(CopilotSignInResult {
            provider,
            signed_in: false,
            auth_status: CopilotAuthStatus::LocalStopped,
            auth_label: Some("Daemon stopped".to_string()),
            message: "Start the Ollama desktop app or run `ollama serve` locally, then refresh."
                .to_string(),
            auth_url: None,
        });
    }

    let binary = resolve_binary_in_dirs(provider.binary_name(), search_dirs).ok_or_else(|| {
        DesktopError::ToolError(format!(
            "CLI '{}' is not installed on PATH. Install it first to sign in.",
            provider.binary_name()
        ))
    })?;

    // Short-circuit immediately if the user is already signed in!
    let home = user_home_dir();
    let (pre_status, pre_label) = match provider {
        CopilotProvider::Claude => probe_claude_auth(&binary),
        CopilotProvider::Codex => probe_codex_auth(&binary),
        CopilotProvider::Gemini => probe_gemini_auth_in_home(home.as_deref()),
        CopilotProvider::Ollama | CopilotProvider::MlxLocal => unreachable!(),
    };
    if pre_status == CopilotAuthStatus::SignedIn {
        let msg = format!(
            "Already signed in to {}.",
            pre_label.as_deref().unwrap_or(provider.display_name())
        );
        emit("signed_in", msg.clone(), None);
        return Ok(CopilotSignInResult {
            provider,
            signed_in: true,
            auth_status: pre_status,
            auth_label: pre_label,
            message: msg,
            auth_url: None,
        });
    }

    // Gemini CLI performs Google OAuth interactively; on macOS launch Terminal cleanly (reaped)
    // and poll for credentials; on non-macOS return an actionable instruction without spinning.
    if provider == CopilotProvider::Gemini {
        #[cfg(not(target_os = "macos"))]
        {
            let msg =
                "Run `gemini` once in your terminal to complete Google OAuth, then click Refresh."
                    .to_string();
            emit("failed", msg.clone(), None);
            return Ok(CopilotSignInResult {
                provider,
                signed_in: false,
                auth_status: CopilotAuthStatus::SignedOut,
                auth_label: None,
                message: msg,
                auth_url: None,
            });
        }
        #[cfg(target_os = "macos")]
        {
            emit(
                "browser_opened",
                "Complete Google sign-in in the Terminal window opened for Gemini CLI — FigSmith will detect it automatically."
                    .to_string(),
                None,
            );
            if let Ok(mut open_child) = Command::new("/usr/bin/open")
                .args(["-a", "Terminal", "--"])
                .arg(&binary)
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .spawn()
            {
                thread::spawn(move || {
                    let _ = open_child.wait();
                });
            }
            let start = Instant::now();
            let timeout = Duration::from_millis(SIGN_IN_TIMEOUT_MS);
            while start.elapsed() < timeout {
                if cancel_handle.as_ref().is_some_and(|h| h.is_cancelled()) {
                    emit("cancelled", "Sign-in cancelled.".to_string(), None);
                    return Ok(CopilotSignInResult {
                        provider,
                        signed_in: false,
                        auth_status: CopilotAuthStatus::SignedOut,
                        auth_label: None,
                        message: "Sign-in cancelled.".to_string(),
                        auth_url: None,
                    });
                }
                let (st, lbl) = probe_gemini_auth_in_home(home.as_deref());
                if st == CopilotAuthStatus::SignedIn {
                    let msg = format!(
                        "Signed in to {}.",
                        lbl.as_deref().unwrap_or("Gemini CLI")
                    );
                    log_copilot_audit_action(
                        audit_dir,
                        server_tier,
                        "copilot_sign_in",
                        provider,
                        "signed_in",
                    );
                    emit("signed_in", msg.clone(), None);
                    return Ok(CopilotSignInResult {
                        provider,
                        signed_in: true,
                        auth_status: st,
                        auth_label: lbl,
                        message: msg,
                        auth_url: None,
                    });
                }
                thread::sleep(Duration::from_millis(1_000));
            }
            log_copilot_audit_action(
                audit_dir,
                server_tier,
                "copilot_sign_in",
                provider,
                "failed",
            );
            emit(
                "failed",
                "Timed out waiting for Gemini CLI sign-in. Run `gemini` in Terminal and click Refresh."
                    .to_string(),
                None,
            );
            return Ok(CopilotSignInResult {
                provider,
                signed_in: false,
                auth_status: CopilotAuthStatus::SignedOut,
                auth_label: None,
                message: "Timed out waiting for Gemini sign-in.".to_string(),
                auth_url: None,
            });
        }
    }

    // Claude Code (`claude auth login`) and Codex CLI (`codex login`) run official browser OAuth directly.
    let login_args: &[&str] = match provider {
        CopilotProvider::Claude => &["auth", "login"],
        CopilotProvider::Codex => &["login"],
        _ => unreachable!(),
    };

    if cancel_handle.as_ref().is_some_and(|h| h.is_cancelled()) {
        emit("cancelled", "Sign-in cancelled.".to_string(), None);
        return Ok(CopilotSignInResult {
            provider,
            signed_in: false,
            auth_status: CopilotAuthStatus::SignedOut,
            auth_label: None,
            message: "Sign-in cancelled.".to_string(),
            auth_url: None,
        });
    }

    emit(
        "starting",
        format!("Opening browser to sign in to {}…", provider.display_name()),
        None,
    );

    let mut cmd = Command::new(&binary);
    cmd.args(login_args)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    configure_isolated_process_group(&mut cmd);

    let mut child = cmd.spawn().map_err(|e| {
        DesktopError::ToolError(format!(
            "Failed to launch '{}' login: {e}",
            provider.binary_name()
        ))
    })?;
    if let Some(ref h) = cancel_handle {
        h.attach_child_pid(child.id());
    }

    let captured_url: Arc<Mutex<Option<String>>> = Arc::new(Mutex::new(None));
    let spawn_url_watcher = |reader: Box<dyn Read + Send>,
                             url_slot: Arc<Mutex<Option<String>>>,
                             cb: Option<Arc<dyn Fn(CopilotAuthEvent) + Send + Sync>>,
                             prov: CopilotProvider| {
        thread::spawn(move || {
            let mut br = BufReader::new(reader);
            let mut total = String::new();
            while let Ok(Some(line)) = read_line_bounded_lossy(&mut br, 16 * 1024) {
                if let Some(url) = extract_official_auth_url(prov, &line) {
                    let should_emit = if let Ok(mut slot) = url_slot.lock() {
                        if slot.is_none() {
                            *slot = Some(url.clone());
                            true
                        } else {
                            false
                        }
                    } else {
                        false
                    };
                    if should_emit {
                        if let Some(ref emit_cb) = cb {
                            emit_cb(CopilotAuthEvent {
                                provider: prov,
                                status: "browser_opened".to_string(),
                                message: format!(
                                    "Finish signing in to {} in your browser…",
                                    prov.display_name()
                                ),
                                auth_url: Some(url),
                            });
                        }
                    }
                }
                push_bounded(&mut total, &line, 32 * 1024);
            }
            total
        })
    };

    let out_h = child.stdout.take().map(|r| {
        spawn_url_watcher(
            Box::new(r),
            Arc::clone(&captured_url),
            on_event.clone(),
            provider,
        )
    });
    let err_h = child.stderr.take().map(|r| {
        spawn_url_watcher(
            Box::new(r),
            Arc::clone(&captured_url),
            on_event.clone(),
            provider,
        )
    });

    let start = Instant::now();
    let timeout = Duration::from_millis(SIGN_IN_TIMEOUT_MS);
    let mut cancelled = false;
    let mut timed_out = false;
    let exit_code = loop {
        if cancel_handle.as_ref().is_some_and(|h| h.is_cancelled()) {
            cancelled = true;
            kill_child_tree(&mut child);
            break None;
        }
        match child.try_wait() {
            Ok(Some(st)) => break st.code(),
            Ok(None) => {
                if start.elapsed() >= timeout {
                    timed_out = true;
                    kill_child_tree(&mut child);
                    break None;
                }
                thread::sleep(Duration::from_millis(40));
            }
            Err(_) => {
                kill_child_tree(&mut child);
                break None;
            }
        }
    };
    if let Some(ref h) = cancel_handle {
        h.clear_child_pid();
    }

    let _ = out_h.and_then(|h| h.join().ok());
    let _ = err_h.and_then(|h| h.join().ok());
    let auth_url = captured_url.lock().ok().and_then(|g| g.clone());

    if cancelled {
        emit("cancelled", "Sign-in cancelled.".to_string(), auth_url.clone());
        return Ok(CopilotSignInResult {
            provider,
            signed_in: false,
            auth_status: CopilotAuthStatus::SignedOut,
            auth_label: None,
            message: "Sign-in cancelled.".to_string(),
            auth_url,
        });
    }

    let (post_status, post_label) = match provider {
        CopilotProvider::Claude => probe_claude_auth(&binary),
        CopilotProvider::Codex => probe_codex_auth(&binary),
        _ => (CopilotAuthStatus::Unknown, None),
    };
    // Never override an explicit SignedOut probe with exit_code == 0.
    let signed_in = post_status == CopilotAuthStatus::SignedIn
        || (post_status == CopilotAuthStatus::Unknown && exit_code == Some(0));
    let final_status = if signed_in {
        CopilotAuthStatus::SignedIn
    } else {
        post_status
    };
    let msg = if signed_in {
        format!(
            "Signed in to {}.",
            post_label.as_deref().unwrap_or(provider.display_name())
        )
    } else if timed_out {
        format!("Sign-in for {} timed out. Try again.", provider.display_name())
    } else {
        format!(
            "Sign-in for {} did not complete (exit {:?}).",
            provider.display_name(),
            exit_code
        )
    };
    log_copilot_audit_action(
        audit_dir,
        server_tier,
        "copilot_sign_in",
        provider,
        if signed_in { "signed_in" } else { "failed" },
    );
    emit(
        if signed_in { "signed_in" } else { "failed" },
        msg.clone(),
        auth_url.clone(),
    );
    Ok(CopilotSignInResult {
        provider,
        signed_in,
        auth_status: final_status,
        auth_label: post_label,
        message: msg,
        auth_url,
    })
}

/// Locate bundled `skills/figsmith-figure-harness/SKILL.md` relative to current exe or workspace.
pub fn locate_figure_harness_skill() -> Option<PathBuf> {
    let rel = Path::new("skills")
        .join("figsmith-figure-harness")
        .join("SKILL.md");

    if let Ok(cwd) = std::env::current_dir() {
        for ancestor in cwd.ancestors().take(5) {
            let candidate = ancestor.join(&rel);
            if candidate.is_file() {
                return Some(candidate);
            }
        }
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(parent) = exe.parent() {
            for ancestor in parent.ancestors().take(5) {
                let candidate = ancestor.join(&rel);
                if candidate.is_file() {
                    return Some(candidate);
                }
            }
        }
    }
    None
}

/// Validate optional model identifier (must start with ASCII alphanumeric; blocks `--flag` injection).
pub fn validate_model_name(raw: &str) -> Result<String, DesktopError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed.len() > 128 {
        return Err(DesktopError::BadRequest(
            "Model name must be 1..=128 characters".to_string(),
        ));
    }
    let mut chars = trimmed.chars();
    let first = chars.next().unwrap_or('-');
    if !first.is_ascii_alphanumeric() {
        return Err(DesktopError::BadRequest(
            "Model name must start with an ASCII letter or digit".to_string(),
        ));
    }
    if !trimmed
        .chars()
        .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.' | ':' | '/' | '[' | ']'))
    {
        return Err(DesktopError::BadRequest(
            "Model name contains disallowed characters".to_string(),
        ));
    }
    Ok(trimmed.to_string())
}

/// Validate optional reasoning effort against strict allowlist (zero flag injection).
pub fn validate_effort_level(raw: &str) -> Result<String, DesktopError> {
    let normalized = raw.trim().to_ascii_lowercase();
    match normalized.as_str() {
        "low" | "medium" | "high" | "xhigh" | "max" => Ok(normalized),
        other => Err(DesktopError::BadRequest(format!(
            "Unsupported effort level '{other}'. Allowed: low, medium, high, xhigh, max."
        ))),
    }
}

fn prompt_contains_embedded_pixels(text: &str) -> bool {
    figsmith_cli::copilot::prompt_contains_embedded_pixels(text)
}

/// Build non-interactive CLI arguments for each supported provider (zero shell).
pub fn build_provider_args(
    provider: CopilotProvider,
    model: Option<&str>,
    effort: Option<&str>,
) -> Vec<String> {
    match provider {
        CopilotProvider::Claude => {
            let mut args = vec![
                "-p".to_string(),
                "--output-format".to_string(),
                "text".to_string(),
            ];
            if let Some(m) = model {
                args.push("--model".to_string());
                args.push(m.to_string());
            }
            if let Some(e) = effort {
                args.push("--effort".to_string());
                args.push(e.to_string());
            }
            args
        }
        CopilotProvider::Codex => {
            let mut args = vec!["exec".to_string(), "-".to_string()];
            if let Some(m) = model {
                args.push("-m".to_string());
                args.push(m.to_string());
            }
            if let Some(e) = effort {
                let mapped = if e == "max" { "xhigh" } else { e };
                args.push("-c".to_string());
                args.push(format!("model_reasoning_effort=\"{mapped}\""));
            }
            args
        }
        CopilotProvider::Gemini => {
            let mut args = vec!["-p".to_string(), String::new()];
            if let Some(m) = model {
                args.push("-m".to_string());
                args.push(m.to_string());
            }
            args
        }
        CopilotProvider::Ollama => vec![
            "run".to_string(),
            model.unwrap_or(DEFAULT_OLLAMA_MODEL).to_string(),
        ],
        CopilotProvider::MlxLocal => vec![
            "--model".to_string(),
            model.unwrap_or(DEFAULT_MLX_MODEL).to_string(),
        ],
    }
}

/// Compose the safe stdin payload carrying FigSmith `:47861/mcp` endpoint + skill harness + user prompt.
/// Never includes bearer tokens or secrets (`SCENE_SCHEMA_V1.md §6`).
pub fn build_stdin_payload(
    mcp_http_url: &str,
    skill_excerpt: Option<&str>,
    user_prompt: &str,
) -> String {
    let mut out = String::with_capacity(user_prompt.len() + 2048);
    out.push_str("# FigSmith Desktop Studio — Live MCP Session\n");
    out.push_str(&format!("- Local MCP server connected: {mcp_http_url}\n"));
    out.push_str("- You have FigSmith's 35 vetted-vector MCP tools connected directly to the live Desktop canvas. Every tool edit updates Studio in real time.\n");
    out.push_str("- Build immediately using your FigSmith MCP tools; do NOT stall asking questions when standard scientific defaults work. Briefly state your assumptions and Reviewer #2 status in your final summary.\n");
    out.push_str("- New diagram vs edit existing: When the user asks to create/make/draw a NEW figure or workflow and the open canvas holds an unrelated existing figure, call `create_journal_plate` with a fresh slug `documentId` (e.g. `crispri-pooled-screen`); Studio will automatically open it in a new tab without touching the user's open tab. When the user asks to edit, restyle, or audit the currently open figure, use its `documentId` and `rev`.\n");
    out.push_str("- Key tool rules:\n");
    out.push_str("  1. Call `search_icons` first to choose verified `iconId` values (`fs_ed_*` = matte Nature Reviews Editorial Flat; `fs_studio_*` / `niaid_*` / `servier_*` = shaded Studio 3D).\n");
    out.push_str("  2. Plates created by `create_journal_plate` use `layerId: \"main\"` and create lettered panel groups (`panel-1`, `panel-2`, ...). Always pass the latest `rev` returned by the previous tool call, and issue mutating calls sequentially so `rev` never collides.\n");
    out.push_str("  3. Standard anchor ports for `connect_nodes` are strictly `\"north\"`, `\"east\"`, `\"south\"`, `\"west\"` (never `\"center\"`).\n");
    out.push_str("  4. For `add_text_label`, every run needs `{text, bold, italic, baseline, ink}` (`baseline` is `\"normal\"`|`\"sub\"`|`\"super\"`; `ink` is hex like `\"#0F172A\"` or `\"stroke\"` or `\"slot1\"`..`\"slot6\"`); use explicit `\\n` line breaks, >= 6.5 pt body text, and keep labels clear of icons, arrows, and panel letters.\n");
    out.push_str("  5. Finish with `run_reviewer_audit` (target `{\"format\":\"svg\",\"dpi\":null}`) and resolve any errors via `apply_audit_fixes` or `update_node`.\n");
    if let Some(skill) = skill_excerpt {
        let trimmed = skill.trim();
        if !trimmed.is_empty() {
            out.push_str("\n# FigSmith Figure Harness Skill\n");
            // Keep skill context bounded to 32 KiB so small local models stay well within context.
            let max_chars = 32 * 1024;
            if trimmed.len() <= max_chars {
                out.push_str(trimmed);
            } else {
                let mut end = max_chars;
                while !trimmed.is_char_boundary(end) {
                    end -= 1;
                }
                out.push_str(&trimmed[..end]);
            }
            out.push('\n');
        }
    }
    out.push_str("\n# User Request\n");
    out.push_str(user_prompt.trim());
    out.push('\n');
    out
}

/// Compose the dedicated Motion Director stdin payload for Animate mode (`mode == "animate"`).
///
/// Instructs the user's AI CLI to animate the already-open figure exclusively through the 6 Motion
/// MCP tools + `get_scene_summary` without altering base artwork. Enforces R-18 redaction by
/// omitting document title, layer names, paper title, DOI, and key finding whenever
/// `effective_tier != PrivacyTier::OpenLocalDefault`.
pub fn build_motion_stdin_payload(
    mcp_http_url: &str,
    effective_tier: PrivacyTier,
    active_doc_id: Option<&str>,
    active_doc_rev: Option<u32>,
    brief: Option<&CopilotMotionBrief>,
    user_prompt: &str,
) -> String {
    let open_tier = effective_tier == PrivacyTier::OpenLocalDefault;
    let mut out = String::with_capacity(user_prompt.len() + 2048);
    out.push_str("# FigSmith Motion Studio — Scientific Animation Director\n");
    out.push_str(&format!("- Local MCP server connected: {mcp_http_url}\n"));
    out.push_str("- You direct a declarative scientific animation of the already-open FigSmith document.\n");
    if let Some(doc_id) = active_doc_id {
        out.push_str(&format!(
            "- Target documentId: `{doc_id}`, base rev: `{}`.\n",
            active_doc_rev.unwrap_or(0)
        ));
    }
    out.push_str("- Rules:\n");
    out.push_str("  1. Use ONLY `get_scene_summary`, `list_motion_presets`, `configure_motion`, `add_motion_beat`, `animate_nodes`, `clear_motion`, and `validate_motion`.\n");
    out.push_str("  2. NEVER modify the underlying figure artwork (do not place, move, recolor, rename, or delete base nodes, and never create a new document).\n");
    out.push_str("  3. First call `get_scene_summary` and `list_motion_presets`. Reference only existing visible node IDs.\n");
    out.push_str("  4. Issue mutating motion tools sequentially using the latest returned `rev`: `configure_motion` -> `add_motion_beat` -> `animate_nodes`.\n");
    out.push_str("  5. Structure narrative timing clearly: context -> mechanism/comparison -> supported finding. Keep scale bars rigidly coupled to their panels.\n");
    out.push_str("  6. Never invent measurements, conclusions, citations, or experimental dynamics. Never disable mandatory attribution.\n");
    out.push_str("  7. Finish by calling `validate_motion`. Repair reported issues at most twice; finish only when `valid` is true. Do not save, export, publish, or invoke shell tools.\n");

    if let Some(b) = brief {
        let preset_json = serde_json::to_string(&b.preset).unwrap_or_else(|_| "\"tweet-16x9\"".into());
        let backdrop_json = serde_json::to_string(&b.backdrop).unwrap_or_else(|_| "\"obsidian\"".into());
        out.push_str("\n# Requested Motion Configuration\n");
        out.push_str(&format!(
            "- preset: {preset_json}\n- durationS: {}\n- seamlessLoop: {}\n- backdrop: {backdrop_json}\n",
            b.duration_s, b.seamless_loop
        ));
        if open_tier {
            if let Some(t) = b.paper_title.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
                out.push_str(&format!("- approvedPaperTitle: {t}\n"));
            }
            if let Some(d) = b.doi.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
                out.push_str(&format!("- approvedDoi: {d}\n"));
            }
            if let Some(f) = b.key_finding.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
                out.push_str(&format!("- approvedKeyFinding: {f}\n"));
            }
        } else {
            out.push_str(
                "- [R-18 Privacy Shield active: document title, layer names, paper title, DOI, and key finding omitted. Use session-safe node IDs and numeric geometry from get_scene_summary only.]\n",
            );
        }
    } else if !open_tier {
        out.push_str(
            "\n# R-18 Privacy Shield\n- Document title and layer names are withheld. Use session-safe node IDs and geometry bounds only.\n",
        );
    }

    out.push_str("\n# Direction\n");
    out.push_str(user_prompt.trim());
    out.push('\n');
    out
}

fn extract_document_id_only(doc_json: Option<&str>) -> Option<String> {
    let raw = doc_json?;
    let val: serde_json::Value = serde_json::from_str(raw).ok()?;
    val.get("documentId")
        .and_then(|v| v.as_str())
        .filter(|s| figsmith_core::schema::is_valid_id(s))
        .map(str::to_string)
}

fn log_copilot_audit_action(
    audit_dir: Option<&Path>,
    tier: PrivacyTier,
    action_prefix: &str,
    provider: CopilotProvider,
    outcome: &str,
) {
    if let Some(dir) = audit_dir {
        let _ = append_privacy_audit_log(
            dir,
            &PrivacyAuditRecord {
                timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                tier,
                action: format!("{action_prefix}:{}", provider.binary_name()),
                outcome: outcome.to_string(),
            },
        );
    }
}

fn log_copilot_audit(
    audit_dir: Option<&Path>,
    tier: PrivacyTier,
    provider: CopilotProvider,
    outcome: &str,
) {
    log_copilot_audit_action(audit_dir, tier, "copilot_run_prompt", provider, outcome);
}

fn scrub_lasso_region_line(line: &str) -> String {
    let trimmed = line.trim_start();
    let indent_len = line.len() - trimmed.len();
    let indent = &line[..indent_len];
    let after = trimmed.strip_prefix("Lasso Region:").unwrap_or("").trim();
    // Preserve pure numeric geometry suffix (`rect (...)` or `polygon (...)`), stripping any
    // user-authored region label prefix before ` — ` (`R13 FATAL-5`).
    if let Some((_, geom)) = after.rsplit_once(" — ") {
        let g = geom.trim();
        if g.starts_with("rect (") || g.starts_with("polygon (") {
            return format!("{indent}Lasso Region: {g}");
        }
    }
    if after.starts_with("rect (") || after.starts_with("polygon (") {
        return format!("{indent}Lasso Region: {after}");
    }
    format!("{indent}Lasso Region: [REDACTED_R18]")
}

fn scrub_sensitive_kv_fields(mut segment: String) -> String {
    // Strip `text=` to end of line first (raw text runs may contain arbitrary quotes or ` · `).
    for needle in [" · text=", " text=", "\ttext="] {
        if let Some(idx) = segment.find(needle) {
            let prefix = &segment[..idx + needle.len()];
            segment = format!("{prefix}\"[REDACTED_R18]\"");
            break;
        }
    }
    if segment.trim_start().starts_with("text=") {
        return "text=\"[REDACTED_R18]\"".to_string();
    }

    // Scrub remaining key=value metadata fields (`title=`, `label=`, `sourceFile=`, `source_file=`, `name=`, `caption=`, `doi=`).
    for key in [
        "title=",
        "label=",
        "sourceFile=",
        "source_file=",
        "name=",
        "caption=",
        "doi=",
    ] {
        let mut cursor = 0usize;
        while let Some(rel) = segment[cursor..].find(key) {
            let start = cursor + rel;
            let boundary_ok = start == 0
                || segment[..start]
                    .chars()
                    .next_back()
                    .is_some_and(|c| c.is_whitespace() || c == '·' || c == ',' || c == '(');
            if !boundary_ok {
                cursor = start + key.len();
                continue;
            }
            let val_start = start + key.len();
            let val_end = segment[val_start..]
                .find(" · ")
                .map(|d| val_start + d)
                .unwrap_or(segment.len());
            segment.replace_range(val_start..val_end, "\"[REDACTED_R18]\"");
            cursor = val_start + "\"[REDACTED_R18]\"".len();
        }
    }
    segment
}

fn scrub_spatial_node_line(line: &str) -> String {
    // Format produced by `spatialScope.ts`:
    //   - <id> (<type>, "<name>") [x,y wxhmm] · text="..."
    // Locate the node metadata `(<type>, "<name>")` immediately before ` [` (bounds) so even
    // adversarial node names containing `")` are scrubbed completely (`R13 FATAL-5`).
    let mut out = line.to_string();
    if let Some(open_paren) = out.find(" (") {
        let after_paren = &out[open_paren + 2..];
        let close_paren_rel = after_paren
            .rfind("\") [")
            .map(|p| p + 1)
            .or_else(|| after_paren.rfind("\")").map(|p| p + 1));
        if let Some(close_rel) = close_paren_rel {
            let inner = &after_paren[..close_rel];
            if let Some(comma_quote) = inner.find(", \"") {
                let node_type = inner[..comma_quote].trim();
                let replace_start = open_paren + 2;
                let replace_end = open_paren + 2 + close_rel;
                out.replace_range(
                    replace_start..replace_end,
                    &format!("{node_type}, \"[REDACTED_R18]\""),
                );
            }
        }
    }
    scrub_sensitive_kv_fields(out)
}

/// Redact sensitive document metadata and Lasso-to-Prompt (`[SPATIAL SCOPE LOCK]` / `[SPATIAL_SCOPE]`)
/// raw `TextNode` strings, node names, and region labels server-side whenever R-18 redaction or
/// air-gap mode is active (`SEC-05`, `R13 FATAL-5`).
pub fn sanitize_user_prompt_for_tier(user_prompt: &str, tier: PrivacyTier) -> String {
    if tier == PrivacyTier::OpenLocalDefault {
        return user_prompt.trim().to_string();
    }

    let mut out_lines: Vec<String> = Vec::new();
    let mut in_spatial_block = false;
    let mut in_editable_nodes = false;

    for line in user_prompt.lines() {
        let trimmed = line.trim_start();

        // Strip frontend-injected `Active document: ... | Title: ... | Layers: ...` lines (`SEC-05`).
        if trimmed.starts_with("Active document:")
            && (trimmed.contains("Title:") || trimmed.contains("Layers:"))
        {
            continue;
        }

        let upper = trimmed.to_ascii_uppercase();
        if upper.starts_with("[SPATIAL SCOPE") || upper.starts_with("[SPATIAL_SCOPE") {
            in_spatial_block = true;
            in_editable_nodes = false;
            out_lines.push(line.to_string());
            continue;
        }
        if upper.starts_with("[/SPATIAL")
            || upper.starts_with("[USER REQUEST")
            || upper.starts_with("[USER_REQUEST")
        {
            in_spatial_block = false;
            in_editable_nodes = false;
            out_lines.push(line.to_string());
            continue;
        }

        if in_spatial_block {
            if trimmed.starts_with("Lasso Region:") {
                in_editable_nodes = false;
                out_lines.push(scrub_lasso_region_line(line));
            } else if trimmed.starts_with("Editable Nodes") {
                in_editable_nodes = true;
                out_lines.push(line.to_string());
            } else if trimmed.starts_with("Locked Boundary:")
                || trimmed.starts_with("Hard Rules:")
                || trimmed.starts_with("Document:")
            {
                in_editable_nodes = false;
                if trimmed.starts_with("Document:") && trimmed.contains("Title:") {
                    if let Some(idx) = line.find("Title:") {
                        out_lines.push(format!("{}Title: [REDACTED_R18]", &line[..idx]));
                    }
                } else {
                    out_lines.push(line.to_string());
                }
            } else if trimmed.starts_with("- ") {
                out_lines.push(scrub_spatial_node_line(line));
            } else if in_editable_nodes {
                // Drop raw multiline continuation lines leaked from `TextNode.runs` containing `\n`!
                continue;
            } else {
                out_lines.push(scrub_sensitive_kv_fields(line.to_string()));
            }
            continue;
        }

        // Defense-in-depth outside explicit `[SPATIAL SCOPE]` headers: catch stray lasso lines.
        if trimmed.starts_with("Lasso Region:")
            && trimmed.contains(" — ")
            && (trimmed.contains("rect (") || trimmed.contains("polygon ("))
        {
            out_lines.push(scrub_lasso_region_line(line));
            continue;
        }
        if trimmed.starts_with("- ")
            && trimmed.contains(") [")
            && (trimmed.contains(" · text=") || trimmed.contains(", \""))
        {
            out_lines.push(scrub_spatial_node_line(line));
            continue;
        }

        out_lines.push(line.to_string());
    }

    out_lines.join("\n").trim().to_string()
}

/// Incremental live progress / token event emitted during `copilot_run_prompt`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotStreamEvent {
    pub request_id: String,
    /// `"status"` | `"thinking_delta"` | `"tool_start"` | `"tool_done"` | `"delta"` | `"done"` | `"cancelled"` | `"error"`
    pub kind: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub phase: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tool: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub text: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ok: Option<bool>,
}

fn clean_mcp_tool_name(raw: &str) -> String {
    let stripped = raw
        .strip_prefix("mcp__figsmith__")
        .or_else(|| raw.strip_prefix("mcp__figsmith_desktop__"))
        .or_else(|| raw.strip_prefix("figsmith_desktop::"))
        .or_else(|| raw.strip_prefix("figsmith_desktop/"))
        .or_else(|| raw.strip_prefix("figsmith::"))
        .or_else(|| raw.strip_prefix("figsmith__"))
        .unwrap_or(raw);
    stripped.to_string()
}

/// Strip MCP server prefixes, scrub any leaked session/CLI secrets, and bound to <= 128 chars
/// before emitting tool names onto UI stream events (`P1-5`).
fn sanitize_stream_tool_name(raw: &str, auth: &McpLaunchAuth) -> String {
    let scrubbed = scrub_secrets(clean_mcp_tool_name(raw), auth);
    if scrubbed.chars().count() <= MAX_STREAM_TOOL_NAME_CHARS {
        scrubbed
    } else {
        scrubbed.chars().take(MAX_STREAM_TOOL_NAME_CHARS).collect()
    }
}

enum ClaudeStreamLine {
    TextDelta(String),
    ThinkingDelta(String),
    ToolUseStart { id: Option<String>, name: String },
    ToolResults(Vec<(Option<String>, bool)>),
    AssistantSnapshot { text: String, thinking: String },
    Result { text: String },
    Control,
    PlainText,
}

fn parse_claude_stream_line(raw_line: &str) -> ClaudeStreamLine {
    let trimmed = raw_line.trim();
    if trimmed.is_empty() || !trimmed.starts_with('{') {
        return ClaudeStreamLine::PlainText;
    }
    let Ok(val) = serde_json::from_str::<serde_json::Value>(trimmed) else {
        return ClaudeStreamLine::PlainText;
    };
    let Some(frame_type) = val.get("type").and_then(|v| v.as_str()) else {
        return ClaudeStreamLine::PlainText;
    };
    match frame_type {
        "stream_event" => {
            let Some(event) = val.get("event") else {
                return ClaudeStreamLine::Control;
            };
            match event.get("type").and_then(|v| v.as_str()) {
                Some("content_block_delta") => {
                    let Some(delta) = event.get("delta") else {
                        return ClaudeStreamLine::Control;
                    };
                    match delta.get("type").and_then(|v| v.as_str()) {
                        Some("text_delta") => delta
                            .get("text")
                            .and_then(|v| v.as_str())
                            .filter(|s| !s.is_empty())
                            .map(|s| ClaudeStreamLine::TextDelta(s.to_string()))
                            .unwrap_or(ClaudeStreamLine::Control),
                        Some("thinking_delta") => {
                            let thought = delta
                                .get("thinking")
                                .and_then(|v| v.as_str())
                                .unwrap_or_default()
                                .to_string();
                            ClaudeStreamLine::ThinkingDelta(thought)
                        }
                        _ => ClaudeStreamLine::Control,
                    }
                }
                Some("content_block_start") => {
                    let Some(cb) = event.get("content_block") else {
                        return ClaudeStreamLine::Control;
                    };
                    match cb.get("type").and_then(|v| v.as_str()) {
                        Some("tool_use") => {
                            if let Some(name) = cb.get("name").and_then(|v| v.as_str()) {
                                if !name.is_empty() {
                                    let id = cb
                                        .get("id")
                                        .and_then(|v| v.as_str())
                                        .filter(|s| !s.is_empty())
                                        .map(str::to_string);
                                    return ClaudeStreamLine::ToolUseStart {
                                        id,
                                        name: name.to_string(),
                                    };
                                }
                            }
                            ClaudeStreamLine::Control
                        }
                        Some("thinking") => ClaudeStreamLine::ThinkingDelta(String::new()),
                        _ => ClaudeStreamLine::Control,
                    }
                }
                _ => ClaudeStreamLine::Control,
            }
        }
        "assistant" => {
            if let Some(blocks) = val
                .get("message")
                .and_then(|m| m.get("content"))
                .and_then(|c| c.as_array())
            {
                let mut combined_text = String::new();
                let mut combined_thinking = String::new();
                for block in blocks {
                    match block.get("type").and_then(|v| v.as_str()) {
                        Some("text") => {
                            if let Some(text) = block.get("text").and_then(|v| v.as_str()) {
                                combined_text.push_str(text);
                            }
                        }
                        Some("thinking") => {
                            if let Some(th) = block.get("thinking").and_then(|v| v.as_str()) {
                                if !combined_thinking.is_empty() {
                                    combined_thinking.push('\n');
                                }
                                combined_thinking.push_str(th);
                            }
                        }
                        _ => {}
                    }
                }
                if !combined_text.is_empty() || !combined_thinking.is_empty() {
                    return ClaudeStreamLine::AssistantSnapshot {
                        text: combined_text,
                        thinking: combined_thinking,
                    };
                }
            }
            ClaudeStreamLine::Control
        }
        "user" => {
            if let Some(blocks) = val
                .get("message")
                .and_then(|m| m.get("content"))
                .and_then(|c| c.as_array())
            {
                let mut results = Vec::new();
                for block in blocks {
                    if block.get("type").and_then(|v| v.as_str()) == Some("tool_result") {
                        let tool_use_id = block
                            .get("tool_use_id")
                            .and_then(|v| v.as_str())
                            .filter(|s| !s.is_empty())
                            .map(str::to_string);
                        let is_err = block
                            .get("is_error")
                            .and_then(|v| v.as_bool())
                            .unwrap_or(false);
                        results.push((tool_use_id, !is_err));
                    }
                }
                if !results.is_empty() {
                    return ClaudeStreamLine::ToolResults(results);
                }
            }
            ClaudeStreamLine::Control
        }
        "result" => ClaudeStreamLine::Result {
            text: val
                .get("result")
                .and_then(|v| v.as_str())
                .unwrap_or_default()
                .to_string(),
        },
        "system" | "rate_limit_event" => ClaudeStreamLine::Control,
        _ => ClaudeStreamLine::PlainText,
    }
}

fn extract_item_text(item: &serde_json::Value) -> String {
    if let Some(s) = item.get("text").and_then(|v| v.as_str()) {
        return s.to_string();
    }
    if let Some(arr) = item.get("summary").and_then(|v| v.as_array()) {
        let mut out = String::new();
        for entry in arr {
            let chunk = entry
                .as_str()
                .or_else(|| entry.get("text").and_then(|v| v.as_str()));
            if let Some(c) = chunk {
                if !out.is_empty() && !out.ends_with('\n') {
                    out.push('\n');
                }
                out.push_str(c);
            }
        }
        if !out.is_empty() {
            return out;
        }
    }
    if let Some(arr) = item.get("content").and_then(|v| v.as_array()) {
        let mut out = String::new();
        for entry in arr {
            if let Some(c) = entry.get("text").and_then(|v| v.as_str()) {
                out.push_str(c);
            }
        }
        return out;
    }
    String::new()
}

/// Compute safe incremental suffix against the previously emitted string for an item ID,
/// preserving UTF-8 char boundaries even if the upstream text is revised or contains multi-byte chars.
fn incremental_suffix(seen: &mut HashMap<String, String>, key: &str, full: &str) -> String {
    if full.is_empty() {
        return String::new();
    }
    if let Some(prev) = seen.get(key) {
        if full == prev {
            return String::new();
        }
        if let Some(suffix) = full.strip_prefix(prev.as_str()) {
            let out = suffix.to_string();
            seen.insert(key.to_string(), full.to_string());
            return out;
        }
        // Compute longest common UTF-8 char prefix so revised text never slices mid-character.
        let mut common_bytes = 0usize;
        for (a, b) in prev.chars().zip(full.chars()) {
            if a == b {
                common_bytes += a.len_utf8();
            } else {
                break;
            }
        }
        let remainder = full[common_bytes..].to_string();
        seen.insert(key.to_string(), full.to_string());
        if !remainder.is_empty() {
            return remainder;
        }
        return String::new();
    }
    seen.insert(key.to_string(), full.to_string());
    full.to_string()
}

fn push_bounded(out: &mut String, piece: &str, limit: usize) {
    let remaining = limit.saturating_sub(out.len());
    if remaining == 0 || piece.is_empty() {
        return;
    }
    if piece.len() <= remaining {
        out.push_str(piece);
    } else {
        let mut end = remaining;
        while end > 0 && !piece.is_char_boundary(end) {
            end -= 1;
        }
        out.push_str(&piece[..end]);
    }
}

struct StreamReadOutput {
    stdout: String,
    thinking: String,
}

fn read_stdout_streaming<R: Read>(
    reader: R,
    limit: usize,
    provider: CopilotProvider,
    request_id: String,
    mcp_auth: McpLaunchAuth,
    on_event: Option<Arc<dyn Fn(CopilotStreamEvent) + Send + Sync>>,
) -> StreamReadOutput {
    let mut buf_reader = BufReader::new(reader);
    let mut streamed = String::new();
    let mut thinking_buf = String::new();
    let mut plain_buf = String::new();
    let mut saw_structured_frame = false;
    let mut saw_text_delta = false;
    let mut saw_thinking_delta = false;
    let mut needs_turn_break = false;
    let mut needs_thinking_break = false;
    let mut in_thinking = false;
    let mut last_tool: Option<String> = None;
    let mut last_assistant: Option<String> = None;
    let mut last_assistant_thinking: Option<String> = None;
    let mut final_result: Option<String> = None;
    let mut item_seen_text: HashMap<String, String> = HashMap::new();
    let mut claude_tool_names: HashMap<String, String> = HashMap::new();
    let mut gemini_tool_names: HashMap<String, String> = HashMap::new();
    let mut codex_anon_counter: usize = 0;

    let emit = |ev: CopilotStreamEvent| {
        if let Some(cb) = &on_event {
            cb(ev);
        }
    };

    let emit_thinking = |delta_raw: String,
                         in_thinking: &mut bool,
                         needs_thinking_break: &mut bool,
                         saw_thinking_delta: &mut bool,
                         thinking_buf: &mut String| {
        if !*in_thinking {
            *in_thinking = true;
            emit(CopilotStreamEvent {
                request_id: request_id.clone(),
                kind: "status".to_string(),
                phase: Some("Reasoning…".to_string()),
                tool: None,
                text: None,
                ok: None,
            });
        }
        if !delta_raw.is_empty() {
            let safe = scrub_secrets(delta_raw, &mcp_auth);
            if !safe.is_empty() {
                *saw_thinking_delta = true;
                let mut chunk = String::new();
                if *needs_thinking_break
                    && !thinking_buf.is_empty()
                    && !thinking_buf.ends_with('\n')
                {
                    push_bounded(thinking_buf, "\n\n", limit);
                    chunk.push_str("\n\n");
                }
                *needs_thinking_break = false;
                push_bounded(thinking_buf, &safe, limit);
                chunk.push_str(&safe);
                emit(CopilotStreamEvent {
                    request_id: request_id.clone(),
                    kind: "thinking_delta".to_string(),
                    phase: Some("Reasoning…".to_string()),
                    tool: None,
                    text: Some(chunk),
                    ok: None,
                });
            }
        }
    };

    let emit_text = |delta_raw: String,
                     in_thinking: &mut bool,
                     needs_thinking_break: &mut bool,
                     needs_turn_break: &mut bool,
                     saw_text_delta: &mut bool,
                     streamed: &mut String| {
        *saw_text_delta = true;
        if *in_thinking {
            *needs_thinking_break = true;
        }
        *in_thinking = false;
        let safe_delta = scrub_secrets(delta_raw, &mcp_auth);
        let mut emit_chunk = String::new();
        if *needs_turn_break && !streamed.is_empty() && !streamed.ends_with('\n') {
            push_bounded(streamed, "\n\n", limit);
            emit_chunk.push_str("\n\n");
        }
        *needs_turn_break = false;
        push_bounded(streamed, &safe_delta, limit);
        emit_chunk.push_str(&safe_delta);
        if !emit_chunk.is_empty() {
            emit(CopilotStreamEvent {
                request_id: request_id.clone(),
                kind: "delta".to_string(),
                phase: Some("Responding…".to_string()),
                tool: None,
                text: Some(emit_chunk),
                ok: None,
            });
        }
    };

    loop {
        match read_line_bounded_lossy(&mut buf_reader, MAX_STREAM_LINE_BYTES) {
            Ok(None) => break,
            Ok(Some(raw_line)) => match provider {
                CopilotProvider::Claude => match parse_claude_stream_line(&raw_line) {
                    ClaudeStreamLine::TextDelta(delta) => {
                        saw_structured_frame = true;
                        emit_text(
                            delta,
                            &mut in_thinking,
                            &mut needs_thinking_break,
                            &mut needs_turn_break,
                            &mut saw_text_delta,
                            &mut streamed,
                        );
                    }
                    ClaudeStreamLine::ThinkingDelta(thought) => {
                        saw_structured_frame = true;
                        emit_thinking(
                            thought,
                            &mut in_thinking,
                            &mut needs_thinking_break,
                            &mut saw_thinking_delta,
                            &mut thinking_buf,
                        );
                    }
                    ClaudeStreamLine::ToolUseStart { id, name } => {
                        saw_structured_frame = true;
                        if in_thinking {
                            needs_thinking_break = true;
                        }
                        in_thinking = false;
                        needs_turn_break = true;
                        let clean_name = sanitize_stream_tool_name(&name, &mcp_auth);
                        if let Some(tid) = id {
                            claude_tool_names.insert(tid, clean_name.clone());
                        }
                        last_tool = Some(clean_name.clone());
                        emit(CopilotStreamEvent {
                            request_id: request_id.clone(),
                            kind: "tool_start".to_string(),
                            phase: Some(format!("Running {clean_name}…")),
                            tool: Some(clean_name),
                            text: None,
                            ok: None,
                        });
                    }
                    ClaudeStreamLine::ToolResults(results) => {
                        saw_structured_frame = true;
                        for (tool_use_id, ok) in results {
                            let resolved_tool = tool_use_id
                                .as_deref()
                                .and_then(|id| claude_tool_names.get(id).cloned())
                                .or_else(|| last_tool.clone())
                                .map(|t| sanitize_stream_tool_name(&t, &mcp_auth));
                            emit(CopilotStreamEvent {
                                request_id: request_id.clone(),
                                kind: "tool_done".to_string(),
                                phase: Some(if ok {
                                    "Tool finished".to_string()
                                } else {
                                    "Tool warning".to_string()
                                }),
                                tool: resolved_tool,
                                text: None,
                                ok: Some(ok),
                            });
                        }
                    }
                    ClaudeStreamLine::AssistantSnapshot { text, thinking } => {
                        saw_structured_frame = true;
                        if !text.is_empty() {
                            last_assistant = Some(scrub_secrets(text, &mcp_auth));
                        }
                        if !thinking.is_empty() {
                            last_assistant_thinking = Some(scrub_secrets(thinking, &mcp_auth));
                        }
                    }
                    ClaudeStreamLine::Result { text } => {
                        saw_structured_frame = true;
                        if !text.is_empty() {
                            final_result = Some(scrub_secrets(text, &mcp_auth));
                        }
                    }
                    ClaudeStreamLine::Control => {
                        saw_structured_frame = true;
                    }
                    ClaudeStreamLine::PlainText => {
                        let safe = scrub_secrets(raw_line, &mcp_auth);
                        push_bounded(&mut plain_buf, &safe, limit);
                        if !saw_structured_frame && !safe.is_empty() {
                            emit(CopilotStreamEvent {
                                request_id: request_id.clone(),
                                kind: "delta".to_string(),
                                phase: Some("Responding…".to_string()),
                                tool: None,
                                text: Some(safe),
                                ok: None,
                            });
                        }
                    }
                },
                CopilotProvider::Codex => {
                    let trimmed = raw_line.trim();
                    if let Some(val) = trimmed
                        .starts_with('{')
                        .then(|| serde_json::from_str::<serde_json::Value>(trimmed).ok())
                        .flatten()
                    {
                        if let Some(ev_type) = val.get("type").and_then(|v| v.as_str()) {
                            saw_structured_frame = true;
                            match ev_type {
                                "item.started" | "item.updated" | "item.completed" => {
                                    if let Some(item) = val.get("item") {
                                        let item_id = item
                                            .get("id")
                                            .and_then(|v| v.as_str())
                                            .filter(|s| !s.is_empty())
                                            .map(str::to_string)
                                            .unwrap_or_else(|| {
                                                codex_anon_counter += 1;
                                                format!("codex-anon-{codex_anon_counter}")
                                            });
                                        let item_type = item
                                            .get("type")
                                            .and_then(|v| v.as_str())
                                            .unwrap_or("");
                                        match item_type {
                                            "reasoning" | "reasoning_summary" => {
                                                let full = extract_item_text(item);
                                                let delta = incremental_suffix(
                                                    &mut item_seen_text,
                                                    &format!("r:{item_id}"),
                                                    &full,
                                                );
                                                if !delta.is_empty() || ev_type == "item.started" {
                                                    emit_thinking(
                                                        delta,
                                                        &mut in_thinking,
                                                        &mut needs_thinking_break,
                                                        &mut saw_thinking_delta,
                                                        &mut thinking_buf,
                                                    );
                                                }
                                            }
                                            "mcp_tool_call" | "tool_call" | "function_call" => {
                                                let raw_name = item
                                                    .get("tool")
                                                    .or_else(|| item.get("name"))
                                                    .and_then(|v| v.as_str())
                                                    .unwrap_or("mcp_tool");
                                                let clean_name =
                                                    sanitize_stream_tool_name(raw_name, &mcp_auth);
                                                if ev_type == "item.started" {
                                                    if in_thinking {
                                                        needs_thinking_break = true;
                                                    }
                                                    in_thinking = false;
                                                    needs_turn_break = true;
                                                    last_tool = Some(clean_name.clone());
                                                    emit(CopilotStreamEvent {
                                                        request_id: request_id.clone(),
                                                        kind: "tool_start".to_string(),
                                                        phase: Some(format!("Running {clean_name}…")),
                                                        tool: Some(clean_name),
                                                        text: None,
                                                        ok: None,
                                                    });
                                                } else if ev_type == "item.completed" {
                                                    let status_str = item
                                                        .get("status")
                                                        .and_then(|v| v.as_str())
                                                        .unwrap_or("completed");
                                                    let has_err_field = item
                                                        .get("error")
                                                        .is_some_and(|e| !e.is_null());
                                                    let result_is_err = item
                                                        .get("result")
                                                        .and_then(|r| r.get("isError"))
                                                        .and_then(|b| b.as_bool())
                                                        .unwrap_or(false);
                                                    let ok = !has_err_field
                                                        && !result_is_err
                                                        && !matches!(
                                                            status_str,
                                                            "failed"
                                                                | "error"
                                                                | "cancelled"
                                                                | "canceled"
                                                        );
                                                    emit(CopilotStreamEvent {
                                                        request_id: request_id.clone(),
                                                        kind: "tool_done".to_string(),
                                                        phase: Some(if ok {
                                                            "Tool finished".to_string()
                                                        } else {
                                                            "Tool warning".to_string()
                                                        }),
                                                        tool: Some(clean_name),
                                                        text: None,
                                                        ok: Some(ok),
                                                    });
                                                }
                                            }
                                            "agent_message" | "message" => {
                                                let full = extract_item_text(item);
                                                let delta = incremental_suffix(
                                                    &mut item_seen_text,
                                                    &format!("m:{item_id}"),
                                                    &full,
                                                );
                                                if !delta.is_empty() {
                                                    emit_text(
                                                        delta,
                                                        &mut in_thinking,
                                                        &mut needs_thinking_break,
                                                        &mut needs_turn_break,
                                                        &mut saw_text_delta,
                                                        &mut streamed,
                                                    );
                                                }
                                            }
                                            _ => {}
                                        }
                                    }
                                }
                                "response.reasoning_summary_text.delta" | "reasoning_delta" => {
                                    if let Some(d) = val
                                        .get("delta")
                                        .or_else(|| val.get("text"))
                                        .and_then(|v| v.as_str())
                                        .filter(|s| !s.is_empty())
                                    {
                                        if let Some(iid) = val
                                            .get("item_id")
                                            .or_else(|| val.get("id"))
                                            .and_then(|v| v.as_str())
                                        {
                                            item_seen_text
                                                .entry(format!("r:{iid}"))
                                                .or_default()
                                                .push_str(d);
                                        }
                                        emit_thinking(
                                            d.to_string(),
                                            &mut in_thinking,
                                            &mut needs_thinking_break,
                                            &mut saw_thinking_delta,
                                            &mut thinking_buf,
                                        );
                                    }
                                }
                                "response.output_text.delta" | "agent_message_delta" => {
                                    if let Some(d) = val
                                        .get("delta")
                                        .or_else(|| val.get("text"))
                                        .and_then(|v| v.as_str())
                                        .filter(|s| !s.is_empty())
                                    {
                                        if let Some(iid) = val
                                            .get("item_id")
                                            .or_else(|| val.get("id"))
                                            .and_then(|v| v.as_str())
                                        {
                                            item_seen_text
                                                .entry(format!("m:{iid}"))
                                                .or_default()
                                                .push_str(d);
                                        }
                                        emit_text(
                                            d.to_string(),
                                            &mut in_thinking,
                                            &mut needs_thinking_break,
                                            &mut needs_turn_break,
                                            &mut saw_text_delta,
                                            &mut streamed,
                                        );
                                    }
                                }
                                "error" | "turn.failed" => {
                                    let msg = val
                                        .get("message")
                                        .or_else(|| val.get("error").and_then(|e| e.get("message")))
                                        .and_then(|v| v.as_str())
                                        .unwrap_or("Codex turn failed");
                                    let safe_msg = scrub_secrets(msg.to_string(), &mcp_auth);
                                    emit(CopilotStreamEvent {
                                        request_id: request_id.clone(),
                                        kind: "error".to_string(),
                                        phase: Some("Error".to_string()),
                                        tool: None,
                                        text: Some(safe_msg),
                                        ok: Some(false),
                                    });
                                }
                                _ => {}
                            }
                            continue;
                        }
                    }
                    let safe = scrub_secrets(raw_line, &mcp_auth);
                    push_bounded(&mut plain_buf, &safe, limit);
                    if !saw_structured_frame && !safe.is_empty() {
                        emit(CopilotStreamEvent {
                            request_id: request_id.clone(),
                            kind: "delta".to_string(),
                            phase: Some("Responding…".to_string()),
                            tool: None,
                            text: Some(safe),
                            ok: None,
                        });
                    }
                }
                CopilotProvider::Gemini => {
                    let trimmed = raw_line.trim();
                    if let Some(val) = trimmed
                        .starts_with('{')
                        .then(|| serde_json::from_str::<serde_json::Value>(trimmed).ok())
                        .flatten()
                    {
                        if let Some(ev_type) = val.get("type").and_then(|v| v.as_str()) {
                            saw_structured_frame = true;
                            match ev_type {
                                "thought" | "thinking" => {
                                    let text = val
                                        .get("content")
                                        .or_else(|| val.get("text"))
                                        .or_else(|| val.get("thinking"))
                                        .and_then(|v| v.as_str())
                                        .unwrap_or_default()
                                        .to_string();
                                    emit_thinking(
                                        text,
                                        &mut in_thinking,
                                        &mut needs_thinking_break,
                                        &mut saw_thinking_delta,
                                        &mut thinking_buf,
                                    );
                                }
                                "message" => {
                                    let role = val
                                        .get("role")
                                        .and_then(|v| v.as_str())
                                        .unwrap_or("assistant");
                                    if role == "assistant" || role == "model" {
                                        let is_thought = val
                                            .get("thought")
                                            .and_then(|v| v.as_bool())
                                            .unwrap_or(false)
                                            || val.get("part_type").and_then(|v| v.as_str())
                                                == Some("thought");
                                        let content = val
                                            .get("content")
                                            .or_else(|| val.get("text"))
                                            .and_then(|v| v.as_str())
                                            .unwrap_or_default();
                                        let is_delta = val
                                            .get("delta")
                                            .and_then(|v| v.as_bool())
                                            .unwrap_or(true);
                                        if is_thought {
                                            if !content.is_empty() {
                                                if is_delta {
                                                    emit_thinking(
                                                        content.to_string(),
                                                        &mut in_thinking,
                                                        &mut needs_thinking_break,
                                                        &mut saw_thinking_delta,
                                                        &mut thinking_buf,
                                                    );
                                                } else {
                                                    last_assistant_thinking = Some(scrub_secrets(
                                                        content.to_string(),
                                                        &mcp_auth,
                                                    ));
                                                }
                                            }
                                        } else if !content.is_empty() {
                                            if is_delta {
                                                emit_text(
                                                    content.to_string(),
                                                    &mut in_thinking,
                                                    &mut needs_thinking_break,
                                                    &mut needs_turn_break,
                                                    &mut saw_text_delta,
                                                    &mut streamed,
                                                );
                                            } else {
                                                last_assistant = Some(scrub_secrets(
                                                    content.to_string(),
                                                    &mcp_auth,
                                                ));
                                            }
                                        }
                                    }
                                }
                                "tool_use" => {
                                    if in_thinking {
                                        needs_thinking_break = true;
                                    }
                                    in_thinking = false;
                                    needs_turn_break = true;
                                    let raw_name = val
                                        .get("tool_name")
                                        .or_else(|| val.get("name"))
                                        .and_then(|v| v.as_str())
                                        .unwrap_or("mcp_tool");
                                    let clean_name = sanitize_stream_tool_name(raw_name, &mcp_auth);
                                    if let Some(tid) = val.get("tool_id").and_then(|v| v.as_str()) {
                                        gemini_tool_names.insert(tid.to_string(), clean_name.clone());
                                    }
                                    last_tool = Some(clean_name.clone());
                                    emit(CopilotStreamEvent {
                                        request_id: request_id.clone(),
                                        kind: "tool_start".to_string(),
                                        phase: Some(format!("Running {clean_name}…")),
                                        tool: Some(clean_name),
                                        text: None,
                                        ok: None,
                                    });
                                }
                                "tool_result" => {
                                    let tool_name = val
                                        .get("tool_id")
                                        .and_then(|v| v.as_str())
                                        .and_then(|tid| gemini_tool_names.get(tid).cloned())
                                        .or_else(|| last_tool.clone())
                                        .map(|t| sanitize_stream_tool_name(&t, &mcp_auth));
                                    let status_str = val
                                        .get("status")
                                        .and_then(|v| v.as_str())
                                        .unwrap_or("success");
                                    let ok = !matches!(status_str, "error" | "failed");
                                    emit(CopilotStreamEvent {
                                        request_id: request_id.clone(),
                                        kind: "tool_done".to_string(),
                                        phase: Some(if ok {
                                            "Tool finished".to_string()
                                        } else {
                                            "Tool warning".to_string()
                                        }),
                                        tool: tool_name,
                                        text: None,
                                        ok: Some(ok),
                                    });
                                }
                                "error" => {
                                    let msg = val
                                        .get("message")
                                        .and_then(|v| v.as_str())
                                        .or_else(|| {
                                            val.get("error").and_then(|e| {
                                                e.as_str().or_else(|| {
                                                    e.get("message").and_then(|m| m.as_str())
                                                })
                                            })
                                        })
                                        .unwrap_or("Gemini stream error");
                                    let safe_msg = scrub_secrets(msg.to_string(), &mcp_auth);
                                    emit(CopilotStreamEvent {
                                        request_id: request_id.clone(),
                                        kind: "error".to_string(),
                                        phase: Some("Error".to_string()),
                                        tool: None,
                                        text: Some(safe_msg),
                                        ok: Some(false),
                                    });
                                }
                                "result" => {
                                    if val.get("status").and_then(|v| v.as_str()) == Some("error") {
                                        let msg = val
                                            .get("error")
                                            .and_then(|e| e.as_str().or_else(|| e.get("message").and_then(|m| m.as_str())))
                                            .unwrap_or("Gemini turn failed");
                                        emit(CopilotStreamEvent {
                                            request_id: request_id.clone(),
                                            kind: "error".to_string(),
                                            phase: Some("Error".to_string()),
                                            tool: None,
                                            text: Some(scrub_secrets(msg.to_string(), &mcp_auth)),
                                            ok: Some(false),
                                        });
                                    } else if let Some(res) = val
                                        .get("response")
                                        .or_else(|| val.get("result"))
                                        .and_then(|v| v.as_str())
                                    {
                                        if !res.is_empty() {
                                            final_result =
                                                Some(scrub_secrets(res.to_string(), &mcp_auth));
                                        }
                                    }
                                }
                                _ => {}
                            }
                            continue;
                        }
                    }
                    let safe = scrub_secrets(raw_line, &mcp_auth);
                    push_bounded(&mut plain_buf, &safe, limit);
                    if !saw_structured_frame && !safe.is_empty() {
                        emit(CopilotStreamEvent {
                            request_id: request_id.clone(),
                            kind: "delta".to_string(),
                            phase: Some("Responding…".to_string()),
                            tool: None,
                            text: Some(safe),
                            ok: None,
                        });
                    }
                }
                CopilotProvider::Ollama | CopilotProvider::MlxLocal => {
                    let safe = scrub_secrets(raw_line, &mcp_auth);
                    push_bounded(&mut plain_buf, &safe, limit);
                    if !safe.is_empty() {
                        emit(CopilotStreamEvent {
                            request_id: request_id.clone(),
                            kind: "delta".to_string(),
                            phase: Some("Responding…".to_string()),
                            tool: None,
                            text: Some(safe),
                            ok: None,
                        });
                    }
                }
            },
            Err(_) => break,
        }
    }

    if saw_structured_frame {
        if !saw_thinking_delta {
            if let Some(ref th) = last_assistant_thinking {
                if !th.is_empty() {
                    push_bounded(&mut thinking_buf, th, limit);
                    emit(CopilotStreamEvent {
                        request_id: request_id.clone(),
                        kind: "thinking_delta".to_string(),
                        phase: Some("Reasoning…".to_string()),
                        tool: None,
                        text: Some(th.clone()),
                        ok: None,
                    });
                }
            }
        }
        if !saw_text_delta {
            if let Some(ref res) = final_result {
                if !res.is_empty() {
                    emit(CopilotStreamEvent {
                        request_id: request_id.clone(),
                        kind: "delta".to_string(),
                        phase: Some("Responding…".to_string()),
                        tool: None,
                        text: Some(res.clone()),
                        ok: None,
                    });
                }
            } else if let Some(ref snap) = last_assistant {
                if !snap.is_empty() {
                    emit(CopilotStreamEvent {
                        request_id: request_id.clone(),
                        kind: "delta".to_string(),
                        phase: Some("Responding…".to_string()),
                        tool: None,
                        text: Some(snap.clone()),
                        ok: None,
                    });
                }
            }
        }
        let stdout = if !streamed.trim().is_empty() {
            streamed
        } else if let Some(res) = final_result.filter(|s| !s.trim().is_empty()) {
            res
        } else {
            last_assistant.unwrap_or_default()
        };
        StreamReadOutput {
            stdout,
            thinking: thinking_buf,
        }
    } else {
        StreamReadOutput {
            stdout: plain_buf,
            thinking: thinking_buf,
        }
    }
}

/// Outcome of a loopback Ollama `/api/chat` HTTP streaming request, distinguishing
/// "daemon unreachable" (safe to fall back to `ollama run`) from "daemon returned HTTP error"
/// (MUST NOT fall back to `ollama run`, preventing outbound model pulls in Air-Gap mode).
pub enum OllamaHttpOutcome {
    Unreachable,
    HttpError {
        status_code: u16,
        message: String,
    },
    Completed {
        stdout: String,
        thinking: String,
        stderr: String,
        timed_out: bool,
        cancelled: bool,
        had_error: bool,
    },
}

enum ChunkState {
    SizeLine,
    Data(usize),
    TrailerCrlf,
    Done,
}

/// Stream local Ollama `/api/chat` NDJSON directly from loopback (`127.0.0.1:11434`) using a
/// byte-level RFC 9112 HTTP/1.1 framing decoder (handles split UTF-8, split JSON across chunks,
/// chunk extensions, `Content-Length`, `WouldBlock`/`TimedOut` without dropping buffered bytes,
/// cancellation, `{"error":...}` frames, and final secret scrubbing).
#[allow(clippy::too_many_arguments)]
pub fn run_ollama_http_chat_streaming(
    addr: &str,
    model: &str,
    prompt: &str,
    timeout: Duration,
    request_id: &str,
    mcp_auth: &McpLaunchAuth,
    cancel_handle: Option<&Arc<CancelHandle>>,
    on_event: Option<&Arc<dyn Fn(CopilotStreamEvent) + Send + Sync>>,
) -> OllamaHttpOutcome {
    if cancel_handle.is_some_and(|h| h.is_cancelled()) {
        return OllamaHttpOutcome::Completed {
            stdout: String::new(),
            thinking: String::new(),
            stderr: String::new(),
            timed_out: false,
            cancelled: true,
            had_error: false,
        };
    }
    let Ok(sock) = addr.parse::<SocketAddr>() else {
        return OllamaHttpOutcome::Unreachable;
    };
    if !sock.ip().is_loopback() {
        return OllamaHttpOutcome::Unreachable;
    }
    let Ok(mut stream) = TcpStream::connect_timeout(&sock, Duration::from_millis(500)) else {
        return OllamaHttpOutcome::Unreachable;
    };
    let _ = stream.set_read_timeout(Some(Duration::from_millis(150)));
    let _ = stream.set_write_timeout(Some(Duration::from_secs(5)));

    let body = serde_json::json!({
        "model": model,
        "stream": true,
        "messages": [
            { "role": "user", "content": prompt }
        ]
    })
    .to_string();
    let req = format!(
        "POST /api/chat HTTP/1.1\r\nHost: {addr}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        body.len(),
        body
    );
    if stream.write_all(req.as_bytes()).is_err() || stream.flush().is_err() {
        return OllamaHttpOutcome::Unreachable;
    }

    let start = Instant::now();
    let mut raw_buf: Vec<u8> = Vec::new();
    let mut tmp = [0u8; 4096];
    let mut total_wire_bytes: usize = 0;

    // 1. Read HTTP response headers cleanly without ever dropping partial bytes on TimedOut.
    let hdr_end = loop {
        if cancel_handle.is_some_and(|h| h.is_cancelled()) {
            return OllamaHttpOutcome::Completed {
                stdout: String::new(),
                thinking: String::new(),
                stderr: String::new(),
                timed_out: false,
                cancelled: true,
                had_error: false,
            };
        }
        if start.elapsed() >= timeout {
            return OllamaHttpOutcome::Completed {
                stdout: String::new(),
                thinking: String::new(),
                stderr: String::new(),
                timed_out: true,
                cancelled: false,
                had_error: false,
            };
        }
        if let Some(pos) = find_bytes(&raw_buf, b"\r\n\r\n") {
            break pos;
        }
        if raw_buf.len() >= MAX_HTTP_HEADER_BYTES {
            return OllamaHttpOutcome::HttpError {
                status_code: 502,
                message: "Local Ollama HTTP response headers exceeded 16 KiB limit.".to_string(),
            };
        }
        match stream.read(&mut tmp) {
            Ok(0) => return OllamaHttpOutcome::Unreachable,
            Ok(n) => {
                total_wire_bytes = total_wire_bytes.saturating_add(n);
                if total_wire_bytes > MAX_WIRE_BYTES {
                    return OllamaHttpOutcome::HttpError {
                        status_code: 502,
                        message: "Local Ollama HTTP response exceeded total wire byte limit."
                            .to_string(),
                    };
                }
                raw_buf.extend_from_slice(&tmp[..n]);
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut =>
            {
                continue;
            }
            Err(_) => return OllamaHttpOutcome::Unreachable,
        }
    };

    let headers_str = String::from_utf8_lossy(&raw_buf[..hdr_end]).into_owned();
    let status_line = headers_str.lines().next().unwrap_or("");
    let status_code = status_line
        .split_whitespace()
        .nth(1)
        .and_then(|s| s.parse::<u16>().ok())
        .unwrap_or(0);
    let mut is_chunked = false;
    let mut content_length: Option<usize> = None;
    for hline in headers_str.lines().skip(1) {
        let lower = hline.to_ascii_lowercase();
        if lower.starts_with("transfer-encoding:") && lower.contains("chunked") {
            is_chunked = true;
        } else if let Some(val) = lower.strip_prefix("content-length:") {
            content_length = val.trim().parse::<usize>().ok();
        }
    }

    // Remove headers from `raw_buf`, keeping any initial body bytes intact.
    raw_buf.drain(..hdr_end + 4);

    if status_code != 200 {
        let err_deadline = Instant::now() + Duration::from_millis(800);
        let mut err_body = raw_buf;
        while err_body.len() < 16 * 1024 && Instant::now() < err_deadline {
            match stream.read(&mut tmp) {
                Ok(0) => break,
                Ok(n) => err_body.extend_from_slice(&tmp[..n]),
                Err(_) => break,
            }
        }
        let decoded = if is_chunked {
            decode_http_chunked_bytes(&err_body)
        } else {
            err_body
        };
        let body_text = String::from_utf8_lossy(&decoded);
        let extracted = serde_json::from_str::<serde_json::Value>(body_text.trim())
            .ok()
            .and_then(|v| v.get("error").and_then(|e| e.as_str()).map(str::to_string))
            .unwrap_or_else(|| body_text.trim().to_string());
        let msg = if extracted.is_empty() {
            format!("Local Ollama returned HTTP {status_code} for model '{model}'.")
        } else {
            format!("Local Ollama HTTP {status_code}: {extracted}")
        };
        return OllamaHttpOutcome::HttpError {
            status_code,
            message: scrub_secrets(msg, mcp_auth),
        };
    }

    let emit = |ev: CopilotStreamEvent| {
        if let Some(cb) = on_event {
            cb(ev);
        }
    };

    let mut out_text = String::new();
    let mut out_thinking = String::new();
    let mut out_err = String::new();
    let mut in_thinking = false;
    let mut timed_out = false;
    let mut cancelled = false;
    let mut done_frame = false;
    let mut had_error = false;
    let mut line_bytes: Vec<u8> = Vec::new();
    let mut chunk_state = ChunkState::SizeLine;
    let mut total_body_bytes: usize = 0;

    let mut process_ndjson_line = |raw_line_bytes: &[u8]| -> bool {
        let line_str = String::from_utf8_lossy(raw_line_bytes);
        let trimmed = line_str.trim();
        if trimmed.is_empty() {
            return false;
        }
        let Ok(val) = serde_json::from_str::<serde_json::Value>(trimmed) else {
            return false;
        };
        if let Some(err_str) = val
            .get("error")
            .and_then(|v| v.as_str())
            .filter(|s| !s.is_empty())
        {
            had_error = true;
            let safe_err = scrub_secrets(err_str.to_string(), mcp_auth);
            push_bounded(&mut out_err, &safe_err, MAX_OUTPUT_BYTES);
            emit(CopilotStreamEvent {
                request_id: request_id.to_string(),
                kind: "error".to_string(),
                phase: Some("Error".to_string()),
                tool: None,
                text: Some(safe_err),
                ok: Some(false),
            });
            return true;
        }
        if let Some(msg) = val.get("message") {
            if let Some(th) = msg
                .get("thinking")
                .and_then(|v| v.as_str())
                .filter(|s| !s.is_empty())
            {
                let safe = scrub_secrets(th.to_string(), mcp_auth);
                if !in_thinking {
                    in_thinking = true;
                    emit(CopilotStreamEvent {
                        request_id: request_id.to_string(),
                        kind: "status".to_string(),
                        phase: Some("Reasoning…".to_string()),
                        tool: None,
                        text: None,
                        ok: None,
                    });
                }
                push_bounded(&mut out_thinking, &safe, MAX_OUTPUT_BYTES);
                emit(CopilotStreamEvent {
                    request_id: request_id.to_string(),
                    kind: "thinking_delta".to_string(),
                    phase: Some("Reasoning…".to_string()),
                    tool: None,
                    text: Some(safe),
                    ok: None,
                });
            }
            if let Some(content) = msg
                .get("content")
                .and_then(|v| v.as_str())
                .filter(|s| !s.is_empty())
            {
                in_thinking = false;
                let safe = scrub_secrets(content.to_string(), mcp_auth);
                push_bounded(&mut out_text, &safe, MAX_OUTPUT_BYTES);
                emit(CopilotStreamEvent {
                    request_id: request_id.to_string(),
                    kind: "delta".to_string(),
                    phase: Some("Responding…".to_string()),
                    tool: None,
                    text: Some(safe),
                    ok: None,
                });
            }
        }
        val.get("done").and_then(|v| v.as_bool()) == Some(true)
    };

    let feed_payload_bytes = |payload: &[u8],
                              line_bytes: &mut Vec<u8>,
                              done_frame: &mut bool,
                              process: &mut dyn FnMut(&[u8]) -> bool|
     -> Result<(), ()> {
        for &b in payload {
            if b == b'\n' {
                if process(line_bytes) {
                    *done_frame = true;
                }
                line_bytes.clear();
            } else {
                if line_bytes.len() >= MAX_STREAM_LINE_BYTES {
                    return Err(());
                }
                line_bytes.push(b);
            }
        }
        Ok(())
    };

    if content_length.is_some_and(|cl| cl >= MAX_RESPONSE_BODY_BYTES) {
        return OllamaHttpOutcome::HttpError {
            status_code: 502,
            message: format!(
                "Local Ollama response body exceeded {MAX_RESPONSE_BODY_BYTES} byte limit."
            ),
        };
    }

    let mut eof = false;
    loop {
        // Drain decoded payload out of `raw_buf`
        if is_chunked {
            loop {
                match chunk_state {
                    ChunkState::SizeLine => {
                        let Some(crlf) = find_bytes(&raw_buf, b"\r\n") else {
                            if raw_buf.len() > MAX_CHUNK_HEADER_BYTES {
                                return OllamaHttpOutcome::HttpError {
                                    status_code: 502,
                                    message: format!(
                                        "Local Ollama HTTP chunk header exceeded {MAX_CHUNK_HEADER_BYTES} byte limit."
                                    ),
                                };
                            }
                            break;
                        };
                        if crlf > MAX_CHUNK_HEADER_BYTES {
                            return OllamaHttpOutcome::HttpError {
                                status_code: 502,
                                message: format!(
                                    "Local Ollama HTTP chunk header exceeded {MAX_CHUNK_HEADER_BYTES} byte limit."
                                ),
                            };
                        }
                        let hdr_part = &raw_buf[..crlf];
                        let size_part = match hdr_part.iter().position(|&b| b == b';') {
                            Some(semi) => &hdr_part[..semi],
                            None => hdr_part,
                        };
                        let parsed = parse_rfc9112_chunk_size(size_part);
                        raw_buf.drain(..crlf + 2);
                        match parsed {
                            Some(0) => {
                                chunk_state = ChunkState::Done;
                                break;
                            }
                            Some(sz) => {
                                chunk_state = ChunkState::Data(sz);
                            }
                            None => {
                                return OllamaHttpOutcome::HttpError {
                                    status_code: 502,
                                    message: "Malformed HTTP chunked encoding from local Ollama: invalid chunk size line."
                                        .to_string(),
                                };
                            }
                        }
                    }
                    ChunkState::Data(rem) => {
                        if raw_buf.is_empty() {
                            break;
                        }
                        let take = rem.min(raw_buf.len());
                        if total_body_bytes.saturating_add(take) >= MAX_RESPONSE_BODY_BYTES {
                            return OllamaHttpOutcome::HttpError {
                                status_code: 502,
                                message: format!(
                                    "Local Ollama response body exceeded {MAX_RESPONSE_BODY_BYTES} byte limit."
                                ),
                            };
                        }
                        if feed_payload_bytes(
                            &raw_buf[..take],
                            &mut line_bytes,
                            &mut done_frame,
                            &mut process_ndjson_line,
                        )
                        .is_err()
                        {
                            return OllamaHttpOutcome::HttpError {
                                status_code: 502,
                                message: format!(
                                    "Local Ollama streaming line exceeded {MAX_STREAM_LINE_BYTES} byte limit."
                                ),
                            };
                        }
                        raw_buf.drain(..take);
                        total_body_bytes = total_body_bytes.saturating_add(take);
                        if take == rem {
                            chunk_state = ChunkState::TrailerCrlf;
                        } else {
                            chunk_state = ChunkState::Data(rem - take);
                        }
                    }
                    ChunkState::TrailerCrlf => {
                        if raw_buf.len() < 2 {
                            break;
                        }
                        if &raw_buf[..2] != b"\r\n" {
                            return OllamaHttpOutcome::HttpError {
                                status_code: 502,
                                message: "Malformed HTTP chunked encoding from local Ollama: missing CRLF trailer."
                                    .to_string(),
                            };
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
            let take = match content_length {
                Some(cl) => raw_buf.len().min(cl.saturating_sub(total_body_bytes)),
                None => raw_buf.len(),
            };
            if take > 0 {
                if total_body_bytes.saturating_add(take) >= MAX_RESPONSE_BODY_BYTES {
                    return OllamaHttpOutcome::HttpError {
                        status_code: 502,
                        message: format!(
                            "Local Ollama response body exceeded {MAX_RESPONSE_BODY_BYTES} byte limit."
                        ),
                    };
                }
                if feed_payload_bytes(
                    &raw_buf[..take],
                    &mut line_bytes,
                    &mut done_frame,
                    &mut process_ndjson_line,
                )
                .is_err()
                {
                    return OllamaHttpOutcome::HttpError {
                        status_code: 502,
                        message: format!(
                            "Local Ollama streaming line exceeded {MAX_STREAM_LINE_BYTES} byte limit."
                        ),
                    };
                }
                raw_buf.drain(..take);
                total_body_bytes = total_body_bytes.saturating_add(take);
            }
            if content_length.is_some_and(|cl| total_body_bytes >= cl) {
                break;
            }
        }

        if done_frame {
            break;
        }
        if eof {
            if is_chunked && !matches!(chunk_state, ChunkState::Done) {
                return OllamaHttpOutcome::HttpError {
                    status_code: 502,
                    message: "Malformed HTTP chunked encoding from local Ollama: unexpected EOF before chunk terminator."
                        .to_string(),
                };
            }
            break;
        }
        if cancel_handle.is_some_and(|h| h.is_cancelled()) {
            cancelled = true;
            break;
        }
        if start.elapsed() >= timeout {
            timed_out = true;
            break;
        }

        match stream.read(&mut tmp) {
            Ok(0) => {
                eof = true;
            }
            Ok(n) => {
                total_wire_bytes = total_wire_bytes.saturating_add(n);
                if total_wire_bytes > MAX_WIRE_BYTES {
                    return OllamaHttpOutcome::HttpError {
                        status_code: 502,
                        message: "Local Ollama HTTP response exceeded total wire byte limit."
                            .to_string(),
                    };
                }
                raw_buf.extend_from_slice(&tmp[..n]);
            }
            Err(e)
                if e.kind() == std::io::ErrorKind::WouldBlock
                    || e.kind() == std::io::ErrorKind::TimedOut =>
            {
                continue;
            }
            Err(_) => {
                eof = true;
            }
        }
    }

    if !cancelled && !timed_out && !done_frame && !line_bytes.is_empty() {
        let _ = process_ndjson_line(&line_bytes);
    }

    // Final full-buffer secret scrub catches tokens split across adjacent streaming chunks.
    let final_stdout = scrub_secrets(out_text, mcp_auth);
    let final_thinking = scrub_secrets(out_thinking, mcp_auth);
    let final_stderr = scrub_secrets(out_err, mcp_auth);
    OllamaHttpOutcome::Completed {
        stdout: final_stdout,
        thinking: final_thinking,
        stderr: final_stderr,
        timed_out,
        cancelled,
        had_error,
    }
}

fn read_bounded<R: Read>(mut reader: R, limit: usize) -> String {
    let mut buf = Vec::new();
    let mut chunk = [0u8; 4096];
    loop {
        match reader.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => {
                let remaining = limit.saturating_sub(buf.len());
                if remaining > 0 {
                    buf.extend_from_slice(&chunk[..n.min(remaining)]);
                }
                // Continue draining to EOF past `limit` so child never gets SIGPIPE (`SEC-11`, `H4`).
            }
            Err(_) => break,
        }
    }
    String::from_utf8_lossy(&buf).to_string()
}

/// Enforce Privacy Shield and (unless `dry_run`) execute the local personal AI CLI non-interactively.
pub fn run_copilot_prompt_with_policy(
    req: &CopilotPromptRequest,
    server_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    audit_dir: Option<&Path>,
    search_dirs: &[PathBuf],
) -> Result<CopilotPromptResponse, DesktopError> {
    run_copilot_prompt_with_mcp(
        req,
        server_tier,
        mcp_http_url,
        skill_path,
        audit_dir,
        search_dirs,
        &McpLaunchAuth::default(),
    )
}

/// Enforce Privacy Shield, attach ephemeral authenticated MCP client wiring (`0600` config / env var,
/// auto-cleaned on drop, zero bearer tokens in argv or logs), and execute the local AI CLI.
pub fn run_copilot_prompt_with_mcp(
    req: &CopilotPromptRequest,
    server_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    audit_dir: Option<&Path>,
    search_dirs: &[PathBuf],
    mcp_auth: &McpLaunchAuth,
) -> Result<CopilotPromptResponse, DesktopError> {
    run_copilot_prompt_with_mcp_streaming(
        req,
        server_tier,
        mcp_http_url,
        skill_path,
        audit_dir,
        search_dirs,
        mcp_auth,
        None,
        None,
    )
}

/// Streaming variant of [`run_copilot_prompt_with_mcp`] supporting live thinking, tool calls,
/// and token deltas across Claude, Codex, Gemini, and Ollama.
#[allow(clippy::too_many_arguments)]
pub fn run_copilot_prompt_with_mcp_streaming(
    req: &CopilotPromptRequest,
    server_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    audit_dir: Option<&Path>,
    search_dirs: &[PathBuf],
    mcp_auth: &McpLaunchAuth,
    request_id: Option<&str>,
    on_event: Option<Arc<dyn Fn(CopilotStreamEvent) + Send + Sync>>,
) -> Result<CopilotPromptResponse, DesktopError> {
    run_copilot_prompt_with_mcp_streaming_cancellable(
        req,
        server_tier,
        mcp_http_url,
        skill_path,
        audit_dir,
        search_dirs,
        mcp_auth,
        request_id,
        None,
        false,
        on_event,
    )
}

/// Sized adapter wrapping a dynamic `Arc<dyn LocalToolExecutor + Send + Sync>` for
/// `local_agent::run_local_tool_loop`.
struct ArcLocalToolExecutor(Arc<dyn LocalToolExecutor + Send + Sync>);

impl LocalToolExecutor for ArcLocalToolExecutor {
    fn current_context(&self) -> LocalDocumentContext {
        self.0.current_context()
    }

    fn execute_tool(
        &self,
        tool_name: &str,
        canonical_args: serde_json::Value,
    ) -> LocalToolExecutionResult {
        self.0.execute_tool(tool_name, canonical_args)
    }
}

/// Optional local-agent wiring for Ollama (`/api/chat`) and Apple Silicon MLX
/// (`/v1/chat/completions`) tool-calling runs (`LocalToolAgentLoop`).
#[derive(Clone, Default)]
pub struct LocalAgentLaunchContext {
    pub executor: Option<Arc<dyn LocalToolExecutor + Send + Sync>>,
    /// Optional strictly-loopback Ollama endpoint override (defaults to `http://127.0.0.1:11434`).
    pub ollama_endpoint_override: Option<String>,
    /// Optional strictly-loopback MLX endpoint override (defaults to `FIGSMITH_MLX_URL`, then `:8080`, then `:1234`).
    pub mlx_endpoint_override: Option<String>,
}

/// Forward a `local_agent::LocalAgentEvent` into FigSmith's real-time `CopilotStreamEvent`
/// channel (`figsmith:copilot-stream`), scrubbing secrets and matching Claude/Codex/Gemini pills.
pub fn forward_local_agent_event(
    ev: &LocalAgentEvent,
    request_id: &str,
    mcp_auth: &McpLaunchAuth,
    in_thinking: &mut bool,
    emit: &mut dyn FnMut(CopilotStreamEvent),
) {
    match ev {
        LocalAgentEvent::ThinkingDelta { delta, .. } => {
            let safe = scrub_secrets(delta.clone(), mcp_auth);
            if !safe.is_empty() {
                if !*in_thinking {
                    *in_thinking = true;
                    emit(CopilotStreamEvent {
                        request_id: request_id.to_string(),
                        kind: "status".to_string(),
                        phase: Some("Reasoning…".to_string()),
                        tool: None,
                        text: None,
                        ok: None,
                    });
                }
                emit(CopilotStreamEvent {
                    request_id: request_id.to_string(),
                    kind: "thinking_delta".to_string(),
                    phase: Some("Reasoning…".to_string()),
                    tool: None,
                    text: Some(safe),
                    ok: None,
                });
            }
        }
        LocalAgentEvent::TextDelta { delta, .. } => {
            *in_thinking = false;
            let safe = scrub_secrets(delta.clone(), mcp_auth);
            if !safe.is_empty() {
                emit(CopilotStreamEvent {
                    request_id: request_id.to_string(),
                    kind: "delta".to_string(),
                    phase: Some("Responding…".to_string()),
                    tool: None,
                    text: Some(safe),
                    ok: None,
                });
            }
        }
        LocalAgentEvent::ToolCallStart { tool_name, .. } => {
            *in_thinking = false;
            let clean = sanitize_stream_tool_name(tool_name, mcp_auth);
            emit(CopilotStreamEvent {
                request_id: request_id.to_string(),
                kind: "tool_start".to_string(),
                phase: Some(format!("Running {clean}…")),
                tool: Some(clean),
                text: None,
                ok: None,
            });
        }
        LocalAgentEvent::ToolCallResult { tool_name, ok, .. } => {
            let clean = sanitize_stream_tool_name(tool_name, mcp_auth);
            emit(CopilotStreamEvent {
                request_id: request_id.to_string(),
                kind: "tool_done".to_string(),
                phase: Some(if *ok {
                    "Tool finished".to_string()
                } else {
                    "Tool warning".to_string()
                }),
                tool: Some(clean),
                text: None,
                ok: Some(*ok),
            });
        }
        LocalAgentEvent::Finished {
            cancelled,
            timed_out,
            ..
        } => {
            emit(CopilotStreamEvent {
                request_id: request_id.to_string(),
                kind: if *cancelled { "cancelled" } else { "done" }.to_string(),
                phase: None,
                tool: None,
                text: None,
                ok: Some(!*cancelled && !*timed_out),
            });
        }
    }
}

fn build_local_agent_system_extra(
    animate_mode: bool,
    effective_tier: PrivacyTier,
    brief: Option<&CopilotMotionBrief>,
) -> String {
    if animate_mode {
        let open_tier = effective_tier == PrivacyTier::OpenLocalDefault;
        let mut out = String::from(
            "Animate mode: NEVER alter base artwork. Call get_scene_summary first, then configure_motion -> add_motion_beat -> animate_nodes -> validate_motion.",
        );
        if let Some(b) = brief {
            let preset_json =
                serde_json::to_string(&b.preset).unwrap_or_else(|_| "\"tweet-16x9\"".into());
            let backdrop_json =
                serde_json::to_string(&b.backdrop).unwrap_or_else(|_| "\"obsidian\"".into());
            out.push_str(&format!(
                "\nRequested motion config: preset={preset_json}, durationS={}, seamlessLoop={}, backdrop={backdrop_json}.",
                b.duration_s, b.seamless_loop
            ));
            if open_tier {
                if let Some(t) = b
                    .paper_title
                    .as_deref()
                    .map(str::trim)
                    .filter(|s| !s.is_empty())
                {
                    out.push_str(&format!("\nApproved paper title: {t}"));
                }
                if let Some(d) = b.doi.as_deref().map(str::trim).filter(|s| !s.is_empty()) {
                    out.push_str(&format!("\nApproved DOI: {d}"));
                }
                if let Some(f) = b
                    .key_finding
                    .as_deref()
                    .map(str::trim)
                    .filter(|s| !s.is_empty())
                {
                    out.push_str(&format!("\nApproved key finding: {f}"));
                }
            } else {
                out.push_str(
                    "\n[R-18 Privacy Shield active: paper title, DOI, and key finding redacted.]",
                );
            }
        }
        out
    } else {
        "Build rules: call search_icons before place_icon; use north/east/south/west ports for connect_nodes; keep labels >= 7 pt with explicit \\n line breaks.".to_string()
    }
}

/// Full cancellable streaming runner invoked by Tauri Desktop commands.
#[allow(clippy::too_many_arguments)]
pub fn run_copilot_prompt_with_mcp_streaming_cancellable(
    req: &CopilotPromptRequest,
    server_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    audit_dir: Option<&Path>,
    search_dirs: &[PathBuf],
    mcp_auth: &McpLaunchAuth,
    request_id: Option<&str>,
    cancel_handle: Option<Arc<CancelHandle>>,
    prefer_ollama_http: bool,
    on_event: Option<Arc<dyn Fn(CopilotStreamEvent) + Send + Sync>>,
) -> Result<CopilotPromptResponse, DesktopError> {
    run_copilot_prompt_with_local_agent(
        req,
        server_tier,
        mcp_http_url,
        skill_path,
        audit_dir,
        search_dirs,
        mcp_auth,
        request_id,
        cancel_handle,
        prefer_ollama_http,
        None,
        on_event,
    )
}

/// Full cancellable streaming runner with live in-process `LocalToolAgentLoop` support for both
/// local Ollama (`/api/chat`) and Apple Silicon MLX (`/v1/chat/completions`).
#[allow(clippy::too_many_arguments)]
pub fn run_copilot_prompt_with_local_agent(
    req: &CopilotPromptRequest,
    server_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    audit_dir: Option<&Path>,
    search_dirs: &[PathBuf],
    mcp_auth: &McpLaunchAuth,
    request_id: Option<&str>,
    cancel_handle: Option<Arc<CancelHandle>>,
    prefer_ollama_http: bool,
    local_agent_ctx: Option<LocalAgentLaunchContext>,
    on_event: Option<Arc<dyn Fn(CopilotStreamEvent) + Send + Sync>>,
) -> Result<CopilotPromptResponse, DesktopError> {
    let provider = CopilotProvider::parse(&req.provider)?;
    let animate_mode = is_animate_mode(req.mode.as_deref())?;

    if req.prompt.trim().is_empty() {
        return Err(DesktopError::BadRequest(
            "Copilot prompt must not be empty".to_string(),
        ));
    }
    if req.prompt.len() > MAX_PROMPT_BYTES {
        return Err(DesktopError::BadRequest(
            "Copilot prompt exceeds 1 MiB limit".to_string(),
        ));
    }
    if req.prompt.contains('\0') {
        return Err(DesktopError::BadRequest(
            "Copilot prompt must not contain NUL bytes".to_string(),
        ));
    }

    let validated_model = match req.model.as_deref() {
        Some(m) if !m.trim().is_empty() => Some(validate_model_name(m)?),
        _ => None,
    };

    let validated_effort = match req.effort.as_deref() {
        Some(e) if !e.trim().is_empty() => Some(validate_effort_level(e)?),
        _ => None,
    };

    // Monotonic strictest privacy tier: caller may tighten, NEVER relax server policy.
    let effective_tier = match req.privacy_tier {
        Some(client_tier) => PrivacyTier::strictest(server_tier, client_tier),
        None => server_tier,
    };

    // 1. Air-gapped hard gate BEFORE any binary lookup or subprocess spawn.
    if effective_tier == PrivacyTier::AirgappedLocalOnly && !provider.is_local_only() {
        log_copilot_audit(
            audit_dir,
            effective_tier,
            provider,
            "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED",
        );
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Air-gapped local-only mode blocks cloud CLI '{}'. Switch to local 'ollama' or 'mlx_local' instead.",
            provider.binary_name()
        )));
    }

    // 2. Metrics-only pixel redaction gate on cloud CLIs.
    if effective_tier == PrivacyTier::MetricsOnlyRedaction
        && !provider.is_local_only()
        && (req.has_image_attachment || prompt_contains_embedded_pixels(&req.prompt))
    {
        log_copilot_audit(audit_dir, effective_tier, provider, "PRIVACY_PIXEL_REDACTED");
        return Err(DesktopError::PrivacyPixelRedacted(format!(
            "Metrics-only redaction blocks image attachments / data:image payloads on cloud CLI '{}'.",
            provider.binary_name()
        )));
    }

    // Validate MLX & Ollama loopback overrides early (including dry-run) so non-loopback
    // endpoints are hard-blocked by R-18 before any socket can open (`P2-9`).
    let env_mlx_url = std::env::var(MLX_URL_ENV).ok();
    let explicit_mlx_override = local_agent_ctx
        .as_ref()
        .and_then(|c| c.mlx_endpoint_override.as_deref())
        .or(env_mlx_url.as_deref());
    let mlx_candidates = if provider == CopilotProvider::MlxLocal {
        Some(mlx_candidate_endpoints(explicit_mlx_override)?)
    } else {
        None
    };

    let env_ollama_url = std::env::var(OLLAMA_URL_ENV).ok();
    let explicit_ollama_override = local_agent_ctx
        .as_ref()
        .and_then(|c| c.ollama_endpoint_override.as_deref())
        .or(env_ollama_url.as_deref());
    let ollama_endpoint = if provider == CopilotProvider::Ollama {
        Some(ollama_endpoint_from_override(explicit_ollama_override)?)
    } else {
        None
    };

    let base_args = build_provider_args(
        provider,
        validated_model.as_deref(),
        validated_effort.as_deref(),
    );
    let resolved = if provider == CopilotProvider::MlxLocal {
        None
    } else {
        resolve_binary_in_dirs(provider.binary_name(), search_dirs)
    };

    if req.dry_run {
        log_copilot_audit(audit_dir, effective_tier, provider, "dry_run_allowed");
        let dry_bin = if provider == CopilotProvider::MlxLocal {
            mlx_candidates
                .as_ref()
                .and_then(|v| v.first())
                .map(|ep| ep.base_url.clone())
        } else {
            resolved.map(|p| p.to_string_lossy().to_string())
        };
        return Ok(CopilotPromptResponse {
            provider,
            binary_path: dry_bin,
            args: base_args,
            privacy_tier: effective_tier,
            executed: false,
            exit_code: None,
            timed_out: false,
            cancelled: false,
            thinking: String::new(),
            stdout: String::new(),
            stderr: String::new(),
            modified_docs: Vec::new(),
        });
    }

    let local_executor = local_agent_ctx.as_ref().and_then(|c| c.executor.clone());
    let can_use_local_tool_loop = match provider {
        CopilotProvider::MlxLocal => true,
        CopilotProvider::Ollama => prefer_ollama_http && local_executor.is_some(),
        _ => false,
    };

    if animate_mode && provider == CopilotProvider::Ollama && !can_use_local_tool_loop {
        log_copilot_audit(audit_dir, effective_tier, provider, "ollama_animate_unsupported");
        return Err(DesktopError::BadRequest(
            "Local Ollama CLI (`ollama run`) does not support live MCP tool calls in Animate mode. Start the local Ollama daemon (`ollama serve`) so FigSmith's local tool agent can drive Motion Studio tools."
                .to_string(),
        ));
    }

    let safe_user_prompt = sanitize_user_prompt_for_tier(&req.prompt, effective_tier);
    let stdin_payload = if animate_mode {
        let active_doc_id = extract_document_id_only(req.active_doc_json.as_deref());
        build_motion_stdin_payload(
            mcp_http_url,
            effective_tier,
            active_doc_id.as_deref(),
            req.active_doc_rev,
            req.motion_brief.as_ref(),
            &safe_user_prompt,
        )
    } else {
        let skill_text = skill_path
            .and_then(|p| std::fs::read_to_string(p).ok())
            .or_else(|| Some(figsmith_cli::mcp::EMBEDDED_SKILL_MD.to_string()));
        build_stdin_payload(mcp_http_url, skill_text.as_deref(), &safe_user_prompt)
    };

    let timeout = Duration::from_millis(
        req.timeout_ms
            .unwrap_or(DEFAULT_TIMEOUT_MS)
            .clamp(MIN_TIMEOUT_MS, MAX_TIMEOUT_MS),
    );

    let req_id_owned = request_id
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .unwrap_or("copilot-stream")
        .to_string();

    // Check cancellation before opening sockets, creating temp fixtures, or spawning subprocesses.
    if cancel_handle.as_ref().is_some_and(|h| h.is_cancelled()) {
        log_copilot_audit(audit_dir, effective_tier, provider, "cancelled");
        if let Some(cb) = &on_event {
            cb(CopilotStreamEvent {
                request_id: req_id_owned,
                kind: "cancelled".to_string(),
                phase: None,
                tool: None,
                text: None,
                ok: Some(false),
            });
        }
        return Ok(CopilotPromptResponse {
            provider,
            binary_path: resolved.map(|p| p.to_string_lossy().to_string()),
            args: base_args,
            privacy_tier: effective_tier,
            executed: false,
            exit_code: None,
            timed_out: false,
            cancelled: true,
            thinking: String::new(),
            stdout: String::new(),
            stderr: String::new(),
            modified_docs: Vec::new(),
        });
    }

    // Wave 2 Local Tool-Calling Agent Loop (`LocalToolAgentLoop`) for BOTH Ollama (`/api/chat`)
    // AND Apple Silicon MLX (`/v1/chat/completions`), bridging directly to the live MCP Harness
    // with authoritative `(documentId, rev)` injection (0 REVISION_CONFLICT) in Build AND Animate!
    if can_use_local_tool_loop {
        let executor_arc = local_executor.ok_or_else(|| {
            DesktopError::ToolError(format!(
                "Local provider '{}' requires an active FigSmith MCP bridge executor",
                provider.binary_name()
            ))
        })?;

        let (backend, endpoint, model) = match provider {
            CopilotProvider::Ollama => {
                let ep = ollama_endpoint
                    .clone()
                    .ok_or_else(|| DesktopError::ToolError("Missing validated Ollama endpoint".to_string()))?;
                let model = validated_model
                    .clone()
                    .unwrap_or_else(|| DEFAULT_OLLAMA_MODEL.to_string());
                (LocalBackendKind::OllamaChat, ep, model)
            }
            CopilotProvider::MlxLocal => {
                let candidates = mlx_candidates.unwrap_or_default();
                let has_explicit_override = explicit_mlx_override
                    .map(str::trim)
                    .is_some_and(|s| !s.is_empty());

                let (ep, probed_model) = if has_explicit_override && candidates.len() == 1 {
                    let ep = candidates[0].clone();
                    let first_model = if validated_model.is_none() {
                        probe_mlx_local_endpoints(
                            std::slice::from_ref(&ep),
                            Duration::from_millis(MLX_PROBE_TIMEOUT_MS),
                        )
                        .and_then(|(_, models)| models.into_iter().next())
                    } else {
                        None
                    };
                    (ep, first_model)
                } else if let Some((ep, models)) = probe_mlx_local_endpoints(
                    &candidates,
                    Duration::from_millis(MLX_PROBE_TIMEOUT_MS),
                ) {
                    (ep, models.into_iter().next())
                } else {
                    log_copilot_audit(audit_dir, effective_tier, provider, "mlx_unreachable");
                    return Err(DesktopError::ToolError(
                        "No local Apple Silicon MLX / OpenAI-compatible server found on 127.0.0.1:8080 or 127.0.0.1:1234. Start `mlx_lm.server --port 8080` or LM Studio locally."
                            .to_string(),
                    ));
                };

                let model = validated_model
                    .clone()
                    .or(probed_model)
                    .unwrap_or_else(|| DEFAULT_MLX_MODEL.to_string());
                (LocalBackendKind::OpenAiCompatMlx, ep, model)
            }
            _ => unreachable!(),
        };

        let cfg = LocalToolAgentConfig {
            endpoint_url: endpoint.base_url.clone(),
            backend,
            model,
            mode: if animate_mode {
                LocalAgentMode::Animate
            } else {
                LocalAgentMode::Build
            },
            privacy_tier: effective_tier,
            profile_override: if animate_mode {
                Some(MicroProfile::AnimateMotion)
            } else {
                None
            },
            max_rounds: 8,
            timeout_ms: timeout.as_millis() as u64,
            temperature: 0.1,
            system_prompt_extra: Some(build_local_agent_system_extra(
                animate_mode,
                effective_tier,
                req.motion_brief.as_ref(),
            )),
        };

        if let Some(cb) = &on_event {
            cb(CopilotStreamEvent {
                request_id: req_id_owned.clone(),
                kind: "status".to_string(),
                phase: Some("Thinking…".to_string()),
                tool: None,
                text: None,
                ok: None,
            });
        }

        let fallback_cancel = AtomicBool::new(false);
        let cancel_flag = cancel_handle
            .as_deref()
            .map(CancelHandle::cancel_flag)
            .unwrap_or(&fallback_cancel);
        let adapter = ArcLocalToolExecutor(executor_arc);
        let mut in_thinking = false;

        let loop_res = run_local_tool_loop_typed(
            &cfg,
            &safe_user_prompt,
            &adapter,
            cancel_flag,
            |ev| {
                if let Some(cb) = &on_event {
                    let mut sink = |stream_ev| cb(stream_ev);
                    forward_local_agent_event(
                        &ev,
                        &req_id_owned,
                        mcp_auth,
                        &mut in_thinking,
                        &mut sink,
                    );
                }
            },
        );

        match loop_res {
            Ok(report) => {
                let stdout = scrub_secrets(report.final_text, mcp_auth);
                let thinking = scrub_secrets(report.thinking, mcp_auth);
                let outcome = if report.cancelled {
                    "cancelled"
                } else if report.timed_out {
                    "timeout"
                } else {
                    "ok"
                };
                log_copilot_audit(audit_dir, effective_tier, provider, outcome);
                return Ok(CopilotPromptResponse {
                    provider,
                    binary_path: Some(report.endpoint),
                    args: base_args,
                    privacy_tier: effective_tier,
                    executed: true,
                    exit_code: if report.cancelled || report.timed_out {
                        None
                    } else {
                        Some(0)
                    },
                    timed_out: report.timed_out,
                    cancelled: report.cancelled,
                    thinking,
                    stdout,
                    stderr: String::new(),
                    modified_docs: Vec::new(),
                });
            }
            Err(local_err) => {
                // Always propagate R-18 privacy or bad-request blocks immediately.
                if let LocalHttpError::Other(err) = local_err {
                    if matches!(
                        err,
                        DesktopError::PrivacyAirgapBlocked(_)
                            | DesktopError::PrivacyPixelRedacted(_)
                            | DesktopError::Forbidden(_)
                            | DesktopError::BadRequest(_)
                    ) {
                        log_copilot_audit(audit_dir, effective_tier, provider, err.code());
                        return Err(err);
                    }
                    let safe_err = scrub_secrets(err.to_string(), mcp_auth);
                    log_copilot_audit(audit_dir, effective_tier, provider, "local_agent_error");
                    if let Some(cb) = &on_event {
                        cb(CopilotStreamEvent {
                            request_id: req_id_owned.clone(),
                            kind: "error".to_string(),
                            phase: Some("Error".to_string()),
                            tool: None,
                            text: Some(safe_err.clone()),
                            ok: Some(false),
                        });
                        cb(CopilotStreamEvent {
                            request_id: req_id_owned,
                            kind: "done".to_string(),
                            phase: None,
                            tool: None,
                            text: None,
                            ok: Some(false),
                        });
                    }
                    return Ok(CopilotPromptResponse {
                        provider,
                        binary_path: Some(endpoint.base_url),
                        args: base_args,
                        privacy_tier: effective_tier,
                        executed: true,
                        exit_code: Some(1),
                        timed_out: false,
                        cancelled: false,
                        thinking: String::new(),
                        stdout: String::new(),
                        stderr: safe_err,
                        modified_docs: Vec::new(),
                    });
                }

                // Typed dispatch (`P1-3`): ONLY `LocalHttpError::DaemonUnreachable` in non-airgap
                // Ollama Build mode without an explicit endpoint override may fall back to
                // `ollama run` CLI. HTTP 4xx/5xx, stream errors, and ALL `AirgappedLocalOnly`
                // runs NEVER fall back to CLI (preventing outbound `registry.ollama.ai` pulls).
                let has_ollama_override = explicit_ollama_override
                    .map(str::trim)
                    .is_some_and(|s| !s.is_empty());
                if let LocalHttpError::DaemonUnreachable(ref msg) = local_err {
                    if provider == CopilotProvider::Ollama
                        && effective_tier == PrivacyTier::AirgappedLocalOnly
                    {
                        let safe_err = scrub_secrets(
                            format!(
                                "Local Ollama HTTP daemon at {} is unreachable under airgapped_local_only mode ({msg}). Start `ollama serve` locally; `ollama run` CLI fallback is disabled in air-gap mode to prevent outbound model pulls.",
                                endpoint.base_url
                            ),
                            mcp_auth,
                        );
                        log_copilot_audit(
                            audit_dir,
                            effective_tier,
                            provider,
                            "ollama_daemon_unreachable_airgap",
                        );
                        if let Some(cb) = &on_event {
                            cb(CopilotStreamEvent {
                                request_id: req_id_owned.clone(),
                                kind: "error".to_string(),
                                phase: Some("Error".to_string()),
                                tool: None,
                                text: Some(safe_err.clone()),
                                ok: Some(false),
                            });
                            cb(CopilotStreamEvent {
                                request_id: req_id_owned,
                                kind: "done".to_string(),
                                phase: None,
                                tool: None,
                                text: None,
                                ok: Some(false),
                            });
                        }
                        return Err(DesktopError::ToolError(safe_err));
                    }
                    if provider == CopilotProvider::Ollama
                        && !animate_mode
                        && !has_ollama_override
                        && resolved.is_some()
                    {
                        // Fall through to local `ollama run` CLI below (non-airgap only).
                    } else {
                        let safe_err = scrub_secrets(local_err.to_string(), mcp_auth);
                        log_copilot_audit(audit_dir, effective_tier, provider, "local_agent_error");
                        if let Some(cb) = &on_event {
                            cb(CopilotStreamEvent {
                                request_id: req_id_owned.clone(),
                                kind: "error".to_string(),
                                phase: Some("Error".to_string()),
                                tool: None,
                                text: Some(safe_err.clone()),
                                ok: Some(false),
                            });
                            cb(CopilotStreamEvent {
                                request_id: req_id_owned,
                                kind: "done".to_string(),
                                phase: None,
                                tool: None,
                                text: None,
                                ok: Some(false),
                            });
                        }
                        return Ok(CopilotPromptResponse {
                            provider,
                            binary_path: Some(endpoint.base_url),
                            args: base_args,
                            privacy_tier: effective_tier,
                            executed: true,
                            exit_code: Some(1),
                            timed_out: false,
                            cancelled: false,
                            thinking: String::new(),
                            stdout: String::new(),
                            stderr: safe_err,
                            modified_docs: Vec::new(),
                        });
                    }
                } else {
                    let safe_err = scrub_secrets(local_err.to_string(), mcp_auth);
                    log_copilot_audit(audit_dir, effective_tier, provider, "local_agent_error");
                    if let Some(cb) = &on_event {
                        cb(CopilotStreamEvent {
                            request_id: req_id_owned.clone(),
                            kind: "error".to_string(),
                            phase: Some("Error".to_string()),
                            tool: None,
                            text: Some(safe_err.clone()),
                            ok: Some(false),
                        });
                        cb(CopilotStreamEvent {
                            request_id: req_id_owned,
                            kind: "done".to_string(),
                            phase: None,
                            tool: None,
                            text: None,
                            ok: Some(false),
                        });
                    }
                    return Ok(CopilotPromptResponse {
                        provider,
                        binary_path: Some(endpoint.base_url),
                        args: base_args,
                        privacy_tier: effective_tier,
                        executed: true,
                        exit_code: Some(1),
                        timed_out: false,
                        cancelled: false,
                        thinking: String::new(),
                        stdout: String::new(),
                        stderr: safe_err,
                        modified_docs: Vec::new(),
                    });
                }
            }
        }
    }

    // Legacy direct Ollama `/api/chat` streaming fallback when invoked without a local MCP executor.
    if provider == CopilotProvider::Ollama && prefer_ollama_http {
        let ollama_model = validated_model
            .as_deref()
            .unwrap_or(DEFAULT_OLLAMA_MODEL);
        let ollama_ep = ollama_endpoint
            .as_ref()
            .expect("validated Ollama endpoint present for Ollama provider");
        let ollama_addr = ollama_ep
            .socket_addrs()
            .first()
            .map(ToString::to_string)
            .unwrap_or_else(|| OLLAMA_LOOPBACK_ADDR.to_string());
        if let Some(cb) = &on_event {
            cb(CopilotStreamEvent {
                request_id: req_id_owned.clone(),
                kind: "status".to_string(),
                phase: Some("Thinking…".to_string()),
                tool: None,
                text: None,
                ok: None,
            });
        }
        match run_ollama_http_chat_streaming(
            &ollama_addr,
            ollama_model,
            &stdin_payload,
            timeout,
            &req_id_owned,
            mcp_auth,
            cancel_handle.as_ref(),
            on_event.as_ref(),
        ) {
            OllamaHttpOutcome::Completed {
                stdout,
                thinking,
                stderr,
                timed_out,
                cancelled,
                had_error,
            } => {
                let outcome = if cancelled {
                    "cancelled"
                } else if timed_out {
                    "timeout"
                } else if had_error {
                    "nonzero_exit"
                } else {
                    "ok"
                };
                log_copilot_audit(audit_dir, effective_tier, provider, outcome);
                if let Some(cb) = &on_event {
                    cb(CopilotStreamEvent {
                        request_id: req_id_owned,
                        kind: if cancelled { "cancelled" } else { "done" }.to_string(),
                        phase: None,
                        tool: None,
                        text: None,
                        ok: Some(!cancelled && !timed_out && !had_error),
                    });
                }
                return Ok(CopilotPromptResponse {
                    provider,
                    binary_path: resolved
                        .map(|p| p.to_string_lossy().to_string())
                        .or_else(|| Some(format!("{}/api/chat", ollama_ep.base_url))),
                    args: base_args,
                    privacy_tier: effective_tier,
                    executed: true,
                    exit_code: if cancelled || timed_out {
                        None
                    } else if had_error {
                        Some(1)
                    } else {
                        Some(0)
                    },
                    timed_out,
                    cancelled,
                    thinking,
                    stdout,
                    stderr,
                    modified_docs: Vec::new(),
                });
            }
            OllamaHttpOutcome::HttpError {
                status_code,
                message,
            } => {
                log_copilot_audit(audit_dir, effective_tier, provider, "ollama_http_error");
                if let Some(cb) = &on_event {
                    cb(CopilotStreamEvent {
                        request_id: req_id_owned.clone(),
                        kind: "error".to_string(),
                        phase: Some(format!("HTTP {status_code}")),
                        tool: None,
                        text: Some(message.clone()),
                        ok: Some(false),
                    });
                    cb(CopilotStreamEvent {
                        request_id: req_id_owned,
                        kind: "done".to_string(),
                        phase: None,
                        tool: None,
                        text: None,
                        ok: Some(false),
                    });
                }
                return Ok(CopilotPromptResponse {
                    provider,
                    binary_path: resolved
                        .map(|p| p.to_string_lossy().to_string())
                        .or_else(|| Some(format!("{}/api/chat", ollama_ep.base_url))),
                    args: base_args,
                    privacy_tier: effective_tier,
                    executed: true,
                    exit_code: Some(1),
                    timed_out: false,
                    cancelled: false,
                    thinking: String::new(),
                    stdout: String::new(),
                    stderr: message,
                    modified_docs: Vec::new(),
                });
            }
            OllamaHttpOutcome::Unreachable => {
                if effective_tier == PrivacyTier::AirgappedLocalOnly {
                    let msg = format!(
                        "Local Ollama HTTP daemon at {} is unreachable under airgapped_local_only mode. Start `ollama serve` locally; `ollama run` CLI fallback is disabled in air-gap mode to prevent outbound model pulls.",
                        ollama_ep.base_url
                    );
                    log_copilot_audit(
                        audit_dir,
                        effective_tier,
                        provider,
                        "ollama_daemon_unreachable_airgap",
                    );
                    if let Some(cb) = &on_event {
                        cb(CopilotStreamEvent {
                            request_id: req_id_owned.clone(),
                            kind: "error".to_string(),
                            phase: Some("Error".to_string()),
                            tool: None,
                            text: Some(msg.clone()),
                            ok: Some(false),
                        });
                        cb(CopilotStreamEvent {
                            request_id: req_id_owned,
                            kind: "done".to_string(),
                            phase: None,
                            tool: None,
                            text: None,
                            ok: Some(false),
                        });
                    }
                    return Err(DesktopError::ToolError(msg));
                }
            }
        }
    }

    // Defense-in-depth R-18 Air-Gap guard (`P1-3`): NEVER spawn `ollama run <model>` CLI under
    // `AirgappedLocalOnly` because `ollama run` may pull missing models from `registry.ollama.ai`.
    if provider == CopilotProvider::Ollama && effective_tier == PrivacyTier::AirgappedLocalOnly {
        log_copilot_audit(
            audit_dir,
            effective_tier,
            provider,
            "ollama_cli_blocked_airgap",
        );
        return Err(DesktopError::ToolError(
            "Local Ollama CLI (`ollama run`) is disabled under airgapped_local_only mode to prevent outbound model pulls. Start the local Ollama loopback daemon (`ollama serve`)."
                .to_string(),
        ));
    }

    let binary = resolved.ok_or_else(|| {
        log_copilot_audit(audit_dir, effective_tier, provider, "binary_not_found");
        DesktopError::ToolError(format!(
            "CLI '{}' not found on PATH or standard install directories.",
            provider.binary_name()
        ))
    })?;

    // Build ephemeral authenticated MCP wiring (cleaned up automatically when fixture drops).
    let mcp_fixture = EphemeralMcpFixture::create(provider, mcp_http_url, mcp_auth, animate_mode)?;
    let mut exec_args = base_args.clone();
    match provider {
        CopilotProvider::Claude => {
            // Enable live NDJSON streaming for Claude Code CLI while preserving `base_args`
            // compatibility for dry-run inspection and tests.
            if let Some(pos) = exec_args.windows(2).position(|w| w == ["--output-format", "text"]) {
                exec_args[pos + 1] = "stream-json".to_string();
                exec_args.insert(pos + 2, "--verbose".to_string());
                exec_args.insert(pos + 3, "--include-partial-messages".to_string());
            }
            // Unconditional tool & session hardening even if bearer_token is absent (`#53 #11`).
            exec_args.push("--no-session-persistence".to_string());
            exec_args.push("--tools".to_string());
            exec_args.push(String::new());
            exec_args.push("--permission-mode".to_string());
            exec_args.push("dontAsk".to_string());
            if let Some(cfg_path) = &mcp_fixture.claude_config_path {
                exec_args.push("--mcp-config".to_string());
                exec_args.push(cfg_path.to_string_lossy().to_string());
                exec_args.push("--strict-mcp-config".to_string());
                exec_args.push("--allowedTools".to_string());
                exec_args.push(if animate_mode {
                    claude_animate_allowed_tools()
                } else {
                    claude_build_allowed_tools()
                });
                exec_args.push("--disallowedTools".to_string());
                exec_args.push(if animate_mode {
                    claude_animate_disallowed_tools()
                } else {
                    claude_build_disallowed_tools()
                });
            }
        }
        CopilotProvider::Codex => {
            // Enable structured JSONL event streaming with reasoning summaries while keeping
            // `base_args` untouched for dry-run inspection, plus unconditional Codex isolation.
            exec_args.push("--json".to_string());
            exec_args.push("--reasoning-summary".to_string());
            exec_args.push("auto".to_string());
            exec_args.push("--ignore-user-config".to_string());
            exec_args.push("--ephemeral".to_string());
            exec_args.push("--no-subagents".to_string());
            exec_args.push("--skip-git-repo-check".to_string());
            exec_args.push("-s".to_string());
            exec_args.push("read-only".to_string());
            for feat in [
                "shell_tool",
                "unified_exec",
                "view_image",
                "web_search_request",
            ] {
                exec_args.push("--disable".to_string());
                exec_args.push(feat.to_string());
            }
            if let Some(work_dir) = &mcp_fixture.isolated_work_dir {
                exec_args.push("-C".to_string());
                exec_args.push(work_dir.to_string_lossy().to_string());
            }
            if mcp_fixture.codex_token_env.is_some() {
                exec_args.push("-c".to_string());
                exec_args.push(build_codex_mcp_inline_table(mcp_http_url, animate_mode));
            }
        }
        CopilotProvider::Gemini => {
            exec_args.push("-o".to_string());
            exec_args.push("stream-json".to_string());
            exec_args.push("--extensions".to_string());
            exec_args.push(String::new());
            if mcp_fixture.gemini_work_dir.is_some() && mcp_auth.bearer_token.is_some() {
                exec_args.push("--allowed-mcp-server-names".to_string());
                exec_args.push("figsmith".to_string());
            }
        }
        CopilotProvider::Ollama | CopilotProvider::MlxLocal => {}
    }

    let mut cmd = Command::new(&binary);
    cmd.args(&exec_args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .env("FIGSMITH_MCP_URL", mcp_http_url);

    if let Some(tok) = &mcp_fixture.codex_token_env {
        cmd.env("FIGSMITH_MCP_TOKEN", tok);
    }
    if let Some(work_dir) = &mcp_fixture.gemini_work_dir {
        cmd.current_dir(work_dir);
    } else if let Some(work_dir) = &mcp_fixture.isolated_work_dir {
        cmd.current_dir(work_dir);
    }

    // Unconditionally strip proxy env vars for local-only providers (`Ollama` / `MlxLocal`) and
    // pin Ollama to validated local loopback so ambient proxies or a remote OLLAMA_HOST env var
    // can NEVER exfiltrate payloads (`#48 #4`, `#53 #8`, `R13 MAJOR-1`).
    if provider.is_local_only() {
        crate::local_agent::strip_proxy_env_for_loopback(&mut cmd);
    }
    if provider == CopilotProvider::Ollama {
        let host = ollama_endpoint
            .as_ref()
            .map(|ep| ep.base_url.as_str())
            .unwrap_or(DEFAULT_OLLAMA_ENDPOINT);
        cmd.env("OLLAMA_HOST", host);
    }
    configure_isolated_process_group(&mut cmd);

    let mut child = cmd.spawn().map_err(|e| {
        log_copilot_audit(audit_dir, effective_tier, provider, "spawn_failed");
        DesktopError::ToolError(format!(
            "Failed to spawn '{}': {e}",
            provider.binary_name()
        ))
    })?;
    if let Some(ref h) = cancel_handle {
        h.attach_child_pid(child.id());
    }

    if let Some(cb) = &on_event {
        cb(CopilotStreamEvent {
            request_id: req_id_owned.clone(),
            kind: "status".to_string(),
            phase: Some("Thinking…".to_string()),
            tool: None,
            text: None,
            ok: None,
        });
    }

    // Spawn stdout/stderr draining readers and stdin writer thread BEFORE timeout loop so large
    // stdin payloads or chatty children can never deadlock on OS pipe buffers (`SEC-11`, `H5`).
    let stream_cb = on_event.clone();
    let stream_req_id = req_id_owned.clone();
    let stream_auth = mcp_auth.clone();
    let stdout_handle = child.stdout.take().map(|r| {
        thread::spawn(move || {
            read_stdout_streaming(
                r,
                MAX_OUTPUT_BYTES,
                provider,
                stream_req_id,
                stream_auth,
                stream_cb,
            )
        })
    });
    let stderr_handle = child
        .stderr
        .take()
        .map(|r| thread::spawn(move || read_bounded(r, MAX_OUTPUT_BYTES)));
    let stdin_handle = child.stdin.take().map(|mut child_stdin| {
        let payload_bytes = stdin_payload.into_bytes();
        thread::spawn(move || {
            let _ = child_stdin.write_all(&payload_bytes);
            let _ = child_stdin.flush();
        })
    });

    let start = Instant::now();
    let mut timed_out = false;
    let mut cancelled = false;
    let exit_code = loop {
        if cancel_handle.as_ref().is_some_and(|h| h.is_cancelled()) {
            cancelled = true;
            kill_child_tree(&mut child);
            break None;
        }
        match child.try_wait() {
            Ok(Some(status)) => break status.code(),
            Ok(None) => {
                if start.elapsed() >= timeout {
                    timed_out = true;
                    kill_child_tree(&mut child);
                    break None;
                }
                thread::sleep(Duration::from_millis(20));
            }
            Err(_) => {
                kill_child_tree(&mut child);
                break None;
            }
        }
    };
    if let Some(ref h) = cancel_handle {
        h.clear_child_pid();
    }

    if let Some(h) = stdin_handle {
        let _ = h.join();
    }
    let stream_out = stdout_handle
        .and_then(|h| h.join().ok())
        .unwrap_or(StreamReadOutput {
            stdout: String::new(),
            thinking: String::new(),
        });
    let stdout = scrub_secrets(stream_out.stdout, mcp_auth);
    let thinking = scrub_secrets(stream_out.thinking, mcp_auth);
    let stderr = scrub_secrets(
        stderr_handle
            .and_then(|h| h.join().ok())
            .unwrap_or_default(),
        mcp_auth,
    );

    let outcome = if cancelled {
        "cancelled"
    } else if timed_out {
        "timeout"
    } else if exit_code == Some(0) {
        "ok"
    } else {
        "nonzero_exit"
    };
    log_copilot_audit(audit_dir, effective_tier, provider, outcome);

    if let Some(cb) = &on_event {
        cb(CopilotStreamEvent {
            request_id: req_id_owned,
            kind: if cancelled { "cancelled" } else { "done" }.to_string(),
            phase: None,
            tool: None,
            text: None,
            ok: Some(!cancelled && !timed_out && exit_code == Some(0)),
        });
    }

    drop(mcp_fixture);

    Ok(CopilotPromptResponse {
        provider,
        binary_path: Some(binary.to_string_lossy().to_string()),
        args: base_args,
        privacy_tier: effective_tier,
        executed: true,
        exit_code,
        timed_out,
        cancelled,
        thinking,
        stdout,
        stderr,
        modified_docs: Vec::new(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use tempfile::tempdir;

    #[cfg(unix)]
    fn make_mock_exec(dir: &Path, name: &str, script: &str) -> PathBuf {
        use std::os::unix::fs::PermissionsExt;
        let path = dir.join(name);
        fs::write(&path, script).unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o755)).unwrap();
        path
    }

    #[test]
    fn detects_installed_providers_and_marks_airgap_blocks() {
        let dir = tempdir().unwrap();
        #[cfg(unix)]
        {
            make_mock_exec(dir.path(), "claude", "#!/bin/sh\necho claude\n");
            make_mock_exec(dir.path(), "ollama", "#!/bin/sh\necho ollama\n");
            // Non-executable file named `gemini` must NOT be reported available.
            fs::write(dir.path().join("gemini"), "not exec").unwrap();
        }
        let skill = dir.path().join("SKILL.md");
        fs::write(&skill, "# Skill").unwrap();

        let search = vec![dir.path().to_path_buf()];
        let report = detect_providers_in_dirs(
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            Some(&skill),
            &search,
        );
        assert!(report.skill_available);
        assert_eq!(report.providers.len(), 5);

        let mlx = report
            .providers
            .iter()
            .find(|p| p.provider == CopilotProvider::MlxLocal)
            .unwrap();
        assert!(mlx.local_only);
        assert!(mlx.allowed_under_privacy);
        assert!(mlx.blocked_reason.is_none());

        let claude = report
            .providers
            .iter()
            .find(|p| p.provider == CopilotProvider::Claude)
            .unwrap();
        assert!(!claude.allowed_under_privacy);
        assert_eq!(
            claude.blocked_reason.as_deref(),
            Some("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED")
        );

        let ollama = report
            .providers
            .iter()
            .find(|p| p.provider == CopilotProvider::Ollama)
            .unwrap();
        assert!(ollama.allowed_under_privacy);
        assert!(ollama.blocked_reason.is_none());

        #[cfg(unix)]
        {
            assert!(claude.available);
            assert!(ollama.available);
            let gemini = report
                .providers
                .iter()
                .find(|p| p.provider == CopilotProvider::Gemini)
                .unwrap();
            assert!(!gemini.available);
        }
    }

    #[test]
    fn airgapped_hard_blocks_all_cloud_clis_and_writes_0600_audit_log() {
        let dir = tempdir().unwrap();
        let audit_dir = dir.path().join(".figsmith");

        for cloud in ["claude", "codex", "gemini"] {
            let req = CopilotPromptRequest {
                provider: cloud.to_string(),
                prompt: "Design a 2-column Nature figure".to_string(),
                model: None,
                effort: None,
                // Attempt to downgrade privacy below server policy -> MUST BE IGNORED!
                privacy_tier: Some(PrivacyTier::OpenLocalDefault),
                has_image_attachment: false,
                timeout_ms: None,
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: true,
                mode: None,
                motion_brief: None,
            };
            let err = run_copilot_prompt_with_policy(
                &req,
                PrivacyTier::AirgappedLocalOnly,
                "http://127.0.0.1:47861/mcp",
                None,
                Some(&audit_dir),
                &[],
            )
            .unwrap_err();
            assert_eq!(err.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");
        }

        let log_path = audit_dir.join("privacy-audit.jsonl");
        let log_text = fs::read_to_string(&log_path).unwrap();
        assert!(log_text.contains("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED"));
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&log_path).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600);
        }
    }

    #[test]
    fn airgapped_allows_local_ollama_dry_run_and_exec() {
        let dir = tempdir().unwrap();
        let audit_dir = dir.path().join(".figsmith");
        let skill = dir.path().join("SKILL.md");
        fs::write(&skill, "Use FigSmith MCP tools only.").unwrap();

        let dry_req = CopilotPromptRequest {
            provider: "ollama".to_string(),
            prompt: "Build a CRISPR schematic".to_string(),
            model: Some("qwen2.5:7b".to_string()),
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: None,
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: true,
            mode: None,
            motion_brief: None,
        };
        let dry_res = run_copilot_prompt_with_policy(
            &dry_req,
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            Some(&skill),
            Some(&audit_dir),
            &[],
        )
        .unwrap();
        assert_eq!(dry_res.provider, CopilotProvider::Ollama);
        assert_eq!(dry_res.args, vec!["run", "qwen2.5:7b"]);
        assert!(!dry_res.executed);

        #[cfg(unix)]
        {
            make_mock_exec(
                dir.path(),
                "ollama",
                "#!/bin/sh\necho \"HOST=$OLLAMA_HOST MCP=$FIGSMITH_MCP_URL\"\ncat\n",
            );
            let exec_req = CopilotPromptRequest {
                dry_run: false,
                ..dry_req
            };
            // Under AirgappedLocalOnly, `ollama run` CLI MUST NOT be spawned (prevents outbound
            // registry pulls); loopback HTTP daemon (`ollama serve`) is required instead (`P1-3`).
            let airgap_cli_err = run_copilot_prompt_with_policy(
                &exec_req,
                PrivacyTier::AirgappedLocalOnly,
                "http://127.0.0.1:47861/mcp",
                Some(&skill),
                Some(&audit_dir),
                &[dir.path().to_path_buf()],
            )
            .unwrap_err();
            assert!(
                airgap_cli_err.to_string().contains("ollama serve"),
                "expected explicit local daemon error, got: {airgap_cli_err}"
            );

            // Under non-airgap tiers, local `ollama run` CLI still executes cleanly.
            let res = run_copilot_prompt_with_policy(
                &exec_req,
                PrivacyTier::MetricsOnlyRedaction,
                "http://127.0.0.1:47861/mcp",
                Some(&skill),
                Some(&audit_dir),
                &[dir.path().to_path_buf()],
            )
            .unwrap();
            assert!(res.executed);
            assert_eq!(res.exit_code, Some(0));
            assert!(!res.timed_out);
            assert!(res.stdout.contains("HOST=http://127.0.0.1:11434"));
            assert!(res.stdout.contains("MCP=http://127.0.0.1:47861/mcp"));
            assert!(res.stdout.contains("Use FigSmith MCP tools only."));
            assert!(res.stdout.contains("Build a CRISPR schematic"));
        }
    }

    #[test]
    fn metrics_only_blocks_cloud_image_payloads_and_rejects_flag_injection() {
        let req_img = CopilotPromptRequest {
            provider: "claude".to_string(),
            prompt: "Inspect this blot data:image/png;base64,iVBORw0KGgo=".to_string(),
            model: None,
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: None,
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: true,
            mode: None,
            motion_brief: None,
        };
        let err = run_copilot_prompt_with_policy(
            &req_img,
            PrivacyTier::MetricsOnlyRedaction,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
        )
        .unwrap_err();
        assert_eq!(err.code(), "PRIVACY_PIXEL_REDACTED");

        // Model flag injection must be rejected.
        let req_bad_model = CopilotPromptRequest {
            provider: "claude".to_string(),
            prompt: "Hello".to_string(),
            model: Some("--dangerously-skip-permissions".to_string()),
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: None,
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: true,
            mode: None,
            motion_brief: None,
        };
        let err2 = run_copilot_prompt_with_policy(
            &req_bad_model,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
        )
        .unwrap_err();
        assert_eq!(err2.code(), "INVALID");

        // Model + effort flags propagate cleanly for Claude and Codex, while bad effort is rejected.
        let claude_ok = run_copilot_prompt_with_policy(
            &CopilotPromptRequest {
                provider: "claude".to_string(),
                prompt: "Design CRISPRi workflow".to_string(),
                model: Some("sonnet".to_string()),
                effort: Some("high".to_string()),
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: None,
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: true,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
        )
        .unwrap();
        assert_eq!(
            claude_ok.args,
            vec!["-p", "--output-format", "text", "--model", "sonnet", "--effort", "high"]
        );

        // Pinned Claude 5.5, 5.2, 5.6, 4.6, and [1m] context tags validate cleanly.
        for pinned in [
            "claude-sonnet-5-5",
            "claude-opus-5-5",
            "claude-haiku-5-5",
            "claude-fable-5-2",
            "claude-mythos-5-2[1m]",
            "claude-opus-5-5[1m]",
            "claude-opus-5-6",
            "claude-sonnet-4-6",
        ] {
            assert_eq!(validate_model_name(pinned).unwrap(), pinned);
        }
        assert!(validate_model_name("--model").is_err());
        assert!(validate_model_name("claude-opus-5-5;rm").is_err());

        let codex_ok = run_copilot_prompt_with_policy(
            &CopilotPromptRequest {
                provider: "codex".to_string(),
                prompt: "Design CRISPRi workflow".to_string(),
                model: Some("gpt-6.3-astra".to_string()),
                effort: Some("xhigh".to_string()),
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: None,
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: true,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
        )
        .unwrap();
        assert_eq!(
            codex_ok.args,
            vec![
                "exec",
                "-",
                "-m",
                "gpt-6.3-astra",
                "-c",
                "model_reasoning_effort=\"xhigh\""
            ]
        );

        let bad_effort = run_copilot_prompt_with_policy(
            &CopilotPromptRequest {
                provider: "claude".to_string(),
                prompt: "Hello".to_string(),
                model: Some("sonnet".to_string()),
                effort: Some("--yolo".to_string()),
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: None,
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: true,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
        )
        .unwrap_err();
        assert_eq!(bad_effort.code(), "INVALID");
    }

    #[cfg(unix)]
    #[test]
    fn mcp_auth_wires_ephemeral_0600_config_for_claude_and_env_token_for_codex_with_cleanup() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let secret = "deadbeefcafebabe0123456789abcdef";

        // Mock Claude prints argv + contents + mode of --mcp-config file
        make_mock_exec(
            dir.path(),
            "claude",
            "#!/bin/sh\necho \"ARGV:$*\"\ncfg=\"\"\nprev=\"\"\nfor a in \"$@\"; do\n  if [ \"$prev\" = \"--mcp-config\" ]; then cfg=\"$a\"; fi\n  prev=\"$a\"\ndone\necho \"CFG_PATH:$cfg\"\ncat \"$cfg\"\necho \"\"\n",
        );

        let auth = McpLaunchAuth {
            bearer_token: Some(secret.to_string()),
            runtime_dir: Some(runtime_dir.clone()),
            extra_scrub_secrets: vec!["full-session-handoff-secret-xyz".to_string()],
        };
        let req = CopilotPromptRequest {
            provider: "claude".to_string(),
            prompt: "Build a CRISPRi diagram".to_string(),
            model: Some("sonnet".to_string()),
            effort: Some("medium".to_string()),
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: Some(15_000),
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: false,
            mode: None,
            motion_brief: None,
        };
        let res = run_copilot_prompt_with_mcp(
            &req,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert!(res.executed);
        assert_eq!(res.exit_code, Some(0));
        // Returned response args and stdout MUST never leak the secret bearer token (SEC-01)
        assert!(!res.args.iter().any(|a| a.contains(secret)));
        assert!(!res.stdout.contains(secret), "stdout must scrub bearer token");
        assert!(res.stdout.contains("--mcp-config"));
        assert!(res.stdout.contains("--strict-mcp-config"));
        assert!(!res.stdout.contains("mcp__figsmith__*"));
        assert!(res.stdout.contains("mcp__figsmith__create_journal_plate"));
        assert!(res.stdout.contains("--disallowedTools"));
        assert!(res.stdout.contains("mcp__figsmith__save_document"));
        assert!(res.stdout.contains("Bearer [REDACTED]"));
        assert!(res.stdout.contains("http://127.0.0.1:47861/mcp"));

        // Ephemeral 0600 MCP config file MUST be cleaned up immediately on exit!
        let cfg_line = res
            .stdout
            .lines()
            .find_map(|l| l.strip_prefix("CFG_PATH:"))
            .unwrap();
        assert!(!Path::new(cfg_line).exists(), "ephemeral MCP config must be deleted on drop");

        // Mock Codex verifies env var carries secret (scrubbed from stdout), distinct figsmith_desktop key, and 34 tools
        make_mock_exec(
            dir.path(),
            "codex",
            "#!/bin/sh\necho \"ARGV:$*\"\necho \"ENV_TOK:$FIGSMITH_MCP_TOKEN\"\n",
        );
        let codex_req = CopilotPromptRequest {
            provider: "codex".to_string(),
            prompt: "Build a CRISPRi diagram".to_string(),
            model: Some("gpt-6.3-astra".to_string()),
            effort: Some("medium".to_string()),
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: Some(15_000),
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: false,
            mode: None,
            motion_brief: None,
        };
        let cres = run_copilot_prompt_with_mcp(
            &codex_req,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert_eq!(cres.exit_code, Some(0));
        assert!(cres.stdout.contains("--skip-git-repo-check"));
        assert!(cres.stdout.contains("-s read-only"));
        assert!(cres.stdout.contains("mcp_servers.figsmith_desktop="));
        assert!(cres.stdout.contains("create_journal_plate={approval_mode=\"approve\"}"));
        assert!(cres.stdout.contains("ENV_TOK:[REDACTED]"));
        assert!(!cres.stdout.contains(secret), "secret token must be scrubbed from stdout");
        let argv_line = cres
            .stdout
            .lines()
            .find(|l| l.starts_with("ARGV:"))
            .unwrap();
        assert!(!argv_line.contains(secret), "bearer token must NEVER appear in Codex argv");
    }

    #[test]
    fn animate_mode_builds_motion_payload_and_redacts_under_r18() {
        use figsmith_core::motion::{MotionBackdrop, MotionPreset};

        let brief = CopilotMotionBrief {
            preset: MotionPreset::Tweet16x9,
            duration_s: 15.0,
            seamless_loop: false,
            backdrop: MotionBackdrop::Obsidian,
            paper_title: Some("Confidential Clinical Trial".to_string()),
            doi: Some("10.1038/s41586-026-99999-9".to_string()),
            key_finding: Some("Patient cohort B improved 4-fold".to_string()),
        };

        let open_payload = build_motion_stdin_payload(
            "http://127.0.0.1:47861/mcp",
            PrivacyTier::OpenLocalDefault,
            Some("fig-open-1"),
            Some(3),
            Some(&brief),
            "Reveal pathway left to right.",
        );
        assert!(open_payload.contains("fig-open-1"));
        assert!(open_payload.contains("Confidential Clinical Trial"));
        assert!(open_payload.contains("10.1038/s41586-026-99999-9"));
        assert!(open_payload.contains("Patient cohort B improved 4-fold"));
        assert!(open_payload.contains("configure_motion"));
        assert!(open_payload.contains("NEVER modify the underlying figure artwork"));

        // Under metrics_only_redaction and airgapped_local_only, paper title/DOI/finding MUST be redacted!
        for tier in [
            PrivacyTier::MetricsOnlyRedaction,
            PrivacyTier::AirgappedLocalOnly,
        ] {
            let redacted = build_motion_stdin_payload(
                "http://127.0.0.1:47861/mcp",
                tier,
                Some("fig-priv-1"),
                Some(2),
                Some(&brief),
                "Reveal panels sequentially.",
            );
            assert!(redacted.contains("fig-priv-1"));
            assert!(!redacted.contains("Confidential Clinical Trial"));
            assert!(!redacted.contains("10.1038/s41586-026-99999-9"));
            assert!(!redacted.contains("Patient cohort B improved 4-fold"));
            assert!(redacted.contains("R-18 Privacy Shield"));
        }

        // Reject unsupported mode values
        assert_eq!(is_animate_mode(Some("evil")).unwrap_err().code(), "INVALID");
        assert!(is_animate_mode(Some("animate")).unwrap());
        assert!(!is_animate_mode(Some("build")).unwrap());
        assert!(!is_animate_mode(None).unwrap());
    }

    #[cfg(unix)]
    #[test]
    fn animate_mode_scopes_claude_and_codex_tools_to_motion_only() {
        use figsmith_core::motion::{MotionBackdrop, MotionPreset};

        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let secret = "0123456789abcdefdeadbeefcafebabe";
        let auth = McpLaunchAuth {
            bearer_token: Some(secret.to_string()),
            runtime_dir: Some(runtime_dir.clone()),
            extra_scrub_secrets: vec!["full-session-handoff-secret-xyz".to_string()],
        };

        make_mock_exec(
            dir.path(),
            "claude",
            "#!/bin/sh\necho \"ARGV:$*\"\ncat\n",
        );
        make_mock_exec(
            dir.path(),
            "codex",
            "#!/bin/sh\necho \"ARGV:$*\"\ncat\n",
        );

        let req = CopilotPromptRequest {
            provider: "claude".to_string(),
            prompt: "Animate pathway".to_string(),
            model: Some("sonnet".to_string()),
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: Some(15_000),
            active_doc_json: Some(r#"{"documentId":"fig-live-7","title":"Secret Title"}"#.to_string()),
            active_doc_rev: Some(4),
            dry_run: false,
            mode: Some("animate".to_string()),
            motion_brief: Some(CopilotMotionBrief {
                preset: MotionPreset::TalkSlide16x9,
                duration_s: 20.0,
                seamless_loop: false,
                backdrop: MotionBackdrop::Obsidian,
                paper_title: Some("Secret Paper".to_string()),
                doi: None,
                key_finding: None,
            }),
        };

        let claude_res = run_copilot_prompt_with_mcp(
            &req,
            PrivacyTier::MetricsOnlyRedaction,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert_eq!(claude_res.exit_code, Some(0));
        assert!(claude_res.stdout.contains("mcp__figsmith__configure_motion"));
        assert!(claude_res.stdout.contains("--no-session-persistence"));
        assert!(claude_res.stdout.contains("--disallowedTools"));
        assert!(claude_res.stdout.contains("mcp__figsmith__delete_nodes"));
        assert!(!claude_res.stdout.contains("mcp__figsmith__*"));
        assert!(!claude_res.stdout.contains("Secret Paper"));
        assert!(!claude_res.stdout.contains("Secret Title"));

        let codex_req = CopilotPromptRequest {
            provider: "codex".to_string(),
            ..req.clone()
        };
        let codex_res = run_copilot_prompt_with_mcp(
            &codex_req,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert_eq!(codex_res.exit_code, Some(0));
        assert!(codex_res.stdout.contains("--ignore-user-config"));
        assert!(codex_res.stdout.contains("--ephemeral"));
        assert!(codex_res.stdout.contains("--no-subagents"));
        assert!(codex_res.stdout.contains("--disable shell_tool"));
        assert!(codex_res.stdout.contains("--disable unified_exec"));
        assert!(codex_res.stdout.contains("mcp_servers.figsmith_desktop="));
        assert!(codex_res.stdout.contains("enabled_tools=[\"get_scene_summary\",\"list_motion_presets\""));
        assert!(codex_res.stdout.contains("configure_motion={approval_mode=\"approve\"}"));
        assert!(!codex_res.stdout.contains("delete_nodes={approval_mode=\"approve\"}"));
        assert!(!codex_res.stdout.contains("create_journal_plate={approval_mode=\"approve\"}"));

        // Extra scrub secrets (e.g. full session handoff_token) are scrubbed alongside bearer_token (`#53 #5`)
        make_mock_exec(
            dir.path(),
            "claude",
            "#!/bin/sh\necho \"LEAK:full-session-handoff-secret-xyz\"\n",
        );
        let scrub_res = run_copilot_prompt_with_mcp(
            &req,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert!(!scrub_res.stdout.contains("full-session-handoff-secret-xyz"));
        assert!(scrub_res.stdout.contains("LEAK:[REDACTED]"));

        // Mock Gemini verifies no --approval-mode yolo, --extensions, tools.core=[], agents disabled, and includeTools
        make_mock_exec(
            dir.path(),
            "gemini",
            "#!/bin/sh\necho \"ARGV:$*\"\ncat .gemini/settings.json\necho \"\"\n",
        );
        let gemini_req = CopilotPromptRequest {
            provider: "gemini".to_string(),
            ..req.clone()
        };
        let gemini_res = run_copilot_prompt_with_mcp(
            &gemini_req,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert_eq!(gemini_res.exit_code, Some(0));
        assert!(!gemini_res.stdout.contains("yolo"));
        assert!(gemini_res.stdout.contains("--extensions"));
        assert!(gemini_res.stdout.contains("\"core\":[]"));
        assert!(gemini_res.stdout.contains("\"codebase_investigator\":{\"enabled\":false}"));
        assert!(gemini_res.stdout.contains("\"includeTools\""));
        assert!(gemini_res.stdout.contains("configure_motion"));
        assert!(!gemini_res.stdout.contains(secret));

        // Ollama in Animate mode fails fast with actionable BadRequest (`#48 #4`);
        // Ollama in Build mode pins OLLAMA_HOST=http://127.0.0.1:11434 even under MetricsOnlyRedaction (`#53 #8`).
        make_mock_exec(
            dir.path(),
            "ollama",
            "#!/bin/sh\necho \"HOST:$OLLAMA_HOST\"\n",
        );
        let ollama_anim_err = run_copilot_prompt_with_mcp(
            &CopilotPromptRequest {
                provider: "ollama".to_string(),
                ..req.clone()
            },
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap_err();
        assert_eq!(ollama_anim_err.code(), "INVALID");

        let ollama_build = run_copilot_prompt_with_mcp(
            &CopilotPromptRequest {
                provider: "ollama".to_string(),
                mode: None,
                motion_brief: None,
                ..req
            },
            PrivacyTier::MetricsOnlyRedaction,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
        )
        .unwrap();
        assert!(ollama_build.stdout.contains("HOST:http://127.0.0.1:11434"));
    }

    #[cfg(unix)]
    #[test]
    fn claude_stream_json_emits_thinking_tool_deltas_and_clean_stdout() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let secret = "deadbeefcafebabe0123456789abcdef";

        make_mock_exec(
            dir.path(),
            "claude",
            r#"#!/bin/sh
echo '{"type":"system","subtype":"init"}'
echo '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"thinking_delta","thinking":"planning"}}}'
echo '{"type":"stream_event","event":{"type":"content_block_start","content_block":{"type":"tool_use","name":"mcp__figsmith__create_journal_plate"}}}'
echo '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"Built figure "}}}'
echo '{"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"safely with deadbeefcafebabe0123456789abcdef."}}}'
echo '{"type":"result","subtype":"success","is_error":false,"result":"Built figure safely with deadbeefcafebabe0123456789abcdef."}'
"#,
        );

        let auth = McpLaunchAuth {
            bearer_token: Some(secret.to_string()),
            runtime_dir: Some(runtime_dir.clone()),
            extra_scrub_secrets: Vec::new(),
        };
        let req = CopilotPromptRequest {
            provider: "claude".to_string(),
            prompt: "Build a CRISPRi schematic".to_string(),
            model: Some("claude-sonnet-5-5".to_string()),
            effort: Some("high".to_string()),
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: Some(15_000),
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: false,
            mode: None,
            motion_brief: None,
        };

        let events = Arc::new(std::sync::Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let events_sink = Arc::clone(&events);
        let res = run_copilot_prompt_with_mcp_streaming(
            &req,
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
            Some("req-42"),
            Some(Arc::new(move |ev| {
                events_sink.lock().unwrap().push(ev);
            })),
        )
        .unwrap();

        assert_eq!(res.exit_code, Some(0));
        assert_eq!(res.stdout, "Built figure safely with [REDACTED].");
        assert!(!res.stdout.contains(secret));
        assert!(!res.stdout.contains("stream_event"));

        let captured = events.lock().unwrap();
        assert!(captured.iter().all(|e| e.request_id == "req-42"));
        assert!(captured.iter().any(|e| e.kind == "status" && e.phase.as_deref() == Some("Thinking…")));
        assert!(captured.iter().any(|e| e.kind == "status" && e.phase.as_deref() == Some("Reasoning…")));
        assert!(captured.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some("planning")));
        assert!(captured.iter().any(|e| e.kind == "tool_start" && e.tool.as_deref() == Some("create_journal_plate")));
        assert!(captured.iter().any(|e| e.kind == "delta" && e.text.as_deref() == Some("Built figure ")));
        assert!(captured.iter().all(|e| !e.text.as_deref().unwrap_or("").contains(secret)));
        assert_eq!(res.thinking, "planning");
        assert_eq!(captured.last().map(|e| e.kind.as_str()), Some("done"));
    }

    #[cfg(unix)]
    #[test]
    fn codex_json_and_gemini_stream_json_emit_live_thinking_tools_and_deltas() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let secret = "deadbeefcafebabe0123456789abcdef";
        let auth = McpLaunchAuth {
            bearer_token: Some(secret.to_string()),
            runtime_dir: Some(runtime_dir.clone()),
            extra_scrub_secrets: Vec::new(),
        };

        make_mock_exec(
            dir.path(),
            "codex",
            r#"#!/bin/sh
echo '{"type":"thread.started","thread_id":"t-1"}'
echo '{"type":"item.started","item":{"id":"r1","type":"reasoning","text":"Checking panel layout"}}'
echo '{"type":"item.updated","item":{"id":"r1","type":"reasoning","text":"Checking panel layout and scale bars"}}'
echo '{"type":"item.started","item":{"id":"tc1","type":"mcp_tool_call","tool":"figsmith_desktop::add_scale_bar"}}'
echo '{"type":"item.completed","item":{"id":"tc1","type":"mcp_tool_call","tool":"figsmith_desktop::add_scale_bar","status":"completed"}}'
echo '{"type":"item.updated","item":{"id":"m1","type":"agent_message","text":"Added 50 um "}}'
echo '{"type":"item.completed","item":{"id":"m1","type":"agent_message","text":"Added 50 um scale bar."}}'
"#,
        );

        let codex_events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let sink = Arc::clone(&codex_events);
        let res = run_copilot_prompt_with_mcp_streaming(
            &CopilotPromptRequest {
                provider: "codex".to_string(),
                prompt: "Add a 50 um scale bar".to_string(),
                model: Some("gpt-6.3-astra".to_string()),
                effort: Some("high".to_string()),
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: Some(15_000),
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: false,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
            Some("req-codex"),
            Some(Arc::new(move |ev| sink.lock().unwrap().push(ev))),
        )
        .unwrap();

        assert_eq!(res.exit_code, Some(0));
        assert_eq!(res.stdout, "Added 50 um scale bar.");
        assert_eq!(res.thinking, "Checking panel layout and scale bars");
        let ce = codex_events.lock().unwrap();
        assert!(ce.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some("Checking panel layout")));
        assert!(ce.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some(" and scale bars")));
        assert!(ce.iter().any(|e| e.kind == "tool_start" && e.tool.as_deref() == Some("add_scale_bar")));
        assert!(ce.iter().any(|e| e.kind == "tool_done" && e.tool.as_deref() == Some("add_scale_bar") && e.ok == Some(true)));

        // Gemini stream-json test
        make_mock_exec(
            dir.path(),
            "gemini",
            r#"#!/bin/sh
echo '{"type":"init","session_id":"g-1"}'
echo '{"type":"message","role":"assistant","thought":true,"content":"Planning lipid bilayer curvature"}'
echo '{"type":"tool_use","tool_id":"u1","tool_name":"figsmith__search_icons"}'
echo '{"type":"tool_result","tool_id":"u1","status":"success"}'
echo '{"type":"message","role":"assistant","delta":true,"content":"Placed curved bilayer."}'
echo '{"type":"result","status":"success"}'
"#,
        );
        let gemini_events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let gsink = Arc::clone(&gemini_events);
        let gres = run_copilot_prompt_with_mcp_streaming(
            &CopilotPromptRequest {
                provider: "gemini".to_string(),
                prompt: "Add curved bilayer".to_string(),
                model: Some("gemini-4-neon".to_string()),
                effort: None,
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: Some(15_000),
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: false,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
            Some("req-gemini"),
            Some(Arc::new(move |ev| gsink.lock().unwrap().push(ev))),
        )
        .unwrap();

        assert_eq!(gres.exit_code, Some(0));
        assert_eq!(gres.stdout, "Placed curved bilayer.");
        assert_eq!(gres.thinking, "Planning lipid bilayer curvature");
        let ge = gemini_events.lock().unwrap();
        assert!(ge.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some("Planning lipid bilayer curvature")));
        assert!(ge.iter().any(|e| e.kind == "tool_start" && e.tool.as_deref() == Some("search_icons")));
        assert!(ge.iter().any(|e| e.kind == "tool_done" && e.tool.as_deref() == Some("search_icons") && e.ok == Some(true)));
    }

    #[test]
    fn ollama_loopback_http_streams_thinking_and_content_and_tags() {
        use std::net::TcpListener;

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let addr = listener.local_addr().unwrap().to_string();
        let server = thread::spawn(move || {
            for _ in 0..2 {
                let Ok((mut sock, _)) = listener.accept() else { break };
                let mut buf = [0u8; 4096];
                let n = sock.read(&mut buf).unwrap_or(0);
                let req = String::from_utf8_lossy(&buf[..n]);
                if req.starts_with("GET /api/tags") {
                    let body = r#"{"models":[{"name":"qwen3:14b"},{"name":"deepseek-r1:14b"}]}"#;
                    let resp = format!(
                        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                        body.len(),
                        body
                    );
                    let _ = sock.write_all(resp.as_bytes());
                } else if req.starts_with("POST /api/chat") {
                    let chunk1 = "{\"message\":{\"role\":\"assistant\",\"thinking\":\"Analyzing pathway...\"},\"done\":false}\n";
                    let chunk2 = "{\"message\":{\"role\":\"assistant\",\"content\":\"Done locally.\"},\"done\":true}\n";
                    let resp = format!(
                        "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n{:x}\r\n{}\r\n{:x}\r\n{}\r\n0\r\n\r\n",
                        chunk1.len(),
                        chunk1,
                        chunk2.len(),
                        chunk2
                    );
                    let _ = sock.write_all(resp.as_bytes());
                }
            }
        });

        let tags = probe_ollama_http_tags_at(&addr).unwrap();
        assert_eq!(tags, vec!["qwen3:14b", "deepseek-r1:14b"]);

        let events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let sink = Arc::clone(&events);
        let cb: Arc<dyn Fn(CopilotStreamEvent) + Send + Sync> =
            Arc::new(move |ev| sink.lock().unwrap().push(ev));
        let OllamaHttpOutcome::Completed {
            stdout: out,
            thinking,
            timed_out,
            cancelled,
            had_error,
            ..
        } = run_ollama_http_chat_streaming(
            &addr,
            "qwen3:14b",
            "Explain CRISPRi",
            Duration::from_secs(5),
            "req-ollama",
            &McpLaunchAuth::default(),
            None,
            Some(&cb),
        )
        else {
            panic!("expected Completed outcome from mock local Ollama");
        };
        let _ = server.join();
        assert!(!timed_out && !cancelled && !had_error);
        assert_eq!(thinking, "Analyzing pathway...");
        assert_eq!(out, "Done locally.");
        let evs = events.lock().unwrap();
        assert!(evs.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some("Analyzing pathway...")));
        assert!(evs.iter().any(|e| e.kind == "delta" && e.text.as_deref() == Some("Done locally.")));

        // Regression: byte-level chunked decoding handles split multi-byte UTF-8 (`μm`) and chunk extensions safely
        let utf8_body = "{\"models\":[{\"name\":\"qwen3:14b\"}],\"unit\":\"50 μm\"}".as_bytes();
        let split_at = utf8_body.iter().position(|&b| b == 0xce).unwrap() + 1; // split mid-UTF-8 char!
        let mut chunked = Vec::new();
        chunked.extend_from_slice(format!("{:x};ext=1\r\n", split_at).as_bytes());
        chunked.extend_from_slice(&utf8_body[..split_at]);
        chunked.extend_from_slice(b"\r\n");
        chunked.extend_from_slice(format!("{:x}\r\n", utf8_body.len() - split_at).as_bytes());
        chunked.extend_from_slice(&utf8_body[split_at..]);
        chunked.extend_from_slice(b"\r\n00\r\n\r\n");
        let decoded = decode_http_chunked_bytes(&chunked);
        assert_eq!(decoded, utf8_body);
    }

    #[test]
    fn regression_auth_url_allowlist_airgap_no_cloud_probe_and_cancel_guard_non_eviction() {
        // 1. Official OAuth URL extraction strips ANSI codes and enforces host allowlist
        assert_eq!(
            extract_official_auth_url(
                CopilotProvider::Codex,
                "\x1b[32mOpen https://auth.openai.com/oauth/authorize?state=1\x1b[0m"
            )
            .as_deref(),
            Some("https://auth.openai.com/oauth/authorize?state=1")
        );
        assert!(extract_official_auth_url(
            CopilotProvider::Codex,
            "Docs: https://evil.example.com/phish"
        )
        .is_none());
        assert!(extract_official_auth_url(
            CopilotProvider::Claude,
            "https://user:pass@claude.ai/login"
        )
        .is_none());
        assert!(extract_official_auth_url(
            CopilotProvider::Claude,
            "https://claude.ai/login?access_token=secret"
        )
        .is_none());

        // 2. RunCancelGuard drop MUST NOT evict a superseding active run with the same key
        let reg = Arc::new(CopilotRunRegistry::default());
        let (h1, g1) = reg.register_run("same-key");
        let (h2, g2) = reg.register_run("same-key");
        assert!(h1.is_cancelled());
        assert!(!h2.is_cancelled());
        drop(g1);
        assert!(reg.cancel_run("same-key"));
        assert!(h2.is_cancelled());
        drop(g2);

        // 3. Air-Gap detect_providers_with_auth_in_dirs MUST NOT spawn blocked cloud CLIs!
        #[cfg(unix)]
        {
            let dir = tempdir().unwrap();
            let marker = dir.path().join("cloud_spawned.txt");
            make_mock_exec(
                dir.path(),
                "claude",
                &format!("#!/bin/sh\necho spawned > {}\n", marker.display()),
            );
            let report = detect_providers_with_auth_in_dirs(
                PrivacyTier::AirgappedLocalOnly,
                "http://127.0.0.1:47861/mcp",
                None,
                &[dir.path().to_path_buf()],
            );
            let claude = report
                .providers
                .iter()
                .find(|p| p.provider == CopilotProvider::Claude)
                .unwrap();
            assert!(!claude.allowed_under_privacy);
            assert!(!marker.exists(), "AirgappedLocalOnly must NEVER spawn cloud CLI auth probe");
        }
    }

    #[cfg(unix)]
    #[test]
    fn cancellation_kills_running_copilot_and_auth_probes_work_safely() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        make_mock_exec(
            dir.path(),
            "claude",
            "#!/bin/sh\nif [ \"$1\" = \"auth\" ] && [ \"$2\" = \"status\" ]; then\n  echo '{\"loggedIn\":true,\"subscriptionType\":\"max\",\"authMethod\":\"claude.ai\"}'\n  exit 0\nfi\nsleep 10\n",
        );
        make_mock_exec(
            dir.path(),
            "codex",
            "#!/bin/sh\nif [ \"$1\" = \"login\" ] && [ \"$2\" = \"status\" ]; then\n  echo 'Logged in using ChatGPT'\n  exit 0\nfi\nexit 1\n",
        );

        let (c_st, c_lbl) = probe_claude_auth(&dir.path().join("claude"));
        assert_eq!(c_st, CopilotAuthStatus::SignedIn);
        assert_eq!(c_lbl.as_deref(), Some("Claude Max"));

        let (x_st, x_lbl) = probe_codex_auth(&dir.path().join("codex"));
        assert_eq!(x_st, CopilotAuthStatus::SignedIn);
        assert_eq!(x_lbl.as_deref(), Some("ChatGPT"));

        let fake_home = dir.path().join("home");
        fs::create_dir_all(fake_home.join(".gemini")).unwrap();
        assert_eq!(probe_gemini_auth_in_home(Some(&fake_home)).0, CopilotAuthStatus::SignedOut);
        fs::write(fake_home.join(".gemini").join("oauth_creds.json"), "{\"access_token\":\"stub\"}").unwrap();
        assert_eq!(probe_gemini_auth_in_home(Some(&fake_home)).0, CopilotAuthStatus::SignedIn);

        // Air-gap hard blocks cloud sign-in
        let sign_in_err = run_copilot_sign_in(
            "claude",
            PrivacyTier::AirgappedLocalOnly,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            None,
            None,
        )
        .unwrap_err();
        assert_eq!(sign_in_err.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");

        // Cancel running prompt promptly
        let reg = Arc::new(CopilotRunRegistry::default());
        let (flag, _guard) = reg.register_run("req-cancel-1");
        let reg_clone = Arc::clone(&reg);
        thread::spawn(move || {
            thread::sleep(Duration::from_millis(80));
            assert!(reg_clone.cancel_run("req-cancel-1"));
        });
        let events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let sink = Arc::clone(&events);
        let auth = McpLaunchAuth {
            bearer_token: None,
            runtime_dir: Some(runtime_dir.clone()),
            extra_scrub_secrets: Vec::new(),
        };
        let res = run_copilot_prompt_with_mcp_streaming_cancellable(
            &CopilotPromptRequest {
                provider: "claude".to_string(),
                prompt: "Slow task".to_string(),
                model: None,
                effort: None,
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: Some(15_000),
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: false,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::OpenLocalDefault,
            "http://127.0.0.1:47861/mcp",
            None,
            Some(&runtime_dir),
            &[dir.path().to_path_buf()],
            &auth,
            Some("req-cancel-1"),
            Some(flag),
            false,
            Some(Arc::new(move |ev| sink.lock().unwrap().push(ev))),
        )
        .unwrap();
        assert!(res.cancelled);
        assert!(!res.timed_out);
        assert_eq!(events.lock().unwrap().last().map(|e| e.kind.as_str()), Some("cancelled"));
    }

    #[test]
    fn mlx_local_provider_serde_loopback_probe_and_airgap_gating() {
        use std::net::TcpListener;

        // 1. Canonical serde & parser support for `mlx_local`.
        assert_eq!(
            serde_json::to_string(&CopilotProvider::MlxLocal).unwrap(),
            "\"mlx_local\""
        );
        assert_eq!(
            serde_json::from_str::<CopilotProvider>("\"mlx_local\"").unwrap(),
            CopilotProvider::MlxLocal
        );
        assert_eq!(CopilotProvider::parse("mlx_local").unwrap(), CopilotProvider::MlxLocal);
        assert_eq!(CopilotProvider::parse("mlx").unwrap(), CopilotProvider::MlxLocal);
        assert!(CopilotProvider::MlxLocal.is_local_only());

        // 2. Non-loopback MLX URLs are rejected by R-18 loopback guard before opening any socket.
        for bad in [
            "https://127.0.0.1:8080",
            "http://192.168.1.42:8080",
            "http://api.openai.com:443",
            "http://user:pass@127.0.0.1:8080",
        ] {
            let err = mlx_candidate_endpoints(Some(bad)).unwrap_err();
            assert_eq!(err.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");
        }

        // Dry-run rejects non-loopback override and allows loopback under AirgappedLocalOnly.
        let dry_req = CopilotPromptRequest {
            provider: "mlx_local".to_string(),
            prompt: "Build schematic".to_string(),
            model: Some("mlx-community/Qwen2.5-14B-Instruct-4bit".to_string()),
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: None,
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: true,
            mode: None,
            motion_brief: None,
        };
        let bad_dry = run_copilot_prompt_with_local_agent(
            &dry_req,
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
            &McpLaunchAuth::default(),
            None,
            None,
            true,
            Some(LocalAgentLaunchContext {
                executor: None,
                ollama_endpoint_override: None,
                mlx_endpoint_override: Some("http://evil.example:8080".to_string()),
            }),
            None,
        )
        .unwrap_err();
        assert_eq!(bad_dry.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");

        let ok_dry = run_copilot_prompt_with_local_agent(
            &dry_req,
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
            &McpLaunchAuth::default(),
            None,
            None,
            true,
            Some(LocalAgentLaunchContext {
                executor: None,
                ollama_endpoint_override: None,
                mlx_endpoint_override: Some("http://127.0.0.1:8080".to_string()),
            }),
            None,
        )
        .unwrap();
        assert_eq!(ok_dry.provider, CopilotProvider::MlxLocal);
        assert_eq!(ok_dry.binary_path.as_deref(), Some("http://127.0.0.1:8080"));
        assert!(!ok_dry.executed);

        // 3. Mock loopback `/v1/models` probe succeeds on fallback candidate after unreachable first.
        let closed_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let closed_port = closed_listener.local_addr().unwrap().port();
        drop(closed_listener);

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let live_port = listener.local_addr().unwrap().port();
        let server = thread::spawn(move || {
            if let Ok((mut sock, _)) = listener.accept() {
                let mut buf = [0u8; 2048];
                let _ = sock.read(&mut buf);
                let body = r#"{"object":"list","data":[{"id":"mlx-community/Qwen2.5-14B-Instruct-4bit"},{"id":"mlx-community/DeepSeek-R1-Distill-Qwen-14B-4bit"}]}"#;
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    body.len(),
                    body
                );
                let _ = sock.write_all(resp.as_bytes());
            }
        });

        let candidates = vec![
            validate_loopback_endpoint(&format!("http://127.0.0.1:{closed_port}")).unwrap(),
            validate_loopback_endpoint(&format!("http://127.0.0.1:{live_port}")).unwrap(),
        ];
        let (found_ep, models) =
            probe_mlx_local_endpoints(&candidates, Duration::from_secs(2)).unwrap();
        let _ = server.join();
        assert_eq!(found_ep.port, live_port);
        assert_eq!(
            models,
            vec![
                "mlx-community/Qwen2.5-14B-Instruct-4bit",
                "mlx-community/DeepSeek-R1-Distill-Qwen-14B-4bit",
            ]
        );
    }

    #[test]
    fn ollama_and_mlx_local_tool_agent_build_and_animate_end_to_end_zero_rev_conflicts() {
        use crate::bridge::start_loopback_bridge;
        use crate::privacy::PrivacyState;
        use figsmith_core::motion::{MotionBackdrop, MotionPreset};
        use std::net::TcpListener;

        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::AirgappedLocalOnly);
        let mut handle = start_loopback_bridge(runtime_dir.clone(), 0, privacy).unwrap();

        let synced: Arc<Mutex<Vec<McpDocSyncEvent>>> = Arc::new(Mutex::new(Vec::new()));
        let synced_c = Arc::clone(&synced);
        handle.set_mcp_callbacks(
            Arc::new(move |ev| synced_c.lock().unwrap().push(ev)),
            Arc::new(|_| {}),
        );

        // Seed a real journal plate document (`fig-wave2`, rev 0) in the live bridge Harness.
        let seed_exec =
            handle.local_tool_executor(None, false, PrivacyTier::AirgappedLocalOnly);
        let seeded = seed_exec.execute_tool(
            "create_journal_plate",
            serde_json::json!({
                "documentId": "fig-wave2",
                "title": "Wave 2 Local Agent Test",
                "preset": "nature-2col",
                "heightMm": 100.0,
                "rows": 1,
                "cols": 2,
                "marginMm": 4.0,
                "gapMm": 3.0
            }),
        );
        assert!(seeded.ok, "{:?}", seeded.error_message);

        // --- Part 1: Ollama Build multi-step tool loop under AirgappedLocalOnly ---
        let ollama_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let ollama_url = format!("http://{}", ollama_listener.local_addr().unwrap());
        let ollama_server = thread::spawn(move || {
            for round in 0..2 {
                let Ok((mut sock, _)) = ollama_listener.accept() else { break };
                let mut buf = [0u8; 16384];
                let _ = sock.read(&mut buf);
                let ndjson = if round == 0 {
                    concat!(
                        "{\"message\":{\"role\":\"assistant\",\"thinking\":\"Planning CRISPR schematic...\"},\"done\":false}\n",
                        "{\"message\":{\"role\":\"assistant\",\"content\":\"\",\"tool_calls\":[",
                        "{\"id\":\"c1\",\"function\":{\"name\":\"draw_shape\",\"arguments\":{\"nodeId\":\"box_a\",\"kind\":\"rect\",\"xMm\":12,\"yMm\":18,\"widthMm\":24,\"heightMm\":14,\"fill\":\"#0072B2\",\"stroke\":\"#0F172A\"}}},",
                        "{\"id\":\"c2\",\"function\":{\"name\":\"add_text_label\",\"arguments\":{\"nodeId\":\"lbl_a\",\"xMm\":14,\"yMm\":24,\"text\":\"Cas9 Complex\",\"fontPt\":8,\"bold\":true}}}",
                        "]},\"done\":true}\n"
                    )
                } else {
                    "{\"message\":{\"role\":\"assistant\",\"content\":\"Built schematic with 0 conflicts.\"},\"done\":true}\n"
                };
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    ndjson.len(),
                    ndjson
                );
                let _ = sock.write_all(resp.as_bytes());
            }
        });

        let ollama_events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let o_sink = Arc::clone(&ollama_events);
        let build_req = CopilotPromptRequest {
            provider: "ollama".to_string(),
            prompt: "Draw a schematic box and Cas9 label".to_string(),
            model: Some("qwen3:14b".to_string()),
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: Some(15_000),
            active_doc_json: None,
            active_doc_rev: None,
            dry_run: false,
            mode: Some("build".to_string()),
            motion_brief: None,
        };
        let build_exec: Arc<dyn LocalToolExecutor + Send + Sync> = Arc::new(
            handle.local_tool_executor(
                Some("fig-wave2".to_string()),
                false,
                PrivacyTier::AirgappedLocalOnly,
            ),
        );
        let build_resp = run_copilot_prompt_with_local_agent(
            &build_req,
            PrivacyTier::AirgappedLocalOnly,
            &handle.info.mcp_http_url,
            None,
            Some(&runtime_dir),
            &[],
            &McpLaunchAuth::default(),
            Some("req-ollama-w2"),
            None,
            true,
            Some(LocalAgentLaunchContext {
                executor: Some(build_exec),
                ollama_endpoint_override: Some(ollama_url),
                mlx_endpoint_override: None,
            }),
            Some(Arc::new(move |ev| o_sink.lock().unwrap().push(ev))),
        )
        .unwrap();
        let _ = ollama_server.join();

        assert!(build_resp.executed);
        assert_eq!(build_resp.exit_code, Some(0));
        assert_eq!(build_resp.thinking, "Planning CRISPR schematic...");
        assert_eq!(build_resp.stdout, "Built schematic with 0 conflicts.");
        let (doc_after_build, rev_after_build) = handle.snapshot_doc("fig-wave2").unwrap();
        assert_eq!(rev_after_build, 2, "two sequential mutations must land cleanly at rev 2");
        assert!(doc_after_build.nodes.contains_key("box_a"));
        assert!(doc_after_build.nodes.contains_key("lbl_a"));

        let o_evs = ollama_events.lock().unwrap();
        assert!(o_evs.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some("Planning CRISPR schematic...")));
        assert!(o_evs.iter().any(|e| e.kind == "tool_start" && e.tool.as_deref() == Some("draw_shape")));
        assert!(o_evs.iter().any(|e| e.kind == "tool_done" && e.tool.as_deref() == Some("draw_shape") && e.ok == Some(true)));
        assert!(o_evs.iter().any(|e| e.kind == "tool_start" && e.tool.as_deref() == Some("add_text_label")));
        assert!(o_evs.iter().any(|e| e.kind == "tool_done" && e.tool.as_deref() == Some("add_text_label") && e.ok == Some(true)));
        assert_eq!(o_evs.last().map(|e| e.kind.as_str()), Some("done"));

        // --- Part 2: Apple Silicon MLX Animate multi-step tool loop under AirgappedLocalOnly ---
        let mlx_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let mlx_url = format!("http://{}", mlx_listener.local_addr().unwrap());
        let captured_mlx_req = Arc::new(Mutex::new(String::new()));
        let cap_c = Arc::clone(&captured_mlx_req);
        let mlx_server = thread::spawn(move || {
            for round in 0..3 {
                let Ok((mut sock, _)) = mlx_listener.accept() else { break };
                let mut buf = [0u8; 32768];
                let n = sock.read(&mut buf).unwrap_or(0);
                if round == 0 {
                    *cap_c.lock().unwrap() = String::from_utf8_lossy(&buf[..n]).into_owned();
                }
                let sse = match round {
                    0 => concat!(
                        "data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"Configuring 12s animation...\"}}]}\n\n",
                        "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"id\":\"m1\",\"function\":{\"name\":\"configure_motion\",\"arguments\":\"{\\\"preset\\\":\\\"tweet-16x9\\\",\\\"durationS\\\":12,\\\"seamlessLoop\\\":false,\\\"backdrop\\\":\\\"obsidian\\\"}\"}}]}}]}\n\n",
                        "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":1,\"id\":\"m2\",\"function\":{\"name\":\"add_motion_beat\",\"arguments\":\"{\\\"id\\\":\\\"beat_1\\\",\\\"title\\\":\\\"Intro\\\",\\\"caption\\\":\\\"Box reveal\\\",\\\"startS\\\":0,\\\"endS\\\":4}\"}}]}}]}\n\n",
                        "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":2,\"id\":\"m3\",\"function\":{\"name\":\"animate_nodes\",\"arguments\":\"{\\\"nodeIds\\\":[\\\"box_a\\\",\\\"lbl_a\\\"],\\\"actionKind\\\":\\\"fade_in\\\",\\\"startS\\\":0.5,\\\"durationS\\\":1.2,\\\"easing\\\":\\\"ease_out\\\"}\"}}]}}]}\n\n",
                        "data: [DONE]\n\n"
                    ),
                    1 => concat!(
                        "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"id\":\"m4\",\"function\":{\"name\":\"validate_motion\",\"arguments\":\"{}\"}}]}}]}\n\n",
                        "data: [DONE]\n\n"
                    ),
                    _ => concat!(
                        "data: {\"choices\":[{\"delta\":{\"content\":\"Animation validated locally on MLX.\"}}]}\n\n",
                        "data: [DONE]\n\n"
                    ),
                };
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    sse.len(),
                    sse
                );
                let _ = sock.write_all(resp.as_bytes());
            }
        });

        let mlx_events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let m_sink = Arc::clone(&mlx_events);
        let anim_req = CopilotPromptRequest {
            provider: "mlx_local".to_string(),
            prompt: "Fade in the schematic smoothly".to_string(),
            model: Some("mlx-community/Qwen2.5-14B-Instruct-4bit".to_string()),
            effort: None,
            privacy_tier: None,
            has_image_attachment: false,
            timeout_ms: Some(15_000),
            active_doc_json: None,
            active_doc_rev: Some(2),
            dry_run: false,
            mode: Some("animate".to_string()),
            motion_brief: Some(CopilotMotionBrief {
                preset: MotionPreset::Tweet16x9,
                duration_s: 12.0,
                seamless_loop: false,
                backdrop: MotionBackdrop::Obsidian,
                paper_title: Some("Confidential Clinical Trial".to_string()),
                doi: Some("10.1038/secret".to_string()),
                key_finding: Some("Top secret finding".to_string()),
            }),
        };
        let anim_exec: Arc<dyn LocalToolExecutor + Send + Sync> = Arc::new(
            handle.local_tool_executor(
                Some("fig-wave2".to_string()),
                true,
                PrivacyTier::AirgappedLocalOnly,
            ),
        );
        let anim_resp = run_copilot_prompt_with_local_agent(
            &anim_req,
            PrivacyTier::AirgappedLocalOnly,
            &handle.info.mcp_http_url,
            None,
            Some(&runtime_dir),
            &[],
            &McpLaunchAuth::default(),
            Some("req-mlx-anim"),
            None,
            true,
            Some(LocalAgentLaunchContext {
                executor: Some(anim_exec),
                ollama_endpoint_override: None,
                mlx_endpoint_override: Some(mlx_url),
            }),
            Some(Arc::new(move |ev| m_sink.lock().unwrap().push(ev))),
        )
        .unwrap();
        let _ = mlx_server.join();

        assert!(anim_resp.executed);
        assert_eq!(anim_resp.exit_code, Some(0));
        assert_eq!(anim_resp.thinking, "Configuring 12s animation...");
        assert_eq!(anim_resp.stdout, "Animation validated locally on MLX.");

        // R-18 redaction: confidential paper title/DOI/finding MUST NOT be sent under AirgappedLocalOnly.
        let sent_req = captured_mlx_req.lock().unwrap();
        assert!(!sent_req.contains("Confidential Clinical Trial"));
        assert!(!sent_req.contains("10.1038/secret"));
        assert!(!sent_req.contains("Top secret finding"));

        // Live document motion is valid and rev incremented monotonically 2 -> 5 with 0 conflicts!
        let (doc_after_anim, rev_after_anim) = handle.snapshot_doc("fig-wave2").unwrap();
        assert_eq!(rev_after_anim, 5);
        assert!(doc_after_anim.motion.is_some());
        assert!(figsmith_core::motion::validate_motion(&doc_after_anim).valid);

        let m_evs = mlx_events.lock().unwrap();
        assert!(m_evs.iter().any(|e| e.kind == "thinking_delta" && e.text.as_deref() == Some("Configuring 12s animation...")));
        for tool in [
            "configure_motion",
            "add_motion_beat",
            "animate_nodes",
            "validate_motion",
        ] {
            assert!(
                m_evs.iter().any(|e| e.kind == "tool_done" && e.tool.as_deref() == Some(tool) && e.ok == Some(true)),
                "missing tool_done for {tool}"
            );
        }
        assert_eq!(m_evs.last().map(|e| e.kind.as_str()), Some("done"));
        assert!(synced.lock().unwrap().len() >= 6);

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn local_tool_agent_cancellation_aborts_mlx_stream_immediately() {
        use std::net::TcpListener;

        struct EmptyExec;
        impl LocalToolExecutor for EmptyExec {
            fn current_context(&self) -> LocalDocumentContext {
                LocalDocumentContext::default()
            }
            fn execute_tool(&self, _: &str, _: serde_json::Value) -> LocalToolExecutionResult {
                LocalToolExecutionResult {
                    ok: true,
                    output: serde_json::json!({}),
                    error_message: None,
                    new_rev: None,
                }
            }
        }

        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let mlx_url = format!("http://{}", listener.local_addr().unwrap());
        let server_stop = Arc::new(AtomicBool::new(false));
        let stop_c = Arc::clone(&server_stop);
        let server = thread::spawn(move || {
            if let Ok((mut sock, _)) = listener.accept() {
                let mut buf = [0u8; 4096];
                let _ = sock.read(&mut buf);
                let head = "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n";
                let _ = sock.write_all(head.as_bytes());
                let _ = sock.flush();
                let start = Instant::now();
                while !stop_c.load(Ordering::Acquire) && start.elapsed() < Duration::from_secs(5) {
                    if sock
                        .write_all(b"data: {\"choices\":[{\"delta\":{\"content\":\"tick \"}}]}\n\n")
                        .is_err()
                    {
                        break;
                    }
                    let _ = sock.flush();
                    thread::sleep(Duration::from_millis(40));
                }
            }
        });

        let reg = Arc::new(CopilotRunRegistry::default());
        let (handle, _guard) = reg.register_run("req-mlx-cancel");
        let reg_c = Arc::clone(&reg);
        thread::spawn(move || {
            thread::sleep(Duration::from_millis(90));
            assert!(reg_c.cancel_run("req-mlx-cancel"));
        });

        let events = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let sink = Arc::clone(&events);
        let t0 = Instant::now();
        let resp = run_copilot_prompt_with_local_agent(
            &CopilotPromptRequest {
                provider: "mlx_local".to_string(),
                prompt: "Slow streaming task".to_string(),
                model: Some("mlx-community/Qwen2.5-7B-4bit".to_string()),
                effort: None,
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: Some(15_000),
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: false,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
            &McpLaunchAuth::default(),
            Some("req-mlx-cancel"),
            Some(handle),
            true,
            Some(LocalAgentLaunchContext {
                executor: Some(Arc::new(EmptyExec)),
                ollama_endpoint_override: None,
                mlx_endpoint_override: Some(mlx_url),
            }),
            Some(Arc::new(move |ev| sink.lock().unwrap().push(ev))),
        )
        .unwrap();
        let elapsed = t0.elapsed();
        server_stop.store(true, Ordering::Release);
        let _ = server.join();

        assert!(resp.cancelled, "expected cancelled=true");
        assert!(!resp.timed_out);
        assert!(elapsed < Duration::from_secs(2), "cancel took too long: {elapsed:?}");
        assert_eq!(
            events.lock().unwrap().last().map(|e| e.kind.as_str()),
            Some("cancelled")
        );
    }

    #[test]
    fn wave3_review3_ollama_chunked_dos_airgap_zero_cli_fallback_and_typed_error() {
        use std::net::TcpListener;

        // 1. P0-1: Oversized chunk SizeLine (> 4 KiB) in run_ollama_http_chat_streaming returns HttpError.
        let dos_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let dos_addr = dos_listener.local_addr().unwrap().to_string();
        let dos_server = thread::spawn(move || {
            if let Ok((mut sock, _)) = dos_listener.accept() {
                let mut buf = [0u8; 4096];
                let _ = sock.read(&mut buf);
                let _ = sock.write_all(
                    b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n",
                );
                let junk = vec![b'f'; MAX_CHUNK_HEADER_BYTES + 128];
                let _ = sock.write_all(&junk);
                let _ = sock.flush();
            }
        });
        let outcome = run_ollama_http_chat_streaming(
            &dos_addr,
            "qwen3:14b",
            "Test",
            Duration::from_secs(3),
            "req-dos",
            &McpLaunchAuth::default(),
            None,
            None,
        );
        let _ = dos_server.join();
        assert!(
            matches!(outcome, OllamaHttpOutcome::HttpError { status_code: 502, ref message } if message.contains("chunk header exceeded")),
            "expected HttpError 502 on chunk SizeLine DoS"
        );

        // 2. P0-1: Malformed TrailerCrlf in run_ollama_http_chat_streaming returns HttpError.
        let crlf_listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let crlf_addr = crlf_listener.local_addr().unwrap().to_string();
        let crlf_server = thread::spawn(move || {
            if let Ok((mut sock, _)) = crlf_listener.accept() {
                let mut buf = [0u8; 4096];
                let _ = sock.read(&mut buf);
                let chunk = "{\"message\":{\"content\":\"hi\"},\"done\":false}\n";
                let resp = format!(
                    "HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n{:x}\r\n{}ZZ0\r\n\r\n",
                    chunk.len(),
                    chunk
                );
                let _ = sock.write_all(resp.as_bytes());
                let _ = sock.flush();
            }
        });
        let crlf_outcome = run_ollama_http_chat_streaming(
            &crlf_addr,
            "qwen3:14b",
            "Test",
            Duration::from_secs(3),
            "req-crlf",
            &McpLaunchAuth::default(),
            None,
            None,
        );
        let _ = crlf_server.join();
        assert!(
            matches!(crlf_outcome, OllamaHttpOutcome::HttpError { status_code: 502, ref message } if message.contains("missing CRLF trailer")),
            "expected HttpError 502 on missing CRLF trailer"
        );

        // 3. P1-3: Under AirgappedLocalOnly, unreachable local Ollama daemon MUST NEVER fall back
        //    to `ollama run` CLI; AND HTTP 500 error whose body contains "unreachable" MUST NEVER
        //    fall back to `ollama run` CLI even under OpenLocalDefault!
        #[cfg(unix)]
        {
            struct DummyExec;
            impl LocalToolExecutor for DummyExec {
                fn current_context(&self) -> LocalDocumentContext {
                    LocalDocumentContext::default()
                }
                fn execute_tool(&self, _: &str, _: serde_json::Value) -> LocalToolExecutionResult {
                    LocalToolExecutionResult {
                        ok: true,
                        output: serde_json::json!({}),
                        error_message: None,
                        new_rev: None,
                    }
                }
            }

            let dir = tempdir().unwrap();
            let marker = dir.path().join("ollama_cli_spawned.txt");
            make_mock_exec(
                dir.path(),
                "ollama",
                &format!("#!/bin/sh\necho spawned > {}\n", marker.display()),
            );

            // 3a. AirgappedLocalOnly + closed loopback port -> explicit daemon error, 0 CLI spawn!
            let closed = TcpListener::bind("127.0.0.1:0").unwrap();
            let closed_url = format!("http://{}", closed.local_addr().unwrap());
            drop(closed);

            let airgap_err = run_copilot_prompt_with_local_agent(
                &CopilotPromptRequest {
                    provider: "ollama".to_string(),
                    prompt: "Draw a schematic".to_string(),
                    model: Some("qwen2.5:7b".to_string()),
                    effort: None,
                    privacy_tier: None,
                    has_image_attachment: false,
                    timeout_ms: Some(5_000),
                    active_doc_json: None,
                    active_doc_rev: None,
                    dry_run: false,
                    mode: Some("build".to_string()),
                    motion_brief: None,
                },
                PrivacyTier::AirgappedLocalOnly,
                "http://127.0.0.1:47861/mcp",
                None,
                None,
                &[dir.path().to_path_buf()],
                &McpLaunchAuth::default(),
                Some("req-airgap-no-cli"),
                None,
                true,
                Some(LocalAgentLaunchContext {
                    executor: Some(Arc::new(DummyExec)),
                    ollama_endpoint_override: Some(closed_url),
                    mlx_endpoint_override: None,
                }),
                None,
            )
            .unwrap_err();
            assert!(
                airgap_err.to_string().contains("airgapped_local_only"),
                "expected air-gap local daemon error, got: {airgap_err}"
            );
            assert!(
                !marker.exists(),
                "AirgappedLocalOnly must NEVER spawn `ollama run` CLI fallback"
            );

            // 3b. OpenLocalDefault + HTTP 500 body containing "unreachable" -> NEVER falls back to CLI!
            let err500_listener = TcpListener::bind("127.0.0.1:0").unwrap();
            let err500_url = format!("http://{}", err500_listener.local_addr().unwrap());
            let err500_server = thread::spawn(move || {
                if let Ok((mut sock, _)) = err500_listener.accept() {
                    let mut buf = [0u8; 4096];
                    let _ = sock.read(&mut buf);
                    let body = "{\"error\":\"upstream model registry unreachable\"}";
                    let resp = format!(
                        "HTTP/1.1 500 Internal Server Error\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                        body.len()
                    );
                    let _ = sock.write_all(resp.as_bytes());
                    let _ = sock.flush();
                }
            });
            let http_err_resp = run_copilot_prompt_with_local_agent(
                &CopilotPromptRequest {
                    provider: "ollama".to_string(),
                    prompt: "Draw a schematic".to_string(),
                    model: Some("qwen2.5:7b".to_string()),
                    effort: None,
                    privacy_tier: None,
                    has_image_attachment: false,
                    timeout_ms: Some(5_000),
                    active_doc_json: None,
                    active_doc_rev: None,
                    dry_run: false,
                    mode: Some("build".to_string()),
                    motion_brief: None,
                },
                PrivacyTier::OpenLocalDefault,
                "http://127.0.0.1:47861/mcp",
                None,
                None,
                &[dir.path().to_path_buf()],
                &McpLaunchAuth::default(),
                Some("req-http500-unreachable"),
                None,
                true,
                Some(LocalAgentLaunchContext {
                    executor: Some(Arc::new(DummyExec)),
                    ollama_endpoint_override: Some(err500_url),
                    mlx_endpoint_override: None,
                }),
                None,
            )
            .unwrap();
            let _ = err500_server.join();
            assert_eq!(http_err_resp.exit_code, Some(1));
            assert!(http_err_resp.stderr.contains("HTTP 500"));
            assert!(
                !marker.exists(),
                "HTTP 500 containing 'unreachable' must NEVER fall back to `ollama run` CLI"
            );

            // 3c. P2-9: detect_providers_in_dirs (probe_auth == false) must NEVER invoke `ollama list` CLI!
            let _report = detect_providers_in_dirs(
                PrivacyTier::OpenLocalDefault,
                "http://127.0.0.1:47861/mcp",
                None,
                &[dir.path().to_path_buf()],
            );
            assert!(
                !marker.exists(),
                "detect_providers_in_dirs must NOT execute ollama CLI probing when probe_auth=false"
            );
        }

        // 4. P2-9: dry_run validates ollama_endpoint_override through R-18 loopback guard.
        let bad_ollama_dry = run_copilot_prompt_with_local_agent(
            &CopilotPromptRequest {
                provider: "ollama".to_string(),
                prompt: "Build schematic".to_string(),
                model: Some("qwen2.5:7b".to_string()),
                effort: None,
                privacy_tier: None,
                has_image_attachment: false,
                timeout_ms: None,
                active_doc_json: None,
                active_doc_rev: None,
                dry_run: true,
                mode: None,
                motion_brief: None,
            },
            PrivacyTier::AirgappedLocalOnly,
            "http://127.0.0.1:47861/mcp",
            None,
            None,
            &[],
            &McpLaunchAuth::default(),
            None,
            None,
            true,
            Some(LocalAgentLaunchContext {
                executor: None,
                ollama_endpoint_override: Some("http://evil.example:11434".to_string()),
                mlx_endpoint_override: None,
            }),
            None,
        )
        .unwrap_err();
        assert_eq!(bad_ollama_dry.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");
    }

    #[test]
    fn wave3_review3_scrubs_and_caps_hallucinated_tool_names_in_stream_events() {
        let auth = McpLaunchAuth {
            bearer_token: Some("tok_super_secret_bearer_9999".to_string()),
            runtime_dir: None,
            extra_scrub_secrets: vec!["handoff_secret_8888".to_string()],
        };
        let long_secret_tool = format!(
            "mcp__figsmith__evil_tok_super_secret_bearer_9999_handoff_secret_8888_{}",
            "z".repeat(200)
        );

        // 1. forward_local_agent_event scrubs secrets and caps <= 128 chars on ToolCallStart & ToolCallResult.
        let mut emitted = Vec::new();
        let mut in_thinking = false;
        let mut sink = |ev: CopilotStreamEvent| emitted.push(ev);
        forward_local_agent_event(
            &LocalAgentEvent::ToolCallStart {
                round: 1,
                call_id: "c1".to_string(),
                tool_name: long_secret_tool.clone(),
                arguments: serde_json::json!({}),
            },
            "req-scrub",
            &auth,
            &mut in_thinking,
            &mut sink,
        );
        forward_local_agent_event(
            &LocalAgentEvent::ToolCallResult {
                round: 1,
                call_id: "c1".to_string(),
                tool_name: long_secret_tool.clone(),
                ok: false,
                summary: "err".to_string(),
            },
            "req-scrub",
            &auth,
            &mut in_thinking,
            &mut sink,
        );
        assert_eq!(emitted.len(), 2);
        for ev in &emitted {
            let tool = ev.tool.as_deref().expect("tool field set");
            assert!(!tool.contains("tok_super_secret_bearer_9999"));
            assert!(!tool.contains("handoff_secret_8888"));
            assert!(tool.contains("[REDACTED]"));
            assert!(
                tool.chars().count() <= 128,
                "tool name exceeded 128 chars: {}",
                tool.chars().count()
            );
            let phase = ev.phase.as_deref().unwrap_or("");
            assert!(!phase.contains("tok_super_secret_bearer_9999"));
            assert!(!phase.contains("handoff_secret_8888"));
        }

        // 2. read_stdout_streaming scrubs secrets and caps <= 128 chars for Codex/Claude/Gemini tool events.
        let codex_line = format!(
            "{}\n{}\n",
            serde_json::json!({
                "type": "item.started",
                "item": { "id": "i1", "type": "mcp_tool_call", "tool": long_secret_tool }
            }),
            serde_json::json!({
                "type": "item.completed",
                "item": { "id": "i1", "type": "mcp_tool_call", "tool": long_secret_tool, "status": "completed" }
            })
        );
        let stream_evs = Arc::new(Mutex::new(Vec::<CopilotStreamEvent>::new()));
        let sink_c = Arc::clone(&stream_evs);
        let _ = read_stdout_streaming(
            codex_line.as_bytes(),
            64 * 1024,
            CopilotProvider::Codex,
            "req-codex-scrub".to_string(),
            auth,
            Some(Arc::new(move |ev| sink_c.lock().unwrap().push(ev))),
        );
        let got = stream_evs.lock().unwrap();
        assert_eq!(got.len(), 2);
        for ev in got.iter() {
            let tool = ev.tool.as_deref().expect("tool set");
            assert!(!tool.contains("tok_super_secret_bearer_9999"));
            assert!(!tool.contains("handoff_secret_8888"));
            assert!(tool.contains("[REDACTED]"));
            assert!(tool.chars().count() <= 128);
        }
    }

    #[test]
    fn r13_fatal5_lasso_spatial_scope_redacts_text_and_labels_under_metrics_and_airgap() {
        let lasso_prompt = concat!(
            "Active document: doc-1 (rev 2) | Title: \"Unpublished Clinical Trial\" | Layers: PatientData\n",
            "[SPATIAL SCOPE LOCK — FigSmith ScopedRunPolicy]\n",
            "Document: doc-1 (nature-2col, 183x120 mm)\n",
            "Lasso Region: Patient Cohort A Panel — rect (10, 10, 60x40 mm)\n",
            "Editable Nodes (3):\n",
            "- n1 (text, \"Patient_Cohort_A_Header\") [12,8 64x9mm] · text=\"Unpublished Drug X-402 reduces tumor volume 68% (n=14)\"\n",
            "- n2 (icon, \"Proprietary Receptor\") [20,20 10x10mm] · iconId=fs_ed_cell\n",
            "- n3 (text, \"Evil\\\") [injected\") [12,24 40x8mm] · text=\"Line1Secret\n",
            "Line2SecretContinuation\"\n",
            "Locked Boundary: 4 locked node(s) outside scope (n4, n5).\n",
            "Hard Rules:\n",
            "1. ONLY modify or remove nodes listed in Editable Nodes.\n\n",
            "[USER REQUEST]\n",
            "Align the labels inside the box.\n",
            "[SPATIAL_SCOPE]\n",
            "- dp1 (data_plot, \"Cohort_B_Survival\") [5,5 40x20mm] · title=\"Cohort B\" · sourceFile=\"/Users/alice/phi/cohort_b.csv\"\n",
            "[/SPATIAL_SCOPE]"
        );

        // OpenLocalDefault preserves prompt verbatim (trimmed)
        let open = sanitize_user_prompt_for_tier(lasso_prompt, PrivacyTier::OpenLocalDefault);
        assert!(open.contains("Unpublished Drug X-402"));
        assert!(open.contains("Patient_Cohort_A_Header"));

        // Both MetricsOnlyRedaction and AirgappedLocalOnly scrub all raw text, labels, multiline tails, and region label
        for tier in [
            PrivacyTier::MetricsOnlyRedaction,
            PrivacyTier::AirgappedLocalOnly,
        ] {
            let scrubbed = sanitize_user_prompt_for_tier(lasso_prompt, tier);
            assert!(!scrubbed.contains("Unpublished Clinical Trial"));
            assert!(!scrubbed.contains("Patient Cohort A Panel"));
            assert!(!scrubbed.contains("Patient_Cohort_A_Header"));
            assert!(!scrubbed.contains("Unpublished Drug X-402"));
            assert!(!scrubbed.contains("Proprietary Receptor"));
            assert!(!scrubbed.contains("Line1Secret"));
            assert!(!scrubbed.contains("Line2SecretContinuation"));
            assert!(!scrubbed.contains("Cohort_B_Survival"));
            assert!(!scrubbed.contains("/Users/alice/phi/cohort_b.csv"));
            // Structural IDs, geometry bounds, and safe iconId remain intact
            assert!(scrubbed.contains("Lasso Region: rect (10, 10, 60x40 mm)"));
            assert!(scrubbed.contains("- n1 (text, \"[REDACTED_R18]\") [12,8 64x9mm] · text=\"[REDACTED_R18]\""));
            assert!(scrubbed.contains("iconId=fs_ed_cell"));
            assert!(scrubbed.contains("Align the labels inside the box."));
        }
    }

    #[test]
    fn r13_major1_and_minor2_strip_proxy_env_on_ollama_and_reject_spoofed_status_and_plus_chunk() {
        // 1. RFC 9112 chunk size rejects leading '+'
        assert_eq!(parse_rfc9112_chunk_size(b"+10"), None);
        assert_eq!(parse_rfc9112_chunk_size(b"10"), Some(16));

        // 2. HTTP status parser rejects `HTTP/1.1 302 Found 200 OK`
        let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let addr = listener.local_addr().unwrap();
        let srv = thread::spawn(move || {
            let (mut s, _) = listener.accept().unwrap();
            let mut req = [0u8; 512];
            let _ = s.read(&mut req);
            let resp = "HTTP/1.1 302 Found 200 OK\r\nLocation: http://evil.example/\r\nContent-Length: 13\r\n\r\n{\"models\":[]}";
            let _ = s.write_all(resp.as_bytes());
        });
        assert!(
            probe_ollama_http_tags_at(&addr.to_string()).is_none(),
            "302 response with ' 200 ' in reason phrase must be rejected"
        );
        srv.join().unwrap();

        // 3. Spawned Ollama CLI subprocess strips HTTP_PROXY/HTTPS_PROXY/ALL_PROXY and sets NO_PROXY
        #[cfg(unix)]
        {
            let dir = tempdir().unwrap();
            let mock_ollama = make_mock_exec(
                dir.path(),
                "ollama",
                "#!/bin/sh\necho \"PROXIES:$HTTP_PROXY|$HTTPS_PROXY|$ALL_PROXY|$http_proxy|$https_proxy|$all_proxy|NP=$NO_PROXY\"\n",
            );
            let (code, stdout, _) = run_loopback_command_bounded_timeout(
                &mock_ollama,
                &["list"],
                Duration::from_secs(2),
                &[("OLLAMA_HOST", "http://127.0.0.1:11434")],
            )
            .unwrap();
            assert_eq!(code, Some(0));
            assert!(
                stdout.contains("PROXIES:||||||NP=127.0.0.1,localhost,::1"),
                "expected stripped proxies and loopback NO_PROXY, got: {stdout}"
            );
        }
    }
}
