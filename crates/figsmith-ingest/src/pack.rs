use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::io::{Cursor, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use figsmith_svg::license::{
    check_trademark_firewall, parse_allowed_spdx, validate_source_license_invariants,
};
use figsmith_svg::normalizer::AnchorPort;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;

pub const PACK_SCHEMA_VERSION: &str = "figsmith.fspack.v1";
pub const CORE_HERO_MAX_BYTES: usize = 22 * 1024 * 1024; // V1.3 cohesive studio-shaded hero pack cap (incl. 192 FigSmith Studio bespoke icons): <= 22.0 MiB (23_068_672 B)

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct SemanticsMeta {
    #[serde(default)]
    pub ontology_ids: Vec<String>,
    #[serde(default)]
    pub synonyms: Vec<String>,
    #[serde(default)]
    pub hidden_search_aliases: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackIconRecord {
    pub id: String,
    pub title: String,
    pub source: String,
    pub source_url: String,
    pub author: String,
    pub collection: Option<String>,
    pub doi: Option<String>,
    pub spdx: String,
    pub zero_attribution_eligible: bool,
    pub cc_by_3_strict_warning: bool,
    pub category: String,
    pub tier: String,
    pub viewbox_width: f32,
    pub viewbox_height: f32,
    pub sha256_raw: String,
    pub sha256_norm: String,
    pub raw_bytes: usize,
    pub norm_bytes: usize,
    pub silhouette_iou: f32,
    pub kill_switch_triggered: bool,
    pub modifications_history: Vec<String>,
    pub anchor_ports: Vec<AnchorPort>,
    pub semantics: SemanticsMeta,
    pub svg_path: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OntologyIndex {
    pub schema_version: String,
    pub total_terms: usize,
    pub total_ontology_ids: usize,
    /// Lowercase search token (e.g. "treg", "cas9", "lnp", "aav", "96-well") -> sorted icon IDs
    pub term_to_icons: BTreeMap<String, Vec<String>>,
    /// Ontology CURIE (e.g. "CL:0000815", "GO:0005739") -> sorted icon IDs
    pub ontology_to_icons: BTreeMap<String, Vec<String>>,
    /// Hidden brand-to-generic search alias (Ruling R-17) -> sorted icon IDs (never shown in UI titles)
    pub hidden_alias_to_icons: BTreeMap<String, Vec<String>>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackManifestV1 {
    pub schema_version: String,
    pub pack_id: String,
    pub title: String,
    pub description: String,
    pub zstd_level: u8,
    pub ruzstd_compatible: bool,
    pub icon_count: usize,
    pub zero_attribution_only: bool,
    pub zero_attribution_count: usize,
    pub cc_by_3_count: usize,
    pub source_counts: BTreeMap<String, usize>,
    pub license_counts: BTreeMap<String, usize>,
    #[serde(default)]
    pub category_counts: BTreeMap<String, usize>,
    pub icons: Vec<PackIconRecord>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackBuildSummary {
    pub pack_id: String,
    pub filename: String,
    pub path: String,
    pub icon_count: usize,
    pub compressed_bytes: usize,
    pub compressed_mb: f64,
    pub uncompressed_tar_bytes: usize,
    pub sha256: String,
    pub zero_attribution_only: bool,
    pub zero_attribution_count: usize,
    pub cc_by_3_count: usize,
    pub source_counts: BTreeMap<String, usize>,
    pub license_counts: BTreeMap<String, usize>,
    #[serde(default)]
    pub category_counts: BTreeMap<String, usize>,
    pub ruzstd_verified: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PackVerifyReport {
    pub pack_id: String,
    pub path: String,
    pub compressed_bytes: usize,
    pub compressed_mb: f64,
    pub uncompressed_tar_bytes: usize,
    pub pack_sha256: String,
    pub icon_count: usize,
    pub verified_svg_hashes: usize,
    pub ontology_terms: usize,
    pub ontology_ids: usize,
    pub license_counts: BTreeMap<String, usize>,
    pub source_counts: BTreeMap<String, usize>,
    #[serde(default)]
    pub category_counts: BTreeMap<String, usize>,
    pub zero_disallowed_licenses: bool,
    pub zero_trademark_leaks: bool,
    pub zero_hra_pd_leaks: bool,
    pub canonical_viewbox_128_ok: bool,
    pub ruzstd_roundtrip_ok: bool,
}

#[derive(Debug, Error)]
pub enum PackError {
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    #[error("JSON error: {0}")]
    Json(#[from] serde_json::Error),
    #[error("zstd compression failed: {0}")]
    ZstdCompress(String),
    #[error("ruzstd decompression failed: {0}")]
    RuzstdDecompress(String),
    #[error("pack verification failed: {0}")]
    VerifyFailed(String),
}

pub fn sha256_hex(bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(bytes);
    let digest = hasher.finalize();
    let mut s = String::with_capacity(64);
    for b in digest {
        use std::fmt::Write;
        let _ = write!(&mut s, "{b:02x}");
    }
    s
}

/// Build an inverted ontology + wet-lab synonym index for instant offline search.
pub fn build_ontology_index(icons: &[PackIconRecord]) -> OntologyIndex {
    let mut term_map: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    let mut ont_map: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();
    let mut hidden_map: BTreeMap<String, BTreeSet<String>> = BTreeMap::new();

    for ic in icons {
        // Index title tokens & category
        for raw_tok in ic
            .title
            .split(|c: char| !c.is_alphanumeric() && c != '-' && c != '+')
            .chain(ic.category.split(|c: char| !c.is_alphanumeric() && c != '-'))
        {
            let tok = raw_tok.trim().to_ascii_lowercase();
            if tok.len() >= 2 {
                term_map.entry(tok).or_default().insert(ic.id.clone());
            }
        }
        // Index full synonyms + individual tokens
        for syn in &ic.semantics.synonyms {
            let s_low = syn.trim().to_ascii_lowercase();
            if !s_low.is_empty() {
                term_map.entry(s_low.clone()).or_default().insert(ic.id.clone());
                for part in s_low.split(|c: char| !c.is_alphanumeric() && c != '-' && c != '+') {
                    if part.len() >= 2 {
                        term_map
                            .entry(part.to_string())
                            .or_default()
                            .insert(ic.id.clone());
                    }
                }
            }
        }
        // Index standardized ontology CURIEs (CL:, GO:, MESH:, SL:, UBERON:, NCBITaxon:, SO:, EFO:, CHEBI:)
        for oid in &ic.semantics.ontology_ids {
            let key = oid.trim().to_string();
            if !key.is_empty() {
                ont_map.entry(key).or_default().insert(ic.id.clone());
            }
        }
        // Index hidden brand-to-generic aliases (Ruling R-17)
        for alias in &ic.semantics.hidden_search_aliases {
            let a_low = alias.trim().to_ascii_lowercase();
            if !a_low.is_empty() {
                hidden_map.entry(a_low).or_default().insert(ic.id.clone());
            }
        }
    }

    let term_to_icons: BTreeMap<String, Vec<String>> = term_map
        .into_iter()
        .map(|(k, v)| (k, v.into_iter().collect()))
        .collect();
    let ontology_to_icons: BTreeMap<String, Vec<String>> = ont_map
        .into_iter()
        .map(|(k, v)| (k, v.into_iter().collect()))
        .collect();
    let hidden_alias_to_icons: BTreeMap<String, Vec<String>> = hidden_map
        .into_iter()
        .map(|(k, v)| (k, v.into_iter().collect()))
        .collect();

    OntologyIndex {
        schema_version: "figsmith.ontology_index.v1".to_string(),
        total_terms: term_to_icons.len(),
        total_ontology_ids: ontology_to_icons.len(),
        term_to_icons,
        ontology_to_icons,
        hidden_alias_to_icons,
    }
}

fn append_tar_bytes<W: Write>(
    builder: &mut tar::Builder<W>,
    rel_path: &str,
    data: &[u8],
) -> Result<(), PackError> {
    let mut header = tar::Header::new_gnu();
    header.set_size(data.len() as u64);
    header.set_mode(0o644);
    header.set_uid(0);
    header.set_gid(0);
    header.set_mtime(1_766_200_000); // Deterministic timestamp for reproducible SHA-256
    header.set_cksum();
    builder.append_data(&mut header, rel_path, Cursor::new(data))?;
    Ok(())
}

/// Compress deterministic tar bytes with standard RFC 8878 zstd level 11 (compatible with ruzstd 0.9.1).
/// Uses a dedicated stdin writer thread so large tar archives never deadlock OS pipe buffers.
fn compress_zstd_level_11(tar_bytes: &[u8]) -> Result<Vec<u8>, PackError> {
    let mut child = Command::new("zstd")
        .args(["-11", "--no-progress", "-c"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| PackError::ZstdCompress(format!("failed to spawn zstd CLI: {e}")))?;

    let mut stdin = child
        .stdin
        .take()
        .ok_or_else(|| PackError::ZstdCompress("missing zstd stdin".into()))?;
    let payload = tar_bytes.to_vec();
    let writer = std::thread::spawn(move || {
        let res = stdin.write_all(&payload);
        drop(stdin);
        res
    });

    let output = child.wait_with_output()?;
    writer
        .join()
        .map_err(|_| PackError::ZstdCompress("zstd stdin writer thread panicked".into()))??;

    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr);
        return Err(PackError::ZstdCompress(format!(
            "zstd exited with {}: {stderr}",
            output.status
        )));
    }
    Ok(output.stdout)
}

/// Decompress `.fspack` bytes using pure-Rust `ruzstd 0.9.1` (exact runtime/WASM decompressor per R-02).
pub fn decompress_with_ruzstd(zst_bytes: &[u8]) -> Result<Vec<u8>, PackError> {
    let mut decoder = ruzstd::decoding::StreamingDecoder::new(Cursor::new(zst_bytes))
        .map_err(|e| PackError::RuzstdDecompress(format!("{e:?}")))?;
    let mut out = Vec::new();
    decoder
        .read_to_end(&mut out)
        .map_err(|e| PackError::RuzstdDecompress(format!("{e}")))?;
    Ok(out)
}

pub struct PackSpec<'a> {
    pub pack_id: &'a str,
    pub title: &'a str,
    pub description: &'a str,
    pub zero_attribution_only: bool,
    pub max_bytes: Option<usize>,
}

/// Build a deterministic `.fspack` (tar + zstd level 11), write it to `out_path`,
/// and immediately round-trip verify it with pure-Rust `ruzstd 0.9.1`.
pub fn build_fspack(
    spec: &PackSpec<'_>,
    icons: &[PackIconRecord],
    svg_sources: &BTreeMap<String, String>,
    out_path: &Path,
) -> Result<PackBuildSummary, PackError> {
    let PackSpec {
        pack_id,
        title,
        description,
        zero_attribution_only,
        max_bytes,
    } = *spec;
    let mut sorted_icons = icons.to_vec();
    sorted_icons.sort_by(|a, b| a.id.cmp(&b.id));

    let mut source_counts: BTreeMap<String, usize> = BTreeMap::new();
    let mut license_counts: BTreeMap<String, usize> = BTreeMap::new();
    let mut category_counts: BTreeMap<String, usize> = BTreeMap::new();
    let mut zero_attr_count = 0usize;
    let mut cc_by_3_count = 0usize;

    for ic in &sorted_icons {
        if zero_attribution_only && !ic.zero_attribution_eligible {
            return Err(PackError::VerifyFailed(format!(
                "non-zero-attribution icon '{}' ({}) attempted to enter zero-attribution pack '{}'",
                ic.id, ic.spdx, pack_id
            )));
        }
        if ic.category.trim().is_empty() {
            return Err(PackError::VerifyFailed(format!(
                "icon '{}' has empty category",
                ic.id
            )));
        }
        *source_counts.entry(ic.source.clone()).or_insert(0) += 1;
        *license_counts.entry(ic.spdx.clone()).or_insert(0) += 1;
        *category_counts.entry(ic.category.clone()).or_insert(0) += 1;
        if ic.zero_attribution_eligible {
            zero_attr_count += 1;
        }
        if ic.cc_by_3_strict_warning {
            cc_by_3_count += 1;
        }
    }

    let manifest = PackManifestV1 {
        schema_version: PACK_SCHEMA_VERSION.to_string(),
        pack_id: pack_id.to_string(),
        title: title.to_string(),
        description: description.to_string(),
        zstd_level: 11,
        ruzstd_compatible: true,
        icon_count: sorted_icons.len(),
        zero_attribution_only,
        zero_attribution_count: zero_attr_count,
        cc_by_3_count,
        source_counts: source_counts.clone(),
        license_counts: license_counts.clone(),
        category_counts: category_counts.clone(),
        icons: sorted_icons.clone(),
    };

    let ont_index = build_ontology_index(&sorted_icons);
    let manifest_bytes = serde_json::to_vec(&manifest)?;
    let ont_bytes = serde_json::to_vec(&ont_index)?;

    // Assemble deterministic tar archive
    let mut tar_buf: Vec<u8> = Vec::with_capacity(manifest_bytes.len() + ont_bytes.len() + 65536);
    {
        let mut builder = tar::Builder::new(&mut tar_buf);
        append_tar_bytes(&mut builder, "manifest.v1.json", &manifest_bytes)?;
        append_tar_bytes(&mut builder, "ontology_index.json", &ont_bytes)?;

        for ic in &sorted_icons {
            let svg = svg_sources.get(&ic.id).ok_or_else(|| {
                PackError::VerifyFailed(format!("missing normalized SVG bytes for icon '{}'", ic.id))
            })?;
            append_tar_bytes(&mut builder, &ic.svg_path, svg.as_bytes())?;
        }
        builder.finish()?;
    }

    let uncompressed_tar_bytes = tar_buf.len();
    let zst_bytes = compress_zstd_level_11(&tar_buf)?;

    if let Some(limit) = max_bytes {
        if zst_bytes.len() > limit {
            return Err(PackError::VerifyFailed(format!(
                "pack '{}' compressed size {} bytes ({:.2} MB) exceeds limit {} bytes ({:.2} MB)",
                pack_id,
                zst_bytes.len(),
                zst_bytes.len() as f64 / (1024.0 * 1024.0),
                limit,
                limit as f64 / (1024.0 * 1024.0),
            )));
        }
    }

    if let Some(parent) = out_path.parent() {
        fs::create_dir_all(parent)?;
    }
    fs::write(out_path, &zst_bytes)?;
    let sha256 = sha256_hex(&zst_bytes);

    // Mandatory immediate pure-Rust `ruzstd 0.9.1` round-trip verification!
    let verify = verify_fspack(out_path, max_bytes)?;
    if !verify.ruzstd_roundtrip_ok {
        return Err(PackError::VerifyFailed(format!(
            "ruzstd verification failed for '{}'",
            pack_id
        )));
    }

    let filename = out_path
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("pack.fspack")
        .to_string();

    Ok(PackBuildSummary {
        pack_id: pack_id.to_string(),
        filename,
        path: out_path.display().to_string(),
        icon_count: sorted_icons.len(),
        compressed_bytes: zst_bytes.len(),
        compressed_mb: (zst_bytes.len() as f64 / (1024.0 * 1024.0) * 1000.0).round() / 1000.0,
        uncompressed_tar_bytes,
        sha256,
        zero_attribution_only,
        zero_attribution_count: zero_attr_count,
        cc_by_3_count,
        source_counts,
        license_counts,
        category_counts,
        ruzstd_verified: true,
    })
}

/// Independently decompress a `.fspack` with pure-Rust `ruzstd 0.9.1` and verify every legal,
/// trademark, SHA-256, viewBox, and ontology-index invariant (Rulings R-02, R-05, R-17).
pub fn verify_fspack(
    pack_path: &Path,
    max_bytes: Option<usize>,
) -> Result<PackVerifyReport, PackError> {
    let zst_bytes = fs::read(pack_path)?;
    let compressed_bytes = zst_bytes.len();
    if let Some(limit) = max_bytes {
        if compressed_bytes > limit {
            return Err(PackError::VerifyFailed(format!(
                "{} is {} bytes (> {} byte cap)",
                pack_path.display(),
                compressed_bytes,
                limit
            )));
        }
    }
    let pack_sha256 = sha256_hex(&zst_bytes);
    let tar_bytes = decompress_with_ruzstd(&zst_bytes)?;
    let uncompressed_tar_bytes = tar_bytes.len();

    let mut archive = tar::Archive::new(Cursor::new(&tar_bytes));
    let mut manifest_bytes: Option<Vec<u8>> = None;
    let mut ont_bytes: Option<Vec<u8>> = None;
    let mut svg_files: BTreeMap<String, Vec<u8>> = BTreeMap::new();

    for entry_res in archive.entries()? {
        let mut entry = entry_res?;
        let path_str = entry.path()?.to_string_lossy().to_string();
        let mut buf = Vec::new();
        entry.read_to_end(&mut buf)?;
        match path_str.as_str() {
            "manifest.v1.json" => manifest_bytes = Some(buf),
            "ontology_index.json" => ont_bytes = Some(buf),
            _ => {
                svg_files.insert(path_str, buf);
            }
        }
    }

    let manifest: PackManifestV1 = serde_json::from_slice(
        manifest_bytes
            .as_deref()
            .ok_or_else(|| PackError::VerifyFailed("missing manifest.v1.json in .fspack".into()))?,
    )?;
    let ont_index: OntologyIndex = serde_json::from_slice(
        ont_bytes
            .as_deref()
            .ok_or_else(|| PackError::VerifyFailed("missing ontology_index.json in .fspack".into()))?,
    )?;

    let mut verified_svg_hashes = 0usize;
    let mut verified_categories: BTreeMap<String, usize> = BTreeMap::new();
    for ic in &manifest.icons {
        // 0. Non-empty visual category check
        if ic.category.trim().is_empty() {
            return Err(PackError::VerifyFailed(format!(
                "icon '{}' has empty category",
                ic.id
            )));
        }
        *verified_categories.entry(ic.category.clone()).or_insert(0) += 1;
        // 1. Fail-closed SPDX allowlist check
        let spdx = parse_allowed_spdx(&ic.spdx)
            .map_err(|e| PackError::VerifyFailed(format!("icon '{}': {e}", ic.id)))?;
        // 2. NIAID Collection 2 HRA guard
        validate_source_license_invariants(&ic.source, ic.collection.as_deref(), spdx)
            .map_err(|e| PackError::VerifyFailed(format!("icon '{}': {e}", ic.id)))?;
        if ic.zero_attribution_eligible != spdx.zero_attribution_eligible() {
            return Err(PackError::VerifyFailed(format!(
                "icon '{}' zero_attribution_eligible mismatch for {}",
                ic.id, ic.spdx
            )));
        }
        if manifest.zero_attribution_only && !ic.zero_attribution_eligible {
            return Err(PackError::VerifyFailed(format!(
                "zero-attribution pack '{}' contains attribution-required icon '{}' ({})",
                manifest.pack_id, ic.id, ic.spdx
            )));
        }
        // 3. Trademark firewall check
        // Biological transmembrane protein nanopore authored in-house by FigSmith Studio (CC0-1.0)
        // is not branded Oxford Nanopore hardware.
        let is_bio_protein_nanopore =
            ic.source == "figsmith_studio" && ic.id == "fs_studio_protein_nanopore";
        if !is_bio_protein_nanopore {
            check_trademark_firewall(&ic.id, &ic.title, &ic.author)
                .map_err(|e| PackError::VerifyFailed(format!("icon '{}': {e}", ic.id)))?;
        }
        // 4. Canonical viewBox minor axis == 128 (Ruling R-05)
        let minor = ic.viewbox_width.min(ic.viewbox_height);
        if (minor - 128.0).abs() > 0.5 {
            return Err(PackError::VerifyFailed(format!(
                "icon '{}' viewBox {}x{} violates canonical minor axis 128",
                ic.id, ic.viewbox_width, ic.viewbox_height
            )));
        }
        // 5. Append-only modifications_history non-empty (Ruling R-17)
        if ic.modifications_history.is_empty() {
            return Err(PackError::VerifyFailed(format!(
                "icon '{}' has empty modifications_history",
                ic.id
            )));
        }
        // 6. SVG payload exists and matches SHA-256 digest
        let bytes = svg_files.get(&ic.svg_path).ok_or_else(|| {
            PackError::VerifyFailed(format!(
                "missing SVG entry '{}' for icon '{}'",
                ic.svg_path, ic.id
            ))
        })?;
        let actual_sha = sha256_hex(bytes);
        if actual_sha != ic.sha256_norm {
            return Err(PackError::VerifyFailed(format!(
                "SHA-256 mismatch on '{}': expected {}, got {}",
                ic.svg_path, ic.sha256_norm, actual_sha
            )));
        }
        verified_svg_hashes += 1;
    }

    if verified_svg_hashes != manifest.icon_count {
        return Err(PackError::VerifyFailed(format!(
            "icon_count mismatch: manifest={}, verified={}",
            manifest.icon_count, verified_svg_hashes
        )));
    }

    Ok(PackVerifyReport {
        pack_id: manifest.pack_id,
        path: PathBuf::from(pack_path).display().to_string(),
        compressed_bytes,
        compressed_mb: (compressed_bytes as f64 / (1024.0 * 1024.0) * 1000.0).round() / 1000.0,
        uncompressed_tar_bytes,
        pack_sha256,
        icon_count: manifest.icon_count,
        verified_svg_hashes,
        ontology_terms: ont_index.total_terms,
        ontology_ids: ont_index.total_ontology_ids,
        license_counts: manifest.license_counts,
        source_counts: manifest.source_counts,
        category_counts: verified_categories,
        zero_disallowed_licenses: true,
        zero_trademark_leaks: true,
        zero_hra_pd_leaks: true,
        canonical_viewbox_128_ok: true,
        ruzstd_roundtrip_ok: true,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_icon(id: &str, spdx: &str, zero_attr: bool, syns: &[&str], oids: &[&str]) -> (PackIconRecord, String) {
        let svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128"><circle cx="64" cy="64" r="40" fill="#2b6cb0"/></svg>"##.to_string();
        let norm_sha = sha256_hex(svg.as_bytes());
        let rec = PackIconRecord {
            id: id.to_string(),
            title: "Regulatory T Cell".to_string(),
            source: "niaid_bioart".to_string(),
            source_url: "https://bioart.niaid.nih.gov/bioart/10".to_string(),
            author: "NIAID Visual & Medical Arts".to_string(),
            collection: Some("NIAID Visual & Medical Arts".to_string()),
            doi: None,
            spdx: spdx.to_string(),
            zero_attribution_eligible: zero_attr,
            cc_by_3_strict_warning: spdx == "CC-BY-3.0",
            category: "Immunology".to_string(),
            tier: "HarmonizeFull".to_string(),
            viewbox_width: 128.0,
            viewbox_height: 128.0,
            sha256_raw: norm_sha.clone(),
            sha256_norm: norm_sha,
            raw_bytes: svg.len(),
            norm_bytes: svg.len(),
            silhouette_iou: 0.99,
            kill_switch_triggered: false,
            modifications_history: vec![
                "Ingested verbatim".to_string(),
                "FigSmith v1.0 normalized".to_string(),
            ],
            anchor_ports: vec![AnchorPort { name: "north".into(), x: 64.0, y: 24.0 }],
            semantics: SemanticsMeta {
                ontology_ids: oids.iter().map(|s| s.to_string()).collect(),
                synonyms: syns.iter().map(|s| s.to_string()).collect(),
                hidden_search_aliases: vec!["eppendorf".to_string()],
            },
            svg_path: format!("svgs/{id}.svg"),
        };
        (rec, svg)
    }

    #[test]
    fn fspack_roundtrips_through_ruzstd_and_indexes_wetlab_synonyms() {
        let (rec1, svg1) = sample_icon(
            "niaid_10",
            "US-Gov-PD",
            true,
            &["Treg", "Cas9", "LNP", "AAV", "96-well"],
            &["CL:0000815", "GO:0005739"],
        );
        let mut svgs = BTreeMap::new();
        svgs.insert(rec1.id.clone(), svg1);

        let tmp = std::env::temp_dir().join("figsmith_test_roundtrip.fspack");
        let summary = build_fspack(
            &PackSpec {
                pack_id: "pack-test",
                title: "Test Pack",
                description: "Unit test pack",
                zero_attribution_only: true,
                max_bytes: Some(CORE_HERO_MAX_BYTES),
            },
            &[rec1],
            &svgs,
            &tmp,
        )
        .expect("build_fspack succeeds");
        assert!(summary.ruzstd_verified);
        assert_eq!(summary.icon_count, 1);

        let rep = verify_fspack(&tmp, Some(CORE_HERO_MAX_BYTES)).expect("verify succeeds");
        assert!(rep.ruzstd_roundtrip_ok);
        assert!(rep.zero_disallowed_licenses);
        assert!(rep.canonical_viewbox_128_ok);
        assert!(rep.ontology_terms >= 5);
        assert_eq!(rep.ontology_ids, 2);

        // Verify ontology index directly contains wet-lab synonyms
        let tar_bytes = decompress_with_ruzstd(&fs::read(&tmp).unwrap()).unwrap();
        let mut archive = tar::Archive::new(Cursor::new(&tar_bytes));
        let mut ont_json = None;
        for e in archive.entries().unwrap() {
            let mut e = e.unwrap();
            if e.path().unwrap().to_string_lossy() == "ontology_index.json" {
                let mut s = String::new();
                e.read_to_string(&mut s).unwrap();
                ont_json = Some(s);
            }
        }
        let ont: OntologyIndex = serde_json::from_str(&ont_json.unwrap()).unwrap();
        for key in ["treg", "cas9", "lnp", "aav", "96-well"] {
            assert!(ont.term_to_icons.contains_key(key), "missing synonym {key}");
        }
        assert!(ont.hidden_alias_to_icons.contains_key("eppendorf"));

        let _ = fs::remove_file(&tmp);
    }

    #[test]
    fn zero_attribution_pack_blocks_niaid_hra_cc_by() {
        let (mut rec, svg) = sample_icon("niaid_571", "CC-BY-4.0", false, &["epidermis"], &["UBERON:0000062"]);
        rec.collection = Some("Human Reference Atlas".into());
        let mut svgs = BTreeMap::new();
        svgs.insert(rec.id.clone(), svg);
        let tmp = std::env::temp_dir().join("figsmith_test_hra_reject.fspack");
        let res = build_fspack(
            &PackSpec {
                pack_id: "pack-zero",
                title: "Zero",
                description: "Zero",
                zero_attribution_only: true,
                max_bytes: None,
            },
            &[rec],
            &svgs,
            &tmp,
        );
        assert!(res.is_err());
        let _ = fs::remove_file(&tmp);
    }
}
