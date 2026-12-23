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
use figsmith_core::biosuite::{parse_descriptor, Peer, PeerDescriptor};
use figsmith_core::schema::{App, Evidence, Mime, RenderSpec, Selector};
use figsmith_core::{sha256_hex, Failure, FailureCode};
use serde::{Deserialize, Serialize};

pub const PULL_PROTOCOL: &str = "biosuite-panel-pull-v1";
pub const OSI_HANDOFF_V2_SCHEMA: &str = "osi-handoff-v2";
const MAX_METADATA: usize = 4 * 1024 * 1024;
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
pub fn is_pid_alive(pid: u32) -> bool {
    if pid == 0 {
        return false;
    }
    #[cfg(unix)]
    {
        // SAFETY: `kill(pid, 0)` performs an existence/permission check only and delivers no signal.
        let rc = unsafe { libc::kill(pid as libc::pid_t, 0) };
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

/// Read and verify a peer's discovery descriptor under `home`, including live-PID verification
/// (`P0-FS-4`) and dynamic loopback port reading (no hardcoded single-port assumption).
pub fn discover(peer: Peer, home: &Path) -> Result<PeerDescriptor, Failure> {
    let path = home.join(peer.descriptor_path());
    let md = std::fs::symlink_metadata(&path).map_err(|_| unavailable())?;
    if md.file_type().is_symlink() || !md.is_file() {
        return Err(Failure::new(FailureCode::Forbidden, ""));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::MetadataExt;
        let home_uid = std::fs::metadata(home).map(|m| m.uid()).ok();
        if Some(md.uid()) != home_uid || md.mode() & 0o077 != 0 {
            return Err(Failure::new(FailureCode::Forbidden, ""));
        }
    }
    if md.len() > MAX_METADATA as u64 {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let bytes = std::fs::read(&path).map_err(|_| unavailable())?;
    let d = parse_descriptor(peer, &bytes)?;
    if d.port < 1024 {
        return Err(Failure::new(FailureCode::Forbidden, ""));
    }
    if !is_pid_alive(d.pid) {
        return Err(unavailable());
    }
    Ok(d)
}

/// Minimal HTTP/1.1 exchange over a literal loopback socket.
fn http(port: u16, method: &str, path: &str, token: &str, body: Option<&[u8]>) -> Result<(u16, Vec<u8>), Failure> {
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

/// Closed `osi-handoff-v2` Vault envelope ingested by FigSmith (`<Vault>/Handoff/<uuid>/envelope.json`).
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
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
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct OsiHandoffCalibration {
    #[serde(default)]
    pub um_per_px: Option<f64>,
    #[serde(default)]
    pub um_per_exported_px: Option<f64>,
    #[serde(default)]
    pub status: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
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

/// Verify and ingest an `osi-handoff-v2` Vault handoff directory, sanitizing SVGs to `clean_xml`
/// and writing `<handoff_dir>/receipts/figsmith.json` atomically.
pub fn ingest_osi_handoff_v2(handoff_dir: &Path) -> Result<(OsiHandoffV2Envelope, Verified), Failure> {
    let env_path = handoff_dir.join("envelope.json");
    let env_bytes = std::fs::read(&env_path).map_err(|_| Failure::new(FailureCode::NotFound, "/envelope.json"))?;
    let env: OsiHandoffV2Envelope = serde_json::from_slice(&env_bytes).map_err(|_| Failure::invalid("/envelope.json"))?;
    if env.schema_version != OSI_HANDOFF_V2_SCHEMA {
        return Err(Failure::invalid("/schemaVersion"));
    }
    if env.file_name.is_empty()
        || env.file_name.contains('/')
        || env.file_name.contains('\\')
        || env.file_name.contains("..")
        || env.file_name == "envelope.json"
        || env.file_name == "handoff.json"
    {
        return Err(Failure::invalid("/fileName"));
    }
    let payload_path = handoff_dir.join("payload").join(&env.file_name);
    let md = std::fs::symlink_metadata(&payload_path).map_err(|_| Failure::new(FailureCode::NotFound, "/payload"))?;
    if md.file_type().is_symlink() || !md.is_file() || md.len() > MAX_MEDIA as u64 {
        return Err(Failure::new(FailureCode::Forbidden, "/payload"));
    }
    let raw_bytes = std::fs::read(&payload_path).map_err(|_| Failure::new(FailureCode::Io, "/payload"))?;
    let raw_sha = sha256_hex(&raw_bytes);
    if raw_sha != env.raw_sha256 || raw_bytes.len() as u64 != env.size_bytes {
        return Err(Failure::new(FailureCode::HashMismatch, "/rawSha256"));
    }

    let (mime, final_bytes, clean_sha, native_px) = match env.payload_contract.as_str() {
        "osi.panel.svg/1" | "osi.panel.svg-raster/1" => {
            let text = std::str::from_utf8(&raw_bytes).map_err(|_| Failure::invalid("/payload"))?;
            let cfg = figsmith_core::figsmith_svg::firewall::FirewallConfig {
                allow_embedded_raster: env.payload_contract == "osi.panel.svg-raster/1",
                ..Default::default()
            };
            let prepass = figsmith_core::figsmith_svg::firewall::sanitize_and_validate(text, &cfg)
                .map_err(|_| Failure::new(FailureCode::Forbidden, "/payload"))?;
            let clean = prepass.clean_xml.into_bytes();
            let csha = sha256_hex(&clean);
            if let Some(expected_clean) = &env.clean_sha256 {
                if expected_clean != &csha {
                    return Err(Failure::new(FailureCode::HashMismatch, "/cleanSha256"));
                }
            }
            (Mime::Svg, clean, csha, None)
        }
        "osi.panel.png/1" => {
            let (w, h) = figsmith_core::io::png_dimensions(&raw_bytes)
                .ok_or_else(|| Failure::invalid("/payload"))?;
            if (w as u64) * (h as u64) > figsmith_core::io::MAX_IMAGE_PIXELS {
                return Err(Failure::new(FailureCode::Limit, "/payload"));
            }
            (Mime::Png, raw_bytes, raw_sha.clone(), Some([w, h]))
        }
        "osi.plate/1" => {
            let _: serde_json::Value = serde_json::from_slice(&raw_bytes)
                .map_err(|_| Failure::invalid("/payload"))?;
            (Mime::Json, raw_bytes, raw_sha.clone(), None)
        }
        _ => return Err(Failure::invalid("/payloadContract")),
    };

    // Canonical um_per_px: prefer umPerExportedPx on downsized rasters; never fabricate 1.0.
    let um_per_px = env
        .calibration
        .as_ref()
        .and_then(|c| c.um_per_exported_px.or(c.um_per_px))
        .filter(|v| v.is_finite() && *v > 0.0);

    let source_sha256 = figsmith_core::schema::HashHex::new(env.provenance.source_sha256.clone())
        .map_err(|_| Failure::invalid("/provenance/sourceSha256"))?;
    let mut raw_input_sha256s = Vec::with_capacity(env.provenance.raw_input_sha256s.len());
    for h in &env.provenance.raw_input_sha256s {
        raw_input_sha256s.push(
            figsmith_core::schema::HashHex::new(h.clone())
                .map_err(|_| Failure::invalid("/provenance/rawInputSha256s"))?,
        );
    }
    let repro_script_sha256 = env
        .provenance
        .repro_script_sha256
        .as_ref()
        .map(|h| {
            figsmith_core::schema::HashHex::new(h.clone())
                .map_err(|_| Failure::invalid("/provenance/reproScriptSha256"))
        })
        .transpose()?;

    let evidence = Evidence {
        source_sha256,
        raw_input_sha256s,
        repro_script_sha256,
        app_version: format!("osi-handoff-v2:{}", env.from_app),
        modality: if mime == Mime::Png {
            figsmith_core::schema::Modality::Other
        } else {
            figsmith_core::schema::Modality::Plot
        },
        audit: None,
        media: figsmith_core::schema::Media {
            mime,
            sha256: figsmith_core::schema::HashHex::new(clean_sha.clone())
                .map_err(|_| Failure::invalid("/cleanSha256"))?,
            bytes: final_bytes.len() as u64,
            native_px,
            um_per_px,
            embedded_bar_verified: false,
        },
    };

    // Write atomic consumer receipt under `<handoff_dir>/receipts/figsmith.json`
    let receipt_path = handoff_dir.join("receipts").join("figsmith.json");
    let receipt = serde_json::json!({
        "consumer": "figsmith",
        "handoffId": env.handoff_id,
        "artifactId": env.artifact_id,
        "rawSha256": raw_sha,
        "cleanSha256": clean_sha,
        "status": "accepted",
    });
    if let Ok(bytes) = serde_json::to_vec_pretty(&receipt) {
        let _ = crate::workspace::atomic_write(&receipt_path, &bytes);
    }

    Ok((
        env,
        Verified {
            evidence,
            bytes: final_bytes,
            raw_sha256: raw_sha,
            clean_sha256: clean_sha,
        },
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
