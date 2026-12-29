//! Workspace grant, R-03 sidecar cache and atomic file replacement.
//!
//! Every MCP file argument is a workspace-relative path validated by the Scene §7 `$defs.file`
//! rules (core `is_valid_workspace_file`), resolved strictly inside one explicitly granted root,
//! with symlink components refused. Writes go to an owner-only sibling temp file, fsync, then
//! atomic rename. Existing files are never overwritten without the caller's explicit consent.

use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::{Component, Path, PathBuf};

use figsmith_core::schema::{is_valid_workspace_file, HashHex};
use figsmith_core::{sha256_hex, Failure, FailureCode};

/// The single granted workspace root.
#[derive(Debug, Clone)]
pub struct Workspace {
    root: PathBuf,
}

fn forbidden(pointer: &str) -> Failure {
    Failure::new(FailureCode::Forbidden, pointer)
}

impl Workspace {
    pub fn new(root: impl Into<PathBuf>) -> Workspace {
        let root = root.into();
        let root = fs::canonicalize(&root).unwrap_or(root);
        Workspace { root }
    }

    pub fn root(&self) -> &Path {
        &self.root
    }

    /// Resolve a workspace-relative file (or `vault://` relative URI). Rejects invalid syntax,
    /// symlinked components and anything that escapes the root.
    pub fn resolve(&self, file: &str, pointer: &str) -> Result<PathBuf, Failure> {
        if !is_valid_workspace_file(file) {
            return Err(Failure::invalid(pointer));
        }
        let rel = Path::new(file.strip_prefix("vault://").unwrap_or(file));
        if rel
            .components()
            .any(|c| !matches!(c, Component::Normal(_)))
        {
            return Err(Failure::invalid(pointer));
        }
        let mut cur = self.root.clone();
        for c in rel.components() {
            cur.push(c);
            if let Ok(md) = fs::symlink_metadata(&cur) {
                if md.file_type().is_symlink() {
                    return Err(forbidden(pointer));
                }
            }
        }
        if !cur.starts_with(&self.root) {
            return Err(forbidden(pointer));
        }
        Ok(cur)
    }

    pub fn open_regular_no_follow(path: &Path, pointer: &str) -> Result<File, Failure> {
        Self::open_no_follow(path, pointer)
    }

    /// Bounded `O_NOFOLLOW | O_NONBLOCK` regular-file reader shared across workspace and BioSuite/Handoff v2 (`P0-FS-1`, `P1-FS-5`).
    pub fn read_regular_no_follow_bounded(
        path: &Path,
        max: u64,
        pointer: &str,
    ) -> Result<Vec<u8>, Failure> {
        let f = Self::open_no_follow(path, pointer)?;
        let md = f
            .metadata()
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        if md.len() > max {
            return Err(Failure::new(FailureCode::Limit, pointer));
        }
        let cap = max.saturating_add(1);
        let mut out = Vec::with_capacity(md.len().min(1024 * 1024) as usize);
        f.take(cap)
            .read_to_end(&mut out)
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        if out.len() as u64 > max {
            return Err(Failure::new(FailureCode::Limit, pointer));
        }
        Ok(out)
    }

    /// Verify `base_dir` is a real non-symlink directory and every existing relative component
    /// under `base_dir` down to `rel` is free of symlinks (`P0-FS-1`).
    pub fn reject_symlinks_under(
        base_dir: &Path,
        rel: &Path,
        pointer: &str,
    ) -> Result<PathBuf, Failure> {
        let base_md =
            fs::symlink_metadata(base_dir).map_err(|_| Failure::new(FailureCode::NotFound, pointer))?;
        if base_md.file_type().is_symlink() || !base_md.is_dir() {
            return Err(forbidden(pointer));
        }
        let mut cur = base_dir.to_path_buf();
        for c in rel.components() {
            match c {
                Component::Normal(seg) => {
                    cur.push(seg);
                    if let Ok(md) = fs::symlink_metadata(&cur) {
                        if md.file_type().is_symlink() {
                            return Err(forbidden(pointer));
                        }
                    }
                }
                _ => return Err(Failure::invalid(pointer)),
            }
        }
        Ok(cur)
    }

    fn open_no_follow(path: &Path, pointer: &str) -> Result<File, Failure> {
        let mut opts = OpenOptions::new();
        opts.read(true);
        // Combine `libc::O_NOFOLLOW | libc::O_NONBLOCK` on all Unix platforms/architectures
        // (`P0-FS-6`: fixes Linux arm64 hardcoded constant mismatch and prevents FIFO deadlocks).
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK);
        }
        let file = opts.open(path).map_err(|e| match e.kind() {
            std::io::ErrorKind::NotFound => Failure::new(FailureCode::NotFound, pointer),
            std::io::ErrorKind::PermissionDenied => forbidden(pointer),
            _ => {
                // ELOOP on symlink with O_NOFOLLOW maps to Forbidden.
                #[cfg(unix)]
                if e.raw_os_error() == Some(libc::ELOOP) {
                    return forbidden(pointer);
                }
                Failure::new(FailureCode::Io, pointer)
            }
        })?;
        let md = file
            .metadata()
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        if !md.is_file() {
            return Err(Failure::new(FailureCode::NotFound, pointer));
        }
        Ok(file)
    }

    /// Single-open atomic container sniff + bounded read (`#53 #10`, zero TOCTOU between
    /// magic-byte sniff and full file read).
    pub fn read_sniffed<F>(
        &self,
        file: &str,
        pointer: &str,
        prefix_len: usize,
        max_for_prefix: F,
    ) -> Result<Vec<u8>, Failure>
    where
        F: FnOnce(&[u8]) -> Result<u64, Failure>,
    {
        let p = self.resolve(file, pointer)?;
        let f = Self::open_no_follow(&p, pointer)?;
        let md = f
            .metadata()
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;

        let mut out = Vec::with_capacity(prefix_len.min(4096));
        (&f).take(prefix_len as u64)
            .read_to_end(&mut out)
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        let max = max_for_prefix(&out)?;
        if md.len() > max || out.len() as u64 > max {
            return Err(Failure::new(FailureCode::Limit, pointer));
        }
        let rem = max.saturating_sub(out.len() as u64).saturating_add(1);
        f.take(rem)
            .read_to_end(&mut out)
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        if out.len() as u64 > max {
            return Err(Failure::new(FailureCode::Limit, pointer));
        }
        Ok(out)
    }

    /// Read a granted file (symlink-safe `O_NOFOLLOW` + bounded `.take(max + 1)`).
    pub fn read(&self, file: &str, pointer: &str, max: u64) -> Result<Vec<u8>, Failure> {
        let p = self.resolve(file, pointer)?;
        let f = Self::open_no_follow(&p, pointer)?;
        let md = f
            .metadata()
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        if md.len() > max {
            return Err(Failure::new(FailureCode::Limit, pointer));
        }
        let cap = max.saturating_add(1);
        let mut out = Vec::with_capacity(md.len().min(1024 * 1024) as usize);
        f.take(cap)
            .read_to_end(&mut out)
            .map_err(|_| Failure::new(FailureCode::Io, pointer))?;
        if out.len() as u64 > max {
            return Err(Failure::new(FailureCode::Limit, pointer));
        }
        Ok(out)
    }

    /// `.figsmith-cache/` directory inside the workspace.
    pub fn cache_dir(&self) -> PathBuf {
        self.root.join(figsmith_core::io::CACHE_DIR)
    }

    /// Store a blob by exact digest (no extension). Idempotent; refuses symlinked cache dir/entry (`P1-FS-5`).
    pub fn cache_put(&self, bytes: &[u8]) -> Result<HashHex, Failure> {
        let hash = sha256_hex(bytes);
        let dir = self.cache_dir();
        create_private_dir(&dir).map_err(|e| {
            if e.kind() == std::io::ErrorKind::PermissionDenied {
                forbidden("/cache")
            } else {
                Failure::new(FailureCode::Io, "/cache")
            }
        })?;
        let path = dir.join(&hash);
        if let Ok(md) = fs::symlink_metadata(&path) {
            if md.file_type().is_symlink() {
                return Err(forbidden("/cache"));
            }
            if md.is_file() {
                return HashHex::new(hash).map_err(|_| Failure::new(FailureCode::Io, "/cache"));
            }
            return Err(forbidden("/cache"));
        }
        atomic_write_private(&path, bytes).map_err(|_| Failure::new(FailureCode::Io, "/cache"))?;
        HashHex::new(hash).map_err(|_| Failure::new(FailureCode::Io, "/cache"))
    }

    /// Cached blob bytes, verified against the digest via `O_NOFOLLOW | O_NONBLOCK` + byte cap (`P1-FS-5`).
    pub fn cache_get(&self, hash: &HashHex) -> CacheRead {
        let dir = self.cache_dir();
        match fs::symlink_metadata(&dir) {
            Err(_) => return CacheRead::Missing,
            Ok(md) if md.file_type().is_symlink() || !md.is_dir() => return CacheRead::Mismatch,
            Ok(_) => {}
        }
        let path = dir.join(hash.as_str());
        match Self::read_regular_no_follow_bounded(
            &path,
            figsmith_core::io::MAX_SCENE_OR_MEDIA_BYTES,
            "/cache",
        ) {
            Err(f) if f.code == FailureCode::NotFound => CacheRead::Missing,
            Err(_) => CacheRead::Mismatch,
            Ok(b) if sha256_hex(&b) == hash.as_str() => CacheRead::Ok(b),
            Ok(_) => CacheRead::Mismatch,
        }
    }

    /// Resolve verified media bytes for `hash`: first check `.figsmith-cache/<hash>`, and if
    /// missing there (for example on a fresh Git checkout where `.figsmith-cache/` is gitignored),
    /// fall back to any `App::Local` provenance source in `doc` whose recorded `media.sha256` and
    /// `source_sha256` equal `hash` and whose confined on-disk `selector.file` hashes identically
    /// to `hash`. Never bypasses a tampered or symlinked `.figsmith-cache/` entry (`Mismatch`).
    pub fn media_get(
        &self,
        doc: &figsmith_core::schema::FigSmithDocV1,
        hash: &HashHex,
    ) -> CacheRead {
        match self.cache_get(hash) {
            CacheRead::Ok(b) => return CacheRead::Ok(b),
            CacheRead::Mismatch => return CacheRead::Mismatch,
            CacheRead::Missing => {}
        }
        for src in doc.provenance.values() {
            if src.selector.app != figsmith_core::schema::App::Local {
                continue;
            }
            let Some(ev) = src.current() else {
                continue;
            };
            if ev.media.sha256 != *hash || ev.source_sha256 != *hash {
                continue;
            }
            if let Ok(bytes) = self.read(
                &src.selector.file,
                "/provenance",
                figsmith_core::io::MAX_SCENE_OR_MEDIA_BYTES,
            ) {
                if sha256_hex(&bytes) == hash.as_str() {
                    return CacheRead::Ok(bytes);
                }
            }
        }
        CacheRead::Missing
    }
}

/// Result of a verified cache read.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CacheRead {
    Ok(Vec<u8>),
    Missing,
    Mismatch,
}

fn is_trusted_os_ancestor_symlink(p: &Path, md: &fs::Metadata) -> bool {
    if matches!(
        p.to_str(),
        Some("/var" | "/tmp" | "/etc" | "/home" | "/scratch" | "/gpfs" | "/var/tmp" | "/var/run")
    ) {
        return true;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        // Permit standard root-owned OS/HPC mount aliases (e.g. `/mnt/scratch`, `/private/var`)
        // as read-only ancestor directories while rejecting every user-created symlink ancestor
        // and all leaf symlinks (`R14-m3`).
        let euid = unsafe { libc::geteuid() };
        if euid != 0 && md.uid() == 0 && p.components().count() <= 3 {
            return true;
        }
    }
    let _ = md;
    false
}

fn create_new_default(path: &Path) -> std::io::Result<File> {
    OpenOptions::new().write(true).create_new(true).open(path)
}

fn atomic_write_impl(path: &Path, bytes: &[u8], private_mode: bool) -> std::io::Result<()> {
    if let Ok(md) = fs::symlink_metadata(path) {
        if md.file_type().is_symlink() {
            return Err(std::io::Error::new(
                std::io::ErrorKind::PermissionDenied,
                format!("refusing to overwrite symlink '{}'", path.display()),
            ));
        }
    }
    let dir = path
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    if dir != Path::new(".") {
        let mut cur = PathBuf::new();
        for comp in dir.components() {
            cur.push(comp.as_os_str());
            if cur == Path::new("/") || cur == Path::new(".") {
                continue;
            }
            if let Ok(md) = fs::symlink_metadata(&cur) {
                if md.file_type().is_symlink() {
                    if is_trusted_os_ancestor_symlink(&cur, &md)
                        && fs::metadata(&cur).is_ok_and(|target| target.is_dir())
                    {
                        continue;
                    }
                    return Err(std::io::Error::new(
                        std::io::ErrorKind::PermissionDenied,
                        format!("refusing symlink ancestor '{}'", cur.display()),
                    ));
                }
                if !md.is_dir() {
                    return Err(std::io::Error::new(
                        std::io::ErrorKind::PermissionDenied,
                        format!("refusing non-directory ancestor '{}'", cur.display()),
                    ));
                }
            }
        }
    }
    fs::create_dir_all(dir)?;
    let name = path
        .file_name()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_else(|| "out".into());
    let mut n = 0u32;
    let (tmp, mut f) = loop {
        let tmp = dir.join(format!(".{name}.figsmith-tmp-{}-{n}", std::process::id()));
        let opened = if private_mode {
            create_new_private(&tmp)
        } else {
            create_new_default(&tmp)
        };
        match opened {
            Ok(f) => break (tmp, f),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists && n < 1000 => n += 1,
            Err(e) => return Err(e),
        }
    };
    let res = (|| {
        f.write_all(bytes)?;
        f.sync_all()?;
        drop(f);
        if let Ok(md) = fs::symlink_metadata(path) {
            if md.file_type().is_symlink() {
                return Err(std::io::Error::new(
                    std::io::ErrorKind::PermissionDenied,
                    format!("refusing to overwrite symlink '{}'", path.display()),
                ));
            }
        }
        fs::rename(&tmp, path)?;
        if let Ok(d) = File::open(dir) {
            let _ = d.sync_all();
        }
        Ok(())
    })();
    if res.is_err() {
        let _ = fs::remove_file(&tmp);
    }
    res
}

/// Sibling temp file (umask-respecting permissions), fsync, atomic rename, directory sync (`R14-m2`).
/// Refuses symlink targets and non-system symlink parent directories (`R14-m3`).
pub fn atomic_write(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    atomic_write_impl(path, bytes, false)
}

/// Owner-only (`0600`) sibling temp file, fsync, atomic rename, directory sync — for bearer
/// tokens, cache blobs, and receipts (`R14-m2`, `R14-M2`).
pub fn atomic_write_private(path: &Path, bytes: &[u8]) -> std::io::Result<()> {
    atomic_write_impl(path, bytes, true)
}

/// Exclusive create with owner-only permissions.
pub fn create_new_private(path: &Path) -> std::io::Result<File> {
    let mut o = OpenOptions::new();
    o.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        o.mode(0o600);
    }
    o.open(path)
}

/// Create a directory (and any missing parents) restricted to the owner (`0700` on every newly
/// created directory component and on the leaf), refusing symlinks anywhere along non-system
/// path components (`P1-FS-5`).
pub fn create_private_dir(path: &Path) -> std::io::Result<()> {
    let mut cur = PathBuf::new();
    for comp in path.components() {
        cur.push(comp.as_os_str());
        if cur == Path::new("/") || cur == Path::new(".") {
            continue;
        }
        match fs::symlink_metadata(&cur) {
            Ok(md) => {
                if md.file_type().is_symlink() {
                    if cur != path
                        && is_trusted_os_ancestor_symlink(&cur, &md)
                        && fs::metadata(&cur).is_ok_and(|target| target.is_dir())
                    {
                        continue;
                    }
                    return Err(std::io::Error::new(
                        std::io::ErrorKind::PermissionDenied,
                        format!("refusing symlink component '{}'", cur.display()),
                    ));
                }
                if !md.is_dir() {
                    return Err(std::io::Error::new(
                        std::io::ErrorKind::PermissionDenied,
                        format!("refusing non-directory component '{}'", cur.display()),
                    ));
                }
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
                #[cfg(unix)]
                {
                    use std::os::unix::fs::{DirBuilderExt, PermissionsExt};
                    let mut db = fs::DirBuilder::new();
                    db.mode(0o700);
                    match db.create(&cur) {
                        Ok(()) => {}
                        Err(err) if err.kind() == std::io::ErrorKind::AlreadyExists => {
                            let md = fs::symlink_metadata(&cur)?;
                            if md.file_type().is_symlink() || !md.is_dir() {
                                return Err(std::io::Error::new(
                                    std::io::ErrorKind::PermissionDenied,
                                    "race: non-directory or symlink appeared",
                                ));
                            }
                        }
                        Err(err) => return Err(err),
                    }
                    fs::set_permissions(&cur, fs::Permissions::from_mode(0o700))?;
                }
                #[cfg(not(unix))]
                {
                    fs::create_dir(&cur)?;
                }
            }
            Err(e) => return Err(e),
        }
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let md = fs::symlink_metadata(path)?;
        if md.file_type().is_symlink() || !md.is_dir() {
            return Err(std::io::Error::new(
                std::io::ErrorKind::PermissionDenied,
                "target is not a regular directory",
            ));
        }
        fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resolve_rejects_escapes_and_symlinks() {
        let dir = tempfile::tempdir().unwrap();
        let ws = Workspace::new(dir.path());
        assert!(ws.resolve("figs/a.figsmith", "/file").is_ok());
        for bad in ["/etc/passwd", "../x", "a/../b", "a//b", "a\\b", "C:/x", "a/"] {
            assert!(ws.resolve(bad, "/file").is_err(), "{bad}");
        }
        #[cfg(unix)]
        {
            std::os::unix::fs::symlink("/tmp", dir.path().join("link")).unwrap();
            let e = ws.resolve("link/x.svg", "/file").unwrap_err();
            assert_eq!(e.code, FailureCode::Forbidden);
        }
    }
}
