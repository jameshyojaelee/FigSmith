//! Personal AI Copilot runner (`figsmith copilot detect|run`) — zero extra API fees,
//! reusing the user's installed local subscription CLIs (`claude`, `codex`, `gemini`) or
//! isolated local `ollama`, strictly behind the 3-Tier Air-Gapped Privacy Shield (Ruling R-18).

use std::collections::BTreeSet;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use figsmith_core::biosuite::PrivacyPolicy;
use figsmith_core::{Failure, FailureCode};
use serde::Serialize;

use crate::mcp::{privacy_label_str, EMBEDDED_SKILL_MD};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum CopilotProvider {
    Claude,
    Codex,
    Gemini,
    Ollama,
}

impl CopilotProvider {
    pub const ALL: [CopilotProvider; 4] = [Self::Claude, Self::Codex, Self::Gemini, Self::Ollama];

    pub fn parse(raw: &str) -> Result<Self, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "claude" | "claude-code" => Ok(Self::Claude),
            "codex" => Ok(Self::Codex),
            "gemini" | "gemini-cli" => Ok(Self::Gemini),
            "ollama" => Ok(Self::Ollama),
            other => Err(format!(
                "unknown copilot provider '{other}' (expected claude|codex|gemini|ollama)"
            )),
        }
    }

    pub fn bin_name(self) -> &'static str {
        match self {
            Self::Claude => "claude",
            Self::Codex => "codex",
            Self::Gemini => "gemini",
            Self::Ollama => "ollama",
        }
    }

    pub fn is_cloud(self) -> bool {
        !matches!(self, Self::Ollama)
    }
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProviderStatus {
    pub provider: CopilotProvider,
    pub binary_name: &'static str,
    pub available: bool,
    pub binary_path: Option<String>,
    pub is_cloud: bool,
    pub allowed_under_privacy: bool,
    pub blocked_reason: Option<&'static str>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotDetectReport {
    pub privacy_tier: String,
    pub mcp_http_url: String,
    pub providers: Vec<ProviderStatus>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CopilotRunReport {
    pub provider: CopilotProvider,
    pub binary_path: String,
    pub args: Vec<String>,
    pub dry_run: bool,
    pub exit_code: Option<i32>,
    pub stdout: String,
    pub stderr: String,
}

fn is_executable_file(path: &Path) -> bool {
    let Ok(md) = std::fs::metadata(path) else {
        return false;
    };
    if !md.is_file() {
        return false;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        md.permissions().mode() & 0o111 != 0
    }
    #[cfg(not(unix))]
    {
        true
    }
}

fn search_dirs(extra_dirs: &[PathBuf]) -> Vec<PathBuf> {
    let mut dirs: Vec<PathBuf> = Vec::new();
    let mut seen = BTreeSet::new();
    let mut push = |p: PathBuf| {
        if seen.insert(p.clone()) {
            dirs.push(p);
        }
    };
    for d in extra_dirs {
        push(d.clone());
    }
    if let Some(path_env) = std::env::var_os("PATH") {
        for p in std::env::split_paths(&path_env) {
            if !p.as_os_str().is_empty() {
                push(p);
            }
        }
    }
    for std_dir in ["/opt/homebrew/bin", "/usr/local/bin"] {
        push(PathBuf::from(std_dir));
    }
    if let Some(home) = crate::catalog::home_dir() {
        push(home.join(".local/bin"));
        push(home.join(".cargo/bin"));
    }
    dirs
}

pub fn find_provider_binary(provider: CopilotProvider, extra_dirs: &[PathBuf]) -> Option<PathBuf> {
    let name = provider.bin_name();
    for dir in search_dirs(extra_dirs) {
        let cand = dir.join(name);
        if is_executable_file(&cand) {
            return Some(cand);
        }
        #[cfg(windows)]
        {
            for ext in ["exe", "cmd", "bat"] {
                let c2 = dir.join(format!("{name}.{ext}"));
                if is_executable_file(&c2) {
                    return Some(c2);
                }
            }
        }
    }
    None
}

/// Detect installed local AI CLIs and evaluate allowance under `policy`.
/// Under `airgapped_local_only`, BOTH cloud CLIs and `ollama run` CLI subprocesses are blocked
/// because `ollama run <model>` auto-pulls missing models from remote registries (`R13-MAJOR-1`).
pub fn detect_providers(policy: PrivacyPolicy, extra_dirs: &[PathBuf]) -> CopilotDetectReport {
    let providers = CopilotProvider::ALL
        .into_iter()
        .map(|p| {
            let bin = find_provider_binary(p, extra_dirs);
            let blocked = policy.airgapped;
            let blocked_reason = if !blocked {
                None
            } else if p.is_cloud() {
                Some("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED")
            } else {
                Some("PRIVACY_AIRGAP_OLLAMA_CLI_BLOCKED")
            };
            ProviderStatus {
                provider: p,
                binary_name: p.bin_name(),
                available: bin.is_some(),
                binary_path: bin.map(|b| b.display().to_string()),
                is_cloud: p.is_cloud(),
                allowed_under_privacy: !blocked,
                blocked_reason,
            }
        })
        .collect();

    CopilotDetectReport {
        privacy_tier: privacy_label_str(policy).to_owned(),
        mcp_http_url: format!("http://127.0.0.1:{}/mcp", crate::DEFAULT_LOOPBACK_PORT),
        providers,
    }
}

fn validate_model_name(model: &str) -> Result<(), Failure> {
    let m = model.trim();
    if m.is_empty()
        || m.len() > 128
        || m.starts_with('-')
        || !m
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '_' | ':' | '-' | '/'))
    {
        return Err(Failure::invalid("/model"));
    }
    Ok(())
}

fn validate_effort_level(effort: &str) -> Result<String, Failure> {
    let e = effort.trim().to_ascii_lowercase();
    match e.as_str() {
        "low" | "medium" | "high" | "xhigh" | "max" => Ok(e),
        _ => Err(Failure::invalid("/effort")),
    }
}

/// Detect embedded image data URIs or base64-encoded raster headers even when obfuscated with
/// whitespace/newlines (shared between CLI and Desktop R-18 Privacy Shield, `#53 #11`).
pub fn prompt_contains_embedded_pixels(text: &str) -> bool {
    let compact: String = text
        .chars()
        .filter(|c| !c.is_ascii_whitespace())
        .map(|c| c.to_ascii_lowercase())
        .collect();
    compact.contains("data:image/")
        || compact.contains("base64,ivborw0kggo") // PNG
        || compact.contains("base64,/9j/") // JPEG
        || compact.contains("base64,r0lgod") // GIF
        || compact.contains("base64,uklgr") // WebP
        || compact.contains("base64,sukq") // TIFF LE
        || compact.contains("base64,tu0a") // TIFF BE
}

/// Build direct non-interactive argv for each provider (zero shell invocation, hardened tool lockouts).
fn build_provider_args(
    provider: CopilotProvider,
    model: Option<&str>,
    effort: Option<&str>,
) -> Result<Vec<String>, Failure> {
    if let Some(m) = model {
        validate_model_name(m)?;
    }
    let clean_effort = match effort {
        Some(e) if !e.trim().is_empty() => Some(validate_effort_level(e)?),
        _ => None,
    };
    let args = match provider {
        CopilotProvider::Claude => {
            let mut a = vec![
                "-p".to_owned(),
                "--no-session-persistence".to_owned(),
                "--tools".to_owned(),
                String::new(),
            ];
            if let Some(m) = model {
                a.push("--model".to_owned());
                a.push(m.to_owned());
            }
            if let Some(e) = clean_effort {
                a.push("--effort".to_owned());
                a.push(e);
            }
            a
        }
        CopilotProvider::Codex => {
            let mut a = vec![
                "exec".to_owned(),
                "-".to_owned(),
                "--ignore-user-config".to_owned(),
                "--ephemeral".to_owned(),
                "--no-subagents".to_owned(),
                "--skip-git-repo-check".to_owned(),
                "-s".to_owned(),
                "read-only".to_owned(),
                "--disable".to_owned(),
                "shell_tool".to_owned(),
                "--disable".to_owned(),
                "unified_exec".to_owned(),
                "--disable".to_owned(),
                "view_image".to_owned(),
                "--disable".to_owned(),
                "web_search_request".to_owned(),
            ];
            if let Some(m) = model {
                a.push("--model".to_owned());
                a.push(m.to_owned());
            }
            if let Some(e) = clean_effort {
                let mapped = if e == "max" { "xhigh" } else { e.as_str() };
                a.push("-c".to_owned());
                a.push(format!("model_reasoning_effort=\"{mapped}\""));
            }
            a
        }
        CopilotProvider::Gemini => {
            let mut a = vec![
                "-p".to_owned(),
                String::new(),
                "--extensions".to_owned(),
                String::new(),
            ];
            if let Some(m) = model {
                a.push("-m".to_owned());
                a.push(m.to_owned());
            }
            a
        }
        CopilotProvider::Ollama => {
            let m = model.unwrap_or("qwen2.5:14b").to_owned();
            validate_model_name(&m)?;
            vec!["run".to_owned(), m]
        }
    };
    Ok(args)
}

/// Run a prompt through a user's local subscription CLI or isolated local Ollama.
/// Enforces R-18 Privacy Shield strictly BEFORE locating or spawning any cloud subprocess!
pub fn run_prompt(
    provider: CopilotProvider,
    prompt: &str,
    model: Option<&str>,
    policy: PrivacyPolicy,
    dry_run: bool,
    extra_dirs: &[PathBuf],
) -> Result<CopilotRunReport, Failure> {
    run_prompt_with_effort(provider, prompt, model, None, policy, dry_run, extra_dirs)
}

pub fn run_prompt_with_effort(
    provider: CopilotProvider,
    prompt: &str,
    model: Option<&str>,
    effort: Option<&str>,
    policy: PrivacyPolicy,
    dry_run: bool,
    extra_dirs: &[PathBuf],
) -> Result<CopilotRunReport, Failure> {
    if prompt.trim().is_empty() || prompt.chars().count() > 32_768 {
        return Err(Failure::invalid("/prompt"));
    }
    // Enforce air-gapped CLI block BEFORE spawning anything (Ruling R-18, R13-MAJOR-1):
    // both cloud CLIs and `ollama run` CLI subprocesses are blocked under `airgapped_local_only`
    // because `ollama run <model>` silently pulls uncached models from remote registries.
    if policy.airgapped {
        return Err(Failure::new(
            FailureCode::PrivacyAirgapCloudCliBlocked,
            "/provider",
        ));
    }
    if provider.is_cloud()
        && policy.metrics_only
        && prompt_contains_embedded_pixels(prompt)
    {
        return Err(Failure::new(FailureCode::PrivacyPixelRedacted, "/prompt"));
    }

    let gemini_effort_note = if provider == CopilotProvider::Gemini {
        effort
            .map(str::trim)
            .filter(|e| !e.is_empty())
            .map(|e| format!("note: Gemini CLI does not expose a reasoning-effort flag; effort '{e}' ignored.\n"))
    } else {
        None
    };

    let args = build_provider_args(provider, model, effort)?;
    let bin = find_provider_binary(provider, extra_dirs)
        .ok_or_else(|| Failure::new(FailureCode::Unavailable, "/provider"))?;

    if dry_run {
        return Ok(CopilotRunReport {
            provider,
            binary_path: bin.display().to_string(),
            args,
            dry_run: true,
            exit_code: None,
            stdout: String::new(),
            stderr: gemini_effort_note.unwrap_or_default(),
        });
    }

    let stdin_payload = format!(
        "FigSmith MCP endpoint: http://127.0.0.1:{}/mcp (fallback :{})\nActive privacy tier: {}\n\n{}\n\n--- USER REQUEST ---\n{}\n",
        crate::DEFAULT_LOOPBACK_PORT,
        crate::FALLBACK_LOOPBACK_PORT,
        privacy_label_str(policy),
        EMBEDDED_SKILL_MD,
        prompt
    );

    let mut cmd = Command::new(&bin);
    cmd.args(&args)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    if provider == CopilotProvider::Ollama {
        // Strip ambient proxy env vars so loopback Ollama traffic can never be routed off-box (`R13-MAJOR-1`).
        cmd.env("OLLAMA_HOST", "http://127.0.0.1:11434")
            .env_remove("HTTP_PROXY")
            .env_remove("HTTPS_PROXY")
            .env_remove("ALL_PROXY")
            .env_remove("http_proxy")
            .env_remove("https_proxy")
            .env_remove("all_proxy")
            .env("NO_PROXY", "127.0.0.1,localhost,::1")
            .env("no_proxy", "127.0.0.1,localhost,::1");
    }

    let mut child = cmd
        .spawn()
        .map_err(|_| Failure::new(FailureCode::Unavailable, "/provider"))?;

    // Drain stdout/stderr past capture cap and write stdin on separate threads BEFORE waiting
    // with a strict wall-clock timeout so pipe buffers can never deadlock or trigger SIGPIPE (SEC-11).
    const MAX_CAPTURE: usize = 2 * 1024 * 1024;
    const TIMEOUT: std::time::Duration = std::time::Duration::from_secs(240);

    fn drain_bounded<R: std::io::Read>(mut r: R, limit: usize) -> String {
        let mut buf = Vec::new();
        let mut chunk = [0u8; 4096];
        loop {
            match r.read(&mut chunk) {
                Ok(0) => break,
                Ok(n) => {
                    let rem = limit.saturating_sub(buf.len());
                    if rem > 0 {
                        buf.extend_from_slice(&chunk[..n.min(rem)]);
                    }
                }
                Err(_) => break,
            }
        }
        String::from_utf8_lossy(&buf).into_owned()
    }

    let stdout_handle = child
        .stdout
        .take()
        .map(|r| std::thread::spawn(move || drain_bounded(r, MAX_CAPTURE)));
    let stderr_handle = child
        .stderr
        .take()
        .map(|r| std::thread::spawn(move || drain_bounded(r, MAX_CAPTURE)));
    let stdin_handle = child.stdin.take().map(|mut stdin| {
        let payload = stdin_payload.into_bytes();
        std::thread::spawn(move || {
            let _ = stdin.write_all(&payload);
            let _ = stdin.flush();
        })
    });

    let started = std::time::Instant::now();
    let exit_code = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status.code(),
            Ok(None) => {
                if started.elapsed() >= TIMEOUT {
                    let _ = child.kill();
                    let _ = child.wait();
                    break None;
                }
                std::thread::sleep(std::time::Duration::from_millis(20));
            }
            Err(_) => {
                let _ = child.kill();
                let _ = child.wait();
                break None;
            }
        }
    };

    if let Some(h) = stdin_handle {
        let _ = h.join();
    }
    let stdout = redact_cli_secrets(
        &stdout_handle
            .and_then(|h| h.join().ok())
            .unwrap_or_default(),
    );
    let mut stderr = redact_cli_secrets(
        &stderr_handle
            .and_then(|h| h.join().ok())
            .unwrap_or_default(),
    );
    if let Some(note) = gemini_effort_note {
        stderr = format!("{note}{stderr}");
    }

    Ok(CopilotRunReport {
        provider,
        binary_path: bin.display().to_string(),
        args,
        dry_run: false,
        exit_code,
        stdout,
        stderr,
    })
}

/// Redact accidental API keys, bearer tokens, and secret assignments from captured CLI output (`P2-FS-4`).
pub fn redact_cli_secrets(input: &str) -> String {
    fn is_token_char(b: u8) -> bool {
        b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'.' | b'+')
    }

    let mut s = input.to_string();

    // 1. Redact `Bearer <token>` (case-insensitive, advancing cursor across all occurrences).
    let mut search_from = 0usize;
    while search_from < s.len() {
        let lower = s[search_from..].to_ascii_lowercase();
        let Some(rel) = lower.find("bearer ") else {
            break;
        };
        let pos = search_from + rel;
        let tok_start = pos + 7;
        let bytes = s.as_bytes();
        let mut tok_end = tok_start;
        while tok_end < bytes.len() && is_token_char(bytes[tok_end]) {
            tok_end += 1;
        }
        if tok_end > tok_start {
            s.replace_range(pos..tok_end, "Bearer [REDACTED]");
            search_from = pos + "Bearer [REDACTED]".len();
        } else {
            search_from = tok_start;
        }
    }

    // 2. Redact known provider API key prefixes (`sk-`, `AIza`, `ghp_`, `github_pat_`, `xoxb-`, `xoxp-`).
    for (prefix, min_tail) in [
        ("sk-ant-", 8usize),
        ("sk-proj-", 8),
        ("sk-", 16),
        ("AIza", 20),
        ("ghp_", 16),
        ("github_pat_", 16),
        ("xoxb-", 12),
        ("xoxp-", 12),
    ] {
        let mut search_from = 0usize;
        while let Some(rel) = s[search_from..].find(prefix) {
            let start = search_from + rel;
            let bytes = s.as_bytes();
            let mut end = start + prefix.len();
            while end < bytes.len() && is_token_char(bytes[end]) {
                end += 1;
            }
            if end - (start + prefix.len()) >= min_tail {
                s.replace_range(start..end, "[REDACTED_SECRET]");
                search_from = start + "[REDACTED_SECRET]".len();
            } else {
                search_from = end;
            }
        }
    }

    // 3. Redact key-value assignments like `OPENAI_API_KEY=...`, `ANTHROPIC_API_KEY: ...`, `api_key=...`.
    for key in [
        "openai_api_key",
        "anthropic_api_key",
        "gemini_api_key",
        "google_api_key",
        "api_key",
        "apikey",
        "access_token",
    ] {
        let mut search_from = 0usize;
        while search_from < s.len() {
            let lower = s[search_from..].to_ascii_lowercase();
            let Some(rel) = lower.find(key) else {
                break;
            };
            let k_start = search_from + rel;
            let after_k = k_start + key.len();
            let bytes = s.as_bytes();
            let mut p = after_k;
            while p < bytes.len() && (bytes[p] == b' ' || bytes[p] == b'\t') {
                p += 1;
            }
            if p < bytes.len() && (bytes[p] == b'=' || bytes[p] == b':') {
                p += 1;
                while p < bytes.len() && (bytes[p] == b' ' || bytes[p] == b'\t') {
                    p += 1;
                }
                let quote = if p < bytes.len() && (bytes[p] == b'"' || bytes[p] == b'\'') {
                    let q = bytes[p];
                    p += 1;
                    Some(q)
                } else {
                    None
                };
                let val_start = p;
                while p < bytes.len() {
                    if let Some(q) = quote {
                        if bytes[p] == q {
                            break;
                        }
                    } else if bytes[p].is_ascii_whitespace()
                        || matches!(bytes[p], b',' | b';' | b'"' | b'\'')
                    {
                        break;
                    }
                    p += 1;
                }
                if p > val_start && !s[val_start..p].starts_with("[REDACTED") {
                    s.replace_range(val_start..p, "[REDACTED]");
                    search_from = val_start + "[REDACTED]".len();
                    continue;
                }
            }
            search_from = after_k;
        }
    }

    s
}
