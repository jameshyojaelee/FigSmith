//! Tauri v2 desktop runtime shell for FigSmith (`org.figsmith.desktop`, `:47861`).
//!
//! Ruling R-08: Unsigned V1.0 macOS bundles ship zero `.appex` extensions.
//! Ruling R-09: Any 120 Hz ProMotion override stays feature-gated and disabled on macOS >= 26.
//! Ruling R-13: Linux WebKitGTK DMA-BUF guard runs prior to GTK initialization.

/// Desktop application identifier.
pub const APP_IDENTIFIER: &str = "org.figsmith.desktop";

/// Default desktop multiplexed loopback port (`Ruling R-06`).
pub const LOOPBACK_PORT: u16 = figsmith_core::LOOPBACK_PORT;

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("error while running FigSmith desktop application");
}
