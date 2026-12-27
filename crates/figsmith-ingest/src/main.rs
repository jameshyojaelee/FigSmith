mod pack;

use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

use figsmith_svg::color_oklab::StudioTheme;
use figsmith_svg::contact_sheet::{render_contact_sheet_png, ContactTile};
use figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_svg::normalizer::{
    process_icon, AnchorPort, IconInputMeta, NormalizeOptions, NormalizedIcon,
};
use pack::{
    build_fspack, build_v4_search_index, read_pack_manifest_ruzstd, sha256_hex, verify_fspack,
    PackBuildSummary, PackIconRecord, PackSpec, SemanticsMeta, WebPackManifestEntry,
    WebPacksManifest, CORE_HERO_MAX_BYTES,
};

const HERO_ICON_MAX_NORM_BYTES: usize = 275_000;
const DEFAULT_HERO_COUNT: usize = 57020;

/// Cohesive studio-shaded & editorial flat-scientific biomedical art sources ONLY for `pack-core-hero.fspack`.
const COHESIVE_MEDICAL_ART_SOURCES: &[&str] = &[
    "niaid_bioart",
    "bioicons_servier",
    "figsmith_studio",
    "figsmith_editorial",
];

/// 15 mandatory Home Showcase IDs + flagship featured hero IDs pinned inside `pack-core-hero.fspack`.
const PINNED_SHOWCASE_AND_HERO_IDS: &[&str] = &[
    // 15 mandatory Home Showcase figures (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md)
    "bioicons_servier_servier_t_lymphocyte",
    "bioicons_servier_servier_cancerous_cell_1",
    "bioicons_servier_servier_protein_1",
    "bioicons_servier_servier_protein_8",
    "bioicons_servier_servier_protein_2",
    "bioicons_servier_servier_protein_11",
    "bioicons_servier_servier_protein_22",
    "bioicons_servier_servier_liver_3d",
    "bioicons_servier_servier_kidney_2",
    "bioicons_servier_servier_spleen_1",
    "niaid_282",
    "niaid_449",
    "niaid_647",
    "niaid_408",
    "niaid_161",
    // Flagship shaded biomedical staples
    "niaid_191",
    "niaid_169",
    "niaid_505",
    "niaid_380",
    "niaid_438",
    "niaid_464",
    "niaid_400",
    "niaid_36",
    "niaid_703",
    "niaid_352",
    "niaid_651",
    "niaid_891",
    "niaid_700",
    "niaid_126",
    "niaid_763",
    "niaid_631",
    "niaid_501",
    "niaid_966",
    "niaid_535",
    "bioicons_servier_servier_lymphocytes_5",
    "bioicons_servier_servier_monocyte_9",
    "bioicons_servier_servier_macrophage",
    "bioicons_servier_servier_12_well_plate",
    "bioicons_servier_servier_incubator",
    "bioicons_servier_servier_microscope",
    "bioicons_servier_servier_microtube_open_blue",
    "bioicons_servier_servier_heart_one_color",
    "bioicons_servier_servier_heart_front",
    "bioicons_servier_servier_brain_1",
];

const EXACT_NONBIO_TITLES: &[&str] = &[
    "person", "gradient", "bracket", "plate", "egg", "earth", "heat",
    "chicken", "mushroom", "spring", "summer", "winter", "autumn", "day", "night",
    "sun", "oil", "salt", "sugar", "butter", "cheese", "bread", "flour", "pasta",
    "rice", "salad", "salami", "steak", "toast", "cake", "burger", "cereal",
    "yoghurt", "quark", "sweets", "pepper", "lemonade", "wine", "baguette",
    "bath", "book", "clock", "faucet", "fork", "knife", "spoon", "pan", "pipe",
    "key", "hat", "glasses", "table", "toilet", "waterbottle", "cigar", "cigarette",
    "labbook", "notepad", "notebook", "pencil", "sunscreen", "city", "cityscape",
    "funding", "pet", "carrying", "desk job", "migrant worker", "grass", "scissors",
    "sunflower", "walnuts", "peanuts", "stakeholders", "presentation", "ananas",
    "banana", "cabbage", "carrot", "eggplant", "kiwi", "leek", "lemon", "olive",
    "orange", "paprika", "pear", "potato", "radish", "raspberry", "strawberry", "tomato",
    "corn", "bell pepper", "white beans", "peach 1", "peach 2",
];

const NONBIO_DENY_WORDS: &[&str] = &[
    "bathtub", "pizza", "burger", "sandwich", "coffee", "wine", "beer", "alcohol",
    "cigar", "cigarette", "smoke", "smoking", "car", "bus", "bicycle", "bike",
    "house", "home", "city", "cityscape", "bed", "chair", "couch", "sofa", "desk", "table",
    "clock", "watch", "stopwatch", "phone", "television", "tv", "computer", "laptop",
    "umbrella", "shoe", "hat", "shirt", "dress", "pants", "glasses", "sunglasses",
    "sunscreen", "cloud", "rain", "walnut", "walnuts", "peanut", "peanuts", "apple",
    "banana", "ananas", "carrot", "carot", "cabbage", "eggplant", "kiwi", "leek",
    "lemon", "lemonade", "olive", "paprika", "peach", "pear", "potato", "radish",
    "raspberry", "strawberry", "tomato", "corn", "rice", "baguette", "toast",
    "butter", "cheese", "cereal", "flour", "pasta", "salad", "salami", "sweets",
    "steak", "yoghurt", "quark", "spices", "spice", "soda", "beans", "thuna", "tuna",
    "fries", "fried", "chocolate", "kettle", "milk", "waterbottle", "fork", "knife",
    "spoon", "pan", "picnic", "basket", "faucet", "padlock", "traffic", "funding",
    "money", "coin", "dollar", "medal", "trophy", "calendar", "trash", "bin",
    "toilet", "shower", "toothbrush", "soap", "sport", "avatar", "bracket", "brace",
    "silhouette", "outline", "unisex", "thought", "hiking", "hiker", "walking",
    "dietetics", "migrant", "notepad", "notebook", "labbook", "pencil", "arrow3d",
    "truck", "dispenser", "lecturing", "stakeholders", "presentation", "sunflower",
    "scissors", "robot",
];

const NONBIO_DENY_PHRASES: &[&str] = &[
    "fish cooked", "fish_cooked", "fish food", "fish_food", "egg food", "egg_food",
    "cracked egg", "fried egg", "weight scale", "weight_scale", "scale balanced",
    "scale imbalanced", "person standing", "person_standing", "woman standing",
    "woman_standing", "man standing", "man_standing", "man coughing", "man entering",
    "man upper body", "mature man", "mature adult", "long hair person", "short hair person",
    "person in hat", "male child", "child back", "group of people", "female upper profile",
    "check mark", "cross mark", "check list", "air travel", "org network", "thought bubble",
    "glass water", "glass milk", "glass cold", "glass orange", "herb jar", "hot chocolate",
    "hot tea", "sand clock", "desk job", "hand washing", "male symbol", "female symbol",
    "raised leg", "date palm", "humanfemale", "arrow 3d", "arrow_3d", "up 3d", "down 3d",
    "pot pressure", "pot water", "tea kettle", "table cloth", "sun glasses", "uv radition",
    "can soda", "canned beans", "canned thuna", "computer screen", "computer monitor",
    "pickup truck", "tape dispenser", "scientist lecturing", "scientist collaborating",
];

const EXACT_NONBIO_IDS: &[&str] = &[
    "bioicons_servier_servier_bath",
    "bioicons_servier_servier_bread",
    "bioicons_servier_servier_egg",
    "bioicons_servier_servier_plate",
    "bioicons_servier_servier_chicken",
    "bioicons_servier_servier_mushroom",
    "bioicons_servier_servier_earth",
    "bioicons_servier_servier_heat",
    "bioicons_servier_servier_pet",
    "niaid_802",
];

const VALID_VISUAL_CATEGORIES: &[&str] = &[
    "cells-immune",
    "receptors-membranes",
    "dna-rna-crispr",
    "organelles",
    "viruses-microbes",
    "animals-anatomy",
    "labware-assays",
    "proteins-molecules",
    "signaling-arrows",
    "clinical-medical",
];

type TileData = (String, String, String, (u8, u8, u8));
type BespokeStudioLoad = (Vec<PackIconRecord>, BTreeMap<String, String>);
use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize)]
struct InputManifestEntry {
    file: String,
    meta: IconInputMeta,
    #[serde(default)]
    visual_category: Option<String>,
    #[serde(default)]
    expect_reject: bool,
    #[serde(default)]
    doi: Option<String>,
    #[serde(default)]
    semantics: SemanticsMeta,
}

#[derive(Debug, Serialize)]
struct RejectRecord {
    id: String,
    source: String,
    expected: bool,
    error: String,
}

#[derive(Debug, Serialize)]
struct NormalizedIconSummary {
    id: String,
    title: String,
    source: String,
    spdx: String,
    zero_attribution_eligible: bool,
    cc_by_3_strict_warning: bool,
    tier: String,
    viewbox: String,
    silhouette_iou: f32,
    stroke_min_before_px: Option<f32>,
    stroke_min_after_px: Option<f32>,
    added_contour: bool,
    kill_switch: bool,
    raw_bytes: usize,
    norm_bytes: usize,
}

#[derive(Debug, Serialize)]
struct IngestReport {
    total_inputs: usize,
    passed_count: usize,
    rejected_expected_count: usize,
    rejected_unexpected_count: usize,
    kill_switch_downgrades: usize,
    median_silhouette_iou: f32,
    mean_raw_bytes: usize,
    mean_norm_bytes: usize,
    tier_counts: BTreeMap<String, usize>,
    source_counts: BTreeMap<String, usize>,
    license_counts: BTreeMap<String, usize>,
    category_counts: BTreeMap<String, usize>,
    zero_attribution_count: usize,
    cc_by_3_count: usize,
    packs: Vec<PackBuildSummary>,
    contact_sheets: Vec<String>,
    rejects: Vec<RejectRecord>,
    icons: Vec<NormalizedIconSummary>,
}

#[derive(Debug, Serialize)]
struct PacksIndexFile {
    schema_version: String,
    total_packs: usize,
    packs: Vec<PackBuildSummary>,
}

#[derive(Debug, Deserialize)]
struct ArtBibleFile {
    batches: Vec<ArtBibleBatch>,
}

#[derive(Debug, Deserialize)]
struct ArtBibleBatch {
    batch_id: String,
    #[serde(default)]
    title: String,
    icons: Vec<ArtBibleIcon>,
}

#[derive(Debug, Deserialize)]
struct ArtBibleIcon {
    id: String,
    title: String,
    category: String,
    #[serde(default)]
    tags: Vec<String>,
}

fn source_badge_rgb(source: &str) -> (u8, u8, u8) {
    match source {
        "niaid_bioart" => (56, 189, 248),        // Sky blue
        "reactome" => (52, 211, 153),            // Emerald
        "bioicons_servier" => (251, 191, 36),    // Amber
        "bioicons_community" => (167, 139, 250), // Violet
        "healthicons" => (244, 114, 182),        // Pink
        "scidraw" => (251, 146, 60),             // Orange
        "figsmith_studio" => (16, 185, 129),     // FigSmith Studio Emerald
        "figsmith_editorial" => (75, 120, 166),  // FigSmith Editorial Slate Blue
        _ => (148, 163, 184),
    }
}

fn short_source(source: &str) -> &'static str {
    match source {
        "niaid_bioart" => "NIAID",
        "reactome" => "REACT",
        "bioicons_servier" => "SERVR",
        "bioicons_community" => "BIOIC",
        "healthicons" => "HLTH",
        "scidraw" => "SCIDW",
        "figsmith_studio" => "FSTUD",
        "figsmith_editorial" => "FEDIT",
        _ => "OTHER",
    }
}

/// Convert a generated file path into a forward-slash repo-relative string whenever
/// it sits under `repo_root`, preventing machine-local absolute paths from leaking into JSON reports.
fn repo_relative_display(path: &Path, repo_root: Option<&Path>) -> String {
    if let Some(root) = repo_root.filter(|r| !r.as_os_str().is_empty()) {
        if let Ok(rel) = path.strip_prefix(root) {
            return rel.to_string_lossy().replace('\\', "/");
        }
        if let (Ok(abs_p), Ok(abs_r)) = (fs::canonicalize(path), fs::canonicalize(root)) {
            if let Ok(rel) = abs_p.strip_prefix(&abs_r) {
                return rel.to_string_lossy().replace('\\', "/");
            }
        }
    }
    path.to_string_lossy().replace('\\', "/")
}

/// Load and OWASP-sanitize all bespoke `figsmith_studio` CC0-1.0 SVG icons described in
/// `corpus/bespoke_studio/ART_BIBLE_AND_ICON_PACKS.json` from `corpus/bespoke_studio/batch_<batch_id>/<id>.svg`.
/// Runs every SVG through `figsmith_svg::firewall::sanitize_and_validate` verbatim without
/// flattening or mutating studio gradients.
fn load_bespoke_studio_records(
    corpus_dir: &Path,
) -> Result<BespokeStudioLoad, Box<dyn std::error::Error>> {
    let corpus_abs = fs::canonicalize(corpus_dir).unwrap_or_else(|_| corpus_dir.to_path_buf());
    let art_bible_path = corpus_abs
        .join("bespoke_studio")
        .join("ART_BIBLE_AND_ICON_PACKS.json");
    let art_bible: ArtBibleFile = serde_json::from_str(&fs::read_to_string(&art_bible_path)?)?;

    let fw_cfg = FirewallConfig::default();
    let mut records: Vec<PackIconRecord> = Vec::new();
    let mut svgs: BTreeMap<String, String> = BTreeMap::new();

    for batch in &art_bible.batches {
        let batch_dir = corpus_abs
            .join("bespoke_studio")
            .join(format!("batch_{}", batch.batch_id));
        for icon in &batch.icons {
            if !VALID_VISUAL_CATEGORIES.contains(&icon.category.as_str()) {
                return Err(format!(
                    "bespoke studio icon '{}' has invalid category '{}'",
                    icon.id, icon.category
                )
                .into());
            }
            let svg_file = batch_dir.join(format!("{}.svg", icon.id));
            let raw_svg = fs::read_to_string(&svg_file).map_err(|e| {
                format!(
                    "failed to read bespoke studio SVG '{}': {e}",
                    svg_file.display()
                )
            })?;
            let prepass = sanitize_and_validate(&raw_svg, &fw_cfg).map_err(|e| {
                format!(
                    "bespoke studio SVG '{}' failed OWASP firewall validation: {e}",
                    icon.id
                )
            })?;

            let sha256_raw = sha256_hex(raw_svg.as_bytes());
            let sha256_norm = sha256_hex(prepass.clean_xml.as_bytes());
            let raw_bytes = raw_svg.len();
            let norm_bytes = prepass.clean_xml.len();

            let anchor_ports = vec![
                AnchorPort {
                    name: "north".to_string(),
                    x: 64.0,
                    y: 10.0,
                },
                AnchorPort {
                    name: "east".to_string(),
                    x: 118.0,
                    y: 64.0,
                },
                AnchorPort {
                    name: "south".to_string(),
                    x: 64.0,
                    y: 118.0,
                },
                AnchorPort {
                    name: "west".to_string(),
                    x: 10.0,
                    y: 64.0,
                },
            ];

            let collection_label = if batch.title.is_empty() {
                format!("FigSmith Studio Batch {}", batch.batch_id)
            } else {
                format!("FigSmith Studio Batch {}: {}", batch.batch_id, batch.title)
            };

            let record = PackIconRecord {
                id: icon.id.clone(),
                title: icon.title.clone(),
                source: "figsmith_studio".to_string(),
                source_url: "https://figsmith.bioforhumanity.org/studio-icons".to_string(),
                author: "FigSmith Studio".to_string(),
                collection: Some(collection_label),
                doi: None,
                spdx: "CC0-1.0".to_string(),
                zero_attribution_eligible: true,
                cc_by_3_strict_warning: false,
                category: icon.category.clone(),
                tier: "PreserveVerbatimSanitized".to_string(),
                viewbox_width: 128.0,
                viewbox_height: 128.0,
                sha256_raw,
                sha256_norm,
                raw_bytes,
                norm_bytes,
                silhouette_iou: 1.0,
                kill_switch_triggered: false,
                modifications_history: vec![
                    "Authored verbatim by FigSmith Studio (CC0-1.0)".to_string(),
                    "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)".to_string(),
                ],
                anchor_ports,
                semantics: SemanticsMeta {
                    ontology_ids: Vec::new(),
                    synonyms: icon.tags.clone(),
                    hidden_search_aliases: Vec::new(),
                },
                svg_path: format!("svgs/{}.svg", icon.id),
            };

            svgs.insert(icon.id.clone(), prepass.clean_xml);
            records.push(record);
        }
    }

    records.sort_by(|a, b| a.id.cmp(&b.id));
    Ok((records, svgs))
}

/// Load and OWASP-sanitize all matte Editorial Flat-Scientific (`figsmith_editorial`) CC0-1.0 SVG icons
/// described in `corpus/editorial_scientific/EDITORIAL_SCIENTIFIC_BIBLE.json` from `corpus/editorial_scientific/batch_{01..16}/<id>.svg`.
/// Runs every SVG through `figsmith_svg::firewall::sanitize_and_validate` verbatim (`PreserveVerbatimSanitized`).
fn load_editorial_scientific_records(
    corpus_dir: &Path,
) -> Result<BespokeStudioLoad, Box<dyn std::error::Error>> {
    let corpus_abs = fs::canonicalize(corpus_dir).unwrap_or_else(|_| corpus_dir.to_path_buf());
    let bible_path = corpus_abs
        .join("editorial_scientific")
        .join("EDITORIAL_SCIENTIFIC_BIBLE.json");
    let bible: ArtBibleFile = serde_json::from_str(&fs::read_to_string(&bible_path)?)?;

    let fw_cfg = FirewallConfig::default();
    let mut records: Vec<PackIconRecord> = Vec::new();
    let mut svgs: BTreeMap<String, String> = BTreeMap::new();

    for (idx, batch) in bible.batches.iter().enumerate() {
        let batch_dir = corpus_abs
            .join("editorial_scientific")
            .join(format!("batch_{:02}", idx + 1));
        for icon in &batch.icons {
            if !VALID_VISUAL_CATEGORIES.contains(&icon.category.as_str()) {
                return Err(format!(
                    "editorial scientific icon '{}' has invalid category '{}'",
                    icon.id, icon.category
                )
                .into());
            }
            let svg_file = batch_dir.join(format!("{}.svg", icon.id));
            let raw_svg = fs::read_to_string(&svg_file).map_err(|e| {
                format!(
                    "failed to read editorial scientific SVG '{}': {e}",
                    svg_file.display()
                )
            })?;
            let prepass = sanitize_and_validate(&raw_svg, &fw_cfg).map_err(|e| {
                format!(
                    "editorial scientific SVG '{}' failed OWASP firewall validation: {e}",
                    icon.id
                )
            })?;

            let sha256_raw = sha256_hex(raw_svg.as_bytes());
            let sha256_norm = sha256_hex(prepass.clean_xml.as_bytes());
            let raw_bytes = raw_svg.len();
            let norm_bytes = prepass.clean_xml.len();

            let anchor_ports = vec![
                AnchorPort {
                    name: "north".to_string(),
                    x: 64.0,
                    y: 14.0,
                },
                AnchorPort {
                    name: "east".to_string(),
                    x: 114.0,
                    y: 64.0,
                },
                AnchorPort {
                    name: "south".to_string(),
                    x: 64.0,
                    y: 114.0,
                },
                AnchorPort {
                    name: "west".to_string(),
                    x: 14.0,
                    y: 64.0,
                },
            ];

            let collection_label = if batch.title.is_empty() {
                format!("FigSmith Editorial Batch {:02} ({})", idx + 1, batch.batch_id)
            } else {
                format!("FigSmith Editorial Batch {:02}: {}", idx + 1, batch.title)
            };

            let record = PackIconRecord {
                id: icon.id.clone(),
                title: icon.title.clone(),
                source: "figsmith_editorial".to_string(),
                source_url: "https://figsmith.bioforhumanity.org/editorial-icons".to_string(),
                author: "FigSmith Editorial".to_string(),
                collection: Some(collection_label),
                doi: None,
                spdx: "CC0-1.0".to_string(),
                zero_attribution_eligible: true,
                cc_by_3_strict_warning: false,
                category: icon.category.clone(),
                tier: "PreserveVerbatimSanitized".to_string(),
                viewbox_width: 128.0,
                viewbox_height: 128.0,
                sha256_raw,
                sha256_norm,
                raw_bytes,
                norm_bytes,
                silhouette_iou: 1.0,
                kill_switch_triggered: false,
                modifications_history: vec![
                    "Authored verbatim by FigSmith Editorial (CC0-1.0)".to_string(),
                    "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)".to_string(),
                ],
                anchor_ports,
                semantics: SemanticsMeta {
                    ontology_ids: Vec::new(),
                    synonyms: icon.tags.clone(),
                    hidden_search_aliases: Vec::new(),
                },
                svg_path: format!("svgs/{}.svg", icon.id),
            };

            svgs.insert(icon.id.clone(), prepass.clean_xml);
            records.push(record);
        }
    }

    // Also load any compact zstd-compressed expansion_50k shards (`shard_v2_*.jsonl.zst`)
    let exp_dir = corpus_abs.join("editorial_scientific").join("expansion_50k");
    if exp_dir.is_dir() {
        let mut shard_files: Vec<PathBuf> = fs::read_dir(&exp_dir)?
            .filter_map(|e| e.ok().map(|e| e.path()))
            .filter(|p| {
                p.file_name()
                    .and_then(|s| s.to_str())
                    .is_some_and(|n| n.starts_with("shard_v2_") && n.ends_with(".jsonl.zst"))
            })
            .collect();
        shard_files.sort();

        #[derive(serde::Deserialize)]
        struct ExpansionShardRow {
            id: String,
            title: String,
            category: String,
            #[serde(default)]
            collection: String,
            #[serde(default)]
            tags: Vec<String>,
            #[serde(default)]
            ontology: Vec<String>,
            #[serde(default)]
            formula: Option<String>,
            svg: String,
        }

        let mut seen_ids: BTreeSet<String> = records.iter().map(|r| r.id.clone()).collect();
        let default_ports = vec![
            AnchorPort { name: "north".to_string(), x: 64.0, y: 14.0 },
            AnchorPort { name: "east".to_string(), x: 114.0, y: 64.0 },
            AnchorPort { name: "south".to_string(), x: 64.0, y: 114.0 },
            AnchorPort { name: "west".to_string(), x: 14.0, y: 64.0 },
        ];
        let default_mods = vec![
            "Authored verbatim by FigSmith Editorial (CC0-1.0)".to_string(),
            "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)".to_string(),
        ];

        for sf in shard_files {
            use std::io::Read;
            let compressed = fs::read(&sf)?;
            let mut dec = ruzstd::decoding::StreamingDecoder::new(std::io::Cursor::new(&compressed))
                .map_err(|e| format!("ruzstd header error in '{}': {e:?}", sf.display()))?;
            let mut raw_jsonl = String::new();
            dec.read_to_string(&mut raw_jsonl)
                .map_err(|e| format!("ruzstd decode error in '{}': {e}", sf.display()))?;

            for (lineno, line) in raw_jsonl.lines().enumerate() {
                let trimmed = line.trim();
                if trimmed.is_empty() {
                    continue;
                }
                let row: ExpansionShardRow = serde_json::from_str(trimmed).map_err(|e| {
                    format!("JSON parse error in '{}' line {}: {e}", sf.display(), lineno + 1)
                })?;
                if !VALID_VISUAL_CATEGORIES.contains(&row.category.as_str()) {
                    return Err(format!(
                        "expansion icon '{}' has invalid category '{}'",
                        row.id, row.category
                    )
                    .into());
                }
                if !seen_ids.insert(row.id.clone()) {
                    return Err(format!(
                        "duplicate editorial icon ID '{}' across shards in '{}'",
                        row.id,
                        sf.display()
                    )
                    .into());
                }
                let prepass = sanitize_and_validate(&row.svg, &fw_cfg).map_err(|e| {
                    format!(
                        "expansion SVG '{}' failed OWASP firewall validation: {e}",
                        row.id
                    )
                })?;
                let sha256_raw = sha256_hex(row.svg.as_bytes());
                let sha256_norm = sha256_hex(prepass.clean_xml.as_bytes());
                let raw_bytes = row.svg.len();
                let norm_bytes = prepass.clean_xml.len();
                let mut syns = row.tags;
                if let Some(f) = row.formula {
                    if !f.is_empty() && !syns.contains(&f) {
                        syns.push(f);
                    }
                }
                let col_label = if row.collection.is_empty() {
                    "FigSmith Editorial Expansion".to_string()
                } else {
                    row.collection
                };

                let record = PackIconRecord {
                    id: row.id.clone(),
                    title: row.title,
                    source: "figsmith_editorial".to_string(),
                    source_url: "https://figsmith.bioforhumanity.org/editorial-icons".to_string(),
                    author: "FigSmith Editorial".to_string(),
                    collection: Some(col_label),
                    doi: None,
                    spdx: "CC0-1.0".to_string(),
                    zero_attribution_eligible: true,
                    cc_by_3_strict_warning: false,
                    category: row.category,
                    tier: "PreserveVerbatimSanitized".to_string(),
                    viewbox_width: 128.0,
                    viewbox_height: 128.0,
                    sha256_raw,
                    sha256_norm,
                    raw_bytes,
                    norm_bytes,
                    silhouette_iou: 1.0,
                    kill_switch_triggered: false,
                    modifications_history: default_mods.clone(),
                    anchor_ports: default_ports.clone(),
                    semantics: SemanticsMeta {
                        ontology_ids: row.ontology,
                        synonyms: syns,
                        hidden_search_aliases: Vec::new(),
                    },
                    svg_path: format!("svgs/{}.svg", row.id),
                };
                svgs.insert(row.id, prepass.clean_xml);
                records.push(record);
            }
        }
    }

    records.sort_by(|a, b| a.id.cmp(&b.id));
    Ok((records, svgs))
}

fn short_tier(tier: figsmith_svg::normalizer::NormalizationTier) -> &'static str {
    use figsmith_svg::normalizer::NormalizationTier::*;
    match tier {
        HarmonizeFull => "T1:FULL",
        HarmonizePreserveShading => "T2:SHAD",
        CompositeMultiSlot => "T3:COMP",
        PreserveVerbatimSanitized => "T4:VERB",
    }
}

struct ProcessedItem {
    raw_svg: String,
    meta: IconInputMeta,
    norm: NormalizedIcon,
    record: PackIconRecord,
}

fn select_stratified_indices(items: &[ProcessedItem], limit: usize) -> Vec<usize> {
    if items.len() <= limit {
        return (0..items.len()).collect();
    }
    let mut by_source: BTreeMap<String, Vec<usize>> = BTreeMap::new();
    for (i, item) in items.iter().enumerate() {
        by_source.entry(item.norm.source.clone()).or_default().push(i);
    }
    // Prefer compact, high-IoU, non-kill-switched icons first for clean hero sheets & packs
    for idxs in by_source.values_mut() {
        idxs.sort_by(|&a, &b| {
            let ia = &items[a].norm;
            let ib = &items[b].norm;
            ia.qa
                .kill_switch_triggered
                .cmp(&ib.qa.kill_switch_triggered)
                .then_with(|| ia.qa.normalized_bytes.cmp(&ib.qa.normalized_bytes))
                .then_with(|| ia.id.cmp(&ib.id))
        });
    }
    let order = [
        "niaid_bioart",
        "reactome",
        "healthicons",
        "scidraw",
        "bioicons_servier",
        "bioicons_community",
    ];
    let mut sources: Vec<String> = order
        .iter()
        .filter(|&&s| by_source.contains_key(s))
        .map(|s| s.to_string())
        .collect();
    for k in by_source.keys() {
        if !sources.contains(k) {
            sources.push(k.clone());
        }
    }

    let mut cursors: BTreeMap<String, usize> = sources.iter().map(|s| (s.clone(), 0)).collect();
    let mut picked = Vec::with_capacity(limit);
    while picked.len() < limit {
        let mut progressed = false;
        for s in &sources {
            if picked.len() >= limit {
                break;
            }
            let list = &by_source[s];
            let cur = cursors.get_mut(s).unwrap();
            if *cur < list.len() {
                picked.push(list[*cur]);
                *cur += 1;
                progressed = true;
            }
        }
        if !progressed {
            break;
        }
    }
    picked
}

fn resolve_visual_category(entry: &InputManifestEntry) -> String {
    if let Some(ref vc) = entry.visual_category {
        if VALID_VISUAL_CATEGORIES.contains(&vc.as_str()) {
            return vc.clone();
        }
    }
    let cat_l = entry.meta.category.to_ascii_lowercase();
    let title_l = entry.meta.title.to_ascii_lowercase();
    let hay = format!("{title_l} {cat_l}");
    if hay.contains("microscop") || hay.contains("pipet") || hay.contains("flask") || hay.contains("plate") || hay.contains("centrifug") || hay.contains("lab_apparatus") || hay.contains("labware") {
        "labware-assays".to_string()
    } else if hay.contains("virus") || hay.contains("bacteri") || hay.contains("phage") || hay.contains("fung") || hay.contains("parasit") || hay.contains("microbi") {
        "viruses-microbes".to_string()
    } else if hay.contains("receptor") || hay.contains("channel") || hay.contains("transporter") || hay.contains("antibod") || hay.contains("membrane") || hay.contains("vesicle") || hay.contains("phospholipid") {
        "receptors-membranes".to_string()
    } else if hay.contains("crispr") || hay.contains("cas9") || hay.contains("dna") || hay.contains("rna") || hay.contains("plasmid") || hay.contains("chromosom") || hay.contains("histone") || hay.contains("ribosom") || hay.contains("nucleic") || hay.contains("genetic") {
        "dna-rna-crispr".to_string()
    } else if hay.contains("mitochondri") || hay.contains("golgi") || hay.contains("reticulum") || hay.contains("lysosom") || hay.contains("chloroplast") || hay.contains("nucleus") || hay.contains("organelle") || hay.contains("intracellular") || hay.contains("cell_element") {
        "organelles".to_string()
    } else if hay.contains("cell") || hay.contains("neuron") || hay.contains("macrophage") || hay.contains("lymphocyte") || hay.contains("neutrophil") || hay.contains("immun") || hay.contains("oncology") {
        "cells-immune".to_string()
    } else if entry.meta.source == "healthicons" || hay.contains("patient") || hay.contains("clinical") || hay.contains("hospital") || hay.contains("vaccine") || hay.contains("medic") {
        "clinical-medical".to_string()
    } else if hay.contains("mouse") || hay.contains("rat") || hay.contains("fish") || hay.contains("animal") || hay.contains("anatomy") || hay.contains("brain") || hay.contains("heart") || hay.contains("lung") || hay.contains("liver") || hay.contains("kidney") || hay.contains("tissue") || hay.contains("human_physiology") {
        "animals-anatomy".to_string()
    } else if hay.contains("arrow") || hay.contains("pathway") || hay.contains("graph") || hay.contains("safety") || hay.contains("symbol") || hay.contains("background") {
        "signaling-arrows".to_string()
    } else {
        "proteins-molecules".to_string()
    }
}

fn load_template_icon_ids(out_dir: &Path) -> BTreeSet<String> {
    let mut ids = BTreeSet::new();
    let idx_path = out_dir.join("templates").join("index.json");
    let Ok(idx_text) = fs::read_to_string(&idx_path) else {
        return ids;
    };
    let Ok(idx_val) = serde_json::from_str::<serde_json::Value>(&idx_text) else {
        return ids;
    };
    if let Some(arr) = idx_val.get("templates").and_then(|v| v.as_array()) {
        for ent in arr {
            if let Some(fname) = ent.get("file").and_then(|v| v.as_str()) {
                let tp = out_dir.join("templates").join(fname);
                if let Ok(t_text) = fs::read_to_string(&tp) {
                    if let Ok(doc) = serde_json::from_str::<serde_json::Value>(&t_text) {
                        if let Some(attr) = doc.get("attribution").and_then(|v| v.as_object()) {
                            for k in attr.keys() {
                                ids.insert(k.clone());
                            }
                        }
                    }
                }
            }
        }
    }
    ids
}

fn is_dark_or_achromatic_hex(hex: &str) -> bool {
    let h = hex.trim_start_matches('#');
    let (r, g, b) = if h.len() == 3 {
        let Ok(r) = u8::from_str_radix(&h[0..1], 16) else { return true; };
        let Ok(g) = u8::from_str_radix(&h[1..2], 16) else { return true; };
        let Ok(b) = u8::from_str_radix(&h[2..3], 16) else { return true; };
        (r * 17, g * 17, b * 17)
    } else if h.len() == 6 || h.len() == 8 {
        let Ok(r) = u8::from_str_radix(&h[0..2], 16) else { return true; };
        let Ok(g) = u8::from_str_radix(&h[2..4], 16) else { return true; };
        let Ok(b) = u8::from_str_radix(&h[4..6], 16) else { return true; };
        (r, g, b)
    } else {
        return true;
    };
    let mx = r.max(g).max(b);
    let mn = r.min(g).min(b);
    if mx.saturating_sub(mn) <= 20 {
        return true;
    }
    matches!(
        (r, g, b),
        (0x23, 0x30, 0x44)
            | (0x22, 0x2f, 0x43)
            | (0x05, 0x0f, 0x21)
            | (0x17, 0x20, 0x33)
            | (0x11, 0x18, 0x27)
    )
}

fn is_monochrome_flat_glyph(svg: &str, title_lower: &str) -> bool {
    if title_lower.contains("fibrin") {
        return false;
    }
    let low = svg.to_ascii_lowercase();
    if low.contains("<lineargradient") || low.contains("<radialgradient") {
        return false;
    }
    let shape_count = ["<path", "<rect", "<circle", "<ellipse", "<polygon", "<polyline", "<line"]
        .iter()
        .map(|tag| low.matches(tag).count())
        .sum::<usize>();
    if shape_count > 8 {
        return false;
    }
    // Extract hex fill / stop-color values
    let mut hex_fills: BTreeSet<String> = BTreeSet::new();
    let bytes = low.as_bytes();
    let mut i = 0usize;
    while i < bytes.len() {
        let matched = if bytes[i..].starts_with(b"fill") {
            Some(4usize)
        } else if bytes[i..].starts_with(b"stop-color") {
            Some(10usize)
        } else {
            None
        };
        if let Some(len) = matched {
            let mut j = i + len;
            while j < bytes.len() && matches!(bytes[j], b' ' | b'\t' | b':' | b'=' | b'"' | b'\'') {
                j += 1;
            }
            if j < bytes.len() && bytes[j] == b'#' {
                let start = j;
                j += 1;
                while j < bytes.len() && bytes[j].is_ascii_hexdigit() {
                    j += 1;
                }
                if j > start + 1 {
                    hex_fills.insert(low[start..j].to_string());
                }
            }
            i = j;
        } else {
            i += 1;
        }
    }
    let has_chromatic = hex_fills.iter().any(|h| !is_dark_or_achromatic_hex(h));
    !has_chromatic && hex_fills.len() <= 2
}

/// Aggressive quality & science-relevance filter keeping ONLY cohesive studio-shaded & editorial
/// `niaid_bioart`, `bioicons_servier`, `figsmith_studio`, and `figsmith_editorial` biomedical illustrations
/// (ZERO lifestyle clipart, ZERO flat monochrome black silhouettes or punctuation glyphs).
fn is_curated_medical_art(rec: &PackIconRecord, svg: &str) -> bool {
    if !COHESIVE_MEDICAL_ART_SOURCES.contains(&rec.source.as_str()) {
        return false;
    }
    if rec.source == "figsmith_studio" || rec.source == "figsmith_editorial" {
        return true;
    }
    if EXACT_NONBIO_IDS.contains(&rec.id.as_str()) {
        return false;
    }
    let title_l = rec.title.trim().to_ascii_lowercase();
    let id_l = rec.id.to_ascii_lowercase();
    if EXACT_NONBIO_TITLES.contains(&title_l.as_str()) {
        return false;
    }
    let hay = format!("{id_l} {title_l}");
    for phrase in NONBIO_DENY_PHRASES {
        if hay.contains(phrase) {
            return false;
        }
    }
    for tok in title_l.split(|c: char| !c.is_ascii_alphanumeric()) {
        if !tok.is_empty() && NONBIO_DENY_WORDS.contains(&tok) {
            return false;
        }
    }
    !is_monochrome_flat_glyph(svg, &title_l)
}

/// Repair upstream category misplacements on NIAID/Servier records so every icon sits in
/// its intuitive biological category (0% null, 10 clean categories).
fn refine_visual_category(rec: &mut PackIconRecord) {
    let id = rec.id.as_str();
    let t = rec.title.trim().to_ascii_lowercase();
    let refined: Option<&str> = match id {
        "niaid_161" | "niaid_669" | "niaid_737" | "niaid_845" | "niaid_736" | "niaid_91" | "niaid_92" | "niaid_93" | "niaid_520" => Some("labware-assays"),
        "niaid_35" | "niaid_36" | "niaid_37" | "niaid_504" | "niaid_539" | "niaid_212" | "niaid_245" | "niaid_522" | "niaid_769"
        | "niaid_359" | "niaid_39" | "niaid_166" | "niaid_498" | "niaid_502" | "niaid_550" | "niaid_833" | "niaid_632"
        | "niaid_375" | "niaid_403" | "niaid_553" | "niaid_146" | "niaid_148" | "niaid_360" | "niaid_613" | "niaid_615" | "niaid_658" => Some("animals-anatomy"),
        "niaid_373" | "niaid_696" | "niaid_697" | "niaid_698" | "niaid_78" => Some("clinical-medical"),
        "niaid_116" | "niaid_171" | "niaid_172" | "niaid_173" | "niaid_198" | "niaid_210" | "niaid_211"
        | "niaid_540" | "niaid_65" | "niaid_791" | "niaid_839" | "niaid_921" | "niaid_939" | "niaid_541" => Some("cells-immune"),
        "niaid_786" | "niaid_895" | "niaid_897" => Some("viruses-microbes"),
        "niaid_467" | "niaid_468" | "niaid_919" | "niaid_920" | "niaid_259" | "niaid_260" | "niaid_299"
        | "niaid_387" | "niaid_730" | "niaid_733" | "niaid_70" | "niaid_255" | "niaid_276" | "niaid_340"
        | "niaid_44" | "niaid_492" | "niaid_517" | "niaid_53" | "niaid_62" | "niaid_97" => Some("proteins-molecules"),
        "niaid_402" => Some("receptors-membranes"),
        "niaid_637" => Some("signaling-arrows"),
        _ if t.contains("plate reader") || t.contains("microarray") || t.contains("gene chip") => Some("labware-assays"),
        _ if t.contains("pet/ct") || t.contains("pet scanner") || t.contains("ct scanner") => Some("clinical-medical"),
        _ => None,
    };
    if let Some(cat) = refined {
        rec.category = cat.to_string();
    }
}

fn select_curated_hero_records(
    records: &[PackIconRecord],
    svg_sources: &BTreeMap<String, String>,
    target_count: usize,
    required_ids: &BTreeSet<String>,
) -> Vec<PackIconRecord> {
    // 1. Filter to cohesive studio-shaded NIAID BioArt + Servier Medical Art ONLY, refining categories
    let mut eligible: Vec<PackIconRecord> = Vec::new();
    for rec in records {
        let Some(svg) = svg_sources.get(&rec.id) else {
            continue;
        };
        if !is_curated_medical_art(rec, svg) {
            continue;
        }
        let mut r = rec.clone();
        refine_visual_category(&mut r);
        eligible.push(r);
    }

    let mut pinned: BTreeSet<String> = required_ids.clone();
    for &id in PINNED_SHOWCASE_AND_HERO_IDS {
        pinned.insert(id.to_string());
    }

    let mut picked: Vec<PackIconRecord> = Vec::with_capacity(target_count.min(eligible.len()));
    let mut seen: BTreeSet<String> = BTreeSet::new();

    // 2. Pin ALL bespoke FigSmith Studio & Editorial Scientific icons, required template IDs & mandatory Showcase/Hero IDs first!
    for r in &eligible {
        if (r.source == "figsmith_studio"
            || r.source == "figsmith_editorial"
            || pinned.contains(&r.id))
            && seen.insert(r.id.clone())
        {
            picked.push(r.clone());
        }
    }

    // 3. Sort remaining eligible shaded medical art by normalized size ascending so we pack
    //    maximum genuine biomedical icons cleanly within the <= 22.0 MiB .fspack budget!
    let mut rest: Vec<&PackIconRecord> = eligible
        .iter()
        .filter(|r| !seen.contains(&r.id) && r.norm_bytes <= HERO_ICON_MAX_NORM_BYTES)
        .collect();
    rest.sort_by(|a, b| {
        a.norm_bytes
            .cmp(&b.norm_bytes)
            .then_with(|| a.id.cmp(&b.id))
    });

    for r in rest {
        if picked.len() >= target_count {
            break;
        }
        if seen.insert(r.id.clone()) {
            picked.push(r.clone());
        }
    }
    picked.sort_by(|a, b| a.id.cmp(&b.id));
    picked
}

fn render_sheet_to_file(
    title: &str,
    subtitle: &str,
    tiles: &[TileData],
    cols: u32,
    split_backdrop: bool,
    out_path: &Path,
    repo_root: Option<&Path>,
) -> Result<String, Box<dyn std::error::Error>> {
    let refs: Vec<ContactTile<'_>> = tiles
        .iter()
        .map(|(l, s, svg, rgb)| ContactTile {
            label: l,
            sublabel: s,
            svg,
            badge_rgb: *rgb,
        })
        .collect();
    let png = render_contact_sheet_png(title, subtitle, &refs, cols, split_backdrop)?;
    if let Some(p) = out_path.parent() {
        fs::create_dir_all(p)?;
    }
    fs::write(out_path, png)?;
    Ok(repo_relative_display(out_path, repo_root))
}

fn run_build_corpus(
    manifest_path: &Path,
    out_dir: &Path,
    hero_target: usize,
    generate_sheets: bool,
    report_path: Option<&Path>,
) -> Result<(), Box<dyn std::error::Error>> {
    let raw_dir = manifest_path.parent().unwrap_or_else(|| Path::new("."));
    let repo_root = out_dir.parent();
    let norm_dir = out_dir.join("normalized");
    let qa_dir = out_dir.join("qa");
    let packs_dir = out_dir.join("packs");
    fs::create_dir_all(&norm_dir)?;
    if generate_sheets {
        fs::create_dir_all(&qa_dir)?;
    }
    fs::create_dir_all(&packs_dir)?;

    let entries: Vec<InputManifestEntry> =
        serde_json::from_str(&fs::read_to_string(manifest_path)?)?;

    let opts_editorial = NormalizeOptions {
        theme: StudioTheme::FigSmithEditorial,
        ..Default::default()
    };
    let opts_okabe = NormalizeOptions {
        theme: StudioTheme::OkabeItoCvd,
        ..Default::default()
    };

    // Parallel SVG normalization across worker threads (100% deterministic ordering preserved)
    let total_entries = entries.len();
    let next_idx = AtomicUsize::new(0);
    let done_count = AtomicUsize::new(0);
    let results_mu: Mutex<Vec<(usize, Result<ProcessedItem, RejectRecord>)>> =
        Mutex::new(Vec::with_capacity(total_entries));
    let fatal_err: Mutex<Option<String>> = Mutex::new(None);
    let worker_count = std::thread::available_parallelism()
        .map(|n| n.get().clamp(2, 6))
        .unwrap_or(4);

    eprintln!(
        "  [figsmith-ingest] normalizing {} icons using {} threads...",
        total_entries, worker_count
    );

    std::thread::scope(|scope| {
        for _ in 0..worker_count {
            scope.spawn(|| {
                let mut local_out: Vec<(usize, Result<ProcessedItem, RejectRecord>)> = Vec::new();
                loop {
                    let idx = next_idx.fetch_add(1, Ordering::Relaxed);
                    if idx >= total_entries {
                        break;
                    }
                    let entry = &entries[idx];
                    let svg_path = raw_dir.join(&entry.file);
                    let res = match fs::read_to_string(&svg_path) {
                        Err(e) => Err(RejectRecord {
                            id: entry.meta.id.clone(),
                            source: entry.meta.source.clone(),
                            expected: entry.expect_reject,
                            error: format!("read_error: {e}"),
                        }),
                        Ok(raw_svg) => match process_icon(&raw_svg, &entry.meta, &opts_editorial) {
                            Ok(norm) => {
                                if entry.expect_reject {
                                    let mut fe = fatal_err.lock().unwrap();
                                    *fe = Some(format!(
                                        "UNEXPECTED PASS on negative test: {}",
                                        entry.meta.id
                                    ));
                                    break;
                                }
                                let visual_cat = resolve_visual_category(entry);
                                let norm_svg_rel = format!("svgs/{}.svg", norm.id);
                                let record = PackIconRecord {
                                    id: norm.id.clone(),
                                    title: norm.title.clone(),
                                    source: norm.source.clone(),
                                    source_url: norm.source_url.clone(),
                                    author: norm.author.clone(),
                                    collection: entry.meta.collection.clone(),
                                    doi: entry.doi.clone(),
                                    spdx: norm.spdx.as_str().to_string(),
                                    zero_attribution_eligible: norm.zero_attribution_eligible,
                                    cc_by_3_strict_warning: norm.cc_by_3_strict_warning,
                                    category: visual_cat,
                                    tier: format!("{:?}", norm.tier),
                                    viewbox_width: norm.viewbox_width,
                                    viewbox_height: norm.viewbox_height,
                                    sha256_raw: norm.sha256_raw.clone(),
                                    sha256_norm: norm.sha256_norm.clone(),
                                    raw_bytes: norm.qa.raw_bytes,
                                    norm_bytes: norm.qa.normalized_bytes,
                                    silhouette_iou: norm.qa.silhouette_iou,
                                    kill_switch_triggered: norm.qa.kill_switch_triggered,
                                    modifications_history: norm.modifications_history.clone(),
                                    anchor_ports: norm.anchor_ports.clone(),
                                    semantics: entry.semantics.clone(),
                                    svg_path: norm_svg_rel,
                                };
                                Ok(ProcessedItem {
                                    raw_svg,
                                    meta: entry.meta.clone(),
                                    norm,
                                    record,
                                })
                            }
                            Err(err) => Err(RejectRecord {
                                id: entry.meta.id.clone(),
                                source: entry.meta.source.clone(),
                                expected: entry.expect_reject,
                                error: err.to_string(),
                            }),
                        },
                    };
                    local_out.push((idx, res));
                    let done = done_count.fetch_add(1, Ordering::Relaxed) + 1;
                    if done.is_multiple_of(400) || done == total_entries {
                        eprintln!("  [figsmith-ingest] normalized {done}/{total_entries}...");
                    }
                }
                results_mu.lock().unwrap().extend(local_out);
            });
        }
    });

    if let Some(err_msg) = fatal_err.into_inner().unwrap() {
        return Err(err_msg.into());
    }

    let mut all_res = results_mu.into_inner().unwrap();
    all_res.sort_by_key(|(idx, _)| *idx);

    let mut processed: Vec<ProcessedItem> = Vec::with_capacity(entries.len());
    let mut rejects: Vec<RejectRecord> = Vec::new();
    let mut svg_sources: BTreeMap<String, String> = BTreeMap::new();
    let mut active_svg_files: BTreeSet<String> = BTreeSet::new();

    for (_, res) in all_res {
        match res {
            Ok(item) => {
                let fname = format!("{}.svg", item.norm.id);
                fs::write(norm_dir.join(&fname), &item.norm.normalized_svg)?;
                active_svg_files.insert(fname);
                svg_sources.insert(item.norm.id.clone(), item.norm.normalized_svg.clone());
                processed.push(item);
            }
            Err(rej) => rejects.push(rej),
        }
    }

    // Remove any stale orphaned .svg files in corpus/normalized/ so outputs stay 100% clean
    if let Ok(rd) = fs::read_dir(&norm_dir) {
        for ent in rd.flatten() {
            let p = ent.path();
            if p.extension().is_some_and(|e| e == "svg") {
                if let Some(name) = p.file_name().and_then(|s| s.to_str()) {
                    if !active_svg_files.contains(name) {
                        let _ = fs::remove_file(&p);
                    }
                }
            }
        }
    }

    // Write full normalized manifest.v1.json
    let all_records: Vec<PackIconRecord> = processed.iter().map(|p| p.record.clone()).collect();
    fs::write(
        norm_dir.join("manifest.v1.json"),
        serde_json::to_string_pretty(&all_records)?,
    )?;

    // Build all .fspack archives (tar + zstd level 11 + immediate ruzstd 0.9.1 verification!)
    let mut pack_summaries: Vec<PackBuildSummary> = Vec::new();

    // 1. Core Hero Pack (V2.1 cohesive medical art ONLY: NIH NIAID BioArt + Servier Medical Art + FigSmith Studio + FigSmith Editorial, <= 22.0 MiB!)
    let required_tpl_ids = load_template_icon_ids(out_dir);
    let mut hero_pool_records: Vec<PackIconRecord> = all_records
        .iter()
        .filter(|r| r.source != "figsmith_studio" && r.source != "figsmith_editorial")
        .cloned()
        .collect();
    if let Ok((bespoke_records, bespoke_svgs)) = load_bespoke_studio_records(out_dir) {
        for (id, svg) in bespoke_svgs {
            svg_sources.insert(id, svg);
        }
        hero_pool_records.extend(bespoke_records);
    }
    if let Ok((editorial_records, editorial_svgs)) = load_editorial_scientific_records(out_dir) {
        for (id, svg) in editorial_svgs {
            svg_sources.insert(id, svg);
        }
        hero_pool_records.extend(editorial_records);
    }
    let hero_records =
        select_curated_hero_records(&hero_pool_records, &svg_sources, hero_target, &required_tpl_ids);
    let hero_pack_path = packs_dir.join("pack-core-hero.fspack");
    let mut hero_summary = build_fspack(
        &PackSpec {
            pack_id: "pack-core-hero",
            title: "FigSmith Core Medical Art Pack (Studio Shaded + Editorial Flat-Scientific Library)",
            description: "Cohesive biomedical illustration library curated exclusively from FigSmith Editorial Flat-Scientific (CC0-1.0), FigSmith Studio bespoke icons (CC0-1.0), NIH NIAID BioArt (US-Gov-PD + HRA CC-BY-4.0), and Servier Medical Art (CC-BY-3.0), with zero monochrome silhouettes or lifestyle clipart.",
            zero_attribution_only: false,
            max_bytes: Some(CORE_HERO_MAX_BYTES),
        },
        &hero_records,
        &svg_sources,
        &hero_pack_path,
    )?;
    hero_summary.path = repo_relative_display(&hero_pack_path, repo_root);
    eprintln!(
        "  [pack] {} -> {} icons, {:.3} MB (<= {:.1} MB), ruzstd=OK, sha256={}",
        hero_summary.filename,
        hero_summary.icon_count,
        hero_summary.compressed_mb,
        CORE_HERO_MAX_BYTES as f64 / 1_000_000.0,
        &hero_summary.sha256[..16]
    );
    pack_summaries.push(hero_summary);

    // 2. Specialty packs
    let specialty_specs: Vec<(&str, &str, &str, bool, Vec<PackIconRecord>)> = vec![
        (
            "pack-niaid-bioart",
            "NIH NIAID BioArt Source Pack",
            "Collection 1 US-Gov-PD + Collection 2 Human Reference Atlas CC-BY-4.0 (strictly separated).",
            false,
            all_records
                .iter()
                .filter(|r| r.source == "niaid_bioart")
                .cloned()
                .collect(),
        ),
        (
            "pack-reactome-molecular",
            "Reactome v99 Molecular & Pathway Pack",
            "Reactome v99 CC-BY-4.0 proteins, receptors, transporters, compounds, and cell elements.",
            false,
            all_records
                .iter()
                .filter(|r| r.source == "reactome")
                .cloned()
                .collect(),
        ),
        (
            "pack-health-clinical-cc0",
            "Health Icons Clinical & Bio CC0 Pack",
            "100% CC0-1.0 zero-attribution clinical, diagnostic, and anatomical icons.",
            true,
            all_records
                .iter()
                .filter(|r| r.source == "healthicons")
                .cloned()
                .collect(),
        ),
        (
            "pack-scidraw-models",
            "SciDraw Neuroscience & Model Organisms Pack",
            "SciDraw native vector SVGs (rasters excluded) with Zenodo DOIs.",
            false,
            all_records
                .iter()
                .filter(|r| r.source == "scidraw")
                .cloned()
                .collect(),
        ),
        (
            "pack-bioicons-community",
            "Bioicons Firewall-Filtered Pack",
            "Servier CC-BY-3.0 + Community CC0/MIT/CC-BY-4.0 (0% SA, 0% trademarks, 0% rasters).",
            false,
            all_records
                .iter()
                .filter(|r| r.source == "bioicons_servier" || r.source == "bioicons_community")
                .cloned()
                .collect(),
        ),
        (
            "pack-zero-attribution-cc0",
            "FigSmith Zero-Attribution Pack (PD / CC0 Only)",
            "100% attribution-free US-Gov-PD & CC0-1.0 icons (0% NIAID HRA, 0% CC-BY).",
            true,
            all_records
                .iter()
                .filter(|r| r.zero_attribution_eligible)
                .cloned()
                .collect(),
        ),
    ];

    for (pid, title, desc, zero_only, recs) in specialty_specs {
        if recs.is_empty() {
            continue;
        }
        let spec_pack_path = packs_dir.join(format!("{pid}.fspack"));
        let mut s = build_fspack(
            &PackSpec {
                pack_id: pid,
                title,
                description: desc,
                zero_attribution_only: zero_only,
                max_bytes: None,
            },
            &recs,
            &svg_sources,
            &spec_pack_path,
        )?;
        s.path = repo_relative_display(&spec_pack_path, repo_root);
        eprintln!(
            "  [pack] {} -> {} icons, {:.3} MB, ruzstd=OK, sha256={}",
            s.filename,
            s.icon_count,
            s.compressed_mb,
            &s.sha256[..16]
        );
        pack_summaries.push(s);
    }

    let packs_index = PacksIndexFile {
        schema_version: "figsmith.packs_index.v1".to_string(),
        total_packs: pack_summaries.len(),
        packs: pack_summaries.clone(),
    };
    fs::write(
        packs_dir.join("packs-index.json"),
        serde_json::to_string_pretty(&packs_index)?,
    )?;

    // Generate split-backdrop QA contact sheets
    let mut contact_sheets: Vec<String> = Vec::new();
    if generate_sheets && !processed.is_empty() {
        let hero_sheet_idxs = select_stratified_indices(&processed, 64);

        let before_tiles: Vec<TileData> = hero_sheet_idxs
            .iter()
            .map(|&i| {
                let p = &processed[i];
                (
                    p.norm.title.clone(),
                    format!(
                        "{} | {} | {}B",
                        short_source(&p.norm.source),
                        p.norm.spdx.as_str(),
                        p.norm.qa.raw_bytes
                    ),
                    p.raw_svg.clone(),
                    source_badge_rgb(&p.norm.source),
                )
            })
            .collect();
        contact_sheets.push(render_sheet_to_file(
            "V1.0 CORPUS BEFORE: RAW UPSTREAM SVGS (64 STRATIFIED ACROSS 5 SOURCES)",
            "UNALIGNED VIEWBOXES | MIXED GAMUTS | HAIRLINE STROKES | SPLIT WHITE/DARK QA BACKDROP",
            &before_tiles,
            8,
            true,
            &qa_dir.join("contact_hero_before_raw.png"),
            repo_root,
        )?);

        let after_tiles: Vec<TileData> = hero_sheet_idxs
            .iter()
            .map(|&i| {
                let p = &processed[i];
                (
                    p.norm.title.clone(),
                    format!(
                        "{} | {} | IOU {:.2}",
                        short_source(&p.norm.source),
                        short_tier(p.norm.tier),
                        p.norm.qa.silhouette_iou
                    ),
                    p.norm.normalized_svg.clone(),
                    source_badge_rgb(&p.norm.source),
                )
            })
            .collect();
        contact_sheets.push(render_sheet_to_file(
            "V1.0 CORPUS AFTER: FIGSMITH EDITORIAL (128X128 + 4-TIER OKLAB)",
            "SPLIT WHITE/DARK AUDIT BACKDROP | ZERO NC/SA/GPL/TRADEMARK | RUZSTD VERIFIED",
            &after_tiles,
            8,
            true,
            &qa_dir.join("contact_hero_after_editorial.png"),
            repo_root,
        )?);

        let mut okabe_tiles: Vec<TileData> = Vec::new();
        for &i in &hero_sheet_idxs {
            let p = &processed[i];
            if let Ok(ok) = process_icon(&p.raw_svg, &p.meta, &opts_okabe) {
                okabe_tiles.push((
                    ok.title.clone(),
                    format!("{} | {}", short_source(&ok.source), short_tier(ok.tier)),
                    ok.normalized_svg,
                    source_badge_rgb(&ok.source),
                ));
            }
        }
        contact_sheets.push(render_sheet_to_file(
            "V1.0 CORPUS THEME PROOF: OKABE-ITO CVD-SAFE (64 STRATIFIED ICONS)",
            "1-CLICK PERCEPTUAL OKLAB RECOLOR WITH SHADING & NATURAL HUE PRESERVATION",
            &okabe_tiles,
            8,
            false,
            &qa_dir.join("contact_hero_okabe_ito.png"),
            repo_root,
        )?);

        // Per-source split-backdrop QA sheets (up to 64 icons per source)
        let per_source_specs: &[(&str, &str, &str, &[&str])] = &[
            (
                "contact_niaid_bioart.png",
                "QA SHEET: NIH NIAID BIOART (COL-1 US-GOV-PD + COL-2 HRA CC-BY-4.0)",
                "STRICT COLLECTION SEPARATION | SPLIT WHITE/DARK AUDIT BACKDROP",
                &["niaid_bioart"],
            ),
            (
                "contact_reactome_v99.png",
                "QA SHEET: REACTOME V99 MOLECULAR LIBRARY (CC-BY-4.0)",
                "SINGLE-ARTIST MOLECULAR VECTORS | SPLIT WHITE/DARK AUDIT BACKDROP",
                &["reactome"],
            ),
            (
                "contact_healthicons_cc0.png",
                "QA SHEET: HEALTH ICONS BIO/CLINICAL SUBSET (100% CC0-1.0)",
                "ZERO-ATTRIBUTION CLINICAL VECTORS | SPLIT WHITE/DARK AUDIT BACKDROP",
                &["healthicons"],
            ),
            (
                "contact_scidraw.png",
                "QA SHEET: SCIDRAW NEUROSCIENCE & MODEL ORGANISMS (SVG ONLY)",
                "160 RASTERS EXCLUDED | ZENODO DOI PROVENANCE | SPLIT WHITE/DARK BACKDROP",
                &["scidraw"],
            ),
            (
                "contact_bioicons.png",
                "QA SHEET: BIOICONS FIREWALL-FILTERED (SERVIER + COMMUNITY)",
                "39 CC-BY-SA + TRADEMARKS + RASTER/PATH BOMBS BLOCKED | SPLIT BACKDROP",
                &["bioicons_servier", "bioicons_community"],
            ),
        ];

        for (fname, title, subtitle, srcs) in per_source_specs {
            let mut tiles: Vec<TileData> = Vec::new();
            // Put Collection 2 HRA first on NIAID sheet so reviewers see it clearly!
            let mut matching: Vec<&ProcessedItem> = processed
                .iter()
                .filter(|p| srcs.contains(&p.norm.source.as_str()))
                .collect();
            if *fname == "contact_niaid_bioart.png" {
                matching.sort_by_key(|p| if p.norm.spdx.as_str() == "CC-BY-4.0" { 0 } else { 1 });
            }
            for p in matching.into_iter().take(64) {
                tiles.push((
                    p.norm.title.clone(),
                    format!(
                        "{} | {} | IOU {:.2}",
                        p.norm.spdx.as_str(),
                        short_tier(p.norm.tier),
                        p.norm.qa.silhouette_iou
                    ),
                    p.norm.normalized_svg.clone(),
                    source_badge_rgb(&p.norm.source),
                ));
            }
            if !tiles.is_empty() {
                contact_sheets.push(render_sheet_to_file(
                    title,
                    subtitle,
                    &tiles,
                    8,
                    true,
                    &qa_dir.join(fname),
                    repo_root,
                )?);
            }
        }
    }

    // Compute aggregate metrics
    let mut ious: Vec<f32> = processed.iter().map(|p| p.norm.qa.silhouette_iou).collect();
    ious.sort_by(|a, b| a.partial_cmp(b).unwrap_or(std::cmp::Ordering::Equal));
    let median_iou = if ious.is_empty() { 0.0 } else { ious[ious.len() / 2] };

    let mut tier_counts = BTreeMap::new();
    let mut source_counts = BTreeMap::new();
    let mut license_counts = BTreeMap::new();
    let mut category_counts = BTreeMap::new();
    let mut sum_raw = 0usize;
    let mut sum_norm = 0usize;
    let mut kill_switches = 0usize;
    let mut zero_attr_count = 0usize;
    let mut cc_by_3_count = 0usize;
    let mut summaries = Vec::with_capacity(processed.len());

    for p in &processed {
        let n = &p.norm;
        *tier_counts.entry(format!("{:?}", n.tier)).or_insert(0) += 1;
        *source_counts.entry(n.source.clone()).or_insert(0) += 1;
        *license_counts.entry(n.spdx.as_str().to_string()).or_insert(0) += 1;
        *category_counts.entry(p.record.category.clone()).or_insert(0) += 1;
        sum_raw += n.qa.raw_bytes;
        sum_norm += n.qa.normalized_bytes;
        if n.qa.kill_switch_triggered {
            kill_switches += 1;
        }
        if n.zero_attribution_eligible {
            zero_attr_count += 1;
        }
        if n.cc_by_3_strict_warning {
            cc_by_3_count += 1;
        }
        summaries.push(NormalizedIconSummary {
            id: n.id.clone(),
            title: n.title.clone(),
            source: n.source.clone(),
            spdx: n.spdx.as_str().to_string(),
            zero_attribution_eligible: n.zero_attribution_eligible,
            cc_by_3_strict_warning: n.cc_by_3_strict_warning,
            tier: format!("{:?}", n.tier),
            viewbox: format!("{}x{}", n.viewbox_width, n.viewbox_height),
            silhouette_iou: n.qa.silhouette_iou,
            stroke_min_before_px: n.qa.stroke_min_before_px,
            stroke_min_after_px: n.qa.stroke_min_after_px,
            added_contour: n.qa.added_contour_keyline,
            kill_switch: n.qa.kill_switch_triggered,
            raw_bytes: n.qa.raw_bytes,
            norm_bytes: n.qa.normalized_bytes,
        });
    }

    let n_pass = processed.len().max(1);
    let report = IngestReport {
        total_inputs: entries.len(),
        passed_count: processed.len(),
        rejected_expected_count: rejects.iter().filter(|r| r.expected).count(),
        rejected_unexpected_count: rejects.iter().filter(|r| !r.expected).count(),
        kill_switch_downgrades: kill_switches,
        median_silhouette_iou: median_iou,
        mean_raw_bytes: sum_raw / n_pass,
        mean_norm_bytes: sum_norm / n_pass,
        tier_counts,
        source_counts,
        license_counts,
        category_counts,
        zero_attribution_count: zero_attr_count,
        cc_by_3_count,
        packs: pack_summaries,
        contact_sheets,
        rejects,
        icons: summaries,
    };

    let target_report = report_path
        .map(PathBuf::from)
        .unwrap_or_else(|| norm_dir.join("ingest_report.json"));
    if let Some(parent) = target_report.parent() {
        fs::create_dir_all(parent)?;
    }
    fs::write(
        &target_report,
        serde_json::to_string_pretty(&report)?,
    )?;

    println!(
        "FigSmith V1.1 Corpus Build Complete: passed={}/{} rust_rejects={} kill_switch={} median_iou={:.3} packs={} sheets={}",
        report.passed_count,
        report.total_inputs,
        report.rejected_unexpected_count + report.rejected_expected_count,
        report.kill_switch_downgrades,
        report.median_silhouette_iou,
        report.packs.len(),
        report.contact_sheets.len()
    );
    Ok(())
}

fn run_build_curated_hero(
    corpus_dir: &Path,
    hero_target: usize,
) -> Result<(), Box<dyn std::error::Error>> {
    let norm_dir = corpus_dir.join("normalized");
    let packs_dir = corpus_dir.join("packs");
    fs::create_dir_all(&packs_dir)?;

    let manifest_path = norm_dir.join("manifest.v1.json");
    let all_records: Vec<PackIconRecord> =
        serde_json::from_str(&fs::read_to_string(&manifest_path)?)?;

    // Load normalized SVGs ONLY for cohesive shaded upstream sources (`niaid_bioart` + `bioicons_servier`)
    let mut svg_sources: BTreeMap<String, String> = BTreeMap::new();
    let mut combined_records: Vec<PackIconRecord> = Vec::new();
    for rec in all_records {
        if rec.source == "figsmith_studio" || rec.source == "figsmith_editorial" {
            continue;
        }
        if COHESIVE_MEDICAL_ART_SOURCES.contains(&rec.source.as_str()) {
            let p = norm_dir.join(format!("{}.svg", rec.id));
            if p.exists() {
                svg_sources.insert(rec.id.clone(), fs::read_to_string(&p)?);
                combined_records.push(rec);
            }
        }
    }

    // Load & OWASP-sanitize ALL 192 bespoke FigSmith Studio CC0-1.0 SVG icons (always pinned!)
    let (bespoke_records, bespoke_svgs) = load_bespoke_studio_records(corpus_dir)?;
    eprintln!(
        "  [figsmith-ingest] loaded {} OWASP-sanitized figsmith_studio bespoke icons",
        bespoke_records.len()
    );
    for (id, svg) in bespoke_svgs {
        svg_sources.insert(id, svg);
    }
    combined_records.extend(bespoke_records);

    // Load & OWASP-sanitize ALL 128 matte FigSmith Editorial Flat-Scientific CC0-1.0 SVG icons (always pinned!)
    let (editorial_records, editorial_svgs) = load_editorial_scientific_records(corpus_dir)?;
    eprintln!(
        "  [figsmith-ingest] loaded {} OWASP-sanitized figsmith_editorial flat-scientific icons",
        editorial_records.len()
    );
    for (id, svg) in editorial_svgs {
        svg_sources.insert(id, svg);
    }
    combined_records.extend(editorial_records);

    let required_tpl_ids = load_template_icon_ids(corpus_dir);
    let hero_records =
        select_curated_hero_records(&combined_records, &svg_sources, hero_target, &required_tpl_ids);

    // Double-check 100% cohesive source purity before writing pack
    for rec in &hero_records {
        if !COHESIVE_MEDICAL_ART_SOURCES.contains(&rec.source.as_str()) {
            return Err(format!("non-cohesive source '{}' in curated hero pack", rec.source).into());
        }
    }

    let out_pack = packs_dir.join("pack-core-hero.fspack");
    let mut hero_summary = build_fspack(
        &PackSpec {
            pack_id: "pack-core-hero",
            title: "FigSmith Core Medical Art Pack (Studio Shaded + Editorial Flat-Scientific Library)",
            description: "Cohesive biomedical illustration library curated exclusively from FigSmith Editorial Flat-Scientific (CC0-1.0), FigSmith Studio bespoke icons (CC0-1.0), NIH NIAID BioArt (US-Gov-PD + HRA CC-BY-4.0), and Servier Medical Art (CC-BY-3.0), with zero monochrome silhouettes or lifestyle clipart.",
            zero_attribution_only: false,
            max_bytes: Some(CORE_HERO_MAX_BYTES),
        },
        &hero_records,
        &svg_sources,
        &out_pack,
    )?;
    hero_summary.path = repo_relative_display(&out_pack, corpus_dir.parent());

    // Update packs-index.json entry for pack-core-hero in place
    let idx_path = packs_dir.join("packs-index.json");
    if idx_path.exists() {
        let mut idx_val: serde_json::Value = serde_json::from_str(&fs::read_to_string(&idx_path)?)?;
        let mut new_total: Option<usize> = None;
        if let Some(arr) = idx_val.get_mut("packs").and_then(|v| v.as_array_mut()) {
            let new_entry = serde_json::to_value(&hero_summary)?;
            let mut replaced = false;
            for ent in arr.iter_mut() {
                if ent.get("pack_id").and_then(|v| v.as_str()) == Some("pack-core-hero") {
                    *ent = new_entry.clone();
                    replaced = true;
                    break;
                }
            }
            if !replaced {
                arr.insert(0, new_entry);
            }
            new_total = Some(arr.len());
        }
        if let Some(total) = new_total {
            if let Some(obj) = idx_val.as_object_mut() {
                obj.insert("total_packs".into(), serde_json::json!(total));
            }
            fs::write(&idx_path, serde_json::to_string_pretty(&idx_val)?)?;
        }
    }

    println!("{}", serde_json::to_string_pretty(&hero_summary)?);
    Ok(())
}

/// Match `figsmith-core`'s canonical icon ID syntax so `FsPack::load` accepts 100% of records.
fn is_valid_pack_id(s: &str) -> bool {
    let b = s.as_bytes();
    !b.is_empty()
        && b.len() <= 128
        && b[0].is_ascii_alphanumeric()
        && b[1..]
            .iter()
            .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'.' | b':' | b'-'))
}

#[derive(Debug, Deserialize)]
struct ExpansionV3ShardRow {
    id: String,
    title: String,
    category: String,
    #[serde(default)]
    collection: String,
    #[serde(default)]
    license: String,
    #[serde(default)]
    tags: Vec<String>,
    #[serde(default)]
    ontology: Vec<String>,
    #[serde(default)]
    formula: Option<String>,
    svg: String,
}

/// Load and OWASP-sanitize all net-new V3 CC0-1.0 editorial icons from
/// `corpus/editorial_scientific/expansion_v3/shard_v3_*.jsonl.zst` using pure-Rust `ruzstd` (R-02).
/// Enforces exact `CC0-1.0` licensing, valid visual categories, unique IDs, non-collision against
/// `forbidden_ids` (`pack-core-hero`), and `figsmith-svg` (`roxmltree`) SVG firewall validation.
fn load_editorial_v3_records(
    corpus_dir: &Path,
    forbidden_ids: &BTreeSet<String>,
) -> Result<BespokeStudioLoad, Box<dyn std::error::Error>> {
    use std::io::Read;

    let corpus_abs = fs::canonicalize(corpus_dir).unwrap_or_else(|_| corpus_dir.to_path_buf());
    let exp_dir = corpus_abs.join("editorial_scientific").join("expansion_v3");
    if !exp_dir.is_dir() {
        return Err(format!(
            "V3 expansion directory not found: {}",
            exp_dir.display()
        )
        .into());
    }

    let mut shard_files: Vec<PathBuf> = fs::read_dir(&exp_dir)?
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| {
            p.file_name()
                .and_then(|s| s.to_str())
                .is_some_and(|n| n.starts_with("shard_v3_") && n.ends_with(".jsonl.zst"))
        })
        .collect();
    shard_files.sort();
    if shard_files.is_empty() {
        return Err(format!(
            "no shard_v3_*.jsonl.zst files found in {}",
            exp_dir.display()
        )
        .into());
    }

    let mut raw_rows: Vec<ExpansionV3ShardRow> = Vec::with_capacity(20_000);
    let mut seen_ids: BTreeSet<String> = BTreeSet::new();

    for sf in &shard_files {
        let compressed = fs::read(sf)?;
        let mut dec = ruzstd::decoding::StreamingDecoder::new(std::io::Cursor::new(&compressed))
            .map_err(|e| format!("ruzstd header error in '{}': {e:?}", sf.display()))?;
        let mut raw_jsonl = String::new();
        dec.read_to_string(&mut raw_jsonl)
            .map_err(|e| format!("ruzstd decode error in '{}': {e}", sf.display()))?;

        for (lineno, line) in raw_jsonl.lines().enumerate() {
            let trimmed = line.trim();
            if trimmed.is_empty() {
                continue;
            }
            let row: ExpansionV3ShardRow = serde_json::from_str(trimmed).map_err(|e| {
                format!(
                    "JSON parse error in '{}' line {}: {e}",
                    sf.display(),
                    lineno + 1
                )
            })?;
            if row.license.trim() != "CC0-1.0" {
                return Err(format!(
                    "V3 icon '{}' in '{}' has non-CC0-1.0 license '{}'",
                    row.id,
                    sf.display(),
                    row.license
                )
                .into());
            }
            if !is_valid_pack_id(&row.id) {
                return Err(format!(
                    "V3 icon '{}' in '{}' violates canonical pack ID syntax",
                    row.id,
                    sf.display()
                )
                .into());
            }
            if !VALID_VISUAL_CATEGORIES.contains(&row.category.as_str()) {
                return Err(format!(
                    "V3 icon '{}' in '{}' has invalid category '{}'",
                    row.id,
                    sf.display(),
                    row.category
                )
                .into());
            }
            if forbidden_ids.contains(&row.id) {
                return Err(format!(
                    "V3 icon ID '{}' collides with existing pack-core-hero icon",
                    row.id
                )
                .into());
            }
            if !seen_ids.insert(row.id.clone()) {
                return Err(format!(
                    "duplicate V3 icon ID '{}' across shards in '{}'",
                    row.id,
                    sf.display()
                )
                .into());
            }
            raw_rows.push(row);
        }
    }

    eprintln!(
        "  [build-v3-pack] decoded {} V3 records across {} ruzstd shards; running OWASP/roxmltree SVG firewall...",
        raw_rows.len(),
        shard_files.len()
    );

    let fw_cfg = FirewallConfig::default();
    let total_rows = raw_rows.len();
    let next_idx = AtomicUsize::new(0);
    let done_count = AtomicUsize::new(0);
    let results_mu: Mutex<Vec<(usize, PackIconRecord, String)>> =
        Mutex::new(Vec::with_capacity(total_rows));
    let first_err: Mutex<Option<String>> = Mutex::new(None);
    let worker_count = std::thread::available_parallelism()
        .map(|n| n.get().clamp(2, 8))
        .unwrap_or(4);

    let default_ports = vec![
        AnchorPort {
            name: "north".to_string(),
            x: 64.0,
            y: 14.0,
        },
        AnchorPort {
            name: "east".to_string(),
            x: 114.0,
            y: 64.0,
        },
        AnchorPort {
            name: "south".to_string(),
            x: 64.0,
            y: 114.0,
        },
        AnchorPort {
            name: "west".to_string(),
            x: 14.0,
            y: 64.0,
        },
    ];
    let default_mods = vec![
        "Authored verbatim by FigSmith Editorial V3 (CC0-1.0)".to_string(),
        "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)".to_string(),
    ];

    std::thread::scope(|scope| {
        for _ in 0..worker_count {
            scope.spawn(|| {
                let mut local: Vec<(usize, PackIconRecord, String)> = Vec::new();
                loop {
                    if first_err.lock().unwrap().is_some() {
                        break;
                    }
                    let idx = next_idx.fetch_add(1, Ordering::Relaxed);
                    if idx >= total_rows {
                        break;
                    }
                    let row = &raw_rows[idx];
                    let prepass = match sanitize_and_validate(&row.svg, &fw_cfg) {
                        Ok(p) => p,
                        Err(e) => {
                            let mut fe = first_err.lock().unwrap();
                            if fe.is_none() {
                                *fe = Some(format!(
                                    "V3 SVG '{}' failed OWASP/roxmltree firewall validation: {e}",
                                    row.id
                                ));
                            }
                            break;
                        }
                    };

                    let sha256_raw = sha256_hex(row.svg.as_bytes());
                    let sha256_norm = sha256_hex(prepass.clean_xml.as_bytes());
                    let raw_bytes = row.svg.len();
                    let norm_bytes = prepass.clean_xml.len();
                    let mut syns = row.tags.clone();
                    if let Some(ref f) = row.formula {
                        if !f.is_empty() && !syns.contains(f) {
                            syns.push(f.clone());
                        }
                    }
                    let col_label = if row.collection.is_empty() {
                        "FigSmith Editorial V3 Expansion".to_string()
                    } else {
                        row.collection.clone()
                    };

                    let record = PackIconRecord {
                        id: row.id.clone(),
                        title: row.title.clone(),
                        source: "figsmith_editorial".to_string(),
                        source_url: "https://figsmith.bioforhumanity.org/editorial-icons"
                            .to_string(),
                        author: "FigSmith Editorial".to_string(),
                        collection: Some(col_label),
                        doi: None,
                        spdx: "CC0-1.0".to_string(),
                        zero_attribution_eligible: true,
                        cc_by_3_strict_warning: false,
                        category: row.category.clone(),
                        tier: "PreserveVerbatimSanitized".to_string(),
                        viewbox_width: 128.0,
                        viewbox_height: 128.0,
                        sha256_raw,
                        sha256_norm,
                        raw_bytes,
                        norm_bytes,
                        silhouette_iou: 1.0,
                        kill_switch_triggered: false,
                        modifications_history: default_mods.clone(),
                        anchor_ports: default_ports.clone(),
                        semantics: SemanticsMeta {
                            ontology_ids: row.ontology.clone(),
                            synonyms: syns,
                            hidden_search_aliases: Vec::new(),
                        },
                        svg_path: format!("svgs/{}.svg", row.id),
                    };

                    local.push((idx, record, prepass.clean_xml));
                    let done = done_count.fetch_add(1, Ordering::Relaxed) + 1;
                    if done.is_multiple_of(5000) || done == total_rows {
                        eprintln!("  [build-v3-pack] validated {done}/{total_rows} SVGs...");
                    }
                }
                results_mu.lock().unwrap().extend(local);
            });
        }
    });

    if let Some(err) = first_err.into_inner().unwrap() {
        return Err(err.into());
    }

    let mut validated = results_mu.into_inner().unwrap();
    validated.sort_by_key(|(idx, _, _)| *idx);

    let mut records = Vec::with_capacity(validated.len());
    let mut svgs = BTreeMap::new();
    for (_, rec, clean_svg) in validated {
        svgs.insert(rec.id.clone(), clean_svg);
        records.push(rec);
    }

    records.sort_by(|a, b| a.id.cmp(&b.id));
    Ok((records, svgs))
}

/// Build `corpus/packs/pack-editorial-v3.fspack`, mirror it to `apps/web/public/packs/`,
/// update `corpus/packs/packs-index.json` (leaving all existing 7 packs untouched),
/// and emit `apps/web/public/packs/v4-search-index.json` + `packs-manifest.json`.
fn run_build_v3_pack(
    corpus_dir: &Path,
    web_packs_dir: &Path,
) -> Result<(), Box<dyn std::error::Error>> {
    let packs_dir = corpus_dir.join("packs");
    fs::create_dir_all(&packs_dir)?;
    fs::create_dir_all(web_packs_dir)?;

    // 1. Read existing pack-core-hero.fspack via pure-Rust ruzstd (100% read-only; untouched!)
    let core_pack_path = packs_dir.join("pack-core-hero.fspack");
    if !core_pack_path.exists() {
        return Err(format!(
            "required pack-core-hero.fspack not found at {}",
            core_pack_path.display()
        )
        .into());
    }
    eprintln!(
        "  [build-v3-pack] reading {} via pure-Rust ruzstd...",
        core_pack_path.display()
    );
    let core_loaded = read_pack_manifest_ruzstd(&core_pack_path)?;
    let core_ids: BTreeSet<String> = core_loaded
        .manifest
        .icons
        .iter()
        .map(|ic| ic.id.clone())
        .collect();
    eprintln!(
        "  [build-v3-pack] loaded pack-core-hero: {} icons, sha256={}",
        core_loaded.manifest.icon_count,
        &core_loaded.sha256[..16]
    );

    // 2. Decode, firewall-validate, license-validate & de-collide all V3 shards via pure-Rust ruzstd
    let (v3_records, v3_svgs) = load_editorial_v3_records(corpus_dir, &core_ids)?;

    // 3. Build & ruzstd-verify corpus/packs/pack-editorial-v3.fspack
    let v3_pack_path = packs_dir.join("pack-editorial-v3.fspack");
    let mut v3_summary = build_fspack(
        &PackSpec {
            pack_id: "pack-editorial-v3",
            title: "FigSmith Editorial Scientific V3 Expansion Pack (CC0-1.0)",
            description: "20,000 net-new CC0-1.0 matte editorial scientific vectors spanning 20 frontier domains (single-cell & spatial multi-omics, foundation models, genome-editor delivery, structural RNA, neurocircuits, precision oncology, cardiology, neuroendocrinology, plant/climate bio, viral capsids, clinical trials, mechanobiology, 3D chromatin, structural MS, organ-on-chip, targeted degraders, electrochemistry, synthetic microbiology, scientific data viz, and model organisms).",
            zero_attribution_only: true,
            max_bytes: None,
        },
        &v3_records,
        &v3_svgs,
        &v3_pack_path,
    )?;
    v3_summary.path = repo_relative_display(&v3_pack_path, corpus_dir.parent());
    eprintln!(
        "  [pack] {} -> {} icons, {:.3} MB, ruzstd=OK, sha256={}",
        v3_summary.filename,
        v3_summary.icon_count,
        v3_summary.compressed_mb,
        &v3_summary.sha256[..16]
    );

    // 4. Mirror pack-editorial-v3.fspack to apps/web/public/packs/pack-editorial-v3.fspack and verify SHA-256 parity
    let web_v3_pack_path = web_packs_dir.join("pack-editorial-v3.fspack");
    fs::copy(&v3_pack_path, &web_v3_pack_path)?;
    let web_v3_verify = verify_fspack(&web_v3_pack_path, None)?;
    if web_v3_verify.pack_sha256 != v3_summary.sha256 {
        return Err(format!(
            "SHA-256 parity mismatch between corpus and web mirror: {} vs {}",
            v3_summary.sha256, web_v3_verify.pack_sha256
        )
        .into());
    }

    // 5. Update corpus/packs/packs-index.json in place (preserve all existing packs 100% untouched)
    let idx_path = packs_dir.join("packs-index.json");
    let total_packs = if idx_path.exists() {
        let mut idx_val: serde_json::Value = serde_json::from_str(&fs::read_to_string(&idx_path)?)?;
        let mut new_total: Option<usize> = None;
        if let Some(arr) = idx_val.get_mut("packs").and_then(|v| v.as_array_mut()) {
            let new_entry = serde_json::to_value(&v3_summary)?;
            let mut replaced = false;
            for ent in arr.iter_mut() {
                if ent.get("pack_id").and_then(|v| v.as_str()) == Some("pack-editorial-v3") {
                    *ent = new_entry.clone();
                    replaced = true;
                    break;
                }
            }
            if !replaced {
                arr.push(new_entry);
            }
            new_total = Some(arr.len());
        }
        if let Some(total) = new_total {
            if let Some(obj) = idx_val.as_object_mut() {
                obj.insert("total_packs".into(), serde_json::json!(total));
            }
            fs::write(&idx_path, serde_json::to_string_pretty(&idx_val)?)?;
            total
        } else {
            return Err("packs-index.json is missing a 'packs' array".into());
        }
    } else {
        let packs_index = PacksIndexFile {
            schema_version: "figsmith.packs_index.v1".to_string(),
            total_packs: 1,
            packs: vec![v3_summary.clone()],
        };
        fs::write(&idx_path, serde_json::to_string_pretty(&packs_index)?)?;
        1
    };

    // 6. Emit compact V4 progressive-boot search index covering pack-core-hero + pack-editorial-v3
    let v4_index = build_v4_search_index(&[
        ("pack-core-hero", &core_loaded.manifest.icons),
        ("pack-editorial-v3", &v3_records),
    ]);
    let v4_index_path = web_packs_dir.join("v4-search-index.json");
    let v4_index_bytes = serde_json::to_vec(&v4_index)?;
    fs::write(&v4_index_path, &v4_index_bytes)?;

    // 7. Emit apps/web/public/packs/packs-manifest.json listing pack-core-hero + pack-editorial-v3
    let core_entry = WebPackManifestEntry {
        id: core_loaded.manifest.pack_id.clone(),
        pack_id: core_loaded.manifest.pack_id.clone(),
        file: "pack-core-hero.fspack".to_string(),
        filename: "pack-core-hero.fspack".to_string(),
        url: "packs/pack-core-hero.fspack".to_string(),
        title: core_loaded.manifest.title.clone(),
        icon_count_camel: core_loaded.manifest.icon_count,
        icon_count: core_loaded.manifest.icon_count,
        bytes: core_loaded.compressed_bytes,
        compressed_bytes: core_loaded.compressed_bytes,
        compressed_mb: (core_loaded.compressed_bytes as f64 / (1024.0 * 1024.0) * 1000.0).round()
            / 1000.0,
        uncompressed_tar_bytes: core_loaded.uncompressed_tar_bytes,
        sha256: core_loaded.sha256.clone(),
        priority: "eager".to_string(),
        zero_attribution_only_camel: core_loaded.manifest.zero_attribution_only,
        zero_attribution_only: core_loaded.manifest.zero_attribution_only,
        zero_attribution_count: core_loaded.manifest.zero_attribution_count,
        cc_by_3_count: core_loaded.manifest.cc_by_3_count,
        license_counts: core_loaded.manifest.license_counts.clone(),
        category_counts: core_loaded.manifest.category_counts.clone(),
        ruzstd_verified: true,
        lazy: false,
    };
    let v3_entry = WebPackManifestEntry {
        id: v3_summary.pack_id.clone(),
        pack_id: v3_summary.pack_id.clone(),
        file: v3_summary.filename.clone(),
        filename: v3_summary.filename.clone(),
        url: "packs/pack-editorial-v3.fspack".to_string(),
        title: "FigSmith Editorial Scientific V3 Expansion Pack (CC0-1.0)".to_string(),
        icon_count_camel: v3_summary.icon_count,
        icon_count: v3_summary.icon_count,
        bytes: v3_summary.compressed_bytes,
        compressed_bytes: v3_summary.compressed_bytes,
        compressed_mb: v3_summary.compressed_mb,
        uncompressed_tar_bytes: v3_summary.uncompressed_tar_bytes,
        sha256: v3_summary.sha256.clone(),
        priority: "lazy".to_string(),
        zero_attribution_only_camel: v3_summary.zero_attribution_only,
        zero_attribution_only: v3_summary.zero_attribution_only,
        zero_attribution_count: v3_summary.zero_attribution_count,
        cc_by_3_count: v3_summary.cc_by_3_count,
        license_counts: v3_summary.license_counts.clone(),
        category_counts: v3_summary.category_counts.clone(),
        ruzstd_verified: v3_summary.ruzstd_verified,
        lazy: true,
    };

    let web_manifest = WebPacksManifest {
        schema_version: "figsmith.web_packs_manifest.v1".to_string(),
        version: 4,
        total_packs: 2,
        total_icons: v4_index.total_icons,
        total_icons_camel: v4_index.total_icons,
        search_index: "packs/v4-search-index.json".to_string(),
        packs: vec![core_entry, v3_entry],
    };
    let web_manifest_path = web_packs_dir.join("packs-manifest.json");
    fs::write(&web_manifest_path, serde_json::to_string_pretty(&web_manifest)?)?;

    let summary_out = serde_json::json!({
        "pack_v3": v3_summary,
        "total_packs": total_packs,
        "v4_search_index": {
            "path": web_packs_dir.join("v4-search-index.json").display().to_string(),
            "version": v4_index.version,
            "total_icons": v4_index.total_icons,
            "packs": v4_index.packs,
            "categories": v4_index.categories.len(),
            "licenses": v4_index.licenses,
            "raw_bytes": v4_index_bytes.len(),
        },
        "packs_manifest_path": web_manifest_path.display().to_string(),
        "mirror_sha256_match": web_v3_verify.pack_sha256 == v3_summary.sha256,
        "ruzstd_verified": v3_summary.ruzstd_verified && web_v3_verify.ruzstd_roundtrip_ok,
    });
    println!("{}", serde_json::to_string_pretty(&summary_out)?);
    Ok(())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage:");
        eprintln!("  figsmith-ingest build-corpus <manifest.json> <output_dir> [--hero-count 2020] [--no-sheets] [--report-path <file>]");
        eprintln!("  figsmith-ingest build-curated-hero <corpus_dir> [--hero-count 2020]");
        eprintln!("  figsmith-ingest build-v3-pack [--corpus-dir corpus] [--web-packs-dir apps/web/public/packs]");
        eprintln!("  figsmith-ingest verify-pack <path.fspack> [--max-mb 22.0]");
        eprintln!("  figsmith-ingest <manifest.json> <output_dir>   (legacy mode)");
        std::process::exit(2);
    }

    match args[1].as_str() {
        "build-v3-pack" | "--pack-v3" => {
            let mut corpus_dir = PathBuf::from("corpus");
            let mut web_packs_dir = PathBuf::from("apps/web/public/packs");
            let mut i = 2;
            while i < args.len() {
                match args[i].as_str() {
                    "--corpus-dir" if i + 1 < args.len() => {
                        corpus_dir = PathBuf::from(&args[i + 1]);
                        i += 2;
                    }
                    "--web-packs-dir" if i + 1 < args.len() => {
                        web_packs_dir = PathBuf::from(&args[i + 1]);
                        i += 2;
                    }
                    _ => i += 1,
                }
            }
            run_build_v3_pack(&corpus_dir, &web_packs_dir)
        }
        "build-curated-hero" => {
            if args.len() < 3 {
                eprintln!("Usage: figsmith-ingest build-curated-hero <corpus_dir> [--hero-count 2020]");
                std::process::exit(2);
            }
            let corpus_dir = PathBuf::from(&args[2]);
            let mut hero_count = DEFAULT_HERO_COUNT;
            let mut i = 3;
            while i < args.len() {
                if args[i] == "--hero-count" && i + 1 < args.len() {
                    hero_count = args[i + 1].parse()?;
                    i += 2;
                } else {
                    i += 1;
                }
            }
            run_build_curated_hero(&corpus_dir, hero_count)
        }
        "build-corpus" => {
            if args.len() < 4 {
                eprintln!("Usage: figsmith-ingest build-corpus <manifest.json> <output_dir> [--hero-count 1892] [--no-sheets] [--report-path <file>]");
                std::process::exit(2);
            }
            let manifest_path = PathBuf::from(&args[2]);
            let out_dir = PathBuf::from(&args[3]);
            let mut hero_count = DEFAULT_HERO_COUNT;
            let mut gen_sheets = true;
            let mut report_path: Option<PathBuf> = None;
            let mut i = 4;
            while i < args.len() {
                match args[i].as_str() {
                    "--hero-count" if i + 1 < args.len() => {
                        hero_count = args[i + 1].parse()?;
                        i += 2;
                    }
                    "--report-path" if i + 1 < args.len() => {
                        report_path = Some(PathBuf::from(&args[i + 1]));
                        i += 2;
                    }
                    "--no-sheets" => {
                        gen_sheets = false;
                        i += 1;
                    }
                    _ => i += 1,
                }
            }
            run_build_corpus(
                &manifest_path,
                &out_dir,
                hero_count,
                gen_sheets,
                report_path.as_deref(),
            )
        }
        "verify-pack" => {
            if args.len() < 3 {
                eprintln!("Usage: figsmith-ingest verify-pack <path.fspack> [--max-mb 22.0]");
                std::process::exit(2);
            }
            let pack_path = PathBuf::from(&args[2]);
            let mut max_bytes: Option<usize> = None;
            let mut i = 3;
            while i < args.len() {
                if args[i] == "--max-mb" && i + 1 < args.len() {
                    let mb: f64 = args[i + 1].parse()?;
                    max_bytes = Some((mb * 1024.0 * 1024.0) as usize);
                    i += 2;
                } else {
                    i += 1;
                }
            }
            let rep = verify_fspack(&pack_path, max_bytes)?;
            println!("{}", serde_json::to_string_pretty(&rep)?);
            Ok(())
        }
        _ => {
            if args.len() < 3 {
                eprintln!("Usage: figsmith-ingest <manifest.json> <output_dir>");
                std::process::exit(2);
            }
            // Backwards-compatible 2-arg invocation
            let manifest_path = PathBuf::from(&args[1]);
            let out_dir = PathBuf::from(&args[2]);
            run_build_corpus(&manifest_path, &out_dir, DEFAULT_HERO_COUNT, true, None)
        }
    }
}

#[cfg(test)]
mod curation_tests {
    use super::*;

    fn mk_rec(id: &str, source: &str, title: &str) -> PackIconRecord {
        PackIconRecord {
            id: id.into(),
            title: title.into(),
            source: source.into(),
            source_url: "https://example.org".into(),
            author: "Test".into(),
            collection: None,
            doi: None,
            spdx: "US-Gov-PD".into(),
            zero_attribution_eligible: true,
            cc_by_3_strict_warning: false,
            category: "cells-immune".into(),
            tier: "HarmonizeFull".into(),
            viewbox_width: 128.0,
            viewbox_height: 128.0,
            sha256_raw: "0".repeat(64),
            sha256_norm: "0".repeat(64),
            raw_bytes: 1000,
            norm_bytes: 1000,
            silhouette_iou: 0.99,
            kill_switch_triggered: false,
            modifications_history: vec!["Normalized".into()],
            anchor_ports: vec![],
            semantics: SemanticsMeta::default(),
            svg_path: format!("svgs/{id}.svg"),
        }
    }

    #[test]
    fn curated_filter_enforces_cohesive_shaded_medical_art() {
        let shaded = r##"<svg viewBox="0 0 128 128"><circle cx="64" cy="64" r="40" fill="#47a3b8"/><path d="M10 10L50 50" fill="#e06a65"/></svg>"##;
        let flat_black = r##"<svg viewBox="0 0 128 128"><path d="M10 10L20 90" fill="#000000"/></svg>"##;

        assert!(is_curated_medical_art(&mk_rec("niaid_282", "niaid_bioart", "Lab Mouse"), shaded));
        assert!(is_curated_medical_art(&mk_rec("bioicons_servier_servier_t_lymphocyte", "bioicons_servier", "t lymphocyte"), shaded));
        assert!(is_curated_medical_art(&mk_rec("bioicons_servier_servier_bath_flask", "bioicons_servier", "bath flask"), shaded));
        assert!(is_curated_medical_art(&mk_rec("niaid_705", "niaid_bioart", "Bread mold"), shaded));
        assert!(is_curated_medical_art(&mk_rec("fs_studio_spcas9_r_loop", "figsmith_studio", "SpCas9 R-loop"), shaded));
        assert!(is_curated_medical_art(&mk_rec("fs_ed_cas9_rnp", "figsmith_editorial", "Cas9 ribonucleoprotein"), shaded));
        assert!(is_curated_medical_art(&mk_rec("fs_ed_cas9_rnp", "figsmith_editorial", "Cas9 ribonucleoprotein"), flat_black));
        assert_eq!(short_source("figsmith_studio"), "FSTUD");
        assert_eq!(short_source("figsmith_editorial"), "FEDIT");
        assert_eq!(source_badge_rgb("figsmith_editorial"), (75, 120, 166));

        // Disallowed non-shaded sources
        assert!(!is_curated_medical_art(&mk_rec("healthicons_devices_syringe", "healthicons", "Syringe"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("scidraw_187d35e0_pyramidal_neuron", "scidraw", "Pyramidal Neuron"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("reactome_r_ico_012595", "reactome", "Cytotoxic T Lymphocyte"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("bioicons_community_foo", "bioicons_community", "Plasmid"), shaded));

        // Lifestyle / clipart / silhouettes / flat-black punctuation rejected
        assert!(!is_curated_medical_art(&mk_rec("bioicons_servier_servier_bath", "bioicons_servier", "bath"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("bioicons_servier_servier_cake", "bioicons_servier", "cake"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("bioicons_servier_servier_wine", "bioicons_servier", "wine"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("niaid_372", "niaid_bioart", "Mouse Silhouette"), shaded));
        assert!(!is_curated_medical_art(&mk_rec("niaid_802", "niaid_bioart", "Bracket"), flat_black));
        assert!(!is_curated_medical_art(&mk_rec("niaid_999", "niaid_bioart", "Flat Glyph"), flat_black));
    }

    #[test]
    fn repo_relative_display_strips_repo_root() {
        let root = Path::new("/tmp/figsmith-repo");
        let pack = root.join("corpus/packs/pack-core-hero.fspack");
        assert_eq!(
            repo_relative_display(&pack, Some(root)),
            "corpus/packs/pack-core-hero.fspack"
        );
        let rel_pack = Path::new("corpus/packs/pack-core-hero.fspack");
        assert_eq!(
            repo_relative_display(rel_pack, Some(Path::new(""))),
            "corpus/packs/pack-core-hero.fspack"
        );
    }

    #[test]
    fn build_v3_pack_validates_cc0_non_collision_and_emits_v4_artifacts() {
        use std::io::Write;
        use std::process::{Command, Stdio};

        let uniq = format!(
            "figsmith_v3_pack_test_{}_{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        );
        let root = std::env::temp_dir().join(uniq);
        let corpus_dir = root.join("corpus");
        let packs_dir = corpus_dir.join("packs");
        let exp_dir = corpus_dir.join("editorial_scientific").join("expansion_v3");
        let web_packs_dir = root.join("apps/web/public/packs");
        fs::create_dir_all(&packs_dir).unwrap();
        fs::create_dir_all(&exp_dir).unwrap();
        fs::create_dir_all(&web_packs_dir).unwrap();

        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><circle cx="64" cy="64" r="40" fill="#5B84B1" stroke="#2B4663" stroke-width="1.2"/></svg>"##;
        let svg_sha = sha256_hex(svg.as_bytes());
        let mut core_rec = mk_rec("niaid_10", "niaid_bioart", "Core T Cell");
        core_rec.sha256_raw = svg_sha.clone();
        core_rec.sha256_norm = svg_sha;
        core_rec.raw_bytes = svg.len();
        core_rec.norm_bytes = svg.len();
        let mut core_svgs = BTreeMap::new();
        core_svgs.insert(core_rec.id.clone(), svg.to_string());

        let core_pack_path = packs_dir.join("pack-core-hero.fspack");
        let core_summary = build_fspack(
            &PackSpec {
                pack_id: "pack-core-hero",
                title: "Core Hero",
                description: "Core test pack",
                zero_attribution_only: false,
                max_bytes: None,
            },
            &[core_rec],
            &core_svgs,
            &core_pack_path,
        )
        .unwrap();

        let initial_index = PacksIndexFile {
            schema_version: "figsmith.packs_index.v1".to_string(),
            total_packs: 1,
            packs: vec![core_summary.clone()],
        };
        fs::write(
            packs_dir.join("packs-index.json"),
            serde_json::to_string_pretty(&initial_index).unwrap(),
        )
        .unwrap();

        let write_zst_shard = |path: &Path, jsonl: &str| {
            let mut child = Command::new("zstd")
                .args(["-3", "--no-progress", "-c"])
                .stdin(Stdio::piped())
                .stdout(Stdio::piped())
                .spawn()
                .expect("spawn zstd");
            child
                .stdin
                .as_mut()
                .unwrap()
                .write_all(jsonl.as_bytes())
                .unwrap();
            let out = child.wait_with_output().unwrap();
            assert!(out.status.success());
            fs::write(path, out.stdout).unwrap();
        };

        // 1. Valid CC0-1.0 shard
        let good_row = serde_json::json!({
            "id": "fs_ed_sc3_test_spatial",
            "title": "Spatial Capture Array",
            "category": "labware-assays",
            "collection": "Single-Cell & Spatial Multi-Omics",
            "license": "CC0-1.0",
            "tags": ["spatial-transcriptomics", "capture-array"],
            "ontology": ["EFO:0030005"],
            "svg": svg,
        });
        let shard_path = exp_dir.join("shard_v3_01.jsonl.zst");
        write_zst_shard(&shard_path, &format!("{good_row}\n"));

        run_build_v3_pack(&corpus_dir, &web_packs_dir).expect("build_v3_pack succeeds");

        // Verify packs-index.json updated to 2 packs without altering core entry
        let idx_val: serde_json::Value =
            serde_json::from_str(&fs::read_to_string(packs_dir.join("packs-index.json")).unwrap())
                .unwrap();
        assert_eq!(idx_val["total_packs"], 2);
        assert_eq!(idx_val["packs"][0]["pack_id"], "pack-core-hero");
        assert_eq!(idx_val["packs"][0]["sha256"], core_summary.sha256);
        assert_eq!(idx_val["packs"][1]["pack_id"], "pack-editorial-v3");
        assert_eq!(idx_val["packs"][1]["zero_attribution_only"], true);

        // Verify mirror parity
        let corpus_v3 = fs::read(packs_dir.join("pack-editorial-v3.fspack")).unwrap();
        let web_v3 = fs::read(web_packs_dir.join("pack-editorial-v3.fspack")).unwrap();
        assert_eq!(sha256_hex(&corpus_v3), sha256_hex(&web_v3));

        // Verify v4-search-index.json
        let v4_val: serde_json::Value = serde_json::from_str(
            &fs::read_to_string(web_packs_dir.join("v4-search-index.json")).unwrap(),
        )
        .unwrap();
        assert_eq!(v4_val["version"], 4);
        assert_eq!(v4_val["totalIcons"], 2);
        assert_eq!(v4_val["items"].as_array().unwrap().len(), 2);

        // Verify packs-manifest.json
        let pm_val: serde_json::Value = serde_json::from_str(
            &fs::read_to_string(web_packs_dir.join("packs-manifest.json")).unwrap(),
        )
        .unwrap();
        assert_eq!(pm_val["total_packs"], 2);
        assert_eq!(pm_val["total_icons"], 2);
        assert_eq!(pm_val["packs"][0]["pack_id"], "pack-core-hero");
        assert_eq!(pm_val["packs"][1]["pack_id"], "pack-editorial-v3");
        assert_eq!(pm_val["packs"][1]["zero_attribution_only"], true);

        // 2. Non-CC0 license must fail closed
        let bad_lic = serde_json::json!({
            "id": "fs_ed_sc3_bad_lic",
            "title": "Bad License",
            "category": "labware-assays",
            "license": "CC-BY-4.0",
            "svg": svg,
        });
        write_zst_shard(&shard_path, &format!("{bad_lic}\n"));
        assert!(run_build_v3_pack(&corpus_dir, &web_packs_dir).is_err());

        // 3. Collision with pack-core-hero ID must fail closed
        let colliding = serde_json::json!({
            "id": "niaid_10",
            "title": "Colliding Icon",
            "category": "labware-assays",
            "license": "CC0-1.0",
            "svg": svg,
        });
        write_zst_shard(&shard_path, &format!("{colliding}\n"));
        assert!(run_build_v3_pack(&corpus_dir, &web_packs_dir).is_err());

        // 4. Forbidden <script> SVG must fail OWASP firewall
        let bad_svg = serde_json::json!({
            "id": "fs_ed_sc3_xss",
            "title": "Unsafe Icon",
            "category": "labware-assays",
            "license": "CC0-1.0",
            "svg": r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><script>alert(1)</script></svg>"#,
        });
        write_zst_shard(&shard_path, &format!("{bad_svg}\n"));
        assert!(run_build_v3_pack(&corpus_dir, &web_packs_dir).is_err());

        let _ = fs::remove_dir_all(&root);
    }
}
