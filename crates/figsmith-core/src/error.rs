//! Wire-level failure envelope (`docs/SCENE_SCHEMA_V1.md` §5) and crate error type.

use serde::{Deserialize, Serialize};
use thiserror::Error;

/// Closed failure code set from §5 `Failure.code`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum FailureCode {
    InvalidInput,
    UnsupportedVersion,
    RevisionConflict,
    NotFound,
    Locked,
    Forbidden,
    Unavailable,
    HashMismatch,
    AuditBlocked,
    Cancelled,
    PrivacyPixelRedacted,
    PrivacyAirgapCloudCliBlocked,
    Limit,
    Io,
}

impl FailureCode {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::InvalidInput => "INVALID_INPUT",
            Self::UnsupportedVersion => "UNSUPPORTED_VERSION",
            Self::RevisionConflict => "REVISION_CONFLICT",
            Self::NotFound => "NOT_FOUND",
            Self::Locked => "LOCKED",
            Self::Forbidden => "FORBIDDEN",
            Self::Unavailable => "UNAVAILABLE",
            Self::HashMismatch => "HASH_MISMATCH",
            Self::AuditBlocked => "AUDIT_BLOCKED",
            Self::Cancelled => "CANCELLED",
            Self::PrivacyPixelRedacted => "PRIVACY_PIXEL_REDACTED",
            Self::PrivacyAirgapCloudCliBlocked => "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED",
            Self::Limit => "LIMIT",
            Self::Io => "IO",
        }
    }
}

/// `Failure = {code, pointer, currentRev}`. The pointer is a JSON Pointer or empty string and
/// never echoes paths or user data beyond document-local IDs.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize, Error)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
#[error("{} at '{pointer}'", code.as_str())]
pub struct Failure {
    pub code: FailureCode,
    pub pointer: String,
    #[serde(deserialize_with = "crate::schema::nullable")]
    pub current_rev: Option<u32>,
}

impl Failure {
    pub fn new(code: FailureCode, pointer: impl Into<String>) -> Self {
        Self {
            code,
            pointer: pointer.into(),
            current_rev: None,
        }
    }
    pub fn invalid(pointer: impl Into<String>) -> Self {
        Self::new(FailureCode::InvalidInput, pointer)
    }
    pub fn with_rev(mut self, rev: u32) -> Self {
        self.current_rev = Some(rev);
        self
    }
}

/// Core document and `.fspack` runtime errors.
#[derive(Debug, Error)]
pub enum CoreError {
    #[error("invalid .fspack archive: {0}")]
    InvalidPack(String),
    #[error("serialization error: {0}")]
    Serialization(#[from] serde_json::Error),
    #[error("{0}")]
    Failure(#[from] Failure),
}

impl CoreError {
    /// Project any core error onto the wire failure envelope.
    pub fn to_failure(&self) -> Failure {
        match self {
            CoreError::Failure(f) => f.clone(),
            CoreError::InvalidPack(_) => Failure::invalid(""),
            CoreError::Serialization(_) => Failure::invalid(""),
        }
    }
}
