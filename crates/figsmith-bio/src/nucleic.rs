//! Nucleic acid generators: 130-degree asymmetric-groove B-DNA along arbitrary
//! cubic spines, dot-bracket RNA stem-loops, and linear gene / plasmid tracks.
//!
//! B-DNA math (dossier 03 section 4.2.1, with one correction):
//! `phi(s) = 2 pi s / P + phi0`, strand 1 at `y1 = A sin(phi)`, `z1 = cos(phi)`,
//! strand 2 at `y2 = A sin(phi + dphi)`, `z2 = cos(phi + dphi)`, `dphi = 130 deg`.
//! Projected crossings (`y1 = y2`) sit at `phi = (pi - dphi)/2 + m pi`, but the
//! front/back order is decided by `z1 - z2 = 2 sin(phi + dphi/2) sin(dphi/2)`,
//! which changes sign at `phi = k pi - dphi/2` (midway between crossings, where
//! the strands are farthest apart). Ribbons are therefore split at those
//! depth-swap points: each emitted segment contains exactly one crossing and
//! has a constant front strand. (The dossier's crossing-to-crossing split
//! would put a depth swap in the middle of every segment.)

use std::f64::consts::{PI, TAU};

use kurbo::{Point, Vec2};
use serde::{Deserialize, Serialize};

use crate::color::{BioTheme, Colormap, Rgb};
use crate::spine::Spine;
use crate::svg_emit::{Group, Node, PathCmd, PathData, Style, TextAnchor, TextNode};
use crate::{AnchorPort, BioGeometryError, BioPrimitive, BioPrimitiveKind, BioResult};

/// Default strand phase offset: 130 degrees (2.2689 rad).
pub const B_DNA_GROOVE_OFFSET_RAD: f64 = 130.0 * PI / 180.0;

/// Base-pair rung coloring.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RungPalette {
    /// CVD-safe & grayscale-distinct A/T/G/C palette (A deep blue, T/U amber-gold, G deep plum, C sky blue).
    Nucleotide,
    /// Theme-harmonized: A/T in primary shades, G/C in secondary shades.
    Harmonized,
    /// Single neutral ink color.
    Mono,
}

/// B-DNA helix parameters (pixel units).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct DnaParams {
    /// Half-amplitude `A`.
    pub amplitude: f64,
    /// Helical pitch `P` (one full turn).
    pub pitch: f64,
    /// Twist phase `phi0` (radians).
    pub phase0: f64,
    /// Strand phase offset (radians); 130 deg for B-DNA, `PI` gives a symmetric ladder.
    pub groove_offset: f64,
    /// Base ribbon width `w0`.
    pub ribbon_width: f64,
    /// Base pairs per turn (rung spacing `P / bp_per_turn`).
    pub bp_per_turn: f64,
    /// Optional 5'->3' strand-1 sequence; strand 2 runs 3'->5' in increasing s.
    pub sequence: Option<String>,
    pub rung_palette: RungPalette,
    /// Background-colored knockout halo under front ribbons.
    pub halo: bool,
    /// Draw rungs.
    pub rungs: bool,
}

impl Default for DnaParams {
    fn default() -> Self {
        DnaParams {
            amplitude: 12.0,
            pitch: 52.0,
            phase0: 0.0,
            groove_offset: B_DNA_GROOVE_OFFSET_RAD,
            ribbon_width: 4.2,
            bp_per_turn: 10.5,
            sequence: None,
            rung_palette: RungPalette::Nucleotide,
            halo: true,
            rungs: true,
        }
    }
}

impl DnaParams {
    fn validate(&self) -> BioResult<()> {
        let pos = |v: f64| v.is_finite() && v > 0.0;
        if !pos(self.amplitude)
            || !pos(self.pitch)
            || !pos(self.ribbon_width)
            || !pos(self.bp_per_turn)
        {
            return Err(BioGeometryError::InvalidParameter(
                "DNA amplitude/pitch/width/bp_per_turn must be > 0".into(),
            ));
        }
        if !self.phase0.is_finite()
            || !(self.groove_offset.is_finite()
                && self.groove_offset > 0.0
                && self.groove_offset < TAU)
        {
            return Err(BioGeometryError::InvalidParameter(
                "groove_offset must be in (0, 2pi)".into(),
            ));
        }
        Ok(())
    }

    /// Helix phase at arc length `s`.
    pub fn phase(&self, s: f64) -> f64 {
        TAU * s / self.pitch + self.phase0
    }

    /// `(y1, z1, y2, z2)` lateral offsets and depths at arc length `s`.
    pub fn strand_offsets(&self, s: f64) -> (f64, f64, f64, f64) {
        let phi = self.phase(s);
        let phi2 = phi + self.groove_offset;
        (
            self.amplitude * phi.sin(),
            phi.cos(),
            self.amplitude * phi2.sin(),
            phi2.cos(),
        )
    }

    /// Arc lengths of projected strand crossings in `[0, len]`.
    pub fn crossings(&self, len: f64) -> Vec<f64> {
        self.phase_roots(len, (PI - self.groove_offset) / 2.0)
    }

    /// Arc lengths where the front/back order swaps, in `(0, len)`.
    pub fn depth_swaps(&self, len: f64) -> Vec<f64> {
        self.phase_roots(len, -self.groove_offset / 2.0)
            .into_iter()
            .filter(|&s| s > 1e-9 && s < len - 1e-9)
            .collect()
    }

    /// All `s` with `phi(s) = base + m pi` inside `[0, len]`.
    fn phase_roots(&self, len: f64, base: f64) -> Vec<f64> {
        let phi_start = self.phase(0.0);
        let phi_end = self.phase(len);
        let m0 = ((phi_start - base) / PI).ceil() as i64;
        let m1 = ((phi_end - base) / PI).floor() as i64;
        (m0..=m1)
            .map(|m| (base + m as f64 * PI - self.phase0) * self.pitch / TAU)
            .collect()
    }
}

/// One half-turn ribbon piece of one strand.
#[derive(Debug, Clone, PartialEq)]
pub struct StrandSegment {
    /// 1 or 2.
    pub strand: u8,
    pub front: bool,
    pub s0: f64,
    pub s1: f64,
    pub ribbon: PathData,
}

/// One base pair rung (two half-rungs meeting at the midpoint).
#[derive(Debug, Clone, PartialEq)]
pub struct Rung {
    pub s: f64,
    pub p1: Point,
    pub p2: Point,
    pub base1: char,
    pub base2: char,
}

/// Evaluated B-DNA helix.
#[derive(Debug, Clone)]
pub struct DnaHelix {
    pub params: DnaParams,
    pub length: f64,
    pub segments: Vec<StrandSegment>,
    pub rungs: Vec<Rung>,
    pub crossings: Vec<f64>,
    /// Localized knockout halo paths around strand crossings.
    crossing_halos: Vec<PathData>,
    /// Endpoints `(p_start, tan_start, p_end, tan_end)` for strand 1 (5'->3') and strand 2 (3'->5').
    strand_ends: [(Point, Vec2, Point, Vec2); 2],
}

/// Watson-Crick complement (U pairs with A; unknown -> N).
pub fn complement(b: char) -> char {
    match b.to_ascii_uppercase() {
        'A' => 'T',
        'T' | 'U' => 'A',
        'G' => 'C',
        'C' => 'G',
        _ => 'N',
    }
}

fn base_color(b: char, palette: RungPalette, theme: &BioTheme) -> String {
    match palette {
        // Okabe-Ito / Tol CVD-safe & grayscale-separated base colors:
        // A (#0072B2) vs T/U (#E69F00) and G (#882255) vs C (#56B4E9) all achieve
        // Protanopia, Deuteranopia, and Grayscale CIEDE2000 >> 12.
        RungPalette::Nucleotide => match b {
            'A' => "#0072B2".into(),
            'T' | 'U' => "#E69F00".into(),
            'G' => "#882255".into(),
            'C' => "#56B4E9".into(),
            _ => "#9AA0A6".into(),
        },
        RungPalette::Harmonized => match b {
            'A' => theme.primary(),
            'T' | 'U' => theme.primary_d1(),
            'G' => theme.secondary(),
            'C' => theme.secondary_d1(),
            _ => theme.ink(),
        },
        RungPalette::Mono => theme.ink(),
    }
}

/// Filled ribbon polygon: smooth left edge forward, smooth right edge back.
fn ribbon_path(left: &[Point], right: &[Point]) -> PathData {
    let mut d = PathData::catmull_rom(left, false);
    let mut back: Vec<Point> = right.to_vec();
    back.reverse();
    let r = PathData::catmull_rom(&back, false);
    for (i, c) in r.cmds.iter().enumerate() {
        match (i, c) {
            (0, PathCmd::M(p)) => {
                d.line_to(*p);
            }
            _ => d.cmds.push(*c),
        }
    }
    d.close();
    d
}

/// Build a B-DNA double helix along `spine`.
pub fn build_bdna(spine: &Spine, params: &DnaParams) -> BioResult<DnaHelix> {
    params.validate()?;
    let len = spine.length();
    let k = TAU / params.pitch;

    // world position + ribbon frame of strand `which` at s
    let strand_pt = |s: f64, which: u8| -> (Point, Vec2, f64) {
        let f = spine.frame_at(s);
        let phi = params.phase(s)
            + if which == 2 {
                params.groove_offset
            } else {
                0.0
            };
        let y = params.amplitude * phi.sin();
        let dy = params.amplitude * k * phi.cos();
        // d/ds [C + y N] = T (1 - kappa y) + y' N
        let dr = f.tangent * (1.0 - f.curvature * y) + f.normal * dy;
        let n = dr.hypot();
        let dir = if n > 1e-12 { dr / n } else { f.tangent };
        (f.pos + f.normal * y, Vec2::new(-dir.y, dir.x), phi.cos())
    };

    let mut cuts = vec![0.0];
    cuts.extend(params.depth_swaps(len));
    cuts.push(len);

    let mut segments = Vec::new();
    for w in cuts.windows(2) {
        let (a, b) = (w[0], w[1]);
        if b - a < 1e-6 {
            continue;
        }
        let mid = 0.5 * (a + b);
        let (_, z1, _, z2) = params.strand_offsets(mid);
        let front_strand = if z1 >= z2 { 1u8 } else { 2u8 };
        let n = (((b - a) / 2.0).ceil() as usize).max(6);
        for which in [1u8, 2u8] {
            let mut left = Vec::with_capacity(n + 1);
            let mut right = Vec::with_capacity(n + 1);
            for i in 0..=n {
                let s = a + (b - a) * i as f64 / n as f64;
                let (p, nrm, z) = strand_pt(s, which);
                let half = 0.5 * params.ribbon_width * (0.78 + 0.22 * z);
                left.push(p + nrm * half);
                right.push(p - nrm * half);
            }
            segments.push(StrandSegment {
                strand: which,
                front: which == front_strand,
                s0: a,
                s1: b,
                ribbon: ribbon_path(&left, &right),
            });
        }
    }

    let mut rungs = Vec::new();
    if params.rungs {
        let step = params.pitch / params.bp_per_turn;
        let seq: Vec<char> = params
            .sequence
            .as_deref()
            .unwrap_or("")
            .chars()
            .filter(|c| c.is_ascii_alphabetic())
            .map(|c| c.to_ascii_uppercase())
            .collect();
        let mut i = 0usize;
        let mut s = 0.5 * step;
        while s < len {
            let b1 = if seq.is_empty() {
                ['A', 'T', 'G', 'C', 'C', 'A', 'G', 'T', 'G', 'A', 'C'][i % 11]
            } else {
                seq[i % seq.len()]
            };
            let (p1, _, _) = strand_pt(s, 1);
            let (p2, _, _) = strand_pt(s, 2);
            rungs.push(Rung {
                s,
                p1,
                p2,
                base1: b1,
                base2: complement(b1),
            });
            i += 1;
            s += step;
        }
    }

    let crossings = params.crossings(len);
    let mut crossing_halos = Vec::with_capacity(crossings.len());
    if params.halo {
        let halo_half_span = (1.6 * params.ribbon_width).max(3.0);
        for &c in &crossings {
            let (_, z1, _, z2) = params.strand_offsets(c);
            let front_strand = if z1 >= z2 { 1u8 } else { 2u8 };
            let s0 = (c - halo_half_span).max(0.0);
            let s1 = (c + halo_half_span).min(len);
            if s1 - s0 < 1e-4 {
                continue;
            }
            let n = 6usize;
            let mut left = Vec::with_capacity(n + 1);
            let mut right = Vec::with_capacity(n + 1);
            for i in 0..=n {
                let s = s0 + (s1 - s0) * i as f64 / n as f64;
                let (p, nrm, z) = strand_pt(s, front_strand);
                let half = 0.5 * params.ribbon_width * (0.78 + 0.22 * z);
                left.push(p + nrm * half);
                right.push(p - nrm * half);
            }
            crossing_halos.push(ribbon_path(&left, &right));
        }
    }

    let f0 = spine.frame_at(0.0);
    let f1 = spine.frame_at(len);
    let (p1_s, _, _) = strand_pt(0.0, 1);
    let (p1_e, _, _) = strand_pt(len, 1);
    let (p2_s, _, _) = strand_pt(0.0, 2);
    let (p2_e, _, _) = strand_pt(len, 2);
    let strand_ends = [
        (p1_s, f0.tangent, p1_e, f1.tangent),
        (p2_s, f0.tangent, p2_e, f1.tangent),
    ];

    Ok(DnaHelix {
        params: params.clone(),
        length: len,
        segments,
        rungs,
        crossings,
        crossing_halos,
        strand_ends,
    })
}

impl DnaHelix {
    /// Layered render: back ribbons, non-degenerate rungs, localized crossing halos,
    /// front ribbons, and antiparallel `5′`/`3′` polarity labels.
    pub fn to_group(&self, theme: &BioTheme) -> Group {
        self.to_group_with_polarity(theme, true)
    }

    /// Layered render with explicit control over antiparallel `5′`/`3′` polarity annotations.
    pub fn to_group_with_polarity(&self, theme: &BioTheme, show_polarity: bool) -> Group {
        let mut g = Group::new("bio-dna");
        g.attr("data-bio-kind", "b-dna");
        g.attr(
            "data-bio-groove-offset-deg",
            format!("{:.1}", self.params.groove_offset.to_degrees()),
        );
        let fill = |strand: u8, front: bool| match (strand, front) {
            (1, true) => theme.primary(),
            (1, false) => theme.primary_d1(),
            (_, true) => theme.secondary(),
            (_, false) => theme.secondary_d1(),
        };
        for seg in self.segments.iter().filter(|s| !s.front) {
            let tok = format!("bio-dna-strand{}-back", seg.strand);
            g.push(Node::path(
                seg.ribbon.clone(),
                Style::fill_stroke(&fill(seg.strand, false), &theme.ink(), 1.0),
                &tok,
            ));
        }
        let min_rung_len = 1.2 * self.params.ribbon_width;
        for r in &self.rungs {
            let dist = (r.p1 - r.p2).hypot();
            let (y1, _, y2, _) = self.params.strand_offsets(r.s);
            // Skip degenerate crossing stubs and same-side rungs that do not span across the helix axis
            if dist < min_rung_len || y1 * y2 > 0.0 {
                continue;
            }
            let mid = r.p1.midpoint(r.p2);
            g.push(Node::line(
                r.p1,
                mid,
                Style::stroke(&base_color(r.base1, self.params.rung_palette, theme), 1.6),
                &format!("bio-dna-rung-{}", r.base1),
            ));
            g.push(Node::line(
                mid,
                r.p2,
                Style::stroke(&base_color(r.base2, self.params.rung_palette, theme), 1.6),
                &format!("bio-dna-rung-{}", r.base2),
            ));
        }
        if self.params.halo {
            for halo in &self.crossing_halos {
                g.push(Node::path(
                    halo.clone(),
                    Style::fill_stroke(&theme.canvas_hex(), &theme.canvas_hex(), 1.4 + 2.0).round(),
                    "bio-dna-halo",
                ));
            }
        }
        for seg in self.segments.iter().filter(|s| s.front) {
            let tok = format!("bio-dna-strand{}-front", seg.strand);
            g.push(Node::path(
                seg.ribbon.clone(),
                Style::fill_stroke(&fill(seg.strand, true), &theme.ink(), 1.4).round(),
                &tok,
            ));
        }
        if show_polarity && self.length > 2.0 * self.params.ribbon_width {
            let fs = (self.params.amplitude * 0.58).clamp(5.5, 11.0);
            let pad = (self.params.ribbon_width * 1.4).max(5.5);
            let (p1_s, t1_s, p1_e, t1_e) = self.strand_ends[0];
            let (p2_s, t2_s, p2_e, t2_e) = self.strand_ends[1];

            // Separate labels slightly if both strands terminate near a crossing
            let mut sep_s1 = p1_s - t1_s * pad;
            let mut sep_s2 = p2_s - t2_s * pad;
            if (sep_s1 - sep_s2).hypot() < fs * 0.9 {
                let n = Vec2::new(-t1_s.y, t1_s.x);
                sep_s1 += n * (0.55 * fs);
                sep_s2 -= n * (0.55 * fs);
            }
            let mut sep_e1 = p1_e + t1_e * pad;
            let mut sep_e2 = p2_e + t2_e * pad;
            if (sep_e1 - sep_e2).hypot() < fs * 0.9 {
                let n = Vec2::new(-t1_e.y, t1_e.x);
                sep_e1 += n * (0.55 * fs);
                sep_e2 -= n * (0.55 * fs);
            }

            for (pt, label, tok) in [
                (sep_s1, "5\u{2032}", "bio-dna-polarity-5p"),
                (sep_e1, "3\u{2032}", "bio-dna-polarity-3p"),
                (sep_s2, "3\u{2032}", "bio-dna-polarity-3p"),
                (sep_e2, "5\u{2032}", "bio-dna-polarity-5p"),
            ] {
                g.text(TextNode::new(pt.x, pt.y, label, fs, &theme.text_hex(), tok).bold());
            }
        }
        g
    }
}

/// Live B-DNA primitive.
#[derive(Debug, Clone)]
pub struct DnaSpec {
    pub spine: Spine,
    pub params: DnaParams,
}

impl BioPrimitive for DnaSpec {
    fn kind(&self) -> BioPrimitiveKind {
        BioPrimitiveKind::BDnaHelix
    }
    fn evaluate(&self, theme: &BioTheme) -> BioResult<Group> {
        let g = build_bdna(&self.spine, &self.params)?.to_group(theme);
        g.validate()?;
        Ok(g)
    }
    fn anchor_ports(&self) -> BioResult<Vec<AnchorPort>> {
        let l = self.spine.length();
        let mut v = Vec::new();
        for (id, s, sgn) in [("axis-start", 0.0, -1.0), ("axis-end", l, 1.0)] {
            let f = self.spine.frame_at(s);
            v.push(AnchorPort::new(
                id,
                f.pos.x,
                f.pos.y,
                f.tangent.x * sgn,
                f.tangent.y * sgn,
            ));
        }
        Ok(v)
    }
}

// ---------------------------------------------------------------------------
// RNA dot-bracket stem-loops
// ---------------------------------------------------------------------------

/// Parse dot-bracket notation into a partner table (`pairs[i] = Some(j)`).
pub fn parse_dot_bracket(db: &str) -> BioResult<Vec<Option<usize>>> {
    let chars: Vec<char> = db.trim().chars().collect();
    let mut pairs = vec![None; chars.len()];
    let mut stack = Vec::new();
    for (i, c) in chars.iter().enumerate() {
        match c {
            '(' => stack.push(i),
            ')' => {
                let j = stack
                    .pop()
                    .ok_or_else(|| BioGeometryError::Parse(format!("unmatched ')' at {i}")))?;
                pairs[i] = Some(j);
                pairs[j] = Some(i);
            }
            '.' | ':' | ',' | '_' | '-' => {}
            other => {
                return Err(BioGeometryError::Parse(format!(
                    "invalid dot-bracket char '{other}' at {i}"
                )))
            }
        }
    }
    if let Some(i) = stack.pop() {
        return Err(BioGeometryError::Parse(format!("unmatched '(' at {i}")));
    }
    Ok(pairs)
}

/// Stem-loop layout parameters.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RnaParams {
    /// Nucleotide pitch along a rail `d_nt`.
    pub nt_pitch: f64,
    /// Rail separation `d_stem`.
    pub stem_width: f64,
    /// Position of the 5' side of the outermost base pair.
    pub origin_x: f64,
    pub origin_y: f64,
    /// Stem axis rotation in degrees (0 = loop points up, SVG y-down).
    pub rotation_deg: f64,
    pub show_letters: bool,
}

impl Default for RnaParams {
    fn default() -> Self {
        RnaParams {
            nt_pitch: 5.5,
            stem_width: 14.0,
            origin_x: 0.0,
            origin_y: 0.0,
            rotation_deg: 0.0,
            show_letters: false,
        }
    }
}

/// Evaluated RNA stem-loop.
#[derive(Debug, Clone)]
pub struct RnaHairpin {
    pub structure: String,
    pub sequence: Vec<char>,
    /// World position of every nucleotide, 5' -> 3'.
    pub positions: Vec<Point>,
    /// Outward unit normal per nucleotide (for anchor ports / annotations).
    pub normals: Vec<Vec2>,
    pub pairs: Vec<(usize, usize)>,
    /// Apical loop circle (center, radius), world coordinates; `None` for ssRNA.
    pub loop_circle: Option<(Point, f64)>,
    pub params: RnaParams,
}

/// Lay out a single-branch stem-loop (stems, bulges, internal loops, one apical loop).
/// Multi-branch structures return [`BioGeometryError::UnsupportedTopology`].
pub fn build_hairpin(
    structure: &str,
    sequence: Option<&str>,
    params: &RnaParams,
) -> BioResult<RnaHairpin> {
    let pairs = parse_dot_bracket(structure)?;
    let n = pairs.len();
    if !(params.nt_pitch.is_finite()
        && params.nt_pitch > 0.0
        && params.stem_width.is_finite()
        && params.stem_width > 0.0)
    {
        return Err(BioGeometryError::InvalidParameter(
            "nt_pitch and stem_width must be > 0".into(),
        ));
    }
    for v in [params.origin_x, params.origin_y, params.rotation_deg] {
        if !v.is_finite() {
            return Err(BioGeometryError::InvalidParameter(
                "RNA origin/rotation must be finite".into(),
            ));
        }
    }
    let seq: Vec<char> = match sequence {
        Some(s) => {
            let v: Vec<char> = s
                .chars()
                .filter(|c| !c.is_whitespace())
                .map(|c| c.to_ascii_uppercase())
                .collect();
            if v.len() != n {
                return Err(BioGeometryError::InvalidParameter(format!(
                    "sequence length {} != structure length {n}",
                    v.len()
                )));
            }
            v
        }
        None => vec!['N'; n],
    };
    let Some(i0) = pairs.iter().position(|p| p.is_some()) else {
        // all-unpaired structure: straight ssRNA from the origin along the rotation axis
        let rot = params.rotation_deg.to_radians();
        let (dir, nrm) = (
            Vec2::new(rot.cos(), rot.sin()),
            Vec2::new(-rot.sin(), rot.cos()),
        );
        let o = Point::new(params.origin_x, params.origin_y);
        return Ok(RnaHairpin {
            structure: structure.trim().to_string(),
            sequence: seq,
            positions: (0..n)
                .map(|i| o + dir * (i as f64 * params.nt_pitch))
                .collect(),
            normals: vec![-nrm; n],
            pairs: Vec::new(),
            loop_circle: None,
            params: params.clone(),
        });
    };
    let j0 = pairs[i0].unwrap();
    if pairs[j0 + 1..].iter().any(|p| p.is_some()) {
        return Err(BioGeometryError::UnsupportedTopology(
            "multiple stems / branches".into(),
        ));
    }

    // walk the stem inward
    let mut chain = vec![(i0, j0)];
    loop {
        let (i, j) = *chain.last().unwrap();
        let inner: Vec<usize> = (i + 1..j).filter(|&x| pairs[x].is_some()).collect();
        if inner.is_empty() {
            break;
        }
        let ni = inner[0];
        let nj = pairs[ni].unwrap();
        if nj != *inner.last().unwrap() {
            return Err(BioGeometryError::UnsupportedTopology(
                "multi-branch loop".into(),
            ));
        }
        chain.push((ni, nj));
    }

    let d = params.stem_width;
    let pitch = params.nt_pitch;
    let mut local = vec![Point::ZERO; n];
    let mut normals = vec![Vec2::new(1.0, 0.0); n];
    let mut y = 0.0;
    local[i0] = Point::new(-d / 2.0, 0.0);
    local[j0] = Point::new(d / 2.0, 0.0);
    normals[i0] = Vec2::new(-1.0, 0.0);
    normals[j0] = Vec2::new(1.0, 0.0);
    for w in chain.windows(2) {
        let ((i, j), (ni, nj)) = (w[0], w[1]);
        let a = ni - i - 1;
        let b = j - nj - 1;
        let dy = pitch * (a.max(b) + 1) as f64;
        for (count, side, idx0) in [(a, -1.0, i), (b, 1.0, nj)] {
            let amp = 0.6 * pitch * (count as f64).sqrt();
            for k in 1..=count {
                let f = k as f64 / (count + 1) as f64;
                // left side runs upward from i; right side runs downward from nj
                let (fy, idx) = if side < 0.0 {
                    (f, idx0 + k)
                } else {
                    (1.0 - f, idx0 + k)
                };
                local[idx] = Point::new(side * (d / 2.0 + amp * (PI * fy).sin()), y - dy * fy);
                normals[idx] = Vec2::new(side, 0.0);
            }
        }
        y -= dy;
        local[ni] = Point::new(-d / 2.0, y);
        local[nj] = Point::new(d / 2.0, y);
        normals[ni] = Vec2::new(-1.0, 0.0);
        normals[nj] = Vec2::new(1.0, 0.0);
    }

    // apical loop
    let (ti, tj) = *chain.last().unwrap();
    let nl = tj - ti - 1;
    if nl == 0 {
        return Err(BioGeometryError::UnsupportedTopology(
            "apical loop needs >= 1 unpaired base".into(),
        ));
    }
    let r = ((nl + 1) as f64 * pitch / TAU).max(0.65 * d);
    let cy = y - (r * r - (d / 2.0) * (d / 2.0)).max(0.0).sqrt();
    let center = Point::new(0.0, cy);
    let th_l = (y - cy).atan2(-d / 2.0);
    let th_r = (y - cy).atan2(d / 2.0) + TAU;
    for k in 1..=nl {
        let th = th_l + (th_r - th_l) * k as f64 / (nl + 1) as f64;
        local[ti + k] = Point::new(r * th.cos(), cy + r * th.sin());
        normals[ti + k] = Vec2::new(th.cos(), th.sin());
    }
    // dangling tails
    for t in 0..i0 {
        let kk = (i0 - t) as f64;
        local[t] = Point::new(-d / 2.0 - 0.35 * pitch * kk, pitch * kk);
        normals[t] = Vec2::new(-1.0, 0.0);
    }
    for t in j0 + 1..n {
        let kk = (t - j0) as f64;
        local[t] = Point::new(d / 2.0 + 0.35 * pitch * kk, pitch * kk);
        normals[t] = Vec2::new(1.0, 0.0);
    }

    let rot = params.rotation_deg.to_radians();
    let (sn, cs) = rot.sin_cos();
    let origin = Point::new(params.origin_x + d / 2.0, params.origin_y);
    let xf = |p: Point| {
        Point::new(
            origin.x + p.x * cs - p.y * sn,
            origin.y + p.x * sn + p.y * cs,
        )
    };
    let xv = |v: Vec2| Vec2::new(v.x * cs - v.y * sn, v.x * sn + v.y * cs);

    Ok(RnaHairpin {
        structure: structure.trim().to_string(),
        sequence: seq,
        positions: local.iter().map(|p| xf(*p)).collect(),
        normals: normals.iter().map(|v| xv(*v)).collect(),
        pairs: chain
            .iter()
            .copied()
            .chain(
                (0..n)
                    .filter_map(|i| pairs[i].filter(|&j| j > i).map(|j| (i, j)))
                    .filter(|p| !chain.contains(p)),
            )
            .collect(),
        loop_circle: Some((xf(center), r)),
        params: params.clone(),
    })
}

/// Single-stranded DNA/RNA laid along an arbitrary spine at `nt_pitch` arc-length spacing.
pub fn build_ssrna_along(
    spine: &Spine,
    sequence: &str,
    params: &RnaParams,
) -> BioResult<RnaHairpin> {
    if !(params.nt_pitch.is_finite() && params.nt_pitch > 0.0) {
        return Err(BioGeometryError::InvalidParameter(
            "nt_pitch must be > 0".into(),
        ));
    }
    let seq: Vec<char> = sequence
        .chars()
        .filter(|c| c.is_ascii_alphabetic())
        .map(|c| c.to_ascii_uppercase())
        .collect();
    if seq.is_empty() {
        return Err(BioGeometryError::InvalidParameter("empty sequence".into()));
    }
    let max_n = (spine.length() / params.nt_pitch).floor() as usize + 1;
    if seq.len() > max_n {
        return Err(BioGeometryError::InvalidParameter(format!(
            "{} nt need {:.1} px of spine, only {:.1} available",
            seq.len(),
            (seq.len() - 1) as f64 * params.nt_pitch,
            spine.length()
        )));
    }
    let frames: Vec<_> = (0..seq.len())
        .map(|i| spine.frame_at(i as f64 * params.nt_pitch))
        .collect();
    Ok(RnaHairpin {
        structure: ".".repeat(seq.len()),
        positions: frames.iter().map(|f| f.pos).collect(),
        normals: frames.iter().map(|f| -f.normal).collect(),
        sequence: seq,
        pairs: Vec::new(),
        loop_circle: None,
        params: params.clone(),
    })
}

/// Number of rung dashes for a base pair: 3 for G-C, 2 for A-U/A-T, 1 (dot) for G-U wobble.
pub fn pair_bond_count(a: char, b: char) -> usize {
    let mut p = [a.to_ascii_uppercase(), b.to_ascii_uppercase()];
    p.sort_unstable();
    match (p[0], p[1]) {
        ('C', 'G') => 3,
        ('A', 'U') | ('A', 'T') => 2,
        ('G', 'U') | ('G', 'T') => 1,
        _ => 2,
    }
}

impl RnaHairpin {
    pub fn to_group(&self, theme: &BioTheme) -> Group {
        let mut g = Group::new("bio-rna");
        g.attr("data-bio-kind", "rna-stem-loop");
        g.attr("data-bio-structure", self.structure.clone());
        let nt_r = 0.36 * self.params.nt_pitch;
        for &(i, j) in &self.pairs {
            let (a, b) = (self.positions[i], self.positions[j]);
            let dir = b - a;
            let dl = dir.hypot();
            if dl < 2.0 * nt_r + 1e-6 {
                continue;
            }
            let u = dir / dl;
            let (pa, pb) = (a + u * (nt_r + 0.6), b - u * (nt_r + 0.6));
            let bonds = if self.sequence[i] == 'N' {
                2
            } else {
                pair_bond_count(self.sequence[i], self.sequence[j])
            };
            if bonds == 1 {
                g.push(Node::circle(
                    pa.midpoint(pb),
                    0.9,
                    Style::fill(&theme.ink()),
                    "bio-rna-pair-wobble",
                ));
            } else {
                let span = (pb - pa).hypot();
                let gap = span * 0.12;
                let dash = (span - gap * (bonds - 1) as f64) / bonds as f64;
                for k in 0..bonds {
                    let t0 = k as f64 * (dash + gap);
                    g.push(Node::line(
                        pa + u * t0,
                        pa + u * (t0 + dash),
                        Style::stroke(&theme.ink(), 1.0).round(),
                        &format!("bio-rna-pair-{bonds}"),
                    ));
                }
            }
        }
        g.push(Node::path(
            PathData::catmull_rom(&self.positions, false),
            Style::stroke(&theme.ink(), 1.4).round(),
            "bio-rna-backbone",
        ));
        for (i, p) in self.positions.iter().enumerate() {
            let paired = self.pairs.iter().any(|&(a, b)| a == i || b == i);
            let fill = if paired {
                theme.primary()
            } else {
                theme.secondary()
            };
            g.push(Node::circle(
                *p,
                nt_r,
                Style::fill_stroke(&fill, &theme.ink(), 0.6),
                "bio-rna-nt",
            ));
            if self.params.show_letters && self.sequence[i] != 'N' {
                g.text(TextNode::new(
                    p.x,
                    p.y,
                    self.sequence[i].to_string(),
                    nt_r * 1.3,
                    &theme.text_hex(),
                    "bio-rna-nt-label",
                ));
            }
        }
        if let (Some(first), Some(last)) = (self.positions.first(), self.positions.last()) {
            let n0 = self.normals[0];
            let nl = self.normals[self.normals.len() - 1];
            g.text(TextNode::new(
                first.x + n0.x * 7.0,
                first.y + n0.y * 7.0 + 4.0,
                "5\u{2032}",
                6.0,
                &theme.text_hex(),
                "bio-rna-5prime",
            ));
            g.text(TextNode::new(
                last.x + nl.x * 7.0,
                last.y + nl.y * 7.0 + 4.0,
                "3\u{2032}",
                6.0,
                &theme.text_hex(),
                "bio-rna-3prime",
            ));
        }
        g
    }

    /// Anchor ports at every nucleotide index (`nt-<i>`).
    pub fn ports(&self) -> Vec<AnchorPort> {
        self.positions
            .iter()
            .zip(&self.normals)
            .enumerate()
            .map(|(i, (p, n))| AnchorPort::new(format!("nt-{i}"), p.x, p.y, n.x, n.y))
            .collect()
    }
}

// ---------------------------------------------------------------------------
// Linear gene / plasmid track
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FeatureKind {
    Promoter,
    Cds,
    Terminator,
    Origin,
    Rbs,
    Generic,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Strand {
    Forward,
    Reverse,
    None,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GeneFeature {
    pub name: String,
    pub start_bp: u64,
    pub end_bp: u64,
    pub kind: FeatureKind,
    pub strand: Strand,
    pub color: Option<Rgb>,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct GeneTrackSpec {
    pub total_bp: u64,
    pub width_px: f64,
    pub x: f64,
    pub y: f64,
    pub track_height: f64,
    pub features: Vec<GeneFeature>,
    /// Ruler tick spacing in bp; `None` picks a 1-2-5 step giving ~5 ticks.
    pub tick_every_bp: Option<u64>,
}

/// 1-2-5 "nice" step >= `raw`.
pub fn nice_step(raw: f64) -> f64 {
    if !(raw.is_finite() && raw > 0.0) {
        return 1.0;
    }
    let e = 10f64.powf(raw.log10().floor());
    for m in [1.0, 2.0, 5.0, 10.0] {
        if m * e >= raw - 1e-9 * e {
            return m * e;
        }
    }
    10.0 * e
}

fn bp_label(bp: u64) -> String {
    if bp >= 1000 {
        let kb = bp as f64 / 1000.0;
        let s = format!("{kb:.1}");
        format!("{} kb", s.trim_end_matches(".0"))
    } else {
        format!("{bp} bp")
    }
}

/// Render a linear gene / plasmid map.
pub fn build_gene_track(spec: &GeneTrackSpec, theme: &BioTheme) -> BioResult<Group> {
    if spec.total_bp == 0
        || !(spec.width_px.is_finite() && spec.width_px > 0.0)
        || !spec.track_height.is_finite()
    {
        return Err(BioGeometryError::InvalidParameter(
            "gene track needs total_bp > 0 and width_px > 0".into(),
        ));
    }
    let scale = spec.width_px / spec.total_bp as f64;
    let xb = |bp: u64| spec.x + bp.min(spec.total_bp) as f64 * scale;
    let y = spec.y;
    let h = spec.track_height.max(4.0);
    let ink = theme.ink();
    let mut g = Group::new("bio-gene-track");
    g.attr("data-bio-kind", "gene-track");
    g.push(Node::line(
        Point::new(spec.x, y),
        Point::new(spec.x + spec.width_px, y),
        Style::stroke(&ink, 1.6),
        "bio-gene-backbone",
    ));

    let step = spec
        .tick_every_bp
        .map(|v| v.max(1) as f64)
        .unwrap_or_else(|| nice_step(spec.total_bp as f64 / 5.0));
    let mut t = 0.0;
    while t <= spec.total_bp as f64 + 1e-9 {
        let x = spec.x + t * scale;
        g.push(Node::line(
            Point::new(x, y + h * 0.9),
            Point::new(x, y + h * 0.9 + 3.0),
            Style::stroke(&ink, 0.8),
            "bio-gene-tick",
        ));
        g.text(TextNode::new(
            x,
            y + h * 0.9 + 9.0,
            bp_label(t as u64),
            6.0,
            &theme.text_hex(),
            "bio-gene-tick-label",
        ));
        t += step;
    }

    for (idx, f) in spec.features.iter().enumerate() {
        if f.end_bp < f.start_bp || f.start_bp > spec.total_bp {
            return Err(BioGeometryError::InvalidParameter(format!(
                "feature '{}' has an invalid range",
                f.name
            )));
        }
        let (x0, x1) = (xb(f.start_bp), xb(f.end_bp));
        let color = f
            .color
            .map(|c| c.to_hex())
            .unwrap_or_else(|| Colormap::NaturePastel.category(idx).to_hex());
        let rev = f.strand == Strand::Reverse;
        let label_above = idx % 2 == 0;
        let tok = match f.kind {
            FeatureKind::Promoter => "bio-gene-promoter",
            FeatureKind::Cds => "bio-gene-cds",
            FeatureKind::Terminator => "bio-gene-terminator",
            FeatureKind::Origin => "bio-gene-origin",
            FeatureKind::Rbs => "bio-gene-rbs",
            FeatureKind::Generic => "bio-gene-feature",
        };
        let mut fg = Group::new(tok);
        fg.attr("data-bio-feature", f.name.clone());
        match f.kind {
            FeatureKind::Cds | FeatureKind::Generic => {
                let w = (x1 - x0).max(1.0);
                let head = if f.kind == FeatureKind::Cds && f.strand != Strand::None {
                    (0.4 * w).min(h * 0.6)
                } else {
                    0.0
                };
                let (top, bot) = (y - h / 2.0, y + h / 2.0);
                let pts = if rev {
                    vec![
                        Point::new(x0, y),
                        Point::new(x0 + head, top),
                        Point::new(x1, top),
                        Point::new(x1, bot),
                        Point::new(x0 + head, bot),
                    ]
                } else {
                    vec![
                        Point::new(x0, top),
                        Point::new(x1 - head, top),
                        Point::new(x1, y),
                        Point::new(x1 - head, bot),
                        Point::new(x0, bot),
                    ]
                };
                fg.push(Node::path(
                    PathData::polyline(&pts, true),
                    Style::fill_stroke(&color, &ink, 1.0),
                    tok,
                ));
            }
            FeatureKind::Promoter => {
                let dir = if rev { -1.0 } else { 1.0 };
                let xs = if rev { x1 } else { x0 };
                let top = y - h * 1.1;
                let tip = Point::new(xs + dir * h.max(10.0), top);
                let mut d = PathData::new();
                d.move_to(Point::new(xs, y))
                    .line_to(Point::new(xs, top))
                    .line_to(tip);
                fg.push(Node::path(d, Style::stroke(&ink, 1.4).round(), tok));
                let head = PathData::polyline(
                    &[
                        Point::new(tip.x, tip.y - 3.0),
                        Point::new(tip.x + dir * 4.5, tip.y),
                        Point::new(tip.x, tip.y + 3.0),
                    ],
                    true,
                );
                fg.push(Node::path(
                    head,
                    Style::fill(&ink),
                    "bio-gene-promoter-head",
                ));
            }
            FeatureKind::Terminator => {
                let xm = 0.5 * (x0 + x1);
                let top = y - h * 1.1;
                fg.push(Node::line(
                    Point::new(xm, y),
                    Point::new(xm, top),
                    Style::stroke(&ink, 1.4),
                    tok,
                ));
                fg.push(Node::line(
                    Point::new(xm - 5.0, top),
                    Point::new(xm + 5.0, top),
                    Style::stroke(&ink, 1.8),
                    tok,
                ));
            }
            FeatureKind::Origin => {
                let xm = 0.5 * (x0 + x1);
                fg.push(Node::circle(
                    Point::new(xm, y),
                    h * 0.38,
                    Style::fill_stroke(&theme.canvas_hex(), &ink, 1.2),
                    tok,
                ));
            }
            FeatureKind::Rbs => {
                let xm = 0.5 * (x0 + x1);
                let rr = h * 0.4;
                let mut d = PathData::new();
                d.move_to(Point::new(xm - rr, y))
                    .cubic_to(
                        Point::new(xm - rr, y - rr * 1.33),
                        Point::new(xm + rr, y - rr * 1.33),
                        Point::new(xm + rr, y),
                    )
                    .close();
                fg.push(Node::path(d, Style::fill_stroke(&color, &ink, 1.0), tok));
            }
        }
        let xm = 0.5 * (x0 + x1);
        let ly = if label_above {
            y - h * 1.1 - 6.0
        } else {
            y + h * 0.9 + 18.0
        };
        fg.text(
            TextNode::new(
                xm,
                ly,
                f.name.clone(),
                7.0,
                &theme.text_hex(),
                "bio-gene-label",
            )
            .anchor(TextAnchor::Middle),
        );
        g.push_group(fg);
    }
    g.validate()?;
    Ok(g)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn complement_and_bonds() {
        assert_eq!(complement('a'), 'T');
        assert_eq!(complement('U'), 'A');
        assert_eq!(pair_bond_count('G', 'C'), 3);
        assert_eq!(pair_bond_count('U', 'A'), 2);
        assert_eq!(pair_bond_count('U', 'G'), 1);
    }

    #[test]
    fn nice_steps() {
        assert_eq!(nice_step(130.0), 200.0);
        assert_eq!(nice_step(1000.0), 1000.0);
        assert_eq!(nice_step(0.3), 0.5);
    }
}
