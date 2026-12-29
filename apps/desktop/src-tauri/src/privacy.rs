//! 3-Tier Air-Gapped Privacy Shield (`Ruling R-18`, `SCENE_SCHEMA_V1.md §7`).
//!
//! Enforces server-side policy monotonically (callers may tighten, never relax):
//! - `open_local_default`: locally approved host, zero telemetry.
//! - `metrics_only_redaction`: hard-blocks `render_preview_png` and `simulate_cvd_preview`
//!   with `PRIVACY_PIXEL_REDACTED` BEFORE decode, cache lookup, or renderer invocation
//!   whenever any raster, linked panel (including hidden/clipped/nested/off-page/vector),
//!   unknown media, or sensitive user text/bound values exist.
//! - `airgapped_local_only`: forbids every non-loopback socket/update/cloud CLI with
//!   `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`, while keeping metrics redaction rules active.

use crate::error::DesktopError;
use serde::{Deserialize, Serialize};
use std::fs::{self, OpenOptions};
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, RwLock};
use std::time::{SystemTime, UNIX_EPOCH};

const MAX_PRIVACY_POLICY_BYTES: u64 = 4096;
const PRIVACY_POLICY_VERSION: u32 = 1;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PrivacyTier {
    OpenLocalDefault,
    MetricsOnlyRedaction,
    AirgappedLocalOnly,
}

impl PrivacyTier {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::OpenLocalDefault => "open_local_default",
            Self::MetricsOnlyRedaction => "metrics_only_redaction",
            Self::AirgappedLocalOnly => "airgapped_local_only",
        }
    }

    pub const fn strictness_rank(self) -> u8 {
        match self {
            Self::OpenLocalDefault => 0,
            Self::MetricsOnlyRedaction => 1,
            Self::AirgappedLocalOnly => 2,
        }
    }

    /// Combine two tiers monotonically: callers can escalate privacy protection
    /// but can NEVER downgrade below server-enforced policy.
    pub const fn strictest(a: Self, b: Self) -> Self {
        if a.strictness_rank() >= b.strictness_rank() {
            a
        } else {
            b
        }
    }

    /// Parse BOTH `FIGSMITH_PRIVACY_TIER` and `FIGSMITH_PRIVACY_MODE` independently and compose
    /// monotonically (`strictest`) so an empty or `"open"` value in one var can NEVER mask a
    /// stricter tier in the other (`#53 #6`). Unrecognized non-empty values fail CLOSED to
    /// `MetricsOnlyRedaction`.
    pub fn from_env_fail_closed() -> Self {
        let tier_env = std::env::var("FIGSMITH_PRIVACY_TIER").ok();
        let mode_env = std::env::var("FIGSMITH_PRIVACY_MODE").ok();
        Self::strictest(
            Self::parse_fail_closed(tier_env.as_deref()),
            Self::parse_fail_closed(mode_env.as_deref()),
        )
    }

    pub fn parse_fail_closed(raw: Option<&str>) -> Self {
        let Some(val) = raw else {
            return Self::OpenLocalDefault;
        };
        let norm = val.trim().to_ascii_lowercase();
        if norm.is_empty() {
            return Self::OpenLocalDefault;
        }
        match norm.as_str() {
            "open_local_default" | "open_local" | "open" => Self::OpenLocalDefault,
            "metrics_only_redaction" | "metrics_only" => Self::MetricsOnlyRedaction,
            "airgapped_local_only" | "airgapped" | "airgap" => Self::AirgappedLocalOnly,
            _ => Self::MetricsOnlyRedaction,
        }
    }
}

/// On-disk user privacy tier policy stored atomically with `0600` permissions (`FATAL-1`).
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PersistedPrivacyPolicy {
    version: u32,
    tier: PrivacyTier,
}

/// Authoritative snapshot of active privacy tier and environment floor.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PrivacyPolicyStatus {
    pub tier: PrivacyTier,
    pub min_floor: PrivacyTier,
    pub persisted: bool,
}

/// Resolve the default persisted `privacy.json` path under the user's app config directory:
/// - `$XDG_CONFIG_HOME/figsmith/privacy.json` when `XDG_CONFIG_HOME` is set
/// - macOS: `~/Library/Application Support/org.figsmith.desktop/privacy.json`
/// - Windows: `%APPDATA%/figsmith/privacy.json` (fallback `%USERPROFILE%/.figsmith/privacy.json`)
/// - Other Unix: `~/.config/figsmith/privacy.json`
pub fn default_privacy_policy_path() -> Option<PathBuf> {
    if let Some(xdg) = std::env::var_os("XDG_CONFIG_HOME").filter(|s| !s.is_empty()) {
        return Some(PathBuf::from(xdg).join("figsmith").join("privacy.json"));
    }
    #[cfg(target_os = "macos")]
    {
        if let Some(home) = std::env::var_os("HOME").filter(|s| !s.is_empty()) {
            return Some(
                PathBuf::from(home)
                    .join("Library")
                    .join("Application Support")
                    .join("org.figsmith.desktop")
                    .join("privacy.json"),
            );
        }
    }
    #[cfg(windows)]
    {
        if let Some(appdata) = std::env::var_os("APPDATA").filter(|s| !s.is_empty()) {
            return Some(PathBuf::from(appdata).join("figsmith").join("privacy.json"));
        }
        if let Some(profile) = std::env::var_os("USERPROFILE").filter(|s| !s.is_empty()) {
            return Some(PathBuf::from(profile).join(".figsmith").join("privacy.json"));
        }
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        if let Some(home) = std::env::var_os("HOME").filter(|s| !s.is_empty()) {
            return Some(
                PathBuf::from(home)
                    .join(".config")
                    .join("figsmith")
                    .join("privacy.json"),
            );
        }
    }
    None
}

#[cfg(unix)]
fn current_unix_uid() -> u32 {
    extern "C" {
        fn geteuid() -> u32;
    }
    unsafe { geteuid() }
}

/// Load a persisted `PrivacyTier` from `path` using bounded `O_NOFOLLOW | O_NONBLOCK` reads.
///
/// - Missing file (`NotFound`) returns `PrivacyTier::OpenLocalDefault`.
/// - Any unreadable, symlinked, foreign-owned, oversized, or corrupted policy file fails **CLOSED**
///   to `PrivacyTier::AirgappedLocalOnly` so tampering or disk corruption can never silently
///   downgrade an air-gapped configuration (`FATAL-1`).
pub fn load_persisted_privacy_tier(path: &Path) -> PrivacyTier {
    if let Some(parent) = path.parent() {
        if let Ok(pmd) = fs::symlink_metadata(parent) {
            if pmd.file_type().is_symlink() || !pmd.is_dir() {
                return PrivacyTier::AirgappedLocalOnly;
            }
            #[cfg(unix)]
            {
                use std::os::unix::fs::MetadataExt;
                if pmd.uid() != current_unix_uid() {
                    return PrivacyTier::AirgappedLocalOnly;
                }
            }
        }
    }

    match fs::symlink_metadata(path) {
        Ok(md) => {
            if md.file_type().is_symlink() || !md.is_file() {
                return PrivacyTier::AirgappedLocalOnly;
            }
            #[cfg(unix)]
            {
                use std::os::unix::fs::MetadataExt;
                if md.uid() != current_unix_uid() {
                    return PrivacyTier::AirgappedLocalOnly;
                }
            }
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            return PrivacyTier::OpenLocalDefault;
        }
        Err(_) => {
            return PrivacyTier::AirgappedLocalOnly;
        }
    }

    let file = match figsmith_cli::workspace::Workspace::open_regular_no_follow(path, "/privacy") {
        Ok(f) => f,
        Err(f) if f.code == figsmith_core::FailureCode::NotFound => {
            return PrivacyTier::OpenLocalDefault;
        }
        Err(_) => return PrivacyTier::AirgappedLocalOnly,
    };
    let Ok(md) = file.metadata() else {
        return PrivacyTier::AirgappedLocalOnly;
    };
    if !md.is_file() || md.len() > MAX_PRIVACY_POLICY_BYTES {
        return PrivacyTier::AirgappedLocalOnly;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if md.uid() != current_unix_uid() {
            return PrivacyTier::AirgappedLocalOnly;
        }
    }

    let mut bytes = Vec::with_capacity(md.len().min(MAX_PRIVACY_POLICY_BYTES) as usize);
    if file
        .take(MAX_PRIVACY_POLICY_BYTES + 1)
        .read_to_end(&mut bytes)
        .is_err()
        || bytes.len() as u64 > MAX_PRIVACY_POLICY_BYTES
    {
        return PrivacyTier::AirgappedLocalOnly;
    }

    match serde_json::from_slice::<PersistedPrivacyPolicy>(&bytes) {
        Ok(policy) if policy.version == PRIVACY_POLICY_VERSION => policy.tier,
        _ => PrivacyTier::AirgappedLocalOnly,
    }
}

/// Atomically persist `tier` to `path` with owner-only `0600` permissions (refusing symlinks).
pub fn persist_privacy_tier_atomic(path: &Path, tier: PrivacyTier) -> Result<(), DesktopError> {
    let parent = path.parent().ok_or_else(|| {
        DesktopError::BadRequest("Privacy policy path has no parent directory".to_string())
    })?;
    if let Ok(pmd) = fs::symlink_metadata(parent) {
        if pmd.file_type().is_symlink() || !pmd.is_dir() {
            return Err(DesktopError::Forbidden(
                "Refusing symlinked or non-directory privacy config directory".to_string(),
            ));
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            if pmd.uid() != current_unix_uid() {
                return Err(DesktopError::Forbidden(
                    "Refusing foreign-owned privacy config directory".to_string(),
                ));
            }
        }
    }
    fs::create_dir_all(parent)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(parent, fs::Permissions::from_mode(0o700))?;
    }

    if let Ok(tmd) = fs::symlink_metadata(path) {
        if tmd.file_type().is_symlink() || !tmd.is_file() {
            return Err(DesktopError::Forbidden(
                "Refusing symlinked or non-regular privacy policy file".to_string(),
            ));
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            if tmd.uid() != current_unix_uid() {
                return Err(DesktopError::Forbidden(
                    "Refusing foreign-owned privacy policy file".to_string(),
                ));
            }
        }
    }

    let mut raw_nonce = [0u8; 8];
    let nonce = if getrandom::fill(&mut raw_nonce).is_ok() {
        raw_nonce.iter().map(|b| format!("{b:02x}")).collect::<String>()
    } else {
        format!(
            "{:x}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map(|d| d.as_nanos())
                .unwrap_or(0)
        )
    };
    let tmp = parent.join(format!(".privacy.json.tmp.{}.{nonce}", std::process::id()));
    let payload = serde_json::to_vec_pretty(&PersistedPrivacyPolicy {
        version: PRIVACY_POLICY_VERSION,
        tier,
    })?;

    let write_res: Result<(), DesktopError> = (|| {
        let mut opts = OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut file = opts.open(&tmp)?;
        file.write_all(&payload)?;
        file.write_all(b"\n")?;
        file.sync_all()?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&tmp, fs::Permissions::from_mode(0o600))?;
        }
        Ok(())
    })();

    if let Err(err) = write_res {
        let _ = fs::remove_file(&tmp);
        return Err(err);
    }
    if let Err(err) = fs::rename(&tmp, path) {
        let _ = fs::remove_file(&tmp);
        return Err(err.into());
    }
    Ok(())
}

/// Authoritative server-side Privacy Shield policy managed in Tauri `State`.
///
/// Stores an immutable `min_floor` (from `FIGSMITH_PRIVACY_TIER` / `FIGSMITH_PRIVACY_MODE`)
/// AND persists runtime selections atomically (`0600`) to `policy_path` when configured, so
/// restarts load `max(persisted_tier, env_floor_tier)` and never silently downgrade (`FATAL-1`).
#[derive(Debug, Clone)]
pub struct PrivacyState {
    tier: Arc<RwLock<PrivacyTier>>,
    min_floor: PrivacyTier,
    policy_path: Option<PathBuf>,
}

impl Default for PrivacyState {
    fn default() -> Self {
        let env_floor = PrivacyTier::from_env_fail_closed();
        match default_privacy_policy_path() {
            Some(path) => Self::load_from_path(path, env_floor),
            None => Self::with_floor(env_floor, env_floor),
        }
    }
}

impl PrivacyState {
    pub fn new(initial: PrivacyTier) -> Self {
        Self::with_floor(initial, PrivacyTier::OpenLocalDefault)
    }

    pub fn with_floor(initial: PrivacyTier, min_floor: PrivacyTier) -> Self {
        let effective = PrivacyTier::strictest(initial, min_floor);
        Self {
            tier: Arc::new(RwLock::new(effective)),
            min_floor,
            policy_path: None,
        }
    }

    /// Load persisted user selection from `policy_path` and apply `max(persisted, env_floor)`.
    pub fn load_from_path(policy_path: PathBuf, env_floor: PrivacyTier) -> Self {
        let persisted = load_persisted_privacy_tier(&policy_path);
        let effective = PrivacyTier::strictest(persisted, env_floor);
        Self {
            tier: Arc::new(RwLock::new(effective)),
            min_floor: env_floor,
            policy_path: Some(policy_path),
        }
    }

    pub const fn min_floor(&self) -> PrivacyTier {
        self.min_floor
    }

    pub fn policy_path(&self) -> Option<&Path> {
        self.policy_path.as_deref()
    }

    pub fn get(&self) -> Result<PrivacyTier, DesktopError> {
        self.tier
            .read()
            .map(|guard| *guard)
            .map_err(|_| DesktopError::ToolError("PrivacyState lock poisoned".to_string()))
    }

    pub fn status(&self) -> Result<PrivacyPolicyStatus, DesktopError> {
        Ok(PrivacyPolicyStatus {
            tier: self.get()?,
            min_floor: self.min_floor,
            persisted: self.policy_path.is_some(),
        })
    }

    pub fn set(&self, tier: PrivacyTier) -> Result<PrivacyTier, DesktopError> {
        let mut guard = self
            .tier
            .write()
            .map_err(|_| DesktopError::ToolError("PrivacyState lock poisoned".to_string()))?;
        if tier.strictness_rank() < self.min_floor.strictness_rank() {
            return Err(DesktopError::Forbidden(format!(
                "Cannot downgrade privacy tier to '{}' below environment-enforced floor ('{}'); active tier remains '{}'",
                tier.as_str(),
                self.min_floor.as_str(),
                guard.as_str()
            )));
        }
        if let Some(ref path) = self.policy_path {
            persist_privacy_tier_atomic(path, tier)?;
        }
        *guard = tier;
        Ok(tier)
    }
}

/// Top-level WebView `on_navigation` guard (`R13 MAJOR-3`).
///
/// - Always allows FigSmith's own app-internal origins: `tauri://localhost`,
///   `http://tauri.localhost`, `https://tauri.localhost`, `about:blank` (plus dev-only
///   `http://localhost:5173` / `http://127.0.0.1:5173` when `allow_dev_localhost` is true).
/// - Under `airgapped_local_only`: blocks EVERY other top-level navigation (`false`).
/// - Under non-airgap tiers: blocks all external non-`https://` schemes (`http://`, `file://`,
///   `javascript:`, `data:`, `ftp://`, etc.) and any URL containing userinfo (`@`) or control chars.
pub fn is_webview_navigation_allowed(
    url_str: &str,
    tier: PrivacyTier,
    allow_dev_localhost: bool,
) -> bool {
    if url_str.is_empty()
        || url_str.len() > 4096
        || url_str.bytes().any(|b| b <= 0x20 || b == 0x7F)
    {
        return false;
    }
    if url_str.eq_ignore_ascii_case("about:blank") {
        return true;
    }
    let Some((scheme_raw, rest)) = url_str.split_once("://") else {
        return false;
    };
    if scheme_raw.is_empty()
        || !scheme_raw
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'+' | b'-' | b'.'))
    {
        return false;
    }
    let scheme = scheme_raw.to_ascii_lowercase();
    let auth_end = rest.find(['/', '?', '#']).unwrap_or(rest.len());
    let authority = &rest[..auth_end];
    if authority.is_empty() || authority.contains('@') || authority.contains('\\') {
        return false;
    }

    let is_internal_origin = match scheme.as_str() {
        "tauri" => authority.eq_ignore_ascii_case("localhost"),
        "http" | "https" => {
            authority.eq_ignore_ascii_case("tauri.localhost")
                || (allow_dev_localhost
                    && scheme == "http"
                    && (authority.eq_ignore_ascii_case("localhost:5173")
                        || authority == "127.0.0.1:5173"))
        }
        _ => false,
    };
    if is_internal_origin {
        return true;
    }
    if tier == PrivacyTier::AirgappedLocalOnly {
        return false;
    }
    scheme == "https"
}

/// Whole-document sensitivity summary (including hidden, clipped, nested, off-page,
/// unresolved, and vector linked panels) evaluated BEFORE preview decode/render.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DocumentSensitivity {
    pub has_raster_node: bool,
    pub has_linked_panel_node: bool,
    pub has_unknown_media: bool,
    pub has_user_text_or_bound_values: bool,
}

impl DocumentSensitivity {
    pub const fn contains_redacted_visual_content(self) -> bool {
        self.has_raster_node
            || self.has_linked_panel_node
            || self.has_unknown_media
            || self.has_user_text_or_bound_values
    }
}

/// Enforce Ruling R-18 for `render_preview_png` and `simulate_cvd_preview`.
/// Must be called BEFORE decode, cache lookup, or renderer invocation AND re-checked before reply.
pub fn enforce_preview_privacy(
    server_tier: PrivacyTier,
    requested_tier: Option<PrivacyTier>,
    sensitivity: DocumentSensitivity,
    approved_isolated_local_inference: bool,
) -> Result<(), DesktopError> {
    let effective = match requested_tier {
        Some(req) => PrivacyTier::strictest(server_tier, req),
        None => server_tier,
    };

    if effective == PrivacyTier::OpenLocalDefault {
        return Ok(());
    }

    // Both `metrics_only_redaction` and `airgapped_local_only` enforce pixel/linked-panel redaction.
    if sensitivity.contains_redacted_visual_content() {
        if effective == PrivacyTier::AirgappedLocalOnly && approved_isolated_local_inference {
            // Even under air-gapped local inference, if metrics_only_redaction was explicitly requested,
            // metrics redaction remains in force.
            if requested_tier == Some(PrivacyTier::MetricsOnlyRedaction) {
                return Err(DesktopError::PrivacyPixelRedacted(
                    "Visual preview blocked under metrics_only_redaction".to_string(),
                ));
            }
            return Ok(());
        }
        return Err(DesktopError::PrivacyPixelRedacted(
            "Visual preview blocked: document contains raster, linked panel, unknown media, or sensitive user content"
                .to_string(),
        ));
    }

    if effective == PrivacyTier::AirgappedLocalOnly && !approved_isolated_local_inference {
        return Err(DesktopError::PrivacyAirgapBlocked(
            "Air-gapped mode permits visual output only for explicitly approved isolated local inference"
                .to_string(),
        ));
    }

    Ok(())
}

/// Enforce air-gapped network/update/cloud-CLI egress firewall (`Ruling R-18`).
pub fn enforce_egress_privacy(
    server_tier: PrivacyTier,
    target_is_loopback: bool,
    action_label: &str,
) -> Result<(), DesktopError> {
    if server_tier == PrivacyTier::AirgappedLocalOnly && !target_is_loopback {
        return Err(DesktopError::PrivacyAirgapBlocked(format!(
            "Non-loopback egress blocked under airgapped_local_only: {action_label}"
        )));
    }
    Ok(())
}

/// Metadata-only audit log entry (zero pixel bytes, zero user strings, zero absolute paths).
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PrivacyAuditRecord {
    pub timestamp_utc: String,
    pub tier: PrivacyTier,
    pub action: String,
    pub outcome: String,
}

/// Append a metadata-only record to owner-only `0600` `<runtime_dir>/privacy-audit.jsonl`.
/// Refuses symlinked parent directories or symlinked log files.
pub fn append_privacy_audit_log(
    runtime_dir: &Path,
    record: &PrivacyAuditRecord,
) -> Result<(), DesktopError> {
    if let Ok(meta) = fs::symlink_metadata(runtime_dir) {
        if meta.file_type().is_symlink() {
            return Err(DesktopError::Forbidden(
                "Refusing symlinked runtime directory for audit log".to_string(),
            ));
        }
    }
    fs::create_dir_all(runtime_dir)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(runtime_dir, fs::Permissions::from_mode(0o700))?;
    }

    let log_path = runtime_dir.join("privacy-audit.jsonl");
    if let Ok(meta) = fs::symlink_metadata(&log_path) {
        if meta.file_type().is_symlink() {
            return Err(DesktopError::Forbidden(
                "Refusing symlinked privacy-audit.jsonl".to_string(),
            ));
        }
    }

    let mut opts = OpenOptions::new();
    opts.create(true).append(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        opts.mode(0o600);
    }
    let mut file = opts.open(&log_path)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&log_path, fs::Permissions::from_mode(0o600))?;
    }
    let line = serde_json::to_string(record)?;
    writeln!(file, "{line}")?;
    file.sync_all()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn parses_privacy_tier_fail_closed() {
        assert_eq!(
            PrivacyTier::parse_fail_closed(None),
            PrivacyTier::OpenLocalDefault
        );
        assert_eq!(
            PrivacyTier::parse_fail_closed(Some("  ")),
            PrivacyTier::OpenLocalDefault
        );
        assert_eq!(
            PrivacyTier::parse_fail_closed(Some("metrics_only_redaction")),
            PrivacyTier::MetricsOnlyRedaction
        );
        assert_eq!(
            PrivacyTier::parse_fail_closed(Some("airgapped_local_only")),
            PrivacyTier::AirgappedLocalOnly
        );
        // Malformed config must fail CLOSED to at least MetricsOnlyRedaction.
        assert_eq!(
            PrivacyTier::parse_fail_closed(Some("bogus_mode")),
            PrivacyTier::MetricsOnlyRedaction
        );
    }

    #[test]
    fn metrics_only_redaction_blocks_raster_and_linked_panels_with_exact_code() {
        let linked_only = DocumentSensitivity {
            has_linked_panel_node: true,
            ..Default::default()
        };
        let err = enforce_preview_privacy(
            PrivacyTier::MetricsOnlyRedaction,
            Some(PrivacyTier::OpenLocalDefault), // caller tries to relax -> ignored!
            linked_only,
            false,
        )
        .unwrap_err();
        assert_eq!(err.code(), "PRIVACY_PIXEL_REDACTED");

        let raster_only = DocumentSensitivity {
            has_raster_node: true,
            ..Default::default()
        };
        let err = enforce_preview_privacy(
            PrivacyTier::OpenLocalDefault,
            Some(PrivacyTier::MetricsOnlyRedaction), // caller escalates -> enforced!
            raster_only,
            false,
        )
        .unwrap_err();
        assert_eq!(err.code(), "PRIVACY_PIXEL_REDACTED");

        // Pure public schematic with no raster/linked/user text passes metrics_only_redaction.
        assert!(enforce_preview_privacy(
            PrivacyTier::MetricsOnlyRedaction,
            None,
            DocumentSensitivity::default(),
            false
        )
        .is_ok());
    }

    #[test]
    fn airgapped_blocks_non_loopback_egress() {
        let err = enforce_egress_privacy(
            PrivacyTier::AirgappedLocalOnly,
            false,
            "update_check",
        )
        .unwrap_err();
        assert_eq!(err.code(), "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");

        assert!(enforce_egress_privacy(
            PrivacyTier::AirgappedLocalOnly,
            true,
            "biosuite_loopback"
        )
        .is_ok());
    }

    #[test]
    fn audit_log_uses_0600_and_refuses_symlinks() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join("figsmith");
        let rec = PrivacyAuditRecord {
            timestamp_utc: "2026-12-20T00:00:00Z".to_string(),
            tier: PrivacyTier::MetricsOnlyRedaction,
            action: "render_preview_png".to_string(),
            outcome: "PRIVACY_PIXEL_REDACTED".to_string(),
        };
        append_privacy_audit_log(&runtime_dir, &rec).unwrap();

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let log_path = runtime_dir.join("privacy-audit.jsonl");
            let mode = fs::metadata(&log_path).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600);

            let symlink_dir = dir.path().join("symlinked");
            std::os::unix::fs::symlink(&runtime_dir, &symlink_dir).unwrap();
            let err = append_privacy_audit_log(&symlink_dir, &rec).unwrap_err();
            assert_eq!(err.code(), "FORBIDDEN");
        }
    }

    #[test]
    fn privacy_state_blocks_downgrade_below_env_floor() {
        let state = PrivacyState::with_floor(
            PrivacyTier::AirgappedLocalOnly,
            PrivacyTier::MetricsOnlyRedaction,
        );
        assert_eq!(state.get().unwrap(), PrivacyTier::AirgappedLocalOnly);
        // Downgrade to floor allowed
        assert_eq!(
            state.set(PrivacyTier::MetricsOnlyRedaction).unwrap(),
            PrivacyTier::MetricsOnlyRedaction
        );
        // Downgrade below floor forbidden
        let err = state.set(PrivacyTier::OpenLocalDefault).unwrap_err();
        assert_eq!(err.code(), "FORBIDDEN");
    }

    #[test]
    fn privacy_state_persists_atomically_0600_and_enforces_monotonic_env_floor_across_restarts() {
        let dir = tempdir().unwrap();
        let policy_path = dir.path().join("figsmith").join("privacy.json");

        // Fresh launch with OpenLocalDefault env floor starts at OpenLocalDefault.
        let s1 = PrivacyState::load_from_path(policy_path.clone(), PrivacyTier::OpenLocalDefault);
        assert_eq!(s1.get().unwrap(), PrivacyTier::OpenLocalDefault);
        assert_eq!(s1.status().unwrap().persisted, true);

        // User enables AirgappedLocalOnly -> atomically persisted with 0600 permissions.
        assert_eq!(
            s1.set(PrivacyTier::AirgappedLocalOnly).unwrap(),
            PrivacyTier::AirgappedLocalOnly
        );
        assert!(policy_path.is_file());
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&policy_path).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600);
        }

        // Simulated restart with OpenLocalDefault env floor MUST stay AirgappedLocalOnly (`FATAL-1`)!
        let s2 = PrivacyState::load_from_path(policy_path.clone(), PrivacyTier::OpenLocalDefault);
        assert_eq!(s2.get().unwrap(), PrivacyTier::AirgappedLocalOnly);

        // User explicitly relaxes to OpenLocalDefault (allowed when env floor is OpenLocalDefault).
        assert_eq!(
            s2.set(PrivacyTier::OpenLocalDefault).unwrap(),
            PrivacyTier::OpenLocalDefault
        );

        // Restart with MetricsOnlyRedaction env floor takes max(persisted=Open, floor=Metrics) = Metrics!
        let s3 =
            PrivacyState::load_from_path(policy_path.clone(), PrivacyTier::MetricsOnlyRedaction);
        assert_eq!(s3.get().unwrap(), PrivacyTier::MetricsOnlyRedaction);
        assert_eq!(s3.min_floor(), PrivacyTier::MetricsOnlyRedaction);
        let err = s3.set(PrivacyTier::OpenLocalDefault).unwrap_err();
        assert_eq!(err.code(), "FORBIDDEN");
        assert!(err.to_string().contains("metrics_only_redaction"));

        // Corrupt policy file MUST fail CLOSED to AirgappedLocalOnly.
        fs::write(&policy_path, b"{not valid json").unwrap();
        let s4 = PrivacyState::load_from_path(policy_path.clone(), PrivacyTier::OpenLocalDefault);
        assert_eq!(s4.get().unwrap(), PrivacyTier::AirgappedLocalOnly);

        // Symlinked policy file MUST fail CLOSED to AirgappedLocalOnly and refuse overwrite.
        #[cfg(unix)]
        {
            let real = dir.path().join("real-policy.json");
            fs::write(&real, br#"{"version":1,"tier":"open_local_default"}"#).unwrap();
            let sym = dir.path().join("sym-policy.json");
            std::os::unix::fs::symlink(&real, &sym).unwrap();
            let s5 = PrivacyState::load_from_path(sym.clone(), PrivacyTier::OpenLocalDefault);
            assert_eq!(s5.get().unwrap(), PrivacyTier::AirgappedLocalOnly);
            let err = s5.set(PrivacyTier::OpenLocalDefault).unwrap_err();
            assert_eq!(err.code(), "FORBIDDEN");
        }
    }

    #[test]
    fn webview_navigation_guard_blocks_external_under_airgap_and_non_https_always() {
        // Internal app origins allowed in all tiers
        for internal in [
            "tauri://localhost/index.html",
            "http://tauri.localhost/index.html",
            "https://tauri.localhost/index.html",
            "about:blank",
        ] {
            assert!(is_webview_navigation_allowed(
                internal,
                PrivacyTier::AirgappedLocalOnly,
                false
            ));
            assert!(is_webview_navigation_allowed(
                internal,
                PrivacyTier::OpenLocalDefault,
                false
            ));
        }

        // Dev server allowed ONLY when allow_dev_localhost=true
        assert!(is_webview_navigation_allowed(
            "http://localhost:5173/",
            PrivacyTier::AirgappedLocalOnly,
            true
        ));
        assert!(!is_webview_navigation_allowed(
            "http://localhost:5173/",
            PrivacyTier::AirgappedLocalOnly,
            false
        ));

        // Air-gapped blocks ALL external URLs (including https and lookalikes)
        for blocked in [
            "https://example.com/",
            "https://tauri.localhost.evil.com/",
            "https://github.com/jameshyojaelee/FigSmith",
            "http://127.0.0.1:8080/",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "data:text/html,<h1>x</h1>",
            "mailto:test@example.com",
        ] {
            assert!(
                !is_webview_navigation_allowed(blocked, PrivacyTier::AirgappedLocalOnly, false),
                "expected {blocked} blocked under AirgappedLocalOnly"
            );
        }

        // Non-airgap allows external https:// only, blocking http://, file://, javascript:, userinfo
        assert!(is_webview_navigation_allowed(
            "https://github.com/jameshyojaelee/FigSmith",
            PrivacyTier::OpenLocalDefault,
            false
        ));
        for always_blocked in [
            "http://example.com/",
            "file:///etc/passwd",
            "ftp://example.com/a",
            "javascript:alert(1)",
            "data:text/html,x",
            "https://user@example.com/",
            "https://example.com/\r\nX-Inject: 1",
        ] {
            assert!(
                !is_webview_navigation_allowed(always_blocked, PrivacyTier::OpenLocalDefault, false),
                "expected {always_blocked} blocked even under OpenLocalDefault"
            );
        }
    }
}
