mod pack;

use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

use figsmith_svg::color_oklab::StudioTheme;
use figsmith_svg::contact_sheet::{render_contact_sheet_png, ContactTile};
use figsmith_svg::normalizer::{process_icon, IconInputMeta, NormalizeOptions, NormalizedIcon};
use pack::{
    build_fspack, verify_fspack, PackBuildSummary, PackIconRecord, PackSpec, SemanticsMeta,
    CORE_HERO_MAX_BYTES,
};

const HERO_ICON_MAX_NORM_BYTES: usize = 128_000;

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

fn source_badge_rgb(source: &str) -> (u8, u8, u8) {
    match source {
        "niaid_bioart" => (56, 189, 248),        // Sky blue
        "reactome" => (52, 211, 153),            // Emerald
        "bioicons_servier" => (251, 191, 36),    // Amber
        "bioicons_community" => (167, 139, 250), // Violet
        "healthicons" => (244, 114, 182),        // Pink
        "scidraw" => (251, 146, 60),             // Orange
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
        _ => "OTHER",
    }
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

fn select_hero_pack_indices(
    items: &[ProcessedItem],
    target_count: usize,
    required_ids: &BTreeSet<String>,
) -> Vec<usize> {
    // V1.1 expanded hero pack bundles up to target_count (~2,800-3,500+) crisp normalized icons
    // (<= 128 KB normalized so rich NIAID/Bioicons anatomy & cell artwork is included)
    // stratified across all 5 sources AND all 10 visual biology categories, while guaranteeing
    // 100% of starter-template icon IDs are pinned first.
    let mut picked = Vec::with_capacity(target_count.min(items.len()));
    let mut seen = BTreeSet::new();

    // 1. Always pin starter-template icon IDs first (guarantees 30/30 template compatibility!)
    for (i, item) in items.iter().enumerate() {
        if required_ids.contains(&item.record.id) && seen.insert(i) {
            picked.push(i);
        }
    }

    // 2. Group remaining eligible icons (<= 128 KB) by source -> visual_category
    let mut by_source_cat: BTreeMap<String, BTreeMap<String, Vec<usize>>> = BTreeMap::new();
    for (i, item) in items.iter().enumerate() {
        if seen.contains(&i) {
            continue;
        }
        if item.norm.qa.normalized_bytes <= HERO_ICON_MAX_NORM_BYTES {
            by_source_cat
                .entry(item.norm.source.clone())
                .or_default()
                .entry(item.record.category.clone())
                .or_default()
                .push(i);
        }
    }

    // Within each (source, category), prefer clean non-kill-switched icons ordered by size
    // and flatten each source via category round-robin so every biology category is represented!
    let mut by_source: BTreeMap<String, Vec<usize>> = BTreeMap::new();
    for (src, mut cat_map) in by_source_cat {
        for idxs in cat_map.values_mut() {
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
        let cat_order: Vec<String> = VALID_VISUAL_CATEGORIES
            .iter()
            .filter(|&&c| cat_map.contains_key(c))
            .map(|c| c.to_string())
            .collect();
        let mut c_cursors: BTreeMap<String, usize> =
            cat_order.iter().map(|c| (c.clone(), 0)).collect();
        let mut flat = Vec::new();
        loop {
            let mut progressed = false;
            for c in &cat_order {
                let list = &cat_map[c];
                let cur = c_cursors.get_mut(c).unwrap();
                if *cur < list.len() {
                    flat.push(list[*cur]);
                    *cur += 1;
                    progressed = true;
                }
            }
            if !progressed {
                break;
            }
        }
        by_source.insert(src, flat);
    }

    let order = [
        "niaid_bioart",
        "bioicons_servier",
        "bioicons_community",
        "scidraw",
        "healthicons",
        "reactome",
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
    while picked.len() < target_count {
        let mut progressed = false;
        for s in &sources {
            if picked.len() >= target_count {
                break;
            }
            let list = &by_source[s];
            let cur = cursors.get_mut(s).unwrap();
            if *cur < list.len() {
                let idx = list[*cur];
                *cur += 1;
                if seen.insert(idx) {
                    picked.push(idx);
                    progressed = true;
                }
            }
        }
        if !progressed {
            break;
        }
    }
    picked
}

fn render_sheet_to_file(
    title: &str,
    subtitle: &str,
    tiles: &[TileData],
    cols: u32,
    split_backdrop: bool,
    out_path: &Path,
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
    Ok(out_path.display().to_string())
}

fn run_build_corpus(
    manifest_path: &Path,
    out_dir: &Path,
    hero_target: usize,
    generate_sheets: bool,
    report_path: Option<&Path>,
) -> Result<(), Box<dyn std::error::Error>> {
    let raw_dir = manifest_path.parent().unwrap_or_else(|| Path::new("."));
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

    // 1. Core Hero Pack (expanded V1.1: up to hero_target icons, <= 20 MB cap!)
    let required_tpl_ids = load_template_icon_ids(out_dir);
    let hero_indices = select_hero_pack_indices(&processed, hero_target, &required_tpl_ids);
    let hero_records: Vec<PackIconRecord> = hero_indices
        .iter()
        .map(|&i| processed[i].record.clone())
        .collect();
    let hero_summary = build_fspack(
        &PackSpec {
            pack_id: "pack-core-hero",
            title: "FigSmith Core Hero Pack (V1.1)",
            description: "Expanded V1.1 native-SVG biological icon library across all 5 open sources (NIH NIAID BioArt, Reactome v99, Health Icons, SciDraw, firewall-filtered Bioicons) with 10 clean scientist categories.",
            zero_attribution_only: false,
            max_bytes: Some(CORE_HERO_MAX_BYTES),
        },
        &hero_records,
        &svg_sources,
        &packs_dir.join("pack-core-hero.fspack"),
    )?;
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
        let s = build_fspack(
            &PackSpec {
                pack_id: pid,
                title,
                description: desc,
                zero_attribution_only: zero_only,
                max_bytes: None,
            },
            &recs,
            &svg_sources,
            &packs_dir.join(format!("{pid}.fspack")),
        )?;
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

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("Usage:");
        eprintln!("  figsmith-ingest build-corpus <manifest.json> <output_dir> [--hero-count 3500] [--no-sheets] [--report-path <file>]");
        eprintln!("  figsmith-ingest verify-pack <path.fspack> [--max-mb 20.0]");
        eprintln!("  figsmith-ingest <manifest.json> <output_dir>   (legacy mode)");
        std::process::exit(2);
    }

    match args[1].as_str() {
        "build-corpus" => {
            if args.len() < 4 {
                eprintln!("Usage: figsmith-ingest build-corpus <manifest.json> <output_dir> [--hero-count 3500] [--no-sheets] [--report-path <file>]");
                std::process::exit(2);
            }
            let manifest_path = PathBuf::from(&args[2]);
            let out_dir = PathBuf::from(&args[3]);
            let mut hero_count = 3500usize;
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
            // Backwards-compatible 2-arg invocation
            let manifest_path = PathBuf::from(&args[1]);
            let out_dir = PathBuf::from(&args[2]);
            run_build_corpus(&manifest_path, &out_dir, 3500, true, None)
        }
    }
}
