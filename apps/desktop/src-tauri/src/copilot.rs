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
use crate::privacy::{append_privacy_audit_log, PrivacyAuditRecord, PrivacyTier};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::fs::{self, OpenOptions};
use std::io::{BufRead, BufReader, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant, SystemTime};

const MAX_PROMPT_BYTES: usize = 1024 * 1024;
const MAX_OUTPUT_BYTES: usize = 2 * 1024 * 1024;
const DEFAULT_TIMEOUT_MS: u64 = 240_000;
const MIN_TIMEOUT_MS: u64 = 5_000;
const MAX_TIMEOUT_MS: u64 = 420_000;
const DEFAULT_OLLAMA_MODEL: &str = "qwen2.5:14b";

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CopilotProvider {
    Claude,
    Codex,
    Gemini,
    Ollama,
}

impl CopilotProvider {
    pub const ALL: [Self; 4] = [Self::Claude, Self::Codex, Self::Gemini, Self::Ollama];

    pub fn parse(raw: &str) -> Result<Self, DesktopError> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "claude" => Ok(Self::Claude),
            "codex" => Ok(Self::Codex),
            "gemini" => Ok(Self::Gemini),
            "ollama" => Ok(Self::Ollama),
            other => Err(DesktopError::BadRequest(format!(
                "Unsupported copilot provider '{other}'. Allowed: claude, codex, gemini, ollama."
            ))),
        }
    }

    pub const fn binary_name(self) -> &'static str {
        match self {
            Self::Claude => "claude",
            Self::Codex => "codex",
            Self::Gemini => "gemini",
            Self::Ollama => "ollama",
        }
    }

    pub const fn display_name(self) -> &'static str {
        match self {
            Self::Claude => "Claude Code",
            Self::Codex => "Codex CLI",
            Self::Gemini => "Gemini CLI",
            Self::Ollama => "Ollama (Local)",
        }
    }

    pub const fn is_local_only(self) -> bool {
        matches!(self, Self::Ollama)
    }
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
            CopilotProvider::Ollama => {}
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
/// and explicitly sets `enabled_tools = [...]` in Animate mode (`C1`).
fn build_codex_mcp_inline_table(mcp_http_url: &str, animate_only: bool) -> String {
    let escaped_url = mcp_http_url.replace('\\', "\\\\").replace('"', "\\\"");
    let mut tools = String::new();
    if animate_only {
        let mut enabled = String::new();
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
        format!(
            "mcp_servers.figsmith_desktop={{url=\"{escaped_url}\",bearer_token_env_var=\"FIGSMITH_MCP_TOKEN\",enabled=true,enabled_tools=[{enabled}],tools={{{tools}}}}}"
        )
    } else {
        for (i, (name, _)) in figsmith_cli::registry::TOOLS.iter().enumerate() {
            if i > 0 {
                tools.push(',');
            }
            tools.push_str(name);
            tools.push_str("={approval_mode=\"approve\"}");
        }
        format!(
            "mcp_servers.figsmith_desktop={{url=\"{escaped_url}\",bearer_token_env_var=\"FIGSMITH_MCP_TOKEN\",enabled=true,tools={{{tools}}}}}"
        )
    }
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

fn probe_ollama_models(binary: &Path) -> Vec<String> {
    let Ok(out) = Command::new(binary)
        .arg("list")
        .env("OLLAMA_HOST", "http://127.0.0.1:11434")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .output()
    else {
        return Vec::new();
    };
    if !out.status.success() {
        return Vec::new();
    }
    let text = String::from_utf8_lossy(&out.stdout);
    text.lines()
        .skip(1)
        .filter_map(|line| line.split_whitespace().next())
        .filter(|name| validate_model_name(name).is_ok())
        .take(24)
        .map(str::to_string)
        .collect()
}

/// Detect all 4 personal AI CLI providers in `search_dirs` with Privacy Shield allowance flags.
pub fn detect_providers_in_dirs(
    privacy_tier: PrivacyTier,
    mcp_http_url: &str,
    skill_path: Option<&Path>,
    search_dirs: &[PathBuf],
) -> CopilotProvidersReport {
    let providers = CopilotProvider::ALL
        .iter()
        .map(|&provider| {
            let resolved = resolve_binary_in_dirs(provider.binary_name(), search_dirs);
            let allowed_under_privacy =
                privacy_tier != PrivacyTier::AirgappedLocalOnly || provider.is_local_only();
            let blocked_reason = if allowed_under_privacy {
                None
            } else {
                Some("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED".to_string())
            };
            let detected_models = match (&provider, &resolved) {
                (CopilotProvider::Ollama, Some(bin)) => probe_ollama_models(bin),
                _ => Vec::new(),
            };
            CopilotProviderInfo {
                provider,
                display_name: provider.display_name().to_string(),
                local_only: provider.is_local_only(),
                available: resolved.is_some(),
                binary_path: resolved.map(|p| p.to_string_lossy().to_string()),
                allowed_under_privacy,
                blocked_reason,
                detected_models,
            }
        })
        .collect();

    CopilotProvidersReport {
        privacy_tier,
        mcp_http_url: mcp_http_url.to_string(),
        skill_available: skill_path.is_some_and(Path::is_file)
            || !figsmith_cli::mcp::EMBEDDED_SKILL_MD.is_empty(),
        providers,
    }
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

fn log_copilot_audit(
    audit_dir: Option<&Path>,
    tier: PrivacyTier,
    provider: CopilotProvider,
    outcome: &str,
) {
    if let Some(dir) = audit_dir {
        let _ = append_privacy_audit_log(
            dir,
            &PrivacyAuditRecord {
                timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                tier,
                action: format!("copilot_run_prompt:{}", provider.binary_name()),
                outcome: outcome.to_string(),
            },
        );
    }
}

fn sanitize_user_prompt_for_tier(user_prompt: &str, tier: PrivacyTier) -> String {
    if tier == PrivacyTier::OpenLocalDefault {
        return user_prompt.trim().to_string();
    }
    // Strip any frontend-injected `Active document: ... | Title: ...` metadata header lines
    // when server-side R-18 privacy redaction is active (`SEC-05`).
    user_prompt
        .lines()
        .filter(|line| {
            let l = line.trim_start();
            !(l.starts_with("Active document:") && (l.contains("Title:") || l.contains("Layers:")))
        })
        .collect::<Vec<_>>()
        .join("\n")
        .trim()
        .to_string()
}

/// Incremental live progress / token event emitted during `copilot_run_prompt`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotStreamEvent {
    pub request_id: String,
    /// `"status"` | `"tool_start"` | `"delta"` | `"done"` | `"error"`
    pub kind: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub phase: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub tool: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub text: Option<String>,
}

enum ClaudeStreamLine {
    TextDelta(String),
    ThinkingDelta,
    ToolUseStart(String),
    AssistantSnapshot(String),
    Result { text: String },
    Control,
    PlainText,
}

fn parse_claude_stream_line(raw_line: &str) -> ClaudeStreamLine {
    let trimmed = raw_line.trim();
    if trimmed.is_empty() {
        return ClaudeStreamLine::PlainText;
    }
    if !trimmed.starts_with('{') {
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
                        Some("thinking_delta") => ClaudeStreamLine::ThinkingDelta,
                        _ => ClaudeStreamLine::Control,
                    }
                }
                Some("content_block_start") => {
                    let Some(cb) = event.get("content_block") else {
                        return ClaudeStreamLine::Control;
                    };
                    if cb.get("type").and_then(|v| v.as_str()) == Some("tool_use") {
                        if let Some(name) = cb.get("name").and_then(|v| v.as_str()) {
                            if !name.is_empty() {
                                return ClaudeStreamLine::ToolUseStart(name.to_string());
                            }
                        }
                    }
                    ClaudeStreamLine::Control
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
                let mut combined = String::new();
                for block in blocks {
                    if block.get("type").and_then(|v| v.as_str()) == Some("text") {
                        if let Some(text) = block.get("text").and_then(|v| v.as_str()) {
                            combined.push_str(text);
                        }
                    }
                }
                if !combined.is_empty() {
                    return ClaudeStreamLine::AssistantSnapshot(combined);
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
        "system" | "user" | "rate_limit_event" => ClaudeStreamLine::Control,
        _ => ClaudeStreamLine::PlainText,
    }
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

fn read_stdout_streaming<R: Read>(
    reader: R,
    limit: usize,
    claude_ndjson: bool,
    request_id: String,
    mcp_auth: McpLaunchAuth,
    on_event: Option<Arc<dyn Fn(CopilotStreamEvent) + Send + Sync>>,
) -> String {
    let mut buf_reader = BufReader::new(reader);
    let mut raw_line = String::new();
    let mut streamed = String::new();
    let mut plain_buf = String::new();
    let mut saw_claude_frame = false;
    let mut saw_text_delta = false;
    let mut needs_turn_break = false;
    let mut in_thinking = false;
    let mut last_assistant: Option<String> = None;
    let mut final_result: Option<String> = None;

    let emit = |ev: CopilotStreamEvent| {
        if let Some(cb) = &on_event {
            cb(ev);
        }
    };

    loop {
        raw_line.clear();
        match buf_reader.read_line(&mut raw_line) {
            Ok(0) => break,
            Ok(_) => {
                if claude_ndjson {
                    match parse_claude_stream_line(&raw_line) {
                        ClaudeStreamLine::TextDelta(delta) => {
                            saw_claude_frame = true;
                            saw_text_delta = true;
                            in_thinking = false;
                            let safe_delta = scrub_secrets(delta, &mcp_auth);
                            let mut emit_chunk = String::new();
                            if needs_turn_break
                                && !streamed.is_empty()
                                && !streamed.ends_with('\n')
                            {
                                push_bounded(&mut streamed, "\n\n", limit);
                                emit_chunk.push_str("\n\n");
                            }
                            needs_turn_break = false;
                            push_bounded(&mut streamed, &safe_delta, limit);
                            emit_chunk.push_str(&safe_delta);
                            if !emit_chunk.is_empty() {
                                emit(CopilotStreamEvent {
                                    request_id: request_id.clone(),
                                    kind: "delta".to_string(),
                                    phase: Some("Responding…".to_string()),
                                    tool: None,
                                    text: Some(emit_chunk),
                                });
                            }
                        }
                        ClaudeStreamLine::ThinkingDelta => {
                            saw_claude_frame = true;
                            if !in_thinking {
                                in_thinking = true;
                                emit(CopilotStreamEvent {
                                    request_id: request_id.clone(),
                                    kind: "status".to_string(),
                                    phase: Some("Reasoning…".to_string()),
                                    tool: None,
                                    text: None,
                                });
                            }
                        }
                        ClaudeStreamLine::ToolUseStart(name) => {
                            saw_claude_frame = true;
                            in_thinking = false;
                            needs_turn_break = true;
                            let clean_name = name
                                .strip_prefix("mcp__figsmith__")
                                .unwrap_or(&name)
                                .to_string();
                            emit(CopilotStreamEvent {
                                request_id: request_id.clone(),
                                kind: "tool_start".to_string(),
                                phase: Some(format!("Running {clean_name}…")),
                                tool: Some(clean_name),
                                text: None,
                            });
                        }
                        ClaudeStreamLine::AssistantSnapshot(text) => {
                            saw_claude_frame = true;
                            last_assistant = Some(scrub_secrets(text, &mcp_auth));
                        }
                        ClaudeStreamLine::Result { text } => {
                            saw_claude_frame = true;
                            if !text.is_empty() {
                                final_result = Some(scrub_secrets(text, &mcp_auth));
                            }
                        }
                        ClaudeStreamLine::Control => {
                            saw_claude_frame = true;
                        }
                        ClaudeStreamLine::PlainText => {
                            let safe = scrub_secrets(raw_line.clone(), &mcp_auth);
                            push_bounded(&mut plain_buf, &safe, limit);
                            if !saw_claude_frame && !safe.is_empty() {
                                emit(CopilotStreamEvent {
                                    request_id: request_id.clone(),
                                    kind: "delta".to_string(),
                                    phase: Some("Responding…".to_string()),
                                    tool: None,
                                    text: Some(safe),
                                });
                            }
                        }
                    }
                } else {
                    let safe = scrub_secrets(raw_line.clone(), &mcp_auth);
                    push_bounded(&mut plain_buf, &safe, limit);
                    if !safe.is_empty() {
                        emit(CopilotStreamEvent {
                            request_id: request_id.clone(),
                            kind: "delta".to_string(),
                            phase: Some("Responding…".to_string()),
                            tool: None,
                            text: Some(safe),
                        });
                    }
                }
            }
            Err(_) => break,
        }
    }

    if claude_ndjson && saw_claude_frame {
        if !saw_text_delta {
            if let Some(ref res) = final_result {
                if !res.is_empty() {
                    emit(CopilotStreamEvent {
                        request_id: request_id.clone(),
                        kind: "delta".to_string(),
                        phase: Some("Responding…".to_string()),
                        tool: None,
                        text: Some(res.clone()),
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
                    });
                }
            }
        }
        if !streamed.trim().is_empty() {
            streamed
        } else if let Some(res) = final_result.filter(|s| !s.trim().is_empty()) {
            res
        } else {
            last_assistant.unwrap_or_default()
        }
    } else {
        plain_buf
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

/// Streaming variant of [`run_copilot_prompt_with_mcp`] that runs Claude Code CLI with
/// `--output-format stream-json --verbose --include-partial-messages` and forwards live
/// thinking/tool/token events to `on_event` after secret scrubbing.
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
            "Air-gapped local-only mode blocks cloud CLI '{}'. Switch to local 'ollama' instead.",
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

    let base_args = build_provider_args(
        provider,
        validated_model.as_deref(),
        validated_effort.as_deref(),
    );
    let resolved = resolve_binary_in_dirs(provider.binary_name(), search_dirs);

    if req.dry_run {
        log_copilot_audit(audit_dir, effective_tier, provider, "dry_run_allowed");
        return Ok(CopilotPromptResponse {
            provider,
            binary_path: resolved.map(|p| p.to_string_lossy().to_string()),
            args: base_args,
            privacy_tier: effective_tier,
            executed: false,
            exit_code: None,
            timed_out: false,
            stdout: String::new(),
            stderr: String::new(),
            modified_docs: Vec::new(),
        });
    }

    if animate_mode && provider == CopilotProvider::Ollama && !req.dry_run {
        log_copilot_audit(audit_dir, effective_tier, provider, "ollama_animate_unsupported");
        return Err(DesktopError::BadRequest(
            "Local Ollama CLI (`ollama run`) does not support live MCP tool calls in Animate mode. Use deterministic offline Auto-Animate recipes in the Motion Timeline, or configure `plugins/ollama/mcp-bridge.json`.".to_string(),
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
                    "mcp__figsmith__*".to_string()
                });
                if animate_mode {
                    exec_args.push("--disallowedTools".to_string());
                    exec_args.push(claude_animate_disallowed_tools());
                }
            }
        }
        CopilotProvider::Codex => {
            // Unconditional Codex isolation: ignore ~/.codex/config.toml (prevents spawning user
            // stdio `figsmith` or arbitrary MCP servers), disable built-in shell/exec/image/web
            // tools and subagents, and keep sessions ephemeral (`#48 #2`, `#53 #5`).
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
            exec_args.push("--extensions".to_string());
            exec_args.push(String::new());
            if mcp_fixture.gemini_work_dir.is_some() && mcp_auth.bearer_token.is_some() {
                exec_args.push("--allowed-mcp-server-names".to_string());
                exec_args.push("figsmith".to_string());
            }
        }
        CopilotProvider::Ollama => {}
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

    // Unconditionally pin Ollama to local loopback so a remote OLLAMA_HOST env var can NEVER
    // exfiltrate payloads under Open or MetricsOnlyRedaction tiers (`#48 #4`, `#53 #8`).
    if provider == CopilotProvider::Ollama {
        cmd.env("OLLAMA_HOST", "http://127.0.0.1:11434");
    }

    let mut child = cmd.spawn().map_err(|e| {
        log_copilot_audit(audit_dir, effective_tier, provider, "spawn_failed");
        DesktopError::ToolError(format!(
            "Failed to spawn '{}': {e}",
            provider.binary_name()
        ))
    })?;

    let req_id_owned = request_id
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .unwrap_or("copilot-stream")
        .to_string();
    if let Some(cb) = &on_event {
        cb(CopilotStreamEvent {
            request_id: req_id_owned.clone(),
            kind: "status".to_string(),
            phase: Some("Thinking…".to_string()),
            tool: None,
            text: None,
        });
    }

    // Spawn stdout/stderr draining readers and stdin writer thread BEFORE timeout loop so large
    // stdin payloads or chatty children can never deadlock on OS pipe buffers (`SEC-11`, `H5`).
    let claude_ndjson = provider == CopilotProvider::Claude;
    let stream_cb = on_event.clone();
    let stream_req_id = req_id_owned.clone();
    let stream_auth = mcp_auth.clone();
    let stdout_handle = child.stdout.take().map(|r| {
        thread::spawn(move || {
            read_stdout_streaming(
                r,
                MAX_OUTPUT_BYTES,
                claude_ndjson,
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
    let exit_code = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status.code(),
            Ok(None) => {
                if start.elapsed() >= timeout {
                    timed_out = true;
                    let _ = child.kill();
                    let _ = child.wait();
                    break None;
                }
                thread::sleep(Duration::from_millis(20));
            }
            Err(_) => break None,
        }
    };

    if let Some(h) = stdin_handle {
        let _ = h.join();
    }
    let stdout = scrub_secrets(
        stdout_handle
            .and_then(|h| h.join().ok())
            .unwrap_or_default(),
        mcp_auth,
    );
    let stderr = scrub_secrets(
        stderr_handle
            .and_then(|h| h.join().ok())
            .unwrap_or_default(),
        mcp_auth,
    );

    let outcome = if timed_out {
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
            kind: "done".to_string(),
            phase: None,
            tool: None,
            text: None,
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
        assert_eq!(report.providers.len(), 4);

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
            let res = run_copilot_prompt_with_policy(
                &exec_req,
                PrivacyTier::AirgappedLocalOnly,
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
        assert!(res.stdout.contains("mcp__figsmith__*"));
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
        assert!(captured.iter().any(|e| e.kind == "tool_start" && e.tool.as_deref() == Some("create_journal_plate")));
        assert!(captured.iter().any(|e| e.kind == "delta" && e.text.as_deref() == Some("Built figure ")));
        assert!(captured.iter().all(|e| !e.text.as_deref().unwrap_or("").contains(secret)));
        assert_eq!(captured.last().map(|e| e.kind.as_str()), Some("done"));
    }
}
