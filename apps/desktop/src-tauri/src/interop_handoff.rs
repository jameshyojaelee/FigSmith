//! Safe Native Desktop Design-Tool Handoff (Zero Shell Injection).
//!
//! Discovers installed external vector editors (`Adobe Illustrator`, `Inkscape`, `Affinity Designer`)
//! strictly from standard OS installation paths, validates and sanitizes figure file stems against
//! path traversal / null bytes / flag injection, atomically writes Illustrator-scaled `.svg` files
//! into a private owner-only `0700` handoff folder (`<= 64 MiB`), and launches the verified app via
//! `std::process::Command` with an explicit argument list (zero shell interpolation, zero network
//! sockets — fully compatible with Privacy Shield `airgapped_local_only`).

use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::atomic::{AtomicU64, Ordering};

/// Maximum accepted SVG handoff payload size (64 MiB).
pub const MAX_HANDOFF_SVG_BYTES: usize = 64 * 1024 * 1024;

/// Maximum sanitized file stem length (characters).
pub const MAX_FILE_STEM_LEN: usize = 64;

/// Dedicated subdirectory name inside the user's cache/runtime directory.
pub const HANDOFF_DIR_NAME: &str = "figsmith-handoff";

static ATOMIC_TEMP_COUNTER: AtomicU64 = AtomicU64::new(1);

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

/// Validate and sanitize a user-supplied figure stem before forming `<stem>.svg`.
///
/// Rejects path traversal (`..`, `/`, `\`), Windows drive/stream markers (`:`), null bytes /
/// control characters, leading dots, empty strings, and stems without any alphanumeric characters.
/// Spaces are normalized to `-`, remaining characters are strictly restricted to `[A-Za-z0-9_-]`,
/// leading dashes are stripped (preventing CLI flag injection), and length is capped at 64 chars.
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

    // Defense-in-depth post-condition assertions.
    debug_assert!(out.len() <= MAX_FILE_STEM_LEN);
    debug_assert!(out
        .chars()
        .all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_'));
    debug_assert!(!out.starts_with('-') && !out.starts_with('.'));

    Ok(out)
}

/// Validate SVG payload size and basic well-formedness prior to writing to disk.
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
    Ok(())
}

/// Resolve the default private handoff directory (`.../figsmith-handoff`) inside the user's
/// local cache/app temp area.
pub fn default_handoff_dir() -> PathBuf {
    #[cfg(target_os = "macos")]
    {
        if let Some(home) = std::env::var_os("HOME").filter(|h| !h.is_empty()) {
            return PathBuf::from(home)
                .join("Library")
                .join("Caches")
                .join("org.figsmith.desktop")
                .join(HANDOFF_DIR_NAME);
        }
    }
    #[cfg(target_os = "windows")]
    {
        if let Some(local) = std::env::var_os("LOCALAPPDATA").filter(|v| !v.is_empty()) {
            return PathBuf::from(local)
                .join("FigSmith")
                .join(HANDOFF_DIR_NAME);
        }
    }
    #[cfg(all(unix, not(target_os = "macos")))]
    {
        if let Some(xdg_runtime) = std::env::var_os("XDG_RUNTIME_DIR").filter(|v| !v.is_empty()) {
            let p = PathBuf::from(xdg_runtime);
            if p != Path::new("/tmp") && !p.starts_with("/tmp/") && !p.starts_with("/var/tmp") {
                return p.join(HANDOFF_DIR_NAME);
            }
        }
        if let Some(xdg_cache) = std::env::var_os("XDG_CACHE_HOME").filter(|v| !v.is_empty()) {
            return PathBuf::from(xdg_cache)
                .join("figsmith")
                .join(HANDOFF_DIR_NAME);
        }
        if let Some(home) = std::env::var_os("HOME").filter(|h| !h.is_empty()) {
            return PathBuf::from(home)
                .join(".cache")
                .join("figsmith")
                .join(HANDOFF_DIR_NAME);
        }
    }

    std::env::temp_dir().join(HANDOFF_DIR_NAME)
}

/// Ensure `dir` exists as a non-symlink directory with owner-only `0700` permissions on Unix.
pub fn ensure_private_handoff_dir(dir: &Path) -> Result<(), String> {
    if let Ok(meta) = fs::symlink_metadata(dir) {
        if meta.file_type().is_symlink() {
            return Err(format!(
                "refusing to use symlinked handoff directory '{}'",
                dir.display()
            ));
        }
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
        fs::set_permissions(dir, fs::Permissions::from_mode(0o700)).map_err(|e| {
            format!(
                "failed to enforce 0700 permissions on handoff directory '{}': {e}",
                dir.display()
            )
        })?;
        let verified = fs::symlink_metadata(dir).map_err(|e| {
            format!(
                "failed to verify handoff directory '{}': {e}",
                dir.display()
            )
        })?;
        if verified.file_type().is_symlink() || !verified.is_dir() {
            return Err(format!(
                "handoff directory '{}' failed security verification",
                dir.display()
            ));
        }
    }

    Ok(())
}

/// Atomically write `svg_content` into `handoff_dir/<sanitized_stem>.svg` with `0600` file
/// permissions (inside a verified `0700` directory).
pub fn write_handoff_svg_atomic(
    handoff_dir: &Path,
    svg_content: &str,
    file_stem: &str,
) -> Result<(PathBuf, usize), String> {
    let safe_stem = sanitize_file_stem(file_stem)?;
    validate_svg_payload(svg_content)?;
    ensure_private_handoff_dir(handoff_dir)?;

    let final_path = handoff_dir.join(format!("{safe_stem}.svg"));
    if let Ok(meta) = fs::symlink_metadata(&final_path) {
        if meta.file_type().is_symlink() {
            return Err(format!(
                "refusing to overwrite symlink at '{}'",
                final_path.display()
            ));
        }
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
        f.write_all(svg_content.as_bytes())?;
        f.sync_all()?;
        Ok(())
    })();

    if let Err(err) = write_res {
        let _ = fs::remove_file(&tmp_path);
        return Err(format!("failed to write handoff SVG atomically: {err}"));
    }

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if let Err(err) = fs::set_permissions(&tmp_path, fs::Permissions::from_mode(0o600)) {
            let _ = fs::remove_file(&tmp_path);
            return Err(format!("failed to set 0600 permissions on handoff SVG: {err}"));
        }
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

/// Scan macOS application roots (e.g. `/Applications`, `~/Applications`) for supported `.app` bundles.
pub fn detect_macos_apps_in_roots(roots: &[PathBuf]) -> Vec<DetectedVectorApp> {
    let mut illustrator_candidates: Vec<(String, PathBuf, Option<String>)> = Vec::new();
    let mut inkscape_path: Option<PathBuf> = None;
    let mut affinity_candidates: Vec<(String, PathBuf, Option<String>)> = Vec::new();

    for root in roots {
        let Ok(entries) = fs::read_dir(root) else {
            continue;
        };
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
            if name.starts_with("Adobe Illustrator") {
                if name.ends_with(".app") {
                    let ver = extract_version_hint(&name, "Adobe Illustrator");
                    illustrator_candidates.push((name, path, ver));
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
                            {
                                let ver = folder_ver
                                    .clone()
                                    .or_else(|| extract_version_hint(sub_name, "Adobe Illustrator"));
                                illustrator_candidates.push((name.clone(), sub_path, ver));
                            }
                        }
                    }
                }
            } else if name == "Inkscape.app" && inkscape_path.is_none() {
                inkscape_path = Some(path);
            } else if name.starts_with("Affinity Designer") && name.ends_with(".app") {
                let ver = extract_version_hint(&name, "Affinity Designer");
                affinity_candidates.push((name, path, ver));
            }
        }
    }

    // Prefer highest-sorting version string (e.g. "Adobe Illustrator 2026" > "Adobe Illustrator 2024").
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

#[cfg(all(unix, not(target_os = "macos")))]
fn detect_linux_apps() -> Vec<DetectedVectorApp> {
    use std::os::unix::fs::PermissionsExt;

    let mut search_paths: Vec<PathBuf> = vec![
        PathBuf::from("/usr/bin/inkscape"),
        PathBuf::from("/usr/local/bin/inkscape"),
        PathBuf::from("/snap/bin/inkscape"),
        PathBuf::from("/var/lib/flatpak/exports/bin/org.inkscape.Inkscape"),
    ];
    if let Some(path_var) = std::env::var_os("PATH") {
        for dir in std::env::split_paths(&path_var) {
            if !dir.as_os_str().is_empty() {
                search_paths.push(dir.join("inkscape"));
            }
        }
    }

    let inkscape_bin = search_paths.into_iter().find(|candidate| {
        fs::metadata(candidate)
            .map(|m| m.is_file() && (m.permissions().mode() & 0o111 != 0))
            .unwrap_or(false)
    });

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

/// Safely write an Illustrator-scaled `.svg` atomically to the private `0700` handoff folder and
/// open it in the allowlisted external vector editor using explicit argv (zero shell injection,
/// zero network access).
pub fn handoff_svg_to_external_app(
    app_id: &str,
    svg_content: &str,
    file_stem: &str,
) -> Result<HandoffResult, String> {
    let allowed = ExternalVectorAppId::from_allowlist(app_id)?;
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

    let handoff_dir = default_handoff_dir();
    let (svg_path, byte_len) = write_handoff_svg_atomic(&handoff_dir, svg_content, file_stem)?;
    let (program, args) = build_launch_command_spec(&app, &svg_path)?;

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
        let _ = &mut child;
    }

    Ok(HandoffResult {
        app_id: app.id,
        display_name: app.display_name,
        svg_path: svg_path.to_string_lossy().to_string(),
        byte_len,
        launched: true,
    })
}

/// Tauri v2 IPC command wrapper around [`handoff_svg_to_external_app`].
#[tauri::command]
pub fn interop_handoff_svg_to_external_app(
    app_id: String,
    svg_content: String,
    file_stem: String,
) -> Result<HandoffResult, String> {
    handoff_svg_to_external_app(&app_id, &svg_content, &file_stem)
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

    #[test]
    fn detect_macos_apps_in_roots_discovers_nested_adobe_and_prefers_newest_version() {
        let tmp = tempdir().unwrap();
        let apps = tmp.path().join("Applications");
        fs::create_dir_all(apps.join("Adobe Illustrator 2024/Adobe Illustrator.app")).unwrap();
        fs::create_dir_all(apps.join("Adobe Illustrator 2026/Adobe Illustrator.app")).unwrap();
        fs::create_dir_all(apps.join("Inkscape.app")).unwrap();
        fs::create_dir_all(apps.join("Affinity Designer 2.app")).unwrap();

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
}
