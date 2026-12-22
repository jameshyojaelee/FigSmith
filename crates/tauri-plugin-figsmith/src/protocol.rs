//! Zero-JSON `figasset://` custom URI scheme protocol (`WKURLSchemeHandler` on iOS/iPadOS)
//! backed by a thread-safe in-memory binary asset store with explicit memory-warning flushing.

use std::collections::HashMap;
use std::sync::{Arc, RwLock};

use serde::Serialize;

pub const FIGASSET_SCHEME: &str = "figasset";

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

/// Thread-safe, document-scoped binary asset cache backing `figasset://localhost/<key>`.
#[derive(Debug, Clone, Default)]
pub struct AssetProtocolStore {
    entries: Arc<RwLock<HashMap<String, BinaryAssetEntry>>>,
}

impl AssetProtocolStore {
    pub fn insert(&self, key: impl Into<String>, content_type: impl Into<String>, bytes: Vec<u8>) {
        if let Ok(mut map) = self.entries.write() {
            map.insert(
                key.into(),
                BinaryAssetEntry {
                    content_type: content_type.into(),
                    bytes,
                },
            );
        }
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
}

/// Sanitize and resolve a `figasset://localhost/<key>` request path, rejecting path traversal.
pub fn parse_figasset_key(uri_path: &str) -> Option<&str> {
    let trimmed = uri_path.trim_start_matches('/');
    if trimmed.is_empty()
        || trimmed.contains("..")
        || trimmed.contains('\\')
        || trimmed.contains('\0')
    {
        return None;
    }
    Some(trimmed)
}

/// Handle a `figasset://` custom URI scheme request with `no-store` and `nosniff`.
pub fn handle_figasset_request(
    store: &AssetProtocolStore,
    request: &http::Request<Vec<u8>>,
) -> http::Response<Vec<u8>> {
    if request.method() != http::Method::GET {
        return http::Response::builder()
            .status(http::StatusCode::METHOD_NOT_ALLOWED)
            .header("Cache-Control", "no-store")
            .header("X-Content-Type-Options", "nosniff")
            .body(b"Method Not Allowed".to_vec())
            .expect("valid HTTP response");
    }

    let Some(key) = parse_figasset_key(request.uri().path()) else {
        return http::Response::builder()
            .status(http::StatusCode::BAD_REQUEST)
            .header("Cache-Control", "no-store")
            .header("X-Content-Type-Options", "nosniff")
            .body(b"Invalid figasset key".to_vec())
            .expect("valid HTTP response");
    };

    match store.get(key) {
        Some(entry) => http::Response::builder()
            .status(http::StatusCode::OK)
            .header("Content-Type", entry.content_type)
            .header("Cache-Control", "no-store")
            .header("X-Content-Type-Options", "nosniff")
            .body(entry.bytes)
            .expect("valid HTTP response"),
        None => http::Response::builder()
            .status(http::StatusCode::NOT_FOUND)
            .header("Cache-Control", "no-store")
            .header("X-Content-Type-Options", "nosniff")
            .body(b"Asset Not Found".to_vec())
            .expect("valid HTTP response"),
    }
}
