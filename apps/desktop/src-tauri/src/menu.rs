//! Native macOS-first + cross-platform menu bar (`DESIGN_SYSTEM_AND_UX.md §2`).
//!
//! Preserves AppKit predefined text-editing selectors (`Undo`, `Redo`, `Cut`, `Copy`,
//! `Paste`, `Select All`) so native IME, spellcheck, and Cmd+C/V work seamlessly inside
//! active DOM text editors while canvas commands route through `figsmith://menu-action`.

use tauri::menu::{Menu, MenuBuilder, MenuItemBuilder, PredefinedMenuItem, SubmenuBuilder};
use tauri::{AppHandle, Emitter, Wry};

/// Event emitted to the active webview when a custom native menu command fires.
pub const MENU_ACTION_EVENT: &str = "figsmith:menu-action";

/// Build the complete 9-menu hierarchy in exact `DESIGN_SYSTEM_AND_UX.md §2` order.
pub fn build_app_menu(app: &AppHandle) -> tauri::Result<Menu<Wry>> {
    let app_submenu = SubmenuBuilder::new(app, "FigSmith")
        .item(&PredefinedMenuItem::about(
            app,
            Some("About FigSmith"),
            None,
        )?)
        .item(&MenuItemBuilder::with_id("app.check_updates", "Check for Updates…").build(app)?)
        .separator()
        .item(
            &MenuItemBuilder::with_id("app.settings", "Settings…")
                .accelerator("CmdOrCtrl+,")
                .build(app)?,
        )
        .separator()
        .item(&PredefinedMenuItem::services(app, None)?)
        .separator()
        .item(&PredefinedMenuItem::hide(app, None)?)
        .item(&PredefinedMenuItem::hide_others(app, None)?)
        .item(&PredefinedMenuItem::show_all(app, None)?)
        .separator()
        .item(&PredefinedMenuItem::quit(app, None)?)
        .build()?;

    let file_submenu = SubmenuBuilder::new(app, "File")
        .item(
            &MenuItemBuilder::with_id("file.new", "New Figure")
                .accelerator("CmdOrCtrl+N")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("file.new_template", "New from Journal Template…")
                .accelerator("CmdOrCtrl+Shift+N")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("file.open", "Open…")
                .accelerator("CmdOrCtrl+O")
                .build(app)?,
        )
        .item(&MenuItemBuilder::with_id("file.open_recent", "Open Recent").build(app)?)
        .separator()
        .item(
            &MenuItemBuilder::with_id("file.save", "Save")
                .accelerator("CmdOrCtrl+S")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("file.save_as", "Save As…")
                .accelerator("CmdOrCtrl+Shift+S")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("file.import", "Import Microscopy / Plot…")
                .accelerator("CmdOrCtrl+Shift+I")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id(
                "file.export_portable_bundle",
                "Export Portable Bundle (.figsmithz)…",
            )
            .build(app)?,
        )
        .separator()
        .item(&PredefinedMenuItem::close_window(app, None)?)
        .build()?;

    let edit_submenu = SubmenuBuilder::new(app, "Edit")
        .item(&PredefinedMenuItem::undo(app, None)?)
        .item(&PredefinedMenuItem::redo(app, None)?)
        .separator()
        .item(&PredefinedMenuItem::cut(app, None)?)
        .item(&PredefinedMenuItem::copy(app, None)?)
        .item(&PredefinedMenuItem::paste(app, None)?)
        .separator()
        .item(
            &MenuItemBuilder::with_id("edit.copy_editable_svg", "Copy as Editable SVG")
                .accelerator("CmdOrCtrl+Shift+C")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("edit.copy_png_300dpi", "Copy as 300-DPI PNG").build(app)?,
        )
        .separator()
        .item(
            &MenuItemBuilder::with_id("edit.duplicate", "Duplicate")
                .accelerator("CmdOrCtrl+D")
                .build(app)?,
        )
        .item(&PredefinedMenuItem::select_all(app, None)?)
        .build()?;

    let view_submenu = SubmenuBuilder::new(app, "View")
        .item(
            &MenuItemBuilder::with_id("view.zoom_in", "Zoom In")
                .accelerator("CmdOrCtrl+=")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("view.zoom_out", "Zoom Out")
                .accelerator("CmdOrCtrl+-")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("view.fit", "Fit Figure")
                .accelerator("CmdOrCtrl+0")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("view.actual_size", "Actual Print Size (100%)")
                .accelerator("CmdOrCtrl+1")
                .build(app)?,
        )
        .separator()
        .item(
            &MenuItemBuilder::with_id("view.rulers", "Toggle Rulers")
                .accelerator("CmdOrCtrl+R")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("view.guides", "Toggle Smart Guides")
                .accelerator("CmdOrCtrl+;")
                .build(app)?,
        )
        .separator()
        .item(&MenuItemBuilder::with_id("view.chrome_toggle", "Toggle Dark / Light Chrome").build(app)?)
        .item(
            &MenuItemBuilder::with_id("view.artboard_toggle", "Artboard: Journal White / Dark Slide")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("view.proof_cycle", "Proof Overlay (CVD / Gray / CMYK Est.)")
                .build(app)?,
        )
        .separator()
        .item(
            &MenuItemBuilder::with_id("view.sidebar", "Toggle Sidebar")
                .accelerator("CmdOrCtrl+\\")
                .build(app)?,
        )
        .item(&PredefinedMenuItem::fullscreen(app, None)?)
        .build()?;

    let insert_submenu = SubmenuBuilder::new(app, "Insert")
        .item(
            &MenuItemBuilder::with_id("insert.find_icon", "Find Bio-Icon…")
                .accelerator("CmdOrCtrl+I")
                .build(app)?,
        )
        .item(&MenuItemBuilder::with_id("insert.bio_brushes", "Bio-Brushes (Membrane / DNA / Plate)").build(app)?)
        .item(&MenuItemBuilder::with_id("insert.panel_frame", "Panel Frame").build(app)?)
        .item(&MenuItemBuilder::with_id("insert.connector", "Pathway Connector").build(app)?)
        .item(&MenuItemBuilder::with_id("insert.text", "Text Label").build(app)?)
        .item(&MenuItemBuilder::with_id("insert.shape", "Shape").build(app)?)
        .item(&MenuItemBuilder::with_id("insert.linked_panel", "Linked BioSuite Panel…").build(app)?)
        .item(&MenuItemBuilder::with_id("insert.scale_bar", "Calibrated Scale Bar").build(app)?)
        .build()?;

    let arrange_submenu = SubmenuBuilder::new(app, "Arrange")
        .item(
            &MenuItemBuilder::with_id("arrange.group", "Group")
                .accelerator("CmdOrCtrl+G")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("arrange.ungroup", "Ungroup")
                .accelerator("CmdOrCtrl+Shift+G")
                .build(app)?,
        )
        .separator()
        .item(
            &MenuItemBuilder::with_id("arrange.forward", "Bring Forward")
                .accelerator("CmdOrCtrl+]")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("arrange.backward", "Send Backward")
                .accelerator("CmdOrCtrl+[")
                .build(app)?,
        )
        .separator()
        .item(&MenuItemBuilder::with_id("arrange.align", "Align Selection…").build(app)?)
        .item(&MenuItemBuilder::with_id("arrange.distribute", "Distribute Equally").build(app)?)
        .item(
            &MenuItemBuilder::with_id("arrange.lock", "Lock / Unlock")
                .accelerator("CmdOrCtrl+L")
                .build(app)?,
        )
        .build()?;

    let export_submenu = SubmenuBuilder::new(app, "Export")
        .item(
            &MenuItemBuilder::with_id("export.quick_pdf", "Quick Export PDF…")
                .accelerator("CmdOrCtrl+E")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("export.publication", "Publication Export…")
                .accelerator("CmdOrCtrl+Shift+E")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("export.preflight", "Run Reviewer #2 Preflight")
                .accelerator("CmdOrCtrl+Shift+R")
                .build(app)?,
        )
        .separator()
        .item(&MenuItemBuilder::with_id("export.copy_credits", "Copy Attribution Credits").build(app)?)
        .build()?;

    let window_submenu = SubmenuBuilder::new(app, "Window")
        .item(&PredefinedMenuItem::minimize(app, None)?)
        .item(&PredefinedMenuItem::maximize(app, None)?)
        .separator()
        .item(&MenuItemBuilder::with_id("window.new", "New Document Window").build(app)?)
        .item(&MenuItemBuilder::with_id("window.tile_left", "Tile Window Left").build(app)?)
        .item(&MenuItemBuilder::with_id("window.tile_right", "Tile Window Right").build(app)?)
        .build()?;

    let help_submenu = SubmenuBuilder::new(app, "Help")
        .item(
            &MenuItemBuilder::with_id("help.command_palette", "Command Palette…")
                .accelerator("CmdOrCtrl+K")
                .build(app)?,
        )
        .item(
            &MenuItemBuilder::with_id("help.shortcuts", "Keyboard Shortcuts")
                .accelerator("CmdOrCtrl+/")
                .build(app)?,
        )
        .separator()
        .item(&MenuItemBuilder::with_id("help.journal_specs", "Journal Presets & Specs").build(app)?)
        .item(&MenuItemBuilder::with_id("help.local_docs", "Local Offline Help").build(app)?)
        .item(&MenuItemBuilder::with_id("help.reveal_audit_log", "Reveal Privacy Audit Log").build(app)?)
        .build()?;

    MenuBuilder::new(app)
        .item(&app_submenu)
        .item(&file_submenu)
        .item(&edit_submenu)
        .item(&view_submenu)
        .item(&insert_submenu)
        .item(&arrange_submenu)
        .item(&export_submenu)
        .item(&window_submenu)
        .item(&help_submenu)
        .build()
}

/// Dispatch a native menu item click to the focused frontend window (or spawn a new window).
pub fn dispatch_menu_event(app: &AppHandle, menu_id: &str) {
    if menu_id == "window.new" || menu_id == "file.new" {
        let _ = crate::windows::spawn_new_document_window(app, None);
        return;
    }
    let _ = app.emit(MENU_ACTION_EVENT, menu_id);
}
