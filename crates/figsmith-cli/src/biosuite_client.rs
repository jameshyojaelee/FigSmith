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
const MAX_METADATA: usize = 4 * 1024 * 1024;
const MAX_MEDIA: usize = 32 * 1024 * 1024;
const MAX_TOTAL: usize = 47 * 1024 * 1024;

pub fn peer_for(app: App) -> Option<Peer> {
    Some(match app {
        App::Pstash => Peer::Pstash,
        App::Flowcyto => Peer::Flowcyto,
        App::Sigcurve => Peer::Sigcurve,
        App::Pixelogy => Peer::Pixelogy,
        App::Local => return None,
    })
}

fn unavailable() -> Failure {
    Failure::new(FailureCode::Unavailable, "")
}

/// Read and verify a peer's discovery descriptor under `home`.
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
    if d.port != peer.port() {
        return Err(Failure::new(FailureCode::Forbidden, ""));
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

/// A verified rendition ready to stage.
#[derive(Debug, Clone)]
pub struct Verified {
    pub evidence: Evidence,
    pub bytes: Vec<u8>,
}

/// Verify a Transfer against the request before commit.
pub fn verify_transfer(t: &Transfer, selector: &Selector, render: &RenderSpec) -> Result<Verified, Failure> {
    if &t.selector != selector || &t.render != render {
        return Err(Failure::new(FailureCode::HashMismatch, "/selector"));
    }
    if t.body_base64.len() > MAX_MEDIA / 3 * 4 + 4 {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let bytes = base64::engine::general_purpose::STANDARD
        .decode(t.body_base64.as_bytes())
        .map_err(|_| Failure::invalid("/bodyBase64"))?;
    let m = &t.evidence.media;
    if sha256_hex(&bytes) != m.sha256.as_str() || bytes.len() as u64 != m.bytes {
        return Err(Failure::new(FailureCode::HashMismatch, "/evidence/media"));
    }
    match m.mime {
        Mime::Png => {
            let dims = figsmith_core::io::png_dimensions(&bytes).ok_or_else(|| Failure::invalid("/evidence/media"))?;
            if Some([dims.0, dims.1]) != m.native_px
                || dims.0 as u64 * dims.1 as u64 > figsmith_core::io::MAX_IMAGE_PIXELS
            {
                return Err(Failure::invalid("/evidence/media/nativePx"));
            }
        }
        Mime::Svg => {
            let text = std::str::from_utf8(&bytes).map_err(|_| Failure::invalid("/evidence/media"))?;
            figsmith_core::figsmith_svg::firewall::sanitize_and_validate(
                text,
                &figsmith_core::figsmith_svg::firewall::FirewallConfig::default(),
            )
            .map_err(|_| Failure::new(FailureCode::Forbidden, "/evidence/media"))?;
        }
        Mime::Json => {
            let v: serde_json::Value = serde_json::from_slice(&bytes).map_err(|_| Failure::invalid("/evidence/media"))?;
            let fmt = v["format"].as_u64().ok_or_else(|| Failure::invalid("/evidence/media"))?;
            if v["wells"].as_array().map(|w| w.len() as u64) != Some(fmt) {
                return Err(Failure::invalid("/evidence/media"));
            }
        }
    }
    Ok(Verified {
        evidence: t.evidence.clone(),
        bytes,
    })
}

/// Tier 1: authenticated capability pull from a discovered, advertising producer.
pub fn pull(home: &Path, selector: &Selector, render: &RenderSpec, request_id: &str) -> Result<Verified, Failure> {
    let peer = peer_for(selector.app).ok_or_else(unavailable)?;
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
