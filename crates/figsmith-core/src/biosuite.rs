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
    is_valid_hash, App, Evidence, FigSmithDocV1, HashHex, Id, Media, Mime, Modality, SceneNode,
    Source, WellStatus,
};
use crate::sha256_hex;

pub const MAX_BIOSUITE_TOKEN_LEN: usize = 512;
pub const OSI_HANDOFF_V2_SCHEMA: &str = "osi-handoff-v2";

/// Strict HTTP-header-safe bearer token check (`P0-FS-1`): non-empty, `<= 512` bytes, and
/// printable non-whitespace ASCII only (`0x21..=0x7E`), blocking `\r`, `\n`, control bytes, and spaces.
pub fn is_valid_biosuite_token(token: &str) -> bool {
    !token.is_empty()
        && token.len() <= MAX_BIOSUITE_TOKEN_LEN
        && token.bytes().all(|b| (0x21..=0x7E).contains(&b))
}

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
            SceneNode::DataPlot(_) | SceneNode::ParametricProtein(_) => {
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
            if !is_valid_biosuite_token(token) {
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
            if !is_valid_biosuite_token(token) {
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

/// Constant-time token comparison (bearer auth; full `usize` length check + `black_box`).
pub fn tokens_equal(a: &str, b: &str) -> bool {
    let (a, b) = (a.as_bytes(), b.as_bytes());
    let mut diff: usize = std::hint::black_box(a.len() ^ b.len());
    for i in 0..b.len() {
        let ab = if i < a.len() { a[i] } else { 0 };
        diff |= usize::from(std::hint::black_box(ab ^ b[i]));
    }
    std::hint::black_box(diff) == 0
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
            // Local file resolvers do not maintain BioSuite raw-input provenance graphs; when a
            // local source observation reports no raw inputs, do not emit spurious staleness
            // against recorded `raw_input_sha256s` while the primary source file is unchanged.
            raw_changed: if source.selector.app == App::Local && raw_inputs.is_empty() {
                false
            } else {
                raw_inputs != &ev.raw_input_sha256s
            },
        },
        _ => Staleness {
            media,
            source_missing: true,
            source_changed: false,
            raw_changed: false,
        },
    }
}

// ---------------------------------------------------------------------------------------------
// Closed `osi-handoff-v2` Envelope & Structured Panel Verification Summary (`P0-FS-1` + Loop 5)
// ---------------------------------------------------------------------------------------------

/// Closed `osi-handoff-v2` Vault envelope (`<Vault>/Handoff/<uuid>/envelope.json`).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OsiHandoffV2Envelope {
    pub schema_version: String,
    pub handoff_id: String,
    pub from_app: String,
    pub to_app: String,
    pub payload_contract: String,
    pub mime_type: String,
    pub label: String,
    pub artifact_id: String,
    pub file_name: String,
    pub size_bytes: u64,
    pub raw_sha256: String,
    #[serde(default)]
    pub clean_sha256: Option<String>,
    #[serde(default)]
    pub calibration: Option<OsiHandoffCalibration>,
    pub provenance: OsiHandoffProvenance,
    pub created_at_iso: String,
    #[serde(default)]
    pub style_contract: Option<OsiHandoffStyleContract>,
    #[serde(default)]
    pub consumed_at_iso: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OsiHandoffCalibration {
    #[serde(default)]
    pub um_per_px: Option<f64>,
    #[serde(default)]
    pub um_per_exported_px: Option<f64>,
    #[serde(default)]
    pub rendered_width_px: Option<u32>,
    #[serde(default)]
    pub rendered_height_px: Option<u32>,
    #[serde(default)]
    pub status: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OsiHandoffStyleContract {
    pub palette_id: String,
    pub font_floor_pt: f64,
    #[serde(default)]
    pub journal_preset: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OsiHandoffProvenance {
    pub source_sha256: String,
    #[serde(default)]
    pub raw_input_sha256s: Vec<String>,
    #[serde(default)]
    pub repro_script_sha256: Option<String>,
    #[serde(default)]
    pub run_id: Option<String>,
    #[serde(default)]
    pub design_ref: Option<String>,
}

/// How `cleanSha256` was verified during `osi-handoff-v2` panel ingestion.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CleanDigestStatus {
    /// Envelope declared `cleanSha256` and sanitized `clean_xml`/payload matched byte-for-byte.
    VerifiedDeclared,
    /// Envelope omitted `cleanSha256`; FigSmith computed it from firewall-sanitized bytes.
    ComputedOnIngest,
    /// Non-SVG contract (`osi.panel.png/1`, `osi.plate/1`) without separate `cleanSha256`.
    IdenticalToRaw,
}

/// Normalized calibration status surfaced in `OsiHandoffPanelVerificationSummary`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CalibrationVerificationStatus {
    Measured,
    Bound,
    Refused,
    Absent,
    Invalid,
}

/// Structured verification report emitted on `osi-handoff-v2` panel import / inspection.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct OsiHandoffPanelVerificationSummary {
    pub schema_version: String,
    pub handoff_id: String,
    pub artifact_id: String,
    pub from_app: String,
    pub to_app: String,
    pub payload_contract: String,
    pub mime_type: String,
    pub file_name: String,
    pub raw_bytes: u64,
    pub clean_bytes: u64,
    pub stripped_bytes: u64,
    pub raw_sha256: String,
    pub clean_sha256: String,
    pub raw_digest_verified: bool,
    pub clean_digest_status: CleanDigestStatus,
    pub firewall_sanitized: bool,
    pub native_px: Option<[u32; 2]>,
    pub effective_um_per_px: Option<f64>,
    pub calibration_status: CalibrationVerificationStatus,
    pub source_sha256: String,
    pub raw_input_count: usize,
    pub repro_script_present: bool,
}

/// Per-panel verification item inside a document-wide linked-panel summary.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LinkedPanelVerificationItem {
    pub node_id: Id,
    pub source_id: Id,
    pub producer_app: String,
    pub app_version: String,
    pub from_handoff_v2: bool,
    pub mime: Mime,
    pub media_sha256: HashHex,
    pub source_sha256: HashHex,
    pub raw_input_count: usize,
    pub native_px: Option<[u32; 2]>,
    pub um_per_px: Option<f64>,
    pub link_state: LinkState,
}

/// Document-wide verification roll-up across all linked panels / bound microplates.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DocumentPanelVerificationSummary {
    pub document_id: Id,
    pub total_bound_nodes: usize,
    pub handoff_v2_nodes: usize,
    pub verified_nodes: usize,
    pub stale_nodes: usize,
    pub missing_nodes: usize,
    pub blocked_tampered_nodes: usize,
    pub calibrated_nodes: usize,
    pub items: Vec<LinkedPanelVerificationItem>,
}

/// Validate a safe single-segment handoff payload filename (no path separators, leading dot,
/// control characters, or reserved envelope filenames).
pub fn is_valid_handoff_file_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 255
        && !name.starts_with('.')
        && !name.contains('/')
        && !name.contains('\\')
        && !name.contains(':')
        && !name.contains("..")
        && name != "envelope.json"
        && name != "handoff.json"
        && !name.bytes().any(|b| b < 0x20 || b == 0x7F)
}

/// Pure, wasm-compatible verifier for an `osi-handoff-v2` `envelope.json` + payload byte pair.
/// Enforces closed `#[serde(deny_unknown_fields)]` schema rules, exact `sizeBytes` + `rawSha256`,
/// SVG security firewall sanitization, `cleanSha256` verification, PNG pixel bounds, and returns
/// the structured [`OsiHandoffPanelVerificationSummary`].
pub fn verify_osi_handoff_v2_bytes(
    envelope_bytes: &[u8],
    raw_bytes: &[u8],
    require_declared_clean_sha256: bool,
) -> Result<
    (
        OsiHandoffV2Envelope,
        Evidence,
        Vec<u8>,
        OsiHandoffPanelVerificationSummary,
    ),
    Failure,
> {
    let strict_val =
        crate::canon::parse_strict(envelope_bytes).map_err(|_| Failure::invalid("/envelope.json"))?;
    let env: OsiHandoffV2Envelope =
        serde_json::from_value(strict_val).map_err(|_| Failure::invalid("/envelope.json"))?;

    if env.schema_version != OSI_HANDOFF_V2_SCHEMA {
        return Err(Failure::invalid("/schemaVersion"));
    }
    if env.handoff_id.trim().is_empty()
        || env.from_app.trim().is_empty()
        || env.to_app.trim().is_empty()
        || env.artifact_id.trim().is_empty()
        || env.created_at_iso.trim().is_empty()
    {
        return Err(Failure::invalid("/envelope.json"));
    }
    if !is_valid_handoff_file_name(&env.file_name) {
        return Err(Failure::invalid("/fileName"));
    }
    if !is_valid_hash(&env.raw_sha256) {
        return Err(Failure::invalid("/rawSha256"));
    }
    if let Some(csha) = &env.clean_sha256 {
        if !is_valid_hash(csha) {
            return Err(Failure::invalid("/cleanSha256"));
        }
    }

    let raw_sha = sha256_hex(raw_bytes);
    if raw_sha != env.raw_sha256 || raw_bytes.len() as u64 != env.size_bytes {
        return Err(Failure::new(FailureCode::HashMismatch, "/rawSha256"));
    }

    let (
        mime,
        final_bytes,
        clean_sha,
        native_px,
        firewall_sanitized,
        clean_digest_status,
        stripped_bytes,
    ) = match env.payload_contract.as_str() {
        "osi.panel.svg/1" | "osi.panel.svg-raster/1" => {
            if require_declared_clean_sha256 && env.clean_sha256.is_none() {
                return Err(Failure::invalid("/cleanSha256"));
            }
            let osi_clean = figsmith_svg::osi_canonical::checked_osi_svg_for_contract(
                raw_bytes,
                env.payload_contract.as_str(),
            )
            .map_err(|_| Failure::new(FailureCode::Forbidden, "/payload"))?;
            let clean = osi_clean.clean.clone().into_bytes();
            let csha = osi_clean.clean_sha256.clone();
            let sbytes = osi_clean.stripped_bytes as u64;
            let cstatus = match &env.clean_sha256 {
                Some(expected_clean) => {
                    if expected_clean != &csha {
                        return Err(Failure::new(FailureCode::HashMismatch, "/cleanSha256"));
                    }
                    CleanDigestStatus::VerifiedDeclared
                }
                None => CleanDigestStatus::ComputedOnIngest,
            };
            let svg_native_px = if env.payload_contract == "osi.panel.svg-raster/1" {
                if osi_clean.raster_dimensions.is_empty() {
                    return Err(Failure::invalid("/payload"));
                }
                if let Some(cal) = &env.calibration {
                    match (cal.rendered_width_px, cal.rendered_height_px) {
                        (Some(rw), Some(rh)) => {
                            if !osi_clean.raster_dimensions.contains(&[rw, rh]) {
                                return Err(Failure::invalid("/calibration/renderedWidthPx"));
                            }
                        }
                        (Some(rw), None) => {
                            if !osi_clean.raster_dimensions.iter().any(|[ew, _]| *ew == rw) {
                                return Err(Failure::invalid("/calibration/renderedWidthPx"));
                            }
                        }
                        (None, Some(rh)) => {
                            if !osi_clean.raster_dimensions.iter().any(|[_, eh]| *eh == rh) {
                                return Err(Failure::invalid("/calibration/renderedHeightPx"));
                            }
                        }
                        (None, None) => {}
                    }
                }
                match env.calibration.as_ref().and_then(|c| {
                    match (c.rendered_width_px, c.rendered_height_px) {
                        (Some(rw), Some(rh)) if rw > 0 && rh > 0 => Some([rw, rh]),
                        _ => None,
                    }
                }) {
                    Some(cal_px) => Some(cal_px),
                    None => osi_clean.primary_raster_px(),
                }
            } else {
                None
            };
            (Mime::Svg, clean, csha, svg_native_px, true, cstatus, sbytes)
        }
        "osi.panel.png/1" => {
            let (w, h) =
                crate::io::png_dimensions(raw_bytes).ok_or_else(|| Failure::invalid("/payload"))?;
            if w == 0 || h == 0 || (w as u64) * (h as u64) > crate::io::MAX_IMAGE_PIXELS {
                return Err(Failure::new(FailureCode::Limit, "/payload"));
            }
            let clean_png = figsmith_svg::firewall::validate_and_strip_png(raw_bytes)
                .map_err(|_| Failure::invalid("/payload"))?;
            if let Some(cal) = &env.calibration {
                if let Some(rw) = cal.rendered_width_px {
                    if rw != w {
                        return Err(Failure::invalid("/calibration/renderedWidthPx"));
                    }
                }
                if let Some(rh) = cal.rendered_height_px {
                    if rh != h {
                        return Err(Failure::invalid("/calibration/renderedHeightPx"));
                    }
                }
            }
            let clean_png_sha = sha256_hex(&clean_png);
            let stripped = raw_bytes.len().saturating_sub(clean_png.len()) as u64;
            let cstatus = match &env.clean_sha256 {
                Some(expected_clean) => {
                    if expected_clean != &clean_png_sha {
                        return Err(Failure::new(FailureCode::HashMismatch, "/cleanSha256"));
                    }
                    CleanDigestStatus::VerifiedDeclared
                }
                None if clean_png_sha == raw_sha => CleanDigestStatus::IdenticalToRaw,
                None => CleanDigestStatus::ComputedOnIngest,
            };
            (
                Mime::Png,
                clean_png,
                clean_png_sha,
                Some([w, h]),
                true,
                cstatus,
                stripped,
            )
        }
        "osi.plate/1" => {
            let _: serde_json::Value = crate::canon::parse_strict(raw_bytes)
                .map_err(|_| Failure::invalid("/payload"))?;
            let cstatus = match &env.clean_sha256 {
                Some(expected_clean) => {
                    if expected_clean != &raw_sha {
                        return Err(Failure::new(FailureCode::HashMismatch, "/cleanSha256"));
                    }
                    CleanDigestStatus::VerifiedDeclared
                }
                None => CleanDigestStatus::IdenticalToRaw,
            };
            (
                Mime::Json,
                raw_bytes.to_vec(),
                raw_sha.clone(),
                None,
                false,
                cstatus,
                0,
            )
        }
        _ => return Err(Failure::invalid("/payloadContract")),
    };

    if let Some(sc) = &env.style_contract {
        if sc.palette_id.trim().is_empty() {
            return Err(Failure::invalid("/styleContract/paletteId"));
        }
        if !(sc.font_floor_pt.is_finite() && sc.font_floor_pt >= 7.0) {
            return Err(Failure::invalid("/styleContract/fontFloorPt"));
        }
        if sc
            .journal_preset
            .as_deref()
            .is_some_and(|jp| jp.trim().is_empty())
        {
            return Err(Failure::invalid("/styleContract/journalPreset"));
        }
    }
    if env
        .provenance
        .run_id
        .as_deref()
        .is_some_and(|r| r.trim().is_empty())
    {
        return Err(Failure::invalid("/provenance/runId"));
    }
    if env
        .provenance
        .design_ref
        .as_deref()
        .is_some_and(|d| d.trim().is_empty())
    {
        return Err(Failure::invalid("/provenance/designRef"));
    }

    let (um_per_px, calibration_status) = match &env.calibration {
        None => (None, CalibrationVerificationStatus::Absent),
        Some(c) => {
            if c.rendered_width_px == Some(0) || c.rendered_height_px == Some(0) {
                return Err(Failure::invalid("/calibration"));
            }
            if let Some(v) = c.um_per_px {
                if !(v.is_finite() && v > 0.0) {
                    return Err(Failure::invalid("/calibration/umPerPx"));
                }
            }
            if let Some(v) = c.um_per_exported_px {
                if !(v.is_finite() && v > 0.0) {
                    return Err(Failure::invalid("/calibration/umPerExportedPx"));
                }
            }
            let eff = c
                .um_per_exported_px
                .or(c.um_per_px)
                .filter(|v| v.is_finite() && *v > 0.0);
            let st = match c.status.as_deref() {
                Some("measured") => {
                    if eff.is_none() {
                        return Err(Failure::invalid("/calibration"));
                    }
                    CalibrationVerificationStatus::Measured
                }
                Some("bound") => {
                    if eff.is_none() {
                        return Err(Failure::invalid("/calibration"));
                    }
                    CalibrationVerificationStatus::Bound
                }
                Some("refused") => {
                    if c.um_per_px.is_some() || c.um_per_exported_px.is_some() {
                        return Err(Failure::invalid("/calibration"));
                    }
                    CalibrationVerificationStatus::Refused
                }
                None if eff.is_some() => CalibrationVerificationStatus::Measured,
                None => CalibrationVerificationStatus::Absent,
                Some(_) => return Err(Failure::invalid("/calibration/status")),
            };
            let usable_um = match st {
                CalibrationVerificationStatus::Measured | CalibrationVerificationStatus::Bound => {
                    eff
                }
                _ => None,
            };
            (usable_um, st)
        }
    };

    let source_sha256 = HashHex::new(env.provenance.source_sha256.clone())
        .map_err(|_| Failure::invalid("/provenance/sourceSha256"))?;
    let mut raw_input_sha256s = Vec::with_capacity(env.provenance.raw_input_sha256s.len());
    for h in &env.provenance.raw_input_sha256s {
        raw_input_sha256s.push(
            HashHex::new(h.clone()).map_err(|_| Failure::invalid("/provenance/rawInputSha256s"))?,
        );
    }
    let repro_script_sha256 = env
        .provenance
        .repro_script_sha256
        .as_ref()
        .map(|h| {
            HashHex::new(h.clone()).map_err(|_| Failure::invalid("/provenance/reproScriptSha256"))
        })
        .transpose()?;

    let raw_bytes_len = raw_bytes.len() as u64;
    let clean_bytes_len = final_bytes.len() as u64;
    let summary = OsiHandoffPanelVerificationSummary {
        schema_version: env.schema_version.clone(),
        handoff_id: env.handoff_id.clone(),
        artifact_id: env.artifact_id.clone(),
        from_app: env.from_app.clone(),
        to_app: env.to_app.clone(),
        payload_contract: env.payload_contract.clone(),
        mime_type: env.mime_type.clone(),
        file_name: env.file_name.clone(),
        raw_bytes: raw_bytes_len,
        clean_bytes: clean_bytes_len,
        stripped_bytes,
        raw_sha256: raw_sha,
        clean_sha256: clean_sha.clone(),
        raw_digest_verified: true,
        clean_digest_status,
        firewall_sanitized,
        native_px,
        effective_um_per_px: um_per_px,
        calibration_status,
        source_sha256: source_sha256.as_str().to_owned(),
        raw_input_count: raw_input_sha256s.len(),
        repro_script_present: repro_script_sha256.is_some(),
    };

    let evidence = Evidence {
        source_sha256,
        raw_input_sha256s,
        repro_script_sha256,
        app_version: format!("osi-handoff-v2:{}", env.from_app),
        modality: if mime == Mime::Png {
            Modality::Other
        } else {
            Modality::Plot
        },
        audit: None,
        media: Media {
            mime,
            sha256: HashHex::new(clean_sha).map_err(|_| Failure::invalid("/cleanSha256"))?,
            bytes: clean_bytes_len,
            native_px,
            um_per_px,
            embedded_bar_verified: false,
        },
    };

    Ok((env, evidence, final_bytes, summary))
}

/// Build a deterministic document-wide verification summary across all linked panels and bound
/// microplates in `doc`, evaluating cache digest integrity and upstream staleness when `sources`
/// is supplied.
pub fn summarize_document_linked_panels(
    doc: &FigSmithDocV1,
    sources: Option<&dyn crate::auditor::SourceResolver>,
) -> DocumentPanelVerificationSummary {
    let mut items = Vec::new();
    let mut handoff_v2_nodes = 0usize;
    let mut verified_nodes = 0usize;
    let mut stale_nodes = 0usize;
    let mut missing_nodes = 0usize;
    let mut blocked_tampered_nodes = 0usize;
    let mut calibrated_nodes = 0usize;

    for (nid, node) in &doc.nodes {
        let source_id = match node {
            SceneNode::LinkedPanel(p) => p.source_id.clone(),
            SceneNode::Microplate(m) => match &m.source_id {
                Some(sid) => sid.clone(),
                None => continue,
            },
            _ => continue,
        };
        let Some(src) = doc.provenance.get(&source_id) else {
            continue;
        };
        let Some(ev) = src.current() else {
            continue;
        };
        let from_handoff_v2 = ev.app_version.starts_with("osi-handoff-v2:");
        if from_handoff_v2 {
            handoff_v2_nodes += 1;
        }
        if ev.media.um_per_px.is_some_and(|u| u.is_finite() && u > 0.0) {
            calibrated_nodes += 1;
        }
        let link_state = match sources {
            Some(res) => {
                let media_obs = res.media(&ev.media.sha256);
                let src_obs = res.source(&src.selector);
                check_staleness(src, &src_obs, media_obs).link_state()
            }
            None => LinkState::Cached,
        };
        match link_state {
            LinkState::Live | LinkState::Cli | LinkState::Cached => verified_nodes += 1,
            LinkState::Stale => stale_nodes += 1,
            LinkState::Missing => missing_nodes += 1,
            LinkState::Blocked => blocked_tampered_nodes += 1,
        }
        items.push(LinkedPanelVerificationItem {
            node_id: nid.clone(),
            source_id,
            producer_app: src.selector.app.as_str().to_owned(),
            app_version: ev.app_version.clone(),
            from_handoff_v2,
            mime: ev.media.mime,
            media_sha256: ev.media.sha256.clone(),
            source_sha256: ev.source_sha256.clone(),
            raw_input_count: ev.raw_input_sha256s.len(),
            native_px: ev.media.native_px,
            um_per_px: ev.media.um_per_px,
            link_state,
        });
    }

    DocumentPanelVerificationSummary {
        document_id: doc.document_id.clone(),
        total_bound_nodes: items.len(),
        handoff_v2_nodes,
        verified_nodes,
        stale_nodes,
        missing_nodes,
        blocked_tampered_nodes,
        calibrated_nodes,
        items,
    }
}
