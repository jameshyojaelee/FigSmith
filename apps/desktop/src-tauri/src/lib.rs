//! Tauri v2 macOS-first + all-OS desktop runtime shell for FigSmith (`org.figsmith.desktop`, `:47861`).
//!
//! Enforces Rulings R-06, R-08, R-09, R-10, R-11, R-13, and R-18:
//! - Single-port multiplexed loopback bridge on `127.0.0.1:47861` (`/ws`, `/mcp`, `/api/biosuite/*`).
//! - Unsigned-safe V1.0 macOS bundle (zero `.appex` plugins), unified overlay titlebar, native 9-menu bar.
//! - `macos-promotion-120hz` feature runtime-gated to `majorVersion < 26` (zero private selectors on Tahoe+).
//! - Lazy `NSPasteboardItemDataProvider` vector clipboard (macOS), dual-format SVG without EMF (Windows),
//!   and `0700` `$XDG_RUNTIME_DIR/figsmith-clip/` (Linux, never `/tmp`).
//! - 3-Tier Air-Gapped Privacy Shield with `PRIVACY_PIXEL_REDACTED`.

pub mod bridge;
pub mod clipboard;
pub mod copilot;
pub mod error;
pub mod fonts;
pub mod interop_handoff;
pub mod local_agent;
pub mod macos;
pub mod menu;
pub mod motion_export;
pub mod privacy;
pub mod protocol;
pub mod updater;
pub mod windows;

pub use figsmith_cli;
pub use figsmith_core;
pub use figsmith_export;

use crate::bridge::{
    default_figsmith_dir, discover_all_biosuite_peers, format_utc_rfc3339, start_loopback_bridge,
    DesktopRuntimeHandle, DesktopRuntimeInfo, McpDocSyncEvent, ScopedAnimateToken,
    ScopedBuildToken, ShadowProposalBranch, VerifiedBioSuitePeer, DEFAULT_BRIDGE_PORT,
};
use crate::clipboard::{
    ClipboardCopyMode, ClipboardSelectionPayload, ClipboardWriteReport, DesktopClipboardManager,
};
use crate::copilot::{
    default_cli_search_dirs, detect_providers_with_auth_in_dirs, is_animate_mode,
    locate_figure_harness_skill, run_copilot_prompt_with_local_agent, run_copilot_sign_in,
    CopilotAuthEvent, CopilotPromptRequest, CopilotPromptResponse, CopilotProvider,
    CopilotProvidersReport, CopilotRunRegistry, CopilotSignInResult, CopilotStreamEvent,
    LocalAgentLaunchContext, McpLaunchAuth,
};
use crate::error::DesktopError;
use crate::macos::{
    current_macos_version, evaluate_promotion_120hz_policy, MacOsVersion, ProMotionHookDisposition,
};
use crate::menu::{build_app_menu, dispatch_menu_event};
use crate::motion_export::{atomic_write_companion_attribution, MotionExportState};
use crate::privacy::{
    append_privacy_audit_log, is_webview_navigation_allowed, DocumentSensitivity,
    PrivacyAuditRecord, PrivacyPolicyStatus, PrivacyState, PrivacyTier,
};
use crate::protocol::{handle_figasset_request, AssetProtocolStore, FIGASSET_SCHEME};
use crate::updater::{
    check_for_update, download_and_install_update, AppUpdateInfo, PendingUpdateState,
};
#[cfg(any(target_os = "macos", target_os = "ios"))]
use crate::windows::handle_opened_file_paths;
use crate::windows::{
    spawn_new_document_window, FigSmithFileFormat, OpenWindowRecord, WindowRegistry,
};
use base64::Engine as _;
use serde::Serialize;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::{SystemTime, UNIX_EPOCH};
use tauri::{Emitter, Manager, RunEvent, State};

/// Desktop application identifier.
pub const APP_IDENTIFIER: &str = "org.figsmith.desktop";

/// Default desktop multiplexed loopback port (`Ruling R-06`).
pub const LOOPBACK_PORT: u16 = figsmith_core::LOOPBACK_PORT;

#[derive(Default)]
pub struct LastExportDir(Mutex<Option<PathBuf>>);

impl LastExportDir {
    pub fn get(&self) -> Option<PathBuf> {
        self.0
            .lock()
            .ok()
            .and_then(|g| g.clone())
            .filter(|p| p.is_dir())
    }

    pub fn set(&self, dir: PathBuf) {
        if let Ok(mut g) = self.0.lock() {
            *g = Some(dir);
        }
    }
}

pub struct ManagedRuntimeBridge(Mutex<Option<DesktopRuntimeHandle>>);

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlatformCapabilities {
    pub os: &'static str,
    pub macos_version: MacOsVersion,
    pub promotion_policy: ProMotionHookDisposition,
    pub titlebar_inset_px: u16,
    pub bundled_fonts: [&'static str; 2],
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SyncedDocAck {
    pub document_id: String,
    pub rev: u32,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SaveExportResponse {
    pub path: String,
    pub byte_len: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attribution_path: Option<String>,
}

pub mod commands {
    use super::*;

    #[tauri::command]
    pub fn get_desktop_runtime_info(runtime: State<'_, DesktopRuntimeInfo>) -> DesktopRuntimeInfo {
        runtime.inner().clone()
    }

    #[tauri::command]
    pub fn get_platform_capabilities() -> PlatformCapabilities {
        PlatformCapabilities {
            os: std::env::consts::OS,
            macos_version: current_macos_version(),
            promotion_policy: evaluate_promotion_120hz_policy(),
            titlebar_inset_px: if cfg!(target_os = "macos") { 78 } else { 0 },
            bundled_fonts: figsmith_export::BUNDLED_FONT_FAMILIES,
        }
    }

    #[tauri::command]
    pub fn get_privacy_tier(privacy: State<'_, PrivacyState>) -> Result<PrivacyTier, DesktopError> {
        privacy.get()
    }

    #[tauri::command]
    pub fn get_privacy_policy_status(
        privacy: State<'_, PrivacyState>,
    ) -> Result<PrivacyPolicyStatus, DesktopError> {
        privacy.status()
    }

    #[tauri::command]
    pub fn set_privacy_tier(
        privacy: State<'_, PrivacyState>,
        bridge: State<'_, ManagedRuntimeBridge>,
        tier: PrivacyTier,
    ) -> Result<PrivacyTier, DesktopError> {
        let updated = privacy.set(tier)?;
        if let Ok(dir) = default_figsmith_dir() {
            let _ = append_privacy_audit_log(
                &dir,
                &PrivacyAuditRecord {
                    timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                    tier: updated,
                    action: "set_privacy_tier".to_string(),
                    outcome: "updated".to_string(),
                },
            );
        }
        if let Ok(guard) = bridge.0.lock() {
            if let Some(handle) = guard.as_ref() {
                let _ = handle.update_runtime_privacy_mode(updated);
            }
        }
        Ok(updated)
    }

    #[tauri::command]
    pub fn update_document_sensitivity(
        bridge: State<'_, ManagedRuntimeBridge>,
        sensitivity: DocumentSensitivity,
    ) -> Result<(), DesktopError> {
        if let Ok(guard) = bridge.0.lock() {
            if let Some(handle) = guard.as_ref() {
                handle.set_document_sensitivity(sensitivity);
            }
        }
        Ok(())
    }

    #[tauri::command]
    pub fn copy_selection_to_clipboard(
        clipboard: State<'_, DesktopClipboardManager>,
        mode: ClipboardCopyMode,
        payload: ClipboardSelectionPayload,
    ) -> Result<ClipboardWriteReport, DesktopError> {
        clipboard.copy_selection(mode, payload)
    }

    #[tauri::command]
    pub fn copy_as_editable_svg(
        clipboard: State<'_, DesktopClipboardManager>,
        payload: ClipboardSelectionPayload,
    ) -> Result<ClipboardWriteReport, DesktopError> {
        clipboard.copy_selection(ClipboardCopyMode::EditableSvg, payload)
    }

    #[tauri::command]
    pub fn copy_as_png_300dpi(
        clipboard: State<'_, DesktopClipboardManager>,
        payload: ClipboardSelectionPayload,
    ) -> Result<ClipboardWriteReport, DesktopError> {
        clipboard.copy_selection(ClipboardCopyMode::Png300Dpi, payload)
    }

    #[tauri::command]
    pub fn open_document_window(
        app: tauri::AppHandle,
        path: Option<String>,
    ) -> Result<String, DesktopError> {
        let p = path.map(PathBuf::from);
        spawn_new_document_window(&app, p.as_deref())
    }

    #[tauri::command]
    pub fn list_open_windows(registry: State<'_, WindowRegistry>) -> Vec<OpenWindowRecord> {
        registry.list_windows()
    }

    #[tauri::command]
    pub fn mark_document_dirty(
        registry: State<'_, WindowRegistry>,
        window_label: String,
        dirty: bool,
    ) -> bool {
        registry.set_dirty(&window_label, dirty)
    }

    #[tauri::command]
    pub fn discover_biosuite_peers() -> Vec<VerifiedBioSuitePeer> {
        discover_all_biosuite_peers()
    }

    #[tauri::command]
    pub async fn copilot_detect_providers(
        privacy: State<'_, PrivacyState>,
        runtime: State<'_, DesktopRuntimeInfo>,
    ) -> Result<CopilotProvidersReport, DesktopError> {
        let tier = privacy.get()?;
        let mcp_url = runtime.mcp_http_url.clone();
        tauri::async_runtime::spawn_blocking(move || {
            let dirs = default_cli_search_dirs();
            let skill = locate_figure_harness_skill();
            detect_providers_with_auth_in_dirs(tier, &mcp_url, skill.as_deref(), &dirs)
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Provider detect worker failed: {e}")))
    }

    #[tauri::command]
    pub fn copilot_cancel_prompt(
        runs: State<'_, Arc<CopilotRunRegistry>>,
        request_id: String,
    ) -> bool {
        runs.cancel_run(&request_id)
    }

    #[tauri::command]
    pub async fn copilot_sign_in(
        window: tauri::WebviewWindow,
        privacy: State<'_, PrivacyState>,
        runs: State<'_, Arc<CopilotRunRegistry>>,
        provider: String,
    ) -> Result<CopilotSignInResult, DesktopError> {
        use tauri::Emitter as _;
        let server_tier = privacy.get()?;
        let parsed = CopilotProvider::parse(&provider)?;
        let audit_dir = default_figsmith_dir().ok();
        let (cancel_flag, _cancel_guard) = runs.inner().register_auth(parsed);
        let auth_window = window.clone();
        let on_event: Arc<dyn Fn(CopilotAuthEvent) + Send + Sync> = Arc::new(move |ev| {
            let _ = auth_window.emit("figsmith:copilot-auth", ev);
        });
        tauri::async_runtime::spawn_blocking(move || {
            let dirs = default_cli_search_dirs();
            run_copilot_sign_in(
                &provider,
                server_tier,
                audit_dir.as_deref(),
                &dirs,
                Some(cancel_flag),
                Some(on_event),
            )
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Sign-in worker failed: {e}")))?
    }

    #[tauri::command]
    pub fn copilot_cancel_sign_in(
        runs: State<'_, Arc<CopilotRunRegistry>>,
        provider: String,
    ) -> Result<bool, DesktopError> {
        let parsed = CopilotProvider::parse(&provider)?;
        Ok(runs.cancel_auth(parsed))
    }

    #[tauri::command]
    pub fn sync_active_document(
        bridge: State<'_, ManagedRuntimeBridge>,
        doc_json: String,
        rev: u32,
    ) -> Result<SyncedDocAck, DesktopError> {
        let guard = bridge
            .0
            .lock()
            .map_err(|_| DesktopError::ToolError("Runtime bridge lock poisoned".to_string()))?;
        let handle = guard
            .as_ref()
            .ok_or_else(|| DesktopError::ToolError("Runtime bridge not active".to_string()))?;
        let (document_id, rev) = handle.sync_document_from_ui(&doc_json, rev)?;
        Ok(SyncedDocAck { document_id, rev })
    }

    #[tauri::command]
    pub fn begin_shadow_proposal(
        bridge: State<'_, ManagedRuntimeBridge>,
        document_id: String,
    ) -> Result<ShadowProposalBranch, DesktopError> {
        let guard = bridge
            .0
            .lock()
            .map_err(|_| DesktopError::ToolError("Runtime bridge lock poisoned".to_string()))?;
        let handle = guard
            .as_ref()
            .ok_or_else(|| DesktopError::ToolError("Runtime bridge not active".to_string()))?;
        handle.begin_shadow_proposal(&document_id)
    }

    #[tauri::command]
    pub fn accept_shadow_proposal(
        bridge: State<'_, ManagedRuntimeBridge>,
        proposal_id: String,
    ) -> Result<bool, DesktopError> {
        let guard = bridge
            .0
            .lock()
            .map_err(|_| DesktopError::ToolError("Runtime bridge lock poisoned".to_string()))?;
        let handle = guard
            .as_ref()
            .ok_or_else(|| DesktopError::ToolError("Runtime bridge not active".to_string()))?;
        Ok(handle.accept_shadow_proposal(&proposal_id))
    }

    #[tauri::command]
    pub fn discard_shadow_proposal(
        bridge: State<'_, ManagedRuntimeBridge>,
        proposal_id: String,
        expected_rev: Option<u64>,
    ) -> Result<Option<McpDocSyncEvent>, DesktopError> {
        let guard = bridge
            .0
            .lock()
            .map_err(|_| DesktopError::ToolError("Runtime bridge lock poisoned".to_string()))?;
        let handle = guard
            .as_ref()
            .ok_or_else(|| DesktopError::ToolError("Runtime bridge not active".to_string()))?;
        handle.discard_shadow_proposal(&proposal_id, expected_rev)
    }

    #[tauri::command]
    pub async fn copilot_run_prompt(
        window: tauri::WebviewWindow,
        privacy: State<'_, PrivacyState>,
        runtime: State<'_, DesktopRuntimeInfo>,
        bridge: State<'_, ManagedRuntimeBridge>,
        runs: State<'_, Arc<CopilotRunRegistry>>,
        request: CopilotPromptRequest,
        request_id: Option<String>,
    ) -> Result<CopilotPromptResponse, DesktopError> {
        use tauri::Emitter as _;
        let req_id_for_run = request_id
            .clone()
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(crate::copilot::unique_copilot_request_id);
        // Register at the very top so an early `copilot_cancel_prompt` is never missed.
        let (run_handle, _cancel_guard) = runs.inner().register_run(&req_id_for_run);

        let server_tier = privacy.get()?;
        let effective_tier =
            PrivacyTier::strictest(server_tier, request.privacy_tier.unwrap_or(server_tier));
        let animate_mode = is_animate_mode(request.mode.as_deref())?;
        let mcp_url = runtime.mcp_http_url.clone();
        let audit_dir = default_figsmith_dir().ok();

        #[allow(dead_code)]
        enum ScopedCopilotTokenGuard {
            Animate(ScopedAnimateToken),
            Build(ScopedBuildToken),
        }

        let is_dry_run = request.dry_run;
        let (
            bearer_token,
            extra_scrub_secrets,
            before_revs,
            scoped_token_guard,
            pre_motion_snap,
            local_executor,
        ) = {
            let guard = bridge.0.lock().map_err(|_| {
                DesktopError::ToolError("Runtime bridge lock poisoned".to_string())
            })?;
            if let Some(handle) = guard.as_ref() {
                let handoff = handle.handoff_token().to_string();
                let mut synced_doc_id: Option<String> = None;
                // Skip mutating Harness on dry_run (`L2`, `#48 #8`).
                if !is_dry_run {
                    if let Some(doc_json) = request.active_doc_json.as_deref() {
                        let sync_res = handle.sync_document_from_ui(
                            doc_json,
                            request.active_doc_rev.unwrap_or(0),
                        );
                        if animate_mode {
                            let (doc_id, _) = sync_res?;
                            synced_doc_id = Some(doc_id);
                        } else if let Ok((doc_id, _)) = sync_res {
                            synced_doc_id = Some(doc_id);
                        }
                    } else if animate_mode {
                        return Err(DesktopError::BadRequest(
                            "Animate mode requires an open document snapshot".to_string(),
                        ));
                    }
                }
                let pre_snap = if animate_mode && !is_dry_run {
                    synced_doc_id.as_deref().and_then(|id| {
                        handle
                            .snapshot_doc(id)
                            .map(|(doc, _)| (id.to_string(), doc.motion))
                    })
                } else {
                    None
                };
                // R13 MAJOR-2: ALWAYS mint a separate scoped, drop-revoked MCP-only token for both
                // Animate mode AND Build mode; NEVER hand the master BioSuite `handoff_token` to
                // untrusted LLM tool loops!
                let (tok, scope_guard) = if is_dry_run {
                    (None, None)
                } else if animate_mode {
                    let scoped = handle.register_animate_scope(synced_doc_id.clone())?;
                    let tok_str = scoped.token().to_string();
                    (Some(tok_str), Some(ScopedCopilotTokenGuard::Animate(scoped)))
                } else {
                    let scoped = handle.register_build_scope(synced_doc_id.clone())?;
                    let tok_str = scoped.token().to_string();
                    (Some(tok_str), Some(ScopedCopilotTokenGuard::Build(scoped)))
                };
                let revs = if is_dry_run {
                    std::collections::HashMap::new()
                } else {
                    handle.snapshot_doc_revs()
                };
                let exec: Option<Arc<dyn crate::local_agent::LocalToolExecutor + Send + Sync>> =
                    if is_dry_run {
                        None
                    } else {
                        Some(Arc::new(handle.local_tool_executor(
                            synced_doc_id.clone(),
                            animate_mode,
                            effective_tier,
                        )))
                    };
                (tok, vec![handoff], revs, scope_guard, pre_snap, exec)
            } else if animate_mode {
                return Err(DesktopError::ToolError(
                    "Runtime bridge not active for animate mode".to_string(),
                ));
            } else {
                (
                    None,
                    Vec::new(),
                    std::collections::HashMap::new(),
                    None,
                    None,
                    None,
                )
            }
        };

        let mcp_auth = McpLaunchAuth {
            bearer_token,
            runtime_dir: audit_dir.clone(),
            extra_scrub_secrets,
        };
        let local_agent_ctx = Some(LocalAgentLaunchContext {
            executor: local_executor,
            ollama_endpoint_override: None,
            mlx_endpoint_override: None,
        });

        let stream_window = window.clone();
        let on_stream_event: Arc<dyn Fn(CopilotStreamEvent) + Send + Sync> = Arc::new(move |ev| {
            let _ = stream_window.emit("figsmith:copilot-stream", ev);
        });

        let mut resp = tauri::async_runtime::spawn_blocking(move || {
            let dirs = default_cli_search_dirs();
            let skill = locate_figure_harness_skill();
            run_copilot_prompt_with_local_agent(
                &request,
                server_tier,
                &mcp_url,
                skill.as_deref(),
                audit_dir.as_deref(),
                &dirs,
                &mcp_auth,
                Some(req_id_for_run.as_str()),
                Some(run_handle),
                true,
                local_agent_ctx,
                Some(on_stream_event),
            )
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Copilot runner worker failed: {e}")))??;

        // Revoke per-run scoped bearer token (Animate or Build) and wait for any in-flight scoped
        // `/mcp` dispatch to finish BEFORE evaluating rollback (`#53 #7`, `R13 MAJOR-2`).
        drop(scoped_token_guard);

        if !is_dry_run {
            if let Ok(guard) = bridge.0.lock() {
                if let Some(handle) = guard.as_ref() {
                    // Roll back ONLY `doc.motion` when it actually changed AND the run failed,
                    // was cancelled, or produced invalid motion, incrementing `rev` monotonically.
                    let mut needs_rollback = false;
                    let mut rolled_back = false;
                    if let Some((doc_id, pre_motion)) = pre_motion_snap {
                        let run_failed =
                            resp.cancelled || resp.timed_out || resp.exit_code != Some(0);
                        let (motion_changed, motion_invalid) = handle
                            .snapshot_doc(&doc_id)
                            .map(|(cur_doc, _)| {
                                let changed = cur_doc.motion != pre_motion;
                                let invalid = changed
                                    && !figsmith_core::motion::validate_motion(&cur_doc).valid;
                                (changed, invalid)
                            })
                            .unwrap_or((false, false));
                        if motion_changed && (run_failed || motion_invalid) {
                            needs_rollback = true;
                            rolled_back = handle.restore_motion_snapshot(
                                &doc_id,
                                pre_motion,
                                "copilot_animate_rollback",
                            );
                            if rolled_back {
                                let reason = if resp.cancelled {
                                    "Copilot Animate run was cancelled; rolled back partial motion changes."
                                } else if motion_invalid {
                                    "Generated animation failed motion validation; rolled back motion changes."
                                } else {
                                    "Copilot Animate run did not complete cleanly; rolled back partial motion changes."
                                };
                                if !resp.stderr.is_empty() && !resp.stderr.ends_with('\n') {
                                    resp.stderr.push('\n');
                                }
                                resp.stderr.push_str(reason);
                                if motion_invalid && resp.exit_code == Some(0) {
                                    resp.exit_code = Some(4);
                                }
                            } else {
                                if !resp.stderr.is_empty() && !resp.stderr.ends_with('\n') {
                                    resp.stderr.push('\n');
                                }
                                resp.stderr.push_str(
                                    "WARNING: Copilot Animate rollback failed — unable to restore pre-run motion snapshot; document may retain partial or invalid motion changes.",
                                );
                                if resp.exit_code.is_none() || resp.exit_code == Some(0) {
                                    resp.exit_code = Some(5);
                                }
                            }
                        }
                    }
                    if !needs_rollback && !rolled_back {
                        resp.modified_docs = handle.collect_modified_docs_since(&before_revs);
                    }
                }
            }
        }
        Ok(resp)
    }

    #[tauri::command]
    pub async fn save_export_file(
        last_dir: State<'_, LastExportDir>,
        suggested_name: String,
        bytes_base64: String,
        attribution_markdown: Option<String>,
    ) -> Result<Option<SaveExportResponse>, DesktopError> {
        // Bound encoded payload to <= 256 MiB (SEC-09).
        const MAX_EXPORT_BASE64_BYTES: usize = 256 * 1024 * 1024;
        if bytes_base64.len() > MAX_EXPORT_BASE64_BYTES {
            return Err(DesktopError::BadRequest(
                "Export payload exceeds 256 MiB limit".to_string(),
            ));
        }
        let bytes = base64::engine::general_purpose::STANDARD
            .decode(bytes_base64.trim())
            .map_err(|e| DesktopError::BadRequest(format!("Invalid base64 payload: {e}")))?;

        let safe_name: String = suggested_name
            .chars()
            .filter(|c| *c != '/' && *c != '\\' && *c != '\0')
            .collect();
        let file_name = if safe_name.is_empty() {
            "figure.pdf".to_string()
        } else {
            safe_name
        };

        let mut dialog = rfd::AsyncFileDialog::new().set_file_name(&file_name);
        if let Some(dir) = last_dir.get() {
            dialog = dialog.set_directory(dir);
        }
        let Some(handle) = dialog.save_file().await else {
            return Ok(None);
        };
        let target = handle.path().to_path_buf();
        if let Some(parent) = target.parent() {
            last_dir.set(parent.to_path_buf());
        }

        let target_clone = target.clone();
        let byte_len = bytes.len();
        let attribution_path = tauri::async_runtime::spawn_blocking(
            move || -> Result<Option<String>, DesktopError> {
                let parent = target_clone
                    .parent()
                    .ok_or_else(|| DesktopError::BadRequest("Missing parent dir".to_string()))?;
                let mut raw = [0u8; 8];
                let nonce = if getrandom::fill(&mut raw).is_ok() {
                    raw.iter().map(|b| format!("{b:02x}")).collect::<String>()
                } else {
                    format!(
                        "{:x}",
                        SystemTime::now()
                            .duration_since(UNIX_EPOCH)
                            .map(|d| d.as_nanos())
                            .unwrap_or(0)
                    )
                };
                let tmp = parent.join(format!(
                    ".figsmith-save.tmp.{}.{nonce}",
                    std::process::id()
                ));
                let write_res: Result<(), DesktopError> = (|| {
                    let mut opts = OpenOptions::new();
                    opts.write(true).create_new(true);
                    #[cfg(unix)]
                    {
                        use std::os::unix::fs::OpenOptionsExt;
                        opts.mode(0o600);
                    }
                    let mut f = opts.open(&tmp)?;
                    f.write_all(&bytes)?;
                    f.sync_all()?;
                    drop(f);
                    fs::rename(&tmp, &target_clone)?;
                    Ok(())
                })();
                if let Err(err) = write_res {
                    let _ = fs::remove_file(&tmp);
                    return Err(err);
                }

                if let Some(md) = attribution_markdown
                    .as_deref()
                    .map(str::trim)
                    .filter(|s| !s.is_empty())
                {
                    let attr_p = atomic_write_companion_attribution(&target_clone, md)?;
                    return Ok(Some(attr_p.to_string_lossy().to_string()));
                }
                Ok(None)
            },
        )
        .await
        .map_err(|e| DesktopError::ToolError(format!("Save worker failed: {e}")))??;

        Ok(Some(SaveExportResponse {
            path: target.to_string_lossy().to_string(),
            byte_len,
            attribution_path,
        }))
    }

    #[tauri::command]
    pub async fn export_eps_bytes(
        svg: String,
        width_mm: f64,
        height_mm: f64,
        cmyk: Option<bool>,
        title: Option<String>,
    ) -> Result<Vec<u8>, DesktopError> {
        if svg.len() > interop_handoff::MAX_HANDOFF_SVG_BYTES {
            return Err(DesktopError::BadRequest(
                "SVG payload exceeds 64 MiB limit".to_string(),
            ));
        }
        tauri::async_runtime::spawn_blocking(move || {
            let sanitized = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(
                &svg,
                &interop_handoff::handoff_svg_firewall_config(),
            )
            .map_err(|e| DesktopError::BadRequest(format!("SVG security firewall rejected input: {e}")))?;
            let exporter = figsmith_export::Exporter::new(figsmith_cli::fonts::font_bundle().clone());
            let mut opts = figsmith_export::EpsOptions::new(width_mm, height_mm);
            opts.color_space = if cmyk.unwrap_or(false) {
                figsmith_export::EpsColorSpace::Cmyk
            } else {
                figsmith_export::EpsColorSpace::Rgb
            };
            opts.title = title;
            exporter
                .export_eps(&sanitized.clean_xml, &opts)
                .map_err(|e| DesktopError::BadRequest(format!("EPS export failed: {e}")))
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("EPS export worker failed: {e}")))?
    }

    #[tauri::command]
    pub async fn export_pptx_bytes(
        svg: String,
        width_mm: f64,
        height_mm: f64,
        png_dpi: Option<u32>,
        title: Option<String>,
        notes: Option<String>,
    ) -> Result<Vec<u8>, DesktopError> {
        if svg.len() > interop_handoff::MAX_HANDOFF_SVG_BYTES {
            return Err(DesktopError::BadRequest(
                "SVG payload exceeds 64 MiB limit".to_string(),
            ));
        }
        tauri::async_runtime::spawn_blocking(move || {
            let sanitized = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(
                &svg,
                &interop_handoff::handoff_svg_firewall_config(),
            )
            .map_err(|e| DesktopError::BadRequest(format!("SVG security firewall rejected input: {e}")))?;
            let exporter = figsmith_export::Exporter::new(figsmith_cli::fonts::font_bundle().clone());
            let mut opts = figsmith_export::PptxOptions::new(width_mm, height_mm);
            if let Some(dpi) = png_dpi {
                opts.png_dpi = dpi;
            }
            opts.metadata.title = title;
            opts.notes = notes;
            exporter
                .export_pptx(&sanitized.clean_xml, &opts)
                .map(|o| o.bytes)
                .map_err(|e| DesktopError::BadRequest(format!("PPTX export failed: {e}")))
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("PPTX export worker failed: {e}")))?
    }

    #[tauri::command]
    pub async fn export_illustrator_svg(
        svg: String,
        width_mm: f64,
        height_mm: f64,
        title: Option<String>,
        journal_preset: Option<String>,
        roundtrip_json: Option<String>,
    ) -> Result<String, DesktopError> {
        if svg.len() > interop_handoff::MAX_HANDOFF_SVG_BYTES {
            return Err(DesktopError::BadRequest(
                "SVG payload exceeds 64 MiB limit".to_string(),
            ));
        }
        tauri::async_runtime::spawn_blocking(move || {
            let sanitized = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(
                &svg,
                &interop_handoff::handoff_svg_firewall_config(),
            )
            .map_err(|e| DesktopError::BadRequest(format!("SVG security firewall rejected input: {e}")))?;
            let exporter = figsmith_export::Exporter::new(figsmith_cli::fonts::font_bundle().clone());
            let opts = figsmith_export::IllustratorSvgOptions {
                width_mm,
                height_mm,
                title: title.unwrap_or_else(|| "FigSmith Figure".to_string()),
                journal_preset,
                preserve_editable_text: true,
                embed_figsmith_roundtrip_json: roundtrip_json,
                include_inkscape_layer_attrs: true,
            };
            exporter
                .export_illustrator_svg(&sanitized.clean_xml, &opts)
                .map_err(|e| DesktopError::BadRequest(format!("Illustrator SVG export failed: {e}")))
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Illustrator export worker failed: {e}")))?
    }

    #[tauri::command]
    pub async fn check_for_app_update(
        app: tauri::AppHandle,
        privacy: State<'_, PrivacyState>,
        pending: State<'_, PendingUpdateState>,
    ) -> Result<AppUpdateInfo, DesktopError> {
        let tier = privacy.get()?;
        let audit_dir = default_figsmith_dir().ok();
        Ok(check_for_update(&app, &pending, tier, audit_dir.as_deref()).await)
    }

    #[tauri::command]
    pub async fn install_app_update(
        app: tauri::AppHandle,
        privacy: State<'_, PrivacyState>,
        pending: State<'_, PendingUpdateState>,
    ) -> Result<(), DesktopError> {
        let tier = privacy.get()?;
        let audit_dir = default_figsmith_dir().ok();
        download_and_install_update(&app, &pending, tier, audit_dir.as_deref()).await
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let privacy_state = PrivacyState::default();
    let asset_store = AssetProtocolStore::default();
    let protocol_store = asset_store.clone();
    let clipboard_manager = DesktopClipboardManager::new();
    let window_registry = WindowRegistry::default();
    let _promotion_disposition = evaluate_promotion_120hz_policy();

    let runtime_dir = default_figsmith_dir()
        .expect("failed to resolve private user runtime directory (HOME/USERPROFILE unset)");
    let bridge_handle = start_loopback_bridge(
        runtime_dir,
        DEFAULT_BRIDGE_PORT,
        privacy_state.clone(),
    )
    .expect("failed to bind FigSmith loopback bridge");
    let runtime_info = bridge_handle.info.clone();

    // R13 MAJOR-3: Global top-level WebView `on_navigation` guard covering both the config-created
    // `"main"` window and every dynamically spawned `"doc-*"` window.
    // Note: `tauri.conf.json` retains `withGlobalTauri: true` strictly for compatibility with
    // `apps/web/src/bridge/platform.ts` (`window.__TAURI__.event.listen`), `osiHost.ts`, and
    // `Chrome.tsx` (`window.__TAURI__.window.getCurrentWindow`), as `@tauri-apps/api` is not
    // bundled in `apps/web/package.json`; attack surface is minimized via CSP, `capabilities/default.json`,
    // and this global `on_navigation` air-gap firewall.
    let nav_privacy = privacy_state.clone();
    let nav_guard_plugin = tauri::plugin::Builder::<tauri::Wry, ()>::new("figsmith-navigation-guard")
        .on_navigation(move |_webview, url| {
            let tier = nav_privacy
                .get()
                .unwrap_or(PrivacyTier::AirgappedLocalOnly);
            let allowed =
                is_webview_navigation_allowed(url.as_str(), tier, cfg!(debug_assertions));
            if !allowed && tier == PrivacyTier::AirgappedLocalOnly {
                if let Ok(dir) = default_figsmith_dir() {
                    let _ = append_privacy_audit_log(
                        &dir,
                        &PrivacyAuditRecord {
                            timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                            tier,
                            action: "webview_navigation".to_string(),
                            outcome: "PRIVACY_AIRGAP_NAV_BLOCKED".to_string(),
                        },
                    );
                }
            }
            allowed
        })
        .build();

    let app = tauri::Builder::default()
        .plugin(nav_guard_plugin)
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .manage(privacy_state)
        .manage(asset_store)
        .manage(clipboard_manager)
        .manage(window_registry)
        .manage(LastExportDir::default())
        .manage(MotionExportState::default())
        .manage(PendingUpdateState::default())
        .manage(Arc::new(CopilotRunRegistry::default()))
        .manage(runtime_info)
        .manage(ManagedRuntimeBridge(Mutex::new(Some(bridge_handle))))
        .register_uri_scheme_protocol(FIGASSET_SCHEME, move |_ctx, request| {
            handle_figasset_request(&protocol_store, &request)
        })
        .setup(|app| {
            let app_menu = build_app_menu(app.handle())?;
            app.set_menu(app_menu)?;
            app.on_menu_event(|handle, event| {
                dispatch_menu_event(handle, event.id().as_ref());
            });

            let reg = app.state::<WindowRegistry>();
            reg.register_window("main", None, FigSmithFileFormat::SceneJson);

            // Load verified 2,020-icon pack into the live MCP server (prefer bundle resource_dir
            // if shipped via `bundle.resources`, falling back to embedded frontendDist asset) and
            // wire real-time document sync + tool activity events straight back to Studio canvas.
            if let Ok(guard) = app.state::<ManagedRuntimeBridge>().0.lock() {
                if let Some(handle) = guard.as_ref() {
                    let loaded_from_res = app
                        .path()
                        .resource_dir()
                        .ok()
                        .map(|d| d.join("packs").join("pack-core-hero.fspack"))
                        .filter(|p| p.is_file())
                        .and_then(|p| fs::read(&p).ok())
                        .map(|bytes| handle.load_embedded_pack("pack-core-hero.fspack", &bytes) > 0)
                        .unwrap_or(false);
                    if !loaded_from_res {
                        if let Some(asset) = app
                            .asset_resolver()
                            .get("packs/pack-core-hero.fspack".to_string())
                        {
                            let _ = handle.load_embedded_pack("pack-core-hero.fspack", asset.bytes());
                        }
                    }
                    let doc_handle = app.handle().clone();
                    let act_handle = app.handle().clone();
                    handle.set_mcp_callbacks(
                        Arc::new(move |ev| {
                            let _ = doc_handle.emit("figsmith:mcp-doc-sync", ev);
                        }),
                        Arc::new(move |act| {
                            let _ = act_handle.emit("figsmith:mcp-tool-activity", act);
                        }),
                    );
                }
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::get_desktop_runtime_info,
            commands::get_platform_capabilities,
            commands::get_privacy_tier,
            commands::get_privacy_policy_status,
            commands::set_privacy_tier,
            commands::update_document_sensitivity,
            commands::copy_selection_to_clipboard,
            commands::copy_as_editable_svg,
            commands::copy_as_png_300dpi,
            commands::open_document_window,
            commands::list_open_windows,
            commands::mark_document_dirty,
            commands::discover_biosuite_peers,
            commands::copilot_detect_providers,
            commands::copilot_cancel_prompt,
            commands::copilot_sign_in,
            commands::copilot_cancel_sign_in,
            commands::sync_active_document,
            commands::begin_shadow_proposal,
            commands::accept_shadow_proposal,
            commands::discard_shadow_proposal,
            commands::copilot_run_prompt,
            commands::save_export_file,
            commands::export_eps_bytes,
            commands::export_pptx_bytes,
            commands::export_illustrator_svg,
            commands::check_for_app_update,
            commands::install_app_update,
            fonts::list_system_fonts,
            interop_handoff::detect_external_vector_apps,
            interop_handoff::interop_handoff_svg_to_external_app,
            motion_export::motion_export_probe,
            motion_export::motion_export_start,
            motion_export::motion_export_push_frame,
            motion_export::motion_export_finish,
            motion_export::motion_export_cancel,
        ])
        .build(tauri::generate_context!())
        .expect("error while building FigSmith desktop application");

    app.run(|app_handle, event| match event {
        #[cfg(any(target_os = "macos", target_os = "ios"))]
        RunEvent::Opened { urls } => {
            let paths: Vec<PathBuf> = urls
                .into_iter()
                .filter_map(|u| u.to_file_path().ok())
                .collect();
            handle_opened_file_paths(app_handle, &paths);
        }
        RunEvent::ExitRequested { .. } | RunEvent::Exit => {
            app_handle.state::<Arc<CopilotRunRegistry>>().cancel_all();
            app_handle
                .state::<MotionExportState>()
                .cancel_all_on_exit();
            app_handle
                .state::<DesktopClipboardManager>()
                .flush_and_cleanup_on_exit();
            interop_handoff::cleanup_handoff_dir();
            if let Ok(mut guard) = app_handle.state::<ManagedRuntimeBridge>().0.lock() {
                if let Some(mut handle) = guard.take() {
                    handle.shutdown_and_cleanup();
                }
            }
        }
        _ => {}
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_capability_enables_native_window_dragging_and_maximize() {
        let cap_path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("capabilities")
            .join("default.json");
        assert!(
            cap_path.is_file(),
            "expected Tauri capability file at {}",
            cap_path.display()
        );

        let raw = fs::read_to_string(&cap_path).expect("read capabilities/default.json");
        let parsed: serde_json::Value =
            serde_json::from_str(&raw).expect("capabilities/default.json must be valid JSON");

        assert_eq!(parsed["identifier"], "default");

        let windows: Vec<&str> = parsed["windows"]
            .as_array()
            .expect("windows must be an array")
            .iter()
            .filter_map(serde_json::Value::as_str)
            .collect();
        assert!(windows.contains(&"main"), "missing 'main' window target");
        assert!(windows.contains(&"doc-*"), "missing 'doc-*' window target");

        let perms: Vec<&str> = parsed["permissions"]
            .as_array()
            .expect("permissions must be an array")
            .iter()
            .filter_map(serde_json::Value::as_str)
            .collect();
        for required in [
            "core:default",
            "core:window:allow-start-dragging",
            "core:window:allow-toggle-maximize",
            "core:window:allow-internal-toggle-maximize",
            "core:window:allow-minimize",
            "core:window:allow-close",
            "core:window:allow-set-title",
        ] {
            assert!(
                perms.contains(&required),
                "capabilities/default.json missing required permission '{required}'"
            );
        }
        // SEC-02: Updater and process-restart permissions must NOT be exposed to webview renderer.
        assert!(
            !perms.contains(&"updater:default"),
            "updater:default must not be granted to renderer capability"
        );
        assert!(
            !perms.contains(&"process:allow-restart"),
            "process:allow-restart must not be granted to renderer capability"
        );
    }

    #[test]
    fn desktop_expanded_export_commands_produce_valid_eps_pptx_and_ai_svg() {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="60mm" viewBox="0 0 89 60"><rect width="89" height="60" fill="#FFFFFF"/><circle cx="44.5" cy="30" r="12" fill="#DE7454"/></svg>"##;

        let eps = tauri::async_runtime::block_on(commands::export_eps_bytes(
            svg.to_string(),
            89.0,
            60.0,
            Some(true),
            Some("Fig 1".into()),
        ))
        .expect("export_eps_bytes");
        assert!(eps.starts_with(b"%!PS-Adobe-3.0 EPSF-3.0\n"));
        assert!(String::from_utf8_lossy(&eps).contains("setcmykcolor"));

        let pptx = tauri::async_runtime::block_on(commands::export_pptx_bytes(
            svg.to_string(),
            89.0,
            60.0,
            Some(150),
            Some("Fig 1".into()),
            Some("Slide notes".into()),
        ))
        .expect("export_pptx_bytes");
        assert_eq!(&pptx[..4], b"PK\x03\x04");

        let ai_svg = tauri::async_runtime::block_on(commands::export_illustrator_svg(
            svg.to_string(),
            89.0,
            60.0,
            Some("Fig 1".into()),
            Some("nature-1col".into()),
            Some(r#"{"v":1}"#.into()),
        ))
        .expect("export_illustrator_svg");
        assert!(ai_svg.contains("width=\"89mm\" height=\"60mm\""));
        assert!(ai_svg.contains("figsmith-roundtrip"));

        // Hostile SVG with <script> must be rejected by firewall before reaching exporters
        let hostile = r#"<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="60mm" viewBox="0 0 89 60"><script>alert(1)</script></svg>"#;
        assert!(tauri::async_runtime::block_on(commands::export_eps_bytes(
            hostile.to_string(),
            89.0,
            60.0,
            None,
            None,
        ))
        .is_err());
        assert!(tauri::async_runtime::block_on(commands::export_pptx_bytes(
            hostile.to_string(),
            89.0,
            60.0,
            None,
            None,
            None,
        ))
        .is_err());
        assert!(tauri::async_runtime::block_on(commands::export_illustrator_svg(
            hostile.to_string(),
            89.0,
            60.0,
            None,
            None,
            None,
        ))
        .is_err());
    }
}
