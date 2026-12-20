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
pub mod macos;
pub mod menu;
pub mod privacy;
pub mod protocol;
pub mod updater;
pub mod windows;

pub use figsmith_cli;
pub use figsmith_core;
pub use figsmith_export;

use crate::bridge::{
    default_figsmith_dir, discover_all_biosuite_peers, start_loopback_bridge, DesktopRuntimeHandle,
    DesktopRuntimeInfo, VerifiedBioSuitePeer, DEFAULT_BRIDGE_PORT,
};
use crate::clipboard::{
    ClipboardCopyMode, ClipboardSelectionPayload, ClipboardWriteReport, DesktopClipboardManager,
};
use crate::copilot::{
    default_cli_search_dirs, detect_providers_in_dirs, locate_figure_harness_skill,
    run_copilot_prompt_with_mcp, CopilotPromptRequest, CopilotPromptResponse,
    CopilotProvidersReport, McpLaunchAuth,
};
use crate::error::DesktopError;
use crate::macos::{
    current_macos_version, evaluate_promotion_120hz_policy, MacOsVersion, ProMotionHookDisposition,
};
use crate::menu::{build_app_menu, dispatch_menu_event};
use crate::privacy::{DocumentSensitivity, PrivacyState, PrivacyTier};
use crate::protocol::{handle_figasset_request, AssetProtocolStore, FIGASSET_SCHEME};
use crate::updater::{
    check_for_update, download_and_install_update, AppUpdateInfo, PendingUpdateState,
};
use crate::windows::{
    handle_opened_file_paths, spawn_new_document_window, FigSmithFileFormat, OpenWindowRecord,
    WindowRegistry,
};
use base64::Engine as _;
use serde::Serialize;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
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
    pub fn set_privacy_tier(
        privacy: State<'_, PrivacyState>,
        tier: PrivacyTier,
    ) -> Result<PrivacyTier, DesktopError> {
        privacy.set(tier)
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
            detect_providers_in_dirs(tier, &mcp_url, skill.as_deref(), &dirs)
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Provider detect worker failed: {e}")))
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
    pub async fn copilot_run_prompt(
        privacy: State<'_, PrivacyState>,
        runtime: State<'_, DesktopRuntimeInfo>,
        bridge: State<'_, ManagedRuntimeBridge>,
        request: CopilotPromptRequest,
    ) -> Result<CopilotPromptResponse, DesktopError> {
        let server_tier = privacy.get()?;
        let mcp_url = runtime.mcp_http_url.clone();
        let audit_dir = default_figsmith_dir().ok();

        let (bearer_token, before_revs) = {
            let guard = bridge
                .0
                .lock()
                .map_err(|_| DesktopError::ToolError("Runtime bridge lock poisoned".to_string()))?;
            if let Some(handle) = guard.as_ref() {
                if let Some(doc_json) = request.active_doc_json.as_deref() {
                    let _ = handle.sync_document_from_ui(
                        doc_json,
                        request.active_doc_rev.unwrap_or(0),
                    );
                }
                (
                    Some(handle.handoff_token().to_string()),
                    handle.snapshot_doc_revs(),
                )
            } else {
                (None, std::collections::HashMap::new())
            }
        };

        let mcp_auth = McpLaunchAuth {
            bearer_token,
            runtime_dir: audit_dir.clone(),
        };

        let mut resp = tauri::async_runtime::spawn_blocking(move || {
            let dirs = default_cli_search_dirs();
            let skill = locate_figure_harness_skill();
            run_copilot_prompt_with_mcp(
                &request,
                server_tier,
                &mcp_url,
                skill.as_deref(),
                audit_dir.as_deref(),
                &dirs,
                &mcp_auth,
            )
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Copilot runner worker failed: {e}")))??;

        if let Ok(guard) = bridge.0.lock() {
            if let Some(handle) = guard.as_ref() {
                resp.modified_docs = handle.collect_modified_docs_since(&before_revs);
            }
        }
        Ok(resp)
    }

    #[tauri::command]
    pub async fn save_export_file(
        last_dir: State<'_, LastExportDir>,
        suggested_name: String,
        bytes_base64: String,
    ) -> Result<Option<SaveExportResponse>, DesktopError> {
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
        tauri::async_runtime::spawn_blocking(move || -> Result<(), DesktopError> {
            let parent = target_clone
                .parent()
                .ok_or_else(|| DesktopError::BadRequest("Missing parent dir".to_string()))?;
            let tmp = parent.join(format!(".figsmith-save.tmp.{}", std::process::id()));
            let mut f = OpenOptions::new().write(true).create_new(true).open(&tmp)?;
            f.write_all(&bytes)?;
            f.sync_all()?;
            fs::rename(&tmp, &target_clone)?;
            Ok(())
        })
        .await
        .map_err(|e| DesktopError::ToolError(format!("Save worker failed: {e}")))??;

        Ok(Some(SaveExportResponse {
            path: target.to_string_lossy().to_string(),
            byte_len,
        }))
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

    let runtime_dir = default_figsmith_dir().unwrap_or_else(|_| PathBuf::from(".figsmith"));
    let bridge_handle = start_loopback_bridge(
        runtime_dir,
        DEFAULT_BRIDGE_PORT,
        privacy_state.clone(),
    )
    .expect("failed to bind FigSmith loopback bridge");
    let runtime_info = bridge_handle.info.clone();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_process::init())
        .manage(privacy_state)
        .manage(asset_store)
        .manage(clipboard_manager)
        .manage(window_registry)
        .manage(LastExportDir::default())
        .manage(PendingUpdateState::default())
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

            // Load embedded 2,020-icon pack into the live MCP server and wire real-time
            // document sync + tool activity events straight back to the Studio canvas.
            if let Ok(guard) = app.state::<ManagedRuntimeBridge>().0.lock() {
                if let Some(handle) = guard.as_ref() {
                    if let Some(asset) = app
                        .asset_resolver()
                        .get("packs/pack-core-hero.fspack".to_string())
                    {
                        let _ = handle.load_embedded_pack("pack-core-hero.fspack", asset.bytes());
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
            commands::sync_active_document,
            commands::copilot_run_prompt,
            commands::save_export_file,
            commands::check_for_app_update,
            commands::install_app_update,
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
            app_handle
                .state::<DesktopClipboardManager>()
                .flush_and_cleanup_on_exit();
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
    }
}
