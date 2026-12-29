//! Pure-Rust 3D-to-2D PDB / mmCIF / AlphaFold Molecular Vector Projector.
//!
//! Zero external geometry or parsing crates beyond `figsmith-bio`'s existing
//! dependencies (`kurbo`, `serde`, `thiserror`), compiles cleanly for both native
//! targets and `wasm32-unknown-unknown`.
//!
//! # Pipeline
//! 1. [`parser`]: zero-copy PDB & mmCIF parser with altloc/insertion-code handling,
//!    bounding-sphere centering, and bounded safety caps.
//! 2. [`dssp`]: pure-Rust Kabsch–Sander DSSP-lite backbone H-bond assignment
//!    (automatic fallback when header `HELIX`/`SHEET` records are absent, e.g. AlphaFold).
//! 3. [`ribbon`]: quaternion 3D rotation, carbonyl-locked Bishop parallel-transport
//!    ribbon frames, Catmull-Rom subdivision, exact 2D ribbon crossing visibility
//!    splitting + topological zero-Z-inversion painter's sorting, and residue-pinned
//!    [`ResidueAnchorPort`]s.
//! 4. [`goodsell`]: David Goodsell space-filling Van der Waals molecular-illustration
//!    engine with analytical disk-occlusion outlines, soft Oklab depth fogging, and
//!    dark editorial ink silhouettes.

pub mod dssp;
pub mod goodsell;
pub mod parser;
pub mod ribbon;

#[cfg(test)]
mod tests;

use kurbo::BezPath;
use serde::{Deserialize, Serialize};
use thiserror::Error;

use crate::color::BioTheme;
use crate::svg_emit::{emit_svg_document, Group, Node, PathData, Style};
use crate::{AnchorPort, BioResult};

pub use dssp::{assign_dssp, hbond_energy, DSSP_COUPLING, HBOND_ENERGY_CUTOFF};
pub use parser::{
    detect_format, parse_structure, Atom, Chain, Element, HeaderSsSpan, PolymerKind, Residue,
    SecondaryStructure, Structure, StructureFormat, MAX_ATOMS, MAX_HEADER_SS, MAX_INPUT_BYTES,
    MAX_RESIDUES,
};
pub use ribbon::{
    apply_depth_fog, kyte_doolittle_unit, plddt_color_and_band, residue_base_color,
    PLDDT_CONFIDENT, PLDDT_LOW, PLDDT_VERY_HIGH, PLDDT_VERY_LOW,
};

/// Errors produced by protein parsing or 3D-to-2D vector projection.
#[derive(Debug, Clone, PartialEq, Error)]
pub enum ProteinError {
    #[error("empty structure input")]
    EmptyInput,
    #[error("malformed structure record: {0}")]
    MalformedRecord(String),
    #[error("structure contains no atoms")]
    NoAtoms,
    #[error("structure contains no valid polypeptide C-alpha backbone")]
    NoBackbone,
    #[error("safety limit exceeded for {kind} (max {limit})")]
    LimitExceeded { kind: &'static str, limit: usize },
    #[error("invalid viewport dimensions ({width_mm} x {height_mm} mm)")]
    InvalidViewport { width_mm: f64, height_mm: f64 },
    #[error("invalid camera projection: {0}")]
    InvalidCamera(String),
    #[error("non-finite value in {0}")]
    NonFinite(String),
}

/// Molecular vector rendering style.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProteinRenderStyle {
    /// Richardson / MolScript cartoon ribbon (alpha-helices, tapered beta-strands, smooth coils).
    #[default]
    CartoonRibbon,
    /// David Goodsell space-filling Van der Waals spheres with analytical ink silhouettes.
    GoodsellSilhouette,
    /// Smooth C-alpha backbone tube.
    BackboneTube,
    /// Solvent-accessible Fibonacci-sphere surface dots.
    SurfaceDots,
}

/// Residue / atom coloring scheme.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProteinColorMode {
    /// Editorial secondary structure palette (alpha-helix, 3_10, beta-strand, coil).
    #[default]
    SecondaryStructure,
    /// Official AlphaFold DB 4-band pLDDT confidence coloring (`#0053D6`, `#65CBF3`, `#FFDB13`, `#FF7D45`).
    AlphaFoldPlddt,
    /// Per-chain categorical coloring (Nature Pastel or Okabe-Ito CVD-safe).
    Chain,
    /// Kyte–Doolittle hydropathy continuous colormap.
    Hydrophobicity,
    /// Neutral editorial slate monochrome.
    Monochrome,
}

/// 3D camera orientation and projection settings.
///
/// `quat` is a Hamilton quaternion `[w, x, y, z]` (identity `[1.0, 0.0, 0.0, 0.0]`).
/// `zoom` scales the fitted projection (`1.0` fits inside viewport margins).
/// `perspective` in `[0.0, 0.85]` controls foreshortening (`0.0` = orthographic).
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct CameraProjection {
    pub quat: [f64; 4],
    pub zoom: f64,
    pub perspective: f64,
}

impl Default for CameraProjection {
    fn default() -> Self {
        Self::identity()
    }
}

impl CameraProjection {
    /// Orthographic identity view (`+X` right, `+Y` up, `+Z` toward viewer).
    pub const fn identity() -> Self {
        Self {
            quat: [1.0, 0.0, 0.0, 0.0],
            zoom: 1.0,
            perspective: 0.0,
        }
    }

    /// Construct from rotation axis and angle in radians.
    pub fn from_axis_angle(axis: [f64; 3], angle_rad: f64) -> Self {
        let len = (axis[0] * axis[0] + axis[1] * axis[1] + axis[2] * axis[2]).sqrt();
        let (ax, ay, az) = if len > 1e-12 && len.is_finite() {
            (axis[0] / len, axis[1] / len, axis[2] / len)
        } else {
            (0.0, 1.0, 0.0)
        };
        let (s, c) = (0.5 * angle_rad).sin_cos();
        Self {
            quat: [c, ax * s, ay * s, az * s],
            zoom: 1.0,
            perspective: 0.0,
        }
    }

    /// Construct from extrinsic XYZ (intrinsic ZYX) Euler angles in radians (`q_z * q_y * q_x`).
    pub fn from_euler_xyz(rx: f64, ry: f64, rz: f64) -> Self {
        let (sx, cx) = (0.5 * rx).sin_cos();
        let (sy, cy) = (0.5 * ry).sin_cos();
        let (sz, cz) = (0.5 * rz).sin_cos();
        Self {
            quat: [
                cx * cy * cz + sx * sy * sz,
                sx * cy * cz - cx * sy * sz,
                cx * sy * cz + sx * cy * sz,
                cx * cy * sz - sx * sy * cz,
            ],
            zoom: 1.0,
            perspective: 0.0,
        }
    }

    /// Return a copy with updated `zoom`.
    pub const fn with_zoom(mut self, zoom: f64) -> Self {
        self.zoom = zoom;
        self
    }

    /// Return a copy with updated `perspective` strength (`0.0..=0.85`).
    pub const fn with_perspective(mut self, perspective: f64) -> Self {
        self.perspective = perspective;
        self
    }
}

/// Complete specification for projecting a 3D protein structure to 2D vector art.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProteinSpec {
    /// Raw PDB or mmCIF text.
    pub source: String,
    /// Optional explicit format hint; auto-detected when `None`.
    pub format: Option<StructureFormat>,
    /// Visual rendering style.
    pub style: ProteinRenderStyle,
    /// Residue / atomic color mode.
    pub color_mode: ProteinColorMode,
    /// 3D camera orientation and perspective settings.
    pub camera: CameraProjection,
    /// Residue anchor selectors to project (e.g. `"A:ARG175"`, `"A:175"`, `"175"`).
    pub anchor_queries: Vec<String>,
    /// Include `HETATM` ligands/cofactors (used in Goodsell and SurfaceDots styles).
    pub include_hetatm: bool,
    /// Use CVD-safe palettes (Okabe-Ito / Viridis) where applicable.
    pub cvd_safe: bool,
    /// Optional Oklab depth-fogging strength in `[0.0, 0.85]` (uses style default when `None`).
    pub depth_fog: Option<f64>,
    /// Catmull-Rom backbone subdivision samples per residue (clamped to `2..=16`, default `6`).
    pub subdivisions: usize,
    /// Viewport padding margin fraction (default `0.08`).
    pub margin_fraction: f64,
}

impl ProteinSpec {
    /// Create a default `CartoonRibbon` specification for raw PDB/mmCIF text.
    pub fn new(source: impl Into<String>) -> Self {
        Self {
            source: source.into(),
            format: None,
            style: ProteinRenderStyle::CartoonRibbon,
            color_mode: ProteinColorMode::SecondaryStructure,
            camera: CameraProjection::identity(),
            anchor_queries: Vec::new(),
            include_hetatm: false,
            cvd_safe: false,
            depth_fog: None,
            subdivisions: 6,
            margin_fraction: 0.08,
        }
    }

    pub fn with_style(mut self, style: ProteinRenderStyle) -> Self {
        self.style = style;
        self
    }

    pub fn with_color_mode(mut self, mode: ProteinColorMode) -> Self {
        self.color_mode = mode;
        self
    }

    pub fn with_camera(mut self, camera: CameraProjection) -> Self {
        self.camera = camera;
        self
    }

    pub fn with_anchors<I, S>(mut self, queries: I) -> Self
    where
        I: IntoIterator<Item = S>,
        S: Into<String>,
    {
        self.anchor_queries = queries.into_iter().map(Into::into).collect();
        self
    }

    pub fn with_depth_fog(mut self, fog: f64) -> Self {
        self.depth_fog = Some(fog);
        self
    }

    pub fn with_include_hetatm(mut self, include: bool) -> Self {
        self.include_hetatm = include;
        self
    }

    pub fn with_cvd_safe(mut self, cvd_safe: bool) -> Self {
        self.cvd_safe = cvd_safe;
        self
    }
}

/// One projected 2D vector shape in viewport millimeter coordinates (sorted back-to-front).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProteinVectorShape {
    /// Vector path in viewport millimeter coordinates.
    pub path: BezPath,
    /// Deterministic 3-decimal SVG `d` string.
    pub svg_d: String,
    /// Optional fill hex color (`#RRGGBB`).
    pub fill: Option<String>,
    /// Fill opacity in `[0, 1]`.
    pub fill_opacity: f64,
    /// Optional stroke hex color (`#RRGGBB`).
    pub stroke: Option<String>,
    /// Stroke width in mm.
    pub stroke_width_mm: f64,
    /// Camera-space Z depth (larger = closer to viewer).
    pub z_depth: f64,
    /// Semantic token for FigSmith styling / Illustrator layer grouping.
    pub token: String,
    /// Source chain identifier, if applicable.
    pub chain_id: Option<String>,
    /// Source residue sequence number, if applicable.
    pub residue_seq: Option<i32>,
}

/// Residue-pinned 2D anchor port for magnetic callouts, domain brackets, and annotations.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResidueAnchorPort {
    /// Canonical residue label (e.g. `"A:ARG175"`).
    pub id: String,
    /// Original query string that matched this residue.
    pub query: String,
    pub chain_id: String,
    pub residue_name: String,
    pub residue_seq: i32,
    pub insertion_code: Option<char>,
    pub x_mm: f64,
    pub y_mm: f64,
    /// Camera-space Z depth (larger = closer to viewer).
    pub z_depth: f64,
    /// True if another part of the projected molecule covers this residue in front.
    pub occluded: bool,
    /// Unit outward 2D normal `[nx, ny]` in viewport mm coordinates.
    pub normal_2d: [f64; 2],
    /// Residue C-alpha B-factor / pLDDT score.
    pub b_factor: f64,
    /// Assigned secondary structure.
    pub secondary_structure: SecondaryStructure,
}

impl ResidueAnchorPort {
    /// Convert to a crate-wide [`AnchorPort`] for magnetic connector routing.
    pub fn to_anchor_port(&self) -> AnchorPort {
        AnchorPort::new(
            self.id.clone(),
            self.x_mm,
            self.y_mm,
            self.normal_2d[0],
            self.normal_2d[1],
        )
    }
}

/// Summary statistics and structural telemetry for a projected protein.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProteinStats {
    pub format: StructureFormat,
    pub atom_count: usize,
    pub residue_count: usize,
    pub chain_count: usize,
    pub helix_residues: usize,
    pub strand_residues: usize,
    pub coil_residues: usize,
    pub dssp_computed: bool,
    pub shape_count: usize,
    pub crossing_splits: usize,
    pub bounding_radius_angstrom: f64,
    pub mean_bfactor: f64,
    /// Residue counts in AlphaFold pLDDT bands `[>=90, 70..90, 50..70, <50]`.
    pub plddt_band_counts: [usize; 4],
}

/// Result of projecting a 3D protein structure into 2D vector geometry.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ProjectedProtein {
    pub paths: Vec<ProteinVectorShape>,
    pub ports: Vec<ResidueAnchorPort>,
    pub stats: ProteinStats,
}

impl ProjectedProtein {
    /// Convert projected shapes into a deterministic [`crate::svg_emit::Group`].
    pub fn to_svg_group(&self, _theme: &BioTheme) -> Group {
        let mut g = Group::new("protein.structure");
        for shape in &self.paths {
            let d = PathData::from_bez(&shape.path);
            let mut style = Style::default().round();
            match &shape.fill {
                Some(f) => {
                    style.fill = Some(f.clone());
                    if (shape.fill_opacity - 1.0).abs() > 1e-3 {
                        style.fill_opacity = Some(shape.fill_opacity);
                    }
                }
                None => {
                    style.fill = Some("none".to_string());
                }
            }
            if let Some(s) = &shape.stroke {
                if shape.stroke_width_mm > 0.0 {
                    style.stroke = Some(s.clone());
                    style.stroke_width = Some(shape.stroke_width_mm);
                }
            }
            g.push(Node::path(d, style, &shape.token));
        }
        g
    }

    /// Emit a complete standalone Illustrator-ready SVG document for the projected viewport.
    pub fn to_svg_document(
        &self,
        viewport_w_mm: f64,
        viewport_h_mm: f64,
        theme: &BioTheme,
    ) -> BioResult<String> {
        let root = self.to_svg_group(theme);
        emit_svg_document(&root, 0.0, 0.0, viewport_w_mm, viewport_h_mm)
    }
}

/// Parse a PDB/mmCIF structure, assign secondary structure (header records or Kabsch–Sander
/// DSSP-lite fallback), and project it into 2D vector shapes and residue-pinned anchor ports.
pub fn project_protein(
    spec: &ProteinSpec,
    viewport_w_mm: f64,
    viewport_h_mm: f64,
) -> Result<ProjectedProtein, ProteinError> {
    let mut structure = parse_structure(&spec.source, spec.format)?;

    let dssp_computed = if structure.apply_header_ss() {
        false
    } else {
        assign_dssp(&mut structure);
        true
    };

    let output = match spec.style {
        ProteinRenderStyle::CartoonRibbon | ProteinRenderStyle::BackboneTube => {
            ribbon::project_ribbon_or_tube(&structure, spec, viewport_w_mm, viewport_h_mm)?
        }
        ProteinRenderStyle::GoodsellSilhouette => {
            goodsell::project_goodsell(&structure, spec, viewport_w_mm, viewport_h_mm)?
        }
        ProteinRenderStyle::SurfaceDots => {
            ribbon::project_surface_dots(&structure, spec, viewport_w_mm, viewport_h_mm)?
        }
    };

    // Guard against emitting any non-finite SVG path coordinate (`MNaN NaN` / `inf`).
    for shape in &output.shapes {
        if !shape.z_depth.is_finite()
            || !shape.fill_opacity.is_finite()
            || !shape.stroke_width_mm.is_finite()
            || shape.svg_d.contains("NaN")
            || shape.svg_d.contains("inf")
        {
            return Err(ProteinError::NonFinite("projected shape SVG path".into()));
        }
    }
    for port in &output.ports {
        if !(port.x_mm.is_finite()
            && port.y_mm.is_finite()
            && port.z_depth.is_finite()
            && port.normal_2d[0].is_finite()
            && port.normal_2d[1].is_finite())
        {
            return Err(ProteinError::NonFinite("projected anchor port".into()));
        }
    }

    let mut helix_residues = 0usize;
    let mut strand_residues = 0usize;
    let mut coil_residues = 0usize;
    let mut b_sum = 0.0f64;
    let mut plddt_band_counts = [0usize; 4];

    for res in &structure.residues {
        if res.polymer_kind == PolymerKind::Protein {
            match res.ss {
                SecondaryStructure::AlphaHelix
                | SecondaryStructure::Helix310
                | SecondaryStructure::PiHelix => helix_residues += 1,
                SecondaryStructure::BetaStrand => strand_residues += 1,
                SecondaryStructure::Coil => coil_residues += 1,
            }
        }
        b_sum += res.b_factor;
        let (_, band) = plddt_color_and_band(res.b_factor);
        plddt_band_counts[band] += 1;
    }

    let mean_bfactor = if structure.residues.is_empty() {
        0.0
    } else {
        b_sum / structure.residues.len() as f64
    };

    let stats = ProteinStats {
        format: structure.format,
        atom_count: structure.atoms.len(),
        residue_count: structure.residues.len(),
        chain_count: structure.chains.len(),
        helix_residues,
        strand_residues,
        coil_residues,
        dssp_computed,
        shape_count: output.shapes.len(),
        crossing_splits: output.crossing_splits,
        bounding_radius_angstrom: structure.bounding_radius,
        mean_bfactor,
        plddt_band_counts,
    };

    Ok(ProjectedProtein {
        paths: output.shapes,
        ports: output.ports,
        stats,
    })
}
