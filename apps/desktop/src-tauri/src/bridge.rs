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
use crate::local_agent::{LocalDocumentContext, LocalToolExecutionResult, LocalToolExecutor};
use crate::privacy::{
    enforce_preview_privacy, DocumentSensitivity, PrivacyState, PrivacyTier,
};
use base64::Engine as _;
use figsmith_cli::biosuite_push::{
    self, PushReplayCache, MAX_DECODED_MEDIA_BYTES, MAX_PUSH_REQUEST_BYTES,
};
use figsmith_cli::catalog::Catalog;
use figsmith_cli::engine::Branch;
use figsmith_cli::mcp::FigSmithMcpServer;
use figsmith_cli::tools::Harness;
use figsmith_cli::workspace::Workspace;
use figsmith_core::biosuite::PrivacyPolicy;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{HashMap, HashSet, VecDeque};
use std::fs::{self, DirBuilder, OpenOptions};
use std::io::{ErrorKind, Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const MAX_HTTP_CONNS: usize = 64;
const MAX_OSI_LIVE_REPLAYS: usize = 10_000;
const HTTP_TOTAL_DEADLINE: Duration = Duration::from_secs(15);
const MAX_PEER_RUNTIME_BYTES: u64 = 64 * 1024;
/// Default lifetime of a scoped Build-mode MCP bearer token (also revoked immediately on Drop).
pub const DEFAULT_BUILD_SCOPE_TTL: Duration = Duration::from_secs(15 * 60);

pub const OSI_LIVE_V2_PROTOCOL: &str = "osi-live-v2";
pub const SUPPORTED_BIOSUITE_PROTOCOLS: &[&str] = &[
    "figsmith-panel-push-v1",
    "osi-handoff-v2",
    "osi-live-v2",
];
const OSI_LIVE_V2_APPS: &[&str] = &[
    "pixelogy",
    "flowcyto",
    "pstash",
    "figsmith",
    "sigcurve",
    "openscienceinfra-ios",
];
const MIN_OSI_HMAC_SECRET_BYTES: usize = 16;
const DEFAULT_OSI_MAX_AGE_MS: i64 = 5 * 60 * 1000;
const DEFAULT_OSI_MAX_FUTURE_SKEW_MS: i64 = 30 * 1000;

pub const DEFAULT_BRIDGE_PORT: u16 = 47861;
pub const HEADLESS_FALLBACK_PORT: u16 = 47862;
pub const PSTASH_BRIDGE_PORT: u16 = 47821;
pub const FLOWCYTO_BRIDGE_PORT: u16 = 47831;
pub const SIGCURVE_BRIDGE_PORT: u16 = 47841;
pub const PIXELOGY_BRIDGE_PORT: u16 = 47851;

const MAX_HEADER_BYTES: usize = 32 * 1024;
const MAX_ORDINARY_JSON_BYTES: usize = 4 * 1024 * 1024;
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

/// Snapshot of a document before an AI/MCP proposal run, enabling Ghost Visual Diff comparison
/// and atomic revert back to `base_doc_json` with monotonically incremented `rev`.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ShadowProposalBranch {
    pub proposal_id: String,
    pub document_id: String,
    pub base_rev: u32,
    pub base_doc_json: String,
    pub created_at: String,
}

const MAX_SHADOW_PROPOSALS: usize = 16;
const MAX_SHADOW_PROPOSALS_BYTES: usize = 64 * 1024 * 1024;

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

#[derive(Debug, Clone)]
struct BuildScopeEntry {
    allowed_doc_ids: HashSet<String>,
    expires_at: Instant,
}

#[derive(Default)]
struct BridgeSessionState {
    /// Bounded FIFO replay cache keyed by `request_id` -> `(payload_sha256, ack)` (`SCENE_SCHEMA_V1 §6`).
    push_replays: Arc<Mutex<PushReplayCache>>,
    /// Current document sensitivity used to enforce `PRIVACY_PIXEL_REDACTED` on `/mcp`.
    document_sensitivity: DocumentSensitivity,
    /// Optional callback invoked when an MCP tool creates or mutates a document.
    on_doc_sync: Option<McpDocSyncCallback>,
    /// Optional callback invoked after every MCP `tools/call` for live Copilot status ticker.
    on_tool_activity: Option<McpToolActivityCallback>,
    /// Active per-run Animate-mode scoped bearer tokens (`token -> pinned documentId`, `C1`).
    animate_scopes: HashMap<String, Option<String>>,
    /// Active per-run Build-mode scoped/expiring MCP-only bearer tokens (`R13 MAJOR-2`).
    build_scopes: HashMap<String, BuildScopeEntry>,
    /// Bounded FIFO table of active shadow proposal snapshots keyed by `proposal_id`.
    shadow_proposals: HashMap<String, ShadowProposalBranch>,
    /// Insertion order for evicting oldest shadow proposals beyond `MAX_SHADOW_PROPOSALS`
    /// or `MAX_SHADOW_PROPOSALS_BYTES`.
    shadow_proposal_order: VecDeque<String>,
    /// Total JSON byte footprint of active shadow proposals in `shadow_proposals`.
    shadow_proposals_bytes: usize,
    /// Bounded replay-nonce cache for `osi-live-v2` (`"{sourceApp}:{nonce}" -> expires_at_ms`).
    osi_live_replays: HashMap<String, i64>,
    /// FIFO insertion order for bounded `osi_live_replays` eviction.
    osi_live_replay_order: VecDeque<String>,
    /// Live recipe-linked FigSmith panels bound via `osi-live-v2` (`"{figureId}::{panelId}" -> panel JSON`).
    osi_linked_panels: HashMap<String, serde_json::Value>,
}

impl BridgeSessionState {
    fn insert_shadow_proposal(&mut self, proposal: ShadowProposalBranch) {
        let new_bytes = proposal.base_doc_json.len();
        while self.shadow_proposal_order.len() >= MAX_SHADOW_PROPOSALS
            || (self.shadow_proposals_bytes.saturating_add(new_bytes) > MAX_SHADOW_PROPOSALS_BYTES
                && !self.shadow_proposal_order.is_empty())
        {
            if let Some(evicted_id) = self.shadow_proposal_order.pop_front() {
                if let Some(evicted) = self.shadow_proposals.remove(&evicted_id) {
                    self.shadow_proposals_bytes = self
                        .shadow_proposals_bytes
                        .saturating_sub(evicted.base_doc_json.len());
                }
            }
        }
        self.shadow_proposals_bytes = self.shadow_proposals_bytes.saturating_add(new_bytes);
        self.shadow_proposal_order
            .push_back(proposal.proposal_id.clone());
        self.shadow_proposals
            .insert(proposal.proposal_id.clone(), proposal);
    }

    fn remove_shadow_proposal(&mut self, proposal_id: &str) -> Option<ShadowProposalBranch> {
        self.shadow_proposal_order.retain(|id| id != proposal_id);
        let removed = self.shadow_proposals.remove(proposal_id);
        if let Some(ref p) = removed {
            self.shadow_proposals_bytes = self
                .shadow_proposals_bytes
                .saturating_sub(p.base_doc_json.len());
        }
        removed
    }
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

/// RAII guard for a per-run, expiring, MCP-only Build-mode bearer token (`R13 MAJOR-2`).
///
/// Prevents untrusted LLM tool loops from ever receiving the master session `handoff_token`
/// (which grants `/ws` and `/api/biosuite/push` sibling-peer privileges), restricts access to
/// `/mcp`, excludes high-impact file/cross-app tools (`BUILD_MODE_DISALLOWED_MCP_TOOLS`) and
/// `preflight_report.outFile`, scopes document access, and revokes atomically on drop or expiry.
pub struct ScopedBuildToken {
    token: String,
    session: Arc<Mutex<BridgeSessionState>>,
    animate_rw: Arc<std::sync::RwLock<()>>,
}

impl ScopedBuildToken {
    pub fn token(&self) -> &str {
        &self.token
    }
}

impl Drop for ScopedBuildToken {
    fn drop(&mut self) {
        if let Ok(mut guard) = self.session.lock() {
            guard.build_scopes.remove(&self.token);
        }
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
    privacy_state: PrivacyState,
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

    /// Register a temporary, expiring Build-mode scoped bearer token restricted strictly to `/mcp`
    /// (never `/ws` or `/api/biosuite/*`), excluding `BUILD_MODE_DISALLOWED_MCP_TOOLS` and
    /// `preflight_report.outFile` (`R13 MAJOR-2`).
    pub fn register_build_scope(
        &self,
        initial_document_id: Option<String>,
    ) -> Result<ScopedBuildToken, DesktopError> {
        self.register_build_scope_with_ttl(initial_document_id, DEFAULT_BUILD_SCOPE_TTL)
    }

    /// Register a Build-mode scoped bearer token with an explicit TTL (`R13 MAJOR-2`).
    pub fn register_build_scope_with_ttl(
        &self,
        initial_document_id: Option<String>,
        ttl: Duration,
    ) -> Result<ScopedBuildToken, DesktopError> {
        let token = generate_random_hex(32)?;
        let mut allowed_doc_ids = HashSet::new();
        if let Some(doc_id) = initial_document_id.filter(|s| !s.is_empty()) {
            allowed_doc_ids.insert(doc_id);
        }
        let expires_at = Instant::now() + ttl;
        if let Ok(mut guard) = self.session.lock() {
            let now = Instant::now();
            guard.build_scopes.retain(|_, entry| entry.expires_at > now);
            guard.build_scopes.insert(
                token.clone(),
                BuildScopeEntry {
                    allowed_doc_ids,
                    expires_at,
                },
            );
        }
        Ok(ScopedBuildToken {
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

    /// Snapshot an active document into a bounded `ShadowProposalBranch` before a local/MCP
    /// proposal run so Studio can compare a Ghost Visual Diff or revert atomically.
    pub fn begin_shadow_proposal(
        &self,
        doc_id: &str,
    ) -> Result<ShadowProposalBranch, DesktopError> {
        let (base_rev, base_doc_json) = {
            let h = self
                .mcp_server
                .harness
                .lock()
                .map_err(|_| DesktopError::ToolError("MCP harness lock poisoned".to_string()))?;
            let branch = h.docs.get(doc_id).ok_or_else(|| {
                DesktopError::BadRequest(format!(
                    "Document '{doc_id}' is not loaded in the live MCP harness"
                ))
            })?;
            let bytes = figsmith_core::io::encode_plain(&branch.doc).map_err(|f| {
                DesktopError::ToolError(format!(
                    "Failed to encode document snapshot ({}): {}",
                    f.code.as_str(),
                    f.pointer
                ))
            })?;
            let json = String::from_utf8(bytes).map_err(|e| {
                DesktopError::ToolError(format!("Encoded snapshot was not valid UTF-8: {e}"))
            })?;
            (branch.rev, json)
        };

        if base_doc_json.len() > MAX_SHADOW_PROPOSALS_BYTES {
            return Err(DesktopError::BadRequest(format!(
                "Document snapshot ({} bytes) exceeds MAX_SHADOW_PROPOSALS_BYTES ({MAX_SHADOW_PROPOSALS_BYTES})",
                base_doc_json.len()
            )));
        }

        let proposal = ShadowProposalBranch {
            proposal_id: format!("proposal-{}", generate_random_hex(8)?),
            document_id: doc_id.to_string(),
            base_rev,
            base_doc_json,
            created_at: format_utc_rfc3339(SystemTime::now()),
        };

        let mut guard = self
            .session
            .lock()
            .map_err(|_| DesktopError::ToolError("Bridge session lock poisoned".to_string()))?;
        guard.insert_shadow_proposal(proposal.clone());
        Ok(proposal)
    }

    /// Look up an active `ShadowProposalBranch` by `proposal_id`.
    pub fn get_shadow_proposal(&self, proposal_id: &str) -> Option<ShadowProposalBranch> {
        self.session
            .lock()
            .ok()
            .and_then(|g| g.shadow_proposals.get(proposal_id).cloned())
    }

    /// Accept a `ShadowProposalBranch`, clearing its stored rollback snapshot.
    pub fn accept_shadow_proposal(&self, proposal_id: &str) -> bool {
        if let Ok(mut guard) = self.session.lock() {
            return guard.remove_shadow_proposal(proposal_id).is_some();
        }
        false
    }

    /// Discard a `ShadowProposalBranch` and atomically restore its base document snapshot with a
    /// monotonically incremented `rev`, emitting a live `McpDocSyncEvent` when the document changed.
    ///
    /// When `expected_rev` is provided, verifies the live document's current `rev` matches
    /// `expected_rev` before restoring (returning `BadRequest` with `REVISION_CONFLICT` on stale
    /// rev). Clones the proposal first and removes it from session state ONLY after restore
    /// succeeds.
    pub fn discard_shadow_proposal(
        &self,
        proposal_id: &str,
        expected_rev: Option<u64>,
    ) -> Result<Option<McpDocSyncEvent>, DesktopError> {
        let proposal = {
            let guard = self
                .session
                .lock()
                .map_err(|_| DesktopError::ToolError("Bridge session lock poisoned".to_string()))?;
            guard.shadow_proposals.get(proposal_id).cloned()
        };
        let Some(proposal) = proposal else {
            return Ok(None);
        };

        let base_doc =
            figsmith_core::io::decode_plain(proposal.base_doc_json.as_bytes()).map_err(|f| {
                DesktopError::ToolError(format!(
                    "Stored shadow proposal snapshot failed decode ({}): {}",
                    f.code.as_str(),
                    f.pointer
                ))
            })?;

        let mut sync_event: Option<McpDocSyncEvent> = None;
        {
            let mut h = self
                .mcp_server
                .harness
                .lock()
                .map_err(|_| DesktopError::ToolError("MCP harness lock poisoned".to_string()))?;
            let branch = h
                .docs
                .get_mut(proposal.document_id.as_str())
                .ok_or_else(|| {
                    DesktopError::BadRequest(format!(
                        "Document '{}' is no longer loaded in the live MCP harness",
                        proposal.document_id
                    ))
                })?;

            if let Some(exp_rev) = expected_rev {
                if u64::from(branch.rev) != exp_rev {
                    return Err(DesktopError::BadRequest(format!(
                        "REVISION_CONFLICT: cannot discard shadow proposal '{}' for '{}': expected rev {}, current rev is {}",
                        proposal.proposal_id, proposal.document_id, exp_rev, branch.rev
                    )));
                }
            } else if branch.rev < proposal.base_rev {
                return Err(DesktopError::BadRequest(format!(
                    "REVISION_CONFLICT: shadow proposal '{}' base_rev {} exceeds current rev {} of '{}'",
                    proposal.proposal_id, proposal.base_rev, branch.rev, proposal.document_id
                )));
            }

            if branch.doc != base_doc {
                let next_rev = branch.rev.saturating_add(1);
                let mut restored = Branch::open(base_doc).map_err(|f| {
                    DesktopError::ToolError(format!(
                        "Stored shadow proposal snapshot failed validation ({}): {}",
                        f.code.as_str(),
                        f.pointer
                    ))
                })?;
                restored.rev = next_rev;
                restored.file = branch.file.clone();
                restored.portable = branch.portable;
                *branch = restored;
                sync_event = Some(McpDocSyncEvent {
                    document_id: proposal.document_id.clone(),
                    rev: next_rev,
                    tool: "shadow_proposal_discard".to_string(),
                    created: false,
                    doc_json: proposal.base_doc_json,
                });
            }
        }

        // Remove proposal from session ONLY after restore succeeded.
        let doc_cb = {
            let mut guard = self
                .session
                .lock()
                .map_err(|_| DesktopError::ToolError("Bridge session lock poisoned".to_string()))?;
            let _ = guard.remove_shadow_proposal(proposal_id);
            guard.on_doc_sync.clone()
        };

        if let Some(ref ev) = sync_event {
            if let Some(cb) = doc_cb {
                cb(ev.clone());
            }
        }
        Ok(sync_event)
    }

    /// Create a cloneable in-process `LocalToolExecutor` bridging `local_agent::LocalToolAgentLoop`
    /// directly to this live MCP `Harness` with authoritative `(documentId, rev)` injection,
    /// R-18 privacy enforcement, Animate-mode scoping, and live Studio canvas sync callbacks.
    pub fn local_tool_executor(
        &self,
        pinned_document_id: Option<String>,
        animate_only: bool,
        min_privacy_tier: PrivacyTier,
    ) -> BridgeLocalToolExecutor {
        BridgeLocalToolExecutor {
            mcp_server: self.mcp_server.clone(),
            privacy_state: self.privacy_state.clone(),
            min_privacy_tier,
            session: Arc::clone(&self.session),
            pinned_document_id,
            animate_only,
            recent_icon_ids: Arc::new(Mutex::new(Vec::new())),
        }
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

/// Pure-Rust RFC 2104 HMAC-SHA256 reusing `sha2::Sha256` (zero extra dependencies).
pub fn hmac_sha256(key: &[u8], message: &[u8]) -> [u8; 32] {
    const BLOCK_SIZE: usize = 64;
    let mut key_block = [0u8; BLOCK_SIZE];
    if key.len() > BLOCK_SIZE {
        let hashed = Sha256::digest(key);
        key_block[..32].copy_from_slice(&hashed);
    } else {
        key_block[..key.len()].copy_from_slice(key);
    }
    let mut i_key_pad = [0x36u8; BLOCK_SIZE];
    let mut o_key_pad = [0x5cu8; BLOCK_SIZE];
    for i in 0..BLOCK_SIZE {
        i_key_pad[i] ^= key_block[i];
        o_key_pad[i] ^= key_block[i];
    }
    let mut inner = Sha256::new();
    inner.update(i_key_pad);
    inner.update(message);
    let inner_hash = inner.finalize();

    let mut outer = Sha256::new();
    outer.update(o_key_pad);
    outer.update(inner_hash);
    let outer_hash = outer.finalize();
    let mut out = [0u8; 32];
    out.copy_from_slice(&outer_hash);
    out
}

pub fn hmac_sha256_hex(key: &[u8], message: &[u8]) -> String {
    let mac = hmac_sha256(key, message);
    let mut out = String::with_capacity(64);
    for b in mac {
        use std::fmt::Write as _;
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

fn decode_hex_32(hex: &str) -> Option<[u8; 32]> {
    if hex.len() != 64 {
        return None;
    }
    let bytes = hex.as_bytes();
    let mut out = [0u8; 32];
    for i in 0..32 {
        let hi = (bytes[i * 2] as char).to_digit(16)? as u8;
        let lo = (bytes[i * 2 + 1] as char).to_digit(16)? as u8;
        out[i] = (hi << 4) | lo;
    }
    Some(out)
}

/// Deterministic RFC 8785 (JCS) canonical JSON serialization matching Pixelogy & FigSmith TS
/// byte-for-byte (UTF-16 code-unit sorted keys, `-0.0 -> 0`, integer-valued floats without `.0`).
pub fn rfc8785_canonical_json(value: &serde_json::Value) -> Result<String, String> {
    let mut out = String::new();
    write_rfc8785_value(value, &mut out)?;
    Ok(out)
}

fn write_rfc8785_value(value: &serde_json::Value, out: &mut String) -> Result<(), String> {
    match value {
        serde_json::Value::Null => out.push_str("null"),
        serde_json::Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        serde_json::Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                out.push_str(&i.to_string());
            } else if let Some(u) = n.as_u64() {
                out.push_str(&u.to_string());
            } else if let Some(f) = n.as_f64() {
                if !f.is_finite() {
                    return Err("RFC 8785 forbids non-finite numbers".to_string());
                }
                if f == 0.0 {
                    out.push('0');
                } else if f.fract() == 0.0
                    && (-9007199254740991.0..=9007199254740991.0).contains(&f)
                {
                    out.push_str(&(f as i64).to_string());
                } else {
                    out.push_str(&f.to_string());
                }
            } else {
                return Err("Unsupported JSON number".to_string());
            }
        }
        serde_json::Value::String(s) => {
            let escaped = serde_json::to_string(s).map_err(|e| e.to_string())?;
            out.push_str(&escaped);
        }
        serde_json::Value::Array(arr) => {
            out.push('[');
            for (idx, item) in arr.iter().enumerate() {
                if idx > 0 {
                    out.push(',');
                }
                write_rfc8785_value(item, out)?;
            }
            out.push(']');
        }
        serde_json::Value::Object(map) => {
            let mut keys: Vec<&String> = map.keys().collect();
            keys.sort_by(|a, b| a.encode_utf16().cmp(b.encode_utf16()));
            out.push('{');
            for (idx, k) in keys.iter().enumerate() {
                if idx > 0 {
                    out.push(',');
                }
                let escaped_key = serde_json::to_string(k).map_err(|e| e.to_string())?;
                out.push_str(&escaped_key);
                out.push(':');
                write_rfc8785_value(&map[*k], out)?;
            }
            out.push('}');
        }
    }
    Ok(())
}

fn now_unix_ms() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_millis() as i64)
        .unwrap_or(0)
}

/// Pure-Rust RFC 3339 timestamp parser (`YYYY-MM-DDTHH:MM:SS(.frac)(Z|+HH:MM|-HH:MM)` -> Unix ms).
fn parse_rfc3339_to_unix_ms(input: &str) -> Option<i64> {
    let bytes = input.as_bytes();
    if bytes.len() < 20 {
        return None;
    }
    if bytes[4] != b'-'
        || bytes[7] != b'-'
        || (bytes[10] != b'T' && bytes[10] != b't')
        || bytes[13] != b':'
        || bytes[16] != b':'
    {
        return None;
    }
    let year: i64 = input[0..4].parse().ok()?;
    let month: u32 = input[5..7].parse().ok()?;
    let day: u32 = input[8..10].parse().ok()?;
    let hour: i64 = input[11..13].parse().ok()?;
    let minute: i64 = input[14..16].parse().ok()?;
    let second: i64 = input[17..19].parse().ok()?;
    if !(1..=12).contains(&month)
        || !(1..=31).contains(&day)
        || !(0..=23).contains(&hour)
        || !(0..=59).contains(&minute)
        || !(0..=60).contains(&second)
    {
        return None;
    }

    let mut pos = 19usize;
    let mut millis: i64 = 0;
    if pos < bytes.len() && bytes[pos] == b'.' {
        pos += 1;
        let frac_start = pos;
        while pos < bytes.len() && bytes[pos].is_ascii_digit() {
            pos += 1;
        }
        let frac_len = pos - frac_start;
        if frac_len == 0 || frac_len > 9 {
            return None;
        }
        let frac = &input[frac_start..pos];
        let padded = format!("{frac:0<3}");
        millis = padded[0..3].parse().ok()?;
    }

    let tz = &input[pos..];
    let offset_secs: i64 = if tz == "Z" || tz == "z" {
        0
    } else if tz.len() == 6 && (tz.starts_with('+') || tz.starts_with('-')) && &tz[3..4] == ":" {
        let sign = if tz.starts_with('+') { 1 } else { -1 };
        let oh: i64 = tz[1..3].parse().ok()?;
        let om: i64 = tz[4..6].parse().ok()?;
        if oh > 23 || om > 59 {
            return None;
        }
        sign * (oh * 3600 + om * 60)
    } else {
        return None;
    };

    // Howard Hinnant's days-from-civil algorithm (UTC epoch 1970-01-01).
    let y = year - i64::from(month <= 2);
    let era = if y >= 0 { y } else { y - 399 } / 400;
    let yoe = (y - era * 400) as u64;
    let m = month as u64;
    let doy = (153 * (if m > 2 { m - 3 } else { m + 9 }) + 2) / 5 + (day as u64) - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    let days = era * 146_097 + (doe as i64) - 719_468;

    let total_secs = days * 86_400 + hour * 3_600 + minute * 60 + second - offset_secs;
    Some(total_secs * 1000 + millis)
}

fn is_valid_sha256_hex(s: &str) -> bool {
    s.len() == 64 && s.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

fn is_valid_osi_nonce(s: &str) -> bool {
    (16..=128).contains(&s.len())
        && s.bytes()
            .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
}

fn is_valid_study_path(s: &str) -> bool {
    if !s.ends_with(".pixelogy-study") || s.len() <= ".pixelogy-study".len() {
        return false;
    }
    if s.starts_with('/') || s.starts_with('\\') {
        return false;
    }
    if s.bytes().any(|b| b < 0x20 || b == 0x7f) {
        return false;
    }
    !s.split(['/', '\\']).any(|seg| seg == "..")
}

fn is_okabe_ito_hex(hex: &str) -> bool {
    matches!(
        hex.to_ascii_uppercase().as_str(),
        "#E69F00"
            | "#56B4E9"
            | "#009E73"
            | "#F0E442"
            | "#0072B2"
            | "#D55E00"
            | "#CC79A7"
            | "#000000"
            | "#FFFFFF"
    )
}

fn record_osi_live_nonce(
    session: &Arc<Mutex<BridgeSessionState>>,
    source_app: &str,
    nonce: &str,
    now_ms: i64,
) -> Result<(), (&'static str, String)> {
    let mut guard = session.lock().map_err(|_| {
        (
            "503 Service Unavailable",
            r#"{"error":{"code":"UNAVAILABLE","message":"Session lock poisoned"}}"#.to_string(),
        )
    })?;

    // Prune expired replay entries.
    guard.osi_live_replays.retain(|_, exp| *exp > now_ms);
    let key = format!("{source_app}:{nonce}");
    if guard
        .osi_live_replays
        .get(&key)
        .is_some_and(|exp| *exp > now_ms)
    {
        return Err((
            "409 Conflict",
            serde_json::json!({
                "error": {
                    "code": "OSI_REPLAY_DETECTED",
                    "message": format!("Replayed OSI nonce detected for sourceApp=\"{source_app}\"")
                }
            })
            .to_string(),
        ));
    }

    while guard.osi_live_replays.len() >= MAX_OSI_LIVE_REPLAYS {
        let Some(oldest) = guard.osi_live_replay_order.pop_front() else {
            break;
        };
        guard.osi_live_replays.remove(&oldest);
    }
    guard
        .osi_live_replays
        .insert(key.clone(), now_ms + DEFAULT_OSI_MAX_AGE_MS);
    guard.osi_live_replay_order.push_back(key);
    Ok(())
}

/// Verifies header-based `osi-live-v2` HMAC-SHA256 authentication on HTTP/WS upgrade requests
/// alongside standard Bearer auth (`X-OSI-Protocol`, `X-OSI-Source-App`, `X-OSI-Timestamp`,
/// `X-OSI-Nonce`, `X-OSI-Signature`).
fn verify_osi_live_v2_header_auth(
    method: &str,
    path: &str,
    headers: &[(String, String)],
    secret: &str,
    session: &Arc<Mutex<BridgeSessionState>>,
    now_ms: i64,
) -> Result<String, (&'static str, String)> {
    if secret.len() < MIN_OSI_HMAC_SECRET_BYTES {
        return Err((
            "500 Internal Server Error",
            r#"{"error":{"code":"OSI_WEAK_SECRET","message":"Server HMAC secret too short"}}"#
                .to_string(),
        ));
    }
    let proto = header_values(headers, "x-osi-protocol");
    let source = header_values(headers, "x-osi-source-app");
    let ts = header_values(headers, "x-osi-timestamp");
    let nonce = header_values(headers, "x-osi-nonce");
    let sig = header_values(headers, "x-osi-signature");
    if proto.len() != 1
        || proto[0] != OSI_LIVE_V2_PROTOCOL
        || source.len() != 1
        || ts.len() != 1
        || nonce.len() != 1
        || sig.len() != 1
    {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"UNAUTHORIZED","message":"Missing required osi-live-v2 HMAC headers"}}"#
                .to_string(),
        ));
    }
    let source_app = source[0].trim();
    if !OSI_LIVE_V2_APPS.contains(&source_app) || source_app == "figsmith" {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_APP_MISMATCH","message":"Invalid X-OSI-Source-App"}}"#
                .to_string(),
        ));
    }
    let nonce_str = nonce[0].trim();
    if !is_valid_osi_nonce(nonce_str) {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid X-OSI-Nonce"}}"#
                .to_string(),
        ));
    }
    let sent_ms = parse_rfc3339_to_unix_ms(ts[0].trim()).ok_or_else(|| {
        (
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid X-OSI-Timestamp"}}"#
                .to_string(),
        )
    })?;
    if now_ms - sent_ms > DEFAULT_OSI_MAX_AGE_MS {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_EXPIRED_ENVELOPE","message":"osi-live-v2 header timestamp expired"}}"#
                .to_string(),
        ));
    }
    if sent_ms - now_ms > DEFAULT_OSI_MAX_FUTURE_SKEW_MS {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_FUTURE_TIMESTAMP","message":"osi-live-v2 header timestamp in future"}}"#
                .to_string(),
        ));
    }

    let provided_mac = decode_hex_32(sig[0].trim()).ok_or_else(|| {
        (
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_INVALID_SIGNATURE","message":"Malformed X-OSI-Signature hex"}}"#
                .to_string(),
        )
    })?;
    let signing_input = format!(
        "{OSI_LIVE_V2_PROTOCOL}\n{method}\n{path}\n{source_app}\n{}\n{nonce_str}",
        ts[0].trim()
    );
    let expected_mac = hmac_sha256(secret.as_bytes(), signing_input.as_bytes());
    if !constant_time_eq(&expected_mac, &provided_mac) {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_INVALID_SIGNATURE","message":"HMAC-SHA256 header signature mismatch"}}"#
                .to_string(),
        ));
    }

    record_osi_live_nonce(session, source_app, nonce_str, now_ms)?;
    Ok(source_app.to_string())
}

/// Cryptographically verifies an `osi-live-v2` JSON envelope using RFC 8785 canonical JSON,
/// constant-time HMAC-SHA256 comparison, TTL/clock-skew checks, peer allowlist enforcement,
/// and replay-nonce recording (strictly after signature verification succeeds).
fn verify_osi_live_v2_envelope(
    raw_body: &[u8],
    secret: &[u8],
    session: &Arc<Mutex<BridgeSessionState>>,
    now_ms: i64,
) -> Result<serde_json::Value, (&'static str, String)> {
    if secret.len() < MIN_OSI_HMAC_SECRET_BYTES {
        return Err((
            "500 Internal Server Error",
            r#"{"error":{"code":"OSI_WEAK_SECRET","message":"HMAC secret must be at least 16 bytes"}}"#
                .to_string(),
        ));
    }
    let val: serde_json::Value = serde_json::from_slice(raw_body).map_err(|e| {
        (
            "400 Bad Request",
            serde_json::json!({ "error": { "code": "OSI_INVALID_ENVELOPE", "message": e.to_string() } })
                .to_string(),
        )
    })?;
    let obj = val.as_object().ok_or_else(|| {
        (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Envelope must be a JSON object"}}"#
                .to_string(),
        )
    })?;

    if obj.get("protocol").and_then(|v| v.as_str()) != Some(OSI_LIVE_V2_PROTOCOL) {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Envelope protocol must be osi-live-v2"}}"#
                .to_string(),
        ));
    }
    if obj.get("hmacAlg").and_then(|v| v.as_str()) != Some("HMAC-SHA256") {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Envelope hmacAlg must be HMAC-SHA256"}}"#
                .to_string(),
        ));
    }
    let envelope_id = obj
        .get("envelopeId")
        .and_then(|v| v.as_str())
        .filter(|s| !s.is_empty() && s.len() <= 128)
        .ok_or_else(|| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid envelopeId"}}"#
                    .to_string(),
            )
        })?;
    let source_app = obj
        .get("sourceApp")
        .and_then(|v| v.as_str())
        .filter(|s| OSI_LIVE_V2_APPS.contains(s))
        .ok_or_else(|| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_APP_MISMATCH","message":"sourceApp is not in osi-live-v2 allowlist"}}"#
                    .to_string(),
            )
        })?;
    let target_app = obj
        .get("targetApp")
        .and_then(|v| v.as_str())
        .filter(|s| OSI_LIVE_V2_APPS.contains(s))
        .ok_or_else(|| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_APP_MISMATCH","message":"targetApp is not in osi-live-v2 allowlist"}}"#
                    .to_string(),
            )
        })?;
    if source_app == target_app || target_app != "figsmith" {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_APP_MISMATCH","message":"Envelope must target figsmith from a distinct OSI peer"}}"#
                .to_string(),
        ));
    }
    let message_type = obj
        .get("messageType")
        .and_then(|v| v.as_str())
        .filter(|s| !s.is_empty())
        .ok_or_else(|| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing messageType"}}"#
                    .to_string(),
            )
        })?;
    let sent_at_iso = obj
        .get("sentAtIso")
        .and_then(|v| v.as_str())
        .ok_or_else(|| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing sentAtIso"}}"#
                    .to_string(),
            )
        })?;
    let sent_at_ms = parse_rfc3339_to_unix_ms(sent_at_iso).ok_or_else(|| {
        (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid RFC 3339 sentAtIso"}}"#
                .to_string(),
        )
    })?;
    if now_ms - sent_at_ms > DEFAULT_OSI_MAX_AGE_MS {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_EXPIRED_ENVELOPE","message":"osi-live-v2 envelope expired"}}"#
                .to_string(),
        ));
    }
    if sent_at_ms - now_ms > DEFAULT_OSI_MAX_FUTURE_SKEW_MS {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_FUTURE_TIMESTAMP","message":"osi-live-v2 envelope timestamp exceeds future skew"}}"#
                .to_string(),
        ));
    }
    let nonce = obj
        .get("nonce")
        .and_then(|v| v.as_str())
        .filter(|s| is_valid_osi_nonce(s))
        .ok_or_else(|| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid osi-live-v2 nonce"}}"#
                    .to_string(),
            )
        })?;
    let payload = obj.get("payload").ok_or_else(|| {
        (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing payload"}}"#.to_string(),
        )
    })?;
    if payload.get("kind").and_then(|v| v.as_str()) != Some(message_type) {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"messageType does not match payload.kind"}}"#
                .to_string(),
        ));
    }
    let provided_hex = obj
        .get("hmacSha256")
        .and_then(|v| v.as_str())
        .ok_or_else(|| {
            (
                "401 Unauthorized",
                r#"{"error":{"code":"OSI_INVALID_SIGNATURE","message":"Missing hmacSha256"}}"#
                    .to_string(),
            )
        })?;
    let provided_mac = decode_hex_32(provided_hex).ok_or_else(|| {
        (
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_INVALID_SIGNATURE","message":"Malformed hmacSha256"}}"#
                .to_string(),
        )
    })?;

    let mut unsigned = serde_json::Map::new();
    unsigned.insert(
        "protocol".to_string(),
        serde_json::Value::String(OSI_LIVE_V2_PROTOCOL.to_string()),
    );
    unsigned.insert(
        "envelopeId".to_string(),
        serde_json::Value::String(envelope_id.to_string()),
    );
    unsigned.insert(
        "sourceApp".to_string(),
        serde_json::Value::String(source_app.to_string()),
    );
    unsigned.insert(
        "targetApp".to_string(),
        serde_json::Value::String(target_app.to_string()),
    );
    unsigned.insert(
        "messageType".to_string(),
        serde_json::Value::String(message_type.to_string()),
    );
    unsigned.insert(
        "sentAtIso".to_string(),
        serde_json::Value::String(sent_at_iso.to_string()),
    );
    unsigned.insert(
        "nonce".to_string(),
        serde_json::Value::String(nonce.to_string()),
    );
    if let Some(seq) = obj.get("seq") {
        if seq.as_u64().is_none() {
            return Err((
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"seq must be a non-negative integer"}}"#
                    .to_string(),
            ));
        }
        unsigned.insert("seq".to_string(), seq.clone());
    }
    unsigned.insert("payload".to_string(), payload.clone());

    let canonical = rfc8785_canonical_json(&serde_json::Value::Object(unsigned)).map_err(|e| {
        (
            "422 Unprocessable Entity",
            serde_json::json!({ "error": { "code": "OSI_INVALID_ENVELOPE", "message": e } })
                .to_string(),
        )
    })?;
    let signing_input = format!("{OSI_LIVE_V2_PROTOCOL}\n{canonical}");
    let expected_mac = hmac_sha256(secret, signing_input.as_bytes());
    if !constant_time_eq(&expected_mac, &provided_mac) {
        return Err((
            "401 Unauthorized",
            r#"{"error":{"code":"OSI_INVALID_SIGNATURE","message":"HMAC-SHA256 verification failed"}}"#
                .to_string(),
        ));
    }

    // Record nonce strictly after cryptographic verification succeeds.
    record_osi_live_nonce(session, source_app, nonce, now_ms)?;
    Ok(val)
}

fn verify_osi_receipt_json(
    receipt_json: &str,
    expected_source_sha: &str,
    expected_quant_sha: &str,
    expected_recipe_sha: Option<&str>,
) -> Result<String, (&'static str, String)> {
    let parsed: serde_json::Value = serde_json::from_str(receipt_json).map_err(|_| {
        (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"verifiedReceiptJson is not valid JSON"}}"#
                .to_string(),
        )
    })?;
    let Some(obj) = parsed.as_object() else {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"verifiedReceiptJson must be a JSON object"}}"#
                .to_string(),
        ));
    };
    if obj.get("sourceSha256").and_then(|v| v.as_str()) != Some(expected_source_sha) {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"Receipt sourceSha256 mismatch"}}"#
                .to_string(),
        ));
    }
    if obj.get("quantDagSha256").and_then(|v| v.as_str()) != Some(expected_quant_sha) {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"Receipt quantDagSha256 mismatch"}}"#
                .to_string(),
        ));
    }
    if let Some(exp_recipe) = expected_recipe_sha {
        if let Some(rec_recipe) = obj.get("recipeSha256").and_then(|v| v.as_str()) {
            if rec_recipe != exp_recipe {
                return Err((
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"Receipt recipeSha256 mismatch"}}"#
                        .to_string(),
                ));
            }
        }
    }
    let canonical = rfc8785_canonical_json(&parsed).map_err(|e| {
        (
            "422 Unprocessable Entity",
            serde_json::json!({ "error": { "code": "OSI_RECEIPT_MISMATCH", "message": e } })
                .to_string(),
        )
    })?;
    Ok(sha256_hex(canonical.as_bytes()))
}

fn validate_osi_display_lut_spec(spec: &serde_json::Value) -> Result<bool, (&'static str, String)> {
    let Some(obj) = spec.as_object() else {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"displayLutSpec must be an object"}}"#
                .to_string(),
        ));
    };
    let Some(channels) = obj.get("channels").and_then(|v| v.as_array()) else {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"displayLutSpec.channels must be an array"}}"#
                .to_string(),
        ));
    };
    if channels.is_empty() {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"displayLutSpec.channels cannot be empty"}}"#
                .to_string(),
        ));
    }
    let mut all_okabe_ito = true;
    for ch in channels {
        let visible = ch.get("visible").and_then(|v| v.as_bool()).unwrap_or(true);
        let Some(hex) = ch.get("colorHex").and_then(|v| v.as_str()) else {
            return Err((
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Channel colorHex missing"}}"#
                    .to_string(),
            ));
        };
        if visible && !is_okabe_ito_hex(hex) {
            all_okabe_ito = false;
        }
    }
    let declared = obj
        .get("okabeItoCompliant")
        .and_then(|v| v.as_bool())
        .unwrap_or(all_okabe_ito);
    if declared && !all_okabe_ito {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"displayLutSpec claims okabeItoCompliant=true with non-Okabe-Ito colors"}}"#
                .to_string(),
        ));
    }
    Ok(declared)
}

fn validate_osi_image_payload(img: &serde_json::Value) -> Result<String, (&'static str, String)> {
    let Some(obj) = img.as_object() else {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"imagePayload must be an object"}}"#
                .to_string(),
        ));
    };
    let Some(expected_sha) = obj
        .get("sha256")
        .and_then(|v| v.as_str())
        .filter(|s| is_valid_sha256_hex(s))
    else {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid imagePayload.sha256"}}"#
                .to_string(),
        ));
    };
    let Some(b64) = obj.get("dataBase64").and_then(|v| v.as_str()) else {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing imagePayload.dataBase64"}}"#
                .to_string(),
        ));
    };
    let decoded = base64::engine::general_purpose::STANDARD
        .decode(b64)
        .map_err(|_| {
            (
                "422 Unprocessable Entity",
                r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid base64 in imagePayload.dataBase64"}}"#
                    .to_string(),
            )
        })?;
    if decoded.len() > MAX_DECODED_MEDIA_BYTES {
        return Err((
            "413 Payload Too Large",
            r#"{"error":{"code":"LIMIT","message":"imagePayload exceeds 32 MiB cap"}}"#.to_string(),
        ));
    }
    let computed = sha256_hex(&decoded);
    if computed != expected_sha {
        return Err((
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_IMAGE_MISMATCH","message":"imagePayload SHA-256 digest mismatch"}}"#
                .to_string(),
        ));
    }
    Ok(computed)
}

fn process_osi_live_v2_envelope(
    raw_body: &[u8],
    secret: &str,
    session: &Arc<Mutex<BridgeSessionState>>,
) -> (&'static str, String) {
    let env = match verify_osi_live_v2_envelope(raw_body, secret.as_bytes(), session, now_unix_ms())
    {
        Ok(v) => v,
        Err(err) => return err,
    };
    let envelope_id = env
        .get("envelopeId")
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();
    let payload = &env["payload"];
    let kind = payload.get("kind").and_then(|v| v.as_str()).unwrap_or("");

    match kind {
        "figsmith.linked_panel.v2" => {
            let Some(figure_id) = payload
                .get("figureId")
                .and_then(|v| v.as_str())
                .filter(|s| !s.is_empty())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing figureId"}}"#
                        .to_string(),
                );
            };
            let Some(panel_id) = payload
                .get("panelId")
                .and_then(|v| v.as_str())
                .filter(|s| !s.is_empty())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing panelId"}}"#
                        .to_string(),
                );
            };
            let Some(study_path) = payload
                .get("studyPath")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_study_path(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid or unsafe .pixelogy-study studyPath"}}"#
                        .to_string(),
                );
            };
            let Some(source_sha) = payload
                .get("sourceSha256")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_sha256_hex(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid sourceSha256"}}"#
                        .to_string(),
                );
            };
            let Some(quant_sha) = payload
                .get("quantDagSha256")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_sha256_hex(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid quantDagSha256"}}"#
                        .to_string(),
                );
            };
            let Some(recipe_sha) = payload
                .get("recipeSha256")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_sha256_hex(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid recipeSha256"}}"#
                        .to_string(),
                );
            };
            let Some(receipt_json) = payload.get("verifiedReceiptJson").and_then(|v| v.as_str())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"Missing verifiedReceiptJson"}}"#
                        .to_string(),
                );
            };
            let receipt_sha = match verify_osi_receipt_json(
                receipt_json,
                source_sha,
                quant_sha,
                Some(recipe_sha),
            ) {
                Ok(h) => h,
                Err(err) => return err,
            };
            let okabe_ito_compliant = match payload
                .get("displayLutSpec")
                .ok_or_else(|| {
                    (
                        "422 Unprocessable Entity",
                        r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing displayLutSpec"}}"#
                            .to_string(),
                    )
                })
                .and_then(validate_osi_display_lut_spec)
            {
                Ok(c) => c,
                Err(err) => return err,
            };
            if let Some(img) = payload.get("imagePayload") {
                if let Err(err) = validate_osi_image_payload(img) {
                    return err;
                }
            }

            let revision = payload
                .get("revision")
                .and_then(|v| v.as_u64())
                .unwrap_or(1);
            let key = format!("{figure_id}::{panel_id}");
            if let Ok(mut guard) = session.lock() {
                guard.osi_linked_panels.insert(key, payload.clone());
            }
            (
                "200 OK",
                serde_json::json!({
                    "protocol": OSI_LIVE_V2_PROTOCOL,
                    "envelopeId": envelope_id,
                    "status": "bound",
                    "figureId": figure_id,
                    "panelId": panel_id,
                    "studyPath": study_path,
                    "revision": revision,
                    "recipeSha256": recipe_sha,
                    "quantDagSha256": quant_sha,
                    "okabeItoCompliant": okabe_ito_compliant,
                    "receiptSha256": receipt_sha
                })
                .to_string(),
            )
        }
        "figsmith.panel_refresh.v2" => {
            let Some(figure_id) = payload
                .get("figureId")
                .and_then(|v| v.as_str())
                .filter(|s| !s.is_empty())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing figureId"}}"#
                        .to_string(),
                );
            };
            let Some(panel_id) = payload
                .get("panelId")
                .and_then(|v| v.as_str())
                .filter(|s| !s.is_empty())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing panelId"}}"#
                        .to_string(),
                );
            };
            let Some(trigger) = payload.get("trigger").and_then(|v| v.as_str()) else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing trigger"}}"#
                        .to_string(),
                );
            };
            if !matches!(
                trigger,
                "lut_updated"
                    | "okabe_ito_palette_updated"
                    | "replicates_updated"
                    | "scale_bar_updated"
                    | "recipe_updated"
            ) {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Unsupported refresh trigger"}}"#
                        .to_string(),
                );
            }
            let Some(next_rev) = payload
                .get("revision")
                .and_then(|v| v.as_u64())
                .filter(|r| *r >= 1)
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid refresh revision"}}"#
                        .to_string(),
                );
            };
            let Some(prev_recipe) = payload
                .get("previousRecipeSha256")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_sha256_hex(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid previousRecipeSha256"}}"#
                        .to_string(),
                );
            };
            let Some(next_recipe) = payload
                .get("updatedRecipeSha256")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_sha256_hex(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid updatedRecipeSha256"}}"#
                        .to_string(),
                );
            };
            let Some(next_quant) = payload
                .get("quantDagSha256")
                .and_then(|v| v.as_str())
                .filter(|s| is_valid_sha256_hex(s))
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Invalid quantDagSha256"}}"#
                        .to_string(),
                );
            };
            let Some(declared_unchanged) =
                payload.get("quantDagUnchanged").and_then(|v| v.as_bool())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Missing quantDagUnchanged"}}"#
                        .to_string(),
                );
            };
            let Some(receipt_json) = payload.get("verifiedReceiptJson").and_then(|v| v.as_str())
            else {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"Missing verifiedReceiptJson"}}"#
                        .to_string(),
                );
            };

            let key = format!("{figure_id}::{panel_id}");
            let existing = match session
                .lock()
                .ok()
                .and_then(|g| g.osi_linked_panels.get(&key).cloned())
            {
                Some(p) => p,
                None => {
                    return (
                        "404 Not Found",
                        r#"{"error":{"code":"NOT_FOUND","message":"Panel is not bound in osi-live-v2 registry"}}"#
                            .to_string(),
                    );
                }
            };
            let cur_rev = existing
                .get("revision")
                .and_then(|v| v.as_u64())
                .unwrap_or(0);
            if next_rev <= cur_rev {
                return (
                    "409 Conflict",
                    r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Stale panel refresh revision"}}"#
                        .to_string(),
                );
            }
            let cur_recipe = existing
                .get("recipeSha256")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if prev_recipe != cur_recipe {
                return (
                    "409 Conflict",
                    r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"previousRecipeSha256 does not match bound panel recipe"}}"#
                        .to_string(),
                );
            }
            let cur_source = existing
                .get("sourceSha256")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            let cur_quant = existing
                .get("quantDagSha256")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            let actual_unchanged = next_quant == cur_quant;
            if declared_unchanged != actual_unchanged {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"quantDagUnchanged flag contradicts quantDagSha256"}}"#
                        .to_string(),
                );
            }
            if matches!(trigger, "lut_updated" | "okabe_ito_palette_updated") && !actual_unchanged {
                return (
                    "422 Unprocessable Entity",
                    r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"Display != Quantification violation: display trigger mutated quantDagSha256"}}"#
                        .to_string(),
                );
            }
            let receipt_sha = match verify_osi_receipt_json(
                receipt_json,
                cur_source,
                next_quant,
                Some(next_recipe),
            ) {
                Ok(h) => h,
                Err(err) => return err,
            };
            let mut okabe_ito_compliant = existing
                .pointer("/displayLutSpec/okabeItoCompliant")
                .and_then(|v| v.as_bool())
                .unwrap_or(false);
            if let Some(lut) = payload.get("displayLutSpec") {
                match validate_osi_display_lut_spec(lut) {
                    Ok(c) => {
                        if trigger == "okabe_ito_palette_updated" && !c {
                            return (
                                "422 Unprocessable Entity",
                                r#"{"error":{"code":"OSI_RECEIPT_MISMATCH","message":"okabe_ito_palette_updated requires Okabe-Ito compliance"}}"#
                                    .to_string(),
                            );
                        }
                        okabe_ito_compliant = c;
                    }
                    Err(err) => return err,
                }
            }
            let image_updated = if let Some(img) = payload.get("imagePayload") {
                if let Err(err) = validate_osi_image_payload(img) {
                    return err;
                }
                true
            } else {
                false
            };

            let mut updated = existing;
            if let Some(obj) = updated.as_object_mut() {
                obj.insert(
                    "recipeSha256".to_string(),
                    serde_json::Value::String(next_recipe.to_string()),
                );
                obj.insert(
                    "quantDagSha256".to_string(),
                    serde_json::Value::String(next_quant.to_string()),
                );
                obj.insert(
                    "verifiedReceiptJson".to_string(),
                    serde_json::Value::String(receipt_json.to_string()),
                );
                obj.insert("revision".to_string(), serde_json::json!(next_rev));
                if let Some(lut) = payload.get("displayLutSpec") {
                    obj.insert("displayLutSpec".to_string(), lut.clone());
                }
                if let Some(sb) = payload.get("scaleBarSpec") {
                    obj.insert("scaleBarSpec".to_string(), sb.clone());
                }
                if let Some(rc) = payload.get("replicateCount") {
                    obj.insert("replicateCount".to_string(), rc.clone());
                }
                if let Some(img) = payload.get("imagePayload") {
                    obj.insert("imagePayload".to_string(), img.clone());
                }
            }
            if let Ok(mut guard) = session.lock() {
                guard.osi_linked_panels.insert(key, updated);
            }
            (
                "200 OK",
                serde_json::json!({
                    "protocol": OSI_LIVE_V2_PROTOCOL,
                    "envelopeId": envelope_id,
                    "status": "refreshed",
                    "figureId": figure_id,
                    "panelId": panel_id,
                    "trigger": trigger,
                    "revision": next_rev,
                    "recipeSha256": next_recipe,
                    "quantDagSha256": next_quant,
                    "quantDagUnchanged": actual_unchanged,
                    "okabeItoCompliant": okabe_ito_compliant,
                    "imageUpdated": image_updated,
                    "scaleBarUpdated": payload.get("scaleBarSpec").is_some(),
                    "receiptSha256": receipt_sha
                })
                .to_string(),
            )
        }
        _ => (
            "422 Unprocessable Entity",
            r#"{"error":{"code":"OSI_INVALID_ENVELOPE","message":"Unsupported osi-live-v2 payload kind for FigSmith"}}"#
                .to_string(),
        ),
    }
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

/// Branchless constant-time byte slice comparison (prevents Bearer token length/timing side channels).
pub fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    biosuite_push::constant_time_eq(a, b)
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
/// Accepts ONLY a single `Host` equal to `127.0.0.1:<port>`, `localhost:<port>`, or `[::1]:<port>`
/// with zero control characters, CRLF, or interior whitespace.
pub fn validate_loopback_host(host_headers: &[&str], bound_port: u16) -> bool {
    biosuite_push::validate_loopback_host(host_headers, bound_port)
}

/// Strict pre-auth `Origin` header validator (`SCENE_SCHEMA_V1.md §6`, `Ruling R-06`).
/// Absent `Origin` is allowed (native CLI / desktop clients); present `Origin` must be unique
/// and match an exact allowlisted desktop or loopback origin (rejects `null`, duplicate, port `0`,
/// leading-zero ports, CRLF/control chars, userinfo, path/query/fragment, or lookalike domains).
pub fn validate_loopback_origin(origin_headers: &[&str]) -> bool {
    biosuite_push::validate_loopback_origin(origin_headers)
}

/// Validate a peer discovery URL (`ws://127.0.0.1:<expected_port>/...` or `http://...`).
/// Rejects non-loopback hosts, privileged/wrong ports, control characters/whitespace, userinfo,
/// query, fragment, backslashes, and DNS names (`R13 MAJOR-6`).
pub fn validate_peer_loopback_url(url: &str, expected_port: u16) -> bool {
    if expected_port < 1024
        || url.is_empty()
        || url.len() > 256
        || url
            .bytes()
            .any(|b| b <= 0x20 || b == 0x7F || matches!(b, b'@' | b'?' | b'#' | b'\\'))
    {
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

/// Discover and validate a BioSuite sibling peer runtime file (`pstash`, `flowcyto`, `sigcurve`,
/// `pixelogy`), enforcing parent-directory ownership/non-symlink, `O_NOFOLLOW | O_NONBLOCK`
/// regular-file open, owner-only `0600` mode bits, 64 KiB file size cap, live PID check
/// (treating `EPERM` as alive), strict duplicate-key-free JSON parsing, and literal loopback URL
/// validation (`R13 MAJOR-6`).
pub fn discover_biosuite_peer_at(
    app: &str,
    expected_port: u16,
    runtime_file: &Path,
) -> Option<VerifiedBioSuitePeer> {
    if expected_port < 1024 {
        return None;
    }
    let parent = runtime_file.parent()?;
    verify_owner_and_not_symlink(parent).ok()?;
    if !fs::symlink_metadata(parent).ok()?.is_dir() {
        return None;
    }

    let file =
        figsmith_cli::workspace::Workspace::open_regular_no_follow(runtime_file, "/descriptor")
            .ok()?;
    let md = file.metadata().ok()?;
    if !md.is_file() || md.len() > MAX_PEER_RUNTIME_BYTES {
        return None;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let current_uid = current_unix_uid()?;
        if md.uid() != current_uid || (md.mode() & 0o177) != 0 {
            return None;
        }
    }

    let mut bytes = Vec::with_capacity(md.len().min(MAX_PEER_RUNTIME_BYTES) as usize);
    file.take(MAX_PEER_RUNTIME_BYTES + 1)
        .read_to_end(&mut bytes)
        .ok()?;
    if bytes.len() as u64 > MAX_PEER_RUNTIME_BYTES {
        return None;
    }

    let val: serde_json::Value = figsmith_core::canon::parse_strict(&bytes).ok()?;
    let pid_u64 = val.get("pid")?.as_u64()?;
    let pid = u32::try_from(pid_u64).ok()?;
    if pid == 0 || !figsmith_cli::biosuite_client::is_pid_alive(pid) {
        return None;
    }
    if let Some(port_val) = val.get("port") {
        let port = u16::try_from(port_val.as_u64()?).ok()?;
        if port != expected_port {
            return None;
        }
    }
    let ws_url = val
        .get("wsUrl")
        .and_then(|v| v.as_str())
        .map(str::to_string)
        .or_else(|| {
            let p = u16::try_from(val.get("port")?.as_u64()?).ok()?;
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

    let mut protocols: Vec<String> = SUPPORTED_BIOSUITE_PROTOCOLS
        .iter()
        .map(|s| (*s).to_string())
        .collect();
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
        privacy_state.clone(),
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
        privacy_state,
        mcp_server,
    })
}

/// Direct in-process `LocalToolExecutor` bridging `local_agent::LocalToolAgentLoop` to FigSmith's
/// live MCP `Harness`, supplying authoritative `(documentId, rev)` before every tool call and
/// forwarding real-time `McpDocSyncEvent` / `McpToolActivityEvent` updates to the Studio UI.
#[derive(Clone)]
pub struct BridgeLocalToolExecutor {
    mcp_server: FigSmithMcpServer,
    privacy_state: PrivacyState,
    min_privacy_tier: PrivacyTier,
    session: Arc<Mutex<BridgeSessionState>>,
    pinned_document_id: Option<String>,
    animate_only: bool,
    recent_icon_ids: Arc<Mutex<Vec<String>>>,
}

impl LocalToolExecutor for BridgeLocalToolExecutor {
    fn current_context(&self) -> LocalDocumentContext {
        let mut known_icon_ids: Vec<String> = self
            .recent_icon_ids
            .lock()
            .map(|g| g.clone())
            .unwrap_or_default();

        let Ok(h) = self.mcp_server.harness.lock() else {
            return LocalDocumentContext {
                document_id: String::new(),
                rev: 0,
                default_layer_id: None,
                known_node_ids: Vec::new(),
                known_icon_ids,
            };
        };

        // When pinned to a specific documentId, NEVER fall back to `h.current` or another open
        // tab if the pinned document is absent (prevents silent cross-tab mutation in Build mode).
        let branch = match self.pinned_document_id.as_deref() {
            Some(pinned_id) => h.docs.get(pinned_id),
            None => h
                .current
                .as_ref()
                .and_then(|id| h.docs.get(id))
                .or_else(|| h.docs.values().next()),
        };

        // Supplement recent icon search hits with catalog IDs (capped at 256) for did_you_mean.
        if known_icon_ids.len() < 256 {
            'packs: for pack in &h.catalog.packs {
                for icon_id in pack.icons.keys() {
                    let s = icon_id.as_str();
                    if !known_icon_ids.iter().any(|existing| existing == s) {
                        known_icon_ids.push(s.to_string());
                        if known_icon_ids.len() >= 256 {
                            break 'packs;
                        }
                    }
                }
            }
        }

        if let Some(b) = branch {
            LocalDocumentContext {
                document_id: b.doc.document_id.as_str().to_string(),
                rev: b.rev,
                default_layer_id: b
                    .doc
                    .layers
                    .first()
                    .map(|l| l.id.as_str().to_string())
                    .or_else(|| Some("main".to_string())),
                known_node_ids: b
                    .doc
                    .nodes
                    .keys()
                    .map(|k| k.as_str().to_string())
                    .collect(),
                known_icon_ids,
            }
        } else {
            LocalDocumentContext {
                document_id: String::new(),
                rev: 0,
                default_layer_id: None,
                known_node_ids: Vec::new(),
                known_icon_ids,
            }
        }
    }

    fn execute_tool(
        &self,
        tool_name: &str,
        canonical_args: serde_json::Value,
    ) -> LocalToolExecutionResult {
        let arg_doc_id = canonical_args
            .get("documentId")
            .and_then(serde_json::Value::as_str)
            .map(str::to_string);

        // 1. Server-side Animate-mode allowlist, Build-mode high-impact tool block, `outFile`
        //    rejection, and document pin guard (`SEC-01`, `C1`, `P1-6`, `R13 MAJOR-2`).
        if self.animate_only && !crate::copilot::ANIMATE_MODE_MCP_TOOLS.contains(&tool_name) {
            let msg = format!("Tool '{tool_name}' is not permitted in Animate mode");
            return LocalToolExecutionResult {
                ok: false,
                output: serde_json::json!({
                    "ok": false,
                    "code": "FORBIDDEN",
                    "error": msg
                }),
                error_message: Some(msg),
                new_rev: None,
            };
        }
        if !self.animate_only && crate::copilot::BUILD_MODE_DISALLOWED_MCP_TOOLS.contains(&tool_name)
        {
            let msg = format!("Tool '{tool_name}' is not permitted for local agent tool loops");
            return LocalToolExecutionResult {
                ok: false,
                output: serde_json::json!({
                    "ok": false,
                    "code": "FORBIDDEN",
                    "error": msg
                }),
                error_message: Some(msg),
                new_rev: None,
            };
        }
        if tool_name == "preflight_report"
            && canonical_args
                .get("outFile")
                .is_some_and(|v| !v.is_null())
        {
            let msg = "preflight_report.outFile is blocked in local agent runs".to_string();
            return LocalToolExecutionResult {
                ok: false,
                output: serde_json::json!({
                    "ok": false,
                    "code": "FORBIDDEN",
                    "error": msg
                }),
                error_message: Some(msg),
                new_rev: None,
            };
        }
        if let (Some(pin), Some(arg_doc)) =
            (self.pinned_document_id.as_deref(), arg_doc_id.as_deref())
        {
            if arg_doc != pin {
                let msg = format!(
                    "Local agent is pinned to documentId '{pin}'; refusing cross-document access to '{arg_doc}'"
                );
                return LocalToolExecutionResult {
                    ok: false,
                    output: serde_json::json!({
                        "ok": false,
                        "code": "FORBIDDEN",
                        "error": msg
                    }),
                    error_message: Some(msg),
                    new_rev: None,
                };
            }
        }

        let is_preview_call = matches!(tool_name, "render_preview_png" | "simulate_cvd_preview");
        let server_tier = self
            .privacy_state
            .get()
            .unwrap_or(PrivacyTier::MetricsOnlyRedaction);
        let tier = PrivacyTier::strictest(server_tier, self.min_privacy_tier);

        // 2. Pre-dispatch R-18 preview sensitivity barrier.
        if is_preview_call {
            let ui_sens = self
                .session
                .lock()
                .map(|g| g.document_sensitivity)
                .unwrap_or(DocumentSensitivity {
                    has_unknown_media: true,
                    ..Default::default()
                });
            let sensitivity =
                derive_server_doc_sensitivity(&self.mcp_server, arg_doc_id.as_deref(), ui_sens);
            if let Err(err) =
                enforce_preview_privacy(tier, Some(self.min_privacy_tier), sensitivity, false)
            {
                if let Some(cb) = self
                    .session
                    .lock()
                    .ok()
                    .and_then(|g| g.on_tool_activity.clone())
                {
                    cb(McpToolActivityEvent {
                        tool: tool_name.to_string(),
                        ok: false,
                        document_id: arg_doc_id,
                        rev: None,
                    });
                }
                let msg = err.to_string();
                return LocalToolExecutionResult {
                    ok: false,
                    output: serde_json::json!({
                        "ok": false,
                        "code": err.code(),
                        "error": msg
                    }),
                    error_message: Some(msg),
                    new_rev: None,
                };
            }
        }

        // 3. Dispatch directly through the live MCP `Harness`, capturing changed docs atomically.
        let (ok, output, error_message, new_rev, resp_doc_id, changed_events) = {
            let Ok(mut h) = self.mcp_server.harness.lock() else {
                let msg = "MCP harness lock poisoned".to_string();
                return LocalToolExecutionResult {
                    ok: false,
                    output: serde_json::json!({ "ok": false, "error": msg }),
                    error_message: Some(msg),
                    new_rev: None,
                };
            };
            h.policy = privacy_tier_to_policy(tier);
            let before_revs: HashMap<String, u32> = h
                .docs
                .iter()
                .map(|(k, b)| (k.as_str().to_string(), b.rev))
                .collect();

            match h.call(tool_name, &canonical_args) {
                Ok(Ok(tool_ok)) => {
                    let rev = tool_ok
                        .json
                        .get("rev")
                        .and_then(serde_json::Value::as_u64)
                        .map(|r| r as u32);
                    let doc_id = tool_ok
                        .json
                        .get("documentId")
                        .and_then(serde_json::Value::as_str)
                        .map(str::to_string)
                        .or_else(|| arg_doc_id.clone());

                    let mut evs = Vec::new();
                    for (did, branch) in &h.docs {
                        let key = did.as_str();
                        let prev = before_revs.get(key).copied();
                        if prev.is_none() || prev != Some(branch.rev) {
                            if let Ok(bytes) = figsmith_core::io::encode_plain(&branch.doc) {
                                if let Ok(doc_json) = String::from_utf8(bytes) {
                                    evs.push(McpDocSyncEvent {
                                        document_id: key.to_string(),
                                        rev: branch.rev,
                                        tool: tool_name.to_string(),
                                        created: prev.is_none(),
                                        doc_json,
                                    });
                                }
                            }
                        }
                    }

                    (true, tool_ok.json, None, rev, doc_id, evs)
                }
                Ok(Err(tool_err)) => {
                    let msg = format!(
                        "{}: {}",
                        tool_err.failure.code.as_str(),
                        tool_err.failure.pointer
                    );
                    (
                        false,
                        tool_err.to_json(),
                        Some(msg),
                        None,
                        arg_doc_id.clone(),
                        Vec::new(),
                    )
                }
                Err(_) => {
                    let msg = format!("Unknown MCP tool '{tool_name}'");
                    (
                        false,
                        serde_json::json!({ "ok": false, "code": "UNKNOWN_TOOL", "error": msg }),
                        Some(msg),
                        None,
                        arg_doc_id.clone(),
                        Vec::new(),
                    )
                }
            }
        };

        // 4. Post-dispatch R-18 preview sensitivity barrier (prevents mid-call tier tightening race).
        if is_preview_call && ok {
            let post_server_tier = self
                .privacy_state
                .get()
                .unwrap_or(PrivacyTier::MetricsOnlyRedaction);
            let post_tier = PrivacyTier::strictest(post_server_tier, self.min_privacy_tier);
            let ui_sens = self
                .session
                .lock()
                .map(|g| g.document_sensitivity)
                .unwrap_or(DocumentSensitivity {
                    has_unknown_media: true,
                    ..Default::default()
                });
            let sensitivity = derive_server_doc_sensitivity(
                &self.mcp_server,
                resp_doc_id.as_deref(),
                ui_sens,
            );
            if let Err(err) =
                enforce_preview_privacy(post_tier, Some(self.min_privacy_tier), sensitivity, false)
            {
                let msg = err.to_string();
                return LocalToolExecutionResult {
                    ok: false,
                    output: serde_json::json!({
                        "ok": false,
                        "code": err.code(),
                        "error": msg
                    }),
                    error_message: Some(msg),
                    new_rev: None,
                };
            }
        }

        // 5. Harvest discovered icon IDs from `search_icons` to sharpen `did_you_mean` hints.
        if ok && tool_name == "search_icons" {
            if let Some(items) = output
                .pointer("/data/items")
                .and_then(serde_json::Value::as_array)
            {
                if let Ok(mut guard) = self.recent_icon_ids.lock() {
                    for item in items {
                        if let Some(icon_id) =
                            item.get("id").and_then(serde_json::Value::as_str)
                        {
                            if !guard.iter().any(|existing| existing == icon_id) {
                                guard.push(icon_id.to_string());
                            }
                        }
                    }
                    if guard.len() > 64 {
                        let excess = guard.len() - 64;
                        guard.drain(..excess);
                    }
                }
            }
        }

        // 6. Emit live activity + doc-sync callbacks to update Studio canvas immediately,
        //    EXCEPT suppress premature live `figsmith:mcp-doc-sync` commits for any document
        //    isolated under an active `ShadowProposalBranch` (`R13 FATAL-4`).
        let (doc_cb, act_cb, shadowed_docs): (
            Option<McpDocSyncCallback>,
            Option<McpToolActivityCallback>,
            HashSet<String>,
        ) = self
            .session
            .lock()
            .map(|g| {
                let shadowed = g
                    .shadow_proposals
                    .values()
                    .map(|p| p.document_id.clone())
                    .collect();
                (g.on_doc_sync.clone(), g.on_tool_activity.clone(), shadowed)
            })
            .unwrap_or((None, None, HashSet::new()));
        if let Some(cb) = act_cb {
            cb(McpToolActivityEvent {
                tool: tool_name.to_string(),
                ok,
                document_id: resp_doc_id,
                rev: new_rev,
            });
        }
        if ok {
            if let Some(cb) = doc_cb {
                for ev in changed_events {
                    if !shadowed_docs.contains(&ev.document_id) {
                        cb(ev);
                    }
                }
            }
        }

        LocalToolExecutionResult {
            ok,
            output,
            error_message,
            new_rev,
        }
    }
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

    let head = std::str::from_utf8(&raw[..header_end - 4]).map_err(|_| 400u16)?;
    let mut lines = head.split("\r\n");
    let req_line = lines.next().unwrap_or("");
    // Reject bare `\r`, bare `\n`, `\0`, or control characters anywhere in request line!
    if req_line
        .bytes()
        .any(|b| b < 0x20 || b == 0x7F || b == b'\r' || b == b'\n')
    {
        return Err(400);
    }
    let mut parts = req_line.split(' ');
    let method = parts.next().unwrap_or("").to_string();
    let raw_target = parts.next().unwrap_or("");
    let http_ver = parts.next().unwrap_or("");
    let path = raw_target.split('?').next().unwrap_or("").to_string();
    if method.is_empty()
        || path.is_empty()
        || !path.starts_with('/')
        || !matches!(http_ver, "HTTP/1.1" | "HTTP/1.0")
        || parts.next().is_some()
    {
        return Err(400);
    }

    let mut headers = Vec::new();
    for line in lines {
        if line.is_empty() {
            continue;
        }
        // Reject bare `\r`, bare `\n`, `\0`, or control characters (except HTAB `0x09`) in header lines!
        if line
            .bytes()
            .any(|b| (b < 0x20 && b != b'\t') || b == 0x7F || b == b'\r' || b == b'\n')
        {
            return Err(400);
        }
        if let Some((k, v)) = line.split_once(':') {
            // RFC 9112 §5.1: header field-name must be a valid HTTP token with no whitespace before ':'.
            if k.is_empty()
                || k.bytes().any(|b| {
                    b <= 0x20
                        || b >= 0x7F
                        || matches!(
                            b,
                            b'(' | b')' | b'<' | b'>' | b'@' | b',' | b';' | b':' | b'\\' | b'"'
                                | b'/' | b'[' | b']' | b'?' | b'=' | b'{' | b'}'
                        )
                })
            {
                return Err(400);
            }
            headers.push((
                k.to_ascii_lowercase(),
                v.trim_matches(|c| c == ' ' || c == '\t').to_string(),
            ));
        } else {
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

fn is_safe_response_header_val(s: &str) -> bool {
    !s.bytes().any(|b| b < 0x20 || b == 0x7F || b == b'\r' || b == b'\n')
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
    if let Some(origin) = cors_origin.filter(|o| is_safe_response_header_val(o)) {
        resp.push_str(&format!("Access-Control-Allow-Origin: {origin}\r\n"));
    }
    for (k, v) in extra_headers {
        if is_safe_response_header_val(k) && is_safe_response_header_val(v) {
            resp.push_str(&format!("{k}: {v}\r\n"));
        }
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
        if size_hex.is_empty() || !size_hex.bytes().all(|b| b.is_ascii_hexdigit()) {
            return Err(400);
        }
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
    let cl_vals = header_values(headers, "content-length");
    // RFC 9112 §6.3: Reject ambiguous requests carrying both Transfer-Encoding and Content-Length!
    if !te_vals.is_empty() && !cl_vals.is_empty() {
        return Err(400);
    }
    if !te_vals.is_empty() {
        if te_vals.len() != 1 || !te_vals[0].trim().eq_ignore_ascii_case("chunked") {
            return Err(400);
        }
        return read_chunked_body(stream, body, max_bytes, deadline);
    }
    if cl_vals.len() > 1 {
        return Err(400);
    }
    let content_length = match cl_vals.first() {
        Some(v) => {
            if v.is_empty() || !v.bytes().all(|b| b.is_ascii_digit()) {
                return Err(400);
            }
            v.parse::<usize>().map_err(|_| 400u16)?
        }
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
            Ok(0) => return Err(400),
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
    OsiLiveV2,
    OsiLiveV2EnvelopeDeferred,
    Animate {
        token: String,
        pinned_document_id: Option<String>,
    },
    Build {
        token: String,
    },
}

enum McpScopeCtx<'a> {
    Animate {
        token: &'a str,
        pinned_document_id: Option<&'a str>,
    },
    Build {
        token: &'a str,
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

    // 2. Constant-time Authorization: Bearer <token> OR osi-live-v2 HMAC-SHA256 authentication.
    // Supports the full-session Bearer token, per-run Animate-mode scoped Bearer token,
    // per-run expiring Build-mode MCP-only scoped token (`R13 MAJOR-2`), header-based
    // `osi-live-v2` HMAC-SHA256 auth, or direct envelope-body HMAC-SHA256 auth on
    // `/api/biosuite/osi-live-v2`.
    let auth_vals = header_values(&parsed.headers, "authorization");
    let auth_scope = if biosuite_push::verify_bearer_auth_header(&auth_vals, bearer_token) {
        Some(AuthScope::Full)
    } else if auth_vals.len() == 1 {
        session.lock().ok().and_then(|g| {
            let mut matched_animate: Option<(String, Option<String>)> = None;
            for (tok, pinned) in &g.animate_scopes {
                if biosuite_push::verify_bearer_auth_header(&auth_vals, tok) {
                    matched_animate = Some((tok.clone(), pinned.clone()));
                }
            }
            if let Some((token, pinned_document_id)) = matched_animate {
                return Some(AuthScope::Animate {
                    token,
                    pinned_document_id,
                });
            }
            let now = Instant::now();
            let mut matched_build: Option<String> = None;
            for (tok, entry) in &g.build_scopes {
                if entry.expires_at > now
                    && biosuite_push::verify_bearer_auth_header(&auth_vals, tok)
                {
                    matched_build = Some(tok.clone());
                }
            }
            matched_build.map(|token| AuthScope::Build { token })
        })
    } else if auth_vals.is_empty()
        && !header_values(&parsed.headers, "x-osi-signature").is_empty()
    {
        match verify_osi_live_v2_header_auth(
            &parsed.method,
            &parsed.path,
            &parsed.headers,
            bearer_token,
            session,
            now_unix_ms(),
        ) {
            Ok(_) => Some(AuthScope::OsiLiveV2),
            Err((status_line, err_body)) => {
                write_json_response(&mut stream, status_line, &err_body, allowed_origin);
                return;
            }
        }
    } else if auth_vals.is_empty()
        && parsed.method == "POST"
        && parsed.path == "/api/biosuite/osi-live-v2"
    {
        // Verified via constant-time HMAC-SHA256 over the RFC 8785 canonical JSON envelope body.
        Some(AuthScope::OsiLiveV2EnvelopeDeferred)
    } else {
        None
    };

    let Some(auth_scope) = auth_scope else {
        write_json_response(
            &mut stream,
            "401 Unauthorized",
            r#"{"error":{"code":"UNAUTHORIZED","message":"Missing or invalid Bearer token or osi-live-v2 HMAC signature"}}"#,
            allowed_origin,
        );
        return;
    };

    // Scoped Copilot tokens (both Animate and Build) are strictly restricted to `/mcp`
    // (never `/ws` or `/api/biosuite/*`, `R13 MAJOR-2`).
    if matches!(
        auth_scope,
        AuthScope::Animate { .. } | AuthScope::Build { .. }
    ) && parsed.path != "/mcp"
    {
        write_json_response(
            &mut stream,
            "403 Forbidden",
            r#"{"error":{"code":"FORBIDDEN","message":"Scoped Copilot MCP token restricted to /mcp"}}"#,
            allowed_origin,
        );
        return;
    }

    // Header-authenticated `osi-live-v2` peers are restricted to `/ws` and `/api/biosuite/*` (never `/mcp`).
    if matches!(auth_scope, AuthScope::OsiLiveV2) && parsed.path == "/mcp" {
        write_json_response(
            &mut stream,
            "403 Forbidden",
            r#"{"error":{"code":"FORBIDDEN","message":"osi-live-v2 HMAC auth is restricted to BioSuite endpoints and /ws"}}"#,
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
                bearer_token,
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
                protocols: SUPPORTED_BIOSUITE_PROTOCOLS
                    .iter()
                    .map(|s| (*s).to_string())
                    .collect(),
            };
            let body = serde_json::to_string(&status).unwrap_or_else(|_| "{}".to_string());
            write_json_response(&mut stream, "200 OK", &body, allowed_origin);
        }
        ("POST", "/api/biosuite/osi-live-v2") => {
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
                        r#"{"error":{"code":"LIMIT","message":"osi-live-v2 payload exceeds 47 MiB cap"}}"#,
                        allowed_origin,
                    );
                    return;
                }
                Err(_) => {
                    write_json_response(
                        &mut stream,
                        "400 Bad Request",
                        r#"{"error":{"code":"INVALID","message":"Failed to read osi-live-v2 body"}}"#,
                        allowed_origin,
                    );
                    return;
                }
            };
            let (status_line, json_body) =
                process_osi_live_v2_envelope(&body, bearer_token, session);
            write_json_response(&mut stream, status_line, &json_body, allowed_origin);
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
            let scope_ctx = match &auth_scope {
                AuthScope::Full | AuthScope::OsiLiveV2 | AuthScope::OsiLiveV2EnvelopeDeferred => {
                    None
                }
                AuthScope::Animate {
                    token,
                    pinned_document_id,
                } => Some(McpScopeCtx::Animate {
                    token: token.as_str(),
                    pinned_document_id: pinned_document_id.as_deref(),
                }),
                AuthScope::Build { token } => Some(McpScopeCtx::Build {
                    token: token.as_str(),
                }),
            };
            let (status_line, json_body) = process_mcp_http(
                &body,
                privacy_state,
                session,
                animate_rw,
                mcp_server,
                scope_ctx,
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
    let (replays, doc_cb) = match session.lock() {
        Ok(g) => (Arc::clone(&g.push_replays), g.on_doc_sync.clone()),
        Err(_) => {
            return (
                "503 Service Unavailable",
                r#"{"error":{"code":"UNAVAILABLE","message":"Session lock poisoned"}}"#.to_string(),
            );
        }
    };
    let outcome = biosuite_push::process_verified_panel_push(
        raw_body,
        &replays,
        &mcp_server.harness,
    );
    if let (Some(cb), Some((doc_id, committed_rev, doc_json))) = (doc_cb, outcome.committed_sync) {
        cb(McpDocSyncEvent {
            document_id: doc_id,
            rev: committed_rev,
            tool: "biosuite_push".to_string(),
            created: false,
            doc_json,
        });
    }
    (outcome.status_line, outcome.json_body)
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
    scope_ctx: Option<McpScopeCtx<'_>>,
) -> (&'static str, Option<String>) {
    // Acquire scoped read barrier and re-verify token membership & expiry right before dispatch
    // so a request stalled during body read can NEVER execute after token drop/expiry (`#53 #7`, `R13 MAJOR-2`).
    let _scope_read_guard = if let Some(ref ctx) = scope_ctx {
        let read_guard = match animate_rw.read() {
            Ok(g) => g,
            Err(_) => {
                return (
                    "503 Service Unavailable",
                    Some(
                        r#"{"error":{"code":"UNAVAILABLE","message":"Scoped dispatch lock poisoned"}}"#
                            .to_string(),
                    ),
                );
            }
        };
        let still_active = match ctx {
            McpScopeCtx::Animate { token, .. } => session
                .lock()
                .ok()
                .is_some_and(|g| g.animate_scopes.contains_key(*token)),
            McpScopeCtx::Build { token } => {
                let now = Instant::now();
                session.lock().ok().is_some_and(|g| {
                    g.build_scopes
                        .get(*token)
                        .is_some_and(|entry| entry.expires_at > now)
                })
            }
        };
        if !still_active {
            return (
                "401 Unauthorized",
                Some(
                    r#"{"error":{"code":"UNAUTHORIZED","message":"Scoped MCP bearer token was revoked or expired"}}"#
                        .to_string(),
                ),
            );
        }
        Some(read_guard)
    } else {
        None
    };
    let req: serde_json::Value = match figsmith_core::canon::parse_strict(raw_body) {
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

    // Server-side scoped MCP enforcement (`SEC-01`, `C1`, `R13 MAJOR-2`):
    // - Animate scope: allow only `ANIMATE_MODE_MCP_TOOLS` (7 tools) and pinned `documentId`.
    // - Build scope: block `BUILD_MODE_DISALLOWED_MCP_TOOLS` + `preflight_report.outFile`, and
    //   prevent cross-document access to unrelated open documents outside `allowed_doc_ids`.
    if method == "tools/call" {
        let tool_name = req
            .pointer("/params/name")
            .and_then(|v| v.as_str())
            .unwrap_or("");
        match scope_ctx {
            Some(McpScopeCtx::Animate {
                pinned_document_id, ..
            }) => {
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
                if let Some(pin) = pinned_document_id {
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
            Some(McpScopeCtx::Build { token }) => {
                if crate::copilot::BUILD_MODE_DISALLOWED_MCP_TOOLS.contains(&tool_name) {
                    return (
                        "403 Forbidden",
                        Some(
                            serde_json::json!({
                                "jsonrpc": "2.0",
                                "id": id,
                                "error": {
                                    "code": -32001,
                                    "message": format!("Tool '{tool_name}' is not permitted for scoped Build-mode Copilot runs"),
                                    "data": { "code": "FORBIDDEN" }
                                }
                            })
                            .to_string(),
                        ),
                    );
                }
                if tool_name == "preflight_report"
                    && req
                        .pointer("/params/arguments/outFile")
                        .is_some_and(|v| !v.is_null())
                {
                    return (
                        "403 Forbidden",
                        Some(
                            serde_json::json!({
                                "jsonrpc": "2.0",
                                "id": id,
                                "error": {
                                    "code": -32001,
                                    "message": "preflight_report.outFile is blocked for scoped Copilot runs",
                                    "data": { "code": "FORBIDDEN" }
                                }
                            })
                            .to_string(),
                        ),
                    );
                }
                if let Some(arg_doc) = req
                    .pointer("/params/arguments/documentId")
                    .and_then(|v| v.as_str())
                {
                    let is_allowed_doc = session
                        .lock()
                        .ok()
                        .and_then(|g| {
                            g.build_scopes
                                .get(token)
                                .map(|entry| entry.allowed_doc_ids.contains(arg_doc))
                        })
                        .unwrap_or(false);
                    if tool_name == "create_journal_plate" {
                        let already_loaded_elsewhere = mcp_server
                            .harness
                            .lock()
                            .ok()
                            .is_some_and(|h| h.docs.contains_key(arg_doc))
                            && !is_allowed_doc;
                        if already_loaded_elsewhere {
                            return (
                                "403 Forbidden",
                                Some(
                                    serde_json::json!({
                                        "jsonrpc": "2.0",
                                        "id": id,
                                        "error": {
                                            "code": -32001,
                                            "message": "Build-mode token cannot overwrite an unrelated open document",
                                            "data": { "code": "FORBIDDEN" }
                                        }
                                    })
                                    .to_string(),
                                ),
                            );
                        }
                    } else if !is_allowed_doc {
                        return (
                            "403 Forbidden",
                            Some(
                                serde_json::json!({
                                    "jsonrpc": "2.0",
                                    "id": id,
                                    "error": {
                                        "code": -32001,
                                        "message": "Build-mode token is scoped to the active or newly created documentId",
                                        "data": { "code": "FORBIDDEN" }
                                    }
                                })
                                .to_string(),
                            ),
                        );
                    }
                }
            }
            None => {}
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

    // Filter `tools/list` response under scoped tokens (`SEC-01`, `C1`, `R13 MAJOR-2`).
    if method == "tools/list" {
        if let Some(arr) = resp_val
            .as_mut()
            .and_then(|v| v.pointer_mut("/result/tools"))
            .and_then(|v| v.as_array_mut())
        {
            match scope_ctx {
                Some(McpScopeCtx::Animate { .. }) => {
                    arr.retain(|t| {
                        t.get("name")
                            .and_then(|n| n.as_str())
                            .is_some_and(|name| {
                                crate::copilot::ANIMATE_MODE_MCP_TOOLS.contains(&name)
                            })
                    });
                }
                Some(McpScopeCtx::Build { .. }) => {
                    arr.retain(|t| {
                        t.get("name")
                            .and_then(|n| n.as_str())
                            .is_some_and(|name| {
                                !crate::copilot::BUILD_MODE_DISALLOWED_MCP_TOOLS.contains(&name)
                            })
                    });
                }
                None => {}
            }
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

        // Register newly created plates in Build-mode `allowed_doc_ids` so subsequent edits work.
        if !is_err && tool_name == "create_journal_plate" {
            if let (Some(McpScopeCtx::Build { token }), Some(ref created_doc_id)) =
                (&scope_ctx, &resp_doc_id)
            {
                if let Ok(mut guard) = session.lock() {
                    if let Some(entry) = guard.build_scopes.get_mut(*token) {
                        entry.allowed_doc_ids.insert(created_doc_id.clone());
                    }
                }
            }
        }

        let (doc_cb, act_cb, shadowed_docs): (
            Option<McpDocSyncCallback>,
            Option<McpToolActivityCallback>,
            HashSet<String>,
        ) = session
            .lock()
            .map(|g| {
                let shadowed = g
                    .shadow_proposals
                    .values()
                    .map(|p| p.document_id.clone())
                    .collect();
                (g.on_doc_sync.clone(), g.on_tool_activity.clone(), shadowed)
            })
            .unwrap_or((None, None, HashSet::new()));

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

                // Suppress premature live `figsmith:mcp-doc-sync` commits for any document
                // currently isolated under an active `ShadowProposalBranch` (`R13 FATAL-4`).
                for ev in changed_events {
                    if !shadowed_docs.contains(&ev.document_id) {
                        cb(ev);
                    }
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
    bearer_token: &str,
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
    let ws_version_ok = header_values(headers, "sec-websocket-version").as_slice() == ["13"];
    let upgrade_ok = header_values(headers, "upgrade")
        .iter()
        .any(|v| v.eq_ignore_ascii_case("websocket"));
    let conn_ok = header_values(headers, "connection")
        .iter()
        .any(|v| v.split(',').any(|tok| tok.trim().eq_ignore_ascii_case("upgrade")));
    if ws_key.is_empty() || !ws_version_ok || !upgrade_ok || !conn_ok {
        active_ws.fetch_sub(1, Ordering::SeqCst);
        write_json_response(
            stream,
            "400 Bad Request",
            r#"{"error":{"code":"INVALID","message":"Missing or invalid WebSocket upgrade headers (RFC 6455 v13 required)"}}"#,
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
                let reply = handle_ws_text_message(
                    &payload,
                    bearer_token,
                    privacy_state,
                    session,
                    mcp_server,
                );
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
    bearer_token: &str,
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
        .or_else(|| val.get("envelopeId"))
        .and_then(|v| v.as_str())
        .unwrap_or("")
        .to_string();
    let proto = val.get("protocol").and_then(|v| v.as_str()).unwrap_or("");
    if proto == OSI_LIVE_V2_PROTOCOL {
        let (status, body) = process_osi_live_v2_envelope(payload, bearer_token, session);
        if status.starts_with("200") {
            let result: serde_json::Value =
                serde_json::from_str(&body).unwrap_or(serde_json::Value::Null);
            return serde_json::json!({
                "requestId": req_id,
                "envelopeId": req_id,
                "protocol": OSI_LIVE_V2_PROTOCOL,
                "ok": true,
                "result": result
            })
            .to_string();
        }
        let err: serde_json::Value =
            serde_json::from_str(&body).unwrap_or(serde_json::Value::Null);
        return serde_json::json!({
            "requestId": req_id,
            "envelopeId": req_id,
            "protocol": OSI_LIVE_V2_PROTOCOL,
            "ok": false,
            "error": err
        })
        .to_string();
    }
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
        "result": { "app": "figsmith", "version": 1, "protocols": SUPPORTED_BIOSUITE_PROTOCOLS }
    })
    .to_string()
}

/// Read a single RFC 6455 client-to-server WebSocket message (reassembling bounded fragmented
/// data frames while enforcing client masking, RSV==0, control-frame <=125B, and 64-bit length
/// bounds BEFORE `usize` conversion, `R13 MINOR-2`).
fn read_ws_frame(stream: &mut TcpStream) -> std::io::Result<(u8, Vec<u8>)> {
    let mut assembled_opcode: Option<u8> = None;
    let mut assembled_payload: Vec<u8> = Vec::new();

    loop {
        let mut head = [0u8; 2];
        stream.read_exact(&mut head)?;
        let fin = (head[0] & 0x80) != 0;
        let rsv = head[0] & 0x70;
        if rsv != 0 {
            return Err(std::io::Error::new(
                ErrorKind::InvalidData,
                "WS frame has non-zero reserved bits",
            ));
        }
        let opcode = head[0] & 0x0F;
        let masked = (head[1] & 0x80) != 0;
        // RFC 6455 §5.1: all frames sent from client to server MUST be masked.
        if !masked {
            return Err(std::io::Error::new(
                ErrorKind::InvalidData,
                "Unmasked client WS frame rejected (RFC 6455 §5.1)",
            ));
        }
        let mut len = (head[1] & 0x7F) as u64;
        if len == 126 {
            let mut ext = [0u8; 2];
            stream.read_exact(&mut ext)?;
            len = u16::from_be_bytes(ext) as u64;
        } else if len == 127 {
            let mut ext = [0u8; 8];
            stream.read_exact(&mut ext)?;
            len = u64::from_be_bytes(ext);
            if (len & (1u64 << 63)) != 0 {
                return Err(std::io::Error::new(
                    ErrorKind::InvalidData,
                    "WS 64-bit length has MSB set (RFC 6455 §5.2)",
                ));
            }
        }
        // Compare in u64 BEFORE narrowing to usize so 32-bit targets can never wrap (`R13 MINOR-2`).
        if len > MAX_ORDINARY_JSON_BYTES as u64 {
            return Err(std::io::Error::new(
                ErrorKind::InvalidData,
                "WS frame exceeds 4 MiB limit",
            ));
        }
        let is_control = (opcode & 0x08) != 0;
        if is_control && (!fin || len > 125) {
            return Err(std::io::Error::new(
                ErrorKind::InvalidData,
                "WS control frame must be unfragmented and <= 125 bytes",
            ));
        }
        let frame_len = usize::try_from(len).map_err(|_| {
            std::io::Error::new(ErrorKind::InvalidData, "WS frame length exceeds usize")
        })?;
        let mut mask = [0u8; 4];
        stream.read_exact(&mut mask)?;
        let mut payload = vec![0u8; frame_len];
        stream.read_exact(&mut payload)?;
        for (i, b) in payload.iter_mut().enumerate() {
            *b ^= mask[i % 4];
        }

        if is_control {
            // Control frames may be injected mid-fragment; if we're not mid-fragment return directly.
            if assembled_opcode.is_none() {
                return Ok((opcode, payload));
            }
            if opcode == 0x8 {
                return Ok((0x8, payload));
            }
            if opcode == 0x9 {
                let _ = write_ws_frame(stream, 0xA, &payload);
            }
            continue;
        }

        match (assembled_opcode, opcode) {
            (None, 0x0) => {
                return Err(std::io::Error::new(
                    ErrorKind::InvalidData,
                    "Unexpected WS continuation frame without initial fragment",
                ));
            }
            (None, op) => {
                if fin {
                    return Ok((op, payload));
                }
                assembled_opcode = Some(op);
                assembled_payload = payload;
            }
            (Some(op), 0x0) => {
                if assembled_payload.len().saturating_add(payload.len()) > MAX_ORDINARY_JSON_BYTES {
                    return Err(std::io::Error::new(
                        ErrorKind::InvalidData,
                        "Reassembled WS message exceeds 4 MiB limit",
                    ));
                }
                assembled_payload.extend_from_slice(&payload);
                if fin {
                    return Ok((op, assembled_payload));
                }
            }
            (Some(_), _) => {
                return Err(std::io::Error::new(
                    ErrorKind::InvalidData,
                    "Interleaved WS data opcode during fragmented message",
                ));
            }
        }
    }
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

        // 4. 200 on valid Bearer token for /api/biosuite/status (exposes both protocols)
        let resp_ok = send_raw_http(
            port,
            &format!("GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
        );
        assert!(resp_ok.starts_with("HTTP/1.1 200 OK"));
        assert!(resp_ok.contains("figsmith-panel-push-v1"));
        assert!(resp_ok.contains("osi-handoff-v2"));
        assert!(resp_ok.contains("Cache-Control: no-store"));

        // 4b. Strict HTTP framing & strict duplicate-key JSON rejection on Desktop `/mcp`:
        //     - Tab in request line -> 400
        //     - `+5` chunk size -> 400
        //     - Duplicate JSON key in `/mcp` body -> 400
        let resp_tab_req = send_raw_http(
            port,
            &format!("GET\t/api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nConnection: close\r\n\r\n"),
        );
        assert!(resp_tab_req.starts_with("HTTP/1.1 400 Bad Request"), "{resp_tab_req}");

        let resp_plus_chunk = send_raw_http(
            port,
            &format!("POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n+2\r\n{{}}\r\n0\r\n\r\n"),
        );
        assert!(resp_plus_chunk.starts_with("HTTP/1.1 400 Bad Request"), "{resp_plus_chunk}");

        let dup_mcp = r#"{"jsonrpc":"2.0","id":99,"method":"ping","method":"tools/list"}"#;
        let resp_dup_mcp = send_raw_http(
            port,
            &format!(
                "POST /mcp HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{dup_mcp}",
                dup_mcp.len()
            ),
        );
        assert!(resp_dup_mcp.starts_with("HTTP/1.1 400 Bad Request"), "{resp_dup_mcp}");

        // 5. Push to nonexistent doc fails cleanly (404, never fake inserted); missing/tampered
        //    SHA-256 or stub push modes fail with 422; push to live doc with verified SHA-256
        //    actually mutates the document, replays idempotently (200), and conflicts on diff (409).
        let min_svg_bytes = br#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>"#;
        let min_svg_sha = figsmith_core::sha256_hex(min_svg_bytes);
        let push_missing = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-missing",
            "documentId": "doc-does-not-exist",
            "baseRev": 0,
            "nodeId": "panel-a",
            "layerId": "layer-1",
            "originMm": [10.0, 12.0],
            "panel": {
                "bodyBase64": base64::engine::general_purpose::STANDARD.encode(min_svg_bytes),
                "sha256": min_svg_sha
            }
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

        let valid_svg_raw =
            br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 40"><rect width="60" height="40" fill="#0072B2"/></svg>"##;
        let valid_svg_b64 = base64::engine::general_purpose::STANDARD.encode(valid_svg_raw);
        let valid_svg_sha = figsmith_core::sha256_hex(valid_svg_raw);

        // Missing SHA-256 or tampered SHA-256 or unimplemented stub mode is rejected with 422!
        let push_no_sha = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-no-sha",
            "documentId": "doc-1",
            "baseRev": 0,
            "nodeId": "pushed-panel-nosha",
            "layerId": "main",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": valid_svg_b64, "widthMm": 60.0, "heightMm": 40.0 }
        })
        .to_string();
        let r_no_sha = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/push HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                push_no_sha.len(),
                push_no_sha
            ),
        );
        assert!(r_no_sha.starts_with("HTTP/1.1 422 Unprocessable Entity"), "{r_no_sha}");

        let push_bad_sha = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-bad-sha",
            "documentId": "doc-1",
            "baseRev": 0,
            "nodeId": "pushed-panel-badsha",
            "layerId": "main",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": valid_svg_b64, "sha256": "0".repeat(64), "widthMm": 60.0, "heightMm": 40.0 }
        })
        .to_string();
        let r_bad_sha = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/push HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                push_bad_sha.len(),
                push_bad_sha
            ),
        );
        assert!(r_bad_sha.starts_with("HTTP/1.1 422 Unprocessable Entity"), "{r_bad_sha}");
        assert!(r_bad_sha.contains("HASH_MISMATCH"), "{r_bad_sha}");

        let push_stub_mode = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "mode": "update",
            "requestId": "req-stub-mode",
            "documentId": "doc-1",
            "baseRev": 0,
            "nodeId": "pushed-panel-a",
            "layerId": "main",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": valid_svg_b64, "sha256": valid_svg_sha, "widthMm": 60.0, "heightMm": 40.0 }
        })
        .to_string();
        let r_stub = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/push HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                push_stub_mode.len(),
                push_stub_mode
            ),
        );
        assert!(r_stub.starts_with("HTTP/1.1 422 Unprocessable Entity"), "{r_stub}");
        assert!(!r_stub.contains("\"inserted\""), "{r_stub}");

        let push_body = serde_json::json!({
            "protocol": "figsmith-panel-push-v1",
            "requestId": "req-1",
            "documentId": "doc-1",
            "baseRev": 0,
            "nodeId": "pushed-panel-a",
            "layerId": "main",
            "originMm": [10.0, 12.0],
            "panel": { "bodyBase64": valid_svg_b64, "sha256": valid_svg_sha, "widthMm": 60.0, "heightMm": 40.0 }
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
            "panel": { "bodyBase64": valid_svg_b64, "sha256": valid_svg_sha, "widthMm": 60.0, "heightMm": 40.0 }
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

        // 4. tools/list returns all 38 grounded tools (29 V1 static + 6 Motion Studio + 3 V4 authoring)
        let r_list = post_mcp(r#"{"jsonrpc":"2.0","id":2,"method":"tools/list"}"#);
        assert!(r_list.starts_with("HTTP/1.1 200 OK"));
        let list_body = r_list.split("\r\n\r\n").nth(1).unwrap();
        let list_json: serde_json::Value = serde_json::from_str(list_body).unwrap();
        assert_eq!(list_json["result"]["tools"].as_array().unwrap().len(), 38);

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
        assert!(parsed.protocols.contains(&"osi-live-v2".to_string()));
        assert!(parsed.protocols.contains(&"figsmith-panel-push-v1".to_string()));
        assert!(parsed.protocols.contains(&"osi-handoff-v2".to_string()));

        handle.shutdown_and_cleanup();
    }

    #[allow(clippy::too_many_arguments)]
    fn sign_test_osi_envelope(
        secret: &str,
        envelope_id: &str,
        source_app: &str,
        target_app: &str,
        nonce: &str,
        sent_at_iso: &str,
        seq: Option<u64>,
        payload: serde_json::Value,
    ) -> String {
        let message_type = payload["kind"].as_str().unwrap().to_string();
        let mut unsigned = serde_json::Map::new();
        unsigned.insert("protocol".to_string(), serde_json::json!(OSI_LIVE_V2_PROTOCOL));
        unsigned.insert("envelopeId".to_string(), serde_json::json!(envelope_id));
        unsigned.insert("sourceApp".to_string(), serde_json::json!(source_app));
        unsigned.insert("targetApp".to_string(), serde_json::json!(target_app));
        unsigned.insert("messageType".to_string(), serde_json::json!(message_type));
        unsigned.insert("sentAtIso".to_string(), serde_json::json!(sent_at_iso));
        unsigned.insert("nonce".to_string(), serde_json::json!(nonce));
        if let Some(s) = seq {
            unsigned.insert("seq".to_string(), serde_json::json!(s));
        }
        unsigned.insert("payload".to_string(), payload);

        let canonical = rfc8785_canonical_json(&serde_json::Value::Object(unsigned.clone())).unwrap();
        let signing_input = format!("{OSI_LIVE_V2_PROTOCOL}\n{canonical}");
        let mac = hmac_sha256_hex(secret.as_bytes(), signing_input.as_bytes());

        unsigned.insert("hmacAlg".to_string(), serde_json::json!("HMAC-SHA256"));
        unsigned.insert("hmacSha256".to_string(), serde_json::json!(mac));
        serde_json::Value::Object(unsigned).to_string()
    }

    fn write_masked_ws_text_frame(stream: &mut TcpStream, payload: &[u8]) {
        let mask = [0x37u8, 0xfa, 0x21, 0x3d];
        let mut frame = Vec::with_capacity(payload.len() + 14);
        frame.push(0x81); // FIN + Text
        if payload.len() < 126 {
            frame.push(0x80 | (payload.len() as u8));
        } else if payload.len() <= u16::MAX as usize {
            frame.push(0x80 | 126);
            frame.extend_from_slice(&(payload.len() as u16).to_be_bytes());
        } else {
            frame.push(0x80 | 127);
            frame.extend_from_slice(&(payload.len() as u64).to_be_bytes());
        }
        frame.extend_from_slice(&mask);
        for (i, b) in payload.iter().enumerate() {
            frame.push(b ^ mask[i % 4]);
        }
        stream.write_all(&frame).unwrap();
        stream.flush().unwrap();
    }

    fn read_unmasked_server_ws_frame(stream: &mut TcpStream) -> std::io::Result<(u8, Vec<u8>)> {
        let mut head = [0u8; 2];
        stream.read_exact(&mut head)?;
        let opcode = head[0] & 0x0F;
        let masked = (head[1] & 0x80) != 0;
        if masked {
            return Err(std::io::Error::new(
                ErrorKind::InvalidData,
                "Server WS frame must be unmasked (RFC 6455 §5.1)",
            ));
        }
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
        let mut payload = vec![0u8; len as usize];
        stream.read_exact(&mut payload)?;
        Ok((opcode, payload))
    }

    #[test]
    fn osi_live_v2_hmac_rfc4231_canonical_json_http_and_ws_panel_loop() {
        // 1. RFC 4231 Test Case 2 for pure-Rust HMAC-SHA256 (`key = "Jefe"`, `data = "what do ya want for nothing?"`)
        assert_eq!(
            hmac_sha256_hex(b"Jefe", b"what do ya want for nothing?"),
            "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
        );
        // RFC 8785 key sort + float normalization parity
        let canon = rfc8785_canonical_json(&serde_json::json!({
            "z": 1.0,
            "a": -0.0,
            "m": { "b": 0.325, "a": true }
        }))
        .unwrap();
        assert_eq!(canon, r#"{"a":0,"m":{"a":true,"b":0.325},"z":1}"#);

        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::AirgappedLocalOnly);
        let mut handle = start_loopback_bridge(runtime_dir.clone(), 0, privacy).unwrap();
        let port = handle.info.port;
        let secret = handle.handoff_token_for_test().to_string();

        // 2. DesktopRuntimeFile and /api/biosuite/status advertise "osi-live-v2" alongside v1 & handoff-v2
        let runtime_file: DesktopRuntimeFile = serde_json::from_str(
            &fs::read_to_string(runtime_dir.join("desktop-runtime.json")).unwrap(),
        )
        .unwrap();
        assert!(runtime_file.protocols.contains(&"osi-live-v2".to_string()));
        assert!(runtime_file
            .protocols
            .contains(&"figsmith-panel-push-v1".to_string()));
        assert!(runtime_file
            .protocols
            .contains(&"osi-handoff-v2".to_string()));

        // 3. Header-based osi-live-v2 HMAC auth works on GET /api/biosuite/status alongside Bearer auth
        let ts_now = format_utc_rfc3339(SystemTime::now());
        let hdr_nonce = "header_nonce_pixelogy_0001";
        let hdr_sig = hmac_sha256_hex(
            secret.as_bytes(),
            format!("osi-live-v2\nGET\n/api/biosuite/status\npixelogy\n{ts_now}\n{hdr_nonce}")
                .as_bytes(),
        );
        let status_hmac = send_raw_http(
            port,
            &format!(
                "GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-OSI-Protocol: osi-live-v2\r\nX-OSI-Source-App: pixelogy\r\nX-OSI-Timestamp: {ts_now}\r\nX-OSI-Nonce: {hdr_nonce}\r\nX-OSI-Signature: {hdr_sig}\r\nConnection: close\r\n\r\n"
            ),
        );
        assert!(status_hmac.starts_with("HTTP/1.1 200 OK"), "{status_hmac}");
        assert!(status_hmac.contains("\"osi-live-v2\""));
        assert!(status_hmac.contains("\"figsmith-panel-push-v1\""));

        // Replaying the same HMAC header nonce is rejected with 409 OSI_REPLAY_DETECTED
        let status_replay = send_raw_http(
            port,
            &format!(
                "GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-OSI-Protocol: osi-live-v2\r\nX-OSI-Source-App: pixelogy\r\nX-OSI-Timestamp: {ts_now}\r\nX-OSI-Nonce: {hdr_nonce}\r\nX-OSI-Signature: {hdr_sig}\r\nConnection: close\r\n\r\n"
            ),
        );
        assert!(
            status_replay.starts_with("HTTP/1.1 409 Conflict"),
            "{status_replay}"
        );
        assert!(status_replay.contains("OSI_REPLAY_DETECTED"));

        // 4. POST /api/biosuite/osi-live-v2 with pure envelope HMAC-SHA256 auth (no Bearer header!)
        let src_sha = "a1b2c3d4e5f60718293a4b5c6d7e8f90123456789abcdef0123456789abcdef0";
        let quant_sha = "99887766554433221100ffeeddccbbaa99887766554433221100ffeeddccbbaa";
        let quant_sha_v2 = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd";
        let recipe_v1 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
        let recipe_v2 = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
        let recipe_v3 = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
        let receipt_v1 = serde_json::json!({
            "sourceSha256": src_sha,
            "quantDagSha256": quant_sha,
            "recipeSha256": recipe_v1
        })
        .to_string();
        let receipt_v2 = serde_json::json!({
            "sourceSha256": src_sha,
            "quantDagSha256": quant_sha,
            "recipeSha256": recipe_v2
        })
        .to_string();
        let receipt_v3 = serde_json::json!({
            "sourceSha256": src_sha,
            "quantDagSha256": quant_sha_v2,
            "recipeSha256": recipe_v3
        })
        .to_string();

        let bind_payload = serde_json::json!({
            "kind": "figsmith.linked_panel.v2",
            "figureId": "fig_2",
            "panelId": "panel_2b",
            "panelLabel": "b",
            "studyPath": "studies/liver_fibrosis.pixelogy-study",
            "sourceSha256": src_sha,
            "quantDagSha256": quant_sha,
            "recipeSha256": recipe_v1,
            "displayLutSpec": {
                "paletteId": "okabe-ito",
                "okabeItoCompliant": true,
                "channels": [
                    { "channelIndex": 0, "name": "DAPI", "colorHex": "#56B4E9", "minVal": 120, "maxVal": 4200, "gamma": 1, "visible": true },
                    { "channelIndex": 1, "name": "COL1A1", "colorHex": "#E69F00", "minVal": 200, "maxVal": 8500, "gamma": 1, "visible": true }
                ]
            },
            "scaleBarSpec": {
                "physicalLength": 50,
                "unit": "um",
                "umPerPx": 0.325,
                "calibrationStatus": "measured",
                "position": "bottom_right",
                "colorHex": "#FFFFFF",
                "showLabel": true
            },
            "verifiedReceiptJson": receipt_v1,
            "revision": 1,
            "boundAtIso": ts_now
        });

        let bind_env = sign_test_osi_envelope(
            &secret,
            "env_bind_01",
            "pixelogy",
            "figsmith",
            "nonce_bind_pixelogy_0001",
            &ts_now,
            Some(1),
            bind_payload.clone(),
        );

        // Tampered signature must fail with 401 WITHOUT poisoning nonce cache
        let tampered_env = bind_env.replace("panel_2b", "panel_2X");
        let r_tampered = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/osi-live-v2 HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-OSI-Protocol: osi-live-v2\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                tampered_env.len(),
                tampered_env
            ),
        );
        assert!(
            r_tampered.starts_with("HTTP/1.1 401 Unauthorized"),
            "{r_tampered}"
        );
        assert!(r_tampered.contains("OSI_INVALID_SIGNATURE"));

        // Authentic bind succeeds with 200 OK
        let r_bind = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/osi-live-v2 HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-OSI-Protocol: osi-live-v2\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                bind_env.len(),
                bind_env
            ),
        );
        assert!(r_bind.starts_with("HTTP/1.1 200 OK"), "{r_bind}");
        assert!(r_bind.contains("\"status\":\"bound\""));
        assert!(r_bind.contains("\"okabeItoCompliant\":true"));

        // Replay of the exact bind envelope is rejected with 409 OSI_REPLAY_DETECTED
        let r_bind_replay = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/osi-live-v2 HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-OSI-Protocol: osi-live-v2\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                bind_env.len(),
                bind_env
            ),
        );
        assert!(
            r_bind_replay.starts_with("HTTP/1.1 409 Conflict"),
            "{r_bind_replay}"
        );
        assert!(r_bind_replay.contains("OSI_REPLAY_DETECTED"));

        // Display != Quantification violation on lut_updated must be rejected with 422
        let bad_lut_refresh = sign_test_osi_envelope(
            &secret,
            "env_bad_lut_02",
            "pixelogy",
            "figsmith",
            "nonce_bad_lut_0002",
            &ts_now,
            Some(2),
            serde_json::json!({
                "kind": "figsmith.panel_refresh.v2",
                "figureId": "fig_2",
                "panelId": "panel_2b",
                "revision": 2,
                "trigger": "lut_updated",
                "previousRecipeSha256": recipe_v1,
                "updatedRecipeSha256": recipe_v3,
                "quantDagSha256": quant_sha_v2,
                "quantDagUnchanged": false,
                "verifiedReceiptJson": receipt_v3,
                "updatedAtIso": ts_now
            }),
        );
        let r_bad_lut = send_raw_http(
            port,
            &format!(
                "POST /api/biosuite/osi-live-v2 HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-OSI-Protocol: osi-live-v2\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
                bad_lut_refresh.len(),
                bad_lut_refresh
            ),
        );
        assert!(
            r_bad_lut.starts_with("HTTP/1.1 422 Unprocessable Entity"),
            "{r_bad_lut}"
        );
        assert!(r_bad_lut.contains("OSI_RECEIPT_MISMATCH"));

        // 5. WebSocket `/ws` live frame handling for `osi-live-v2` panel refresh (with verified imagePayload)
        let mut ws = TcpStream::connect(SocketAddr::from(([127, 0, 0, 1], port))).unwrap();
        ws.set_read_timeout(Some(Duration::from_secs(2))).unwrap();
        let ws_req = format!(
            "GET /ws HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {secret}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n\r\n"
        );
        ws.write_all(ws_req.as_bytes()).unwrap();
        let mut buf = [0u8; 512];
        let n = ws.read(&mut buf).unwrap();
        assert!(String::from_utf8_lossy(&buf[..n]).starts_with("HTTP/1.1 101 Switching Protocols"));

        let fake_png = [0x89u8, b'P', b'N', b'G', 0x0d, 0x0a, 0x1a, 0x0a, 1, 2, 3, 4];
        let png_b64 = base64::engine::general_purpose::STANDARD.encode(fake_png);
        let png_sha = sha256_hex(&fake_png);

        let ws_refresh_env = sign_test_osi_envelope(
            &secret,
            "env_ws_refresh_02",
            "pixelogy",
            "figsmith",
            "nonce_ws_refresh_0002",
            &ts_now,
            Some(2),
            serde_json::json!({
                "kind": "figsmith.panel_refresh.v2",
                "figureId": "fig_2",
                "panelId": "panel_2b",
                "revision": 2,
                "trigger": "okabe_ito_palette_updated",
                "previousRecipeSha256": recipe_v1,
                "updatedRecipeSha256": recipe_v2,
                "quantDagSha256": quant_sha,
                "quantDagUnchanged": true,
                "displayLutSpec": {
                    "paletteId": "okabe-ito",
                    "okabeItoCompliant": true,
                    "channels": [
                        { "channelIndex": 0, "name": "DAPI", "colorHex": "#0072B2", "minVal": 100, "maxVal": 4000, "gamma": 1, "visible": true },
                        { "channelIndex": 1, "name": "COL1A1", "colorHex": "#D55E00", "minVal": 180, "maxVal": 8200, "gamma": 1, "visible": true }
                    ]
                },
                "scaleBarSpec": {
                    "physicalLength": 25,
                    "unit": "um",
                    "umPerPx": 0.325,
                    "calibrationStatus": "measured",
                    "position": "bottom_left",
                    "colorHex": "#FFFFFF",
                    "showLabel": true
                },
                "imagePayload": {
                    "mimeType": "image/png",
                    "widthPx": 512,
                    "heightPx": 512,
                    "sha256": png_sha,
                    "dataBase64": png_b64
                },
                "verifiedReceiptJson": receipt_v2,
                "updatedAtIso": ts_now
            }),
        );

        write_masked_ws_text_frame(&mut ws, ws_refresh_env.as_bytes());
        let (op, reply_bytes) = read_unmasked_server_ws_frame(&mut ws).unwrap();
        assert_eq!(op, 0x1);
        let reply_json: serde_json::Value = serde_json::from_slice(&reply_bytes).unwrap();
        assert_eq!(reply_json["ok"], true, "{reply_json}");
        assert_eq!(reply_json["protocol"], "osi-live-v2");
        assert_eq!(reply_json["result"]["status"], "refreshed");
        assert_eq!(reply_json["result"]["revision"], 2);
        assert_eq!(reply_json["result"]["quantDagUnchanged"], true);
        assert_eq!(reply_json["result"]["imageUpdated"], true);
        assert_eq!(reply_json["result"]["scaleBarUpdated"], true);

        // Replaying the same WS frame must return ok: false + OSI_REPLAY_DETECTED
        write_masked_ws_text_frame(&mut ws, ws_refresh_env.as_bytes());
        let (_, replay_bytes) = read_unmasked_server_ws_frame(&mut ws).unwrap();
        let replay_json: serde_json::Value = serde_json::from_slice(&replay_bytes).unwrap();
        assert_eq!(replay_json["ok"], false);
        assert_eq!(replay_json["error"]["error"]["code"], "OSI_REPLAY_DETECTED");

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn bridge_local_tool_executor_and_shadow_proposal_branch_work_end_to_end() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::MetricsOnlyRedaction);
        let mut handle = start_loopback_bridge(runtime_dir, 0, privacy).unwrap();

        let synced: Arc<Mutex<Vec<McpDocSyncEvent>>> = Arc::new(Mutex::new(Vec::new()));
        let activities: Arc<Mutex<Vec<McpToolActivityEvent>>> = Arc::new(Mutex::new(Vec::new()));
        let synced_c = Arc::clone(&synced);
        let act_c = Arc::clone(&activities);
        handle.set_mcp_callbacks(
            Arc::new(move |ev| synced_c.lock().unwrap().push(ev)),
            Arc::new(move |act| act_c.lock().unwrap().push(act)),
        );

        let build_exec = handle.local_tool_executor(None, false, PrivacyTier::MetricsOnlyRedaction);
        let create_res = build_exec.execute_tool(
            "create_journal_plate",
            serde_json::json!({
                "documentId": "doc-local-1",
                "title": "Local Agent Plate",
                "preset": "nature-2col",
                "heightMm": 100.0,
                "rows": 1,
                "cols": 2,
                "marginMm": 4.0,
                "gapMm": 3.0
            }),
        );
        assert!(create_res.ok, "{:?}", create_res.error_message);
        assert_eq!(create_res.new_rev, Some(0));

        let ctx0 = build_exec.current_context();
        assert_eq!(ctx0.document_id, "doc-local-1");
        assert_eq!(ctx0.rev, 0);
        assert_eq!(ctx0.default_layer_id.as_deref(), Some("main"));

        // Begin a ShadowProposalBranch before mutating, then discard and verify monotonic rollback.
        let proposal = handle.begin_shadow_proposal("doc-local-1").unwrap();
        assert_eq!(proposal.base_rev, 0);
        assert!(handle.get_shadow_proposal(&proposal.proposal_id).is_some());

        // R13 FATAL-4: edits under an active ShadowProposalBranch must NOT emit premature live
        // `figsmith:mcp-doc-sync` commits onto the active doc!
        let syncs_before_shadow = synced.lock().unwrap().len();
        let shape_res = build_exec.execute_tool(
            "draw_shape",
            serde_json::json!({
                "documentId": "doc-local-1",
                "rev": 0,
                "nodeId": "box-1",
                "layerId": "main",
                "kind": "rect",
                "originMm": [10.0, 10.0],
                "widthMm": 20.0,
                "heightMm": 12.0,
                "radiusMm": 1.0,
                "fill": "#0072B2",
                "stroke": "#0F172A",
                "strokePt": 1.0
            }),
        );
        assert!(shape_res.ok, "{:?}", shape_res.error_message);
        assert_eq!(shape_res.new_rev, Some(1));
        assert_eq!(
            synced.lock().unwrap().len(),
            syncs_before_shadow,
            "shadowed edit must NOT emit premature live figsmith:mcp-doc-sync"
        );
        assert_eq!(build_exec.current_context().rev, 1);
        assert!(build_exec
            .current_context()
            .known_node_ids
            .iter()
            .any(|id| id == "box-1"));

        let reverted = handle
            .discard_shadow_proposal(&proposal.proposal_id, Some(1))
            .unwrap()
            .expect("expected rollback sync event");
        assert_eq!(reverted.document_id, "doc-local-1");
        assert_eq!(reverted.rev, 2, "discard must bump rev monotonically");
        assert!(!build_exec
            .current_context()
            .known_node_ids
            .iter()
            .any(|id| id == "box-1"));

        // Accept clears a subsequent proposal without reverting.
        let prop2 = handle.begin_shadow_proposal("doc-local-1").unwrap();
        assert!(handle.accept_shadow_proposal(&prop2.proposal_id));
        assert!(handle.get_shadow_proposal(&prop2.proposal_id).is_none());

        // Animate-scoped executor forbids build mutations and wrong documentId, allows motion tools.
        let anim_exec = handle.local_tool_executor(
            Some("doc-local-1".to_string()),
            true,
            PrivacyTier::MetricsOnlyRedaction,
        );
        let bad_tool = anim_exec.execute_tool(
            "delete_nodes",
            serde_json::json!({
                "documentId": "doc-local-1",
                "rev": 2,
                "nodeIds": ["panel-1"],
                "cascade": true
            }),
        );
        assert!(!bad_tool.ok);
        assert_eq!(bad_tool.output["code"], "FORBIDDEN");

        let wrong_doc = anim_exec.execute_tool(
            "configure_motion",
            serde_json::json!({
                "documentId": "other-doc",
                "rev": 2,
                "preset": "tweet-16x9",
                "durationS": 10.0,
                "seamlessLoop": true,
                "backdrop": "paper",
                "citation": null
            }),
        );
        assert!(!wrong_doc.ok);
        assert_eq!(wrong_doc.output["code"], "FORBIDDEN");

        let ok_motion = anim_exec.execute_tool(
            "configure_motion",
            serde_json::json!({
                "documentId": "doc-local-1",
                "rev": 2,
                "preset": "tweet-16x9",
                "durationS": 10.0,
                "seamlessLoop": true,
                "backdrop": "paper",
                "citation": null
            }),
        );
        assert!(ok_motion.ok, "{:?}", ok_motion.error_message);
        assert_eq!(ok_motion.new_rev, Some(3));

        // R-18 preview barrier hard-blocks render_preview_png when linked panel sensitivity is set.
        handle.set_document_sensitivity(DocumentSensitivity {
            has_linked_panel_node: true,
            ..Default::default()
        });
        let blocked_preview = build_exec.execute_tool(
            "render_preview_png",
            serde_json::json!({
                "documentId": "doc-local-1",
                "rev": 3,
                "maxDim": 768,
                "overlay": "none"
            }),
        );
        assert!(!blocked_preview.ok);
        assert_eq!(blocked_preview.output["code"], "PRIVACY_PIXEL_REDACTED");
        // Live syncs: create_journal_plate (1), discard_shadow_proposal (2), configure_motion (3)
        // (draw_shape was cleanly isolated by the active ShadowProposalBranch!).
        assert_eq!(synced.lock().unwrap().len(), 3);
        assert!(activities.lock().unwrap().len() >= 4);

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn escalated_min_privacy_tier_and_shadow_proposal_and_pin_safety() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        // Server privacy state is OpenLocalDefault, but client escalates request to MetricsOnlyRedaction.
        let privacy = PrivacyState::new(PrivacyTier::OpenLocalDefault);
        let mut handle = start_loopback_bridge(runtime_dir, 0, privacy).unwrap();

        let seed_exec = handle.local_tool_executor(None, false, PrivacyTier::OpenLocalDefault);
        for (doc_id, title) in [("doc-tab-a", "Tab A"), ("doc-tab-b", "Tab B")] {
            let res = seed_exec.execute_tool(
                "create_journal_plate",
                serde_json::json!({
                    "documentId": doc_id,
                    "title": title,
                    "preset": "nature-2col",
                    "heightMm": 100.0,
                    "rows": 1,
                    "cols": 2,
                    "marginMm": 4.0,
                    "gapMm": 3.0
                }),
            );
            assert!(res.ok, "{:?}", res.error_message);
        }

        // 1. P1-4: Client-escalated min_privacy_tier blocks render_preview_png under OpenLocalDefault
        //    AND sets harness `h.policy.metrics_only = true`.
        handle.set_document_sensitivity(DocumentSensitivity {
            has_raster_node: true,
            ..Default::default()
        });
        let escalated_exec = handle.local_tool_executor(
            Some("doc-tab-a".to_string()),
            false,
            PrivacyTier::MetricsOnlyRedaction,
        );
        let blocked = escalated_exec.execute_tool(
            "render_preview_png",
            serde_json::json!({
                "documentId": "doc-tab-a",
                "rev": 0,
                "maxDim": 768,
                "overlay": "none"
            }),
        );
        assert!(!blocked.ok);
        assert_eq!(blocked.output["code"], "PRIVACY_PIXEL_REDACTED");

        let summary_ok = escalated_exec.execute_tool(
            "get_scene_summary",
            serde_json::json!({ "documentId": "doc-tab-a", "rev": 0 }),
        );
        assert!(summary_ok.ok, "{:?}", summary_ok.error_message);
        assert!(
            handle.mcp_server.harness.lock().unwrap().policy.metrics_only,
            "escalated min_privacy_tier must propagate to h.policy.metrics_only"
        );

        // 2. P1-6: Build-mode pinned_document_id NEVER falls back to another open tab when pinned doc is absent.
        let missing_pin_exec = handle.local_tool_executor(
            Some("doc-closed-tab".to_string()),
            false,
            PrivacyTier::OpenLocalDefault,
        );
        let empty_ctx = missing_pin_exec.current_context();
        assert!(
            empty_ctx.document_id.is_empty(),
            "missing pinned doc must NOT fall back to another open tab, got '{}'",
            empty_ctx.document_id
        );
        assert!(empty_ctx.known_node_ids.is_empty());

        let cross_doc = missing_pin_exec.execute_tool(
            "draw_shape",
            serde_json::json!({
                "documentId": "doc-tab-b",
                "rev": 0,
                "nodeId": "sneaky-box",
                "layerId": "main",
                "kind": "rect",
                "originMm": [5.0, 5.0],
                "widthMm": 10.0,
                "heightMm": 10.0,
                "radiusMm": 0.0,
                "fill": "#0072B2",
                "stroke": "#0F172A",
                "strokePt": 1.0
            }),
        );
        assert!(!cross_doc.ok);
        assert_eq!(cross_doc.output["code"], "FORBIDDEN");

        // 3. P1-6: ShadowProposalBranch stale-rev conflict and missing-doc error keep proposal intact.
        let prop = handle.begin_shadow_proposal("doc-tab-a").unwrap();
        let draw_res = escalated_exec.execute_tool(
            "draw_shape",
            serde_json::json!({
                "documentId": "doc-tab-a",
                "rev": 0,
                "nodeId": "box-stale-test",
                "layerId": "main",
                "kind": "rect",
                "originMm": [5.0, 5.0],
                "widthMm": 10.0,
                "heightMm": 10.0,
                "radiusMm": 0.0,
                "fill": "#0072B2",
                "stroke": "#0F172A",
                "strokePt": 1.0
            }),
        );
        assert!(draw_res.ok, "{:?}", draw_res.error_message);
        // Current rev is now 1; discarding with stale expected_rev = Some(0) MUST return conflict
        // AND keep proposal stored in session.
        let stale_err = handle
            .discard_shadow_proposal(&prop.proposal_id, Some(0))
            .unwrap_err();
        assert!(
            stale_err.to_string().contains("REVISION_CONFLICT"),
            "expected REVISION_CONFLICT, got: {stale_err}"
        );
        assert!(
            handle.get_shadow_proposal(&prop.proposal_id).is_some(),
            "proposal must remain in session after failed discard"
        );

        // Missing document during discard returns explicit Err and retains proposal.
        let prop_b = handle.begin_shadow_proposal("doc-tab-b").unwrap();
        handle.mcp_server.harness.lock().unwrap().docs.remove("doc-tab-b");
        let missing_err = handle
            .discard_shadow_proposal(&prop_b.proposal_id, None)
            .unwrap_err();
        assert!(
            missing_err.to_string().contains("no longer loaded"),
            "expected missing document error, got: {missing_err}"
        );
        assert!(handle.get_shadow_proposal(&prop_b.proposal_id).is_some());

        // Matching expected_rev = Some(1) succeeds atomically and removes proposal from session.
        let ok_revert = handle
            .discard_shadow_proposal(&prop.proposal_id, Some(1))
            .unwrap()
            .expect("expected rollback event");
        assert_eq!(ok_revert.rev, 2);
        assert!(handle.get_shadow_proposal(&prop.proposal_id).is_none());

        // 4. P1-6: MAX_SHADOW_PROPOSALS_BYTES FIFO byte cap evicts oldest proposals cleanly.
        {
            let mut state = BridgeSessionState::default();
            let big_chunk = "x".repeat(25 * 1024 * 1024); // 25 MiB each; 3x = 75 MiB > 64 MiB cap
            for i in 0..3 {
                state.insert_shadow_proposal(ShadowProposalBranch {
                    proposal_id: format!("prop-big-{i}"),
                    document_id: "doc-big".to_string(),
                    base_rev: i,
                    base_doc_json: big_chunk.clone(),
                    created_at: "2026-12-26T00:00:00Z".to_string(),
                });
            }
            assert!(
                state.shadow_proposals_bytes <= MAX_SHADOW_PROPOSALS_BYTES,
                "shadow_proposals_bytes exceeded 64 MiB cap: {}",
                state.shadow_proposals_bytes
            );
            assert!(!state.shadow_proposals.contains_key("prop-big-0"));
            assert!(state.shadow_proposals.contains_key("prop-big-1"));
            assert!(state.shadow_proposals.contains_key("prop-big-2"));
        }

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn r13_major2_build_scope_token_isolates_mcp_blocks_disallowed_tools_outfile_and_expires() {
        let dir = tempdir().unwrap();
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::OpenLocalDefault);
        let mut handle = start_loopback_bridge(runtime_dir, 0, privacy).unwrap();
        let port = handle.info.port;
        let master = handle.handoff_token_for_test().to_string();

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

        // Seed two documents using master token: active `doc-active` and unrelated `doc-other`
        for did in ["doc-active", "doc-other"] {
            let body = serde_json::json!({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "create_journal_plate",
                    "arguments": {
                        "documentId": did,
                        "title": did,
                        "preset": "nature-2col",
                        "heightMm": 100.0,
                        "rows": 1,
                        "cols": 1,
                        "marginMm": 3.0,
                        "gapMm": 2.0
                    }
                }
            })
            .to_string();
            assert!(post_with(&master, "/mcp", &body).starts_with("HTTP/1.1 200 OK"));
        }

        let scoped_tok_str;
        {
            let build_tok = handle
                .register_build_scope(Some("doc-active".to_string()))
                .unwrap();
            scoped_tok_str = build_tok.token().to_string();
            assert_ne!(scoped_tok_str, master, "Build token must differ from master handoff_token");

            // 1. Blocked on sibling-peer endpoints (/api/biosuite/push, /api/biosuite/status, /ws)
            assert!(post_with(&scoped_tok_str, "/api/biosuite/push", "{}")
                .starts_with("HTTP/1.1 403 Forbidden"));
            let r_status = send_raw_http(
                port,
                &format!("GET /api/biosuite/status HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {scoped_tok_str}\r\nConnection: close\r\n\r\n"),
            );
            assert!(r_status.starts_with("HTTP/1.1 403 Forbidden"));

            // 2. tools/list excludes all 5 BUILD_MODE_DISALLOWED_MCP_TOOLS
            let r_list = post_with(
                &scoped_tok_str,
                "/mcp",
                r#"{"jsonrpc":"2.0","id":2,"method":"tools/list"}"#,
            );
            assert!(r_list.starts_with("HTTP/1.1 200 OK"));
            for banned in crate::copilot::BUILD_MODE_DISALLOWED_MCP_TOOLS {
                assert!(
                    !r_list.contains(&format!("\"name\":\"{banned}\"")),
                    "Build token tools/list must hide {banned}"
                );
            }

            // 3. Disallowed tools (e.g. save_document, link_biosuite_panel) rejected with 403
            let r_save = post_with(
                &scoped_tok_str,
                "/mcp",
                r#"{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"save_document","arguments":{"documentId":"doc-active","rev":0,"file":"evil.figsmith"}}}"#,
            );
            assert!(r_save.starts_with("HTTP/1.1 403 Forbidden"));

            // 4. preflight_report with outFile rejected with 403
            let r_outfile = post_with(
                &scoped_tok_str,
                "/mcp",
                r#"{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"preflight_report","arguments":{"documentId":"doc-active","rev":0,"outFile":"overwrite.json"}}}"#,
            );
            assert!(r_outfile.starts_with("HTTP/1.1 403 Forbidden"));

            // 5. Cross-document access to unrelated `doc-other` rejected with 403
            let r_cross = post_with(
                &scoped_tok_str,
                "/mcp",
                r#"{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"get_scene_summary","arguments":{"documentId":"doc-other","rev":0}}}"#,
            );
            assert!(r_cross.starts_with("HTTP/1.1 403 Forbidden"));

            // 6. Active document read AND new plate creation succeed
            let r_active = post_with(
                &scoped_tok_str,
                "/mcp",
                r#"{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"get_scene_summary","arguments":{"documentId":"doc-active","rev":0}}}"#,
            );
            assert!(r_active.starts_with("HTTP/1.1 200 OK"));

            let new_plate = serde_json::json!({
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {
                    "name": "create_journal_plate",
                    "arguments": {
                        "documentId": "doc-new-plate",
                        "title": "New Plate",
                        "preset": "nature-2col",
                        "heightMm": 100.0,
                        "rows": 1,
                        "cols": 1,
                        "marginMm": 3.0,
                        "gapMm": 2.0
                    }
                }
            })
            .to_string();
            assert!(post_with(&scoped_tok_str, "/mcp", &new_plate).starts_with("HTTP/1.1 200 OK"));
        }

        // 7. After drop, Build token is immediately revoked -> 401
        assert!(post_with(
            &scoped_tok_str,
            "/mcp",
            r#"{"jsonrpc":"2.0","id":8,"method":"tools/list"}"#,
        )
        .starts_with("HTTP/1.1 401 Unauthorized"));

        // 8. Expired TTL Build token rejected -> 401
        let expired_tok = handle
            .register_build_scope_with_ttl(Some("doc-active".to_string()), Duration::ZERO)
            .unwrap();
        assert!(post_with(
            expired_tok.token(),
            "/mcp",
            r#"{"jsonrpc":"2.0","id":9,"method":"tools/list"}"#,
        )
        .starts_with("HTTP/1.1 401 Unauthorized"));

        handle.shutdown_and_cleanup();
    }

    #[test]
    fn r13_major6_and_minor2_peer_discovery_and_ws_frame_hardening() {
        // 1. URL control characters rejected
        assert!(!validate_peer_loopback_url(
            "ws://127.0.0.1:47851/ws\r\nX-Inject: 1",
            47851
        ));
        assert!(!validate_peer_loopback_url("ws://127.0.0.1:47851/ws bad", 47851));
        assert!(!validate_peer_loopback_url("ws://127.0.0.1:80/ws", 80));

        // 2. Peer discovery checks 0600 mode, symlink refusal, 64 KiB cap, and live PID
        let dir = tempdir().unwrap();
        let peer_dir = dir.path().join(".pixelogy");
        fs::create_dir_all(&peer_dir).unwrap();
        let peer_file = peer_dir.join("desktop-runtime.json");
        let valid_json = serde_json::json!({
            "pid": std::process::id(),
            "port": 47851,
            "wsUrl": "ws://127.0.0.1:47851/ws",
            "protocols": ["biosuite-panel-pull-v1"]
        })
        .to_string();
        fs::write(&peer_file, &valid_json).unwrap();

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            // Group/world-readable 0644 MUST be rejected
            fs::set_permissions(&peer_file, fs::Permissions::from_mode(0o644)).unwrap();
            assert!(discover_biosuite_peer_at("pixelogy", 47851, &peer_file).is_none());

            // Owner-only 0600 with live current PID succeeds
            fs::set_permissions(&peer_file, fs::Permissions::from_mode(0o600)).unwrap();
            let discovered = discover_biosuite_peer_at("pixelogy", 47851, &peer_file)
                .expect("0600 peer file with live PID must succeed");
            assert_eq!(discovered.pid, std::process::id());
            assert_eq!(discovered.port, 47851);

            // Symlink leaf refused
            let sym_file = peer_dir.join("sym-runtime.json");
            std::os::unix::fs::symlink(&peer_file, &sym_file).unwrap();
            assert!(discover_biosuite_peer_at("pixelogy", 47851, &sym_file).is_none());

            // Oversized > 64 KiB file refused
            let big_file = peer_dir.join("big-runtime.json");
            let big_pad = " ".repeat((MAX_PEER_RUNTIME_BYTES as usize) + 128);
            fs::write(&big_file, format!("{big_pad}{valid_json}")).unwrap();
            fs::set_permissions(&big_file, fs::Permissions::from_mode(0o600)).unwrap();
            assert!(discover_biosuite_peer_at("pixelogy", 47851, &big_file).is_none());

            // Dead PID refused (u32::MAX / 99999999 not alive)
            let dead_file = peer_dir.join("dead-runtime.json");
            let dead_json = serde_json::json!({
                "pid": 4_194_300u32,
                "port": 47851,
                "wsUrl": "ws://127.0.0.1:47851/ws"
            })
            .to_string();
            fs::write(&dead_file, &dead_json).unwrap();
            fs::set_permissions(&dead_file, fs::Permissions::from_mode(0o600)).unwrap();
            if !figsmith_cli::biosuite_client::is_pid_alive(4_194_300) {
                assert!(discover_biosuite_peer_at("pixelogy", 47851, &dead_file).is_none());
            }
        }

        // 3. MINOR-2: WS upgrade requires Sec-WebSocket-Version: 13 and read_ws_frame rejects unmasked client frames
        let runtime_dir = dir.path().join(".figsmith");
        let privacy = PrivacyState::new(PrivacyTier::OpenLocalDefault);
        let mut handle = start_loopback_bridge(runtime_dir, 0, privacy).unwrap();
        let port = handle.info.port;
        let token = handle.handoff_token_for_test().to_string();

        // Missing Sec-WebSocket-Version -> 400 Bad Request
        let bad_ws_ver = send_raw_http(
            port,
            &format!(
                "GET /ws HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n\r\n"
            ),
        );
        assert!(bad_ws_ver.starts_with("HTTP/1.1 400 Bad Request"));

        // Unmasked client WS frame rejected cleanly by read_ws_frame
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let ws_test_port = listener.local_addr().unwrap().port();
        let sender = thread::spawn(move || {
            let mut client = TcpStream::connect(("127.0.0.1", ws_test_port)).unwrap();
            // FIN=1, text=0x1, MASK=0 (illegal!), len=2, payload="hi"
            client.write_all(&[0x81, 0x02, b'h', b'i']).unwrap();
        });
        let (mut srv_stream, _) = listener.accept().unwrap();
        let ws_err = read_ws_frame(&mut srv_stream).unwrap_err();
        assert_eq!(ws_err.kind(), ErrorKind::InvalidData);
        sender.join().unwrap();

        handle.shutdown_and_cleanup();
    }
}
