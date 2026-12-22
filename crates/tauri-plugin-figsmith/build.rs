const COMMANDS: &[&str] = &[
    "get_privacy_tier",
    "set_privacy_tier",
    "update_document_sensitivity",
    "export_eps_bytes",
    "export_pptx_bytes",
    "export_illustrator_svg",
    "render_clipboard_payload",
    "get_platform_capabilities",
    "flush_asset_cache",
    "put_asset_cache",
];

fn main() {
    tauri_plugin::Builder::new(COMMANDS).build();
}
