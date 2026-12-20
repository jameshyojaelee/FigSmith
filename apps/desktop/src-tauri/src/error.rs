use serde::Serialize;
use thiserror::Error;

/// Canonical error codes surfaced by FigSmith Desktop IPC and loopback bridge.
#[derive(Debug, Error)]
pub enum DesktopError {
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    #[error("JSON error: {0}")]
    Json(#[from] serde_json::Error),
    #[error("bad request: {0}")]
    BadRequest(String),
    #[error("forbidden: {0}")]
    Forbidden(String),
    #[error("unauthorized: {0}")]
    Unauthorized(String),
    #[error("PRIVACY_PIXEL_REDACTED: {0}")]
    PrivacyPixelRedacted(String),
    #[error("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED: {0}")]
    PrivacyAirgapBlocked(String),
    #[error("clipboard error: {0}")]
    Clipboard(String),
    #[error("tool error: {0}")]
    ToolError(String),
    #[error("tauri error: {0}")]
    Tauri(String),
}

impl DesktopError {
    pub fn code(&self) -> &'static str {
        match self {
            Self::Io(_) => "IO",
            Self::Json(_) | Self::BadRequest(_) => "INVALID",
            Self::Forbidden(_) => "FORBIDDEN",
            Self::Unauthorized(_) => "UNAUTHORIZED",
            Self::PrivacyPixelRedacted(_) => "PRIVACY_PIXEL_REDACTED",
            Self::PrivacyAirgapBlocked(_) => "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED",
            Self::Clipboard(_) => "CLIPBOARD",
            Self::ToolError(_) | Self::Tauri(_) => "INTERNAL",
        }
    }
}

impl Serialize for DesktopError {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: serde::Serializer,
    {
        #[derive(Serialize)]
        struct WireError<'a> {
            code: &'a str,
            message: String,
        }
        WireError {
            code: self.code(),
            message: self.to_string(),
        }
        .serialize(serializer)
    }
}
