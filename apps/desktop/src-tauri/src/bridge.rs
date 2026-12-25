//! Single-port multiplexed BioSuite & MCP loopback bridge (`127.0.0.1:47861`, `Rulings R-06, R-18`).
//!
//! Multiplexes `/ws`, Streamable HTTP `/mcp`, and `/api/biosuite/*` on `127.0.0.1:47861`
//! (with ephemeral `127.0.0.1:0` fallback if `:47861` is already occupied, never clobbering
//! an active Desktop discovery file).
//!
//! Security invariants enforced strictly in order:
//! 1. Loopback peer IP (`127.0.0.1` / `::1`) only.
//! 2. Pre-auth admission BEFORE reading bodies:
//!    - Single `Host` header strictly matching `127.0.0.1:<port>`, `localhost:<port>`, or `[::1]:<port>` (`403` otherwise).
//!    - Absent OR allowlisted `Origin` (`tauri://localhost`, `http://tauri.localhost`, `https://tauri.localhost`,
//!      `figasset://localhost`, or `http://127.0.0.1[:port]` / `http://localhost[:port]` / `http://[::1][:port]`;
//!      rejects `null`, duplicate, userinfo, path, or suffix-lookalike like `localhost.evil.com` with `403`).
//! 3. Constant-time `Authorization: Bearer <token>` check on ALL endpoints including `/ws` (`401` on mismatch).
//! 4. Strict payload caps (`4 MiB` ordinary JSON, `47 MiB` for `/api/biosuite/push`, `413` before allocation).
//! 5. Owner-only `0700` `~/.figsmith/` dir and atomic `0600` create-new + `fsync` + rename
//!    `desktop-runtime.json` (refusing symlinks and foreign ownership; cleaned up on exit ONLY
//!    when both PID and handoff token still match).

use crate::error::DesktopError;
use crate::privacy::{
    enforce_preview_privacy, DocumentSensitivity, PrivacyState, PrivacyTier,
};
use base64::Engine as _;
use figsmith_cli::catalog::Catalog;
use figsmith_cli::engine::Branch;
use figsmith_cli::mcp::FigSmithMcpServer;
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::Workspace;
use figsmith_core::biosuite::PrivacyPolicy;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{HashMap, VecDeque};
use std::fs::{self, DirBuilder, OpenOptions};
use std::io::{ErrorKind, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const MAX_HTTP_CONNS: usize = 64;
const MAX_PUSH_REPLAYS: usize = 256;
const HTTP_TOTAL_DEADLINE: Duration = Duration::from_secs(15);

pub const DEFAULT_BRIDGE_PORT: u16 = 47861;
pub const HEADLESS_FALLBACK_PORT: u16 = 47862;
pub const PSTASH_BRIDGE_PORT: u16 = 47821;
pub const FLOWCYTO_BRIDGE_PORT: u16 = 47831;
pub const SIGCURVE_BRIDGE_PORT: u16 = 47841;
pub const PIXELOGY_BRIDGE_PORT: u16 = 47851;

const MAX_HEADER_BYTES: usize = 32 * 1024;
const MAX_ORDINARY_JSON_BYTES: usize = 4 * 1024 * 1024;
const MAX_PUSH_REQUEST_BYTES: usize = 47 * 1024 * 1024;
const MAX_DECODED_MEDIA_BYTES: usize = 32 * 1024 * 1024;
const MAX_WS_CLIENTS: usize = 16;
const WS_HANDSHAKE_TIMEOUT: Duration = Duration::from_secs(5);
const WS_IDLE_READ_TIMEOUT: Duration = Duration::from_secs(60);

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct BioSuitePorts {
    pub figsmith: u16,
    pub pstash: u16,
    pub flowcyto: u16,
    pub sigcurve: u16,
    pub pixelogy: u16,
}

impl Default for BioSuitePorts {
    fn default() -> Self {
        Self {
            figsmith: DEFAULT_BRIDGE_PORT,
            pstash: PSTASH_BRIDGE_PORT,
            flowcyto: FLOWCYTO_BRIDGE_PORT,
            sigcurve: SIGCURVE_BRIDGE_PORT,
            pixelogy: PIXELOGY_BRIDGE_PORT,
        }
    }
}

/// On-disk `~/.figsmith/desktop-runtime.json` matching `SCENE_SCHEMA_V1.md §6`.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct DesktopRuntimeFile {
    pub version: u32,
    pub app: String,
    pub app_version: String,
    pub pid: u32,
    pub started_at: String,
    pub ws_url: String,
    pub mcp_http_url: String,
    pub handoff_token: String,
    pub privacy_mode: PrivacyTier,
    pub protocols: Vec<String>,
}

/// Public runtime metadata returned to the trusted Tauri frontend via IPC
/// (intentionally omits `handoff_token` per `SCENE_SCHEMA_V1.md §6`: never put credentials in renderer!).
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DesktopRuntimeInfo {
    pub app: String,
    pub identifier: String,
    pub version: String,
    pub pid: u32,
    pub host: String,
    pub port: u16,
    pub ws_url: String,
    pub mcp_http_url: String,
    pub runtime_file: String,
    pub protocol_scheme: String,
    pub biosuite_ports: BioSuitePorts,
    pub owned_runtime_file: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct BioSuiteStatusResponse {
    pub app: String,
    pub version: u32,
    pub protocols: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PushRequest {
    pub protocol: String,
    pub request_id: String,
    pub document_id: String,
    pub base_rev: i64,
    pub node_id: String,
    pub layer_id: String,
    pub origin_mm: [f64; 2],
    pub panel: serde_json::Value,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct PushAck {
    pub request_id: String,
    pub document_id: String,
    pub rev: i64,
    pub node_id: String,
    pub status: String,
}

/// Discovered local BioSuite sibling peer verified for ownership, live PID, and literal loopback.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct VerifiedBioSuitePeer {
    pub app: String,
    pub port: u16,
    pub pid: u32,
    pub ws_url: String,
    pub protocols: Vec<String>,
}

/// Live document sync payload emitted whenever an MCP tool creates or mutates a document.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct McpDocSyncEvent {
    pub document_id: String,
    pub rev: u32,
    pub tool: String,
    pub created: bool,
    pub doc_json: String,
}

/// Live MCP tool call telemetry event (metadata only — never secrets or raw pixels).
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct McpToolActivityEvent {
    pub tool: String,
    pub ok: bool,
    pub document_id: Option<String>,
    pub rev: Option<u32>,
}

pub type McpDocSyncCallback = Arc<dyn Fn(McpDocSyncEvent) + Send + Sync>;
pub type McpToolActivityCallback = Arc<dyn Fn(McpToolActivityEvent) + Send + Sync>;

fn privacy_tier_to_policy(tier: PrivacyTier) -> PrivacyPolicy {
    match tier {
        PrivacyTier::OpenLocalDefault => PrivacyPolicy {
            metrics_only: false,
            airgapped: false,
        },
        PrivacyTier::MetricsOnlyRedaction => PrivacyPolicy {
            metrics_only: true,
            airgapped: false,
        },
        PrivacyTier::AirgappedLocalOnly => PrivacyPolicy {
            metrics_only: true,
            airgapped: true,
        },
    }
}

#[derive(Default)]
struct BridgeSessionState {
    /// Replay cache keyed by `request_id` -> `(payload_sha256, ack)` per `SCENE_SCHEMA_V1.md §6`.
    push_replays: HashMap<String, (String, PushAck)>,
    /// FIFO order of `push_replays` keys for bounded eviction (`SEC-13`).
    push_replay_order: VecDeque<String>,
    /// Current document sensitivity used to enforce `PRIVACY_PIXEL_REDACTED` on `/mcp`.
    document_sensitivity: DocumentSensitivity,
    /// Optional callback invoked when an MCP tool creates or mutates a document.
    on_doc_sync: Option<McpDocSyncCallback>,
    /// Optional callback invoked after every MCP `tools/call` for live Copilot status ticker.
    on_tool_activity: Option<McpToolActivityCallback>,
    /// Active per-run Animate-mode scoped bearer tokens (`token -> pinned documentId`, `C1`).
    animate_scopes: HashMap<String, Option<String>>,
}

/// RAII guard for a per-run server-enforced Animate-mode MCP bearer token (`SEC-01`, `C1`, `#53 #7`).
///
/// On drop, removes the token from `session.animate_scopes` AND waits for any in-flight Animate
/// MCP dispatch holding `animate_rw.read()` to finish before returning, eliminating any TOCTOU
/// race between token revocation and rollback.
pub struct ScopedAnimateToken {
    token: String,
    session: Arc<Mutex<BridgeSessionState>>,
    animate_rw: Arc<std::sync::RwLock<()>>,
}

impl ScopedAnimateToken {
    pub fn token(&self) -> &str {
        &self.token
    }
}

impl Drop for ScopedAnimateToken {
    fn drop(&mut self) {
        if let Ok(mut guard) = self.session.lock() {
            guard.animate_scopes.remove(&self.token);
        }
        // Barrier: wait for any in-flight scoped `/mcp` dispatch to complete before returning.
        let _drain = self.animate_rw.write();
    }
}

/// Lifecycle guard for the bound loopback bridge server and `~/.figsmith/desktop-runtime.json`.
pub struct DesktopRuntimeHandle {
    pub info: DesktopRuntimeInfo,
    runtime_dir: PathBuf,
    runtime_file_path: PathBuf,
    started_at: String,
    protocols: Vec<String>,
    handoff_token: String,
    owned_runtime_file: bool,
    shutdown: Arc<AtomicBool>,
    listener_port: Option<u16>,
    thread: Option<JoinHandle<()>>,
    session: Arc<Mutex<BridgeSessionState>>,
    animate_rw: Arc<std::sync::RwLock<()>>,
    mcp_server: FigSmithMcpServer,
}

impl DesktopRuntimeHandle {
    /// Update the active document sensitivity evaluated on `/mcp` preview requests (`Ruling R-18`).
    pub fn set_document_sensitivity(&self, sensitivity: DocumentSensitivity) {
        if let Ok(mut guard) = self.session.lock() {
            guard.document_sensitivity = sensitivity;
        }
    }

    /// Server-side session handoff token (NEVER expose to frontend renderer or logs!).
    pub fn handoff_token(&self) -> &str {
        &self.handoff_token
    }

    /// Register a temporary scoped bearer token restricted strictly to `ANIMATE_MODE_MCP_TOOLS`
    /// and optionally pinned to `document_id`. Automatically revoked on drop (`SEC-01`, `C1`).
    pub fn register_animate_scope(
        &self,
        document_id: Option<String>,
    ) -> Result<ScopedAnimateToken, DesktopError> {
        let token = generate_random_hex(32)?;
        if let Ok(mut guard) = self.session.lock() {
            guard.animate_scopes.insert(token.clone(), document_id);
        }
        Ok(ScopedAnimateToken {
            token,
            session: Arc::clone(&self.session),
            animate_rw: Arc::clone(&self.animate_rw),
        })
    }

    /// Atomically update `privacyMode` in `~/.figsmith/desktop-runtime.json` when owned (`SEC-04`).
    pub fn update_runtime_privacy_mode(&self, tier: PrivacyTier) -> Result<(), DesktopError> {
        if !self.owned_runtime_file {
            return Ok(());
        }
        let file_record = DesktopRuntimeFile {
            version: 1,
            app: "figsmith".to_string(),
            app_version: env!("CARGO_PKG_VERSION").to_string(),
            pid: std::process::id(),
            started_at: self.started_at.clone(),
            ws_url: self.info.ws_url.clone(),
            mcp_http_url: self.info.mcp_http_url.clone(),
            handoff_token: self.handoff_token.clone(),
            privacy_mode: tier,
            protocols: self.protocols.clone(),
        };
        let _ = write_desktop_runtime_file_atomic(&self.runtime_dir, &file_record)?;
        Ok(())
    }

    /// Snapshot one document & rev from the live MCP `Harness` (for Animate-mode rollback, `H1`).
    pub fn snapshot_doc(&self, doc_id: &str) -> Option<(figsmith_core::FigSmithDocV1, u32)> {
        self.mcp_server
            .harness
            .lock()
            .ok()
            .and_then(|h| h.docs.get(doc_id).map(|b| (b.doc.clone(), b.rev)))
    }

    /// Restore ONLY `doc.motion` on the live branch when it differs from `pre_motion`,
    /// preserving any concurrent non-motion edits and monotonically incrementing `branch.rev`
    /// so UI `docStore` and Harness never desync (`#48 #1`). Returns `true` if rolled back.
    pub fn restore_motion_snapshot(
        &self,
        doc_id: &str,
        pre_motion: Option<figsmith_core::motion::Motion>,
        tool_label: &str,
    ) -> bool {
        let mut sync_event: Option<McpDocSyncEvent> = None;
        if let Ok(mut h) = self.mcp_server.harness.lock() {
            if let Some(branch) = h.docs.get_mut(doc_id) {
                if branch.doc.motion == pre_motion {
                    return false;
                }
                let mut restored_doc = branch.doc.clone();
                restored_doc.motion = pre_motion;
                if figsmith_core::schema::validate(&restored_doc).is_ok() {
                    let next_rev = branch.rev.saturating_add(1);
                    let encoded = figsmith_core::io::encode_plain(&restored_doc)
                        .ok()
                        .and_then(|b| String::from_utf8(b).ok());
                    if let Ok(mut next_branch) = Branch::open(restored_doc) {
                        next_branch.rev = next_rev;
                        next_branch.file = branch.file.clone();
                        next_branch.portable = branch.portable;
                        *branch = next_branch;
                        if let Some(doc_json) = encoded {
                            sync_event = Some(McpDocSyncEvent {
                                document_id: doc_id.to_string(),
                                rev: next_rev,
                                tool: tool_label.to_string(),
                                created: false,
                                doc_json,
                            });
                        }
                    }
                }
            }
        }
        if let Some(ev) = sync_event {
            let cb = self
                .session
                .lock()
                .ok()
                .and_then(|g| g.on_doc_sync.clone());
            if let Some(cb) = cb {
                cb(ev);
            }
            return true;
        }
        false
    }

    #[cfg(test)]
    pub fn handoff_token_for_test(&self) -> &str {
        &self.handoff_token
    }

    /// Register live callbacks for document mutations and tool call activity on `/mcp`.
    pub fn set_mcp_callbacks(
        &self,
        on_doc_sync: McpDocSyncCallback,
        on_tool_activity: McpToolActivityCallback,
    ) {
        if let Ok(mut guard) = self.session.lock() {
            guard.on_doc_sync = Some(on_doc_sync);
            guard.on_tool_activity = Some(on_tool_activity);
        }
    }

    /// Load an embedded verified `.fspack` directly into the live MCP server's icon catalog.
    pub fn load_embedded_pack(&self, name: &str, bytes: &[u8]) -> usize {
        if let Ok(mut h) = self.mcp_server.harness.lock() {
            h.catalog.load_bytes(name, bytes, None);
            h.catalog.icon_count()
        } else {
            0
        }
    }

    /// Sync the currently open Studio document into the live MCP `Harness` so Copilot and
    /// external MCP clients can inspect or edit the user's open canvas seamlessly.
    pub fn sync_document_from_ui(
        &self,
        doc_json: &str,
        ui_rev: u32,
    ) -> Result<(String, u32), DesktopError> {
        let doc = figsmith_core::io::decode_plain(doc_json.as_bytes()).map_err(|f| {
            DesktopError::BadRequest(format!(
                "Invalid FigSmith document JSON ({}): {}",
                f.code.as_str(),
                f.pointer
            ))
        })?;
        let doc_id = doc.document_id.clone();
        let mut branch = Branch::open(doc).map_err(|f| {
            DesktopError::BadRequest(format!(
                "Document validation failed ({}): {}",
                f.code.as_str(),
                f.pointer
            ))
        })?;
        branch.rev = ui_rev;

        let mut h = self
            .mcp_server
            .harness
            .lock()
            .map_err(|_| DesktopError::ToolError("MCP harness lock poisoned".to_string()))?;
        if let Some(prev) = h.docs.get(&doc_id) {
            branch.file = prev.file.clone();
            branch.portable = prev.portable;
        }
        h.docs.insert(doc_id.clone(), branch);
        h.current = Some(doc_id.clone());
        Ok((doc_id.as_str().to_string(), ui_rev))
    }

    /// Snapshot `(documentId -> rev)` of all documents currently in the MCP `Harness`.
    pub fn snapshot_doc_revs(&self) -> HashMap<String, u32> {
        self.mcp_server
            .harness
            .lock()
            .map(|h| {
                h.docs
                    .iter()
                    .map(|(k, b)| (k.as_str().to_string(), b.rev))
                    .collect()
            })
            .unwrap_or_default()
    }

    /// Collect canonical JSON for every document created or mutated since `before_revs`.
    pub fn collect_modified_docs_since(
        &self,
        before_revs: &HashMap<String, u32>,
    ) -> Vec<McpDocSyncEvent> {
        let Ok(h) = self.mcp_server.harness.lock() else {
            return Vec::new();
        };
        let mut out = Vec::new();
        for (doc_id, branch) in &h.docs {
            let key = doc_id.as_str();
            let prev = before_revs.get(key).copied();
            if prev.is_none() || prev != Some(branch.rev) {
                if let Ok(bytes) = figsmith_core::io::encode_plain(&branch.doc) {
                    if let Ok(doc_json) = String::from_utf8(bytes) {
                        out.push(McpDocSyncEvent {
                            document_id: key.to_string(),
                            rev: branch.rev,
                            tool: "copilot".to_string(),
                            created: prev.is_none(),
                            doc_json,
                        });
                    }
                }
            }
        }
        out
    }

    /// Gracefully stop the listener and delete `desktop-runtime.json` ONLY when owned by this
    /// process AND both `pid` and `handoffToken` still match (`SCENE_SCHEMA_V1.md §6`).
    pub fn shutdown_and_cleanup(&mut self) {
        self.shutdown.store(true, Ordering::SeqCst);
        if let Some(port) = self.listener_port.take() {
            let _ = TcpStream::connect_timeout(
                &SocketAddr::from(([127, 0, 0, 1], port)),
                Duration::from_millis(50),
            );
        }
        if let Some(handle) = self.thread.take() {
            let _ = handle.join();
        }
        if self.owned_runtime_file {
            if let Ok(meta) = fs::symlink_metadata(&self.runtime_file_path) {
                if !meta.file_type().is_symlink() {
                    if let Ok(raw) = fs::read_to_string(&self.runtime_file_path) {
                        if let Ok(parsed) = serde_json::from_str::<DesktopRuntimeFile>(&raw) {
                            if parsed.pid == std::process::id()
                                && constant_time_eq(
                                    parsed.handoff_token.as_bytes(),
                                    self.handoff_token.as_bytes(),
                                )
                            {
                                let _ = fs::remove_file(&self.runtime_file_path);
                            }
                        }
                    }
                }
            }
            self.owned_runtime_file = false;
        }
    }
}

impl Drop for DesktopRuntimeHandle {
    fn drop(&mut self) {
        self.shutdown_and_cleanup();
    }
}

fn user_home_dir() -> Option<PathBuf> {
    std::env::var_os("HOME")
        .filter(|s| !s.is_empty())
        .or_else(|| std::env::var_os("USERPROFILE").filter(|s| !s.is_empty()))
        .map(PathBuf::from)
}

/// Resolve `~/.figsmith` without ever falling back to shared `/tmp`.
pub fn default_figsmith_dir() -> Result<PathBuf, DesktopError> {
    if let Some(home) = user_home_dir() {
        return Ok(home.join(".figsmith"));
    }
    if let Some(state_home) = std::env::var_os("XDG_STATE_HOME")
        .filter(|s| !s.is_empty())
        .or_else(|| std::env::var_os("LOCALAPPDATA").filter(|s| !s.is_empty()))
    {
        return Ok(PathBuf::from(state_home).join("figsmith"));
    }
    Err(DesktopError::ToolError(
        "Unable to resolve private ~/.figsmith directory: HOME/USERPROFILE/XDG_STATE_HOME unset"
            .to_string(),
    ))
}

fn generate_random_hex(byte_len: usize) -> Result<String, DesktopError> {
    let mut raw = vec![0u8; byte_len];
    getrandom::fill(&mut raw)
        .map_err(|e| DesktopError::ToolError(format!("OS CSPRNG failure: {e}")))?;
    let mut out = String::with_capacity(byte_len * 2);
    for b in raw {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{b:02x}");
    }
    Ok(out)
}

fn sha256_hex(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    let mut out = String::with_capacity(64);
    for b in digest {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

pub fn format_utc_rfc3339(ts: SystemTime) -> String {
    let secs = ts
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0);
    let days = (secs / 86_400) as i64;
    let rem = secs % 86_400;
    let hour = rem / 3_600;
    let minute = (rem % 3_600) / 60;
    let second = rem % 60;
    let z = days + 719_468;
    let era = if z >= 0 { z } else { z - 146_096 } / 146_097;
    let doe = (z - era * 146_097) as u64;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146_096) / 365;
    let y = (yoe as i64) + era * 400;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    let year = y + i64::from(m <= 2);
    format!("{year:04}-{m:02}-{d:02}T{hour:02}:{minute:02}:{second:02}Z")
}

/// Constant-time byte slice comparison (prevents Bearer token timing side channels).
pub fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff = 0u8;
    for (&x, &y) in a.iter().zip(b.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

#[cfg(unix)]
pub(crate) fn verify_owner_and_not_symlink(path: &Path) -> Result<(), DesktopError> {
    use std::os::unix::fs::MetadataExt;
    let meta = fs::symlink_metadata(path)?;
    if meta.file_type().is_symlink() {
        return Err(DesktopError::Forbidden(format!(
            "Refusing symlink path: {}",
            path.display()
        )));
    }
    let current_uid = current_unix_uid();
    if let Some(uid) = current_uid {
        if meta.uid() != uid {
            return Err(DesktopError::Forbidden(format!(
                "Refusing foreign-owned path: {}",
                path.display()
            )));
        }
    }
    Ok(())
}

#[cfg(not(unix))]
pub(crate) fn verify_owner_and_not_symlink(path: &Path) -> Result<(), DesktopError> {
    let meta = fs::symlink_metadata(path)?;
    if meta.file_type().is_symlink() {
        return Err(DesktopError::Forbidden(format!(
            "Refusing symlink path: {}",
            path.display()
        )));
    }
    Ok(())
}

#[cfg(unix)]
fn current_unix_uid() -> Option<u32> {
    extern "C" {
        fn geteuid() -> u32;
    }
    Some(unsafe { geteuid() })
}

pub(crate) fn ensure_private_runtime_dir(dir: &Path) -> Result<(), DesktopError> {
    if dir.exists() || fs::symlink_metadata(dir).is_ok() {
        verify_owner_and_not_symlink(dir)?;
        let meta = fs::symlink_metadata(dir)?;
        if !meta.is_dir() {
            return Err(DesktopError::Forbidden(format!(
                "Runtime path is not a directory: {}",
                dir.display()
            )));
        }
    } else {
        let mut builder = DirBuilder::new();
        builder.recursive(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(dir)?;
    }

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(dir, fs::Permissions::from_mode(0o700))?;
    }
    verify_owner_and_not_symlink(dir)?;
    Ok(())
}

/// Atomically write `~/.figsmith/desktop-runtime.json` with owner-only `0600` create-new + fsync + rename.
/// Refuses symlinks and foreign ownership (`Ruling R-06`, `SCENE_SCHEMA_V1.md §6`).
pub fn write_desktop_runtime_file_atomic(
    runtime_dir: &Path,
    file_data: &DesktopRuntimeFile,
) -> Result<PathBuf, DesktopError> {
    ensure_private_runtime_dir(runtime_dir)?;
    let target = runtime_dir.join("desktop-runtime.json");

    if fs::symlink_metadata(&target).is_ok() {
        verify_owner_and_not_symlink(&target)?;
    }

    let nonce = generate_random_hex(8)?;
    let tmp = runtime_dir.join(format!(
        ".desktop-runtime.json.tmp.{}.{nonce}",
        std::process::id()
    ));

    let payload = serde_json::to_vec_pretty(file_data)?;
    let write_res: Result<(), DesktopError> = (|| {
        let mut opts = OpenOptions::new();
        opts.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            opts.mode(0o600);
        }
        let mut f = opts.open(&tmp)?;
        f.write_all(&payload)?;
        f.sync_all()?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&tmp, fs::Permissions::from_mode(0o600))?;
        }
        Ok(())
    })();

    if let Err(err) = write_res {
        let _ = fs::remove_file(&tmp);
        return Err(err);
    }
    if let Err(err) = fs::rename(&tmp, &target) {
        let _ = fs::remove_file(&tmp);
        return Err(err.into());
    }
    Ok(target)
}

/// Strict pre-auth `Host` header validator (`SCENE_SCHEMA_V1.md §6`, `Ruling R-06`).
/// Accepts ONLY a single `Host` equal to `127.0.0.1:<port>`, `localhost:<port>`, or `[::1]:<port>`.
pub fn validate_loopback_host(host_headers: &[&str], bound_port: u16) -> bool {
    if host_headers.len() != 1 {
        return false;
    }
    let host = host_headers[0].trim().to_ascii_lowercase();
    host == format!("127.0.0.1:{bound_port}")
        || host == format!("localhost:{bound_port}")
        || host == format!("[::1]:{bound_port}")
}

/// Strict pre-auth `Origin` header validator (`SCENE_SCHEMA_V1.md §6`, `Ruling R-06`).
/// Absent `Origin` is allowed (native CLI / desktop clients); present `Origin` must be unique
/// and match an exact allowlisted desktop or loopback origin (rejects `null`, duplicate,
/// userinfo, path/query/fragment, or suffix-lookalike domains like `localhost.evil.com`).
pub fn validate_loopback_origin(origin_headers: &[&str]) -> bool {
    if origin_headers.is_empty() {
        return true;
    }
    if origin_headers.len() > 1 {
        return false;
    }
    let raw = origin_headers[0].trim();
    if raw.is_empty() || raw.eq_ignore_ascii_case("null") {
        return false;
    }
    let lower = raw.to_ascii_lowercase();
    if matches!(
        lower.as_str(),
        "tauri://localhost"
            | "http://tauri.localhost"
            | "https://tauri.localhost"
            | "figasset://localhost"
            | "http://figasset.localhost"
            | "https://figasset.localhost"
            | "http://127.0.0.1"
            | "http://localhost"
            | "http://[::1]"
    ) {
        return true;
    }
    for prefix in ["http://127.0.0.1:", "http://localhost:", "http://[::1]:"] {
        if let Some(port_str) = lower.strip_prefix(prefix) {
            if !port_str.is_empty()
                && port_str.bytes().all(|b| b.is_ascii_digit())
                && port_str.parse::<u16>().is_ok_and(|p| p >= 1)
            {
                return true;
            }
        }
    }
    false
}

/// Validate a peer discovery URL (`ws://127.0.0.1:<expected_port>/...` or `http://...`).
/// Rejects non-loopback hosts, wrong ports, userinfo, query, fragment, and DNS names.
pub fn validate_peer_loopback_url(url: &str, expected_port: u16) -> bool {
    if url.contains('@') || url.contains('?') || url.contains('#') {
        return false;
    }
    let Some(rest) = url
        .strip_prefix("ws://")
        .or_else(|| url.strip_prefix("http://"))
    else {
        return false;
    };
    let host_port = rest.split('/').next().unwrap_or("");
    host_port == format!("127.0.0.1:{expected_port}")
        || host_port == format!("[::1]:{expected_port}")
}

/// Discover and validate a BioSuite sibling peer runtime file (`pstash`, `flowcyto`, `sigcurve`, `pixelogy`).
pub fn discover_biosuite_peer_at(
    app: &str,
    expected_port: u16,
    runtime_file: &Path,
) -> Option<VerifiedBioSuitePeer> {
    if verify_owner_and_not_symlink(runtime_file).is_err() {
        return None;
    }
    let raw = fs::read_to_string(runtime_file).ok()?;
    let val: serde_json::Value = serde_json::from_str(&raw).ok()?;
    let pid = val.get("pid")?.as_u64()? as u32;
    if pid == 0 {
        return None;
    }
    let ws_url = val
        .get("wsUrl")
        .and_then(|v| v.as_str())
        .map(str::to_string)
        .or_else(|| {
            let p = val.get("port")?.as_u64()? as u16;
            Some(format!("ws://127.0.0.1:{p}/ws"))
        })?;
    if !validate_peer_loopback_url(&ws_url, expected_port) {
        return None;
    }
    let protocols = val
        .get("protocols")
        .and_then(|v| v.as_array())
        .map(|arr| {
            arr.iter()
                .filter_map(|x| x.as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_default();

    Some(VerifiedBioSuitePeer {
        app: app.to_string(),
        port: expected_port,
        pid,
        ws_url,
        protocols,
    })
}

/// Discover all 4 sibling BioSuite desktop runtimes under `$HOME`.
pub fn discover_all_biosuite_peers() -> Vec<VerifiedBioSuitePeer> {
    let Some(home) = user_home_dir() else {
        return Vec::new();
    };
    let specs = [
        ("pstash", PSTASH_BRIDGE_PORT, home.join(".pstash/ws-bridge.json")),
        (
            "flowcyto",
            FLOWCYTO_BRIDGE_PORT,
            home.join(".flowcyto/desktop-runtime.json"),
        ),
        (
            "sigcurve",
            SIGCURVE_BRIDGE_PORT,
            home.join(".sigcurve/desktop-runtime.json"),
        ),
        (
            "pixelogy",
            PIXELOGY_BRIDGE_PORT,
            home.join(".pixelogy/desktop-runtime.json"),
        ),
    ];
    specs
        .into_iter()
        .filter_map(|(app, port, path)| discover_biosuite_peer_at(app, port, &path))
        .collect()
}

/// Start the multiplexed loopback bridge on `preferred_port` (`47861` by default; falls back to
/// ephemeral `127.0.0.1:0` if occupied without overwriting an active Desktop discovery file).
pub fn start_loopback_bridge(
    runtime_dir: PathBuf,
    preferred_port: u16,
    privacy_state: PrivacyState,
) -> Result<DesktopRuntimeHandle, DesktopError> {
    let (listener, bound_port, owned_runtime_file) =
        match TcpListener::bind(SocketAddr::from(([127, 0, 0, 1], preferred_port))) {
            Ok(l) => {
                let p = l.local_addr()?.port();
                (l, p, true)
            }
            Err(err) if err.kind() == ErrorKind::AddrInUse => {
                // Ruling R-06: Fall back cleanly to ephemeral loopback without clobbering active discovery.
                let l = TcpListener::bind(SocketAddr::from(([127, 0, 0, 1], 0)))?;
                let p = l.local_addr()?.port();
                (l, p, false)
            }
            Err(err) => return Err(err.into()),
        };

    let handoff_token = generate_random_hex(32)?;
    let ws_url = format!("ws://127.0.0.1:{bound_port}/ws");
    let mcp_http_url = format!("http://127.0.0.1:{bound_port}/mcp");
    let runtime_file_path = runtime_dir.join("desktop-runtime.json");

    let mut protocols = vec!["figsmith-panel-push-v1".to_string()];
    protocols.sort();
    let started_at = format_utc_rfc3339(SystemTime::now());

    // Always harden runtime_dir ownership & 0700 permissions regardless of port ownership (SEC-09).
    ensure_private_runtime_dir(&runtime_dir)?;

    if owned_runtime_file {
        let file_record = DesktopRuntimeFile {
            version: 1,
            app: "figsmith".to_string(),
            app_version: env!("CARGO_PKG_VERSION").to_string(),
            pid: std::process::id(),
            started_at: started_at.clone(),
            ws_url: ws_url.clone(),
            mcp_http_url: mcp_http_url.clone(),
            handoff_token: handoff_token.clone(),
            privacy_mode: privacy_state.get().unwrap_or(PrivacyTier::MetricsOnlyRedaction),
            protocols: protocols.clone(),
        };
        write_desktop_runtime_file_atomic(&runtime_dir, &file_record)?;
    }

    let workspace_dir = runtime_dir.join("workspace");
    ensure_private_runtime_dir(&workspace_dir)?;
    let initial_policy = privacy_tier_to_policy(
        privacy_state
            .get()
            .unwrap_or(PrivacyTier::MetricsOnlyRedaction),
    );
    let harness = Harness::new(
        Workspace::new(&workspace_dir),
        Catalog::discover(&[]),
        initial_policy,
    );
    let mcp_server = FigSmithMcpServer::new(Arc::new(Mutex::new(harness)));
    let mcp_session_id = format!("figsmith-mcp-{}", generate_random_hex(12)?);

    let shutdown = Arc::new(AtomicBool::new(false));
    let session = Arc::new(Mutex::new(BridgeSessionState::default()));
    let animate_rw = Arc::new(std::sync::RwLock::new(()));
    let active_ws = Arc::new(AtomicUsize::new(0));
    let active_http = Arc::new(AtomicUsize::new(0));

    let thread = spawn_listener_thread(
        listener,
        bound_port,
        handoff_token.clone(),
        mcp_session_id,
        mcp_server.clone(),
        privacy_state,
        Arc::clone(&session),
        Arc::clone(&animate_rw),
        Arc::clone(&active_ws),
        Arc::clone(&active_http),
        Arc::clone(&shutdown),
    )?;

    let info = DesktopRuntimeInfo {
        app: "figsmith".to_string(),
        identifier: crate::APP_IDENTIFIER.to_string(),
        version: env!("CARGO_PKG_VERSION").to_string(),
        pid: std::process::id(),
        host: "127.0.0.1".to_string(),
        port: bound_port,
        ws_url,
        mcp_http_url,
        runtime_file: runtime_file_path.to_string_lossy().to_string(),
        protocol_scheme: crate::protocol::FIGASSET_SCHEME.to_string(),
        biosuite_ports: BioSuitePorts {
            figsmith: bound_port,
            ..Default::default()
        },
        owned_runtime_file,
    };

    Ok(DesktopRuntimeHandle {
        info,
        runtime_dir,
        runtime_file_path,
        started_at,
        protocols,
        handoff_token,
        owned_runtime_file,
        shutdown,
        listener_port: Some(bound_port),
        thread: Some(thread),
        session,
        animate_rw,
        mcp_server,
    })
}

struct ActiveConnGuard(Arc<AtomicUsize>);
impl Drop for ActiveConnGuard {
    fn drop(&mut self) {
        self.0.fetch_sub(1, Ordering::AcqRel);
    }
}

#[allow(clippy::too_many_arguments)]
fn spawn_listener_thread(
    listener: TcpListener,
    bound_port: u16,
    bearer_token: String,
    mcp_session_id: String,
    mcp_server: FigSmithMcpServer,
    privacy_state: PrivacyState,
    session: Arc<Mutex<BridgeSessionState>>,
    animate_rw: Arc<std::sync::RwLock<()>>,
    active_ws: Arc<AtomicUsize>,
    active_http: Arc<AtomicUsize>,
    shutdown: Arc<AtomicBool>,
) -> Result<JoinHandle<()>, DesktopError> {
    listener.set_nonblocking(true)?;

    thread::Builder::new()
        .name(format!("figsmith-bridge-{bound_port}"))
        .spawn(move || {
            while !shutdown.load(Ordering::SeqCst) {
                match listener.accept() {
                    Ok((stream, peer_addr)) => {
                        if !peer_addr.ip().is_loopback() {
                            continue;
                        }
                        if active_http.fetch_add(1, Ordering::AcqRel) >= MAX_HTTP_CONNS {
                            active_http.fetch_sub(1, Ordering::AcqRel);
                            drop(stream);
                            continue;
                        }
                        let conn_guard = ActiveConnGuard(Arc::clone(&active_http));
                        let token = bearer_token.clone();
                        let sess_id = mcp_session_id.clone();
                        let mcp = mcp_server.clone();
                        let privacy = privacy_state.clone();
                        let sess = Arc::clone(&session);
                        let anim_rw = Arc::clone(&animate_rw);
                        let ws_cnt = Arc::clone(&active_ws);
                        let spawn_res = thread::Builder::new()
                            .name("figsmith-bridge-conn".to_string())
                            .spawn(move || {
                                let _guard = conn_guard;
                                handle_connection(
                                    stream,
                                    bound_port,
                                    &token,
                                    &sess_id,
                                    &mcp,
                                    &privacy,
                                    &sess,
                                    &anim_rw,
                                    &ws_cnt,
                                );
                            });
                        if spawn_res.is_err() {
                            // `conn_guard` drops automatically here.
                        }
                    }
                    Err(err) if err.kind() == ErrorKind::WouldBlock => {
                        thread::sleep(Duration::from_millis(15));
                    }
                    Err(_) => {
                        if shutdown.load(Ordering::SeqCst) {
                            break;
                        }
                        thread::sleep(Duration::from_millis(25));
                    }
                }
            }
        })
        .map_err(DesktopError::from)
}

struct ParsedHeaders {
    method: String,
    path: String,
    headers: Vec<(String, String)>,
    body_prefix: Vec<u8>,
}

fn read_http_headers(stream: &mut TcpStream, deadline: Instant) -> Result<ParsedHeaders, u16> {
    let mut raw = Vec::with_capacity(4096);
    let mut chunk = [0u8; 4096];
    let header_end;
    loop {
        let Some(rem) = deadline.checked_duration_since(Instant::now()) else {
            return Err(408);
        };
        let _ = stream.set_read_timeout(Some(rem.min(WS_HANDSHAKE_TIMEOUT)));
        match stream.read(&mut chunk) {
            Ok(0) => return Err(400),
            Ok(n) => {
                raw.extend_from_slice(&chunk[..n]);
                if let Some(pos) = raw.windows(4).position(|w| w == b"\r\n\r\n") {
                    header_end = pos + 4;
                    break;
                }
                if raw.len() > MAX_HEADER_BYTES {
                    return Err(431);
                }
            }
            Err(_) => return Err(408),
        }
    }

    let head = String::from_utf8_lossy(&raw[..header_end - 4]);
    let mut lines = head.split("\r\n");
    let req_line = lines.next().unwrap_or("");
    let mut parts = req_line.split_whitespace();
    let method = parts.next().unwrap_or("").to_string();
    let raw_target = parts.next().unwrap_or("");
    let path = raw_target.split('?').next().unwrap_or("").to_string();
    if method.is_empty() || path.is_empty() {
        return Err(400);
    }

    let mut headers = Vec::new();
    for line in lines {
        if let Some((k, v)) = line.split_once(':') {
            headers.push((k.trim().to_ascii_lowercase(), v.trim().to_string()));
        } else if !line.is_empty() {
            return Err(400);
        }
    }

    Ok(ParsedHeaders {
        method,
        path,
        headers,
        body_prefix: raw[header_end..].to_vec(),
    })
}

fn header_values<'a>(headers: &'a [(String, String)], name: &str) -> Vec<&'a str> {
    headers
        .iter()
        .filter(|(k, _)| k == name)
        .map(|(_, v)| v.as_str())
        .collect()
}

fn write_http_response(
    stream: &mut TcpStream,
    status_line: &str,
    body: Option<&str>,
    cors_origin: Option<&str>,
    extra_headers: &[(&str, &str)],
) {
    let body_bytes = body.unwrap_or("").as_bytes();
    let mut resp = format!("HTTP/1.1 {status_line}\r\n");
    if body.is_some() {
        resp.push_str("Content-Type: application/json; charset=utf-8\r\n");
    }
    resp.push_str(&format!(
        "Cache-Control: no-store\r\nVary: Origin\r\nContent-Length: {}\r\nConnection: close\r\n",
        body_bytes.len()
    ));
    if let Some(origin) = cors_origin {
        resp.push_str(&format!("Access-Control-Allow-Origin: {origin}\r\n"));
    }
    for (k, v) in extra_headers {
        resp.push_str(&format!("{k}: {v}\r\n"));
    }
    resp.push_str("\r\n");
    let _ = stream.write_all(resp.as_bytes());
    if !body_bytes.is_empty() {
        let _ = stream.write_all(body_bytes);
    }
    let _ = stream.flush();
}

fn write_json_response(
    stream: &mut TcpStream,
    status_line: &str,
    body: &str,
    cors_origin: Option<&str>,
) {
    write_http_response(stream, status_line, Some(body), cors_origin, &[]);
}

fn read_chunked_body(
    stream: &mut TcpStream,
    mut buf: Vec<u8>,
    max_bytes: usize,
    deadline: Instant,
) -> Result<Vec<u8>, u16> {
    let mut decoded = Vec::new();
    let mut cursor = 0usize;
    let mut tmp = [0u8; 8192];

    let mut read_more = |stream: &mut TcpStream, buf: &mut Vec<u8>, max_raw: usize| -> Result<usize, u16> {
        let Some(rem) = deadline.checked_duration_since(Instant::now()) else {
            return Err(408);
        };
        let _ = stream.set_read_timeout(Some(rem.min(WS_HANDSHAKE_TIMEOUT)));
        match stream.read(&mut tmp) {
            Ok(0) => Ok(0),
            Ok(n) => {
                if buf.len() + n > max_raw {
                    return Err(413);
                }
                buf.extend_from_slice(&tmp[..n]);
                Ok(n)
            }
            Err(_) => Err(408),
        }
    };
    let max_raw = max_bytes.saturating_add(64 * 1024);

    loop {
        // Find chunk-size line ending in \r\n.
        let line_end = loop {
            if let Some(rel) = buf[cursor..].windows(2).position(|w| w == b"\r\n") {
                break cursor + rel;
            }
            if read_more(stream, &mut buf, max_raw)? == 0 {
                return Err(400);
            }
        };
        let size_line = std::str::from_utf8(&buf[cursor..line_end]).map_err(|_| 400u16)?;
        let size_hex = size_line.split(';').next().unwrap_or("").trim();
        let chunk_len = usize::from_str_radix(size_hex, 16).map_err(|_| 400u16)?;
        cursor = line_end + 2;
        if chunk_len == 0 {
            break;
        }
        if decoded.len().saturating_add(chunk_len) > max_bytes {
            return Err(413);
        }
        let needed = cursor.saturating_add(chunk_len).saturating_add(2);
        while buf.len() < needed {
            if read_more(stream, &mut buf, max_raw)? == 0 {
                return Err(400);
            }
        }
        decoded.extend_from_slice(&buf[cursor..cursor + chunk_len]);
        if &buf[cursor + chunk_len..cursor + chunk_len + 2] != b"\r\n" {
            return Err(400);
        }
        cursor += chunk_len + 2;
    }

    Ok(decoded)
}

fn read_bounded_body(
    stream: &mut TcpStream,
    headers: &[(String, String)],
    mut body: Vec<u8>,
    max_bytes: usize,
    deadline: Instant,
) -> Result<Vec<u8>, u16> {
    let te_vals = header_values(headers, "transfer-encoding");
    if te_vals
        .iter()
        .any(|v| v.to_ascii_lowercase().contains("chunked"))
    {
        return read_chunked_body(stream, body, max_bytes, deadline);
    }
    let cl_vals = header_values(headers, "content-length");
    if cl_vals.len() > 1 {
        return Err(400);
    }
    let content_length = match cl_vals.first() {
        Some(v) => v.parse::<usize>().map_err(|_| 400u16)?,
        None => 0,
    };
    if content_length > max_bytes || body.len() > max_bytes {
        return Err(413);
    }
    let mut chunk = [0u8; 8192];
    while body.len() < content_length {
        let Some(rem) = deadline.checked_duration_since(Instant::now()) else {
            return Err(408);
        };
        let _ = stream.set_read_timeout(Some(rem.min(WS_HANDSHAKE_TIMEOUT)));
        match stream.read(&mut chunk) {
            Ok(0) => break,
            Ok(n) => {
                if body.len() + n > max_bytes {
                    return Err(413);
                }
                body.extend_from_slice(&chunk[..n]);
            }
            Err(_) => return Err(408),
        }
    }
    body.truncate(content_length);
    Ok(body)
}

enum AuthScope {
    Full,
    Animate {
        token: String,
        pinned_document_id: Option<String>,
    },
}

#[allow(clippy::too_many_arguments)]
fn handle_connection(
    mut stream: TcpStream,
    bound_port: u16,
    bearer_token: &str,
    mcp_session_id: &str,
    mcp_server: &FigSmithMcpServer,
    privacy_state: &PrivacyState,
    session: &Arc<Mutex<BridgeSessionState>>,
    animate_rw: &Arc<std::sync::RwLock<()>>,
    active_ws: &Arc<AtomicUsize>,
) {
    // BSD/macOS inherits O_NONBLOCK from the nonblocking TcpListener onto accepted sockets;
    // switch the worker stream back to blocking mode with explicit read/write timeouts so
    // large MCP responses (> SO_SNDBUF ~327 KB) and chunked reads never hit WouldBlock.
    let _ = stream.set_nonblocking(false);
    let _ = stream.set_write_timeout(Some(HTTP_TOTAL_DEADLINE));
    let deadline = Instant::now() + HTTP_TOTAL_DEADLINE;
    let parsed = match read_http_headers(&mut stream, deadline) {
        Ok(p) => p,
        Err(431) => {
            write_json_response(
                &mut stream,
                "431 Request Header Fields Too Large",
                r#"{"error":{"code":"LIMIT","message":"Headers too large"}}"#,
                None,
            );
            return;
        }
        Err(408) => {
            write_json_response(
                &mut stream,
                "408 Request Timeout",
                r#"{"error":{"code":"TIMEOUT","message":"Request deadline exceeded"}}"#,
                None,
            );
            return;
        }
        Err(_) => {
            write_json_response(
                &mut stream,
                "400 Bad Request",
                r#"{"error":{"code":"INVALID","message":"Malformed HTTP request"}}"#,
                None,
            );
            return;
        }
    };

    // 1. Pre-auth Host + Origin admission BEFORE auth or reading body (`403` on failure).
    let host_vals = header_values(&parsed.headers, "host");
    let origin_vals = header_values(&parsed.headers, "origin");
    if !validate_loopback_host(&host_vals, bound_port) || !validate_loopback_origin(&origin_vals) {
        write_json_response(
            &mut stream,
            "403 Forbidden",
            r#"{"error":{"code":"FORBIDDEN","message":"Invalid Host or Origin header"}}"#,
            None,
        );
        return;
    }
    let allowed_origin = origin_vals.first().copied();

    // 2. Constant-time Authorization: Bearer <token> check on ALL endpoints (`401` on failure).
    // Supports either the full-session token or a temporary per-run Animate-mode scoped token.
    let auth_vals = header_values(&parsed.headers, "authorization");
    let expected_auth = format!("Bearer {bearer_token}");
    let auth_scope = if auth_vals.len() == 1
        && constant_time_eq(auth_vals[0].as_bytes(), expected_auth.as_bytes())
    {
        Some(AuthScope::Full)
    } else if auth_vals.len() == 1 {
        let supplied = auth_vals[0].as_bytes();
        session.lock().ok().and_then(|g| {
            let mut matched: Option<(String, Option<String>)> = None;
            for (tok, pinned) in &g.animate_scopes {
                let candidate = format!("Bearer {tok}");
                if constant_time_eq(supplied, candidate.as_bytes()) {
                    matched = Some((tok.clone(), pinned.clone()));
                }
            }
            matched.map(|(token, pinned_document_id)| AuthScope::Animate {
                token,
                pinned_document_id,
            })
        })
    } else {
        None
    };

    let Some(auth_scope) = auth_scope else {
        write_json_response(
            &mut stream,
            "401 Unauthorized",
            r#"{"error":{"code":"UNAUTHORIZED","message":"Missing or invalid Bearer token"}}"#,
            allowed_origin,
        );
        return;
    };

    // Animate-mode scoped tokens are ONLY permitted on `/mcp` (never `/ws` or `/api/biosuite/push`).
    if matches!(auth_scope, AuthScope::Animate { .. }) && parsed.path != "/mcp" {
        write_json_response(
            &mut stream,
            "403 Forbidden",
            r#"{"error":{"code":"FORBIDDEN","message":"Animate-mode token restricted to /mcp"}}"#,
            allowed_origin,
        );
        return;
    }

    // 3. Route multiplexed endpoints: `/ws`, `/api/biosuite/*`, `/mcp`.
    match (parsed.method.as_str(), parsed.path.as_str()) {
        ("GET", "/ws") => {
            handle_ws_upgrade(
                &mut stream,
                &parsed.headers,
                privacy_state,
                session,
                mcp_server,
                active_ws,
            );
        }
        ("GET", "/api/biosuite/status") => {
            let status = BioSuiteStatusResponse {
                app: "figsmith".to_string(),
                version: 1,
                protocols: vec!["figsmith-panel-push-v1".to_string()],
            };
            let body = serde_json::to_string(&status).unwrap_or_else(|_| "{}".to_string());
            write_json_response(&mut stream, "200 OK", &body, allowed_origin);
        }
        ("POST", "/api/biosuite/push") => {
            let body = match read_bounded_body(
                &mut stream,
                &parsed.headers,
                parsed.body_prefix,
                MAX_PUSH_REQUEST_BYTES,
                deadline,
            ) {
                Ok(b) => b,
                Err(413) => {
                    write_json_response(
                        &mut stream,
                        "413 Payload Too Large",
                        r#"{"error":{"code":"LIMIT","message":"Push payload exceeds 47 MiB cap"}}"#,
                        allowed_origin,
                    );
                    return;
                }
                Err(_) => {
                    write_json_response(
                        &mut stream,
                        "400 Bad Request",
                        r#"{"error":{"code":"INVALID","message":"Failed to read request body"}}"#,
                        allowed_origin,
                    );
                    return;
                }
            };
            let (status_line, json_body) = process_biosuite_push(&body, session, mcp_server);
            write_json_response(&mut stream, status_line, &json_body, allowed_origin);
        }
        ("GET", "/mcp") => {
            write_http_response(
                &mut stream,
                "405 Method Not Allowed",
                None,
                allowed_origin,
                &[("Allow", "POST, DELETE")],
            );
        }
        ("DELETE", "/mcp") => {
            write_http_response(
                &mut stream,
                "200 OK",
                Some(r#"{"ok":true}"#),
                allowed_origin,
                &[("Mcp-Session-Id", mcp_session_id)],
            );
        }
        ("POST", "/mcp") => {
            let body = match read_bounded_body(
                &mut stream,
                &parsed.headers,
                parsed.body_prefix,
                MAX_ORDINARY_JSON_BYTES,
                deadline,
            ) {
                Ok(b) => b,
                Err(413) => {
                    write_json_response(
                        &mut stream,
                        "413 Payload Too Large",
                        r#"{"error":{"code":"LIMIT","message":"MCP payload exceeds 4 MiB cap"}}"#,
                        allowed_origin,
                    );
                    return;
                }
                Err(_) => {
                    write_json_response(
                        &mut stream,
                        "400 Bad Request",
                        r#"{"error":{"code":"INVALID","message":"Failed to read MCP body"}}"#,
                        allowed_origin,
                    );
                    return;
                }
            };
            let animate_ctx = match &auth_scope {
                AuthScope::Full => None,
                AuthScope::Animate {
                    token,
                    pinned_document_id,
                } => Some((token.as_str(), pinned_document_id.as_deref())),
            };
            let (status_line, json_body) = process_mcp_http(
                &body,
                privacy_state,
                session,
                animate_rw,
                mcp_server,
                animate_ctx,
            );
            write_http_response(
                &mut stream,
                status_line,
                json_body.as_deref(),
                allowed_origin,
                &[("Mcp-Session-Id", mcp_session_id)],
            );
        }
        _ => {
            write_json_response(
                &mut stream,
                "404 Not Found",
                r#"{"error":{"code":"NOT_FOUND","message":"Unknown loopback route"}}"#,
                allowed_origin,
            );
        }
    }
}

fn process_biosuite_push(
    raw_body: &[u8],
    session: &Arc<Mutex<BridgeSessionState>>,
    mcp_server: &FigSmithMcpServer,
) -> (&'static str, String) {
    let req: PushRequest = match serde_json::from_slice(raw_body) {
        Ok(r) => r,
        Err(e) => {
            return (
                "400 Bad Request",
                serde_json::json!({ "error": { "code": "INVALID", "message": e.to_string() } })
                    .to_string(),
            );
        }
    };

    if (req.protocol != "figsmith-panel-push-v1" && req.protocol != "osi-handoff-v2")
        || req.request_id.trim().is_empty()
    {
        return (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"INVALID","message":"Unsupported protocol or empty requestId"}}"#
                .to_string(),
        );
    }

    // Validate strict padded standard base64 media cap (<= 32 MiB decoded) and sanitize SVG/PNG.
    let Some(b64) = req.panel.get("bodyBase64").and_then(|v| v.as_str()) else {
        return (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"INVALID","message":"Missing panel.bodyBase64 media payload"}}"#
                .to_string(),
        );
    };
    let decoded = match base64::engine::general_purpose::STANDARD.decode(b64) {
        Ok(d) if d.len() > MAX_DECODED_MEDIA_BYTES => {
            return (
                "413 Payload Too Large",
                r#"{"error":{"code":"LIMIT","message":"Decoded panel media exceeds 32 MiB"}}"#
                    .to_string(),
            );
        }
        Err(_) => {
            return (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"INVALID","message":"Invalid strict standard base64 bodyBase64"}}"#
                    .to_string(),
            );
        }
        Ok(d) => d,
    };

    let (mime, clean_bytes, native_px) = if decoded.starts_with(&[0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A]) {
        let Some((w, h)) = figsmith_core::io::png_dimensions(&decoded) else {
            return (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"INVALID","message":"Malformed PNG IHDR"}}"#.to_string(),
            );
        };
        if (w as u64) * (h as u64) > figsmith_core::io::MAX_IMAGE_PIXELS {
            return (
                "413 Payload Too Large",
                r#"{"error":{"code":"LIMIT","message":"PNG exceeds 64 MP cap"}}"#.to_string(),
            );
        }
        (figsmith_core::schema::Mime::Png, decoded, Some([w, h]))
    } else {
        let Ok(svg_text) = std::str::from_utf8(&decoded) else {
            return (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"INVALID","message":"Unsupported binary media; expected PNG or UTF-8 SVG"}}"#
                    .to_string(),
            );
        };
        let cfg = figsmith_core::figsmith_svg::firewall::FirewallConfig {
            allow_embedded_raster: true,
            ..Default::default()
        };
        let Ok(prepass) = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(svg_text, &cfg) else {
            return (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"FORBIDDEN","message":"Pushed SVG failed security firewall"}}"#
                    .to_string(),
            );
        };
        (figsmith_core::schema::Mime::Svg, prepass.clean_xml.into_bytes(), None)
    };

    let digest = sha256_hex(raw_body);
    {
        let guard = match session.lock() {
            Ok(g) => g,
            Err(_) => {
                return (
                    "503 Service Unavailable",
                    r#"{"error":{"code":"UNAVAILABLE","message":"Session lock poisoned"}}"#
                        .to_string(),
                );
            }
        };
        if let Some((prev_digest, prev_ack)) = guard.push_replays.get(&req.request_id) {
            if prev_digest == &digest {
                return (
                    "200 OK",
                    serde_json::to_string(prev_ack).unwrap_or_else(|_| "{}".to_string()),
                );
            }
            return (
                "409 Conflict",
                r#"{"error":{"code":"CONFLICT","message":"Conflicting payload for existing requestId"}}"#
                    .to_string(),
            );
        }
    }

    // Actually mutate the live document inside the MCP harness (`P0-FS-4`: never fake `inserted`).
    let (committed_rev, doc_json_for_sync) = {
        let mut h = match mcp_server.harness.lock() {
            Ok(g) => g,
            Err(_) => {
                return (
                    "503 Service Unavailable",
                    r#"{"error":{"code":"UNAVAILABLE","message":"Harness lock poisoned"}}"#
                        .to_string(),
                );
            }
        };
        let Ok(node_id) = figsmith_core::schema::Id::new(req.node_id.clone()) else {
            return (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"INVALID","message":"Invalid nodeId"}}"#.to_string(),
            );
        };
        let Ok(layer_id) = figsmith_core::schema::Id::new(req.layer_id.clone()) else {
            return (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"INVALID","message":"Invalid layerId"}}"#.to_string(),
            );
        };
        let Ok(cached_hash) = h.ws.cache_put(&clean_bytes) else {
            return (
                "500 Internal Server Error",
                r#"{"error":{"code":"IO","message":"Failed to stage panel media in cache"}}"#
                    .to_string(),
            );
        };
        let Some(branch) = h.docs.get_mut(req.document_id.as_str()) else {
            return (
                "404 Not Found",
                r#"{"error":{"code":"NOT_FOUND","message":"Target document is not loaded in active FigSmith session"}}"#
                    .to_string(),
            );
        };
        if req.base_rev < 0 || branch.rev != req.base_rev as u32 {
            return (
                "409 Conflict",
                serde_json::json!({
                    "error": {
                        "code": "REVISION_CONFLICT",
                        "message": "baseRev does not match active document revision",
                        "rev": branch.rev
                    }
                })
                .to_string(),
            );
        }
        if !branch.doc.layers.iter().any(|l| l.id == layer_id) {
            return (
                "404 Not Found",
                r#"{"error":{"code":"NOT_FOUND","message":"Target layerId not found in document"}}"#
                    .to_string(),
            );
        }
        if branch.doc.nodes.contains_key(node_id.as_str()) {
            return (
                "409 Conflict",
                r#"{"error":{"code":"CONFLICT","message":"Target nodeId already exists"}}"#
                    .to_string(),
            );
        }

        let width_mm = req
            .panel
            .get("widthMm")
            .and_then(|v| v.as_f64())
            .filter(|v| v.is_finite() && *v > 0.0)
            .unwrap_or(60.0);
        let height_mm = req
            .panel
            .get("heightMm")
            .and_then(|v| v.as_f64())
            .filter(|v| v.is_finite() && *v > 0.0)
            .unwrap_or(40.0);
        let um_per_px = req
            .panel
            .get("umPerExportedPx")
            .or_else(|| req.panel.get("um_per_px"))
            .or_else(|| req.panel.get("umPerPx"))
            .or_else(|| req.panel.get("pixelSizeUm"))
            .and_then(|v| v.as_f64())
            .filter(|v| v.is_finite() && *v > 0.0);

        let app = req
            .panel
            .get("app")
            .and_then(|v| serde_json::from_value::<figsmith_core::schema::App>(v.clone()).ok())
            .unwrap_or(figsmith_core::schema::App::Local);
        let file = req
            .panel
            .get("file")
            .and_then(|v| v.as_str())
            .filter(|s| figsmith_core::schema::is_valid_workspace_file(s))
            .unwrap_or("pushed-panel.svg")
            .to_string();
        let kind = if mime == figsmith_core::schema::Mime::Png {
            figsmith_core::schema::SelectorKind::Image
        } else {
            figsmith_core::schema::SelectorKind::Panel
        };
        let render_format = if mime == figsmith_core::schema::Mime::Png {
            figsmith_core::schema::RenderFormat::Png
        } else {
            figsmith_core::schema::RenderFormat::Svg
        };
        let source = figsmith_core::schema::Source {
            selector: figsmith_core::schema::Selector {
                app,
                file,
                kind,
                key: node_id.clone(),
                artifact_id: None,
            },
            render: figsmith_core::schema::RenderSpec {
                preset: branch.doc.journal_preset,
                width_mm,
                height_mm,
                dpi: 300,
                format: render_format,
            },
            history: vec![figsmith_core::schema::Evidence {
                source_sha256: cached_hash.clone(),
                raw_input_sha256s: vec![],
                repro_script_sha256: None,
                app_version: format!("biosuite-push:{}", req.protocol),
                modality: if mime == figsmith_core::schema::Mime::Png {
                    figsmith_core::schema::Modality::Other
                } else {
                    figsmith_core::schema::Modality::Plot
                },
                audit: None,
                media: figsmith_core::schema::Media {
                    mime,
                    sha256: cached_hash,
                    bytes: clean_bytes.len() as u64,
                    native_px,
                    um_per_px,
                    embedded_bar_verified: false,
                },
            }],
        };
        let node = figsmith_core::schema::SceneNode::LinkedPanel(
            figsmith_core::schema::LinkedPanelNode {
                id: node_id.clone(),
                name: node_id.as_str().to_owned(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                blend_mode: None,
                origin_mm: req.origin_mm,
                rotation_deg: 0.0,
                scale: 1.0,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                flip_x: false,
                flip_y: false,
                shadow: false,
                source_id: node_id,
                width_mm,
                height_mm,
                crop_rect: None,
                clip_shape: None,
                clip_radius_mm: None,
                zoom_source: None,
            },
        );
        if let Err(err) = branch.commit(req.base_rev as u32, &[], |s| {
            s.insert_node(0, &layer_id, None, node, Some(source))
        }) {
            return (
                "422 Unprocessable Entity",
                serde_json::json!({ "error": { "code": err.code.as_str(), "message": "Panel insert rejected by scene validator" } })
                    .to_string(),
            );
        }
        let doc_json = figsmith_core::io::encode_plain(&branch.doc)
            .ok()
            .and_then(|b| String::from_utf8(b).ok());
        (branch.rev, doc_json)
    };

    let mut guard = match session.lock() {
        Ok(g) => g,
        Err(_) => {
            return (
                "503 Service Unavailable",
                r#"{"error":{"code":"UNAVAILABLE","message":"Session lock poisoned"}}"#.to_string(),
            );
        }
    };
    if let (Some(cb), Some(doc_json)) = (guard.on_doc_sync.clone(), doc_json_for_sync) {
        cb(McpDocSyncEvent {
            document_id: req.document_id.clone(),
            rev: committed_rev,
            tool: "biosuite_push".to_string(),
            created: false,
            doc_json,
        });
    }

    let ack = PushAck {
        request_id: req.request_id.clone(),
        document_id: req.document_id,
        rev: committed_rev as i64,
        node_id: req.node_id,
        status: "inserted".to_string(),
    };
    if guard.push_replays.len() >= MAX_PUSH_REPLAYS {
        if let Some(oldest) = guard.push_replay_order.pop_front() {
            guard.push_replays.remove(&oldest);
        }
    }
    guard.push_replay_order.push_back(req.request_id.clone());
    guard
        .push_replays
        .insert(req.request_id, (digest, ack.clone()));
    (
        "200 OK",
        serde_json::to_string(&ack).unwrap_or_else(|_| "{}".to_string()),
    )
}

fn derive_server_doc_sensitivity(
    mcp_server: &FigSmithMcpServer,
    doc_id: Option<&str>,
    ui_sensitivity: DocumentSensitivity,
) -> DocumentSensitivity {
    let mut sens = ui_sensitivity;
    if let Ok(h) = mcp_server.harness.lock() {
        let target_doc = doc_id
            .and_then(|id| h.docs.get(id))
            .or_else(|| h.current.as_ref().and_then(|id| h.docs.get(id)));
        if let Some(branch) = target_doc {
            for item in figsmith_core::biosuite::pixel_sensitivity(&branch.doc) {
                match item {
                    figsmith_core::biosuite::Sensitivity::LinkedPanel(_) => {
                        sens.has_linked_panel_node = true;
                    }
                    figsmith_core::biosuite::Sensitivity::RasterMedia(_) => {
                        sens.has_raster_node = true;
                    }
                    figsmith_core::biosuite::Sensitivity::BoundValues(_)
                    | figsmith_core::biosuite::Sensitivity::UserText(_) => {
                        sens.has_user_text_or_bound_values = true;
                    }
                }
            }
        }
    }
    sens
}

fn process_mcp_http(
    raw_body: &[u8],
    privacy_state: &PrivacyState,
    session: &Arc<Mutex<BridgeSessionState>>,
    animate_rw: &Arc<std::sync::RwLock<()>>,
    mcp_server: &FigSmithMcpServer,
    animate_ctx: Option<(&str, Option<&str>)>,
) -> (&'static str, Option<String>) {
    // Acquire Animate read barrier and re-verify token membership right before dispatch so a
    // request stalled during body read can NEVER execute after `ScopedAnimateToken` drops (`#53 #7`).
    let _animate_read_guard = if let Some((tok, _)) = animate_ctx {
        let read_guard = match animate_rw.read() {
            Ok(g) => g,
            Err(_) => {
                return (
                    "503 Service Unavailable",
                    Some(
                        r#"{"error":{"code":"UNAVAILABLE","message":"Animate dispatch lock poisoned"}}"#
                            .to_string(),
                    ),
                );
            }
        };
        let still_active = session
            .lock()
            .ok()
            .is_some_and(|g| g.animate_scopes.contains_key(tok));
        if !still_active {
            return (
                "401 Unauthorized",
                Some(
                    r#"{"error":{"code":"UNAUTHORIZED","message":"Animate-mode bearer token was revoked"}}"#
                        .to_string(),
                ),
            );
        }
        Some(read_guard)
    } else {
        None
    };
    let animate_pin = animate_ctx.map(|(_, pin)| pin);
    let req: serde_json::Value = match serde_json::from_slice(raw_body) {
        Ok(v) => v,
        Err(e) => {
            return (
                "400 Bad Request",
                Some(
                    serde_json::json!({ "error": { "code": "INVALID", "message": e.to_string() } })
                        .to_string(),
                ),
            );
        }
    };

    let tier = privacy_state
        .get()
        .unwrap_or(PrivacyTier::MetricsOnlyRedaction);

    // Keep Harness privacy policy synchronized with Desktop Privacy Shield before every call.
    if let Ok(mut h) = mcp_server.harness.lock() {
        h.policy = privacy_tier_to_policy(tier);
    }

    let method = req.get("method").and_then(|v| v.as_str()).unwrap_or("");
    let id = req.get("id").cloned().unwrap_or(serde_json::Value::Null);

    // Server-side Animate-mode enforcement (`SEC-01`, `C1`):
    // - Filter `tools/list` to `ANIMATE_MODE_MCP_TOOLS` (7 tools only).
    // - Reject non-allowlisted `tools/call` or unpinned `documentId` with 403 / JSON-RPC -32001.
    if let Some(pinned_doc_id) = animate_pin {
        if method == "tools/call" {
            let tool_name = req
                .pointer("/params/name")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if !crate::copilot::ANIMATE_MODE_MCP_TOOLS.contains(&tool_name) {
                return (
                    "403 Forbidden",
                    Some(
                        serde_json::json!({
                            "jsonrpc": "2.0",
                            "id": id,
                            "error": {
                                "code": -32001,
                                "message": format!("Tool '{tool_name}' is not permitted in Animate mode"),
                                "data": { "code": "FORBIDDEN" }
                            }
                        })
                        .to_string(),
                    ),
                );
            }
            if let Some(pin) = pinned_doc_id {
                if let Some(arg_doc) = req
                    .pointer("/params/arguments/documentId")
                    .and_then(|v| v.as_str())
                {
                    if arg_doc != pin {
                        return (
                            "403 Forbidden",
                            Some(
                                serde_json::json!({
                                    "jsonrpc": "2.0",
                                    "id": id,
                                    "error": {
                                        "code": -32001,
                                        "message": "Animate mode is pinned to the active documentId",
                                        "data": { "code": "FORBIDDEN" }
                                    }
                                })
                                .to_string(),
                            ),
                        );
                    }
                }
            }
        }
    }

    // Pre-dispatch R-18 preview sensitivity barrier (derives sensitivity server-side from Harness
    // merged with UI sensitivity; preserves hard 403 PRIVACY_PIXEL_REDACTED, `SEC-05`).
    let is_preview_call = method == "tools/call"
        && matches!(
            req.pointer("/params/name").and_then(|v| v.as_str()),
            Some("render_preview_png" | "simulate_cvd_preview")
        );
    let preview_doc_id = req
        .pointer("/params/arguments/documentId")
        .and_then(|v| v.as_str());
    if is_preview_call {
        let ui_sens = session
            .lock()
            .map(|g| g.document_sensitivity)
            .unwrap_or(DocumentSensitivity {
                has_unknown_media: true,
                ..Default::default()
            });
        let sensitivity = derive_server_doc_sensitivity(mcp_server, preview_doc_id, ui_sens);
        if let Err(err) = enforce_preview_privacy(tier, None, sensitivity, false) {
            return (
                "403 Forbidden",
                Some(
                    serde_json::json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "error": {
                            "code": -32001,
                            "message": err.to_string(),
                            "data": { "code": err.code() }
                        }
                    })
                    .to_string(),
                ),
            );
        }
    }

    // Capture pre-call document revision map when dispatching `tools/call`.
    let (tool_name_opt, before_revs) = if method == "tools/call" {
        let tool = req
            .pointer("/params/name")
            .and_then(|v| v.as_str())
            .map(str::to_string);
        let revs: HashMap<String, u32> = mcp_server
            .harness
            .lock()
            .map(|h| {
                h.docs
                    .iter()
                    .map(|(k, b)| (k.as_str().to_string(), b.rev))
                    .collect()
            })
            .unwrap_or_default();
        (tool, revs)
    } else {
        (None, HashMap::new())
    };

    let (status_code, mut resp_val) = mcp_server.handle_jsonrpc_value(&req);

    // Filter `tools/list` response under Animate-mode scoped token (`SEC-01`, `C1`).
    if animate_pin.is_some() && method == "tools/list" {
        if let Some(arr) = resp_val
            .as_mut()
            .and_then(|v| v.pointer_mut("/result/tools"))
            .and_then(|v| v.as_array_mut())
        {
            arr.retain(|t| {
                t.get("name")
                    .and_then(|n| n.as_str())
                    .is_some_and(|name| crate::copilot::ANIMATE_MODE_MCP_TOOLS.contains(&name))
            });
        }
    }

    // Re-check R-18 privacy tier before returning preview bytes (prevents mid-call tightening race, `SEC-05`).
    if is_preview_call {
        let post_tier = privacy_state
            .get()
            .unwrap_or(PrivacyTier::MetricsOnlyRedaction);
        let ui_sens = session
            .lock()
            .map(|g| g.document_sensitivity)
            .unwrap_or(DocumentSensitivity {
                has_unknown_media: true,
                ..Default::default()
            });
        let sensitivity = derive_server_doc_sensitivity(mcp_server, preview_doc_id, ui_sens);
        if let Err(err) = enforce_preview_privacy(post_tier, None, sensitivity, false) {
            return (
                "403 Forbidden",
                Some(
                    serde_json::json!({
                        "jsonrpc": "2.0",
                        "id": id,
                        "error": {
                            "code": -32001,
                            "message": err.to_string(),
                            "data": { "code": err.code() }
                        }
                    })
                    .to_string(),
                ),
            );
        }
    }

    // Emit live tool activity + document sync callbacks after every `tools/call`.
    if let Some(tool_name) = tool_name_opt {
        let is_err = resp_val.as_ref().is_some_and(|v| {
            v.get("error").is_some()
                || v.pointer("/result/isError").and_then(|x| x.as_bool()) == Some(true)
        });
        let resp_doc_id = resp_val
            .as_ref()
            .and_then(|v| v.pointer("/result/structuredContent/documentId"))
            .and_then(|v| v.as_str())
            .map(str::to_string)
            .or_else(|| {
                req.pointer("/params/arguments/documentId")
                    .and_then(|v| v.as_str())
                    .map(str::to_string)
            });
        let resp_rev = resp_val
            .as_ref()
            .and_then(|v| v.pointer("/result/structuredContent/rev"))
            .and_then(|v| v.as_u64())
            .map(|r| r as u32);

        let (doc_cb, act_cb) = session
            .lock()
            .map(|g| (g.on_doc_sync.clone(), g.on_tool_activity.clone()))
            .unwrap_or((None, None));

        if let Some(cb) = act_cb {
            cb(McpToolActivityEvent {
                tool: tool_name.clone(),
                ok: !is_err,
                document_id: resp_doc_id.clone(),
                rev: resp_rev,
            });
        }

        if !is_err {
            if let Some(cb) = doc_cb {
                let changed_events: Vec<McpDocSyncEvent> = mcp_server
                    .harness
                    .lock()
                    .map(|h| {
                        let mut evs = Vec::new();
                        for (doc_id, branch) in &h.docs {
                            let key = doc_id.as_str();
                            let prev = before_revs.get(key).copied();
                            if prev.is_none() || prev != Some(branch.rev) {
                                if let Ok(bytes) = figsmith_core::io::encode_plain(&branch.doc) {
                                    if let Ok(doc_json) = String::from_utf8(bytes) {
                                        evs.push(McpDocSyncEvent {
                                            document_id: key.to_string(),
                                            rev: branch.rev,
                                            tool: tool_name.clone(),
                                            created: prev.is_none(),
                                            doc_json,
                                        });
                                    }
                                }
                            }
                        }
                        evs
                    })
                    .unwrap_or_default();

                for ev in changed_events {
                    cb(ev);
                }
            }
        }
    }

    let status_line = match status_code {
        202 => "202 Accepted",
        _ => "200 OK",
    };
    (status_line, resp_val.map(|v| v.to_string()))
}

/// Pure-Rust RFC 3174 SHA-1 used strictly for RFC 6455 `Sec-WebSocket-Accept` handshake key derivation.
fn sha1_rfc6455(input: &[u8]) -> [u8; 20] {
    let mut h: [u32; 5] = [0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0];
    let bit_len = (input.len() as u64) * 8;
    let mut msg = input.to_vec();
    msg.push(0x80);
    while (msg.len() % 64) != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for block in msg.as_chunks::<64>().0 {
        let mut w = [0u32; 80];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([
                block[i * 4],
                block[i * 4 + 1],
                block[i * 4 + 2],
                block[i * 4 + 3],
            ]);
        }
        for i in 16..80 {
            w[i] = (w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]).rotate_left(1);
        }
        let [mut a, mut b, mut c, mut d, mut e] = h;
        for (i, &wi) in w.iter().enumerate() {
            let (f, k) = match i {
                0..=19 => ((b & c) | ((!b) & d), 0x5A827999u32),
                20..=39 => (b ^ c ^ d, 0x6ED9EBA1u32),
                40..=59 => ((b & c) | (b & d) | (c & d), 0x8F1BBCDCu32),
                _ => (b ^ c ^ d, 0xCA62C1D6u32),
            };
            let temp = a
                .rotate_left(5)
                .wrapping_add(f)
                .wrapping_add(e)
                .wrapping_add(k)
                .wrapping_add(wi);
            e = d;
            d = c;
            c = b.rotate_left(30);
            b = a;
            a = temp;
        }
        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
    }

    let mut out = [0u8; 20];
    for (i, word) in h.iter().enumerate() {
        out[i * 4..i * 4 + 4].copy_from_slice(&word.to_be_bytes());
    }
    out
}

fn handle_ws_upgrade(
    stream: &mut TcpStream,
    headers: &[(String, String)],
    privacy_state: &PrivacyState,
    session: &Arc<Mutex<BridgeSessionState>>,
    mcp_server: &FigSmithMcpServer,
    active_ws: &Arc<AtomicUsize>,
) {
    let prev = active_ws.fetch_add(1, Ordering::SeqCst);
    if prev >= MAX_WS_CLIENTS {
        active_ws.fetch_sub(1, Ordering::SeqCst);
        write_json_response(
            stream,
            "503 Service Unavailable",
            r#"{"error":{"code":"LIMIT","message":"Maximum 16 concurrent WS clients reached"}}"#,
            None,
        );
        return;
    }

    let ws_key = header_values(headers, "sec-websocket-key")
        .first()
        .copied()
        .unwrap_or("");
    let upgrade_ok = header_values(headers, "upgrade")
        .iter()
        .any(|v| v.eq_ignore_ascii_case("websocket"));
    if ws_key.is_empty() || !upgrade_ok {
        active_ws.fetch_sub(1, Ordering::SeqCst);
        write_json_response(
            stream,
            "400 Bad Request",
            r#"{"error":{"code":"INVALID","message":"Missing WebSocket upgrade headers"}}"#,
            None,
        );
        return;
    }

    let accept_input = format!("{ws_key}258EAFA5-E914-47DA-95CA-C5AB0DC85B11");
    let accept_key =
        base64::engine::general_purpose::STANDARD.encode(sha1_rfc6455(accept_input.as_bytes()));
    let response = format!(
        "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {accept_key}\r\nCache-Control: no-store\r\n\r\n"
    );
    if stream.write_all(response.as_bytes()).is_err() || stream.flush().is_err() {
        active_ws.fetch_sub(1, Ordering::SeqCst);
        return;
    }

    let _ = stream.set_read_timeout(Some(WS_IDLE_READ_TIMEOUT));
    loop {
        match read_ws_frame(stream) {
            Ok((0x8, _)) => {
                let _ = write_ws_frame(stream, 0x8, &[]);
                break;
            }
            Ok((0x9, payload)) => {
                let _ = write_ws_frame(stream, 0xA, &payload);
            }
            Ok((0x1, payload)) => {
                let reply = handle_ws_text_message(&payload, privacy_state, session, mcp_server);
                if write_ws_frame(stream, 0x1, reply.as_bytes()).is_err() {
                    break;
                }
            }
            Ok(_) => {}
            Err(_) => break,
        }
    }

    active_ws.fetch_sub(1, Ordering::SeqCst);
}

fn handle_ws_text_message(
    payload: &[u8],
    _privacy_state: &PrivacyState,
    session: &Arc<Mutex<BridgeSessionState>>,
    mcp_server: &FigSmithMcpServer,
) -> String {
    let Ok(val) = serde_json::from_slice::<serde_json::Value>(payload) else {
        return r#"{"ok":false,"error":{"code":"INVALID","message":"Invalid JSON frame"}}"#
            .to_string();
    };
    let req_id = val
        .get("requestId")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();
    let proto = val.get("protocol").and_then(|v| v.as_str()).unwrap_or("");
    if proto == "figsmith-panel-push-v1" || proto == "osi-handoff-v2" {
        let (status, body) = process_biosuite_push(payload, session, mcp_server);
        if status.starts_with("200") {
            let result: serde_json::Value =
                serde_json::from_str(&body).unwrap_or(serde_json::Value::Null);
            return serde_json::json!({ "requestId": req_id, "ok": true, "result": result })
                .to_string();
        }
        let err: serde_json::Value =
            serde_json::from_str(&body).unwrap_or(serde_json::Value::Null);
        return serde_json::json!({ "requestId": req_id, "ok": false, "error": err }).to_string();
    }
    serde_json::json!({
        "requestId": req_id,
        "ok": true,
        "result": { "app": "figsmith", "version": 1 }
    })
    .to_string()
}

fn read_ws_frame(stream: &mut TcpStream) -> std::io::Result<(u8, Vec<u8>)> {
    let mut head = [0u8; 2];
    stream.read_exact(&mut head)?;
    let opcode = head[0] & 0x0F;
    let masked = (head[1] & 0x80) != 0;
    let mut len = (head[1] & 0x7F) as u64;
    if len == 126 {
        let mut ext = [0u8; 2];
        stream.read_exact(&mut ext)?;
        len = u16::from_be_bytes(ext) as u64;
    } else if len == 127 {
        let mut ext = [0u8; 8];
        stream.read_exact(&mut ext)?;
        len = u64::from_be_bytes(ext);
    }
    if len as usize > MAX_ORDINARY_JSON_BYTES {
        return Err(std::io::Error::new(
            ErrorKind::InvalidData,
            "WS frame exceeds 4 MiB limit",
        ));
    }
    let mut mask = [0u8; 4];
    if masked {
        stream.read_exact(&mut mask)?;
    }
    let mut payload = vec![0u8; len as usize];
    stream.read_exact(&mut payload)?;
    if masked {
        for (i, b) in payload.iter_mut().enumerate() {
            *b ^= mask[i % 4];
        }
    }
    Ok((opcode, payload))
}

fn write_ws_frame(stream: &mut TcpStream, opcode: u8, payload: &[u8]) -> std::io::Result<()> {
    let mut frame = Vec::with_capacity(payload.len() + 10);
    frame.push(0x80 | (opcode & 0x0F));
    if payload.len() < 126 {
        frame.push(payload.len() as u8);
    } else if payload.len() <= u16::MAX as usize {
        frame.push(126);
        frame.extend_from_slice(&(payload.len() as u16).to_be_bytes());
    } else {
        frame.push(127);
        frame.extend_from_slice(&(payload.len() as u64).to_be_bytes());
    }
    frame.extend_from_slice(payload);
    stream.write_all(&frame)?;
    stream.flush()
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    fn send_raw_http(port: u16, raw_request: &str) -> String {
        let mut stream =
            TcpStream::connect(SocketAddr::from(([127, 0, 0, 1], port))).unwrap();
        stream.set_read_timeout(Some(Duration::from_secs(3))).unwrap();
        stream.write_all(raw_request.as_bytes()).unwrap();
        stream.flush().unwrap();
        let mut resp = String::new();
        let _ = stream.read_to_string(&mut resp);
        resp
    }

    #[test]
    fn host_and_origin_validators_block_forged_headers() {
        assert!(validate_loopback_host(&["127.0.0.1:47861"], 47861));
        assert!(validate_loopback_host(&["localhost:47861"], 47861));
        assert!(validate_loopback_host(&["[::1]:47861"], 47861));
        assert!(!validate_loopback_host(&["localhost.evil.com:47861"], 47861));
        assert!(!validate_loopback_host(&["127.0.0.1:47862"], 47861));
        assert!(!validate_loopback_host(
            &["127.0.0.1:47861", "127.0.0.1:47861"],
            47861
        ));

        assert!(validate_loopback_origin(&[]));
        assert!(validate_loopback_origin(&["tauri://localhost"]));
        assert!(validate_loopback_origin(&["http://127.0.0.1:5173"]));
        assert!(!validate_loopback_origin(&["null"]));
        assert!(!validate_loopback_origin(&["http://localhost.evil.com"]));
        assert!(!validate_loopback_origin(&["https://evil.example"]));
        assert!(!validate_loopback_origin(&[
            "http://127.0.0.1:5173",
            "http://127.0.0.1:5173"
        ]));
    }

    #[test]
    fn peer_url_validator_rejects_non_loopback_and_userinfo() {
        assert!(validate_peer_loopback_url("ws://127.0.0.1:47851/ws", 47851));
        assert!(!validate_peer_loopback_url("ws://127.0.0.1:47851/ws?token=abc", 47851));
        assert!(!validate_peer_loopback_url("ws://user@127.0.0.1:47851/ws", 47851));
        assert!(!validate_peer_loopback_url("ws://evil.com:47851/ws", 47851));
        assert!(!validate_peer_loopback_url("ws://127.0.0.1:9999/ws", 47851));
    }

    #[test]
    fn runtime_file_uses_0600_refuses_symlinks_and_cleans_up_on_drop() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::MetricsOnlyRedaction);

        let runtime_path;
        {
            let handle =
                start_loopback_bridge(runtime_dir.clone(), 0, privacy.clone()).unwrap();
            runtime_path = PathBuf::from(&handle.info.runtime_file);
            assert!(runtime_path.exists());

            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let dir_mode = fs::metadata(&runtime_dir).unwrap().permissions().mode() & 0o777;
                let file_mode = fs::metadata(&runtime_path).unwrap().permissions().mode() & 0o777;
                assert_eq!(dir_mode, 0o700);
                assert_eq!(file_mode, 0o600);
            }

            let parsed: DesktopRuntimeFile =
                serde_json::from_str(&fs::read_to_string(&runtime_path).unwrap()).unwrap();
            assert_eq!(parsed.version, 1);
            assert_eq!(parsed.app, "figsmith");
            assert_eq!(parsed.handoff_token.len(), 64);
            assert_eq!(parsed.privacy_mode, PrivacyTier::MetricsOnlyRedaction);
            assert!(parsed.started_at.ends_with('Z'));
        }
        assert!(!runtime_path.exists());

        // Symlink refusal check
        #[cfg(unix)]
        {
            let target = dir.path().join("real");
            fs::create_dir_all(&target).unwrap();
            let link = dir.path().join("symlink_figsmith");
            std::os::unix::fs::symlink(&target, &link).unwrap();
            let rec = DesktopRuntimeFile {
                version: 1,
                app: "figsmith".to_string(),
                app_version: "0.1.0".to_string(),
                pid: std::process::id(),
                started_at: "2026-12-20T00:00:00Z".to_string(),
                ws_url: "ws://127.0.0.1:47861/ws".to_string(),
                mcp_http_url: "http://127.0.0.1:47861/mcp".to_string(),
                handoff_token: "a".repeat(64),
                privacy_mode: PrivacyTier::OpenLocalDefault,
                protocols: vec!["figsmith-panel-push-v1".to_string()],
            };
            let err = write_desktop_runtime_file_atomic(&link, &rec).unwrap_err();
            assert_eq!(err.code(), "FORBIDDEN");
        }
    }

    #[test]
    fn loopback_bridge_enforces_403_401_push_replay_ws_and_privacy_redaction() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::MetricsOnlyRedaction);
        let mut handle = start_loopback_bridge(runtime_dir, 0, privacy).unwrap();
        let port = handle.info.port;
        let token = handle.handoff_token_for_test().to_string();

        // 1. Pre-auth 403 on forged Host (even before auth!)
        let resp_bad_host = send_raw_http(
            port,
            &format!("GET /api/biosuite/status HTTP/1.1\r\nHost: localhost.evil.com:{port}\r\nConnection: close\r\n\r\n"),
        );
        assert!(resp_bad_host.starts_with("HTTP/1.1 403 Forbidden"));

        // 2. Pre-auth 403 on Origin: null
        let resp_null_origin = send_raw_http(
            port,
            &format!("GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nOrigin: null\r\nConnection: close\r\n\r\n"),
        );
        assert!(resp_null_origin.starts_with("HTTP/1.1 403 Forbidden"));

        // 3. 401 on wrong Bearer token
        let resp_unauth = send_raw_http(
            port,
            &format!("GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer wrongtoken\r\nConnection: close\r\n\r\n"),
        );
        assert!(resp_unauth.starts_with("HTTP/1.1 401 Unauthorized"));

        // 4. 200 on valid Bearer token for /api/biosuite/status
        let resp_ok = send_raw_http(
            port,
            &format!("GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
        );
        assert!(resp_ok.starts_with("HTTP/1.1 200 OK"));
        assert!(resp_ok.contains("figsmith-panel-push-v1"));
        assert!(resp_ok.contains("Cache-Control: no-store"));

        // 5. Push to nonexistent doc fails cleanly (404, never fake inserted); push to live doc
        //    actually mutates the document, replays idempotently (200), and conflicts on diff (409).
        let push_missing = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-missing",
            "documentId": "doc-does-not-exist",
            "baseRev": 0,
            "nodeId": "panel-a",
            "layerId": "layer-1",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMCAxMCIvPg==" }
        })
        .to_string();
        let r_missing = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/push HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                push_missing.len(),
                push_missing
            ),
        );
        assert!(r_missing.starts_with("HTTP/1.1 404 Not Found"), "{r_missing}");

        // Create a real document `doc-1` (rev 0, layer `main`) via MCP so push mutates it for real.
        let create_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "create_journal_plate",
                "arguments": {
                    "documentId": "doc-1",
                    "title": "Push Test",
                    "preset": "nature-2col",
                    "heightMm": 120.0,
                    "rows": 1,
                    "cols": 2,
                    "marginMm": 4.0,
                    "gapMm": 4.0
                }
            }
        })
        .to_string();
        let r_create = send_raw_http(
            port,
            &format!(
                "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                create_body.len(),
                create_body
            ),
        );
        assert!(r_create.starts_with("HTTP/1.1 200 OK"), "{r_create}");

        let valid_svg_b64 = base64::engine::general_purpose::STANDARD.encode(
            br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 40"><rect width="60" height="40" fill="#0072B2"/></svg>"##,
        );
        let push_body = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-1",
            "documentId": "doc-1",
            "baseRev": 0,
            "nodeId": "pushed-panel-a",
            "layerId": "main",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": valid_svg_b64, "widthMm": 60.0, "heightMm": 40.0 }
        })
        .to_string();
        let req_push = format!(
            "POST /api/biosuite/push HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
            push_body.len(),
            push_body
        );
        let r1 = send_raw_http(port, &req_push);
        assert!(r1.starts_with("HTTP/1.1 200 OK"), "{r1}");
        assert!(r1.contains("\"rev\":1"), "{r1}");
        let r2 = send_raw_http(port, &req_push);
        assert!(r2.starts_with("HTTP/1.1 200 OK"), "{r2}");

        let push_conflict = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-1",
            "documentId": "doc-1",
            "baseRev": 0,
            "nodeId": "panel-OTHER",
            "layerId": "main",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": valid_svg_b64, "widthMm": 60.0, "heightMm": 40.0 }
        })
        .to_string();
        let r_conflict = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/push HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                push_conflict.len(),
                push_conflict
            ),
        );
        assert!(r_conflict.starts_with("HTTP/1.1 409 Conflict"));

        // 6. MCP render_preview_png hard-blocks with PRIVACY_PIXEL_REDACTED when linked panel exists
        handle.set_document_sensitivity(DocumentSensitivity {
            has_linked_panel_node: true,
            ..Default::default()
        });
        let mcp_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": { "name": "render_preview_png", "arguments": {} }
        })
        .to_string();
        let r_mcp = send_raw_http(
            port,
            &format!(
                "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                mcp_body.len(),
                mcp_body
            ),
        );
        assert!(r_mcp.starts_with("HTTP/1.1 403 Forbidden"));
        assert!(r_mcp.contains("PRIVACY_PIXEL_REDACTED"));

        // 7. RFC 6455 WebSocket upgrade with Bearer auth succeeds (101 Switching Protocols)
        let mut ws = TcpStream::connect(SocketAddr::from(([127, 0, 0, 1], port))).unwrap();
        ws.set_read_timeout(Some(Duration::from_secs(2))).unwrap();
        let ws_req = format!(
            "GET /ws HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
        );
        ws.write_all(ws_req.as_bytes()).unwrap();
        let mut buf = [0u8; 512];
        let n = ws.read(&mut buf).unwrap();
        let ws_resp = String::from_utf8_lossy(&buf[..n]);
        assert!(ws_resp.starts_with("HTTP/1.1 101 Switching Protocols"));
        // RFC 6455 canonical test vector for key `dGhlIHNhbXBsZSBub25jZQ==`!
        assert!(ws_resp.contains("Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo="));

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn real_mcp_http_exposes_34_tools_handles_chunked_and_emits_live_doc_sync() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::OpenLocalDefault);
        let mut handle = start_loopback_bridge(runtime_dir, 0, privacy.clone()).unwrap();
        let port = handle.info.port;
        let token = handle.handoff_token_for_test().to_string();

        let synced: Arc<Mutex<Vec<McpDocSyncEvent>>> = Arc::new(Mutex::new(Vec::new()));
        let activities: Arc<Mutex<Vec<McpToolActivityEvent>>> = Arc::new(Mutex::new(Vec::new()));
        let synced_c = Arc::clone(&synced);
        let act_c = Arc::clone(&activities);
        handle.set_mcp_callbacks(
            Arc::new(move |ev| synced_c.lock().unwrap().push(ev)),
            Arc::new(move |act| act_c.lock().unwrap().push(act)),
        );

        let post_mcp = |body: &str| -> String {
            send_raw_http(
                port,
                &format!(
                    "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    body.len(),
                    body
                ),
            )
        };

        // 1. initialize returns protocolVersion + Mcp-Session-Id
        let r_init = post_mcp(r#"{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26"}}"#);
        assert!(r_init.starts_with("HTTP/1.1 200 OK"));
        assert!(r_init.contains("Mcp-Session-Id:"));
        assert!(r_init.contains("figsmith-desktop"));

        // 2. notifications/initialized (no id) -> 202 Accepted
        let r_notif = post_mcp(r#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#);
        assert!(r_notif.starts_with("HTTP/1.1 202 Accepted"));

        // 3. GET /mcp -> 405 Method Not Allowed (Allow: POST, DELETE)
        let r_get = send_raw_http(
            port,
            &format!("GET /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
        );
        assert!(r_get.starts_with("HTTP/1.1 405 Method Not Allowed"));
        assert!(r_get.contains("Allow: POST, DELETE"));

        // 4. tools/list returns all 34 grounded V1 tools (28 static + 6 Motion Studio)
        let r_list = post_mcp(r#"{"jsonrpc":"2.0","id":2,"method":"tools/list"}"#);
        assert!(r_list.starts_with("HTTP/1.1 200 OK"));
        let list_body = r_list.split("\r\n\r\n").nth(1).unwrap();
        let list_json: serde_json::Value = serde_json::from_str(list_body).unwrap();
        assert_eq!(list_json["result"]["tools"].as_array().unwrap().len(), 34);

        // 5. Chunked Transfer-Encoding create_journal_plate triggers live doc sync callback!
        let create_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "create_journal_plate",
                "arguments": {
                    "documentId": "crispri-demo",
                    "title": "CRISPRi Pooled Screen",
                    "preset": "nature-2col",
                    "heightMm": 110,
                    "rows": 1,
                    "cols": 3,
                    "marginMm": 4,
                    "gapMm": 3
                }
            }
        })
        .to_string();
        let chunked = format!(
            "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n{:x}\r\n{}\r\n0\r\n\r\n",
            create_body.len(),
            create_body
        );
        let r_create = send_raw_http(port, &chunked);
        assert!(r_create.starts_with("HTTP/1.1 200 OK"));
        assert!(r_create.contains("\"documentId\":\"crispri-demo\""));
        assert!(r_create.contains("\"layers\""));

        // Verify live sync callback received created document JSON
        {
            let evs = synced.lock().unwrap();
            assert_eq!(evs.len(), 1);
            assert_eq!(evs[0].document_id, "crispri-demo");
            assert!(evs[0].created);
            assert_eq!(evs[0].tool, "create_journal_plate");
            assert!(evs[0].doc_json.contains("CRISPRi Pooled Screen"));
        }

        // 6. add_text_label mutates document -> rev 1 + second live doc sync callback
        let label_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "add_text_label",
                "arguments": {
                    "documentId": "crispri-demo",
                    "rev": 0,
                    "nodeId": "title-1",
                    "layerId": "main",
                    "originMm": [10.0, 12.0],
                    "runs": [{"text": "dCas9-KRAB Library", "bold": true, "italic": false, "baseline": "normal", "ink": "#0F172A"}],
                    "fontPt": 8.0,
                    "align": "left"
                }
            }
        })
        .to_string();
        let r_label = post_mcp(&label_body);
        assert!(r_label.starts_with("HTTP/1.1 200 OK"));
        {
            let evs = synced.lock().unwrap();
            assert_eq!(evs.len(), 2);
            assert_eq!(evs[1].rev, 1);
            assert!(!evs[1].created);
            assert!(evs[1].doc_json.contains("dCas9-KRAB Library"));
        }
        assert_eq!(activities.lock().unwrap().len(), 2);

        // 6b. Motion MCP mutations increment rev and emit live `figsmith:mcp-doc-sync` callbacks
        let cfg_motion_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "configure_motion",
                "arguments": {
                    "documentId": "crispri-demo",
                    "rev": 1,
                    "preset": "tweet-16x9",
                    "durationS": 15.0,
                    "seamlessLoop": false,
                    "backdrop": "obsidian",
                    "citation": null
                }
            }
        })
        .to_string();
        let r_cfg = post_mcp(&cfg_motion_body);
        assert!(r_cfg.starts_with("HTTP/1.1 200 OK"));
        {
            let evs = synced.lock().unwrap();
            assert_eq!(evs.len(), 3);
            assert_eq!(evs[2].rev, 2);
            assert_eq!(evs[2].tool, "configure_motion");
            assert!(evs[2].doc_json.contains("tweet-16x9"));
        }

        let anim_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "animate_nodes",
                "arguments": {
                    "documentId": "crispri-demo",
                    "rev": 2,
                    "tracks": [{
                        "nodeId": "title-1",
                        "actions": [{
                            "kind": "fade_in",
                            "startS": 0.2,
                            "durationS": 0.8,
                            "easing": "ease_out"
                        }]
                    }]
                }
            }
        })
        .to_string();
        let r_anim = post_mcp(&anim_body);
        assert!(r_anim.starts_with("HTTP/1.1 200 OK"));
        {
            let evs = synced.lock().unwrap();
            assert_eq!(evs.len(), 4);
            assert_eq!(evs[3].rev, 3);
            assert_eq!(evs[3].tool, "animate_nodes");
            assert!(evs[3].doc_json.contains("fade_in"));
        }

        let val_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "validate_motion",
                "arguments": {
                    "documentId": "crispri-demo",
                    "rev": 3
                }
            }
        })
        .to_string();
        let r_val = post_mcp(&val_body);
        assert!(r_val.starts_with("HTTP/1.1 200 OK"));
        assert!(r_val.contains("\"valid\":true"));
        assert_eq!(synced.lock().unwrap().len(), 4, "read-only validate_motion must not emit doc sync");

        // 6c. R-18 metrics_only_redaction redacts layer names in get_scene_summary while keeping motion metrics
        privacy.set(PrivacyTier::MetricsOnlyRedaction).unwrap();
        let sum_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {
                "name": "get_scene_summary",
                "arguments": {
                    "documentId": "crispri-demo",
                    "rev": 3
                }
            }
        })
        .to_string();
        let r_sum = post_mcp(&sum_body);
        assert!(r_sum.starts_with("HTTP/1.1 200 OK"));
        assert!(!r_sum.contains("\"Main\""), "layer names must be redacted under R-18");
        assert!(r_sum.contains("\"layer-1\""));
        assert!(r_sum.contains("\"tweet-16x9\""));

        // 7. DELETE /mcp -> 200 OK
        let r_del = send_raw_http(
            port,
            &format!("DELETE /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
        );
        assert!(r_del.starts_with("HTTP/1.1 200 OK"));

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn animate_scope_enforces_7_tools_doc_pin_rollback_and_runtime_privacy_sync() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::OpenLocalDefault);
        let mut handle = start_loopback_bridge(runtime_dir.clone(), 0, privacy.clone()).unwrap();
        let port = handle.info.port;
        let full_token = handle.handoff_token_for_test().to_string();

        let synced: Arc<Mutex<Vec<McpDocSyncEvent>>> = Arc::new(Mutex::new(Vec::new()));
        let synced_c = Arc::clone(&synced);
        handle.set_mcp_callbacks(
            Arc::new(move |ev| synced_c.lock().unwrap().push(ev)),
            Arc::new(|_| {}),
        );

        let post_with = |tok: &str, path: &str, body: &str| -> String {
            send_raw_http(
                port,
                &format!(
                    "POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {tok}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                    body.len(),
                    body
                ),
            )
        };

        // Seed a document with full token
        let create_body = serde_json::json!({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "create_journal_plate",
                "arguments": {
                    "documentId": "doc-pinned",
                    "title": "Pinned Assay",
                    "preset": "nature-2col",
                    "heightMm": 100,
                    "rows": 1,
                    "cols": 1,
                    "marginMm": 3,
                    "gapMm": 2
                }
            }
        })
        .to_string();
        assert!(post_with(&full_token, "/mcp", &create_body).starts_with("HTTP/1.1 200 OK"));
        let (snap_doc, snap_rev) = handle.snapshot_doc("doc-pinned").expect("snapshot exists");
        assert_eq!(snap_rev, 0);

        // Register per-run Animate-mode scoped bearer token pinned to `doc-pinned`
        let scoped_token_str;
        {
            let scoped = handle
                .register_animate_scope(Some("doc-pinned".to_string()))
                .unwrap();
            scoped_token_str = scoped.token().to_string();

            // 1. tools/list returns strictly the 7 ANIMATE_MODE_MCP_TOOLS
            let r_list = post_with(
                scoped.token(),
                "/mcp",
                r#"{"jsonrpc":"2.0","id":2,"method":"tools/list"}"#,
            );
            assert!(r_list.starts_with("HTTP/1.1 200 OK"));
            let list_body = r_list.split("\r\n\r\n").nth(1).unwrap();
            let list_json: serde_json::Value = serde_json::from_str(list_body).unwrap();
            let names: Vec<&str> = list_json["result"]["tools"]
                .as_array()
                .unwrap()
                .iter()
                .filter_map(|t| t["name"].as_str())
                .collect();
            assert_eq!(names.len(), 7);
            for tool in crate::copilot::ANIMATE_MODE_MCP_TOOLS {
                assert!(names.contains(&tool), "missing allowlisted tool {tool}");
            }

            // 2. Non-animate tool (`delete_nodes` & `create_journal_plate`) rejected with 403 / -32001
            let r_del = post_with(
                scoped.token(),
                "/mcp",
                r#"{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"delete_nodes","arguments":{"documentId":"doc-pinned","rev":0,"nodeIds":["panel-1"],"cascade":true}}}"#,
            );
            assert!(r_del.starts_with("HTTP/1.1 403 Forbidden"));
            assert!(r_del.contains("-32001"));

            // 3. Wrong documentId rejected with 403
            let r_wrong_doc = post_with(
                scoped.token(),
                "/mcp",
                r#"{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"configure_motion","arguments":{"documentId":"other-doc","rev":0,"preset":"tweet-16x9","durationS":10.0,"seamlessLoop":false,"backdrop":"obsidian","citation":null}}}"#,
            );
            assert!(r_wrong_doc.starts_with("HTTP/1.1 403 Forbidden"));

            // 4. Scoped token cannot access /api/biosuite/push (403)
            let r_push = post_with(scoped.token(), "/api/biosuite/push", "{}");
            assert!(r_push.starts_with("HTTP/1.1 403 Forbidden"));

            // 5. Allowed configure_motion succeeds & emits live doc sync
            let r_cfg = post_with(
                scoped.token(),
                "/mcp",
                r#"{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"configure_motion","arguments":{"documentId":"doc-pinned","rev":0,"preset":"tweet-16x9","durationS":12.0,"seamlessLoop":false,"backdrop":"obsidian","citation":null}}}"#,
            );
            assert!(r_cfg.starts_with("HTTP/1.1 200 OK"));
            assert!(handle
                .snapshot_doc("doc-pinned")
                .unwrap()
                .0
                .motion
                .is_some());
        }

        // 6. After ScopedAnimateToken drop, token is revoked -> 401 Unauthorized
        let r_revoked = post_with(
            &scoped_token_str,
            "/mcp",
            r#"{"jsonrpc":"2.0","id":6,"method":"tools/list"}"#,
        );
        assert!(r_revoked.starts_with("HTTP/1.1 401 Unauthorized"));

        // 7. Rollback restores ONLY `motion` on live branch, increments rev monotonically, and emits sync
        let before_syncs = synced.lock().unwrap().len();
        assert!(handle.restore_motion_snapshot(
            "doc-pinned",
            snap_doc.motion.clone(),
            "copilot_animate_rollback"
        ));
        let (restored, restored_rev) = handle.snapshot_doc("doc-pinned").unwrap();
        assert_eq!(restored_rev, 2, "rollback rev must increment monotonically past rev 1");
        assert!(restored.motion.is_none());
        assert_eq!(synced.lock().unwrap().len(), before_syncs + 1);
        // Repeating rollback when motion already matches is a no-op (no spurious sync/rev bump)
        assert!(!handle.restore_motion_snapshot(
            "doc-pinned",
            snap_doc.motion.clone(),
            "copilot_animate_rollback"
        ));
        assert_eq!(handle.snapshot_doc("doc-pinned").unwrap().1, 2);

        // 8. `sync_document_from_ui` round-trips a document carrying `motion`
        let mut with_motion = restored.clone();
        with_motion.motion = Some(figsmith_core::motion::Motion {
            version: 1,
            preset: figsmith_core::motion::MotionPreset::SocialSquare1x1,
            duration_s: 8.0,
            seamless_loop: false,
            backdrop: figsmith_core::motion::MotionBackdrop::Paper,
            citation: None,
            beats: vec![],
            tracks: vec![],
        });
        let raw_with_motion =
            String::from_utf8(figsmith_core::io::encode_plain(&with_motion).unwrap()).unwrap();
        let (synced_id, synced_rev) = handle.sync_document_from_ui(&raw_with_motion, 2).unwrap();
        assert_eq!(synced_id, "doc-pinned");
        assert_eq!(synced_rev, 2);
        assert_eq!(
            handle
                .snapshot_doc("doc-pinned")
                .unwrap()
                .0
                .motion
                .as_ref()
                .unwrap()
                .preset,
            figsmith_core::motion::MotionPreset::SocialSquare1x1
        );

        // 9. `update_runtime_privacy_mode` atomically updates `desktop-runtime.json`
        handle
            .update_runtime_privacy_mode(PrivacyTier::AirgappedLocalOnly)
            .unwrap();
        let parsed: DesktopRuntimeFile = serde_json::from_str(
            &fs::read_to_string(runtime_dir.join("desktop-runtime.json")).unwrap(),
        )
        .unwrap();
        assert_eq!(parsed.privacy_mode, PrivacyTier::AirgappedLocalOnly);

        handle.shutdown_and_cleanup();
    }
}
