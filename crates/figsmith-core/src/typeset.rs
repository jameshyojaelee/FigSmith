//! Line layout of `Text` nodes: explicit LF breaks plus greedy word wrap for area text, and
//! glyph placement for text on a path. The break rules mirror `wrapTextLines` in the Web Studio.

use crate::bio_typeset::{
    SUB_BASELINE_SHIFT_EM, SUB_SUP_LETTER_SPACING_EM, SUB_SUP_SCALE, SUPER_BASELINE_SHIFT_EM,
};
use crate::outline::ArcSampler;
use crate::schema::{Baseline, BoxMm, Paint, TextAlign, TextNode, MM_PER_PT};
use crate::spatial::{Affine, FaceQuery, TextMetrics};

/// Default line advance in em.
pub const DEFAULT_LINE_HEIGHT: f64 = 1.2;

/// A styled fragment on one laid-out line.
#[derive(Debug, Clone, PartialEq)]
pub struct LineRun {
    pub text: String,
    pub bold: bool,
    pub italic: bool,
    pub baseline: Baseline,
    pub ink: Paint,
}

impl LineRun {
    /// Sub/superscript size factor aligned with `bio_typeset::sub_sup_metrics` (`0.74`).
    pub fn size_factor(&self) -> f64 {
        match self.baseline {
            Baseline::Normal => 1.0,
            Baseline::Sub | Baseline::Super => SUB_SUP_SCALE,
        }
    }

    /// Sub/superscript vertical baseline shift in parent em (`+0.18` sub, `-0.31` super),
    /// aligned with `bio_typeset::sub_sup_metrics`.
    pub fn baseline_shift_em(&self) -> f64 {
        match self.baseline {
            Baseline::Normal => 0.0,
            Baseline::Sub => SUB_BASELINE_SHIFT_EM,
            Baseline::Super => SUPER_BASELINE_SHIFT_EM,
        }
    }

    /// Additional letter spacing in em for scaled sub/superscript runs (`+0.015`).
    pub fn extra_letter_spacing_em(&self) -> f64 {
        match self.baseline {
            Baseline::Normal => 0.0,
            Baseline::Sub | Baseline::Super => SUB_SUP_LETTER_SPACING_EM,
        }
    }

    fn same_style(&self, o: &LineRun) -> bool {
        self.bold == o.bold
            && self.italic == o.italic
            && self.baseline == o.baseline
            && self.ink == o.ink
    }
}

impl TextNode {
    /// Em size in local mm.
    pub fn em_mm(&self) -> f64 {
        self.font_pt * MM_PER_PT
    }
    /// Line advance in em.
    pub fn line_height_em(&self) -> f64 {
        self.line_height.unwrap_or(DEFAULT_LINE_HEIGHT)
    }
    pub fn letter_spacing(&self) -> f64 {
        self.letter_spacing_em.unwrap_or(0.0)
    }
    /// Halo color and width in local mm.
    pub fn halo(&self) -> Option<(&str, f64)> {
        let hex = self.halo_hex.as_ref()?;
        Some((hex.as_str(), self.halo_pt.unwrap_or(1.5) * MM_PER_PT))
    }
}

/// Lines split only at explicit LF characters; empty fragments are dropped.
pub fn explicit_lines(node: &TextNode) -> Vec<Vec<LineRun>> {
    let mut lines = vec![Vec::new()];
    for r in node.effective_runs() {
        for (i, part) in r.text.split('\n').enumerate() {
            if i > 0 {
                lines.push(Vec::new());
            }
            if let (false, Some(line)) = (part.is_empty(), lines.last_mut()) {
                line.push(LineRun {
                    text: part.to_owned(),
                    bold: r.bold,
                    italic: r.italic,
                    baseline: r.baseline,
                    ink: r.ink.clone(),
                });
            }
        }
    }
    lines
}

/// Advance of a run in local mm, including letter spacing and sub/sup tracking compensation.
fn run_width(node: &TextNode, r: &LineRun, text: &str, metrics: &dyn TextMetrics) -> f64 {
    let pt = node.font_pt * r.size_factor();
    let face = FaceQuery {
        family: node.font_family.as_deref(),
        bold: r.bold,
        italic: r.italic,
    };
    metrics.advance_mm(text, pt, face)
        + (node.letter_spacing() + r.extra_letter_spacing_em())
            * pt
            * MM_PER_PT
            * text.chars().count() as f64
}

/// Alternating maximal whitespace / non-whitespace tokens.
fn tokens(s: &str) -> Vec<&str> {
    let mut out = Vec::new();
    let mut start = 0;
    let mut prev: Option<bool> = None;
    for (i, c) in s.char_indices() {
        let ws = c.is_whitespace();
        if prev.is_some_and(|p| p != ws) {
            out.push(&s[start..i]);
            start = i;
        }
        prev = Some(ws);
    }
    if start < s.len() {
        out.push(&s[start..]);
    }
    out
}

/// Append `r`, extending the last run when the style is the same.
fn push_run(line: &mut Vec<LineRun>, r: LineRun) {
    match line.last_mut() {
        Some(l) if l.same_style(&r) => l.text.push_str(&r.text),
        _ => line.push(r),
    }
}

/// Unit of line breaking: a whole word or a whole gap, however many styled runs it spans.
struct Atom {
    space: bool,
    runs: Vec<LineRun>,
    width: f64,
}

fn atoms(node: &TextNode, line: &[LineRun], metrics: &dyn TextMetrics) -> Vec<Atom> {
    let mut out: Vec<Atom> = Vec::new();
    for r in line {
        for tok in tokens(&r.text) {
            let space = tok.trim().is_empty();
            let width = run_width(node, r, tok, metrics);
            let run = LineRun {
                text: tok.to_owned(),
                ..r.clone()
            };
            match out.last_mut() {
                Some(a) if a.space == space => {
                    push_run(&mut a.runs, run);
                    a.width += width;
                }
                _ => out.push(Atom {
                    space,
                    runs: vec![run],
                    width,
                }),
            }
        }
    }
    out
}

/// Final lines of a text node. Without `boxWidthMm` these are the explicit lines. Words are
/// never split, not even where the style changes, so one word wider than the box overflows it.
pub fn layout_lines(node: &TextNode, metrics: &dyn TextMetrics) -> Vec<Vec<LineRun>> {
    let raw = explicit_lines(node);
    let Some(limit) = node.box_width_mm else {
        return raw;
    };
    let mut out = Vec::new();
    for line in raw {
        let mut cur: Vec<LineRun> = Vec::new();
        let mut width = 0.0;
        for atom in atoms(node, &line, metrics) {
            if !cur.is_empty() && !atom.space && width + atom.width > limit + 1e-6 {
                while cur.last().is_some_and(|l| l.text.trim().is_empty()) {
                    cur.pop();
                }
                if let Some(l) = cur.last_mut() {
                    l.text.truncate(l.text.trim_end().len());
                }
                out.push(std::mem::take(&mut cur));
                width = 0.0;
            }
            if cur.is_empty() && atom.space {
                continue;
            }
            for r in atom.runs {
                push_run(&mut cur, r);
            }
            width += atom.width;
        }
        out.push(cur);
    }
    out
}

/// Runs of a text node flowing along a path, which has no lines: explicit lines are joined by one
/// space (in the style that follows) unless whitespace already separates them.
pub fn path_runs(node: &TextNode) -> Vec<LineRun> {
    let mut out: Vec<LineRun> = Vec::new();
    for line in explicit_lines(node) {
        if let (Some(prev), Some(next)) = (out.last(), line.first()) {
            if !prev.text.ends_with(char::is_whitespace)
                && !next.text.starts_with(char::is_whitespace)
            {
                out.push(LineRun {
                    text: " ".into(),
                    ..next.clone()
                });
            }
        }
        out.extend(line);
    }
    out
}

/// Width of one laid-out line in local mm.
pub fn line_width(node: &TextNode, line: &[LineRun], metrics: &dyn TextMetrics) -> f64 {
    line.iter().map(|r| run_width(node, r, &r.text, metrics)).sum()
}

/// Text on a path flattened to page space.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct PathTextLayout {
    /// Page AABB of each glyph that lands on the path.
    pub glyphs: Vec<BoxMm>,
    /// Advance (page mm) of glyphs that fall off either end and are therefore not painted.
    pub overflow: f64,
}

/// Place a node's glyphs along `path` (page mm); `scale` is the node's mean magnification.
pub fn path_text(
    node: &TextNode,
    path: &ArcSampler,
    scale: f64,
    metrics: &dyn TextMetrics,
) -> PathTextLayout {
    let runs = path_runs(node);
    let total = line_width(node, &runs, metrics) * scale;
    let mut dist = node.path_offset.unwrap_or(0.0) * path.length()
        - match node.align {
            TextAlign::Left => 0.0,
            TextAlign::Center => total / 2.0,
            TextAlign::Right => total,
        };
    let mut out = PathTextLayout::default();
    let mut buf = [0u8; 4];
    for r in &runs {
        let em = node.em_mm() * r.size_factor();
        let shift_y = r.baseline_shift_em() * node.em_mm();
        for c in r.text.chars() {
            let adv = run_width(node, r, c.encode_utf8(&mut buf), metrics);
            let mid = dist + adv * scale / 2.0;
            dist += adv * scale;
            if mid < 0.0 || mid > path.length() {
                if !c.is_whitespace() {
                    out.overflow += adv * scale;
                }
                continue;
            }
            let (at, deg) = path.at(mid);
            let m = Affine::translate(at[0], at[1])
                .then_local(&Affine::rotate_deg(deg))
                .then_local(&Affine::scale(scale));
            out.glyphs.push(m.map_box(&BoxMm {
                x: -adv / 2.0,
                y: -0.8 * em + shift_y,
                w: adv,
                h: em,
            }));
        }
    }
    out
}
