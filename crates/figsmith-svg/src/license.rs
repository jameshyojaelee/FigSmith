use std::collections::{BTreeMap, BTreeSet};
use std::path::Path;
use std::sync::OnceLock;

use serde::{Deserialize, Serialize};
use thiserror::Error;

/// Built-in V1.0 trademark & biotech hardware trade-dress denylist table (Ruling R-17).
pub const DEFAULT_TRADEMARK_DENYLIST_TOML: &str =
    include_str!("../data/trademark_denylist.toml");

/// Strict fail-closed SPDX allowlist per Ruling R-17.
/// 0% GPL, LGPL, AGPL, MPL, CC-BY-SA, CC-BY-NC, CC-BY-ND.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum AllowedSpdx {
    #[serde(rename = "CC-BY-3.0")]
    CcBy3,
    #[serde(rename = "CC-BY-4.0")]
    CcBy4,
    #[serde(rename = "MIT")]
    Mit,
    #[serde(rename = "BSD-2-Clause")]
    Bsd2,
    #[serde(rename = "BSD-3-Clause")]
    Bsd3,
    #[serde(rename = "US-Gov-PD")]
    UsGovPd,
    #[serde(rename = "CC0-1.0")]
    Cc0,
    #[serde(rename = "PDM-1.0")]
    Pdm,
}

impl AllowedSpdx {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::UsGovPd => "US-Gov-PD",
            Self::Cc0 => "CC0-1.0",
            Self::Pdm => "PDM-1.0",
            Self::Mit => "MIT",
            Self::Bsd2 => "BSD-2-Clause",
            Self::Bsd3 => "BSD-3-Clause",
            Self::CcBy4 => "CC-BY-4.0",
            Self::CcBy3 => "CC-BY-3.0",
        }
    }

    pub fn zero_attribution_eligible(self) -> bool {
        matches!(self, Self::UsGovPd | Self::Cc0 | Self::Pdm)
    }

    /// CC-BY 3.0 has no 30-day automatic cure window upon accidental breach (R-17).
    pub fn requires_strict_cc_by_3_warning(self) -> bool {
        matches!(self, Self::CcBy3)
    }
}

#[derive(Debug, Error)]
pub enum LegalError {
    #[error("disallowed or unknown SPDX license: {0}")]
    DisallowedSpdx(String),
    #[error("trademarked logo or branded lab hardware matched denylist term: {0}")]
    TrademarkDenied(String),
    #[error("NIH BioArt Human Reference Atlas (Collection 2) must be CC-BY-4.0, never Public Domain")]
    NiaidHraMisclassified,
    #[error("failed to parse trademark denylist table: {0}")]
    DenylistParse(String),
    #[error("failed to read trademark denylist file: {0}")]
    DenylistIo(String),
}

/// Normalize upstream license strings strictly into the fail-closed allowlist.
pub fn parse_allowed_spdx(raw: &str) -> Result<AllowedSpdx, LegalError> {
    let norm = raw.trim().to_ascii_lowercase().replace('_', "-");
    match norm.as_str() {
        "us-gov-pd" | "public-domain" | "public domain" | "pd" => Ok(AllowedSpdx::UsGovPd),
        "cc0" | "cc-0" | "cc0-1.0" | "cc0 1.0" => Ok(AllowedSpdx::Cc0),
        "pdm" | "pdm-1.0" => Ok(AllowedSpdx::Pdm),
        "mit" => Ok(AllowedSpdx::Mit),
        "bsd-2-clause" | "bsd-2" => Ok(AllowedSpdx::Bsd2),
        "bsd-3-clause" | "bsd-3" | "bsd" => Ok(AllowedSpdx::Bsd3),
        "cc-by-4.0" | "cc by 4.0" | "cc-by" => Ok(AllowedSpdx::CcBy4),
        "cc-by-3.0" | "cc by 3.0" => Ok(AllowedSpdx::CcBy3),
        _ => Err(LegalError::DisallowedSpdx(raw.to_string())),
    }
}

/// Loadable trademark & biotech hardware trade-dress denylist with hidden search synonyms (R-17).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TrademarkDenylist {
    pub version: String,
    pub exact_brands: Vec<String>,
    pub software_logos: Vec<String>,
    pub hardware_trade_dress: Vec<String>,
    /// Brand query term (normalized lowercase) -> generic unbranded icon tags.
    pub search_synonyms: BTreeMap<String, Vec<String>>,
}

static DEFAULT_DENYLIST: OnceLock<TrademarkDenylist> = OnceLock::new();

/// Check whether `needle` appears as a contiguous whole-token phrase inside `haystack`.
fn contains_token_phrase(haystack: &[&str], needle: &[&str]) -> bool {
    if needle.is_empty() || needle.len() > haystack.len() {
        return false;
    }
    haystack.windows(needle.len()).any(|w| w == needle)
}

/// Normalize brand strings so underscores, hyphens, and spaces compare uniformly.
fn normalize_brand_text(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut prev_space = true;
    for ch in s.trim().chars() {
        let lower = ch.to_ascii_lowercase();
        if lower.is_ascii_alphanumeric() {
            out.push(lower);
            prev_space = false;
        } else if matches!(lower, '-' | '_' | ' ' | '\t' | '/' | '.') && !prev_space {
            out.push(' ');
            prev_space = true;
        }
    }
    if out.ends_with(' ') {
        out.pop();
    }
    out
}

/// Strip unquoted `# ...` TOML comments from a line.
fn strip_toml_comment(line: &str) -> &str {
    let mut in_quotes = false;
    let mut escaped = false;
    for (idx, ch) in line.char_indices() {
        if escaped {
            escaped = false;
            continue;
        }
        if ch == '\\' && in_quotes {
            escaped = true;
            continue;
        }
        if ch == '"' {
            in_quotes = !in_quotes;
        } else if ch == '#' && !in_quotes {
            return &line[..idx];
        }
    }
    line
}

fn unquote_toml_string(raw: &str) -> Result<String, LegalError> {
    let trimmed = raw.trim();
    if trimmed.len() >= 2 && trimmed.starts_with('"') && trimmed.ends_with('"') {
        let inner = &trimmed[1..trimmed.len() - 1];
        let mut out = String::with_capacity(inner.len());
        let mut chars = inner.chars();
        while let Some(c) = chars.next() {
            if c == '\\' {
                match chars.next() {
                    Some('"') => out.push('"'),
                    Some('\\') => out.push('\\'),
                    Some('n') => out.push('\n'),
                    Some('t') => out.push('\t'),
                    Some(other) => out.push(other),
                    None => {
                        return Err(LegalError::DenylistParse(
                            "unterminated escape in TOML string".into(),
                        ))
                    }
                }
            } else {
                out.push(c);
            }
        }
        Ok(out)
    } else {
        Err(LegalError::DenylistParse(format!(
            "expected quoted TOML string, got: {trimmed}"
        )))
    }
}

fn parse_toml_string_array(raw: &str) -> Result<Vec<String>, LegalError> {
    let trimmed = raw.trim();
    if !trimmed.starts_with('[') || !trimmed.ends_with(']') {
        return Err(LegalError::DenylistParse(format!(
            "expected TOML array [...], got: {trimmed}"
        )));
    }
    let inner = &trimmed[1..trimmed.len() - 1];
    let mut items = Vec::new();
    let mut cur = String::new();
    let mut in_quotes = false;
    let mut escaped = false;

    for ch in inner.chars() {
        if escaped {
            cur.push(ch);
            escaped = false;
            continue;
        }
        if ch == '\\' && in_quotes {
            cur.push(ch);
            escaped = true;
            continue;
        }
        if ch == '"' {
            in_quotes = !in_quotes;
            cur.push(ch);
        } else if ch == ',' && !in_quotes {
            let item = cur.trim();
            if !item.is_empty() {
                items.push(unquote_toml_string(item)?);
            }
            cur.clear();
        } else {
            cur.push(ch);
        }
    }
    let tail = cur.trim();
    if !tail.is_empty() {
        items.push(unquote_toml_string(tail)?);
    }
    Ok(items)
}

impl TrademarkDenylist {
    /// Return the embedded V1.0 default trademark & hardware denylist table (parsed once lazily).
    pub fn default_table() -> &'static Self {
        DEFAULT_DENYLIST.get_or_init(|| {
            Self::from_toml_str(DEFAULT_TRADEMARK_DENYLIST_TOML)
                .expect("embedded trademark_denylist.toml must be valid")
        })
    }

    /// Load a custom or updated trademark denylist table from a `.toml` file on disk.
    pub fn load_from_path(path: &Path) -> Result<Self, LegalError> {
        let content = std::fs::read_to_string(path)
            .map_err(|e| LegalError::DenylistIo(format!("{}: {e}", path.display())))?;
        Self::from_toml_str(&content)
    }

    /// Parse a `trademark_denylist.toml` document (pure Rust, zero extra dependencies, WASM-safe).
    pub fn from_toml_str(src: &str) -> Result<Self, LegalError> {
        let mut version = String::from("1.0");
        let mut exact_brands = Vec::new();
        let mut software_logos = Vec::new();
        let mut hardware_trade_dress = Vec::new();
        let mut search_synonyms: BTreeMap<String, Vec<String>> = BTreeMap::new();

        let mut section = String::new();
        let lines: Vec<&str> = src.lines().collect();
        let mut i = 0;

        while i < lines.len() {
            let clean = strip_toml_comment(lines[i]).trim();
            i += 1;
            if clean.is_empty() {
                continue;
            }
            if clean.starts_with('[') && clean.ends_with(']') {
                section = clean[1..clean.len() - 1].trim().to_ascii_lowercase();
                continue;
            }
            let Some(eq_pos) = clean.find('=') else {
                return Err(LegalError::DenylistParse(format!(
                    "expected key = value near: {clean}"
                )));
            };
            let raw_key = clean[..eq_pos].trim();
            let key = if raw_key.starts_with('"') && raw_key.ends_with('"') {
                unquote_toml_string(raw_key)?
            } else {
                raw_key.to_string()
            };
            let mut val = clean[eq_pos + 1..].trim().to_string();

            // Accumulate multi-line arrays until closing `]`
            if val.starts_with('[') && !val.ends_with(']') {
                while i < lines.len() {
                    let next_part = strip_toml_comment(lines[i]).trim();
                    i += 1;
                    if !next_part.is_empty() {
                        val.push(' ');
                        val.push_str(next_part);
                    }
                    if val.trim_end().ends_with(']') {
                        break;
                    }
                }
            }

            match section.as_str() {
                "meta" => {
                    if key == "version" {
                        version = unquote_toml_string(&val)?;
                    }
                }
                "denylist" => match key.as_str() {
                    "exact_brands" => {
                        exact_brands = parse_toml_string_array(&val)?
                            .into_iter()
                            .map(|s| s.trim().to_ascii_lowercase())
                            .collect();
                    }
                    "software_logos" => {
                        software_logos = parse_toml_string_array(&val)?
                            .into_iter()
                            .map(|s| s.trim().to_ascii_lowercase())
                            .collect();
                    }
                    "hardware_trade_dress" => {
                        hardware_trade_dress = parse_toml_string_array(&val)?
                            .into_iter()
                            .map(|s| s.trim().to_ascii_lowercase())
                            .collect();
                    }
                    _ => {}
                },
                "search_synonyms" => {
                    let norm_k = normalize_brand_text(&key);
                    let targets = parse_toml_string_array(&val)?;
                    search_synonyms.insert(norm_k, targets);
                }
                _ => {}
            }
        }

        Ok(Self {
            version,
            exact_brands,
            software_logos,
            hardware_trade_dress,
            search_synonyms,
        })
    }

    /// Check whether an icon's id, title, or author hits any trademark or hardware trade-dress rule.
    ///
    /// - `exact_brands` (short or ambiguous names like `r`, `julia`, `evident`, `bd`) match only
    ///   standalone normalized `id` or `title` (never personal `author` names or substrings).
    /// - `software_logos` match whole-token phrases in `id` or `title` (never personal `author` names).
    /// - `hardware_trade_dress` match whole-token phrases in `id`, `title`, or `author`.
    pub fn check(&self, id: &str, title: &str, author: &str) -> Result<(), LegalError> {
        let id_l = id.trim().to_ascii_lowercase();
        let title_l = title.trim().to_ascii_lowercase();
        let id_norm = normalize_brand_text(id);
        let title_norm = normalize_brand_text(title);
        let author_norm = normalize_brand_text(author);

        for exact in &self.exact_brands {
            let exact_norm = normalize_brand_text(exact);
            if id_l == *exact || title_l == *exact || id_norm == exact_norm || title_norm == exact_norm
            {
                return Err(LegalError::TrademarkDenied(exact.clone()));
            }
        }

        let id_tokens: Vec<&str> = id_norm.split_whitespace().collect();
        let title_tokens: Vec<&str> = title_norm.split_whitespace().collect();
        let author_tokens: Vec<&str> = author_norm.split_whitespace().collect();

        for term in &self.software_logos {
            let term_norm = normalize_brand_text(term);
            let term_tokens: Vec<&str> = term_norm.split_whitespace().collect();
            if contains_token_phrase(&id_tokens, &term_tokens)
                || contains_token_phrase(&title_tokens, &term_tokens)
            {
                return Err(LegalError::TrademarkDenied(term.clone()));
            }
        }

        for term in &self.hardware_trade_dress {
            let term_norm = normalize_brand_text(term);
            let term_tokens: Vec<&str> = term_norm.split_whitespace().collect();
            if contains_token_phrase(&id_tokens, &term_tokens)
                || contains_token_phrase(&title_tokens, &term_tokens)
                || contains_token_phrase(&author_tokens, &term_tokens)
            {
                return Err(LegalError::TrademarkDenied(term.clone()));
            }
        }

        Ok(())
    }

    /// Resolve a user search query (e.g. "10x Chromium", "Illumina MiSeq", "Eppendorf tube")
    /// into deduplicated generic unbranded labware/workflow icon tags.
    pub fn resolve_hidden_synonyms(&self, query: &str) -> Vec<String> {
        let q_norm = normalize_brand_text(query);
        if q_norm.is_empty() {
            return Vec::new();
        }
        let q_tokens: Vec<&str> = q_norm.split(' ').collect();
        let mut results: BTreeSet<String> = BTreeSet::new();

        for (brand_key, targets) in &self.search_synonyms {
            let matched = if brand_key.len() <= 2 {
                // Short brand aliases (like "r") must match a standalone token, never a substring!
                q_tokens.iter().any(|t| *t == brand_key)
            } else if brand_key.contains(' ') {
                q_norm.contains(brand_key.as_str())
            } else {
                q_tokens.iter().any(|t| *t == brand_key) || q_norm.contains(brand_key.as_str())
            };

            if matched {
                for t in targets {
                    results.insert(t.clone());
                }
            }
        }
        results.into_iter().collect()
    }

    /// Reverse lookup: return all hidden brand search aliases that should route to a generic tag
    /// (e.g., `"flow_cytometer"` -> `["cytoflex", "facsaria", "fortessa"]`).
    pub fn synonyms_for_generic_tag(&self, generic_tag: &str) -> Vec<String> {
        let target_norm = generic_tag.trim().to_ascii_lowercase();
        let mut out = Vec::new();
        for (brand_key, targets) in &self.search_synonyms {
            if targets
                .iter()
                .any(|t| t.eq_ignore_ascii_case(&target_norm))
            {
                out.push(brand_key.clone());
            }
        }
        out
    }
}

/// Check an icon against the default built-in V1.0 trademark & hardware trade-dress denylist.
pub fn check_trademark_firewall(id: &str, title: &str, author: &str) -> Result<(), LegalError> {
    TrademarkDenylist::default_table().check(id, title, author)
}

/// Guard against D02/R-17's NIH BioArt HRA misclassification trap.
pub fn validate_source_license_invariants(
    source: &str,
    collection: Option<&str>,
    spdx: AllowedSpdx,
) -> Result<(), LegalError> {
    if source == "niaid_bioart" {
        if let Some(col) = collection {
            let col_l = col.to_ascii_lowercase();
            if (col_l.contains("human reference atlas") || col_l.contains("hra"))
                && spdx.zero_attribution_eligible()
            {
                return Err(LegalError::NiaidHraMisclassified);
            }
        }
    }
    Ok(())
}
