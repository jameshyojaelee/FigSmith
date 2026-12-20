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
use std::fs::{self, DirBuilder, OpenOptions};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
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
}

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
}

/// RAII cleanup guard for ephemeral owner-only (`0600`/`0700`) MCP client config fixtures.
struct EphemeralMcpFixture {
    paths_to_remove: Vec<PathBuf>,
    dirs_to_remove: Vec<PathBuf>,
    claude_config_path: Option<PathBuf>,
    gemini_work_dir: Option<PathBuf>,
    codex_token_env: Option<String>,
}

impl EphemeralMcpFixture {
    fn empty() -> Self {
        Self {
            paths_to_remove: Vec::new(),
            dirs_to_remove: Vec::new(),
            claude_config_path: None,
            gemini_work_dir: None,
            codex_token_env: None,
        }
    }

    fn create(
        provider: CopilotProvider,
        mcp_http_url: &str,
        auth: &McpLaunchAuth,
    ) -> Result<Self, DesktopError> {
        let Some(token) = auth.bearer_token.as_deref().filter(|t| !t.is_empty()) else {
            return Ok(Self::empty());
        };

        let mut fixture = Self::empty();
        match provider {
            CopilotProvider::Claude => {
                let tmp_root = ensure_private_tmp_dir(auth.runtime_dir.as_deref())?;
                let nonce = random_nonce_hex();
                let cfg_path =
                    tmp_root.join(format!("claude-mcp-{}-{nonce}.json", std::process::id()));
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
            CopilotProvider::Codex => {
                fixture.codex_token_env = Some(token.to_string());
            }
            CopilotProvider::Gemini => {
                let tmp_root = ensure_private_tmp_dir(auth.runtime_dir.as_deref())?;
                let nonce = random_nonce_hex();
                let work_dir = tmp_root.join(format!("gemini-mcp-{}-{nonce}", std::process::id()));
                let gemini_dir = work_dir.join(".gemini");
                create_private_dir_0700(&work_dir)?;
                create_private_dir_0700(&gemini_dir)?;
                let settings_path = gemini_dir.join("settings.json");
                let cfg = serde_json::json!({
                    "mcpServers": {
                        "figsmith": {
                            "httpUrl": mcp_http_url,
                            "headers": {
                                "Authorization": format!("Bearer {token}")
                            },
                            "trust": true
                        }
                    }
                });
                write_private_0600(&settings_path, &serde_json::to_vec(&cfg)?)?;
                fixture.paths_to_remove.push(settings_path);
                fixture.dirs_to_remove.push(work_dir.clone());
                fixture.gemini_work_dir = Some(work_dir);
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

fn create_private_dir_0700(dir: &Path) -> Result<(), DesktopError> {
    if !dir.exists() {
        let mut builder = DirBuilder::new();
        builder.recursive(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(dir)?;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(dir, fs::Permissions::from_mode(0o700))?;
    }
    Ok(())
}

fn ensure_private_tmp_dir(runtime_dir: Option<&Path>) -> Result<PathBuf, DesktopError> {
    let base = match runtime_dir {
        Some(d) => d.join("tmp"),
        None => std::env::temp_dir().join(format!("figsmith-copilot-{}", std::process::id())),
    };
    create_private_dir_0700(&base)?;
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
        fs::set_permissions(path, fs::Permissions::from_mode(0o600))?;
    }
    Ok(())
}

fn build_codex_mcp_inline_table(mcp_http_url: &str) -> String {
    let escaped_url = mcp_http_url.replace('\\', "\\\\").replace('"', "\\\"");
    let mut tools = String::new();
    for (i, (name, _)) in figsmith_cli::registry::TOOLS.iter().enumerate() {
        if i > 0 {
            tools.push(',');
        }
        tools.push_str(name);
        tools.push_str("={approval_mode=\"approve\"}");
    }
    format!(
        "mcp_servers.figsmith={{url=\"{escaped_url}\",bearer_token_env_var=\"FIGSMITH_MCP_TOKEN\",enabled=true,tools={{{tools}}}}}"
    )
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
        .all(|c| c.is_ascii_alphanumeric() || matches!(c, '-' | '_' | '.' | ':' | '/'))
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
    let lower = text.to_ascii_lowercase();
    lower.contains("data:image/") || lower.contains("base64,ivborw0kggo")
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
                args.push(format!("model_reasoning_effort={mapped}"));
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
    out.push_str("- You have FigSmith's 28 vetted-vector MCP tools connected directly to the live Desktop canvas. Every tool edit updates Studio in real time.\n");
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

fn read_bounded<R: Read>(mut reader: R, limit: usize) -> String {
    let mut buf = Vec::new();
    let mut chunk = [0u8; 4096];
    loop {
        match reader.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => {
                let remaining = limit.saturating_sub(buf.len());
                if remaining == 0 {
                    break;
                }
                buf.extend_from_slice(&chunk[..n.min(remaining)]);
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
    let provider = CopilotProvider::parse(&req.provider)?;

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

    let binary = resolved.ok_or_else(|| {
        log_copilot_audit(audit_dir, effective_tier, provider, "binary_not_found");
        DesktopError::ToolError(format!(
            "CLI '{}' not found on PATH or standard install directories.",
            provider.binary_name()
        ))
    })?;

    // Build ephemeral authenticated MCP wiring (cleaned up automatically when fixture drops).
    let mcp_fixture = EphemeralMcpFixture::create(provider, mcp_http_url, mcp_auth)?;
    let mut exec_args = base_args.clone();
    match provider {
        CopilotProvider::Claude => {
            if let Some(cfg_path) = &mcp_fixture.claude_config_path {
                exec_args.push("--mcp-config".to_string());
                exec_args.push(cfg_path.to_string_lossy().to_string());
                exec_args.push("--strict-mcp-config".to_string());
                exec_args.push("--tools".to_string());
                exec_args.push(String::new());
                exec_args.push("--allowedTools".to_string());
                exec_args.push("mcp__figsmith__*".to_string());
                exec_args.push("--permission-mode".to_string());
                exec_args.push("dontAsk".to_string());
            }
        }
        CopilotProvider::Codex => {
            exec_args.push("--skip-git-repo-check".to_string());
            if mcp_fixture.codex_token_env.is_some() {
                exec_args.push("-s".to_string());
                exec_args.push("read-only".to_string());
                exec_args.push("-c".to_string());
                exec_args.push(build_codex_mcp_inline_table(mcp_http_url));
            }
        }
        CopilotProvider::Gemini => {
            if mcp_fixture.gemini_work_dir.is_some() {
                exec_args.push("--allowed-mcp-server-names".to_string());
                exec_args.push("figsmith".to_string());
                exec_args.push("--approval-mode".to_string());
                exec_args.push("yolo".to_string());
            }
        }
        CopilotProvider::Ollama => {}
    }

    let skill_text = skill_path
        .and_then(|p| std::fs::read_to_string(p).ok())
        .or_else(|| Some(figsmith_cli::mcp::EMBEDDED_SKILL_MD.to_string()));
    let stdin_payload = build_stdin_payload(mcp_http_url, skill_text.as_deref(), &req.prompt);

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
    }

    if effective_tier == PrivacyTier::AirgappedLocalOnly && provider == CopilotProvider::Ollama {
        cmd.env("OLLAMA_HOST", "http://127.0.0.1:11434");
    }

    let mut child = cmd.spawn().map_err(|e| {
        log_copilot_audit(audit_dir, effective_tier, provider, "spawn_failed");
        DesktopError::ToolError(format!(
            "Failed to spawn '{}': {e}",
            provider.binary_name()
        ))
    })?;

    if let Some(mut child_stdin) = child.stdin.take() {
        let _ = child_stdin.write_all(stdin_payload.as_bytes());
        let _ = child_stdin.flush();
    }

    let stdout_handle = child
        .stdout
        .take()
        .map(|r| thread::spawn(move || read_bounded(r, MAX_OUTPUT_BYTES)));
    let stderr_handle = child
        .stderr
        .take()
        .map(|r| thread::spawn(move || read_bounded(r, MAX_OUTPUT_BYTES)));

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

    let stdout = stdout_handle
        .and_then(|h| h.join().ok())
        .unwrap_or_default();
    let stderr = stderr_handle
        .and_then(|h| h.join().ok())
        .unwrap_or_default();

    let outcome = if timed_out {
        "timeout"
    } else if exit_code == Some(0) {
        "ok"
    } else {
        "nonzero_exit"
    };
    log_copilot_audit(audit_dir, effective_tier, provider, outcome);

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
            vec!["exec", "-", "-m", "gpt-6.3-astra", "-c", "model_reasoning_effort=xhigh"]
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
        // Returned response args must never leak the secret token
        assert!(!res.args.iter().any(|a| a.contains(secret)));
        assert!(res.stdout.contains("--mcp-config"));
        assert!(res.stdout.contains("--strict-mcp-config"));
        assert!(res.stdout.contains("mcp__figsmith__*"));
        assert!(res.stdout.contains(&format!("Bearer {secret}")));
        assert!(res.stdout.contains("http://127.0.0.1:47861/mcp"));

        // Ephemeral 0600 MCP config file MUST be cleaned up immediately on exit!
        let cfg_line = res
            .stdout
            .lines()
            .find_map(|l| l.strip_prefix("CFG_PATH:"))
            .unwrap();
        assert!(!Path::new(cfg_line).exists(), "ephemeral MCP config must be deleted on drop");

        // Mock Codex verifies env var carries secret (never argv!) and inline table lists 28 tools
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
        assert!(cres.stdout.contains("create_journal_plate={approval_mode=\"approve\"}"));
        assert!(cres.stdout.contains(&format!("ENV_TOK:{secret}")));
        let argv_line = cres
            .stdout
            .lines()
            .find(|l| l.starts_with("ARGV:"))
            .unwrap();
        assert!(!argv_line.contains(secret), "bearer token must NEVER appear in Codex argv");
    }
}
