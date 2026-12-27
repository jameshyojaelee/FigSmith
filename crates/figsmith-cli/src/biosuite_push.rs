//! Hardened BioSuite & `osi-handoff-v2` loopback HTTP admission + panel push verifier
//! (`Rulings R-06, R-16, R-18`, `SCENE_SCHEMA_V1.md §6`).
//!
//! Shared between headless `figsmith mcp http` (`:47862`) and Desktop Tauri `bridge.rs` (`:47861`):
//! 1. Branchless constant-time Bearer token verification (zero length short-circuit, zero `u8`
//!    length truncation, strict printable-ASCII header hygiene blocking CRLF/control bytes).
//! 2. Pre-auth `Host` & `Origin` loopback admission (rejecting duplicate headers, `Origin: null`,
//!    control bytes/CRLF, port `0`, leading-zero ports, userinfo, paths, and lookalike domains).
//! 3. Closed-schema panel push validation (`#[serde(deny_unknown_fields)]`) requiring strict padded
//!    base64, mandatory raw SHA-256 + optional `cleanSha256` verification, PNG IHDR+IEND+64MP bounds,
//!    `figsmith_svg::firewall` sanitization, honest refusal of unimplemented push modes/contracts,
//!    and real `Branch::commit` scene validation before staging or reporting `"inserted"`.

use std::collections::{HashMap, VecDeque};
use std::sync::Mutex;

use base64::Engine as _;
use figsmith_core::biosuite::{
    is_valid_biosuite_token, OsiHandoffCalibration, OsiHandoffProvenance, OsiHandoffStyleContract,
    OSI_HANDOFF_V2_SCHEMA,
};
use figsmith_core::canon::round_dp;
use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_core::schema::{
    is_valid_hash, is_valid_id, is_valid_workspace_file, App, Evidence, HashHex, Id,
    LinkedPanelNode, Media, Mime, Modality, RenderFormat, RenderSpec, SceneNode, Selector,
    SelectorKind, Source, MAX_ABS_MM, MAX_INT,
};
use figsmith_core::sha256_hex;
use serde::{Deserialize, Serialize};
use serde_json::json;

use crate::tools::Harness;

pub const MAX_PUSH_REQUEST_BYTES: usize = 47 * 1024 * 1024;
pub const MAX_DECODED_MEDIA_BYTES: usize = 32 * 1024 * 1024;
pub const MAX_PUSH_REPLAYS: usize = 256;

const PNG_MAGIC: [u8; 8] = [0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A];
const PNG_IEND_CHUNK: [u8; 12] = [0, 0, 0, 0, b'I', b'E', b'N', b'D', 0xAE, 0x42, 0x60, 0x82];

/// Branchless constant-time byte slice equality whose loop count depends ONLY on `expected.len()`
/// (no early return on length mismatch, no `u8` length XOR truncation, `black_box` barrier).
pub fn constant_time_eq(provided: &[u8], expected: &[u8]) -> bool {
    let mut diff: usize = std::hint::black_box(provided.len() ^ expected.len());
    for i in 0..expected.len() {
        let pb = if i < provided.len() { provided[i] } else { 0 };
        diff |= usize::from(std::hint::black_box(pb ^ expected[i]));
    }
    std::hint::black_box(diff) == 0
}

/// Verify a single `Authorization: Bearer <token>` header value in constant time while enforcing
/// strict HTTP header token hygiene (`0x21..=0x7E`, `<= 512` bytes, no `\r`/`\n`/spaces).
pub fn verify_bearer_auth_header(auth_headers: &[&str], expected_token: &str) -> bool {
    if auth_headers.len() != 1 || !is_valid_biosuite_token(expected_token) {
        return false;
    }
    let raw = auth_headers[0];
    if raw.bytes().any(|b| b < 0x20 || b == 0x7F) {
        return false;
    }
    let Some(provided) = raw.strip_prefix("Bearer ") else {
        // Burn constant-time work against `expected_token` so prefix failure doesn't leak length.
        let _ = constant_time_eq(raw.as_bytes(), expected_token.as_bytes());
        return false;
    };
    let eq = constant_time_eq(provided.as_bytes(), expected_token.as_bytes());
    let valid_chars = is_valid_biosuite_token(provided);
    eq && valid_chars
}

fn is_clean_header_token(s: &str) -> bool {
    !s.is_empty() && s.bytes().all(|b| (0x21..=0x7E).contains(&b))
}

fn is_valid_origin_port(port_str: &str) -> bool {
    !port_str.is_empty()
        && port_str.len() <= 5
        && !port_str.starts_with('0')
        && port_str.bytes().all(|b| b.is_ascii_digit())
        && port_str.parse::<u16>().is_ok_and(|p| p >= 1)
}

/// Strict pre-auth `Host` header validator (`SCENE_SCHEMA_V1.md §6`, `Ruling R-06`).
/// Accepts ONLY a single `Host` equal to `127.0.0.1:<port>`, `localhost:<port>`, or `[::1]:<port>`
/// with zero control characters or interior whitespace.
pub fn validate_loopback_host(host_headers: &[&str], bound_port: u16) -> bool {
    if bound_port == 0 || host_headers.len() != 1 {
        return false;
    }
    let raw = host_headers[0];
    if raw.bytes().any(|b| b < 0x20 || b == 0x7F || b == b'\r' || b == b'\n') {
        return false;
    }
    let host = raw.trim_matches(|c| c == ' ' || c == '\t');
    if !is_clean_header_token(host) {
        return false;
    }
    let lower = host.to_ascii_lowercase();
    lower == format!("127.0.0.1:{bound_port}")
        || lower == format!("localhost:{bound_port}")
        || lower == format!("[::1]:{bound_port}")
}

/// Strict pre-auth `Origin` header validator (`SCENE_SCHEMA_V1.md §6`, `Ruling R-06`).
/// Absent `Origin` is allowed for non-browser CLI/desktop peers; present `Origin` must be unique,
/// free of control characters / CRLF / whitespace, and match an exact allowlisted desktop or
/// loopback origin (rejecting `null`, port `0`, leading-zero ports, userinfo, paths, and
/// suffix-lookalike domains like `localhost.evil.com`).
pub fn validate_loopback_origin(origin_headers: &[&str]) -> bool {
    if origin_headers.is_empty() {
        return true;
    }
    if origin_headers.len() > 1 {
        return false;
    }
    let raw = origin_headers[0];
    if raw.bytes().any(|b| b < 0x20 || b == 0x7F || b == b'\r' || b == b'\n') {
        return false;
    }
    let trimmed = raw.trim_matches(|c| c == ' ' || c == '\t');
    if !is_clean_header_token(trimmed) || trimmed.eq_ignore_ascii_case("null") {
        return false;
    }
    if trimmed.contains('@') || trimmed.contains('?') || trimmed.contains('#') {
        return false;
    }
    let lower = trimmed.to_ascii_lowercase();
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
            return is_valid_origin_port(port_str);
        }
    }
    false
}

/// Closed-schema BioSuite / `osi-handoff-v2` push request (`POST /api/biosuite/push` & `/ws`).
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PushRequest {
    pub protocol: String,
    #[serde(default)]
    pub mode: Option<String>,
    pub request_id: String,
    pub document_id: String,
    pub base_rev: i64,
    pub node_id: String,
    pub layer_id: String,
    pub origin_mm: [f64; 2],
    pub panel: PushPanelPayload,
}

/// Closed-schema pushed panel payload supporting `SCENE_SCHEMA_V1 §6` `Transfer` and
/// `osi-handoff-v2` inline media contracts while rejecting unverified path-only/stub fields.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PushPanelPayload {
    #[serde(default)]
    pub body_base64: Option<String>,
    #[serde(default)]
    pub sha256: Option<String>,
    #[serde(default)]
    pub raw_sha256: Option<String>,
    #[serde(default)]
    pub clean_sha256: Option<String>,
    #[serde(default)]
    pub bytes: Option<u64>,
    #[serde(default)]
    pub size_bytes: Option<u64>,
    #[serde(default)]
    pub mime: Option<String>,
    #[serde(default)]
    pub mime_type: Option<String>,
    #[serde(default)]
    pub format: Option<String>,
    #[serde(default)]
    pub payload_contract: Option<String>,
    #[serde(default)]
    pub width_mm: Option<f64>,
    #[serde(default)]
    pub height_mm: Option<f64>,
    #[serde(default)]
    pub native_px: Option<[u32; 2]>,
    #[serde(default)]
    pub um_per_exported_px: Option<f64>,
    #[serde(default)]
    pub um_per_px: Option<f64>,
    #[serde(default, alias = "um_per_px")]
    pub pixel_size_um: Option<f64>,
    #[serde(default)]
    pub app: Option<App>,
    #[serde(default)]
    pub file: Option<String>,
    #[serde(default)]
    pub request_id: Option<String>,
    #[serde(default)]
    pub selector: Option<Selector>,
    #[serde(default)]
    pub render: Option<RenderSpec>,
    #[serde(default)]
    pub evidence: Option<Evidence>,
    #[serde(default)]
    pub calibration: Option<OsiHandoffCalibration>,
    #[serde(default)]
    pub provenance: Option<OsiHandoffProvenance>,
    #[serde(default)]
    pub style_contract: Option<OsiHandoffStyleContract>,
    #[serde(default)]
    pub schema_version: Option<String>,
    #[serde(default)]
    pub handoff_id: Option<String>,
    #[serde(default)]
    pub artifact_id: Option<String>,
    #[serde(default)]
    pub from_app: Option<String>,
    #[serde(default)]
    pub to_app: Option<String>,
    #[serde(default)]
    pub label: Option<String>,
    #[serde(default)]
    pub file_name: Option<String>,
    #[serde(default)]
    pub created_at_iso: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PushAck {
    pub request_id: String,
    pub document_id: String,
    pub rev: i64,
    pub node_id: String,
    pub status: String,
}

/// Bounded FIFO replay cache (`requestId -> (raw_request_sha256, PushAck)`).
#[derive(Debug, Default)]
pub struct PushReplayCache {
    entries: HashMap<String, (String, PushAck)>,
    order: VecDeque<String>,
}

impl PushReplayCache {
    pub fn get(&self, request_id: &str) -> Option<&(String, PushAck)> {
        self.entries.get(request_id)
    }

    pub fn insert(&mut self, request_id: String, digest: String, ack: PushAck) {
        if self.entries.len() >= MAX_PUSH_REPLAYS && !self.entries.contains_key(&request_id) {
            if let Some(oldest) = self.order.pop_front() {
                self.entries.remove(&oldest);
            }
        }
        if !self.entries.contains_key(&request_id) {
            self.order.push_back(request_id.clone());
        }
        self.entries.insert(request_id, (digest, ack));
    }
}

/// Outcome of processing a panel push request.
pub struct VerifiedPushOutcome {
    pub status_code: u16,
    pub status_line: &'static str,
    pub json_body: String,
    /// Populated ONLY when a brand-new panel mutation actually committed on the live document
    /// (never on replay hits or rejected requests).
    pub committed_sync: Option<(String, u32, String)>,
}

fn err_outcome(status_code: u16, status_line: &'static str, code: &str, msg: &str) -> VerifiedPushOutcome {
    VerifiedPushOutcome {
        status_code,
        status_line,
        json_body: json!({ "error": { "code": code, "message": msg } }).to_string(),
        committed_sync: None,
    }
}

fn validate_optional_dim(opt: Option<f64>, default_mm: f64) -> Result<f64, &'static str> {
    match opt {
        None => Ok(round_dp(default_mm, 3)),
        Some(v) => {
            if !v.is_finite() || !(0.001..=MAX_ABS_MM).contains(&v) {
                return Err("Panel widthMm/heightMm must be finite and within 0.001..=100000 mm");
            }
            Ok(round_dp(v, 3))
        }
    }
}

fn resolve_verified_calibration(panel: &PushPanelPayload) -> Result<Option<f64>, &'static str> {
    for raw in [panel.um_per_exported_px, panel.um_per_px, panel.pixel_size_um]
        .into_iter()
        .flatten()
    {
        if !raw.is_finite() || raw <= 0.0 {
            return Err("Panel pixel calibration must be finite and strictly positive");
        }
    }
    if let Some(ev) = &panel.evidence {
        if let Some(u) = ev.media.um_per_px {
            if !u.is_finite() || u <= 0.0 {
                return Err("Evidence media.umPerPx must be finite and strictly positive");
            }
        }
    }
    if let Some(cal) = &panel.calibration {
        if cal.rendered_width_px == Some(0) || cal.rendered_height_px == Some(0) {
            return Err("Calibration rendered pixel dimensions must be positive");
        }
        for u in [cal.um_per_exported_px, cal.um_per_px].into_iter().flatten() {
            if !u.is_finite() || u <= 0.0 {
                return Err("Calibration umPerPx/umPerExportedPx must be finite and positive");
            }
        }
        let eff = cal.um_per_exported_px.or(cal.um_per_px);
        return match cal.status.as_deref() {
            Some("measured") | Some("bound") => {
                if eff.is_none() {
                    return Err("Measured/bound calibration requires umPerPx or umPerExportedPx");
                }
                Ok(eff.map(|v| round_dp(v, 6)))
            }
            Some("refused") => {
                if eff.is_some() {
                    return Err("Refused calibration must not carry umPerPx");
                }
                Ok(None)
            }
            None => Ok(eff.map(|v| round_dp(v, 6))),
            Some(_) => Err("Unsupported calibration.status"),
        };
    }
    let direct = panel
        .um_per_exported_px
        .or(panel.um_per_px)
        .or(panel.pixel_size_um)
        .or_else(|| panel.evidence.as_ref().and_then(|e| e.media.um_per_px));
    Ok(direct.map(|v| round_dp(v, 6)))
}

/// Process a BioSuite / `osi-handoff-v2` panel push with full closed-schema, SHA-256 digest,
/// PNG structure, SVG security firewall, and live `Branch::commit` scene validation.
pub fn process_verified_panel_push(
    raw_body: &[u8],
    replays: &Mutex<PushReplayCache>,
    harness: &Mutex<Harness>,
) -> VerifiedPushOutcome {
    if raw_body.len() > MAX_PUSH_REQUEST_BYTES {
        return err_outcome(
            413,
            "413 Payload Too Large",
            "LIMIT",
            "Push payload exceeds 47 MiB cap",
        );
    }

    let strict_json = match figsmith_core::canon::parse_strict(raw_body) {
        Ok(v) => v,
        Err(e) => {
            return err_outcome(
                400,
                "400 Bad Request",
                "INVALID_INPUT",
                &format!("Invalid strict JSON push request: {e}"),
            );
        }
    };

    let req: PushRequest = match serde_json::from_value(strict_json) {
        Ok(r) => r,
        Err(e) => {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                &format!("Closed-schema PushRequest validation failed: {e}"),
            );
        }
    };

    if req.protocol != "figsmith-panel-push-v1" && req.protocol != OSI_HANDOFF_V2_SCHEMA {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "UNSUPPORTED_VERSION",
            "Unsupported push protocol; expected 'figsmith-panel-push-v1' or 'osi-handoff-v2'",
        );
    }

    // Honestly refuse any unimplemented push mode (never fake `inserted` or `baseRev + 1`!).
    if let Some(mode) = req.mode.as_deref() {
        if mode != "insert" {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "UNSUPPORTED_VERSION",
                "Unimplemented push mode; only verified 'insert' is supported",
            );
        }
    }

    if let Some(sv) = req.panel.schema_version.as_deref() {
        if sv != OSI_HANDOFF_V2_SCHEMA {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "UNSUPPORTED_VERSION",
                "Unsupported panel.schemaVersion",
            );
        }
    }

    if !is_valid_id(&req.request_id)
        || !is_valid_id(&req.document_id)
        || !is_valid_id(&req.node_id)
        || !is_valid_id(&req.layer_id)
    {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "INVALID_INPUT",
            "Invalid requestId, documentId, nodeId, or layerId",
        );
    }

    if let Some(inner_req_id) = req.panel.request_id.as_deref() {
        if inner_req_id != req.request_id {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "HASH_MISMATCH",
                "panel.requestId does not match outer requestId",
            );
        }
    }

    if req.base_rev < 0 || (req.base_rev as u64) > MAX_INT {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "INVALID_INPUT",
            "Invalid baseRev",
        );
    }

    if !req.origin_mm[0].is_finite()
        || !req.origin_mm[1].is_finite()
        || req.origin_mm[0].abs() > MAX_ABS_MM
        || req.origin_mm[1].abs() > MAX_ABS_MM
    {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "INVALID_INPUT",
            "originMm coordinates must be finite and within +/-100000 mm",
        );
    }
    let origin_mm = [round_dp(req.origin_mm[0], 3), round_dp(req.origin_mm[1], 3)];

    // Replay deduplication check (`SCENE_SCHEMA_V1 §6`).
    let request_digest = sha256_hex(raw_body);
    {
        let Ok(guard) = replays.lock() else {
            return err_outcome(
                503,
                "503 Service Unavailable",
                "UNAVAILABLE",
                "Replay cache lock poisoned",
            );
        };
        if let Some((prev_digest, prev_ack)) = guard.get(&req.request_id) {
            if constant_time_eq(prev_digest.as_bytes(), request_digest.as_bytes()) {
                return VerifiedPushOutcome {
                    status_code: 200,
                    status_line: "200 OK",
                    json_body: serde_json::to_string(prev_ack).unwrap_or_else(|_| "{}".to_owned()),
                    committed_sync: None,
                };
            }
            return err_outcome(
                409,
                "409 Conflict",
                "CONFLICT",
                "Conflicting payload for existing requestId",
            );
        }
    }

    // Honestly refuse unimplemented table/plate push contracts (plate data belongs in `create_microplate`).
    if matches!(
        req.panel.payload_contract.as_deref(),
        Some("osi.plate/1" | "osi.table/1" | "osi.table.measurements/1")
    ) || matches!(
        req.panel.mime.as_deref().or(req.panel.mime_type.as_deref()),
        Some("application/json" | "text/csv")
    ) || req.panel.format.as_deref() == Some("plate")
        || req
            .panel
            .render
            .as_ref()
            .is_some_and(|r| r.format == RenderFormat::Plate)
        || req
            .panel
            .evidence
            .as_ref()
            .is_some_and(|e| e.media.mime == Mime::Json)
    {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "UNSUPPORTED_VERSION",
            "Plate/table JSON push is not supported on /api/biosuite/push; use verified SVG/PNG panel contracts",
        );
    }

    if let Some(contract) = req.panel.payload_contract.as_deref() {
        if !matches!(
            contract,
            "osi.panel.svg/1" | "osi.panel.svg-raster/1" | "osi.panel.png/1"
        ) {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "UNSUPPORTED_VERSION",
                "Unsupported panel.payloadContract",
            );
        }
    }

    let Some(b64) = req
        .panel
        .body_base64
        .as_deref()
        .filter(|s| !s.is_empty())
    else {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "INVALID_INPUT",
            "Missing panel.bodyBase64 inline media payload; unverified stub/path pushes are refused",
        );
    };

    if b64.len() > (MAX_DECODED_MEDIA_BYTES / 3) * 4 + 4 {
        return err_outcome(
            413,
            "413 Payload Too Large",
            "LIMIT",
            "Encoded panel.bodyBase64 exceeds 32 MiB decoded media cap",
        );
    }

    // Require and validate declared raw SHA-256 digest(s) BEFORE accepting media!
    let ev_sha = req
        .panel
        .evidence
        .as_ref()
        .map(|e| e.media.sha256.as_str());
    let mut declared_raw_hashes: Vec<&str> = Vec::new();
    for h in [
        req.panel.sha256.as_deref(),
        req.panel.raw_sha256.as_deref(),
        ev_sha,
    ]
    .into_iter()
    .flatten()
    {
        if !is_valid_hash(h) {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Declared panel SHA-256 must be 64 lowercase hex digits",
            );
        }
        declared_raw_hashes.push(h);
    }
    if declared_raw_hashes.is_empty() {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "INVALID_INPUT",
            "Missing required panel SHA-256 digest (panel.sha256, panel.rawSha256, or panel.evidence.media.sha256)",
        );
    }
    let expected_raw_sha256 = declared_raw_hashes[0];
    if declared_raw_hashes
        .iter()
        .any(|h| !constant_time_eq(h.as_bytes(), expected_raw_sha256.as_bytes()))
    {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "HASH_MISMATCH",
            "Conflicting raw SHA-256 fields in panel payload",
        );
    }

    if let Some(csha) = req.panel.clean_sha256.as_deref() {
        if !is_valid_hash(csha) {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "panel.cleanSha256 must be 64 lowercase hex digits",
            );
        }
    }

    let decoded = match base64::engine::general_purpose::STANDARD.decode(b64) {
        Ok(d) if d.is_empty() => {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Decoded panel media must not be empty",
            );
        }
        Ok(d) if d.len() > MAX_DECODED_MEDIA_BYTES => {
            return err_outcome(
                413,
                "413 Payload Too Large",
                "LIMIT",
                "Decoded panel media exceeds 32 MiB cap",
            );
        }
        Err(_) => {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Invalid strict padded standard base64 in panel.bodyBase64",
            );
        }
        Ok(d) => d,
    };

    let actual_raw_sha256 = sha256_hex(&decoded);
    if !constant_time_eq(actual_raw_sha256.as_bytes(), expected_raw_sha256.as_bytes()) {
        return err_outcome(
            422,
            "422 Unprocessable Entity",
            "HASH_MISMATCH",
            "Decoded panel media SHA-256 does not match declared digest",
        );
    }

    for declared_len in [
        req.panel.bytes,
        req.panel.size_bytes,
        req.panel.evidence.as_ref().map(|e| e.media.bytes),
    ]
    .into_iter()
    .flatten()
    {
        if declared_len != decoded.len() as u64 {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "HASH_MISMATCH",
                "Decoded panel byte length does not match declared size",
            );
        }
    }

    let declared_mime = req
        .panel
        .mime
        .as_deref()
        .or(req.panel.mime_type.as_deref());
    let declared_fmt = req
        .panel
        .format
        .as_deref()
        .or_else(|| req.panel.render.as_ref().map(|r| r.format.as_str()));

    let (mime, clean_bytes, native_px) = if decoded.starts_with(&PNG_MAGIC) {
        if matches!(declared_mime, Some(m) if m != "image/png")
            || matches!(declared_fmt, Some(f) if f != "png")
            || matches!(
                req.panel.payload_contract.as_deref(),
                Some("osi.panel.svg/1" | "osi.panel.svg-raster/1")
            )
            || req
                .panel
                .evidence
                .as_ref()
                .is_some_and(|e| e.media.mime != Mime::Png)
        {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "PNG payload conflicts with declared non-PNG MIME/format/contract",
            );
        }
        let Some((w, h)) = figsmith_core::io::png_dimensions(&decoded) else {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Malformed PNG IHDR header",
            );
        };
        if w == 0 || h == 0 || !decoded.ends_with(&PNG_IEND_CHUNK) {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Malformed or truncated PNG stream (zero dimensions or missing IEND trailer)",
            );
        }
        if (w as u64) * (h as u64) > figsmith_core::io::MAX_IMAGE_PIXELS {
            return err_outcome(
                413,
                "413 Payload Too Large",
                "LIMIT",
                "PNG dimensions exceed 64 MP pixel cap",
            );
        }
        let Ok(clean_png) = figsmith_core::figsmith_svg::firewall::validate_and_strip_png(&decoded)
        else {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "PNG failed chunk CRC, APNG prohibition, or pixel stream verification",
            );
        };
        for npx in [
            req.panel.native_px,
            req.panel.evidence.as_ref().and_then(|e| e.media.native_px),
        ]
        .into_iter()
        .flatten()
        {
            if npx != [w, h] {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "INVALID_INPUT",
                    "PNG IHDR dimensions do not match declared nativePx",
                );
            }
        }
        if let Some(cal) = &req.panel.calibration {
            if let Some(rw) = cal.rendered_width_px {
                if rw != w {
                    return err_outcome(
                        422,
                        "422 Unprocessable Entity",
                        "INVALID_INPUT",
                        "PNG calibration.renderedWidthPx does not match PNG IHDR width",
                    );
                }
            }
            if let Some(rh) = cal.rendered_height_px {
                if rh != h {
                    return err_outcome(
                        422,
                        "422 Unprocessable Entity",
                        "INVALID_INPUT",
                        "PNG calibration.renderedHeightPx does not match PNG IHDR height",
                    );
                }
            }
        }
        let actual_clean_png_sha = sha256_hex(&clean_png);
        if let Some(csha) = req.panel.clean_sha256.as_deref() {
            if !constant_time_eq(csha.as_bytes(), actual_clean_png_sha.as_bytes()) {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "HASH_MISMATCH",
                    "Sanitized PNG cleanSha256 does not match declared cleanSha256",
                );
            }
        }
        (Mime::Png, clean_png, Some([w, h]))
    } else {
        if matches!(declared_mime, Some(m) if m != "image/svg+xml")
            || matches!(declared_fmt, Some(f) if f != "svg")
            || req.panel.payload_contract.as_deref() == Some("osi.panel.png/1")
            || req
                .panel
                .evidence
                .as_ref()
                .is_some_and(|e| e.media.mime != Mime::Svg)
        {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "SVG payload conflicts with declared non-SVG MIME/format/contract",
            );
        }
        for npx in [
            req.panel.native_px,
            req.panel.evidence.as_ref().and_then(|e| e.media.native_px),
        ]
        .into_iter()
        .flatten()
        {
            if npx[0] == 0 || npx[1] == 0 {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "INVALID_INPUT",
                    "SVG nativePx dimensions must be strictly positive",
                );
            }
        }
        let use_osi_canonical = req.protocol == OSI_HANDOFF_V2_SCHEMA
            || req.panel.schema_version.as_deref() == Some(OSI_HANDOFF_V2_SCHEMA)
            || req
                .panel
                .payload_contract
                .as_deref()
                .is_some_and(|c| c.starts_with("osi.panel.svg"));
        if use_osi_canonical {
            let contract = req
                .panel
                .payload_contract
                .as_deref()
                .unwrap_or("osi.panel.svg-raster/1");
            let Ok(osi_clean) = figsmith_core::figsmith_svg::osi_canonical::checked_osi_svg_for_contract(
                &decoded, contract,
            ) else {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "FORBIDDEN",
                    "Pushed SVG rejected by OSI v2 canonical SVG firewall",
                );
            };
            if let Some(expected_clean) = req.panel.clean_sha256.as_deref() {
                if !constant_time_eq(osi_clean.clean_sha256.as_bytes(), expected_clean.as_bytes()) {
                    return err_outcome(
                        422,
                        "422 Unprocessable Entity",
                        "HASH_MISMATCH",
                        "Sanitized SVG cleanSha256 does not match declared cleanSha256",
                    );
                }
            }
            let svg_native_px = if contract == "osi.panel.svg-raster/1" {
                if osi_clean.raster_dimensions.is_empty() {
                    return err_outcome(
                        422,
                        "422 Unprocessable Entity",
                        "INVALID_INPUT",
                        "osi.panel.svg-raster/1 payload must embed at least one valid raster <image>",
                    );
                }
                for npx in [
                    req.panel.native_px,
                    req.panel.evidence.as_ref().and_then(|e| e.media.native_px),
                ]
                .into_iter()
                .flatten()
                {
                    if !osi_clean.raster_dimensions.contains(&npx) {
                        return err_outcome(
                            422,
                            "422 Unprocessable Entity",
                            "INVALID_INPUT",
                            "Embedded raster dimensions do not match declared nativePx",
                        );
                    }
                }
                if let Some(cal) = &req.panel.calibration {
                    match (cal.rendered_width_px, cal.rendered_height_px) {
                        (Some(rw), Some(rh)) => {
                            if !osi_clean.raster_dimensions.contains(&[rw, rh]) {
                                return err_outcome(
                                    422,
                                    "422 Unprocessable Entity",
                                    "INVALID_INPUT",
                                    "Embedded raster dimensions do not match calibration.renderedWidthPx/renderedHeightPx",
                                );
                            }
                            if let Some(npx) = req.panel.native_px {
                                if npx != [rw, rh] {
                                    return err_outcome(
                                        422,
                                        "422 Unprocessable Entity",
                                        "INVALID_INPUT",
                                        "Declared nativePx conflicts with calibration.renderedWidthPx/renderedHeightPx",
                                    );
                                }
                            }
                        }
                        (Some(rw), None) => {
                            if !osi_clean.raster_dimensions.iter().any(|[ew, _]| *ew == rw) {
                                return err_outcome(
                                    422,
                                    "422 Unprocessable Entity",
                                    "INVALID_INPUT",
                                    "Embedded raster width does not match calibration.renderedWidthPx",
                                );
                            }
                        }
                        (None, Some(rh)) => {
                            if !osi_clean.raster_dimensions.iter().any(|[_, eh]| *eh == rh) {
                                return err_outcome(
                                    422,
                                    "422 Unprocessable Entity",
                                    "INVALID_INPUT",
                                    "Embedded raster height does not match calibration.renderedHeightPx",
                                );
                            }
                        }
                        (None, None) => {}
                    }
                }
                req.panel
                    .native_px
                    .filter(|px| px[0] > 0 && px[1] > 0)
                    .or_else(|| {
                        req.panel.calibration.as_ref().and_then(|c| {
                            match (c.rendered_width_px, c.rendered_height_px) {
                                (Some(rw), Some(rh)) if rw > 0 && rh > 0 => Some([rw, rh]),
                                _ => None,
                            }
                        })
                    })
                    .or_else(|| osi_clean.primary_raster_px())
            } else {
                None
            };
            (Mime::Svg, osi_clean.clean.into_bytes(), svg_native_px)
        } else {
            let Ok(svg_text) = std::str::from_utf8(&decoded) else {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "INVALID_INPUT",
                    "Unsupported binary media; expected valid PNG or UTF-8 SVG",
                );
            };
            let cfg = FirewallConfig {
                allow_embedded_raster: true,
                ..Default::default()
            };
            let Ok(prepass) = sanitize_and_validate(svg_text, &cfg) else {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "FORBIDDEN",
                    "Pushed SVG rejected by security firewall",
                );
            };
            let clean = prepass.clean_xml.into_bytes();
            let actual_clean_sha = sha256_hex(&clean);
            if let Some(expected_clean) = req.panel.clean_sha256.as_deref() {
                if !constant_time_eq(actual_clean_sha.as_bytes(), expected_clean.as_bytes()) {
                    return err_outcome(
                        422,
                        "422 Unprocessable Entity",
                        "HASH_MISMATCH",
                        "Sanitized SVG cleanSha256 does not match declared cleanSha256",
                    );
                }
            }
            (Mime::Svg, clean, None)
        }
    };

    let width_opt = req
        .panel
        .width_mm
        .or_else(|| req.panel.render.as_ref().map(|r| r.width_mm));
    let height_opt = req
        .panel
        .height_mm
        .or_else(|| req.panel.render.as_ref().map(|r| r.height_mm));
    let width_mm = match validate_optional_dim(width_opt, 60.0) {
        Ok(v) => v,
        Err(msg) => return err_outcome(422, "422 Unprocessable Entity", "INVALID_INPUT", msg),
    };
    let height_mm = match validate_optional_dim(height_opt, 40.0) {
        Ok(v) => v,
        Err(msg) => return err_outcome(422, "422 Unprocessable Entity", "INVALID_INPUT", msg),
    };
    let um_per_px = match resolve_verified_calibration(&req.panel) {
        Ok(v) => v,
        Err(msg) => return err_outcome(422, "422 Unprocessable Entity", "INVALID_INPUT", msg),
    };

    if let Some(sc) = &req.panel.style_contract {
        if sc.palette_id.trim().is_empty()
            || !sc.font_floor_pt.is_finite()
            || sc.font_floor_pt < 7.0
        {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Invalid panel.styleContract (requires non-empty paletteId and fontFloorPt >= 7.0)",
            );
        }
    }

    let app = if let Some(sel) = &req.panel.selector {
        sel.app.clone()
    } else if let Some(a) = &req.panel.app {
        a.clone()
    } else if let Some(from) = req.panel.from_app.as_deref() {
        match App::from_slug(from) {
            Ok(a) => a,
            Err(_) => {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "INVALID_INPUT",
                    "Invalid panel.fromApp studio slug",
                );
            }
        }
    } else {
        App::Local
    };

    let default_file = if mime == Mime::Png {
        "pushed-panel.png"
    } else {
        "pushed-panel.svg"
    };
    let file = match req
        .panel
        .selector
        .as_ref()
        .map(|s| s.file.as_str())
        .or(req.panel.file.as_deref())
        .or(req.panel.file_name.as_deref())
    {
        None => default_file.to_owned(),
        Some(f) if is_valid_workspace_file(f) => f.to_owned(),
        Some(_) => {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Invalid workspace-relative panel file path",
            );
        }
    };

    let clean_sha_str = sha256_hex(&clean_bytes);
    let Ok(clean_hash) = HashHex::new(clean_sha_str) else {
        return err_outcome(
            500,
            "500 Internal Server Error",
            "IO",
            "Failed to construct media digest",
        );
    };
    let source_hash = if let Some(prov) = &req.panel.provenance {
        let Ok(sh) = HashHex::new(prov.source_sha256.clone()) else {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                "INVALID_INPUT",
                "Invalid provenance.sourceSha256",
            );
        };
        sh
    } else if let Some(ev) = &req.panel.evidence {
        ev.source_sha256.clone()
    } else {
        HashHex::new(actual_raw_sha256).expect("verified 64-hex raw sha256")
    };

    let mut raw_input_hashes = Vec::new();
    if let Some(prov) = &req.panel.provenance {
        for h in &prov.raw_input_sha256s {
            let Ok(hh) = HashHex::new(h.clone()) else {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    "INVALID_INPUT",
                    "Invalid provenance.rawInputSha256s entry",
                );
            };
            raw_input_hashes.push(hh);
        }
    } else if let Some(ev) = &req.panel.evidence {
        raw_input_hashes = ev.raw_input_sha256s.clone();
    }

    let repro_script_sha256 = if let Some(prov) = &req.panel.provenance {
        match &prov.repro_script_sha256 {
            Some(s) => match HashHex::new(s.clone()) {
                Ok(hh) => Some(hh),
                Err(_) => {
                    return err_outcome(
                        422,
                        "422 Unprocessable Entity",
                        "INVALID_INPUT",
                        "Invalid provenance.reproScriptSha256",
                    );
                }
            },
            None => None,
        }
    } else {
        req.panel
            .evidence
            .as_ref()
            .and_then(|e| e.repro_script_sha256.clone())
    };

    let node_id = Id::new(req.node_id.clone()).expect("validated above");
    let layer_id = Id::new(req.layer_id.clone()).expect("validated above");
    let base_rev_u32 = req.base_rev as u32;

    // Validate live target document, base_rev, layer, and uniqueness BEFORE writing `.figsmith-cache`
    // and commit through the real `Branch::commit` scene validator!
    let (committed_rev, doc_json_opt) = {
        let Ok(mut h) = harness.lock() else {
            return err_outcome(
                503,
                "503 Service Unavailable",
                "UNAVAILABLE",
                "Harness lock poisoned",
            );
        };
        let preset = {
            let Some(branch) = h.docs.get(req.document_id.as_str()) else {
                return err_outcome(
                    404,
                    "404 Not Found",
                    "NOT_FOUND",
                    "Target document is not loaded in active FigSmith session",
                );
            };
            if branch.rev != base_rev_u32 {
                return VerifiedPushOutcome {
                    status_code: 409,
                    status_line: "409 Conflict",
                    json_body: json!({
                        "error": {
                            "code": "REVISION_CONFLICT",
                            "message": "baseRev does not match active document revision",
                            "rev": branch.rev
                        }
                    })
                    .to_string(),
                    committed_sync: None,
                };
            }
            if !branch.doc.layers.iter().any(|l| l.id == layer_id) {
                return err_outcome(
                    404,
                    "404 Not Found",
                    "NOT_FOUND",
                    "Target layerId not found in document",
                );
            }
            if branch.doc.nodes.contains_key(node_id.as_str()) {
                return err_outcome(
                    409,
                    "409 Conflict",
                    "CONFLICT",
                    "Target nodeId already exists in document",
                );
            }
            branch.doc.journal_preset
        };

        let selector = req.panel.selector.clone().unwrap_or(Selector {
            app: app.clone(),
            file,
            kind: if mime == Mime::Png {
                SelectorKind::Image
            } else {
                SelectorKind::Panel
            },
            key: node_id.clone(),
            artifact_id: req
                .panel
                .artifact_id
                .as_deref()
                .and_then(|a| Id::new(a).ok()),
        });
        let render_format = if mime == Mime::Png {
            RenderFormat::Png
        } else {
            RenderFormat::Svg
        };
        let dpi = req
            .panel
            .render
            .as_ref()
            .map(|r| r.dpi)
            .filter(|d| (1..=2400).contains(d))
            .unwrap_or(300);
        let app_version = if req.protocol == OSI_HANDOFF_V2_SCHEMA
            || req.panel.schema_version.as_deref() == Some(OSI_HANDOFF_V2_SCHEMA)
        {
            format!("osi-handoff-v2:{}", app.as_str())
        } else {
            format!("biosuite-push:{}", req.protocol)
        };
        let modality = req
            .panel
            .evidence
            .as_ref()
            .map(|e| e.modality)
            .unwrap_or(if mime == Mime::Png {
                Modality::Other
            } else {
                Modality::Plot
            });

        let source = Source {
            selector,
            render: RenderSpec {
                preset,
                width_mm,
                height_mm,
                dpi,
                format: render_format,
            },
            history: vec![Evidence {
                source_sha256: source_hash,
                raw_input_sha256s: raw_input_hashes,
                repro_script_sha256,
                app_version,
                modality,
                audit: req.panel.evidence.as_ref().and_then(|e| e.audit.clone()),
                media: Media {
                    mime,
                    sha256: clean_hash.clone(),
                    bytes: clean_bytes.len() as u64,
                    native_px,
                    um_per_px,
                    embedded_bar_verified: false,
                },
            }],
        };

        let node = SceneNode::LinkedPanel(LinkedPanelNode {
            id: node_id.clone(),
            name: node_id.as_str().to_owned(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            blend_mode: None,
            origin_mm,
            rotation_deg: 0.0,
            scale: 1.0,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            flip_x: false,
            flip_y: false,
            shadow: false,
            source_id: node_id.clone(),
            width_mm,
            height_mm,
            crop_rect: None,
            clip_shape: None,
            clip_radius_mm: None,
            zoom_source: None,
            visual_role: None,
            editorial_shader: None,
        });

        // Validate the candidate insertion on a scratch `Session` BEFORE touching `.figsmith-cache`
        // so failed scene validations never leave orphaned blobs or advance `branch.rev`!
        let ws = h.ws.clone();
        let Some(branch) = h.docs.get_mut(req.document_id.as_str()) else {
            return err_outcome(
                404,
                "404 Not Found",
                "NOT_FOUND",
                "Target document is not loaded in active FigSmith session",
            );
        };
        let mut scratch = match figsmith_core::commands::Session::open(branch.doc.clone()) {
            Ok(s) => s,
            Err(err) => {
                return err_outcome(
                    422,
                    "422 Unprocessable Entity",
                    err.code.as_str(),
                    "Active document failed scene validation",
                );
            }
        };
        if let Err(err) = scratch.insert_node(0, &layer_id, None, node.clone(), Some(source.clone())) {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                err.code.as_str(),
                "Panel insert rejected by scene validator",
            );
        }
        let Ok(staged_hash) = ws.cache_put(&clean_bytes) else {
            return err_outcome(
                500,
                "500 Internal Server Error",
                "IO",
                "Failed to stage verified panel media in workspace cache",
            );
        };
        debug_assert_eq!(staged_hash, clean_hash);
        if let Err(err) = branch.commit(base_rev_u32, &[], |s| {
            s.insert_node(0, &layer_id, None, node, Some(source))
        }) {
            return err_outcome(
                422,
                "422 Unprocessable Entity",
                err.code.as_str(),
                "Panel insert rejected by scene validator",
            );
        }
        debug_assert_eq!(branch.rev, base_rev_u32 + 1);

        let encoded_doc = figsmith_core::io::encode_plain(&branch.doc)
            .ok()
            .and_then(|b| String::from_utf8(b).ok());
        (branch.rev, encoded_doc)
    };

    let ack = PushAck {
        request_id: req.request_id.clone(),
        document_id: req.document_id.clone(),
        rev: committed_rev as i64,
        node_id: req.node_id,
        status: "inserted".to_owned(),
    };

    if let Ok(mut guard) = replays.lock() {
        guard.insert(req.request_id, request_digest, ack.clone());
    }

    VerifiedPushOutcome {
        status_code: 200,
        status_line: "200 OK",
        json_body: serde_json::to_string(&ack).unwrap_or_else(|_| "{}".to_owned()),
        committed_sync: doc_json_opt.map(|j| (req.document_id, committed_rev, j)),
    }
}
