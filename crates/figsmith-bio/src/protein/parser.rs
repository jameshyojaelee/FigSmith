//! Fast zero-copy PDB and mmCIF structural parser with safety caps and
//! bounding-sphere centering.

use std::collections::HashMap;
use std::ops::Range;

use serde::{Deserialize, Serialize};

use super::ProteinError;

/// Safety cap on raw input size (64 MiB).
pub const MAX_INPUT_BYTES: usize = 64 * 1024 * 1024;
/// Safety cap on total parsed atoms.
pub const MAX_ATOMS: usize = 250_000;
/// Safety cap on total parsed residues.
pub const MAX_RESIDUES: usize = 50_000;
/// Safety cap on parsed secondary-structure header spans (`HELIX`/`SHEET`/`_struct_conf`).
pub const MAX_HEADER_SS: usize = 50_000;

/// Structure file format.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum StructureFormat {
    Pdb,
    MmCif,
}

/// Secondary structure classification per residue.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SecondaryStructure {
    AlphaHelix,
    Helix310,
    BetaStrand,
    #[default]
    Coil,
}

impl SecondaryStructure {
    /// Returns true for either alpha or 3_10 helices.
    #[inline]
    pub fn is_helix(self) -> bool {
        matches!(self, Self::AlphaHelix | Self::Helix310)
    }
}

/// Compact ASCII name (up to 6 bytes, zero heap allocation).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct SmallName {
    buf: [u8; 6],
    len: u8,
}

impl SmallName {
    pub fn from_trimmed(s: &str) -> Self {
        let trimmed = s.trim();
        let mut buf = [0u8; 6];
        let mut len = 0usize;
        let mut tmp = [0u8; 4];
        for ch in trimmed.chars() {
            let up = if ch.is_ascii() {
                ch.to_ascii_uppercase()
            } else {
                ch
            };
            let encoded = up.encode_utf8(&mut tmp).as_bytes();
            if len + encoded.len() > 6 {
                break;
            }
            buf[len..len + encoded.len()].copy_from_slice(encoded);
            len += encoded.len();
        }
        Self {
            buf,
            len: len as u8,
        }
    }

    #[inline]
    pub fn as_str(&self) -> &str {
        // Safe because we only store ASCII uppercase bytes (or valid UTF-8 subset).
        std::str::from_utf8(&self.buf[..self.len as usize]).unwrap_or("")
    }

    #[inline]
    pub fn eq_str(&self, other: &str) -> bool {
        self.as_str().eq_ignore_ascii_case(other)
    }
}

/// Chemical element with Bondi Van der Waals radius (Angstroms).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Element {
    C,
    N,
    O,
    S,
    P,
    H,
    Se,
    Metal,
    Halogen,
    Other,
}

impl Element {
    /// Bondi Van der Waals radius in Angstroms.
    #[inline]
    pub fn vdw_radius(self) -> f64 {
        match self {
            Element::C => 1.70,
            Element::N => 1.55,
            Element::O => 1.52,
            Element::S => 1.80,
            Element::P => 1.80,
            Element::H => 1.20,
            Element::Se => 1.90,
            Element::Metal => 1.65,
            Element::Halogen => 1.75,
            Element::Other => 1.70,
        }
    }

    /// Parse from an explicit element symbol (PDB cols 77-78 or mmCIF `type_symbol`).
    pub fn from_symbol(sym: &str) -> Self {
        let s = sym.trim();
        if s.eq_ignore_ascii_case("C") {
            Element::C
        } else if s.eq_ignore_ascii_case("N") {
            Element::N
        } else if s.eq_ignore_ascii_case("O") {
            Element::O
        } else if s.eq_ignore_ascii_case("S") {
            Element::S
        } else if s.eq_ignore_ascii_case("P") {
            Element::P
        } else if s.eq_ignore_ascii_case("H") || s.eq_ignore_ascii_case("D") {
            Element::H
        } else if s.eq_ignore_ascii_case("SE") {
            Element::Se
        } else if s.eq_ignore_ascii_case("FE")
            || s.eq_ignore_ascii_case("ZN")
            || s.eq_ignore_ascii_case("MG")
            || s.eq_ignore_ascii_case("CA")
            || s.eq_ignore_ascii_case("MN")
            || s.eq_ignore_ascii_case("CU")
            || s.eq_ignore_ascii_case("NA")
            || s.eq_ignore_ascii_case("K")
            || s.eq_ignore_ascii_case("CO")
            || s.eq_ignore_ascii_case("NI")
        {
            Element::Metal
        } else if s.eq_ignore_ascii_case("F")
            || s.eq_ignore_ascii_case("CL")
            || s.eq_ignore_ascii_case("BR")
            || s.eq_ignore_ascii_case("I")
        {
            Element::Halogen
        } else {
            Element::Other
        }
    }

    /// Infer element from atom name when explicit element column is absent.
    pub fn infer_from_atom_name(raw_name: &str, is_hetatm: bool) -> Self {
        let trimmed = raw_name.trim();
        if trimmed.is_empty() {
            return Element::Other;
        }
        let bytes = trimmed.as_bytes();
        if is_hetatm && !raw_name.starts_with(' ') && bytes.len() >= 2 && bytes[0].is_ascii() && bytes[1].is_ascii() {
            if let Ok(two) = std::str::from_utf8(&bytes[..2]) {
                let elem = Element::from_symbol(two);
                if elem != Element::Other {
                    return elem;
                }
            }
        }
        if bytes.len() >= 2 && bytes[..2].eq_ignore_ascii_case(b"SE") {
            return Element::Se;
        }
        let first_alpha = bytes
            .iter()
            .copied()
            .find(|b| b.is_ascii_alphabetic())
            .map(|b| b.to_ascii_uppercase());
        match first_alpha {
            Some(b'C') => Element::C,
            Some(b'N') => Element::N,
            Some(b'O') => Element::O,
            Some(b'S') => Element::S,
            Some(b'P') => Element::P,
            Some(b'H' | b'D') => Element::H,
            Some(b'F' | b'I') => Element::Halogen,
            _ => Element::Other,
        }
    }
}

/// One parsed atom (coordinates centered around structure centroid).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Atom {
    pub pos: [f64; 3],
    pub element: Element,
    pub atom_name: SmallName,
    pub chain_idx: u16,
    pub residue_idx: u32,
    pub b_factor: f64,
    pub is_hetatm: bool,
}

/// One polymeric residue (backbone coordinates centered around structure centroid).
#[derive(Debug, Clone, PartialEq)]
pub struct Residue {
    pub chain_idx: usize,
    pub chain_id: String,
    pub res_name: SmallName,
    pub seq_num: i32,
    pub ins_code: Option<char>,
    pub n: Option<[f64; 3]>,
    pub ca: Option<[f64; 3]>,
    pub c: Option<[f64; 3]>,
    pub o: Option<[f64; 3]>,
    pub h: Option<[f64; 3]>,
    pub b_factor: f64,
    pub b_factor_has_ca: bool,
    pub ss: SecondaryStructure,
    pub is_proline: bool,
}

impl Residue {
    /// Representative position for anchor ports and spatial indexing (`CA`, fallback `C`, `N`, `O`).
    #[inline]
    pub fn representative_pos(&self) -> Option<[f64; 3]> {
        self.ca.or(self.c).or(self.n).or(self.o)
    }

    /// Canonical identifier like `"A:ARG175"` or `"A:ARG175A"` (with insertion code).
    pub fn canonical_id(&self) -> String {
        match self.ins_code {
            Some(ic) => format!("{}:{}{}{}", self.chain_id, self.res_name.as_str(), self.seq_num, ic),
            None => format!("{}:{}{}", self.chain_id, self.res_name.as_str(), self.seq_num),
        }
    }
}

/// One polypeptide chain.
#[derive(Debug, Clone, PartialEq)]
pub struct Chain {
    pub id: String,
    pub residue_range: Range<usize>,
}

/// Secondary structure span parsed from PDB `HELIX`/`SHEET` or mmCIF `_struct_conf`/`_struct_sheet_range`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HeaderSsSpan {
    pub chain_id: String,
    pub start_seq: i32,
    pub end_seq: i32,
    pub ss: SecondaryStructure,
}

/// Parsed, centered molecular structure ready for DSSP and 3D-to-2D projection.
#[derive(Debug, Clone, PartialEq)]
pub struct Structure {
    pub format: StructureFormat,
    pub atoms: Vec<Atom>,
    pub residues: Vec<Residue>,
    pub chains: Vec<Chain>,
    pub header_ss: Vec<HeaderSsSpan>,
    pub centroid: [f64; 3],
    pub bounding_radius: f64,
}

impl Structure {
    /// Apply header secondary structure spans (`HELIX`/`SHEET`) to matching residues
    /// in `O((H + R) log R)` time using per-chain sorted sequence indices and path-compressed
    /// jump pointers. Returns true if at least one residue received a non-coil assignment.
    pub fn apply_header_ss(&mut self) -> bool {
        if self.header_ss.is_empty() || self.residues.is_empty() {
            return false;
        }

        // Index residues per chain sorted by `(seq_num, residue_idx)`.
        let mut by_chain: HashMap<String, Vec<(i32, usize)>> =
            HashMap::with_capacity(self.chains.len().max(1));
        for (ridx, res) in self.residues.iter().enumerate() {
            by_chain
                .entry(res.chain_id.clone())
                .or_default()
                .push((res.seq_num, ridx));
        }
        for list in by_chain.values_mut() {
            list.sort_unstable_by_key(|&(seq, ridx)| (seq, ridx));
        }

        // Per-chain DSU "next unassigned slot" table so each residue is written at most once.
        let mut next_free: HashMap<&str, Vec<usize>> = by_chain
            .iter()
            .map(|(cid, list)| (cid.as_str(), (0..=list.len()).collect()))
            .collect();

        fn find_next(parent: &mut [usize], mut i: usize) -> usize {
            let mut root = i;
            while root < parent.len() && parent[root] != root {
                root = parent[root];
            }
            while i != root {
                let n = parent[i];
                parent[i] = root;
                i = n;
            }
            root
        }

        let mut applied = false;

        // Pass 1: AlphaHelix spans always take precedence over Helix310/BetaStrand/Coil.
        // Pass 2: Remaining non-Coil spans in declaration order fill only unassigned slots.
        for alpha_pass in [true, false] {
            for span in &self.header_ss {
                if span.ss == SecondaryStructure::Coil {
                    continue;
                }
                let is_alpha = span.ss == SecondaryStructure::AlphaHelix;
                if is_alpha != alpha_pass {
                    continue;
                }
                let Some(chain_list) = by_chain.get(span.chain_id.as_str()) else {
                    continue;
                };
                let Some(next) = next_free.get_mut(span.chain_id.as_str()) else {
                    continue;
                };
                let (lo, hi) = if span.start_seq <= span.end_seq {
                    (span.start_seq, span.end_seq)
                } else {
                    (span.end_seq, span.start_seq)
                };
                let idx_lo = chain_list.partition_point(|&(seq, _)| seq < lo);
                let idx_hi = chain_list.partition_point(|&(seq, _)| seq <= hi);
                let mut i = find_next(next, idx_lo);
                while i < idx_hi {
                    let ridx = chain_list[i].1;
                    self.residues[ridx].ss = span.ss;
                    applied = true;
                    let after = find_next(next, i + 1);
                    next[i] = after;
                    i = after;
                }
            }
        }
        applied
    }
}

/// Auto-detect whether text is PDB or mmCIF.
pub fn detect_format(input: &str) -> StructureFormat {
    for line in input.lines().take(200) {
        let trimmed = line.trim_start();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        if trimmed.starts_with("data_")
            || trimmed.eq_ignore_ascii_case("loop_")
            || trimmed.starts_with("_atom_site.")
            || trimmed.starts_with("_entry.")
            || trimmed.starts_with("_struct")
        {
            return StructureFormat::MmCif;
        }
        if trimmed.starts_with("HEADER")
            || trimmed.starts_with("ATOM  ")
            || trimmed.starts_with("HETATM")
            || trimmed.starts_with("HELIX ")
            || trimmed.starts_with("SHEET ")
            || trimmed.starts_with("MODEL ")
            || trimmed.starts_with("TITLE ")
            || trimmed.starts_with("REMARK")
        {
            return StructureFormat::Pdb;
        }
    }
    StructureFormat::Pdb
}

/// Parse PDB or mmCIF text into a centered [`Structure`].
pub fn parse_structure(
    input: &str,
    format_hint: Option<StructureFormat>,
) -> Result<Structure, ProteinError> {
    if input.len() > MAX_INPUT_BYTES {
        return Err(ProteinError::LimitExceeded {
            kind: "input_bytes",
            limit: MAX_INPUT_BYTES,
        });
    }
    if input.trim().is_empty() {
        return Err(ProteinError::EmptyInput);
    }
    let format = format_hint.unwrap_or_else(|| detect_format(input));
    let mut structure = match format {
        StructureFormat::Pdb => parse_pdb(input)?,
        StructureFormat::MmCif => parse_mmcif(input)?,
    };
    if structure.atoms.is_empty() {
        return Err(ProteinError::NoAtoms);
    }
    center_structure(&mut structure)?;
    Ok(structure)
}

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
struct ResKey {
    chain_id: String,
    seq_num: i32,
    ins_code: Option<char>,
}

struct StructureBuilder {
    format: StructureFormat,
    atoms: Vec<Atom>,
    residues: Vec<Residue>,
    header_ss: Vec<HeaderSsSpan>,
    chain_order: Vec<String>,
    chain_indices: HashMap<String, usize>,
    res_indices: HashMap<ResKey, usize>,
    /// Deduplicate alternate-location atoms per `(residue_idx, atom_name)`.
    seen_atom: HashMap<(u32, SmallName), usize>,
}

impl StructureBuilder {
    fn new(format: StructureFormat) -> Self {
        Self {
            format,
            atoms: Vec::new(),
            residues: Vec::new(),
            header_ss: Vec::new(),
            chain_order: Vec::new(),
            chain_indices: HashMap::new(),
            res_indices: HashMap::new(),
            seen_atom: HashMap::new(),
        }
    }

    fn push_header_ss(&mut self, span: HeaderSsSpan) -> Result<(), ProteinError> {
        if self.header_ss.len() >= MAX_HEADER_SS {
            return Err(ProteinError::LimitExceeded {
                kind: "header_ss",
                limit: MAX_HEADER_SS,
            });
        }
        self.header_ss.push(span);
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn push_atom(
        &mut self,
        chain_id: &str,
        res_name: &str,
        seq_num: i32,
        ins_code: Option<char>,
        atom_name_raw: &str,
        alt_loc: Option<char>,
        pos: [f64; 3],
        b_factor: f64,
        element: Element,
        is_hetatm: bool,
    ) -> Result<(), ProteinError> {
        if !(pos[0].is_finite() && pos[1].is_finite() && pos[2].is_finite()) {
            return Err(ProteinError::NonFinite("atom coordinates".into()));
        }
        if !b_factor.is_finite() {
            return Err(ProteinError::NonFinite("B-factor / pLDDT".into()));
        }

        // Altloc policy: accept blank, 'A', '1', '.', '?'. Reject secondary conformations ('B'..'Z').
        if let Some(alt) = alt_loc {
            let up = alt.to_ascii_uppercase();
            if up != ' ' && up != 'A' && up != '1' && up != '.' && up != '?' {
                return Ok(());
            }
        }

        let chain_clean = if chain_id.trim().is_empty() {
            "A"
        } else {
            chain_id.trim()
        };

        let chain_idx = if let Some(&idx) = self.chain_indices.get(chain_clean) {
            idx
        } else {
            let idx = self.chain_order.len();
            self.chain_order.push(chain_clean.to_string());
            self.chain_indices.insert(chain_clean.to_string(), idx);
            idx
        };

        let atom_name = SmallName::from_trimmed(atom_name_raw);
        let res_small = SmallName::from_trimmed(res_name);

        let residue_idx = if !is_hetatm {
            let key = ResKey {
                chain_id: chain_clean.to_string(),
                seq_num,
                ins_code,
            };
            if let Some(&ridx) = self.res_indices.get(&key) {
                ridx
            } else {
                if self.residues.len() >= MAX_RESIDUES {
                    return Err(ProteinError::LimitExceeded {
                        kind: "residues",
                        limit: MAX_RESIDUES,
                    });
                }
                let ridx = self.residues.len();
                self.residues.push(Residue {
                    chain_idx,
                    chain_id: chain_clean.to_string(),
                    res_name: res_small,
                    seq_num,
                    ins_code,
                    n: None,
                    ca: None,
                    c: None,
                    o: None,
                    h: None,
                    b_factor,
                    b_factor_has_ca: false,
                    ss: SecondaryStructure::Coil,
                    is_proline: res_small.eq_str("PRO"),
                });
                self.res_indices.insert(key, ridx);
                ridx
            }
        } else {
            u32::MAX as usize
        };

        // Deduplicate altlocs on polymeric atoms
        if !is_hetatm {
            let dedup_key = (residue_idx as u32, atom_name);
            if self.seen_atom.contains_key(&dedup_key) {
                return Ok(());
            }
            if self.atoms.len() >= MAX_ATOMS {
                return Err(ProteinError::LimitExceeded {
                    kind: "atoms",
                    limit: MAX_ATOMS,
                });
            }
            self.seen_atom.insert(dedup_key, self.atoms.len());

            let res = &mut self.residues[residue_idx];
            match atom_name.as_str() {
                "N" => res.n = Some(pos),
                "CA" => {
                    res.ca = Some(pos);
                    res.b_factor = b_factor;
                    res.b_factor_has_ca = true;
                }
                "C" => res.c = Some(pos),
                "O" => res.o = Some(pos),
                "H" | "HN" => res.h = Some(pos),
                _ => {
                    if !res.b_factor_has_ca {
                        res.b_factor = b_factor;
                    }
                }
            }
        } else if self.atoms.len() >= MAX_ATOMS {
            return Err(ProteinError::LimitExceeded {
                kind: "atoms",
                limit: MAX_ATOMS,
            });
        }

        self.atoms.push(Atom {
            pos,
            element,
            atom_name,
            chain_idx: chain_idx.min(u16::MAX as usize) as u16,
            residue_idx: residue_idx as u32,
            b_factor,
            is_hetatm,
        });
        Ok(())
    }

    fn finish(self) -> Structure {
        // Group residues contiguously by chain while preserving encounter order within each chain.
        let num_chains = self.chain_order.len();
        let mut per_chain: Vec<Vec<(usize, Residue)>> = vec![Vec::new(); num_chains];
        for (old_idx, res) in self.residues.into_iter().enumerate() {
            per_chain[res.chain_idx].push((old_idx, res));
        }

        let mut old_to_new: Vec<u32> = vec![0; per_chain.iter().map(Vec::len).sum()];
        let mut residues: Vec<Residue> = Vec::with_capacity(old_to_new.len());
        let mut chains: Vec<Chain> = Vec::with_capacity(num_chains);

        for (cidx, group) in per_chain.into_iter().enumerate() {
            let start = residues.len();
            for (old_idx, res) in group {
                let new_idx = residues.len() as u32;
                old_to_new[old_idx] = new_idx;
                residues.push(res);
            }
            let end = residues.len();
            if end > start {
                chains.push(Chain {
                    id: self.chain_order[cidx].clone(),
                    residue_range: start..end,
                });
            }
        }

        let mut atoms = self.atoms;
        for a in &mut atoms {
            if !a.is_hetatm && (a.residue_idx as usize) < old_to_new.len() {
                a.residue_idx = old_to_new[a.residue_idx as usize];
            }
        }

        Structure {
            format: self.format,
            atoms,
            residues,
            chains,
            header_ss: self.header_ss,
            centroid: [0.0; 3],
            bounding_radius: 1.0,
        }
    }
}

/// Safe ASCII column slice (0-based half-open byte range).
#[inline]
fn col_slice(bytes: &[u8], start: usize, end: usize) -> Option<&str> {
    if bytes.len() < end || start > end {
        return None;
    }
    std::str::from_utf8(&bytes[start..end]).ok()
}

/// Safe optional column slice when trailing columns may be omitted on short PDB lines.
#[inline]
fn col_slice_opt(bytes: &[u8], start: usize, end: usize) -> Option<&str> {
    if bytes.len() <= start {
        return None;
    }
    let hi = bytes.len().min(end);
    std::str::from_utf8(&bytes[start..hi]).ok()
}

fn parse_pdb(input: &str) -> Result<Structure, ProteinError> {
    let mut builder = StructureBuilder::new(StructureFormat::Pdb);
    let mut parsed_any_atom = false;

    for (line_no, raw_line) in input.lines().enumerate() {
        let line = raw_line.trim_end_matches('\r');
        let b = line.as_bytes();
        if b.len() < 4 {
            continue;
        }
        if b.starts_with(b"ENDMDL") {
            if parsed_any_atom {
                break;
            }
            continue;
        }
        if b.starts_with(b"MODEL ") {
            if parsed_any_atom {
                break;
            }
            continue;
        }
        if b.starts_with(b"HELIX ") {
            if let (Some(chain), Some(s_str), Some(e_str)) = (
                col_slice(b, 19, 20),
                col_slice(b, 21, 25),
                col_slice(b, 33, 37),
            ) {
                if let (Ok(start_seq), Ok(end_seq)) =
                    (s_str.trim().parse::<i32>(), e_str.trim().parse::<i32>())
                {
                    let hclass = col_slice_opt(b, 38, 40)
                        .and_then(|s| s.trim().parse::<i32>().ok())
                        .unwrap_or(1);
                    let ss = if hclass == 5 {
                        SecondaryStructure::Helix310
                    } else {
                        SecondaryStructure::AlphaHelix
                    };
                    let chain_id = if chain.trim().is_empty() {
                        "A".to_string()
                    } else {
                        chain.trim().to_string()
                    };
                    builder.push_header_ss(HeaderSsSpan {
                        chain_id,
                        start_seq,
                        end_seq,
                        ss,
                    })?;
                }
            }
            continue;
        }
        if b.starts_with(b"SHEET ") {
            if let (Some(chain), Some(s_str), Some(e_str)) = (
                col_slice(b, 21, 22),
                col_slice(b, 22, 26),
                col_slice(b, 33, 37),
            ) {
                if let (Ok(start_seq), Ok(end_seq)) =
                    (s_str.trim().parse::<i32>(), e_str.trim().parse::<i32>())
                {
                    let chain_id = if chain.trim().is_empty() {
                        "A".to_string()
                    } else {
                        chain.trim().to_string()
                    };
                    builder.push_header_ss(HeaderSsSpan {
                        chain_id,
                        start_seq,
                        end_seq,
                        ss: SecondaryStructure::BetaStrand,
                    })?;
                }
            }
            continue;
        }

        let is_atom = b.starts_with(b"ATOM  ");
        let is_hetatm = b.starts_with(b"HETATM");
        if !is_atom && !is_hetatm {
            continue;
        }

        if b.len() < 54 {
            return Err(ProteinError::MalformedRecord(format!(
                "PDB line {} truncated ({} bytes < 54)",
                line_no + 1,
                b.len()
            )));
        }

        let atom_name_raw = col_slice(b, 12, 16).ok_or_else(|| {
            ProteinError::MalformedRecord(format!("PDB line {} invalid UTF-8 atom name", line_no + 1))
        })?;
        let alt_loc = b.get(16).map(|&c| c as char);
        let res_name = col_slice(b, 17, 20).ok_or_else(|| {
            ProteinError::MalformedRecord(format!("PDB line {} invalid UTF-8 resName", line_no + 1))
        })?;
        let chain_id = col_slice(b, 21, 22).unwrap_or("A");
        let seq_num = col_slice(b, 22, 26)
            .and_then(|s| s.trim().parse::<i32>().ok())
            .ok_or_else(|| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid resSeq", line_no + 1))
            })?;
        let ins_code = b
            .get(26)
            .copied()
            .filter(|&c| c != b' ' && c.is_ascii_alphanumeric())
            .map(|c| c as char);

        let x = col_slice(b, 30, 38)
            .and_then(|s| s.trim().parse::<f64>().ok())
            .ok_or_else(|| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid X coord", line_no + 1))
            })?;
        let y = col_slice(b, 38, 46)
            .and_then(|s| s.trim().parse::<f64>().ok())
            .ok_or_else(|| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid Y coord", line_no + 1))
            })?;
        let z = col_slice(b, 46, 54)
            .and_then(|s| s.trim().parse::<f64>().ok())
            .ok_or_else(|| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid Z coord", line_no + 1))
            })?;

        let b_factor = match col_slice_opt(b, 60, 66).map(str::trim) {
            Some(s) if !s.is_empty() => s.parse::<f64>().map_err(|_| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid B-factor", line_no + 1))
            })?,
            _ => 0.0,
        };

        let element = match col_slice_opt(b, 76, 78).map(str::trim) {
            Some(s) if !s.is_empty() => Element::from_symbol(s),
            _ => Element::infer_from_atom_name(atom_name_raw, is_hetatm),
        };

        builder.push_atom(
            chain_id,
            res_name,
            seq_num,
            ins_code,
            atom_name_raw,
            alt_loc,
            [x, y, z],
            b_factor,
            element,
            is_hetatm,
        )?;
        parsed_any_atom = true;
    }

    Ok(builder.finish())
}

/// Zero-copy STAR / mmCIF tokenizer.
struct CifTokenizer<'a> {
    src: &'a str,
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> CifTokenizer<'a> {
    fn new(src: &'a str) -> Self {
        Self {
            src,
            bytes: src.as_bytes(),
            pos: 0,
        }
    }

    fn skip_ws_and_comments(&mut self) {
        let len = self.bytes.len();
        while self.pos < len {
            let b = self.bytes[self.pos];
            if b.is_ascii_whitespace() {
                self.pos += 1;
            } else if b == b'#' {
                while self.pos < len && self.bytes[self.pos] != b'\n' {
                    self.pos += 1;
                }
            } else {
                break;
            }
        }
    }

    fn next_token(&mut self) -> Option<&'a str> {
        self.skip_ws_and_comments();
        let len = self.bytes.len();
        if self.pos >= len {
            return None;
        }
        let b = self.bytes[self.pos];

        // Multiline semicolon text field (only valid at start of line)
        if b == b';' && (self.pos == 0 || self.bytes[self.pos - 1] == b'\n') {
            self.pos += 1;
            let start = self.pos;
            while self.pos < len {
                if self.bytes[self.pos] == b';' && self.bytes[self.pos - 1] == b'\n' {
                    let tok = &self.src[start..self.pos];
                    self.pos += 1;
                    return Some(tok);
                }
                self.pos += 1;
            }
            return Some(&self.src[start..len]);
        }

        // Single- or double-quoted token
        if b == b'\'' || b == b'"' {
            let quote = b;
            self.pos += 1;
            let start = self.pos;
            while self.pos < len {
                if self.bytes[self.pos] == quote
                    && (self.pos + 1 == len || self.bytes[self.pos + 1].is_ascii_whitespace())
                {
                    let tok = &self.src[start..self.pos];
                    self.pos += 1;
                    return Some(tok);
                }
                self.pos += 1;
            }
            return Some(&self.src[start..len]);
        }

        // Unquoted token
        let start = self.pos;
        while self.pos < len && !self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
        Some(&self.src[start..self.pos])
    }

    fn peek_token(&self) -> Option<&'a str> {
        let mut clone = CifTokenizer {
            src: self.src,
            bytes: self.bytes,
            pos: self.pos,
        };
        clone.next_token()
    }
}

#[inline]
fn is_cif_control_or_tag(tok: &str) -> bool {
    tok.starts_with('_')
        || tok.eq_ignore_ascii_case("loop_")
        || tok.starts_with("data_")
        || tok.starts_with("DATA_")
        || tok.starts_with("save_")
        || tok.eq_ignore_ascii_case("stop_")
        || tok.eq_ignore_ascii_case("global_")
}

#[inline]
fn cif_missing(tok: &str) -> bool {
    tok == "." || tok == "?"
}

fn parse_mmcif(input: &str) -> Result<Structure, ProteinError> {
    let mut builder = StructureBuilder::new(StructureFormat::MmCif);
    let mut tok = CifTokenizer::new(input);
    let mut first_model: Option<String> = None;

    // Single-row (non-loop) accumulators for _struct_conf and _struct_sheet_range
    let mut single_conf: HashMap<String, String> = HashMap::new();
    let mut single_sheet: HashMap<String, String> = HashMap::new();

    while let Some(t) = tok.next_token() {
        if t.eq_ignore_ascii_case("loop_") {
            let mut tags: Vec<&str> = Vec::new();
            while let Some(next) = tok.peek_token() {
                if next.starts_with('_') {
                    tags.push(tok.next_token().unwrap());
                } else {
                    break;
                }
            }
            if tags.is_empty() {
                continue;
            }
            let ncols = tags.len();
            let first_tag = tags[0];

            if first_tag.starts_with("_atom_site.") {
                let mut col_group = None;
                let mut col_atom = None;
                let mut col_auth_atom = None;
                let mut col_alt = None;
                let mut col_comp = None;
                let mut col_auth_comp = None;
                let mut col_asym = None;
                let mut col_auth_asym = None;
                let mut col_seq = None;
                let mut col_auth_seq = None;
                let mut col_ins = None;
                let mut col_x = None;
                let mut col_y = None;
                let mut col_z = None;
                let mut col_b = None;
                let mut col_elem = None;
                let mut col_model = None;

                for (i, &tag) in tags.iter().enumerate() {
                    let field = tag.strip_prefix("_atom_site.").unwrap_or("");
                    if field.eq_ignore_ascii_case("group_PDB") {
                        col_group = Some(i);
                    } else if field.eq_ignore_ascii_case("label_atom_id") {
                        col_atom = Some(i);
                    } else if field.eq_ignore_ascii_case("auth_atom_id") {
                        col_auth_atom = Some(i);
                    } else if field.eq_ignore_ascii_case("label_alt_id") {
                        col_alt = Some(i);
                    } else if field.eq_ignore_ascii_case("label_comp_id") {
                        col_comp = Some(i);
                    } else if field.eq_ignore_ascii_case("auth_comp_id") {
                        col_auth_comp = Some(i);
                    } else if field.eq_ignore_ascii_case("label_asym_id") {
                        col_asym = Some(i);
                    } else if field.eq_ignore_ascii_case("auth_asym_id") {
                        col_auth_asym = Some(i);
                    } else if field.eq_ignore_ascii_case("label_seq_id") {
                        col_seq = Some(i);
                    } else if field.eq_ignore_ascii_case("auth_seq_id") {
                        col_auth_seq = Some(i);
                    } else if field.eq_ignore_ascii_case("pdbx_PDB_ins_code") {
                        col_ins = Some(i);
                    } else if field.eq_ignore_ascii_case("Cartn_x") {
                        col_x = Some(i);
                    } else if field.eq_ignore_ascii_case("Cartn_y") {
                        col_y = Some(i);
                    } else if field.eq_ignore_ascii_case("Cartn_z") {
                        col_z = Some(i);
                    } else if field.eq_ignore_ascii_case("B_iso_or_equiv") {
                        col_b = Some(i);
                    } else if field.eq_ignore_ascii_case("type_symbol") {
                        col_elem = Some(i);
                    } else if field.eq_ignore_ascii_case("pdbx_PDB_model_num") {
                        col_model = Some(i);
                    }
                }

                let (Some(ix), Some(iy), Some(iz)) = (col_x, col_y, col_z) else {
                    return Err(ProteinError::MalformedRecord(
                        "mmCIF _atom_site loop missing Cartn_x/y/z".into(),
                    ));
                };

                let mut row: Vec<&str> = Vec::with_capacity(ncols);
                while let Some(peek) = tok.peek_token() {
                    if is_cif_control_or_tag(peek) {
                        break;
                    }
                    row.clear();
                    for _ in 0..ncols {
                        match tok.next_token() {
                            Some(v) => row.push(v),
                            None => {
                                return Err(ProteinError::MalformedRecord(
                                    "mmCIF _atom_site truncated row".into(),
                                ));
                            }
                        }
                    }

                    // Restrict to first model
                    if let Some(im) = col_model {
                        let m = row[im];
                        if !cif_missing(m) {
                            match &first_model {
                                None => first_model = Some(m.to_string()),
                                Some(fm) if fm != m => continue,
                                _ => {}
                            }
                        }
                    }

                    let is_hetatm = col_group
                        .map(|i| row[i].eq_ignore_ascii_case("HETATM"))
                        .unwrap_or(false);

                    let atom_name = col_auth_atom
                        .or(col_atom)
                        .map(|i| row[i])
                        .unwrap_or("CA");
                    let res_name = col_auth_comp
                        .or(col_comp)
                        .map(|i| row[i])
                        .unwrap_or("UNK");
                    let chain_id = col_auth_asym
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_asym.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .unwrap_or("A");

                    let seq_str = col_auth_seq
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_seq.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .unwrap_or("0");
                    let seq_num = if is_hetatm {
                        seq_str.parse::<i32>().unwrap_or(0)
                    } else {
                        seq_str.parse::<i32>().map_err(|_| {
                            ProteinError::MalformedRecord(format!(
                                "mmCIF invalid residue seq_id '{seq_str}'"
                            ))
                        })?
                    };

                    let alt_loc = col_alt
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .and_then(|s| s.chars().next());
                    let ins_code = col_ins
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .and_then(|s| s.chars().next());

                    let x = row[ix].parse::<f64>().map_err(|_| {
                        ProteinError::MalformedRecord(format!("mmCIF invalid Cartn_x '{}'", row[ix]))
                    })?;
                    let y = row[iy].parse::<f64>().map_err(|_| {
                        ProteinError::MalformedRecord(format!("mmCIF invalid Cartn_y '{}'", row[iy]))
                    })?;
                    let z = row[iz].parse::<f64>().map_err(|_| {
                        ProteinError::MalformedRecord(format!("mmCIF invalid Cartn_z '{}'", row[iz]))
                    })?;

                    let b_factor = match col_b.map(|i| row[i]).filter(|s| !cif_missing(s)) {
                        Some(s) => s.parse::<f64>().map_err(|_| {
                            ProteinError::MalformedRecord(format!("mmCIF invalid B_iso_or_equiv '{s}'"))
                        })?,
                        None => 0.0,
                    };

                    let element = match col_elem.map(|i| row[i]).filter(|s| !cif_missing(s)) {
                        Some(s) => Element::from_symbol(s),
                        None => Element::infer_from_atom_name(atom_name, is_hetatm),
                    };

                    builder.push_atom(
                        chain_id,
                        res_name,
                        seq_num,
                        ins_code,
                        atom_name,
                        alt_loc,
                        [x, y, z],
                        b_factor,
                        element,
                        is_hetatm,
                    )?;
                }
            } else if first_tag.starts_with("_struct_conf.") {
                let mut col_type = None;
                let mut col_beg_chain = None;
                let mut col_beg_auth_chain = None;
                let mut col_beg_seq = None;
                let mut col_beg_auth_seq = None;
                let mut col_end_seq = None;
                let mut col_end_auth_seq = None;

                for (i, &tag) in tags.iter().enumerate() {
                    let f = tag.strip_prefix("_struct_conf.").unwrap_or("");
                    if f.eq_ignore_ascii_case("conf_type_id") {
                        col_type = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_label_asym_id") {
                        col_beg_chain = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_auth_asym_id") {
                        col_beg_auth_chain = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_label_seq_id") {
                        col_beg_seq = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_auth_seq_id") {
                        col_beg_auth_seq = Some(i);
                    } else if f.eq_ignore_ascii_case("end_label_seq_id") {
                        col_end_seq = Some(i);
                    } else if f.eq_ignore_ascii_case("end_auth_seq_id") {
                        col_end_auth_seq = Some(i);
                    }
                }

                let mut row: Vec<&str> = Vec::with_capacity(ncols);
                while let Some(peek) = tok.peek_token() {
                    if is_cif_control_or_tag(peek) {
                        break;
                    }
                    row.clear();
                    for _ in 0..ncols {
                        match tok.next_token() {
                            Some(v) => row.push(v),
                            None => break,
                        }
                    }
                    if row.len() < ncols {
                        break;
                    }
                    let ctype = col_type.map(|i| row[i]).unwrap_or("");
                    if !ctype.to_ascii_uppercase().starts_with("HELX") {
                        continue;
                    }
                    let ss = if ctype.to_ascii_uppercase().contains("3T") {
                        SecondaryStructure::Helix310
                    } else {
                        SecondaryStructure::AlphaHelix
                    };
                    let chain = col_beg_auth_chain
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_beg_chain.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .unwrap_or("A");
                    let beg = col_beg_auth_seq
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_beg_seq.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .and_then(|s| s.parse::<i32>().ok());
                    let end = col_end_auth_seq
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_end_seq.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .and_then(|s| s.parse::<i32>().ok());
                    if let (Some(start_seq), Some(end_seq)) = (beg, end) {
                        builder.push_header_ss(HeaderSsSpan {
                            chain_id: chain.to_string(),
                            start_seq,
                            end_seq,
                            ss,
                        })?;
                    }
                }
            } else if first_tag.starts_with("_struct_sheet_range.") {
                let mut col_beg_chain = None;
                let mut col_beg_auth_chain = None;
                let mut col_beg_seq = None;
                let mut col_beg_auth_seq = None;
                let mut col_end_seq = None;
                let mut col_end_auth_seq = None;

                for (i, &tag) in tags.iter().enumerate() {
                    let f = tag.strip_prefix("_struct_sheet_range.").unwrap_or("");
                    if f.eq_ignore_ascii_case("beg_label_asym_id") {
                        col_beg_chain = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_auth_asym_id") {
                        col_beg_auth_chain = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_label_seq_id") {
                        col_beg_seq = Some(i);
                    } else if f.eq_ignore_ascii_case("beg_auth_seq_id") {
                        col_beg_auth_seq = Some(i);
                    } else if f.eq_ignore_ascii_case("end_label_seq_id") {
                        col_end_seq = Some(i);
                    } else if f.eq_ignore_ascii_case("end_auth_seq_id") {
                        col_end_auth_seq = Some(i);
                    }
                }

                let mut row: Vec<&str> = Vec::with_capacity(ncols);
                while let Some(peek) = tok.peek_token() {
                    if is_cif_control_or_tag(peek) {
                        break;
                    }
                    row.clear();
                    for _ in 0..ncols {
                        match tok.next_token() {
                            Some(v) => row.push(v),
                            None => break,
                        }
                    }
                    if row.len() < ncols {
                        break;
                    }
                    let chain = col_beg_auth_chain
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_beg_chain.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .unwrap_or("A");
                    let beg = col_beg_auth_seq
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_beg_seq.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .and_then(|s| s.parse::<i32>().ok());
                    let end = col_end_auth_seq
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_end_seq.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .and_then(|s| s.parse::<i32>().ok());
                    if let (Some(start_seq), Some(end_seq)) = (beg, end) {
                        builder.push_header_ss(HeaderSsSpan {
                            chain_id: chain.to_string(),
                            start_seq,
                            end_seq,
                            ss: SecondaryStructure::BetaStrand,
                        })?;
                    }
                }
            } else {
                // Skip unrelated loop data tokens until next tag/control keyword
                while let Some(peek) = tok.peek_token() {
                    if is_cif_control_or_tag(peek) {
                        break;
                    }
                    let _ = tok.next_token();
                }
            }
        } else if t.starts_with("_struct_conf.") {
            if let Some(val) = tok.next_token() {
                if let Some(f) = t.strip_prefix("_struct_conf.") {
                    single_conf.insert(f.to_ascii_lowercase(), val.to_string());
                }
            }
        } else if t.starts_with("_struct_sheet_range.") {
            if let Some(val) = tok.next_token() {
                if let Some(f) = t.strip_prefix("_struct_sheet_range.") {
                    single_sheet.insert(f.to_ascii_lowercase(), val.to_string());
                }
            }
        } else if t.starts_with('_') {
            // Skip single key-value pair
            let _ = tok.next_token();
        }
    }

    // Flush single-row _struct_conf if present
    if !single_conf.is_empty() {
        let ctype = single_conf
            .get("conf_type_id")
            .map(String::as_str)
            .unwrap_or("");
        if ctype.to_ascii_uppercase().starts_with("HELX") {
            let ss = if ctype.to_ascii_uppercase().contains("3T") {
                SecondaryStructure::Helix310
            } else {
                SecondaryStructure::AlphaHelix
            };
            let chain = single_conf
                .get("beg_auth_asym_id")
                .filter(|s| !cif_missing(s))
                .or_else(|| single_conf.get("beg_label_asym_id").filter(|s| !cif_missing(s)))
                .map(String::as_str)
                .unwrap_or("A");
            let beg = single_conf
                .get("beg_auth_seq_id")
                .filter(|s| !cif_missing(s))
                .or_else(|| single_conf.get("beg_label_seq_id").filter(|s| !cif_missing(s)))
                .and_then(|s| s.parse::<i32>().ok());
            let end = single_conf
                .get("end_auth_seq_id")
                .filter(|s| !cif_missing(s))
                .or_else(|| single_conf.get("end_label_seq_id").filter(|s| !cif_missing(s)))
                .and_then(|s| s.parse::<i32>().ok());
            if let (Some(start_seq), Some(end_seq)) = (beg, end) {
                builder.push_header_ss(HeaderSsSpan {
                    chain_id: chain.to_string(),
                    start_seq,
                    end_seq,
                    ss,
                })?;
            }
        }
    }

    // Flush single-row _struct_sheet_range if present
    if !single_sheet.is_empty() {
        let chain = single_sheet
            .get("beg_auth_asym_id")
            .filter(|s| !cif_missing(s))
            .or_else(|| single_sheet.get("beg_label_asym_id").filter(|s| !cif_missing(s)))
            .map(String::as_str)
            .unwrap_or("A");
        let beg = single_sheet
            .get("beg_auth_seq_id")
            .filter(|s| !cif_missing(s))
            .or_else(|| single_sheet.get("beg_label_seq_id").filter(|s| !cif_missing(s)))
            .and_then(|s| s.parse::<i32>().ok());
        let end = single_sheet
            .get("end_auth_seq_id")
            .filter(|s| !cif_missing(s))
            .or_else(|| single_sheet.get("end_label_seq_id").filter(|s| !cif_missing(s)))
            .and_then(|s| s.parse::<i32>().ok());
        if let (Some(start_seq), Some(end_seq)) = (beg, end) {
            builder.push_header_ss(HeaderSsSpan {
                chain_id: chain.to_string(),
                start_seq,
                end_seq,
                ss: SecondaryStructure::BetaStrand,
            })?;
        }
    }

    Ok(builder.finish())
}

#[inline]
fn scaled_hypot3(x: f64, y: f64, z: f64) -> f64 {
    let m = x.abs().max(y.abs()).max(z.abs());
    if m == 0.0 {
        return 0.0;
    }
    if !m.is_finite() {
        return f64::INFINITY;
    }
    let sx = x / m;
    let sy = y / m;
    let sz = z / m;
    m * (sx * sx + sy * sy + sz * sz).sqrt()
}

fn center_structure(structure: &mut Structure) -> Result<(), ProteinError> {
    let mut centroid = [0.0f64; 3];
    let mut count = 0usize;
    for a in &structure.atoms {
        if !a.is_hetatm && a.element != Element::H {
            count += 1;
            let inv = 1.0 / count as f64;
            centroid[0] += (a.pos[0] - centroid[0]) * inv;
            centroid[1] += (a.pos[1] - centroid[1]) * inv;
            centroid[2] += (a.pos[2] - centroid[2]) * inv;
        }
    }
    if count == 0 {
        for a in &structure.atoms {
            count += 1;
            let inv = 1.0 / count as f64;
            centroid[0] += (a.pos[0] - centroid[0]) * inv;
            centroid[1] += (a.pos[1] - centroid[1]) * inv;
            centroid[2] += (a.pos[2] - centroid[2]) * inv;
        }
    }
    if count == 0 {
        return Err(ProteinError::NoAtoms);
    }
    if !(centroid[0].is_finite() && centroid[1].is_finite() && centroid[2].is_finite()) {
        return Err(ProteinError::NonFinite("structure centroid".into()));
    }

    let mut max_r = 0.0f64;
    for a in &mut structure.atoms {
        a.pos[0] -= centroid[0];
        a.pos[1] -= centroid[1];
        a.pos[2] -= centroid[2];
        if !(a.pos[0].is_finite() && a.pos[1].is_finite() && a.pos[2].is_finite()) {
            return Err(ProteinError::NonFinite("centered atom coordinates".into()));
        }
        let r = scaled_hypot3(a.pos[0], a.pos[1], a.pos[2]);
        if !r.is_finite() {
            return Err(ProteinError::NonFinite("structure bounding_radius".into()));
        }
        if r > max_r {
            max_r = r;
        }
    }
    for r in &mut structure.residues {
        for p in [&mut r.n, &mut r.ca, &mut r.c, &mut r.o, &mut r.h]
            .into_iter()
            .flatten()
        {
            p[0] -= centroid[0];
            p[1] -= centroid[1];
            p[2] -= centroid[2];
            if !(p[0].is_finite() && p[1].is_finite() && p[2].is_finite()) {
                return Err(ProteinError::NonFinite(
                    "centered residue coordinates".into(),
                ));
            }
        }
    }

    let br = max_r.max(1.0);
    if !br.is_finite() {
        return Err(ProteinError::NonFinite("structure bounding_radius".into()));
    }
    structure.centroid = centroid;
    structure.bounding_radius = br;
    Ok(())
}
