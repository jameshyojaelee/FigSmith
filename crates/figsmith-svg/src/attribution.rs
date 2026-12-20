use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::license::AllowedSpdx;
use crate::normalizer::NormalizedIcon;

/// Minimal provenance record needed to generate semantic Methods / Figure Legend credits.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AttributionAsset {
    pub id: String,
    pub title: String,
    pub source: String,
    pub source_url: String,
    pub author: String,
    pub spdx: AllowedSpdx,
    #[serde(default)]
    pub modifications_history: Vec<String>,
}

impl From<&NormalizedIcon> for AttributionAsset {
    fn from(icon: &NormalizedIcon) -> Self {
        Self {
            id: icon.id.clone(),
            title: icon.title.clone(),
            source: icon.source.clone(),
            source_url: icon.source_url.clone(),
            author: icon.author.clone(),
            spdx: icon.spdx,
            modifications_history: icon.modifications_history.clone(),
        }
    }
}

/// Non-dismissible legal warning emitted whenever any CC-BY-3.0 asset is used (Ruling R-17).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CcBy3Warning {
    pub non_dismissible: bool,
    pub spdx: String,
    pub source: String,
    pub author: String,
    pub asset_ids: Vec<String>,
    pub message: String,
}

/// Deduplicated attribution entry grouped by `(spdx, source_display, author)`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AttributionEntry {
    pub source_key: String,
    pub source_display: String,
    pub author: String,
    pub spdx: AllowedSpdx,
    pub requires_attribution: bool,
    pub non_dismissible_cc_by_3: bool,
    pub unique_asset_ids: Vec<String>,
    pub unique_titles: Vec<String>,
    pub instance_count: usize,
    pub sample_urls: Vec<String>,
    /// Retained CC-BY 4.0 §3(a)(1)(B) modification disclosures across deduplicated assets.
    pub modifications_disclosed: Vec<String>,
}

/// Publication-ready semantic attribution output for UI badges, figure legends, Methods, and SVG/XMP rights.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AttributionReport {
    pub total_instances: usize,
    pub unique_assets: usize,
    pub zero_attribution_only: bool,
    pub requires_attribution: bool,
    pub has_cc_by_3_warning: bool,
    pub cc_by_3_non_dismissible_warnings: Vec<CcBy3Warning>,
    pub entries: Vec<AttributionEntry>,
    pub figure_legend_text: String,
    pub methods_text: String,
    pub xmp_dc_rights: String,
}

fn canonical_source_display(source: &str) -> String {
    match source.trim().to_ascii_lowercase().as_str() {
        "niaid_bioart" => "NIH NIAID BioArt".to_string(),
        "reactome" => "Reactome Icon Library".to_string(),
        "bioicons_servier" => "Servier Medical Art (via Bioicons)".to_string(),
        "servier_smart" => "Servier Medical Art".to_string(),
        "bioicons_community" | "bioicons" => "Bioicons".to_string(),
        "healthicons" => "Health Icons".to_string(),
        "scidraw" => "SciDraw".to_string(),
        "phylopic" => "PhyloPic".to_string(),
        other if !other.is_empty() => source.trim().to_string(),
        _ => "Unknown Source".to_string(),
    }
}

fn license_human_label(spdx: AllowedSpdx) -> &'static str {
    match spdx {
        AllowedSpdx::CcBy3 => "CC BY 3.0",
        AllowedSpdx::CcBy4 => "CC BY 4.0",
        AllowedSpdx::Mit => "MIT License",
        AllowedSpdx::Bsd2 => "BSD-2-Clause License",
        AllowedSpdx::Bsd3 => "BSD-3-Clause License",
        AllowedSpdx::UsGovPd => "US Government Public Domain",
        AllowedSpdx::Cc0 => "CC0 1.0 Public Domain Dedication",
        AllowedSpdx::Pdm => "Public Domain Mark 1.0",
    }
}

fn join_prose_list(items: &[String]) -> String {
    match items.len() {
        0 => String::new(),
        1 => items[0].clone(),
        2 => format!("{} and {}", items[0], items[1]),
        _ => {
            let head = items[..items.len() - 1].join(", ");
            format!("{head}, and {}", items[items.len() - 1])
        }
    }
}

#[derive(Default)]
struct GroupAccumulator {
    source_key: String,
    source_display: String,
    author: String,
    spdx: Option<AllowedSpdx>,
    asset_ids: BTreeSet<String>,
    titles: BTreeSet<String>,
    urls: BTreeSet<String>,
    modifications: BTreeSet<String>,
    instance_count: usize,
}

/// Generate deduplicated Methods/Figure Legend credits, XMP rights string, and
/// non-dismissible CC-BY-3.0 warning flags for any set of canvas icons (Ruling R-17).
pub fn format_semantic_attribution(assets: &[AttributionAsset]) -> AttributionReport {
    let mut unique_ids = BTreeSet::new();
    // Key sorted by (AllowedSpdx [CC-BY-3.0 first!], source_display, author)
    let mut groups: BTreeMap<(AllowedSpdx, String, String), GroupAccumulator> = BTreeMap::new();

    for asset in assets {
        unique_ids.insert(asset.id.clone());
        let src_disp = canonical_source_display(&asset.source);
        let author = if asset.author.trim().is_empty() {
            src_disp.clone()
        } else {
            asset.author.trim().to_string()
        };
        let key = (asset.spdx, src_disp.clone(), author.clone());
        let acc = groups.entry(key).or_insert_with(|| GroupAccumulator {
            source_key: asset.source.clone(),
            source_display: src_disp,
            author,
            spdx: Some(asset.spdx),
            ..Default::default()
        });
        acc.instance_count += 1;
        acc.asset_ids.insert(asset.id.clone());
        if !asset.title.trim().is_empty() {
            acc.titles.insert(asset.title.trim().to_string());
        }
        if !asset.source_url.trim().is_empty() {
            acc.urls.insert(asset.source_url.trim().to_string());
        }
        for m in &asset.modifications_history {
            let trimmed = m.trim();
            if !trimmed.is_empty() {
                acc.modifications.insert(trimmed.to_string());
            }
        }
    }

    let mut entries = Vec::with_capacity(groups.len());
    let mut cc_by_3_warnings = Vec::new();

    for (_, acc) in groups {
        let spdx = acc.spdx.expect("group populated with spdx");
        let req_attr = !spdx.zero_attribution_eligible();
        let is_cc3 = spdx.requires_strict_cc_by_3_warning();
        let asset_ids: Vec<String> = acc.asset_ids.into_iter().collect();

        if is_cc3 {
            cc_by_3_warnings.push(CcBy3Warning {
                non_dismissible: true,
                spdx: spdx.as_str().to_string(),
                source: acc.source_display.clone(),
                author: acc.author.clone(),
                asset_ids: asset_ids.clone(),
                message: format!(
                    "NON-DISMISSIBLE CC-BY-3.0 ATTRIBUTION REQUIRED: {} by {} ({} asset(s)). \
                     CC-BY 3.0 has NO 30-day automatic cure period upon omission; retain attribution \
                     in figure legend/Methods and exported metadata.",
                    acc.source_display,
                    acc.author,
                    asset_ids.len()
                ),
            });
        }

        entries.push(AttributionEntry {
            source_key: acc.source_key,
            source_display: acc.source_display,
            author: acc.author,
            spdx,
            requires_attribution: req_attr,
            non_dismissible_cc_by_3: is_cc3,
            unique_asset_ids: asset_ids,
            unique_titles: acc.titles.into_iter().collect(),
            instance_count: acc.instance_count,
            sample_urls: acc.urls.into_iter().take(3).collect(),
            modifications_disclosed: acc.modifications.into_iter().collect(),
        });
    }

    let required_entries: Vec<&AttributionEntry> =
        entries.iter().filter(|e| e.requires_attribution).collect();
    let pd_entries: Vec<&AttributionEntry> =
        entries.iter().filter(|e| !e.requires_attribution).collect();

    let requires_attribution = !required_entries.is_empty();
    let zero_attribution_only = !requires_attribution;
    let has_cc_by_3_warning = !cc_by_3_warnings.is_empty();

    // Compact figure legend credit (only mandatory attribution sources)
    let figure_legend_text = if required_entries.is_empty() {
        String::new()
    } else {
        let clauses: Vec<String> = required_entries
            .iter()
            .map(|e| {
                let credit_owner = if e.author.eq_ignore_ascii_case(&e.source_display) {
                    e.source_display.clone()
                } else {
                    format!("{} ({})", e.author, e.source_display)
                };
                if e.modifications_disclosed.is_empty() {
                    format!("{credit_owner} [{}]", license_human_label(e.spdx))
                } else {
                    format!(
                        "{credit_owner} [{}; modified in FigSmith]",
                        license_human_label(e.spdx)
                    )
                }
            })
            .collect();
        format!(
            "Vector illustrations adapted from {}.",
            join_prose_list(&clauses)
        )
    };

    // Detailed Methods / Acknowledgments text (includes modification chain & optional PD note)
    let methods_text = if entries.is_empty() {
        String::new()
    } else {
        let mut parts = Vec::new();
        if !required_entries.is_empty() {
            let detailed: Vec<String> = required_entries
                .iter()
                .map(|e| {
                    let titles_note = if e.unique_titles.is_empty() {
                        String::new()
                    } else {
                        let shown: Vec<&str> =
                            e.unique_titles.iter().take(4).map(|s| s.as_str()).collect();
                        let extra = if e.unique_titles.len() > 4 {
                            format!(", +{} more", e.unique_titles.len() - 4)
                        } else {
                            String::new()
                        };
                        format!(" ({}{extra})", shown.join(", "))
                    };
                    let url_note = e
                        .sample_urls
                        .first()
                        .map(|u| format!(", {u}"))
                        .unwrap_or_default();
                    let mod_note = if e.modifications_disclosed.is_empty() {
                        String::new()
                    } else {
                        format!(
                            "; modifications: {}",
                            e.modifications_disclosed.join(" | ")
                        )
                    };
                    format!(
                        "{} by {}{} [{} ({}){}{}]",
                        e.source_display,
                        e.author,
                        titles_note,
                        license_human_label(e.spdx),
                        e.spdx.as_str(),
                        url_note,
                        mod_note
                    )
                })
                .collect();
            parts.push(format!(
                "Figure panels incorporate vector assets adapted from {}.",
                join_prose_list(&detailed)
            ));
        }
        if !pd_entries.is_empty() {
            let pd_names: Vec<String> = pd_entries
                .iter()
                .map(|e| format!("{} ({})", e.source_display, e.spdx.as_str()))
                .collect();
            parts.push(format!(
                "Additional zero-attribution public-domain vector assets were sourced from {}.",
                join_prose_list(&pd_names)
            ));
        }
        parts.join(" ")
    };

    // Concise dc:rights string for SVG/PDF XMP metadata preservation (R-17)
    let xmp_dc_rights = if entries.is_empty() {
        String::new()
    } else {
        entries
            .iter()
            .map(|e| format!("{} ({}) [{}]", e.source_display, e.author, e.spdx.as_str()))
            .collect::<Vec<_>>()
            .join("; ")
    };

    AttributionReport {
        total_instances: assets.len(),
        unique_assets: unique_ids.len(),
        zero_attribution_only,
        requires_attribution,
        has_cc_by_3_warning,
        cc_by_3_non_dismissible_warnings: cc_by_3_warnings,
        entries,
        figure_legend_text,
        methods_text,
        xmp_dc_rights,
    }
}

/// Convenience wrapper to format semantic attribution directly from `NormalizedIcon` slices.
pub fn format_icons_attribution(icons: &[NormalizedIcon]) -> AttributionReport {
    let assets: Vec<AttributionAsset> = icons.iter().map(AttributionAsset::from).collect();
    format_semantic_attribution(&assets)
}
