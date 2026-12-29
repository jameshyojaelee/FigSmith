//! Safe Native Desktop Design-Tool Handoff (Zero Shell Injection).
//!
//! Discovers installed external vector editors (`Adobe Illustrator`, `Inkscape`, `Affinity Designer`)
//! strictly from standard OS installation paths, validates and sanitizes figure file stems against
//! path traversal / null bytes / flag injection, atomically writes Illustrator-scaled `.svg` files
//! into a private owner-only `0700` handoff folder (`<= 64 MiB`), and launches the verified app via
//! `std::process::Command` with an explicit argument list (zero shell interpolation, zero network
//! sockets — fully compatible with Privacy Shield `airgapped_local_only`).

use crate::bridge::{default_figsmith_dir, format_utc_rfc3339, verify_owner_and_not_symlink};
use crate::privacy::{
    append_privacy_audit_log, PrivacyAuditRecord, PrivacyState, PrivacyTier,
};
use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::SystemTime;

/// Maximum accepted SVG handoff payload size (64 MiB).
pub const MAX_HANDOFF_SVG_BYTES: usize = 64 * 1024 * 1024;

/// Maximum number of retained handoff files in `figsmith-handoff/` (pruned oldest-first).
pub const MAX_HANDOFF_DIR_FILES: usize = 32;

/// Maximum total bytes retained across all files in `figsmith-handoff/` (128 MiB).
pub const MAX_HANDOFF_DIR_BYTES: u64 = 128 * 1024 * 1024;

/// Maximum Info.plist bytes read when verifying macOS app bundle identifiers (2 MiB).
const MAX_INFO_PLIST_BYTES: u64 = 2 * 1024 * 1024;

/// Maximum sanitized file stem length (characters).
pub const MAX_FILE_STEM_LEN: usize = 64;

/// Dedicated subdirectory name inside the user's cache/runtime directory.
pub const HANDOFF_DIR_NAME: &str = "figsmith-handoff";

static ATOMIC_TEMP_COUNTER: AtomicU64 = AtomicU64::new(1);

/// Firewall configuration used for untrusted full-figure SVGs entering Desktop handoff & exports.
pub fn handoff_svg_firewall_config() -> FirewallConfig {
    FirewallConfig {
        max_raw_bytes: MAX_HANDOFF_SVG_BYTES,
        max_xml_depth: 64,
        max_elements: 100_000,
        max_use_depth: 4,
        max_use_expanded_nodes: 2_000,
        allow_embedded_raster: true,
    }
}

/// Strict allowlist of external vector applications FigSmith Desktop is permitted to launch.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum ExternalVectorAppId {
    Illustrator,
    Inkscape,
    Affinity,
}

impl ExternalVectorAppId {
    pub const ALL: [Self; 3] = [Self::Illustrator, Self::Inkscape, Self::Affinity];

    pub fn from_allowlist(raw: &str) -> Result<Self, String> {
        match raw {
            "illustrator" => Ok(Self::Illustrator),
            "inkscape" => Ok(Self::Inkscape),
            "affinity" => Ok(Self::Affinity),
            _ => Err(format!(
                "unsupported external vector app_id '{raw}': allowed values are 'illustrator', 'inkscape', or 'affinity'"
            )),
        }
    }

    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Illustrator => "illustrator",
            Self::Inkscape => "inkscape",
            Self::Affinity => "affinity",
        }
    }

    pub const fn default_display_name(self) -> &'static str {
        match self {
            Self::Illustrator => "Adobe Illustrator",
            Self::Inkscape => "Inkscape",
            Self::Affinity => "Affinity Designer",
        }
    }
}

/// Discovery metadata for an external vector design tool on the local machine.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DetectedVectorApp {
    pub id: String,
    pub display_name: String,
    pub version: Option<String>,
    pub bundle_path: Option<String>,
    pub installed: bool,
}

/// Result returned after atomically writing and handing off an SVG to an external app.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct HandoffResult {
    pub app_id: String,
    pub display_name: String,
    pub svg_path: String,
    pub byte_len: usize,
    pub launched: bool,
}

fn is_windows_reserved_device_name(stem: &str) -> bool {
    let upper = stem.to_ascii_uppercase();
    matches!(
        upper.as_str(),
        "CON"
            | "PRN"
            | "AUX"
            | "NUL"
            | "COM1"
            | "COM2"
            | "COM3"
            | "COM4"
            | "COM5"
            | "COM6"
            | "COM7"
            | "COM8"
            | "COM9"
            | "LPT1"
            | "LPT2"
            | "LPT3"
            | "LPT4"
            | "LPT5"
            | "LPT6"
            | "LPT7"
            | "LPT8"
            | "LPT9"
    )
}

/// Validate and sanitize a user-supplied figure stem before forming `<stem>.svg`.
///
/// Rejects path traversal (`..`, `/`, `\`), Windows drive/stream markers (`:`), null bytes /
/// control characters, leading dots, Windows reserved DOS device names (`CON`, `PRN`, `AUX`,
/// `NUL`, `COM1`..`COM9`, `LPT1`..`LPT9`), empty strings, and stems without any alphanumeric
/// characters. Spaces are normalized to `-`, remaining characters are strictly restricted to
/// `[A-Za-z0-9_-]`, leading dashes are stripped (preventing CLI flag injection), and length is
/// capped at 64 chars.
pub fn sanitize_file_stem(raw: &str) -> Result<String, String> {
    if raw.is_empty() {
        return Err("file_stem must not be empty".to_string());
    }
    if raw.bytes().any(|b| b == 0 || b < 0x20 || b == 0x7f) {
        return Err("file_stem contains null byte or control character".to_string());
    }
    if raw.contains("..") || raw.contains('/') || raw.contains('\\') || raw.contains(':') {
        return Err("file_stem contains disallowed path traversal or separator characters".to_string());
    }
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err("file_stem must not be empty or whitespace-only".to_string());
    }
    if trimmed.starts_with('.') {
        return Err("file_stem must not start with a dot".to_string());
    }
    let raw_base = trimmed.split('.').next().unwrap_or(trimmed).trim();
    if is_windows_reserved_device_name(raw_base) {
        return Err(format!(
            "file_stem '{raw_base}' is a reserved Windows device name"
        ));
    }

    let mut out = String::with_capacity(trimmed.len().min(MAX_FILE_STEM_LEN));
    let mut prev_sep = false;
    for ch in trimmed.chars() {
        if out.len() >= MAX_FILE_STEM_LEN {
            break;
        }
        if ch.is_ascii_alphanumeric() {
            out.push(ch);
            prev_sep = false;
        } else if ch == '_' && !out.is_empty() {
            out.push('_');
            prev_sep = false;
        } else if (ch == '-' || ch.is_ascii_whitespace()) && !out.is_empty() && !prev_sep {
            out.push('-');
            prev_sep = true;
        }
    }

    while out.ends_with('-') || out.ends_with('_') {
        out.pop();
    }
    while out.starts_with('-') || out.starts_with('_') {
        out.remove(0);
    }

    if out.is_empty() || !out.chars().any(|c| c.is_ascii_alphanumeric()) {
        return Err("file_stem must contain at least one ASCII alphanumeric character".to_string());
    }
    if is_windows_reserved_device_name(&out) {
        return Err(format!(
            "file_stem '{out}' is a reserved Windows device name"
        ));
    }

    // Defense-in-depth post-condition assertions.
    debug_assert!(out.len() <= MAX_FILE_STEM_LEN);
    debug_assert!(out
        .chars()
        .all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_'));
    debug_assert!(!out.starts_with('-') && !out.starts_with('.'));

    Ok(out)
}

/// Validate SVG payload size, well-formedness, and SVG firewall rules prior to writing to disk.
pub fn validate_svg_payload(svg_content: &str) -> Result<(), String> {
    if svg_content.is_empty() || svg_content.trim().is_empty() {
        return Err("svg_content must not be empty".to_string());
    }
    if svg_content.len() > MAX_HANDOFF_SVG_BYTES {
        return Err(format!(
            "svg_content exceeds maximum allowed size of {} bytes ({} MiB)",
            MAX_HANDOFF_SVG_BYTES,
            MAX_HANDOFF_SVG_BYTES / (1024 * 1024)
        ));
    }
    if svg_content.as_bytes().contains(&0) {
        return Err("svg_content must not contain null bytes".to_string());
    }
    let header_slice = if svg_content.len() > 4096 {
        // Slice safely on a UTF-8 char boundary.
        let mut end = 4096;
        while !svg_content.is_char_boundary(end) {
            end -= 1;
        }
        &svg_content[..end]
    } else {
        svg_content
    };
    if !header_slice.to_ascii_lowercase().contains("<svg") {
        return Err("svg_content does not appear to contain an <svg> root element".to_string());
    }
    sanitize_and_validate(svg_content, &handoff_svg_firewall_config())
        .map_err(|e| format!("SVG security firewall rejected payload: {e}"))?;
    Ok(())
}

/// Resolve the default private handoff directory (`.../figsmith-handoff`) inside the user's
/// local cache/app temp area. Fails closed instead of falling back to shared `/tmp`.
pub fn default_handoff_dir() -> Result<PathBuf, String> {
    #[cfg(target_os = "macos")]
    {
        if let Some(home) = std::env::var_os("HOME").filter(|h| !h.is_empty()) {
            return Ok(PathBuf::from(home)
                .join("Library")
                .join("Caches")
                .join("org.figsmith.desktop")
                .join(HANDOFF_DIR_NAME));
        }
        Err("unable to resolve private macOS handoff directory: HOME is unset (refusing shared /tmp fallback)".to_string())
    }
    #[cfg(target_os = "windows")]
    {
        if let Some(local) = std::env::var_os("LOCALAPPDATA").filter(|v| !v.is_empty()) {
            return Ok(PathBuf::from(local)
                .join("FigSmith")
                .join(HANDOFF_DIR_NAME));
        }
        Err("unable to resolve private Windows handoff directory: LOCALAPPDATA is unset".to_string())
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        if let Some(xdg_runtime) = std::env::var_os("XDG_RUNTIME_DIR").filter(|v| !v.is_empty()) {
            let p = PathBuf::from(xdg_runtime);
            if p != Path::new("/tmp") && !p.starts_with("/tmp/") && !p.starts_with("/var/tmp") {
                return Ok(p.join(HANDOFF_DIR_NAME));
            }
        }
        if let Some(xdg_cache) = std::env::var_os("XDG_CACHE_HOME").filter(|v| !v.is_empty()) {
            let p = PathBuf::from(xdg_cache);
            if p != Path::new("/tmp") && !p.starts_with("/tmp/") && !p.starts_with("/var/tmp") {
                return Ok(p.join("figsmith").join(HANDOFF_DIR_NAME));
            }
        }
        if let Some(home) = std::env::var_os("HOME").filter(|h| !h.is_empty()) {
            return Ok(PathBuf::from(home)
                .join(".cache")
                .join("figsmith")
                .join(HANDOFF_DIR_NAME));
        }
        Err("unable to resolve private Linux handoff directory: XDG_RUNTIME_DIR, XDG_CACHE_HOME, and HOME are unset (refusing shared /tmp fallback)".to_string())
    }
}

/// Ensure `dir` exists as a non-symlink, owner-owned directory with `0700` permissions on Unix.
pub fn ensure_private_handoff_dir(dir: &Path) -> Result<(), String> {
    if let Ok(meta) = fs::symlink_metadata(dir) {
        verify_owner_and_not_symlink(dir).map_err(|e| e.to_string())?;
        if !meta.is_dir() {
            return Err(format!(
                "handoff path '{}' exists and is not a directory",
                dir.display()
            ));
        }
    } else {
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            let mut builder = fs::DirBuilder::new();
            builder.recursive(true).mode(0o700);
            builder.create(dir).map_err(|e| {
                format!(
                    "failed to create private handoff directory '{}': {e}",
                    dir.display()
                )
            })?;
        }
        #[cfg(not(unix))]
        {
            fs::create_dir_all(dir).map_err(|e| {
                format!(
                    "failed to create handoff directory '{}': {e}",
                    dir.display()
                )
            })?;
        }
    }

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        verify_owner_and_not_symlink(dir).map_err(|e| e.to_string())?;
        fs::set_permissions(dir, fs::Permissions::from_mode(0o700)).map_err(|e| {
            format!(
                "failed to enforce 0700 permissions on handoff directory '{}': {e}",
                dir.display()
            )
        })?;
        verify_owner_and_not_symlink(dir).map_err(|e| e.to_string())?;
        let verified = fs::symlink_metadata(dir).map_err(|e| {
            format!(
                "failed to verify handoff directory '{}': {e}",
                dir.display()
            )
        })?;
        if !verified.is_dir() {
            return Err(format!(
                "handoff directory '{}' failed security verification",
                dir.display()
            ));
        }
    }

    Ok(())
}

/// Prune oldest regular handoff files so `handoff_dir` stays within `MAX_HANDOFF_DIR_FILES`
/// and `MAX_HANDOFF_DIR_BYTES` (preventing unbounded sensitive figure disk growth).
fn enforce_handoff_dir_budget(handoff_dir: &Path, incoming_bytes: u64) -> Result<(), String> {
    let Ok(entries) = fs::read_dir(handoff_dir) else {
        return Ok(());
    };
    let mut files: Vec<(SystemTime, u64, PathBuf)> = Vec::new();
    let mut total_bytes: u64 = 0;

    for entry in entries.flatten() {
        let path = entry.path();
        let Ok(meta) = fs::symlink_metadata(&path) else {
            continue;
        };
        if meta.file_type().is_symlink() || !meta.is_file() {
            continue;
        }
        let len = meta.len();
        let mtime = meta.modified().unwrap_or(SystemTime::UNIX_EPOCH);
        total_bytes = total_bytes.saturating_add(len);
        files.push((mtime, len, path));
    }

    // Oldest files first.
    files.sort_by_key(|(mtime, _, _)| *mtime);

    let mut remaining_files = files.len();
    for (_, len, path) in files {
        let over_count = remaining_files >= MAX_HANDOFF_DIR_FILES;
        let over_bytes = total_bytes.saturating_add(incoming_bytes) > MAX_HANDOFF_DIR_BYTES;
        if !over_count && !over_bytes {
            break;
        }
        if fs::remove_file(&path).is_ok() {
            remaining_files = remaining_files.saturating_sub(1);
            total_bytes = total_bytes.saturating_sub(len);
        }
    }
    Ok(())
}

/// Remove all regular `.svg` and `.tmp-*` files inside a verified owner-owned handoff directory.
pub fn cleanup_handoff_dir_at(dir: &Path) {
    if verify_owner_and_not_symlink(dir).is_err() {
        return;
    }
    let Ok(meta) = fs::symlink_metadata(dir) else {
        return;
    };
    if !meta.is_dir() {
        return;
    }
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for entry in entries.flatten() {
        let path = entry.path();
        let Ok(emeta) = fs::symlink_metadata(&path) else {
            continue;
        };
        if emeta.file_type().is_symlink() || !emeta.is_file() {
            continue;
        }
        let name = entry.file_name();
        let name_str = name.to_string_lossy();
        if name_str.ends_with(".svg") || name_str.starts_with(".tmp-") {
            let _ = fs::remove_file(&path);
        }
    }
}

/// Clean up the default private handoff directory (called on desktop app exit).
pub fn cleanup_handoff_dir() {
    if let Ok(dir) = default_handoff_dir() {
        cleanup_handoff_dir_at(&dir);
    }
}

/// Atomically write `svg_content` into `handoff_dir/<sanitized_stem>.svg` with `0600` file
/// permissions set on the open FD (inside a verified owner-only `0700` directory).
pub fn write_handoff_svg_atomic(
    handoff_dir: &Path,
    svg_content: &str,
    file_stem: &str,
) -> Result<(PathBuf, usize), String> {
    let safe_stem = sanitize_file_stem(file_stem)?;
    validate_svg_payload(svg_content)?;
    ensure_private_handoff_dir(handoff_dir)?;
    enforce_handoff_dir_budget(handoff_dir, svg_content.len() as u64)?;

    let final_path = handoff_dir.join(format!("{safe_stem}.svg"));
    if fs::symlink_metadata(&final_path).is_ok() {
        verify_owner_and_not_symlink(&final_path).map_err(|e| e.to_string())?;
    }

    let seq = ATOMIC_TEMP_COUNTER.fetch_add(1, Ordering::Relaxed);
    let pid = std::process::id();
    let tmp_path = handoff_dir.join(format!(".tmp-{safe_stem}-{pid}-{seq}.svg"));

    let mut open_opts = OpenOptions::new();
    open_opts.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        open_opts.mode(0o600);
    }

    let write_res = (|| -> Result<(), std::io::Error> {
        let mut f = open_opts.open(&tmp_path)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            f.set_permissions(fs::Permissions::from_mode(0o600))?;
        }
        f.write_all(svg_content.as_bytes())?;
        f.sync_all()?;
        Ok(())
    })();

    if let Err(err) = write_res {
        let _ = fs::remove_file(&tmp_path);
        return Err(format!("failed to write handoff SVG atomically: {err}"));
    }

    if let Err(err) = fs::rename(&tmp_path, &final_path) {
        let _ = fs::remove_file(&tmp_path);
        return Err(format!(
            "failed to finalize handoff SVG at '{}': {err}",
            final_path.display()
        ));
    }

    Ok((final_path, svg_content.len()))
}

fn extract_version_hint(name: &str, prefix: &str) -> Option<String> {
    let stripped = name
        .strip_suffix(".app")
        .unwrap_or(name)
        .strip_prefix(prefix)
        .map(str::trim)
        .unwrap_or("");
    if stripped.is_empty() {
        None
    } else {
        Some(stripped.to_string())
    }
}

fn is_allowed_macos_bundle_id(app_id: ExternalVectorAppId, bundle_id: &str) -> bool {
    let id = bundle_id.trim();
    if id.is_empty()
        || !id
            .chars()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, '.' | '-' | '_'))
    {
        return false;
    }
    match app_id {
        ExternalVectorAppId::Illustrator => id == "com.adobe.illustrator",
        ExternalVectorAppId::Inkscape => id == "org.inkscape.Inkscape",
        ExternalVectorAppId::Affinity => id.starts_with("com.seriflabs.affinitydesigner"),
    }
}

fn read_macos_bundle_identifier(app_bundle: &Path) -> Option<String> {
    let contents_dir = app_bundle.join("Contents");
    let c_meta = fs::symlink_metadata(&contents_dir).ok()?;
    if c_meta.file_type().is_symlink() || !c_meta.is_dir() {
        return None;
    }
    let plist_path = contents_dir.join("Info.plist");
    let p_meta = fs::symlink_metadata(&plist_path).ok()?;
    if p_meta.file_type().is_symlink() || !p_meta.is_file() || p_meta.len() > MAX_INFO_PLIST_BYTES {
        return None;
    }
    let bytes = fs::read(&plist_path).ok()?;
    if bytes.starts_with(b"bplist00") {
        extract_bplist_bundle_id(&bytes)
    } else {
        let text = std::str::from_utf8(&bytes).ok()?;
        extract_xml_plist_bundle_id(text)
    }
}

fn extract_xml_plist_bundle_id(text: &str) -> Option<String> {
    let key_tag = "<key>CFBundleIdentifier</key>";
    let pos = text.find(key_tag)?;
    let after = text[pos + key_tag.len()..].trim_start();
    let rest = after.strip_prefix("<string>")?;
    let end = rest.find("</string>")?;
    let val = rest[..end].trim();
    if val.is_empty() {
        None
    } else {
        Some(val.to_string())
    }
}

fn read_be_uint(bytes: &[u8]) -> Option<usize> {
    if bytes.is_empty() || bytes.len() > 8 {
        return None;
    }
    let mut val = 0u64;
    for &b in bytes {
        val = (val << 8) | (b as u64);
    }
    usize::try_from(val).ok()
}

fn bplist_read_count(bytes: &[u8], marker_low: u8, pos: usize) -> Option<(usize, usize)> {
    if marker_low != 0x0F {
        return Some((marker_low as usize, pos));
    }
    let int_marker = *bytes.get(pos)?;
    if (int_marker >> 4) != 0x1 {
        return None;
    }
    let byte_len = 1usize.checked_shl((int_marker & 0x0F) as u32)?;
    let end = pos.checked_add(1)?.checked_add(byte_len)?;
    let count = read_be_uint(bytes.get(pos + 1..end)?)?;
    Some((count, end))
}

fn bplist_read_string(
    bytes: &[u8],
    offset_table_offset: usize,
    offset_size: usize,
    num_objects: usize,
    obj_idx: usize,
) -> Option<String> {
    if obj_idx >= num_objects {
        return None;
    }
    let off_pos = offset_table_offset.checked_add(obj_idx.checked_mul(offset_size)?)?;
    let obj_off = read_be_uint(bytes.get(off_pos..off_pos.checked_add(offset_size)?)?)?;
    let marker = *bytes.get(obj_off)?;
    let kind = marker >> 4;
    let low = marker & 0x0F;
    let (count, data_start) = bplist_read_count(bytes, low, obj_off.checked_add(1)?)?;
    match kind {
        0x5 => {
            let slice = bytes.get(data_start..data_start.checked_add(count)?)?;
            std::str::from_utf8(slice).ok().map(str::to_string)
        }
        0x6 => {
            let byte_len = count.checked_mul(2)?;
            let slice = bytes.get(data_start..data_start.checked_add(byte_len)?)?;
            let units: Vec<u16> = slice
                .as_chunks::<2>()
                .0
                .iter()
                .map(|c| u16::from_be_bytes(*c))
                .collect();
            String::from_utf16(&units).ok()
        }
        _ => None,
    }
}

fn extract_bplist_bundle_id(bytes: &[u8]) -> Option<String> {
    if bytes.len() < 40 || !bytes.starts_with(b"bplist00") {
        return None;
    }
    let trailer = &bytes[bytes.len() - 32..];
    let offset_size = trailer[6] as usize;
    let ref_size = trailer[7] as usize;
    if !matches!(offset_size, 1 | 2 | 4 | 8) || !matches!(ref_size, 1 | 2 | 4 | 8) {
        return None;
    }
    let num_objects = usize::try_from(u64::from_be_bytes(trailer[8..16].try_into().ok()?)).ok()?;
    let top_object = usize::try_from(u64::from_be_bytes(trailer[16..24].try_into().ok()?)).ok()?;
    let offset_table_offset =
        usize::try_from(u64::from_be_bytes(trailer[24..32].try_into().ok()?)).ok()?;

    if top_object >= num_objects || offset_table_offset >= bytes.len() - 32 {
        return None;
    }
    let top_off_pos = offset_table_offset.checked_add(top_object.checked_mul(offset_size)?)?;
    let top_off = read_be_uint(bytes.get(top_off_pos..top_off_pos.checked_add(offset_size)?)?)?;
    let marker = *bytes.get(top_off)?;
    if (marker >> 4) != 0xD {
        return None;
    }
    let (count, refs_start) = bplist_read_count(bytes, marker & 0x0F, top_off.checked_add(1)?)?;
    let keys_byte_len = count.checked_mul(ref_size)?;
    let vals_start = refs_start.checked_add(keys_byte_len)?;
    if vals_start.checked_add(keys_byte_len)? > offset_table_offset {
        return None;
    }
    for i in 0..count {
        let k_pos = refs_start.checked_add(i.checked_mul(ref_size)?)?;
        let k_ref = read_be_uint(bytes.get(k_pos..k_pos.checked_add(ref_size)?)?)?;
        if bplist_read_string(bytes, offset_table_offset, offset_size, num_objects, k_ref)
            .as_deref()
            == Some("CFBundleIdentifier")
        {
            let v_pos = vals_start.checked_add(i.checked_mul(ref_size)?)?;
            let v_ref = read_be_uint(bytes.get(v_pos..v_pos.checked_add(ref_size)?)?)?;
            return bplist_read_string(bytes, offset_table_offset, offset_size, num_objects, v_ref);
        }
    }
    None
}

fn verify_macos_bundle(app_id: ExternalVectorAppId, bundle_path: &Path) -> bool {
    read_macos_bundle_identifier(bundle_path)
        .map(|bid| is_allowed_macos_bundle_id(app_id, &bid))
        .unwrap_or(false)
}

/// Scan macOS application roots in strict trust-priority order (e.g. `/Applications` strictly
/// before `~/Applications`), verifying `Contents/Info.plist` `CFBundleIdentifier` against an
/// explicit allowlist so lower-trust user bundles cannot spoof system applications.
pub fn detect_macos_apps_in_roots(roots: &[PathBuf]) -> Vec<DetectedVectorApp> {
    let mut best_illustrator: Option<(String, PathBuf, Option<String>)> = None;
    let mut inkscape_path: Option<PathBuf> = None;
    let mut best_affinity: Option<(String, PathBuf, Option<String>)> = None;

    for root in roots {
        let Ok(entries) = fs::read_dir(root) else {
            continue;
        };
        let mut root_illustrator: Vec<(String, PathBuf, Option<String>)> = Vec::new();
        let mut root_inkscape: Option<PathBuf> = None;
        let mut root_affinity: Vec<(String, PathBuf, Option<String>)> = Vec::new();

        for entry in entries.flatten() {
            let path = entry.path();
            let Ok(meta) = fs::symlink_metadata(&path) else {
                continue;
            };
            // Refuse symlinks pointing to arbitrary targets; accept real directories / bundles.
            if meta.file_type().is_symlink() || !meta.is_dir() {
                continue;
            }
            let Some(name) = entry.file_name().to_str().map(str::to_string) else {
                continue;
            };

            // 1. Adobe Illustrator: either `/Applications/Adobe Illustrator*.app`
            //    or Adobe Creative Cloud's subfolder `/Applications/Adobe Illustrator 2025/Adobe Illustrator.app`.
            if best_illustrator.is_none() && name.starts_with("Adobe Illustrator") {
                if name.ends_with(".app") {
                    if verify_macos_bundle(ExternalVectorAppId::Illustrator, &path) {
                        let ver = extract_version_hint(&name, "Adobe Illustrator");
                        root_illustrator.push((name, path, ver));
                    }
                } else if let Ok(sub_entries) = fs::read_dir(&path) {
                    let folder_ver = extract_version_hint(&name, "Adobe Illustrator");
                    for sub in sub_entries.flatten() {
                        let sub_path = sub.path();
                        let Ok(sub_meta) = fs::symlink_metadata(&sub_path) else {
                            continue;
                        };
                        if sub_meta.file_type().is_symlink() || !sub_meta.is_dir() {
                            continue;
                        }
                        if let Some(sub_name) = sub.file_name().to_str() {
                            if sub_name.starts_with("Adobe Illustrator")
                                && sub_name.ends_with(".app")
                                && verify_macos_bundle(ExternalVectorAppId::Illustrator, &sub_path)
                            {
                                let ver = folder_ver.clone().or_else(|| {
                                    extract_version_hint(sub_name, "Adobe Illustrator")
                                });
                                root_illustrator.push((name.clone(), sub_path, ver));
                            }
                        }
                    }
                }
            } else if inkscape_path.is_none()
                && root_inkscape.is_none()
                && name == "Inkscape.app"
                && verify_macos_bundle(ExternalVectorAppId::Inkscape, &path)
            {
                root_inkscape = Some(path);
            } else if best_affinity.is_none()
                && name.starts_with("Affinity Designer")
                && name.ends_with(".app")
                && verify_macos_bundle(ExternalVectorAppId::Affinity, &path)
            {
                let ver = extract_version_hint(&name, "Affinity Designer");
                root_affinity.push((name, path, ver));
            }
        }

        // Strict root precedence: accept newest verified version within the highest-trust root
        // that contains the app, and never let a lower-trust root (e.g. `~/Applications`) override it.
        if best_illustrator.is_none() && !root_illustrator.is_empty() {
            root_illustrator.sort_by(|a, b| a.0.cmp(&b.0));
            best_illustrator = root_illustrator.pop();
        }
        if inkscape_path.is_none() && root_inkscape.is_some() {
            inkscape_path = root_inkscape;
        }
        if best_affinity.is_none() && !root_affinity.is_empty() {
            root_affinity.sort_by(|a, b| a.0.cmp(&b.0));
            best_affinity = root_affinity.pop();
        }
    }

    vec![
        DetectedVectorApp {
            id: ExternalVectorAppId::Illustrator.as_str().to_string(),
            display_name: ExternalVectorAppId::Illustrator
                .default_display_name()
                .to_string(),
            version: best_illustrator.as_ref().and_then(|(_, _, v)| v.clone()),
            bundle_path: best_illustrator
                .as_ref()
                .map(|(_, p, _)| p.to_string_lossy().to_string()),
            installed: best_illustrator.is_some(),
        },
        DetectedVectorApp {
            id: ExternalVectorAppId::Inkscape.as_str().to_string(),
            display_name: ExternalVectorAppId::Inkscape
                .default_display_name()
                .to_string(),
            version: None,
            bundle_path: inkscape_path
                .as_ref()
                .map(|p| p.to_string_lossy().to_string()),
            installed: inkscape_path.is_some(),
        },
        DetectedVectorApp {
            id: ExternalVectorAppId::Affinity.as_str().to_string(),
            display_name: ExternalVectorAppId::Affinity
                .default_display_name()
                .to_string(),
            version: best_affinity.as_ref().and_then(|(_, _, v)| v.clone()),
            bundle_path: best_affinity
                .as_ref()
                .map(|(_, p, _)| p.to_string_lossy().to_string()),
            installed: best_affinity.is_some(),
        },
    ]
}

#[cfg(target_os = "windows")]
fn detect_windows_apps() -> Vec<DetectedVectorApp> {
    let mut roots = Vec::new();
    if let Some(pf) = std::env::var_os("ProgramFiles").filter(|v| !v.is_empty()) {
        roots.push(PathBuf::from(pf));
    } else {
        roots.push(PathBuf::from(r"C:\Program Files"));
    }

    let mut illustrator_candidates: Vec<(String, PathBuf, Option<String>)> = Vec::new();
    let mut inkscape_path: Option<PathBuf> = None;
    let mut affinity_candidates: Vec<(String, PathBuf, Option<String>)> = Vec::new();

    for root in &roots {
        let adobe_dir = root.join("Adobe");
        if let Ok(entries) = fs::read_dir(&adobe_dir) {
            for entry in entries.flatten() {
                if let Some(name) = entry.file_name().to_str().map(str::to_string) {
                    if name.starts_with("Adobe Illustrator") {
                        let exe = entry
                            .path()
                            .join("Support Files")
                            .join("Contents")
                            .join("Windows")
                            .join("Illustrator.exe");
                        if exe.is_file() {
                            let ver = extract_version_hint(&name, "Adobe Illustrator");
                            illustrator_candidates.push((name, exe, ver));
                        }
                    }
                }
            }
        }

        let ink_exe = root.join("Inkscape").join("bin").join("inkscape.exe");
        if ink_exe.is_file() && inkscape_path.is_none() {
            inkscape_path = Some(ink_exe);
        }

        let aff_dir = root.join("Affinity");
        if let Ok(entries) = fs::read_dir(&aff_dir) {
            for entry in entries.flatten() {
                if let Some(name) = entry.file_name().to_str().map(str::to_string) {
                    if name.starts_with("Designer") {
                        let exe = entry.path().join("Designer.exe");
                        if exe.is_file() {
                            let ver = extract_version_hint(&name, "Designer");
                            affinity_candidates.push((name, exe, ver));
                        }
                    }
                }
            }
        }
    }

    illustrator_candidates.sort_by(|a, b| a.0.cmp(&b.0));
    let best_illustrator = illustrator_candidates.pop();

    affinity_candidates.sort_by(|a, b| a.0.cmp(&b.0));
    let best_affinity = affinity_candidates.pop();

    vec![
        DetectedVectorApp {
            id: ExternalVectorAppId::Illustrator.as_str().to_string(),
            display_name: ExternalVectorAppId::Illustrator
                .default_display_name()
                .to_string(),
            version: best_illustrator.as_ref().and_then(|(_, _, v)| v.clone()),
            bundle_path: best_illustrator
                .as_ref()
                .map(|(_, p, _)| p.to_string_lossy().to_string()),
            installed: best_illustrator.is_some(),
        },
        DetectedVectorApp {
            id: ExternalVectorAppId::Inkscape.as_str().to_string(),
            display_name: ExternalVectorAppId::Inkscape
                .default_display_name()
                .to_string(),
            version: None,
            bundle_path: inkscape_path
                .as_ref()
                .map(|p| p.to_string_lossy().to_string()),
            installed: inkscape_path.is_some(),
        },
        DetectedVectorApp {
            id: ExternalVectorAppId::Affinity.as_str().to_string(),
            display_name: ExternalVectorAppId::Affinity
                .default_display_name()
                .to_string(),
            version: best_affinity.as_ref().and_then(|(_, _, v)| v.clone()),
            bundle_path: best_affinity
                .as_ref()
                .map(|(_, p, _)| p.to_string_lossy().to_string()),
            installed: best_affinity.is_some(),
        },
    ]
}

/// Inspect trusted Linux executable paths using `symlink_metadata` (never follows symlinks
/// and never searches untrusted `$PATH`).
#[cfg(unix)]
pub fn detect_linux_inkscape_in_trusted_paths(candidates: &[PathBuf]) -> Option<PathBuf> {
    use std::os::unix::fs::PermissionsExt;

    candidates.iter().find_map(|candidate| {
        if let Some(parent) = candidate.parent() {
            let pmeta = fs::symlink_metadata(parent).ok()?;
            if pmeta.file_type().is_symlink() || !pmeta.is_dir() {
                return None;
            }
        }
        let meta = fs::symlink_metadata(candidate).ok()?;
        if !meta.file_type().is_symlink()
            && meta.is_file()
            && (meta.permissions().mode() & 0o111 != 0)
        {
            Some(candidate.clone())
        } else {
            None
        }
    })
}

#[cfg(all(unix, not(target_os = "macos")))]
fn detect_linux_apps() -> Vec<DetectedVectorApp> {
    // Strictly trusted system directories only: never search untrusted `$PATH` or follow symlinks.
    let trusted_candidates: Vec<PathBuf> = vec![
        PathBuf::from("/usr/bin/inkscape"),
        PathBuf::from("/usr/local/bin/inkscape"),
        PathBuf::from("/opt/inkscape/bin/inkscape"),
        PathBuf::from("/opt/bin/inkscape"),
        PathBuf::from("/snap/bin/inkscape"),
    ];

    let inkscape_bin = detect_linux_inkscape_in_trusted_paths(&trusted_candidates);

    vec![
        DetectedVectorApp {
            id: ExternalVectorAppId::Illustrator.as_str().to_string(),
            display_name: ExternalVectorAppId::Illustrator
                .default_display_name()
                .to_string(),
            version: None,
            bundle_path: None,
            installed: false,
        },
        DetectedVectorApp {
            id: ExternalVectorAppId::Inkscape.as_str().to_string(),
            display_name: ExternalVectorAppId::Inkscape
                .default_display_name()
                .to_string(),
            version: None,
            bundle_path: inkscape_bin
                .as_ref()
                .map(|p| p.to_string_lossy().to_string()),
            installed: inkscape_bin.is_some(),
        },
        DetectedVectorApp {
            id: ExternalVectorAppId::Affinity.as_str().to_string(),
            display_name: ExternalVectorAppId::Affinity
                .default_display_name()
                .to_string(),
            version: None,
            bundle_path: None,
            installed: false,
        },
    ]
}

/// Detect installed external vector applications strictly from standard OS installation paths.
/// Never executes a shell or accepts arbitrary user paths.
#[tauri::command]
pub fn detect_external_vector_apps() -> Vec<DetectedVectorApp> {
    #[cfg(target_os = "macos")]
    {
        let mut roots = vec![PathBuf::from("/Applications")];
        if let Some(home) = std::env::var_os("HOME").filter(|h| !h.is_empty()) {
            roots.push(PathBuf::from(home).join("Applications"));
        }
        detect_macos_apps_in_roots(&roots)
    }
    #[cfg(target_os = "windows")]
    {
        detect_windows_apps()
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        detect_linux_apps()
    }
}

/// Build the explicit `(program, args)` launch specification for a verified external app.
/// Uses explicit argv passing with zero shell interpolation.
pub fn build_launch_command_spec(
    app: &DetectedVectorApp,
    svg_path: &Path,
) -> Result<(PathBuf, Vec<OsString>), String> {
    let _ = ExternalVectorAppId::from_allowlist(&app.id)?;
    let bundle_path = app
        .bundle_path
        .as_deref()
        .filter(|p| !p.is_empty() && app.installed)
        .ok_or_else(|| format!("{} is not installed on this machine", app.display_name))?;

    #[cfg(target_os = "macos")]
    {
        let open_bin = PathBuf::from("/usr/bin/open");
        let args = vec![
            OsString::from("-a"),
            OsString::from(bundle_path),
            OsString::from("--"),
            svg_path.as_os_str().to_os_string(),
        ];
        Ok((open_bin, args))
    }

    #[cfg(target_os = "windows")]
    {
        Ok((
            PathBuf::from(bundle_path),
            vec![svg_path.as_os_str().to_os_string()],
        ))
    }

    #[cfg(all(unix, not(target_os = "macos")))]
    {
        Ok((
            PathBuf::from(bundle_path),
            vec![OsString::from("--"), svg_path.as_os_str().to_os_string()],
        ))
    }
}

/// Enforce Privacy Shield R-18 policy for external app handoff and append a metadata-only
/// audit record to `privacy-audit.jsonl`.
pub fn enforce_handoff_privacy(
    tier: PrivacyTier,
    app_id: ExternalVectorAppId,
    audit_dir: Option<&Path>,
) -> Result<(), String> {
    if tier == PrivacyTier::AirgappedLocalOnly {
        if let Some(dir) = audit_dir {
            let _ = append_privacy_audit_log(
                dir,
                &PrivacyAuditRecord {
                    timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                    tier,
                    action: format!("external_handoff:{}", app_id.as_str()),
                    outcome: "PRIVACY_AIRGAP_HANDOFF_BLOCKED".to_string(),
                },
            );
        }
        return Err(format!(
            "PRIVACY_AIRGAP_HANDOFF_BLOCKED: external handoff to {} is blocked under airgapped_local_only privacy mode",
            app_id.default_display_name()
        ));
    }
    Ok(())
}

/// Safely write a firewall-sanitized Illustrator-scaled `.svg` atomically to the private `0700`
/// handoff folder and open it in the allowlisted external vector editor using explicit argv
/// (zero shell injection), gated by Privacy Shield (`PrivacyTier`) with audit logging.
pub fn handoff_svg_to_external_app_with_privacy(
    tier: PrivacyTier,
    audit_dir: Option<&Path>,
    app_id: &str,
    svg_content: &str,
    file_stem: &str,
) -> Result<HandoffResult, String> {
    let allowed = ExternalVectorAppId::from_allowlist(app_id)?;
    enforce_handoff_privacy(tier, allowed, audit_dir)?;

    let sanitized = sanitize_and_validate(svg_content, &handoff_svg_firewall_config())
        .map_err(|e| format!("SVG security firewall rejected handoff payload: {e}"))?;

    let detected = detect_external_vector_apps();
    let app = detected
        .into_iter()
        .find(|candidate| candidate.id == allowed.as_str())
        .ok_or_else(|| format!("external app '{}' is not supported on this OS", allowed.as_str()))?;

    if !app.installed || app.bundle_path.is_none() {
        return Err(format!(
            "{} was not found in standard system application folders",
            app.display_name
        ));
    }

    let handoff_dir = default_handoff_dir()?;
    let (svg_path, byte_len) =
        write_handoff_svg_atomic(&handoff_dir, &sanitized.clean_xml, file_stem)?;
    let (program, args) = build_launch_command_spec(&app, &svg_path)?;

    #[cfg_attr(not(target_os = "macos"), allow(unused_mut))]
    let mut child = Command::new(&program)
        .args(&args)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|e| format!("failed to launch {}: {e}", app.display_name))?;

    // On macOS `/usr/bin/open` exits immediately after handing off to LaunchServices; check exit status.
    #[cfg(target_os = "macos")]
    {
        let status = child
            .wait()
            .map_err(|e| format!("failed while waiting for macOS LaunchServices handoff: {e}"))?;
        if !status.success() {
            return Err(format!(
                "{} handoff exited with status {}",
                app.display_name, status
            ));
        }
    }

    #[cfg(not(target_os = "macos"))]
    {
        reap_detached_child(child);
    }

    if let Some(dir) = audit_dir {
        let _ = append_privacy_audit_log(
            dir,
            &PrivacyAuditRecord {
                timestamp_utc: format_utc_rfc3339(SystemTime::now()),
                tier,
                action: format!("external_handoff:{}", allowed.as_str()),
                outcome: "allowed".to_string(),
            },
        );
    }

    Ok(HandoffResult {
        app_id: app.id,
        display_name: app.display_name,
        svg_path: svg_path.to_string_lossy().to_string(),
        byte_len,
        launched: true,
    })
}

/// Reap a detached non-macOS external editor child process on a lightweight background waiter
/// thread so Linux never leaks `<defunct>` zombie processes (`R13 MINOR-5`).
#[cfg(any(not(target_os = "macos"), test))]
pub(crate) fn reap_detached_child(mut child: std::process::Child) {
    let _ = std::thread::Builder::new()
        .name("figsmith-handoff-reaper".to_string())
        .spawn(move || {
            let _ = child.wait();
        });
}

/// Convenience wrapper using environment-derived privacy tier and default audit directory.
pub fn handoff_svg_to_external_app(
    app_id: &str,
    svg_content: &str,
    file_stem: &str,
) -> Result<HandoffResult, String> {
    let tier = PrivacyTier::from_env_fail_closed();
    let audit_dir = default_figsmith_dir().ok();
    handoff_svg_to_external_app_with_privacy(
        tier,
        audit_dir.as_deref(),
        app_id,
        svg_content,
        file_stem,
    )
}

/// Tauri v2 IPC command wrapper gated by authoritative `PrivacyState` and offloaded via `spawn_blocking`.
#[tauri::command]
pub async fn interop_handoff_svg_to_external_app(
    privacy: tauri::State<'_, PrivacyState>,
    app_id: String,
    svg_content: String,
    file_stem: String,
) -> Result<HandoffResult, String> {
    let tier = privacy.get().map_err(|e| e.to_string())?;
    let audit_dir = default_figsmith_dir().ok();
    tauri::async_runtime::spawn_blocking(move || {
        handoff_svg_to_external_app_with_privacy(
            tier,
            audit_dir.as_deref(),
            &app_id,
            &svg_content,
            &file_stem,
        )
    })
    .await
    .map_err(|e| format!("Handoff worker failed: {e}"))?
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    const SAMPLE_SVG: &str = r##"<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="66mm" viewBox="0 0 252.283 187.087">
  <g id="Layer_1"><rect width="20" height="20" fill="#DE7454"/></g>
</svg>"##;

    #[test]
    fn sanitize_file_stem_rejects_traversal_null_bytes_and_empty() {
        for bad in [
            "",
            "   ",
            "../evil",
            "..\\evil",
            "foo/bar",
            "foo\\bar",
            "a..b",
            ".hidden",
            "..",
            "fig\0evil",
            "fig\nevil",
            "fig\revil",
            "C:evil",
            "---",
            "___",
            "!!!",
            "CON",
            "con",
            "PRN",
            "AUX",
            "NUL",
            "COM1",
            "com9",
            "LPT1",
            "lpt9",
            "CON.svg",
        ] {
            let res = sanitize_file_stem(bad);
            assert!(
                res.is_err(),
                "expected sanitize_file_stem({bad:?}) to be rejected, got {res:?}"
            );
        }
    }

    #[test]
    fn sanitize_file_stem_accepts_and_normalizes_valid_stems_with_64_char_cap() {
        assert_eq!(sanitize_file_stem("fig_01-final").unwrap(), "fig_01-final");
        assert_eq!(
            sanitize_file_stem("Figure 1 - MAPK Signaling").unwrap(),
            "Figure-1-MAPK-Signaling"
        );
        assert_eq!(sanitize_file_stem("-leading-dash").unwrap(), "leading-dash");

        let long_input = "a".repeat(120);
        let sanitized = sanitize_file_stem(&long_input).unwrap();
        assert_eq!(sanitized.len(), MAX_FILE_STEM_LEN);
        assert!(sanitized.chars().all(|c| c == 'a'));
    }

    #[test]
    fn app_id_allowlist_enforces_exact_three_editors() {
        assert_eq!(
            ExternalVectorAppId::from_allowlist("illustrator").unwrap(),
            ExternalVectorAppId::Illustrator
        );
        assert_eq!(
            ExternalVectorAppId::from_allowlist("inkscape").unwrap(),
            ExternalVectorAppId::Inkscape
        );
        assert_eq!(
            ExternalVectorAppId::from_allowlist("affinity").unwrap(),
            ExternalVectorAppId::Affinity
        );

        for forbidden in [
            "",
            "Illustrator",
            "illustrator; rm -rf /",
            "/Applications/Calculator.app",
            "bash",
            "sh",
            "open",
            "../illustrator",
            "illustrator\0",
        ] {
            assert!(
                ExternalVectorAppId::from_allowlist(forbidden).is_err(),
                "expected app_id {forbidden:?} to be rejected"
            );
            assert!(
                handoff_svg_to_external_app(forbidden, SAMPLE_SVG, "figure_1").is_err(),
                "expected handoff with forbidden app_id {forbidden:?} to fail"
            );
        }
    }

    #[test]
    fn validate_svg_payload_enforces_size_cap_and_svg_root() {
        assert!(validate_svg_payload(SAMPLE_SVG).is_ok());
        assert!(validate_svg_payload("").is_err());
        assert!(validate_svg_payload("   ").is_err());
        assert!(validate_svg_payload("<html>not svg</html>").is_err());
        assert!(validate_svg_payload("<svg>\0</svg>").is_err());

        // Allocate just over 64 MiB and confirm rejection.
        let mut oversized = String::with_capacity(MAX_HANDOFF_SVG_BYTES + 16);
        oversized.push_str("<svg>");
        oversized.extend(std::iter::repeat_n(' ', MAX_HANDOFF_SVG_BYTES));
        oversized.push_str("</svg>");
        assert!(oversized.len() > MAX_HANDOFF_SVG_BYTES);
        assert!(validate_svg_payload(&oversized).is_err());
    }

    #[test]
    fn atomic_write_enforces_0700_dir_and_0600_file_permissions_and_replaces_cleanly() {
        let tmp = tempdir().unwrap();
        let handoff_dir = tmp.path().join(HANDOFF_DIR_NAME);

        let (path1, len1) =
            write_handoff_svg_atomic(&handoff_dir, SAMPLE_SVG, "Figure 1 Pathway").unwrap();
        assert_eq!(len1, SAMPLE_SVG.len());
        assert_eq!(
            path1.file_name().unwrap().to_str().unwrap(),
            "Figure-1-Pathway.svg"
        );
        assert_eq!(fs::read_to_string(&path1).unwrap(), SAMPLE_SVG);

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let dir_mode = fs::metadata(&handoff_dir).unwrap().permissions().mode() & 0o777;
            assert_eq!(dir_mode, 0o700, "handoff directory must be owner-only 0700");
            let file_mode = fs::metadata(&path1).unwrap().permissions().mode() & 0o777;
            assert_eq!(file_mode, 0o600, "handoff SVG file must be owner-only 0600");
        }

        // Overwrite atomically and confirm no leftover .tmp-* files remain.
        let updated_svg = "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"10mm\" height=\"10mm\"></svg>";
        let (path2, len2) =
            write_handoff_svg_atomic(&handoff_dir, updated_svg, "Figure 1 Pathway").unwrap();
        assert_eq!(path1, path2);
        assert_eq!(len2, updated_svg.len());
        assert_eq!(fs::read_to_string(&path2).unwrap(), updated_svg);

        let leftover_temps: Vec<_> = fs::read_dir(&handoff_dir)
            .unwrap()
            .flatten()
            .filter(|e| e.file_name().to_string_lossy().starts_with(".tmp-"))
            .collect();
        assert!(leftover_temps.is_empty(), "atomic rename must leave zero temp files");
    }

    #[cfg(unix)]
    #[test]
    fn atomic_write_refuses_symlinked_directory_or_target() {
        use std::os::unix::fs::symlink;

        let tmp = tempdir().unwrap();
        let real_dir = tmp.path().join("real");
        fs::create_dir_all(&real_dir).unwrap();
        let linked_dir = tmp.path().join("linked-handoff");
        symlink(&real_dir, &linked_dir).unwrap();

        assert!(write_handoff_svg_atomic(&linked_dir, SAMPLE_SVG, "fig1").is_err());

        // Also refuse overwriting a symlinked SVG target inside a real dir.
        let safe_dir = tmp.path().join("safe-handoff");
        ensure_private_handoff_dir(&safe_dir).unwrap();
        let decoy = tmp.path().join("decoy.txt");
        fs::write(&decoy, "do not clobber").unwrap();
        symlink(&decoy, safe_dir.join("fig1.svg")).unwrap();

        assert!(write_handoff_svg_atomic(&safe_dir, SAMPLE_SVG, "fig1").is_err());
        assert_eq!(fs::read_to_string(&decoy).unwrap(), "do not clobber");
    }

    fn write_mock_plist(app_bundle: &Path, bundle_id: &str) {
        let contents = app_bundle.join("Contents");
        fs::create_dir_all(&contents).unwrap();
        let xml = format!(
            r#"<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleIdentifier</key>
  <string>{bundle_id}</string>
</dict></plist>"#
        );
        fs::write(contents.join("Info.plist"), xml).unwrap();
    }

    #[test]
    fn detect_macos_apps_in_roots_discovers_nested_adobe_and_prefers_newest_version() {
        let tmp = tempdir().unwrap();
        let apps = tmp.path().join("Applications");
        let ai_2024 = apps.join("Adobe Illustrator 2024/Adobe Illustrator.app");
        let ai_2026 = apps.join("Adobe Illustrator 2026/Adobe Illustrator.app");
        let ink_app = apps.join("Inkscape.app");
        let aff_app = apps.join("Affinity Designer 2.app");
        write_mock_plist(&ai_2024, "com.adobe.illustrator");
        write_mock_plist(&ai_2026, "com.adobe.illustrator");
        write_mock_plist(&ink_app, "org.inkscape.Inkscape");
        write_mock_plist(&aff_app, "com.seriflabs.affinitydesigner2");

        let detected = detect_macos_apps_in_roots(std::slice::from_ref(&apps));
        assert_eq!(detected.len(), 3);

        let ai = detected.iter().find(|a| a.id == "illustrator").unwrap();
        assert!(ai.installed);
        assert_eq!(ai.version.as_deref(), Some("2026"));
        assert!(ai
            .bundle_path
            .as_deref()
            .unwrap()
            .ends_with("Adobe Illustrator 2026/Adobe Illustrator.app"));

        let ink = detected.iter().find(|a| a.id == "inkscape").unwrap();
        assert!(ink.installed);
        assert!(ink.bundle_path.as_deref().unwrap().ends_with("Inkscape.app"));

        let aff = detected.iter().find(|a| a.id == "affinity").unwrap();
        assert!(aff.installed);
        assert_eq!(aff.version.as_deref(), Some("2"));

        // Verify explicit zero-shell argv launch spec.
        let svg_path = Path::new("/Users/tester/Library/Caches/org.figsmith.desktop/figsmith-handoff/fig1.svg");
        let (prog, args) = build_launch_command_spec(ai, svg_path).unwrap();
        #[cfg(target_os = "macos")]
        {
            assert_eq!(prog, PathBuf::from("/usr/bin/open"));
            assert_eq!(
                args,
                vec![
                    OsString::from("-a"),
                    OsString::from(ai.bundle_path.as_deref().unwrap()),
                    OsString::from("--"),
                    OsString::from(svg_path),
                ]
            );
        }
        #[cfg(not(target_os = "macos"))]
        {
            assert_eq!(prog, PathBuf::from(ai.bundle_path.as_deref().unwrap()));
            assert!(args.iter().any(|a| a == svg_path.as_os_str()));
        }
    }

    #[test]
    fn detect_macos_apps_prioritizes_system_root_and_rejects_spoofed_bundle_ids() {
        let tmp = tempdir().unwrap();
        let sys_apps = tmp.path().join("sys-Applications");
        let user_apps = tmp.path().join("user-Applications");

        // System root has real Illustrator 2024; user root tries to hijack with Illustrator 9999
        let sys_ai = sys_apps.join("Adobe Illustrator 2024/Adobe Illustrator.app");
        let user_ai_hijack = user_apps.join("Adobe Illustrator 9999.app");
        write_mock_plist(&sys_ai, "com.adobe.illustrator");
        write_mock_plist(&user_ai_hijack, "com.adobe.illustrator");

        // User root also tries a spoofed Inkscape with wrong bundle ID and missing Info.plist
        let spoof_ink = user_apps.join("Inkscape.app");
        write_mock_plist(&spoof_ink, "com.evil.trojan");
        let no_plist_aff = user_apps.join("Affinity Designer 2.app");
        fs::create_dir_all(&no_plist_aff).unwrap();

        let detected = detect_macos_apps_in_roots(&[sys_apps, user_apps]);
        let ai = detected.iter().find(|a| a.id == "illustrator").unwrap();
        assert!(ai.installed);
        assert_eq!(ai.version.as_deref(), Some("2024"));
        assert!(ai.bundle_path.as_deref().unwrap().contains("sys-Applications"));

        let ink = detected.iter().find(|a| a.id == "inkscape").unwrap();
        assert!(!ink.installed, "spoofed bundle ID must be rejected");

        let aff = detected.iter().find(|a| a.id == "affinity").unwrap();
        assert!(!aff.installed, "bundle without Info.plist must be rejected");
    }

    #[cfg(unix)]
    #[test]
    fn linux_trusted_detection_rejects_symlinks_and_accepts_real_executable() {
        use std::os::unix::fs::{symlink, PermissionsExt};

        let tmp = tempdir().unwrap();
        let real_bin = tmp.path().join("real-inkscape");
        fs::write(&real_bin, "#!/bin/sh\n").unwrap();
        fs::set_permissions(&real_bin, fs::Permissions::from_mode(0o755)).unwrap();

        let sym_bin = tmp.path().join("sym-inkscape");
        symlink(&real_bin, &sym_bin).unwrap();

        // Symlink candidate must be ignored even though target is executable
        assert_eq!(
            detect_linux_inkscape_in_trusted_paths(std::slice::from_ref(&sym_bin)),
            None
        );
        // Real executable candidate passes
        assert_eq!(
            detect_linux_inkscape_in_trusted_paths(&[sym_bin, real_bin.clone()]),
            Some(real_bin)
        );
    }

    #[test]
    fn airgap_blocks_handoff_with_audit_log_and_firewall_blocks_xss_and_cleanup_removes_files() {
        let tmp = tempdir().unwrap();

        // 1. Air-gapped privacy tier hard-blocks handoff and writes audit entry
        let err = handoff_svg_to_external_app_with_privacy(
            PrivacyTier::AirgappedLocalOnly,
            Some(tmp.path()),
            "illustrator",
            SAMPLE_SVG,
            "fig1",
        )
        .unwrap_err();
        assert!(
            err.contains("PRIVACY_AIRGAP_HANDOFF_BLOCKED"),
            "unexpected error: {err}"
        );
        let audit = fs::read_to_string(tmp.path().join("privacy-audit.jsonl"))
            .expect("privacy-audit.jsonl created");
        assert!(audit.contains("PRIVACY_AIRGAP_HANDOFF_BLOCKED"));
        assert!(audit.contains("external_handoff:illustrator"));

        // 2. Hostile SVG rejected by firewall before writing
        let hostile_svg = r#"<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>"#;
        assert!(validate_svg_payload(hostile_svg).is_err());

        // 3. Cleanup removes handoff SVGs cleanly
        let hdir = tmp.path().join(HANDOFF_DIR_NAME);
        let (written, _) = write_handoff_svg_atomic(&hdir, SAMPLE_SVG, "fig-clean").unwrap();
        assert!(written.is_file());
        cleanup_handoff_dir_at(&hdir);
        assert!(!written.exists());
    }

    #[cfg(unix)]
    #[test]
    fn r13_minor5_reap_detached_child_prevents_zombie_process() {
        let child = Command::new("/bin/true")
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn /bin/true");
        let pid = child.id();
        reap_detached_child(child);

        // Poll up to 2s for the reaper thread to wait() the exited child so it leaves no zombie.
        let mut reaped = false;
        for _ in 0..80 {
            if !figsmith_cli::biosuite_client::is_pid_alive(pid) {
                reaped = true;
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(25));
        }
        assert!(reaped, "detached child pid {pid} was not reaped (zombie leak)");
    }
}
