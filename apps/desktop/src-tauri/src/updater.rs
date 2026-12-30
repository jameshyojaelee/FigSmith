//! Signed in-app auto-updater (`tauri-plugin-updater` + `tauri-plugin-process`),
//! strictly gated by FigSmith's 3-Tier Air-Gapped Privacy Shield (`Ruling R-18`).
//!
//! - Under `airgapped_local_only`: hard-blocks outbound update checks and downloads BEFORE
//!   opening any network connection and records an audit line to `privacy-audit.jsonl`.
//! - Otherwise checks the signed Ed25519 `latest.json` endpoint on GitHub Releases,
//!   streams download progress via `figsmith:update-progress`, verifies the cryptographic
//!   signature via `tauri-plugin-updater`, installs atomically, and restarts cleanly.

use crate::bridge::format_utc_rfc3339;
use crate::error::DesktopError;
use crate::privacy::{append_privacy_audit_log, PrivacyAuditRecord, PrivacyTier};
use serde::{Deserialize, Serialize};
use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::SystemTime;
use tauri::{AppHandle, Emitter};
use tauri_plugin_updater::{Update, UpdaterExt};

pub const UPDATE_PROGRESS_EVENT: &str = "figsmith:update-progress";
/// Ed25519-signed Tauri manifest via Open Science Infra edge proxy (with GitHub Releases fallback).
/// Sends only app version, OS target, and CPU architecture; strictly blocked in Air-Gapped mode.
pub const UPDATE_ENDPOINT_URL: &str =
    "https://openscienceinfra.com/api/updates/figsmith/latest.json?v={{current_version}}&os={{target}}&arch={{arch}}";
pub const UPDATE_FALLBACK_ENDPOINT_URL: &str =
    "https://github.com/jameshyojaelee/FigSmith/releases/latest/download/latest.json";

#[derive(Default)]
pub struct PendingUpdateState(pub Mutex<Option<Update>>);

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum UpdateCheckStatus {
    UpToDate,
    UpdateAvailable,
    BlockedAirgap,
    NoReleaseYet,
    Error,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct AppUpdateInfo {
    pub status: UpdateCheckStatus,
    pub current_version: String,
    pub latest_version: Option<String>,
    pub release_notes: Option<String>,
    pub pub_date: Option<String>,
    pub error: Option<String>,
    pub endpoint: String,
    pub signed_verification: bool,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct UpdateProgressPayload {
    pub phase: &'static str,
    pub downloaded_bytes: u64,
    pub total_bytes: Option<u64>,
}

fn log_update_audit(audit_dir: Option<&Path>, tier: PrivacyTier, action: &str, outcome: &str) {
    if let Some(dir) = audit_dir {
        let _ = append_privacy_audit_log(
            dir,
            &PrivacyAuditRecord {
                timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                tier,
                action: action.to_string(),
                outcome: outcome.to_string(),
            },
        );
    }
}

/// Pure policy guard evaluated BEFORE any outbound updater socket can open.
pub fn check_airgap_gate(
    tier: PrivacyTier,
    current_version: &str,
    audit_dir: Option<&Path>,
) -> Option<AppUpdateInfo> {
    if tier == PrivacyTier::AirgappedLocalOnly {
        log_update_audit(
            audit_dir,
            tier,
            "updater_check",
            "PRIVACY_AIRGAP_UPDATE_BLOCKED",
        );
        return Some(AppUpdateInfo {
            status: UpdateCheckStatus::BlockedAirgap,
            current_version: current_version.to_string(),
            latest_version: None,
            release_notes: None,
            pub_date: None,
            error: Some(
                "Update checks are disabled in Air-Gapped Local-Only mode (Privacy Shield R-18)."
                    .to_string(),
            ),
            endpoint: UPDATE_ENDPOINT_URL.to_string(),
            signed_verification: true,
        });
    }
    None
}

/// Classify upstream updater fetch errors cleanly (distinguishing an unpublished 404 release
/// from transient network errors).
pub fn classify_updater_error(err_msg: &str, current_version: &str) -> AppUpdateInfo {
    let lower = err_msg.to_ascii_lowercase();
    let is_unreleased = lower.contains("404")
        || lower.contains("not found")
        || lower.contains("could not fetch a valid release json");
    if is_unreleased {
        AppUpdateInfo {
            status: UpdateCheckStatus::NoReleaseYet,
            current_version: current_version.to_string(),
            latest_version: None,
            release_notes: None,
            pub_date: None,
            error: Some(
                "No signed GitHub Release manifest (`latest.json`) is published yet for this repository."
                    .to_string(),
            ),
            endpoint: UPDATE_ENDPOINT_URL.to_string(),
            signed_verification: true,
        }
    } else {
        AppUpdateInfo {
            status: UpdateCheckStatus::Error,
            current_version: current_version.to_string(),
            latest_version: None,
            release_notes: None,
            pub_date: None,
            error: Some(err_msg.to_string()),
            endpoint: UPDATE_ENDPOINT_URL.to_string(),
            signed_verification: true,
        }
    }
}

pub async fn check_for_update(
    app: &AppHandle,
    pending_state: &PendingUpdateState,
    tier: PrivacyTier,
    audit_dir: Option<&Path>,
) -> AppUpdateInfo {
    let current_version = app.package_info().version.to_string();

    if let Some(blocked) = check_airgap_gate(tier, &current_version, audit_dir) {
        return blocked;
    }

    let updater = match app.updater() {
        Ok(u) => u,
        Err(e) => return classify_updater_error(&e.to_string(), &current_version),
    };

    match updater.check().await {
        Ok(Some(update)) => {
            let info = AppUpdateInfo {
                status: UpdateCheckStatus::UpdateAvailable,
                current_version: update.current_version.clone(),
                latest_version: Some(update.version.clone()),
                release_notes: update.body.clone(),
                pub_date: update.date.map(|d| d.to_string()),
                error: None,
                endpoint: UPDATE_ENDPOINT_URL.to_string(),
                signed_verification: true,
            };
            if let Ok(mut slot) = pending_state.0.lock() {
                *slot = Some(update);
            }
            log_update_audit(audit_dir, tier, "updater_check", "update_available");
            info
        }
        Ok(None) => {
            if let Ok(mut slot) = pending_state.0.lock() {
                *slot = None;
            }
            log_update_audit(audit_dir, tier, "updater_check", "up_to_date");
            AppUpdateInfo {
                status: UpdateCheckStatus::UpToDate,
                current_version,
                latest_version: None,
                release_notes: None,
                pub_date: None,
                error: None,
                endpoint: UPDATE_ENDPOINT_URL.to_string(),
                signed_verification: true,
            }
        }
        Err(e) => {
            log_update_audit(audit_dir, tier, "updater_check", "check_error");
            classify_updater_error(&e.to_string(), &current_version)
        }
    }
}

pub async fn download_and_install_update(
    app: &AppHandle,
    pending_state: &PendingUpdateState,
    tier: PrivacyTier,
    audit_dir: Option<&Path>,
) -> Result<(), DesktopError> {
    if tier == PrivacyTier::AirgappedLocalOnly {
        log_update_audit(
            audit_dir,
            tier,
            "updater_install",
            "PRIVACY_AIRGAP_UPDATE_BLOCKED",
        );
        return Err(DesktopError::PrivacyAirgapBlocked(
            "Update installation is blocked in Air-Gapped Local-Only mode.".to_string(),
        ));
    }

    let cached = pending_state.0.lock().ok().and_then(|mut g| g.take());
    let update = match cached {
        Some(u) => u,
        None => {
            let updater = app
                .updater()
                .map_err(|e| DesktopError::ToolError(format!("Updater unavailable: {e}")))?;
            updater
                .check()
                .await
                .map_err(|e| DesktopError::ToolError(format!("Update check failed: {e}")))?
                .ok_or_else(|| {
                    DesktopError::BadRequest("No pending update available to install.".to_string())
                })?
        }
    };

    let _ = app.emit(
        UPDATE_PROGRESS_EVENT,
        UpdateProgressPayload {
            phase: "started",
            downloaded_bytes: 0,
            total_bytes: None,
        },
    );

    let downloaded = AtomicU64::new(0);
    let app_for_chunk = app.clone();
    let app_for_finish = app.clone();

    update
        .download_and_install(
            move |chunk_len, content_len| {
                let total_so_far =
                    downloaded.fetch_add(chunk_len as u64, Ordering::Relaxed) + chunk_len as u64;
                let _ = app_for_chunk.emit(
                    UPDATE_PROGRESS_EVENT,
                    UpdateProgressPayload {
                        phase: "progress",
                        downloaded_bytes: total_so_far,
                        total_bytes: content_len,
                    },
                );
            },
            move || {
                let _ = app_for_finish.emit(
                    UPDATE_PROGRESS_EVENT,
                    UpdateProgressPayload {
                        phase: "finished",
                        downloaded_bytes: 0,
                        total_bytes: None,
                    },
                );
            },
        )
        .await
        .map_err(|e| {
            log_update_audit(audit_dir, tier, "updater_install", "install_failed");
            DesktopError::ToolError(format!("Signed update installation failed: {e}"))
        })?;

    log_update_audit(audit_dir, tier, "updater_install", "installed_restarting");
    app.restart();
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    use tempfile::tempdir;

    #[test]
    fn airgapped_mode_blocks_update_check_and_logs_audit() {
        let dir = tempdir().unwrap();
        let audit_dir = dir.path().join(".figsmith");
        let blocked = check_airgap_gate(
            PrivacyTier::AirgappedLocalOnly,
            "0.1.0",
            Some(&audit_dir),
        )
        .expect("airgap must block updates");
        assert_eq!(blocked.status, UpdateCheckStatus::BlockedAirgap);
        assert!(blocked.signed_verification);
        let log = fs::read_to_string(audit_dir.join("privacy-audit.jsonl")).unwrap();
        assert!(log.contains("PRIVACY_AIRGAP_UPDATE_BLOCKED"));

        assert!(check_airgap_gate(PrivacyTier::OpenLocalDefault, "0.1.0", None).is_none());
        assert!(check_airgap_gate(PrivacyTier::MetricsOnlyRedaction, "0.1.0", None).is_none());
    }

    #[test]
    fn classifies_404_manifest_distinct_from_generic_network_error() {
        let not_pub = classify_updater_error("HTTP status 404 Not Found", "0.1.0");
        assert_eq!(not_pub.status, UpdateCheckStatus::NoReleaseYet);

        let net_err = classify_updater_error("dns lookup timed out", "0.1.0");
        assert_eq!(net_err.status, UpdateCheckStatus::Error);
        assert!(net_err.error.unwrap().contains("dns"));
    }

    #[test]
    fn tauri_conf_contains_valid_ed25519_updater_pubkey_and_github_endpoint() {
        let conf_path = Path::new(env!("CARGO_MANIFEST_DIR")).join("tauri.conf.json");
        let raw = fs::read_to_string(conf_path).unwrap();
        let parsed: serde_json::Value = serde_json::from_str(&raw).unwrap();
        let updater = &parsed["plugins"]["updater"];
        let pubkey = updater["pubkey"].as_str().expect("pubkey string");
        assert!(pubkey.len() > 60, "expected base64 minisign public key");
        let endpoints = updater["endpoints"].as_array().expect("endpoints array");
        assert_eq!(
            endpoints.len(),
            2,
            "expected OSI edge proxy primary + GitHub Releases fallback endpoints"
        );
        assert_eq!(endpoints[0].as_str().unwrap(), UPDATE_ENDPOINT_URL);
        assert_eq!(endpoints[1].as_str().unwrap(), UPDATE_FALLBACK_ENDPOINT_URL);
        assert!(
            endpoints[0]
                .as_str()
                .unwrap()
                .starts_with("https://openscienceinfra.com/api/updates/figsmith/latest.json?"),
            "primary updater endpoint must use OSI signed manifest proxy"
        );
        assert!(
            endpoints[1]
                .as_str()
                .unwrap()
                .starts_with("https://github.com/jameshyojaelee/FigSmith/releases/latest/download/"),
            "fallback updater endpoint must point to GitHub Releases"
        );
    }
}
