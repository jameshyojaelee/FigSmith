//! Installed verified icon catalog: `.fspack` discovery, SHA-256 verification against the
//! signed `packs-index.json`, pure-Rust `ruzstd` decode (core `FsPack::load`), merged search
//! and the §4 credit-ledger projection for placements.

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};

use figsmith_core::pack::{CatalogIcon, FsPack, Hit, DEFAULT_MAX_TAR_BYTES};
use figsmith_core::schema::{Credit, CreditPort, HashHex, Id, License};
use serde::Serialize;

/// A merged, verified catalog over one or more packs (first pack wins on duplicate IDs).
#[derive(Debug, Default)]
pub struct Catalog {
    pub packs: Vec<FsPack>,
    /// Per-pack verification provenance.
    pub loaded: Vec<LoadedPack>,
    pub errors: Vec<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LoadedPack {
    pub pack_id: String,
    pub sha256: String,
    pub icons: usize,
    pub rejected: usize,
    /// True when the digest matched a `packs-index.json` entry.
    pub index_verified: bool,
}

/// Map of filename → sha256 from a sibling `packs-index.json`, when present.
fn index_digests(dir: &Path) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    let Ok(bytes) = fs::read(dir.join("packs-index.json")) else {
        return out;
    };
    let Ok(v) = serde_json::from_slice::<serde_json::Value>(&bytes) else {
        return out;
    };
    for p in v["packs"].as_array().into_iter().flatten() {
        if let (Some(f), Some(s)) = (p["filename"].as_str(), p["sha256"].as_str()) {
            out.insert(f.to_owned(), s.to_owned());
        }
    }
    out
}

/// Default pack directories, in priority order: `$FIGSMITH_PACK_DIR`, `~/.figsmith/packs`,
/// `<exe>/../share/figsmith/packs`, then `./corpus/packs` (repository checkout).
pub fn default_pack_dirs() -> Vec<PathBuf> {
    let mut v = Vec::new();
    if let Some(d) = std::env::var_os("FIGSMITH_PACK_DIR") {
        v.push(PathBuf::from(d));
    }
    if let Some(h) = home_dir() {
        v.push(h.join(".figsmith").join("packs"));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(bin) = exe.parent() {
            v.push(bin.join("../share/figsmith/packs"));
        }
    }
    v.push(PathBuf::from("corpus/packs"));
    v
}

pub fn home_dir() -> Option<PathBuf> {
    std::env::var_os("HOME")
        .or_else(|| std::env::var_os("USERPROFILE"))
        .map(PathBuf::from)
}

impl Catalog {
    /// Load one verified `.fspack` directly from in-memory bytes (e.g., Desktop embedded assets).
    pub fn load_bytes(&mut self, name: &str, bytes: &[u8], expected_sha256: Option<&str>) {
        match FsPack::load(bytes, expected_sha256, DEFAULT_MAX_TAR_BYTES) {
            Ok(p) => {
                if self.packs.iter().any(|q| q.sha256 == p.sha256) {
                    return;
                }
                self.loaded.push(LoadedPack {
                    pack_id: p.pack_id.clone(),
                    sha256: p.sha256.clone(),
                    icons: p.icons.len(),
                    rejected: p.rejected.len(),
                    index_verified: expected_sha256.is_some(),
                });
                self.packs.push(p);
            }
            Err(e) => self.errors.push(format!("{name}: {e}")),
        }
    }

    /// Load one explicit pack file (verified against a sibling index when one lists it).
    pub fn load_file(&mut self, path: &Path) {
        let digests = path.parent().map(index_digests).unwrap_or_default();
        let name = path
            .file_name()
            .map(|s| s.to_string_lossy().into_owned())
            .unwrap_or_default();
        let expected = digests.get(&name).cloned();
        let bytes = match fs::read(path) {
            Ok(b) => b,
            Err(e) => {
                self.errors.push(format!("{name}: {e}"));
                return;
            }
        };
        self.load_bytes(&name, &bytes, expected.as_deref());
    }

    /// Load every `*.fspack` in `dir` (sorted by name).
    pub fn load_dir(&mut self, dir: &Path) {
        let Ok(rd) = fs::read_dir(dir) else { return };
        let mut files: Vec<PathBuf> = rd
            .filter_map(|e| e.ok().map(|e| e.path()))
            .filter(|p| p.extension().is_some_and(|x| x == "fspack"))
            .collect();
        files.sort();
        for f in files {
            self.load_file(&f);
        }
    }

    /// Load from explicit paths (files or directories), or from the default directories.
    pub fn discover(paths: &[PathBuf]) -> Catalog {
        let mut c = Catalog::default();
        if paths.is_empty() {
            for d in default_pack_dirs() {
                if d.is_dir() {
                    c.load_dir(&d);
                    if !c.packs.is_empty() {
                        break;
                    }
                }
            }
        } else {
            for p in paths {
                if p.is_dir() {
                    c.load_dir(p);
                } else {
                    c.load_file(p);
                }
            }
        }
        c
    }

    pub fn is_empty(&self) -> bool {
        self.packs.is_empty()
    }

    pub fn icon_count(&self) -> usize {
        self.packs.iter().map(|p| p.icons.len()).sum()
    }

    pub fn get(&self, id: &str) -> Option<&CatalogIcon> {
        self.packs.iter().find_map(|p| p.get(id))
    }

    /// §7 `search_icons` across packs: calls each pack's scored search and merges globally by
    /// `(stage ASC, score DESC, icon_id ASC)` so weak Stage 4 fuzzy hits from an alphabetically
    /// earlier pack never outrank exact Stage 0/1/2/3 hits from another pack (`C3-FATAL-4`).
    pub fn search(&self, query: &str, zero_only: bool, limit: usize) -> Vec<Hit> {
        if limit == 0 || self.packs.is_empty() {
            return Vec::new();
        }
        if self.packs.len() == 1 {
            return self.packs[0].search(query, zero_only, limit);
        }
        let mut merged: Vec<(u8, f64, usize, Hit)> = Vec::new();
        for (pack_idx, pack) in self.packs.iter().enumerate() {
            for (stage, score, hit) in pack.search_scored(query, zero_only, limit) {
                merged.push((stage, score, pack_idx, hit));
            }
        }
        merged.sort_by(|a, b| {
            a.0.cmp(&b.0)
                .then_with(|| b.1.total_cmp(&a.1))
                .then_with(|| a.3.icon_id.cmp(&b.3.icon_id))
                .then_with(|| a.2.cmp(&b.2))
        });
        let mut seen = std::collections::BTreeSet::new();
        let mut out = Vec::with_capacity(limit.min(merged.len()));
        for (_, _, _, hit) in merged {
            if seen.insert(hit.icon_id.clone()) {
                out.push(hit);
                if out.len() >= limit {
                    break;
                }
            }
        }
        out
    }
}

fn hash_or(primary: &str, fallback: &str) -> HashHex {
    HashHex::new(primary.to_owned())
        .or_else(|_| HashHex::new(fallback.to_owned()))
        .expect("pack loader verified sha256_norm")
}

/// License notice text; BY licenses carry the required license URL (FIG-010).
pub fn license_notice(lic: License, author: &str) -> String {
    match lic {
        License::CcBy4 => format!(
            "\u{a9} {author}. Licensed CC BY 4.0 https://creativecommons.org/licenses/by/4.0/"
        ),
        License::CcBy3 => format!(
            "\u{a9} {author}. Licensed CC BY 3.0 https://creativecommons.org/licenses/by/3.0/"
        ),
        License::Mit => format!("\u{a9} {author}. MIT License https://opensource.org/license/mit"),
        License::Bsd2 => {
            format!("\u{a9} {author}. BSD-2-Clause https://opensource.org/license/bsd-2-clause")
        }
        License::Bsd3 => {
            format!("\u{a9} {author}. BSD-3-Clause https://opensource.org/license/bsd-3-clause")
        }
        License::Cc0 => "CC0 1.0 public domain dedication".to_owned(),
        License::Pdm => "Public Domain Mark 1.0".to_owned(),
        License::UsGovPd => "U.S. Government work, public domain".to_owned(),
    }
}

/// §4 credit-ledger record for a verified catalog icon. Eligibility is recomputed from the
/// license (never trusted from the manifest); tags are sorted and unique.
pub fn credit_for(icon: &CatalogIcon) -> Credit {
    let r = &icon.record;
    let mut tags: Vec<String> = r
        .semantics
        .synonyms
        .iter()
        .chain(std::iter::once(&r.category))
        .filter(|t| !t.trim().is_empty())
        .cloned()
        .collect();
    tags.sort();
    tags.dedup();
    let mut seen = std::collections::BTreeSet::new();
    let ports: Vec<CreditPort> = r
        .anchor_ports
        .iter()
        .filter_map(|p| {
            let name = Id::new(p.name.clone()).ok()?;
            seen.insert(name.clone()).then_some(CreditPort {
                name,
                x: p.x,
                y: p.y,
            })
        })
        .collect();
    let mut history: Vec<String> = r
        .modifications_history
        .iter()
        .filter(|h| !h.trim().is_empty())
        .cloned()
        .collect();
    if history.is_empty() {
        history.push("Placed unmodified from the verified FigSmith catalog".to_owned());
    }
    Credit {
        id: icon.id.clone(),
        title: r.title.clone(),
        source: r.source.clone(),
        source_url: r.source_url.clone(),
        author: r.author.clone(),
        spdx: icon.license,
        zero_attribution_eligible: icon.license.zero_attribution(),
        normalization_tier: icon.tier,
        sha256_raw: hash_or(&r.sha256_raw, &r.sha256_norm),
        sha256_norm: hash_or(&r.sha256_norm, &r.sha256_norm),
        sha256_verbatim: hash_or(&r.sha256_norm, &r.sha256_norm),
        modifications_history: history,
        tags,
        view_box: [r.viewbox_width, r.viewbox_height],
        ports,
        notice: license_notice(icon.license, &r.author),
    }
}

/// True when the icon exposes a port with this name.
pub fn has_port(icon: &CatalogIcon, port: &str) -> bool {
    icon.record.anchor_ports.iter().any(|p| p.name == port)
}
