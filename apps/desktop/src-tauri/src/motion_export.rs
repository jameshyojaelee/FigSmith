//! Native Desktop FFmpeg Video Exporter for FigSmith Motion Studio.
//!
//! Zero bundled binaries (preserves Ruling R-05 `< 35 MiB` installer cap) and ZERO new Cargo
//! dependencies. Discovers system `ffmpeg` directly via hardened directory search without any
//! shell invocation, streams raw RGBA frames over Tauri v2 binary `tauri::ipc::Request` into
//! a bounded `sync_channel(4)` (~33 MiB max RAM cap for 1080p), encodes BT.709 H.264 High
//! `+faststart` MP4 / `libwebp_anim` WebP / bounded two-pass palettegen->paletteuse GIF
//! (`< 50 MiB` RAM, zero single-pass `split` RAM blowup) / BT.709 VP9 WebM to an atomic `0600`
//! sibling temp file, writes optional companion `.ATTRIBUTION.md` atomically, and cleans up
//! reliably via RAII `Drop` and active-cancel polling on cancel, error, or exit.

use crate::copilot::{default_cli_search_dirs, resolve_binary_in_dirs};
use crate::error::DesktopError;
use crate::LastExportDir;
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::ffi::OsString;
use std::fs::{self, File, OpenOptions};
use std::io::{BufWriter, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::mpsc::{self, SyncSender};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use tauri::ipc::{InvokeBody, Request};
use tauri::{Emitter, State};

const MIN_DIM_PX: u32 = 64;
const MAX_DIM_PX: u32 = 3840;
const MIN_FPS: u32 = 1;
const MAX_FPS: u32 = 120;
const MAX_TOTAL_FRAMES: u32 = 14_400;
const FRAME_CHANNEL_BOUND: usize = 4;
const MAX_STDERR_BYTES: usize = 64 * 1024;
const MAX_CONCURRENT_SESSIONS: usize = 2;
const MAX_SESSION_AGE: Duration = Duration::from_secs(30 * 60);

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MotionExportEncoders {
    pub h264: bool,
    pub webp: bool,
    pub gif: bool,
    pub webm: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MotionExportCapabilities {
    pub ffmpeg_available: bool,
    pub ffmpeg_path: Option<String>,
    pub ffmpeg_version: Option<String>,
    pub encoders: MotionExportEncoders,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum MotionExportFormat {
    Mp4,
    Webp,
    Gif,
    Webm,
}

impl MotionExportFormat {
    pub const fn extension(self) -> &'static str {
        match self {
            Self::Mp4 => "mp4",
            Self::Webp => "webp",
            Self::Gif => "gif",
            Self::Webm => "webm",
        }
    }

    pub const fn label(self) -> &'static str {
        match self {
            Self::Mp4 => "MP4 Video (H.264)",
            Self::Webp => "Animated WebP",
            Self::Gif => "Animated GIF",
            Self::Webm => "WebM Video (VP9)",
        }
    }

    pub const fn requires_even_dimensions(self) -> bool {
        matches!(self, Self::Mp4 | Self::Webm)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum MotionExportQuality {
    Draft,
    Publication,
    Master,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MotionExportSession {
    pub session_id: String,
    pub target_path: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MotionExportFinishResponse {
    pub path: String,
    pub byte_len: u64,
    pub duration_ms: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attribution_path: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MotionExportProgressEvent {
    pub session_id: String,
    pub frame: u32,
    pub total_frames: u32,
}

#[derive(Debug, Clone)]
pub struct ProbedFfmpeg {
    pub capabilities: MotionExportCapabilities,
    pub binary_path: Option<PathBuf>,
    pub has_libx264: bool,
    pub has_videotoolbox: bool,
    pub has_h264_metadata_bsf: bool,
}

/// Atomically write `<target_path>.ATTRIBUTION.md` alongside an exported figure or video
/// (create-new with random nonce + `0600` + fsync + rename; removes temp file on any error).
pub fn atomic_write_companion_attribution(
    target_path: &Path,
    markdown: &str,
) -> Result<PathBuf, DesktopError> {
    let parent = target_path
        .parent()
        .ok_or_else(|| DesktopError::BadRequest("Export target has no parent dir".to_string()))?;
    let attr_path = PathBuf::from(format!("{}.ATTRIBUTION.md", target_path.display()));
    let nonce = random_session_nonce();
    let tmp = parent.join(format!(
        ".figsmith-attr.tmp.{}.{nonce}.md",
        std::process::id()
    ));
    let write_res: Result<(), DesktopError> = (|| {
        let mut opts = OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut f = opts.open(&tmp)?;
        f.write_all(markdown.as_bytes())?;
        f.sync_all()?;
        drop(f);
        fs::rename(&tmp, &attr_path)?;
        Ok(())
    })();
    if let Err(err) = write_res {
        let _ = fs::remove_file(&tmp);
        return Err(err);
    }
    Ok(attr_path)
}

struct GifTwoPassContext {
    ffmpeg_bin: PathBuf,
    raw_spool_path: PathBuf,
    palette_path: PathBuf,
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
}

struct ActiveExportSession {
    target_path: PathBuf,
    tmp_path: PathBuf,
    gif_two_pass: Option<GifTwoPassContext>,
    expected_frame_bytes: usize,
    total_frames: u32,
    pushed_frames: AtomicU32,
    started_at: Instant,
    last_activity: Mutex<Instant>,
    tx: Mutex<Option<SyncSender<Vec<u8>>>>,
    child: Mutex<Option<Child>>,
    writer_thread: Mutex<Option<JoinHandle<Result<(), String>>>>,
    stderr_thread: Mutex<Option<JoinHandle<String>>>,
    cancelled: AtomicBool,
    committed: AtomicBool,
}

impl ActiveExportSession {
    fn cleanup_gif_intermediates(&self) {
        if let Some(ref gif) = self.gif_two_pass {
            let _ = fs::remove_file(&gif.palette_path);
            let _ = fs::remove_file(&gif.raw_spool_path);
        }
    }

    fn request_cancel(&self) {
        self.cancelled.store(true, Ordering::Release);
        if let Ok(mut tx) = self.tx.lock() {
            let _ = tx.take();
        }
    }

    fn abort(&self) {
        self.request_cancel();
        if let Ok(mut ch) = self.child.lock() {
            if let Some(mut child) = ch.take() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
        if let Ok(mut h) = self.writer_thread.lock() {
            if let Some(handle) = h.take() {
                let _ = handle.join();
            }
        }
        if let Ok(mut h) = self.stderr_thread.lock() {
            if let Some(handle) = h.take() {
                let _ = handle.join();
            }
        }
        self.cleanup_gif_intermediates();
        if !self.committed.load(Ordering::Acquire) {
            let _ = fs::remove_file(&self.tmp_path);
        }
    }

    fn collect_early_exit_error(&self) -> DesktopError {
        if let Ok(mut tx) = self.tx.lock() {
            let _ = tx.take();
        }
        let writer_err = self
            .writer_thread
            .lock()
            .ok()
            .and_then(|mut h| h.take())
            .and_then(|h| h.join().ok())
            .and_then(|r| r.err());
        let exit_status = self
            .child
            .lock()
            .ok()
            .and_then(|mut ch| ch.take())
            .and_then(|mut c| {
                let _ = c.kill();
                c.wait().ok()
            });
        let stderr_text = self
            .stderr_thread
            .lock()
            .ok()
            .and_then(|mut h| h.take())
            .and_then(|h| h.join().ok())
            .unwrap_or_default();
        self.cleanup_gif_intermediates();
        if !self.committed.load(Ordering::Acquire) {
            let _ = fs::remove_file(&self.tmp_path);
        }
        let detail = stderr_text.trim();
        if !detail.is_empty() {
            DesktopError::ToolError(format!("FFmpeg exited early: {detail}"))
        } else if let Some(w) = writer_err {
            DesktopError::ToolError(format!("FFmpeg frame write failed: {w}"))
        } else if let Some(st) = exit_status {
            DesktopError::ToolError(format!("FFmpeg exited early with status {st}"))
        } else {
            DesktopError::ToolError("FFmpeg frame writer closed unexpectedly".to_string())
        }
    }

    fn run_ffmpeg_offline_pass(
        &self,
        ffmpeg_bin: &Path,
        args: &[OsString],
        pass_label: &str,
    ) -> Result<(), DesktopError> {
        if self.cancelled.load(Ordering::Acquire) {
            return Err(DesktopError::BadRequest(
                "Export cancelled during finalization".to_string(),
            ));
        }

        let mut spawned = Command::new(ffmpeg_bin)
            .args(args)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::piped())
            .spawn()
            .map_err(|e| {
                DesktopError::ToolError(format!("Failed to spawn ffmpeg ({pass_label}): {e}"))
            })?;

        let stderr_handle = spawned
            .stderr
            .take()
            .map(|err_pipe| thread::spawn(move || read_bounded_stderr(err_pipe, MAX_STDERR_BYTES)));

        if let Ok(mut slot) = self.child.lock() {
            *slot = Some(spawned);
        } else {
            let _ = spawned.kill();
            let _ = spawned.wait();
            return Err(DesktopError::ToolError(
                "Export child lock poisoned".to_string(),
            ));
        }

        let status = loop {
            if self.cancelled.load(Ordering::Acquire) {
                if let Ok(mut ch) = self.child.lock() {
                    if let Some(mut c) = ch.take() {
                        let _ = c.kill();
                        let _ = c.wait();
                    }
                }
                if let Some(h) = stderr_handle {
                    let _ = h.join();
                }
                return Err(DesktopError::BadRequest(
                    "Export cancelled during finalization".to_string(),
                ));
            }
            let wait_res = {
                let mut ch = self.child.lock().map_err(|_| {
                    DesktopError::ToolError("Export child lock poisoned".to_string())
                })?;
                let Some(ref mut c) = *ch else {
                    return Err(DesktopError::BadRequest(
                        "Export cancelled during finalization".to_string(),
                    ));
                };
                match c.try_wait()? {
                    Some(st) => {
                        let _ = ch.take();
                        Some(st)
                    }
                    None => None,
                }
            };
            match wait_res {
                Some(st) => break st,
                None => thread::sleep(Duration::from_millis(25)),
            }
        };

        let stderr_text = stderr_handle
            .and_then(|h| h.join().ok())
            .unwrap_or_default();

        if !status.success() {
            let detail = stderr_text.trim();
            return Err(DesktopError::ToolError(if detail.is_empty() {
                format!("FFmpeg ({pass_label}) exited with status {status}")
            } else {
                format!("FFmpeg ({pass_label}) exited with status {status}: {detail}")
            }));
        }
        Ok(())
    }

    fn push_frame_bytes(&self, frame_index: u32, bytes: Vec<u8>) -> Result<(), DesktopError> {
        if self.cancelled.load(Ordering::Acquire) {
            return Err(DesktopError::BadRequest(
                "Export session was cancelled".to_string(),
            ));
        }
        if frame_index >= self.total_frames {
            return Err(DesktopError::BadRequest(format!(
                "frameIndex {frame_index} out of range (totalFrames={})",
                self.total_frames
            )));
        }
        if bytes.len() != self.expected_frame_bytes {
            return Err(DesktopError::BadRequest(format!(
                "Invalid RGBA frame byte length: got {}, expected {}",
                bytes.len(),
                self.expected_frame_bytes
            )));
        }
        // C4 MAJOR-10: enforce strict sequential frame ordering (`0, 1, ..., total_frames - 1`).
        if let Err(expected) = self.pushed_frames.compare_exchange(
            frame_index,
            frame_index.saturating_add(1),
            Ordering::AcqRel,
            Ordering::Acquire,
        ) {
            return Err(DesktopError::BadRequest(format!(
                "Out-of-order frameIndex {frame_index}: expected sequential frame {expected}"
            )));
        }
        let sender = {
            let guard = self
                .tx
                .lock()
                .map_err(|_| DesktopError::ToolError("Export session lock poisoned".to_string()))?;
            guard.as_ref().cloned().ok_or_else(|| {
                DesktopError::BadRequest("Export session already closed".to_string())
            })?
        };
        if sender.send(bytes).is_err() {
            return Err(self.collect_early_exit_error());
        }
        if let Ok(mut ts) = self.last_activity.lock() {
            *ts = Instant::now();
        }
        Ok(())
    }

    fn finish(
        &self,
        attribution_markdown: Option<&str>,
    ) -> Result<MotionExportFinishResponse, DesktopError> {
        // C4 MAJOR-10: reject truncated exports instead of committing partial videos.
        let pushed = self.pushed_frames.load(Ordering::Acquire);
        if pushed != self.total_frames {
            self.abort();
            return Err(DesktopError::BadRequest(format!(
                "Incomplete export: received {pushed} of {} frames",
                self.total_frames
            )));
        }

        // Close sender so writer thread flushes and closes ffmpeg stdin (or raw GIF spool file).
        if let Ok(mut tx) = self.tx.lock() {
            let _ = tx.take();
        }

        let writer_res = if let Ok(mut h) = self.writer_thread.lock() {
            match h.take() {
                Some(handle) => handle
                    .join()
                    .unwrap_or_else(|_| Err("Frame writer thread panicked".to_string())),
                None => Ok(()),
            }
        } else {
            Err("Writer thread lock poisoned".to_string())
        };

        // Re-check cancellation right after writer thread exits so cancel during join() returns
        // cancelled instead of "child already terminated" (`#48 #6`).
        if self.cancelled.load(Ordering::Acquire) {
            self.cleanup_gif_intermediates();
            let _ = fs::remove_file(&self.tmp_path);
            return Err(DesktopError::BadRequest(
                "Export cancelled during finalization".to_string(),
            ));
        }

        if let Some(ref gif) = self.gif_two_pass {
            if let Err(write_err) = writer_res {
                self.cleanup_gif_intermediates();
                let _ = fs::remove_file(&self.tmp_path);
                return Err(DesktopError::ToolError(format!(
                    "GIF frame spool write failed: {write_err}"
                )));
            }

            // C4 MAJOR-04: Bounded two-pass GIF palettegen -> temp PNG -> paletteuse (< 50 MiB RAM).
            let pass1_args = build_ffmpeg_gif_pass1_os_args(
                gif.width,
                gif.height,
                gif.fps,
                gif.quality,
                &gif.raw_spool_path,
                &gif.palette_path,
            );
            let pass1_res =
                self.run_ffmpeg_offline_pass(&gif.ffmpeg_bin, &pass1_args, "gif-pass1-palettegen");
            if let Err(e) = pass1_res {
                self.cleanup_gif_intermediates();
                let _ = fs::remove_file(&self.tmp_path);
                return Err(e);
            }

            let pass2_args = build_ffmpeg_gif_pass2_os_args(
                gif.width,
                gif.height,
                gif.fps,
                gif.quality,
                gif.loop_mode,
                &gif.raw_spool_path,
                &gif.palette_path,
                &self.tmp_path,
            );
            let pass2_res =
                self.run_ffmpeg_offline_pass(&gif.ffmpeg_bin, &pass2_args, "gif-pass2-paletteuse");
            // Delete temp palette PNG and raw spool immediately after pass 2 regardless of outcome.
            self.cleanup_gif_intermediates();
            if let Err(e) = pass2_res {
                let _ = fs::remove_file(&self.tmp_path);
                return Err(e);
            }
        } else {
            // Poll `try_wait()` so `motion_export_cancel` or app exit can kill ffmpeg during
            // finalization (e.g., +faststart moov relocation, `H3`).
            let status = {
                let mut ch = self.child.lock().map_err(|_| {
                    DesktopError::ToolError("Export child lock poisoned".to_string())
                })?;
                let Some(mut child) = ch.take() else {
                    let _ = fs::remove_file(&self.tmp_path);
                    if self.cancelled.load(Ordering::Acquire) {
                        return Err(DesktopError::BadRequest(
                            "Export cancelled during finalization".to_string(),
                        ));
                    }
                    return Err(DesktopError::ToolError(
                        "Export child process already terminated".to_string(),
                    ));
                };
                drop(ch);
                loop {
                    if self.cancelled.load(Ordering::Acquire) {
                        let _ = child.kill();
                        let _ = child.wait();
                        let _ = fs::remove_file(&self.tmp_path);
                        return Err(DesktopError::BadRequest(
                            "Export cancelled during finalization".to_string(),
                        ));
                    }
                    match child.try_wait()? {
                        Some(st) => break st,
                        None => thread::sleep(Duration::from_millis(25)),
                    }
                }
            };

            let stderr_text = if let Ok(mut h) = self.stderr_thread.lock() {
                h.take()
                    .and_then(|handle| handle.join().ok())
                    .unwrap_or_default()
            } else {
                String::new()
            };

            if let Err(write_err) = writer_res {
                let _ = fs::remove_file(&self.tmp_path);
                let detail = if stderr_text.trim().is_empty() {
                    write_err
                } else {
                    format!("{write_err}: {}", stderr_text.trim())
                };
                return Err(DesktopError::ToolError(format!(
                    "FFmpeg frame write failed: {detail}"
                )));
            }

            if !status.success() {
                let _ = fs::remove_file(&self.tmp_path);
                let detail = stderr_text.trim();
                return Err(DesktopError::ToolError(if detail.is_empty() {
                    format!("FFmpeg exited with status {status}")
                } else {
                    format!("FFmpeg exited with status {status}: {detail}")
                }));
            }
        }

        // Re-check cancellation before committing output to prevent TOCTOU rename after abort (`#48 #3`).
        if self.cancelled.load(Ordering::Acquire) {
            let _ = fs::remove_file(&self.tmp_path);
            return Err(DesktopError::BadRequest(
                "Export cancelled during finalization".to_string(),
            ));
        }

        let tmp_file = File::open(&self.tmp_path)?;
        tmp_file.sync_all()?;
        let byte_len = tmp_file.metadata()?.len();
        drop(tmp_file);

        if byte_len == 0 {
            let _ = fs::remove_file(&self.tmp_path);
            return Err(DesktopError::ToolError(
                "FFmpeg produced an empty output file".to_string(),
            ));
        }

        if self.cancelled.load(Ordering::Acquire) {
            let _ = fs::remove_file(&self.tmp_path);
            return Err(DesktopError::BadRequest(
                "Export cancelled during finalization".to_string(),
            ));
        }
        fs::rename(&self.tmp_path, &self.target_path)?;
        self.committed.store(true, Ordering::Release);

        let attribution_path = if let Some(md) = attribution_markdown
            .map(str::trim)
            .filter(|s| !s.is_empty())
        {
            let attr_p = atomic_write_companion_attribution(&self.target_path, md)?;
            Some(attr_p.to_string_lossy().to_string())
        } else {
            None
        };

        let duration_ms = self
            .started_at
            .elapsed()
            .as_millis()
            .min(u128::from(u64::MAX)) as u64;

        Ok(MotionExportFinishResponse {
            path: self.target_path.to_string_lossy().to_string(),
            byte_len,
            duration_ms,
            attribution_path,
        })
    }
}

impl Drop for ActiveExportSession {
    fn drop(&mut self) {
        if !self.committed.load(Ordering::Acquire) {
            self.abort();
        }
    }
}

/// Managed Tauri state tracking cached positive FFmpeg probes and active streaming export sessions.
#[derive(Default)]
pub struct MotionExportState {
    cached_probe: Mutex<Option<ProbedFfmpeg>>,
    sessions: Mutex<HashMap<String, Arc<ActiveExportSession>>>,
}

impl MotionExportState {
    /// Read positive cached FFmpeg probe if available (`M2`: never caches negative detection).
    pub fn get_cached_probe(&self) -> Option<ProbedFfmpeg> {
        self.cached_probe
            .lock()
            .ok()
            .and_then(|g| g.clone())
            .filter(|p| p.binary_path.is_some())
    }

    /// Cache a positive probe result only (`M2`).
    pub fn store_positive_probe(&self, probed: &ProbedFfmpeg) {
        if probed.binary_path.is_some() {
            if let Ok(mut guard) = self.cached_probe.lock() {
                *guard = Some(probed.clone());
            }
        }
    }

    /// Evict idle sessions with no activity for `MAX_SESSION_AGE` (`SEC-10`, `#48 #9`).
    fn evict_stale_sessions(&self) {
        let stale: Vec<Arc<ActiveExportSession>> = {
            let Ok(mut map) = self.sessions.lock() else {
                return;
            };
            let expired_ids: Vec<String> = map
                .iter()
                .filter(|(_, s)| {
                    s.last_activity
                        .lock()
                        .map(|ts| ts.elapsed() >= MAX_SESSION_AGE)
                        .unwrap_or_else(|_| s.started_at.elapsed() >= MAX_SESSION_AGE)
                })
                .map(|(k, _)| k.clone())
                .collect();
            expired_ids
                .into_iter()
                .filter_map(|k| map.remove(&k))
                .collect()
        };
        for sess in stale {
            sess.abort();
        }
    }

    /// Terminate any in-flight FFmpeg exports and remove temporary files on application exit.
    pub fn cancel_all_on_exit(&self) {
        if let Ok(mut map) = self.sessions.lock() {
            for (_, sess) in map.drain() {
                sess.abort();
            }
        }
    }
}

fn is_executable_file(path: &Path) -> bool {
    let Ok(meta) = fs::metadata(path) else {
        return false;
    };
    if !meta.is_file() {
        return false;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        (meta.permissions().mode() & 0o111) != 0
    }
    #[cfg(not(unix))]
    {
        true
    }
}

/// Hardened directory list for discovering system `ffmpeg` (reuses `copilot::default_cli_search_dirs`).
pub fn ffmpeg_search_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();
    let mut seen = HashSet::new();
    let mut push_unique = |p: PathBuf| {
        if !p.as_os_str().is_empty() && seen.insert(p.clone()) {
            dirs.push(p);
        }
    };

    for dir in default_cli_search_dirs() {
        push_unique(dir);
    }

    #[cfg(target_os = "macos")]
    {
        push_unique(PathBuf::from("/opt/local/bin"));
    }

    #[cfg(windows)]
    {
        push_unique(PathBuf::from(r"C:\Program Files\ffmpeg\bin"));
        push_unique(PathBuf::from(r"C:\ProgramData\chocolatey\bin"));
        if let Some(profile) = std::env::var_os("USERPROFILE").filter(|s| !s.is_empty()) {
            push_unique(PathBuf::from(profile).join("scoop").join("shims"));
        }
    }

    dirs
}

/// Resolve `ffmpeg` binary from optional `FIGSMITH_FFMPEG_PATH` or `search_dirs` (zero shell).
pub fn resolve_ffmpeg_in_dirs(search_dirs: &[PathBuf]) -> Option<PathBuf> {
    if let Some(override_path) = std::env::var_os("FIGSMITH_FFMPEG_PATH") {
        let p = PathBuf::from(override_path);
        if is_executable_file(&p) {
            return Some(p);
        }
    }
    resolve_binary_in_dirs("ffmpeg", search_dirs)
}

fn read_bounded_stderr<R: Read>(mut reader: R, limit: usize) -> String {
    let mut buf = Vec::new();
    let mut chunk = [0u8; 4096];
    loop {
        match reader.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => {
                let rem = limit.saturating_sub(buf.len());
                if rem > 0 {
                    buf.extend_from_slice(&chunk[..n.min(rem)]);
                }
                // Continue draining to EOF past `limit` so ffmpeg never receives SIGPIPE (`H4`).
            }
            Err(_) => break,
        }
    }
    String::from_utf8_lossy(&buf).to_string()
}

/// Probe system `ffmpeg` binary version, encoder availability, and bitstream filters inside `search_dirs`.
pub fn probe_ffmpeg_in_dirs(search_dirs: &[PathBuf]) -> ProbedFfmpeg {
    let unavailable = || ProbedFfmpeg {
        capabilities: MotionExportCapabilities {
            ffmpeg_available: false,
            ffmpeg_path: None,
            ffmpeg_version: None,
            encoders: MotionExportEncoders::default(),
        },
        binary_path: None,
        has_libx264: false,
        has_videotoolbox: false,
        has_h264_metadata_bsf: false,
    };

    let Some(bin) = resolve_ffmpeg_in_dirs(search_dirs) else {
        return unavailable();
    };

    let Ok(ver) = Command::new(&bin)
        .arg("-version")
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .output()
    else {
        return unavailable();
    };
    if !ver.status.success() {
        return unavailable();
    }

    let first_line = String::from_utf8_lossy(&ver.stdout)
        .lines()
        .next()
        .map(str::trim)
        .unwrap_or("")
        .to_string();
    let ffmpeg_version = if first_line.is_empty() {
        None
    } else {
        Some(first_line)
    };

    let enc_text = Command::new(&bin)
        .args(["-hide_banner", "-encoders"])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .output()
        .ok()
        .filter(|o| o.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).to_string())
        .unwrap_or_default();

    let has_encoder = |name: &str| {
        enc_text
            .lines()
            .any(|line| line.split_whitespace().nth(1) == Some(name))
    };

    let bsf_text = Command::new(&bin)
        .args(["-hide_banner", "-bsfs"])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .output()
        .ok()
        .filter(|o| o.status.success())
        .map(|o| String::from_utf8_lossy(&o.stdout).to_string())
        .unwrap_or_default();

    let has_h264_metadata_bsf = bsf_text
        .lines()
        .any(|line| line.trim() == "h264_metadata");

    let has_libx264 = has_encoder("libx264");
    let has_videotoolbox = has_encoder("h264_videotoolbox");
    let has_webp = has_encoder("libwebp_anim");
    let has_gif = has_encoder("gif");
    let has_webm = has_encoder("libvpx-vp9");

    ProbedFfmpeg {
        capabilities: MotionExportCapabilities {
            ffmpeg_available: true,
            ffmpeg_path: Some(bin.to_string_lossy().to_string()),
            ffmpeg_version,
            encoders: MotionExportEncoders {
                h264: has_libx264 || has_videotoolbox,
                webp: has_webp,
                gif: has_gif,
                webm: has_webm,
            },
        },
        binary_path: Some(bin),
        has_libx264,
        has_videotoolbox,
        has_h264_metadata_bsf,
    }
}

/// Validate video export geometry & frame counts.
pub fn validate_export_params(
    format: MotionExportFormat,
    width: u32,
    height: u32,
    fps: u32,
    total_frames: u32,
) -> Result<usize, DesktopError> {
    if !(MIN_DIM_PX..=MAX_DIM_PX).contains(&width) || !(MIN_DIM_PX..=MAX_DIM_PX).contains(&height) {
        return Err(DesktopError::BadRequest(format!(
            "Export dimensions {width}x{height} must be within {MIN_DIM_PX}..={MAX_DIM_PX}"
        )));
    }
    if format.requires_even_dimensions() && (!width.is_multiple_of(2) || !height.is_multiple_of(2))
    {
        return Err(DesktopError::BadRequest(format!(
            "{} requires even width and height (got {width}x{height})",
            format.label()
        )));
    }
    if !(MIN_FPS..=MAX_FPS).contains(&fps) {
        return Err(DesktopError::BadRequest(format!(
            "FPS {fps} must be within {MIN_FPS}..={MAX_FPS}"
        )));
    }
    if total_frames == 0 || total_frames > MAX_TOTAL_FRAMES {
        return Err(DesktopError::BadRequest(format!(
            "totalFrames {total_frames} must be within 1..={MAX_TOTAL_FRAMES}"
        )));
    }
    let expected = (width as usize)
        .checked_mul(height as usize)
        .and_then(|px| px.checked_mul(4))
        .ok_or_else(|| DesktopError::BadRequest("Frame buffer size overflow".to_string()))?;
    Ok(expected)
}

/// Build Pass-1 FFmpeg argv for bounded two-pass GIF palette generation (`palettegen` -> tiny
/// 16x16 temp PNG). Keeps memory strictly `< 50 MiB` instead of buffering every raw frame in RAM
/// via single-pass `split[s0][s1]` (`C4 MAJOR-04`).
pub fn build_ffmpeg_gif_pass1_args(
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    raw_spool: &Path,
    palette_out: &Path,
) -> Vec<String> {
    build_ffmpeg_gif_pass1_os_args(width, height, fps, quality, raw_spool, palette_out)
        .into_iter()
        .map(|s| s.to_string_lossy().into_owned())
        .collect()
}

fn build_ffmpeg_gif_pass1_os_args(
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    raw_spool: &Path,
    palette_out: &Path,
) -> Vec<OsString> {
    let max_colors = match quality {
        MotionExportQuality::Draft => "128",
        MotionExportQuality::Publication | MotionExportQuality::Master => "256",
    };
    vec![
        OsString::from("-hide_banner"),
        OsString::from("-loglevel"),
        OsString::from("error"),
        OsString::from("-y"),
        OsString::from("-f"),
        OsString::from("rawvideo"),
        OsString::from("-video_size"),
        OsString::from(format!("{width}x{height}")),
        OsString::from("-pixel_format"),
        OsString::from("rgba"),
        OsString::from("-framerate"),
        OsString::from(fps.to_string()),
        OsString::from("-i"),
        raw_spool.as_os_str().to_os_string(),
        OsString::from("-an"),
        OsString::from("-vf"),
        OsString::from(format!("palettegen=max_colors={max_colors}:stats_mode=diff")),
        OsString::from("-frames:v"),
        OsString::from("1"),
        palette_out.as_os_str().to_os_string(),
    ]
}

/// Build Pass-2 FFmpeg argv for bounded two-pass GIF encoding (`paletteuse` reading the tiny
/// temp palette PNG generated by Pass 1, `C4 MAJOR-04`).
#[allow(clippy::too_many_arguments)]
pub fn build_ffmpeg_gif_pass2_args(
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
    raw_spool: &Path,
    palette_in: &Path,
    gif_out: &Path,
) -> Vec<String> {
    build_ffmpeg_gif_pass2_os_args(
        width,
        height,
        fps,
        quality,
        loop_mode,
        raw_spool,
        palette_in,
        gif_out,
    )
    .into_iter()
    .map(|s| s.to_string_lossy().into_owned())
    .collect()
}

#[allow(clippy::too_many_arguments)]
fn build_ffmpeg_gif_pass2_os_args(
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
    raw_spool: &Path,
    palette_in: &Path,
    gif_out: &Path,
) -> Vec<OsString> {
    let dither_spec = match quality {
        MotionExportQuality::Draft => "bayer:bayer_scale=4",
        MotionExportQuality::Publication => "bayer:bayer_scale=3",
        MotionExportQuality::Master => "sierra2_4a",
    };
    vec![
        OsString::from("-hide_banner"),
        OsString::from("-loglevel"),
        OsString::from("error"),
        OsString::from("-y"),
        OsString::from("-f"),
        OsString::from("rawvideo"),
        OsString::from("-video_size"),
        OsString::from(format!("{width}x{height}")),
        OsString::from("-pixel_format"),
        OsString::from("rgba"),
        OsString::from("-framerate"),
        OsString::from(fps.to_string()),
        OsString::from("-i"),
        raw_spool.as_os_str().to_os_string(),
        OsString::from("-i"),
        palette_in.as_os_str().to_os_string(),
        OsString::from("-an"),
        OsString::from("-lavfi"),
        OsString::from(format!(
            "[0:v][1:v]paletteuse=dither={dither_spec}:diff_mode=rectangle"
        )),
        OsString::from("-loop"),
        OsString::from(if loop_mode { "0" } else { "-1" }),
        gif_out.as_os_str().to_os_string(),
    ]
}

/// Build deterministic FFmpeg argv for piped single-pass formats (`Mp4`, `Webp`, `Webm`) without
/// any shell invocation (`M1`). `Gif` intentionally returns `Err` here because GIF uses bounded
/// two-pass `build_ffmpeg_gif_pass1_args` + `build_ffmpeg_gif_pass2_args` (`C4 MAJOR-04`).
#[allow(clippy::too_many_arguments)]
pub fn build_ffmpeg_args(
    format: MotionExportFormat,
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
    has_libx264: bool,
    has_videotoolbox: bool,
    has_h264_metadata_bsf: bool,
    tmp_out: &Path,
) -> Result<Vec<String>, DesktopError> {
    Ok(build_ffmpeg_os_args(
        format,
        width,
        height,
        fps,
        quality,
        loop_mode,
        has_libx264,
        has_videotoolbox,
        has_h264_metadata_bsf,
        tmp_out,
    )?
    .into_iter()
    .map(|s| s.to_string_lossy().into_owned())
    .collect())
}

#[allow(clippy::too_many_arguments)]
fn build_ffmpeg_os_args(
    format: MotionExportFormat,
    width: u32,
    height: u32,
    fps: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
    has_libx264: bool,
    has_videotoolbox: bool,
    has_h264_metadata_bsf: bool,
    tmp_out: &Path,
) -> Result<Vec<OsString>, DesktopError> {
    if format == MotionExportFormat::Gif {
        return Err(DesktopError::BadRequest(
            "GIF export uses bounded two-pass palettegen/paletteuse (build_ffmpeg_gif_pass1_args + build_ffmpeg_gif_pass2_args)"
                .to_string(),
        ));
    }
    let mut args = vec![
        "-hide_banner".to_string(),
        "-loglevel".to_string(),
        "error".to_string(),
        "-y".to_string(),
        "-f".to_string(),
        "rawvideo".to_string(),
        "-video_size".to_string(),
        format!("{width}x{height}"),
        "-pixel_format".to_string(),
        "rgba".to_string(),
        "-framerate".to_string(),
        fps.to_string(),
        "-i".to_string(),
        "pipe:0".to_string(),
        "-an".to_string(),
    ];

    match format {
        MotionExportFormat::Mp4 => {
            // Compute H.264 Level from ISO/IEC 14496-10 macroblock frame & rate limits (`#48 #5`).
            let mb_per_frame = u64::from(width.div_ceil(16)) * u64::from(height.div_ceil(16));
            let mb_per_sec = mb_per_frame.saturating_mul(u64::from(fps));
            let h264_level = if mb_per_sec <= 522_240 && mb_per_frame <= 8_704 {
                "4.2"
            } else if mb_per_sec <= 983_040 && mb_per_frame <= 36_864 {
                "5.1"
            } else if mb_per_sec <= 2_073_600 && mb_per_frame <= 36_864 {
                "5.2"
            } else {
                "6.0"
            };
            if has_libx264 {
                let (crf, preset) = match quality {
                    MotionExportQuality::Draft => ("20", "veryfast"),
                    MotionExportQuality::Publication => ("16", "medium"),
                    MotionExportQuality::Master => ("14", "slow"),
                };
                args.extend([
                    "-vf".to_string(),
                    "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p"
                        .to_string(),
                    "-c:v".to_string(),
                    "libx264".to_string(),
                    "-profile:v".to_string(),
                    "high".to_string(),
                    "-level:v".to_string(),
                    h264_level.to_string(),
                    "-crf".to_string(),
                    crf.to_string(),
                    "-preset".to_string(),
                    preset.to_string(),
                    "-maxrate".to_string(),
                    "8000k".to_string(),
                    "-bufsize".to_string(),
                    "24000k".to_string(),
                    "-colorspace".to_string(),
                    "bt709".to_string(),
                    "-color_primaries".to_string(),
                    "bt709".to_string(),
                    "-color_trc".to_string(),
                    "bt709".to_string(),
                ]);
                if has_h264_metadata_bsf {
                    args.extend([
                        "-bsf:v".to_string(),
                        "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0:sample_aspect_ratio=1/1"
                            .to_string(),
                    ]);
                }
                args.extend(["-movflags".to_string(), "+faststart".to_string()]);
            } else if has_videotoolbox {
                let bitrate = match quality {
                    MotionExportQuality::Draft => "5000k",
                    MotionExportQuality::Publication => "8000k",
                    MotionExportQuality::Master => "14000k",
                };
                args.extend([
                    "-vf".to_string(),
                    "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,setsar=1,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,format=yuv420p"
                        .to_string(),
                    "-c:v".to_string(),
                    "h264_videotoolbox".to_string(),
                    "-b:v".to_string(),
                    bitrate.to_string(),
                    "-colorspace".to_string(),
                    "bt709".to_string(),
                    "-color_primaries".to_string(),
                    "bt709".to_string(),
                    "-color_trc".to_string(),
                    "bt709".to_string(),
                    "-movflags".to_string(),
                    "+faststart".to_string(),
                ]);
            } else {
                return Err(DesktopError::ToolError(
                    "FFmpeg does not provide libx264 or h264_videotoolbox encoder".to_string(),
                ));
            }
        }
        MotionExportFormat::Webp => {
            let webp_quality = match quality {
                MotionExportQuality::Draft => "75",
                MotionExportQuality::Publication => "88",
                MotionExportQuality::Master => "96",
            };
            args.extend([
                "-c:v".to_string(),
                "libwebp_anim".to_string(),
                "-lossless".to_string(),
                "0".to_string(),
                "-quality".to_string(),
                webp_quality.to_string(),
                "-compression_level".to_string(),
                "4".to_string(),
                "-preset".to_string(),
                "drawing".to_string(),
                "-loop".to_string(),
                if loop_mode { "0" } else { "1" }.to_string(),
            ]);
        }
        MotionExportFormat::Gif => unreachable!("handled above"),
        MotionExportFormat::Webm => {
            // C4 MAJOR-04 & MAJOR-11: explicit BT.709 color matrix + quality-scaled VP9 CRF.
            let crf = match quality {
                MotionExportQuality::Draft => "30",
                MotionExportQuality::Publication => "22",
                MotionExportQuality::Master => "15",
            };
            args.extend([
                "-vf".to_string(),
                "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p"
                    .to_string(),
                "-c:v".to_string(),
                "libvpx-vp9".to_string(),
                "-crf".to_string(),
                crf.to_string(),
                "-b:v".to_string(),
                "0".to_string(),
                "-colorspace".to_string(),
                "bt709".to_string(),
                "-color_primaries".to_string(),
                "bt709".to_string(),
                "-color_trc".to_string(),
                "bt709".to_string(),
                "-row-mt".to_string(),
                "1".to_string(),
            ]);
        }
    }

    let mut os_args: Vec<OsString> = args.into_iter().map(OsString::from).collect();
    os_args.push(tmp_out.as_os_str().to_os_string());
    Ok(os_args)
}

fn random_session_nonce() -> String {
    let mut raw = [0u8; 8];
    if getrandom::fill(&mut raw).is_err() {
        return format!(
            "{:x}",
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map(|d| d.as_nanos())
                .unwrap_or(0)
        );
    }
    let mut out = String::with_capacity(16);
    for b in raw {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

#[allow(clippy::too_many_arguments)]
fn spawn_export_session(
    ffmpeg_bin: &Path,
    has_libx264: bool,
    has_videotoolbox: bool,
    has_h264_metadata_bsf: bool,
    target_path: PathBuf,
    format: MotionExportFormat,
    width: u32,
    height: u32,
    fps: u32,
    total_frames: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
) -> Result<(String, Arc<ActiveExportSession>), DesktopError> {
    let expected_frame_bytes = validate_export_params(format, width, height, fps, total_frames)?;
    let parent = target_path
        .parent()
        .ok_or_else(|| DesktopError::BadRequest("Export path has no parent directory".to_string()))?;
    let nonce = random_session_nonce();
    let session_id = format!("vid-{}-{nonce}", std::process::id());
    let tmp_path = parent.join(format!(
        ".figsmith-vid.tmp.{}.{nonce}.{}",
        std::process::id(),
        format.extension()
    ));

    // Pre-create `tmp_path` exclusively with `0600` mode to defeat symlink races (`SEC-10`).
    let create_private_tmp = |path: &Path| -> Result<File, DesktopError> {
        let mut opts = OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        Ok(opts.open(path)?)
    };
    let _ = create_private_tmp(&tmp_path)?;

    if format == MotionExportFormat::Gif {
        // C4 MAJOR-04: Bounded two-pass GIF export — spool incoming RGBA frames to a `0600`
        // temp file via bounded `sync_channel(4)` so RAM stays < 50 MiB, then run Pass 1
        // (`palettegen` -> temp PNG) and Pass 2 (`paletteuse` -> final GIF) in `finish()`.
        let raw_spool_path = parent.join(format!(
            ".figsmith-vid.raw.{}.{nonce}.rgba",
            std::process::id()
        ));
        let palette_path = parent.join(format!(
            ".figsmith-vid.pal.{}.{nonce}.png",
            std::process::id()
        ));

        let spool_file = match create_private_tmp(&raw_spool_path) {
            Ok(f) => f,
            Err(e) => {
                let _ = fs::remove_file(&tmp_path);
                return Err(e);
            }
        };
        if let Err(e) = create_private_tmp(&palette_path) {
            drop(spool_file);
            let _ = fs::remove_file(&raw_spool_path);
            let _ = fs::remove_file(&tmp_path);
            return Err(e);
        }

        let (tx, rx) = mpsc::sync_channel::<Vec<u8>>(FRAME_CHANNEL_BOUND);
        let writer_thread = thread::spawn(move || -> Result<(), String> {
            let mut writer = BufWriter::with_capacity(256 * 1024, spool_file);
            while let Ok(frame) = rx.recv() {
                writer
                    .write_all(&frame)
                    .map_err(|e| format!("write to GIF raw spool: {e}"))?;
            }
            writer
                .flush()
                .map_err(|e| format!("flush GIF raw spool: {e}"))?;
            Ok(())
        });

        let now = Instant::now();
        let session = Arc::new(ActiveExportSession {
            target_path,
            tmp_path,
            gif_two_pass: Some(GifTwoPassContext {
                ffmpeg_bin: ffmpeg_bin.to_path_buf(),
                raw_spool_path,
                palette_path,
                width,
                height,
                fps,
                quality,
                loop_mode,
            }),
            expected_frame_bytes,
            total_frames,
            pushed_frames: AtomicU32::new(0),
            started_at: now,
            last_activity: Mutex::new(now),
            tx: Mutex::new(Some(tx)),
            child: Mutex::new(None),
            writer_thread: Mutex::new(Some(writer_thread)),
            stderr_thread: Mutex::new(None),
            cancelled: AtomicBool::new(false),
            committed: AtomicBool::new(false),
        });

        return Ok((session_id, session));
    }

    let args = match build_ffmpeg_os_args(
        format,
        width,
        height,
        fps,
        quality,
        loop_mode,
        has_libx264,
        has_videotoolbox,
        has_h264_metadata_bsf,
        &tmp_path,
    ) {
        Ok(a) => a,
        Err(e) => {
            let _ = fs::remove_file(&tmp_path);
            return Err(e);
        }
    };

    let mut child = match Command::new(ffmpeg_bin)
        .args(&args)
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(Stdio::piped())
        .spawn()
    {
        Ok(c) => c,
        Err(e) => {
            let _ = fs::remove_file(&tmp_path);
            return Err(DesktopError::ToolError(format!("Failed to spawn ffmpeg: {e}")));
        }
    };

    let mut child_stdin = child.stdin.take().ok_or_else(|| {
        let _ = child.kill();
        let _ = child.wait();
        let _ = fs::remove_file(&tmp_path);
        DesktopError::ToolError("FFmpeg stdin pipe unavailable".to_string())
    })?;
    let child_stderr = child.stderr.take();

    let (tx, rx) = mpsc::sync_channel::<Vec<u8>>(FRAME_CHANNEL_BOUND);
    let writer_thread = thread::spawn(move || -> Result<(), String> {
        while let Ok(frame) = rx.recv() {
            child_stdin
                .write_all(&frame)
                .map_err(|e| format!("write to ffmpeg stdin: {e}"))?;
        }
        child_stdin
            .flush()
            .map_err(|e| format!("flush ffmpeg stdin: {e}"))?;
        Ok(())
    });

    let stderr_thread = thread::spawn(move || match child_stderr {
        Some(err_pipe) => read_bounded_stderr(err_pipe, MAX_STDERR_BYTES),
        None => String::new(),
    });

    let now = Instant::now();
    let session = Arc::new(ActiveExportSession {
        target_path,
        tmp_path,
        gif_two_pass: None,
        expected_frame_bytes,
        total_frames,
        pushed_frames: AtomicU32::new(0),
        started_at: now,
        last_activity: Mutex::new(now),
        tx: Mutex::new(Some(tx)),
        child: Mutex::new(Some(child)),
        writer_thread: Mutex::new(Some(writer_thread)),
        stderr_thread: Mutex::new(Some(stderr_thread)),
        cancelled: AtomicBool::new(false),
        committed: AtomicBool::new(false),
    });

    Ok((session_id, session))
}

async fn resolve_probed_ffmpeg_async(
    state: &MotionExportState,
) -> Result<ProbedFfmpeg, DesktopError> {
    if let Some(p) = state.get_cached_probe() {
        return Ok(p);
    }
    let probed = tauri::async_runtime::spawn_blocking(|| {
        let dirs = ffmpeg_search_dirs();
        probe_ffmpeg_in_dirs(&dirs)
    })
    .await
    .map_err(|e| DesktopError::ToolError(format!("FFmpeg probe worker failed: {e}")))?;
    state.store_positive_probe(&probed);
    Ok(probed)
}

#[tauri::command]
pub async fn motion_export_probe(
    state: State<'_, MotionExportState>,
) -> Result<MotionExportCapabilities, DesktopError> {
    let probed = resolve_probed_ffmpeg_async(&state).await?;
    Ok(probed.capabilities)
}

#[tauri::command]
#[allow(clippy::too_many_arguments)]
pub async fn motion_export_start(
    last_dir: State<'_, LastExportDir>,
    state: State<'_, MotionExportState>,
    format: MotionExportFormat,
    width: u32,
    height: u32,
    fps: u32,
    total_frames: u32,
    quality: MotionExportQuality,
    loop_mode: bool,
    suggested_name: String,
) -> Result<Option<MotionExportSession>, DesktopError> {
    let _ = validate_export_params(format, width, height, fps, total_frames)?;

    state.evict_stale_sessions();
    {
        let map = state
            .sessions
            .lock()
            .map_err(|_| DesktopError::ToolError("Export session map lock poisoned".to_string()))?;
        if map.len() >= MAX_CONCURRENT_SESSIONS {
            return Err(DesktopError::BadRequest(format!(
                "Maximum concurrent video exports ({MAX_CONCURRENT_SESSIONS}) reached; cancel or finish an active export first."
            )));
        }
    }

    // Run uncached FFmpeg probe on blocking thread pool (`M2`).
    let probed = resolve_probed_ffmpeg_async(&state).await?;
    let Some(ffmpeg_bin) = probed.binary_path.clone() else {
        return Err(DesktopError::ToolError(
            "System ffmpeg not found. Install ffmpeg or use the built-in browser encoder."
                .to_string(),
        ));
    };
    let encoder_ok = match format {
        MotionExportFormat::Mp4 => probed.capabilities.encoders.h264,
        MotionExportFormat::Webp => probed.capabilities.encoders.webp,
        MotionExportFormat::Gif => probed.capabilities.encoders.gif,
        MotionExportFormat::Webm => probed.capabilities.encoders.webm,
    };
    if !encoder_ok {
        return Err(DesktopError::ToolError(format!(
            "Installed ffmpeg lacks required encoder for {}",
            format.label()
        )));
    }

    let safe_name: String = suggested_name
        .chars()
        .filter(|c| *c != '/' && *c != '\\' && *c != '\0')
        .collect();
    let ext = format.extension();
    let file_name = if safe_name.is_empty() {
        format!("figure-motion.{ext}")
    } else if safe_name
        .to_ascii_lowercase()
        .ends_with(&format!(".{ext}"))
    {
        safe_name
    } else {
        format!("{safe_name}.{ext}")
    };

    let mut dialog = rfd::AsyncFileDialog::new()
        .set_file_name(&file_name)
        .add_filter(format.label(), &[ext]);
    if let Some(dir) = last_dir.get() {
        dialog = dialog.set_directory(dir);
    }
    let Some(handle) = dialog.save_file().await else {
        return Ok(None);
    };
    let target_path = handle.path().to_path_buf();
    if let Some(parent) = target_path.parent() {
        last_dir.set(parent.to_path_buf());
    }

    let target_str = target_path.to_string_lossy().to_string();
    let has_libx264 = probed.has_libx264;
    let has_videotoolbox = probed.has_videotoolbox;
    let has_h264_metadata_bsf = probed.has_h264_metadata_bsf;

    let (session_id, session) = tauri::async_runtime::spawn_blocking(move || {
        spawn_export_session(
            &ffmpeg_bin,
            has_libx264,
            has_videotoolbox,
            has_h264_metadata_bsf,
            target_path,
            format,
            width,
            height,
            fps,
            total_frames,
            quality,
            loop_mode,
        )
    })
    .await
    .map_err(|e| DesktopError::ToolError(format!("Export start worker failed: {e}")))??;

    let over_cap = {
        let mut map = state
            .sessions
            .lock()
            .map_err(|_| DesktopError::ToolError("Export session map lock poisoned".to_string()))?;
        if map.len() >= MAX_CONCURRENT_SESSIONS {
            true
        } else {
            map.insert(session_id.clone(), session.clone());
            false
        }
    };
    if over_cap {
        // Abort outside `state.sessions` lock so cancel/exit never contend on FFmpeg join (`#48 #9`).
        session.abort();
        return Err(DesktopError::BadRequest(format!(
            "Maximum concurrent video exports ({MAX_CONCURRENT_SESSIONS}) reached"
        )));
    }

    Ok(Some(MotionExportSession {
        session_id,
        target_path: target_str,
    }))
}

#[tauri::command]
pub async fn motion_export_push_frame(
    app: tauri::AppHandle,
    state: State<'_, MotionExportState>,
    request: Request<'_>,
) -> Result<(), DesktopError> {
    let session_id = request
        .headers()
        .get("x-session-id")
        .and_then(|v| v.to_str().ok())
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .ok_or_else(|| DesktopError::BadRequest("Missing x-session-id header".to_string()))?
        .to_string();

    let frame_index: u32 = request
        .headers()
        .get("x-frame-index")
        .and_then(|v| v.to_str().ok())
        .ok_or_else(|| DesktopError::BadRequest("Missing x-frame-index header".to_string()))?
        .trim()
        .parse()
        .map_err(|_| DesktopError::BadRequest("Invalid x-frame-index header".to_string()))?;

    // Look up session and validate frame_index + payload byte length BEFORE cloning (`SEC-10`, `L1`).
    let session = {
        let map = state
            .sessions
            .lock()
            .map_err(|_| DesktopError::ToolError("Export session map lock poisoned".to_string()))?;
        map.get(&session_id).cloned().ok_or_else(|| {
            DesktopError::BadRequest(format!("Unknown motion export session '{session_id}'"))
        })?
    };

    if frame_index >= session.total_frames {
        return Err(DesktopError::BadRequest(format!(
            "frameIndex {frame_index} out of range (totalFrames={})",
            session.total_frames
        )));
    }

    let expected_len = session.expected_frame_bytes;
    let bytes = match request.body() {
        InvokeBody::Raw(raw) => {
            if raw.len() != expected_len {
                return Err(DesktopError::BadRequest(format!(
                    "Invalid RGBA frame byte length: got {}, expected {expected_len}",
                    raw.len()
                )));
            }
            raw.clone()
        }
        InvokeBody::Json(val) => {
            // Optional JSON byte-array fallback (still strictly length-checked before allocating).
            let Some(arr) = val.as_array() else {
                return Err(DesktopError::BadRequest(
                    "motion_export_push_frame requires raw binary RGBA payload".to_string(),
                ));
            };
            if arr.len() != expected_len {
                return Err(DesktopError::BadRequest(format!(
                    "Invalid RGBA frame byte length: got {}, expected {expected_len}",
                    arr.len()
                )));
            }
            let mut out = Vec::with_capacity(expected_len);
            for v in arr {
                let b = v
                    .as_u64()
                    .and_then(|n| u8::try_from(n).ok())
                    .ok_or_else(|| {
                        DesktopError::BadRequest("Non-byte element in JSON RGBA fallback".to_string())
                    })?;
                out.push(b);
            }
            out
        }
    };

    let total_frames = session.total_frames;
    let push_res = tauri::async_runtime::spawn_blocking(move || {
        session.push_frame_bytes(frame_index, bytes)
    })
    .await
    .map_err(|e| DesktopError::ToolError(format!("Frame push worker failed: {e}")))?;

    if let Err(err) = push_res {
        // Remove session only on fatal FFmpeg exit (`ToolError`), NOT on stray `BadRequest`
        // (e.g., late frame arriving after `finish()` closed `tx`, `#48 #6`).
        if matches!(err, DesktopError::ToolError(_)) {
            if let Ok(mut map) = state.sessions.lock() {
                map.remove(&session_id);
            }
        }
        return Err(err);
    }

    let completed = frame_index.saturating_add(1);
    if frame_index == 0 || frame_index.is_multiple_of(5) || completed >= total_frames {
        let _ = app.emit(
            "figsmith:motion-export-progress",
            MotionExportProgressEvent {
                session_id,
                frame: completed,
                total_frames,
            },
        );
    }

    Ok(())
}

#[tauri::command]
pub async fn motion_export_finish(
    state: State<'_, MotionExportState>,
    session_id: String,
    attribution_markdown: Option<String>,
) -> Result<MotionExportFinishResponse, DesktopError> {
    // Keep session registered while finalizing so `motion_export_cancel` / app exit can interrupt
    // `ffmpeg` cleanly (`H3`); remove it unconditionally once `finish()` returns.
    let session = {
        let map = state
            .sessions
            .lock()
            .map_err(|_| DesktopError::ToolError("Export session map lock poisoned".to_string()))?;
        map.get(&session_id).cloned().ok_or_else(|| {
            DesktopError::BadRequest(format!("Unknown motion export session '{session_id}'"))
        })?
    };

    let res = tauri::async_runtime::spawn_blocking(move || {
        session.finish(attribution_markdown.as_deref())
    })
    .await
    .map_err(|e| DesktopError::ToolError(format!("Export finish worker failed: {e}")));

    if let Ok(mut map) = state.sessions.lock() {
        map.remove(&session_id);
    }

    res?
}

#[tauri::command]
pub async fn motion_export_cancel(
    state: State<'_, MotionExportState>,
    session_id: String,
) -> Result<(), DesktopError> {
    let session = state
        .sessions
        .lock()
        .map_err(|_| DesktopError::ToolError("Export session map lock poisoned".to_string()))?
        .remove(&session_id);

    if let Some(sess) = session {
        sess.request_cancel();
        tauri::async_runtime::spawn_blocking(move || sess.abort())
            .await
            .map_err(|e| DesktopError::ToolError(format!("Export cancel worker failed: {e}")))?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[cfg(unix)]
    fn make_mock_exec(dir: &Path, name: &str, script: &str) -> PathBuf {
        use std::os::unix::fs::PermissionsExt;
        let p = dir.join(name);
        fs::write(&p, script).unwrap();
        fs::set_permissions(&p, fs::Permissions::from_mode(0o755)).unwrap();
        p
    }

    #[test]
    fn detects_missing_or_mock_ffmpeg_without_panic_and_never_caches_negative() {
        let empty = tempdir().unwrap();
        let state = MotionExportState::default();
        let missing = probe_ffmpeg_in_dirs(&[empty.path().to_path_buf()]);
        if std::env::var_os("FIGSMITH_FFMPEG_PATH").is_none() {
            assert!(!missing.capabilities.ffmpeg_available);
            assert!(!missing.capabilities.encoders.h264);
            state.store_positive_probe(&missing);
            assert!(state.get_cached_probe().is_none(), "negative probe must not cache");
        }

        #[cfg(unix)]
        if std::env::var_os("FIGSMITH_FFMPEG_PATH").is_none() {
            let dir = tempdir().unwrap();
            make_mock_exec(
                dir.path(),
                "ffmpeg",
                "#!/bin/sh\nif [ \"$1\" = \"-version\" ]; then\n  echo \"ffmpeg version 8.0.1-mock\"\n  exit 0\nfi\nif [ \"$2\" = \"-bsfs\" ]; then\n  echo \"Bitstream filters:\"\n  echo \"h264_metadata\"\n  exit 0\nfi\necho \" V....D libx264              H.264\"\necho \" V....D libwebp_anim         WebP\"\necho \" V....D gif                  GIF\"\necho \" V....D libvpx-vp9           VP9\"\n",
            );
            let probed = probe_ffmpeg_in_dirs(&[dir.path().to_path_buf()]);
            assert!(probed.capabilities.ffmpeg_available);
            assert!(probed.has_h264_metadata_bsf);
            assert_eq!(
                probed.capabilities.ffmpeg_version.as_deref(),
                Some("ffmpeg version 8.0.1-mock")
            );
            assert!(probed.capabilities.encoders.h264);
            assert!(probed.capabilities.encoders.webp);
            assert!(probed.capabilities.encoders.gif);
            assert!(probed.capabilities.encoders.webm);
            state.store_positive_probe(&probed);
            assert!(state.get_cached_probe().is_some());
        }
    }

    #[test]
    fn builds_bt709_h264_faststart_videotoolbox_webp_gif_and_webm_args_deterministically() {
        let out = Path::new("/tmp/out.mp4");
        let mp4 = build_ffmpeg_args(
            MotionExportFormat::Mp4,
            1920,
            1080,
            30,
            MotionExportQuality::Publication,
            false,
            true,
            false,
            true,
            out,
        )
        .unwrap();
        assert!(mp4.contains(&"libx264".to_string()));
        assert!(mp4.contains(&"high".to_string()));
        assert!(mp4.contains(&"4.2".to_string()));
        assert!(mp4.contains(&"16".to_string()));
        assert!(mp4.contains(&"bt709".to_string()));
        assert!(mp4.contains(&"+faststart".to_string()));
        assert!(mp4.iter().any(|a| a.contains("h264_metadata=colour_primaries=1")));

        // Without h264_metadata BSF, omits -bsf:v; MB-rate H.264 levels: 4K30->5.1, 4K60->5.2, 4K120->6.0 (`#48 #5`)
        let mp4_4k30 = build_ffmpeg_args(
            MotionExportFormat::Mp4,
            3840,
            2160,
            30,
            MotionExportQuality::Master,
            false,
            true,
            false,
            false,
            out,
        )
        .unwrap();
        assert!(mp4_4k30.windows(2).any(|w| w == ["-level:v", "5.1"]));
        assert!(!mp4_4k30.iter().any(|a| a.contains("h264_metadata")));

        let mp4_4k60 = build_ffmpeg_args(
            MotionExportFormat::Mp4,
            3840,
            2160,
            60,
            MotionExportQuality::Master,
            false,
            true,
            false,
            false,
            out,
        )
        .unwrap();
        assert!(mp4_4k60.windows(2).any(|w| w == ["-level:v", "5.2"]));

        let mp4_4k120 = build_ffmpeg_args(
            MotionExportFormat::Mp4,
            3840,
            2160,
            120,
            MotionExportQuality::Master,
            false,
            true,
            false,
            false,
            out,
        )
        .unwrap();
        assert!(mp4_4k120.windows(2).any(|w| w == ["-level:v", "6.0"]));

        // VideoToolbox fallback preserves BT.709 color conversion & quality-scaled bitrate
        let vt = build_ffmpeg_args(
            MotionExportFormat::Mp4,
            1920,
            1080,
            30,
            MotionExportQuality::Master,
            false,
            false,
            true,
            false,
            out,
        )
        .unwrap();
        assert!(vt.contains(&"h264_videotoolbox".to_string()));
        assert!(vt.windows(2).any(|w| w == ["-b:v", "14000k"]));
        assert!(vt.iter().any(|a| a.contains("out_color_matrix=bt709")));
        assert!(vt.iter().any(|a| a.contains("setparams=color_primaries=bt709")));

        let webp = build_ffmpeg_args(
            MotionExportFormat::Webp,
            1080,
            1080,
            15,
            MotionExportQuality::Publication,
            true,
            false,
            false,
            false,
            Path::new("/tmp/out.webp"),
        )
        .unwrap();
        assert!(webp.contains(&"libwebp_anim".to_string()));
        assert!(webp.windows(2).any(|w| w == ["-loop", "0"]));

        // Single-pass GIF is intentionally disallowed (`C4 MAJOR-04` 29.9 GiB RAM bomb).
        assert!(build_ffmpeg_args(
            MotionExportFormat::Gif,
            640,
            640,
            15,
            MotionExportQuality::Draft,
            false,
            false,
            false,
            false,
            Path::new("/tmp/out.gif"),
        )
        .is_err());

        // Bounded two-pass GIF args: Pass 1 palettegen -> temp PNG, Pass 2 paletteuse -> GIF (zero split!)
        let gif_p1 = build_ffmpeg_gif_pass1_args(
            640,
            640,
            15,
            MotionExportQuality::Publication,
            Path::new("/tmp/spool.rgba"),
            Path::new("/tmp/pal.png"),
        );
        assert!(gif_p1.iter().any(|a| a.contains("palettegen=max_colors=256")));
        assert!(!gif_p1.iter().any(|a| a.contains("split[s0][s1]")));
        assert_eq!(gif_p1.last().map(String::as_str), Some("/tmp/pal.png"));

        let gif_p2 = build_ffmpeg_gif_pass2_args(
            640,
            640,
            15,
            MotionExportQuality::Publication,
            false,
            Path::new("/tmp/spool.rgba"),
            Path::new("/tmp/pal.png"),
            Path::new("/tmp/out.gif"),
        );
        assert!(gif_p2.iter().any(|a| a.contains("paletteuse=")));
        assert!(!gif_p2.iter().any(|a| a.contains("split[s0][s1]")));
        assert!(gif_p2.windows(2).any(|w| w == ["-loop", "-1"]));
        assert_eq!(gif_p2.last().map(String::as_str), Some("/tmp/out.gif"));

        let webm = build_ffmpeg_args(
            MotionExportFormat::Webm,
            1280,
            720,
            30,
            MotionExportQuality::Publication,
            false,
            false,
            false,
            false,
            Path::new("/tmp/out.webm"),
        )
        .unwrap();
        assert!(webm.contains(&"libvpx-vp9".to_string()));
        assert!(webm.iter().any(|a| a.contains("out_color_matrix=bt709")));
        assert!(webm.windows(2).any(|w| w == ["-colorspace", "bt709"]));
        assert!(webm.windows(2).any(|w| w == ["-crf", "22"]));
    }

    #[test]
    fn validates_dimensions_frame_bounds_attribution_sidecar_and_cleans_up_on_drop() {
        // Odd dimensions rejected for H.264 / WebM
        assert_eq!(
            validate_export_params(MotionExportFormat::Mp4, 1921, 1080, 30, 30)
                .unwrap_err()
                .code(),
            "INVALID"
        );
        assert_eq!(
            validate_export_params(MotionExportFormat::Gif, 32, 32, 15, 10)
                .unwrap_err()
                .code(),
            "INVALID"
        );

        #[cfg(unix)]
        {
            let dir = tempdir().unwrap();
            // Mock ffmpeg writes piped stdin directly to the last arg (tmp_out)
            let mock = make_mock_exec(
                dir.path(),
                "ffmpeg",
                "#!/bin/sh\nout=\"\"\nfor a in \"$@\"; do out=\"$a\"; done\ncat > \"$out\"\n",
            );

            // 1. Successful stream + finish atomically creates target file AND companion .ATTRIBUTION.md
            let target = dir.path().join("demo.mp4");
            let (_sid, sess) = spawn_export_session(
                &mock,
                true,
                false,
                true,
                target.clone(),
                MotionExportFormat::Mp4,
                64,
                64,
                30,
                2,
                MotionExportQuality::Publication,
                false,
            )
            .unwrap();

            // Wrong byte length fails with INVALID
            let bad = sess.push_frame_bytes(0, vec![0u8; 10]).unwrap_err();
            assert_eq!(bad.code(), "INVALID");
            // Out-of-bounds frame index fails with INVALID
            let oob = sess.push_frame_bytes(2, vec![0u8; 64 * 64 * 4]).unwrap_err();
            assert_eq!(oob.code(), "INVALID");

            // Exact RGBA frame size succeeds (64 * 64 * 4 = 16384 bytes)
            sess.push_frame_bytes(0, vec![255u8; 64 * 64 * 4]).unwrap();
            sess.push_frame_bytes(1, vec![128u8; 64 * 64 * 4]).unwrap();
            let done = sess
                .finish(Some("# Attribution\nServier | CC-BY-3.0\n"))
                .unwrap();
            assert_eq!(done.byte_len, (64 * 64 * 4 * 2) as u64);
            assert!(target.is_file());
            let attr_path = PathBuf::from(done.attribution_path.expect("attribution sidecar path"));
            assert!(attr_path.is_file());
            assert!(fs::read_to_string(&attr_path).unwrap().contains("CC-BY-3.0"));

            // 2. Unfinished session cleans up tmp_path on Drop
            let cancel_target = dir.path().join("cancelled.mp4");
            let tmp_path = {
                let (_sid2, sess2) = spawn_export_session(
                    &mock,
                    true,
                    false,
                    true,
                    cancel_target.clone(),
                    MotionExportFormat::Mp4,
                    64,
                    64,
                    30,
                    2,
                    MotionExportQuality::Publication,
                    false,
                )
                .unwrap();
                sess2.push_frame_bytes(0, vec![1u8; 64 * 64 * 4]).unwrap();
                sess2.tmp_path.clone()
            };
            assert!(!tmp_path.exists(), "tmp file must be removed on Drop");
            assert!(!cancel_target.exists());

            // 3. C4 MAJOR-04: Bounded two-pass GIF export runs Pass 1 (palettegen) + Pass 2 (paletteuse)
            //    and deletes BOTH temp palette PNG and raw spool file afterward!
            let log_file = dir.path().join("gif_invocations.log");
            let mock_gif_ffmpeg = make_mock_exec(
                dir.path(),
                "ffmpeg-gif",
                &format!(
                    "#!/bin/sh\necho \"$*\" >> \"{}\"\nout=\"\"\nfor a in \"$@\"; do out=\"$a\"; done\nprintf 'GIF89a-mock-payload' > \"$out\"\n",
                    log_file.display()
                ),
            );
            let gif_target = dir.path().join("demo.gif");
            let (_gif_sid, gif_sess) = spawn_export_session(
                &mock_gif_ffmpeg,
                false,
                false,
                false,
                gif_target.clone(),
                MotionExportFormat::Gif,
                64,
                64,
                15,
                2,
                MotionExportQuality::Publication,
                true,
            )
            .unwrap();
            let (raw_spool_path, palette_path) = {
                let g = gif_sess.gif_two_pass.as_ref().unwrap();
                (g.raw_spool_path.clone(), g.palette_path.clone())
            };
            // Out-of-order frame rejected (`C4 MAJOR-10`)
            assert_eq!(
                gif_sess.push_frame_bytes(1, vec![1u8; 64 * 64 * 4]).unwrap_err().code(),
                "INVALID"
            );
            gif_sess.push_frame_bytes(0, vec![1u8; 64 * 64 * 4]).unwrap();
            gif_sess.push_frame_bytes(1, vec![2u8; 64 * 64 * 4]).unwrap();
            let gif_done = gif_sess.finish(None).unwrap();
            assert!(gif_target.is_file());
            assert!(gif_done.byte_len > 0);
            assert!(!palette_path.exists(), "temp palette PNG must be deleted after pass 2");
            assert!(!raw_spool_path.exists(), "temp raw spool must be deleted after pass 2");

            let inv_log = fs::read_to_string(&log_file).unwrap();
            let lines: Vec<&str> = inv_log.lines().collect();
            assert_eq!(lines.len(), 2, "GIF export must invoke ffmpeg in 2 separate passes");
            assert!(lines[0].contains("palettegen=max_colors=256"));
            assert!(!lines[0].contains("split[s0][s1]"));
            assert!(lines[1].contains("paletteuse="));
            assert!(!lines[1].contains("split[s0][s1]"));

            // 4. C4 MAJOR-10: Truncated finish() before all frames pushed fails & cleans up
            let trunc_target = dir.path().join("truncated.mp4");
            let (_tsid, tsess) = spawn_export_session(
                &mock,
                true,
                false,
                true,
                trunc_target.clone(),
                MotionExportFormat::Mp4,
                64,
                64,
                30,
                3,
                MotionExportQuality::Draft,
                false,
            )
            .unwrap();
            tsess.push_frame_bytes(0, vec![9u8; 64 * 64 * 4]).unwrap();
            let trunc_err = tsess.finish(None).unwrap_err();
            assert_eq!(trunc_err.code(), "INVALID");
            assert!(trunc_err.to_string().contains("Incomplete export"));
            assert!(!trunc_target.exists());
        }
    }
}
