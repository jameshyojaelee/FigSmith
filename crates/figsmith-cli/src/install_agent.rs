//! One-command agent installer (`figsmith install-agent --target <host>`) per
//! `docs/AI_FIGURE_HARNESS.md §3` & Ruling R-07.
//!
//! Installs BOTH the stdio MCP server registration AND `skills/figsmith-figure-harness/SKILL.md`
//! across all 9 supported AI hosts (`claude-code`, `claude-desktop`, `codex`, `cursor`,
//! `antigravity`, `gemini-cli`, `windsurf`, `vscode`, `ollama`, or `all`):
//! - Never launches hosts, never phones home, never writes API keys or bearer tokens.
//! - Refuses symlink targets, creates non-destructive owner-only (`0600`) `.bak` backups
//!   (`<path>.bak`, `.1.bak`, `.2.bak`, ...) before modifying any existing file.
//! - Preserves unrelated entries/comments (JSON merge + lossless `toml_edit` for Codex).
//! - Bundles `figsmith-figure-harness.zip` (containing `figsmith-figure-harness/SKILL.md`) for
//!   Claude Desktop manual skill import.

use std::collections::BTreeMap;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

use figsmith_core::sha256_hex;
use serde::Serialize;
use serde_json::{json, Map, Value};
use zip::write::SimpleFileOptions;

use crate::mcp::EMBEDDED_SKILL_MD;
use crate::registry;
use crate::workspace::{atomic_write_private, create_new_private, create_private_dir};

pub const SKILL_REL_PATH: &str = "figsmith-figure-harness/SKILL.md";

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum AgentHost {
    ClaudeCode,
    ClaudeDesktop,
    Codex,
    Cursor,
    Antigravity,
    GeminiCli,
    Windsurf,
    Vscode,
    Ollama,
}

impl AgentHost {
    pub const ALL: [AgentHost; 9] = [
        Self::ClaudeCode,
        Self::ClaudeDesktop,
        Self::Codex,
        Self::Cursor,
        Self::Antigravity,
        Self::GeminiCli,
        Self::Windsurf,
        Self::Vscode,
        Self::Ollama,
    ];

    pub fn as_str(self) -> &'static str {
        match self {
            Self::ClaudeCode => "claude-code",
            Self::ClaudeDesktop => "claude-desktop",
            Self::Codex => "codex",
            Self::Cursor => "cursor",
            Self::Antigravity => "antigravity",
            Self::GeminiCli => "gemini-cli",
            Self::Windsurf => "windsurf",
            Self::Vscode => "vscode",
            Self::Ollama => "ollama",
        }
    }

    pub fn parse_target(raw: &str) -> Result<Vec<AgentHost>, String> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "all" => Ok(Self::ALL.to_vec()),
            "claude-code" => Ok(vec![Self::ClaudeCode]),
            "claude-desktop" => Ok(vec![Self::ClaudeDesktop]),
            "codex" => Ok(vec![Self::Codex]),
            "cursor" => Ok(vec![Self::Cursor]),
            "antigravity" => Ok(vec![Self::Antigravity]),
            "gemini-cli" => Ok(vec![Self::GeminiCli]),
            "windsurf" => Ok(vec![Self::Windsurf]),
            "vscode" => Ok(vec![Self::Vscode]),
            "ollama" => Ok(vec![Self::Ollama]),
            other => Err(format!(
                "unknown agent host '{other}' (expected all|claude-code|claude-desktop|codex|cursor|antigravity|gemini-cli|windsurf|vscode|ollama)"
            )),
        }
    }
}

#[derive(Debug, Clone)]
pub struct InstallOptions {
    pub targets: Vec<AgentHost>,
    pub dry_run: bool,
    pub home_dir: PathBuf,
    pub binary_path: PathBuf,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ComponentOutcome {
    pub kind: &'static str,
    pub path: String,
    pub action: &'static str,
    pub backup: Option<String>,
    pub detail: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct HostOutcome {
    pub host: AgentHost,
    pub mcp_key: &'static str,
    pub components: Vec<ComponentOutcome>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct InstallReport {
    pub dry_run: bool,
    pub home_dir: String,
    pub binary_path: String,
    pub canonical_skill_path: String,
    pub manifest_path: String,
    pub hosts: Vec<HostOutcome>,
}

fn refuse_symlink(path: &Path) -> Result<(), String> {
    if let Ok(md) = fs::symlink_metadata(path) {
        if md.file_type().is_symlink() {
            return Err(format!("refusing symlink target: {}", path.display()));
        }
    }
    Ok(())
}

/// Create an exclusive non-destructive sibling backup (`<path>.bak`, `.1.bak`, `.2.bak`, ...).
fn backup_existing_file(path: &Path) -> Result<PathBuf, String> {
    refuse_symlink(path)?;
    let bytes = fs::read(path).map_err(|e| format!("failed reading {}: {e}", path.display()))?;
    let name = path
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .ok_or_else(|| format!("invalid file path: {}", path.display()))?;
    let parent = path.parent().unwrap_or(Path::new("."));

    let mut attempt = 0u32;
    loop {
        let candidate = if attempt == 0 {
            parent.join(format!("{name}.bak"))
        } else {
            parent.join(format!("{name}.{attempt}.bak"))
        };
        match create_new_private(&candidate) {
            Ok(mut f) => {
                f.write_all(&bytes)
                    .and_then(|_| f.sync_all())
                    .map_err(|e| format!("failed writing backup {}: {e}", candidate.display()))?;
                // Verify backup bytes match original exactly
                let check = fs::read(&candidate)
                    .map_err(|e| format!("failed verifying backup {}: {e}", candidate.display()))?;
                if check != bytes {
                    return Err(format!("backup verification mismatch: {}", candidate.display()));
                }
                return Ok(candidate);
            }
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists && attempt < 1000 => {
                attempt += 1;
            }
            Err(e) => {
                return Err(format!("failed creating backup {}: {e}", candidate.display()));
            }
        }
    }
}

/// Write `new_bytes` to `path` with non-destructive `.bak` backup when overwriting changed content.
fn apply_file_write(
    path: &Path,
    new_bytes: &[u8],
    dry_run: bool,
    kind: &'static str,
    detail: Option<String>,
) -> Result<ComponentOutcome, String> {
    refuse_symlink(path)?;
    if path.exists() {
        let current = fs::read(path).map_err(|e| format!("read {}: {e}", path.display()))?;
        if current == new_bytes {
            return Ok(ComponentOutcome {
                kind,
                path: path.display().to_string(),
                action: "unchanged",
                backup: None,
                detail,
            });
        }
        if dry_run {
            return Ok(ComponentOutcome {
                kind,
                path: path.display().to_string(),
                action: "update",
                backup: Some(format!("{}.bak", path.display())),
                detail,
            });
        }
        let bak = backup_existing_file(path)?;
        atomic_write_private(path, new_bytes)
            .map_err(|e| format!("write {}: {e}", path.display()))?;
        Ok(ComponentOutcome {
            kind,
            path: path.display().to_string(),
            action: "updated",
            backup: Some(bak.display().to_string()),
            detail,
        })
    } else {
        if dry_run {
            return Ok(ComponentOutcome {
                kind,
                path: path.display().to_string(),
                action: "create",
                backup: None,
                detail,
            });
        }
        atomic_write_private(path, new_bytes)
            .map_err(|e| format!("write {}: {e}", path.display()))?;
        Ok(ComponentOutcome {
            kind,
            path: path.display().to_string(),
            action: "created",
            backup: None,
            detail,
        })
    }
}

fn claude_desktop_config_path(home: &Path) -> PathBuf {
    #[cfg(target_os = "macos")]
    {
        home.join("Library/Application Support/Claude/claude_desktop_config.json")
    }
    #[cfg(target_os = "windows")]
    {
        home.join("AppData/Roaming/Claude/claude_desktop_config.json")
    }
    #[cfg(not(any(target_os = "macos", target_os = "windows")))]
    {
        home.join(".config/Claude/claude_desktop_config.json")
    }
}

fn resolve_claude_config_dir(home: &Path) -> Option<PathBuf> {
    let raw = std::env::var_os("CLAUDE_CONFIG_DIR")?;
    if raw.is_empty() {
        return None;
    }
    let dir = PathBuf::from(raw);
    // Honor `CLAUDE_CONFIG_DIR` when operating on the real user home OR when the configured
    // directory itself lives inside `home` (keeps sandboxed tempdir tests isolated).
    let real_home = crate::catalog::home_dir();
    if dir.starts_with(home) || real_home.as_deref() == Some(home) {
        Some(dir)
    } else {
        None
    }
}

fn host_paths_with_claude_dir(
    host: AgentHost,
    home: &Path,
    claude_config_dir: Option<&Path>,
) -> (PathBuf, PathBuf, &'static str) {
    let fig_skills = home.join(".figsmith/skills").join(SKILL_REL_PATH);
    match host {
        AgentHost::ClaudeCode => {
            if let Some(cfg_dir) = claude_config_dir {
                (
                    cfg_dir.join(".claude.json"),
                    cfg_dir.join("skills").join(SKILL_REL_PATH),
                    "mcpServers.figsmith",
                )
            } else {
                (
                    home.join(".claude.json"),
                    home.join(".claude/skills").join(SKILL_REL_PATH),
                    "mcpServers.figsmith",
                )
            }
        }
        AgentHost::ClaudeDesktop => (
            claude_desktop_config_path(home),
            fig_skills,
            "mcpServers.figsmith",
        ),
        AgentHost::Codex => (
            home.join(".codex/config.toml"),
            home.join(".agents/skills").join(SKILL_REL_PATH),
            "mcp_servers.figsmith",
        ),
        AgentHost::Cursor => (
            home.join(".cursor/mcp.json"),
            home.join(".cursor/skills").join(SKILL_REL_PATH),
            "mcpServers.figsmith",
        ),
        AgentHost::Antigravity => (
            home.join(".gemini/config/mcp_config.json"),
            home.join(".gemini/config/skills").join(SKILL_REL_PATH),
            "mcpServers.figsmith",
        ),
        AgentHost::GeminiCli => (
            home.join(".gemini/settings.json"),
            home.join(".gemini/skills").join(SKILL_REL_PATH),
            "mcpServers.figsmith",
        ),
        AgentHost::Windsurf => (
            home.join(".codeium/windsurf/mcp_config.json"),
            home.join(".codeium/windsurf/skills").join(SKILL_REL_PATH),
            "mcpServers.figsmith",
        ),
        AgentHost::Vscode => (
            home.join(".copilot/mcp-config.json"),
            home.join(".copilot/skills").join(SKILL_REL_PATH),
            "mcpServers.figsmith",
        ),
        AgentHost::Ollama => (
            home.join(".figsmith/ollama-mcp.json"),
            fig_skills,
            "mcpServers.figsmith",
        ),
    }
}

fn build_json_mcp_config(
    host: AgentHost,
    existing_bytes: Option<&[u8]>,
    binary: &Path,
) -> Result<Vec<u8>, String> {
    let bin_str = binary.display().to_string();
    let mut root = match existing_bytes {
        Some(bytes) if !bytes.iter().all(|b| b.is_ascii_whitespace()) => {
            let v: Value = serde_json::from_slice(bytes)
                .map_err(|e| format!("existing JSON config malformed: {e}"))?;
            match v {
                Value::Object(m) => m,
                _ => return Err("existing JSON config root must be an object".into()),
            }
        }
        _ => Map::new(),
    };

    if host == AgentHost::Ollama {
        root.insert("v".into(), json!(1));
        root.insert("endpoint".into(), json!("http://127.0.0.1:11434"));
        root.insert("privacy".into(), json!("airgapped_local_only"));
        root.insert("skill".into(), json!(format!("skills/{SKILL_REL_PATH}")));
    }

    let servers = root
        .entry("mcpServers")
        .or_insert_with(|| Value::Object(Map::new()));
    let servers_obj = servers
        .as_object_mut()
        .ok_or_else(|| "'mcpServers' in existing config is not a JSON object".to_owned())?;

    // Preserve existing user-configured keys (`env`, `timeout`, etc.) on `mcpServers.figsmith` (`P0-FS-6`).
    let mut leaf = servers_obj
        .get("figsmith")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default();
    if matches!(host, AgentHost::ClaudeCode | AgentHost::Vscode) {
        leaf.insert("type".into(), json!("stdio"));
    }
    leaf.insert("command".into(), json!(bin_str));
    leaf.insert("args".into(), json!(["mcp", "stdio"]));
    if host == AgentHost::Vscode {
        let names: Vec<&str> = registry::TOOLS.iter().map(|(n, _)| *n).collect();
        leaf.insert("tools".into(), json!(names));
    }

    servers_obj.insert("figsmith".into(), Value::Object(leaf));

    let mut out = serde_json::to_string_pretty(&Value::Object(root))
        .map_err(|e| format!("JSON encode error: {e}"))?;
    out.push('\n');
    Ok(out.into_bytes())
}

fn build_codex_toml_config(existing_bytes: Option<&[u8]>, binary: &Path) -> Result<Vec<u8>, String> {
    let bin_str = binary.display().to_string();
    let mut doc = match existing_bytes {
        Some(bytes) => {
            let text = std::str::from_utf8(bytes)
                .map_err(|e| format!("existing Codex config.toml is not UTF-8: {e}"))?;
            text.parse::<toml_edit::DocumentMut>()
                .map_err(|e| format!("existing Codex config.toml parse error: {e}"))?
        }
        None => toml_edit::DocumentMut::new(),
    };

    if !doc.contains_key("mcp_servers") {
        let mut tbl = toml_edit::Table::new();
        tbl.set_implicit(true);
        doc["mcp_servers"] = toml_edit::Item::Table(tbl);
    }
    let Some(servers) = doc["mcp_servers"].as_table_mut() else {
        return Err("existing [mcp_servers] in Codex config.toml is not a table".into());
    };
    // Preserve existing user-configured keys (`env`, `startup_timeout_sec`, `tool_timeout_sec`, etc.)
    // on `[mcp_servers.figsmith]` (`P0-FS-6`).
    let mut fig = servers
        .get("figsmith")
        .and_then(|item| item.as_table())
        .cloned()
        .unwrap_or_default();
    fig["command"] = toml_edit::value(bin_str);
    let mut args = toml_edit::Array::new();
    args.push("mcp");
    args.push("stdio");
    fig["args"] = toml_edit::value(args);
    servers.insert("figsmith", toml_edit::Item::Table(fig));

    let mut out = doc.to_string();
    if !out.ends_with('\n') {
        out.push('\n');
    }
    Ok(out.into_bytes())
}

fn build_skill_zip_bytes() -> Result<Vec<u8>, String> {
    let mut cursor = std::io::Cursor::new(Vec::new());
    {
        let mut zw = zip::ZipWriter::new(&mut cursor);
        let opts = SimpleFileOptions::default()
            .compression_method(zip::CompressionMethod::Stored)
            .unix_permissions(0o644);
        zw.start_file(SKILL_REL_PATH, opts)
            .map_err(|e| format!("zip start_file error: {e}"))?;
        zw.write_all(EMBEDDED_SKILL_MD.as_bytes())
            .map_err(|e| format!("zip write error: {e}"))?;
        zw.finish().map_err(|e| format!("zip finish error: {e}"))?;
    }
    Ok(cursor.into_inner())
}

/// Run the agent installer for all requested hosts (or dry-run plan with zero writes).
pub fn run_install(opts: &InstallOptions) -> Result<InstallReport, String> {
    let claude_dir = resolve_claude_config_dir(&opts.home_dir);
    run_install_with_claude_dir(opts, claude_dir.as_deref())
}

/// Run the agent installer with an explicit `CLAUDE_CONFIG_DIR` override (deterministic for tests).
pub fn run_install_with_claude_dir(
    opts: &InstallOptions,
    claude_config_dir: Option<&Path>,
) -> Result<InstallReport, String> {
    let fig_dir = opts.home_dir.join(".figsmith");
    let canonical_skill = fig_dir.join("skills").join(SKILL_REL_PATH);
    let manifest_path = fig_dir.join("install-manifest.json");

    if !opts.dry_run {
        create_private_dir(&fig_dir)
            .map_err(|e| format!("failed creating {}: {e}", fig_dir.display()))?;
        let _ = apply_file_write(
            &canonical_skill,
            EMBEDDED_SKILL_MD.as_bytes(),
            false,
            "canonical-skill",
            None,
        )?;
    }

    let mut host_outcomes = Vec::with_capacity(opts.targets.len());
    let mut managed_hashes: BTreeMap<String, String> = BTreeMap::new();

    for &host in &opts.targets {
        let (mcp_path, skill_path, mcp_key) =
            host_paths_with_claude_dir(host, &opts.home_dir, claude_config_dir);
        let mut components = Vec::new();

        refuse_symlink(&mcp_path)?;
        let existing = if mcp_path.exists() {
            Some(
                fs::read(&mcp_path)
                    .map_err(|e| format!("failed reading {}: {e}", mcp_path.display()))?,
            )
        } else {
            None
        };

        let new_cfg = if host == AgentHost::Codex {
            build_codex_toml_config(existing.as_deref(), &opts.binary_path)?
        } else {
            build_json_mcp_config(host, existing.as_deref(), &opts.binary_path)?
        };
        managed_hashes.insert(mcp_path.display().to_string(), sha256_hex(&new_cfg));
        components.push(apply_file_write(
            &mcp_path,
            &new_cfg,
            opts.dry_run,
            "mcp-config",
            Some(mcp_key.to_owned()),
        )?);

        // Skill file install (deduplicated if same as canonical copy)
        let skill_bytes = EMBEDDED_SKILL_MD.as_bytes();
        managed_hashes.insert(skill_path.display().to_string(), sha256_hex(skill_bytes));
        components.push(apply_file_write(
            &skill_path,
            skill_bytes,
            opts.dry_run,
            "skill",
            None,
        )?);

        // Claude Desktop manual skill zip bundle (AI_FIGURE_HARNESS.md §3)
        if host == AgentHost::ClaudeDesktop {
            let zip_path = fig_dir.join("figsmith-figure-harness.zip");
            let zip_bytes = build_skill_zip_bytes()?;
            managed_hashes.insert(zip_path.display().to_string(), sha256_hex(&zip_bytes));
            components.push(apply_file_write(
                &zip_path,
                &zip_bytes,
                opts.dry_run,
                "skill-zip",
                Some("Manual import in Claude Desktop Settings -> Skills".into()),
            )?);
        }

        host_outcomes.push(HostOutcome {
            host,
            mcp_key,
            components,
        });
    }

    if !opts.dry_run {
        let mut manifest_json = serde_json::to_string_pretty(&json!({
            "version": 1,
            "cliVersion": crate::CLI_VERSION,
            "binaryPath": opts.binary_path.display().to_string(),
            "managedFiles": managed_hashes,
        }))
        .map_err(|e| format!("manifest encode error: {e}"))?;
        manifest_json.push('\n');
        let _ = apply_file_write(
            &manifest_path,
            manifest_json.as_bytes(),
            false,
            "install-manifest",
            None,
        )?;
    }

    Ok(InstallReport {
        dry_run: opts.dry_run,
        home_dir: opts.home_dir.display().to_string(),
        binary_path: opts.binary_path.display().to_string(),
        canonical_skill_path: canonical_skill.display().to_string(),
        manifest_path: manifest_path.display().to_string(),
        hosts: host_outcomes,
    })
}
