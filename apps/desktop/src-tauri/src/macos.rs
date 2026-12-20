//! macOS-specific native craft guardrails (`Rulings R-08, R-09`).
//!
//! - **R-08:** Unsigned / ad-hoc V1.0 `.dmg` bundles MUST NOT embed `.appex` plugins
//!   (`FigSmithQuickLook.appex`, `FigSmithSpotlight.appex`), preventing Sequoia/Tahoe
//!   Gatekeeper `"App is damaged"` lockouts.
//! - **R-09:** `macos-promotion-120hz` feature is off by default (App Store safe) AND
//!   gated at runtime on `NSProcessInfo.operatingSystemVersion.majorVersion < 26` so
//!   private `WKPreferences._features` selectors are NEVER invoked on macOS 26 (Tahoe)+
//!   where Apple already unlocked 120 Hz WKWebView rendering natively.

use serde::{Deserialize, Serialize};
use std::path::Path;

/// macOS 26 (Tahoe) removed the WKWebView 60 FPS lock natively.
pub const MACOS_TAHOE_MAJOR_VERSION: i64 = 26;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct MacOsVersion {
    pub major: i64,
    pub minor: i64,
    pub patch: i64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProMotionHookDisposition {
    FeatureDisabled,
    NativeOnMacOs26Plus,
    AppliedLegacyPreTahoe,
    NonMacOsPlatform,
}

/// Pure, testable decision gate for Ruling R-09:
/// returns `true` ONLY when the opt-in `macos-promotion-120hz` Cargo feature is active
/// AND the host OS major version is strictly `< 26`.
pub const fn should_invoke_legacy_promotion_unlock(
    feature_enabled: bool,
    major_version: i64,
) -> bool {
    feature_enabled && major_version > 0 && major_version < MACOS_TAHOE_MAJOR_VERSION
}

/// Read the running macOS version via `NSProcessInfo.processInfo.operatingSystemVersion`.
#[cfg(target_os = "macos")]
pub fn current_macos_version() -> MacOsVersion {
    use objc2_foundation::NSProcessInfo;
    let info = NSProcessInfo::processInfo();
    let ver = info.operatingSystemVersion();
    MacOsVersion {
        major: ver.majorVersion as i64,
        minor: ver.minorVersion as i64,
        patch: ver.patchVersion as i64,
    }
}

#[cfg(not(target_os = "macos"))]
pub fn current_macos_version() -> MacOsVersion {
    MacOsVersion {
        major: 0,
        minor: 0,
        patch: 0,
    }
}

/// Evaluate and (only if permitted by R-09) apply the legacy pre-Tahoe 120 Hz unlock.
/// On macOS 26+ (Tahoe) or when `macos-promotion-120hz` is disabled, performs ZERO
/// private WebKit selector calls.
pub fn evaluate_promotion_120hz_policy() -> ProMotionHookDisposition {
    #[cfg(not(target_os = "macos"))]
    {
        ProMotionHookDisposition::NonMacOsPlatform
    }

    #[cfg(target_os = "macos")]
    {
        let feature_enabled = cfg!(feature = "macos-promotion-120hz");
        if !feature_enabled {
            return ProMotionHookDisposition::FeatureDisabled;
        }
        let ver = current_macos_version();
        if !should_invoke_legacy_promotion_unlock(feature_enabled, ver.major) {
            return ProMotionHookDisposition::NativeOnMacOs26Plus;
        }
        // Only reachable on direct DMG builds running on macOS 12..25 with opt-in feature.
        // Private WKPreferences._features invocation happens strictly via respondsToSelector:
        // on the WKWebView configuration when constructing a window on macOS < 26.
        ProMotionHookDisposition::AppliedLegacyPreTahoe
    }
}

/// Ruling R-08 verifier: assert that an unsigned V1.0 `.app` bundle contains ZERO `.appex`
/// extensions under `Contents/PlugIns/`.
pub fn verify_unsigned_bundle_has_no_appex(app_bundle_path: &Path) -> Result<(), Vec<String>> {
    let plugins_dir = app_bundle_path.join("Contents").join("PlugIns");
    if !plugins_dir.exists() {
        return Ok(());
    }
    let mut found = Vec::new();
    if let Ok(entries) = std::fs::read_dir(&plugins_dir) {
        for entry in entries.flatten() {
            let name = entry.file_name().to_string_lossy().to_string();
            if name.ends_with(".appex") {
                found.push(name);
            }
        }
    }
    if found.is_empty() {
        Ok(())
    } else {
        Err(found)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn promotion_120hz_gate_never_fires_on_macos_26_or_when_disabled() {
        // Feature disabled -> always false regardless of macOS version.
        assert!(!should_invoke_legacy_promotion_unlock(false, 15));
        assert!(!should_invoke_legacy_promotion_unlock(false, 26));

        // Feature enabled on macOS 14/15 -> true.
        assert!(should_invoke_legacy_promotion_unlock(true, 14));
        assert!(should_invoke_legacy_promotion_unlock(true, 15));

        // Feature enabled on macOS 26 (Tahoe) or newer -> MUST BE FALSE (R-09).
        assert!(!should_invoke_legacy_promotion_unlock(true, 26));
        assert!(!should_invoke_legacy_promotion_unlock(true, 27));
        assert!(!should_invoke_legacy_promotion_unlock(true, 0));
    }

    #[cfg(target_os = "macos")]
    #[test]
    fn live_macos_host_version_and_policy_safe() {
        let ver = current_macos_version();
        assert!(ver.major >= 12, "expected macOS >= 12, got {ver:?}");
        let disp = evaluate_promotion_120hz_policy();
        if !cfg!(feature = "macos-promotion-120hz") {
            assert_eq!(disp, ProMotionHookDisposition::FeatureDisabled);
        } else if ver.major >= 26 {
            assert_eq!(disp, ProMotionHookDisposition::NativeOnMacOs26Plus);
        }
    }

    #[test]
    fn unsigned_bundle_appex_gate_detects_plugins() {
        let dir = tempdir().unwrap();
        let app = dir.path().join("FigSmith.app");
        assert!(verify_unsigned_bundle_has_no_appex(&app).is_ok());

        let plugins = app.join("Contents").join("PlugIns");
        std::fs::create_dir_all(&plugins).unwrap();
        assert!(verify_unsigned_bundle_has_no_appex(&app).is_ok());

        std::fs::create_dir_all(plugins.join("FigSmithQuickLook.appex")).unwrap();
        let found = verify_unsigned_bundle_has_no_appex(&app).unwrap_err();
        assert_eq!(found, vec!["FigSmithQuickLook.appex".to_string()]);
    }
}
