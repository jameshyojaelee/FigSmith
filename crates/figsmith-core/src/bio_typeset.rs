//! Deterministic Scientific Nomenclature Auto-Typesetter (`BioTypesetLexer`),
//! weight-compensated sub/superscript metrics, and optical ink-box panel badge alignment.
//!
//! Pure Rust, zero external dependencies beyond `figsmith-core`'s existing stack; builds
//! identically on native targets and `wasm32-unknown-unknown`.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

use crate::schema::{Baseline, Paint, Run, MM_PER_PT};

/// True typographic minus sign (`U+2212`), matching `+` width and crossbar height.
pub const UNICODE_MINUS: char = '\u{2212}';
/// True typographic multiplication sign (`U+00D7`).
pub const UNICODE_TIMES: char = '\u{00D7}';
/// Unicode thin space (`U+2009`, ~0.167 em) placed between numeric values and SI units.
pub const UNICODE_THIN_SPACE: char = '\u{2009}';
/// Unicode micro sign (`U+00B5`).
pub const UNICODE_MICRO: char = '\u{00B5}';

/// Weight-compensated sub/superscript font size multiplier (`0.74×`).
pub const SUB_SUP_SCALE: f64 = 0.74;
/// Optical stem-weight stroke dilation compensation for scaled sub/superscripts (`+0.03 em`).
pub const SUB_SUP_STROKE_COMPENSATION_EM: f64 = 0.03;
/// Subscript baseline shift in em (positive downward in SVG y-down coordinates).
pub const SUB_BASELINE_SHIFT_EM: f64 = 0.18;
/// Superscript baseline shift in em (negative upward in SVG y-down coordinates).
pub const SUPER_BASELINE_SHIFT_EM: f64 = -0.31;
/// Subtle tracking expansion for scaled sub/superscripts in em.
pub const SUB_SUP_LETTER_SPACING_EM: f64 = 0.015;

/// Optical left overhang in em for curved/round panel badge glyphs (`c, e, o, a, C, G, O, Q`).
pub const ROUND_GLYPH_OVERHANG_EM: f64 = -0.035;
/// Default cross-panel horizontal baseline snap grid quantum in pt (`1 pt`).
pub const DEFAULT_BASELINE_GRID_PT: f64 = 1.0;

/// Species nomenclature convention controlling gene vs. protein italicization.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SpeciesMode {
    /// Human HGNC: ALL-CAPS italic genes (*TP53*, *BRCA1*), upright proteins (TP53).
    HumanHgnc,
    /// Mouse/rat MGI: TitleCase italic genes/alleles (*Trp53*<sup>fl/fl</sup>, *Kras*<sup>LSL-G12D/+</sup>),
    /// upright proteins (TRP53, p53).
    MouseMgi,
    /// Bacterial/prokaryotic: lowercase 3-letter + optional capital locus italic (*recA*, *lacZ*<sup>+</sup>, *dnaK*).
    Bacterial,
    /// Zebrafish ZFIN: lowercase italic genes (*tp53*, *sox9a*, *gata1a*), upright TitleCase proteins (Tp53).
    ZebrafishZfin,
    /// *Drosophila* FlyBase: italic genes (*dpp*, *Notch*, *wg*, *ey*), upright proteins.
    DrosophilaFlybase,
    /// *C. elegans* WormBase: 3-4 lowercase + hyphen + digits italic genes (*unc-54*, *daf-2*, *let-7*),
    /// ALL-CAPS upright proteins (UNC-54, DAF-2).
    WormbaseCelegans,
    /// *S. cerevisiae* SGD: italic uppercase wild-type (*RAD51*) / lowercase mutant (*rad51Δ*),
    /// upright TitleCase + `p` proteins (Rad51p).
    YeastSgd,
    /// Infer species conventions from symbol casing, canonical allele syntax, and surrounding context.
    #[default]
    Auto,
}

/// Explicit semantic context hint for gene vs. protein disambiguation.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SymbolContext {
    /// Infer from local sentence cues (e.g. `mRNA`/`knockout` vs. `protein`/`western`) and allele syntax.
    #[default]
    Auto,
    /// Caller explicitly marks text as gene/transcript/allele context.
    Gene,
    /// Caller explicitly marks text as protein/peptide context.
    Protein,
}

/// Weight-compensated typographic metrics for a run's baseline style.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct SubSupMetrics {
    pub baseline: Baseline,
    /// Base font size of the parent text node in points.
    pub base_font_pt: f64,
    /// Effective scaled font size in points (`base_font_pt * scale`).
    pub font_size_pt: f64,
    /// Size multiplier (`1.0` for `Normal`, `0.74` for `Sub`/`Super`).
    pub scale: f64,
    /// Vertical baseline offset in parent `em` (positive downward, negative upward).
    pub baseline_shift_em: f64,
    /// Vertical baseline offset in millimeters.
    pub baseline_shift_mm: f64,
    /// Stem-weight compensation stroke expansion in parent `em` (`+0.03` for `Sub`/`Super`).
    pub weight_compensation_em: f64,
    /// Stem-weight compensation stroke expansion in millimeters.
    pub weight_compensation_mm: f64,
    /// Additional letter spacing in em (`+0.015` for `Sub`/`Super`).
    pub letter_spacing_em: f64,
}

/// Compute weight-compensated metrics for a given `Baseline` and parent `base_font_pt`.
pub fn sub_sup_metrics(baseline: Baseline, base_font_pt: f64) -> SubSupMetrics {
    let base = if base_font_pt.is_finite() && base_font_pt > 0.0 {
        base_font_pt
    } else {
        7.0
    };
    let base_em_mm = base * MM_PER_PT;
    match baseline {
        Baseline::Normal => SubSupMetrics {
            baseline,
            base_font_pt: base,
            font_size_pt: base,
            scale: 1.0,
            baseline_shift_em: 0.0,
            baseline_shift_mm: 0.0,
            weight_compensation_em: 0.0,
            weight_compensation_mm: 0.0,
            letter_spacing_em: 0.0,
        },
        Baseline::Sub => SubSupMetrics {
            baseline,
            base_font_pt: base,
            font_size_pt: base * SUB_SUP_SCALE,
            scale: SUB_SUP_SCALE,
            baseline_shift_em: SUB_BASELINE_SHIFT_EM,
            baseline_shift_mm: SUB_BASELINE_SHIFT_EM * base_em_mm,
            weight_compensation_em: SUB_SUP_STROKE_COMPENSATION_EM,
            weight_compensation_mm: SUB_SUP_STROKE_COMPENSATION_EM * base_em_mm,
            letter_spacing_em: SUB_SUP_LETTER_SPACING_EM,
        },
        Baseline::Super => SubSupMetrics {
            baseline,
            base_font_pt: base,
            font_size_pt: base * SUB_SUP_SCALE,
            scale: SUB_SUP_SCALE,
            baseline_shift_em: SUPER_BASELINE_SHIFT_EM,
            baseline_shift_mm: SUPER_BASELINE_SHIFT_EM * base_em_mm,
            weight_compensation_em: SUB_SUP_STROKE_COMPENSATION_EM,
            weight_compensation_mm: SUB_SUP_STROKE_COMPENSATION_EM * base_em_mm,
            letter_spacing_em: SUB_SUP_LETTER_SPACING_EM,
        },
    }
}

/// Returns true when `glyph` has a curved left contour requiring optical overhang (`-0.035 em`).
pub fn is_round_overhang_glyph(glyph: char) -> bool {
    matches!(glyph, 'c' | 'e' | 'o' | 'a' | 'C' | 'G' | 'O' | 'Q')
}

/// Compute horizontal optical ink-box overhang offset in millimeters for a panel badge glyph.
///
/// Curved glyphs (`c/e/o/a/C/G/O/Q`) overhang left by `-0.035 em` so vertical badge columns read
/// optically flush; straight-stem glyphs return `0.0`.
pub fn optical_badge_offset_mm(glyph: char, font_size_pt: f64) -> f64 {
    if !font_size_pt.is_finite() || font_size_pt <= 0.0 {
        return 0.0;
    }
    if is_round_overhang_glyph(glyph) {
        ROUND_GLYPH_OVERHANG_EM * font_size_pt * MM_PER_PT
    } else {
        0.0
    }
}

/// Snap a vertical coordinate in mm to the nearest multiple of `grid_pt` points (default `1 pt`).
pub fn snap_baseline_grid_mm(y_mm: f64, grid_pt: f64) -> f64 {
    if !y_mm.is_finite() || !grid_pt.is_finite() || grid_pt <= 0.0 {
        return y_mm;
    }
    let quantum = grid_pt * MM_PER_PT;
    (y_mm / quantum).round() * quantum
}

/// Input panel badge descriptor for cross-panel optical alignment.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PanelBadgeInput {
    pub id: String,
    pub glyph: char,
    pub x_mm: f64,
    pub y_mm: f64,
    pub font_size_pt: f64,
}

/// Optically aligned panel badge placement.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct AlignedPanelBadge {
    pub id: String,
    pub glyph: char,
    /// Horizontal position after applying optical overhang.
    pub aligned_x_mm: f64,
    /// Shared row baseline snapped to the `1 pt` horizontal baseline grid.
    pub aligned_y_mm: f64,
    /// Optical horizontal delta (`aligned_x_mm - x_mm`).
    pub dx_mm: f64,
    /// Vertical snap delta (`aligned_y_mm - y_mm`).
    pub dy_mm: f64,
    /// 0-based row cluster index.
    pub row_index: usize,
}

/// Align panel badges optically across horizontal rows:
/// 1. Clusters badges whose `y_mm` differ by at most `row_tolerance_mm` into shared rows;
/// 2. Snaps each row's shared baseline (mean `y_mm`) to a `1 pt` (`DEFAULT_BASELINE_GRID_PT`) grid;
/// 3. Applies `-0.035 em` left optical overhang to round glyphs (`c/e/o/a/C/G/O/Q`).
pub fn align_panel_badges(
    badges: &[PanelBadgeInput],
    row_tolerance_mm: f64,
) -> Vec<AlignedPanelBadge> {
    if badges.is_empty() {
        return Vec::new();
    }
    let tol = row_tolerance_mm.max(0.0);
    let mut order: Vec<usize> = (0..badges.len()).collect();
    order.sort_by(|&a, &b| {
        badges[a]
            .y_mm
            .total_cmp(&badges[b].y_mm)
            .then_with(|| badges[a].x_mm.total_cmp(&badges[b].x_mm))
    });

    // Cluster sorted indices into horizontal rows.
    let mut rows: Vec<Vec<usize>> = Vec::new();
    for idx in order {
        let y = badges[idx].y_mm;
        if let Some(last_row) = rows.last_mut() {
            let anchor_y = badges[last_row[0]].y_mm;
            if (y - anchor_y).abs() <= tol {
                last_row.push(idx);
                continue;
            }
        }
        rows.push(vec![idx]);
    }

    let mut out = vec![
        AlignedPanelBadge {
            id: String::new(),
            glyph: ' ',
            aligned_x_mm: 0.0,
            aligned_y_mm: 0.0,
            dx_mm: 0.0,
            dy_mm: 0.0,
            row_index: 0,
        };
        badges.len()
    ];

    for (row_index, row) in rows.iter().enumerate() {
        let mean_y = row.iter().map(|&i| badges[i].y_mm).sum::<f64>() / row.len() as f64;
        let snapped_y = snap_baseline_grid_mm(mean_y, DEFAULT_BASELINE_GRID_PT);
        for &idx in row {
            let b = &badges[idx];
            let dx = optical_badge_offset_mm(b.glyph, b.font_size_pt);
            out[idx] = AlignedPanelBadge {
                id: b.id.clone(),
                glyph: b.glyph,
                aligned_x_mm: b.x_mm + dx,
                aligned_y_mm: snapped_y,
                dx_mm: dx,
                dy_mm: snapped_y - b.y_mm,
                row_index,
            };
        }
    }

    out
}

/// Parse error for `.figsmith-kit/nomenclature.toml` override files.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
pub enum NomenclatureParseError {
    #[error("line {line}: {message}")]
    Syntax { line: usize, message: String },
    #[error("line {line}: unknown species mode '{value}'")]
    UnknownSpecies { line: usize, value: String },
}

/// Optional project-level custom nomenclature rules compatible with
/// `.figsmith-kit/nomenclature.toml`.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub struct NomenclatureOverrides {
    /// Optional default species override (`human_hgnc`, `mouse_mgi`, `bacterial`, `auto`).
    #[serde(default)]
    pub default_species: Option<SpeciesMode>,
    /// Extra gene symbols always italicized (when not overridden by protein context).
    #[serde(default)]
    pub italic_genes: Vec<String>,
    /// Extra symbols always kept upright (e.g., custom fusion proteins, cytokines, reagents).
    #[serde(default)]
    pub upright_proteins: Vec<String>,
    /// Extra multi-word or single-word Latin binomials/phrases forced italic.
    #[serde(default)]
    pub latin_phrases: Vec<String>,
    /// Exact token-level textual replacements applied before formatting.
    #[serde(default)]
    pub replacements: BTreeMap<String, String>,
}

impl NomenclatureOverrides {
    /// Parse a `.figsmith-kit/nomenclature.toml` document without external TOML dependencies.
    ///
    /// Supports `[nomenclature]` / `[replacements]` sections, `#` comments, double- or
    /// single-quoted string scalars, and single- or multi-line string arrays (`["A", "B"]`).
    pub fn from_toml_str(src: &str) -> Result<Self, NomenclatureParseError> {
        let mut cfg = Self::default();
        let mut section = String::new();

        // Pre-join multiline bracketed arrays (`key = [\n "A",\n "B"\n]`) into logical lines.
        let mut logical_lines: Vec<(usize, String)> = Vec::new();
        let mut pending: Option<(usize, String, i32)> = None;
        for (idx, raw_line) in src.lines().enumerate() {
            let line_no = idx + 1;
            let stripped = strip_toml_comment(raw_line).trim();
            if let Some((start_line, mut acc, mut depth)) = pending.take() {
                if !stripped.is_empty() {
                    if !acc.is_empty() {
                        acc.push(' ');
                    }
                    acc.push_str(stripped);
                    depth += toml_bracket_delta(stripped);
                }
                if depth <= 0 {
                    logical_lines.push((start_line, acc));
                } else {
                    pending = Some((start_line, acc, depth));
                }
            } else {
                if stripped.is_empty() {
                    continue;
                }
                if stripped.starts_with('[') && stripped.ends_with(']') && !stripped.contains('=') {
                    logical_lines.push((line_no, stripped.to_owned()));
                    continue;
                }
                let depth = toml_bracket_delta(stripped);
                if depth > 0 {
                    pending = Some((line_no, stripped.to_owned(), depth));
                } else {
                    logical_lines.push((line_no, stripped.to_owned()));
                }
            }
        }
        if let Some((start_line, acc, _)) = pending {
            logical_lines.push((start_line, acc));
        }

        for (line_no, line) in logical_lines {
            let line = line.as_str();
            if line.is_empty() {
                continue;
            }
            if line.starts_with('[') && line.ends_with(']') {
                section = line[1..line.len() - 1].trim().to_ascii_lowercase();
                continue;
            }
            let Some((raw_key, raw_val)) = line.split_once('=') else {
                return Err(NomenclatureParseError::Syntax {
                    line: line_no,
                    message: "expected `key = value`".into(),
                });
            };
            let key = unquote_toml_key(raw_key.trim());
            let val = raw_val.trim();

            if section == "replacements" {
                let s = parse_toml_string(val, line_no)?;
                cfg.replacements.insert(key, s);
                continue;
            }

            if !section.is_empty() && section != "nomenclature" {
                continue;
            }

            match key.as_str() {
                "default_species" | "species" => {
                    let s = parse_toml_string(val, line_no)?;
                    cfg.default_species = Some(match s.to_ascii_lowercase().as_str() {
                        "human" | "human_hgnc" | "hgnc" => SpeciesMode::HumanHgnc,
                        "mouse" | "mouse_mgi" | "mgi" => SpeciesMode::MouseMgi,
                        "bacterial" | "bacteria" | "prokaryote" => SpeciesMode::Bacterial,
                        "zebrafish" | "zebrafish_zfin" | "zfin" => SpeciesMode::ZebrafishZfin,
                        "drosophila" | "drosophila_flybase" | "flybase" => {
                            SpeciesMode::DrosophilaFlybase
                        }
                        "celegans" | "c_elegans" | "wormbase" | "wormbase_celegans" => {
                            SpeciesMode::WormbaseCelegans
                        }
                        "yeast" | "yeast_sgd" | "sgd" => SpeciesMode::YeastSgd,
                        "auto" => SpeciesMode::Auto,
                        _ => {
                            return Err(NomenclatureParseError::UnknownSpecies {
                                line: line_no,
                                value: s,
                            });
                        }
                    });
                }
                "italic_genes" | "genes" => {
                    cfg.italic_genes = parse_toml_string_array(val, line_no)?;
                }
                "upright_proteins" | "proteins" => {
                    cfg.upright_proteins = parse_toml_string_array(val, line_no)?;
                }
                "latin_phrases" | "latin" => {
                    cfg.latin_phrases = parse_toml_string_array(val, line_no)?;
                }
                _ => {
                    return Err(NomenclatureParseError::Syntax {
                        line: line_no,
                        message: format!("unknown key '{key}'"),
                    });
                }
            }
        }
        Ok(cfg)
    }
}

fn toml_bracket_delta(line: &str) -> i32 {
    let mut in_double = false;
    let mut in_single = false;
    let mut escaped = false;
    let mut delta = 0i32;
    for c in line.chars() {
        if escaped {
            escaped = false;
            continue;
        }
        match c {
            '\\' if in_double => escaped = true,
            '"' if !in_single => in_double = !in_double,
            '\'' if !in_double => in_single = !in_single,
            '[' if !in_double && !in_single => delta += 1,
            ']' if !in_double && !in_single => delta -= 1,
            _ => {}
        }
    }
    delta
}

fn strip_toml_comment(line: &str) -> &str {
    let mut in_double = false;
    let mut in_single = false;
    let mut escaped = false;
    for (i, c) in line.char_indices() {
        if escaped {
            escaped = false;
            continue;
        }
        match c {
            '\\' if in_double => escaped = true,
            '"' if !in_single => in_double = !in_double,
            '\'' if !in_double => in_single = !in_single,
            '#' if !in_double && !in_single => return &line[..i],
            _ => {}
        }
    }
    line
}

fn unquote_toml_key(k: &str) -> String {
    if k.len() >= 2
        && ((k.starts_with('"') && k.ends_with('"')) || (k.starts_with('\'') && k.ends_with('\'')))
    {
        k[1..k.len() - 1].to_owned()
    } else {
        k.to_owned()
    }
}

fn parse_toml_string(val: &str, line: usize) -> Result<String, NomenclatureParseError> {
    if val.len() >= 2 && val.starts_with('"') && val.ends_with('"') {
        let mut out = String::new();
        let mut chars = val[1..val.len() - 1].chars();
        while let Some(c) = chars.next() {
            if c == '\\' {
                match chars.next() {
                    Some('n') => out.push('\n'),
                    Some('t') => out.push('\t'),
                    Some('"') => out.push('"'),
                    Some('\\') => out.push('\\'),
                    Some(other) => {
                        out.push('\\');
                        out.push(other);
                    }
                    None => {
                        return Err(NomenclatureParseError::Syntax {
                            line,
                            message: "trailing escape in string".into(),
                        });
                    }
                }
            } else {
                out.push(c);
            }
        }
        Ok(out)
    } else if val.len() >= 2 && val.starts_with('\'') && val.ends_with('\'') {
        Ok(val[1..val.len() - 1].to_owned())
    } else {
        Err(NomenclatureParseError::Syntax {
            line,
            message: format!("expected quoted string, found '{val}'"),
        })
    }
}

fn parse_toml_string_array(val: &str, line: usize) -> Result<Vec<String>, NomenclatureParseError> {
    let trimmed = val.trim();
    if !(trimmed.starts_with('[') && trimmed.ends_with(']')) {
        return Err(NomenclatureParseError::Syntax {
            line,
            message: "expected string array `[...]`".into(),
        });
    }
    let inner = trimmed[1..trimmed.len() - 1].trim();
    if inner.is_empty() {
        return Ok(Vec::new());
    }
    let mut items = Vec::new();
    let mut start = 0;
    let mut in_double = false;
    let mut in_single = false;
    let mut escaped = false;
    for (i, c) in inner.char_indices() {
        if escaped {
            escaped = false;
            continue;
        }
        match c {
            '\\' if in_double => escaped = true,
            '"' if !in_single => in_double = !in_double,
            '\'' if !in_double => in_single = !in_single,
            ',' if !in_double && !in_single => {
                let part = inner[start..i].trim();
                if !part.is_empty() {
                    items.push(parse_toml_string(part, line)?);
                }
                start = i + 1;
            }
            _ => {}
        }
    }
    let tail = inner[start..].trim();
    if !tail.is_empty() {
        items.push(parse_toml_string(tail, line)?);
    }
    Ok(items)
}

/// Deterministic Scientific Nomenclature Auto-Typesetter converting plain scientific strings
/// into canonical FigSmith `Vec<Run>` sequences.
#[derive(Debug, Clone)]
pub struct BioTypesetLexer {
    pub species: SpeciesMode,
    pub context: SymbolContext,
    pub default_ink: Paint,
    pub default_bold: bool,
    italic_genes: BTreeSet<String>,
    upright_proteins: BTreeSet<String>,
    latin_phrases: Vec<Vec<String>>,
    replacements: BTreeMap<String, String>,
}

impl Default for BioTypesetLexer {
    fn default() -> Self {
        Self::new(SpeciesMode::Auto)
    }
}

impl BioTypesetLexer {
    /// Construct a lexer with the given `SpeciesMode`, default `stroke` ink, and `Auto` context.
    pub fn new(species: SpeciesMode) -> Self {
        let default_ink = Paint::new("stroke").expect("valid stroke paint");
        let mut latin_phrases: Vec<Vec<String>> = BUILTIN_LATIN_PHRASES
            .iter()
            .map(|p| p.split_whitespace().map(str::to_owned).collect())
            .collect();
        // Longest phrase first for greedy matching.
        latin_phrases.sort_by_key(|a| std::cmp::Reverse(a.len()));
        Self {
            species,
            context: SymbolContext::Auto,
            default_ink,
            default_bold: false,
            italic_genes: BTreeSet::new(),
            upright_proteins: BTreeSet::new(),
            latin_phrases,
            replacements: BTreeMap::new(),
        }
    }

    /// Set the explicit gene/protein context hint.
    pub fn with_context(mut self, context: SymbolContext) -> Self {
        self.context = context;
        self
    }

    /// Set the default paint applied to emitted [`Run`]s.
    pub fn with_ink(mut self, ink: Paint) -> Self {
        self.default_ink = ink;
        self
    }

    /// Set whether emitted runs inherit bold weight.
    pub fn with_bold(mut self, bold: bool) -> Self {
        self.default_bold = bold;
        self
    }

    /// Apply custom project overrides loaded from `.figsmith-kit/nomenclature.toml`.
    pub fn with_overrides(mut self, overrides: &NomenclatureOverrides) -> Self {
        if let Some(sp) = overrides.default_species {
            self.species = sp;
        }
        for g in &overrides.italic_genes {
            self.italic_genes.insert(g.clone());
        }
        for p in &overrides.upright_proteins {
            self.upright_proteins.insert(p.clone());
        }
        for phrase in &overrides.latin_phrases {
            let parts: Vec<String> = phrase.split_whitespace().map(str::to_owned).collect();
            if !parts.is_empty() {
                self.latin_phrases.push(parts);
            }
        }
        self.latin_phrases
            .sort_by_key(|a| std::cmp::Reverse(a.len()));
        for (k, v) in &overrides.replacements {
            self.replacements.insert(k.clone(), v.clone());
        }
        self
    }

    /// Typeset `input` into a minimal canonical `Vec<Run>`.
    pub fn typeset(&self, input: &str) -> Vec<Run> {
        if input.is_empty() {
            return Vec::new();
        }
        let effective_species = match self.species {
            SpeciesMode::Auto => detect_species_from_text(input).unwrap_or(SpeciesMode::Auto),
            other => other,
        };
        let raw_tokens = split_preserving_whitespace(input);
        let word_indices: Vec<usize> = raw_tokens
            .iter()
            .enumerate()
            .filter_map(|(i, t)| (!t.is_ws).then_some(i))
            .collect();
        let all_caps_header = is_all_caps_header(&raw_tokens, &word_indices);

        let mut runs: Vec<Run> = Vec::new();
        let mut ti = 0usize;

        while ti < raw_tokens.len() {
            if raw_tokens[ti].is_ws {
                // Check if this whitespace sits between a number/range and an SI unit: replace with thin space.
                let thin_unit_gap = self.is_number_unit_gap(&raw_tokens, ti);
                if thin_unit_gap {
                    self.push_run(&mut runs, UNICODE_THIN_SPACE.to_string(), false, Baseline::Normal);
                } else {
                    self.push_run(&mut runs, raw_tokens[ti].text.to_owned(), false, Baseline::Normal);
                }
                ti += 1;
                continue;
            }

            // 1. Greedy multi-word Latin binomials and Latin phrases (e.g. "Escherichia coli", "E. coli", "in vivo").
            if let Some((consumed_tokens, phrase_runs)) = self.try_match_latin_phrase(&raw_tokens, ti) {
                for (txt, it, bl) in phrase_runs {
                    self.push_run(&mut runs, txt, it, bl);
                }
                ti += consumed_tokens;
                continue;
            }

            // 2. Single non-whitespace token: peel outer punctuation wrappers cleanly.
            let raw_tok = raw_tokens[ti].text;
            let (lead, core, trail) = peel_punctuation(raw_tok);

            if !lead.is_empty() {
                self.push_run(&mut runs, lead.to_owned(), false, Baseline::Normal);
            }

            if !core.is_empty() {
                // Apply custom exact replacement if configured.
                let effective_core = self
                    .replacements
                    .get(core)
                    .map(String::as_str)
                    .unwrap_or(core);

                let local_ctx = self.infer_local_context(&raw_tokens, &word_indices, ti);
                let next_word = next_non_ws_core(&raw_tokens, ti);
                let prev_word = prev_non_ws_core(&raw_tokens, ti);
                let in_all_caps_phrase =
                    all_caps_header || is_in_all_caps_phrase(&raw_tokens, &word_indices, ti);

                let frags = self.typeset_core_token(
                    effective_core,
                    effective_species,
                    local_ctx,
                    prev_word,
                    next_word,
                    lead,
                    in_all_caps_phrase,
                );
                for (txt, it, bl) in frags {
                    self.push_run(&mut runs, txt, it, bl);
                }
            }

            if !trail.is_empty() {
                self.push_run(&mut runs, trail.to_owned(), false, Baseline::Normal);
            }

            ti += 1;
        }

        runs
    }

    fn push_run(&self, runs: &mut Vec<Run>, text: String, italic: bool, baseline: Baseline) {
        if text.is_empty() {
            return;
        }
        if let Some(last) = runs.last_mut() {
            if last.bold == self.default_bold
                && last.italic == italic
                && last.baseline == baseline
                && last.ink == self.default_ink
            {
                last.text.push_str(&text);
                return;
            }
        }
        runs.push(Run {
            text,
            bold: self.default_bold,
            italic,
            baseline,
            ink: self.default_ink.clone(),
        });
    }

    fn is_number_unit_gap(&self, tokens: &[RawTok<'_>], ws_idx: usize) -> bool {
        if tokens[ws_idx].text != " " {
            return false;
        }
        if ws_idx == 0 || ws_idx + 1 >= tokens.len() {
            return false;
        }
        let (_, prev_core, prev_trail) = peel_punctuation(tokens[ws_idx - 1].text);
        let (next_lead, next_core, _) = peel_punctuation(tokens[ws_idx + 1].text);
        if !prev_trail.is_empty() || !next_lead.is_empty() {
            return false;
        }
        if !looks_like_number_or_range(prev_core) || !is_si_unit(next_core) {
            return false;
        }
        if next_core.chars().count() == 1 {
            let prev_prev = prev_non_ws_core(tokens, ws_idx - 1);
            let next_next = next_non_ws_core(tokens, ws_idx + 1);
            if prev_prev.is_some_and(is_figure_or_panel_cue)
                || next_next.is_some_and(is_count_noun)
            {
                return false;
            }
        }
        true
    }

    fn try_match_latin_phrase(
        &self,
        tokens: &[RawTok<'_>],
        start_idx: usize,
    ) -> Option<(usize, Vec<Frag>)> {
        for phrase in &self.latin_phrases {
            let needed_words = phrase.len();
            if needed_words < 2 {
                continue;
            }
            // Need alternating word, single space, word, ...
            let end_idx = start_idx + (needed_words - 1) * 2;
            if end_idx >= tokens.len() {
                continue;
            }
            let mut matched = true;
            let mut leading_punct = "";
            let mut trailing_punct = "";
            let mut matched_words: Vec<&str> = Vec::with_capacity(needed_words);

            for (w, expected_word) in phrase.iter().enumerate() {
                let idx = start_idx + w * 2;
                if w > 0 && tokens[idx - 1].text != " " {
                    matched = false;
                    break;
                }
                let tok = tokens[idx].text;
                let (l, c, t) = if w == 0 {
                    peel_latin_word(tok, true, false)
                } else if w + 1 == needed_words {
                    peel_latin_word(tok, false, true)
                } else {
                    ("", tok, "")
                };
                if w == 0 {
                    leading_punct = l;
                }
                if w + 1 == needed_words {
                    trailing_punct = t;
                }
                if !c.eq_ignore_ascii_case(expected_word) {
                    matched = false;
                    break;
                }
                matched_words.push(c);
            }

            if matched {
                let mut frags = Vec::new();
                if !leading_punct.is_empty() {
                    frags.push((leading_punct.to_owned(), false, Baseline::Normal));
                }
                frags.push((matched_words.join(" "), true, Baseline::Normal));
                if !trailing_punct.is_empty() {
                    frags.push((trailing_punct.to_owned(), false, Baseline::Normal));
                }
                return Some((end_idx - start_idx + 1, frags));
            }
        }
        None
    }

    fn infer_local_context(
        &self,
        tokens: &[RawTok<'_>],
        word_indices: &[usize],
        token_idx: usize,
    ) -> SymbolContext {
        if self.context != SymbolContext::Auto {
            return self.context;
        }
        let Ok(pos) = word_indices.binary_search(&token_idx) else {
            return SymbolContext::Auto;
        };
        // Check nearest neighbors first (distance 1, then 2, then 3) so mixed sentences
        // like "TP53 protein vs TP53 mRNA" resolve each token by its closest cue.
        for dist in 1..=3usize {
            let mut gene_hit = false;
            let mut protein_hit = false;
            if let Some(right_pos) = pos.checked_add(dist).filter(|&p| p < word_indices.len()) {
                let (_, c, _) = peel_punctuation(tokens[word_indices[right_pos]].text);
                if is_gene_context_cue(c) {
                    gene_hit = true;
                }
                if is_protein_context_cue(c) {
                    protein_hit = true;
                }
            }
            if let Some(left_pos) = pos.checked_sub(dist) {
                let (_, c, _) = peel_punctuation(tokens[word_indices[left_pos]].text);
                if is_gene_context_cue(c) {
                    gene_hit = true;
                }
                if is_protein_context_cue(c) {
                    protein_hit = true;
                }
            }
            if protein_hit && !gene_hit {
                return SymbolContext::Protein;
            }
            if gene_hit && !protein_hit {
                return SymbolContext::Gene;
            }
        }

        // Extended window for comma-separated / coordinated gene lists
        // (e.g. "Expression of TP53, BRCA1, SOX9, and PTEN" or "TP53, BRCA1, SOX9, and PTEN mRNA").
        let is_clause_break = |raw: &str, core: &str| {
            raw.ends_with('.')
                || raw.ends_with(';')
                || matches!(
                    core.to_ascii_lowercase().as_str(),
                    "vs" | "vs." | "versus" | "whereas" | "while" | "but" | "not"
                )
        };
        let is_list_link = |raw: &str, core: &str| {
            raw.ends_with(',')
                || matches!(
                    core.to_ascii_lowercase().as_str(),
                    "and" | "or" | "of" | "for" | "in" | "&" | "/"
                )
                || is_known_human_gene(core)
                || is_known_mouse_gene(core)
                || is_extended_hgnc_symbol(core)
                || is_generic_hgnc_symbol(core)
                || is_wormbase_gene(core)
                || is_zebrafish_gene(core)
                || is_yeast_mutant(core)
        };

        // Walk left up to 12 words across coordinated list items.
        let mut left_ctx = SymbolContext::Auto;
        for step in 1..=12usize {
            let Some(lp) = pos.checked_sub(step) else {
                break;
            };
            let raw = tokens[word_indices[lp]].text;
            let (_, c, _) = peel_punctuation(raw);
            if is_clause_break(raw, c) {
                break;
            }
            if is_protein_context_cue(c) {
                left_ctx = SymbolContext::Protein;
                break;
            }
            if is_gene_context_cue(c) {
                left_ctx = SymbolContext::Gene;
                break;
            }
            if !is_list_link(raw, c) {
                break;
            }
        }
        // Walk right up to 12 words across coordinated list items.
        let mut right_ctx = SymbolContext::Auto;
        for step in 1..=12usize {
            let rp = pos + step;
            if rp >= word_indices.len() {
                break;
            }
            let raw = tokens[word_indices[rp]].text;
            let (_, c, _) = peel_punctuation(raw);
            if is_clause_break(raw, c) {
                break;
            }
            if is_protein_context_cue(c) {
                right_ctx = SymbolContext::Protein;
                break;
            }
            if is_gene_context_cue(c) {
                right_ctx = SymbolContext::Gene;
                break;
            }
            if !is_list_link(raw, c) {
                break;
            }
        }
        match (left_ctx, right_ctx) {
            (SymbolContext::Gene, SymbolContext::Auto)
            | (SymbolContext::Auto, SymbolContext::Gene)
            | (SymbolContext::Gene, SymbolContext::Gene) => SymbolContext::Gene,
            (SymbolContext::Protein, SymbolContext::Auto)
            | (SymbolContext::Auto, SymbolContext::Protein)
            | (SymbolContext::Protein, SymbolContext::Protein) => SymbolContext::Protein,
            _ => SymbolContext::Auto,
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn typeset_core_token(
        &self,
        core: &str,
        effective_species: SpeciesMode,
        local_ctx: SymbolContext,
        prev_word: Option<&str>,
        next_word: Option<&str>,
        lead: &str,
        in_all_caps_phrase: bool,
    ) -> Vec<Frag> {
        // 0. Explicit upright protein overrides.
        if self.upright_proteins.contains(core) {
            return vec![(core.to_owned(), false, Baseline::Normal)];
        }

        // 0b. Amino-acid substitutions / protein variants (e.g., V600E, G12D, L858R, R175H,
        //     T790M, C797S, Q61R, H1047R, E746_A750del, V600Efs*12) are NEVER italicized.
        if is_protein_variant(core) {
            return vec![(core.to_owned(), false, Baseline::Normal)];
        }

        // 0c. Post-2003 upright restriction endonucleases (Roberts et al., NAR 2003):
        //     EcoRI, HindIII, BamHI, etc. are NEVER italicized.
        if is_restriction_enzyme(core) {
            return vec![(core.to_owned(), false, Baseline::Normal)];
        }

        // 0d. Yeast proteins (TitleCase + trailing 'p', e.g., Rad51p, Ura3p, Cdc28p) are always upright.
        if is_yeast_protein(core) {
            return vec![(core.to_owned(), false, Baseline::Normal)];
        }

        // 1. Standalone SI unit following a number or numeric range (normalize `u` -> `µ`).
        if prev_word.is_some_and(looks_like_number_or_range) && is_si_unit(core) {
            return vec![(normalize_micro_unit(core), false, Baseline::Normal)];
        }

        // 1b. IUPAC stable/radioactive isotopes (13C, 15N, 32P, 14C, 3H, 35S, 13C-glucose).
        if let Some(frags) = try_format_isotope(core) {
            return frags;
        }

        // 1c. Caret exponents on numbers or SI units (10^6, 10^-3, cm^2, s^-1, M^-1, um^2).
        if let Some(frags) = try_format_caret_exponent(core) {
            return frags;
        }

        // 2. Attached number/range + multi-char SI unit (e.g. "50um", "50µm", "10mM", "1.4nM", "10-20uM", "-12.1kcal/mol").
        if let Some(frags) = try_split_number_and_unit(core, prev_word, next_word) {
            return frags;
        }

        // 2b. Numeric range followed by SI unit (e.g. "10-20 uM" -> "10–20 µM").
        if next_word.is_some_and(is_si_unit) {
            if let Some(formatted) = try_format_numeric_range(core) {
                return vec![(formatted, false, Baseline::Normal)];
            }
        }

        // 3. Scientific notation numbers (e.g. "1.8e-9", "-3.2e-5", "1e6").
        if let Some(frags) = try_format_scientific_number(core) {
            return frags;
        }

        // 4. Signed numbers (e.g. "-10", "-12.1", "-0.05") -> true Unicode minus U+2212.
        if let Some(formatted) = try_format_negative_number(core) {
            return vec![(formatted, false, Baseline::Normal)];
        }

        // 5. Latin cis- / trans- prefixes (standalone "cis-"/"trans-" or prefixed "cis-regulatory").
        if let Some(frags) = try_format_latin_prefix(core) {
            return frags;
        }

        // 6. Statistical and biophysical symbols (p < 0.001, n = 12, R^2, Kd, Ki, Km, kcat/Km, IC50, EC50, etc.).
        if let Some(frags) = try_format_stat_or_biophysical(core, next_word, prev_word) {
            return frags;
        }

        // 6b. Epigenetic nucleotide marks (m6A -> m⁶A, m5C -> m⁵C, m1A, m7G) & surface markers (CD8+ -> CD8⁺).
        if let Some(frags) = try_format_epigenetic_or_surface_marker(core) {
            return frags;
        }

        // 7. Chemical ions, radicals (O2•-), and stoichiometric formulas (Ca2+, Mg2+, H+, CO2, O2, H2O, PO4^3-, H2SO4).
        if let Some(frags) = try_format_chemical(core) {
            return frags;
        }

        // 8. Canonical mouse/rat/human/yeast allele syntax (Trp53fl/fl, KrasLSL-G12D/+, Trp53-/-, rad51Δ).
        if let Some(frags) = self.try_format_allele(core, effective_species, local_ctx) {
            return frags;
        }

        // 9. Clinical, assay, pathway, and reagent acronyms are NEVER italicized as genes.
        if is_non_gene_acronym(core) {
            return vec![(core.to_owned(), false, Baseline::Normal)];
        }

        // 10. Bacterial gene locus syntax (recA, lacZ+, gyrA, dnaK, ompF, groEL, cas9).
        if matches!(effective_species, SpeciesMode::Bacterial | SpeciesMode::Auto)
            && local_ctx != SymbolContext::Protein
        {
            if let Some(frags) = try_format_bacterial_gene(core, effective_species, local_ctx) {
                return frags;
            }
        }

        // 11. Custom italic gene overrides.
        if self.italic_genes.contains(core) && local_ctx != SymbolContext::Protein {
            return vec![(core.to_owned(), true, Baseline::Normal)];
        }

        // 12. Single-word custom Latin phrase override.
        if self
            .latin_phrases
            .iter()
            .any(|p| p.len() == 1 && p[0].eq_ignore_ascii_case(core))
        {
            return vec![(core.to_owned(), true, Baseline::Normal)];
        }

        // 12b. Slash-joined gene pairs (e.g., TP53/RB1, BRCA1/2, Myh9/10) in gene context.
        if core.contains('/') && local_ctx != SymbolContext::Protein {
            if let Some(frags) = self.try_format_slash_genes(
                core,
                effective_species,
                local_ctx,
                lead,
                in_all_caps_phrase,
            ) {
                return frags;
            }
        }

        // 13. Species-aware gene vs protein disambiguation.
        if self.should_italicize_gene_symbol(
            core,
            effective_species,
            local_ctx,
            lead,
            in_all_caps_phrase,
        ) {
            return vec![(core.to_owned(), true, Baseline::Normal)];
        }

        // Default: upright plain text.
        vec![(core.to_owned(), false, Baseline::Normal)]
    }

    fn try_format_slash_genes(
        &self,
        core: &str,
        effective_species: SpeciesMode,
        local_ctx: SymbolContext,
        lead: &str,
        in_all_caps_phrase: bool,
    ) -> Option<Vec<Frag>> {
        let parts: Vec<&str> = core.split('/').collect();
        if parts.len() != 2 || parts[0].is_empty() || parts[1].is_empty() {
            return None;
        }
        let first_is_gene = self.should_italicize_gene_symbol(
            parts[0],
            effective_species,
            local_ctx,
            lead,
            in_all_caps_phrase,
        );
        if !first_is_gene {
            return None;
        }
        let second_is_gene = self.should_italicize_gene_symbol(
            parts[1],
            effective_species,
            local_ctx,
            "",
            in_all_caps_phrase,
        );
        let second_is_num_suffix = parts[1].bytes().all(|b| b.is_ascii_digit());
        if second_is_gene || second_is_num_suffix {
            return Some(vec![
                (parts[0].to_owned(), true, Baseline::Normal),
                ("/".to_owned(), false, Baseline::Normal),
                (parts[1].to_owned(), true, Baseline::Normal),
            ]);
        }
        None
    }

    fn try_format_allele(
        &self,
        core: &str,
        effective_species: SpeciesMode,
        local_ctx: SymbolContext,
    ) -> Option<Vec<Frag>> {
        // Yeast deletion mutant alleles (e.g. `rad51Δ`, `ura3Δ0`, `his3Δ1`) are unambiguously italic.
        if local_ctx != SymbolContext::Protein && is_yeast_deletion_allele(core) {
            return Some(vec![(core.to_owned(), true, Baseline::Normal)]);
        }

        // Canonical standalone recombinase transgenes (e.g. CreERT2, FlpO).
        if matches!(core, "CreERT2" | "CreER" | "Cre-ERT2") {
            return Some(vec![(core.to_owned(), true, Baseline::Normal)]);
        }

        // Explicit caret allele syntax: `Trp53^fl/fl`, `Kras^LSL-G12D/+`, `TP53^-/-`, `lacZ^+`.
        if let Some((stem, allele)) = core.split_once('^') {
            if !stem.is_empty()
                && !allele.is_empty()
                && !is_non_gene_acronym(stem)
                && is_gene_stem_candidate(stem, effective_species)
            {
                return Some(vec![
                    (stem.to_owned(), true, Baseline::Normal),
                    (format_allele_superscript(allele), false, Baseline::Super),
                ]);
            }
        }

        // Known mouse MGI stem immediately followed by allele suffix without caret:
        // e.g. `Trp53fl/fl`, `KrasLSL-G12D/+`, `KrasG12D/+`, `Trp53-/-`, `ApcMin/+`, `Ptenflox/flox`.
        for stem in KNOWN_MOUSE_GENES {
            if let Some(rest) = core.strip_prefix(stem) {
                if !rest.is_empty() && is_allele_suffix(rest) {
                    return Some(vec![
                        ((*stem).to_owned(), true, Baseline::Normal),
                        (format_allele_superscript(rest), false, Baseline::Super),
                    ]);
                }
            }
        }

        // Known human HGNC stem followed by genotype suffix like `TP53-/-` or `BRCA1+/-`.
        for stem in KNOWN_HUMAN_GENES {
            if let Some(rest) = core.strip_prefix(stem) {
                if !rest.is_empty() && is_genotype_only_suffix(rest) {
                    return Some(vec![
                        ((*stem).to_owned(), true, Baseline::Normal),
                        (format_allele_superscript(rest), false, Baseline::Super),
                    ]);
                }
            }
        }

        // Hyphenated mouse driver transgenes like `Rosa26-CreERT2` or `Lgr5-EGFP-IRES-CreERT2`.
        if core.ends_with("-CreERT2") || core.ends_with("-Cre") {
            if let Some((prefix, _)) = core.split_once('-') {
                if KNOWN_MOUSE_GENES.contains(&prefix) {
                    return Some(vec![(core.to_owned(), true, Baseline::Normal)]);
                }
            }
        }

        None
    }

    fn should_italicize_gene_symbol(
        &self,
        core: &str,
        effective_species: SpeciesMode,
        local_ctx: SymbolContext,
        lead: &str,
        in_all_caps_phrase: bool,
    ) -> bool {
        // Explicit protein context, protein variants, clinical acronyms, or upright-only cytokines/proteins.
        if local_ctx == SymbolContext::Protein
            || is_always_upright_protein(core)
            || is_protein_variant(core)
            || is_non_gene_acronym(core)
            || is_yeast_protein(core)
        {
            return false;
        }
        // Skip ALL-CAPS phrases/headers (e.g. "DIFFERENTIAL GENE EXPRESSION", "CELL TYPE PROFILE")
        // unless caller explicitly forced `SymbolContext::Gene`.
        if in_all_caps_phrase && self.context == SymbolContext::Auto {
            return false;
        }
        // Phospho-prefixed proteins like `p-ERK` or `p-AKT` are always upright.
        if lead.ends_with("p-") || core.starts_with("p-") {
            return false;
        }

        match effective_species {
            SpeciesMode::HumanHgnc => {
                if local_ctx == SymbolContext::Gene {
                    return is_known_human_gene(core)
                        || is_extended_hgnc_symbol(core)
                        || (!in_all_caps_phrase && is_generic_hgnc_symbol(core));
                }
                false
            }
            SpeciesMode::MouseMgi => {
                if local_ctx == SymbolContext::Gene {
                    return is_known_mouse_gene(core) || is_generic_mgi_symbol(core);
                }
                false
            }
            SpeciesMode::Bacterial => {
                local_ctx == SymbolContext::Gene
                    && is_bacterial_gene_stem(core, SpeciesMode::Bacterial, local_ctx)
            }
            SpeciesMode::ZebrafishZfin => {
                // ZFIN: lowercase italic genes (tp53, sox9a, gata1a); upright TitleCase proteins (Tp53).
                if is_zebrafish_gene(core) {
                    return local_ctx == SymbolContext::Gene || KNOWN_ZEBRAFISH_GENES.contains(&core);
                }
                false
            }
            SpeciesMode::DrosophilaFlybase => {
                // FlyBase: italic genes (dpp, Notch, wg, ey) in gene context.
                if local_ctx == SymbolContext::Gene {
                    return is_drosophila_gene(core);
                }
                false
            }
            SpeciesMode::WormbaseCelegans => {
                // WormBase: lowercase hyphenated genes (unc-54, daf-2, let-7, lin-12);
                // ALL-CAPS UNC-54 / DAF-2 are proteins and stay upright.
                is_wormbase_gene(core)
            }
            SpeciesMode::YeastSgd => {
                // SGD: italic ALL-CAPS wild-type (RAD51) & lowercase mutant (rad51, rad51Δ, rad51-1);
                // upright TitleCase + 'p' proteins (Rad51p) already rejected above.
                if is_yeast_mutant(core) {
                    return true;
                }
                if local_ctx == SymbolContext::Gene {
                    return is_known_yeast_gene(core)
                        || (!in_all_caps_phrase && is_generic_hgnc_symbol(core));
                }
                false
            }
            SpeciesMode::Auto => {
                // Unambiguous cross-species patterns in Auto mode:
                // - WormBase known/cued lowercase hyphenated genes (unc-54, daf-2, let-7, lin-12)
                if is_wormbase_gene(core)
                    && (local_ctx == SymbolContext::Gene || is_known_wormbase_prefix_gene(core))
                {
                    return true;
                }
                // - Yeast deletion mutants (rad51Δ) already caught in try_format_allele;
                if local_ctx == SymbolContext::Gene {
                    return is_known_human_gene(core)
                        || is_known_mouse_gene(core)
                        || is_extended_hgnc_symbol(core)
                        || is_known_zebrafish_gene(core)
                        || is_drosophila_gene(core)
                        || (!in_all_caps_phrase && is_generic_hgnc_symbol(core));
                }
                false
            }
        }
    }
}

/// Render a sequence of [`Run`]s into a plain Unicode preview string using Unicode subscript and
/// superscript glyphs where available (useful for tooltips, logs, and plain-text diffs).
pub fn runs_to_unicode_string(runs: &[Run]) -> String {
    let mut out = String::new();
    for r in runs {
        match r.baseline {
            Baseline::Normal => out.push_str(&r.text),
            Baseline::Sub => {
                for c in r.text.chars() {
                    out.push(to_unicode_sub(c).unwrap_or(c));
                }
            }
            Baseline::Super => {
                if !r.text.is_empty() && r.text.chars().all(|c| to_unicode_super(c).is_some()) {
                    for c in r.text.chars() {
                        out.push(to_unicode_super(c).unwrap_or(c));
                    }
                } else if !r.text.is_empty() {
                    // Preserve clean caret notation on complex alleles (e.g. Apc^Min/+, Kras^G12D/+)
                    // rather than half-superscripted gibberish like `ApcMⁱⁿ/⁺`.
                    out.push('^');
                    out.push_str(&r.text);
                }
            }
        }
    }
    out
}

fn to_unicode_sub(c: char) -> Option<char> {
    match c {
        '0' => Some('₀'),
        '1' => Some('₁'),
        '2' => Some('₂'),
        '3' => Some('₃'),
        '4' => Some('₄'),
        '5' => Some('₅'),
        '6' => Some('₆'),
        '7' => Some('₇'),
        '8' => Some('₈'),
        '9' => Some('₉'),
        '+' => Some('₊'),
        '-' | '\u{2212}' => Some('₋'),
        '=' => Some('₌'),
        '(' => Some('₍'),
        ')' => Some('₎'),
        'a' => Some('ₐ'),
        'e' => Some('ₑ'),
        'h' => Some('ₕ'),
        'i' => Some('ᵢ'),
        'j' => Some('ⱼ'),
        'k' => Some('ₖ'),
        'l' => Some('ₗ'),
        'm' => Some('ₘ'),
        'n' => Some('ₙ'),
        'o' => Some('ₒ'),
        'p' => Some('ₚ'),
        'r' => Some('ᵣ'),
        's' => Some('ₛ'),
        't' => Some('ₜ'),
        'u' => Some('ᵤ'),
        'v' => Some('ᵥ'),
        'x' => Some('ₓ'),
        _ => None,
    }
}

fn to_unicode_super(c: char) -> Option<char> {
    match c {
        '0' => Some('⁰'),
        '1' => Some('¹'),
        '2' => Some('²'),
        '3' => Some('³'),
        '4' => Some('⁴'),
        '5' => Some('⁵'),
        '6' => Some('⁶'),
        '7' => Some('⁷'),
        '8' => Some('⁸'),
        '9' => Some('⁹'),
        '+' => Some('⁺'),
        '-' | '\u{2212}' => Some('⁻'),
        '=' => Some('⁼'),
        '(' => Some('⁽'),
        ')' => Some('⁾'),
        'n' => Some('ⁿ'),
        'i' => Some('ⁱ'),
        '•' => Some('•'),
        _ => None,
    }
}

// ---------------------------------------------------------------------------------------------
// Internal tokenizer and rule matchers
// ---------------------------------------------------------------------------------------------

type Frag = (String, bool, Baseline);

struct RawTok<'a> {
    text: &'a str,
    is_ws: bool,
}

fn split_preserving_whitespace(s: &str) -> Vec<RawTok<'_>> {
    let mut out = Vec::new();
    let mut start = 0;
    let mut prev_ws: Option<bool> = None;
    for (i, c) in s.char_indices() {
        let ws = c.is_whitespace();
        if prev_ws.is_some_and(|p| p != ws) {
            out.push(RawTok {
                text: &s[start..i],
                is_ws: prev_ws.unwrap(),
            });
            start = i;
        }
        prev_ws = Some(ws);
    }
    if start < s.len() {
        out.push(RawTok {
            text: &s[start..],
            is_ws: prev_ws.unwrap_or(false),
        });
    }
    out
}

fn peel_punctuation(tok: &str) -> (&str, &str, &str) {
    let mut start = 0;
    for (i, c) in tok.char_indices() {
        if matches!(c, '(' | '[' | '{' | '"' | '\'' | '“' | '‘') {
            start = i + c.len_utf8();
        } else {
            break;
        }
    }
    let mut end = tok.len();
    for (i, c) in tok[start..].char_indices().rev() {
        let abs = start + i;
        // Preserve trailing '+' / '-' for chemical ions and genotypes (H+, Cl-, PO4^3-, Trp53-/-),
        // and preserve trailing '-' on "cis-" / "trans-".
        if matches!(c, ')' | ']' | '}' | ',' | ';' | ':' | '!' | '?' | '"' | '\'' | '”' | '’') {
            end = abs;
        } else if c == '.' {
            // Keep trailing period on abbreviations like "E." or "al." only when handled by Latin matcher;
            // here peel sentence-ending period unless the token is a single uppercase letter + '.'.
            let prefix = &tok[start..abs];
            if prefix.len() == 1 && prefix.bytes().all(|b| b.is_ascii_uppercase()) {
                break;
            }
            end = abs;
        } else {
            break;
        }
    }
    (&tok[..start], &tok[start..end], &tok[end..])
}

fn peel_latin_word(tok: &str, peel_left: bool, peel_right: bool) -> (&str, &str, &str) {
    let mut start = 0;
    if peel_left {
        for (i, c) in tok.char_indices() {
            if matches!(c, '(' | '[' | '{' | '"' | '\'' | '“' | '‘') {
                start = i + c.len_utf8();
            } else {
                break;
            }
        }
    }
    let mut end = tok.len();
    if peel_right {
        for (i, c) in tok[start..].char_indices().rev() {
            let abs = start + i;
            if matches!(c, ')' | ']' | '}' | ',' | ';' | ':' | '!' | '?' | '"' | '\'' | '”' | '’') {
                end = abs;
            } else if c == '.' {
                // Keep the period if this is `al.` (part of `et al.`).
                if tok[start..=abs].eq_ignore_ascii_case("al.") {
                    break;
                }
                end = abs;
            } else {
                break;
            }
        }
    }
    (&tok[..start], &tok[start..end], &tok[end..])
}

fn prev_non_ws_core<'a>(tokens: &[RawTok<'a>], idx: usize) -> Option<&'a str> {
    (0..idx).rev().find(|&i| !tokens[i].is_ws).map(|i| {
        let (_, c, _) = peel_punctuation(tokens[i].text);
        c
    })
}

fn next_non_ws_core<'a>(tokens: &[RawTok<'a>], idx: usize) -> Option<&'a str> {
    ((idx + 1)..tokens.len())
        .find(|&i| !tokens[i].is_ws)
        .map(|i| {
            let (_, c, _) = peel_punctuation(tokens[i].text);
            c
        })
}

fn looks_like_number(s: &str) -> bool {
    if s.is_empty() {
        return false;
    }
    let s = s
        .strip_prefix('-')
        .or_else(|| s.strip_prefix(UNICODE_MINUS))
        .or_else(|| s.strip_prefix('+'))
        .or_else(|| s.strip_prefix('±'))
        .unwrap_or(s);
    if s.is_empty() {
        return false;
    }
    let mut has_digit = false;
    let mut dots = 0usize;
    let bytes = s.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        match bytes[i] {
            b'0'..=b'9' => has_digit = true,
            b'.' => {
                dots += 1;
                if dots > 1 {
                    return false;
                }
            }
            b'e' | b'E' => {
                if !has_digit || i + 1 >= bytes.len() {
                    return false;
                }
                let exp = &s[i + 1..];
                let exp = exp
                    .strip_prefix('-')
                    .or_else(|| exp.strip_prefix('+'))
                    .or_else(|| exp.strip_prefix(UNICODE_MINUS))
                    .unwrap_or(exp);
                return !exp.is_empty() && exp.bytes().all(|b| b.is_ascii_digit());
            }
            _ => return false,
        }
        i += 1;
    }
    has_digit
}

fn try_format_negative_number(core: &str) -> Option<String> {
    let rest = core.strip_prefix('-')?;
    if !looks_like_number(rest) || rest.starts_with('-') || rest.starts_with('+') {
        return None;
    }
    Some(format!("{UNICODE_MINUS}{rest}"))
}

fn try_format_scientific_number(core: &str) -> Option<Vec<Frag>> {
    // Match `[±+-]?<digits>(.<digits>)?[eE][+-]?<digits>`
    let (sign, rest) = if let Some(r) = core.strip_prefix('-') {
        (Some(UNICODE_MINUS), r)
    } else if let Some(r) = core.strip_prefix(UNICODE_MINUS) {
        (Some(UNICODE_MINUS), r)
    } else if let Some(r) = core.strip_prefix('+') {
        (Some('+'), r)
    } else {
        (None, core)
    };
    let e_pos = rest.find(['e', 'E'])?;
    let mantissa = &rest[..e_pos];
    let exp_raw = &rest[e_pos + 1..];
    if mantissa.is_empty() || exp_raw.is_empty() {
        return None;
    }
    if !mantissa
        .bytes()
        .all(|b| b.is_ascii_digit() || b == b'.')
        || !mantissa.bytes().any(|b| b.is_ascii_digit())
    {
        return None;
    }
    let (exp_neg, exp_digits) = if let Some(d) = exp_raw.strip_prefix('-') {
        (true, d)
    } else if let Some(d) = exp_raw.strip_prefix(UNICODE_MINUS) {
        (true, d)
    } else if let Some(d) = exp_raw.strip_prefix('+') {
        (false, d)
    } else {
        (false, exp_raw)
    };
    if exp_digits.is_empty() || !exp_digits.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let mut base = String::new();
    if let Some(s) = sign {
        base.push(s);
    }
    base.push_str(mantissa);
    base.push(UNICODE_THIN_SPACE);
    base.push(UNICODE_TIMES);
    base.push(UNICODE_THIN_SPACE);
    base.push_str("10");

    let exp_str = if exp_neg {
        format!("{UNICODE_MINUS}{exp_digits}")
    } else {
        exp_digits.to_owned()
    };
    Some(vec![
        (base, false, Baseline::Normal),
        (exp_str, false, Baseline::Super),
    ])
}

fn looks_like_simple_unsigned_number(s: &str) -> bool {
    if s.is_empty() {
        return false;
    }
    let mut has_digit = false;
    let mut dots = 0usize;
    for &b in s.as_bytes() {
        match b {
            b'0'..=b'9' => has_digit = true,
            b'.' => {
                dots += 1;
                if dots > 1 {
                    return false;
                }
            }
            _ => return false,
        }
    }
    has_digit
}

fn split_numeric_range(s: &str) -> Option<(&str, &str)> {
    let (lhs, rhs) = s.split_once('-').or_else(|| s.split_once('\u{2013}'))?;
    if looks_like_simple_unsigned_number(lhs) && looks_like_simple_unsigned_number(rhs) {
        Some((lhs, rhs))
    } else {
        None
    }
}

fn looks_like_number_or_range(s: &str) -> bool {
    looks_like_number(s) || split_numeric_range(s).is_some()
}

fn try_format_numeric_range(core: &str) -> Option<String> {
    let (lhs, rhs) = split_numeric_range(core)?;
    Some(format!("{lhs}\u{2013}{rhs}"))
}

fn is_figure_or_panel_cue(word: &str) -> bool {
    let w = word.to_ascii_lowercase();
    matches!(
        w.as_str(),
        "fig"
            | "fig."
            | "figs"
            | "figs."
            | "figure"
            | "figures"
            | "panel"
            | "panels"
            | "sfig"
            | "sfig."
            | "supp"
            | "supp."
            | "supplementary"
            | "extended"
            | "subunit"
            | "subunits"
            | "stage"
            | "stages"
            | "group"
            | "groups"
            | "lane"
            | "lanes"
            | "well"
            | "wells"
            | "clone"
            | "clones"
            | "cohort"
            | "cohorts"
    )
}

fn is_count_noun(word: &str) -> bool {
    let w = word.to_ascii_lowercase();
    matches!(
        w.as_str(),
        "cell"
            | "cells"
            | "read"
            | "reads"
            | "nuclei"
            | "nucleus"
            | "spot"
            | "spots"
            | "umi"
            | "umis"
            | "transcript"
            | "transcripts"
            | "gene"
            | "genes"
            | "peak"
            | "peaks"
            | "variant"
            | "variants"
            | "snp"
            | "snps"
            | "sample"
            | "samples"
            | "patient"
            | "patients"
            | "donor"
            | "donors"
            | "molecule"
            | "molecules"
            | "particle"
            | "particles"
            | "event"
            | "events"
            | "count"
            | "counts"
            | "clone"
            | "clones"
            | "barcode"
            | "barcodes"
            | "guide"
            | "guides"
            | "sequence"
            | "sequences"
            | "base"
            | "bases"
    )
}

fn is_all_caps_word(s: &str) -> bool {
    let mut has_upper = false;
    for c in s.chars() {
        if c.is_ascii_lowercase() {
            return false;
        }
        if c.is_ascii_uppercase() {
            has_upper = true;
        }
    }
    has_upper
}

fn is_short_genotype_tag(s: &str) -> bool {
    matches!(s, "KO" | "KD" | "KI" | "WT" | "OE" | "CTRL")
}

/// Returns true when the whole input is an ALL-CAPS phrase/header (e.g. "DIFFERENTIAL GENE EXPRESSION")
/// rather than a compact gene + genotype tag like `"TP53 KO"` or single symbol `"TP53"`.
fn is_all_caps_header(tokens: &[RawTok<'_>], word_indices: &[usize]) -> bool {
    let mut alpha_words: Vec<&str> = Vec::new();
    for &idx in word_indices {
        let (_, core, _) = peel_punctuation(tokens[idx].text);
        if core.chars().any(|c| c.is_ascii_lowercase()) {
            return false;
        }
        if core.chars().any(|c| c.is_ascii_uppercase()) {
            alpha_words.push(core);
        }
    }
    if alpha_words.len() < 2 {
        return false;
    }
    if alpha_words.len() == 2
        && ((is_known_human_gene(alpha_words[0]) && is_short_genotype_tag(alpha_words[1]))
            || (is_short_genotype_tag(alpha_words[0]) && is_known_human_gene(alpha_words[1])))
    {
        return false;
    }
    true
}

/// Returns true when a token sits inside a local ALL-CAPS phrase of >= 3 consecutive ALL-CAPS words
/// (or >= 2 non-gene ALL-CAPS words), preventing generic HGNC false positives inside uppercase headings.
fn is_in_all_caps_phrase(tokens: &[RawTok<'_>], word_indices: &[usize], token_idx: usize) -> bool {
    let Ok(pos) = word_indices.binary_search(&token_idx) else {
        return false;
    };
    let (_, cur, _) = peel_punctuation(tokens[token_idx].text);
    if !is_all_caps_word(cur) {
        return false;
    }
    let mut left = pos;
    while left > 0 {
        let (_, prev, _) = peel_punctuation(tokens[word_indices[left - 1]].text);
        if is_all_caps_word(prev) {
            left -= 1;
        } else {
            break;
        }
    }
    let mut right = pos;
    while right + 1 < word_indices.len() {
        let (_, next, _) = peel_punctuation(tokens[word_indices[right + 1]].text);
        if is_all_caps_word(next) {
            right += 1;
        } else {
            break;
        }
    }
    let run_len = right - left + 1;
    if run_len >= 3 {
        // Skip only if the run contains at least one non-gene/header/cue word (avoiding e.g. "TP53 BRCA1 SOX9 mRNA").
        let has_non_gene_word = (left..=right).any(|p| {
            let (_, w, _) = peel_punctuation(tokens[word_indices[p]].text);
            !is_known_human_gene(w)
        });
        return has_non_gene_word;
    }
    false
}

fn try_split_number_and_unit(
    core: &str,
    prev_word: Option<&str>,
    next_word: Option<&str>,
) -> Option<Vec<Frag>> {
    // Support attached range + SI unit like `10-20uM` or `10–20mM`.
    let bytes = core.as_bytes();
    let mut idx = 0;
    if core.starts_with('-') || core.starts_with('+') {
        idx = 1;
    } else if core.starts_with(UNICODE_MINUS) {
        idx = UNICODE_MINUS.len_utf8();
    }
    let num_start = idx;
    let mut seen_digit = false;
    let mut seen_dot = false;
    while idx < bytes.len() {
        match bytes[idx] {
            b'0'..=b'9' => {
                seen_digit = true;
                idx += 1;
            }
            b'.' if !seen_dot => {
                seen_dot = true;
                idx += 1;
            }
            _ => break,
        }
    }
    if !seen_digit || idx == num_start || idx >= core.len() {
        return None;
    }

    // Optional range tail `-<digits>(.<digits>)?` or `–<digits>(.<digits>)?` before unit.
    let mut range_num: Option<String> = None;
    let rest_after_first = &core[idx..];
    let dash_len = if rest_after_first.starts_with('-') {
        Some(1usize)
    } else if rest_after_first.starts_with('\u{2013}') {
        Some('\u{2013}'.len_utf8())
    } else {
        None
    };
    if let Some(dlen) = dash_len {
        let mut r_idx = idx + dlen;
        let r_start = r_idx;
        let mut r_digit = false;
        let mut r_dot = false;
        while r_idx < bytes.len() {
            match bytes[r_idx] {
                b'0'..=b'9' => {
                    r_digit = true;
                    r_idx += 1;
                }
                b'.' if !r_dot => {
                    r_dot = true;
                    r_idx += 1;
                }
                _ => break,
            }
        }
        if r_digit && r_idx > r_start && r_idx < core.len() {
            let lhs = try_format_negative_number(&core[..idx])
                .unwrap_or_else(|| core[..idx].to_owned());
            let rhs = &core[r_start..r_idx];
            range_num = Some(format!("{lhs}\u{2013}{rhs}"));
            idx = r_idx;
        }
    }

    let num_part = &core[..idx];
    let unit_part = &core[idx..];
    if !is_si_unit(unit_part) {
        return None;
    }
    // Never auto-split attached single-letter units (`16s rRNA`, `40K`, `Subunit 1A`, `Stage 3d`,
    // `Group 2g`, `Fig. 1d`, `50K cells`, `10M reads`) — only multi-char or compound units (`50um`,
    // `10mM`, `1.4nM`, `10-20uM`, `mg/mL`, `°C`) are split when attached without whitespace.
    if unit_part.chars().count() == 1 {
        let _ = (prev_word, next_word);
        return None;
    }
    let num_formatted = range_num.unwrap_or_else(|| {
        try_format_negative_number(num_part).unwrap_or_else(|| num_part.to_owned())
    });
    let unit_formatted = normalize_micro_unit(unit_part);
    Some(vec![(
        format!("{num_formatted}{UNICODE_THIN_SPACE}{unit_formatted}"),
        false,
        Baseline::Normal,
    )])
}

fn is_si_unit(u: &str) -> bool {
    if SI_UNITS.contains(&u) {
        return true;
    }
    // Support compound units like `mg/mL`, `ug/mL`, `kcal/mol`, `um/s`.
    if let Some((num, den)) = u.split_once('/') {
        return !num.is_empty()
            && !den.is_empty()
            && (SI_UNITS.contains(&num) || matches!(num, "cells" | "U" | "IU" | "copies" | "reads"))
            && SI_UNITS.contains(&den);
    }
    false
}

fn normalize_micro_unit(u: &str) -> String {
    if let Some((num, den)) = u.split_once('/') {
        return format!("{}/{}", normalize_micro_unit(num), normalize_micro_unit(den));
    }
    // Replace Greek lowercase mu `U+03BC` with standard micro sign `U+00B5` or leading ASCII `u`.
    if let Some(rest) = u.strip_prefix('\u{03BC}') {
        return format!("{UNICODE_MICRO}{rest}");
    }
    if matches!(
        u,
        "um" | "uM" | "uL" | "ul" | "ug" | "us" | "uA" | "uV" | "uW" | "uN" | "uJ" | "umol" | "uMol"
    ) {
        return format!("{UNICODE_MICRO}{}", &u[1..]);
    }
    u.to_owned()
}

fn try_format_latin_prefix(core: &str) -> Option<Vec<Frag>> {
    for prefix in ["cis-", "trans-"] {
        if core.eq_ignore_ascii_case(prefix) {
            let stem = &core[..core.len() - 1];
            return Some(vec![
                (stem.to_owned(), true, Baseline::Normal),
                ("-".to_owned(), false, Baseline::Normal),
            ]);
        }
        if core.len() > prefix.len()
            && core.as_bytes()[..prefix.len()].eq_ignore_ascii_case(prefix.as_bytes())
        {
            let stem = &core[..prefix.len() - 1];
            let tail = &core[prefix.len() - 1..];
            return Some(vec![
                (stem.to_owned(), true, Baseline::Normal),
                (tail.to_owned(), false, Baseline::Normal),
            ]);
        }
    }
    None
}

fn is_comparator(tok: &str) -> bool {
    matches!(
        tok,
        "=" | "<" | ">" | "<=" | ">=" | "≤" | "≥" | "≈" | "~" | "≠"
    )
}

fn is_canonical_potency_quantile(digits: &str) -> bool {
    matches!(
        digits,
        "10" | "20" | "25" | "50" | "75" | "80" | "90" | "95" | "99"
    )
}

fn try_format_stat_or_biophysical(
    core: &str,
    next_word: Option<&str>,
    prev_word: Option<&str>,
) -> Option<Vec<Frag>> {
    let followed_by_cmp = next_word.is_some_and(is_comparator);

    // 1. Assay / pharmacological potency indices restricted to canonical quantiles
    //    (IC50, EC50, LD50, IC90, TCID50, ...) so non-quantiles like `LC3` stay upright.
    for prefix in ["IC", "EC", "LD", "ED", "GI", "CC", "LC", "TCID"] {
        if let Some(digits) = core.strip_prefix(prefix) {
            if is_canonical_potency_quantile(digits) {
                return Some(vec![
                    (prefix.to_owned(), false, Baseline::Normal),
                    (digits.to_owned(), false, Baseline::Sub),
                ]);
            }
        }
    }

    // 2. Equilibrium / kinetic constants:
    //    - Mixed-case `Kd`/`Ki`/`Km` unconditionally format as *K*_d / *K*_i / *K*_m.
    //    - All-caps `KD`/`KI`/`KM` require a following comparator (`KD = 1.4 nM`) so
    //      knockdown (`TP53 KD`) and knock-in (`KI`) are never misformatted.
    match core {
        "Kd" => {
            return Some(vec![
                ("K".to_owned(), true, Baseline::Normal),
                ("d".to_owned(), false, Baseline::Sub),
            ]);
        }
        "KD" if followed_by_cmp => {
            return Some(vec![
                ("K".to_owned(), true, Baseline::Normal),
                ("D".to_owned(), false, Baseline::Sub),
            ]);
        }
        "Ki" => {
            return Some(vec![
                ("K".to_owned(), true, Baseline::Normal),
                ("i".to_owned(), false, Baseline::Sub),
            ]);
        }
        "KI" if followed_by_cmp => {
            return Some(vec![
                ("K".to_owned(), true, Baseline::Normal),
                ("I".to_owned(), false, Baseline::Sub),
            ]);
        }
        "Km" => {
            return Some(vec![
                ("K".to_owned(), true, Baseline::Normal),
                ("m".to_owned(), false, Baseline::Sub),
            ]);
        }
        "KM" if followed_by_cmp => {
            return Some(vec![
                ("K".to_owned(), true, Baseline::Normal),
                ("M".to_owned(), false, Baseline::Sub),
            ]);
        }
        "Kcat" | "kcat" => {
            return Some(vec![
                ("k".to_owned(), true, Baseline::Normal),
                ("cat".to_owned(), false, Baseline::Sub),
            ]);
        }
        "kcat/Km" | "kcat/KM" | "Kcat/Km" => {
            return Some(vec![
                ("k".to_owned(), true, Baseline::Normal),
                ("cat".to_owned(), false, Baseline::Sub),
                ("/".to_owned(), false, Baseline::Normal),
                ("K".to_owned(), true, Baseline::Normal),
                ("m".to_owned(), false, Baseline::Sub),
            ]);
        }
        "kon" => {
            return Some(vec![
                ("k".to_owned(), true, Baseline::Normal),
                ("on".to_owned(), false, Baseline::Sub),
            ]);
        }
        "koff" => {
            return Some(vec![
                ("k".to_owned(), true, Baseline::Normal),
                ("off".to_owned(), false, Baseline::Sub),
            ]);
        }
        "Vmax" => {
            return Some(vec![
                ("V".to_owned(), true, Baseline::Normal),
                ("max".to_owned(), false, Baseline::Sub),
            ]);
        }
        "pKa" => {
            return Some(vec![
                ("p".to_owned(), false, Baseline::Normal),
                ("K".to_owned(), true, Baseline::Normal),
                ("a".to_owned(), false, Baseline::Sub),
            ]);
        }
        "t1/2" => {
            return Some(vec![
                ("t".to_owned(), true, Baseline::Normal),
                ("1/2".to_owned(), false, Baseline::Sub),
            ]);
        }
        "R^2" | "r^2" => {
            let sym = &core[..1];
            return Some(vec![
                (sym.to_owned(), true, Baseline::Normal),
                ("2".to_owned(), false, Baseline::Super),
            ]);
        }
        "p-value" | "P-value" => {
            return Some(vec![
                (core[..1].to_owned(), true, Baseline::Normal),
                ("-value".to_owned(), false, Baseline::Normal),
            ]);
        }
        _ => {}
    }

    // 3. Statistical symbols followed by comparator: `p < 0.001` -> `*p* < 0.001`, `P < 0.001` -> `*P* < 0.001`,
    //    `n = 12` -> `*n* = 12`, `R2 = 0.98` -> `*R*^2 = 0.98`.
    if followed_by_cmp {
        match core {
            "p" | "P" | "n" | "N" | "r" | "t" | "F" | "z" | "Z" => {
                return Some(vec![(core.to_owned(), true, Baseline::Normal)]);
            }
            "R2" => {
                return Some(vec![
                    ("R".to_owned(), true, Baseline::Normal),
                    ("2".to_owned(), false, Baseline::Super),
                ]);
            }
            _ => {}
        }
    }

    // 4. Embedded comparator without spaces, e.g. `p<0.001`, `P<0.001`, `n=12`, `R^2=0.95`, `KD=1.4nM`.
    for cmp in ["<=", ">=", "≤", "≥", "<", ">", "="] {
        if let Some((lhs, rhs)) = core.split_once(cmp) {
            if !rhs.is_empty() {
                let lhs_frags = match lhs {
                    "p" | "P" | "n" | "N" | "r" | "t" | "F" => {
                        Some(vec![(lhs.to_owned(), true, Baseline::Normal)])
                    }
                    "R^2" | "R2" => Some(vec![
                        ("R".to_owned(), true, Baseline::Normal),
                        ("2".to_owned(), false, Baseline::Super),
                    ]),
                    "Kd" | "KD" => Some(vec![
                        ("K".to_owned(), true, Baseline::Normal),
                        (if lhs == "KD" { "D" } else { "d" }.to_owned(), false, Baseline::Sub),
                    ]),
                    "Ki" | "KI" => Some(vec![
                        ("K".to_owned(), true, Baseline::Normal),
                        (if lhs == "KI" { "I" } else { "i" }.to_owned(), false, Baseline::Sub),
                    ]),
                    "Km" | "KM" => Some(vec![
                        ("K".to_owned(), true, Baseline::Normal),
                        (if lhs == "KM" { "M" } else { "m" }.to_owned(), false, Baseline::Sub),
                    ]),
                    _ => None,
                };
                if let Some(mut frags) = lhs_frags {
                    frags.push((cmp.to_owned(), false, Baseline::Normal));
                    if let Some(unit_frags) = try_split_number_and_unit(rhs, None, next_word) {
                        frags.extend(unit_frags);
                    } else if let Some(sci) = try_format_scientific_number(rhs) {
                        frags.extend(sci);
                    } else if let Some(neg) = try_format_negative_number(rhs) {
                        frags.push((neg, false, Baseline::Normal));
                    } else {
                        frags.push((rhs.to_owned(), false, Baseline::Normal));
                    }
                    return Some(frags);
                }
            }
        }
    }

    // 5. `p`/`P` after `adjusted` (preserving input casing).
    if matches!(core, "p" | "P")
        && prev_word.is_some_and(|w| w.eq_ignore_ascii_case("adjusted"))
    {
        return Some(vec![(core.to_owned(), true, Baseline::Normal)]);
    }

    None
}

fn try_format_chemical(core: &str) -> Option<Vec<Frag>> {
    // Curated exact chemical formulas and ions (including explicit caret charge forms).
    let frags: Vec<(&str, Baseline)> = match core {
        "Ca2+" | "Ca^2+" => vec![("Ca", Baseline::Normal), ("2+", Baseline::Super)],
        "Mg2+" | "Mg^2+" => vec![("Mg", Baseline::Normal), ("2+", Baseline::Super)],
        "Fe2+" | "Fe^2+" => vec![("Fe", Baseline::Normal), ("2+", Baseline::Super)],
        "Fe3+" | "Fe^3+" => vec![("Fe", Baseline::Normal), ("3+", Baseline::Super)],
        "Zn2+" | "Zn^2+" => vec![("Zn", Baseline::Normal), ("2+", Baseline::Super)],
        "Cu2+" | "Cu^2+" => vec![("Cu", Baseline::Normal), ("2+", Baseline::Super)],
        "Mn2+" | "Mn^2+" => vec![("Mn", Baseline::Normal), ("2+", Baseline::Super)],
        "H+" | "H^+" => vec![("H", Baseline::Normal), ("+", Baseline::Super)],
        "Na+" | "Na^+" => vec![("Na", Baseline::Normal), ("+", Baseline::Super)],
        "K+" | "K^+" => vec![("K", Baseline::Normal), ("+", Baseline::Super)],
        "Li+" | "Li^+" => vec![("Li", Baseline::Normal), ("+", Baseline::Super)],
        "Cl-" | "Cl^-" => vec![("Cl", Baseline::Normal), ("\u{2212}", Baseline::Super)],
        "OH-" | "OH^-" => vec![("OH", Baseline::Normal), ("\u{2212}", Baseline::Super)],
        "CO2" => vec![("CO", Baseline::Normal), ("2", Baseline::Sub)],
        "O2" => vec![("O", Baseline::Normal), ("2", Baseline::Sub)],
        "N2" => vec![("N", Baseline::Normal), ("2", Baseline::Sub)],
        "H2" => vec![("H", Baseline::Normal), ("2", Baseline::Sub)],
        "H2O" => vec![
            ("H", Baseline::Normal),
            ("2", Baseline::Sub),
            ("O", Baseline::Normal),
        ],
        "H2O2" => vec![
            ("H", Baseline::Normal),
            ("2", Baseline::Sub),
            ("O", Baseline::Normal),
            ("2", Baseline::Sub),
        ],
        "NH3" => vec![("NH", Baseline::Normal), ("3", Baseline::Sub)],
        "NH4+" | "NH4^+" => vec![
            ("NH", Baseline::Normal),
            ("4", Baseline::Sub),
            ("+", Baseline::Super),
        ],
        "CH4" => vec![("CH", Baseline::Normal), ("4", Baseline::Sub)],
        "NO2" => vec![("NO", Baseline::Normal), ("2", Baseline::Sub)],
        "NO3-" | "NO3^-" => vec![
            ("NO", Baseline::Normal),
            ("3", Baseline::Sub),
            ("\u{2212}", Baseline::Super),
        ],
        "SO2" => vec![("SO", Baseline::Normal), ("2", Baseline::Sub)],
        "SO4^2-" | "SO42-" => vec![
            ("SO", Baseline::Normal),
            ("4", Baseline::Sub),
            ("2\u{2212}", Baseline::Super),
        ],
        "PO4^3-" | "PO43-" => vec![
            ("PO", Baseline::Normal),
            ("4", Baseline::Sub),
            ("3\u{2212}", Baseline::Super),
        ],
        "HPO4^2-" | "HPO42-" => vec![
            ("HPO", Baseline::Normal),
            ("4", Baseline::Sub),
            ("2\u{2212}", Baseline::Super),
        ],
        "H2PO4-" | "H2PO4^-" => vec![
            ("H", Baseline::Normal),
            ("2", Baseline::Sub),
            ("PO", Baseline::Normal),
            ("4", Baseline::Sub),
            ("\u{2212}", Baseline::Super),
        ],
        "HCO3-" | "HCO3^-" => vec![
            ("HCO", Baseline::Normal),
            ("3", Baseline::Sub),
            ("\u{2212}", Baseline::Super),
        ],
        "CO3^2-" | "CO32-" => vec![
            ("CO", Baseline::Normal),
            ("3", Baseline::Sub),
            ("2\u{2212}", Baseline::Super),
        ],
        "CaCl2" => vec![("CaCl", Baseline::Normal), ("2", Baseline::Sub)],
        "MgCl2" => vec![("MgCl", Baseline::Normal), ("2", Baseline::Sub)],
        "H2SO4" => vec![
            ("H", Baseline::Normal),
            ("2", Baseline::Sub),
            ("SO", Baseline::Normal),
            ("4", Baseline::Sub),
        ],
        "H3PO4" => vec![
            ("H", Baseline::Normal),
            ("3", Baseline::Sub),
            ("PO", Baseline::Normal),
            ("4", Baseline::Sub),
        ],
        "HNO3" => vec![("HNO", Baseline::Normal), ("3", Baseline::Sub)],
        "Na2HPO4" => vec![
            ("Na", Baseline::Normal),
            ("2", Baseline::Sub),
            ("HPO", Baseline::Normal),
            ("4", Baseline::Sub),
        ],
        "KH2PO4" => vec![
            ("KH", Baseline::Normal),
            ("2", Baseline::Sub),
            ("PO", Baseline::Normal),
            ("4", Baseline::Sub),
        ],
        "K2HPO4" => vec![
            ("K", Baseline::Normal),
            ("2", Baseline::Sub),
            ("HPO", Baseline::Normal),
            ("4", Baseline::Sub),
        ],
        "NaHCO3" => vec![("NaHCO", Baseline::Normal), ("3", Baseline::Sub)],
        "Na2CO3" => vec![
            ("Na", Baseline::Normal),
            ("2", Baseline::Sub),
            ("CO", Baseline::Normal),
            ("3", Baseline::Sub),
        ],
        "NH4Cl" => vec![
            ("NH", Baseline::Normal),
            ("4", Baseline::Sub),
            ("Cl", Baseline::Normal),
        ],
        "CH3COOH" => vec![
            ("CH", Baseline::Normal),
            ("3", Baseline::Sub),
            ("COOH", Baseline::Normal),
        ],
        "C6H12O6" => vec![
            ("C", Baseline::Normal),
            ("6", Baseline::Sub),
            ("H", Baseline::Normal),
            ("12", Baseline::Sub),
            ("O", Baseline::Normal),
            ("6", Baseline::Sub),
        ],
        "O2•-" | "O2•\u{2212}" | "O2.-" | "O2^•-" | "O2•^-" => vec![
            ("O", Baseline::Normal),
            ("2", Baseline::Sub),
            ("•\u{2212}", Baseline::Super),
        ],
        "NAD+" | "NAD^+" => vec![("NAD", Baseline::Normal), ("+", Baseline::Super)],
        "NADP+" | "NADP^+" => vec![("NADP", Baseline::Normal), ("+", Baseline::Super)],
        "FADH2" => vec![("FADH", Baseline::Normal), ("2", Baseline::Sub)],
        _ => return None,
    };
    Some(
        frags
            .into_iter()
            .map(|(t, bl)| (t.to_owned(), false, bl))
            .collect(),
    )
}

fn try_format_isotope(core: &str) -> Option<Vec<Frag>> {
    // Canonical IUPAC biological stable & radioactive isotopes (standalone or compound-prefixed,
    // e.g. `13C`, `15N`, `32P`, `14C`, `3H`, `35S`, `13C-glucose`, `15N-labeled`).
    const ISOTOPES: &[(&str, &str)] = &[
        ("13", "C"),
        ("14", "C"),
        ("15", "N"),
        ("18", "O"),
        ("18", "F"),
        ("2", "H"),
        ("3", "H"),
        ("32", "P"),
        ("33", "P"),
        ("35", "S"),
        ("45", "Ca"),
        ("51", "Cr"),
        ("125", "I"),
        ("131", "I"),
    ];
    for &(mass, elem) in ISOTOPES {
        if let Some(after_mass) = core.strip_prefix(mass) {
            if let Some(rest) = after_mass.strip_prefix(elem) {
                if rest.is_empty() || rest.starts_with('-') {
                    return Some(vec![
                        (mass.to_owned(), false, Baseline::Super),
                        (format!("{elem}{rest}"), false, Baseline::Normal),
                    ]);
                }
            }
        }
    }
    None
}

fn try_format_caret_exponent(core: &str) -> Option<Vec<Frag>> {
    // Support numeric & SI-unit caret exponents: `10^6`, `10^-3`, `cm^2`, `s^-1`, `M^-1`, `um^2`.
    let (base, exp_raw) = core.split_once('^')?;
    if base.is_empty() || exp_raw.is_empty() {
        return None;
    }
    let (neg, digits) = if let Some(d) = exp_raw.strip_prefix('-') {
        (true, d)
    } else if let Some(d) = exp_raw.strip_prefix(UNICODE_MINUS) {
        (true, d)
    } else if let Some(d) = exp_raw.strip_prefix('+') {
        (false, d)
    } else {
        (false, exp_raw)
    };
    if digits.is_empty() || !digits.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let valid_base = looks_like_number(base) || is_si_unit(base);
    if !valid_base {
        return None;
    }
    let formatted_base = if is_si_unit(base) {
        normalize_micro_unit(base)
    } else {
        try_format_negative_number(base).unwrap_or_else(|| base.to_owned())
    };
    let formatted_exp = if neg {
        format!("{UNICODE_MINUS}{digits}")
    } else {
        digits.to_owned()
    };
    Some(vec![
        (formatted_base, false, Baseline::Normal),
        (formatted_exp, false, Baseline::Super),
    ])
}

fn try_format_epigenetic_or_surface_marker(core: &str) -> Option<Vec<Frag>> {
    // Epigenetic nucleotide modifications (`m6A` -> `m⁶A`, `m5C` -> `m⁵C`, `m1A`, `m7G`, `m6Am`).
    match core {
        "m6A" => {
            return Some(vec![
                ("m".to_owned(), false, Baseline::Normal),
                ("6".to_owned(), false, Baseline::Super),
                ("A".to_owned(), false, Baseline::Normal),
            ]);
        }
        "m6Am" => {
            return Some(vec![
                ("m".to_owned(), false, Baseline::Normal),
                ("6".to_owned(), false, Baseline::Super),
                ("Am".to_owned(), false, Baseline::Normal),
            ]);
        }
        "m5C" => {
            return Some(vec![
                ("m".to_owned(), false, Baseline::Normal),
                ("5".to_owned(), false, Baseline::Super),
                ("C".to_owned(), false, Baseline::Normal),
            ]);
        }
        "m1A" => {
            return Some(vec![
                ("m".to_owned(), false, Baseline::Normal),
                ("1".to_owned(), false, Baseline::Super),
                ("A".to_owned(), false, Baseline::Normal),
            ]);
        }
        "m7G" => {
            return Some(vec![
                ("m".to_owned(), false, Baseline::Normal),
                ("7".to_owned(), false, Baseline::Super),
                ("G".to_owned(), false, Baseline::Normal),
            ]);
        }
        _ => {}
    }

    // Explicit caret surface markers (`CD8^+`, `CD4^+`, `HER2^+`, `CD8^-`).
    if let Some((stem, sign)) = core.split_once('^') {
        if is_surface_marker_stem(stem) && matches!(sign, "+" | "-" | "\u{2212}") {
            let sup = if sign == "+" {
                "+".to_owned()
            } else {
                UNICODE_MINUS.to_string()
            };
            return Some(vec![
                (stem.to_owned(), false, Baseline::Normal),
                (sup, false, Baseline::Super),
            ]);
        }
    }

    // Single or chained surface markers (`CD8+`, `CD8-`, `CD4+CD25+Foxp3+`, `CD4+CD8-`, `HER2+`).
    if core.ends_with('+') || core.ends_with('-') {
        let mut frags: Vec<Frag> = Vec::new();
        let mut rest = core;
        let mut matched_any = false;
        while !rest.is_empty() {
            let pos = rest.find(['+', '-'])?;
            let stem = &rest[..pos];
            let ch = rest.as_bytes()[pos] as char;
            // Allow hyphen inside `PD-L1+` by advancing past internal `-` when followed by non-end.
            if ch == '-' && stem == "PD" && rest[pos + 1..].starts_with("L1") {
                if let Some(next_pos) = rest[pos + 1..].find(['+', '-']) {
                    let full_pos = pos + 1 + next_pos;
                    let full_stem = &rest[..full_pos];
                    let sign_ch = rest.as_bytes()[full_pos] as char;
                    frags.push((full_stem.to_owned(), false, Baseline::Normal));
                    frags.push((
                        if sign_ch == '+' {
                            "+".to_owned()
                        } else {
                            UNICODE_MINUS.to_string()
                        },
                        false,
                        Baseline::Super,
                    ));
                    rest = &rest[full_pos + 1..];
                    matched_any = true;
                    continue;
                }
            }
            if !is_surface_marker_stem(stem) {
                return None;
            }
            frags.push((stem.to_owned(), false, Baseline::Normal));
            frags.push((
                if ch == '+' {
                    "+".to_owned()
                } else {
                    UNICODE_MINUS.to_string()
                },
                false,
                Baseline::Super,
            ));
            rest = &rest[pos + 1..];
            matched_any = true;
        }
        if matched_any {
            return Some(frags);
        }
    }

    None
}

fn is_surface_marker_stem(stem: &str) -> bool {
    if let Some(rest) = stem.strip_prefix("CD") {
        let b = rest.as_bytes();
        if !b.is_empty() && b[0].is_ascii_digit() && b.len() <= 6 {
            return b.iter().all(|c| c.is_ascii_alphanumeric());
        }
    }
    matches!(
        stem,
        "HER2" | "ER" | "PR" | "PD-L1" | "PDL1" | "Ki67" | "Foxp3" | "FOXP3" | "EpCAM" | "MHC" | "HLA" | "NK1.1" | "Ly6G" | "Ly6C" | "F4/80" | "Gr1" | "c-Kit" | "Sca1"
    )
}

fn is_restriction_enzyme(core: &str) -> bool {
    RESTRICTION_ENZYMES
        .iter()
        .any(|&(prefix, suffix)| core.len() == prefix.len() + suffix.len() && core.starts_with(prefix) && core.ends_with(suffix))
}

fn is_amino_acid_letter(b: u8) -> bool {
    matches!(
        b,
        b'A' | b'C'
            | b'D'
            | b'E'
            | b'F'
            | b'G'
            | b'H'
            | b'I'
            | b'K'
            | b'L'
            | b'M'
            | b'N'
            | b'P'
            | b'Q'
            | b'R'
            | b'S'
            | b'T'
            | b'V'
            | b'W'
            | b'Y'
    )
}

/// Detect HGVS / protein amino-acid substitutions and frameshift/indel variants that MUST stay
/// upright (never italicized as HGNC genes): e.g. `V600E`, `G12D`, `L858R`, `R175H`, `T790M`,
/// `C797S`, `Q61R`, `H1047R`, `Q61*`, `V600Efs*12`, `E746_A750del`, `p.V600E`.
fn is_protein_variant(core: &str) -> bool {
    if core.starts_with("p.") && core.len() >= 4 {
        return true;
    }
    // Range indels like `E746_A750del` or `L747_P753delinsS`.
    if let Some((lhs, rhs)) = core.split_once('_') {
        if lhs.len() >= 2
            && is_amino_acid_letter(lhs.as_bytes()[0])
            && lhs.as_bytes()[1..].iter().all(u8::is_ascii_digit)
            && (rhs.contains("del") || rhs.contains("ins") || rhs.contains("dup"))
        {
            return true;
        }
    }
    let b = core.as_bytes();
    if b.len() < 3 || !is_amino_acid_letter(b[0]) {
        return false;
    }
    let mut i = 1usize;
    while i < b.len() && b[i].is_ascii_digit() {
        i += 1;
    }
    let num_digits = i - 1;
    if !(1..=5).contains(&num_digits) || i >= b.len() {
        return false;
    }
    let tail = &core[i..];
    // Single amino-acid substitution or nonsense stop (`V600E`, `G12D`, `L858R`, `R175H`, `Q61*`).
    if tail.len() == 1 && (is_amino_acid_letter(tail.as_bytes()[0]) || tail == "*") {
        return true;
    }
    // Frameshift / indel suffixes (`V600fs`, `V600Efs*12`, `F508del`, `A775ins`, `Y772dup`).
    if tail == "fs"
        || tail == "del"
        || tail == "ins"
        || tail == "dup"
        || tail.starts_with("fs*")
        || (tail.len() >= 3
            && is_amino_acid_letter(tail.as_bytes()[0])
            && (tail[1..].starts_with("fs") || tail[1..].starts_with("del")))
    {
        return true;
    }
    false
}

fn detect_species_from_text(input: &str) -> Option<SpeciesMode> {
    let lower = input.to_ascii_lowercase();
    if lower.contains("danio rerio") || lower.contains("d. rerio") || lower.contains("zebrafish") {
        return Some(SpeciesMode::ZebrafishZfin);
    }
    if lower.contains("drosophila melanogaster")
        || lower.contains("d. melanogaster")
        || lower.contains("drosophila")
    {
        return Some(SpeciesMode::DrosophilaFlybase);
    }
    if lower.contains("caenorhabditis elegans") || lower.contains("c. elegans") {
        return Some(SpeciesMode::WormbaseCelegans);
    }
    if lower.contains("saccharomyces cerevisiae")
        || lower.contains("s. cerevisiae")
        || lower.contains("budding yeast")
    {
        return Some(SpeciesMode::YeastSgd);
    }
    if lower.contains("escherichia coli")
        || lower.contains("e. coli")
        || lower.contains("bacillus subtilis")
        || lower.contains("b. subtilis")
    {
        return Some(SpeciesMode::Bacterial);
    }
    None
}

fn try_format_bacterial_gene(
    core: &str,
    effective_species: SpeciesMode,
    local_ctx: SymbolContext,
) -> Option<Vec<Frag>> {
    // Match optional trailing '+' or '-' (e.g., `lacZ+`, `recA-`).
    let (stem, charge) = if let Some(s) = core.strip_suffix('+') {
        (s, Some("+"))
    } else if let Some(s) = core.strip_suffix('-') {
        (s, Some("\u{2212}"))
    } else {
        (core, None)
    };
    if !is_bacterial_gene_stem(stem, effective_species, local_ctx) {
        return None;
    }
    let mut frags = vec![(stem.to_owned(), true, Baseline::Normal)];
    if let Some(ch) = charge {
        frags.push((ch.to_owned(), false, Baseline::Super));
    }
    Some(frags)
}

fn is_bacterial_gene_stem(
    s: &str,
    effective_species: SpeciesMode,
    local_ctx: SymbolContext,
) -> bool {
    if KNOWN_BACTERIAL_GENES.contains(&s) {
        return true;
    }
    // General E. coli 3-lowercase + 1-2 uppercase locus pattern (`dnaK`, `ompF`, `groEL`, `secY`)
    // in Bacterial mode or explicit/inferred gene context, excluding bioinformatic false positives.
    if !(effective_species == SpeciesMode::Bacterial || local_ctx == SymbolContext::Gene) {
        return false;
    }
    if NON_BACTERIAL_CAMEL_TOKENS.contains(&s) {
        return false;
    }
    let b = s.as_bytes();
    (b.len() == 4 || b.len() == 5)
        && b[0..3].iter().all(u8::is_ascii_lowercase)
        && b[3..].iter().all(u8::is_ascii_uppercase)
}

fn is_zebrafish_gene(s: &str) -> bool {
    if KNOWN_ZEBRAFISH_GENES.contains(&s) {
        return true;
    }
    let b = s.as_bytes();
    if !(3..=10).contains(&b.len()) || !b[0].is_ascii_lowercase() {
        return false;
    }
    let all_lower_or_digit = b.iter().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit());
    let has_digit = b.iter().any(u8::is_ascii_digit);
    let letters = b.iter().filter(|c| c.is_ascii_lowercase()).count();
    all_lower_or_digit && has_digit && letters >= 2
}

fn is_known_zebrafish_gene(s: &str) -> bool {
    KNOWN_ZEBRAFISH_GENES.contains(&s)
}

fn is_drosophila_gene(s: &str) -> bool {
    KNOWN_DROSOPHILA_GENES.contains(&s)
}

fn is_wormbase_gene(s: &str) -> bool {
    // 3-4 lowercase ASCII letters + '-' + 1-4 digits (+ optional single lowercase isoform letter):
    // e.g. `unc-54`, `daf-2`, `let-7`, `lin-12`, `ced-3`.
    let Some((prefix, suffix)) = s.split_once('-') else {
        return false;
    };
    let pb = prefix.as_bytes();
    let sb = suffix.as_bytes();
    if !(3..=4).contains(&pb.len()) || !pb.iter().all(u8::is_ascii_lowercase) {
        return false;
    }
    if sb.is_empty() || sb.len() > 5 || !sb[0].is_ascii_digit() {
        return false;
    }
    let digits_ok = sb.iter().all(u8::is_ascii_digit)
        || (sb.len() >= 2
            && sb[..sb.len() - 1].iter().all(u8::is_ascii_digit)
            && sb[sb.len() - 1].is_ascii_lowercase());
    if !digits_ok {
        return false;
    }
    !matches!(
        prefix,
        "cis" | "pre" | "pro" | "sub" | "non" | "iso" | "bis" | "tri" | "fig" | "day" | "hrs"
            | "min" | "sec" | "log" | "col" | "row" | "set" | "run" | "arm" | "box" | "rep"
            | "exp" | "pos" | "neg" | "top" | "mid" | "low" | "all" | "one" | "two" | "six"
            | "ten" | "anti" | "post" | "meta" | "para" | "semi" | "over" | "step" | "part"
    )
}

fn is_known_wormbase_prefix_gene(s: &str) -> bool {
    let Some((prefix, _)) = s.split_once('-') else {
        return false;
    };
    KNOWN_WORMBASE_PREFIXES.contains(&prefix)
}

fn is_yeast_protein(s: &str) -> bool {
    // SGD protein convention: TitleCase gene name + trailing 'p' (`Rad51p`, `Ura3p`, `Cdc28p`).
    let Some(stem) = s.strip_suffix('p') else {
        return false;
    };
    let b = stem.as_bytes();
    b.len() >= 4
        && b[0].is_ascii_uppercase()
        && b[1..3].iter().all(u8::is_ascii_lowercase)
        && b[3..].iter().all(u8::is_ascii_digit)
}

fn is_yeast_deletion_allele(s: &str) -> bool {
    // e.g. `rad51Δ`, `ura3Δ0`, `his3Δ1`, `leu2Δ0`.
    let Some((stem, tail)) = s.split_once('Δ') else {
        return false;
    };
    let b = stem.as_bytes();
    b.len() >= 4
        && b[0..3].iter().all(u8::is_ascii_lowercase)
        && b[3..].iter().all(u8::is_ascii_digit)
        && tail.bytes().all(|c| c.is_ascii_digit())
}

fn is_yeast_mutant(s: &str) -> bool {
    if is_yeast_deletion_allele(s) {
        return true;
    }
    let stem = s.split_once('-').map(|(a, _)| a).unwrap_or(s);
    let b = stem.as_bytes();
    b.len() >= 4
        && b[0..3].iter().all(u8::is_ascii_lowercase)
        && b[3..].iter().all(u8::is_ascii_digit)
}

fn is_known_yeast_gene(s: &str) -> bool {
    KNOWN_YEAST_GENES.contains(&s)
}

/// Extended HGNC symbols with `orf`, mitochondrial `MT-*`, `HLA-*` (with optional `*allele`),
/// hyphenated loci (`NKX2-1`, `NKX3-1`), or dotted histone loci (`H2A.Z`).
fn is_extended_hgnc_symbol(s: &str) -> bool {
    if is_always_upright_protein(s) || is_non_gene_acronym(s) {
        return false;
    }
    // Chromosome open reading frames: `C9orf72`, `C19orf12`, `CXorf21`.
    if let Some((prefix, suffix)) = s.split_once("orf") {
        let pb = prefix.as_bytes();
        let sb = suffix.as_bytes();
        if pb.len() >= 2
            && pb[0] == b'C'
            && pb[1..].iter().all(|c| c.is_ascii_digit() || *c == b'X' || *c == b'Y')
            && !sb.is_empty()
            && sb.iter().all(u8::is_ascii_digit)
        {
            return true;
        }
    }
    // Mitochondrial genes: `MT-ND1`, `MT-CO1`, `MT-ATP6`, `MT-CYB`, `MT-RNR1`.
    if let Some(rest) = s.strip_prefix("MT-") {
        if (2..=8).contains(&rest.len())
            && rest.bytes().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
        {
            return true;
        }
    }
    // HLA locus genes & alleles: `HLA-A`, `HLA-B`, `HLA-DRA`, `HLA-DRB1`, `HLA-A*02:01`.
    if let Some(rest) = s.strip_prefix("HLA-") {
        let locus = rest.split_once('*').map(|(a, _)| a).unwrap_or(rest);
        if (1..=6).contains(&locus.len())
            && locus.bytes().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
        {
            return true;
        }
    }
    // Dotted histone/variant symbols like `H2A.Z`, `H2A.X`.
    if matches!(s, "H2A.Z" | "H2A.X" | "H2AFX" | "H2AFZ") {
        return true;
    }
    // Hyphenated HGNC loci like `NKX2-1`, `NKX3-1`, `HLA-E`, `KRTAP1-1`, `RTEL1-TNFRSF6B`.
    if let Some((lhs, rhs)) = s.split_once('-') {
        if !lhs.is_empty()
            && !rhs.is_empty()
            && lhs.len() <= 8
            && rhs.len() <= 8
            && lhs.bytes().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
            && rhs.bytes().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit())
            && lhs.bytes().any(|c| c.is_ascii_uppercase())
            && !matches!(lhs, "IL" | "IFN" | "TNF" | "TGF" | "PD" | "COVID" | "SARS" | "RNA" | "DNA" | "RT")
            && (lhs.bytes().any(|c| c.is_ascii_digit()) || rhs.bytes().any(|c| c.is_ascii_digit()))
        {
            return true;
        }
    }
    false
}

fn is_non_gene_acronym(s: &str) -> bool {
    if MIXED_CASE_NON_GENE_ACRONYMS.contains(&s) {
        return true;
    }
    // Do NOT block lowercase `cas9` (bacterial gene) via case-insensitive match.
    if s == "cas9" {
        return false;
    }
    NON_GENE_ACRONYMS.contains(&s)
}

fn is_gene_stem_candidate(stem: &str, effective_species: SpeciesMode) -> bool {
    is_known_mouse_gene(stem)
        || is_known_human_gene(stem)
        || is_extended_hgnc_symbol(stem)
        || is_bacterial_gene_stem(stem, effective_species, SymbolContext::Gene)
        || is_generic_mgi_symbol(stem)
}

fn is_allele_suffix(rest: &str) -> bool {
    if is_genotype_only_suffix(rest) {
        return true;
    }
    rest.contains('/')
        || rest.starts_with("LSL-")
        || matches!(rest, "fl" | "flox" | "CreERT2" | "Cre" | "GFP" | "YFP" | "tdTomato" | "Min")
}

fn is_genotype_only_suffix(rest: &str) -> bool {
    matches!(
        rest,
        "-/-" | "+/-" | "-/+" | "+/+" | "\u{2212}/\u{2212}" | "+/\u{2212}" | "\u{2212}/+" | "fl/fl" | "flox/flox"
    )
}

fn format_allele_superscript(allele: &str) -> String {
    // Replace '-' with true Unicode minus in genotype alleles like `-/-` and `+/-`,
    // while keeping structural hyphens inside allele names like `LSL-G12D/+`.
    if is_genotype_only_suffix(allele) {
        return allele.replace('-', &UNICODE_MINUS.to_string());
    }
    // Replace trailing or slash-adjacent '-' signs used as null alleles (e.g. `fl/-` -> `fl/−`).
    let mut out = String::with_capacity(allele.len());
    let chars: Vec<char> = allele.chars().collect();
    for (i, &c) in chars.iter().enumerate() {
        if c == '-' {
            let prev = i.checked_sub(1).and_then(|j| chars.get(j).copied());
            let next = chars.get(i + 1).copied();
            let null_allele = matches!(prev, None | Some('/')) && matches!(next, None | Some('/'));
            out.push(if null_allele { UNICODE_MINUS } else { '-' });
        } else {
            out.push(c);
        }
    }
    out
}

fn is_known_human_gene(s: &str) -> bool {
    KNOWN_HUMAN_GENES.contains(&s)
}

fn is_known_mouse_gene(s: &str) -> bool {
    KNOWN_MOUSE_GENES.contains(&s)
}

fn is_always_upright_protein(s: &str) -> bool {
    // Cytokines / interleukins (`IL-6`, `IL-1β`, `TNF-α`, `IFN-γ`) and lowercase `p53` protein.
    s.starts_with("IL-")
        || s.starts_with("IFN-")
        || s.starts_with("TNF-")
        || s.starts_with("TGF-")
        || matches!(s, "p53" | "p21" | "p16" | "p65" | "p38" | "pRB")
}

fn is_generic_hgnc_symbol(s: &str) -> bool {
    // 2..=10 ASCII uppercase letters/digits starting with uppercase letter, excluding protein
    // variants, clinical/assay acronyms, units, and context cues.
    if is_protein_variant(s) || is_non_gene_acronym(s) {
        return false;
    }
    let b = s.as_bytes();
    if !(2..=10).contains(&b.len()) || !b[0].is_ascii_uppercase() {
        return false;
    }
    if !b.iter().all(|c| c.is_ascii_uppercase() || c.is_ascii_digit()) {
        return false;
    }
    if SI_UNITS.contains(&s) || is_gene_context_cue(s) || is_protein_context_cue(s) {
        return false;
    }
    // Require at least 2 letters and either >=3 chars or a digit.
    let letters = b.iter().filter(|c| c.is_ascii_uppercase()).count();
    let digits = b.iter().filter(|c| c.is_ascii_digit()).count();
    letters >= 2 && (b.len() >= 3 || digits >= 1)
}

fn is_generic_mgi_symbol(s: &str) -> bool {
    // TitleCase mouse gene stem: 1 uppercase + >=2 lowercase + optional digits (e.g. `Trp53`, `Sox9`).
    let b = s.as_bytes();
    if !(3..=10).contains(&b.len()) || !b[0].is_ascii_uppercase() || !b[1].is_ascii_lowercase() {
        return false;
    }
    let has_digit = b.iter().any(u8::is_ascii_digit);
    b[1..]
        .iter()
        .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit())
        && (has_digit || KNOWN_MOUSE_GENES.contains(&s))
}

fn is_gene_context_cue(word: &str) -> bool {
    let w = word.to_ascii_lowercase();
    matches!(
        w.as_str(),
        "gene"
            | "genes"
            | "mrna"
            | "transcript"
            | "transcripts"
            | "locus"
            | "loci"
            | "allele"
            | "alleles"
            | "promoter"
            | "enhancer"
            | "exon"
            | "intron"
            | "knockout"
            | "knockdown"
            | "knock-in"
            | "knockin"
            | "ko"
            | "kd"
            | "crispr"
            | "crispri"
            | "crispra"
            | "sgrna"
            | "sirna"
            | "shrna"
            | "cdna"
            | "expression"
            | "transcription"
            | "mutation"
            | "mutations"
            | "mutant"
            | "deletion"
            | "amplification"
            | "silencing"
            | "rt-qpcr"
            | "qpcr"
            | "rna-seq"
            | "scrna-seq"
            | "genotype"
    )
}

fn is_protein_context_cue(word: &str) -> bool {
    let w = word.to_ascii_lowercase();
    matches!(
        w.as_str(),
        "protein"
            | "proteins"
            | "western"
            | "blot"
            | "immunoblot"
            | "antibody"
            | "antibodies"
            | "phosphorylation"
            | "phosphorylated"
            | "phospho"
            | "chip"
            | "chip-seq"
            | "complex"
            | "kinase"
            | "enzyme"
            | "receptor"
            | "ligand"
            | "cytokine"
            | "elisa"
            | "ihc"
            | "if"
            | "immunofluorescence"
            | "staining"
            | "stain"
            | "facs"
            | "peptide"
            | "subunit"
            | "dimer"
            | "tetramer"
            | "monomer"
            | "purified"
            | "recombinant"
            | "cleaved"
            | "total"
    )
}

const BUILTIN_LATIN_PHRASES: &[&str] = &[
    "Escherichia coli",
    "E. coli",
    "Mus musculus",
    "M. musculus",
    "Homo sapiens",
    "H. sapiens",
    "Drosophila melanogaster",
    "D. melanogaster",
    "Saccharomyces cerevisiae",
    "S. cerevisiae",
    "Caenorhabditis elegans",
    "C. elegans",
    "Danio rerio",
    "D. rerio",
    "Arabidopsis thaliana",
    "A. thaliana",
    "Rattus norvegicus",
    "R. norvegicus",
    "Bacillus subtilis",
    "B. subtilis",
    "Staphylococcus aureus",
    "S. aureus",
    "Pseudomonas aeruginosa",
    "P. aeruginosa",
    "Mycobacterium tuberculosis",
    "M. tuberculosis",
    "Xenopus laevis",
    "X. laevis",
    "Plasmodium falciparum",
    "P. falciparum",
    "Candida albicans",
    "C. albicans",
    "Salmonella enterica",
    "S. enterica",
    "in vivo",
    "in vitro",
    "ex vivo",
    "in situ",
    "in silico",
    "in utero",
    "de novo",
    "ad libitum",
    "a priori",
    "a posteriori",
    "sensu stricto",
];

const KNOWN_HUMAN_GENES: &[&str] = &[
    "TP53", "BRCA1", "BRCA2", "SOX9", "SOX2", "CDKN2A", "CDKN1A", "EGFR", "KRAS", "NRAS", "HRAS",
    "BRAF", "MYC", "MYCN", "PTEN", "PIK3CA", "RB1", "APC", "VEGFA", "HIF1A", "STAT3", "FOXP3",
    "GATA3", "ACTB", "GAPDH", "MKI67", "CASP3", "BCL2", "BAX", "MDM2", "ATM", "ATR", "CHEK2",
    "ERBB2", "HER2", "ALK", "MET", "RET", "ROS1", "IDH1", "IDH2", "TERT", "ESR1", "CD274",
    "PDCD1", "CTLA4", "LAG3", "TIGIT", "CTNNB1", "SMAD4", "NOTCH1", "JAK2", "AKT1", "MAPK1",
    "MAPK3", "NFKB1", "RELA", "IFNG", "IL6", "IL2", "IL1B", "CCL2", "CXCL10", "LGR5", "POU5F1",
    "NANOG", "KLF4", "TET2", "DNMT3A", "ASXL1", "NPM1", "FLT3", "RUNX1",
];

const KNOWN_MOUSE_GENES: &[&str] = &[
    "Trp53", "Kras", "Nras", "Hras", "Brca1", "Brca2", "Sox9", "Sox2", "Cdkn2a", "Cdkn1a", "Pten",
    "Apc", "Myc", "Braf", "Egfr", "Rosa26", "Vegfa", "Hif1a", "Stat3", "Foxp3", "Gata3", "Actb",
    "Gapdh", "Mki67", "Casp3", "Bcl2", "Bax", "Mdm2", "Ctnnb1", "Smad4", "Lgr5", "Olfm4", "Il6",
    "Tnf", "Ifng", "Notch1", "Jak2", "Mtor", "Akt1", "Pou5f1", "Nanog", "Klf4", "Tet2", "Dnmt3a",
    "Rb1", "Pik3ca", "Cd274", "Pdcd1", "Ctla4", "Cre", "Myh9",
];

const KNOWN_BACTERIAL_GENES: &[&str] = &[
    "recA", "recB", "recC", "recD", "lacZ", "lacI", "lacY", "lacA", "dnaA", "dnaB", "dnaE",
    "dnaG", "dnaJ", "dnaK", "gyrA", "gyrB", "rpoA", "rpoB", "rpoC", "rpoD", "rpoH", "rpoS",
    "ampR", "kanR", "tetR", "tetA", "araB", "araC", "trpA", "trpE", "galK", "hisD", "hisG",
    "ompA", "ompC", "ompF", "ompR", "ftsA", "ftsI", "ftsZ", "uvrA", "uvrB", "uvrC", "lexA",
    "cheY", "fliC", "groEL", "groES", "secY", "malE", "phoA", "mutS", "polA", "ligA", "tolC",
    "acrA", "acrB", "cas9",
];

const NON_BACTERIAL_CAMEL_TOKENS: &[&str] = &[
    "adjP", "logP", "rawP", "figA", "figB", "figC", "figD", "colA", "colB", "rowA", "rowB",
    "preB", "proB", "subA", "subB", "setA", "setB", "armA", "armB", "boxA", "boxB", "dayA",
    "grpA", "tagA", "runA", "expA",
];

const KNOWN_ZEBRAFISH_GENES: &[&str] = &[
    "tp53", "sox9a", "sox9b", "gata1a", "gata1b", "shha", "shhb", "kdrl", "fli1a", "myod1",
    "pax2a", "tbxta", "ntl", "fgf8a", "bmp2b", "bmp4", "vegfaa", "notch1a", "rag1", "rag2",
    "myl7", "cmlc2", "runx1", "cmyb", "ptena", "ptenb", "kras", "braf", "myca", "her4",
];

const KNOWN_DROSOPHILA_GENES: &[&str] = &[
    "dpp", "wg", "ey", "en", "hh", "ubx", "Ubx", "abd-A", "Abd-B", "Notch", "Delta", "Toll",
    "white", "eyeless", "wingless", "decapentaplegic", "hedgehog", "engrailed", "armadillo",
    "smoothened", "patched", "cactus", "dorsal", "twist", "snail", "eve", "ftz", "kr", "hb",
    "bcd", "nos", "osk", "hid", "rpr", "grim", "diap1", "yki", "wts", "hpo", "sav", "bantam",
    "elav", "repo", "pros", "ase", "dpn",
];

const KNOWN_WORMBASE_PREFIXES: &[&str] = &[
    "unc", "daf", "let", "lin", "ced", "egl", "glp", "pie", "par", "skn", "pha", "hlh", "mec",
    "eat", "age", "rol", "dpy", "lon", "sma", "bli", "sqt", "mig", "vab", "mab", "him", "fog",
    "fem", "tra", "her", "xol", "sdc", "mex", "oma", "gld", "fbf", "nos", "pgl", "ama", "nhr",
    "elt", "end", "med", "tbx", "ceh", "snb", "snt", "rab", "cat", "tph", "ser", "dop", "dat",
    "acr", "lev", "gar", "avr", "glr", "nmr", "osm", "che", "odr", "tax", "dyf", "ins", "akt",
    "sgk", "pdk", "mpk", "mek", "sek", "pmk", "jnk", "tir", "tol", "dbl",
];

const KNOWN_YEAST_GENES: &[&str] = &[
    "RAD51", "RAD52", "URA3", "LEU2", "HIS3", "TRP1", "CDC28", "GAL1", "GAL4", "ACT1", "TUB1",
    "SNF2", "HOG1", "TOR1", "TOR2", "GCN4", "YFG1", "ADE2", "LYS2", "MET15", "CAN1", "CYC1",
];

const RESTRICTION_ENZYMES: &[(&str, &str)] = &[
    ("Eco", "RI"),
    ("Eco", "RV"),
    ("Bam", "HI"),
    ("Hin", "dIII"),
    ("Xho", "I"),
    ("Not", "I"),
    ("Sal", "I"),
    ("Pst", "I"),
    ("Sma", "I"),
    ("Kpn", "I"),
    ("Sac", "I"),
    ("Xba", "I"),
    ("Spe", "I"),
    ("Nde", "I"),
    ("Bgl", "II"),
];

const SI_UNITS: &[&str] = &[
    // Length
    "km", "m", "cm", "mm", "µm", "μm", "um", "nm", "pm", "Å",
    // Mass
    "kg", "g", "mg", "µg", "μg", "ug", "ng", "pg", "fg", "Da", "kDa", "MDa",
    // Concentration / amount
    "M", "mM", "µM", "μM", "uM", "nM", "pM", "fM", "mol", "mmol", "µmol", "μmol", "umol", "nmol",
    "pmol",
    // Volume
    "L", "mL", "µL", "μL", "uL", "ul", "nL", "pL", "fL",
    // Time
    "s", "ms", "µs", "μs", "us", "ns", "ps", "min", "h", "hr", "d",
    // Energy / temperature / pressure
    "kcal", "cal", "J", "kJ", "eV", "keV", "MeV", "K", "°C", "Pa", "kPa", "MPa", "GPa", "bar",
    "mbar", "mmHg",
    // Electrical / frequency / power
    "Hz", "kHz", "MHz", "GHz", "V", "mV", "µV", "μV", "uV", "A", "mA", "µA", "μA", "uA", "nA",
    "pA", "W", "mW", "µW", "μW", "uW", "Ω", "kΩ", "MΩ",
    // Molecular / bio units
    "bp", "kb", "Mb", "Gb", "nt", "aa", "rpm", "cfu", "CFU", "PFU", "OD", "AU", "RFU", "MFI",
    "Gy", "Sv",
];

const MIXED_CASE_NON_GENE_ACRONYMS: &[&str] = &[
    "DEGs", "PBMCs", "ChIP", "tSNE", "EGFP", "mCherry", "Cas9", "Cas12a", "Cas13", "sgRNA",
    "shRNA", "siRNA", "mRNA", "miRNA", "lncRNA", "rRNA", "tRNA", "cDNA", "gDNA", "ssDNA",
    "dsDNA", "IgG", "IgM", "IgA", "IgE", "cGAS", "mTOR", "mTORC1", "mTORC2",
];

const NON_GENE_ACRONYMS: &[&str] = &[
    // Clinical oncology, disease, tissue & cohort acronyms
    "PDAC", "GBM", "AML", "ALL", "CLL", "CML", "HCC", "NSCLC", "SCLC", "CRC", "TNBC", "FFPE",
    "DEG", "DEGS", "ICU", "OS", "PFS", "DFS", "ORR", "DCR", "CR", "PR", "SD", "PD", "BMI", "ECG",
    // Assays, methods, buffers, dyes, reporters & CRISPR reagents
    "DNA", "RNA", "PCR", "QPCR", "RTQPCR", "PBS", "TBS", "BSA", "GFP", "RFP", "YFP", "CFP", "BFP",
    "EGFP", "MCHERRY", "DAPI", "ATP", "ADP", "AMP", "GTP", "GDP", "NAD", "FAD", "DMSO", "EDTA",
    "SDS", "PAGE", "ELISA", "FACS", "MACS", "CYTOF", "IHC", "SEM", "TEM", "AFM", "MRI", "PET",
    "SPECT", "CT", "FDA", "NIH", "NSF", "CDC", "WHO", "USA", "WT", "KO", "KD", "KI", "KM", "OE",
    "CTRL", "PFA", "FBS", "DMEM", "RPMI", "HEPES", "TRIS", "HCL", "NACL", "LNP", "AAV", "HIV",
    "CRISPR", "CAS9", "CAS12A", "CAS13", "HDR", "NHEJ", "QC", "FC", "LFC",
    // Genomics, single-cell, stats & cell lines
    "GWAS", "QTL", "EQTL", "PQTL", "SNP", "SNPS", "CNV", "CNVS", "UMI", "UMIS", "TPM", "FPKM",
    "RPKM", "CPM", "PBMC", "PBMCS", "HEK", "HEK293", "HEK293T", "CHO", "IPSC", "IPSCS", "ESC",
    "ESCS", "MSC", "HSC", "NPC", "CAR", "TCR", "BCR", "MHC", "HLA", "IGG", "IGM", "IGA", "IGE",
    "NK", "DC", "TME", "ECM", "ROS", "UPR", "EMT", "MET", "ANOVA", "FDR", "AUC", "ROC", "PCA",
    "UMAP", "TSNE", "GO", "KEGG", "GSEA", "ATAC", "SCATAC", "SCRNA", "SNRNA", "CHIP", "WGS",
    "WES", "WGBS", "RRBS", "MRNA", "MIRNA", "LNCRNA", "TRNA", "RRNA", "CDNA", "GDNA", "SSDNA",
    "DSDNA", "SIRNA", "SHRNA", "SGRNA", "GRNA", "RNAI", "ORF", "UTR", "TSS", "TES", "TAD", "LAD",
    "FIG", "FIGS", "PANEL", "TABLE", "SUPP", "DATA",
    // Pathway / signaling / complex / family acronyms
    "IL", "IFN", "TNF", "TGF", "VEGF", "PDGF", "EGF", "FGF", "NGF", "BDNF", "NF", "MAPK", "ERK",
    "AKT", "PI3K", "JAK", "STAT", "WNT", "SHH", "BMP", "TLR", "NLR", "RIG", "STING", "CGAS",
    "AMPK", "MTOR", "MTORC1", "MTORC2", "PINK1", "PARP", "HDAC", "DNMT", "TET", "PRC2", "SWI",
    "SNF",
];

#[cfg(test)]
mod tests {
    use super::*;

    fn lexer(species: SpeciesMode, ctx: SymbolContext) -> BioTypesetLexer {
        BioTypesetLexer::new(species).with_context(ctx)
    }

    fn has_run(runs: &[Run], text: &str, italic: bool, baseline: Baseline) -> bool {
        runs.iter()
            .any(|r| r.text == text && r.italic == italic && r.baseline == baseline)
    }

    /// 32-case golden HGNC / MGI / Bacterial / Latin / IUPAC / SI / minus-sign verification suite.
    #[test]
    fn golden_scientific_nomenclature_suite() {
        // 1-4: Human HGNC genes italicized in gene context
        for gene in ["TP53", "BRCA1", "SOX9", "CDKN2A"] {
            let runs = lexer(SpeciesMode::HumanHgnc, SymbolContext::Gene).typeset(gene);
            assert!(
                has_run(&runs, gene, true, Baseline::Normal),
                "HGNC gene {gene} must be italic: {runs:?}"
            );
        }

        // 5-6: Auto-inferred gene context via `mRNA` / `knockout`
        let r5 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("TP53 mRNA");
        assert!(has_run(&r5, "TP53", true, Baseline::Normal), "{r5:?}");
        assert!(has_run(&r5, " mRNA", false, Baseline::Normal), "{r5:?}");

        let r6 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("BRCA1 knockout");
        assert!(has_run(&r6, "BRCA1", true, Baseline::Normal), "{r6:?}");

        // 7-9: Proteins remain upright (`TP53`, `SOX9`, `IL-6`)
        for prot in ["TP53", "SOX9", "IL-6"] {
            let runs = lexer(SpeciesMode::Auto, SymbolContext::Protein).typeset(prot);
            assert!(
                has_run(&runs, prot, false, Baseline::Normal),
                "protein {prot} must stay upright: {runs:?}"
            );
        }
        // Even without explicit context, bare protein symbols stay upright.
        let r_prot_auto = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("SOX9 protein and IL-6");
        assert!(r_prot_auto.iter().all(|r| !r.italic), "{r_prot_auto:?}");

        // 10-12: Mouse MGI genes and canonical allele syntax
        let r10 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("Trp53fl/fl");
        assert!(has_run(&r10, "Trp53", true, Baseline::Normal), "{r10:?}");
        assert!(has_run(&r10, "fl/fl", false, Baseline::Super), "{r10:?}");

        let r11 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("KrasLSL-G12D/+");
        assert!(has_run(&r11, "Kras", true, Baseline::Normal), "{r11:?}");
        assert!(has_run(&r11, "LSL-G12D/+", false, Baseline::Super), "{r11:?}");

        let r12 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("CreERT2");
        assert!(has_run(&r12, "CreERT2", true, Baseline::Normal), "{r12:?}");

        // 13: Mouse null allele converts '-' to true Unicode minus
        let r13 = lexer(SpeciesMode::MouseMgi, SymbolContext::Auto).typeset("Trp53-/-");
        assert!(has_run(&r13, "Trp53", true, Baseline::Normal), "{r13:?}");
        assert!(has_run(&r13, "\u{2212}/\u{2212}", false, Baseline::Super), "{r13:?}");

        // 14-15: Bacterial loci & post-2003 upright restriction enzymes (Roberts et al., NAR 2003)
        let r14 = lexer(SpeciesMode::Bacterial, SymbolContext::Auto).typeset("lacZ+");
        assert!(has_run(&r14, "lacZ", true, Baseline::Normal), "{r14:?}");
        assert!(has_run(&r14, "+", false, Baseline::Super), "{r14:?}");

        let r15 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("EcoRI and HindIII");
        assert!(r15.iter().all(|r| !r.italic), "restriction enzymes must stay upright: {r15:?}");

        // 16-22: Latin binomials & phrases
        for latin in [
            "Escherichia coli",
            "E. coli",
            "Mus musculus",
            "Drosophila melanogaster",
            "S. cerevisiae",
            "in vivo",
            "in vitro",
            "de novo",
        ] {
            let runs = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset(latin);
            assert!(
                has_run(&runs, latin, true, Baseline::Normal),
                "Latin '{latin}' must be italic: {runs:?}"
            );
        }

        // 23-24: cis- and trans- prefixes
        let r_cis = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("cis-regulatory");
        assert!(has_run(&r_cis, "cis", true, Baseline::Normal), "{r_cis:?}");
        assert!(has_run(&r_cis, "-regulatory", false, Baseline::Normal), "{r_cis:?}");

        let r_trans = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("trans-acting");
        assert!(has_run(&r_trans, "trans", true, Baseline::Normal), "{r_trans:?}");
        assert!(has_run(&r_trans, "-acting", false, Baseline::Normal), "{r_trans:?}");

        // 25-31: Chemical ions and stoichiometry (structured runs + Unicode preview)
        let chem_cases = [
            ("Ca2+", "Ca²⁺"),
            ("Mg2+", "Mg²⁺"),
            ("H+", "H⁺"),
            ("CO2", "CO₂"),
            ("O2", "O₂"),
            ("H2O", "H₂O"),
            ("PO4^3-", "PO₄³⁻"),
        ];
        for (raw, expected_unicode) in chem_cases {
            let runs = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset(raw);
            assert_eq!(
                runs_to_unicode_string(&runs),
                expected_unicode,
                "chemical {raw}: {runs:?}"
            );
        }

        // 32-38: Biophysical and statistical symbols
        let r_ic50 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("IC50");
        assert!(has_run(&r_ic50, "IC", false, Baseline::Normal));
        assert!(has_run(&r_ic50, "50", false, Baseline::Sub));

        let r_ec50 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("EC50");
        assert!(has_run(&r_ec50, "EC", false, Baseline::Normal));
        assert!(has_run(&r_ec50, "50", false, Baseline::Sub));

        for (raw, sub) in [("Kd", "d"), ("Ki", "i"), ("Km", "m")] {
            let runs = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset(raw);
            assert!(has_run(&runs, "K", true, Baseline::Normal), "{raw}: {runs:?}");
            assert!(has_run(&runs, sub, false, Baseline::Sub), "{raw}: {runs:?}");
        }

        let r_p = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("p < 0.001");
        assert!(has_run(&r_p, "p", true, Baseline::Normal), "{r_p:?}");
        assert!(has_run(&r_p, " < 0.001", false, Baseline::Normal), "{r_p:?}");

        let r_cap_p = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("P < 0.001");
        assert!(has_run(&r_cap_p, "P", true, Baseline::Normal), "{r_cap_p:?}");
        assert!(has_run(&r_cap_p, " < 0.001", false, Baseline::Normal), "{r_cap_p:?}");

        let r_n = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("n = 12");
        assert!(has_run(&r_n, "n", true, Baseline::Normal), "{r_n:?}");
        assert!(has_run(&r_n, " = 12", false, Baseline::Normal), "{r_n:?}");

        let r_r2 = lexer(SpeciesMode::Auto, SymbolContext::Auto).typeset("R^2");
        assert!(has_run(&r_r2, "R", true, Baseline::Normal), "{r_r2:?}");
        assert!(has_run(&r_r2, "2", false, Baseline::Super), "{r_r2:?}");
        assert_eq!(runs_to_unicode_string(&r_r2), "R²");
    }

    #[test]
    fn minus_sign_and_thin_space_si_units() {
        let l = BioTypesetLexer::default();

        let r_neg = l.typeset("-10");
        assert_eq!(runs_to_unicode_string(&r_neg), "\u{2212}10");

        let r_dg = l.typeset("-12.1 kcal/mol");
        assert_eq!(
            runs_to_unicode_string(&r_dg),
            "\u{2212}12.1\u{2009}kcal/mol"
        );

        let r_um1 = l.typeset("50 um");
        assert_eq!(runs_to_unicode_string(&r_um1), "50\u{2009}\u{00B5}m");

        let r_um2 = l.typeset("50 µm");
        assert_eq!(runs_to_unicode_string(&r_um2), "50\u{2009}\u{00B5}m");

        let r_mm = l.typeset("10 mM");
        assert_eq!(runs_to_unicode_string(&r_mm), "10\u{2009}mM");

        let r_nm = l.typeset("1.4 nM");
        assert_eq!(runs_to_unicode_string(&r_nm), "1.4\u{2009}nM");

        // Attached unit without space also gains thin space.
        let r_attached = l.typeset("50um");
        assert_eq!(runs_to_unicode_string(&r_attached), "50\u{2009}\u{00B5}m");

        // Scientific notation uses thin spaces, true times, and Unicode minus exponent.
        let r_sci = l.typeset("1.8e-9 M");
        assert_eq!(
            runs_to_unicode_string(&r_sci),
            "1.8\u{2009}\u{00D7}\u{2009}10⁻⁹\u{2009}M"
        );

        // Hyphenated tokens like IL-6 must NOT turn into Unicode minus.
        let r_il6 = l.typeset("IL-6");
        assert_eq!(runs_to_unicode_string(&r_il6), "IL-6");
    }

    #[test]
    fn mixed_sentence_gene_vs_protein_disambiguation() {
        let l = BioTypesetLexer::default();
        let runs = l.typeset("TP53 protein vs TP53 mRNA (in vivo, n = 6, p < 0.001)");
        let tp53_runs: Vec<&Run> = runs
            .iter()
            .filter(|r| r.text.contains("TP53"))
            .collect();
        // First TP53 (next to "protein") is upright; second TP53 (next to "mRNA") is italic.
        assert!(
            tp53_runs.iter().any(|r| !r.italic),
            "protein TP53 must be upright: {runs:?}"
        );
        assert!(
            tp53_runs.iter().any(|r| r.italic && r.text == "TP53"),
            "mRNA TP53 must be italic: {runs:?}"
        );
        assert!(has_run(&runs, "in vivo", true, Baseline::Normal));
        assert!(has_run(&runs, "n", true, Baseline::Normal));
        assert!(has_run(&runs, "p", true, Baseline::Normal));
    }

    #[test]
    fn nomenclature_toml_overrides_parse_and_apply() {
        let toml = r#"
# Project nomenclature overrides
[nomenclature]
default_species = "human_hgnc"
italic_genes = ["MYGENE1", "ZNF999"]
upright_proteins = ["SOX9", "CUSTOM-AB"]
latin_phrases = ["Danio rerio", "ex situ"]

[replacements]
"uM" = "µM"
"#;
        let cfg = NomenclatureOverrides::from_toml_str(toml).expect("valid nomenclature.toml");
        assert_eq!(cfg.default_species, Some(SpeciesMode::HumanHgnc));
        assert_eq!(cfg.italic_genes, vec!["MYGENE1", "ZNF999"]);
        assert_eq!(cfg.upright_proteins, vec!["SOX9", "CUSTOM-AB"]);
        assert_eq!(cfg.latin_phrases, vec!["Danio rerio", "ex situ"]);

        let l = BioTypesetLexer::default().with_overrides(&cfg);
        let r_custom = l.typeset("MYGENE1");
        assert!(has_run(&r_custom, "MYGENE1", true, Baseline::Normal));
        let r_latin = l.typeset("ex situ");
        assert!(has_run(&r_latin, "ex situ", true, Baseline::Normal));
        let r_forced_upright = l.with_context(SymbolContext::Gene).typeset("SOX9");
        assert!(has_run(&r_forced_upright, "SOX9", false, Baseline::Normal));
    }

    #[test]
    fn sub_sup_metrics_and_optical_badge_alignment() {
        let sub = sub_sup_metrics(Baseline::Sub, 8.0);
        assert!((sub.scale - 0.74).abs() < 1e-12);
        assert!((sub.font_size_pt - 8.0 * 0.74).abs() < 1e-12);
        assert!((sub.weight_compensation_em - 0.03).abs() < 1e-12);
        assert!((sub.baseline_shift_em - 0.18).abs() < 1e-12);
        assert!(sub.baseline_shift_mm > 0.0);

        let sup = sub_sup_metrics(Baseline::Super, 8.0);
        assert!((sup.scale - 0.74).abs() < 1e-12);
        assert!((sup.weight_compensation_em - 0.03).abs() < 1e-12);
        assert!((sup.baseline_shift_em - (-0.31)).abs() < 1e-12);
        assert!(sup.baseline_shift_mm < 0.0);

        // Round overhang glyphs receive exact -0.035 em horizontal offset; straight glyphs receive 0.
        for g in ['c', 'e', 'o', 'a', 'C', 'G', 'O', 'Q'] {
            let expected = -0.035 * 8.0 * MM_PER_PT;
            let got = optical_badge_offset_mm(g, 8.0);
            assert!((got - expected).abs() < 1e-12, "glyph {g}: {got} vs {expected}");
        }
        for g in ['b', 'd', 'f', 'h', 'B', 'D', 'E', 'H', 'I', 'L'] {
            assert_eq!(optical_badge_offset_mm(g, 8.0), 0.0);
        }

        // Cross-panel 1 pt baseline snap + row clustering.
        let badges = vec![
            PanelBadgeInput {
                id: "p_a".into(),
                glyph: 'a',
                x_mm: 5.0,
                y_mm: 10.12,
                font_size_pt: 8.0,
            },
            PanelBadgeInput {
                id: "p_b".into(),
                glyph: 'b',
                x_mm: 95.0,
                y_mm: 10.30,
                font_size_pt: 8.0,
            },
            PanelBadgeInput {
                id: "p_c".into(),
                glyph: 'c',
                x_mm: 5.0,
                y_mm: 60.05,
                font_size_pt: 8.0,
            },
        ];
        let aligned = align_panel_badges(&badges, 1.0);
        assert_eq!(aligned[0].row_index, 0);
        assert_eq!(aligned[1].row_index, 0);
        assert_eq!(aligned[2].row_index, 1);
        // Row 0 badges share exact snapped 1-pt baseline.
        assert!((aligned[0].aligned_y_mm - aligned[1].aligned_y_mm).abs() < 1e-12);
        // Snapped y is an integer multiple of 1 pt (MM_PER_PT).
        let pt_mult = aligned[0].aligned_y_mm / MM_PER_PT;
        assert!((pt_mult - pt_mult.round()).abs() < 1e-9);
        // 'a' and 'c' have -0.035 em overhang; 'b' has 0.
        assert!((aligned[0].dx_mm - (-0.035 * 8.0 * MM_PER_PT)).abs() < 1e-12);
        assert_eq!(aligned[1].dx_mm, 0.0);
        assert!((aligned[2].dx_mm - (-0.035 * 8.0 * MM_PER_PT)).abs() < 1e-12);
    }

    #[test]
    fn caret_alleles_punctuation_wrappers_and_toml_errors() {
        let l = BioTypesetLexer::default();
        assert!(l.typeset("").is_empty());

        let r_caret1 = l.typeset("Trp53^fl/fl; Kras^LSL-G12D/+");
        assert!(has_run(&r_caret1, "Trp53", true, Baseline::Normal), "{r_caret1:?}");
        assert!(has_run(&r_caret1, "fl/fl", false, Baseline::Super), "{r_caret1:?}");
        assert!(has_run(&r_caret1, "Kras", true, Baseline::Normal), "{r_caret1:?}");
        assert!(has_run(&r_caret1, "LSL-G12D/+", false, Baseline::Super), "{r_caret1:?}");

        let r_wrap = l.typeset("([Ca2+], IC50 = 1.4 nM, p < 0.001)");
        assert_eq!(
            runs_to_unicode_string(&r_wrap),
            "([Ca²⁺], IC₅₀ = 1.4\u{2009}nM, p < 0.001)"
        );

        let err = NomenclatureOverrides::from_toml_str("default_species = \"martian\"")
            .expect_err("unknown species must error");
        assert!(matches!(err, NomenclatureParseError::UnknownSpecies { .. }));
    }

    #[test]
    fn utf8_inputs_and_single_quote_toml_key_never_panic() {
        let l = BioTypesetLexer::default();
        for s in [
            "10–20 mM",
            "NF-κB",
            "IL-17α",
            "β-catenin",
            "α-SMA",
            "c—d",
            "10–20 µM",
        ] {
            let runs = l.typeset(s);
            assert!(!runs.is_empty(), "non-empty output for {s}");
        }
        // Single-character quote keys in nomenclature.toml must never panic on slicing.
        let _ = NomenclatureOverrides::from_toml_str("\"= \"foo\"");
        let _ = NomenclatureOverrides::from_toml_str("' = \"foo\"");
        assert_eq!(unquote_toml_key("\""), "\"");
        assert_eq!(unquote_toml_key("'"), "'");
    }

    #[test]
    fn regression_false_positives_and_precision_rules() {
        let l = BioTypesetLexer::default();

        // 1. All-caps KD/KI/KM require comparator; knockdown/knock-in act as gene cues; mixed-case Kd/Ki/Km stay biophysical.
        let r_kd_gene = l.typeset("TP53 KD");
        assert!(has_run(&r_kd_gene, "TP53", true, Baseline::Normal), "{r_kd_gene:?}");
        assert!(has_run(&r_kd_gene, " KD", false, Baseline::Normal), "{r_kd_gene:?}");
        let r_ki_gene = l.typeset("BRCA1 knock-in");
        assert!(has_run(&r_ki_gene, "BRCA1", true, Baseline::Normal), "{r_ki_gene:?}");
        let r_kd_eq = l.typeset("KD = 1.4 nM");
        assert!(has_run(&r_kd_eq, "K", true, Baseline::Normal), "{r_kd_eq:?}");
        assert!(has_run(&r_kd_eq, "D", false, Baseline::Sub), "{r_kd_eq:?}");
        let r_kd_mixed = l.typeset("Kd");
        assert!(has_run(&r_kd_mixed, "K", true, Baseline::Normal), "{r_kd_mixed:?}");
        assert!(has_run(&r_kd_mixed, "d", false, Baseline::Sub), "{r_kd_mixed:?}");

        // 2. Potency subscripts restricted to canonical quantiles (LC3 stays LC3; IC50/EC90 subscripted).
        let r_lc3 = l.typeset("LC3 autophagy");
        assert_eq!(runs_to_unicode_string(&r_lc3), "LC3 autophagy");
        assert!(r_lc3.iter().all(|r| r.baseline == Baseline::Normal));
        let r_ec90 = l.typeset("EC90");
        assert_eq!(runs_to_unicode_string(&r_ec90), "EC₉₀");

        // 3. Expanded NON_GENE_ACRONYMS, cue exclusion, and ALL-CAPS headers stay upright.
        for phrase in [
            "CRISPR knockout",
            "CAS9 knockout",
            "PBMC expression",
            "GWAS locus",
            "UMI transcript",
            "HEK293T transfection",
            "DIFFERENTIAL GENE EXPRESSION",
            "CELL TYPE EXPRESSION PROFILE",
        ] {
            let runs = l.typeset(phrase);
            assert!(
                runs.iter().all(|r| !r.italic),
                "phrase '{phrase}' must not italicize non-genes/headers: {runs:?}"
            );
        }

        // 4. Do NOT split single-letter units after Fig./Figure/Figs./Panel or before count nouns.
        for intact in [
            "Fig. 1d",
            "Figure 1g",
            "Figs. 1h",
            "Panel 1A",
            "50K cells",
            "10M reads",
            "25K nuclei",
        ] {
            let runs = l.typeset(intact);
            assert_eq!(
                runs_to_unicode_string(&runs),
                intact,
                "must not insert thin space into '{intact}': {runs:?}"
            );
        }

        // 5. Preserve p vs P casing; convert 10-20 uM -> 10–20 µM; bacterial cas9 reachable; et al. upright.
        let r_pval_lo = l.typeset("p-value");
        assert!(has_run(&r_pval_lo, "p", true, Baseline::Normal), "{r_pval_lo:?}");
        let r_pval_hi = l.typeset("P-value");
        assert!(has_run(&r_pval_hi, "P", true, Baseline::Normal), "{r_pval_hi:?}");

        let r_range = l.typeset("10-20 uM");
        assert_eq!(
            runs_to_unicode_string(&r_range),
            "10\u{2013}20\u{2009}\u{00B5}M"
        );
        let r_range_attached = l.typeset("10-20uM");
        assert_eq!(
            runs_to_unicode_string(&r_range_attached),
            "10\u{2013}20\u{2009}\u{00B5}M"
        );

        let r_cas9 = lexer(SpeciesMode::Bacterial, SymbolContext::Auto).typeset("cas9");
        assert!(has_run(&r_cas9, "cas9", true, Baseline::Normal), "{r_cas9:?}");

        let r_etal = l.typeset("Smith et al. (2025)");
        assert!(
            r_etal.iter().all(|r| !r.italic),
            "et al. must stay upright per Nature/Science/Cell house style: {r_etal:?}"
        );
    }
}
