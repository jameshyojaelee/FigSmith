//! Pure-Rust WebAssembly entrypoints for the FigSmith Web Studio Dedicated Worker.

use serde::Serialize;
use wasm_bindgen::prelude::*;

#[derive(Serialize)]
struct WasmBuildInfo {
    version: &'static str,
    schema_version: &'static str,
    bundled_fonts: [&'static str; 2],
}

/// Return the FigSmith WASM core version string.
#[wasm_bindgen]
pub fn figsmith_version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}

/// Return the canonical `FigSmithDocV1` schema version string.
#[wasm_bindgen]
pub fn figsmith_schema_version() -> String {
    figsmith_core::SCENE_SCHEMA_VERSION.to_string()
}

/// Return build & bundled font metadata as a JSON string.
#[wasm_bindgen]
pub fn figsmith_build_info_json() -> String {
    let info = WasmBuildInfo {
        version: env!("CARGO_PKG_VERSION"),
        schema_version: figsmith_core::SCENE_SCHEMA_VERSION,
        bundled_fonts: figsmith_export::BUNDLED_FONT_FAMILIES,
    };
    serde_json::to_string(&info).unwrap_or_else(|_| "{}".to_string())
}
