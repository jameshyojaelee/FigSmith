//! Pure-Rust WebAssembly worker runtime for FigSmith Web Studio (`SCENE_SCHEMA_V1.md §5`).
//!
//! Zero `std::fs`, zero C FFI, zero `memmap2`, zero `zstd-sys`.
//! Exposes both pure-Rust [`WasmSession::dispatch_wire`] (for native tests & desktop workers)
//! and `#[wasm_bindgen]` bindings matching `apps/web/src/bridge/rpcTypes.ts`.

pub mod bioflat;
pub mod display;
#[cfg(feature = "export")]
pub mod export;
pub mod frame;
pub mod geom;
pub mod lower;
pub mod recolor;
pub mod rpc;
#[cfg(feature = "export")]
pub mod shaping;
pub mod svg_out;

use std::collections::{BTreeMap, BTreeSet};

use figsmith_core::appearance::{bezpath_to_segs, segs_to_bezpath};
use figsmith_core::auditor::{
    audit, AuditInputs, EncodedOutput, LinkedArt, LinkedArtInspector, SourceResolver, Target,
    TargetFormat,
};
use figsmith_core::bio_typeset::{
    runs_to_unicode_string, BioTypesetLexer, SpeciesMode, SymbolContext,
};
use figsmith_core::biosuite::{MediaObservation, SourceObservation};
use figsmith_core::canon::parse_strict;
use figsmith_core::commands::{Edit, Session};
use figsmith_core::error::{Failure, FailureCode};
use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
use figsmith_core::io::{
    encode_plain, load_any, png_dimensions, required_digests, write_portable, Loaded,
    PortableBundle, MAX_IMAGE_PIXELS, MAX_SCENE_OR_MEDIA_BYTES, MAX_SVG_BYTES,
};
use figsmith_core::outline::svg_d;
use figsmith_core::pack::{FsPack, Hit, DEFAULT_MAX_TAR_BYTES};
use figsmith_core::salience::{FocalSalienceSolver, SalienceElement, VisualRole, INVARIANT_CONTROL_HEX};
use figsmith_core::schema::{
    FigSmithDocV1, HashHex, Id, License, Mime, SceneNode, SceneTree, Selector,
};
use figsmith_core::sha256_hex;
use figsmith_core::spatial::{HeuristicTextMetrics, SceneGeometry, SpatialIndex};
use serde::Serialize;
use serde_json::{json, Value};
use wasm_bindgen::prelude::*;

use crate::frame::{build_frame, FrameInputs, Registry, SpriteSrc, TileSrc};
use crate::rpc::{
    AssetParams, AuditParams, BlobRef, Camera, CancelParams, DecodeParams, EditParams, Empty,
    ExportParams, FrameParams, HitParams, LinkParams, Method, OpenParams, RequestV1, SaveParams,
    SearchParams,
};
use crate::svg_out::{prepare_svg, AssetSource};
#[cfg(any(feature = "export", test))]
use crate::svg_out::to_svg;

#[cfg(feature = "export")]
use crate::frame::Outliner;
#[cfg(feature = "export")]
use crate::shaping::{outline_text, Coverage, Fonts, ShapedMetrics};
#[cfg(feature = "export")]
use figsmith_export::figsmith_pdf::FontBundle;

/// The two unmodified `SIL OFL-1.1` font families bundled by FigSmith (`Ruling R-04`).
pub const BUNDLED_FONT_FAMILIES: [&str; 2] = ["Arimo", "STIX Two Math"];

/// Return the FigSmith WASM crate version string.
#[wasm_bindgen]
pub fn figsmith_version() -> String {
    env!("CARGO_PKG_VERSION").to_string()
}

/// Return the canonical `FigSmithDocV1` schema version string.
#[wasm_bindgen]
pub fn figsmith_schema_version() -> String {
    figsmith_core::SCENE_SCHEMA_VERSION.to_string()
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct WasmBuildInfo {
    version: &'static str,
    schema_version: &'static str,
    bundled_fonts: [&'static str; 2],
    rpc: bool,
    export_enabled: bool,
}

/// Return build, capability, and bundled font metadata as JSON.
#[wasm_bindgen]
pub fn figsmith_build_info_json() -> String {
    let info = WasmBuildInfo {
        version: env!("CARGO_PKG_VERSION"),
        schema_version: figsmith_core::SCENE_SCHEMA_VERSION,
        bundled_fonts: BUNDLED_FONT_FAMILIES,
        rpc: true,
        export_enabled: cfg!(feature = "export"),
    };
    serde_json::to_string(&info).unwrap_or_else(|_| "{}".to_string())
}

// ---------------------------------------------------------------------------------------------
// V4 Pure-Rust WASM Engines: Protein Projector, Curve Booleans, rstar Routing, BioTypeset, Salience
// ---------------------------------------------------------------------------------------------

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct CameraProjectionInput {
    #[serde(default)]
    quat: Option<[f64; 4]>,
    #[serde(default)]
    zoom: Option<f64>,
    #[serde(default)]
    perspective: Option<f64>,
}

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ProteinSpecInput {
    #[serde(alias = "pdb_or_cif", alias = "pdbOrCif")]
    source: Option<String>,
    #[serde(default)]
    format: Option<String>,
    #[serde(default, alias = "render_style", alias = "renderStyle")]
    style: Option<String>,
    #[serde(default, alias = "color_mode")]
    color_mode: Option<String>,
    #[serde(default)]
    camera: Option<CameraProjectionInput>,
    #[serde(default, alias = "camera_quat")]
    camera_quat: Option<[f64; 4]>,
    #[serde(default)]
    zoom: Option<f64>,
    #[serde(default)]
    perspective: Option<f64>,
    #[serde(default, alias = "anchor_queries", alias = "pinned_residues", alias = "pinnedResidues")]
    anchor_queries: Option<Vec<String>>,
    #[serde(default, alias = "include_hetatm")]
    include_hetatm: Option<bool>,
    #[serde(default, alias = "cvd_safe")]
    cvd_safe: Option<bool>,
    #[serde(default, alias = "depth_fog")]
    depth_fog: Option<f64>,
    #[serde(default)]
    subdivisions: Option<usize>,
    #[serde(default, alias = "margin_fraction")]
    margin_fraction: Option<f64>,
}

/// Pure-Rust implementation of [`project_protein_json`] (callable from native tests and WASM).
pub fn project_protein_json_inner(
    spec_json: &str,
    w_mm: f64,
    h_mm: f64,
) -> Result<String, String> {
    use figsmith_bio::protein::{
        project_protein, CameraProjection, ProteinColorMode, ProteinRenderStyle, ProteinSpec,
        StructureFormat,
    };

    let inp: ProteinSpecInput =
        serde_json::from_str(spec_json).map_err(|e| format!("invalid protein spec JSON: {e}"))?;
    let source = inp
        .source
        .ok_or_else(|| "protein spec requires 'source' or 'pdbOrCif'".to_owned())?;
    let format = match inp.format.as_deref() {
        None => None,
        Some("pdb" | "PDB") => Some(StructureFormat::Pdb),
        Some("mmcif" | "cif" | "MMCIF" | "CIF") => Some(StructureFormat::MmCif),
        Some(other) => return Err(format!("unknown protein format '{other}'")),
    };
    let style = match inp.style.as_deref() {
        None | Some("cartoon_ribbon") => ProteinRenderStyle::CartoonRibbon,
        Some("goodsell_silhouette") => ProteinRenderStyle::GoodsellSilhouette,
        Some("backbone_tube") => ProteinRenderStyle::BackboneTube,
        Some("surface_dots") => ProteinRenderStyle::SurfaceDots,
        Some(other) => return Err(format!("unknown protein render style '{other}'")),
    };
    let color_mode = match inp.color_mode.as_deref() {
        None | Some("secondary_structure") => ProteinColorMode::SecondaryStructure,
        Some("alphafold_plddt") => ProteinColorMode::AlphaFoldPlddt,
        Some("chain") => ProteinColorMode::Chain,
        Some("hydrophobicity") => ProteinColorMode::Hydrophobicity,
        Some("monochrome") => ProteinColorMode::Monochrome,
        Some(other) => return Err(format!("unknown protein color mode '{other}'")),
    };
    let mut cam = CameraProjection::identity();
    if let Some(c) = inp.camera {
        if let Some(q) = c.quat {
            cam.quat = q;
        }
        if let Some(z) = c.zoom {
            cam.zoom = z;
        }
        if let Some(p) = c.perspective {
            cam.perspective = p;
        }
    }
    if let Some(q) = inp.camera_quat {
        cam.quat = q;
    }
    if let Some(z) = inp.zoom {
        cam.zoom = z;
    }
    if let Some(p) = inp.perspective {
        cam.perspective = p;
    }
    let mut spec = ProteinSpec::new(source)
        .with_style(style)
        .with_color_mode(color_mode)
        .with_camera(cam);
    spec.format = format;
    if let Some(a) = inp.anchor_queries {
        spec.anchor_queries = a;
    }
    if let Some(h) = inp.include_hetatm {
        spec.include_hetatm = h;
    }
    if let Some(c) = inp.cvd_safe {
        spec.cvd_safe = c;
    }
    if let Some(f) = inp.depth_fog {
        spec.depth_fog = Some(f);
    }
    if let Some(sub) = inp.subdivisions {
        spec.subdivisions = sub;
    }
    if let Some(m) = inp.margin_fraction {
        spec.margin_fraction = m;
    }

    let projected =
        project_protein(&spec, w_mm, h_mm).map_err(|e| format!("protein projection failed: {e}"))?;
    let svg = projected
        .to_svg_document(w_mm, h_mm, &figsmith_bio::BioTheme::default())
        .unwrap_or_default();

    let paths = projected
        .paths
        .into_iter()
        .map(|s| crate::rpc::ProteinVectorShapeDto {
            d: s.svg_d,
            fill: s.fill,
            fill_opacity: s.fill_opacity,
            stroke: s.stroke,
            stroke_width_mm: s.stroke_width_mm,
            z_depth: s.z_depth,
            token: s.token,
            chain_id: s.chain_id,
            residue_seq: s.residue_seq,
        })
        .collect();
    let ports = projected
        .ports
        .into_iter()
        .map(|p| crate::rpc::ResidueAnchorPortDto {
            id: p.id,
            query: p.query,
            chain_id: p.chain_id,
            residue_name: p.residue_name,
            residue_seq: p.residue_seq,
            insertion_code: p.insertion_code,
            x_mm: p.x_mm,
            y_mm: p.y_mm,
            z_depth: p.z_depth,
            occluded: p.occluded,
            normal_2d: p.normal_2d,
            b_factor: p.b_factor,
            secondary_structure: p.secondary_structure,
        })
        .collect();
    let st = projected.stats;
    let stats = crate::rpc::ProteinStatsDto {
        format: st.format,
        atom_count: st.atom_count,
        residue_count: st.residue_count,
        chain_count: st.chain_count,
        helix_residues: st.helix_residues,
        strand_residues: st.strand_residues,
        coil_residues: st.coil_residues,
        dssp_computed: st.dssp_computed,
        shape_count: st.shape_count,
        crossing_splits: st.crossing_splits,
        bounding_radius_angstrom: st.bounding_radius_angstrom,
        mean_bfactor: st.mean_bfactor,
        plddt_band_counts: st.plddt_band_counts,
    };

    let payload = crate::rpc::ProjectProteinResponse {
        paths,
        ports,
        stats,
        svg,
    };
    serde_json::to_string(&payload).map_err(|e| format!("serialization failed: {e}"))
}

/// Project a 3D PDB / mmCIF / AlphaFold structure to 2D vector SVG paths, residue `AnchorPort`s,
/// and structural telemetry.
#[wasm_bindgen]
pub fn project_protein_json(spec_json: &str, w_mm: f64, h_mm: f64) -> Result<String, JsValue> {
    project_protein_json_inner(spec_json, w_mm, h_mm).map_err(|e| JsValue::from_str(&e))
}

/// Pure-Rust implementation of [`render_data_plot_svg_json`].
pub fn render_data_plot_svg_json_inner(node_json: &str) -> Result<String, String> {
    let node: figsmith_core::schema::DataBoundPlotNode = serde_json::from_str(node_json)
        .map_err(|e| format!("invalid DataBoundPlotNode JSON: {e}"))?;
    Ok(figsmith_core::data_plot::render_data_plot_standalone_svg(&node))
}

/// Render a `DataBoundPlotNode` JSON object directly to a standalone physical-mm SVG string.
#[wasm_bindgen]
pub fn render_data_plot_svg_json(node_json: &str) -> Result<String, JsValue> {
    render_data_plot_svg_json_inner(node_json).map_err(|e| JsValue::from_str(&e))
}

#[derive(serde::Deserialize)]
#[serde(untagged)]
enum BooleanPathsInput {
    List(Vec<String>),
    Obj {
        paths: Vec<String>,
        #[serde(default, alias = "fillRule")]
        fill_rule: Option<String>,
    },
}

/// Pure-Rust implementation of [`boolean_op_svg_paths`].
pub fn boolean_op_svg_paths_inner(paths_json: &str, op_str: &str) -> Result<String, String> {
    let op = match op_str.to_ascii_lowercase().as_str() {
        "unite" | "union" => figsmith_geom::BooleanOp::Unite,
        "subtract" | "difference" => figsmith_geom::BooleanOp::Subtract,
        "intersect" | "intersection" => figsmith_geom::BooleanOp::Intersect,
        "exclude" | "xor" => figsmith_geom::BooleanOp::Exclude,
        other => return Err(format!("unknown boolean op '{other}'")),
    };
    let parsed: BooleanPathsInput =
        serde_json::from_str(paths_json).map_err(|e| format!("invalid paths JSON: {e}"))?;
    let (raw_paths, fill_rule) = match parsed {
        BooleanPathsInput::List(v) => (v, figsmith_geom::FillRule::NonZero),
        BooleanPathsInput::Obj { paths, fill_rule } => {
            let fr = match fill_rule.as_deref().map(|s| s.to_ascii_lowercase()).as_deref() {
                Some("evenodd" | "even_odd") => figsmith_geom::FillRule::EvenOdd,
                _ => figsmith_geom::FillRule::NonZero,
            };
            (paths, fr)
        }
    };
    if raw_paths.len() < 2 {
        return Err("boolean_op_svg_paths requires at least 2 SVG path strings".to_owned());
    }
    let mut bez_paths = Vec::with_capacity(raw_paths.len());
    for (i, d) in raw_paths.iter().enumerate() {
        let bp = kurbo::BezPath::from_svg(d)
            .map_err(|e| format!("invalid SVG path at index {i}: {e}"))?;
        bez_paths.push(bp);
    }
    let mut acc = bez_paths[0].clone();
    for bp in &bez_paths[1..] {
        acc = figsmith_geom::boolean::boolean_op(&acc, bp, op, fill_rule)
            .map_err(|e| format!("boolean operation failed: {e}"))?;
    }
    let segs = bezpath_to_segs(&acc);
    let area = figsmith_geom::path_area(&acc).unwrap_or(0.0);
    let resp = crate::rpc::BooleanPathsResponse {
        svg_d: svg_d(&segs),
        area_mm2: area,
    };
    serde_json::to_string(&resp).map_err(|e| format!("serialization failed: {e}"))
}

/// Curve-preserving 2D boolean operation (`unite | subtract | intersect | exclude`) on SVG paths.
#[wasm_bindgen]
pub fn boolean_op_svg_paths(paths_json: &str, op_str: &str) -> Result<String, JsValue> {
    boolean_op_svg_paths_inner(paths_json, op_str).map_err(|e| JsValue::from_str(&e))
}

/// Pure-Rust implementation of [`route_connectors_json`].
pub fn route_connectors_json_inner(req_json: &str) -> Result<String, String> {
    let req: crate::rpc::RouteConnectorsRequest =
        serde_json::from_str(req_json).map_err(|e| format!("invalid route request JSON: {e}"))?;
    let opts: figsmith_geom::RouteOptions = req.options.map(Into::into).unwrap_or_default();
    let obstacles: Vec<figsmith_geom::ObstacleRect> =
        req.obstacles.into_iter().map(Into::into).collect();
    let specs = if !req.connectors.is_empty() {
        req.connectors
    } else if let (Some(source), Some(target)) = (req.source, req.target) {
        vec![figsmith_geom::ConnectorSpec {
            id: "connector".to_owned(),
            source,
            target,
            style: req.style.unwrap_or(figsmith_geom::RouteStyle::AutoOrthogonal),
        }]
    } else {
        return Err("route request requires 'connectors' array or 'source'+'target'".to_owned());
    };
    let routed = figsmith_geom::routing::route_batch(&specs, &obstacles, &opts)
        .map_err(|e| format!("connector routing failed: {e}"))?;
    let dtos: Vec<crate::rpc::RoutedConnectorDto> = routed
        .into_iter()
        .map(|r| {
            let segs = bezpath_to_segs(&r.path);
            crate::rpc::RoutedConnectorDto {
                id: r.id,
                svg_d: svg_d(&segs),
                waypoints: r.waypoints.iter().map(|p| [p.x, p.y]).collect(),
                jumps: r.jumps.into_iter().map(Into::into).collect(),
                bend_count: r.bend_count,
                length_mm: r.length_mm,
            }
        })
        .collect();
    serde_json::to_string(&json!({ "routed": dtos }))
        .map_err(|e| format!("serialization failed: {e}"))
}

/// Route one or more connectors around obstacle AABBs via `figsmith-geom`'s `rstar` router.
#[wasm_bindgen]
pub fn route_connectors_json(req_json: &str) -> Result<String, JsValue> {
    route_connectors_json_inner(req_json).map_err(|e| JsValue::from_str(&e))
}

/// Typeset biological nomenclature text (HGNC/MGI/bacterial genes, proteins, SI thin spaces,
/// true minus/times, chemical sub/superscripts) into styled `Run`s.
#[wasm_bindgen]
pub fn bio_typeset_json(text: &str, species: &str, context: &str) -> String {
    let sp = match species.to_ascii_lowercase().as_str() {
        "human_hgnc" | "human" | "hgnc" => SpeciesMode::HumanHgnc,
        "mouse_mgi" | "mouse" | "mgi" => SpeciesMode::MouseMgi,
        "bacterial" | "prokaryotic" => SpeciesMode::Bacterial,
        _ => SpeciesMode::Auto,
    };
    let ctx = match context.to_ascii_lowercase().as_str() {
        "gene" | "transcript" | "allele" => SymbolContext::Gene,
        "protein" | "peptide" => SymbolContext::Protein,
        _ => SymbolContext::Auto,
    };
    let runs = BioTypesetLexer::new(sp).with_context(ctx).typeset(text);
    let unicode_text = runs_to_unicode_string(&runs);
    let resp = crate::rpc::BioTypesetResponse { runs, unicode_text };
    serde_json::to_string(&resp).unwrap_or_else(|_| "{\"runs\":[],\"unicodeText\":\"\"}".to_owned())
}

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
struct SpotlightRequestWrapper {
    doc: FigSmithDocV1,
    #[serde(default)]
    hero_ids: Vec<String>,
}

/// Pure-Rust implementation of [`spotlight_salience_json`].
pub fn spotlight_salience_json_inner(doc_json: &str) -> Result<String, String> {
    let (doc, hero_ids): (FigSmithDocV1, Vec<String>) =
        if let Ok(wrapped) = serde_json::from_str::<SpotlightRequestWrapper>(doc_json) {
            (wrapped.doc, wrapped.hero_ids)
        } else {
            let d: FigSmithDocV1 =
                serde_json::from_str(doc_json).map_err(|e| format!("invalid document JSON: {e}"))?;
            (d, Vec::new())
        };
    let tree = SceneTree::build(&doc).map_err(|e| format!("invalid scene tree: {e}"))?;
    let geom = SceneGeometry::build(&doc, &tree, &HeuristicTextMetrics::default());
    let artboard_area = (doc.artboard.width_mm * doc.artboard.height_mm).max(1.0);
    let canvas_bg = doc
        .artboard
        .background_hex
        .effective_hex(doc.theme.palette_id);

    let mut elements = Vec::new();
    for nid in &tree.order {
        if !tree.effective_visible(&doc, nid) {
            continue;
        }
        let Some(node) = doc.nodes.get(nid) else {
            continue;
        };
        let Some(bounds) = geom.bounds.get(nid).copied() else {
            continue;
        };
        if bounds.area() <= 0.0 {
            continue;
        }
        let (fill_opt, stroke_opt, stroke_pt) = match node {
            SceneNode::Shape(s) => (
                s.fill.as_ref().map(|p| doc.theme.resolve(p)),
                s.stroke.as_ref().map(|p| doc.theme.resolve(p)),
                s.stroke_pt,
            ),
            SceneNode::VectorPath(vp) => (
                vp.fill.as_ref().map(|p| doc.theme.resolve(p)),
                vp.stroke.as_ref().map(|p| doc.theme.resolve(p)),
                vp.stroke_pt,
            ),
            SceneNode::Labware(l) => (
                Some(doc.theme.resolve(&l.liquid)),
                Some(doc.theme.stroke.clone()),
                0.5,
            ),
            SceneNode::Membrane(m) => (
                Some(doc.theme.resolve(&m.head)),
                Some(doc.theme.resolve(&m.tail)),
                0.75,
            ),
            SceneNode::Dna(d) => (
                Some(doc.theme.resolve(&d.strands[0])),
                Some(doc.theme.resolve(&d.strands[1])),
                0.75,
            ),
            SceneNode::Icon(_) => (Some(doc.theme.slots[0].clone()), Some(doc.theme.stroke.clone()), 0.75),
            SceneNode::ParametricProtein(_) => (Some(doc.theme.slots[0].clone()), Some(doc.theme.stroke.clone()), 0.5),
            SceneNode::DataPlot(dp) => {
                let first_fill = dp
                    .series
                    .first()
                    .and_then(|s| figsmith_core::schema::HexColor::new(s.color.to_ascii_uppercase()).ok())
                    .unwrap_or_else(|| doc.theme.slots[0].clone());
                (Some(first_fill), Some(doc.theme.stroke.clone()), 0.5)
            }
            _ => continue,
        };
        let Some(fill) = fill_opt else {
            continue;
        };
        let role = node.visual_role().unwrap_or_else(|| {
            if fill.as_str().eq_ignore_ascii_case(INVARIANT_CONTROL_HEX) {
                VisualRole::Control
            } else if bounds.area() / artboard_area >= 0.18 {
                VisualRole::Context
            } else if bounds.area() / artboard_area <= 0.04 {
                VisualRole::Focal
            } else {
                VisualRole::Support
            }
        });
        let mut el = SalienceElement::new(nid.as_str(), role, bounds, fill);
        el.stroke = stroke_opt;
        el.stroke_width_pt = stroke_pt;
        elements.push(el);
    }

    let solver = FocalSalienceSolver::new(canvas_bg);
    let hero_refs: Vec<&str> = hero_ids.iter().map(String::as_str).collect();
    let plan = solver.spotlight_mechanism(&elements, &hero_refs, artboard_area);
    let _ = segs_to_bezpath;
    serde_json::to_string(&plan).map_err(|e| format!("serialization failed: {e}"))
}

/// Analyze 80/15/5 OKLab focal salience and compute deterministic 1-Click Spotlight Mechanism
/// recoloring for a `FigSmithDocV1` document.
#[wasm_bindgen]
pub fn spotlight_salience_json(doc_json: &str) -> Result<String, JsValue> {
    spotlight_salience_json_inner(doc_json).map_err(|e| JsValue::from_str(&e))
}

/// Pure-Rust wire output: canonical JSON response envelope + transferred binary buffers.
#[derive(Debug, Clone, PartialEq)]
pub struct WireOutput {
    pub json: String,
    pub buffers: Vec<Vec<u8>>,
}

/// `wasm-bindgen` wrapper for [`WireOutput`] avoiding shared WASM memory retention (§5).
#[wasm_bindgen]
pub struct WasmWireReply {
    json: String,
    buffers: Vec<Option<Vec<u8>>>,
}

#[wasm_bindgen]
impl WasmWireReply {
    /// Serialized `ResponseV1` JSON string.
    pub fn json(&self) -> String {
        self.json.clone()
    }

    /// Number of transferred binary buffers accompanying this response.
    pub fn buffer_count(&self) -> usize {
        self.buffers.len()
    }

    /// Take ownership of buffer at `index` (zero-based, matching `BlobRef.index`).
    pub fn take_buffer(&mut self, index: usize) -> Option<Vec<u8>> {
        self.buffers.get_mut(index).and_then(Option::take)
    }
}

#[cfg(feature = "export")]
struct ShapedOutliner<'a> {
    fonts: &'a Fonts,
}

#[cfg(feature = "export")]
impl Outliner for ShapedOutliner<'_> {
    fn outline(&self, t: &crate::display::TextPrim) -> Vec<(Vec<crate::geom::Seg>, String)> {
        outline_text(self.fonts, t)
    }
}

struct SessionAssets<'a> {
    icons: &'a BTreeMap<HashHex, Vec<u8>>,
    pack_icon_index: &'a BTreeMap<HashHex, (usize, String)>,
    media: &'a BTreeMap<HashHex, Vec<u8>>,
    packs: &'a [FsPack],
    #[cfg(feature = "export")]
    fonts: Option<&'a Fonts>,
}

impl AssetSource for SessionAssets<'_> {
    #[cfg(feature = "export")]
    fn outline_text(&self, text: &str) -> Option<String> {
        figsmith_export::svg::outline_text_markup(&self.fonts?.bundle, text)
    }
    fn icon_svg(&self, digest: &HashHex) -> Option<&[u8]> {
        if let Some(b) = self.icons.get(digest) {
            return Some(b.as_slice());
        }
        if let Some((pack_idx, icon_id)) = self.pack_icon_index.get(digest) {
            if let Some(ic) = self.packs.get(*pack_idx).and_then(|p| p.get(icon_id)) {
                return Some(ic.svg.as_slice());
            }
        }
        None
    }

    fn media(&self, digest: &HashHex) -> Option<&[u8]> {
        self.media.get(digest).map(Vec::as_slice)
    }
}

struct SessionResolver<'a> {
    media: &'a BTreeMap<HashHex, Vec<u8>>,
}

impl SourceResolver for SessionResolver<'_> {
    fn source(&self, _selector: &Selector) -> SourceObservation {
        SourceObservation::Missing
    }

    fn media(&self, sha256: &HashHex) -> MediaObservation {
        match self.media.get(sha256) {
            Some(bytes) => {
                if sha256_hex(bytes) == sha256.as_str() {
                    MediaObservation::Verified
                } else {
                    MediaObservation::Mismatch
                }
            }
            None => MediaObservation::Missing,
        }
    }
}

struct SessionLinkedArt<'a> {
    media: &'a BTreeMap<HashHex, Vec<u8>>,
    #[cfg(feature = "export")]
    fonts: Option<&'a Fonts>,
}

impl LinkedArtInspector for SessionLinkedArt<'_> {
    fn inspect(&self, media_hash: &HashHex) -> Option<LinkedArt> {
        let bytes = self.media.get(media_hash)?;
        let text = std::str::from_utf8(bytes).ok()?;
        figsmith_core::svg_inspect::inspect_linked_svg_with_glyphs(text, |plain| {
            #[cfg(feature = "export")]
            {
                if let Some(fonts) = self.fonts {
                    use figsmith_core::auditor::GlyphCoverage as _;
                    crate::shaping::Coverage { fonts }
                        .missing_glyphs(plain, false, false)
                        .len()
                } else {
                    0
                }
            }
            #[cfg(not(feature = "export"))]
            {
                let _ = plain;
                0
            }
        })
    }
}

/// Stateful Dedicated Worker session implementing all 13 `SCENE_SCHEMA_V1.md §5` `WorkerOps`.
#[wasm_bindgen]
pub struct WasmSession {
    document_id: String,
    session: Option<Session>,
    spatial: Option<SpatialIndex>,
    last_camera: Option<Camera>,
    cache_epoch: u32,
    registry: Registry,
    portable_snapshot: bool,
    /// Standalone uploaded / portable-bundle icon SVG bytes (pack icons live solely in `packs`).
    icons: BTreeMap<HashHex, Vec<u8>>,
    /// Lightweight digest index `(pack_idx, icon_id)` into `self.packs` (avoids duplicating pack SVGs).
    pack_icon_index: BTreeMap<HashHex, (usize, String)>,
    media: BTreeMap<HashHex, Vec<u8>>,
    packs: Vec<FsPack>,
    cancelled: BTreeSet<u32>,
    staged_buffers: Vec<Vec<u8>>,
    pending_font_faces: Vec<(String, Vec<u8>)>,
    #[cfg(feature = "export")]
    fonts: Option<Fonts>,
}

impl Default for WasmSession {
    fn default() -> Self {
        Self::new()
    }
}

#[wasm_bindgen]
impl WasmSession {
    /// Construct a fresh, empty worker session.
    #[wasm_bindgen(constructor)]
    pub fn new() -> WasmSession {
        WasmSession {
            document_id: String::new(),
            session: None,
            spatial: None,
            last_camera: None,
            cache_epoch: 0,
            registry: Registry::default(),
            portable_snapshot: false,
            icons: BTreeMap::new(),
            pack_icon_index: BTreeMap::new(),
            media: BTreeMap::new(),
            packs: Vec::new(),
            cancelled: BTreeSet::new(),
            staged_buffers: Vec::new(),
            pending_font_faces: Vec::new(),
            #[cfg(feature = "export")]
            fonts: None,
        }
    }

    /// Stage one incoming binary `ArrayBuffer` in exact transfer order before calling [`dispatch`].
    pub fn stage_buffer(&mut self, bytes: &[u8]) -> u32 {
        let idx = self.staged_buffers.len() as u32;
        self.staged_buffers.push(bytes.to_vec());
        idx
    }

    /// Clear any unconsumed staged buffers.
    pub fn clear_staged_buffers(&mut self) {
        self.staged_buffers.clear();
    }

    /// Dispatch a §5 `RequestV1` JSON message using previously staged buffers.
    pub fn dispatch(&mut self, request_json: &str) -> WasmWireReply {
        let buffers = std::mem::take(&mut self.staged_buffers);
        let out = self.dispatch_wire(request_json, &buffers);
        WasmWireReply {
            json: out.json,
            buffers: out.buffers.into_iter().map(Some).collect(),
        }
    }

    /// Load a `.fspack` archive via pure-Rust `ruzstd 0.9.1` (`Ruling R-02`) and index its icons.
    pub fn load_pack(
        &mut self,
        bytes: &[u8],
        expected_sha256: Option<String>,
    ) -> Result<String, JsValue> {
        let summary = self
            .load_pack_bytes(bytes, expected_sha256.as_deref())
            .map_err(|e| JsValue::from_str(&e.to_string()))?;
        Ok(summary)
    }

    /// Stage one unmodified `SIL OFL-1.1` font face (`Arimo-*.ttf` or `STIXTwoMath-Regular.ttf`).
    pub fn add_font_face(&mut self, file_name: &str, bytes: &[u8]) -> Result<usize, JsValue> {
        if file_name.trim().is_empty() || bytes.is_empty() {
            return Err(JsValue::from_str("font file_name and bytes must be non-empty"));
        }
        self.pending_font_faces
            .push((file_name.to_owned(), bytes.to_vec()));
        Ok(self.pending_font_faces.len())
    }

    /// Build the in-memory `FontBundle` (`fontdb 0.24`, `default-features = false`) from staged faces.
    pub fn commit_fonts(&mut self) -> Result<String, JsValue> {
        let faces = std::mem::take(&mut self.pending_font_faces);
        self.load_fonts_from_faces(faces)
            .map_err(|f| JsValue::from_str(&format!("{:?}: {}", f.code, f.pointer)))
    }

    /// Number of `.fspack` archives loaded in this session.
    pub fn loaded_pack_count(&self) -> usize {
        self.packs.len()
    }

    /// Total number of verified catalog icons across all loaded packs.
    pub fn loaded_icon_count(&self) -> usize {
        self.packs.iter().map(|p| p.icons.len()).sum()
    }

    /// True when the bundled `SIL OFL-1.1` font stack has been loaded.
    pub fn has_fonts(&self) -> bool {
        #[cfg(feature = "export")]
        {
            self.fonts.is_some()
        }
        #[cfg(not(feature = "export"))]
        {
            false
        }
    }

    /// Batch-lookup normalized SVG markup for catalog icon IDs across loaded `.fspack` archives.
    ///
    /// Accepts a JSON array of icon IDs and returns a JSON object `{ "<id>": "<svg ...>...</svg>", ... }`
    /// containing every matched icon ID without creating a scene document. Unknown IDs and invalid
    /// JSON inputs are ignored safely without panicking.
    pub fn get_icon_svgs_json(&self, ids_json: &str) -> String {
        let Ok(ids) = serde_json::from_str::<Vec<String>>(ids_json) else {
            return "{}".to_string();
        };
        let mut out: BTreeMap<String, String> = BTreeMap::new();
        for id in ids {
            if out.contains_key(&id) {
                continue;
            }
            for pack in &self.packs {
                if let Some(icon) = pack.get(&id) {
                    if let Ok(svg) = std::str::from_utf8(&icon.svg) {
                        out.insert(id, svg.to_owned());
                    }
                    break;
                }
            }
        }
        serde_json::to_string(&out).unwrap_or_else(|_| "{}".to_string())
    }

    /// Batch-lookup full attribution credit metadata for catalog icon IDs across loaded `.fspack`
    /// archives. Returns a JSON map `{ "<iconId>": { id, title, source, author, spdx, sourceUrl,
    /// sha256Raw, sha256Norm, sha256Verbatim, ports, modificationsHistory } }`.
    #[wasm_bindgen]
    pub fn get_icon_credits_json(&self, ids_json: &str) -> Result<String, JsValue> {
        self.get_icon_credits_json_inner(ids_json)
            .map_err(|e| JsValue::from_str(&e))
    }
}

impl WasmSession {
    /// Pure-Rust implementation of [`WasmSession::get_icon_credits_json`].
    pub fn get_icon_credits_json_inner(&self, ids_json: &str) -> Result<String, String> {
        let ids: Vec<String> = serde_json::from_str(ids_json)
            .map_err(|e| format!("invalid icon ids JSON array: {e}"))?;
        let mut out: BTreeMap<String, crate::rpc::IconCreditDto> = BTreeMap::new();
        for id in ids {
            if out.contains_key(&id) {
                continue;
            }
            for pack in &self.packs {
                if let Some(icon) = pack.get(&id) {
                    let sha_norm = icon.record.sha256_norm.clone();
                    let sha_raw = if icon.record.sha256_raw.is_empty() {
                        sha_norm.clone()
                    } else {
                        icon.record.sha256_raw.clone()
                    };
                    let sha_verbatim = sha_norm.clone();
                    out.insert(
                        id,
                        crate::rpc::IconCreditDto {
                            id: icon.id.as_str().to_owned(),
                            title: icon.record.title.clone(),
                            source: icon.record.source.clone(),
                            author: icon.record.author.clone(),
                            spdx: icon.license,
                            source_url: icon.record.source_url.clone(),
                            sha256_raw: sha_raw,
                            sha256_norm: sha_norm,
                            sha256_verbatim: sha_verbatim,
                            ports: icon.record.anchor_ports.clone(),
                            modifications_history: icon.record.modifications_history.clone(),
                        },
                    );
                    break;
                }
            }
        }
        serde_json::to_string(&out).map_err(|e| format!("serialization failed: {e}"))
    }

    /// Pure-Rust `.fspack` loader (`ruzstd 0.9.1`). Replaces any previously mounted pack with the
    /// same `pack_id` and maintains a zero-copy digest index into `self.packs`.
    pub fn load_pack_bytes(
        &mut self,
        bytes: &[u8],
        expected_sha256: Option<&str>,
    ) -> Result<String, figsmith_core::CoreError> {
        let pack = FsPack::load(bytes, expected_sha256, DEFAULT_MAX_TAR_BYTES)?;
        let summary = json!({
            "packId": pack.pack_id,
            "sha256": pack.sha256,
            "iconCount": pack.icons.len(),
            "rejectedCount": pack.rejected.len(),
        })
        .to_string();

        let pack_idx = if let Some(existing_idx) = self
            .packs
            .iter()
            .position(|existing| existing.pack_id == pack.pack_id)
        {
            self.pack_icon_index
                .retain(|_, (idx, _)| *idx != existing_idx);
            self.packs[existing_idx] = pack;
            existing_idx
        } else {
            let idx = self.packs.len();
            self.packs.push(pack);
            idx
        };

        for (icon_id, ic) in &self.packs[pack_idx].icons {
            let id_str = icon_id.as_str().to_owned();
            if let Ok(h) = HashHex::new(ic.record.sha256_norm.clone()) {
                self.pack_icon_index.insert(h, (pack_idx, id_str.clone()));
            }
            if !ic.record.sha256_raw.is_empty() && ic.record.sha256_raw != ic.record.sha256_norm {
                if let Ok(h) = HashHex::new(ic.record.sha256_raw.clone()) {
                    self.pack_icon_index
                        .entry(h)
                        .or_insert_with(|| (pack_idx, id_str));
                }
            }
        }
        Ok(summary)
    }

    /// Pure-Rust font bundle injection via `FontBundle::from_faces` (zero host filesystem access).
    pub fn load_fonts_from_faces<I, S>(&mut self, faces: I) -> Result<String, Failure>
    where
        I: IntoIterator<Item = (S, Vec<u8>)>,
        S: Into<String>,
    {
        #[cfg(feature = "export")]
        {
            let bundle = FontBundle::from_faces(faces)
                .map_err(|_| Failure::invalid("/fonts"))?;
            let fonts = Fonts::new(bundle);
            let desc = crate::shaping::describe(&fonts);
            self.fonts = Some(fonts);
            self.rebuild_spatial();
            Ok(desc)
        }
        #[cfg(not(feature = "export"))]
        {
            let _ = faces;
            Err(Failure::new(FailureCode::Unavailable, "/fonts"))
        }
    }

    /// Access the currently open `FigSmithDocV1` (native inspection helper).
    pub fn current_document(&self) -> Option<&FigSmithDocV1> {
        self.session.as_ref().map(Session::document)
    }

    /// Current document revision (0 if no document open).
    pub fn current_rev(&self) -> u32 {
        self.session.as_ref().map(Session::rev).unwrap_or(0)
    }

    /// Execute one §5 `RequestV1` envelope against the session and return a `ResponseV1` [`WireOutput`].
    pub fn dispatch_wire(&mut self, request_json: &str, buffers: &[Vec<u8>]) -> WireOutput {
        let strict_val = match parse_strict(request_json.as_bytes()) {
            Ok(v) => v,
            Err(_) => {
                return wire_err(
                    0,
                    "",
                    self.current_rev(),
                    self.cache_epoch,
                    Method::Open,
                    Failure::invalid(""),
                );
            }
        };

        let req: RequestV1 = match serde_json::from_value(strict_val) {
            Ok(r) => r,
            Err(_) => {
                return wire_err(
                    0,
                    "",
                    self.current_rev(),
                    self.cache_epoch,
                    Method::Open,
                    Failure::invalid(""),
                );
            }
        };

        if req.v != 1 {
            return wire_err(
                req.id,
                &req.document_id,
                self.current_rev(),
                req.cache_epoch,
                req.method,
                Failure::new(FailureCode::UnsupportedVersion, "/v"),
            );
        }

        if req.id == 0 {
            return wire_err(
                req.id,
                &req.document_id,
                self.current_rev(),
                req.cache_epoch,
                req.method,
                Failure::invalid("/id"),
            );
        }

        if req.method != Method::Cancel && self.cancelled.remove(&req.id) {
            return wire_err(
                req.id,
                &req.document_id,
                self.current_rev(),
                req.cache_epoch,
                req.method,
                Failure::new(FailureCode::Cancelled, ""),
            );
        }

        let res = match req.method {
            Method::Open => self.op_open(&req, buffers),
            Method::Link => self.op_link(&req, buffers),
            Method::Asset => self.op_asset(&req, buffers),
            Method::Edit => self.op_edit(&req),
            Method::Frame => self.op_frame(&req),
            Method::Hit => self.op_hit(&req),
            Method::Decode => self.op_decode(&req),
            Method::Search => self.op_search(&req),
            Method::Audit => self.op_audit(&req),
            Method::Export => self.op_export(&req),
            Method::Save => self.op_save(&req),
            Method::Cancel => self.op_cancel(&req),
            Method::Close => self.op_close(&req),
        };

        match res {
            Ok((result, out_bufs)) => WireOutput {
                json: json!({
                    "v": 1,
                    "id": req.id,
                    "documentId": req.document_id,
                    "rev": self.current_rev(),
                    "cacheEpoch": req.cache_epoch,
                    "method": req.method,
                    "ok": true,
                    "result": result,
                })
                .to_string(),
                buffers: out_bufs,
            },
            Err(f) => wire_err(
                req.id,
                &req.document_id,
                self.current_rev(),
                req.cache_epoch,
                req.method,
                f,
            ),
        }
    }

    fn require_doc_stamp(&self, req: &RequestV1, check_rev: bool) -> Result<(), Failure> {
        let Some(sess) = &self.session else {
            return Err(Failure::new(FailureCode::NotFound, ""));
        };
        if req.document_id != self.document_id {
            return Err(Failure::invalid("/documentId"));
        }
        if check_rev && req.rev != sess.rev() {
            return Err(Failure::new(FailureCode::RevisionConflict, "").with_rev(sess.rev()));
        }
        Ok(())
    }

    fn rebuild_spatial(&mut self) {
        let Some(sess) = &self.session else {
            self.spatial = None;
            return;
        };
        let doc = sess.document();
        let Ok(tree) = SceneTree::build(doc) else {
            self.spatial = None;
            return;
        };
        #[cfg(feature = "export")]
        let index = if let Some(fonts) = &self.fonts {
            let m = ShapedMetrics { fonts };
            SpatialIndex::build(doc, &tree, &m)
        } else {
            SpatialIndex::build(doc, &tree, &HeuristicTextMetrics::default())
        };
        #[cfg(not(feature = "export"))]
        let index = SpatialIndex::build(doc, &tree, &HeuristicTextMetrics::default());

        self.spatial = Some(index);
    }

    fn assets(&self) -> SessionAssets<'_> {
        SessionAssets {
            icons: &self.icons,
            pack_icon_index: &self.pack_icon_index,
            media: &self.media,
            packs: &self.packs,
            #[cfg(feature = "export")]
            fonts: self.fonts.as_ref(),
        }
    }

    fn op_open(&mut self, req: &RequestV1, buffers: &[Vec<u8>]) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        if req.rev != 0 {
            return Err(Failure::invalid("/rev"));
        }
        if req.document_id.trim().is_empty() {
            return Err(Failure::invalid("/documentId"));
        }
        let params: OpenParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;

        // §5.1: BlobRef.index is zero-based, unique, and exhaustive across buffers.
        let mut refs: Vec<&BlobRef> = Vec::with_capacity(1 + params.assets.len());
        refs.push(&params.file);
        refs.extend(params.assets.iter());
        validate_blob_refs(&refs, buffers)?;

        let file_bytes = &buffers[params.file.index as usize];
        let loaded = load_any(file_bytes)?;

        let (doc, portable_icons, portable_assets, is_portable) = match loaded {
            Loaded::Plain(doc) => (*doc, BTreeMap::new(), BTreeMap::new(), false),
            Loaded::Portable(bundle) => (bundle.document, bundle.icons, bundle.assets, true),
        };

        let mut new_icons = portable_icons;
        let mut new_media = portable_assets;

        for a in &params.assets {
            let bytes = &buffers[a.index as usize];
            ingest_asset_bytes(a, bytes, &mut new_icons, &mut new_media)?;
        }

        let session = Session::open(doc.clone())?;
        self.document_id = req.document_id.clone();
        self.session = Some(session);
        self.portable_snapshot = is_portable;
        self.last_camera = None;
        self.cache_epoch = req.cache_epoch;
        self.registry = Registry::default();
        self.icons.extend(new_icons);
        self.media.extend(new_media);
        self.rebuild_spatial();

        Ok((json!({ "document": doc }), Vec::new()))
    }

    fn op_link(&mut self, req: &RequestV1, buffers: &[Vec<u8>]) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, true)?;
        let params: LinkParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        validate_blob_refs(&[&params.media], buffers)?;
        let bytes = &buffers[params.media.index as usize];
        ingest_asset_bytes(&params.media, bytes, &mut self.icons, &mut self.media)?;

        let sess = self.session.as_mut().expect("checked open");
        let existing = sess
            .document()
            .nodes
            .get(&params.node_id)
            .cloned()
            .ok_or_else(|| Failure::new(FailureCode::NotFound, "/params/nodeId"))?;

        let updated = match existing {
            SceneNode::LinkedPanel(p) => SceneNode::LinkedPanel(p),
            SceneNode::Microplate(mut m) => {
                if m.source_id.is_none() {
                    m.source_id = Some(params.node_id.clone());
                }
                SceneNode::Microplate(m)
            }
            _ => return Err(Failure::invalid("/params/nodeId")),
        };

        let changed = sess.apply(
            req.rev,
            &[Edit::Bind {
                node: updated,
                source: params.source,
            }],
        )?;
        self.rebuild_spatial();
        Ok((json!({ "changed": changed.ids }), Vec::new()))
    }

    fn op_asset(&mut self, req: &RequestV1, buffers: &[Vec<u8>]) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        let params: AssetParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        validate_blob_refs(&[&params.blob], buffers)?;
        let bytes = &buffers[params.blob.index as usize];
        ingest_asset_bytes(&params.blob, bytes, &mut self.icons, &mut self.media)?;
        Ok((json!({ "stored": params.blob.sha256 }), Vec::new()))
    }

    fn op_edit(&mut self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, true)?;
        let params: EditParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;

        if params.preview {
            let cam = self
                .last_camera
                .ok_or_else(|| Failure::invalid("/params/preview"))?;
            let sess = self.session.as_ref().expect("checked open");
            let mut preview_sess = sess.clone();
            let changed = preview_sess.apply(req.rev, &params.edits)?;
            let doc = preview_sess.document();
            let tree = SceneTree::build(doc)?;
            #[cfg(feature = "export")]
            let spatial = if let Some(fonts) = &self.fonts {
                let m = ShapedMetrics { fonts };
                SpatialIndex::build(doc, &tree, &m)
            } else {
                SpatialIndex::build(doc, &tree, &HeuristicTextMetrics::default())
            };
            #[cfg(not(feature = "export"))]
            let spatial = SpatialIndex::build(doc, &tree, &HeuristicTextMetrics::default());

            let dl = lower::lower(doc, &spatial.geometry);
            #[cfg(feature = "export")]
            let outliner = self.fonts.as_ref().map(|f| ShapedOutliner { fonts: f });
            #[cfg(feature = "export")]
            let outliner_ref: Option<&dyn Outliner> = outliner.as_ref().map(|o| o as &dyn Outliner);
            #[cfg(not(feature = "export"))]
            let outliner_ref = None;

            let fi = FrameInputs {
                doc,
                geom: &spatial.geometry,
                index: &spatial,
                camera: &cam,
                outliner: outliner_ref,
            };
            let frame = build_frame(&dl, &fi, &mut self.registry);
            return Ok((json!({ "changed": changed.ids, "frame": frame }), Vec::new()));
        }

        let sess = self.session.as_mut().expect("checked open");
        let changed = sess.apply(req.rev, &params.edits)?;
        self.rebuild_spatial();
        Ok((json!({ "changed": changed.ids, "frame": Value::Null }), Vec::new()))
    }

    fn op_frame(&mut self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, false)?;
        let params: FrameParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        if !params.camera.is_valid() {
            return Err(Failure::invalid("/params/camera"));
        }
        let _ = params.selected;
        if req.cache_epoch != self.cache_epoch {
            self.cache_epoch = req.cache_epoch;
            self.registry = Registry::default();
        }
        self.last_camera = Some(params.camera);

        let doc = self.session.as_ref().expect("checked open").document();
        let spatial = self
            .spatial
            .as_ref()
            .ok_or_else(|| Failure::new(FailureCode::NotFound, ""))?;
        let dl = lower::lower(doc, &spatial.geometry);

        #[cfg(feature = "export")]
        let outliner = self.fonts.as_ref().map(|f| ShapedOutliner { fonts: f });
        #[cfg(feature = "export")]
        let outliner_ref: Option<&dyn Outliner> = outliner.as_ref().map(|o| o as &dyn Outliner);
        #[cfg(not(feature = "export"))]
        let outliner_ref = None;

        let fi = FrameInputs {
            doc,
            geom: &spatial.geometry,
            index: spatial,
            camera: &params.camera,
            outliner: outliner_ref,
        };
        let frame = build_frame(&dl, &fi, &mut self.registry);
        let val = serde_json::to_value(frame).map_err(|_| Failure::new(FailureCode::Io, ""))?;
        Ok((val, Vec::new()))
    }

    fn op_hit(&self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, false)?;
        let params: HitParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        if !params.at[0].is_finite()
            || !params.at[1].is_finite()
            || !params.tolerance_mm.is_finite()
            || params.tolerance_mm < 0.0
        {
            return Err(Failure::invalid("/params"));
        }
        let spatial = self
            .spatial
            .as_ref()
            .ok_or_else(|| Failure::new(FailureCode::NotFound, ""))?;
        let ids = spatial.hit(params.at, params.tolerance_mm);
        Ok((json!({ "ids": ids }), Vec::new()))
    }

    fn op_decode(&self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, false)?;
        let params: DecodeParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        let key = params.key.as_str();

        if let Some(src) = self.registry.sprites.get(key) {
            let assets = self.assets();
            let (raw, recolor) = match src {
                SpriteSrc::Icon { digest, recolor } => (
                    assets
                        .icon_svg(digest)
                        .ok_or_else(|| Failure::new(FailureCode::NotFound, "/params/key"))?,
                    recolor.as_ref(),
                ),
                SpriteSrc::Media { digest } => (
                    assets
                        .media(digest)
                        .ok_or_else(|| Failure::new(FailureCode::NotFound, "/params/key"))?,
                    None,
                ),
            };
            let clean = prepare_svg(raw, recolor)
                .ok_or_else(|| Failure::new(FailureCode::Forbidden, "/params/key"))?;
            let bytes = clean.into_bytes();
            let blob = make_blob_ref(0, &bytes, "image/svg+xml")?;
            return Ok((json!({ "blob": blob }), vec![bytes]));
        }

        if let Some(tile) = self.registry.tiles.get(key) {
            let raw = self
                .media
                .get(&tile.digest)
                .ok_or_else(|| Failure::new(FailureCode::NotFound, "/params/key"))?;
            let tile_png = crop_png_tile(raw, tile)?;
            let blob = make_blob_ref(0, &tile_png, "image/png")?;
            return Ok((json!({ "blob": blob }), vec![tile_png]));
        }

        Err(Failure::new(FailureCode::NotFound, "/params/key"))
    }

    fn op_search(&self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        let params: SearchParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        let limit = (params.limit as usize).min(4000);
        let mut seen: BTreeSet<Id> = BTreeSet::new();
        let mut items: Vec<Hit> = Vec::new();
        for pack in &self.packs {
            for hit in pack.search(&params.query, params.zero_only, limit) {
                if seen.insert(hit.icon_id.clone()) {
                    items.push(hit);
                    if items.len() >= limit {
                        break;
                    }
                }
            }
            if items.len() >= limit {
                break;
            }
        }
        Ok((json!({ "items": items }), Vec::new()))
    }

    fn run_audit_internal(
        &self,
        target: Target,
        encoded: Option<EncodedOutput>,
    ) -> Result<figsmith_core::auditor::Report, Failure> {
        let sess = self
            .session
            .as_ref()
            .ok_or_else(|| Failure::new(FailureCode::NotFound, ""))?;
        let doc = sess.document();
        let resolver = SessionResolver { media: &self.media };
        let linked = SessionLinkedArt {
            media: &self.media,
            #[cfg(feature = "export")]
            fonts: self.fonts.as_ref(),
        };

        #[cfg(feature = "export")]
        let report = if let Some(fonts) = &self.fonts {
            let metrics = ShapedMetrics { fonts };
            let coverage = Coverage { fonts };
            let inputs = AuditInputs {
                rev: sess.rev(),
                text_metrics: Some(&metrics),
                glyphs: Some(&coverage),
                linked_art: Some(&linked),
                sources: Some(&resolver),
                scanner: None,
                encoded,
                portable_snapshot: self.portable_snapshot,
            };
            audit(doc, target, &inputs)?
        } else {
            let metrics = HeuristicTextMetrics::default();
            let inputs = AuditInputs {
                rev: sess.rev(),
                text_metrics: Some(&metrics),
                glyphs: None,
                linked_art: Some(&linked),
                sources: Some(&resolver),
                scanner: None,
                encoded,
                portable_snapshot: self.portable_snapshot,
            };
            audit(doc, target, &inputs)?
        };

        #[cfg(not(feature = "export"))]
        let report = {
            let metrics = HeuristicTextMetrics::default();
            let inputs = AuditInputs {
                rev: sess.rev(),
                text_metrics: Some(&metrics),
                glyphs: None,
                linked_art: Some(&linked),
                sources: Some(&resolver),
                scanner: None,
                encoded,
                portable_snapshot: self.portable_snapshot,
            };
            audit(doc, target, &inputs)?
        };

        Ok(report)
    }

    fn op_audit(&self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, false)?;
        let params: AuditParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        let report = self.run_audit_internal(params.target, None)?;
        let val = serde_json::to_value(report).map_err(|_| Failure::new(FailureCode::Io, ""))?;
        Ok((val, Vec::new()))
    }

    fn op_export(&self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, false)?;
        let params: ExportParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;

        #[cfg(not(feature = "export"))]
        {
            let _ = params;
            Err(Failure::new(FailureCode::Unavailable, "/params/target"))
        }

        #[cfg(feature = "export")]
        {
            let fonts = self
                .fonts
                .as_ref()
                .ok_or_else(|| Failure::new(FailureCode::Unavailable, "/fonts"))?;
            let sess = self.session.as_ref().expect("checked open");
            let doc = sess.document();
            let spatial = self
                .spatial
                .as_ref()
                .ok_or_else(|| Failure::new(FailureCode::NotFound, ""))?;

            let dl = lower::lower(doc, &spatial.geometry);
            let svg = to_svg(&dl, &self.assets());
            let encoded = crate::export::encode(doc, &svg, params.target, fonts)?;
            let enc_out = EncodedOutput {
                bytes: encoded.bytes.len() as u64,
                dpi: encoded.dpi,
                format_ok: crate::export::format_ok(params.target, &encoded.bytes),
            };
            let report = self.run_audit_internal(params.target, Some(enc_out))?;
            if !report.errors.is_empty()
                || (!params.allow_warnings && !report.warnings.is_empty())
            {
                return Err(Failure::new(FailureCode::AuditBlocked, ""));
            }

            let blob = make_blob_ref(0, &encoded.bytes, encoded.mime)?;
            Ok((
                json!({ "file": blob, "report": report }),
                vec![encoded.bytes],
            ))
        }
    }

    fn op_save(&self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        self.require_doc_stamp(req, false)?;
        let params: SaveParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        let sess = self.session.as_ref().expect("checked open");
        let doc = sess.document();

        if !params.portable {
            let bytes = encode_plain(doc)?;
            let blob = make_blob_ref(0, &bytes, "application/json")?;
            return Ok((json!({ "file": blob }), vec![bytes]));
        }

        let (req_icons, req_assets) = required_digests(doc);
        let assets_view = self.assets();
        let mut icons = BTreeMap::new();
        for h in req_icons {
            let b = assets_view
                .icon_svg(&h)
                .ok_or_else(|| Failure::new(FailureCode::NotFound, "/attribution"))?;
            icons.insert(h, b.to_vec());
        }
        let mut assets = BTreeMap::new();
        for h in req_assets {
            let b = assets_view
                .media(&h)
                .ok_or_else(|| Failure::new(FailureCode::NotFound, "/provenance"))?;
            assets.insert(h, b.to_vec());
        }

        let (thumbnail_png, preview_pdf) = self.build_portable_previews(doc)?;
        let bundle = PortableBundle {
            document: doc.clone(),
            icons,
            assets,
            thumbnail_png,
            preview_pdf,
        };
        let zip_bytes = write_portable(&bundle)?;
        let blob = make_blob_ref(0, &zip_bytes, "application/zip")?;
        Ok((json!({ "file": blob }), vec![zip_bytes]))
    }

    fn build_portable_previews(&self, doc: &FigSmithDocV1) -> Result<(Vec<u8>, Vec<u8>), Failure> {
        #[cfg(feature = "export")]
        if let (Some(fonts), Some(spatial)) = (&self.fonts, &self.spatial) {
            let dl = lower::lower(doc, &spatial.geometry);
            let svg = to_svg(&dl, &self.assets());
            let thumb = crate::export::preview_png(doc, &svg, fonts, 512)?;
            let pdf = crate::export::encode(
                doc,
                &svg,
                Target {
                    format: TargetFormat::Pdf,
                    dpi: None,
                },
                fonts,
            )?
            .bytes;
            return Ok((thumb, pdf));
        }

        // Valid 512x512 solid-white sRGB PNG and minimal PDF-1.4 preview when interactive-only
        // WASM has no fonts loaded (satisfies `io::check_bundle_contents` 512 px longest-edge rule).
        let _ = (doc, TargetFormat::Pdf);
        let fallback_thumb = encode_solid_white_png_512()?;
        Ok((fallback_thumb, MINIMAL_PREVIEW_PDF.to_vec()))
    }

    fn op_cancel(&mut self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        let params: CancelParams =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        if params.request_id == 0 {
            return Err(Failure::invalid("/params/requestId"));
        }
        let inserted = self.cancelled.insert(params.request_id);
        Ok((json!({ "cancelled": inserted }), Vec::new()))
    }

    fn op_close(&mut self, req: &RequestV1) -> Result<(Value, Vec<Vec<u8>>), Failure> {
        let _: Empty =
            serde_json::from_value(req.params.clone()).map_err(|_| Failure::invalid("/params"))?;
        self.document_id.clear();
        self.session = None;
        self.spatial = None;
        self.last_camera = None;
        self.registry = Registry::default();
        self.portable_snapshot = false;
        self.media.clear();
        self.cancelled.clear();
        Ok((json!({}), Vec::new()))
    }
}

/// Encode a valid 512×512 solid-white sRGB PNG fallback for `.figsmithz` saves without fonts.
fn encode_solid_white_png_512() -> Result<Vec<u8>, Failure> {
    #[cfg(feature = "export")]
    {
        let mut out = Vec::new();
        {
            let mut enc = png::Encoder::new(&mut out, 512, 512);
            enc.set_color(png::ColorType::Rgb);
            enc.set_depth(png::BitDepth::Eight);
            let mut writer = enc
                .write_header()
                .map_err(|_| Failure::new(FailureCode::Io, "/preview/thumbnail.png"))?;
            let pixels = vec![255u8; 512 * 512 * 3];
            writer
                .write_image_data(&pixels)
                .map_err(|_| Failure::new(FailureCode::Io, "/preview/thumbnail.png"))?;
        }
        Ok(out)
    }
    #[cfg(not(feature = "export"))]
    {
        Err(Failure::new(
            FailureCode::Unavailable,
            "/preview/thumbnail.png",
        ))
    }
}

const MINIMAL_PREVIEW_PDF: &[u8] = b"%PDF-1.4\n%%EOF\n";

fn wire_err(
    id: u32,
    document_id: &str,
    rev: u32,
    cache_epoch: u32,
    method: Method,
    failure: Failure,
) -> WireOutput {
    WireOutput {
        json: json!({
            "v": 1,
            "id": id,
            "documentId": document_id,
            "rev": rev,
            "cacheEpoch": cache_epoch,
            "method": method,
            "ok": false,
            "error": failure,
        })
        .to_string(),
        buffers: Vec::new(),
    }
}

fn make_blob_ref(index: u32, bytes: &[u8], mime: &str) -> Result<BlobRef, Failure> {
    let sha256 = HashHex::new(sha256_hex(bytes)).map_err(|_| Failure::new(FailureCode::Io, ""))?;
    Ok(BlobRef {
        index,
        bytes: bytes.len() as u64,
        sha256,
        mime: mime.to_owned(),
    })
}

fn validate_blob_refs(refs: &[&BlobRef], buffers: &[Vec<u8>]) -> Result<(), Failure> {
    if refs.len() != buffers.len() {
        return Err(Failure::invalid("/params"));
    }
    let mut seen = BTreeSet::new();
    for r in refs {
        let idx = r.index as usize;
        if idx >= buffers.len() || !seen.insert(idx) {
            return Err(Failure::invalid("/params"));
        }
        let buf = &buffers[idx];
        if buf.len() as u64 != r.bytes {
            return Err(Failure::new(FailureCode::HashMismatch, "/params"));
        }
        if sha256_hex(buf) != r.sha256.as_str() {
            return Err(Failure::new(FailureCode::HashMismatch, "/params"));
        }
    }
    Ok(())
}

fn ingest_asset_bytes(
    blob: &BlobRef,
    bytes: &[u8],
    icons: &mut BTreeMap<HashHex, Vec<u8>>,
    media: &mut BTreeMap<HashHex, Vec<u8>>,
) -> Result<(), Failure> {
    if bytes.len() as u64 > MAX_SCENE_OR_MEDIA_BYTES {
        return Err(Failure::new(FailureCode::Limit, "/params"));
    }
    match blob.mime.as_str() {
        "image/svg+xml" => {
            if bytes.len() as u64 > MAX_SVG_BYTES {
                return Err(Failure::new(FailureCode::Limit, "/params"));
            }
            let text = std::str::from_utf8(bytes).map_err(|_| Failure::invalid("/params"))?;
            let _ = sanitize_and_validate(text, &FirewallConfig::default())
                .map_err(|_| Failure::new(FailureCode::Forbidden, "/params"))?;
            icons.insert(blob.sha256.clone(), bytes.to_vec());
            media.insert(blob.sha256.clone(), bytes.to_vec());
        }
        "image/png" => {
            let (w, h) = png_dimensions(bytes).ok_or_else(|| Failure::invalid("/params"))?;
            if w == 0 || h == 0 {
                return Err(Failure::invalid("/params"));
            }
            if u64::from(w).saturating_mul(u64::from(h)) > MAX_IMAGE_PIXELS {
                return Err(Failure::new(FailureCode::Limit, "/params"));
            }
            media.insert(blob.sha256.clone(), bytes.to_vec());
        }
        "application/json" => {
            let _ = parse_strict(bytes).map_err(|_| Failure::invalid("/params"))?;
            media.insert(blob.sha256.clone(), bytes.to_vec());
        }
        _ => return Err(Failure::invalid("/params")),
    }
    Ok(())
}

/// Decode a PNG media blob and crop one §5.2 `TILE_PX × TILE_PX` tile at mip `level` (pure Rust).
#[cfg(feature = "export")]
fn crop_png_tile(raw_png: &[u8], tile: &TileSrc) -> Result<Vec<u8>, Failure> {
    let (nw, nh) = png_dimensions(raw_png).ok_or_else(|| Failure::invalid("/params/key"))?;
    if nw == 0 || nh == 0 {
        return Err(Failure::invalid("/params/key"));
    }
    if u64::from(nw).saturating_mul(u64::from(nh)) > MAX_IMAGE_PIXELS {
        return Err(Failure::new(FailureCode::Limit, "/params/key"));
    }
    let mut decoder = png::Decoder::new(std::io::Cursor::new(raw_png));
    decoder.set_transformations(png::Transformations::EXPAND | png::Transformations::STRIP_16);
    let mut reader = decoder
        .read_info()
        .map_err(|_| Failure::invalid("/params/key"))?;
    let out_buf_size = reader
        .output_buffer_size()
        .ok_or_else(|| Failure::invalid("/params/key"))?;
    let mut buf = vec![0u8; out_buf_size];
    let frame = reader
        .next_frame(&mut buf)
        .map_err(|_| Failure::invalid("/params/key"))?;
    let w = frame.width;
    let h = frame.height;
    if w == 0 || h == 0 {
        return Err(Failure::invalid("/params/key"));
    }
    if u64::from(w).saturating_mul(u64::from(h)) > MAX_IMAGE_PIXELS {
        return Err(Failure::new(FailureCode::Limit, "/params/key"));
    }
    let src = &buf[..frame.buffer_size()];
    let pixel_count = (w as usize)
        .checked_mul(h as usize)
        .ok_or_else(|| Failure::new(FailureCode::Limit, "/params/key"))?;
    let rgba_len = pixel_count
        .checked_mul(4)
        .ok_or_else(|| Failure::new(FailureCode::Limit, "/params/key"))?;
    let mut rgba = vec![0u8; rgba_len];

    // Match on post-expansion `frame.color_type` (handles RGB+tRNS, Grayscale+tRNS, Indexed safely).
    match frame.color_type {
        png::ColorType::Rgba => {
            if src.len() != rgba_len {
                return Err(Failure::invalid("/params/key"));
            }
            rgba.copy_from_slice(src);
        }
        png::ColorType::Rgb => {
            let expected = pixel_count
                .checked_mul(3)
                .ok_or_else(|| Failure::new(FailureCode::Limit, "/params/key"))?;
            if src.len() != expected {
                return Err(Failure::invalid("/params/key"));
            }
            for (px, dst) in src.as_chunks::<3>().0.iter().zip(rgba.as_chunks_mut::<4>().0.iter_mut()) {
                dst[0] = px[0];
                dst[1] = px[1];
                dst[2] = px[2];
                dst[3] = 255;
            }
        }
        png::ColorType::GrayscaleAlpha => {
            let expected = pixel_count
                .checked_mul(2)
                .ok_or_else(|| Failure::new(FailureCode::Limit, "/params/key"))?;
            if src.len() != expected {
                return Err(Failure::invalid("/params/key"));
            }
            for (px, dst) in src.as_chunks::<2>().0.iter().zip(rgba.as_chunks_mut::<4>().0.iter_mut()) {
                dst[0] = px[0];
                dst[1] = px[0];
                dst[2] = px[0];
                dst[3] = px[1];
            }
        }
        png::ColorType::Grayscale => {
            if src.len() != pixel_count {
                return Err(Failure::invalid("/params/key"));
            }
            for (&g, dst) in src.iter().zip(rgba.as_chunks_mut::<4>().0.iter_mut()) {
                dst[0] = g;
                dst[1] = g;
                dst[2] = g;
                dst[3] = 255;
            }
        }
        _ => return Err(Failure::invalid("/params/key")),
    }

    let step = 1u32.checked_shl(tile.level).unwrap_or(u32::MAX);
    let lw = w.div_ceil(step).max(1);
    let lh = h.div_ceil(step).max(1);
    let x0 = tile.x.saturating_mul(crate::frame::TILE_PX);
    let y0 = tile.y.saturating_mul(crate::frame::TILE_PX);
    if x0 >= lw || y0 >= lh {
        return Err(Failure::new(FailureCode::NotFound, "/params/key"));
    }
    let tw = (lw - x0).min(crate::frame::TILE_PX);
    let th = (lh - y0).min(crate::frame::TILE_PX);

    let mut out_rgba = vec![0u8; (tw as usize) * (th as usize) * 4];
    for dy in 0..th {
        let sy = ((y0 + dy).saturating_mul(step)).min(h - 1);
        for dx in 0..tw {
            let sx = ((x0 + dx).saturating_mul(step)).min(w - 1);
            let si = ((sy as usize) * (w as usize) + (sx as usize)) * 4;
            let di = ((dy as usize) * (tw as usize) + (dx as usize)) * 4;
            out_rgba[di..di + 4].copy_from_slice(&rgba[si..si + 4]);
        }
    }

    let mut out = Vec::new();
    {
        let mut enc = png::Encoder::new(&mut out, tw, th);
        enc.set_color(png::ColorType::Rgba);
        enc.set_depth(png::BitDepth::Eight);
        let mut writer = enc
            .write_header()
            .map_err(|_| Failure::new(FailureCode::Io, ""))?;
        writer
            .write_image_data(&out_rgba)
            .map_err(|_| Failure::new(FailureCode::Io, ""))?;
    }
    Ok(out)
}

#[cfg(not(feature = "export"))]
fn crop_png_tile(_raw_png: &[u8], _tile: &TileSrc) -> Result<Vec<u8>, Failure> {
    Err(Failure::new(FailureCode::Unavailable, "/params/key"))
}

/// Helper used by tests and callers to check if a license permits Zero-Attribution placement.
pub fn license_is_zero_attribution(lic: License) -> bool {
    lic.zero_attribution()
}

/// Helper confirming `Mime` enum compatibility in WASM consumers.
pub fn mime_str(m: Mime) -> &'static str {
    match m {
        Mime::Png => "image/png",
        Mime::Svg => "image/svg+xml",
        Mime::Json => "application/json",
    }
}

#[cfg(test)]
#[path = "../../figsmith-core/src/pro_fixtures.rs"]
mod pro_fixtures;

#[cfg(test)]
mod tests {
    use super::pro_fixtures as pro;
    use super::*;
    use std::path::PathBuf;

    fn repo_root() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .unwrap()
            .parent()
            .unwrap()
            .to_path_buf()
    }

    #[cfg(feature = "export")]
    fn load_bundled_fonts(session: &mut WasmSession) {
        let fonts_dir = repo_root().join("assets/fonts");
        let files = [
            "arimo/Arimo-Regular.ttf",
            "arimo/Arimo-Bold.ttf",
            "arimo/Arimo-Italic.ttf",
            "arimo/Arimo-BoldItalic.ttf",
            "stix-two-math/STIXTwoMath-Regular.ttf",
        ];
        let mut faces = Vec::new();
        for rel in files {
            let p = fonts_dir.join(rel);
            let bytes = std::fs::read(&p).expect("bundled OFL font exists");
            faces.push((rel.to_owned(), bytes));
        }
        let desc = session
            .load_fonts_from_faces(faces)
            .expect("FontBundle::from_faces loads Arimo + STIX Two Math");
        assert!(desc.contains("5 faces"));
        assert!(session.has_fonts());
    }

    fn sample_doc_json() -> Vec<u8> {
        let doc = json!({
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": "doc1",
            "title": "WASM Test Figure",
            "journalPreset": "nature-1col",
            "artboard": {
                "widthMm": 89,
                "heightMm": 60,
                "unit": "mm",
                "bleedMm": 0,
                "backgroundHex": "#FFFFFF"
            },
            "theme": {
                "paletteId": "editorial",
                "slots": ["#47A3B8", "#5B8CD6", "#E06A65", "#E89C52", "#5EB386", "#8B7ACC"],
                "stroke": "#233044"
            },
            "layers": [
                { "id": "layer1", "name": "Main", "visible": true, "locked": false, "roots": ["rect1", "txt1"] }
            ],
            "nodes": {
                "rect1": {
                    "type": "shape",
                    "id": "rect1",
                    "name": "Box",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "originMm": [10, 10],
                    "scale": 1,
                    "rotationDeg": 0,
                    "kind": "rect",
                    "widthMm": 30,
                    "heightMm": 20,
                    "radiusMm": 2,
                    "fill": "slot1",
                    "stroke": "stroke",
                    "strokePt": 1
                },
                "txt1": {
                    "type": "text",
                    "id": "txt1",
                    "name": "Label",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "originMm": [12, 42],
                    "scale": 1,
                    "rotationDeg": 0,
                    "fontPt": 7,
                    "align": "left",
                    "runs": [
                        { "text": "IC", "bold": false, "italic": false, "baseline": "normal", "ink": "stroke" },
                        { "text": "50", "bold": false, "italic": false, "baseline": "sub", "ink": "stroke" },
                        { "text": " α→β ⇌ 10", "bold": false, "italic": false, "baseline": "normal", "ink": "stroke" },
                        { "text": "-6", "bold": false, "italic": false, "baseline": "super", "ink": "stroke" },
                        { "text": " M", "bold": false, "italic": false, "baseline": "normal", "ink": "stroke" }
                    ]
                }
            },
            "attribution": {},
            "provenance": {},
            "captionPanelRefs": null
        });
        serde_json::to_vec(&doc).unwrap()
    }

    fn make_req(id: u32, doc_id: &str, rev: u32, epoch: u32, method: &str, params: Value) -> String {
        json!({
            "v": 1,
            "id": id,
            "documentId": doc_id,
            "rev": rev,
            "cacheEpoch": epoch,
            "method": method,
            "params": params
        })
        .to_string()
    }

    fn open_sample(sess: &mut WasmSession) -> Value {
        let bytes = sample_doc_json();
        let sha = sha256_hex(&bytes);
        let req = make_req(
            1,
            "doc1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": bytes.len(), "sha256": sha, "mime": "application/json" },
                "assets": []
            }),
        );
        let out = sess.dispatch_wire(&req, &[bytes]);
        let v: Value = serde_json::from_str(&out.json).unwrap();
        assert_eq!(v["ok"], true, "open failed: {v}");
        v
    }

    #[test]
    fn t01_build_metadata_exports() {
        assert_eq!(figsmith_version(), env!("CARGO_PKG_VERSION"));
        assert_eq!(figsmith_schema_version(), "1.0.0");
        let v: Value = serde_json::from_str(&figsmith_build_info_json()).unwrap();
        assert_eq!(v["rpc"], true);
        assert_eq!(v["bundledFonts"], json!(["Arimo", "STIX Two Math"]));
    }

    #[test]
    fn t02_rejects_duplicate_keys_and_bad_version() {
        let mut sess = WasmSession::new();
        let dup = r#"{"v":1,"v":1,"id":1,"documentId":"d","rev":0,"cacheEpoch":1,"method":"close","params":{}}"#;
        let out = sess.dispatch_wire(dup, &[]);
        let v: Value = serde_json::from_str(&out.json).unwrap();
        assert_eq!(v["ok"], false);
        assert_eq!(v["error"]["code"], "INVALID_INPUT");

        let bad_v = r#"{"v":2,"id":1,"documentId":"d","rev":0,"cacheEpoch":1,"method":"close","params":{}}"#;
        let out2 = sess.dispatch_wire(bad_v, &[]);
        let v2: Value = serde_json::from_str(&out2.json).unwrap();
        assert_eq!(v2["ok"], false);
        assert_eq!(v2["error"]["code"], "UNSUPPORTED_VERSION");
    }

    #[test]
    fn t03_open_rejects_hash_mismatch() {
        let mut sess = WasmSession::new();
        let bytes = sample_doc_json();
        let req = make_req(
            1,
            "doc1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": bytes.len(), "sha256": "0".repeat(64), "mime": "application/json" },
                "assets": []
            }),
        );
        let out = sess.dispatch_wire(&req, &[bytes]);
        let v: Value = serde_json::from_str(&out.json).unwrap();
        assert_eq!(v["ok"], false);
        assert_eq!(v["error"]["code"], "HASH_MISMATCH");
    }

    #[test]
    fn t04_open_frame_hit_and_close() {
        let mut sess = WasmSession::new();
        open_sample(&mut sess);

        let frame_req = make_req(
            2,
            "doc1",
            0,
            1,
            "frame",
            json!({
                "camera": { "world": { "x": 0, "y": 0, "w": 89, "h": 60 }, "cssPx": [890, 600], "dpr": 2 },
                "selected": []
            }),
        );
        let frame_out = sess.dispatch_wire(&frame_req, &[]);
        let fv: Value = serde_json::from_str(&frame_out.json).unwrap();
        assert_eq!(fv["ok"], true);
        assert!(!fv["result"]["draw"].as_array().unwrap().is_empty());
        assert_eq!(fv["result"]["baselines"].as_array().unwrap().len(), 1);
        assert!(!fv["result"]["ports"].as_array().unwrap().is_empty());

        let hit_req = make_req(
            3,
            "doc1",
            0,
            1,
            "hit",
            json!({ "at": [20.0, 20.0], "toleranceMm": 1.0 }),
        );
        let hv: Value = serde_json::from_str(&sess.dispatch_wire(&hit_req, &[]).json).unwrap();
        assert_eq!(hv["ok"], true);
        assert_eq!(hv["result"]["ids"], json!(["rect1"]));

        let close_req = make_req(4, "doc1", 0, 1, "close", json!({}));
        let cv: Value = serde_json::from_str(&sess.dispatch_wire(&close_req, &[]).json).unwrap();
        assert_eq!(cv["ok"], true);
        assert!(sess.current_document().is_none());
    }

    #[test]
    fn t05_edit_preview_vs_commit_and_revision_conflict() {
        let mut sess = WasmSession::new();
        open_sample(&mut sess);

        // Preview before any frame request fails cleanly.
        let edit_preview = make_req(
            2,
            "doc1",
            0,
            1,
            "edit",
            json!({ "edits": [{ "op": "title", "title": "Preview Title" }], "preview": true }),
        );
        let pv0: Value = serde_json::from_str(&sess.dispatch_wire(&edit_preview, &[]).json).unwrap();
        assert_eq!(pv0["ok"], false);

        // Issue a frame first.
        let frame_req = make_req(
            3,
            "doc1",
            0,
            1,
            "frame",
            json!({
                "camera": { "world": { "x": 0, "y": 0, "w": 89, "h": 60 }, "cssPx": [890, 600], "dpr": 2 },
                "selected": []
            }),
        );
        let _: Value = serde_json::from_str(&sess.dispatch_wire(&frame_req, &[]).json).unwrap();

        // Now preview succeeds, returns a transient frame, and keeps rev == 0!
        let pv1: Value = serde_json::from_str(&sess.dispatch_wire(&edit_preview, &[]).json).unwrap();
        assert_eq!(pv1["ok"], true);
        assert_eq!(pv1["rev"], 0);
        assert!(pv1["result"]["frame"].is_object());
        assert_eq!(sess.current_document().unwrap().title, "WASM Test Figure");

        // Commit advances rev to 1 and returns frame: null.
        let edit_commit = make_req(
            4,
            "doc1",
            0,
            1,
            "edit",
            json!({ "edits": [{ "op": "title", "title": "Committed Title" }], "preview": false }),
        );
        let cv: Value = serde_json::from_str(&sess.dispatch_wire(&edit_commit, &[]).json).unwrap();
        assert_eq!(cv["ok"], true);
        assert_eq!(cv["rev"], 1);
        assert!(cv["result"]["frame"].is_null());
        assert_eq!(sess.current_document().unwrap().title, "Committed Title");

        // Stale rev == 0 now returns REVISION_CONFLICT with currentRev == 1.
        let stale: Value = serde_json::from_str(&sess.dispatch_wire(&edit_commit, &[]).json).unwrap();
        assert_eq!(stale["ok"], false);
        assert_eq!(stale["error"]["code"], "REVISION_CONFLICT");
        assert_eq!(stale["error"]["currentRev"], 1);
    }

    #[test]
    fn t06_cancel_emits_cancelled_on_target_id() {
        let mut sess = WasmSession::new();
        open_sample(&mut sess);

        let cancel_req = make_req(2, "doc1", 0, 1, "cancel", json!({ "requestId": 99 }));
        let cv: Value = serde_json::from_str(&sess.dispatch_wire(&cancel_req, &[]).json).unwrap();
        assert_eq!(cv["ok"], true);
        assert_eq!(cv["result"]["cancelled"], true);

        let hit_99 = make_req(99, "doc1", 0, 1, "hit", json!({ "at": [10, 10], "toleranceMm": 1 }));
        let hv: Value = serde_json::from_str(&sess.dispatch_wire(&hit_99, &[]).json).unwrap();
        assert_eq!(hv["ok"], false);
        assert_eq!(hv["error"]["code"], "CANCELLED");
    }

    #[test]
    fn t07_asset_firewall_rejects_xss_svg_and_accepts_clean_svg() {
        let mut sess = WasmSession::new();
        let bad_svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>";
        let bad_req = make_req(
            1,
            "doc1",
            0,
            1,
            "asset",
            json!({
                "blob": { "index": 0, "bytes": bad_svg.len(), "sha256": sha256_hex(bad_svg), "mime": "image/svg+xml" }
            }),
        );
        let bv: Value = serde_json::from_str(&sess.dispatch_wire(&bad_req, &[bad_svg.to_vec()]).json).unwrap();
        assert_eq!(bv["ok"], false);
        assert_eq!(bv["error"]["code"], "FORBIDDEN");

        let ok_svg = b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 128 128'><circle data-bio-token='--bio-fill-primary' cx='64' cy='64' r='40' fill='#112233'/></svg>";
        let ok_sha = sha256_hex(ok_svg);
        let ok_req = make_req(
            2,
            "doc1",
            0,
            1,
            "asset",
            json!({
                "blob": { "index": 0, "bytes": ok_svg.len(), "sha256": ok_sha, "mime": "image/svg+xml" }
            }),
        );
        let ov: Value = serde_json::from_str(&sess.dispatch_wire(&ok_req, &[ok_svg.to_vec()]).json).unwrap();
        assert_eq!(ov["ok"], true);
        assert_eq!(ov["result"]["stored"], ok_sha);
    }

    #[test]
    fn t08_load_pack_core_hero_ruzstd_and_ontology_search_zero_attr() {
        let mut sess = WasmSession::new();
        let pack_bytes = std::fs::read(repo_root().join("corpus/packs/pack-core-hero.fspack"))
            .expect("pack-core-hero.fspack exists");
        let summary: Value =
            serde_json::from_str(&sess.load_pack_bytes(&pack_bytes, None).unwrap()).unwrap();
        assert!(
            summary["iconCount"].as_u64().unwrap_or(0) >= 1000,
            "expected >= 1000 icons in pack-core-hero.fspack, got {}",
            summary["iconCount"]
        );
        assert_eq!(sess.loaded_pack_count(), 1);
        assert!(
            sess.loaded_icon_count() >= 1000,
            "expected >= 1000 loaded icons, got {}",
            sess.loaded_icon_count()
        );

        // Wet-lab & hidden brand alias queries must return real verified hits.
        for q in ["treg", "cas9", "lnp", "aav", "96-well", "eppendorf", "illumina"] {
            let req = make_req(
                10,
                "doc1",
                0,
                1,
                "search",
                json!({ "query": q, "zeroOnly": false, "limit": 10 }),
            );
            let sv: Value = serde_json::from_str(&sess.dispatch_wire(&req, &[]).json).unwrap();
            assert_eq!(sv["ok"], true);
            assert!(
                !sv["result"]["items"].as_array().unwrap().is_empty(),
                "expected hits for query '{q}'"
            );
        }

        // Zero-Attribution filter admits ONLY CC0-1.0 / PDM-1.0 / US-Gov-PD.
        let zreq = make_req(
            11,
            "doc1",
            0,
            1,
            "search",
            json!({ "query": "cell", "zeroOnly": true, "limit": 50 }),
        );
        let zv: Value = serde_json::from_str(&sess.dispatch_wire(&zreq, &[]).json).unwrap();
        let items = zv["result"]["items"].as_array().unwrap();
        assert!(!items.is_empty());
        for item in items {
            let spdx = item["spdx"].as_str().unwrap();
            assert!(
                matches!(spdx, "CC0-1.0" | "PDM-1.0" | "US-Gov-PD"),
                "non-zero-attribution license leaked: {spdx}"
            );
        }
    }

    #[test]
    fn t09_decode_advertised_sprite_and_epoch_invalidation() {
        let mut sess = WasmSession::new();
        let pack_bytes = std::fs::read(repo_root().join("corpus/packs/pack-core-hero.fspack")).unwrap();
        sess.load_pack_bytes(&pack_bytes, None).unwrap();

        let tpl_bytes = std::fs::read(
            repo_root().join("corpus/templates/pathways/pathway_cart_tcr_signaling.figsmith"),
        )
        .unwrap();
        let open_req = make_req(
            1,
            "cart1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": tpl_bytes.len(), "sha256": sha256_hex(&tpl_bytes), "mime": "application/json" },
                "assets": []
            }),
        );
        let ov: Value = serde_json::from_str(&sess.dispatch_wire(&open_req, &[tpl_bytes]).json).unwrap();
        assert_eq!(ov["ok"], true, "open template failed: {ov}");

        let doc = sess.current_document().unwrap();
        let frame_req = make_req(
            2,
            "cart1",
            0,
            1,
            "frame",
            json!({
                "camera": {
                    "world": { "x": 0, "y": 0, "w": doc.artboard.width_mm, "h": doc.artboard.height_mm },
                    "cssPx": [1000, ((1000.0 * doc.artboard.height_mm / doc.artboard.width_mm).round() as u32)],
                    "dpr": 2
                },
                "selected": []
            }),
        );
        let fv: Value = serde_json::from_str(&sess.dispatch_wire(&frame_req, &[]).json).unwrap();
        assert_eq!(fv["ok"], true);
        let draws = fv["result"]["draw"].as_array().unwrap();
        let sprite_key = draws
            .iter()
            .find(|d| d["op"] == "sprite")
            .expect("template contains icon sprites")["key"]
            .as_str()
            .unwrap()
            .to_owned();

        // Decode advertised sprite key succeeds and returns clean SVG buffer.
        let dec_req = make_req(3, "cart1", 0, 1, "decode", json!({ "key": sprite_key }));
        let dec_out = sess.dispatch_wire(&dec_req, &[]);
        let dv: Value = serde_json::from_str(&dec_out.json).unwrap();
        assert_eq!(dv["ok"], true);
        assert_eq!(dec_out.buffers.len(), 1);
        assert!(std::str::from_utf8(&dec_out.buffers[0]).unwrap().contains("<svg"));

        // Unadvertised key must return NOT_FOUND (§5.2).
        let bad_dec = make_req(4, "cart1", 0, 1, "decode", json!({ "key": "f".repeat(64) }));
        let bdv: Value = serde_json::from_str(&sess.dispatch_wire(&bad_dec, &[]).json).unwrap();
        assert_eq!(bdv["ok"], false);
        assert_eq!(bdv["error"]["code"], "NOT_FOUND");
    }

    #[test]
    fn t10_parametric_bio_nodes_lower_to_paths_and_svg() {
        let mut sess = WasmSession::new();
        let tpl_bytes = std::fs::read(
            repo_root().join("corpus/templates/pathways/pathway_crispr_cas9_editing.figsmith"),
        )
        .unwrap();
        let open_req = make_req(
            1,
            "crispr1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": tpl_bytes.len(), "sha256": sha256_hex(&tpl_bytes), "mime": "application/json" },
                "assets": []
            }),
        );
        let ov: Value = serde_json::from_str(&sess.dispatch_wire(&open_req, &[tpl_bytes]).json).unwrap();
        assert_eq!(ov["ok"], true);
        let doc = sess.current_document().unwrap();
        let dl = lower::lower(doc, &sess.spatial.as_ref().unwrap().geometry);
        let path_count = dl
            .items
            .iter()
            .filter(|i| matches!(i, display::Item::Path { .. }))
            .count();
        assert!(path_count > 10, "expected rich parametric DNA/connector paths, got {path_count}");
        let svg = to_svg(&dl, &sess.assets());
        assert!(svg.starts_with("<svg ") && svg.contains("<path "));
    }

    #[cfg(feature = "export")]
    #[test]
    fn t11_png_tile_decode_mip_and_edge_clipping() {
        // Generate a 300x200 RGBA PNG via `png` crate -> 2x1 tiles at level 0 (256x200 + 44x200).
        let (w, h) = (300u32, 200u32);
        let pixels = vec![180u8; (w * h * 4) as usize];
        let mut raw_png = Vec::new();
        {
            let mut enc = png::Encoder::new(&mut raw_png, w, h);
            enc.set_color(png::ColorType::Rgba);
            enc.set_depth(png::BitDepth::Eight);
            enc.write_header().unwrap().write_image_data(&pixels).unwrap();
        }
        let tile0 = crop_png_tile(
            &raw_png,
            &TileSrc {
                digest: HashHex::new(sha256_hex(&raw_png)).unwrap(),
                level: 0,
                x: 0,
                y: 0,
            },
        )
        .unwrap();
        assert_eq!(png_dimensions(&tile0), Some((256, 200)));

        let tile1 = crop_png_tile(
            &raw_png,
            &TileSrc {
                digest: HashHex::new(sha256_hex(&raw_png)).unwrap(),
                level: 0,
                x: 1,
                y: 0,
            },
        )
        .unwrap();
        assert_eq!(png_dimensions(&tile1), Some((44, 200)));

        let tile_l1 = crop_png_tile(
            &raw_png,
            &TileSrc {
                digest: HashHex::new(sha256_hex(&raw_png)).unwrap(),
                level: 1,
                x: 0,
                y: 0,
            },
        )
        .unwrap();
        assert_eq!(png_dimensions(&tile_l1), Some((150, 100)));
    }

    #[cfg(feature = "export")]
    #[test]
    fn t12_reviewer_audit_with_shaped_arimo_and_stix_fonts() {
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);
        open_sample(&mut sess);

        let audit_req = make_req(
            2,
            "doc1",
            0,
            1,
            "audit",
            json!({ "target": { "format": "pdf", "dpi": null } }),
        );
        let av: Value = serde_json::from_str(&sess.dispatch_wire(&audit_req, &[]).json).unwrap();
        assert_eq!(av["ok"], true);
        let checks = av["result"]["checks"].as_array().unwrap();
        assert_eq!(checks.len(), 15, "Reviewer #2 must report all 15 rules FIG-001..FIG-015");
        // Verify FIG-002 (glyph tofu) & FIG-005 (shaped overlap) are complete with zero errors!
        for rule in ["FIG-002", "FIG-005"] {
            let c = checks.iter().find(|c| c["rule"] == rule).unwrap();
            assert_eq!(c["status"], "complete", "{rule} should be complete with bundled fonts");
        }
        assert!(av["result"]["errors"].as_array().unwrap().is_empty());
    }

    #[cfg(feature = "export")]
    #[test]
    fn t13_export_svg_pdf_png_and_tiff() {
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);
        open_sample(&mut sess);

        // SVG
        let r_svg = sess.dispatch_wire(
            &make_req(2, "doc1", 0, 1, "export", json!({ "target": { "format": "svg", "dpi": null }, "allowWarnings": true })),
            &[],
        );
        let vs: Value = serde_json::from_str(&r_svg.json).unwrap();
        assert_eq!(vs["ok"], true, "svg export failed: {vs}");
        assert_eq!(r_svg.buffers.len(), 1);
        assert!(std::str::from_utf8(&r_svg.buffers[0]).unwrap().contains("<svg"));

        // Type-42 PDF
        let r_pdf = sess.dispatch_wire(
            &make_req(3, "doc1", 0, 1, "export", json!({ "target": { "format": "pdf", "dpi": null }, "allowWarnings": true })),
            &[],
        );
        let vp: Value = serde_json::from_str(&r_pdf.json).unwrap();
        assert_eq!(vp["ok"], true, "pdf export failed: {vp}");
        assert!(r_pdf.buffers[0].starts_with(b"%PDF-"));

        // PNG 300 DPI
        let r_png = sess.dispatch_wire(
            &make_req(4, "doc1", 0, 1, "export", json!({ "target": { "format": "png", "dpi": 300 }, "allowWarnings": true })),
            &[],
        );
        let vn: Value = serde_json::from_str(&r_png.json).unwrap();
        assert_eq!(vn["ok"], true, "png export failed: {vn}");
        assert!(r_png.buffers[0].starts_with(&[0x89, b'P', b'N', b'G']));

        // LZW TIFF 300 DPI
        let r_tif = sess.dispatch_wire(
            &make_req(5, "doc1", 0, 1, "export", json!({ "target": { "format": "tiff", "dpi": 300 }, "allowWarnings": true })),
            &[],
        );
        let vt: Value = serde_json::from_str(&r_tif.json).unwrap();
        assert_eq!(vt["ok"], true, "tiff export failed: {vt}");
        assert!(
            r_tif.buffers[0].starts_with(b"II*\0") || r_tif.buffers[0].starts_with(b"MM\0*")
        );

        // Issue #3 regression: PLOS-PACE (132.1 x 120 mm) exported at 600 DPI must stay at
        // 3120 x 2835 / 600 DPI when under the 10 MB cap (never capped at 300 DPI).
        let mut plos_val: Value = serde_json::from_slice(&sample_doc_json()).unwrap();
        plos_val["documentId"] = json!("plos-pace-600");
        plos_val["journalPreset"] = json!("plos-pace");
        plos_val["artboard"]["widthMm"] = json!(132.1);
        plos_val["artboard"]["heightMm"] = json!(120);
        plos_val["nodes"]["txt1"]["fontPt"] = json!(9);
        let plos_doc: figsmith_core::schema::FigSmithDocV1 =
            serde_json::from_value(plos_val).unwrap();
        let plos_bytes =
            figsmith_core::canon::to_canonical_bytes(&serde_json::to_value(&plos_doc).unwrap())
                .unwrap();
        let plos_hash = figsmith_core::io::document_sha256(&plos_doc).unwrap();
        let mut plos_sess = WasmSession::new();
        load_bundled_fonts(&mut plos_sess);
        let open_plos = plos_sess.dispatch_wire(
            &make_req(
                1,
                "plos-pace-600",
                0,
                1,
                "open",
                json!({
                    "file": { "index": 0, "bytes": plos_bytes.len(), "sha256": plos_hash, "mime": "application/json" },
                    "assets": []
                }),
            ),
            &[plos_bytes],
        );
        let vo: Value = serde_json::from_str(&open_plos.json).unwrap();
        assert_eq!(vo["ok"], true, "open plos-pace failed: {vo}");
        let r_plos_tif = plos_sess.dispatch_wire(
            &make_req(
                2,
                "plos-pace-600",
                0,
                1,
                "export",
                json!({ "target": { "format": "tiff", "dpi": 600 }, "allowWarnings": true }),
            ),
            &[],
        );
        let vpt: Value = serde_json::from_str(&r_plos_tif.json).unwrap();
        assert_eq!(vpt["ok"], true, "plos-pace 600 DPI tiff export failed: {vpt}");
        let tif_bytes = &r_plos_tif.buffers[0];
        assert!(tif_bytes.len() < 10_000_000);
        let little = tif_bytes.starts_with(b"II*\0");
        assert!(little || tif_bytes.starts_with(b"MM\0*"));
        let u16_at = |o: usize| {
            let b = [tif_bytes[o], tif_bytes[o + 1]];
            if little { u16::from_le_bytes(b) } else { u16::from_be_bytes(b) }
        };
        let u32_at = |o: usize| {
            let b = [tif_bytes[o], tif_bytes[o + 1], tif_bytes[o + 2], tif_bytes[o + 3]];
            if little { u32::from_le_bytes(b) } else { u32::from_be_bytes(b) }
        };
        let ifd = u32_at(4) as usize;
        let entries = u16_at(ifd) as usize;
        let (mut w, mut h, mut x_dpi) = (0u32, 0u32, 0u32);
        for i in 0..entries {
            let e = ifd + 2 + i * 12;
            let tag = u16_at(e);
            let typ = u16_at(e + 2);
            let val = if typ == 3 { u16_at(e + 8) as u32 } else { u32_at(e + 8) };
            match tag {
                256 => w = val,
                257 => h = val,
                282 => {
                    let off = u32_at(e + 8) as usize;
                    let num = u32_at(off);
                    let den = u32_at(off + 4);
                    x_dpi = num / den;
                }
                _ => {}
            }
        }
        assert_eq!((w, h), (3120, 2835), "PLOS-PACE 132.1x120mm @ 600 DPI must be 3120x2835");
        assert_eq!(x_dpi, 600, "PLOS-PACE TIFF under 10 MB must remain at 600 DPI");
    }

    #[cfg(feature = "export")]
    #[test]
    fn t14_save_plain_and_portable_figsmithz_roundtrip() {
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);
        open_sample(&mut sess);

        // Plain canonical `.figsmith`
        let r_plain = sess.dispatch_wire(
            &make_req(2, "doc1", 0, 1, "save", json!({ "portable": false })),
            &[],
        );
        let vp: Value = serde_json::from_str(&r_plain.json).unwrap();
        assert_eq!(vp["ok"], true);
        assert_eq!(r_plain.buffers[0][0], b'{');

        // Portable `.figsmithz` ZIP
        let r_zip = sess.dispatch_wire(
            &make_req(3, "doc1", 0, 1, "save", json!({ "portable": true })),
            &[],
        );
        let vz: Value = serde_json::from_str(&r_zip.json).unwrap();
        assert_eq!(vz["ok"], true, "portable save failed: {vz}");
        let zip_bytes = r_zip.buffers[0].clone();
        assert!(zip_bytes.starts_with(b"PK\x03\x04"));

        // Reopen `.figsmithz` in a brand-new empty session with zero packs!
        let mut sess2 = WasmSession::new();
        let reopen_req = make_req(
            1,
            "doc2",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": zip_bytes.len(), "sha256": sha256_hex(&zip_bytes), "mime": "application/zip" },
                "assets": []
            }),
        );
        let ro: Value = serde_json::from_str(&sess2.dispatch_wire(&reopen_req, &[zip_bytes]).json).unwrap();
        assert_eq!(ro["ok"], true, "reopen figsmithz failed: {ro}");
        assert_eq!(sess2.current_document().unwrap().title, "WASM Test Figure");
    }

    #[test]
    fn t15_wasm_bindgen_staged_buffer_dispatch_and_reply() {
        let mut sess = WasmSession::new();
        let bytes = sample_doc_json();
        let idx = sess.stage_buffer(&bytes);
        assert_eq!(idx, 0);
        let req = make_req(
            1,
            "doc1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": bytes.len(), "sha256": sha256_hex(&bytes), "mime": "application/json" },
                "assets": []
            }),
        );
        let reply = sess.dispatch(&req);
        let v: Value = serde_json::from_str(&reply.json()).unwrap();
        assert_eq!(v["ok"], true);
        assert_eq!(reply.buffer_count(), 0);

        let mut save_reply = sess.dispatch(&make_req(2, "doc1", 0, 1, "save", json!({ "portable": false })));
        assert_eq!(save_reply.buffer_count(), 1);
        let buf = save_reply.take_buffer(0).unwrap();
        assert_eq!(buf[0], b'{');
        assert!(save_reply.take_buffer(0).is_none());
    }

    #[cfg(feature = "export")]
    #[test]
    fn t16_link_hydrates_linked_panel_with_verified_png_media() {
        let mut sess = WasmSession::new();
        let mut doc_v: Value = serde_json::from_slice(&sample_doc_json()).unwrap();
        let png = encode_solid_white_png_512().unwrap();
        let png_sha = sha256_hex(&png);
        doc_v["layers"][0]["roots"].as_array_mut().unwrap().push(json!("panel1"));
        doc_v["nodes"]["panel1"] = json!({
            "type": "linked_panel",
            "id": "panel1",
            "name": "Blot",
            "visible": true,
            "locked": false,
            "opacity": 1,
            "creditIds": [],
            "originMm": [45, 10],
            "scale": 1,
            "rotationDeg": 0,
            "widthMm": 30,
            "heightMm": 20,
            "sourceId": "panel1"
        });
        doc_v["provenance"]["panel1"] = json!({
            "selector": { "app": "local", "kind": "image", "file": "data/blot.png", "key": "blot" },
            "render": { "preset": "nature-1col", "widthMm": 30, "heightMm": 20, "dpi": 300, "format": "png" },
            "history": [{
                "appVersion": "1.0.0",
                "sourceSha256": png_sha,
                "rawInputSha256s": [png_sha],
                "reproScriptSha256": null,
                "modality": "blot",
                "media": {
                    "mime": "image/png",
                    "sha256": png_sha,
                    "bytes": png.len(),
                    "nativePx": [512, 512],
                    "umPerPx": null,
                    "embeddedBarVerified": false
                },
                "audit": []
            }]
        });
        let doc_bytes = serde_json::to_vec(&doc_v).unwrap();
        let open_req = make_req(
            1,
            "doc1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": doc_bytes.len(), "sha256": sha256_hex(&doc_bytes), "mime": "application/json" },
                "assets": [{ "index": 1, "bytes": png.len(), "sha256": png_sha, "mime": "image/png" }]
            }),
        );
        let ov: Value = serde_json::from_str(&sess.dispatch_wire(&open_req, &[doc_bytes, png.clone()]).json).unwrap();
        assert_eq!(ov["ok"], true, "open with linked panel failed: {ov}");

        let link_req = make_req(
            2,
            "doc1",
            0,
            1,
            "link",
            json!({
                "nodeId": "panel1",
                "source": doc_v["provenance"]["panel1"],
                "media": { "index": 0, "bytes": png.len(), "sha256": png_sha, "mime": "image/png" }
            }),
        );
        let lv: Value = serde_json::from_str(&sess.dispatch_wire(&link_req, &[png]).json).unwrap();
        assert_eq!(lv["ok"], true, "link failed: {lv}");
    }

    #[test]
    fn t17_cache_epoch_bump_invalidates_stale_advertised_keys() {
        let mut sess = WasmSession::new();
        let pack_bytes = std::fs::read(repo_root().join("corpus/packs/pack-core-hero.fspack")).unwrap();
        sess.load_pack_bytes(&pack_bytes, None).unwrap();

        let tpl_bytes = std::fs::read(
            repo_root().join("corpus/templates/pathways/pathway_cart_tcr_signaling.figsmith"),
        )
        .unwrap();
        let open_req = make_req(
            1,
            "cart2",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": tpl_bytes.len(), "sha256": sha256_hex(&tpl_bytes), "mime": "application/json" },
                "assets": []
            }),
        );
        let _: Value = serde_json::from_str(&sess.dispatch_wire(&open_req, &[tpl_bytes]).json).unwrap();

        let doc = sess.current_document().unwrap();
        let frame1 = make_req(
            2,
            "cart2",
            0,
            1,
            "frame",
            json!({
                "camera": {
                    "world": { "x": 0, "y": 0, "w": doc.artboard.width_mm, "h": doc.artboard.height_mm },
                    "cssPx": [1000, ((1000.0 * doc.artboard.height_mm / doc.artboard.width_mm).round() as u32)],
                    "dpr": 2
                },
                "selected": []
            }),
        );
        let fv1: Value = serde_json::from_str(&sess.dispatch_wire(&frame1, &[]).json).unwrap();
        let key1 = fv1["result"]["draw"]
            .as_array()
            .unwrap()
            .iter()
            .find(|d| d["op"] == "sprite")
            .unwrap()["key"]
            .as_str()
            .unwrap()
            .to_owned();

        // Bump cacheEpoch=2 with an off-page camera so key1 is no longer advertised!
        let frame2 = make_req(
            3,
            "cart2",
            0,
            2,
            "frame",
            json!({
                "camera": { "world": { "x": 5000, "y": 5000, "w": 100, "h": 100 }, "cssPx": [100, 100], "dpr": 1 },
                "selected": []
            }),
        );
        let fv2: Value = serde_json::from_str(&sess.dispatch_wire(&frame2, &[]).json).unwrap();
        assert_eq!(fv2["ok"], true);
        assert_eq!(fv2["cacheEpoch"], 2);

        let stale_dec = make_req(4, "cart2", 0, 2, "decode", json!({ "key": key1 }));
        let sdv: Value = serde_json::from_str(&sess.dispatch_wire(&stale_dec, &[]).json).unwrap();
        assert_eq!(sdv["ok"], false);
        assert_eq!(sdv["error"]["code"], "NOT_FOUND");
    }

    #[test]
    fn t18_get_icon_svgs_json_batch_hydration_and_search_limit_cap() {
        let mut sess = WasmSession::new();
        let pack_bytes = std::fs::read(repo_root().join("corpus/packs/pack-core-hero.fspack"))
            .expect("pack-core-hero.fspack exists");
        sess.load_pack_bytes(&pack_bytes, None).unwrap();

        // Search with a limit > 500 to verify the raised 4000-item cap and collect real icon IDs.
        let search_req = make_req(
            1,
            "doc1",
            0,
            1,
            "search",
            json!({
                "query": "cell protein membrane tube receptor acid virus mouse blood brain heart dna rna enzyme antibody tissue nucleus organ arrow plate vial flask ion ing tion ate ine ose ide",
                "zeroOnly": false,
                "limit": 4000
            }),
        );
        let sv: Value = serde_json::from_str(&sess.dispatch_wire(&search_req, &[]).json).unwrap();
        assert_eq!(sv["ok"], true);
        let items = sv["result"]["items"].as_array().unwrap();
        assert!(
            items.len() > 500,
            "expected > 500 hits when limit=4000 on 3,500-icon pack, got {}",
            items.len()
        );

        let id0 = items[0]["iconId"].as_str().unwrap().to_owned();
        let id1 = items[1]["iconId"].as_str().unwrap().to_owned();
        let id2 = items[2]["iconId"].as_str().unwrap().to_owned();

        // Query a mix of valid IDs (with a duplicate) and unknown / malformed IDs.
        let ids_json = json!([
            id0,
            id1,
            id0,
            "nonexistent_icon_id_xyz",
            "bad/id!with spaces",
            id2
        ])
        .to_string();
        let out_json = sess.get_icon_svgs_json(&ids_json);
        let map: BTreeMap<String, String> =
            serde_json::from_str(&out_json).expect("get_icon_svgs_json must return a JSON object");

        assert_eq!(map.len(), 3, "only the 3 known icon IDs should be returned");
        for known in [&id0, &id1, &id2] {
            let svg = map
                .get(known)
                .unwrap_or_else(|| panic!("missing SVG for known icon '{known}'"));
            assert!(
                svg.contains("<svg"),
                "expected real <svg markup for '{known}', got prefix: {:?}",
                &svg[..svg.len().min(64)]
            );
        }
        assert!(!map.contains_key("nonexistent_icon_id_xyz"));
        assert!(!map.contains_key("bad/id!with spaces"));

        // Invalid / empty inputs must return "{}" safely without panicking.
        assert_eq!(sess.get_icon_svgs_json("[]"), "{}");
        assert_eq!(sess.get_icon_svgs_json("not valid json"), "{}");
        assert_eq!(sess.get_icon_svgs_json("{\"not\":\"an array\"}"), "{}");
    }

    #[test]
    fn t19_v2_design_properties_open_lower_and_save() {
        let mut sess = WasmSession::new();
        let doc = json!({
            "schemaVersion": "figsmith-v1.0.0",
            "documentId": "v2doc",
            "title": "V2 Design Props",
            "journalPreset": "nature-2col",
            "artboard": {
                "widthMm": 183,
                "heightMm": 100,
                "unit": "mm",
                "bleedMm": 0,
                "backgroundHex": "#FFFFFF"
            },
            "theme": {
                "paletteId": "editorial",
                "slots": ["#47A3B8", "#5B8CD6", "#E06A65", "#E89C52", "#5EB386", "#8B7ACC"],
                "stroke": "#233044"
            },
            "layers": [
                { "id": "main", "name": "Main", "visible": true, "locked": false, "roots": ["s1", "s2", "c1", "c2", "c3", "plate1"] }
            ],
            "nodes": {
                "s1": {
                    "type": "shape",
                    "id": "s1",
                    "name": "Dashed Box",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "originMm": [10, 10],
                    "scale": 1,
                    "rotationDeg": 0,
                    "flipX": true,
                    "shadow": true,
                    "kind": "rect",
                    "widthMm": 24,
                    "heightMm": 16,
                    "radiusMm": 2,
                    "fill": "slot1",
                    "stroke": "stroke",
                    "strokePt": 1,
                    "strokeDash": "dashed"
                },
                "s2": {
                    "type": "shape",
                    "id": "s2",
                    "name": "Dotted Box",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "originMm": [70, 10],
                    "scale": 1,
                    "rotationDeg": 0,
                    "flipY": true,
                    "kind": "rect",
                    "widthMm": 24,
                    "heightMm": 16,
                    "radiusMm": 2,
                    "fill": "slot2",
                    "stroke": "stroke",
                    "strokePt": 1,
                    "strokeDash": "dotted"
                },
                "c1": {
                    "type": "connector",
                    "id": "c1",
                    "name": "Stim",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "from": { "nodeId": "s1", "port": "east" },
                    "to": { "nodeId": "s2", "port": "west" },
                    "kind": "stimulation",
                    "route": "curve",
                    "stroke": "stroke",
                    "strokePt": 0.65,
                    "bendMm": 8.5,
                    "badge": "+P"
                },
                "c2": {
                    "type": "connector",
                    "id": "c2",
                    "name": "Mod",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "from": { "nodeId": "s1", "port": "south" },
                    "to": { "nodeId": "s2", "port": "south" },
                    "kind": "modulation",
                    "route": "curve",
                    "stroke": "stroke",
                    "strokePt": 0.65,
                    "bendMm": -6.0,
                    "badge": "Ub"
                },
                "c3": {
                    "type": "connector",
                    "id": "c3",
                    "name": "NecStim",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "from": { "nodeId": "s1", "port": "north" },
                    "to": { "nodeId": "s2", "port": "north" },
                    "kind": "necessary_stimulation",
                    "route": "straight",
                    "stroke": "stroke",
                    "strokePt": 0.65
                },
                "plate1": {
                    "type": "microplate",
                    "id": "plate1",
                    "name": "Viability",
                    "visible": true,
                    "locked": false,
                    "opacity": 1,
                    "creditIds": [],
                    "originMm": [110, 10],
                    "scale": 1,
                    "rotationDeg": 0,
                    "format": 6,
                    "widthMm": 50,
                    "wells": [
                        { "value": 10, "status": "ok", "fill": null },
                        { "value": 20, "status": "ok", "fill": null },
                        { "value": 40, "status": "ok", "fill": null },
                        { "value": 60, "status": "ok", "fill": null },
                        { "value": 80, "status": "ok", "fill": null },
                        { "value": 95, "status": "ok", "fill": null }
                    ],
                    "sourceId": null,
                    "showColorbar": true,
                    "units": "% viability"
                }
            },
            "attribution": {},
            "provenance": {},
            "captionPanelRefs": null
        });
        let bytes = serde_json::to_vec(&doc).unwrap();
        let req = make_req(
            1,
            "v2doc",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": bytes.len(), "sha256": sha256_hex(&bytes), "mime": "application/json" },
                "assets": []
            }),
        );
        let ov: Value = serde_json::from_str(&sess.dispatch_wire(&req, &[bytes]).json).unwrap();
        assert_eq!(ov["ok"], true, "open V2 doc failed: {ov}");

        let d = sess.current_document().unwrap();
        let dl = lower::lower(d, &sess.spatial.as_ref().unwrap().geometry);
        let svg = to_svg(&dl, &sess.assets());
        assert!(svg.contains("stroke-dasharray"));
        assert!(svg.contains("+P"));
        assert!(svg.contains("Ub"));

        let save = sess.dispatch_wire(&make_req(2, "v2doc", 0, 1, "save", json!({ "portable": false })), &[]);
        let sv: Value = serde_json::from_str(&save.json).unwrap();
        assert_eq!(sv["ok"], true);
        let saved_str = std::str::from_utf8(&save.buffers[0]).unwrap();
        assert!(saved_str.contains("\"flipX\": true"));
        assert!(saved_str.contains("\"shadow\": true"));
        assert!(saved_str.contains("\"strokeDash\": \"dashed\""));
        assert!(saved_str.contains("\"necessary_stimulation\""));
        assert!(saved_str.contains("\"bendMm\": 8.5"));
        assert!(saved_str.contains("\"badge\": \"+P\""));
        assert!(saved_str.contains("\"showColorbar\": true"));
        assert!(saved_str.contains("\"units\": \"% viability\""));
        assert!(!saved_str.contains("\"flipY\": false"));
    }

    #[cfg(feature = "export")]
    #[test]
    fn t20_portable_save_without_fonts_produces_valid_bundle_and_indexed_png_crop_is_safe() {
        // 1. Portable save without fonts must satisfy io::load_any (>=512px preview rule)
        let mut sess = WasmSession::new();
        let doc_bytes = sample_doc_json();
        let open_req = make_req(
            1,
            "doc1",
            0,
            1,
            "open",
            json!({
                "file": { "index": 0, "bytes": doc_bytes.len(), "sha256": sha256_hex(&doc_bytes), "mime": "application/json" },
                "assets": []
            }),
        );
        let ov: Value = serde_json::from_str(&sess.dispatch_wire(&open_req, &[doc_bytes]).json).unwrap();
        assert_eq!(ov["ok"], true);
        let save = sess.dispatch_wire(&make_req(2, "doc1", 0, 1, "save", json!({ "portable": true })), &[]);
        let sv: Value = serde_json::from_str(&save.json).unwrap();
        assert_eq!(sv["ok"], true, "portable save without fonts failed: {sv}");
        let loaded = figsmith_core::io::load_any(&save.buffers[0]).expect("portable bundle must validate");
        assert_eq!(loaded.document().document_id.as_str(), "doc1");

        // 2. Indexed/palette PNG crops cleanly without panicking (uses post-expansion frame.color_type)
        let mut buf = Vec::new();
        {
            let mut enc = png::Encoder::new(&mut buf, 4, 4);
            enc.set_color(png::ColorType::Indexed);
            enc.set_depth(png::BitDepth::Eight);
            enc.set_palette(vec![255, 0, 0, 0, 255, 0]);
            let mut writer = enc.write_header().unwrap();
            writer.write_image_data(&[0, 1, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0]).unwrap();
        }
        let tile = crate::frame::TileSrc {
            digest: HashHex::new("a".repeat(64)).unwrap(),
            level: 0,
            x: 0,
            y: 0,
        };
        let cropped = crop_png_tile(&buf, &tile).expect("indexed PNG crop must succeed");
        assert_eq!(figsmith_core::io::png_dimensions(&cropped), Some((4, 4)));
    }

    fn open_doc(sess: &mut WasmSession, doc: &Value) {
        let bytes = serde_json::to_vec(doc).unwrap();
        let file = json!({ "index": 0, "bytes": bytes.len(), "sha256": sha256_hex(&bytes), "mime": "application/json" });
        let req = make_req(1, "pro", 0, 1, "open", json!({ "file": file, "assets": [] }));
        let v: Value = serde_json::from_str(&sess.dispatch_wire(&req, &[bytes]).json).unwrap();
        assert_eq!(v["ok"], true, "{v}");
    }

    #[cfg(feature = "export")]
    fn raster(fonts: &Fonts, svg: &str) -> Vec<u8> {
        let (w, h) = pro::raster();
        let tree = fonts.bundle.parse_svg(svg).expect("svg parses");
        let pix = figsmith_export::raster::render_pixmap(&tree, w, h).expect("renders");
        figsmith_export::raster::flatten_rgb8(&pix, [255; 3])
    }

    #[cfg(feature = "export")]
    #[test]
    fn t20_pro_fields_render_the_probed_pixels_and_encode() {
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);
        for case in pro::cases() {
            open_doc(&mut sess, &case.doc);
            let doc = sess.session.as_ref().unwrap().document();
            let fonts = sess.fonts.as_ref().unwrap();
            let dl = lower::lower(doc, &sess.spatial.as_ref().unwrap().geometry);
            let svg = to_svg(&dl, &sess.assets());
            assert_eq!(svg, to_svg(&dl, &sess.assets()), "{} is deterministic", case.name);
            let w = pro::raster().0 as usize;
            pro::check(&case, &raster(fonts, &svg), w);
            let target = |format| Target { format, dpi: None };
            let clean = crate::export::encode(doc, &svg, target(TargetFormat::Svg), fonts).unwrap();
            pro::check(&case, &raster(fonts, std::str::from_utf8(&clean.bytes).unwrap()), w);
            let pdf = crate::export::encode(doc, &svg, target(TargetFormat::Pdf), fonts).unwrap();
            assert!(crate::export::format_ok(target(TargetFormat::Pdf), &pdf.bytes));
        }
    }

    #[test]
    fn t21_frames_and_hits_address_page_nodes_for_every_instance() {
        for case in pro::cases() {
            let mut sess = WasmSession::new();
            open_doc(&mut sess, &case.doc);
            let params = json!({ "camera": { "world": { "x": 0, "y": 0, "w": 183, "h": 100 },
                "cssPx": [1830, 1000], "dpr": 1 }, "selected": [] });
            let req = make_req(2, "pro", 0, 1, "frame", params);
            let v: Value = serde_json::from_str(&sess.dispatch_wire(&req, &[]).json).unwrap();
            assert_eq!(v["ok"], true, "{}: {v}", case.name);
            let nodes = case.doc["nodes"].as_object().unwrap();
            for d in v["result"]["draw"].as_array().unwrap() {
                if let Some(id) = d["id"].as_str() {
                    assert!(nodes.contains_key(id), "{}: {id} is not a page node", case.name);
                }
            }
            if case.name == "repeats" {
                let n = |id: &str| {
                    let draws = v["result"]["draw"].as_array().unwrap();
                    draws.iter().filter(|d| d["id"] == id && d["op"] == "path").count()
                };
                assert_eq!((n("petal"), n("cell"), n("bead")), (4, 6, 3));
                let req = make_req(3, "pro", 0, 1, "hit", json!({ "at": [103, 30], "toleranceMm": 0.5 }));
                let h: Value = serde_json::from_str(&sess.dispatch_wire(&req, &[]).json).unwrap();
                assert_eq!(h["result"]["ids"], json!(["grid"]), "the last cell selects its group");
            }
        }
    }

    #[cfg(feature = "export")]
    #[test]
    fn t22_linked_panels_crop_clip_and_zoom() {
        let side = 200u32;
        let mut buf = Vec::new();
        {
            let mut enc = png::Encoder::new(&mut buf, side, side);
            enc.set_color(png::ColorType::Rgb);
            let mut px = Vec::new();
            for y in 0..side {
                for x in 0..side {
                    px.extend(match (x < side / 2, y < side / 2) {
                        (true, true) => [255, 0, 0],
                        (false, true) => [0, 255, 0],
                        (true, false) => [0, 0, 255],
                        (false, false) => [0, 0, 0],
                    });
                }
            }
            enc.write_header().unwrap().write_image_data(&px).unwrap();
        }
        let sha = sha256_hex(&buf);
        let case = pro::panel_case(&sha, buf.len() as u64, side);
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);
        sess.media.insert(HashHex::new(sha).unwrap(), buf);
        let doc: FigSmithDocV1 = serde_json::from_value(case.doc.clone()).unwrap();
        let tree = figsmith_core::schema::validate(&doc).unwrap();
        let fonts = sess.fonts.as_ref().unwrap();
        let index = SpatialIndex::build(&doc, &tree, &ShapedMetrics { fonts });
        let svg = to_svg(&lower::lower(&doc, &index.geometry), &sess.assets());
        pro::check(&case, &raster(fonts, &svg), pro::raster().0 as usize);
    }

    #[cfg(feature = "export")]
    #[test]
    fn t23_outlined_text_leaves_no_live_text() {
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);
        let doc = pro::scene(
            vec![pro::text("t", 10.0, 30.0, "Ink", 40.0, json!({"outlined": true, "haloHex": "#FF0000"}))],
            json!({}),
        );
        open_doc(&mut sess, &doc);
        let d = sess.session.as_ref().unwrap().document();
        let svg = to_svg(&lower::lower(d, &sess.spatial.as_ref().unwrap().geometry), &sess.assets());
        assert!(!svg.contains("<text") && svg.contains("stroke=\"#FF0000\"") && svg.contains("fill=\"#000000\""));
    }

    #[test]
    fn t24_lines_of_text_on_a_path_join_with_one_space() {
        let mut sess = WasmSession::new();
        let doc = pro::scene(
            vec![
                pro::path("rail", &[[10.0, 50.0], [170.0, 50.0]], false, json!({})),
                pro::text("t", 0.0, 0.0, "ab\ncd", 10.0, json!({"pathId": "rail"})),
            ],
            json!({}),
        );
        open_doc(&mut sess, &doc);
        let d = sess.session.as_ref().unwrap().document();
        let dl = lower::lower(d, &sess.spatial.as_ref().unwrap().geometry);
        let lines = dl.items.iter().find_map(|i| match i {
            crate::display::Item::Text { t, .. } => Some(t.lines.clone()),
            _ => None,
        });
        let text: Vec<String> = lines
            .unwrap()
            .iter()
            .map(|l| l.iter().map(|r| r.text.as_str()).collect())
            .collect();
        assert_eq!(text, ["ab cd"]);
    }

    #[cfg(feature = "export")]
    #[test]
    fn t25_wasm_audits_linked_svg_physical_units_colors_rasters_and_exports_bleed_pdf() {
        let mut sess = WasmSession::new();
        load_bundled_fonts(&mut sess);

        // 1. Pixelogy mm-viewBox SVG (`width="89.000mm" height="60.000mm" viewBox="0 0 89.000 60.000"`,
        //    `font-size="2.469"` = 7.0 pt, `stroke-width="0.265"` = 0.75 pt) + BondSmith pt-viewBox SVG
        //    (`width="89.00pt" height="60.00pt" viewBox="0 0 89.00 60.00"`, `font-size="7.00"`, `stroke-width="0.60"`)
        //    MUST BOTH PASS `FIG-001` & `FIG-008` in WASM!
        let pix_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="89.000mm" height="60.000mm" viewBox="0 0 89.000 60.000"><rect x="2" y="2" width="40" height="20" fill="#0072B2" stroke="#111827" stroke-width="0.265"/><text x="4" y="15" font-family="Arimo" font-size="2.469" fill="#111827">Pixelogy 7pt</text></svg>"##;
        let pix_sha = sha256_hex(pix_svg);
        let bs_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="89.00pt" height="60.00pt" viewBox="0 0 89.00 60.00"><line x1="5" y1="5" x2="35" y2="5" stroke="#111827" stroke-width="0.60"/><text x="5" y="25" font-family="Arimo" font-size="7.00" fill="#111827">CH3</text></svg>"##;
        let bs_sha = sha256_hex(bs_svg);

        // 2. Hostile red+green + microscopic 0.5pt (`width="89mm" viewBox="0 0 10000 10000" font-size="20"`)
        //    + scientific-notation hairline (`stroke-width="1e-1"` in pt viewBox = 0.10 pt < 0.25 pt)
        //    MUST BE CAUGHT by WASM `SessionLinkedArt::inspect` (`FIG-001`, `FIG-004`, `FIG-008`)!
        let bad_svg = br##"<svg xmlns="http://www.w3.org/2000/svg" width="89.00pt" height="60.00pt" viewBox="0 0 89.00 60.00"><rect x="2" y="2" width="20" height="20" fill="#FF0000" stroke="#111827" stroke-width="1e-1"/><rect x="25" y="2" width="20" height="20" fill="#00AA00"/><text x="4" y="40" font-family="Arimo" font-size="3.0" fill="#111827">Tiny</text></svg>"##;
        let bad_sha = sha256_hex(bad_svg);

        sess.media.insert(HashHex::new(pix_sha.clone()).unwrap(), pix_svg.to_vec());
        sess.media.insert(HashHex::new(bs_sha.clone()).unwrap(), bs_svg.to_vec());
        sess.media.insert(HashHex::new(bad_sha.clone()).unwrap(), bad_svg.to_vec());

        let insp = SessionLinkedArt {
            media: &sess.media,
            fonts: sess.fonts.as_ref(),
        };
        let pix_art = insp.inspect(&HashHex::new(pix_sha).unwrap()).unwrap();
        assert!((pix_art.min_font_pt.unwrap() - 7.0).abs() < 0.02, "{pix_art:?}");
        assert!((pix_art.min_stroke_pt.unwrap() - 0.75).abs() < 0.02, "{pix_art:?}");
        assert_eq!(pix_art.missing_glyphs, 0);

        let bs_art = insp.inspect(&HashHex::new(bs_sha).unwrap()).unwrap();
        assert!((bs_art.min_font_pt.unwrap() - 7.0).abs() < 1e-6, "{bs_art:?}");
        assert!((bs_art.min_stroke_pt.unwrap() - 0.60).abs() < 1e-6, "{bs_art:?}");

        let bad_art = insp.inspect(&HashHex::new(bad_sha.clone()).unwrap()).unwrap();
        assert!((bad_art.min_font_pt.unwrap() - 3.0).abs() < 1e-6, "{bad_art:?}");
        assert!((bad_art.min_stroke_pt.unwrap() - 0.10).abs() < 1e-6, "{bad_art:?}");
        assert_eq!(bad_art.colors.len(), 3);

        // Verify full WASM `audit` flags `FIG-001`, `FIG-004`, and `FIG-008` on `bad_svg`!
        let mut bad_case = pro::panel_case(&bad_sha, bad_svg.len() as u64, 200).doc;
        bad_case["provenance"]["src"]["history"][0]["media"]["mime"] = json!("image/svg+xml");
        bad_case["provenance"]["src"]["history"][0]["media"]["nativePx"] = serde_json::Value::Null;
        bad_case["provenance"]["src"]["render"]["format"] = json!("svg");
        bad_case["provenance"]["src"]["render"]["widthMm"] = json!(60.0);
        bad_case["provenance"]["src"]["render"]["heightMm"] = json!(60.0);
        let bad_doc: FigSmithDocV1 = serde_json::from_value(bad_case).unwrap();
        let fonts = sess.fonts.as_ref().unwrap();
        let res = SessionResolver { media: &sess.media };
        let rep = figsmith_core::auditor::audit(
            &bad_doc,
            figsmith_core::auditor::Target::pdf(),
            &figsmith_core::auditor::AuditInputs {
                rev: 0,
                text_metrics: Some(&ShapedMetrics { fonts }),
                glyphs: Some(&crate::shaping::Coverage { fonts }),
                linked_art: Some(&insp),
                sources: Some(&res),
                scanner: None,
                encoded: None,
                portable_snapshot: true,
            },
        )
        .unwrap();
        assert!(rep.codes(figsmith_core::auditor::Rule::Fig001).contains(&"SMALL_TYPE"));
        assert!(rep.codes(figsmith_core::auditor::Rule::Fig004).contains(&"RED_GREEN"));
        assert!(rep.codes(figsmith_core::auditor::Rule::Fig008).contains(&"HAIRLINE"));

        // 3. WASM `bleed_mm = 3.0` export emits `/MediaBox`, `/BleedBox`, and `/TrimBox` in PDF
        //    and expands SVG `viewBox="-3 -3 189 106"` without clipping bleed artwork!
        let mut bleed_val = pro::scene(
            vec![pro::rect("bleed_bg", [-3.0, -3.0, 189.0, 106.0], "#0072B2", json!({}))],
            json!({}),
        );
        bleed_val["artboard"]["bleedMm"] = json!(3.0);
        let bleed_doc: FigSmithDocV1 = serde_json::from_value(bleed_val).unwrap();
        let b_tree = figsmith_core::schema::validate(&bleed_doc).unwrap();
        let b_idx = SpatialIndex::build(&bleed_doc, &b_tree, &ShapedMetrics { fonts });
        let lowered_svg = to_svg(&lower::lower(&bleed_doc, &b_idx.geometry), &sess.assets());
        assert!(lowered_svg.contains("viewBox=\"-3 -3 189 106\""), "{lowered_svg}");
        let enc_pdf = export::encode(
            &bleed_doc,
            &lowered_svg,
            figsmith_core::auditor::Target::pdf(),
            fonts,
        )
        .unwrap();
        let pdf_txt = String::from_utf8_lossy(&enc_pdf.bytes);
        assert!(pdf_txt.contains("/MediaBox"), "missing /MediaBox");
        assert!(pdf_txt.contains("/BleedBox"), "missing /BleedBox");
        assert!(pdf_txt.contains("/TrimBox"), "missing /TrimBox");
    }

    #[test]
    fn v4_wasm_engines_protein_boolean_routing_typeset_and_salience() {
        // 1. project_protein_json_inner
        let mut pdb = String::new();
        for i in 0..8 {
            let theta = (i as f64) * 100.0_f64.to_radians();
            let x = 2.3 * theta.cos();
            let y = 2.3 * theta.sin();
            let z = (i as f64) * 1.5;
            let resseq = i + 1;
            pdb.push_str(&format!(
                "ATOM  {:5}  CA  ALA A{:4}    {:8.3}{:8.3}{:8.3}  1.00 92.50           C  \n",
                resseq, resseq, x, y, z
            ));
        }
        let spec_json = serde_json::json!({
            "pdbOrCif": pdb,
            "renderStyle": "cartoon_ribbon",
            "colorMode": "alphafold_plddt",
            "pinnedResidues": ["A:ALA3"]
        })
        .to_string();
        let proj_str = project_protein_json_inner(&spec_json, 60.0, 60.0).unwrap();
        let proj_val: serde_json::Value = serde_json::from_str(&proj_str).unwrap();
        let paths = proj_val["paths"].as_array().unwrap();
        assert!(!paths.is_empty());
        assert!(paths[0]["d"].as_str().is_some_and(|s| !s.is_empty()));
        assert!(paths[0]["fillOpacity"].as_f64().is_some());
        assert!(paths[0]["strokeWidthMm"].as_f64().is_some());
        assert!(paths[0]["zDepth"].as_f64().is_some());
        let ports = proj_val["ports"].as_array().unwrap();
        assert_eq!(ports.len(), 1);
        assert!(ports[0]["xMm"].as_f64().is_some());
        assert!(ports[0]["yMm"].as_f64().is_some());
        assert!(ports[0]["normal2d"].as_array().is_some_and(|a| a.len() == 2));
        assert!(ports[0]["zDepth"].as_f64().is_some());
        assert!(ports[0]["occluded"].as_bool().is_some());
        assert_eq!(proj_val["stats"]["residueCount"].as_u64(), Some(8));

        // 2. boolean_op_svg_paths_inner
        let paths_json = serde_json::json!([
            "M0 0L10 0L10 10L0 10Z",
            "M5 0L15 0L15 10L5 10Z"
        ])
        .to_string();
        let bool_str = boolean_op_svg_paths_inner(&paths_json, "unite").unwrap();
        let bool_val: serde_json::Value = serde_json::from_str(&bool_str).unwrap();
        let area = bool_val["areaMm2"].as_f64().unwrap();
        assert!((area - 150.0).abs() < 2.0, "expected ~150 mm^2, got {area}");
        assert!(!bool_val["svgD"].as_str().unwrap().is_empty());

        // 3. route_connectors_json_inner
        let route_req = serde_json::json!({
            "connectors": [{
                "id": "c1",
                "source": { "x": 0.0, "y": 10.0, "dir": "east" },
                "target": { "x": 40.0, "y": 10.0, "dir": "west" },
                "style": "auto_orthogonal"
            }],
            "obstacles": [{
                "id": "obs1",
                "min_x": 15.0,
                "min_y": 2.0,
                "max_x": 25.0,
                "max_y": 18.0,
                "clearance_mm": 2.0
            }]
        })
        .to_string();
        let route_str = route_connectors_json_inner(&route_req).unwrap();
        let route_val: serde_json::Value = serde_json::from_str(&route_str).unwrap();
        let routed = route_val["routed"].as_array().unwrap();
        assert_eq!(routed.len(), 1);
        assert!(routed[0]["waypoints"].as_array().unwrap().len() >= 4);
        assert!(!routed[0]["svgD"].as_str().unwrap().is_empty());

        // 4. bio_typeset_json
        let ts_str = bio_typeset_json("TP53 mRNA at -20 C (10 uM)", "human_hgnc", "gene");
        let ts_val: serde_json::Value = serde_json::from_str(&ts_str).unwrap();
        let runs = ts_val["runs"].as_array().unwrap();
        assert!(runs.iter().any(|r| r["text"] == "TP53" && r["italic"] == true));
        assert!(ts_val["unicodeText"].as_str().unwrap().contains('\u{2212}'));

        // 5. spotlight_salience_json_inner
        let mut doc = FigSmithDocV1::new_empty(
            figsmith_core::schema::id("sal1"),
            "Salience",
            figsmith_core::schema::Preset::Nature1Col,
            60.0,
        );
        doc.nodes.insert(
            figsmith_core::schema::id("bg"),
            SceneNode::Shape(figsmith_core::schema::ShapeNode {
                id: figsmith_core::schema::id("bg"),
                name: "Tissue".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [2.0, 2.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: Some(VisualRole::Context),
                editorial_shader: None,
                kind: figsmith_core::schema::ShapeKind::Rect,
                width_mm: 70.0,
                height_mm: 50.0,
                radius_mm: 0.0,
                fill: Some(figsmith_core::schema::Paint::new("#FF3366").unwrap()),
                stroke: None,
                stroke_pt: 0.0,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
            }),
        );
        doc.nodes.insert(
            figsmith_core::schema::id("hero"),
            SceneNode::Shape(figsmith_core::schema::ShapeNode {
                id: figsmith_core::schema::id("hero"),
                name: "Enzyme".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [30.0, 20.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: Some(VisualRole::Focal),
                editorial_shader: None,
                kind: figsmith_core::schema::ShapeKind::Ellipse,
                width_mm: 10.0,
                height_mm: 10.0,
                radius_mm: 0.0,
                fill: Some(figsmith_core::schema::Paint::new("#888888").unwrap()),
                stroke: None,
                stroke_pt: 0.0,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
            }),
        );
        doc.layers[0].roots = vec![
            figsmith_core::schema::id("bg"),
            figsmith_core::schema::id("hero"),
        ];
        let doc_json = serde_json::to_string(&doc).unwrap();
        let sal_str = spotlight_salience_json_inner(&doc_json).unwrap();
        let sal_val: serde_json::Value = serde_json::from_str(&sal_str).unwrap();
        assert_eq!(sal_val["elements"].as_array().unwrap().len(), 2);
        assert!(sal_val["after"]["role_chroma_means"]["context"].as_f64().unwrap() <= 0.025 + 1e-6);
        assert!(sal_val["after"]["role_chroma_means"]["focal"].as_f64().unwrap() >= 0.11 - 1e-6);
    }

    #[test]
    fn wave3_wasm_dto_parity_camera_deny_unknown_and_route_camel_case() {
        let mut pdb = String::new();
        for i in 0..8 {
            let theta = (i as f64) * 100.0_f64.to_radians();
            pdb.push_str(&format!(
                "ATOM  {:5}  CA  ALA A{:4}    {:8.3}{:8.3}{:8.3}  1.00 90.00           C  \n",
                i + 1,
                i + 1,
                2.3 * theta.cos(),
                2.3 * theta.sin(),
                (i as f64) * 1.5
            ));
        }

        // 1. Nested `camera` on partial JSON must NOT silently reset to identity
        let id_str = project_protein_json_inner(
            &serde_json::json!({
                "source": pdb,
                "pinnedResidues": ["A:ALA1"]
            })
            .to_string(),
            60.0,
            60.0,
        )
        .unwrap();
        let rot_str = project_protein_json_inner(
            &serde_json::json!({
                "source": pdb,
                "camera": { "quat": [std::f64::consts::FRAC_1_SQRT_2, std::f64::consts::FRAC_1_SQRT_2, 0.0, 0.0], "zoom": 1.5 },
                "pinnedResidues": ["A:ALA1"]
            })
            .to_string(),
            60.0,
            60.0,
        )
        .unwrap();
        let id_v: Value = serde_json::from_str(&id_str).unwrap();
        let rot_v: Value = serde_json::from_str(&rot_str).unwrap();
        let dx = (id_v["ports"][0]["xMm"].as_f64().unwrap()
            - rot_v["ports"][0]["xMm"].as_f64().unwrap())
        .abs();
        let dy = (id_v["ports"][0]["yMm"].as_f64().unwrap()
            - rot_v["ports"][0]["yMm"].as_f64().unwrap())
        .abs();
        assert!(dx + dy > 1.0, "nested camera was ignored (dx={dx}, dy={dy})");

        // 2. Unknown fields must be rejected via deny_unknown_fields
        let bad_field = serde_json::json!({
            "source": pdb,
            "unknownCameraTypo": [1, 0, 0, 0]
        })
        .to_string();
        assert!(project_protein_json_inner(&bad_field, 60.0, 60.0).is_err());

        // 3. route_connectors_json accepts camelCase ObstacleRect & RouteOptions and emits camelCase CrossingJump
        let camel_route = serde_json::json!({
            "connectors": [
                {
                    "id": "horiz",
                    "source": { "x": 0.0, "y": 20.0, "dir": "east" },
                    "target": { "x": 40.0, "y": 20.0, "dir": "west" },
                    "style": "auto_orthogonal"
                },
                {
                    "id": "vert",
                    "source": { "x": 20.0, "y": 0.0, "dir": "south" },
                    "target": { "x": 20.0, "y": 40.0, "dir": "north" },
                    "style": "auto_orthogonal"
                }
            ],
            "obstacles": [{
                "id": "corner",
                "minX": 2.0,
                "minY": 2.0,
                "maxX": 8.0,
                "maxY": 8.0,
                "clearanceMm": 1.5
            }],
            "options": {
                "gridClearanceMm": 2.0,
                "bendPenalty": 8.0,
                "busSpacingMm": 1.5,
                "crossingJumpRadiusMm": 1.2
            }
        })
        .to_string();
        let rv: Value =
            serde_json::from_str(&route_connectors_json_inner(&camel_route).unwrap()).unwrap();
        let routed = rv["routed"].as_array().unwrap();
        assert_eq!(routed.len(), 2);
        let jumps = routed[1]["jumps"].as_array().unwrap();
        assert!(!jumps.is_empty(), "expected orthogonal crossing jump");
        assert_eq!(jumps[0]["overConnector"].as_str(), Some("vert"));
        assert_eq!(jumps[0]["underConnector"].as_str(), Some("horiz"));
        assert!((jumps[0]["radiusMm"].as_f64().unwrap() - 1.2).abs() < 1e-6);
    }

    #[test]
    fn wave3_wasm_lower_shaders_varwidth_extra_strokes_boolean_flip_and_sub_sup() {
        use figsmith_core::schema::{
            id, Baseline, BooleanOpKind, ExtraStroke, GroupNode, Paint, PathAnchor, Preset, Run,
            SceneNode, ShapeKind, ShapeNode, TextAlign, TextNode, VectorPathNode, WidthStopSpec,
            MM_PER_PT,
        };

        let mut doc = FigSmithDocV1::new_empty(id("wl"), "WasmLower", Preset::Nature1Col, 90.0);
        let mk_shape = |nid: &str, x: f64, y: f64, shader: Option<&str>| {
            SceneNode::Shape(ShapeNode {
                id: id(nid),
                name: nid.into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [x, y],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: shader.map(str::to_owned),
                kind: ShapeKind::Rect,
                width_mm: 16.0,
                height_mm: 12.0,
                radius_mm: 2.0,
                fill: Some(Paint::new("#4A90D9").unwrap()),
                stroke: Some(Paint::new("#1E293B").unwrap()),
                stroke_pt: 0.75,
                stroke_dash: None,
                corner_radius_mm: None,
                dash: None,
                sides: None,
                inner_radius_ratio: None,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
            })
        };

        // 1. rim_bevel + stipple shaders
        doc.nodes.insert(id("bevel_box"), mk_shape("bevel_box", 4.0, 4.0, Some("rim_bevel")));
        doc.nodes.insert(id("stipple_box"), mk_shape("stipple_box", 24.0, 4.0, Some("stipple")));

        // 2. Variable-width VectorPath WITH extra_strokes
        doc.nodes.insert(
            id("vw_extra"),
            SceneNode::VectorPath(VectorPathNode {
                id: id("vw_extra"),
                name: "VW".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [4.0, 22.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                anchors: vec![
                    PathAnchor { x: 0.0, y: 0.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                    PathAnchor { x: 20.0, y: 0.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                ],
                closed: false,
                fill: None,
                stroke: Some(Paint::new("#1E293B").unwrap()),
                stroke_pt: 1.0,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: Some(vec![ExtraStroke {
                    stroke: Paint::new("#E11D48").unwrap(),
                    stroke_pt: 2.0,
                    opacity: Some(0.5),
                    dash: None,
                    under_fill: Some(true),
                }]),
                dash: None,
                line_cap: None,
                line_join: None,
                marker_start: None,
                marker_end: None,
                subpaths: None,
                fill_rule: None,
                width_profile: Some(vec![
                    WidthStopSpec { t: 0.0, left_mm: 0.2, right_mm: 0.2 },
                    WidthStopSpec { t: 1.0, left_mm: 0.7, right_mm: 0.7 },
                ]),
                nib_angle_deg: None,
            }),
        );

        // 3. Boolean group with flip_x operand + Text child
        doc.nodes.insert(
            id("tri_f"),
            SceneNode::VectorPath(VectorPathNode {
                id: id("tri_f"),
                name: "TriF".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [50.0, 4.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: true,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                anchors: vec![
                    PathAnchor { x: 0.0, y: 0.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                    PathAnchor { x: 10.0, y: 5.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                    PathAnchor { x: 0.0, y: 10.0, in_x: None, in_y: None, out_x: None, out_y: None, smooth: None },
                ],
                closed: true,
                fill: Some(Paint::new("#2B6CB0").unwrap()),
                stroke: None,
                stroke_pt: 0.0,
                fill_gradient: None,
                fill_pattern: None,
                extra_strokes: None,
                dash: None,
                line_cap: None,
                line_join: None,
                marker_start: None,
                marker_end: None,
                subpaths: None,
                fill_rule: None,
                width_profile: None,
                nib_angle_deg: None,
            }),
        );
        doc.nodes.insert(id("cut_f"), mk_shape("cut_f", 50.0, 4.0, None));
        if let Some(SceneNode::Shape(s)) = doc.nodes.get_mut(&id("cut_f")) {
            s.width_mm = 5.0;
            s.height_mm = 10.0;
            s.radius_mm = 0.0;
        }
        doc.nodes.insert(
            id("kept_txt"),
            SceneNode::Text(TextNode {
                id: id("kept_txt"),
                name: "SubSup".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [4.0, 40.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                runs: vec![
                    Run {
                        text: "Ca".into(),
                        bold: false,
                        italic: false,
                        baseline: Baseline::Normal,
                        ink: Paint::new("#1E293B").unwrap(),
                    },
                    Run {
                        text: "2+".into(),
                        bold: false,
                        italic: false,
                        baseline: Baseline::Super,
                        ink: Paint::new("#1E293B").unwrap(),
                    },
                    Run {
                        text: "2".into(),
                        bold: false,
                        italic: false,
                        baseline: Baseline::Sub,
                        ink: Paint::new("#1E293B").unwrap(),
                    },
                ],
                font_pt: 10.0,
                align: TextAlign::Left,
                box_width_mm: None,
                font_family: None,
                line_height: None,
                letter_spacing_em: None,
                halo_hex: None,
                halo_pt: None,
                path_id: None,
                path_offset: None,
                outlined: None,
                bio_typeset: Some(true),
                species_mode: None,
            }),
        );
        doc.nodes.insert(
            id("bg_w"),
            SceneNode::Group(GroupNode {
                id: id("bg_w"),
                name: "BG".into(),
                visible: true,
                locked: false,
                opacity: 1.0,
                credit_ids: vec![],
                origin_mm: [0.0, 0.0],
                rotation_deg: 0.0,
                scale: 1.0,
                flip_x: false,
                flip_y: false,
                shadow: false,
                blend_mode: None,
                scale_x: None,
                scale_y: None,
                skew_x_deg: None,
                skew_y_deg: None,
                visual_role: None,
                editorial_shader: None,
                children: vec![id("tri_f"), id("cut_f"), id("kept_txt")],
                panel: None,
                clip_child_id: None,
                symbol_ref: None,
                repeat: None,
                boolean_op: Some(BooleanOpKind::Subtract),
            }),
        );
        doc.layers[0].roots = vec![id("bevel_box"), id("stipple_box"), id("vw_extra"), id("bg_w")];

        let tree = SceneTree::build(&doc).unwrap();
        let geom = SceneGeometry::build(&doc, &tree, &HeuristicTextMetrics::default());
        let dl = lower::lower(&doc, &geom);
        let sess = WasmSession::new();
        let svg = to_svg(&dl, &sess.assets());

        // rim_bevel emits evenodd crescent inside a clipPath
        assert!(svg.contains("fill-rule=\"evenodd\""), "rim_bevel evenodd missing");
        // stipple emits #2E3540 at 0.22 opacity
        assert!(svg.contains("fill=\"#2E3540\" fill-opacity=\"0.22\""), "stipple missing");
        // variable-width extra_stroke #E11D48 must be emitted
        assert!(svg.contains("stroke=\"#E11D48\""), "variable-width extra_stroke missing");
        // Text child in boolean group must survive, and sub/sup uses sub_sup_metrics (0.74 * 10pt)
        assert!(svg.contains(">Ca</tspan>"), "text child in boolean group was dropped");
        let expected_sub_mm = crate::geom::num(0.74 * 10.0 * MM_PER_PT);
        assert!(
            svg.contains(&format!("font-size=\"{expected_sub_mm}\"")),
            "expected sub_sup_metrics font-size {expected_sub_mm} in {svg}"
        );
        // Verify single-flip boolean area on `bg_w`
        let bool_item = dl
            .items
            .iter()
            .find_map(|it| match it {
                crate::display::Item::Path { id: pid, p, .. } if pid == &id("bg_w") => Some(p),
                _ => None,
            })
            .expect("boolean group path item");
        let bp = segs_to_bezpath(&bool_item.segs);
        let area = figsmith_geom::path_area(&bp).unwrap().abs();
        assert!(
            (area - 37.5).abs() < 0.5,
            "WASM boolean double-flip bug: expected ~37.5, got {area}"
        );
    }

    #[test]
    fn review5_load_pack_bytes_replaces_duplicate_zero_svg_dup_and_get_icon_credits_json() {
        let mut sess = WasmSession::new();
        let pack_bytes = std::fs::read(repo_root().join("corpus/packs/pack-core-hero.fspack"))
            .expect("pack-core-hero.fspack exists");

        // Load once, then load again with the same pack_id -> MUST replace, never duplicate!
        sess.load_pack_bytes(&pack_bytes, None).unwrap();
        let count1 = sess.loaded_icon_count();
        assert_eq!(sess.loaded_pack_count(), 1);
        assert!(
            sess.icons.is_empty(),
            "pack SVGs must not be duplicated into WasmSession.icons"
        );
        assert!(!sess.pack_icon_index.is_empty());

        sess.load_pack_bytes(&pack_bytes, None).unwrap();
        assert_eq!(
            sess.loaded_pack_count(),
            1,
            "reloading same pack_id must replace existing pack entry"
        );
        assert_eq!(sess.loaded_icon_count(), count1);
        assert!(sess.icons.is_empty());

        // Pick a real icon ID and verify digest lookup + get_icon_credits_json
        let sample_id = sess.packs[0].icons.keys().next().unwrap().as_str().to_owned();
        let sample_norm = HashHex::new(sess.packs[0].icons.values().next().unwrap().record.sha256_norm.clone()).unwrap();
        assert!(
            sess.assets().icon_svg(&sample_norm).is_some(),
            "pack_icon_index must resolve pack icon SVG by sha256_norm"
        );

        let ids_json = serde_json::json!([sample_id, "nonexistent_icon_id_xyz"]).to_string();
        let credits_str = sess.get_icon_credits_json_inner(&ids_json).unwrap();
        let credits: Value = serde_json::from_str(&credits_str).unwrap();
        let obj = credits.as_object().unwrap();
        assert_eq!(obj.len(), 1, "unknown IDs must be omitted");
        let entry = &obj[&sample_id];
        for key in [
            "id",
            "title",
            "source",
            "author",
            "spdx",
            "sourceUrl",
            "sha256Raw",
            "sha256Norm",
            "sha256Verbatim",
            "ports",
            "modificationsHistory",
        ] {
            assert!(
                entry.get(key).is_some(),
                "missing credit field '{key}' in {entry}"
            );
        }
        assert_eq!(entry["id"].as_str(), Some(sample_id.as_str()));
        assert_eq!(entry["sha256Norm"].as_str(), Some(sample_norm.as_str()));
    }

    #[test]
    fn wasm_lowers_and_exports_data_bound_plot_node_cleanly() {
        use figsmith_core::figsmith_svg::firewall::{sanitize_and_validate, FirewallConfig};
        use figsmith_core::schema::{
            id, DataBoundPlotNode, DataPlotKind, DataPlotPoint, DataPlotRefLine, DataPlotSeries,
            DataPlotShape, Preset,
        };

        let plot = DataBoundPlotNode {
            id: id("dp_1"),
            name: "Volcano Plot".to_owned(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [8.0, 8.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
            width_mm: 70.0,
            height_mm: 50.0,
            plot_kind: DataPlotKind::Volcano,
            title: Some("DEGs (Treatment vs Control)".to_owned()),
            x_label: Some("log2 Fold Change".to_owned()),
            y_label: Some("-log10(FDR)".to_owned()),
            show_individuals: Some(true),
            show_legend: Some(true),
            show_trend: None,
            x_range: None,
            y_range: None,
            series: vec![
                DataPlotSeries {
                    id: "ns".into(),
                    label: "NS".into(),
                    color: "#9E9E9E".into(),
                    shape: Some(DataPlotShape::Circle),
                    points: vec![DataPlotPoint {
                        x: 0.1,
                        y: 0.5,
                        size: None,
                        label: None,
                        highlight: Some(false),
                        y_low: None,
                        y_high: None,
                    }],
                },
                DataPlotSeries {
                    id: "up".into(),
                    label: "Up".into(),
                    color: "#D55E00".into(),
                    shape: Some(DataPlotShape::Circle),
                    points: vec![DataPlotPoint {
                        x: 2.3,
                        y: 4.9,
                        size: None,
                        label: Some("STAT1".into()),
                        highlight: Some(true),
                        y_low: None,
                        y_high: None,
                    }],
                },
            ],
            reference_lines: Some(vec![DataPlotRefLine {
                axis: "y".into(),
                value: 1.301,
                label: Some("FDR=0.05".into()),
                dashed: Some(true),
                color: Some("#64748B".into()),
            }]),
            source_file: None,
            source_sha256: None,
            font_size_pt: Some(7.5),
        };

        // Direct JSON -> SVG WASM helper
        let standalone =
            render_data_plot_svg_json_inner(&serde_json::to_string(&plot).unwrap()).unwrap();
        assert!(standalone.contains("STAT1"));
        assert!(standalone.contains("FDR=0.05"));
        assert!(!standalone.contains("NaN"));
        assert!(render_data_plot_svg_json_inner("{invalid}").is_err());

        // Full document lowering -> DisplayList -> SVG export
        let mut doc = FigSmithDocV1::new_empty(id("doc_dp"), "DP", Preset::Nature1Col, 70.0);
        doc.layers[0].roots.push(id("dp_1"));
        doc.nodes.insert(id("dp_1"), SceneNode::DataPlot(plot));
        let tree = SceneTree::build(&doc).unwrap();
        let geom = SceneGeometry::build(&doc, &tree, &HeuristicTextMetrics::default());
        let dl = lower::lower(&doc, &geom);
        let sess = WasmSession::new();
        let svg = to_svg(&dl, &sess.assets());
        assert!(svg.contains("DEGs (Treatment vs Control)"));
        assert!(svg.contains("STAT1"));
        assert!(svg.contains("log2 Fold Change"));
        assert!(svg.contains("-log10(FDR)"));
        assert!(!svg.contains("NaN"));
        assert!(sanitize_and_validate(&svg, &FirewallConfig::default()).is_ok());
    }
}
