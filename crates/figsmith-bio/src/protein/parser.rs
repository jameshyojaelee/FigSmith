//! Fast zero-copy PDB and mmCIF structural parser with safety caps and
//! bounding-sphere centering.

use std::collections::{HashMap, HashSet};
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
    PiHelix,
    BetaStrand,
    #[default]
    Coil,
}

impl SecondaryStructure {
    /// Returns true for alpha, 3_10, or pi helices.
    #[inline]
    pub fn is_helix(self) -> bool {
        matches!(self, Self::AlphaHelix | Self::Helix310 | Self::PiHelix)
    }
}

/// Polymeric class of a residue.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PolymerKind {
    #[default]
    Protein,
    NucleicAcid,
}

/// Returns true if a residue name is a standard or modified DNA/RNA nucleotide.
pub fn is_nucleic_acid_res_name(name: &str) -> bool {
    let s = name.trim();
    matches!(
        s.to_ascii_uppercase().as_str(),
        "A" | "C"
            | "G"
            | "U"
            | "I"
            | "T"
            | "DA"
            | "DC"
            | "DG"
            | "DT"
            | "DI"
            | "DU"
            | "ADE"
            | "CYT"
            | "GUA"
            | "URA"
            | "THY"
            | "PSU"
            | "5MC"
            | "2MG"
            | "7MG"
            | "H2U"
            | "M2G"
            | "OMC"
            | "OMG"
            | "OMU"
            | "4SU"
            | "1MA"
            | "5MU"
            | "T6A"
            | "A2M"
            | "G7M"
            | "M7G"
    )
}

/// Returns true if a `HETATM` residue name is a standard modified polymeric amino acid
/// that participates inline in polypeptide chains (e.g., selenomethionine `MSE`,
/// phosphoserine `SEP`, phosphothreonine `TPO`, phosphotyrosine `PTR`).
pub fn is_modified_amino_acid_res_name(name: &str) -> bool {
    let s = name.trim();
    matches!(
        s.to_ascii_uppercase().as_str(),
        "MSE"
            | "SEP"
            | "TPO"
            | "PTR"
            | "CSO"
            | "HYP"
            | "MLY"
            | "KCX"
            | "PCA"
            | "LLP"
            | "CME"
            | "CSD"
            | "OCS"
            | "M3L"
            | "ALY"
            | "FME"
            | "HIC"
            | "NEP"
            | "MLZ"
            | "CGU"
            | "CAS"
            | "CSS"
            | "SNC"
            | "SCH"
    )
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

    /// Per-element Bondi (1964) / Mantina et al. (2009) Van der Waals radius in Angstroms.
    pub fn vdw_radius_for_symbol(sym: &str, fallback: Element) -> f64 {
        match sym.trim().to_ascii_uppercase().as_str() {
            "H" | "D" => 1.20,
            "C" => 1.70,
            "N" => 1.55,
            "O" => 1.52,
            "F" => 1.47,
            "LI" => 1.82,
            "NA" => 2.27,
            "MG" => 1.73,
            "P" => 1.80,
            "S" => 1.80,
            "CL" => 1.75,
            "K" => 2.75,
            "CA" => 2.31,
            "MN" => 1.97,
            "FE" => 1.94,
            "CO" => 1.92,
            "NI" => 1.63,
            "CU" => 1.40,
            "ZN" => 1.39,
            "SE" => 1.90,
            "BR" => 1.85,
            "CD" => 1.58,
            "I" => 1.98,
            "PT" => 1.75,
            "AU" => 1.66,
            "HG" => 1.55,
            _ => fallback.vdw_radius(),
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

    /// Infer `(Element, vdw_radius_angstrom)` from explicit symbol or atom name.
    pub fn resolve_element_and_vdw(
        explicit_sym: Option<&str>,
        atom_name_raw: &str,
        is_hetatm: bool,
    ) -> (Self, f64) {
        if let Some(sym) = explicit_sym.map(str::trim).filter(|s| !s.is_empty()) {
            let elem = Element::from_symbol(sym);
            return (elem, Element::vdw_radius_for_symbol(sym, elem));
        }
        let elem = Element::infer_from_atom_name(atom_name_raw, is_hetatm);
        let trimmed = atom_name_raw.trim();
        let bytes = trimmed.as_bytes();
        let r = if is_hetatm
            && !atom_name_raw.starts_with(' ')
            && bytes.len() >= 2
            && bytes[0].is_ascii()
            && bytes[1].is_ascii()
        {
            if let Ok(two) = std::str::from_utf8(&bytes[..2]) {
                Element::vdw_radius_for_symbol(two, elem)
            } else {
                elem.vdw_radius()
            }
        } else {
            elem.vdw_radius()
        };
        (elem, r)
    }
}

/// One parsed atom (coordinates centered around structure centroid).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Atom {
    pub pos: [f64; 3],
    pub element: Element,
    /// Per-element Bondi/Mantina Van der Waals radius in Angstroms.
    pub vdw_radius: f64,
    pub atom_name: SmallName,
    pub chain_idx: u16,
    pub residue_idx: u32,
    pub b_factor: f64,
    pub occupancy: f64,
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
    pub polymer_kind: PolymerKind,
    pub is_modified: bool,
    pub n: Option<[f64; 3]>,
    pub ca: Option<[f64; 3]>,
    pub c: Option<[f64; 3]>,
    pub o: Option<[f64; 3]>,
    pub h: Option<[f64; 3]>,
    /// Nucleic-acid backbone atoms (populated for DNA/RNA nucleotides).
    pub p: Option<[f64; 3]>,
    pub c4p: Option<[f64; 3]>,
    pub c3p: Option<[f64; 3]>,
    pub c1p: Option<[f64; 3]>,
    pub o3p: Option<[f64; 3]>,
    pub b_factor: f64,
    pub b_factor_has_ca: bool,
    pub ss: SecondaryStructure,
    pub is_proline: bool,
}

impl Residue {
    /// Representative position for anchor ports and spatial indexing
    /// (`CA` for proteins, `C4'`/`P`/`C3'`/`C1'` for nucleic acids).
    #[inline]
    pub fn representative_pos(&self) -> Option<[f64; 3]> {
        match self.polymer_kind {
            PolymerKind::Protein => self.ca.or(self.c).or(self.n).or(self.o),
            PolymerKind::NucleicAcid => self
                .c4p
                .or(self.p)
                .or(self.c3p)
                .or(self.c1p)
                .or(self.o3p)
                .or(self.ca)
                .or(self.c)
                .or(self.n)
                .or(self.o),
        }
    }

    /// Primary nucleic-acid backbone guide atom (`C4'`, fallback `P`, `C3'`, `O3'`).
    #[inline]
    pub fn nucleic_backbone_pos(&self) -> Option<[f64; 3]> {
        self.c4p.or(self.p).or(self.c3p).or(self.o3p)
    }

    /// Canonical identifier like `"A:ARG175"` or `"A:ARG175A"` (with insertion code).
    pub fn canonical_id(&self) -> String {
        match self.ins_code {
            Some(ic) => format!("{}:{}{}{}", self.chain_id, self.res_name.as_str(), self.seq_num, ic),
            None => format!("{}:{}{}", self.chain_id, self.res_name.as_str(), self.seq_num),
        }
    }
}

/// One polypeptide or nucleic-acid chain.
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
    pub start_ins_code: Option<char>,
    pub end_seq: i32,
    pub end_ins_code: Option<char>,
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
    /// Apply header secondary structure spans (`HELIX`/`SHEET`) to matching protein residues
    /// in `O((H + R) log R)` time using per-chain insertion-code-aware sorted indices and
    /// path-compressed jump pointers. Returns true if at least one residue received a non-coil
    /// assignment.
    pub fn apply_header_ss(&mut self) -> bool {
        if self.header_ss.is_empty() || self.residues.is_empty() {
            return false;
        }

        #[inline]
        fn icode_key(ic: Option<char>) -> char {
            ic.map(|c| c.to_ascii_uppercase()).unwrap_or(' ')
        }

        // Index protein residues per chain sorted by `(seq_num, ins_code, residue_idx)`.
        let mut by_chain: HashMap<String, Vec<(i32, char, usize)>> =
            HashMap::with_capacity(self.chains.len().max(1));
        for (ridx, res) in self.residues.iter().enumerate() {
            if res.polymer_kind != PolymerKind::Protein {
                continue;
            }
            by_chain
                .entry(res.chain_id.clone())
                .or_default()
                .push((res.seq_num, icode_key(res.ins_code), ridx));
        }
        for list in by_chain.values_mut() {
            list.sort_unstable_by_key(|&(seq, ic, ridx)| (seq, ic, ridx));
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

        // Pass 1: AlphaHelix spans take precedence over Helix310/PiHelix/BetaStrand/Coil.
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
                let s_key = (span.start_seq, icode_key(span.start_ins_code));
                let e_key = (span.end_seq, icode_key(span.end_ins_code));
                let (lo, hi) = if s_key <= e_key {
                    (s_key, e_key)
                } else {
                    (e_key, s_key)
                };
                let idx_lo = chain_list.partition_point(|&(seq, ic, _)| (seq, ic) < lo);
                let idx_hi = chain_list.partition_point(|&(seq, ic, _)| (seq, ic) <= hi);
                let mut i = find_next(next, idx_lo);
                while i < idx_hi {
                    let ridx = chain_list[i].2;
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

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
struct HetAtomKey {
    chain_idx: usize,
    seq_num: i32,
    ins_code: Option<char>,
    res_name: SmallName,
    atom_name: SmallName,
}

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
struct HetResKey {
    chain_idx: usize,
    seq_num: i32,
    ins_code: Option<char>,
    res_name: SmallName,
}

#[derive(Default)]
struct HetBackboneCandidate {
    atom_indices: Vec<usize>,
    n: Option<[f64; 3]>,
    ca: Option<[f64; 3]>,
    c: Option<[f64; 3]>,
    o: Option<[f64; 3]>,
    h: Option<[f64; 3]>,
    b_factor: f64,
    b_factor_has_ca: bool,
}

#[inline]
fn alt_loc_rank(alt_loc: Option<char>) -> u16 {
    match alt_loc {
        None | Some(' ' | '.' | '?') => 0,
        Some('A' | 'a' | '1') => 1,
        Some(c) => 2 + (c.to_ascii_uppercase() as u16),
    }
}

#[inline]
fn alt_beats(cand_occ: f64, cand_rank: u16, best_occ: f64, best_rank: u16) -> bool {
    cand_occ > best_occ + 1e-4 || ((cand_occ - best_occ).abs() <= 1e-4 && cand_rank < best_rank)
}

struct StructureBuilder {
    format: StructureFormat,
    atoms: Vec<Atom>,
    residues: Vec<Residue>,
    header_ss: Vec<HeaderSsSpan>,
    chain_order: Vec<String>,
    chain_indices: HashMap<String, usize>,
    res_indices: HashMap<ResKey, usize>,
    /// Occupancy-aware altLoc deduplication per `(residue_idx, atom_name) -> (atom_idx, occ, rank)`.
    seen_atom: HashMap<(u32, SmallName), (usize, f64, u16)>,
    /// Occupancy-aware altLoc deduplication for HETATM records.
    seen_het_atom: HashMap<HetAtomKey, (usize, f64, u16)>,
    /// Track non-standard HETATM groups that may carry a covalent polypeptide backbone.
    het_candidates: HashMap<HetResKey, HetBackboneCandidate>,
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
            seen_het_atom: HashMap::new(),
            het_candidates: HashMap::new(),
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

    fn assign_residue_backbone_atom(
        res: &mut Residue,
        atom_name: SmallName,
        res_small: SmallName,
        pos: [f64; 3],
        b_factor: f64,
    ) {
        match atom_name.as_str() {
            "N" => res.n = Some(pos),
            "CA" => {
                res.ca = Some(pos);
                res.b_factor = b_factor;
                res.b_factor_has_ca = true;
                res.res_name = res_small;
                res.is_proline = res_small.eq_str("PRO");
            }
            "C" => res.c = Some(pos),
            "O" => res.o = Some(pos),
            "H" | "HN" => res.h = Some(pos),
            "P" => {
                res.p = Some(pos);
                if res.ca.is_none() {
                    res.polymer_kind = PolymerKind::NucleicAcid;
                }
                if !res.b_factor_has_ca {
                    res.b_factor = b_factor;
                }
            }
            "C4'" | "C4*" => {
                res.c4p = Some(pos);
                if res.ca.is_none() {
                    res.polymer_kind = PolymerKind::NucleicAcid;
                }
                res.b_factor = b_factor;
                res.b_factor_has_ca = true;
            }
            "C3'" | "C3*" => {
                res.c3p = Some(pos);
                if res.ca.is_none() {
                    res.polymer_kind = PolymerKind::NucleicAcid;
                }
            }
            "C1'" | "C1*" => {
                res.c1p = Some(pos);
                if res.ca.is_none() {
                    res.polymer_kind = PolymerKind::NucleicAcid;
                }
            }
            "O3'" | "O3*" => {
                res.o3p = Some(pos);
                if res.ca.is_none() {
                    res.polymer_kind = PolymerKind::NucleicAcid;
                }
            }
            _ => {
                if !res.b_factor_has_ca {
                    res.b_factor = b_factor;
                }
            }
        }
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
        occupancy: f64,
        b_factor: f64,
        element: Element,
        vdw_radius: f64,
        is_hetatm: bool,
    ) -> Result<(), ProteinError> {
        if !(pos[0].is_finite() && pos[1].is_finite() && pos[2].is_finite()) {
            return Err(ProteinError::NonFinite("atom coordinates".into()));
        }
        if !b_factor.is_finite() {
            return Err(ProteinError::NonFinite("B-factor / pLDDT".into()));
        }
        if !occupancy.is_finite() {
            return Err(ProteinError::NonFinite("atom occupancy".into()));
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
        let rank = alt_loc_rank(alt_loc);

        // Promote standard modified amino acids (MSE, SEP, TPO, PTR, CSO, HYP, MLY, KCX, PCA, LLP, ...)
        // inline as polymeric residues so they never shatter helices or chains.
        let promoted_modified = is_hetatm && is_modified_amino_acid_res_name(res_small.as_str());
        let treat_as_polymer = !is_hetatm || promoted_modified;

        if treat_as_polymer {
            let key = ResKey {
                chain_id: chain_clean.to_string(),
                seq_num,
                ins_code,
            };
            let residue_idx = if let Some(&ridx) = self.res_indices.get(&key) {
                ridx
            } else {
                if self.residues.len() >= MAX_RESIDUES {
                    return Err(ProteinError::LimitExceeded {
                        kind: "residues",
                        limit: MAX_RESIDUES,
                    });
                }
                let ridx = self.residues.len();
                let polymer_kind = if !promoted_modified && is_nucleic_acid_res_name(res_small.as_str()) {
                    PolymerKind::NucleicAcid
                } else {
                    PolymerKind::Protein
                };
                self.residues.push(Residue {
                    chain_idx,
                    chain_id: chain_clean.to_string(),
                    res_name: res_small,
                    seq_num,
                    ins_code,
                    polymer_kind,
                    is_modified: promoted_modified,
                    n: None,
                    ca: None,
                    c: None,
                    o: None,
                    h: None,
                    p: None,
                    c4p: None,
                    c3p: None,
                    c1p: None,
                    o3p: None,
                    b_factor,
                    b_factor_has_ca: false,
                    ss: SecondaryStructure::Coil,
                    is_proline: res_small.eq_str("PRO"),
                });
                self.res_indices.insert(key, ridx);
                ridx
            };

            let dedup_key = (residue_idx as u32, atom_name);
            if let Some(&(existing_idx, best_occ, best_rank)) = self.seen_atom.get(&dedup_key) {
                if alt_beats(occupancy, rank, best_occ, best_rank) {
                    self.seen_atom.insert(dedup_key, (existing_idx, occupancy, rank));
                    self.atoms[existing_idx] = Atom {
                        pos,
                        element,
                        vdw_radius,
                        atom_name,
                        chain_idx: chain_idx.min(u16::MAX as usize) as u16,
                        residue_idx: residue_idx as u32,
                        b_factor,
                        occupancy,
                        is_hetatm: false,
                    };
                    Self::assign_residue_backbone_atom(
                        &mut self.residues[residue_idx],
                        atom_name,
                        res_small,
                        pos,
                        b_factor,
                    );
                }
                return Ok(());
            }

            if self.atoms.len() >= MAX_ATOMS {
                return Err(ProteinError::LimitExceeded {
                    kind: "atoms",
                    limit: MAX_ATOMS,
                });
            }
            let atom_idx = self.atoms.len();
            self.seen_atom.insert(dedup_key, (atom_idx, occupancy, rank));
            Self::assign_residue_backbone_atom(
                &mut self.residues[residue_idx],
                atom_name,
                res_small,
                pos,
                b_factor,
            );

            self.atoms.push(Atom {
                pos,
                element,
                vdw_radius,
                atom_name,
                chain_idx: chain_idx.min(u16::MAX as usize) as u16,
                residue_idx: residue_idx as u32,
                b_factor,
                occupancy,
                is_hetatm: false,
            });
        } else {
            let het_key = HetAtomKey {
                chain_idx,
                seq_num,
                ins_code,
                res_name: res_small,
                atom_name,
            };
            let atom_idx = if let Some(&(existing_idx, best_occ, best_rank)) =
                self.seen_het_atom.get(&het_key)
            {
                if alt_beats(occupancy, rank, best_occ, best_rank) {
                    self.seen_het_atom
                        .insert(het_key, (existing_idx, occupancy, rank));
                    self.atoms[existing_idx] = Atom {
                        pos,
                        element,
                        vdw_radius,
                        atom_name,
                        chain_idx: chain_idx.min(u16::MAX as usize) as u16,
                        residue_idx: u32::MAX,
                        b_factor,
                        occupancy,
                        is_hetatm: true,
                    };
                    existing_idx
                } else {
                    return Ok(());
                }
            } else {
                if self.atoms.len() >= MAX_ATOMS {
                    return Err(ProteinError::LimitExceeded {
                        kind: "atoms",
                        limit: MAX_ATOMS,
                    });
                }
                let idx = self.atoms.len();
                self.seen_het_atom.insert(het_key, (idx, occupancy, rank));
                self.atoms.push(Atom {
                    pos,
                    element,
                    vdw_radius,
                    atom_name,
                    chain_idx: chain_idx.min(u16::MAX as usize) as u16,
                    residue_idx: u32::MAX,
                    b_factor,
                    occupancy,
                    is_hetatm: true,
                });
                idx
            };

            // Track non-water HETATM residues carrying backbone atoms for possible covalent promotion.
            if !res_small.eq_str("HOH") && !res_small.eq_str("WAT") && !res_small.eq_str("DOD") {
                let hres_key = HetResKey {
                    chain_idx,
                    seq_num,
                    ins_code,
                    res_name: res_small,
                };
                let cand = self.het_candidates.entry(hres_key).or_default();
                if !cand.atom_indices.contains(&atom_idx) {
                    cand.atom_indices.push(atom_idx);
                }
                match atom_name.as_str() {
                    "N" => cand.n = Some(pos),
                    "CA" => {
                        cand.ca = Some(pos);
                        cand.b_factor = b_factor;
                        cand.b_factor_has_ca = true;
                    }
                    "C" => cand.c = Some(pos),
                    "O" => cand.o = Some(pos),
                    "H" | "HN" => cand.h = Some(pos),
                    _ => {
                        if !cand.b_factor_has_ca {
                            cand.b_factor = b_factor;
                        }
                    }
                }
            }
        }
        Ok(())
    }

    fn finish(mut self) -> Structure {
        // Promote any non-standard HETATM residue carrying complete backbone (N, CA, C, O)
        // that is covalently peptide-bonded (C-N <= 2.5 Å) to a protein residue in the same chain.
        let mut promoted_hets: Vec<(HetResKey, HetBackboneCandidate)> = Vec::new();
        for (hkey, cand) in std::mem::take(&mut self.het_candidates) {
            if let (Some(n_pos), Some(_ca), Some(c_pos), Some(_o)) =
                (cand.n, cand.ca, cand.c, cand.o)
            {
                let res_key = ResKey {
                    chain_id: self.chain_order[hkey.chain_idx].clone(),
                    seq_num: hkey.seq_num,
                    ins_code: hkey.ins_code,
                };
                if self.res_indices.contains_key(&res_key) {
                    continue;
                }
                let covalently_linked = self.residues.iter().any(|r| {
                    if r.chain_idx != hkey.chain_idx || r.polymer_kind != PolymerKind::Protein {
                        return false;
                    }
                    let d_prev = r.c.map(|rc| {
                        scaled_hypot3(rc[0] - n_pos[0], rc[1] - n_pos[1], rc[2] - n_pos[2])
                    });
                    let d_next = r.n.map(|rn| {
                        scaled_hypot3(c_pos[0] - rn[0], c_pos[1] - rn[1], c_pos[2] - rn[2])
                    });
                    d_prev.is_some_and(|d| d <= 2.5) || d_next.is_some_and(|d| d <= 2.5)
                });
                if covalently_linked && self.residues.len() + promoted_hets.len() < MAX_RESIDUES {
                    promoted_hets.push((hkey, cand));
                }
            }
        }
        for (hkey, cand) in promoted_hets {
            let ridx = self.residues.len();
            let chain_id = self.chain_order[hkey.chain_idx].clone();
            self.residues.push(Residue {
                chain_idx: hkey.chain_idx,
                chain_id,
                res_name: hkey.res_name,
                seq_num: hkey.seq_num,
                ins_code: hkey.ins_code,
                polymer_kind: PolymerKind::Protein,
                is_modified: true,
                n: cand.n,
                ca: cand.ca,
                c: cand.c,
                o: cand.o,
                h: cand.h,
                p: None,
                c4p: None,
                c3p: None,
                c1p: None,
                o3p: None,
                b_factor: cand.b_factor,
                b_factor_has_ca: cand.b_factor_has_ca,
                ss: SecondaryStructure::Coil,
                is_proline: hkey.res_name.eq_str("PRO"),
            });
            for aidx in cand.atom_indices {
                self.atoms[aidx].is_hetatm = false;
                self.atoms[aidx].residue_idx = ridx as u32;
            }
        }

        // Group residues contiguously by chain while preserving encounter order within each chain
        // (inserting any promoted covalent HETATM residues at their sequence-ordered slot).
        let num_chains = self.chain_order.len();
        let mut per_chain: Vec<Vec<(usize, Residue)>> = vec![Vec::new(); num_chains];
        let mut late_promoted: Vec<Vec<(usize, Residue)>> = vec![Vec::new(); num_chains];
        for (old_idx, res) in self.residues.into_iter().enumerate() {
            let cidx = res.chain_idx;
            if res.is_modified && !is_modified_amino_acid_res_name(res.res_name.as_str()) {
                late_promoted[cidx].push((old_idx, res));
            } else {
                per_chain[cidx].push((old_idx, res));
            }
        }
        for cidx in 0..num_chains {
            for (old_idx, res) in late_promoted[cidx].drain(..) {
                let target = (res.seq_num, res.ins_code.map(|c| c.to_ascii_uppercase()).unwrap_or(' '));
                let pos = per_chain[cidx]
                    .iter()
                    .position(|(_, r)| {
                        (r.seq_num, r.ins_code.map(|c| c.to_ascii_uppercase()).unwrap_or(' '))
                            > target
                    })
                    .unwrap_or(per_chain[cidx].len());
                per_chain[cidx].insert(pos, (old_idx, res));
            }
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

fn synthetic_chain_id(idx: usize, used: &HashSet<String>) -> String {
    let mut k = idx;
    loop {
        let cand = if k < 26 {
            ((b'A' + k as u8) as char).to_string()
        } else {
            format!("C{}", k - 25)
        };
        if !used.contains(&cand) {
            return cand;
        }
        k += 1;
    }
}

fn parse_pdb_icode(b: &[u8], col_idx: usize) -> Option<char> {
    b.get(col_idx)
        .copied()
        .filter(|&c| c != b' ' && c.is_ascii_alphanumeric())
        .map(|c| c as char)
}

fn helix_class_to_ss(hclass: i32) -> SecondaryStructure {
    match hclass {
        5 => SecondaryStructure::Helix310,
        3 => SecondaryStructure::PiHelix,
        _ => SecondaryStructure::AlphaHelix,
    }
}

fn parse_pdb(input: &str) -> Result<Structure, ProteinError> {
    let mut builder = StructureBuilder::new(StructureFormat::Pdb);
    let mut parsed_any_atom = false;
    let mut explicit_chains: HashSet<String> = HashSet::new();
    let mut blank_chain_seg: usize = 0;
    let mut saw_blank_chain_atom = false;
    let mut current_blank_chain_id: Option<String> = None;

    for (line_no, raw_line) in input.lines().enumerate() {
        let line = raw_line.trim_end_matches('\r');
        let b = line.as_bytes();
        if b.len() < 3 {
            continue;
        }
        if b.starts_with(b"TER") && (b.len() == 3 || b[3].is_ascii_whitespace()) {
            if saw_blank_chain_atom {
                blank_chain_seg += 1;
                saw_blank_chain_atom = false;
                current_blank_chain_id = None;
            }
            continue;
        }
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
                    let start_ins_code = parse_pdb_icode(b, 25);
                    let end_ins_code = parse_pdb_icode(b, 37);
                    let hclass = col_slice_opt(b, 38, 40)
                        .and_then(|s| s.trim().parse::<i32>().ok())
                        .unwrap_or(1);
                    let ss = helix_class_to_ss(hclass);
                    let chain_id = if chain.trim().is_empty() {
                        "A".to_string()
                    } else {
                        chain.trim().to_string()
                    };
                    builder.push_header_ss(HeaderSsSpan {
                        chain_id,
                        start_seq,
                        start_ins_code,
                        end_seq,
                        end_ins_code,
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
                    let start_ins_code = parse_pdb_icode(b, 26);
                    let end_ins_code = parse_pdb_icode(b, 37);
                    let chain_id = if chain.trim().is_empty() {
                        "A".to_string()
                    } else {
                        chain.trim().to_string()
                    };
                    builder.push_header_ss(HeaderSsSpan {
                        chain_id,
                        start_seq,
                        start_ins_code,
                        end_seq,
                        end_ins_code,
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
        let raw_chain = col_slice(b, 21, 22).unwrap_or(" ").trim();
        let chain_id_owned: String = if raw_chain.is_empty() {
            if is_atom {
                saw_blank_chain_atom = true;
            }
            if let Some(ref cid) = current_blank_chain_id {
                cid.clone()
            } else {
                let cid = synthetic_chain_id(blank_chain_seg, &explicit_chains);
                current_blank_chain_id = Some(cid.clone());
                cid
            }
        } else {
            explicit_chains.insert(raw_chain.to_string());
            raw_chain.to_string()
        };
        let seq_num = col_slice(b, 22, 26)
            .and_then(|s| s.trim().parse::<i32>().ok())
            .ok_or_else(|| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid resSeq", line_no + 1))
            })?;
        let ins_code = parse_pdb_icode(b, 26);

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

        let occupancy = match col_slice_opt(b, 54, 60).map(str::trim) {
            Some(s) if !s.is_empty() => s.parse::<f64>().unwrap_or(1.0),
            _ => 1.0,
        };

        let b_factor = match col_slice_opt(b, 60, 66).map(str::trim) {
            Some(s) if !s.is_empty() => s.parse::<f64>().map_err(|_| {
                ProteinError::MalformedRecord(format!("PDB line {} invalid B-factor", line_no + 1))
            })?,
            _ => 0.0,
        };

        let (element, vdw_radius) =
            Element::resolve_element_and_vdw(col_slice_opt(b, 76, 78), atom_name_raw, is_hetatm);

        builder.push_atom(
            &chain_id_owned,
            res_name,
            seq_num,
            ins_code,
            atom_name_raw,
            alt_loc,
            [x, y, z],
            occupancy,
            b_factor,
            element,
            vdw_radius,
            is_hetatm,
        )?;
        parsed_any_atom = true;
    }

    Ok(builder.finish())
}

/// Quote-aware STAR / mmCIF token.
#[derive(Debug, Clone, Copy)]
struct CifToken<'a> {
    text: &'a str,
    quoted: bool,
}

/// Zero-copy STAR / mmCIF tokenizer preserving quote provenance.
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

    fn next_token(&mut self) -> Option<CifToken<'a>> {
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
                    return Some(CifToken {
                        text: tok,
                        quoted: true,
                    });
                }
                self.pos += 1;
            }
            return Some(CifToken {
                text: &self.src[start..len],
                quoted: true,
            });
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
                    return Some(CifToken {
                        text: tok,
                        quoted: true,
                    });
                }
                self.pos += 1;
            }
            return Some(CifToken {
                text: &self.src[start..len],
                quoted: true,
            });
        }

        // Unquoted token
        let start = self.pos;
        while self.pos < len && !self.bytes[self.pos].is_ascii_whitespace() {
            self.pos += 1;
        }
        Some(CifToken {
            text: &self.src[start..self.pos],
            quoted: false,
        })
    }

    fn peek_token(&self) -> Option<CifToken<'a>> {
        let mut clone = CifTokenizer {
            src: self.src,
            bytes: self.bytes,
            pos: self.pos,
        };
        clone.next_token()
    }
}

#[inline]
fn is_cif_data_block(tok: CifToken<'_>) -> bool {
    !tok.quoted && tok.text.len() >= 5 && tok.text[..5].eq_ignore_ascii_case("data_")
}

#[inline]
fn is_cif_control_or_tag(tok: CifToken<'_>) -> bool {
    if tok.quoted {
        return false;
    }
    let t = tok.text;
    t.starts_with('_')
        || t.eq_ignore_ascii_case("loop_")
        || (t.len() >= 5 && t[..5].eq_ignore_ascii_case("data_"))
        || (t.len() >= 5 && t[..5].eq_ignore_ascii_case("save_"))
        || t.eq_ignore_ascii_case("stop_")
        || t.eq_ignore_ascii_case("global_")
}

#[inline]
fn cif_missing(tok: &str) -> bool {
    tok == "." || tok == "?"
}

fn cif_helix_ss(ctype: &str, helix_class: Option<&str>) -> SecondaryStructure {
    if let Some(hc) = helix_class.filter(|s| !cif_missing(s)) {
        if let Ok(cls) = hc.trim().parse::<i32>() {
            return helix_class_to_ss(cls);
        }
    }
    let up = ctype.to_ascii_uppercase();
    if up.contains("3T") {
        SecondaryStructure::Helix310
    } else if up.contains("PI") {
        SecondaryStructure::PiHelix
    } else {
        SecondaryStructure::AlphaHelix
    }
}

fn parse_mmcif(input: &str) -> Result<Structure, ProteinError> {
    let mut builder = StructureBuilder::new(StructureFormat::MmCif);
    let mut tok = CifTokenizer::new(input);
    let mut first_model: Option<String> = None;

    // Single-row (non-loop) accumulators for _struct_conf and _struct_sheet_range
    let mut single_conf: HashMap<String, String> = HashMap::new();
    let mut single_sheet: HashMap<String, String> = HashMap::new();

    while let Some(t) = tok.next_token() {
        // Stop on a second data_ block once we have parsed atoms in the first block.
        if is_cif_data_block(t) {
            if !builder.atoms.is_empty() {
                break;
            }
            continue;
        }
        if t.quoted {
            continue;
        }
        if t.text.eq_ignore_ascii_case("loop_") {
            let mut tags: Vec<&str> = Vec::new();
            while let Some(next) = tok.peek_token() {
                if !next.quoted && next.text.starts_with('_') {
                    tags.push(tok.next_token().unwrap().text);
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
                let mut col_occ = None;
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
                    } else if field.eq_ignore_ascii_case("occupancy") {
                        col_occ = Some(i);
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
                            Some(v) => row.push(v.text),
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
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_atom.map(|i| row[i]).filter(|s| !cif_missing(s)))
                        .ok_or_else(|| {
                            ProteinError::MalformedRecord(
                                "mmCIF _atom_site row missing both auth_atom_id and label_atom_id"
                                    .into(),
                            )
                        })?;
                    let res_name = col_auth_comp
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .or_else(|| col_comp.map(|i| row[i]).filter(|s| !cif_missing(s)))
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
                        .and_then(|s| s.chars().next())
                        .filter(|c| c.is_ascii_alphanumeric());

                    let x = row[ix].parse::<f64>().map_err(|_| {
                        ProteinError::MalformedRecord(format!("mmCIF invalid Cartn_x '{}'", row[ix]))
                    })?;
                    let y = row[iy].parse::<f64>().map_err(|_| {
                        ProteinError::MalformedRecord(format!("mmCIF invalid Cartn_y '{}'", row[iy]))
                    })?;
                    let z = row[iz].parse::<f64>().map_err(|_| {
                        ProteinError::MalformedRecord(format!("mmCIF invalid Cartn_z '{}'", row[iz]))
                    })?;

                    let occupancy = match col_occ.map(|i| row[i]).filter(|s| !cif_missing(s)) {
                        Some(s) => s.parse::<f64>().unwrap_or(1.0),
                        None => 1.0,
                    };

                    let b_factor = match col_b.map(|i| row[i]).filter(|s| !cif_missing(s)) {
                        Some(s) => s.parse::<f64>().map_err(|_| {
                            ProteinError::MalformedRecord(format!("mmCIF invalid B_iso_or_equiv '{s}'"))
                        })?,
                        None => 0.0,
                    };

                    let elem_sym = col_elem.map(|i| row[i]).filter(|s| !cif_missing(s));
                    let (element, vdw_radius) =
                        Element::resolve_element_and_vdw(elem_sym, atom_name, is_hetatm);

                    builder.push_atom(
                        chain_id,
                        res_name,
                        seq_num,
                        ins_code,
                        atom_name,
                        alt_loc,
                        [x, y, z],
                        occupancy,
                        b_factor,
                        element,
                        vdw_radius,
                        is_hetatm,
                    )?;
                }
            } else if first_tag.starts_with("_struct_conf.") {
                let mut col_type = None;
                let mut col_hclass = None;
                let mut col_beg_chain = None;
                let mut col_beg_auth_chain = None;
                let mut col_beg_seq = None;
                let mut col_beg_auth_seq = None;
                let mut col_end_seq = None;
                let mut col_end_auth_seq = None;
                let mut col_beg_ins = None;
                let mut col_end_ins = None;

                for (i, &tag) in tags.iter().enumerate() {
                    let f = tag.strip_prefix("_struct_conf.").unwrap_or("");
                    if f.eq_ignore_ascii_case("conf_type_id") {
                        col_type = Some(i);
                    } else if f.eq_ignore_ascii_case("pdbx_PDB_helix_class") {
                        col_hclass = Some(i);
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
                    } else if f.eq_ignore_ascii_case("pdbx_beg_PDB_ins_code") {
                        col_beg_ins = Some(i);
                    } else if f.eq_ignore_ascii_case("pdbx_end_PDB_ins_code") {
                        col_end_ins = Some(i);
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
                            Some(v) => row.push(v.text),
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
                    let ss = cif_helix_ss(ctype, col_hclass.map(|i| row[i]));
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
                    let start_ins_code = col_beg_ins
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .and_then(|s| s.chars().next())
                        .filter(|c| c.is_ascii_alphanumeric());
                    let end_ins_code = col_end_ins
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .and_then(|s| s.chars().next())
                        .filter(|c| c.is_ascii_alphanumeric());
                    if let (Some(start_seq), Some(end_seq)) = (beg, end) {
                        builder.push_header_ss(HeaderSsSpan {
                            chain_id: chain.to_string(),
                            start_seq,
                            start_ins_code,
                            end_seq,
                            end_ins_code,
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
                let mut col_beg_ins = None;
                let mut col_end_ins = None;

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
                    } else if f.eq_ignore_ascii_case("pdbx_beg_PDB_ins_code") {
                        col_beg_ins = Some(i);
                    } else if f.eq_ignore_ascii_case("pdbx_end_PDB_ins_code") {
                        col_end_ins = Some(i);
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
                            Some(v) => row.push(v.text),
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
                    let start_ins_code = col_beg_ins
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .and_then(|s| s.chars().next())
                        .filter(|c| c.is_ascii_alphanumeric());
                    let end_ins_code = col_end_ins
                        .map(|i| row[i])
                        .filter(|s| !cif_missing(s))
                        .and_then(|s| s.chars().next())
                        .filter(|c| c.is_ascii_alphanumeric());
                    if let (Some(start_seq), Some(end_seq)) = (beg, end) {
                        builder.push_header_ss(HeaderSsSpan {
                            chain_id: chain.to_string(),
                            start_seq,
                            start_ins_code,
                            end_seq,
                            end_ins_code,
                            ss: SecondaryStructure::BetaStrand,
                        })?;
                    }
                }
            } else {
                // Skip unrelated loop data tokens until next unquoted tag/control keyword
                while let Some(peek) = tok.peek_token() {
                    if is_cif_control_or_tag(peek) {
                        break;
                    }
                    let _ = tok.next_token();
                }
            }
        } else if t.text.starts_with("_struct_conf.") {
            if let Some(val) = tok.next_token() {
                if let Some(f) = t.text.strip_prefix("_struct_conf.") {
                    single_conf.insert(f.to_ascii_lowercase(), val.text.to_string());
                }
            }
        } else if t.text.starts_with("_struct_sheet_range.") {
            if let Some(val) = tok.next_token() {
                if let Some(f) = t.text.strip_prefix("_struct_sheet_range.") {
                    single_sheet.insert(f.to_ascii_lowercase(), val.text.to_string());
                }
            }
        } else if t.text.starts_with('_') {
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
            let ss = cif_helix_ss(
                ctype,
                single_conf.get("pdbx_pdb_helix_class").map(String::as_str),
            );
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
            let start_ins_code = single_conf
                .get("pdbx_beg_pdb_ins_code")
                .filter(|s| !cif_missing(s))
                .and_then(|s| s.chars().next())
                .filter(|c| c.is_ascii_alphanumeric());
            let end_ins_code = single_conf
                .get("pdbx_end_pdb_ins_code")
                .filter(|s| !cif_missing(s))
                .and_then(|s| s.chars().next())
                .filter(|c| c.is_ascii_alphanumeric());
            if let (Some(start_seq), Some(end_seq)) = (beg, end) {
                builder.push_header_ss(HeaderSsSpan {
                    chain_id: chain.to_string(),
                    start_seq,
                    start_ins_code,
                    end_seq,
                    end_ins_code,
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
        let start_ins_code = single_sheet
            .get("pdbx_beg_pdb_ins_code")
            .filter(|s| !cif_missing(s))
            .and_then(|s| s.chars().next())
            .filter(|c| c.is_ascii_alphanumeric());
        let end_ins_code = single_sheet
            .get("pdbx_end_pdb_ins_code")
            .filter(|s| !cif_missing(s))
            .and_then(|s| s.chars().next())
            .filter(|c| c.is_ascii_alphanumeric());
        if let (Some(start_seq), Some(end_seq)) = (beg, end) {
            builder.push_header_ss(HeaderSsSpan {
                chain_id: chain.to_string(),
                start_seq,
                start_ins_code,
                end_seq,
                end_ins_code,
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
        for p in [
            &mut r.n,
            &mut r.ca,
            &mut r.c,
            &mut r.o,
            &mut r.h,
            &mut r.p,
            &mut r.c4p,
            &mut r.c3p,
            &mut r.c1p,
            &mut r.o3p,
        ]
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
