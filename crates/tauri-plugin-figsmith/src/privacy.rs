//! Mobile-safe 3-Tier Air-Gapped Privacy Shield state (`Ruling R-18`).
//! Monotonically enforces environment privacy floors without desktop filesystem side effects.

use std::sync::{Arc, RwLock};

use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PrivacyTier {
    OpenLocalDefault,
    MetricsOnlyRedaction,
    AirgappedLocalOnly,
}

impl PrivacyTier {
    pub const fn strictness_rank(self) -> u8 {
        match self {
            Self::OpenLocalDefault => 0,
            Self::MetricsOnlyRedaction => 1,
            Self::AirgappedLocalOnly => 2,
        }
    }

    pub const fn strictest(a: Self, b: Self) -> Self {
        if a.strictness_rank() >= b.strictness_rank() {
            a
        } else {
            b
        }
    }

    pub fn from_env_fail_closed() -> Self {
        let tier_env = std::env::var("FIGSMITH_PRIVACY_TIER").ok();
        let mode_env = std::env::var("FIGSMITH_PRIVACY_MODE").ok();
        Self::strictest(
            Self::parse_fail_closed(tier_env.as_deref()),
            Self::parse_fail_closed(mode_env.as_deref()),
        )
    }

    pub fn parse_fail_closed(raw: Option<&str>) -> Self {
        let Some(val) = raw else {
            return Self::OpenLocalDefault;
        };
        let norm = val.trim().to_ascii_lowercase();
        if norm.is_empty() {
            return Self::OpenLocalDefault;
        }
        match norm.as_str() {
            "open_local_default" | "open_local" | "open" => Self::OpenLocalDefault,
            "metrics_only_redaction" | "metrics_only" => Self::MetricsOnlyRedaction,
            "airgapped_local_only" | "airgapped" | "airgap" => Self::AirgappedLocalOnly,
            _ => Self::MetricsOnlyRedaction,
        }
    }
}

#[derive(Debug, Clone)]
pub struct PrivacyState {
    tier: Arc<RwLock<PrivacyTier>>,
    min_floor: PrivacyTier,
}

impl Default for PrivacyState {
    fn default() -> Self {
        let initial = PrivacyTier::from_env_fail_closed();
        Self::with_floor(initial, initial)
    }
}

impl PrivacyState {
    pub fn new(initial: PrivacyTier) -> Self {
        Self::with_floor(initial, PrivacyTier::OpenLocalDefault)
    }

    pub fn with_floor(initial: PrivacyTier, min_floor: PrivacyTier) -> Self {
        let effective = PrivacyTier::strictest(initial, min_floor);
        Self {
            tier: Arc::new(RwLock::new(effective)),
            min_floor,
        }
    }

    pub fn get(&self) -> Result<PrivacyTier, String> {
        self.tier
            .read()
            .map(|g| *g)
            .map_err(|_| "PrivacyState lock poisoned".to_string())
    }

    pub fn set(&self, tier: PrivacyTier) -> Result<PrivacyTier, String> {
        if tier.strictness_rank() < self.min_floor.strictness_rank() {
            return Err(format!(
                "Cannot downgrade privacy tier below environment-enforced floor ({:?})",
                self.min_floor
            ));
        }
        let mut guard = self
            .tier
            .write()
            .map_err(|_| "PrivacyState lock poisoned".to_string())?;
        *guard = tier;
        Ok(tier)
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DocumentSensitivity {
    pub has_raster_node: bool,
    pub has_linked_panel_node: bool,
    pub has_unknown_media: bool,
    pub has_user_text_or_bound_values: bool,
}

#[derive(Debug, Clone, Default)]
pub struct SensitivityState {
    inner: Arc<RwLock<DocumentSensitivity>>,
}

impl SensitivityState {
    pub fn get(&self) -> DocumentSensitivity {
        self.inner.read().map(|g| *g).unwrap_or_default()
    }

    pub fn set(&self, sensitivity: DocumentSensitivity) -> Result<(), String> {
        let mut guard = self
            .inner
            .write()
            .map_err(|_| "SensitivityState lock poisoned".to_string())?;
        *guard = sensitivity;
        Ok(())
    }
}
