//! Library surface of `figsmith-cli` shared with the Tauri v2 desktop runtime (`Ruling R-07`).

pub mod biosuite_client;
pub mod biosuite_push;
pub mod catalog;
pub mod cli;
pub mod copilot;
pub mod engine;
pub mod fonts;
pub mod harness;
pub mod install_agent;
pub mod mcp;
pub mod registry;
pub mod render;
pub mod tools;
pub mod workspace;

use serde::Serialize;
use thiserror::Error;

/// Build-time crate version string.
pub const CLI_VERSION: &str = env!("CARGO_PKG_VERSION");

/// Default desktop multiplexed loopback port (`Ruling R-06`).
pub const DEFAULT_LOOPBACK_PORT: u16 = figsmith_core::LOOPBACK_PORT;

/// Headless CLI fallback loopback port when Desktop holds `:47861` (`Ruling R-06`).
pub const FALLBACK_LOOPBACK_PORT: u16 = 47862;

/// CLI execution errors.
#[derive(Debug, Error)]
pub enum CliError {
    #[error("export error: {0}")]
    Export(#[from] figsmith_export::ExportError),
}

/// Structured runtime info reported by `figsmith info`.
#[derive(Debug, Serialize)]
pub struct CliInfo {
    pub name: &'static str,
    pub version: &'static str,
    pub schema_version: &'static str,
    pub loopback_port: u16,
    pub fallback_port: u16,
    pub canonical_icon_viewbox: u32,
    pub bundled_fonts: [&'static str; 2],
}

/// Build the default `CliInfo` payload.
pub fn cli_info() -> CliInfo {
    CliInfo {
        name: "figsmith",
        version: CLI_VERSION,
        schema_version: figsmith_core::SCENE_SCHEMA_VERSION,
        loopback_port: DEFAULT_LOOPBACK_PORT,
        fallback_port: FALLBACK_LOOPBACK_PORT,
        canonical_icon_viewbox: figsmith_core::CANONICAL_ICON_VIEWBOX,
        bundled_fonts: figsmith_export::BUNDLED_FONT_FAMILIES,
    }
}
