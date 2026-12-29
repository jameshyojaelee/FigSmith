//! ANSI/SLAS microplates (6/12/24/48/96/384) with SigCurve data binding.
//!
//! Geometry: ANSI/SLAS 1-2004 footprint `127.76 x 85.48 mm`; the well grid is
//! centered in the footprint, which reproduces the standard A1 offsets
//! (96-well A1 at `14.38, 11.24 mm`; 384-well A1 at `12.13, 8.99 mm`).
//! Well diameters are representative catalogue values for illustration
//! (not a metrology reference).
//!
//! Data binding accepts SigCurve's `PlateImportResult` / `ParsedPlateRead`
//! JSON (`rowLabels`, `colLabels`, `matrix: (number|null)[][]`,
//! `overflowWells`), mapping wells by label (never by matrix index, since
//! SigCurve emits only the rows/columns present), and simple well CSV/TSV
//! (`Well,Value,Condition`, `A1`/`A01` matching SigCurve's
//! `^([A-P])0*(\d{1,2})$`) or a raw row-by-column matrix CSV.

use std::collections::BTreeMap;

use kurbo::{Point, Vec2};
use serde::{Deserialize, Serialize};

use crate::color::{BioTheme, Colormap, Rgb};
use crate::json_lite::{self, Json};
use crate::svg_emit::{fmt_num, Group, Node, PathData, Style, TextAnchor, TextNode};
use crate::{AnchorPort, BioGeometryError, BioPrimitive, BioPrimitiveKind, BioResult};

/// ANSI/SLAS footprint width (mm).
pub const PLATE_WIDTH_MM: f64 = 127.76;
/// ANSI/SLAS footprint depth (mm).
pub const PLATE_HEIGHT_MM: f64 = 85.48;

/// Standard plate formats.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum PlateFormat {
    W6,
    W12,
    W24,
    W48,
    W96,
    W384,
}

impl PlateFormat {
    pub const ALL: [PlateFormat; 6] = [
        PlateFormat::W6,
        PlateFormat::W12,
        PlateFormat::W24,
        PlateFormat::W48,
        PlateFormat::W96,
        PlateFormat::W384,
    ];

    pub fn rows(self) -> usize {
        match self {
            PlateFormat::W6 => 2,
            PlateFormat::W12 => 3,
            PlateFormat::W24 => 4,
            PlateFormat::W48 => 6,
            PlateFormat::W96 => 8,
            PlateFormat::W384 => 16,
        }
    }
    pub fn cols(self) -> usize {
        match self {
            PlateFormat::W6 => 3,
            PlateFormat::W12 => 4,
            PlateFormat::W24 => 6,
            PlateFormat::W48 => 8,
            PlateFormat::W96 => 12,
            PlateFormat::W384 => 24,
        }
    }
    pub fn well_count(self) -> usize {
        self.rows() * self.cols()
    }
    /// Center-to-center well pitch (mm).
    pub fn pitch_mm(self) -> f64 {
        match self {
            PlateFormat::W6 => 39.12,
            PlateFormat::W12 => 26.01,
            PlateFormat::W24 => 19.30,
            PlateFormat::W48 => 13.08,
            PlateFormat::W96 => 9.00,
            PlateFormat::W384 => 4.50,
        }
    }
    /// Representative well diameter (or square side for 384) in mm.
    pub fn well_size_mm(self) -> f64 {
        match self {
            PlateFormat::W6 => 34.8,
            PlateFormat::W12 => 22.1,
            PlateFormat::W24 => 15.6,
            PlateFormat::W48 => 11.0,
            PlateFormat::W96 => 6.86,
            PlateFormat::W384 => 3.7,
        }
    }
    /// 384-well plates use rounded-square wells.
    pub fn square_wells(self) -> bool {
        self == PlateFormat::W384
    }
    /// A1 center (mm from the top-left footprint corner), grid centered.
    pub fn a1_offset_mm(self) -> (f64, f64) {
        let p = self.pitch_mm();
        (
            (PLATE_WIDTH_MM - (self.cols() - 1) as f64 * p) / 2.0,
            (PLATE_HEIGHT_MM - (self.rows() - 1) as f64 * p) / 2.0,
        )
    }
    /// Well center in mm.
    pub fn well_center_mm(self, row: usize, col: usize) -> (f64, f64) {
        let (x0, y0) = self.a1_offset_mm();
        (
            x0 + col as f64 * self.pitch_mm(),
            y0 + row as f64 * self.pitch_mm(),
        )
    }
    /// Smallest format holding row index `max_row` and column index `max_col`.
    pub fn infer(max_row: usize, max_col: usize) -> PlateFormat {
        for f in PlateFormat::ALL {
            if max_row < f.rows() && max_col < f.cols() {
                return f;
            }
        }
        PlateFormat::W384
    }
    pub fn from_well_count(n: usize) -> Option<PlateFormat> {
        PlateFormat::ALL.into_iter().find(|f| f.well_count() == n)
    }
}

/// Row label for index (`0 -> "A"`).
pub fn row_label(r: usize) -> String {
    ((b'A' + (r as u8).min(25)) as char).to_string()
}

/// Parse `A1` / `a01` / `P24` (SigCurve `WELL_COORD_RE`) into zero-based `(row, col)`.
pub fn parse_well_coord(s: &str) -> Option<(usize, usize)> {
    let s = s.trim();
    let mut chars = s.chars();
    let r = chars.next()?.to_ascii_uppercase();
    if !('A'..='P').contains(&r) {
        return None;
    }
    let rest: &str = chars.as_str();
    if rest.is_empty() || !rest.chars().all(|c| c.is_ascii_digit()) {
        return None;
    }
    let digits = rest.trim_start_matches('0');
    if digits.is_empty() || digits.len() > 2 {
        return None;
    }
    let c: usize = digits.parse().ok()?;
    if !(1..=24).contains(&c) {
        return None;
    }
    Some(((r as u8 - b'A') as usize, c - 1))
}

/// SigCurve overflow token (`OVERFLOW_TOKEN_RE = /^(ovrflw|over|overflow|missed|\*{4,}|\?{3,})$/i`).
pub fn is_overflow_token(s: &str) -> bool {
    let t = s.trim();
    let l = t.to_ascii_lowercase();
    matches!(l.as_str(), "ovrflw" | "over" | "overflow" | "missed")
        || (t.len() >= 4 && t.chars().all(|c| c == '*'))
        || (t.len() >= 3 && t.chars().all(|c| c == '?'))
}

/// Control-well badge kinds.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ControlKind {
    Positive,
    Negative,
    Blank,
    Ntc,
}

impl ControlKind {
    pub fn from_label(s: &str) -> Option<ControlKind> {
        let l = s.trim().to_ascii_lowercase();
        match l.as_str() {
            "ntc" | "no template control" | "no-template control" => Some(ControlKind::Ntc),
            "blank" | "buffer" | "media blank" => Some(ControlKind::Blank),
            "pos" | "positive" | "pos ctrl" | "positive control" | "pc" | "+ctrl" => {
                Some(ControlKind::Positive)
            }
            "neg" | "negative" | "neg ctrl" | "negative control" | "nc" | "-ctrl" | "control"
            | "ctrl" | "vehicle control" => Some(ControlKind::Negative),
            _ => None,
        }
    }
    fn glyph(self) -> &'static str {
        match self {
            ControlKind::Positive => "+",
            ControlKind::Negative => "\u{2212}",
            ControlKind::Blank => "B",
            ControlKind::Ntc => "NTC",
        }
    }
}

/// Value carried by a well.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum WellValue {
    Number(f64),
    Category(String),
    Overflow,
    Undetermined,
    Empty,
}

/// One well's data.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct WellDatum {
    pub value: WellValue,
    pub control: Option<ControlKind>,
}

/// Plate contents keyed by zero-based `(row, col)` (BTreeMap: deterministic order).
#[derive(Debug, Clone, Default, PartialEq)]
pub struct PlateData {
    pub format: Option<PlateFormat>,
    pub name: String,
    pub wells: BTreeMap<(usize, usize), WellDatum>,
}

impl PlateData {
    /// Explicit format, else inferred from the largest occupied coordinate.
    pub fn resolved_format(&self) -> PlateFormat {
        if let Some(f) = self.format {
            return f;
        }
        let mr = self.wells.keys().map(|k| k.0).max().unwrap_or(0);
        let mc = self.wells.keys().map(|k| k.1).max().unwrap_or(0);
        PlateFormat::infer(mr, mc)
    }

    /// Finite numeric range of `Number` wells.
    pub fn value_range(&self) -> Option<(f64, f64)> {
        let mut it = self.wells.values().filter_map(|w| match w.value {
            WellValue::Number(v) if v.is_finite() => Some(v),
            _ => None,
        });
        let first = it.next()?;
        Some(it.fold((first, first), |(a, b), v| (a.min(v), b.max(v))))
    }

    /// Distinct categories in first-seen (row-major) order.
    pub fn categories(&self) -> Vec<String> {
        let mut out: Vec<String> = Vec::new();
        for w in self.wells.values() {
            if let WellValue::Category(c) = &w.value {
                if !out.contains(c) {
                    out.push(c.clone());
                }
            }
        }
        out
    }

    /// Bind a SigCurve `ParsedPlateRead` (labels -> positions; overflow flags applied).
    pub fn from_plate_read(read: &ParsedPlateRead) -> BioResult<PlateData> {
        let mut rows = Vec::with_capacity(read.row_labels.len());
        for l in &read.row_labels {
            let c = l.trim().chars().next().map(|c| c.to_ascii_uppercase());
            match c {
                Some(c) if ('A'..='P').contains(&c) && l.trim().len() == 1 => {
                    rows.push((c as u8 - b'A') as usize)
                }
                _ => {
                    return Err(BioGeometryError::Parse(format!(
                        "bad SigCurve rowLabel '{l}'"
                    )))
                }
            }
        }
        let mut cols = Vec::with_capacity(read.col_labels.len());
        for l in &read.col_labels {
            match l.trim().parse::<usize>() {
                Ok(c) if (1..=24).contains(&c) => cols.push(c - 1),
                _ => {
                    return Err(BioGeometryError::Parse(format!(
                        "bad SigCurve colLabel '{l}'"
                    )))
                }
            }
        }
        let mut wells = BTreeMap::new();
        for (ri, row) in read.matrix.iter().enumerate() {
            let Some(&r) = rows.get(ri) else { break };
            for (ci, v) in row.iter().enumerate() {
                let Some(&c) = cols.get(ci) else { break };
                let value = match v {
                    Some(x) if x.is_finite() => WellValue::Number(*x),
                    _ => WellValue::Empty,
                };
                wells.insert(
                    (r, c),
                    WellDatum {
                        value,
                        control: None,
                    },
                );
            }
        }
        for ov in &read.overflow_wells {
            if let Some(rc) = parse_well_coord(&ov.well) {
                wells.insert(
                    rc,
                    WellDatum {
                        value: WellValue::Overflow,
                        control: None,
                    },
                );
            }
        }
        Ok(PlateData {
            format: None,
            name: read.name.clone(),
            wells,
        })
    }
}

/// SigCurve `PlateOverflowWell`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PlateOverflowWell {
    #[serde(default)]
    pub read_name: String,
    pub well: String,
    #[serde(default)]
    pub row_label: String,
    #[serde(default)]
    pub col_label: String,
    #[serde(default)]
    pub raw_token: String,
}

/// SigCurve `ParsedPlateRead` (`matrix[rowIndex][colIndex]`, `null` = blank/overflow).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ParsedPlateRead {
    #[serde(default)]
    pub name: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub wavelength: Option<String>,
    pub row_labels: Vec<String>,
    pub col_labels: Vec<String>,
    pub matrix: Vec<Vec<Option<f64>>>,
    #[serde(default)]
    pub overflow_wells: Vec<PlateOverflowWell>,
}

fn json_string(v: Option<&Json>) -> String {
    match v {
        Some(Json::Str(s)) => s.clone(),
        Some(Json::Num(n)) => fmt_num(*n),
        _ => String::new(),
    }
}

fn json_strings(v: Option<&Json>, key: &str) -> BioResult<Vec<String>> {
    let arr = v
        .and_then(|v| v.as_arr())
        .ok_or_else(|| BioGeometryError::Parse(format!("missing array '{key}'")))?;
    Ok(arr.iter().map(|x| json_string(Some(x))).collect())
}

fn read_from_json(v: &Json) -> BioResult<ParsedPlateRead> {
    let row_labels = json_strings(v.get("rowLabels"), "rowLabels")?;
    let col_labels = json_strings(v.get("colLabels"), "colLabels")?;
    let m = v
        .get("matrix")
        .and_then(|m| m.as_arr())
        .ok_or_else(|| BioGeometryError::Parse("missing 'matrix'".into()))?;
    let mut matrix = Vec::with_capacity(m.len());
    for row in m {
        let cells = row
            .as_arr()
            .ok_or_else(|| BioGeometryError::Parse("matrix row is not an array".into()))?;
        matrix.push(
            cells
                .iter()
                .map(|c| match c {
                    Json::Num(n) if n.is_finite() => Some(*n),
                    Json::Str(s) => s.trim().parse::<f64>().ok().filter(|x| x.is_finite()),
                    _ => None,
                })
                .collect(),
        );
    }
    let mut overflow_wells = Vec::new();
    if let Some(arr) = v.get("overflowWells").and_then(|a| a.as_arr()) {
        for o in arr {
            overflow_wells.push(PlateOverflowWell {
                read_name: json_string(o.get("readName")),
                well: json_string(o.get("well")),
                row_label: json_string(o.get("rowLabel")),
                col_label: json_string(o.get("colLabel")),
                raw_token: json_string(o.get("rawToken")),
            });
        }
    }
    Ok(ParsedPlateRead {
        name: json_string(v.get("name")),
        wavelength: v
            .get("wavelength")
            .and_then(|w| w.as_str())
            .map(str::to_string),
        row_labels,
        col_labels,
        matrix,
        overflow_wells,
    })
}

/// Parse SigCurve JSON: a `PlateImportResult` (`reads`), a bare `ParsedPlateRead`,
/// or an array of reads. Unknown fields (`tables`, `qpcr`, `metadata`, ...) are ignored.
pub fn parse_sigcurve_json(text: &str) -> BioResult<Vec<ParsedPlateRead>> {
    let root = json_lite::parse(text)?;
    if let Some(arr) = root.as_arr() {
        return arr.iter().map(read_from_json).collect();
    }
    if let Some(reads) = root.get("reads").and_then(|r| r.as_arr()) {
        let mut out: Vec<ParsedPlateRead> =
            reads.iter().map(read_from_json).collect::<BioResult<_>>()?;
        // top-level overflowWells (PlateImportResult) also apply to matching reads
        if let Some(top) = root.get("overflowWells").and_then(|a| a.as_arr()) {
            for o in top {
                let rn = json_string(o.get("readName"));
                let well = json_string(o.get("well"));
                for r in out.iter_mut().filter(|r| rn.is_empty() || r.name == rn) {
                    if !r.overflow_wells.iter().any(|w| w.well == well) {
                        r.overflow_wells.push(PlateOverflowWell {
                            read_name: rn.clone(),
                            well: well.clone(),
                            row_label: json_string(o.get("rowLabel")),
                            col_label: json_string(o.get("colLabel")),
                            raw_token: json_string(o.get("rawToken")),
                        });
                    }
                }
            }
        }
        return Ok(out);
    }
    if root.get("matrix").is_some() {
        return Ok(vec![read_from_json(&root)?]);
    }
    Err(BioGeometryError::Parse(
        "JSON is neither a PlateImportResult nor a ParsedPlateRead".into(),
    ))
}

fn split_line(line: &str, delim: char) -> Vec<String> {
    // RFC-4180-lite: quoted fields with "" escapes
    let mut out = Vec::new();
    let mut cur = String::new();
    let mut q = false;
    let mut chars = line.chars().peekable();
    while let Some(c) = chars.next() {
        if q {
            if c == '"' {
                if chars.peek() == Some(&'"') {
                    cur.push('"');
                    chars.next();
                } else {
                    q = false;
                }
            } else {
                cur.push(c);
            }
        } else if c == '"' {
            q = true;
        } else if c == delim {
            out.push(cur.trim().to_string());
            cur.clear();
        } else {
            cur.push(c);
        }
    }
    out.push(cur.trim().to_string());
    out
}

fn parse_cell(raw: &str, comma_decimal: bool) -> WellValue {
    let t = raw.trim();
    if t.is_empty() {
        return WellValue::Empty;
    }
    if is_overflow_token(t) {
        return WellValue::Overflow;
    }
    let l = t.to_ascii_lowercase();
    if l == "undetermined" || l == "undet" || l == "no ct" || l == "n/a ct" {
        return WellValue::Undetermined;
    }
    let num = if comma_decimal {
        t.replace(',', ".")
    } else {
        t.to_string()
    };
    match num.parse::<f64>() {
        Ok(v) if v.is_finite() => WellValue::Number(v),
        _ => WellValue::Category(t.to_string()),
    }
}

/// Parse well CSV/TSV (`Well,Value[,Condition]`) or a raw row-by-column matrix.
pub fn parse_well_csv(text: &str) -> BioResult<PlateData> {
    let text = text.strip_prefix('\u{FEFF}').unwrap_or(text);
    let lines: Vec<&str> = text.lines().filter(|l| !l.trim().is_empty()).collect();
    let header = *lines
        .first()
        .ok_or_else(|| BioGeometryError::Parse("empty CSV".into()))?;
    let delim = if header.contains('\t') {
        '\t'
    } else if header.matches(';').count() > header.matches(',').count() {
        ';'
    } else {
        ','
    };
    let comma_decimal = delim != ',';
    let head = split_line(header, delim);
    let lower: Vec<String> = head.iter().map(|h| h.to_ascii_lowercase()).collect();
    let find = |names: &[&str]| lower.iter().position(|h| names.contains(&h.as_str()));
    let mut wells = BTreeMap::new();

    if let Some(wi) = find(&[
        "well",
        "well position",
        "wellposition",
        "position",
        "well id",
    ]) {
        let vi = find(&[
            "value",
            "od",
            "signal",
            "ct",
            "cq",
            "result",
            "fluorescence",
            "absorbance",
            "rfu",
        ]);
        let ci = find(&[
            "condition",
            "group",
            "sample",
            "sample name",
            "label",
            "treatment",
            "category",
        ]);
        for (ln, line) in lines.iter().enumerate().skip(1) {
            let cells = split_line(line, delim);
            let Some(wcell) = cells.get(wi) else { continue };
            let Some(rc) = parse_well_coord(wcell) else {
                return Err(BioGeometryError::Parse(format!(
                    "line {}: bad well id '{wcell}'",
                    ln + 1
                )));
            };
            let cond = ci
                .and_then(|i| cells.get(i))
                .map(|s| s.trim())
                .filter(|s| !s.is_empty());
            let mut value = vi
                .and_then(|i| cells.get(i))
                .map(|s| parse_cell(s, comma_decimal))
                .unwrap_or(WellValue::Empty);
            if value == WellValue::Empty {
                if let Some(c) = cond {
                    value = WellValue::Category(c.to_string());
                }
            }
            let control = cond.and_then(ControlKind::from_label);
            wells.insert(rc, WellDatum { value, control });
        }
        return Ok(PlateData {
            format: None,
            name: String::new(),
            wells,
        });
    }

    // matrix mode: header row of column numbers, first column of row letters
    let col_nums: Vec<Option<usize>> = head
        .iter()
        .skip(1)
        .map(|h| h.parse::<usize>().ok().filter(|c| (1..=24).contains(c)))
        .collect();
    if col_nums.is_empty() || col_nums.iter().all(|c| c.is_none()) {
        return Err(BioGeometryError::Parse(
            "CSV has neither a 'Well' column nor a numeric column header row".into(),
        ));
    }
    for line in lines.iter().skip(1) {
        let cells = split_line(line, delim);
        let Some(first) = cells.first() else { continue };
        let first = first.trim();
        if first.len() != 1 {
            continue;
        }
        let rch = first.chars().next().unwrap().to_ascii_uppercase();
        if !('A'..='P').contains(&rch) {
            continue;
        }
        let r = (rch as u8 - b'A') as usize;
        for (k, cell) in cells.iter().skip(1).enumerate() {
            if let Some(Some(c)) = col_nums.get(k) {
                wells.insert(
                    (r, c - 1),
                    WellDatum {
                        value: parse_cell(cell, comma_decimal),
                        control: None,
                    },
                );
            }
        }
    }
    Ok(PlateData {
        format: None,
        name: String::new(),
        wells,
    })
}

/// Plate rendering options.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct PlateRenderParams {
    pub px_per_mm: f64,
    /// Continuous map for numeric wells.
    pub colormap: Colormap,
    /// Categorical map for condition labels.
    pub category_map: Colormap,
    /// Fixed `[min, max]` for the continuous map (else data range).
    pub value_range: Option<(f64, f64)>,
    pub labels: bool,
    pub legend: bool,
    pub title: Option<String>,
}

impl Default for PlateRenderParams {
    fn default() -> Self {
        PlateRenderParams {
            px_per_mm: 4.0,
            colormap: Colormap::Viridis,
            category_map: Colormap::OkabeIto,
            value_range: None,
            labels: true,
            legend: true,
            title: None,
        }
    }
}

/// Rendered plate with layout metadata.
#[derive(Debug, Clone)]
pub struct PlateRender {
    pub group: Group,
    pub format: PlateFormat,
    pub width_px: f64,
    pub height_px: f64,
    /// Well centers in px (row-major).
    pub well_centers: Vec<((usize, usize), Point)>,
}

fn hatch_lines(c: Point, r: f64, square: bool) -> Vec<(Point, Point)> {
    let u = Vec2::new(1.0, 1.0) / 2f64.sqrt();
    let v = Vec2::new(-1.0, 1.0) / 2f64.sqrt();
    let mut out = Vec::new();
    for k in -3..=3 {
        let d = k as f64 * r / 3.4;
        let half = if square {
            // 45-degree chord through a square of half-side r: |x|,|y| <= r
            (2f64.sqrt() * r - d.abs()).max(0.0)
        } else {
            (r * r - d * d).max(0.0).sqrt()
        };
        if half > 0.3 {
            out.push((c + v * d - u * half, c + v * d + u * half));
        }
    }
    out
}

/// Render a plate (footprint, wells, labels, legend).
pub fn render_plate(
    data: &PlateData,
    params: &PlateRenderParams,
    theme: &BioTheme,
) -> BioResult<PlateRender> {
    let k = params.px_per_mm;
    if !(k.is_finite() && k > 0.0) {
        return Err(BioGeometryError::InvalidParameter(
            "px_per_mm must be > 0".into(),
        ));
    }
    let fmt = data.resolved_format();
    for &(r, c) in data.wells.keys() {
        if r >= fmt.rows() || c >= fmt.cols() {
            return Err(BioGeometryError::InvalidParameter(format!(
                "well {}{} outside {}-well plate",
                row_label(r),
                c + 1,
                fmt.well_count()
            )));
        }
    }
    let (vmin, vmax) = match params.value_range.or_else(|| data.value_range()) {
        Some((a, b)) if a.is_finite() && b.is_finite() => (a.min(b), a.max(b)),
        _ => (0.0, 1.0),
    };
    let norm = |v: f64| {
        if vmax - vmin > 1e-12 {
            (v - vmin) / (vmax - vmin)
        } else {
            0.5
        }
    };
    let cats = data.categories();
    let ink = theme.ink();

    let mut g = Group::new("bio-plate");
    g.attr("data-bio-kind", "microplate");
    g.attr("data-bio-format", fmt.well_count().to_string());
    if !data.name.is_empty() {
        g.attr("data-bio-read", data.name.clone());
    }

    // footprint with chamfered A1 corner
    let (w, h, ch, rr) = (PLATE_WIDTH_MM * k, PLATE_HEIGHT_MM * k, 4.0 * k, 2.5 * k);
    let mut d = PathData::new();
    d.move_to(Point::new(ch, 0.0))
        .line_to(Point::new(w - rr, 0.0))
        .quad_to(Point::new(w, 0.0), Point::new(w, rr))
        .line_to(Point::new(w, h - rr))
        .quad_to(Point::new(w, h), Point::new(w - rr, h))
        .line_to(Point::new(rr, h))
        .quad_to(Point::new(0.0, h), Point::new(0.0, h - rr))
        .line_to(Point::new(0.0, ch))
        .close();
    g.push(Node::path(
        d,
        Style::fill_stroke("#FBFCFD", &ink, 1.2),
        "bio-plate-footprint",
    ));

    let size = fmt.well_size_mm() * k;
    let rad = size / 2.0;
    let pitch_px = fmt.pitch_mm() * k;
    if params.labels {
        let fs = (0.42 * fmt.pitch_mm()).min(3.4) * k;
        let (ax, ay) = fmt.a1_offset_mm();
        let lx = (ax * k - rad) * 0.5;
        let ly = (ay * k - rad) * 0.5;
        for r in 0..fmt.rows() {
            let (_, cy) = fmt.well_center_mm(r, 0);
            g.text(
                TextNode::new(
                    lx,
                    cy * k,
                    row_label(r),
                    fs,
                    &theme.text_hex(),
                    "bio-plate-row-label",
                )
                .bold(),
            );
        }
        for c in 0..fmt.cols() {
            let (cx, _) = fmt.well_center_mm(0, c);
            g.text(
                TextNode::new(
                    cx * k,
                    ly,
                    (c + 1).to_string(),
                    fs,
                    &theme.text_hex(),
                    "bio-plate-col-label",
                )
                .bold(),
            );
        }
    }

    let mut centers = Vec::with_capacity(fmt.well_count());
    for r in 0..fmt.rows() {
        for c in 0..fmt.cols() {
            let (cx, cy) = fmt.well_center_mm(r, c);
            let p = Point::new(cx * k, cy * k);
            centers.push(((r, c), p));
            let datum = data.wells.get(&(r, c));
            let value = datum.map(|d| &d.value).unwrap_or(&WellValue::Empty);
            let mut wg = Group::new("bio-plate-well");
            wg.attr("data-bio-well", format!("{}{}", row_label(r), c + 1));
            let (fill, tok, fill_rgb) = match value {
                WellValue::Number(v) => {
                    let rgb = params.colormap.sample(norm(*v));
                    wg.attr("data-bio-value", fmt_num(*v));
                    (rgb.to_hex(), "bio-plate-well-value", Some(rgb))
                }
                WellValue::Category(cat) => {
                    let i = cats.iter().position(|x| x == cat).unwrap_or(0);
                    let rgb = params.category_map.category(i);
                    wg.attr("data-bio-category", cat.clone());
                    (rgb.to_hex(), "bio-plate-well-category", Some(rgb))
                }
                WellValue::Overflow => (
                    "#F6C343".to_string(),
                    "bio-plate-well-overflow",
                    Some(Rgb::new(0xF6, 0xC3, 0x43)),
                ),
                WellValue::Undetermined => {
                    ("#F3F5F7".to_string(), "bio-plate-well-undetermined", None)
                }
                WellValue::Empty => ("#F3F5F7".to_string(), "bio-plate-well-empty", None),
            };
            let stroke_col = if fill_rgb.is_some() {
                ink.clone()
            } else {
                "#B8BEC7".to_string()
            };
            let st = Style::fill_stroke(&fill, &stroke_col, 0.8);
            if fmt.square_wells() {
                wg.push(Node::rect(
                    p.x - rad,
                    p.y - rad,
                    size,
                    size,
                    0.25 * size,
                    st,
                    tok,
                ));
            } else {
                wg.push(Node::circle(p, rad, st, tok));
            }
            let has_control = datum.and_then(|d| d.control).is_some();
            let is_overflow = matches!(value, WellValue::Overflow);
            match value {
                WellValue::Overflow => {
                    for (a, b) in hatch_lines(p, rad * 0.92, fmt.square_wells()) {
                        wg.push(Node::line(
                            a,
                            b,
                            Style::stroke(&theme.warning.to_hex(), (0.11 * rad).clamp(0.4, 1.6)),
                            "bio-plate-overflow-hatch",
                        ));
                    }
                    if size >= 22.0 {
                        // Offset vertically when sharing the well with a control badge to avoid collision.
                        let (oy, fs) = if has_control {
                            (-size * 0.16, size * 0.14)
                        } else {
                            (0.0, size * 0.17)
                        };
                        wg.text(
                            TextNode::new(
                                p.x,
                                p.y + oy,
                                "OVRFLW",
                                fs,
                                "#1A1A1A",
                                "bio-plate-overflow-label",
                            )
                            .bold(),
                        );
                    }
                }
                WellValue::Undetermined => {
                    let a = rad * 0.45;
                    let s = Style::stroke("#8A929C", (0.12 * rad).clamp(0.4, 1.4)).round();
                    wg.push(Node::line(
                        p + Vec2::new(-a, -a),
                        p + Vec2::new(a, a),
                        s.clone(),
                        "bio-plate-undetermined-x",
                    ));
                    wg.push(Node::line(
                        p + Vec2::new(-a, a),
                        p + Vec2::new(a, -a),
                        s,
                        "bio-plate-undetermined-x",
                    ));
                }
                _ => {}
            }
            if let Some(ctl) = datum.and_then(|d| d.control) {
                let ring = Style::stroke(&ink, (0.14 * rad).clamp(0.6, 2.0));
                if fmt.square_wells() {
                    wg.push(Node::rect(
                        p.x - rad * 0.78,
                        p.y - rad * 0.78,
                        size * 0.78,
                        size * 0.78,
                        0.2 * size,
                        ring,
                        "bio-plate-control-ring",
                    ));
                } else {
                    wg.push(Node::circle(p, rad * 0.78, ring, "bio-plate-control-ring"));
                }
                if size >= 14.0 {
                    let ink_txt = fill_rgb.map(|c| c.contrast_ink()).unwrap_or("#1A1A1A");
                    let (oy, fs) = if is_overflow && size >= 22.0 {
                        (size * 0.19, size * 0.22)
                    } else {
                        (0.0, size * 0.3)
                    };
                    wg.text(
                        TextNode::new(
                            p.x,
                            p.y + oy,
                            ctl.glyph(),
                            fs,
                            ink_txt,
                            "bio-plate-control-label",
                        )
                        .bold(),
                    );
                }
            }
            g.push_group(wg);
        }
    }
    let _ = pitch_px;

    let mut total_w = w;
    if params.legend {
        let lx = w + 6.0 * k;
        let has_num = data
            .wells
            .values()
            .any(|d| matches!(d.value, WellValue::Number(_)));
        let mut lg = Group::new("bio-plate-legend");
        let mut y = 2.0 * k;
        if has_num {
            let bar_h = h * 0.62;
            let bar_w = 4.0 * k;
            let strips = 48;
            for i in 0..strips {
                // top = max
                let t = 1.0 - (i as f64 + 0.5) / strips as f64;
                let y0 = y + bar_h * i as f64 / strips as f64;
                lg.push(Node::rect(
                    lx,
                    y0,
                    bar_w,
                    bar_h / strips as f64 + 0.05,
                    0.0,
                    Style::fill(&params.colormap.sample(t).to_hex()),
                    "bio-plate-colorbar-strip",
                ));
            }
            lg.push(Node::rect(
                lx,
                y,
                bar_w,
                bar_h,
                0.0,
                Style::stroke(&ink, 0.8),
                "bio-plate-colorbar-frame",
            ));
            for (frac, v) in [(0.0, vmax), (0.5, 0.5 * (vmin + vmax)), (1.0, vmin)] {
                let ty = y + bar_h * frac;
                lg.push(Node::line(
                    Point::new(lx + bar_w, ty),
                    Point::new(lx + bar_w + 1.5 * k, ty),
                    Style::stroke(&ink, 0.8),
                    "bio-plate-colorbar-tick",
                ));
                lg.text(
                    TextNode::new(
                        lx + bar_w + 2.2 * k,
                        ty,
                        fmt_num(v),
                        2.6 * k,
                        &theme.text_hex(),
                        "bio-plate-colorbar-label",
                    )
                    .anchor(TextAnchor::Start),
                );
            }
            y += bar_h + 5.0 * k;
            total_w = total_w.max(lx + bar_w + 14.0 * k);
        }
        let mut chips: Vec<(String, String, &str)> = cats
            .iter()
            .enumerate()
            .map(|(i, c)| {
                (
                    params.category_map.category(i).to_hex(),
                    c.clone(),
                    "bio-plate-legend-chip",
                )
            })
            .collect();
        if data.wells.values().any(|d| d.value == WellValue::Overflow) {
            chips.push((
                "#F6C343".into(),
                "OVRFLW".into(),
                "bio-plate-legend-overflow",
            ));
        }
        if data.wells.values().any(|d| d.value == WellValue::Empty) {
            chips.push(("#F3F5F7".into(), "empty".into(), "bio-plate-legend-empty"));
        }
        for (fill, label, tok) in chips {
            lg.push(Node::rect(
                lx,
                y,
                3.5 * k,
                3.5 * k,
                0.6 * k,
                Style::fill_stroke(&fill, &ink, 0.6),
                tok,
            ));
            lg.text(
                TextNode::new(
                    lx + 5.0 * k,
                    y + 1.75 * k,
                    label,
                    2.6 * k,
                    &theme.text_hex(),
                    "bio-plate-legend-label",
                )
                .anchor(TextAnchor::Start),
            );
            y += 5.0 * k;
            total_w = total_w.max(lx + 40.0 * k);
        }
        g.push_group(lg);
    }
    let mut total_h = h;
    if let Some(t) = &params.title {
        g.text(
            TextNode::new(
                w / 2.0,
                h + 5.0 * k,
                t.clone(),
                3.4 * k,
                &theme.text_hex(),
                "bio-plate-title",
            )
            .bold(),
        );
        total_h += 8.0 * k;
    }
    g.validate()?;
    Ok(PlateRender {
        group: g,
        format: fmt,
        width_px: total_w,
        height_px: total_h,
        well_centers: centers,
    })
}

/// Live plate primitive.
#[derive(Debug, Clone)]
pub struct PlateSpec {
    pub data: PlateData,
    pub params: PlateRenderParams,
}

impl BioPrimitive for PlateSpec {
    fn kind(&self) -> BioPrimitiveKind {
        BioPrimitiveKind::Microplate
    }
    fn evaluate(&self, theme: &BioTheme) -> BioResult<Group> {
        Ok(render_plate(&self.data, &self.params, theme)?.group)
    }
    fn anchor_ports(&self) -> BioResult<Vec<AnchorPort>> {
        let k = self.params.px_per_mm;
        let (w, h) = (PLATE_WIDTH_MM * k, PLATE_HEIGHT_MM * k);
        Ok(vec![
            AnchorPort::new("top", w / 2.0, 0.0, 0.0, -1.0),
            AnchorPort::new("right", w, h / 2.0, 1.0, 0.0),
            AnchorPort::new("bottom", w / 2.0, h, 0.0, 1.0),
            AnchorPort::new("left", 0.0, h / 2.0, -1.0, 0.0),
        ])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn well_coords_match_sigcurve_regex() {
        assert_eq!(parse_well_coord("A1"), Some((0, 0)));
        assert_eq!(parse_well_coord("a01"), Some((0, 0)));
        assert_eq!(parse_well_coord("P24"), Some((15, 23)));
        assert_eq!(parse_well_coord("H012"), Some((7, 11)));
        assert_eq!(parse_well_coord("Q1"), None);
        assert_eq!(parse_well_coord("A25"), None);
        assert_eq!(parse_well_coord("A0"), None);
        assert!(
            is_overflow_token("OVRFLW") && is_overflow_token("****") && is_overflow_token("???")
        );
        assert!(!is_overflow_token("***") && !is_overflow_token("1.2"));
    }

    #[test]
    fn format_inference() {
        assert_eq!(PlateFormat::infer(7, 11), PlateFormat::W96);
        assert_eq!(PlateFormat::infer(8, 0), PlateFormat::W384);
        assert_eq!(PlateFormat::infer(1, 2), PlateFormat::W6);
        assert_eq!(PlateFormat::infer(0, 3), PlateFormat::W12);
    }
}
