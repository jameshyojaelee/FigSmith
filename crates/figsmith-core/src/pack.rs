//! Pure-Rust `.fspack` reader (R-02, R-05): SHA-256 verification of the compressed pack,
//! `ruzstd 0.9.1` decompression, a bounded hand-rolled tar reader (ustar / GNU `L` long
//! names / pax `path`), per-icon `sha256_norm` verification, and the indexed offline icon
//! search (raw ID → exact title → title token/prefix → alias/ontology/synonym → trigram
//! Jaccard >= 0.25) with UTF-8 Greek transliteration, biomedical singularization, wet-lab
//! synonym expansion, hidden brand→generic aliases, and Zero-Attribution filtering.

use std::collections::{BTreeMap, BTreeSet, HashMap};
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

/// Alias for [`Hit`] exposed for global multi-pack scored search merging.
pub type PackSearchHit = Hit;

/// Minimum Stage-4 fuzzy trigram Jaccard similarity required to admit a fuzzy fallback hit.
/// Rejects single-trigram noise such as `"rna"` matching `"Fingernail"` (`1/8 = 0.125 < 0.25`).
pub const STAGE4_MIN_JACCARD: f64 = 0.25;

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

/// Compact precomputed search entry aligned with `FsPack::icons` sorted order.
#[derive(Debug, Clone)]
struct SearchEntry {
    id: Id,
    zero_attr: bool,
    norm_title: String,
    sing_title: String,
    sing_tokens: Vec<String>,
    tri_start: u32,
    tri_len: u16,
}

/// A loaded, verified icon pack with an in-memory inverted token/alias/packed-trigram index.
#[derive(Debug, Clone)]
pub struct FsPack {
    pub pack_id: String,
    pub sha256: String,
    pub icons: BTreeMap<Id, CatalogIcon>,
    pub rejected: Vec<Rejected>,
    entries: Vec<SearchEntry>,
    id_to_idx: HashMap<Id, u32>,
    trigram_pool: Vec<u64>,
    title_exact: HashMap<String, Vec<u32>>,
    sing_title_exact: HashMap<String, Vec<u32>>,
    token_index: HashMap<String, Vec<u32>>,
    sorted_tokens: Vec<String>,
    /// Normalized & singularized alias/term/ontology/hidden-alias key → sorted entry indices.
    alias_idx: HashMap<String, Vec<u32>>,
}

fn greek_translit(ch: char) -> Option<&'static str> {
    match ch {
        'α' | 'Α' => Some("alpha"),
        'β' | 'Β' => Some("beta"),
        'γ' | 'Γ' => Some("gamma"),
        'δ' | 'Δ' => Some("delta"),
        'ε' | 'Ε' => Some("epsilon"),
        'ζ' | 'Ζ' => Some("zeta"),
        'η' | 'Η' => Some("eta"),
        'θ' | 'Θ' => Some("theta"),
        'ι' | 'Ι' => Some("iota"),
        'κ' | 'Κ' => Some("kappa"),
        'λ' | 'Λ' => Some("lambda"),
        'μ' | 'Μ' | '\u{00B5}' => Some("micro"),
        'ν' | 'Ν' => Some("nu"),
        'ξ' | 'Ξ' => Some("xi"),
        'ο' | 'Ο' => Some("omicron"),
        'π' | 'Π' => Some("pi"),
        'ρ' | 'Ρ' => Some("rho"),
        'σ' | 'Σ' | 'ς' => Some("sigma"),
        'τ' | 'Τ' => Some("tau"),
        'υ' | 'Υ' => Some("upsilon"),
        'φ' | 'Φ' | 'ϕ' => Some("phi"),
        'χ' | 'Χ' => Some("chi"),
        'ψ' | 'Ψ' => Some("psi"),
        'ω' | 'Ω' => Some("omega"),
        _ => None,
    }
}

/// Normalize query/title text: transliterate UTF-8 Greek letters (`α→alpha`, `β→beta`,
/// `γ→gamma`, `δ→delta`, `μ/µ→micro`, `κ→kappa`, `λ→lambda`, `ω→omega`, etc.), lowercase
/// ASCII, map non-alphanumeric scalars to single spaces, collapse, and trim (§7).
pub fn normalize_query(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 8);
    let mut space = false;
    for ch in s.chars() {
        if let Some(word) = greek_translit(ch) {
            if space && !out.is_empty() {
                out.push(' ');
            }
            space = false;
            out.push_str(word);
            continue;
        }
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

/// Lightweight biomedical English plural → singular normalizer for lowercase tokens.
pub fn singularize_token(tok: &str) -> String {
    match tok {
        "mice" => return "mouse".to_owned(),
        "mitochondria" => return "mitochondrion".to_owned(),
        "nuclei" => return "nucleus".to_owned(),
        "bacteria" => return "bacterium".to_owned(),
        "fungi" => return "fungus".to_owned(),
        "alveoli" => return "alveolus".to_owned(),
        "bronchi" => return "bronchus".to_owned(),
        "cilia" => return "cilium".to_owned(),
        "flagella" => return "flagellum".to_owned(),
        "ganglia" => return "ganglion".to_owned(),
        "larvae" => return "larva".to_owned(),
        "hyphae" => return "hypha".to_owned(),
        "vertebrae" => return "vertebra".to_owned(),
        "villi" => return "villus".to_owned(),
        "microvilli" => return "microvillus".to_owned(),
        "bacilli" => return "bacillus".to_owned(),
        "cocci" => return "coccus".to_owned(),
        "foci" => return "focus".to_owned(),
        "loci" => return "locus".to_owned(),
        "radii" => return "radius".to_owned(),
        "stimuli" => return "stimulus".to_owned(),
        "spectra" => return "spectrum".to_owned(),
        "criteria" => return "criterion".to_owned(),
        "phenomena" => return "phenomenon".to_owned(),
        "matrices" => return "matrix".to_owned(),
        "helices" => return "helix".to_owned(),
        "indices" => return "index".to_owned(),
        "appendices" => return "appendix".to_owned(),
        "apices" => return "apex".to_owned(),
        "cortices" => return "cortex".to_owned(),
        "vortices" => return "vortex".to_owned(),
        "analyses" => return "analysis".to_owned(),
        "hypotheses" => return "hypothesis".to_owned(),
        "diagnoses" => return "diagnosis".to_owned(),
        "prognoses" => return "prognosis".to_owned(),
        "metastases" => return "metastasis".to_owned(),
        "leaves" => return "leaf".to_owned(),
        "halves" => return "half".to_owned(),
        "shelves" => return "shelf".to_owned(),
        "calves" => return "calf".to_owned(),
        "knives" => return "knife".to_owned(),
        "viruses" => return "virus".to_owned(),
        "sinuses" => return "sinus".to_owned(),
        "nexuses" => return "nexus".to_owned(),
        "macrophages" => return "macrophage".to_owned(),
        "synapses" => return "synapse".to_owned(),
        _ => {}
    }
    if tok.len() >= 7 && tok.ends_with("viruses") {
        return tok[..tok.len() - 2].to_owned();
    }
    if tok.len() >= 5 && tok.ends_with("ies") {
        let mut s = String::with_capacity(tok.len() - 2);
        s.push_str(&tok[..tok.len() - 3]);
        s.push('y');
        return s;
    }
    if tok.len() >= 5
        && (tok.ends_with("ches")
            || tok.ends_with("shes")
            || tok.ends_with("xes")
            || tok.ends_with("zes")
            || tok.ends_with("sses"))
    {
        return tok[..tok.len() - 2].to_owned();
    }
    if tok.len() >= 4
        && tok.ends_with('s')
        && !tok.ends_with("ss")
        && !tok.ends_with("us")
        && !tok.ends_with("is")
        && !tok.ends_with("os")
        && !tok.ends_with("as")
    {
        return tok[..tok.len() - 1].to_owned();
    }
    tok.to_owned()
}

/// Singularize every space-delimited token in an already-normalized query/title string.
pub fn singularize_phrase(norm: &str) -> String {
    let mut out = String::with_capacity(norm.len());
    for (i, tok) in norm.split(' ').filter(|t| !t.is_empty()).enumerate() {
        if i > 0 {
            out.push(' ');
        }
        out.push_str(&singularize_token(tok));
    }
    out
}

fn unique_singular_tokens(norm: &str) -> Vec<String> {
    let mut out = Vec::new();
    for tok in norm.split(' ').filter(|t| !t.is_empty()) {
        let st = singularize_token(tok);
        if !st.is_empty() && !out.contains(&st) {
            out.push(st);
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

/// Expand a normalized query into normalized alias keys (incl. singularized forms,
/// Greek `micro↔mu` dual transliteration, wet-lab synonyms, and hidden brand aliases).
pub fn expand_query(norm: &str) -> Vec<String> {
    let mut out: BTreeSet<String> = BTreeSet::new();
    let sing = singularize_phrase(norm);
    out.insert(norm.to_owned());
    if !sing.is_empty() {
        out.insert(sing.clone());
    }
    // Dual transliteration for μ/µ: `micro` <-> `mu`
    let base_forms = [norm.to_owned(), sing.clone()];
    for form in &base_forms {
        let toks: Vec<&str> = form.split(' ').filter(|t| !t.is_empty()).collect();
        if toks.contains(&"micro") {
            let alt: Vec<&str> = toks
                .iter()
                .map(|&t| if t == "micro" { "mu" } else { t })
                .collect();
            out.insert(alt.join(" "));
        }
        if toks.contains(&"mu") {
            let alt: Vec<&str> = toks
                .iter()
                .map(|&t| if t == "mu" { "micro" } else { t })
                .collect();
            out.insert(alt.join(" "));
        }
    }
    for form in &base_forms {
        let tokens: Vec<&str> = form.split(' ').collect();
        for (k, targets) in SYNONYMS {
            let hit = form == *k
                || (!k.contains(' ') && tokens.contains(k))
                || (k.contains(' ') && form.contains(k));
            if hit {
                for t in *targets {
                    out.insert(normalize_query(t));
                }
            }
        }
        for t in
            figsmith_svg::license::TrademarkDenylist::default_table().resolve_hidden_synonyms(form)
        {
            out.insert(normalize_query(&t));
        }
    }
    out.into_iter().filter(|s| !s.is_empty()).collect()
}

/// Pack contiguous 3-scalar substrings of `s` into sorted, deduplicated 63-bit keys
/// (`21 bits` per Unicode scalar, zero per-trigram heap allocation).
fn pack_trigrams(s: &str, out: &mut Vec<u64>) {
    out.clear();
    let mut it = s.chars();
    let (Some(mut a), Some(mut b)) = (it.next(), it.next()) else {
        return;
    };
    for c in it {
        let key = ((a as u64) << 42) | ((b as u64) << 21) | (c as u64);
        out.push(key);
        a = b;
        b = c;
    }
    out.sort_unstable();
    out.dedup();
}

fn sorted_trigram_jaccard(a: &[u64], b: &[u64]) -> f64 {
    if a.is_empty() && b.is_empty() {
        return 0.0;
    }
    let (mut i, mut j, mut inter) = (0usize, 0usize, 0usize);
    while i < a.len() && j < b.len() {
        match a[i].cmp(&b[j]) {
            std::cmp::Ordering::Equal => {
                inter += 1;
                i += 1;
                j += 1;
            }
            std::cmp::Ordering::Less => i += 1,
            std::cmp::Ordering::Greater => j += 1,
        }
    }
    let union = a.len() + b.len() - inter;
    if union == 0 {
        0.0
    } else {
        inter as f64 / union as f64
    }
}

/// Jaccard similarity of contiguous three-scalar substrings (empty union → 0).
pub fn trigram_jaccard(a: &str, b: &str) -> f64 {
    let mut ta = Vec::new();
    let mut tb = Vec::new();
    pack_trigrams(a, &mut ta);
    pack_trigrams(b, &mut tb);
    sorted_trigram_jaccard(&ta, &tb)
}

fn intersect_sorted(lists: &[&[u32]]) -> Vec<u32> {
    if lists.is_empty() {
        return Vec::new();
    }
    if lists.len() == 1 {
        return lists[0].to_vec();
    }
    let mut ordered: Vec<&[u32]> = lists.to_vec();
    ordered.sort_unstable_by_key(|s| s.len());
    let mut cur = ordered[0].to_vec();
    let mut next = Vec::with_capacity(cur.len());
    for list in &ordered[1..] {
        next.clear();
        let (mut i, mut j) = (0usize, 0usize);
        while i < cur.len() && j < list.len() {
            match cur[i].cmp(&list[j]) {
                std::cmp::Ordering::Equal => {
                    next.push(cur[i]);
                    i += 1;
                    j += 1;
                }
                std::cmp::Ordering::Less => i += 1,
                std::cmp::Ordering::Greater => j += 1,
            }
        }
        std::mem::swap(&mut cur, &mut next);
        if cur.is_empty() {
            break;
        }
    }
    cur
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
        let mut icons = BTreeMap::new();
        let mut rejected = Vec::new();
        for rec in manifest.icons {
            let reject = |reason| Rejected {
                icon_id: rec.id.clone(),
                reason,
            };
            let Ok(id) = Id::new(rec.id.clone()) else {
                rejected.push(reject("invalid id"));
                continue;
            };
            let Some(license) = License::parse(&rec.spdx) else {
                rejected.push(reject("license not in V1 allowlist"));
                continue;
            };
            let Some(svg) = members.remove(&rec.svg_path) else {
                rejected.push(reject("missing svg"));
                continue;
            };
            if HashHex::new(rec.sha256_norm.clone()).is_err() || sha256_hex(&svg) != rec.sha256_norm
            {
                rejected.push(reject("sha256_norm mismatch"));
                continue;
            }
            if !(rec.viewbox_width > 0.0 && rec.viewbox_height > 0.0) {
                rejected.push(reject("invalid viewBox"));
                continue;
            }
            if icons.contains_key(&id) {
                rejected.push(reject("duplicate id"));
                continue;
            }
            let tier = parse_tier(&rec.tier);
            let norm_title = normalize_query(&rec.title);
            icons.insert(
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

        // Build compact inverted token, title, alias, and packed-trigram indices once at load time.
        let n = icons.len();
        let mut entries = Vec::with_capacity(n);
        let mut id_to_idx = HashMap::with_capacity(n);
        let mut trigram_pool = Vec::with_capacity(n.saturating_mul(24));
        let mut title_exact: HashMap<String, Vec<u32>> = HashMap::with_capacity(n);
        let mut sing_title_exact: HashMap<String, Vec<u32>> = HashMap::with_capacity(n);
        let mut token_index: HashMap<String, Vec<u32>> = HashMap::new();
        let mut alias_idx: HashMap<String, Vec<u32>> = HashMap::new();
        let mut tri_buf = Vec::with_capacity(64);

        for (i, (id, ic)) in icons.iter().enumerate() {
            let idx = i as u32;
            id_to_idx.insert(id.clone(), idx);
            let sing_title = singularize_phrase(&ic.norm_title);
            let sing_tokens = unique_singular_tokens(&ic.norm_title);

            if !ic.norm_title.is_empty() {
                title_exact
                    .entry(ic.norm_title.clone())
                    .or_default()
                    .push(idx);
            }
            if !sing_title.is_empty() {
                sing_title_exact
                    .entry(sing_title.clone())
                    .or_default()
                    .push(idx);
            }
            for tok in &sing_tokens {
                token_index.entry(tok.clone()).or_default().push(idx);
            }
            pack_trigrams(&ic.norm_title, &mut tri_buf);
            let tri_start = trigram_pool.len() as u32;
            let tri_len = tri_buf.len().min(u16::MAX as usize) as u16;
            trigram_pool.extend_from_slice(&tri_buf[..tri_len as usize]);

            entries.push(SearchEntry {
                id: id.clone(),
                zero_attr: ic.zero_attribution(),
                norm_title: ic.norm_title.clone(),
                sing_title,
                sing_tokens,
                tri_start,
                tri_len,
            });
        }

        let mut add_alias = |k: &str, idx: u32| {
            let nk = normalize_query(k);
            if nk.is_empty() {
                return;
            }
            let sk = singularize_phrase(&nk);
            alias_idx.entry(nk.clone()).or_default().push(idx);
            if !sk.is_empty() && sk != nk {
                alias_idx.entry(sk).or_default().push(idx);
            }
        };
        for (i, (_, ic)) in icons.iter().enumerate() {
            let idx = i as u32;
            let s = &ic.record.semantics;
            for k in s
                .synonyms
                .iter()
                .chain(&s.ontology_ids)
                .chain(&s.hidden_search_aliases)
            {
                add_alias(k, idx);
            }
            if !ic.record.category.is_empty() {
                add_alias(&ic.record.category, idx);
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
                        if let Some(&idx) = id_to_idx.get(&id) {
                            add_alias(k, idx);
                        }
                    }
                }
            }
        }
        for list in alias_idx.values_mut() {
            list.sort_unstable();
            list.dedup();
        }
        let mut sorted_tokens: Vec<String> = token_index.keys().cloned().collect();
        sorted_tokens.sort_unstable();

        Ok(FsPack {
            pack_id: manifest.pack_id,
            sha256: sha,
            icons,
            rejected,
            entries,
            id_to_idx,
            trigram_pool,
            title_exact,
            sing_title_exact,
            token_index,
            sorted_tokens,
            alias_idx,
        })
    }

    /// Scored offline search returning `(stage, score, Hit)` ordered by `(stage ASC, score DESC, icon_id ASC)`.
    ///
    /// Stage hierarchy:
    /// - `0`: Exact raw `icon_id` match
    /// - `1`: Exact normalized or singularized title match
    /// - `2`: Direct query whole-token(s) in title or title/token prefix match
    /// - `3`: Synonym / ontology ID / hidden brand alias / expanded-query match (or partial multi-token title fallback)
    /// - `4`: Fuzzy trigram Jaccard match (`>= STAGE4_MIN_JACCARD` = `0.25`), short-circuited
    ///   whenever Stages `0..=3` already fill `limit` eligible hits.
    pub fn search_scored(&self, query: &str, zero_only: bool, limit: usize) -> Vec<(u8, f64, Hit)> {
        if limit == 0 {
            return Vec::new();
        }
        let norm = normalize_query(query);
        let mut ranked: HashMap<u32, (u8, f64)> = HashMap::new();
        let offer = |ranked: &mut HashMap<u32, (u8, f64)>, idx: u32, stage: u8, score: f64| {
            let entry = &self.entries[idx as usize];
            if zero_only && !entry.zero_attr {
                return;
            }
            let e = ranked.entry(idx).or_insert((stage, score));
            if stage < e.0 || (stage == e.0 && score > e.1) {
                *e = (stage, score);
            }
        };

        // Stage 0: exact raw icon_id match
        if let Ok(raw) = Id::new(query.to_owned()) {
            if let Some(&idx) = self.id_to_idx.get(&raw) {
                offer(&mut ranked, idx, 0, 1.0);
            }
        }

        if !norm.is_empty() {
            let sing_norm = singularize_phrase(&norm);
            let q_tokens = unique_singular_tokens(&norm);

            // Stage 1: exact normalized / singularized title match
            if let Some(list) = self.title_exact.get(&norm) {
                for &idx in list {
                    offer(&mut ranked, idx, 1, 1.0);
                }
            }
            if let Some(list) = self.sing_title_exact.get(&sing_norm) {
                for &idx in list {
                    offer(&mut ranked, idx, 1, 0.95);
                }
            }

            // Stage 2: direct query token-in-title and prefix matches (outranks Stage 3 synonyms!)
            if !q_tokens.is_empty() {
                let mut postings: Vec<&[u32]> = Vec::with_capacity(q_tokens.len());
                let mut all_present = true;
                for tok in &q_tokens {
                    if let Some(list) = self.token_index.get(tok) {
                        postings.push(list.as_slice());
                    } else {
                        all_present = false;
                        break;
                    }
                }
                if all_present {
                    for idx in intersect_sorted(&postings) {
                        let e = &self.entries[idx as usize];
                        let cov = (q_tokens.len() as f64 / e.sing_tokens.len().max(1) as f64)
                            .min(1.0);
                        let starts = e.norm_title.starts_with(&norm)
                            || e.sing_title.starts_with(&sing_norm);
                        let bonus = if starts { 0.05 } else { 0.0 };
                        offer(&mut ranked, idx, 2, 0.70 + 0.25 * cov + bonus);
                    }
                }
            }

            // Stage 2b: prefix match via O(log V) binary search on `sorted_tokens`
            if q_tokens.len() == 1 && q_tokens[0].len() >= 3 {
                let prefix = q_tokens[0].as_str();
                let start = self.sorted_tokens.partition_point(|t| t.as_str() < prefix);
                for tok in &self.sorted_tokens[start..] {
                    if !tok.starts_with(prefix) {
                        break;
                    }
                    if tok == prefix {
                        continue;
                    }
                    if let Some(list) = self.token_index.get(tok) {
                        for &idx in list {
                            let e = &self.entries[idx as usize];
                            let starts = e.norm_title.starts_with(&norm)
                                || e.sing_title.starts_with(&sing_norm);
                            let ratio = (prefix.len() as f64 / e.norm_title.len().max(1) as f64)
                                .min(1.0);
                            let score = if starts {
                                0.58 + 0.10 * ratio
                            } else {
                                0.50 + 0.08 * ratio
                            };
                            offer(&mut ranked, idx, 2, score);
                        }
                    }
                }
            } else if q_tokens.len() >= 2 && ranked.len() < limit {
                if let Some(last) = q_tokens.last() {
                    if last.len() >= 3 {
                        let mut head_postings: Vec<&[u32]> = Vec::with_capacity(q_tokens.len() - 1);
                        let mut heads_ok = true;
                        for tok in &q_tokens[..q_tokens.len() - 1] {
                            if let Some(list) = self.token_index.get(tok) {
                                head_postings.push(list.as_slice());
                            } else {
                                heads_ok = false;
                                break;
                            }
                        }
                        if heads_ok {
                            let head_hits = intersect_sorted(&head_postings);
                            if !head_hits.is_empty() {
                                for idx in head_hits {
                                    let e = &self.entries[idx as usize];
                                    if e.sing_tokens.iter().any(|t| t.starts_with(last.as_str())) {
                                        let cov = (q_tokens.len() as f64
                                            / e.sing_tokens.len().max(1) as f64)
                                            .min(1.0);
                                        offer(&mut ranked, idx, 2, 0.58 + 0.10 * cov);
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Stage 3: synonym / ontology / hidden-alias / expanded-query matches
            let keys = expand_query(&norm);
            for k in &keys {
                let sk = singularize_phrase(k);
                let is_direct = k == &norm || k == &sing_norm;

                if !is_direct {
                    if let Some(list) = self.title_exact.get(k) {
                        for &idx in list {
                            offer(&mut ranked, idx, 3, 0.95);
                        }
                    }
                    if let Some(list) = self.sing_title_exact.get(&sk) {
                        for &idx in list {
                            offer(&mut ranked, idx, 3, 0.92);
                        }
                    }
                }

                let alias_score = if is_direct { 0.90 } else { 0.60 };
                if let Some(list) = self.alias_idx.get(k) {
                    for &idx in list {
                        offer(&mut ranked, idx, 3, alias_score);
                    }
                }
                if sk != *k {
                    if let Some(list) = self.alias_idx.get(&sk) {
                        for &idx in list {
                            offer(&mut ranked, idx, 3, alias_score);
                        }
                    }
                }

                if !is_direct {
                    let etoks = unique_singular_tokens(k);
                    if !etoks.is_empty() {
                        let mut postings: Vec<&[u32]> = Vec::with_capacity(etoks.len());
                        let mut all_ok = true;
                        for tok in &etoks {
                            if let Some(list) = self.token_index.get(tok) {
                                postings.push(list.as_slice());
                            } else {
                                all_ok = false;
                                break;
                            }
                        }
                        if all_ok {
                            let spec_bonus = if etoks.len() >= 2 { 0.08 } else { 0.0 };
                            for idx in intersect_sorted(&postings) {
                                let e = &self.entries[idx as usize];
                                let cov = (etoks.len() as f64 / e.sing_tokens.len().max(1) as f64)
                                    .min(1.0);
                                offer(&mut ranked, idx, 3, 0.72 + spec_bonus + 0.08 * cov);
                            }
                        }
                    }
                }
            }

            // Stage 3b: partial multi-token title fallback when Stages 0..3a didn't fill `limit`
            if q_tokens.len() >= 2 && ranked.len() < limit {
                let mut hit_counts: HashMap<u32, usize> = HashMap::new();
                for tok in &q_tokens {
                    if let Some(list) = self.token_index.get(tok) {
                        for &idx in list {
                            if zero_only && !self.entries[idx as usize].zero_attr {
                                continue;
                            }
                            *hit_counts.entry(idx).or_insert(0) += 1;
                        }
                    }
                }
                for (idx, matched) in hit_counts {
                    let e = &self.entries[idx as usize];
                    let frac = matched as f64 / q_tokens.len() as f64;
                    let cov = (matched as f64 / e.sing_tokens.len().max(1) as f64).min(1.0);
                    offer(&mut ranked, idx, 3, 0.30 + 0.20 * frac + 0.05 * cov);
                }
            }

            // Stage 4: fuzzy trigram Jaccard (>= STAGE4_MIN_JACCARD = 0.25),
            // short-circuited completely when Stages 0..=3 already fill `limit` hits.
            if ranked.len() < limit {
                let mut q_trigrams: Vec<Vec<u64>> = Vec::with_capacity(keys.len());
                for k in &keys {
                    let mut buf = Vec::new();
                    pack_trigrams(k, &mut buf);
                    if !buf.is_empty() {
                        q_trigrams.push(buf);
                    }
                }
                if !q_trigrams.is_empty() {
                    for (i, e) in self.entries.iter().enumerate() {
                        let idx = i as u32;
                        if (zero_only && !e.zero_attr) || ranked.contains_key(&idx) {
                            continue;
                        }
                        let elen = e.tri_len as usize;
                        if elen == 0 {
                            continue;
                        }
                        let start = e.tri_start as usize;
                        let e_tri = &self.trigram_pool[start..start + elen];
                        let mut best = 0.0_f64;
                        for qt in &q_trigrams {
                            // Necessary condition for Jaccard >= 0.25: 1/4 <= |A|/|B| <= 4.
                            if qt.len() * 4 < elen || elen * 4 < qt.len() {
                                continue;
                            }
                            let j = sorted_trigram_jaccard(qt, e_tri);
                            if j > best {
                                best = j;
                            }
                        }
                        if best >= STAGE4_MIN_JACCARD {
                            offer(&mut ranked, idx, 4, best);
                        }
                    }
                }
            }
        }

        let mut v: Vec<(u32, (u8, f64))> = ranked.into_iter().collect();
        v.sort_by(|a, b| {
            a.1 .0
                .cmp(&b.1 .0)
                .then_with(|| b.1 .1.total_cmp(&a.1 .1))
                .then_with(|| a.0.cmp(&b.0))
        });
        v.into_iter()
            .take(limit)
            .map(|(idx, (stage, score))| {
                let id = &self.entries[idx as usize].id;
                (stage, score, self.icons[id].hit())
            })
            .collect()
    }

    /// §7 search: exact ID → exact title → title token/prefix → alias/ontology/synonym →
    /// descending trigram Jaccard (`>= 0.25`). Ties by ID; `zero_only` keeps CC0/PDM/US-Gov-PD; limit last.
    pub fn search(&self, query: &str, zero_only: bool, limit: usize) -> Vec<Hit> {
        self.search_scored(query, zero_only, limit)
            .into_iter()
            .map(|(_, _, hit)| hit)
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
