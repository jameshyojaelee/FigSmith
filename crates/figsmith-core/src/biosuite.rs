//! BioSuite bridge state (§6) and the R-18 privacy barrier (§7).
//!
//! * Runtime discovery descriptor parsers for pStash (`~/.pstash/ws-bridge.json`, 47821),
//!   FlowCyto (47831), SigCurve (47841), Pixelogy (47851) and FigSmith's own Runtime (47861).
//!   Parsing is pure (no filesystem/sockets) so it runs identically on wasm32; the native
//!   adapter reads files after owner/permission/symlink checks and passes bytes here.
//! * SHA-256 staleness verification of linked sources.
//! * 3-tier privacy shield: `open_local_default` < `metrics_only_redaction` <
//!   `airgapped_local_only`, composed by taking the strictest applicable restriction.

use serde::{Deserialize, Serialize};

use crate::error::{Failure, FailureCode};
use crate::schema::{
    is_valid_hash, App, FigSmithDocV1, HashHex, Id, Mime, SceneNode, Source, WellStatus,
};
use crate::sha256_hex;

/// Privacy tiers (§6 `Privacy`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Privacy {
    OpenLocalDefault,
    MetricsOnlyRedaction,
    AirgappedLocalOnly,
}

/// Active restriction set. Tiers compose; a tool argument can never relax them.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct PrivacyPolicy {
    pub metrics_only: bool,
    pub airgapped: bool,
}

impl PrivacyPolicy {
    /// Unset → open; OSI v2 aliases `summary_only` / `strict_offline` supported;
    /// malformed → fail closed to at least metrics_only_redaction (§7).
    pub fn from_config(raw: Option<&str>) -> PrivacyPolicy {
        let normalized = raw.map(|s| s.trim().to_ascii_lowercase());
        match normalized.as_deref() {
            None | Some("") | Some("open_local_default") => PrivacyPolicy::default(),
            Some("metrics_only_redaction") | Some("summary_only") | Some("summary-only") => {
                PrivacyPolicy {
                    metrics_only: true,
                    airgapped: false,
                }
            }
            Some("airgapped_local_only") | Some("strict_offline") | Some("strict-offline") => {
                PrivacyPolicy {
                    metrics_only: true,
                    airgapped: true,
                }
            }
            Some(_) => PrivacyPolicy {
                metrics_only: true,
                airgapped: false,
            },
        }
    }
    pub fn with(self, p: Privacy) -> PrivacyPolicy {
        match p {
            Privacy::OpenLocalDefault => self,
            Privacy::MetricsOnlyRedaction => PrivacyPolicy {
                metrics_only: true,
                ..self
            },
            Privacy::AirgappedLocalOnly => PrivacyPolicy {
                metrics_only: true,
                airgapped: true,
            },
        }
    }
    /// Compose two policies (union of restrictions).
    pub fn compose(self, o: PrivacyPolicy) -> PrivacyPolicy {
        PrivacyPolicy {
            metrics_only: self.metrics_only || o.metrics_only,
            airgapped: self.airgapped || o.airgapped,
        }
    }
    /// Strictest single tier label for summaries.
    pub fn label(self) -> Privacy {
        if self.airgapped {
            Privacy::AirgappedLocalOnly
        } else if self.metrics_only {
            Privacy::MetricsOnlyRedaction
        } else {
            Privacy::OpenLocalDefault
        }
    }
}

/// Why a document is pixel-sensitive under metrics_only_redaction.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Sensitivity {
    LinkedPanel(Id),
    RasterMedia(Id),
    BoundValues(Id),
    UserText(Id),
}

/// Scan the entire document — hidden, clipped, nested, off-page and unresolved content —
/// for anything that blocks pixel previews. V1 permits pure-vector previews only for
/// public schematic content without user text or bound values.
pub fn pixel_sensitivity(doc: &FigSmithDocV1) -> Vec<Sensitivity> {
    let mut out = Vec::new();
    for (id, n) in doc.all_nodes() {
        match n {
            SceneNode::LinkedPanel(_) => out.push(Sensitivity::LinkedPanel(id.clone())),
            SceneNode::Microplate(m)
                if m.source_id.is_some()
                    || m.wells.iter().any(|w| w.status == WellStatus::Ok) =>
            {
                out.push(Sensitivity::BoundValues(id.clone()))
            }
            SceneNode::Text(_) => out.push(Sensitivity::UserText(id.clone())),
            _ => {}
        }
    }
    for (id, s) in &doc.provenance {
        if s.history.iter().any(|e| e.media.mime == Mime::Png) {
            out.push(Sensitivity::RasterMedia(id.clone()));
        }
    }
    out
}

/// Gate for `render_preview_png` / `simulate_cvd_preview`, evaluated before decode, cache
/// lookup or renderer invocation. No crop/thumbnail/wireframe exception.
pub fn enforce_pixel_preview(doc: &FigSmithDocV1, policy: PrivacyPolicy) -> Result<(), Failure> {
    if (policy.metrics_only || policy.airgapped) && !pixel_sensitivity(doc).is_empty() {
        return Err(Failure::new(FailureCode::PrivacyPixelRedacted, ""));
    }
    if policy.airgapped {
        // Visual output only to explicitly approved, verified isolated local inference.
        return Err(Failure::new(FailureCode::PrivacyAirgapCloudCliBlocked, ""));
    }
    Ok(())
}

/// Gate for any outbound connection under airgapped_local_only: only literal loopback.
pub fn enforce_egress(policy: PrivacyPolicy, url: &str) -> Result<(), Failure> {
    if !policy.airgapped {
        return Ok(());
    }
    match parse_loopback_url(url) {
        Some(_) => Ok(()),
        None => Err(Failure::new(FailureCode::PrivacyAirgapCloudCliBlocked, "")),
    }
}

/// Loopback URL parts.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LoopbackUrl {
    pub scheme: String,
    pub host: String,
    pub port: u16,
    pub path: String,
}

/// Accept only `ws|http://127.0.0.1|[::1]|localhost:<port><path>`; reject userinfo, query,
/// fragment and any other host (no DNS resolution).
pub fn parse_loopback_url(url: &str) -> Option<LoopbackUrl> {
    let (scheme, rest) = url.split_once("://")?;
    if !matches!(scheme, "ws" | "http") || url.contains('?') || url.contains('#') {
        return None;
    }
    let (authority, path) = match rest.find('/') {
        Some(i) => (&rest[..i], &rest[i..]),
        None => (rest, "/"),
    };
    if authority.contains('@') {
        return None;
    }
    let (host, port) = if let Some(r) = authority.strip_prefix("[::1]:") {
        ("[::1]", r)
    } else {
        authority.rsplit_once(':')?
    };
    if !matches!(host, "127.0.0.1" | "[::1]" | "localhost") {
        return None;
    }
    if port.is_empty() || !port.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let port: u16 = port.parse().ok()?;
    if port == 0 {
        return None;
    }
    Some(LoopbackUrl {
        scheme: scheme.into(),
        host: host.into(),
        port,
        path: path.into(),
    })
}

// ---------------------------------------------------------------------------------------------
// Discovery
// ---------------------------------------------------------------------------------------------

/// BioSuite peer applications.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Peer {
    Pstash,
    Flowcyto,
    Sigcurve,
    Pixelogy,
    Figsmith,
}

impl Peer {
    /// Expected loopback port (§6 table, R-06).
    pub fn port(self) -> u16 {
        match self {
            Peer::Pstash => 47821,
            Peer::Flowcyto => 47831,
            Peer::Sigcurve => 47841,
            Peer::Pixelogy => 47851,
            Peer::Figsmith => crate::LOOPBACK_PORT,
        }
    }
    /// Home-relative discovery file.
    pub fn descriptor_path(self) -> &'static str {
        match self {
            Peer::Pstash => ".pstash/ws-bridge.json",
            Peer::Flowcyto => ".flowcyto/desktop-runtime.json",
            Peer::Sigcurve => ".sigcurve/desktop-runtime.json",
            Peer::Pixelogy => ".pixelogy/desktop-runtime.json",
            Peer::Figsmith => ".figsmith/desktop-runtime.json",
        }
    }
    pub fn app(self) -> Option<App> {
        match self {
            Peer::Pstash => Some(App::Pstash),
            Peer::Flowcyto => Some(App::Flowcyto),
            Peer::Sigcurve => Some(App::Sigcurve),
            Peer::Pixelogy => Some(App::Pixelogy),
            Peer::Figsmith => None,
        }
    }
    pub const ALL: [Peer; 5] = [
        Peer::Pstash,
        Peer::Flowcyto,
        Peer::Sigcurve,
        Peer::Pixelogy,
        Peer::Figsmith,
    ];
}

/// Normalized peer descriptor. The token is a credential: never log or serialize it.
#[derive(Clone, PartialEq, Eq)]
pub struct PeerDescriptor {
    pub peer: Peer,
    pub pid: u32,
    pub port: u16,
    pub ws_url: Option<String>,
    pub token: String,
    pub protocols: Vec<String>,
    pub privacy: Option<Privacy>,
}

impl std::fmt::Debug for PeerDescriptor {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("PeerDescriptor")
            .field("peer", &self.peer)
            .field("pid", &self.pid)
            .field("port", &self.port)
            .field("ws_url", &self.ws_url)
            .field("token", &"<redacted>")
            .field("protocols", &self.protocols)
            .finish()
    }
}

/// FigSmith's own `~/.figsmith/desktop-runtime.json` (§6 `Runtime`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Runtime {
    pub version: u32,
    pub app: String,
    pub app_version: String,
    pub pid: u32,
    pub started_at: String,
    pub ws_url: String,
    pub mcp_http_url: String,
    pub handoff_token: String,
    pub privacy_mode: Privacy,
    pub protocols: Vec<String>,
}

fn is_rfc3339_utc_seconds(s: &str) -> bool {
    let b = s.as_bytes();
    b.len() == 20
        && b[4] == b'-'
        && b[7] == b'-'
        && b[10] == b'T'
        && b[13] == b':'
        && b[16] == b':'
        && b[19] == b'Z'
        && [0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18]
            .iter()
            .all(|i| b[*i].is_ascii_digit())
}

fn ws_port_ok(_peer: Peer, ws: &str) -> Result<u16, Failure> {
    let u = parse_loopback_url(ws).ok_or_else(|| Failure::invalid("/wsUrl"))?;
    if u.port < 1024 || u.scheme != "ws" {
        return Err(Failure::invalid("/wsUrl"));
    }
    Ok(u.port)
}

fn obj(bytes: &[u8]) -> Result<serde_json::Map<String, serde_json::Value>, Failure> {
    match crate::canon::parse_strict(bytes) {
        Ok(serde_json::Value::Object(m)) => Ok(m),
        _ => Err(Failure::invalid("")),
    }
}

fn get_u32(m: &serde_json::Map<String, serde_json::Value>, k: &str) -> Result<u32, Failure> {
    m.get(k)
        .and_then(|v| v.as_u64())
        .filter(|v| *v > 0 && *v <= u32::MAX as u64)
        .map(|v| v as u32)
        .ok_or_else(|| Failure::invalid(format!("/{k}")))
}

fn get_str<'a>(
    m: &'a serde_json::Map<String, serde_json::Value>,
    k: &str,
) -> Result<&'a str, Failure> {
    m.get(k)
        .and_then(|v| v.as_str())
        .ok_or_else(|| Failure::invalid(format!("/{k}")))
}

fn protocols(m: &serde_json::Map<String, serde_json::Value>) -> Vec<String> {
    let mut v: Vec<String> = m
        .get("protocols")
        .and_then(|p| p.as_array())
        .map(|a| {
            a.iter()
                .filter_map(|x| x.as_str().map(str::to_owned))
                .collect()
        })
        .unwrap_or_default();
    v.sort();
    v.dedup();
    v
}

/// Parse a peer discovery file. Verifies literal loopback host and an unprivileged loopback port
/// (`1024..=65535`) dynamically from the runtime descriptor (`P0-FS-4`) rather than hardcoding a
/// single fallback-breaking port. (Owner, live-PID and permission checks belong to the native adapter.)
pub fn parse_descriptor(peer: Peer, bytes: &[u8]) -> Result<PeerDescriptor, Failure> {
    match peer {
        Peer::Pstash => {
            let m = obj(bytes)?;
            let port_u64 = m
                .get("port")
                .and_then(|v| v.as_u64())
                .ok_or_else(|| Failure::invalid("/port"))?;
            if !(1024..=u16::MAX as u64).contains(&port_u64) {
                return Err(Failure::invalid("/port"));
            }
            let port = port_u64 as u16;
            let token = get_str(&m, "token")?;
            if token.is_empty() {
                return Err(Failure::invalid("/token"));
            }
            Ok(PeerDescriptor {
                peer,
                pid: get_u32(&m, "pid")?,
                port,
                ws_url: Some(format!("ws://127.0.0.1:{port}/")),
                token: token.to_owned(),
                protocols: Vec::new(),
                privacy: None,
            })
        }
        Peer::Flowcyto | Peer::Sigcurve | Peer::Pixelogy => {
            let m = obj(bytes)?;
            match (peer, m.get("version")) {
                (Peer::Sigcurve, Some(serde_json::Value::String(v))) if v == "1" => {}
                (Peer::Pixelogy, Some(serde_json::Value::Number(n))) if n.as_u64() == Some(1) => {}
                (Peer::Flowcyto, Some(_)) | (Peer::Flowcyto, None) => {}
                _ => return Err(Failure::invalid("/version")),
            }
            let ws = get_str(&m, "wsUrl")?;
            let port = ws_port_ok(peer, ws)?;
            let token = get_str(&m, "handoffToken")?;
            if token.is_empty() {
                return Err(Failure::invalid("/handoffToken"));
            }
            let protocols = protocols(&m);
            if peer == Peer::Pixelogy && m.get("protocols").and_then(|p| p.as_array()).is_none() {
                return Err(Failure::invalid("/protocols"));
            }
            let privacy = m
                .get("privacyMode")
                .and_then(|v| serde_json::from_value::<Privacy>(v.clone()).ok());
            Ok(PeerDescriptor {
                peer,
                pid: get_u32(&m, "pid")?,
                port,
                ws_url: Some(ws.to_owned()),
                token: token.to_owned(),
                protocols,
                privacy,
            })
        }
        Peer::Figsmith => {
            let rt = parse_runtime(bytes)?;
            Ok(PeerDescriptor {
                peer,
                pid: rt.pid,
                port: peer.port(),
                ws_url: Some(rt.ws_url.clone()),
                token: rt.handoff_token.clone(),
                protocols: rt.protocols.clone(),
                privacy: Some(rt.privacy_mode),
            })
        }
    }
}

/// Parse and validate FigSmith's closed Runtime record.
pub fn parse_runtime(bytes: &[u8]) -> Result<Runtime, Failure> {
    let v = crate::canon::parse_strict(bytes).map_err(|_| Failure::invalid(""))?;
    let rt: Runtime = serde_json::from_value(v).map_err(|_| Failure::invalid(""))?;
    if rt.version != 1 || rt.app != "figsmith" {
        return Err(Failure::invalid("/app"));
    }
    if rt.ws_url != "ws://127.0.0.1:47861/ws" || rt.mcp_http_url != "http://127.0.0.1:47861/mcp" {
        return Err(Failure::invalid("/wsUrl"));
    }
    if !is_valid_hash(&rt.handoff_token) {
        return Err(Failure::invalid("/handoffToken"));
    }
    if !is_rfc3339_utc_seconds(&rt.started_at) {
        return Err(Failure::invalid("/startedAt"));
    }
    let mut sorted = rt.protocols.clone();
    sorted.sort();
    sorted.dedup();
    if sorted != rt.protocols {
        return Err(Failure::invalid("/protocols"));
    }
    Ok(rt)
}

/// Constant-time token comparison (bearer auth).
pub fn tokens_equal(a: &str, b: &str) -> bool {
    let (a, b) = (a.as_bytes(), b.as_bytes());
    let mut diff = (a.len() ^ b.len()) as u8;
    for i in 0..a.len().max(b.len()) {
        diff |= a.get(i).copied().unwrap_or(0) ^ b.get(i).copied().unwrap_or(0);
    }
    diff == 0
}

// ---------------------------------------------------------------------------------------------
// Staleness / link state
// ---------------------------------------------------------------------------------------------

/// §7 `LinkState`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum LinkState {
    Live,
    Cli,
    Cached,
    Stale,
    Missing,
    Blocked,
}

/// What the local adapter observed for a bound source file.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SourceObservation {
    /// Current source file digest and raw-input digests (sorted).
    Present {
        sha256: HashHex,
        raw_inputs: Vec<HashHex>,
    },
    /// File not found / not granted.
    Missing,
}

/// What the cache/bundle holds for the media digest.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MediaObservation {
    /// Bytes present and digest verified.
    Verified,
    /// Bytes present but digest differs (tampered or corrupt): quarantine.
    Mismatch,
    /// No renderable bytes.
    Missing,
}

/// Verify media bytes against the recorded digest.
pub fn observe_media(bytes: Option<&[u8]>, expected: &HashHex) -> MediaObservation {
    match bytes {
        None => MediaObservation::Missing,
        Some(b) if sha256_hex(b) == expected.as_str() => MediaObservation::Verified,
        Some(_) => MediaObservation::Mismatch,
    }
}

/// Staleness verdict for one binding.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Staleness {
    pub media: MediaObservation,
    pub source_missing: bool,
    pub source_changed: bool,
    pub raw_changed: bool,
}

impl Staleness {
    /// Offline link state (tier 3 semantics).
    pub fn link_state(&self) -> LinkState {
        match self.media {
            MediaObservation::Mismatch => LinkState::Blocked,
            MediaObservation::Missing => LinkState::Missing,
            MediaObservation::Verified if self.source_changed || self.raw_changed => {
                LinkState::Stale
            }
            MediaObservation::Verified => LinkState::Cached,
        }
    }
}

/// Compare the binding's driving evidence against observations.
pub fn check_staleness(
    source: &Source,
    obs: &SourceObservation,
    media: MediaObservation,
) -> Staleness {
    let ev = source.current();
    match (obs, ev) {
        (SourceObservation::Present { sha256, raw_inputs }, Some(ev)) => Staleness {
            media,
            source_missing: false,
            source_changed: sha256 != &ev.source_sha256,
            raw_changed: raw_inputs != &ev.raw_input_sha256s,
        },
        _ => Staleness {
            media,
            source_missing: true,
            source_changed: false,
            raw_changed: false,
        },
    }
}
