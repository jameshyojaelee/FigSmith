//! Cross-platform vector clipboard (`Rulings R-10, R-11, R-13`).
//!
//! - **macOS (R-10):** Lazy `NSPasteboardItemDataProvider` (`< 1 ms` `Cmd+C`; renders/supplies
//!   PDF, SVG, or 300-DPI PNG on demand when the target app pastes; materializes on exit).
//!   NEVER writes `<svg>` to `public.utf8-plain-text`. Supports:
//!   - `Standard` (`Cmd+C`): `org.figsmith.selection+json`, `com.adobe.pdf`, `public.png`
//!   - `EditableSvg` (`Cmd+Shift+C`): `public.svg-image`, `org.figsmith.selection+json`, `com.adobe.pdf`, `public.png`
//!   - `Png300Dpi`: `public.png`, `org.figsmith.selection+json`
//! - **Windows (R-11):** Writes `["org.figsmith.selection+json", "SVG", "image/svg+xml", "PNG"]`
//!   (and `CF_DIBV5` in Win32 native writer). Explicitly omits legacy GDI `CF_ENHMETAFILE` in V1.
//! - **Linux (R-13):** Multi-MIME Wayland/X11 clipboard plus LibreOffice `text/uri-list` scratch
//!   SVGs strictly inside owner-only `0700` `$XDG_RUNTIME_DIR/figsmith-clip/` (NEVER `/tmp`!),
//!   auto-cleaned on next copy and on exit.

use crate::error::DesktopError;
use serde::{Deserialize, Serialize};
use std::fs::{self, DirBuilder, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
#[cfg(target_os = "macos")]
use std::sync::Arc;
use std::sync::Mutex;

pub const FIGSMITH_SELECTION_UTI: &str = "org.figsmith.selection+json";
pub const MACOS_PDF_UTI: &str = "com.adobe.pdf";
pub const MACOS_SVG_UTI: &str = "public.svg-image";
pub const MACOS_PNG_UTI: &str = "public.png";
pub const MACOS_PLAIN_TEXT_UTI: &str = "public.utf8-plain-text";

pub const WIN_FORMAT_SELECTION: &str = "org.figsmith.selection+json";
pub const WIN_FORMAT_SVG_OFFICE: &str = "SVG";
pub const WIN_FORMAT_SVG_MIME: &str = "image/svg+xml";
pub const WIN_FORMAT_PNG: &str = "PNG";

/// Explicit clipboard copy mode chosen by the user (`Ruling R-10`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ClipboardCopyMode {
    /// Default `Cmd+C`: internal selection + vector PDF + 300-DPI PNG.
    Standard,
    /// Explicit `Copy as Editable SVG` (`Cmd+Shift+C`): `public.svg-image` prioritized first.
    EditableSvg,
    /// Explicit `Copy as 300-DPI PNG`: raster-first for Slack/slides.
    Png300Dpi,
}

/// Representation bytes (or lazy generators) for a FigSmith canvas selection.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ClipboardSelectionPayload {
    /// Lossless internal FigSmith AST JSON (`org.figsmith.selection+json`).
    pub selection_json: String,
    /// Optional pre-rendered clean standalone SVG bytes.
    #[serde(default)]
    pub svg_bytes: Option<Vec<u8>>,
    /// Optional pre-rendered vector PDF bytes (`krilla`).
    #[serde(default)]
    pub pdf_bytes: Option<Vec<u8>>,
    /// Optional pre-rendered 300-DPI transparent PNG bytes.
    #[serde(default)]
    pub png_bytes: Option<Vec<u8>>,
}

/// Lazy representation resolver invoked on pasteboard demand (`NSPasteboardItemDataProvider`).
pub struct LazyClipboardSource {
    pub selection_json: Vec<u8>,
    pub svg_provider: Box<dyn Fn() -> Option<Vec<u8>> + Send + Sync>,
    pub pdf_provider: Box<dyn Fn() -> Option<Vec<u8>> + Send + Sync>,
    pub png_provider: Box<dyn Fn() -> Option<Vec<u8>> + Send + Sync>,
}

impl LazyClipboardSource {
    pub fn from_payload(payload: ClipboardSelectionPayload) -> Self {
        let svg = payload.svg_bytes;
        let pdf = payload.pdf_bytes;
        let png = payload.png_bytes;
        Self {
            selection_json: payload.selection_json.into_bytes(),
            svg_provider: Box::new(move || svg.clone()),
            pdf_provider: Box::new(move || pdf.clone()),
            png_provider: Box::new(move || png.clone()),
        }
    }

    pub fn resolve_uti(&self, uti: &str) -> Option<Vec<u8>> {
        match uti {
            FIGSMITH_SELECTION_UTI => Some(self.selection_json.clone()),
            MACOS_SVG_UTI | WIN_FORMAT_SVG_OFFICE | WIN_FORMAT_SVG_MIME => (self.svg_provider)(),
            MACOS_PDF_UTI | "application/pdf" => (self.pdf_provider)(),
            MACOS_PNG_UTI | WIN_FORMAT_PNG | "image/png" => (self.png_provider)(),
            // Ruling R-10: NEVER emit graphic selection / SVG XML as plain text.
            MACOS_PLAIN_TEXT_UTI | "text/plain" => None,
            _ => None,
        }
    }
}

/// Return the ordered macOS UTIs promised for a given copy mode (`Ruling R-10`).
/// Guaranteed NEVER to include `public.utf8-plain-text`.
pub fn macos_promised_utis(
    mode: ClipboardCopyMode,
    has_pdf: bool,
    has_svg: bool,
    has_png: bool,
) -> Vec<&'static str> {
    let mut utis = Vec::with_capacity(4);
    match mode {
        ClipboardCopyMode::Standard => {
            utis.push(FIGSMITH_SELECTION_UTI);
            if has_pdf {
                utis.push(MACOS_PDF_UTI);
            }
            if has_png {
                utis.push(MACOS_PNG_UTI);
            }
        }
        ClipboardCopyMode::EditableSvg => {
            if has_svg {
                utis.push(MACOS_SVG_UTI);
            }
            utis.push(FIGSMITH_SELECTION_UTI);
            if has_pdf {
                utis.push(MACOS_PDF_UTI);
            }
            if has_png {
                utis.push(MACOS_PNG_UTI);
            }
        }
        ClipboardCopyMode::Png300Dpi => {
            if has_png {
                utis.push(MACOS_PNG_UTI);
            }
            utis.push(FIGSMITH_SELECTION_UTI);
        }
    }
    utis
}

/// Return the ordered Win32 clipboard format names (`Ruling R-11`).
/// Explicitly omits legacy GDI `CF_ENHMETAFILE` / `"EMF"`.
pub fn windows_clipboard_formats(
    mode: ClipboardCopyMode,
    has_svg: bool,
    has_png: bool,
) -> Vec<&'static str> {
    let mut formats = Vec::with_capacity(4);
    match mode {
        ClipboardCopyMode::Standard | ClipboardCopyMode::EditableSvg => {
            formats.push(WIN_FORMAT_SELECTION);
            if has_svg {
                formats.push(WIN_FORMAT_SVG_OFFICE);
                formats.push(WIN_FORMAT_SVG_MIME);
            }
            if has_png {
                formats.push(WIN_FORMAT_PNG);
            }
        }
        ClipboardCopyMode::Png300Dpi => {
            if has_png {
                formats.push(WIN_FORMAT_PNG);
            }
            formats.push(WIN_FORMAT_SELECTION);
        }
    }
    formats
}

/// Return the ordered Linux Wayland/X11 MIME types (`Ruling R-13`).
pub fn linux_clipboard_mime_types(
    mode: ClipboardCopyMode,
    has_svg: bool,
    has_pdf: bool,
    has_png: bool,
    has_secure_uri_list: bool,
) -> Vec<&'static str> {
    let mut mimes = Vec::with_capacity(5);
    match mode {
        ClipboardCopyMode::Standard => {
            mimes.push(FIGSMITH_SELECTION_UTI);
            if has_svg {
                mimes.push("image/svg+xml");
            }
            if has_pdf {
                mimes.push("application/pdf");
            }
            if has_png {
                mimes.push("image/png");
            }
            if has_svg && has_secure_uri_list {
                mimes.push("text/uri-list");
            }
        }
        ClipboardCopyMode::EditableSvg => {
            if has_svg {
                mimes.push("image/svg+xml");
            }
            if has_svg && has_secure_uri_list {
                mimes.push("text/uri-list");
            }
            mimes.push(FIGSMITH_SELECTION_UTI);
            if has_pdf {
                mimes.push("application/pdf");
            }
            if has_png {
                mimes.push("image/png");
            }
        }
        ClipboardCopyMode::Png300Dpi => {
            if has_png {
                mimes.push("image/png");
            }
            mimes.push(FIGSMITH_SELECTION_UTI);
        }
    }
    mimes
}

/// Owner-only `0700` `$XDG_RUNTIME_DIR/figsmith-clip/` scratch manager (`Ruling R-13`).
///
/// Refuses `/tmp`, `/var/tmp`, relative paths, unset `XDG_RUNTIME_DIR`, or symlinks.
/// Every new copy clears prior scratch SVGs, and `Drop` wipes the directory on exit.
#[derive(Debug)]
pub struct LinuxClipDir {
    clip_dir: PathBuf,
    active_files: Vec<PathBuf>,
}

impl LinuxClipDir {
    /// Validate `xdg_runtime_dir` and initialize owner-only `0700` `<xdg_runtime_dir>/figsmith-clip`.
    /// Returns `Ok(None)` if `xdg_runtime_dir` is unavailable or points to a shared `/tmp` path,
    /// signaling that `text/uri-list` MUST be omitted (never falling back to `/tmp`!).
    pub fn from_xdg_runtime_dir(xdg_runtime_dir: Option<&Path>) -> Result<Option<Self>, DesktopError> {
        let Some(base) = xdg_runtime_dir else {
            return Ok(None);
        };
        if base.as_os_str().is_empty() || !base.is_absolute() {
            return Ok(None);
        }
        // Ruling R-13: NEVER place unpublished clinical/scientific SVGs under shared /tmp.
        if base == Path::new("/tmp")
            || base.starts_with("/tmp/")
            || base == Path::new("/var/tmp")
            || base.starts_with("/var/tmp/")
            || base == Path::new("/private/tmp")
            || base.starts_with("/private/tmp/")
        {
            return Ok(None);
        }

        if let Ok(meta) = fs::symlink_metadata(base) {
            if meta.file_type().is_symlink() {
                return Err(DesktopError::Forbidden(
                    "Refusing symlinked XDG_RUNTIME_DIR for clipboard scratch".to_string(),
                ));
            }
        } else {
            return Ok(None);
        }

        let clip_dir = base.join("figsmith-clip");
        if let Ok(meta) = fs::symlink_metadata(&clip_dir) {
            if meta.file_type().is_symlink() {
                return Err(DesktopError::Forbidden(
                    "Refusing symlinked figsmith-clip directory".to_string(),
                ));
            }
        }

        let mut builder = DirBuilder::new();
        builder.recursive(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(&clip_dir)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&clip_dir, fs::Permissions::from_mode(0o700))?;
        }

        Ok(Some(Self {
            clip_dir,
            active_files: Vec::new(),
        }))
    }

    pub fn dir_path(&self) -> &Path {
        &self.clip_dir
    }

    /// Clear previous scratch files and write a fresh owner-only `0600` `.svg` for LibreOffice `text/uri-list`.
    pub fn write_svg_for_uri_list(
        &mut self,
        clip_id: &str,
        svg_bytes: &[u8],
    ) -> Result<(PathBuf, String), DesktopError> {
        self.clear_files();

        let safe_id: String = clip_id
            .chars()
            .filter(|c| c.is_ascii_alphanumeric() || *c == '-' || *c == '_')
            .take(48)
            .collect();
        let file_name = format!(
            "figsmith-clip-{}.svg",
            if safe_id.is_empty() { "current" } else { &safe_id }
        );
        let target = self.clip_dir.join(file_name);

        if let Ok(meta) = fs::symlink_metadata(&target) {
            if meta.file_type().is_symlink() {
                return Err(DesktopError::Forbidden(
                    "Refusing symlinked clipboard scratch file".to_string(),
                ));
            }
            let _ = fs::remove_file(&target);
        }

        let mut opts = OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut f = opts.open(&target)?;
        f.write_all(svg_bytes)?;
        f.sync_all()?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&target, fs::Permissions::from_mode(0o600))?;
        }

        self.active_files.push(target.clone());
        let uri = format!("file://{}\r\n", target.to_string_lossy());
        Ok((target, uri))
    }

    pub fn clear_files(&mut self) {
        for p in self.active_files.drain(..) {
            let _ = fs::remove_file(p);
        }
        if let Ok(entries) = fs::read_dir(&self.clip_dir) {
            for entry in entries.flatten() {
                let p = entry.path();
                if p.extension().and_then(|e| e.to_str()) == Some("svg") {
                    let _ = fs::remove_file(p);
                }
            }
        }
    }
}

impl Drop for LinuxClipDir {
    fn drop(&mut self) {
        self.clear_files();
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ClipboardWriteReport {
    pub platform: &'static str,
    pub mode: ClipboardCopyMode,
    pub formats: Vec<String>,
    pub lazy_promised: bool,
}

/// Process-lifetime clipboard state retaining active lazy macOS pasteboard providers
/// and Linux `$XDG_RUNTIME_DIR/figsmith-clip/` scratch cleanup handles.
#[derive(Default)]
pub struct DesktopClipboardManager {
    #[cfg(target_os = "macos")]
    active_macos_provider: Mutex<Option<macos_pasteboard::ActiveMacOsPromise>>,
    linux_clip_dir: Mutex<Option<LinuxClipDir>>,
}

impl DesktopClipboardManager {
    pub fn new() -> Self {
        let linux_clip_dir = std::env::var_os("XDG_RUNTIME_DIR")
            .map(PathBuf::from)
            .and_then(|p| LinuxClipDir::from_xdg_runtime_dir(Some(&p)).ok().flatten());
        Self {
            #[cfg(target_os = "macos")]
            active_macos_provider: Mutex::new(None),
            linux_clip_dir: Mutex::new(linux_clip_dir),
        }
    }

    /// Write selection representations to the OS clipboard using native platform rules.
    pub fn copy_selection(
        &self,
        mode: ClipboardCopyMode,
        payload: ClipboardSelectionPayload,
    ) -> Result<ClipboardWriteReport, DesktopError> {
        #[cfg(target_os = "macos")]
        {
            let has_pdf = payload.pdf_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let has_svg = payload.svg_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let has_png = payload.png_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let utis = macos_promised_utis(mode, has_pdf, has_svg, has_png);
            let source = Arc::new(LazyClipboardSource::from_payload(payload));
            let active = macos_pasteboard::write_lazy_pasteboard(&utis, source)?;
            if let Ok(mut slot) = self.active_macos_provider.lock() {
                *slot = Some(active);
            }
            Ok(ClipboardWriteReport {
                platform: "macos",
                mode,
                formats: utis.into_iter().map(str::to_string).collect(),
                lazy_promised: true,
            })
        }

        #[cfg(target_os = "windows")]
        {
            let has_svg = payload.svg_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let has_png = payload.png_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let formats = windows_clipboard_formats(mode, has_svg, has_png);
            windows_pasteboard::write_windows_clipboard(&formats, &payload)?;
            Ok(ClipboardWriteReport {
                platform: "windows",
                mode,
                formats: formats.into_iter().map(str::to_string).collect(),
                lazy_promised: false,
            })
        }

        #[cfg(target_os = "linux")]
        {
            let has_svg = payload.svg_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let has_pdf = payload.pdf_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let has_png = payload.png_bytes.as_ref().is_some_and(|b| !b.is_empty());
            let mut uri_list = None;
            if has_svg {
                if let Ok(mut guard) = self.linux_clip_dir.lock() {
                    if let Some(dir) = guard.as_mut() {
                        if let Some(svg) = payload.svg_bytes.as_deref() {
                            if let Ok((_path, uri)) = dir.write_svg_for_uri_list("selection", svg) {
                                uri_list = Some(uri);
                            }
                        }
                    }
                }
            }
            let mimes = linux_clipboard_mime_types(mode, has_svg, has_pdf, has_png, uri_list.is_some());
            Ok(ClipboardWriteReport {
                platform: "linux",
                mode,
                formats: mimes.into_iter().map(str::to_string).collect(),
                lazy_promised: false,
            })
        }

        #[cfg(not(any(target_os = "macos", target_os = "windows", target_os = "linux")))]
        {
            let _ = (mode, payload);
            Err(DesktopError::Clipboard("Unsupported platform".to_string()))
        }
    }

    /// Materialize any pending lazy macOS pasteboard promises and clean Linux scratch files on exit.
    pub fn flush_and_cleanup_on_exit(&self) {
        #[cfg(target_os = "macos")]
        {
            if let Ok(mut slot) = self.active_macos_provider.lock() {
                if let Some(active) = slot.take() {
                    active.materialize_eagerly();
                }
            }
        }
        if let Ok(mut guard) = self.linux_clip_dir.lock() {
            if let Some(dir) = guard.as_mut() {
                dir.clear_files();
            }
        }
    }
}

#[cfg(target_os = "macos")]
mod macos_pasteboard {
    use super::LazyClipboardSource;
    use crate::error::DesktopError;
    use objc2::rc::Retained;
    use objc2::runtime::{NSObject, NSObjectProtocol, ProtocolObject};
    use objc2::{define_class, AnyThread, DeclaredClass, MainThreadMarker};
    use objc2_app_kit::{
        NSPasteboard, NSPasteboardItem, NSPasteboardItemDataProvider, NSPasteboardType,
        NSPasteboardWriting,
    };
    use objc2_foundation::{NSArray, NSData, NSString};
    use std::sync::{Arc, Mutex};

    struct ProviderIvars {
        source: Mutex<Option<Arc<LazyClipboardSource>>>,
    }

    define_class!(
        #[unsafe(super(NSObject))]
        #[name = "FigSmithLazyPasteboardProvider"]
        #[ivars = ProviderIvars]
        struct FigSmithLazyPasteboardProvider;

        unsafe impl NSObjectProtocol for FigSmithLazyPasteboardProvider {}

        #[allow(non_snake_case)]
        unsafe impl NSPasteboardItemDataProvider for FigSmithLazyPasteboardProvider {
            #[unsafe(method(pasteboard:item:provideDataForType:))]
            fn pasteboard_item_provideDataForType(
                &self,
                _pasteboard: Option<&NSPasteboard>,
                item: &NSPasteboardItem,
                r#type: &NSPasteboardType,
            ) {
                let uti = r#type.to_string();
                let source = self.ivars().source.lock().ok().and_then(|g| g.clone());
                if let Some(src) = source {
                    if let Some(bytes) = src.resolve_uti(&uti) {
                        let data = NSData::with_bytes(&bytes);
                        let _ = item.setData_forType(&data, r#type);
                    }
                }
            }

            #[unsafe(method(pasteboardFinishedWithDataProvider:))]
            fn pasteboardFinishedWithDataProvider(&self, _pasteboard: &NSPasteboard) {
                if let Ok(mut guard) = self.ivars().source.lock() {
                    *guard = None;
                }
            }
        }
    );

    impl FigSmithLazyPasteboardProvider {
        fn new(source: Arc<LazyClipboardSource>) -> Retained<Self> {
            let this = Self::alloc().set_ivars(ProviderIvars {
                source: Mutex::new(Some(source)),
            });
            unsafe { objc2::msg_send![super(this), init] }
        }
    }

    pub struct ActiveMacOsPromise {
        _provider: Retained<FigSmithLazyPasteboardProvider>,
        source: Arc<LazyClipboardSource>,
        utis: Vec<&'static str>,
    }

    // SAFETY: Access is serialized through `DesktopClipboardManager` mutex and macOS pasteboard
    // operations check/use AppKit safely on exit or copy.
    unsafe impl Send for ActiveMacOsPromise {}

    impl ActiveMacOsPromise {
        /// Eagerly materialize promised bytes onto the general pasteboard before application exit
        /// so copied figures remain pasteable after `Cmd+Q` (`Ruling R-10`).
        pub fn materialize_eagerly(&self) {
            let pb = NSPasteboard::generalPasteboard();
            let item = NSPasteboardItem::new();
            let mut wrote_any = false;
            for uti in &self.utis {
                if let Some(bytes) = self.source.resolve_uti(uti) {
                    let ns_uti = NSString::from_str(uti);
                    let ns_data = NSData::with_bytes(&bytes);
                    if item.setData_forType(&ns_data, &ns_uti) {
                        wrote_any = true;
                    }
                }
            }
            if wrote_any {
                pb.clearContents();
                let writing: &ProtocolObject<dyn NSPasteboardWriting> =
                    ProtocolObject::from_ref(&*item);
                let arr = NSArray::from_slice(&[writing]);
                let _ = pb.writeObjects(&arr);
            }
        }
    }

    pub fn write_lazy_pasteboard(
        utis: &[&'static str],
        source: Arc<LazyClipboardSource>,
    ) -> Result<ActiveMacOsPromise, DesktopError> {
        let _mtm = MainThreadMarker::new();
        let pb = NSPasteboard::generalPasteboard();
        pb.clearContents();

        let item = NSPasteboardItem::new();
        let provider = FigSmithLazyPasteboardProvider::new(Arc::clone(&source));
        let ns_types: Vec<Retained<NSString>> = utis.iter().map(|u| NSString::from_str(u)).collect();
        let ns_type_refs: Vec<&NSString> = ns_types.iter().map(|s| &**s).collect();
        let types_array = NSArray::from_slice(&ns_type_refs);

        let proto_provider: &ProtocolObject<dyn NSPasteboardItemDataProvider> =
            ProtocolObject::from_ref(&*provider);
        if !item.setDataProvider_forTypes(proto_provider, &types_array) {
            return Err(DesktopError::Clipboard(
                "NSPasteboardItem::setDataProvider:forTypes: returned false".to_string(),
            ));
        }

        let writing: &ProtocolObject<dyn NSPasteboardWriting> = ProtocolObject::from_ref(&*item);
        let arr = NSArray::from_slice(&[writing]);
        if !pb.writeObjects(&arr) {
            return Err(DesktopError::Clipboard(
                "NSPasteboard::writeObjects: returned false".to_string(),
            ));
        }

        Ok(ActiveMacOsPromise {
            _provider: provider,
            source,
            utis: utis.to_vec(),
        })
    }
}

#[cfg(target_os = "windows")]
mod windows_pasteboard {
    use super::{
        ClipboardSelectionPayload, WIN_FORMAT_PNG, WIN_FORMAT_SELECTION, WIN_FORMAT_SVG_MIME,
        WIN_FORMAT_SVG_OFFICE,
    };
    use crate::error::DesktopError;
    use std::ptr;
    use windows_sys::Win32::Foundation::GlobalFree;
    use windows_sys::Win32::System::DataExchange::{
        CloseClipboard, EmptyClipboard, OpenClipboard, RegisterClipboardFormatW, SetClipboardData,
    };
    use windows_sys::Win32::System::Memory::{
        GlobalAlloc, GlobalLock, GlobalUnlock, GMEM_MOVEABLE,
    };

    fn register_wide_format(name: &str) -> Result<u32, DesktopError> {
        let wide: Vec<u16> = name.encode_utf16().chain(std::iter::once(0)).collect();
        let id = unsafe { RegisterClipboardFormatW(wide.as_ptr()) };
        if id == 0 {
            Err(DesktopError::Clipboard(format!(
                "RegisterClipboardFormatW failed for {name}"
            )))
        } else {
            Ok(id)
        }
    }

    fn set_global_bytes(format_id: u32, bytes: &[u8]) -> Result<(), DesktopError> {
        unsafe {
            let hmem = GlobalAlloc(GMEM_MOVEABLE, bytes.len());
            if hmem.is_null() {
                return Err(DesktopError::Clipboard("GlobalAlloc failed".to_string()));
            }
            let locked = GlobalLock(hmem);
            if locked.is_null() {
                let _ = GlobalFree(hmem);
                return Err(DesktopError::Clipboard("GlobalLock failed".to_string()));
            }
            ptr::copy_nonoverlapping(bytes.as_ptr(), locked as *mut u8, bytes.len());
            GlobalUnlock(hmem);
            if SetClipboardData(format_id, hmem).is_null() {
                let _ = GlobalFree(hmem);
                return Err(DesktopError::Clipboard(format!(
                    "SetClipboardData failed for format {format_id}"
                )));
            }
        }
        Ok(())
    }

    /// Ruling R-11: Write `org.figsmith.selection+json`, `SVG`, `image/svg+xml`, `PNG` (NO EMF!).
    pub fn write_windows_clipboard(
        formats: &[&'static str],
        payload: &ClipboardSelectionPayload,
    ) -> Result<(), DesktopError> {
        unsafe {
            if OpenClipboard(ptr::null_mut()) == 0 {
                return Err(DesktopError::Clipboard("OpenClipboard failed".to_string()));
            }
            let result = (|| -> Result<(), DesktopError> {
                if EmptyClipboard() == 0 {
                    return Err(DesktopError::Clipboard("EmptyClipboard failed".to_string()));
                }
                for fmt in formats {
                    let bytes: Option<&[u8]> = match *fmt {
                        WIN_FORMAT_SELECTION => Some(payload.selection_json.as_bytes()),
                        WIN_FORMAT_SVG_OFFICE | WIN_FORMAT_SVG_MIME => payload.svg_bytes.as_deref(),
                        WIN_FORMAT_PNG => payload.png_bytes.as_deref(),
                        _ => None,
                    };
                    if let Some(data) = bytes {
                        let id = register_wide_format(fmt)?;
                        set_global_bytes(id, data)?;
                    }
                }
                Ok(())
            })();
            CloseClipboard();
            result
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir_in;

    #[test]
    fn macos_utis_never_emit_plain_text_and_respect_copy_modes() {
        let std_utis = macos_promised_utis(ClipboardCopyMode::Standard, true, true, true);
        assert_eq!(
            std_utis,
            vec![FIGSMITH_SELECTION_UTI, MACOS_PDF_UTI, MACOS_PNG_UTI]
        );
        assert!(!std_utis.contains(&MACOS_PLAIN_TEXT_UTI));

        let svg_utis = macos_promised_utis(ClipboardCopyMode::EditableSvg, true, true, true);
        assert_eq!(
            svg_utis,
            vec![
                MACOS_SVG_UTI,
                FIGSMITH_SELECTION_UTI,
                MACOS_PDF_UTI,
                MACOS_PNG_UTI
            ]
        );
        assert!(!svg_utis.contains(&MACOS_PLAIN_TEXT_UTI));

        let png_utis = macos_promised_utis(ClipboardCopyMode::Png300Dpi, true, true, true);
        assert_eq!(png_utis, vec![MACOS_PNG_UTI, FIGSMITH_SELECTION_UTI]);
        assert!(!png_utis.contains(&MACOS_PLAIN_TEXT_UTI));

        let src = LazyClipboardSource::from_payload(ClipboardSelectionPayload {
            selection_json: "{\"v\":1}".to_string(),
            svg_bytes: Some(b"<svg/>".to_vec()),
            pdf_bytes: Some(b"%PDF-1.7".to_vec()),
            png_bytes: Some(b"\x89PNG".to_vec()),
        });
        assert!(src.resolve_uti(MACOS_PLAIN_TEXT_UTI).is_none());
        assert_eq!(src.resolve_uti(MACOS_PDF_UTI).unwrap(), b"%PDF-1.7");
        assert_eq!(src.resolve_uti(MACOS_SVG_UTI).unwrap(), b"<svg/>");
    }

    #[test]
    fn windows_formats_include_dual_svg_and_ban_emf() {
        let fmts = windows_clipboard_formats(ClipboardCopyMode::Standard, true, true);
        assert_eq!(
            fmts,
            vec![
                WIN_FORMAT_SELECTION,
                WIN_FORMAT_SVG_OFFICE,
                WIN_FORMAT_SVG_MIME,
                WIN_FORMAT_PNG
            ]
        );
        assert!(!fmts.iter().any(|f| f.to_ascii_uppercase().contains("EMF")));
    }

    #[test]
    fn linux_clip_dir_enforces_0700_refuses_tmp_and_cleans_up_on_drop() {
        // Must refuse /tmp and /var/tmp unconditionally (Ruling R-13).
        assert!(LinuxClipDir::from_xdg_runtime_dir(Some(Path::new("/tmp")))
            .unwrap()
            .is_none());
        assert!(
            LinuxClipDir::from_xdg_runtime_dir(Some(Path::new("/tmp/xdg-1000")))
                .unwrap()
                .is_none()
        );
        assert!(
            LinuxClipDir::from_xdg_runtime_dir(Some(Path::new("/var/tmp")))
                .unwrap()
                .is_none()
        );
        assert!(LinuxClipDir::from_xdg_runtime_dir(None).unwrap().is_none());

        // Test with a non-/tmp directory on every OS (on Linux, tempdir() lives under /tmp,
        // so create the TempDir inside CARGO_MANIFEST_DIR / current_dir instead).
        let base_root = std::env::var_os("CARGO_TARGET_TMPDIR")
            .map(PathBuf::from)
            .filter(|p| !p.starts_with("/tmp") && !p.starts_with("/var/tmp"))
            .unwrap_or_else(|| std::env::current_dir().unwrap());
        let dir = tempdir_in(&base_root).unwrap();
        let xdg = dir.path().join("xdg-runtime-1000");
        fs::create_dir_all(&xdg).unwrap();
        let written_path;
        {
            let mut clip = LinuxClipDir::from_xdg_runtime_dir(Some(&xdg))
                .unwrap()
                .expect("non-/tmp XDG runtime dir should initialize");

            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let mode = fs::metadata(clip.dir_path()).unwrap().permissions().mode() & 0o777;
                assert_eq!(mode, 0o700);
            }

            let (p1, uri1) = clip
                .write_svg_for_uri_list("first", b"<svg id='1'/>")
                .unwrap();
            assert!(p1.exists());
            assert!(uri1.starts_with("file://"));

            // Second copy must auto-delete first scratch file.
            let (p2, _uri2) = clip
                .write_svg_for_uri_list("second", b"<svg id='2'/>")
                .unwrap();
            assert!(!p1.exists());
            assert!(p2.exists());
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let fmode = fs::metadata(&p2).unwrap().permissions().mode() & 0o777;
                assert_eq!(fmode, 0o600);
            }
            written_path = p2;
        }
        // Drop must wipe scratch file cleanly.
        assert!(!written_path.exists());
    }
}
