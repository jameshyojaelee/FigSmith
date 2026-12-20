//! Zero-JSON `figasset://` custom URI scheme protocol for streaming rendered icon
//! sprites and mipmapped microscopy tiles directly from Rust memory to WebView.

use std::collections::HashMap;
use std::sync::{Arc, RwLock};

pub const FIGASSET_SCHEME: &str = "figasset";

#[derive(Debug, Clone)]
pub struct BinaryAssetEntry {
    pub content_type: String,
    pub bytes: Vec<u8>,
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

    pub fn remove_prefix(&self, prefix: &str) {
        if let Ok(mut map) = self.entries.write() {
            map.retain(|k, _| !k.starts_with(prefix));
        }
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn figasset_serves_binary_and_rejects_traversal() {
        let store = AssetProtocolStore::default();
        store.insert("doc1/sprite-abc", "image/png", vec![137, 80, 78, 71]);

        let ok_req = http::Request::builder()
            .method(http::Method::GET)
            .uri("figasset://localhost/doc1/sprite-abc")
            .body(Vec::new())
            .unwrap();
        let resp = handle_figasset_request(&store, &ok_req);
        assert_eq!(resp.status(), http::StatusCode::OK);
        assert_eq!(resp.headers().get("Cache-Control").unwrap(), "no-store");
        assert_eq!(
            resp.headers().get("X-Content-Type-Options").unwrap(),
            "nosniff"
        );
        assert_eq!(resp.body(), &vec![137, 80, 78, 71]);

        let bad_req = http::Request::builder()
            .method(http::Method::GET)
            .uri("figasset://localhost/../etc/passwd")
            .body(Vec::new())
            .unwrap();
        let bad_resp = handle_figasset_request(&store, &bad_req);
        assert_eq!(bad_resp.status(), http::StatusCode::BAD_REQUEST);
    }
}
