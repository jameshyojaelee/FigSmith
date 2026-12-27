//! Pure-Rust `.fspack` reader (R-02, R-05): SHA-256 verification of the compressed pack,
//! `ruzstd 0.9.1` decompression, a bounded hand-rolled tar reader (ustar / GNU `L` long
//! names / pax `path`), per-icon `sha256_norm` verification, and the offline icon search of
//! §7 (raw ID → exact title → alias/ontology → title prefix → trigram Jaccard) with
//! wet-lab synonym expansion, hidden brand→generic aliases and Zero-Attribution filtering.

use std::collections::{BTreeMap, BTreeSet};
use std::io::{Cursor, Read};

use serde::{Deserialize, Serialize};

use crate::error::CoreError;
use crate::schema::{is_valid_id, HashHex, Id, License, NormalizationTier};
use crate::{sha256_hex, ZSTD_FRAME_MAGIC};

/// Default bound on decompressed tar bytes.
pub const DEFAULT_MAX_TAR_BYTES: u64 = 512 * 1024 * 1024;
/// Bound on tar members.
pub const MAX_TAR_ENTRIES: usize = 200_000;
pub const MANIFEST_ENTRY: &str = "manifest.v1.json";
pub const ONTOLOGY_ENTRY: &str = "ontology_index.json";

fn pe(msg: &str) -> CoreError {
    CoreError::InvalidPack(msg.to_owned())
}

/// Decompress a zstd frame with `ruzstd`, bounding output.
pub fn decompress_zstd(bytes: &[u8], max_out: u64) -> Result<Vec<u8>, CoreError> {
    if !bytes.starts_with(&ZSTD_FRAME_MAGIC) {
        return Err(pe("missing zstd frame magic"));
    }
    let dec = ruzstd::decoding::StreamingDecoder::new(Cursor::new(bytes))
        .map_err(|e| pe(&format!("zstd header: {e:?}")))?;
    let mut out = Vec::new();
    dec.take(max_out + 1)
        .read_to_end(&mut out)
        .map_err(|e| pe(&format!("zstd decode: {e}")))?;
    if out.len() as u64 > max_out {
        return Err(pe("decompressed pack exceeds limit"));
    }
    Ok(out)
}

fn octal(field: &[u8]) -> Result<u64, CoreError> {
    if field.first().is_some_and(|b| b & 0x80 != 0) {
        // GNU base-256.
        let mut v: u64 = (field[0] & 0x7F) as u64;
        for b in &field[1..] {
            v = v.checked_mul(256).ok_or_else(|| pe("tar size overflow"))? + *b as u64;
        }
        return Ok(v);
    }
    let s: String = field
        .iter()
        .take_while(|b| **b != 0)
        .map(|b| *b as char)
        .collect();
    let s = s.trim();
    if s.is_empty() {
        return Ok(0);
    }
    u64::from_str_radix(s, 8).map_err(|_| pe("bad tar octal field"))
}

fn cstr(field: &[u8]) -> String {
    let end = field.iter().position(|b| *b == 0).unwrap_or(field.len());
    String::from_utf8_lossy(&field[..end]).into_owned()
}

fn safe_member_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 1024
        && !name.starts_with('/')
        && !name.contains('\\')
        && !name.contains('\0')
        && name
            .split('/')
            .all(|c| !c.is_empty() && c != "." && c != "..")
}

/// Parse a tar archive into regular-file members. Links and device entries are rejected.
pub fn parse_tar(bytes: &[u8]) -> Result<BTreeMap<String, Vec<u8>>, CoreError> {
    let mut out = BTreeMap::new();
    let mut off = 0usize;
    let mut long_name: Option<String> = None;
    while off + 512 <= bytes.len() {
        let h = &bytes[off..off + 512];
        if h.iter().all(|b| *b == 0) {
            break;
        }
        let stored = octal(&h[148..156])?;
        let sum: u64 = h
            .iter()
            .enumerate()
            .map(|(i, b)| {
                if (148..156).contains(&i) {
                    32
                } else {
                    *b as u64
                }
            })
            .sum();
        if sum != stored {
            return Err(pe("tar header checksum mismatch"));
        }
        let size = octal(&h[124..136])? as usize;
        let typeflag = h[156];
        let data_start = off + 512;
        let data_end = data_start
            .checked_add(size)
            .ok_or_else(|| pe("tar size overflow"))?;
        if data_end > bytes.len() {
            return Err(pe("truncated tar member"));
        }
        let data = &bytes[data_start..data_end];
        let is_ustar = &h[257..263] == b"ustar\0";
        let mut name = cstr(&h[0..100]);
        if is_ustar {
            let prefix = cstr(&h[345..500]);
            if !prefix.is_empty() {
                name = format!("{prefix}/{name}");
            }
        }
        match typeflag {
            b'L' => long_name = Some(cstr(data)),
            b'x' => {
                // pax extended header: look for `path=`.
                let text = String::from_utf8_lossy(data);
                for rec in text.split('\n') {
                    if let Some(idx) = rec.find(" path=") {
                        long_name = Some(rec[idx + 6..].to_owned());
                    }
                }
            }
            b'g' | b'5' => {}
            b'0' | 0 => {
                let n = long_name.take().unwrap_or(name);
                if !safe_member_name(&n) {
                    return Err(pe("unsafe tar member name"));
                }
                if out.insert(n, data.to_vec()).is_some() {
                    return Err(pe("duplicate tar member"));
                }
                if out.len() > MAX_TAR_ENTRIES {
                    return Err(pe("too many tar members"));
                }
            }
            _ => return Err(pe("unsupported tar member type")),
        }
        off = data_start + size.div_ceil(512) * 512;
    }
    Ok(out)
}

/// Ontology + synonym semantics attached to each icon (tolerant reader).
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct PackSemantics {
    #[serde(default)]
    pub ontology_ids: Vec<String>,
    #[serde(default)]
    pub synonyms: Vec<String>,
    #[serde(default)]
    pub hidden_search_aliases: Vec<String>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PackPort {
    pub name: String,
    pub x: f64,
    pub y: f64,
}

/// Icon row mirrored from `figsmith-ingest` `PackIconRecord` (unknown fields ignored).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PackIcon {
    pub id: String,
    pub title: String,
    #[serde(default)]
    pub source: String,
    #[serde(default)]
    pub source_url: String,
    #[serde(default)]
    pub author: String,
    pub spdx: String,
    /// Untrusted manifest claim; eligibility is always recomputed from `spdx`.
    #[serde(default)]
    pub zero_attribution_eligible: bool,
    #[serde(default)]
    pub category: String,
    #[serde(default)]
    pub tier: String,
    pub viewbox_width: f64,
    pub viewbox_height: f64,
    #[serde(default)]
    pub sha256_raw: String,
    pub sha256_norm: String,
    #[serde(default)]
    pub modifications_history: Vec<String>,
    #[serde(default)]
    pub anchor_ports: Vec<PackPort>,
    #[serde(default)]
    pub semantics: PackSemantics,
    pub svg_path: String,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PackManifest {
    pub schema_version: String,
    pub pack_id: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub icon_count: usize,
    pub icons: Vec<PackIcon>,
}

#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
pub struct OntologyIndexFile {
    #[serde(default)]
    pub term_to_icons: BTreeMap<String, Vec<String>>,
    #[serde(default)]
    pub ontology_to_icons: BTreeMap<String, Vec<String>>,
    #[serde(default)]
    pub hidden_alias_to_icons: BTreeMap<String, Vec<String>>,
}

/// `Hit` (§7 outputs).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Hit {
    pub icon_id: Id,
    pub title: String,
    pub spdx: License,
    pub view_box: [f64; 2],
    pub ports: Vec<Id>,
    pub tier: NormalizationTier,
}

/// One verified, catalog-eligible icon.
#[derive(Debug, Clone, PartialEq)]
pub struct CatalogIcon {
    pub record: PackIcon,
    pub id: Id,
    pub license: License,
    pub tier: NormalizationTier,
    pub svg: Vec<u8>,
    norm_title: String,
}

impl CatalogIcon {
    /// Zero-attribution eligibility recomputed from the first three licenses only (§4).
    pub fn zero_attribution(&self) -> bool {
        self.license.zero_attribution()
    }
    pub fn hit(&self) -> Hit {
        let mut ports: Vec<Id> = self
            .record
            .anchor_ports
            .iter()
            .filter_map(|p| Id::new(p.name.clone()).ok())
            .collect();
        ports.sort();
        ports.dedup();
        Hit {
            icon_id: self.id.clone(),
            title: self.record.title.clone(),
            spdx: self.license,
            view_box: [self.record.viewbox_width, self.record.viewbox_height],
            ports,
            tier: self.tier,
        }
    }
}

fn parse_tier(s: &str) -> NormalizationTier {
    NormalizationTier::parse(s).unwrap_or(match s {
        "T1:FULL" => NormalizationTier::HarmonizeFull,
        "T2:SHAD" => NormalizationTier::HarmonizePreserveShading,
        "T3:COMP" => NormalizationTier::CompositeMultiSlot,
        _ => NormalizationTier::PreserveVerbatimSanitized,
    })
}

/// Rejection reasons recorded while loading (icons are skipped, never trusted).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Rejected {
    pub icon_id: String,
    pub reason: &'static str,
}

/// A loaded, verified icon pack.
#[derive(Debug, Clone)]
pub struct FsPack {
    pub pack_id: String,
    pub sha256: String,
    pub icons: BTreeMap<Id, CatalogIcon>,
    pub rejected: Vec<Rejected>,
    /// Normalized alias/term/ontology/hidden-alias key → icon IDs.
    alias_index: BTreeMap<String, BTreeSet<Id>>,
}

/// Lowercase ASCII, map every non-alphanumeric scalar to a space, collapse, trim (§7).
/// (NFC is the identity for the ASCII-dominant catalog; no Unicode tables are bundled.)
pub fn normalize_query(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    let mut space = false;
    for ch in s.chars() {
        let c = ch.to_ascii_lowercase();
        if c.is_alphanumeric() {
            if space && !out.is_empty() {
                out.push(' ');
            }
            space = false;
            out.push(c);
        } else {
            space = true;
        }
    }
    out
}

/// Built-in wet-lab / ontology synonym expansion (query → canonical search terms).
pub const SYNONYMS: &[(&str, &[&str])] = &[
    ("treg", &["regulatory t cell", "t cell", "cl 0000815"]),
    ("tregs", &["regulatory t cell", "t cell"]),
    ("m1", &["macrophage", "m1 macrophage"]),
    ("m2", &["macrophage", "m2 macrophage"]),
    ("m1 m2", &["macrophage"]),
    ("cas9", &["crispr", "cas9", "nuclease"]),
    ("crispr", &["cas9", "crispr"]),
    ("lnp", &["lipid nanoparticle", "nanoparticle", "liposome"]),
    ("aav", &["adeno associated virus", "virus", "viral vector"]),
    ("96 well", &["microplate", "96 well plate", "well plate"]),
    ("384 well", &["microplate", "well plate"]),
    ("well plate", &["microplate"]),
    ("mab", &["antibody", "monoclonal antibody"]),
    ("igg", &["antibody"]),
    ("nk", &["natural killer cell"]),
    ("dc", &["dendritic cell"]),
    ("rbc", &["red blood cell", "erythrocyte"]),
    ("ecoli", &["bacterium", "escherichia coli"]),
    ("e coli", &["bacterium", "escherichia coli"]),
    // Hidden brand → generic aliases (never shown as titles; R-17 trademark scrub).
    ("eppendorf", &["microcentrifuge tube", "tube"]),
    ("falcon", &["conical tube", "tube"]),
    ("nanodrop", &["spectrophotometer"]),
    ("facs", &["flow cytometer"]),
    ("cytoflex", &["flow cytometer"]),
    ("illumina", &["sequencer"]),
    ("miseq", &["sequencer"]),
    ("nanopore", &["sequencer"]),
    ("pipetman", &["pipette"]),
    ("gilson", &["pipette"]),
];

/// Expand a normalized query into normalized alias keys (incl. hidden brand aliases).
pub fn expand_query(norm: &str) -> Vec<String> {
    let mut out: BTreeSet<String> = BTreeSet::new();
    out.insert(norm.to_owned());
    let tokens: Vec<&str> = norm.split(' ').collect();
    for (k, targets) in SYNONYMS {
        let hit = norm == *k
            || (!k.contains(' ') && tokens.contains(k))
            || (k.contains(' ') && norm.contains(k));
        if hit {
            for t in *targets {
                out.insert(normalize_query(t));
            }
        }
    }
    for t in figsmith_svg::license::TrademarkDenylist::default_table().resolve_hidden_synonyms(norm)
    {
        out.insert(normalize_query(&t));
    }
    out.into_iter().filter(|s| !s.is_empty()).collect()
}

fn trigrams(s: &str) -> BTreeSet<Vec<char>> {
    let chars: Vec<char> = s.chars().collect();
    chars.windows(3).map(|w| w.to_vec()).collect()
}

/// Jaccard similarity of contiguous three-scalar substrings (empty union → 0).
pub fn trigram_jaccard(a: &str, b: &str) -> f64 {
    let (ta, tb) = (trigrams(a), trigrams(b));
    let union = ta.union(&tb).count();
    if union == 0 {
        return 0.0;
    }
    ta.intersection(&tb).count() as f64 / union as f64
}

impl FsPack {
    /// Verify and load a `.fspack`. `expected_sha256` (from the signed index) is checked
    /// over the exact compressed bytes before decompression.
    pub fn load(
        bytes: &[u8],
        expected_sha256: Option<&str>,
        max_tar: u64,
    ) -> Result<FsPack, CoreError> {
        let sha = sha256_hex(bytes);
        if let Some(exp) = expected_sha256 {
            if exp != sha {
                return Err(pe("pack SHA-256 mismatch"));
            }
        }
        let tar = decompress_zstd(bytes, max_tar)?;
        let mut members = parse_tar(&tar)?;
        drop(tar);
        let manifest_bytes = members
            .remove(MANIFEST_ENTRY)
            .ok_or_else(|| pe("missing manifest"))?;
        let manifest: PackManifest = serde_json::from_slice(&manifest_bytes)?;
        let ontology: OntologyIndexFile = match members.remove(ONTOLOGY_ENTRY) {
            Some(b) => serde_json::from_slice(&b)?,
            None => OntologyIndexFile::default(),
        };
        let mut pack = FsPack {
            pack_id: manifest.pack_id.clone(),
            sha256: sha,
            icons: BTreeMap::new(),
            rejected: Vec::new(),
            alias_index: BTreeMap::new(),
        };
        for rec in manifest.icons {
            let reject = |reason| Rejected {
                icon_id: rec.id.clone(),
                reason,
            };
            let Ok(id) = Id::new(rec.id.clone()) else {
                pack.rejected.push(reject("invalid id"));
                continue;
            };
            let Some(license) = License::parse(&rec.spdx) else {
                pack.rejected.push(reject("license not in V1 allowlist"));
                continue;
            };
            let Some(svg) = members.remove(&rec.svg_path) else {
                pack.rejected.push(reject("missing svg"));
                continue;
            };
            if HashHex::new(rec.sha256_norm.clone()).is_err() || sha256_hex(&svg) != rec.sha256_norm
            {
                pack.rejected.push(reject("sha256_norm mismatch"));
                continue;
            }
            if !(rec.viewbox_width > 0.0 && rec.viewbox_height > 0.0) {
                pack.rejected.push(reject("invalid viewBox"));
                continue;
            }
            if pack.icons.contains_key(&id) {
                pack.rejected.push(reject("duplicate id"));
                continue;
            }
            let tier = parse_tier(&rec.tier);
            let norm_title = normalize_query(&rec.title);
            pack.icons.insert(
                id.clone(),
                CatalogIcon {
                    record: rec,
                    id,
                    license,
                    tier,
                    svg,
                    norm_title,
                },
            );
        }
        // Alias index: per-icon synonyms/ontology IDs/hidden aliases + pack ontology index.
        let mut add = |k: &str, id: &Id| {
            let nk = normalize_query(k);
            if !nk.is_empty() {
                pack.alias_index.entry(nk).or_default().insert(id.clone());
            }
        };
        for (id, ic) in &pack.icons {
            let s = &ic.record.semantics;
            for k in s
                .synonyms
                .iter()
                .chain(&s.ontology_ids)
                .chain(&s.hidden_search_aliases)
            {
                add(k, id);
            }
            if !ic.record.category.is_empty() {
                add(&ic.record.category, id);
            }
        }
        for map in [
            &ontology.term_to_icons,
            &ontology.ontology_to_icons,
            &ontology.hidden_alias_to_icons,
        ] {
            for (k, ids) in map {
                for raw in ids {
                    if let Ok(id) = Id::new(raw.clone()) {
                        if pack.icons.contains_key(&id) {
                            add(k, &id);
                        }
                    }
                }
            }
        }
        Ok(pack)
    }

    /// §7 search: exact ID, exact normalized title, alias/ontology, title prefix, then
    /// descending trigram Jaccard. Ties by ID; `zero_only` keeps CC0/PDM/US-Gov-PD; limit last.
    pub fn search(&self, query: &str, zero_only: bool, limit: usize) -> Vec<Hit> {
        let norm = normalize_query(query);
        let eligible = |ic: &CatalogIcon| !zero_only || ic.zero_attribution();
        // (stage, -score, id)
        let mut ranked: BTreeMap<Id, (u8, f64)> = BTreeMap::new();
        let mut offer = |id: &Id, stage: u8, score: f64| {
            let e = ranked.entry(id.clone()).or_insert((stage, score));
            if stage < e.0 || (stage == e.0 && score > e.1) {
                *e = (stage, score);
            }
        };
        if let Ok(raw) = Id::new(query.to_owned()) {
            if let Some(ic) = self.icons.get(&raw) {
                if eligible(ic) {
                    offer(&raw, 0, 1.0);
                }
            }
        }
        if !norm.is_empty() {
            let keys = expand_query(&norm);
            for (id, ic) in &self.icons {
                if !eligible(ic) {
                    continue;
                }
                if ic.norm_title == norm {
                    offer(id, 1, 1.0);
                } else if keys.contains(&ic.norm_title) {
                    offer(id, 2, 1.0);
                }
            }
            for k in &keys {
                if let Some(ids) = self.alias_index.get(k) {
                    for id in ids {
                        if self.icons.get(id).is_some_and(eligible) {
                            offer(id, 2, 1.0);
                        }
                    }
                }
            }
            for (id, ic) in &self.icons {
                if !eligible(ic) {
                    continue;
                }
                if ic.norm_title.starts_with(&norm) {
                    offer(id, 3, 1.0);
                }
                let j = keys
                    .iter()
                    .map(|k| trigram_jaccard(k, &ic.norm_title))
                    .fold(0.0, f64::max);
                if j > 0.0 {
                    offer(id, 4, j);
                }
            }
        }
        let mut v: Vec<(Id, (u8, f64))> = ranked.into_iter().collect();
        v.sort_by(|a, b| {
            a.1 .0
                .cmp(&b.1 .0)
                .then_with(|| b.1 .1.total_cmp(&a.1 .1))
                .then_with(|| a.0.as_str().as_bytes().cmp(b.0.as_str().as_bytes()))
        });
        v.into_iter()
            .take(limit)
            .map(|(id, _)| self.icons[&id].hit())
            .collect()
    }

    /// Icons a Zero-Attribution session may place.
    pub fn zero_attribution_ids(&self) -> Vec<Id> {
        self.icons
            .values()
            .filter(|i| i.zero_attribution())
            .map(|i| i.id.clone())
            .collect()
    }

    pub fn get(&self, id: &str) -> Option<&CatalogIcon> {
        self.icons.get(id)
    }
}

/// True if `s` is usable as a catalog ID.
pub fn is_catalog_id(s: &str) -> bool {
    is_valid_id(s)
}
