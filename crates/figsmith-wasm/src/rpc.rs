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
