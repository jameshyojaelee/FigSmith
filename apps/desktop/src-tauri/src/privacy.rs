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
use std::io::Write;
use std::path::Path;
use std::sync::{Arc, RwLock};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PrivacyTier {
    OpenLocalDefault,
    MetricsOnlyRedaction,
    AirgappedLocalOnly,
}

impl PrivacyTier {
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

/// Authoritative server-side Privacy Shield policy managed in Tauri `State`.
///
/// Stores an immutable `min_floor` (from `FIGSMITH_PRIVACY_TIER` / `FIGSMITH_PRIVACY_MODE`)
/// so runtime IPC calls can escalate privacy protection but can NEVER downgrade below an
/// environment-enforced floor (`SEC-04`).
#[derive(Debug, Clone)]
pub struct PrivacyState {
    tier: Arc<RwLock<PrivacyTier>>,
    min_floor: PrivacyTier,
}

impl Default for PrivacyState {
    fn default() -> Self {
        let initial = PrivacyTier::from_env_fail_closed();
        Self::with_floor(initial, initial)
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
        }
    }

    pub const fn min_floor(&self) -> PrivacyTier {
        self.min_floor
    }

    pub fn get(&self) -> Result<PrivacyTier, DesktopError> {
        self.tier
            .read()
            .map(|guard| *guard)
            .map_err(|_| DesktopError::ToolError("PrivacyState lock poisoned".to_string()))
    }

    pub fn set(&self, tier: PrivacyTier) -> Result<PrivacyTier, DesktopError> {
        if tier.strictness_rank() < self.min_floor.strictness_rank() {
            return Err(DesktopError::Forbidden(format!(
                "Cannot downgrade privacy tier below environment-enforced floor ({:?})",
                self.min_floor
            )));
        }
        let mut guard = self
            .tier
            .write()
            .map_err(|_| DesktopError::ToolError("PrivacyState lock poisoned".to_string()))?;
        *guard = tier;
        Ok(tier)
    }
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
}
