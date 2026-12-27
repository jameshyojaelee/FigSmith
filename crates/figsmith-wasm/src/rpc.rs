//! §5 Hybrid Tri-Layer Canvas RPC wire types (closed records, exact literals).

use figsmith_core::auditor::Target;
use figsmith_core::commands::Edit;
use figsmith_core::schema::{HashHex, Id, Source};
use serde::{Deserialize, Serialize};
use serde_json::Value;

/// Request envelope. `params` is decoded by method into a closed DTO after the strict
/// duplicate-key parse of the whole message.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RequestV1 {
    pub v: u8,
    pub id: u32,
    pub document_id: String,
    pub rev: u32,
    pub cache_epoch: u32,
    pub method: Method,
    pub params: Value,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Method {
    Open,
    Link,
    Asset,
    Edit,
    Frame,
    Hit,
    Decode,
    Search,
    Audit,
    Export,
    Save,
    Cancel,
    Close,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BlobRef {
    pub index: u32,
    pub bytes: u64,
    pub sha256: HashHex,
    pub mime: String,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct OpenParams {
    pub file: BlobRef,
    pub assets: Vec<BlobRef>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LinkParams {
    pub node_id: Id,
    pub source: Source,
    pub media: BlobRef,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AssetParams {
    pub blob: BlobRef,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EditParams {
    pub edits: Vec<Edit>,
    pub preview: bool,
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WorldBox {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Camera {
    pub world: WorldBox,
    pub css_px: [u32; 2],
    pub dpr: f64,
}

impl Camera {
    /// Positive finite box, positive CSS size and DPR, equal x/y scales (0.1% tolerance).
    pub fn is_valid(&self) -> bool {
        let w = &self.world;
        let fin = [w.x, w.y, w.w, w.h, self.dpr].iter().all(|v| v.is_finite());
        if !fin || w.w <= 0.0 || w.h <= 0.0 || self.dpr <= 0.0 || self.css_px[0] == 0 || self.css_px[1] == 0 {
            return false;
        }
        let sx = self.css_px[0] as f64 / w.w;
        let sy = self.css_px[1] as f64 / w.h;
        ((sx / sy) - 1.0).abs() <= 1e-3
    }
    /// Backing pixels per world mm.
    pub fn backing_px_per_mm(&self) -> f64 {
        self.css_px[0] as f64 / self.world.w * self.dpr
    }
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FrameParams {
    pub camera: Camera,
    pub selected: Vec<Id>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct HitParams {
    pub at: [f64; 2],
    pub tolerance_mm: f64,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DecodeParams {
    pub key: HashHex,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SearchParams {
    pub query: String,
    pub zero_only: bool,
    pub limit: u32,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AuditParams {
    pub target: Target,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExportParams {
    pub target: Target,
    pub allow_warnings: bool,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SaveParams {
    pub portable: bool,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CancelParams {
    pub request_id: u32,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Empty {}

/// §5 `Draw`.
#[derive(Debug, Clone, PartialEq, Serialize)]
#[serde(tag = "op", rename_all = "lowercase")]
pub enum Draw {
    Push {
        opacity: f64,
        clip: Option<Vec<[f64; 2]>>,
    },
    Pop,
    Path {
        id: Id,
        path: Vec<Value>,
        fill: Option<String>,
        stroke: Option<String>,
        #[serde(rename = "strokePt")]
        stroke_pt: f64,
    },
    Sprite {
        id: Id,
        key: String,
        #[serde(rename = "box")]
        bx: WorldBox,
        #[serde(rename = "rotationDeg")]
        rotation_deg: f64,
        lod: u32,
    },
    Tile {
        id: Id,
        key: String,
        #[serde(rename = "box")]
        bx: WorldBox,
        #[serde(rename = "rotationDeg")]
        rotation_deg: f64,
        level: u32,
        x: u32,
        y: u32,
    },
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct PortOut {
    pub id: Id,
    pub name: String,
    pub point: [f64; 2],
}

#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct BaselineOut {
    pub id: Id,
    pub at: [f64; 2],
}

/// §5 `Frame`.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct Frame {
    pub draw: Vec<Draw>,
    pub ports: Vec<PortOut>,
    pub baselines: Vec<BaselineOut>,
}

/// V4 WASM obstacle rectangle DTO (camelCase wire format with snake_case aliases).
#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ObstacleRectDto {
    pub id: String,
    #[serde(alias = "min_x")]
    pub min_x: f64,
    #[serde(alias = "min_y")]
    pub min_y: f64,
    #[serde(alias = "max_x")]
    pub max_x: f64,
    #[serde(alias = "max_y")]
    pub max_y: f64,
    #[serde(default, alias = "clearance_mm")]
    pub clearance_mm: f64,
}

impl From<ObstacleRectDto> for figsmith_geom::ObstacleRect {
    fn from(d: ObstacleRectDto) -> Self {
        figsmith_geom::ObstacleRect::new(
            d.id,
            d.min_x,
            d.min_y,
            d.max_x,
            d.max_y,
            d.clearance_mm,
        )
    }
}

fn default_grid_clearance_mm() -> f64 {
    figsmith_geom::RouteOptions::default().grid_clearance_mm
}
fn default_bend_penalty() -> f64 {
    figsmith_geom::RouteOptions::default().bend_penalty
}
fn default_bus_spacing_mm() -> f64 {
    figsmith_geom::RouteOptions::default().bus_spacing_mm
}
fn default_crossing_jump_radius_mm() -> f64 {
    figsmith_geom::RouteOptions::default().crossing_jump_radius_mm
}

/// V4 WASM routing options DTO (camelCase wire format with snake_case aliases).
#[derive(Debug, Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RouteOptionsDto {
    #[serde(default = "default_grid_clearance_mm", alias = "grid_clearance_mm")]
    pub grid_clearance_mm: f64,
    #[serde(default = "default_bend_penalty", alias = "bend_penalty")]
    pub bend_penalty: f64,
    #[serde(default = "default_bus_spacing_mm", alias = "bus_spacing_mm")]
    pub bus_spacing_mm: f64,
    #[serde(default = "default_crossing_jump_radius_mm", alias = "crossing_jump_radius_mm")]
    pub crossing_jump_radius_mm: f64,
}

impl From<RouteOptionsDto> for figsmith_geom::RouteOptions {
    fn from(d: RouteOptionsDto) -> Self {
        figsmith_geom::RouteOptions {
            grid_clearance_mm: d.grid_clearance_mm,
            bend_penalty: d.bend_penalty,
            bus_spacing_mm: d.bus_spacing_mm,
            crossing_jump_radius_mm: d.crossing_jump_radius_mm,
        }
    }
}

/// V4 WASM crossing-jump DTO (camelCase wire format).
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CrossingJumpDto {
    pub x: f64,
    pub y: f64,
    pub over_connector: String,
    pub under_connector: String,
    pub radius_mm: f64,
}

impl From<figsmith_geom::CrossingJump> for CrossingJumpDto {
    fn from(j: figsmith_geom::CrossingJump) -> Self {
        Self {
            x: j.x,
            y: j.y,
            over_connector: j.over_connector,
            under_connector: j.under_connector,
            radius_mm: j.radius_mm,
        }
    }
}

/// V4 WASM request DTO for `route_connectors_json`.
#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RouteConnectorsRequest {
    #[serde(default)]
    pub connectors: Vec<figsmith_geom::ConnectorSpec>,
    #[serde(default)]
    pub source: Option<figsmith_geom::PortAnchor>,
    #[serde(default)]
    pub target: Option<figsmith_geom::PortAnchor>,
    #[serde(default)]
    pub style: Option<figsmith_geom::RouteStyle>,
    #[serde(default)]
    pub obstacles: Vec<ObstacleRectDto>,
    #[serde(default)]
    pub options: Option<RouteOptionsDto>,
}

/// V4 WASM response DTO for one routed connector.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RoutedConnectorDto {
    pub id: String,
    pub svg_d: String,
    pub waypoints: Vec<[f64; 2]>,
    pub jumps: Vec<CrossingJumpDto>,
    pub bend_count: usize,
    pub length_mm: f64,
}

/// V4 WASM projected protein vector shape DTO (camelCase wire format).
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProteinVectorShapeDto {
    pub d: String,
    pub fill: Option<String>,
    pub fill_opacity: f64,
    pub stroke: Option<String>,
    pub stroke_width_mm: f64,
    pub z_depth: f64,
    pub token: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub chain_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub residue_seq: Option<i32>,
}

/// V4 WASM projected protein residue anchor port DTO (camelCase wire format).
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ResidueAnchorPortDto {
    pub id: String,
    pub query: String,
    pub chain_id: String,
    pub residue_name: String,
    pub residue_seq: i32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub insertion_code: Option<char>,
    pub x_mm: f64,
    pub y_mm: f64,
    pub z_depth: f64,
    pub occluded: bool,
    #[serde(rename = "normal2d")]
    pub normal_2d: [f64; 2],
    pub b_factor: f64,
    pub secondary_structure: figsmith_bio::protein::SecondaryStructure,
}

/// V4 WASM projected protein statistics DTO (camelCase wire format).
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProteinStatsDto {
    pub format: figsmith_bio::protein::StructureFormat,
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
    pub plddt_band_counts: [usize; 4],
}

/// V4 WASM response DTO for `project_protein_json`.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProjectProteinResponse {
    pub paths: Vec<ProteinVectorShapeDto>,
    pub ports: Vec<ResidueAnchorPortDto>,
    pub stats: ProteinStatsDto,
    pub svg: String,
}

/// WASM response DTO for one icon credit entry returned by `get_icon_credits_json`.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct IconCreditDto {
    pub id: String,
    pub title: String,
    pub source: String,
    pub author: String,
    pub spdx: figsmith_core::schema::License,
    pub source_url: String,
    pub sha256_raw: String,
    pub sha256_norm: String,
    pub sha256_verbatim: String,
    pub ports: Vec<figsmith_core::pack::PackPort>,
    pub modifications_history: Vec<String>,
}

/// V4 WASM response DTO for `boolean_op_svg_paths`.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BooleanPathsResponse {
    pub svg_d: String,
    pub area_mm2: f64,
}

/// V4 WASM response DTO for `bio_typeset_json`.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BioTypesetResponse {
    pub runs: Vec<figsmith_core::schema::Run>,
    pub unicode_text: String,
}
