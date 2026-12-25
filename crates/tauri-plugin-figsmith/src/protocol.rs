//! Zero-JSON `figasset://` custom URI scheme protocol (`WKURLSchemeHandler` on iOS/iPadOS)
//! backed by a thread-safe, memory-bounded in-memory binary asset store with strict Content-Type
//! allowlisting, SVG firewall sanitization, inert `Content-Security-Policy`, and explicit
//! memory-warning flushing (`P0-FS-3`).

use std::collections::HashMap;
use std::sync::{Arc, RwLock};

use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use serde::Serialize;

pub const FIGASSET_SCHEME: &str = "figasset";
pub const MAX_ASSET_ENTRY_BYTES: usize = 32 * 1024 * 1024; // 32 MiB
pub const MAX_ASSET_TOTAL_BYTES: usize = 256 * 1024 * 1024; // 256 MiB
pub const MAX_ASSET_ENTRIES: usize = 512;
pub const FIGASSET_CSP_BINARY: &str = "default-src 'none'; sandbox";
pub const FIGASSET_CSP_SVG: &str = "default-src 'none'; style-src 'unsafe-inline'; sandbox";

#[derive(Debug, Clone)]
pub struct BinaryAssetEntry {
    pub content_type: String,
    pub bytes: Vec<u8>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct FlushCacheReport {
    pub cleared_entries: usize,
    pub cleared_bytes: usize,
}

/// Validate `content_type` against the strict `figasset://` media-type allowlist (`P0-FS-3`) and
/// sanitize `image/svg+xml` payloads through the FigSmith SVG security firewall before storage.
pub fn validate_and_sanitize_figasset_payload(
    raw_content_type: &str,
    bytes: Vec<u8>,
) -> Result<(String, Vec<u8>), String> {
    if bytes.len() > MAX_ASSET_ENTRY_BYTES {
        return Err(format!(
            "asset entry size {} exceeds maximum {} bytes",
            bytes.len(),
            MAX_ASSET_ENTRY_BYTES
        ));
    }
    if raw_content_type
        .bytes()
        .any(|b| b < 0x20 || b == 0x7F || !b.is_ascii())
    {
        return Err("invalid control or non-ASCII byte in Content-Type".to_string());
    }
    let normalized = raw_content_type
        .split(';')
        .next()
        .unwrap_or("")
        .trim()
        .to_ascii_lowercase();
    // Reject extra parameters containing unprintable or suspicious header tokens; only allow
    // optional `; charset=utf-8` on `image/svg+xml`.
    if let Some((_, param)) = raw_content_type.split_once(';') {
        let p = param.trim().to_ascii_lowercase().replace(' ', "");
        if !(normalized == "image/svg+xml" && p == "charset=utf-8") {
            return Err(format!(
                "disallowed Content-Type parameter in '{raw_content_type}'"
            ));
        }
    }

    match normalized.as_str() {
        "image/png" | "image/jpeg" | "image/webp" | "application/octet-stream" => {
            Ok((normalized, bytes))
        }
        "image/svg+xml" => {
            let text = std::str::from_utf8(&bytes)
                .map_err(|_| "image/svg+xml payload must be valid UTF-8".to_string())?;
            let cfg = FirewallConfig {
                allow_embedded_raster: true,
                ..Default::default()
            };
            let prepass = sanitize_and_validate(text, &cfg)
                .map_err(|e| format!("SVG firewall rejected figasset payload: {e}"))?;
            let clean = prepass.clean_xml.into_bytes();
            if clean.len() > MAX_ASSET_ENTRY_BYTES {
                return Err("sanitized SVG exceeds per-entry cache budget".to_string());
            }
            Ok(("image/svg+xml".to_string(), clean))
        }
        other => Err(format!(
            "disallowed figasset Content-Type '{other}' (allowed: image/png, image/jpeg, image/webp, image/svg+xml, application/octet-stream)"
        )),
    }
}

/// Thread-safe, document-scoped binary asset cache backing `figasset://localhost/<key>`.
#[derive(Debug, Clone, Default)]
pub struct AssetProtocolStore {
    entries: Arc<RwLock<HashMap<String, BinaryAssetEntry>>>,
}

impl AssetProtocolStore {
    /// Validate key, Content-Type allowlist, SVG firewall, and per-entry/total cache budgets
    /// before inserting (`P0-FS-3`). Returns stored byte count.
    pub fn try_insert(
        &self,
        key: impl Into<String>,
        content_type: impl Into<String>,
        bytes: Vec<u8>,
    ) -> Result<usize, String> {
        let key_str = key.into();
        if parse_figasset_key(&key_str).is_none() {
            return Err(format!("invalid figasset key '{key_str}'"));
        }
        let ct_raw = content_type.into();
        let (canonical_ct, clean_bytes) = validate_and_sanitize_figasset_payload(&ct_raw, bytes)?;
        let stored_len = clean_bytes.len();

        let mut map = self
            .entries
            .write()
            .map_err(|_| "figasset cache lock poisoned".to_string())?;

        let existing_bytes = map.get(&key_str).map(|e| e.bytes.len()).unwrap_or(0);
        let is_new_key = !map.contains_key(&key_str);
        if is_new_key && map.len() >= MAX_ASSET_ENTRIES {
            return Err(format!(
                "figasset cache entry limit ({MAX_ASSET_ENTRIES}) exceeded"
            ));
        }
        let current_total: usize = map.values().map(|e| e.bytes.len()).sum();
        let next_total = current_total
            .saturating_sub(existing_bytes)
            .saturating_add(stored_len);
        if next_total > MAX_ASSET_TOTAL_BYTES {
            return Err(format!(
                "figasset cache memory budget ({MAX_ASSET_TOTAL_BYTES} bytes) exceeded"
            ));
        }

        map.insert(
            key_str,
            BinaryAssetEntry {
                content_type: canonical_ct,
                bytes: clean_bytes,
            },
        );
        Ok(stored_len)
    }

    /// Fallible-safe convenience wrapper delegating to [`Self::try_insert`] (drops invalid inputs).
    pub fn insert(&self, key: impl Into<String>, content_type: impl Into<String>, bytes: Vec<u8>) {
        let _ = self.try_insert(key, content_type, bytes);
    }

    pub fn get(&self, key: &str) -> Option<BinaryAssetEntry> {
        self.entries.read().ok().and_then(|map| map.get(key).cloned())
    }

    pub fn remove_prefix(&self, prefix: &str) -> FlushCacheReport {
        if let Ok(mut map) = self.entries.write() {
            let mut cleared_entries = 0usize;
            let mut cleared_bytes = 0usize;
            map.retain(|k, v| {
                if k.starts_with(prefix) {
                    cleared_entries += 1;
                    cleared_bytes += v.bytes.len();
                    false
                } else {
                    true
                }
            });
            return FlushCacheReport {
                cleared_entries,
                cleared_bytes,
            };
        }
        FlushCacheReport {
            cleared_entries: 0,
            cleared_bytes: 0,
        }
    }

    /// Flush every cached sprite/tile entry (hooked to `osi:memory-warning` on iOS/iPadOS).
    pub fn flush(&self) -> FlushCacheReport {
        if let Ok(mut map) = self.entries.write() {
            let cleared_entries = map.len();
            let cleared_bytes: usize = map.values().map(|e| e.bytes.len()).sum();
            map.clear();
            map.shrink_to_fit();
            return FlushCacheReport {
                cleared_entries,
                cleared_bytes,
            };
        }
        FlushCacheReport {
            cleared_entries: 0,
            cleared_bytes: 0,
        }
    }

    pub fn len(&self) -> usize {
        self.entries.read().map(|m| m.len()).unwrap_or(0)
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    pub fn total_bytes(&self) -> usize {
        self.entries
            .read()
            .map(|m| m.values().map(|e| e.bytes.len()).sum())
            .unwrap_or(0)
    }
}

/// Sanitize and resolve a `figasset://localhost/<key>` request path, rejecting path traversal.
pub fn parse_figasset_key(uri_path: &str) -> Option<&str> {
    let trimmed = uri_path.trim_start_matches('/');
    if trimmed.is_empty()
        || trimmed.contains("..")
        || trimmed.contains('\\')
        || trimmed.contains('\0')
        || trimmed.bytes().any(|b| b < 0x20 || b == 0x7F)
    {
        return None;
    }
    Some(trimmed)
}

/// Build an HTTP response with `no-store`, `nosniff`, and an inert `Content-Security-Policy`
/// WITHOUT ever calling `.expect()` / `.unwrap()` on header construction (`P0-FS-3`).
pub fn build_figasset_response(
    status: http::StatusCode,
    content_type: &str,
    body: Vec<u8>,
) -> http::Response<Vec<u8>> {
    let csp = if content_type == "image/svg+xml" {
        FIGASSET_CSP_SVG
    } else {
        FIGASSET_CSP_BINARY
    };
    let Ok(ct_header) = http::header::HeaderValue::from_str(content_type) else {
        let mut fallback = http::Response::new(b"Invalid Content-Type".to_vec());
        *fallback.status_mut() = http::StatusCode::BAD_REQUEST;
        fallback.headers_mut().insert(
            http::header::CONTENT_TYPE,
            http::header::HeaderValue::from_static("text/plain; charset=utf-8"),
        );
        fallback.headers_mut().insert(
            http::header::CACHE_CONTROL,
            http::header::HeaderValue::from_static("no-store"),
        );
        fallback.headers_mut().insert(
            http::header::X_CONTENT_TYPE_OPTIONS,
            http::header::HeaderValue::from_static("nosniff"),
        );
        fallback.headers_mut().insert(
            http::header::CONTENT_SECURITY_POLICY,
            http::header::HeaderValue::from_static(FIGASSET_CSP_BINARY),
        );
        return fallback;
    };

    let mut resp = http::Response::new(body);
    *resp.status_mut() = status;
    resp.headers_mut().insert(http::header::CONTENT_TYPE, ct_header);
    resp.headers_mut().insert(
        http::header::CACHE_CONTROL,
        http::header::HeaderValue::from_static("no-store"),
    );
    resp.headers_mut().insert(
        http::header::X_CONTENT_TYPE_OPTIONS,
        http::header::HeaderValue::from_static("nosniff"),
    );
    resp.headers_mut().insert(
        http::header::CONTENT_SECURITY_POLICY,
        http::header::HeaderValue::from_static(csp),
    );
    resp
}

/// Handle a `figasset://` custom URI scheme request with `no-store`, `nosniff`, and inert CSP.
pub fn handle_figasset_request(
    store: &AssetProtocolStore,
    request: &http::Request<Vec<u8>>,
) -> http::Response<Vec<u8>> {
    if request.method() != http::Method::GET {
        return build_figasset_response(
            http::StatusCode::METHOD_NOT_ALLOWED,
            "text/plain; charset=utf-8",
            b"Method Not Allowed".to_vec(),
        );
    }

    let Some(key) = parse_figasset_key(request.uri().path()) else {
        return build_figasset_response(
            http::StatusCode::BAD_REQUEST,
            "text/plain; charset=utf-8",
            b"Invalid figasset key".to_vec(),
        );
    };

    match store.get(key) {
        Some(entry) => {
            if matches!(
                entry.content_type.as_str(),
                "image/png"
                    | "image/jpeg"
                    | "image/webp"
                    | "image/svg+xml"
                    | "application/octet-stream"
            ) {
                build_figasset_response(http::StatusCode::OK, &entry.content_type, entry.bytes)
            } else {
                build_figasset_response(
                    http::StatusCode::FORBIDDEN,
                    "text/plain; charset=utf-8",
                    b"Disallowed asset Content-Type".to_vec(),
                )
            }
        }
        None => build_figasset_response(
            http::StatusCode::NOT_FOUND,
            "text/plain; charset=utf-8",
            b"Asset Not Found".to_vec(),
        ),
    }
}
