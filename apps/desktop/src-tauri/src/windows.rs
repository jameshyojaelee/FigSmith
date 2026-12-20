//! Multi-window document registry and `.figsmith` / `.figsmithz` open handler (`Rulings R-03, R-08`).
//!
//! Enforces:
//! - One document per native window (`DESIGN_SYSTEM_AND_UX.md §2`).
//! - Canonical path deduplication: reopening an already-open `.figsmith`/`.figsmithz` focuses
//!   its existing window instead of creating conflicting copies.
//! - Magic-byte format sniffing (`{` -> plain-text `.figsmith` JSON vs `PK\x03\x04` -> `.figsmithz` ZIP).

use crate::error::DesktopError;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, RwLock};
use tauri::{AppHandle, Emitter, Manager, WebviewUrl, WebviewWindowBuilder};

pub const DOCUMENT_OPENED_EVENT: &str = "figsmith:document-opened";

static WINDOW_SEQ: AtomicU64 = AtomicU64::new(1);

/// Sniffed FigSmith file container format (`Ruling R-03`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FigSmithFileFormat {
    /// Plain-text canonical UTF-8 JSON (`.figsmith`), leading `{` after optional whitespace/BOM.
    SceneJson,
    /// Portable ZIP archive (`.figsmithz`), leading `PK\x03\x04`.
    PortableBundleZip,
    /// Standalone SVG vector file (`.svg`).
    Svg,
    Unknown,
}

/// Sniff leading magic bytes (`{` vs `PK\x03\x04` vs `<svg`/`<?xml`) cleanly per Ruling R-03.
pub fn sniff_figsmith_magic(bytes: &[u8]) -> FigSmithFileFormat {
    if bytes.len() >= 4 && &bytes[..4] == b"PK\x03\x04" {
        return FigSmithFileFormat::PortableBundleZip;
    }
    let trimmed = bytes
        .strip_prefix(&[0xEF, 0xBB, 0xBF])
        .unwrap_or(bytes);
    let first_non_ws = trimmed
        .iter()
        .position(|b| !b.is_ascii_whitespace())
        .map(|idx| &trimmed[idx..])
        .unwrap_or(&[]);
    if first_non_ws.starts_with(b"{") {
        return FigSmithFileFormat::SceneJson;
    }
    if first_non_ws.starts_with(b"<svg") || first_non_ws.starts_with(b"<?xml") {
        return FigSmithFileFormat::Svg;
    }
    FigSmithFileFormat::Unknown
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct OpenWindowRecord {
    pub label: String,
    pub canonical_path: Option<PathBuf>,
    pub dirty: bool,
    pub format: FigSmithFileFormat,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct OpenedDocumentPayload {
    pub window_label: String,
    pub path: String,
    pub format: FigSmithFileFormat,
}

/// Thread-safe registry mapping Tauri window labels to open document paths & dirty flags.
#[derive(Debug, Clone, Default)]
pub struct WindowRegistry {
    by_label: Arc<RwLock<HashMap<String, OpenWindowRecord>>>,
}

impl WindowRegistry {
    pub fn register_window(
        &self,
        label: impl Into<String>,
        path: Option<&Path>,
        format: FigSmithFileFormat,
    ) {
        let label = label.into();
        let canonical = path.map(|p| fs::canonicalize(p).unwrap_or_else(|_| p.to_path_buf()));
        if let Ok(mut map) = self.by_label.write() {
            map.insert(
                label.clone(),
                OpenWindowRecord {
                    label,
                    canonical_path: canonical,
                    dirty: false,
                    format,
                },
            );
        }
    }

    pub fn unregister_window(&self, label: &str) {
        if let Ok(mut map) = self.by_label.write() {
            map.remove(label);
        }
    }

    /// Find an existing window already displaying `path` (after canonicalization).
    pub fn find_window_by_path(&self, path: &Path) -> Option<String> {
        let target = fs::canonicalize(path).unwrap_or_else(|_| path.to_path_buf());
        self.by_label.read().ok().and_then(|map| {
            map.values()
                .find(|rec| rec.canonical_path.as_ref() == Some(&target))
                .map(|rec| rec.label.clone())
        })
    }

    pub fn set_dirty(&self, label: &str, dirty: bool) -> bool {
        if let Ok(mut map) = self.by_label.write() {
            if let Some(rec) = map.get_mut(label) {
                rec.dirty = dirty;
                return true;
            }
        }
        false
    }

    pub fn list_windows(&self) -> Vec<OpenWindowRecord> {
        self.by_label
            .read()
            .ok()
            .map(|map| map.values().cloned().collect())
            .unwrap_or_default()
    }
}

/// Open or focus a native FigSmith document window.
/// If `path` is already open in another window, focuses that window instead of duplicating it.
pub fn spawn_new_document_window(
    app: &AppHandle,
    path: Option<&Path>,
) -> Result<String, DesktopError> {
    let registry = app.state::<WindowRegistry>();

    if let Some(p) = path {
        if let Some(existing_label) = registry.find_window_by_path(p) {
            if let Some(win) = app.get_webview_window(&existing_label) {
                let _ = win.unminimize();
                let _ = win.set_focus();
                return Ok(existing_label);
            }
            registry.unregister_window(&existing_label);
        }
    }

    let format = path
        .and_then(|p| fs::read(p).ok())
        .map(|bytes| sniff_figsmith_magic(&bytes))
        .unwrap_or(FigSmithFileFormat::SceneJson);

    let seq = WINDOW_SEQ.fetch_add(1, Ordering::Relaxed);
    let label = format!("doc-{seq}");
    let title = path
        .and_then(|p| p.file_name())
        .and_then(|n| n.to_str())
        .map(|n| format!("{n} — FigSmith"))
        .unwrap_or_else(|| "Untitled Figure — FigSmith".to_string());

    let mut builder = WebviewWindowBuilder::new(app, &label, WebviewUrl::App("index.html".into()))
        .title(&title)
        .inner_size(1440.0, 900.0)
        .min_inner_size(1200.0, 720.0)
        .resizable(true)
        .center()
        .disable_drag_drop_handler()
        .zoom_hotkeys_enabled(false);

    #[cfg(target_os = "macos")]
    {
        builder = builder
            .title_bar_style(tauri::TitleBarStyle::Overlay)
            .hidden_title(true);
    }

    let window = builder
        .build()
        .map_err(|e| DesktopError::Tauri(format!("Failed to create document window: {e}")))?;

    registry.register_window(&label, path, format);

    if let Some(p) = path {
        let payload = OpenedDocumentPayload {
            window_label: label.clone(),
            path: p.to_string_lossy().to_string(),
            format,
        };
        let _ = window.emit(DOCUMENT_OPENED_EVENT, payload);
    }

    Ok(label)
}

/// Handle macOS Finder double-clicks / Dock drops delivered via `RunEvent::Opened`.
pub fn handle_opened_file_paths(app: &AppHandle, paths: &[PathBuf]) {
    for path in paths {
        if !path.is_file() {
            continue;
        }
        let ext = path
            .extension()
            .and_then(|e| e.to_str())
            .map(|e| e.to_ascii_lowercase());
        if matches!(
            ext.as_deref(),
            Some("figsmith") | Some("figsmithz") | Some("svg")
        ) {
            let _ = spawn_new_document_window(app, Some(path));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn sniffs_figsmith_json_vs_figsmithz_zip_magic_bytes() {
        assert_eq!(
            sniff_figsmith_magic(b"{\"schemaVersion\":\"1.0.0\"}"),
            FigSmithFileFormat::SceneJson
        );
        assert_eq!(
            sniff_figsmith_magic(b"\xEF\xBB\xBF  \n{\"v\":1}"),
            FigSmithFileFormat::SceneJson
        );
        assert_eq!(
            sniff_figsmith_magic(b"PK\x03\x04\x14\x00\x00\x00"),
            FigSmithFileFormat::PortableBundleZip
        );
        assert_eq!(
            sniff_figsmith_magic(b"<svg xmlns='http://www.w3.org/2000/svg'/>"),
            FigSmithFileFormat::Svg
        );
        assert_eq!(
            sniff_figsmith_magic(b"\x89PNG\r\n\x1a\n"),
            FigSmithFileFormat::Unknown
        );
    }

    #[test]
    fn registry_deduplicates_canonical_paths_and_tracks_dirty() {
        let dir = tempdir().unwrap();
        let file = dir.path().join("fig1.figsmith");
        fs::write(&file, b"{}").unwrap();

        let reg = WindowRegistry::default();
        reg.register_window("doc-1", Some(&file), FigSmithFileFormat::SceneJson);
        assert_eq!(reg.find_window_by_path(&file).as_deref(), Some("doc-1"));

        assert!(reg.set_dirty("doc-1", true));
        assert!(reg.list_windows()[0].dirty);

        reg.unregister_window("doc-1");
        assert!(reg.find_window_by_path(&file).is_none());
    }
}
