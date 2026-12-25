//! Decoupled, mobile-safe Tauri v2 studio plugin for FigSmith (`plugin:figsmith|*`).
//!
//! Designed for the unified **Open Science Infra** iOS/iPadOS app (and cross-platform Tauri v2
//! hosts), exposing pure-Rust publication export (`EPS`, `PPTX`, `Illustrator SVG`, multi-UTI
//! clipboard payloads), 3-tier Privacy Shield state, and the zero-JSON `figasset://` custom URI
//! scheme handler (`WKURLSchemeHandler` on iOS/iPadOS) with zero desktop-only crates.

pub mod privacy;
pub mod protocol;

pub use figsmith_core;
pub use figsmith_export;

use std::sync::OnceLock;

use base64::Engine as _;
use figsmith_export::figsmith_pdf::{FontBundle, PdfMetadata, PdfOptions};
use figsmith_export::{
    ArtboardMm, EpsColorSpace, EpsOptions, Exporter, IllustratorSvgOptions, PptxOptions,
    RasterOptions, RasterTarget,
};
use serde::{Deserialize, Serialize};
use tauri::plugin::{Builder as PluginBuilder, TauriPlugin};
use tauri::{Manager, Runtime, State};
use thiserror::Error;

use crate::privacy::{DocumentSensitivity, PrivacyState, PrivacyTier, SensitivityState};
use crate::protocol::{
    handle_figasset_request, AssetProtocolStore, FlushCacheReport, FIGASSET_SCHEME,
};

const ARIMO_REGULAR: &[u8] = include_bytes!("../../../assets/fonts/arimo/Arimo-Regular.ttf");
const ARIMO_BOLD: &[u8] = include_bytes!("../../../assets/fonts/arimo/Arimo-Bold.ttf");
const ARIMO_ITALIC: &[u8] = include_bytes!("../../../assets/fonts/arimo/Arimo-Italic.ttf");
const ARIMO_BOLD_ITALIC: &[u8] =
    include_bytes!("../../../assets/fonts/arimo/Arimo-BoldItalic.ttf");
const STIX_TWO_MATH: &[u8] =
    include_bytes!("../../../assets/fonts/stix-two-math/STIXTwoMath-Regular.ttf");

/// Process-wide immutable OFL-1.1 font bundle (zero filesystem font scanning on iOS).
pub fn bundled_font_bundle() -> &'static FontBundle {
    static BUNDLE: OnceLock<FontBundle> = OnceLock::new();
    BUNDLE.get_or_init(|| {
        FontBundle::from_faces([
            ("arimo/Arimo-Regular.ttf", ARIMO_REGULAR.to_vec()),
            ("arimo/Arimo-Bold.ttf", ARIMO_BOLD.to_vec()),
            ("arimo/Arimo-Italic.ttf", ARIMO_ITALIC.to_vec()),
            ("arimo/Arimo-BoldItalic.ttf", ARIMO_BOLD_ITALIC.to_vec()),
            ("stix-two-math/STIXTwoMath-Regular.ttf", STIX_TWO_MATH.to_vec()),
        ])
        .expect("bundled OFL-1.1 fonts are valid sfnt files")
    })
}

fn exporter() -> Exporter {
    Exporter::new(bundled_font_bundle().clone())
}

#[derive(Debug, Error)]
pub enum PluginError {
    #[error("{0}")]
    InvalidInput(String),
    #[error("forbidden: {0}")]
    Forbidden(String),
    #[error("export failed: {0}")]
    Export(String),
}

impl Serialize for PluginError {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.to_string())
    }
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MobilePlatformCapabilities {
    pub os: &'static str,
    pub platform: &'static str,
    pub motion_export_backend: &'static str,
    pub clipboard_backend: &'static str,
    pub protocol_scheme: &'static str,
    pub bundled_fonts: [&'static str; 2],
    pub supports_apple_pencil: bool,
    pub supports_odr_packs: bool,
    pub odr_pack_tags: [&'static str; 1],
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportEpsRequest {
    pub svg: String,
    pub width_mm: f64,
    pub height_mm: f64,
    #[serde(default)]
    pub color_space: EpsColorSpace,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub background_rgb: Option<[u8; 3]>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportEpsResponse {
    pub bytes_base64: String,
    pub byte_len: usize,
    pub color_space: EpsColorSpace,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportPptxRequest {
    pub svg: String,
    pub width_mm: f64,
    pub height_mm: f64,
    #[serde(default)]
    pub png_dpi: Option<u32>,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub journal_preset: Option<String>,
    #[serde(default)]
    pub notes: Option<String>,
    #[serde(default)]
    pub outline_svg_text: Option<bool>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportPptxResponse {
    pub bytes_base64: String,
    pub byte_len: usize,
    pub width_mm: f64,
    pub height_mm: f64,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportIllustratorSvgRequest {
    pub svg: String,
    pub width_mm: f64,
    pub height_mm: f64,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub journal_preset: Option<String>,
    #[serde(default)]
    pub embed_roundtrip_json: Option<String>,
    #[serde(default)]
    pub include_inkscape_layer_attrs: Option<bool>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportIllustratorSvgResponse {
    pub svg_string: String,
    pub byte_len: usize,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RenderClipboardRequest {
    pub svg_string: String,
    pub width_mm: f64,
    pub height_mm: f64,
    #[serde(default)]
    pub dpi: Option<u32>,
    #[serde(default)]
    pub selection_json: Option<String>,
    #[serde(default)]
    pub title: Option<String>,
    #[serde(default)]
    pub transparent: Option<bool>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ClipboardMultiUtiPayload {
    pub pdf_base64: String,
    pub svg_string: String,
    pub png_base64: String,
    pub selection_json: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PutAssetCacheRequest {
    pub key: String,
    pub content_type: String,
    pub bytes_base64: String,
}

fn validate_dims(width_mm: f64, height_mm: f64) -> Result<(), PluginError> {
    if !(width_mm.is_finite() && height_mm.is_finite() && width_mm > 0.0 && height_mm > 0.0) {
        return Err(PluginError::InvalidInput(format!(
            "invalid physical dimensions: {width_mm} x {height_mm} mm"
        )));
    }
    Ok(())
}

/// Pure-Rust EPS export implementation (reused by unit tests & Tauri command).
pub fn render_eps(req: &ExportEpsRequest) -> Result<ExportEpsResponse, PluginError> {
    validate_dims(req.width_mm, req.height_mm)?;
    let opts = EpsOptions {
        width_mm: req.width_mm,
        height_mm: req.height_mm,
        color_space: req.color_space,
        title: req.title.clone(),
        background: req.background_rgb,
        ..EpsOptions::default()
    };
    let bytes = exporter()
        .export_eps(&req.svg, &opts)
        .map_err(|e| PluginError::Export(e.to_string()))?;
    let byte_len = bytes.len();
    let bytes_base64 = base64::engine::general_purpose::STANDARD.encode(&bytes);
    Ok(ExportEpsResponse {
        bytes_base64,
        byte_len,
        color_space: req.color_space,
    })
}

/// Pure-Rust PPTX export implementation (reused by unit tests & Tauri command).
pub fn render_pptx(req: &ExportPptxRequest) -> Result<ExportPptxResponse, PluginError> {
    validate_dims(req.width_mm, req.height_mm)?;
    let mut metadata = PdfMetadata::default();
    if let Some(title) = &req.title {
        metadata.title = Some(title.clone());
    }
    metadata.journal_preset = req.journal_preset.clone();
    let opts = PptxOptions {
        width_mm: req.width_mm,
        height_mm: req.height_mm,
        png_dpi: req.png_dpi.unwrap_or(300).clamp(72, 600),
        outline_svg_text: req.outline_svg_text.unwrap_or(false),
        metadata,
        notes: req.notes.clone(),
        ..PptxOptions::default()
    };
    let out = exporter()
        .export_pptx(&req.svg, &opts)
        .map_err(|e| PluginError::Export(e.to_string()))?;
    let byte_len = out.bytes.len();
    let bytes_base64 = base64::engine::general_purpose::STANDARD.encode(&out.bytes);
    Ok(ExportPptxResponse {
        bytes_base64,
        byte_len,
        width_mm: req.width_mm,
        height_mm: req.height_mm,
    })
}

/// Pure-Rust Illustrator 72-dpi PostScript-pt SVG export implementation.
pub fn render_illustrator_svg(
    req: &ExportIllustratorSvgRequest,
) -> Result<ExportIllustratorSvgResponse, PluginError> {
    validate_dims(req.width_mm, req.height_mm)?;
    let opts = IllustratorSvgOptions {
        width_mm: req.width_mm,
        height_mm: req.height_mm,
        title: req
            .title
            .clone()
            .unwrap_or_else(|| "FigSmith Figure".to_string()),
        journal_preset: req.journal_preset.clone(),
        preserve_editable_text: true,
        embed_figsmith_roundtrip_json: req.embed_roundtrip_json.clone(),
        include_inkscape_layer_attrs: req.include_inkscape_layer_attrs.unwrap_or(true),
    };
    let svg_string = exporter()
        .export_illustrator_svg(&req.svg, &opts)
        .map_err(|e| PluginError::Export(e.to_string()))?;
    let byte_len = svg_string.len();
    Ok(ExportIllustratorSvgResponse {
        svg_string,
        byte_len,
    })
}

/// Pure-Rust simultaneous multi-UTI clipboard renderer (PDF + Illustrator SVG + 300 DPI PNG)
/// for `plugin:osi-platform|write_clipboard_multi_uti` (`UIPasteboard` on iOS/iPadOS).
pub fn build_clipboard_payload(
    req: &RenderClipboardRequest,
) -> Result<ClipboardMultiUtiPayload, PluginError> {
    validate_dims(req.width_mm, req.height_mm)?;
    let exp = exporter();

    let mut pdf_meta = PdfMetadata::default();
    if let Some(title) = &req.title {
        pdf_meta.title = Some(title.clone());
    }
    let pdf_opts = PdfOptions {
        width_mm: req.width_mm,
        height_mm: req.height_mm,
        metadata: pdf_meta,
        ..PdfOptions::default()
    };
    let pdf_bytes = exp
        .export_pdf(&req.svg_string, &pdf_opts)
        .map_err(|e| PluginError::Export(format!("PDF render failed: {e}")))?;

    let dpi = req.dpi.unwrap_or(300).clamp(72, 600);
    let raster_opts = RasterOptions {
        artboard: ArtboardMm {
            width_mm: req.width_mm,
            height_mm: req.height_mm,
        },
        target: RasterTarget::Dpi(dpi),
        background: [255, 255, 255],
        transparent: req.transparent.unwrap_or(false),
    };
    let png_out = exp
        .export_png(&req.svg_string, &raster_opts)
        .map_err(|e| PluginError::Export(format!("PNG render failed: {e}")))?;

    let illus_opts = IllustratorSvgOptions {
        width_mm: req.width_mm,
        height_mm: req.height_mm,
        title: req
            .title
            .clone()
            .unwrap_or_else(|| "FigSmith Selection".to_string()),
        journal_preset: None,
        preserve_editable_text: true,
        embed_figsmith_roundtrip_json: req.selection_json.clone(),
        include_inkscape_layer_attrs: true,
    };
    let clean_svg = exp
        .export_illustrator_svg(&req.svg_string, &illus_opts)
        .unwrap_or_else(|_| req.svg_string.clone());

    let b64 = base64::engine::general_purpose::STANDARD;
    Ok(ClipboardMultiUtiPayload {
        pdf_base64: b64.encode(&pdf_bytes),
        svg_string: clean_svg,
        png_base64: b64.encode(&png_out.bytes),
        selection_json: req.selection_json.clone().unwrap_or_default(),
    })
}

pub mod commands {
    use super::*;

    #[tauri::command]
    pub fn get_privacy_tier(privacy: State<'_, PrivacyState>) -> Result<PrivacyTier, PluginError> {
        privacy.get().map_err(PluginError::InvalidInput)
    }

    #[tauri::command]
    pub fn set_privacy_tier(
        privacy: State<'_, PrivacyState>,
        tier: PrivacyTier,
    ) -> Result<PrivacyTier, PluginError> {
        privacy.set(tier).map_err(PluginError::Forbidden)
    }

    #[tauri::command]
    pub fn update_document_sensitivity(
        state: State<'_, SensitivityState>,
        sensitivity: DocumentSensitivity,
    ) -> Result<(), PluginError> {
        state.set(sensitivity).map_err(PluginError::InvalidInput)
    }

    #[tauri::command]
    pub fn export_eps_bytes(request: ExportEpsRequest) -> Result<ExportEpsResponse, PluginError> {
        render_eps(&request)
    }

    #[tauri::command]
    pub fn export_pptx_bytes(request: ExportPptxRequest) -> Result<ExportPptxResponse, PluginError> {
        render_pptx(&request)
    }

    #[tauri::command]
    pub fn export_illustrator_svg(
        request: ExportIllustratorSvgRequest,
    ) -> Result<ExportIllustratorSvgResponse, PluginError> {
        render_illustrator_svg(&request)
    }

    #[tauri::command]
    pub fn render_clipboard_payload(
        request: RenderClipboardRequest,
    ) -> Result<ClipboardMultiUtiPayload, PluginError> {
        build_clipboard_payload(&request)
    }

    #[tauri::command]
    pub fn get_platform_capabilities() -> MobilePlatformCapabilities {
        let os = std::env::consts::OS;
        let platform = if cfg!(target_os = "ios") {
            "ios"
        } else {
            os
        };
        MobilePlatformCapabilities {
            os,
            platform,
            motion_export_backend: "avassetwriter",
            clipboard_backend: "uipasteboard",
            protocol_scheme: FIGASSET_SCHEME,
            bundled_fonts: figsmith_export::BUNDLED_FONT_FAMILIES,
            supports_apple_pencil: true,
            supports_odr_packs: true,
            odr_pack_tags: ["figsmith-icons-full"],
        }
    }

    #[tauri::command]
    pub fn flush_asset_cache(
        store: State<'_, AssetProtocolStore>,
        prefix: Option<String>,
    ) -> FlushCacheReport {
        match prefix.as_deref() {
            Some(p) if !p.is_empty() => store.remove_prefix(p),
            _ => store.flush(),
        }
    }

    #[tauri::command]
    pub fn put_asset_cache(
        store: State<'_, AssetProtocolStore>,
        request: PutAssetCacheRequest,
    ) -> Result<usize, PluginError> {
        if protocol::parse_figasset_key(&request.key).is_none() {
            return Err(PluginError::InvalidInput(format!(
                "invalid figasset key '{}'",
                request.key
            )));
        }
        let bytes = base64::engine::general_purpose::STANDARD
            .decode(request.bytes_base64.trim())
            .map_err(|e| PluginError::InvalidInput(format!("invalid base64 payload: {e}")))?;
        store
            .try_insert(request.key, request.content_type, bytes)
            .map_err(PluginError::InvalidInput)
    }
}

/// Register the `figasset://` custom URI scheme protocol (`WKURLSchemeHandler` on iOS/iPadOS)
/// on the host's `tauri::Builder`, backed by the plugin's managed [`AssetProtocolStore`].
pub fn register_protocol<R: Runtime>(builder: tauri::Builder<R>) -> tauri::Builder<R> {
    builder.register_uri_scheme_protocol(FIGASSET_SCHEME, |ctx, request| {
        if let Some(store) = ctx.app_handle().try_state::<AssetProtocolStore>() {
            handle_figasset_request(store.inner(), &request)
        } else {
            protocol::build_figasset_response(
                http::StatusCode::SERVICE_UNAVAILABLE,
                "text/plain; charset=utf-8",
                b"FigSmith asset store unavailable".to_vec(),
            )
        }
    })
}

/// Initialize the decoupled `figsmith` Tauri v2 plugin (`plugin:figsmith|*`).
pub fn init<R: Runtime>() -> TauriPlugin<R> {
    PluginBuilder::new("figsmith")
        .setup(|app, _api| {
            if app.try_state::<PrivacyState>().is_none() {
                app.manage(PrivacyState::default());
            }
            if app.try_state::<SensitivityState>().is_none() {
                app.manage(SensitivityState::default());
            }
            if app.try_state::<AssetProtocolStore>().is_none() {
                app.manage(AssetProtocolStore::default());
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::get_privacy_tier,
            commands::set_privacy_tier,
            commands::update_document_sensitivity,
            commands::export_eps_bytes,
            commands::export_pptx_bytes,
            commands::export_illustrator_svg,
            commands::render_clipboard_payload,
            commands::get_platform_capabilities,
            commands::flush_asset_cache,
            commands::put_asset_cache,
        ])
        .build()
}

#[cfg(test)]
mod tests {
    use super::*;

    const SAMPLE_SVG: &str = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 89 60" width="89mm" height="60mm">
      <rect x="4" y="4" width="81" height="52" rx="4" fill="#DCE7F3" stroke="#2B4663" stroke-width="1.2"/>
      <circle cx="44.5" cy="30" r="14" fill="#C86D58" stroke="#783526" stroke-width="1.2"/>
      <text x="44.5" y="52" font-family="Arimo" font-size="6" text-anchor="middle" fill="#1A1917">FigSmith iOS</text>
    </svg>"##;

    #[test]
    fn privacy_state_enforces_monotonic_floor() {
        let state = PrivacyState::with_floor(
            PrivacyTier::MetricsOnlyRedaction,
            PrivacyTier::MetricsOnlyRedaction,
        );
        assert_eq!(state.get().unwrap(), PrivacyTier::MetricsOnlyRedaction);
        // Escalation allowed
        assert_eq!(
            state.set(PrivacyTier::AirgappedLocalOnly).unwrap(),
            PrivacyTier::AirgappedLocalOnly
        );
        // Downgrade below floor forbidden
        assert!(state.set(PrivacyTier::OpenLocalDefault).is_err());
    }

    #[test]
    fn figasset_protocol_serves_and_flushes_on_memory_warning() {
        let store = AssetProtocolStore::default();
        let png_len = store
            .try_insert("doc1/tile-0", "image/png", vec![137, 80, 78, 71, 13, 10])
            .unwrap();
        let svg_len = store
            .try_insert("doc1/tile-1", "image/svg+xml", b"<svg/>".to_vec())
            .unwrap();

        // P0-FS-3: Reject text/html, CRLF header injection, unsanitized <script> SVG, and oversized entries.
        assert!(store
            .try_insert("doc1/xss", "text/html", b"<script>alert(1)</script>".to_vec())
            .is_err());
        assert!(store
            .try_insert("doc1/crlf", "image/png\r\nX-Injected: 1", vec![1, 2, 3])
            .is_err());
        assert!(store
            .try_insert(
                "doc1/svg-xss",
                "image/svg+xml",
                b"<svg><script>alert(1)</script></svg>".to_vec()
            )
            .is_err());
        assert!(store
            .try_insert(
                "doc1/oversized",
                "image/png",
                vec![0u8; protocol::MAX_ASSET_ENTRY_BYTES + 1]
            )
            .is_err());

        let req = http::Request::builder()
            .method(http::Method::GET)
            .uri("figasset://localhost/doc1/tile-0")
            .body(Vec::new())
            .unwrap();
        let resp = handle_figasset_request(&store, &req);
        assert_eq!(resp.status(), http::StatusCode::OK);
        assert_eq!(resp.headers().get("Content-Type").unwrap(), "image/png");
        assert_eq!(resp.headers().get("Cache-Control").unwrap(), "no-store");
        assert_eq!(
            resp.headers().get("X-Content-Type-Options").unwrap(),
            "nosniff"
        );
        assert_eq!(
            resp.headers().get("Content-Security-Policy").unwrap(),
            protocol::FIGASSET_CSP_BINARY
        );

        let svg_req = http::Request::builder()
            .method(http::Method::GET)
            .uri("figasset://localhost/doc1/tile-1")
            .body(Vec::new())
            .unwrap();
        let svg_resp = handle_figasset_request(&store, &svg_req);
        assert_eq!(svg_resp.status(), http::StatusCode::OK);
        assert_eq!(
            svg_resp.headers().get("Content-Security-Policy").unwrap(),
            protocol::FIGASSET_CSP_SVG
        );

        let bad = http::Request::builder()
            .method(http::Method::GET)
            .uri("figasset://localhost/../secret")
            .body(Vec::new())
            .unwrap();
        assert_eq!(
            handle_figasset_request(&store, &bad).status(),
            http::StatusCode::BAD_REQUEST
        );

        let flushed = store.flush();
        assert_eq!(flushed.cleared_entries, 2);
        assert_eq!(flushed.cleared_bytes, png_len + svg_len);
        assert!(store.is_empty());
        assert_eq!(
            handle_figasset_request(&store, &req).status(),
            http::StatusCode::NOT_FOUND
        );
    }

    #[test]
    fn export_eps_pptx_illustrator_and_clipboard_payload_roundtrip() {
        let eps = render_eps(&ExportEpsRequest {
            svg: SAMPLE_SVG.to_string(),
            width_mm: 89.0,
            height_mm: 60.0,
            color_space: EpsColorSpace::Rgb,
            title: Some("Test EPS".to_string()),
            background_rgb: Some([255, 255, 255]),
        })
        .expect("EPS export succeeds");
        let eps_raw = base64::engine::general_purpose::STANDARD
            .decode(&eps.bytes_base64)
            .unwrap();
        assert!(eps_raw.starts_with(b"%!PS-Adobe-3.0 EPSF-3.0"));

        let pptx = render_pptx(&ExportPptxRequest {
            svg: SAMPLE_SVG.to_string(),
            width_mm: 89.0,
            height_mm: 60.0,
            png_dpi: Some(150),
            title: Some("Test Slide".to_string()),
            journal_preset: Some("nature-1col".to_string()),
            notes: None,
            outline_svg_text: Some(false),
        })
        .expect("PPTX export succeeds");
        let pptx_raw = base64::engine::general_purpose::STANDARD
            .decode(&pptx.bytes_base64)
            .unwrap();
        assert!(pptx_raw.starts_with(b"PK\x03\x04"));

        let illus = render_illustrator_svg(&ExportIllustratorSvgRequest {
            svg: SAMPLE_SVG.to_string(),
            width_mm: 89.0,
            height_mm: 60.0,
            title: Some("Illustrator Figure".to_string()),
            journal_preset: Some("nature-1col".to_string()),
            embed_roundtrip_json: Some(r#"{"v":1}"#.to_string()),
            include_inkscape_layer_attrs: Some(true),
        })
        .expect("Illustrator SVG export succeeds");
        assert!(illus.svg_string.contains("89mm"));
        assert!(illus.svg_string.contains("figsmith-roundtrip"));

        let clip = build_clipboard_payload(&RenderClipboardRequest {
            svg_string: SAMPLE_SVG.to_string(),
            width_mm: 89.0,
            height_mm: 60.0,
            dpi: Some(150),
            selection_json: Some(r#"{"nodes":["n1"]}"#.to_string()),
            title: Some("Clipboard".to_string()),
            transparent: Some(false),
        })
        .expect("Multi-UTI clipboard render succeeds");
        let pdf_raw = base64::engine::general_purpose::STANDARD
            .decode(&clip.pdf_base64)
            .unwrap();
        let png_raw = base64::engine::general_purpose::STANDARD
            .decode(&clip.png_base64)
            .unwrap();
        assert!(pdf_raw.starts_with(b"%PDF-"));
        assert!(png_raw.starts_with(&[137, 80, 78, 71, 13, 10, 26, 10]));
        assert!(clip.svg_string.contains("<svg"));
        assert_eq!(clip.selection_json, r#"{"nodes":["n1"]}"#);
    }

    #[test]
    fn platform_capabilities_report_mobile_backends() {
        let caps = commands::get_platform_capabilities();
        assert_eq!(caps.motion_export_backend, "avassetwriter");
        assert_eq!(caps.clipboard_backend, "uipasteboard");
        assert_eq!(caps.protocol_scheme, "figasset");
        assert!(caps.supports_apple_pencil);
        assert!(caps.supports_odr_packs);
        assert_eq!(caps.odr_pack_tags, ["figsmith-icons-full"]);
    }
}
