//! Native BioSuite adapter (Scene §6): peer discovery with owner/permission/symlink checks,
//! loopback-only HTTP/1.1 `status` + `pull` with bearer auth, and full Transfer verification
//! (echoed selector/render, strict padded base64, media digest and size, PNG signature and
//! dimensions, SVG firewall, plate JSON shape) before anything is committed.
//!
//! No proxies, redirects or DNS: the socket address is the literal `127.0.0.1:<port>`.

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpStream};
use std::path::Path;
use std::time::Duration;

use base64::Engine as _;
pub use figsmith_core::biosuite::{
    is_valid_biosuite_token, is_valid_handoff_file_name, parse_descriptor,
    summarize_document_linked_panels, verify_osi_handoff_v2_bytes, CalibrationVerificationStatus,
    CleanDigestStatus, DocumentPanelVerificationSummary, LinkedPanelVerificationItem,
    OsiHandoffCalibration, OsiHandoffPanelVerificationSummary, OsiHandoffProvenance,
    OsiHandoffStyleContract, OsiHandoffV2Envelope, Peer, PeerDescriptor, OSI_HANDOFF_V2_SCHEMA,
};
use figsmith_core::schema::{App, Evidence, Mime, RenderSpec, Selector};
use figsmith_core::{sha256_hex, Failure, FailureCode};
use serde::{Deserialize, Serialize};

pub const PULL_PROTOCOL: &str = "biosuite-panel-pull-v1";
pub const MAX_ENVELOPE_BYTES: u64 = 64 * 1024;
const MAX_DESCRIPTOR_BYTES: u64 = 64 * 1024;
const MAX_MEDIA: usize = 32 * 1024 * 1024;
const MAX_TOTAL: usize = 47 * 1024 * 1024;

pub fn peer_for(app: &App) -> Option<Peer> {
    Some(match app {
        App::Pstash => Peer::Pstash,
        App::Flowcyto => Peer::Flowcyto,
        App::Sigcurve => Peer::Sigcurve,
        App::Pixelogy => Peer::Pixelogy,
        _ => return None,
    })
}

/// Verify that a discovered peer PID is actually alive before transmitting any bearer token
/// (`P0-FS-4`: prevents sending credentials to a stale-port squatter).
/// On Unix, `EPERM` from `kill(pid, 0)` means the process exists (`R14-m5`), while `pid == 0`
/// or `pid > i32::MAX` (which would cast to negative `pid_t` / process-group kill) is rejected.
pub fn is_pid_alive(pid: u32) -> bool {
    if pid == 0 {
        return false;
    }
    #[cfg(unix)]
    {
        let Ok(pid_t) = libc::pid_t::try_from(pid) else {
            return false;
        };
        if pid_t <= 0 {
            return false;
        }
        // SAFETY: `kill(pid_t, 0)` with positive `pid_t` performs an existence check only and delivers no signal.
        let rc = unsafe { libc::kill(pid_t, 0) };
        if rc == 0 {
            return true;
        }
        std::io::Error::last_os_error().raw_os_error() == Some(libc::EPERM)
    }
    #[cfg(not(unix))]
    {
        let _ = pid;
        true
    }
}

fn unavailable() -> Failure {
    Failure::new(FailureCode::Unavailable, "")
}

/// Read and verify a peer's discovery descriptor under `home`, checking `home`, intermediate
/// parent directories, and the leaf descriptor against symlinks (`O_NOFOLLOW | O_NONBLOCK`,
/// `<= 64 KiB`), owner/mode `0600`, live-PID verification (`P0-FS-4`), and header-safe tokens (`P0-FS-1`).
pub fn discover(peer: Peer, home: &Path) -> Result<PeerDescriptor, Failure> {
    let path = crate::workspace::Workspace::reject_symlinks_under(
        home,
        Path::new(peer.descriptor_path()),
        "/descriptor",
    )?;
    let f = crate::workspace::Workspace::open_regular_no_follow(&path, "/descriptor")
        .map_err(|e| match e.code {
            FailureCode::Forbidden => e,
            _ => unavailable(),
        })?;
    let md = f.metadata().map_err(|_| unavailable())?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let home_md = std::fs::symlink_metadata(home).map_err(|_| unavailable())?;
        if home_md.file_type().is_symlink() || !home_md.is_dir() {
            return Err(Failure::new(FailureCode::Forbidden, ""));
        }
        if md.uid() != home_md.uid() || md.mode() & 0o077 != 0 {
            return Err(Failure::new(FailureCode::Forbidden, ""));
        }
    }
    if md.len() > MAX_DESCRIPTOR_BYTES {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let mut bytes = Vec::with_capacity(md.len() as usize);
    f.take(MAX_DESCRIPTOR_BYTES + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| unavailable())?;
    if bytes.len() as u64 > MAX_DESCRIPTOR_BYTES {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let d = parse_descriptor(peer, &bytes)?;
    if d.port < 1024 {
        return Err(Failure::new(FailureCode::Forbidden, ""));
    }
    if !is_pid_alive(d.pid) {
        return Err(unavailable());
    }
    Ok(d)
}

/// Minimal HTTP/1.1 exchange over a literal loopback socket with defense-in-depth CRLF guard (`P0-FS-1`).
fn http(port: u16, method: &str, path: &str, token: &str, body: Option<&[u8]>) -> Result<(u16, Vec<u8>), Failure> {
    if !is_valid_biosuite_token(token)
        || method.is_empty()
        || !method.bytes().all(|b| b.is_ascii_uppercase())
        || path.is_empty()
        || !path.starts_with('/')
        || !path.bytes().all(|b| (0x21..=0x7E).contains(&b))
    {
        return Err(Failure::new(FailureCode::Forbidden, "/token"));
    }
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let mut s = TcpStream::connect_timeout(&addr, Duration::from_secs(2)).map_err(|_| unavailable())?;
    let _ = s.set_read_timeout(Some(Duration::from_secs(60)));
    let _ = s.set_write_timeout(Some(Duration::from_secs(10)));
    let body = body.unwrap_or(&[]);
    let head = format!(
        "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nAuthorization: Bearer {token}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        body.len()
    );
    s.write_all(head.as_bytes()).map_err(|_| unavailable())?;
    s.write_all(body).map_err(|_| unavailable())?;
    let mut buf = Vec::new();
    s.take(MAX_TOTAL as u64 + 65536)
        .read_to_end(&mut buf)
        .map_err(|_| unavailable())?;
    let split = buf
        .windows(4)
        .position(|w| w == b"\r\n\r\n")
        .ok_or_else(unavailable)?;
    let head = String::from_utf8_lossy(&buf[..split]).into_owned();
    let mut lines = head.split("\r\n");
    let status: u16 = lines
        .next()
        .and_then(|l| l.split(' ').nth(1))
        .and_then(|c| c.parse().ok())
        .ok_or_else(unavailable)?;
    let mut body = buf[split + 4..].to_vec();
    for l in lines {
        let lower = l.to_ascii_lowercase();
        if lower.starts_with("transfer-encoding:") && lower.contains("chunked") {
            return Err(unavailable());
        }
        if lower.starts_with("location:") {
            // Redirects are never followed.
            return Err(Failure::new(FailureCode::Forbidden, ""));
        }
        if let Some(v) = lower.strip_prefix("content-length:") {
            let n: usize = v.trim().parse().map_err(|_| unavailable())?;
            if n > body.len() {
                return Err(unavailable());
            }
            body.truncate(n);
        }
    }
    Ok((status, body))
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Pull {
    pub protocol: String,
    pub request_id: String,
    pub selector: Selector,
    pub render: RenderSpec,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Transfer {
    pub request_id: String,
    pub selector: Selector,
    pub render: RenderSpec,
    pub evidence: Evidence,
    pub body_base64: String,
}

/// A verified rendition ready to stage. For SVGs, `bytes` ALWAYS holds exclusively sanitized
/// `clean_xml` bytes (`P0-FS-2`), while `raw_sha256` and `clean_sha256` record both digests.
#[derive(Debug, Clone)]
pub struct Verified {
    pub evidence: Evidence,
    pub bytes: Vec<u8>,
    pub raw_sha256: String,
    pub clean_sha256: String,
}

/// Verify a Transfer against the request before commit.
pub fn verify_transfer(t: &Transfer, selector: &Selector, render: &RenderSpec) -> Result<Verified, Failure> {
    if &t.selector != selector || &t.render != render {
        return Err(Failure::new(FailureCode::HashMismatch, "/selector"));
    }
    if t.body_base64.len() > MAX_MEDIA / 3 * 4 + 4 {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let raw_bytes = base64::engine::general_purpose::STANDARD
        .decode(t.body_base64.as_bytes())
        .map_err(|_| Failure::invalid("/bodyBase64"))?;
    let raw_sha256 = sha256_hex(&raw_bytes);
    let m = &t.evidence.media;
    if raw_sha256 != m.sha256.as_str() || raw_bytes.len() as u64 != m.bytes {
        return Err(Failure::new(FailureCode::HashMismatch, "/evidence/media"));
    }
    let mut evidence = t.evidence.clone();
    let (bytes, clean_sha256) = match m.mime {
        Mime::Png => {
            let dims = figsmith_core::io::png_dimensions(&raw_bytes).ok_or_else(|| Failure::invalid("/evidence/media"))?;
            if Some([dims.0, dims.1]) != m.native_px
                || dims.0 as u64 * dims.1 as u64 > figsmith_core::io::MAX_IMAGE_PIXELS
            {
                return Err(Failure::invalid("/evidence/media/nativePx"));
            }
            (raw_bytes, raw_sha256.clone())
        }
        Mime::Svg => {
            let text = std::str::from_utf8(&raw_bytes).map_err(|_| Failure::invalid("/evidence/media"))?;
            let cfg = figsmith_core::figsmith_svg::firewall::FirewallConfig {
                allow_embedded_raster: true,
                ..Default::default()
            };
            let prepass = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(text, &cfg)
                .map_err(|_| Failure::new(FailureCode::Forbidden, "/evidence/media"))?;
            let clean_bytes = prepass.clean_xml.into_bytes();
            let clean_sha = sha256_hex(&clean_bytes);
            evidence.media.sha256 = figsmith_core::schema::HashHex::new(clean_sha.clone())
                .map_err(|_| Failure::invalid("/evidence/media"))?;
            evidence.media.bytes = clean_bytes.len() as u64;
            (clean_bytes, clean_sha)
        }
        Mime::Json => {
            let v: serde_json::Value = serde_json::from_slice(&raw_bytes).map_err(|_| Failure::invalid("/evidence/media"))?;
            let fmt = v["format"].as_u64().ok_or_else(|| Failure::invalid("/evidence/media"))?;
            if v["wells"].as_array().map(|w| w.len() as u64) != Some(fmt) {
                return Err(Failure::invalid("/evidence/media"));
            }
            (raw_bytes, raw_sha256.clone())
        }
    };
    Ok(Verified {
        evidence,
        bytes,
        raw_sha256,
        clean_sha256,
    })
}

/// Verify and ingest an `osi-handoff-v2` Vault handoff directory, sanitizing SVGs to `clean_xml`,
/// enforcing bounded `O_NOFOLLOW | O_NONBLOCK` non-symlink reads/writes, and writing
/// `<handoff_dir>/receipts/figsmith.json` atomically (`P0-FS-1`).
pub fn ingest_osi_handoff_v2(handoff_dir: &Path) -> Result<(OsiHandoffV2Envelope, Verified), Failure> {
    let (env, verified, _summary) =
        ingest_osi_handoff_v2_with_options(handoff_dir, false, true)?;
    Ok((env, verified))
}

/// Same as [`ingest_osi_handoff_v2`] while also returning the structured
/// [`OsiHandoffPanelVerificationSummary`].
pub fn ingest_osi_handoff_v2_with_summary(
    handoff_dir: &Path,
) -> Result<(OsiHandoffV2Envelope, Verified, OsiHandoffPanelVerificationSummary), Failure> {
    ingest_osi_handoff_v2_with_options(handoff_dir, false, true)
}

/// Configurable `osi-handoff-v2` verifier & ingester (`require_declared_clean_sha256` enforces
/// mandatory `cleanSha256` on SVG contracts; `write_receipt` controls `receipts/figsmith.json`).
pub fn ingest_osi_handoff_v2_with_options(
    handoff_dir: &Path,
    require_declared_clean_sha256: bool,
    write_receipt: bool,
) -> Result<(OsiHandoffV2Envelope, Verified, OsiHandoffPanelVerificationSummary), Failure> {
    let dir_md = std::fs::symlink_metadata(handoff_dir)
        .map_err(|_| Failure::new(FailureCode::NotFound, "/handoffDir"))?;
    if dir_md.file_type().is_symlink() || !dir_md.is_dir() {
        return Err(Failure::new(FailureCode::Forbidden, "/handoffDir"));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let euid = unsafe { libc::geteuid() };
        if dir_md.uid() != euid {
            return Err(Failure::new(FailureCode::Forbidden, "/handoffDir"));
        }
    }

    let env_path = crate::workspace::Workspace::reject_symlinks_under(
        handoff_dir,
        Path::new("envelope.json"),
        "/envelope.json",
    )?;
    let env_bytes = crate::workspace::Workspace::read_regular_no_follow_bounded(
        &env_path,
        MAX_ENVELOPE_BYTES,
        "/envelope.json",
    )?;

    // Parse closed envelope BEFORE accessing payload/<fileName> on disk.
    let strict_val = figsmith_core::canon::parse_strict(&env_bytes)
        .map_err(|_| Failure::invalid("/envelope.json"))?;
    let pre_env: OsiHandoffV2Envelope =
        serde_json::from_value(strict_val).map_err(|_| Failure::invalid("/envelope.json"))?;
    if pre_env.schema_version != OSI_HANDOFF_V2_SCHEMA {
        return Err(Failure::invalid("/schemaVersion"));
    }
    if !is_valid_handoff_file_name(&pre_env.file_name) {
        return Err(Failure::invalid("/fileName"));
    }

    let payload_dir = handoff_dir.join("payload");
    let payload_dir_md = std::fs::symlink_metadata(&payload_dir)
        .map_err(|_| Failure::new(FailureCode::NotFound, "/payload"))?;
    if payload_dir_md.file_type().is_symlink() || !payload_dir_md.is_dir() {
        return Err(Failure::new(FailureCode::Forbidden, "/payload"));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        if payload_dir_md.uid() != unsafe { libc::geteuid() } {
            return Err(Failure::new(FailureCode::Forbidden, "/payload"));
        }
    }

    let rel_payload = Path::new("payload").join(&pre_env.file_name);
    let payload_path = crate::workspace::Workspace::reject_symlinks_under(
        handoff_dir,
        &rel_payload,
        "/payload",
    )?;
    let raw_bytes = crate::workspace::Workspace::read_regular_no_follow_bounded(
        &payload_path,
        MAX_MEDIA as u64,
        "/payload",
    )?;

    let (env, evidence, final_bytes, summary) = verify_osi_handoff_v2_bytes(
        &env_bytes,
        &raw_bytes,
        require_declared_clean_sha256,
    )?;

    if write_receipt {
        let receipts_dir = handoff_dir.join("receipts");
        match std::fs::symlink_metadata(&receipts_dir) {
            Ok(rmd) => {
                if rmd.file_type().is_symlink() || !rmd.is_dir() {
                    return Err(Failure::new(FailureCode::Forbidden, "/receipts"));
                }
                #[cfg(unix)]
                {
                    use std::os::unix::fs::MetadataExt;
                    if rmd.uid() != unsafe { libc::geteuid() } {
                        return Err(Failure::new(FailureCode::Forbidden, "/receipts"));
                    }
                }
            }
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
                crate::workspace::create_private_dir(&receipts_dir)
                    .map_err(|_| Failure::new(FailureCode::Forbidden, "/receipts"))?;
            }
            Err(_) => return Err(Failure::new(FailureCode::Io, "/receipts")),
        }

        let receipt_path = receipts_dir.join("figsmith.json");
        if let Ok(fmd) = std::fs::symlink_metadata(&receipt_path) {
            if fmd.file_type().is_symlink() || !fmd.is_file() {
                return Err(Failure::new(FailureCode::Forbidden, "/receipts/figsmith.json"));
            }
        }
        let receipt = serde_json::json!({
            "consumer": "figsmith",
            "handoffId": env.handoff_id,
            "artifactId": env.artifact_id,
            "rawSha256": summary.raw_sha256,
            "cleanSha256": summary.clean_sha256,
            "status": "accepted",
            "verification": summary,
        });
        let bytes = serde_json::to_vec_pretty(&receipt)
            .map_err(|_| Failure::new(FailureCode::Io, "/receipts/figsmith.json"))?;
        crate::workspace::atomic_write_private(&receipt_path, &bytes)
            .map_err(|_| Failure::new(FailureCode::Forbidden, "/receipts/figsmith.json"))?;
    }

    let raw_sha = summary.raw_sha256.clone();
    let clean_sha = summary.clean_sha256.clone();
    Ok((
        env,
        Verified {
            evidence,
            bytes: final_bytes,
            raw_sha256: raw_sha,
            clean_sha256: clean_sha,
        },
        summary,
    ))
}

/// Tier 1: authenticated capability pull from a discovered, advertising producer.
pub fn pull(home: &Path, selector: &Selector, render: &RenderSpec, request_id: &str) -> Result<Verified, Failure> {
    let peer = peer_for(&selector.app).ok_or_else(unavailable)?;
    let d = discover(peer, home)?;
    let (st, body) = http(d.port, "GET", "/api/biosuite/status", &d.token, None)?;
    if st != 200 {
        return Err(unavailable());
    }
    let status: serde_json::Value = serde_json::from_slice(&body).map_err(|_| unavailable())?;
    let advertises = status["protocols"]
        .as_array()
        .is_some_and(|a| a.iter().any(|p| p == PULL_PROTOCOL));
    if !advertises {
        return Err(unavailable());
    }
    let req = Pull {
        protocol: PULL_PROTOCOL.into(),
        request_id: request_id.into(),
        selector: selector.clone(),
        render: render.clone(),
    };
    let body = serde_json::to_vec(&req).map_err(|_| Failure::new(FailureCode::Io, ""))?;
    let (st, resp) = http(d.port, "POST", "/api/biosuite/pull", &d.token, Some(&body))?;
    match st {
        200 => {}
        403 | 401 => return Err(Failure::new(FailureCode::Forbidden, "")),
        404 => return Err(Failure::new(FailureCode::NotFound, "/selector")),
        _ => return Err(unavailable()),
    }
    let t: Transfer = serde_json::from_slice(&resp).map_err(|_| Failure::invalid(""))?;
    if t.request_id != request_id {
        return Err(Failure::new(FailureCode::HashMismatch, "/requestId"));
    }
    verify_transfer(&t, selector, render)
}
