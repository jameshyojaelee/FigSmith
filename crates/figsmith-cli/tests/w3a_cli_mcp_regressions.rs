//! Comprehensive Wave C Worker W3-A regression tests covering every defect fixed across
//! `crates/figsmith-cli/`:
//! - `R14-F1..F5`, `R14-M1..M10`, `R14-m2..m6`
//! - `C1-M08`, `C2-FATAL-1/2`, `C2-MAJOR-1/6/8`, `C3-FATAL-4`, `C4-FATAL-01/08`
//! - `R02-F-07/F-09/M-06`, `R05-M06/M07`, `R13-MAJOR-1`

use std::collections::BTreeMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use base64::Engine as _;
use clap::Parser;
use figsmith_cli::biosuite_client::is_pid_alive;
use figsmith_cli::catalog::Catalog;
use figsmith_cli::cli::{execute, Cli};
use figsmith_cli::copilot::{self, CopilotProvider};
use figsmith_cli::engine::{run_audit, Branch, WorkspaceSources};
use figsmith_cli::fonts::ShapedMetrics;
use figsmith_cli::harness::{repair_loop, repair_loop_with_options};
use figsmith_cli::mcp::{validate_strict_jsonrpc_frame, FigSmithMcpServer};
use figsmith_cli::render::{encode, lower, ExportKind, Overlay, RenderInputs};
use figsmith_cli::tools::{Harness, MAX_OPEN_DOCS};
use figsmith_cli::workspace::{atomic_write, atomic_write_private, Workspace};
use figsmith_core::auditor::{CheckStatus, GateStatus, Rule, SourceResolver, Target};
use figsmith_core::biosuite::{PrivacyPolicy, SourceObservation};
use figsmith_core::io::{decode_plain, encode_plain, read_portable, write_portable, PortableBundle};
use figsmith_core::schema::{
    id, App, Credit, Evidence, FigSmithDocV1, HashHex, License, Media, Mime, Modality, MotionHook,
    NormalizationTier, Preset, RenderFormat, RenderSpec, SceneNode, Selector, SelectorKind, Source,
    TextNode, MM_PER_PT,
};
use figsmith_core::sha256_hex;
use figsmith_core::spatial::TextMetrics;
use serde_json::{json, Map, Value};

fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .canonicalize()
        .expect("repo root")
}

fn empty_render_inputs<'a>() -> RenderInputs<'a> {
    RenderInputs {
        catalog: None,
        workspace: None,
        overlay: Overlay::None,
        report: None,
    }
}

fn minimal_doc(preset: Preset, h: f64) -> FigSmithDocV1 {
    FigSmithDocV1::new_empty(id("w3a-doc"), "W3-A Regression", preset, h)
}

fn posed_node_json(mut obj: Value) -> Value {
    let base: Map<String, Value> = serde_json::from_value(json!({
        "visible": true,
        "locked": false,
        "opacity": 1.0,
        "creditIds": [],
        "originMm": [0.0, 0.0],
        "rotationDeg": 0.0,
        "scale": 1.0,
        "flipX": false,
        "flipY": false,
        "shadow": false
    }))
    .unwrap();
    let m = obj.as_object_mut().expect("object");
    for (k, v) in base {
        m.entry(k).or_insert(v);
    }
    obj
}

fn nopose_node_json(mut obj: Value) -> Value {
    let base: Map<String, Value> = serde_json::from_value(json!({
        "visible": true,
        "locked": false,
        "opacity": 1.0,
        "creditIds": []
    }))
    .unwrap();
    let m = obj.as_object_mut().expect("object");
    for (k, v) in base {
        m.entry(k).or_insert(v);
    }
    obj
}

fn push_node(doc: &mut FigSmithDocV1, node_json: Value) {
    let node: SceneNode = serde_json::from_value(node_json).expect("valid SceneNode JSON");
    let nid = node.id().clone();
    doc.nodes.insert(nid.clone(), node);
    doc.layers[0].roots.push(nid);
}

fn make_text_json(nid: &str, x: f64, y: f64, font_pt: f64, text: &str) -> Value {
    posed_node_json(json!({
        "type": "text",
        "id": nid,
        "name": nid,
        "originMm": [x, y],
        "fontPt": font_pt,
        "align": "left",
        "runs": [{
            "text": text,
            "bold": false,
            "italic": false,
            "baseline": "normal",
            "ink": "#111827"
        }]
    }))
}

fn make_png_rgba(w: u32, h: u32, mut pixel_fn: impl FnMut(u32, u32) -> [u8; 4]) -> Vec<u8> {
    let mut pm = tiny_skia::Pixmap::new(w, h).unwrap();
    let data = pm.data_mut();
    for y in 0..h {
        for x in 0..w {
            let [r, g, b, a] = pixel_fn(x, y);
            let idx = ((y * w + x) * 4) as usize;
            data[idx] = r;
            data[idx + 1] = g;
            data[idx + 2] = b;
            data[idx + 3] = a;
        }
    }
    pm.encode_png().unwrap()
}

#[allow(clippy::too_many_arguments)]
fn attach_linked_panel(
    doc: &mut FigSmithDocV1,
    ws: &Workspace,
    node_id: &str,
    _source_id: &str,
    rel_file: &str,
    mime: Mime,
    bytes: &[u8],
    native_px: Option<[u32; 2]>,
    origin_mm: [f64; 2],
    size_mm: [f64; 2],
) {
    let media_sha = ws.cache_put(bytes).expect("cache_put");
    let src_path = ws.root().join(rel_file);
    atomic_write(&src_path, bytes).expect("write source");
    let src_sha = HashHex::new(sha256_hex(bytes)).unwrap();
    let fmt = match mime {
        Mime::Png => RenderFormat::Png,
        Mime::Svg => RenderFormat::Svg,
        Mime::Json => RenderFormat::Plate,
    };
    let render = RenderSpec {
        format: fmt,
        width_mm: size_mm[0],
        height_mm: size_mm[1],
        dpi: if mime == Mime::Png { 300 } else { 72 },
        preset: doc.journal_preset,
    };
    let ev = Evidence {
        source_sha256: src_sha,
        raw_input_sha256s: vec![],
        repro_script_sha256: None,
        app_version: "1.0.0".into(),
        modality: if mime == Mime::Png {
            Modality::Blot
        } else {
            Modality::Plot
        },
        media: Media {
            sha256: media_sha,
            mime,
            bytes: bytes.len() as u64,
            native_px,
            um_per_px: None,
            embedded_bar_verified: false,
        },
        audit: None,
    };
    doc.provenance.insert(
        id(node_id),
        Source {
            selector: Selector {
                app: App::Local,
                file: rel_file.into(),
                kind: SelectorKind::Panel,
                key: id(node_id),
                artifact_id: None,
            },
            render,
            history: vec![ev],
        },
    );
    push_node(
        doc,
        posed_node_json(json!({
            "type": "linked_panel",
            "id": node_id,
            "name": node_id,
            "sourceId": node_id,
            "originMm": origin_mm,
            "widthMm": size_mm[0],
            "heightMm": size_mm[1]
        })),
    );
}

// =================================================================================================
// 1. Live Export `var(X, Y)` Preservation (`R14-F1`)
// =================================================================================================

#[test]
fn w3a_01_live_export_preserves_statistical_var_notation() {
    let mut doc = minimal_doc(Preset::Nature1Col, 50.0);
    push_node(&mut doc, make_text_json("t1", 6.0, 14.0, 8.0, "var(X, Y) = 0.85"));
    push_node(&mut doc, make_text_json("t2", 6.0, 26.0, 8.0, "var(X) = 1.42"));

    let low = lower(&doc, &empty_render_inputs()).expect("lower");
    let svg_enc = encode(&doc, &low.svg, ExportKind::Svg, None, false).expect("svg encode");
    let svg_text = String::from_utf8(svg_enc.bytes).expect("utf8 svg");
    assert!(
        svg_text.contains("var(X, Y) = 0.85"),
        "SVG export corrupted statistical var(X, Y): {svg_text}"
    );
    assert!(
        svg_text.contains("var(X) = 1.42"),
        "SVG export corrupted statistical var(X): {svg_text}"
    );

    let pdf_enc = encode(&doc, &low.svg, ExportKind::Pdf, None, false).expect("pdf encode");
    assert!(pdf_enc.bytes.starts_with(b"%PDF-"));
}

// =================================================================================================
// 2. Labware Off-Origin Liquid Fill, Short-Tube Clamp & Dish Rim Containment (`R14-F2`, `R05-M07`)
// =================================================================================================

#[test]
fn w3a_02_labware_off_origin_retains_liquid_pixels_and_clamps_short_tube_and_dish() {
    let render_tube = |origin: [f64; 2]| -> usize {
        let mut doc = minimal_doc(Preset::Nature1Col, 80.0);
        push_node(
            &mut doc,
            posed_node_json(json!({
                "type": "labware",
                "id": "tube1",
                "name": "Tube",
                "kind": "tube",
                "originMm": origin,
                "widthMm": 14.0,
                "heightMm": 38.0,
                "fraction": 0.65,
                "liquid": "#0072B2"
            })),
        );
        let low = lower(&doc, &empty_render_inputs()).unwrap();
        let png = encode(&doc, &low.svg, ExportKind::Png, Some(150), false).unwrap();
        let pm = tiny_skia::Pixmap::decode_png(&png.bytes).unwrap();
        pm.data()
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|px| px[2] > 140 && px[0] < 40 && px[1] > 80 && px[1] < 160)
            .count()
    };

    let px_origin = render_tube([0.0, 0.0]);
    let px_offset = render_tube([30.0, 20.0]);
    assert!(px_origin > 500, "expected liquid pixels at [0,0], got {px_origin}");
    assert!(
        px_offset > 500,
        "off-origin Labware tube lost liquid fill due to double clipPath transform! px_origin={px_origin}, px_offset={px_offset}"
    );
    let ratio = px_offset as f64 / px_origin as f64;
    assert!(
        (0.92..=1.08).contains(&ratio),
        "off-origin liquid area diverged from origin: ratio={ratio:.3}"
    );

    // Short tube (`h < w/2`) + Dish liquid stays strictly inside dish rim (`R05-M07`).
    let mut doc = minimal_doc(Preset::Nature1Col, 60.0);
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "labware",
            "id": "short_tube",
            "name": "ShortTube",
            "kind": "tube",
            "originMm": [5.0, 5.0],
            "widthMm": 24.0,
            "heightMm": 8.0,
            "fraction": 0.5,
            "liquid": "#D55E00"
        })),
    );
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "labware",
            "id": "dish1",
            "name": "Dish",
            "kind": "dish",
            "originMm": [40.0, 10.0],
            "widthMm": 20.0,
            "heightMm": 10.0,
            "fraction": 0.9,
            "liquid": "#009E73"
        })),
    );
    let low = lower(&doc, &empty_render_inputs()).unwrap();
    assert!(!low.svg.contains("NaN"));
    let parsed = roxmltree::Document::parse(&low.svg).unwrap();
    let green_rect = parsed
        .descendants()
        .find(|n| n.has_tag_name("rect") && n.attribute("fill") == Some("#009E73"))
        .expect("dish liquid rect");
    let ly: f64 = green_rect.attribute("y").unwrap().parse().unwrap();
    assert!(ly >= 5.0 - 1e-3, "dish liquid leaked above dish rim: y={ly}");
}

// =================================================================================================
// 3. `svg_inner` Preserves `Gene id="TP53"` & Rewrites Quoted `url("#g1")` (`C2-MAJOR-8`)
// =================================================================================================

#[test]
fn w3a_03_svg_inner_preserves_literal_text_id_and_rewrites_quoted_urls() {
    let td = tempfile::tempdir().unwrap();
    let ws = Workspace::new(td.path());
    let mut doc = minimal_doc(Preset::Nature1Col, 60.0);
    let linked_svg = r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">
  <defs>
    <linearGradient id="g1" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#0072B2"/>
      <stop offset="100%" stop-color="#E69F00"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="40" height="20" fill='url("#g1")'/>
  <text x="10" y="44" font-family="Arimo" font-size="10">Gene id="TP53"</text>
</svg>"##;

    attach_linked_panel(
        &mut doc,
        &ws,
        "lp1",
        "src_lp1",
        "panel.svg",
        Mime::Svg,
        linked_svg.as_bytes(),
        None,
        [5.0, 5.0],
        [60.0, 36.0],
    );

    let low = lower(
        &doc,
        &RenderInputs {
            workspace: Some(&ws),
            ..empty_render_inputs()
        },
    )
    .unwrap();
    let parsed = roxmltree::Document::parse(&low.svg).unwrap();
    let texts: Vec<String> = parsed
        .descendants()
        .filter(|n| n.has_tag_name("text"))
        .map(|n| {
            n.descendants()
                .filter(|c| c.is_text())
                .filter_map(|c| c.text())
                .collect::<String>()
        })
        .collect();
    assert!(
        texts.iter().any(|t| t == r#"Gene id="TP53""#),
        "svg_inner corrupted literal scientific text! texts={texts:?}"
    );
    let grad = parsed
        .descendants()
        .find(|n| n.has_tag_name("linearGradient"))
        .expect("linearGradient");
    let grad_id = grad.attribute("id").expect("prefixed id");
    assert!(grad_id.ends_with("-g1") && grad_id != "g1", "grad_id={grad_id}");
    let rect = parsed
        .descendants()
        .find(|n| n.has_tag_name("rect") && n.attribute("fill").is_some_and(|f| f.contains("url(")))
        .expect("gradient rect");
    let fill = rect.attribute("fill").unwrap();
    assert!(
        fill.contains(&format!("#{grad_id}")),
        "quoted url('#g1') was not rewritten to #{grad_id}: fill={fill}"
    );
}

// =================================================================================================
// 4. Posed `flipX`/`flipY`, Unscaled Connector Stroke, Dropped V4 Fields & Nested Motion Hooks
// (`R14-M4`, `R14-M5`, `R14-M6`, `R05-M06`, `C4-FATAL-01`)
// =================================================================================================

#[test]
fn w3a_04_renderer_flips_connector_badge_microplate_ramp_vector_dash_boolean_and_motion_hooks() {
    let mut doc = minimal_doc(Preset::Nature2Col, 120.0);

    // 1. Flipped 384-well Microplate with continuous colorRamp + colorbar + units (`R05-M06`, `R14-M4`)
    let wells: Vec<Value> = (0..384)
        .map(|i| json!({"value": i as f64, "status": "ok", "fill": null}))
        .collect();
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "microplate",
            "id": "mp384",
            "name": "384 Plate",
            "format": 384,
            "originMm": [10.0, 10.0],
            "widthMm": 70.0,
            "wells": wells,
            "sourceId": null,
            "colorEncoding": "continuous",
            "colorRamp": {"low": "#F8FAFC", "high": "#0072B2", "min": 0.0, "max": 383.0},
            "showColorbar": true,
            "units": "RFU",
            "flipX": true
        })),
    );

    // 2. Connector with badge inside scaled group -> badge rendered AND stroke unscaled (`R14-M5/M6`)
    for (nid, x) in [("s_a", 0.0), ("s_b", 40.0)] {
        let n: SceneNode = serde_json::from_value(posed_node_json(json!({
            "type": "shape",
            "id": nid,
            "name": nid,
            "kind": "rect",
            "originMm": [x, 0.0],
            "widthMm": 16.0,
            "heightMm": 10.0,
            "radiusMm": 1.0,
            "fill": "#E2E8F0",
            "stroke": "#111827",
            "strokePt": 1.0
        })))
        .unwrap();
        doc.nodes.insert(id(nid), n);
    }
    let conn: SceneNode = serde_json::from_value(nopose_node_json(json!({
        "type": "connector",
        "id": "conn1",
        "name": "conn1",
        "kind": "activation",
        "route": "straight",
        "from": {"nodeId": "s_a", "port": "east"},
        "to": {"nodeId": "s_b", "port": "west"},
        "stroke": "#111827",
        "strokePt": 0.75,
        "badge": "ATP"
    })))
    .unwrap();
    doc.nodes.insert(id("conn1"), conn);
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "group",
            "id": "scaled_grp",
            "name": "Scaled",
            "children": ["s_a", "s_b", "conn1"],
            "panel": null,
            "originMm": [95.0, 15.0],
            "scale": 0.5
        })),
    );

    // 3. VectorPath with BOTH `widthProfile` AND `dash` (`R14-M6`)
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "vector_path",
            "id": "vp_var_dash",
            "name": "DashedVarPath",
            "originMm": [10.0, 75.0],
            "anchors": [{"x": 0.0, "y": 0.0}, {"x": 30.0, "y": 5.0}, {"x": 60.0, "y": 0.0}],
            "closed": false,
            "fill": null,
            "stroke": "#0072B2",
            "strokePt": 1.5,
            "dash": [4.0, 2.5],
            "widthProfile": [
                {"t": 0.0, "leftMm": 0.3, "rightMm": 0.3},
                {"t": 0.5, "leftMm": 1.2, "rightMm": 1.2},
                {"t": 1.0, "leftMm": 0.2, "rightMm": 0.2}
            ]
        })),
    );

    // 4. Boolean Group preserving lead opacity + dash + shader (`R14-M6`)
    let b_lead: SceneNode = serde_json::from_value(posed_node_json(json!({
        "type": "shape",
        "id": "b_lead",
        "name": "b_lead",
        "kind": "rect",
        "originMm": [0.0, 0.0],
        "widthMm": 14.0,
        "heightMm": 14.0,
        "radiusMm": 0.0,
        "fill": "#009E73",
        "stroke": "#111827",
        "strokePt": 0.8,
        "dash": [2.0, 1.0],
        "opacity": 0.65,
        "editorialShader": "rim_bevel"
    })))
    .unwrap();
    let b_other: SceneNode = serde_json::from_value(posed_node_json(json!({
        "type": "shape",
        "id": "b_other",
        "name": "b_other",
        "kind": "ellipse",
        "originMm": [7.0, 3.0],
        "widthMm": 12.0,
        "heightMm": 12.0,
        "radiusMm": 0.0,
        "fill": "#E69F00",
        "stroke": null,
        "strokePt": 0.0
    })))
    .unwrap();
    doc.nodes.insert(id("b_lead"), b_lead);
    doc.nodes.insert(id("b_other"), b_other);
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "group",
            "id": "bool_grp",
            "name": "BoolUnion",
            "children": ["b_lead", "b_other"],
            "panel": null,
            "originMm": [95.0, 70.0],
            "booleanOp": "unite"
        })),
    );

    // 5. Nested `<g>` motion hooks (`C4-FATAL-01`): `scaled_grp` wraps nested `<g>` children
    // (`s_a`, `s_b`, `conn1`); depth-accurate `inject_motion_hooks` must traverse past `s_a`'s
    // closing `</g>` to stamp `pathLength="1"` onto the stroked `<path>` inside `conn1`!
    let mut hooks = BTreeMap::new();
    hooks.insert(
        id("scaled_grp"),
        MotionHook {
            key: "k_flow".into(),
            role: "flow".into(),
            origin_mm: Some([95.0, 15.0]),
        },
    );
    doc.motion_hooks = Some(hooks);

    let low = lower(&doc, &empty_render_inputs()).unwrap();
    assert!(low.svg.contains("RFU"), "colorbar units missing");
    assert!(low.svg.contains("linearGradient"), "colorbar gradient missing");
    assert!(
        low.svg.contains("matrix(-1 0 0 1"),
        "flipX matrix missing on posed microplate"
    );
    assert!(low.svg.contains(">ATP<"), "connector badge ATP missing");
    let expected_sw = format!("{:.3}", 0.75 * MM_PER_PT);
    assert!(
        low.svg.contains(&format!("stroke-width=\"{expected_sw}\"")),
        "connector stroke should be unscaled ({expected_sw}), not scaled by 0.5"
    );

    let parsed = roxmltree::Document::parse(&low.svg).unwrap();
    let vp_g = parsed
        .descendants()
        .find(|n| n.attribute("id") == Some("vp_var_dash"))
        .expect("vp_var_dash group");
    let dash_polys = vp_g
        .descendants()
        .filter(|n| n.has_tag_name("path") && n.attribute("fill") == Some("#0072B2"))
        .count();
    assert!(
        dash_polys >= 5,
        "dashed variable-width VectorPath must emit multiple dash polygons, got {dash_polys}"
    );

    let bool_g = parsed
        .descendants()
        .find(|n| n.attribute("id") == Some("bool_grp"))
        .expect("bool_grp");
    let bool_xml = &low.svg[bool_g.range()];
    assert!(
        bool_xml.contains("opacity=\"0.65\""),
        "boolean_op dropped lead opacity: {bool_xml}"
    );
    assert!(
        bool_xml.contains("stroke-dasharray=\"2 1\""),
        "boolean_op dropped lead dash: {bool_xml}"
    );

    // Exported SVG injects motion hooks across nested `<g>` elements (`C4-FATAL-01`)
    let enc_svg = encode(&doc, &low.svg, ExportKind::Svg, None, false).unwrap();
    let hooked = String::from_utf8(enc_svg.bytes).unwrap();
    let parsed_h = roxmltree::Document::parse(&hooked).unwrap();
    let outer = parsed_h
        .descendants()
        .find(|n| n.attribute("id") == Some("scaled_grp"))
        .expect("scaled_grp");
    assert_eq!(outer.attribute("data-motion-key"), Some("k_flow"));
    assert_eq!(outer.attribute("data-motion-role"), Some("flow"));
    let has_path_length = outer
        .descendants()
        .any(|n| n.has_tag_name("path") && n.attribute("pathLength") == Some("1"));
    assert!(
        has_path_length,
        "inject_motion_hooks failed to traverse past nested <g> to inner stroked <path>: {hooked}"
    );
}

// =================================================================================================
// 5. `audit --format tiff --dpi 600` on `plos-pace`, `Pptx` Block, & Honest PLOS TIFF DPI
// (`R14-F3`, `R02-M-06`, `C1-M08`)
// =================================================================================================

#[test]
fn w3a_05_plos_pace_audit_tiff_600_passes_pptx_blocked_and_dpi_honored() {
    let root = repo_root();
    let plate = root.join("corpus/templates/plates/plate_plos_pace_assay_validation.figsmith");
    let packs_dir = root.join("corpus/packs");
    let td = tempfile::tempdir().unwrap();
    let local_plate = td.path().join("plate_plos_pace.figsmith");
    fs::copy(&plate, &local_plate).unwrap();

    // 1. Standalone `figsmith audit --format tiff --dpi 600` on a valid `plos-pace` document MUST
    // encode TIFF bytes (`encoded = Some(...)`) so FIG-014 is `complete` and exits 0 (`R14-F3`)!
    // First fix the template's DataPlot legend font size locally so all rules pass cleanly.
    let mut clean_doc = decode_plain(&fs::read(&local_plate).unwrap()).unwrap();
    if let Some(SceneNode::DataPlot(dp)) = clean_doc.nodes.get_mut(&id("c_curve")) {
        dp.font_size_pt = Some(10.5);
    }
    let clean_plate = td.path().join("clean_plos_pace.figsmith");
    atomic_write(&clean_plate, &encode_plain(&clean_doc).unwrap()).unwrap();

    let cli_clean = Cli::parse_from([
        "figsmith",
        "--pack",
        packs_dir.to_str().unwrap(),
        "--workspace",
        td.path().to_str().unwrap(),
        "audit",
        clean_plate.to_str().unwrap(),
        "--format",
        "tiff",
        "--dpi",
        "600",
        "--json",
    ]);
    assert_eq!(
        execute(cli_clean),
        0,
        "standalone `figsmith audit --format tiff --dpi 600` on clean plos-pace plate must exit 0"
    );

    // 2. `plos-pace` MUST reject `ExportKind::Pptx` under `FIG-014` (`C1-M08`)
    let out_pptx = td.path().join("bad.pptx");
    let cli_pptx = Cli::parse_from([
        "figsmith",
        "--pack",
        packs_dir.to_str().unwrap(),
        "--workspace",
        td.path().to_str().unwrap(),
        "export",
        clean_plate.to_str().unwrap(),
        "--format",
        "pptx",
        "--allow-warnings",
        "--out",
        out_pptx.to_str().unwrap(),
    ]);
    assert_eq!(
        execute(cli_pptx),
        4,
        "plos-pace must block PPTX export under FIG-014 instead of masquerading as Target::pdf()"
    );
    assert!(!out_pptx.exists());

    // 3. `ExportKind::PlosTiff` honors requested DPI 300 vs 600 instead of silently forcing 600 (`C1-M08`)
    let cat = Catalog::discover(&[packs_dir]);
    let low = lower(
        &clean_doc,
        &RenderInputs {
            catalog: Some(&cat),
            ..empty_render_inputs()
        },
    )
    .unwrap();
    let enc300 = encode(&clean_doc, &low.svg, ExportKind::PlosTiff, Some(300), false).unwrap();
    let enc600 = encode(&clean_doc, &low.svg, ExportKind::PlosTiff, Some(600), false).unwrap();
    assert_eq!(enc300.dpi, Some(300));
    assert_eq!(enc600.dpi, Some(600));
    let [w300, h300] = enc300.px.expect("300 px");
    let [w600, h600] = enc600.px.expect("600 px");
    assert!(
        w600 > w300 + 200 && h600 > h300 + 200,
        "PlosTiff ignored requested DPI 300 vs 600: 300={w300}x{h300}, 600={w600}x{h600}"
    );
}

// =================================================================================================
// 6. `figsmith render` Emits Mandatory `.ATTRIBUTION.md` Sidecar (`R14-F5`)
// =================================================================================================

#[test]
fn w3a_06_render_emits_attribution_sidecar_for_cc_by_figures() {
    let td = tempfile::tempdir().unwrap();
    let mut doc = minimal_doc(Preset::Nature1Col, 50.0);
    doc.attribution.insert(
        id("icon_ccby"),
        Credit {
            id: id("icon_ccby"),
            title: "T cell receptor".into(),
            source: "Bioicons".into(),
            source_url: "https://bioicons.com/".into(),
            author: "Servier Medical Art".into(),
            spdx: License::CcBy4,
            zero_attribution_eligible: false,
            normalization_tier: NormalizationTier::PreserveVerbatimSanitized,
            sha256_raw: HashHex::new("a".repeat(64)).unwrap(),
            sha256_norm: HashHex::new("a".repeat(64)).unwrap(),
            sha256_verbatim: HashHex::new("a".repeat(64)).unwrap(),
            modifications_history: vec!["Placed unmodified".into()],
            tags: vec!["tcr".into()],
            view_box: [128.0, 128.0],
            ports: vec![],
            notice: "© Servier Medical Art. Licensed CC BY 4.0 https://creativecommons.org/licenses/by/4.0/".into(),
        },
    );
    push_node(&mut doc, make_text_json("t1", 8.0, 14.0, 8.0, "Figure 1"));
    push_node(
        &mut doc,
        posed_node_json(json!({
            "type": "icon",
            "id": "ic1",
            "name": "TCR",
            "iconId": "icon_ccby",
            "creditIds": ["icon_ccby"],
            "originMm": [10.0, 22.0],
            "widthMm": 16.0,
            "style": "studio",
            "overrides": {}
        })),
    );

    let fig_path = td.path().join("fig1.figsmith");
    let out_dir = td.path().join("out");
    let bytes = encode_plain(&doc).unwrap();
    atomic_write(&fig_path, &bytes).unwrap();

    let cli = Cli::parse_from([
        "figsmith",
        "--workspace",
        td.path().to_str().unwrap(),
        "render",
        fig_path.to_str().unwrap(),
        "--out-dir",
        out_dir.to_str().unwrap(),
        "--format",
        "svg",
    ]);
    assert_eq!(execute(cli), 0);
    let svg_out = out_dir.join("fig1.svg");
    let sidecar = out_dir.join("fig1.svg.ATTRIBUTION.md");
    assert!(svg_out.exists(), "rendered svg missing");
    assert!(
        sidecar.exists(),
        "figsmith render failed to write mandatory .ATTRIBUTION.md sidecar (`R14-F5`)"
    );
    let md = fs::read_to_string(&sidecar).unwrap();
    assert!(md.contains("Servier Medical Art"), "sidecar={md}");
}

// =================================================================================================
// 7. `audit --fix` Write Errors, `.figsmithz` Round-Trip, No Silent Resequence, Workspace Confine
// (`R14-F4`, `R14-M7`)
// =================================================================================================

#[test]
fn w3a_07_audit_fix_figsmithz_loud_io_error_no_silent_resequence_and_workspace_confinement() {
    let td = tempfile::tempdir().unwrap();
    let ws_dir = td.path().join("ws");
    let outside_dir = td.path().join("outside");
    fs::create_dir_all(&ws_dir).unwrap();
    fs::create_dir_all(&outside_dir).unwrap();

    // 1. `.figsmithz` archive saved back as valid ZIP after `audit --fix`
    let mut doc = minimal_doc(Preset::Nature1Col, 50.0);
    push_node(&mut doc, make_text_json("tiny", 8.0, 18.0, 4.0, "Too small"));
    let low_z = lower(&doc, &empty_render_inputs()).unwrap();
    let thumb_z = make_png_rgba(512, 288, |_, _| [255, 255, 255, 255]);
    let pdf_z = encode(&doc, &low_z.svg, ExportKind::Pdf, None, false)
        .unwrap()
        .bytes;
    let bundle = PortableBundle {
        document: doc.clone(),
        assets: BTreeMap::new(),
        icons: BTreeMap::new(),
        thumbnail_png: thumb_z,
        preview_pdf: pdf_z,
    };
    let zip_bytes = write_portable(&bundle).unwrap();
    let figz = ws_dir.join("fixme.figsmithz");
    atomic_write(&figz, &zip_bytes).unwrap();

    let cli_fix = Cli::parse_from([
        "figsmith",
        "--workspace",
        ws_dir.to_str().unwrap(),
        "audit",
        figz.to_str().unwrap(),
        "--fix",
        "--json",
    ]);
    assert_eq!(execute(cli_fix), 0, "audit --fix on .figsmithz must succeed");
    let after_bytes = fs::read(&figz).unwrap();
    assert!(
        after_bytes.starts_with(b"PK\x03\x04"),
        "fixed .figsmithz must remain a valid ZIP archive, not overwritten with raw JSON"
    );
    let reloaded = read_portable(&after_bytes).unwrap();
    let SceneNode::Text(t) = &reloaded.document.nodes[&id("tiny")] else {
        panic!("missing tiny node");
    };
    assert!(t.font_pt >= 6.0, "font_pt not fixed in .figsmithz: {}", t.font_pt);

    // 2. Write failure on read-only directory must NOT return 0 (`R14-F4`)
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let ro_dir = ws_dir.join("ro");
        fs::create_dir_all(&ro_dir).unwrap();
        let ro_fig = ro_dir.join("ro.figsmith");
        atomic_write(&ro_fig, &encode_plain(&doc).unwrap()).unwrap();
        fs::set_permissions(&ro_dir, fs::Permissions::from_mode(0o555)).unwrap();

        let cli_ro = Cli::parse_from([
            "figsmith",
            "--workspace",
            ws_dir.to_str().unwrap(),
            "audit",
            ro_fig.to_str().unwrap(),
            "--fix",
        ]);
        let rc = execute(cli_ro);
        fs::set_permissions(&ro_dir, fs::Permissions::from_mode(0o755)).unwrap();
        assert_eq!(
            rc, 1,
            "audit --fix must exit 1 on write failure, never silently return 0"
        );
    }

    // 3. `harness::repair_loop` must NOT silently swap panel labels `b` <-> `a` (`R14-F4`)
    let mut doc_ord = minimal_doc(Preset::Nature2Col, 80.0);
    push_node(
        &mut doc_ord,
        posed_node_json(json!({
            "type": "group",
            "id": "p_left",
            "name": "Panel b",
            "children": [],
            "originMm": [5.0, 5.0],
            "panel": {
                "frame": {"x": 0.0, "y": 0.0, "w": 75.0, "h": 65.0},
                "letter": "b",
                "labelPt": 8.0,
                "offsetMm": [2.0, 5.0]
            }
        })),
    );
    push_node(
        &mut doc_ord,
        posed_node_json(json!({
            "type": "group",
            "id": "p_right",
            "name": "Panel a",
            "children": [],
            "originMm": [90.0, 5.0],
            "panel": {
                "frame": {"x": 0.0, "y": 0.0, "w": 75.0, "h": 65.0},
                "letter": "a",
                "labelPt": 8.0,
                "offsetMm": [2.0, 5.0]
            }
        })),
    );

    let mut h = Harness::new(
        Workspace::new(&ws_dir),
        Catalog::default(),
        PrivacyPolicy::default(),
    );
    h.insert_doc(id("w3a-doc"), Branch::open(doc_ord).unwrap());
    let _ = repair_loop(&mut h, "w3a-doc", Target::svg()).unwrap();
    let d_after = &h.branch("w3a-doc").unwrap().doc;
    let SceneNode::Group(g_left) = &d_after.nodes[&id("p_left")] else {
        panic!("p_left");
    };
    assert_eq!(
        g_left.panel.as_ref().unwrap().letter,
        "b",
        "default repair_loop must NOT silently resequence panel labels b -> a"
    );

    // Explicit opt-in `allow_resequence = true` DOES resequence when requested
    let _ = repair_loop_with_options(&mut h, "w3a-doc", Target::svg(), true).unwrap();
    let d_reseq = &h.branch("w3a-doc").unwrap().doc;
    let SceneNode::Group(g_left2) = &d_reseq.nodes[&id("p_left")] else {
        panic!("p_left");
    };
    assert_eq!(g_left2.panel.as_ref().unwrap().letter, "a");

    // 4. `--workspace` confinement blocks outside input on `audit` and `preflight-report` (`R14-M7`)
    let outside_fig = outside_dir.join("escape.figsmith");
    atomic_write(&outside_fig, &encode_plain(&doc).unwrap()).unwrap();
    for sub_args in [
        vec!["audit", outside_fig.to_str().unwrap()],
        vec!["preflight-report", outside_fig.to_str().unwrap()],
    ] {
        let mut argv = vec!["figsmith", "--workspace", ws_dir.to_str().unwrap()];
        argv.extend(sub_args);
        let cli = Cli::parse_from(argv);
        assert_eq!(
            execute(cli),
            2,
            "--workspace confinement must exit 2 on outside path"
        );
    }
}

// =================================================================================================
// 8. MCP Non-Clobber, Card Presets, V4 Tools, Strict JSON-RPC Frames & LRU Cap
// (`R14-M1`, `R14-M3`, `R14-M8`, `R14-m6`, `C4-FATAL-08`)
// =================================================================================================

#[test]
fn w3a_08_mcp_non_clobber_presets_jsonrpc_and_lru_cap() {
    let td = tempfile::tempdir().unwrap();
    let srv = FigSmithMcpServer::new(Arc::new(Mutex::new(Harness::new(
        Workspace::new(td.path()),
        Catalog::default(),
        PrivacyPolicy::default(),
    ))));

    // 1. `card-16x10` (112.5mm) and `card-4x5` (150mm) accepted by `create_journal_plate` (`R14-M3`)
    for (did, preset, h_mm) in [("c16", "card-16x10", 112.5), ("c45", "card-4x5", 150.0)] {
        let res = srv
            .execute_tool_call(
                "create_journal_plate",
                &json!({
                    "documentId": did, "title": "Card", "preset": preset,
                    "heightMm": h_mm, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
                }),
            )
            .unwrap();
        assert_ne!(res.is_error, Some(true), "preset {preset} rejected: {res:?}");
    }

    // 2. `export_figure` and `preflight_report` refuse to clobber existing workspace files unless overwrite=true (`R14-M1`)
    let res_n = srv
        .execute_tool_call(
            "create_journal_plate",
            &json!({
                "documentId": "exp_doc", "title": "Export Guard", "preset": "nature-1col",
                "heightMm": 60, "rows": 1, "cols": 1, "marginMm": 3, "gapMm": 2
            }),
        )
        .unwrap();
    assert_ne!(res_n.is_error, Some(true));

    fs::write(td.path().join("existing.svg"), b"precious user file").unwrap();
    let exp_err = srv
        .execute_tool_call(
            "export_figure",
            &json!({
                "documentId": "exp_doc",
                "rev": 0,
                "target": {"format": "svg", "dpi": null},
                "file": "existing.svg",
                "allowWarnings": true
            }),
        )
        .unwrap();
    assert_eq!(
        exp_err.is_error,
        Some(true),
        "must refuse overwriting existing file by default"
    );
    let exp_err_json: Value = serde_json::from_str(
        exp_err.content[0].as_text().unwrap().text.as_str(),
    )
    .unwrap();
    assert_eq!(exp_err_json["error"]["code"], json!("FORBIDDEN"));
    assert_eq!(
        fs::read_to_string(td.path().join("existing.svg")).unwrap(),
        "precious user file"
    );

    let exp_ok = srv
        .execute_tool_call(
            "export_figure",
            &json!({
                "documentId": "exp_doc",
                "rev": 0,
                "target": {"format": "svg", "dpi": null},
                "file": "existing.svg",
                "allowWarnings": true,
                "overwrite": true
            }),
        )
        .unwrap();
    assert_ne!(exp_ok.is_error, Some(true), "overwrite=true must allow overwrite: {exp_ok:?}");
    assert!(fs::read_to_string(td.path().join("existing.svg"))
        .unwrap()
        .contains("<svg"));

    fs::write(td.path().join("existing.preflight.json"), b"keep me").unwrap();
    let pf_err = srv
        .execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "exp_doc",
                "rev": 0,
                "preset": "nature-2col",
                "target": {"format": "svg", "dpi": null},
                "outFile": "existing.preflight.json",
                "requireHandoffV2": false
            }),
        )
        .unwrap();
    assert_eq!(
        pf_err.is_error,
        Some(true),
        "preflight_report must refuse clobber by default"
    );
    let pf_err_json: Value = serde_json::from_str(
        pf_err.content[0].as_text().unwrap().text.as_str(),
    )
    .unwrap();
    assert_eq!(pf_err_json["error"]["code"], json!("FORBIDDEN"));
    assert_eq!(
        fs::read_to_string(td.path().join("existing.preflight.json")).unwrap(),
        "keep me"
    );
    let pf_ok = srv
        .execute_tool_call(
            "preflight_report",
            &json!({
                "documentId": "exp_doc",
                "rev": 0,
                "preset": "nature-2col",
                "target": {"format": "svg", "dpi": null},
                "outFile": "existing.preflight.json",
                "requireHandoffV2": false,
                "overwrite": true
            }),
        )
        .unwrap();
    assert_ne!(pf_ok.is_error, Some(true), "preflight_report overwrite=true must succeed: {pf_ok:?}");

    // 3. Unknown tool returns JSON-RPC `-32602` (`INVALID_PARAMS`) (`R14-M8`)
    let unk = srv.execute_tool_call("no_such_tool", &json!({})).unwrap_err();
    assert_eq!(unk.code, rmcp::model::ErrorCode::INVALID_PARAMS);

    // 4. Strict JSON-RPC frame guard rejects batch arrays, `id: null`, and fractional float `id: 1.5` (`R14-M8`)
    for bad_frame in [
        br#"[{"jsonrpc":"2.0","id":1,"method":"tools/list"}]"#.as_slice(),
        br#"{"jsonrpc":"2.0","id":null,"method":"tools/list"}"#.as_slice(),
        br#"{"jsonrpc":"2.0","id":1.5,"method":"tools/list"}"#.as_slice(),
    ] {
        let (_, maybe_err) = validate_strict_jsonrpc_frame(bad_frame).unwrap_err();
        let err_val = maybe_err.expect("must emit -32600 error frame");
        assert_eq!(err_val["error"]["code"], json!(-32600));
        assert!(err_val.get("id").is_some(), "must carry id: null");
    }

    // 5. LRU open-document session cap at `MAX_OPEN_DOCS` (32) (`R14-m6`)
    let mut h = Harness::new(
        Workspace::new(td.path()),
        Catalog::default(),
        PrivacyPolicy::default(),
    );
    for i in 0..(MAX_OPEN_DOCS + 5) {
        let did = id(&format!("lru_{i}"));
        let d = FigSmithDocV1::new_empty(did.clone(), "LRU", Preset::Nature1Col, 50.0);
        h.insert_doc(did, Branch::open(d).unwrap());
    }
    assert_eq!(h.docs.len(), MAX_OPEN_DOCS);
    assert!(h.branch("lru_0").is_err(), "oldest doc should be evicted");
    assert!(h.branch(&format!("lru_{}", MAX_OPEN_DOCS + 4)).is_ok());
}

// =================================================================================================
// 9. `Catalog::search` Global Ranking Across All Packs (`C3-FATAL-4`)
// =================================================================================================

#[test]
fn w3a_09_catalog_search_global_ranking_across_packs() {
    let packs_dir = repo_root().join("corpus/packs");
    let cat = Catalog::discover(&[packs_dir]);
    assert!(
        cat.packs.len() >= 2,
        "expected multi-pack catalog in corpus/packs, got {}",
        cat.packs.len()
    );

    let rna_hits = cat.search("rna", false, 5);
    assert!(!rna_hits.is_empty(), "rna search returned 0 hits");
    for h in &rna_hits {
        assert!(
            !h.title.to_ascii_lowercase().contains("fingernail"),
            "blind round-robin let Stage 4 fuzzy 'Fingernail' pollute 'rna' top-5: {rna_hits:?}"
        );
    }
    assert!(
        rna_hits[0].title.to_ascii_lowercase().contains("rna")
            || rna_hits[0].icon_id.as_str().to_ascii_lowercase().contains("rna"),
        "top hit for 'rna' should match RNA, got {:?}",
        rna_hits[0]
    );

    let mice_hits = cat.search("mice", false, 5);
    assert!(!mice_hits.is_empty(), "mice search returned 0 hits");
    assert!(
        mice_hits.iter().any(|h| {
            let t = h.title.to_ascii_lowercase();
            let id_s = h.icon_id.as_str().to_ascii_lowercase();
            t.contains("mouse") || t.contains("mice") || id_s.contains("mouse")
        }),
        "top-5 for 'mice' should include mouse icons: {mice_hits:?}"
    );
}

// =================================================================================================
// 10. `FIG-013` Western Blot No-FP, Blue DAPI Detection, Inverted Blot, Embedded SVG Rasters,
//     SVG Firewall in `audit`, and `WorkspaceSources` No Self-Echo
// (`C2-FATAL-1/2`, `C2-MAJOR-1/6`, `R02-F-07/F-09`)
// =================================================================================================

fn make_western_blot_png(seed: u64) -> Vec<u8> {
    let w = 240u32;
    let h = 96u32;
    let mut state = seed
        .wrapping_mul(6364136223846793005)
        .wrapping_add(1442695040888963407);
    let mut next_u32 = || -> u32 {
        state = state
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        (state >> 32) as u32
    };
    let mut next_f = || -> f64 { (next_u32() as f64) / (u32::MAX as f64) };

    let lane_amps: [f64; 6] = std::array::from_fn(|_| 70.0 + next_f() * 110.0);
    let lane_dy: [f64; 6] = std::array::from_fn(|_| (next_f() - 0.5) * 14.0);
    let lane_sig_y: [f64; 6] = std::array::from_fn(|_| 4.0 + next_f() * 5.0);
    let tilt = (next_f() - 0.5) * 8.0;
    let grad_x = (next_f() - 0.5) * 18.0;

    make_png_rgba(w, h, |x, y| {
        let xf = x as f64;
        let yf = y as f64;
        let mut val = 224.0 + grad_x * (xf / w as f64 - 0.5) + (next_f() - 0.5) * 26.0;
        for l in 0..6 {
            let cx = 24.0 + (l as f64) * 38.0;
            let cy = 48.0 + tilt * (xf / w as f64 - 0.5) + lane_dy[l];
            let dx = (xf - cx) / 11.0;
            let dy = (yf - cy) / lane_sig_y[l];
            val -= lane_amps[l] * (-0.5 * (dx * dx + dy * dy)).exp();
        }
        let g = val.clamp(8.0, 250.0) as u8;
        [g, g, g, 255]
    })
}

fn make_sparse_blue_dapi_png(offset_lsb: u8) -> Vec<u8> {
    let w = 256u32;
    let h = 256u32;
    let nuclei: [(f64, f64, f64); 18] = [
        (24.0, 30.0, 4.5), (68.0, 42.0, 5.0), (120.0, 28.0, 4.2),
        (175.0, 55.0, 5.2), (225.0, 35.0, 4.0), (40.0, 95.0, 4.8),
        (95.0, 110.0, 5.1), (150.0, 92.0, 4.4), (208.0, 118.0, 4.7),
        (28.0, 165.0, 4.5), (82.0, 178.0, 5.0), (138.0, 162.0, 4.6),
        (192.0, 180.0, 4.9), (235.0, 168.0, 4.1), (52.0, 224.0, 4.8),
        (115.0, 232.0, 5.0), (170.0, 220.0, 4.4), (220.0, 235.0, 4.5),
    ];
    make_png_rgba(w, h, |x, y| {
        let mut b = 4.0f64;
        for &(nx, ny, r) in &nuclei {
            let d2 = ((x as f64) - nx).powi(2) + ((y as f64) - ny).powi(2);
            if d2 <= r * r {
                b = (215.0 - offset_lsb as f64).max(1.0);
                break;
            }
        }
        [0, 0, b as u8, 255]
    })
}

#[test]
fn w3a_10_fig013_western_blots_no_fp_dapi_detected_svg_rasters_and_firewall() {
    // 1. Independent Western blots MUST NOT trigger FIG-013 errors or warnings (`C2-FATAL-1`)
    {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path());
        let mut doc = minimal_doc(Preset::Nature2Col, 100.0);
        for k in 0..4u64 {
            let png = make_western_blot_png(100 + k * 7919);
            attach_linked_panel(
                &mut doc,
                &ws,
                &format!("blot_{k}"),
                &format!("src_blot_{k}"),
                &format!("blot_{k}.png"),
                Mime::Png,
                &png,
                Some([240, 96]),
                [8.0 + (k % 2) as f64 * 85.0, 8.0 + (k / 2) as f64 * 42.0],
                [76.0, 32.0],
            );
        }
        let rep = run_audit(&doc, 0, Target::svg(), &ws, None, false).unwrap();
        let f13_err = rep.errors.iter().filter(|f| f.rule == Rule::Fig013).count();
        let f13_warn = rep.warnings.iter().filter(|f| f.rule == Rule::Fig013).count();
        assert_eq!(f13_err, 0, "independent Western blots caused FIG-013 false-positive Error!");
        assert_eq!(f13_warn, 0, "independent Western blots caused FIG-013 false-positive Warning!");
    }

    // 2. Sparse blue DAPI duplicate (`+1` LSB, different SHA-256) MUST be detected (`C2-FATAL-2`, `R02-F-07`)
    {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path());
        let mut doc = minimal_doc(Preset::Nature2Col, 100.0);
        let dapi_a = make_sparse_blue_dapi_png(0);
        let dapi_b = make_sparse_blue_dapi_png(1);
        assert_ne!(sha256_hex(&dapi_a), sha256_hex(&dapi_b));
        attach_linked_panel(
            &mut doc,
            &ws,
            "dapi_a",
            "src_dapi_a",
            "dapi_a.png",
            Mime::Png,
            &dapi_a,
            Some([256, 256]),
            [10.0, 10.0],
            [60.0, 60.0],
        );
        attach_linked_panel(
            &mut doc,
            &ws,
            "dapi_b",
            "src_dapi_b",
            "dapi_b.png",
            Mime::Png,
            &dapi_b,
            Some([256, 256]),
            [85.0, 10.0],
            [60.0, 60.0],
        );
        let rep = run_audit(&doc, 0, Target::svg(), &ws, None, false).unwrap();
        assert!(
            rep.all_findings()
                .any(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE"),
            "sparse blue DAPI duplicate was silently skipped! report={rep:?}"
        );
    }

    // 3. Intensity-inverted Western blot (`255 - I`) MUST be detected (`C2-FATAL-2`)
    {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path());
        let mut doc = minimal_doc(Preset::Nature2Col, 100.0);
        let blot_a = make_western_blot_png(42);
        let pm_a = tiny_skia::Pixmap::decode_png(&blot_a).unwrap();
        let blot_inv = make_png_rgba(pm_a.width(), pm_a.height(), |x, y| {
            let idx = ((y * pm_a.width() + x) * 4) as usize;
            let p = &pm_a.data()[idx..idx + 4];
            [255 - p[0], 255 - p[1], 255 - p[2], 255]
        });
        attach_linked_panel(
            &mut doc,
            &ws,
            "b_orig",
            "src_bo",
            "orig.png",
            Mime::Png,
            &blot_a,
            Some([240, 96]),
            [10.0, 10.0],
            [70.0, 30.0],
        );
        attach_linked_panel(
            &mut doc,
            &ws,
            "b_inv",
            "src_bi",
            "inv.png",
            Mime::Png,
            &blot_inv,
            Some([240, 96]),
            [90.0, 10.0],
            [70.0, 30.0],
        );
        let rep = run_audit(&doc, 0, Target::svg(), &ws, None, false).unwrap();
        assert!(
            rep.errors
                .iter()
                .any(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE"),
            "intensity-inverted blot (255 - I) evaded FIG-013! report={rep:?}"
        );
    }

    // 4. Embedded `data:image/png;base64,...` duplicate inside `osi.panel.svg-raster/1` (`C2-MAJOR-1`)
    {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path());
        let mut doc = minimal_doc(Preset::Nature2Col, 100.0);
        let img = make_western_blot_png(777);
        let b64 = base64::engine::general_purpose::STANDARD.encode(&img);
        let svg_a = format!(
            r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 96"><image x="0" y="0" width="240" height="96" href="data:image/png;base64,{b64}"/><text x="4" y="12" font-family="Arimo" font-size="8">Panel A</text></svg>"##
        );
        let svg_b = format!(
            r##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 96"><image x="0" y="0" width="240" height="96" href="data:image/png;base64,{b64}"/><text x="4" y="12" font-family="Arimo" font-size="8">Panel B</text></svg>"##
        );
        attach_linked_panel(
            &mut doc,
            &ws,
            "svgr_a",
            "src_svgr_a",
            "a.svg",
            Mime::Svg,
            svg_a.as_bytes(),
            None,
            [10.0, 10.0],
            [70.0, 30.0],
        );
        attach_linked_panel(
            &mut doc,
            &ws,
            "svgr_b",
            "src_svgr_b",
            "b.svg",
            Mime::Svg,
            svg_b.as_bytes(),
            None,
            [90.0, 10.0],
            [70.0, 30.0],
        );
        let rep = run_audit(&doc, 0, Target::svg(), &ws, None, false).unwrap();
        assert_eq!(rep.check(Rule::Fig013).status, CheckStatus::Complete);
        assert!(
            rep.errors
                .iter()
                .any(|f| f.rule == Rule::Fig013 && f.code.as_str() == "DUPLICATE"),
            "embedded SVG raster duplicate evaded FIG-013! report={rep:?}"
        );
        assert_eq!(rep.status, GateStatus::Blocked);
    }

    // 5. Unsafe cached linked SVG (`<script>`, `onload`, `<foreignObject>`, remote `<image>`) blocked in `audit` (`C2-MAJOR-6`)
    for (name, bad_svg) in [
        ("script", r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><script>alert(1)</script></svg>"#),
        ("onload", r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" onload="alert(1)"><rect width="10" height="10"/></svg>"#),
        ("foreignObject", r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><foreignObject width="50" height="50"><div>x</div></foreignObject></svg>"#),
        ("remote_image", r#"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><image href="https://evil.example/x.png" width="10" height="10"/></svg>"#),
    ] {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path());
        let mut doc = minimal_doc(Preset::Nature1Col, 60.0);
        attach_linked_panel(
            &mut doc,
            &ws,
            "bad_lp",
            "src_bad",
            "bad.svg",
            Mime::Svg,
            bad_svg.as_bytes(),
            None,
            [5.0, 5.0],
            [40.0, 40.0],
        );
        let rep = run_audit(&doc, 0, Target::svg(), &ws, None, false).unwrap();
        assert_eq!(rep.status, GateStatus::Blocked, "unsafe SVG '{name}' must block audit");
        assert!(
            rep.errors.iter().any(|f| f.code.as_str() == "UNSAFE_LINKED_SVG"),
            "unsafe SVG '{name}' missing UNSAFE_LINKED_SVG error: {rep:?}"
        );
    }

    // 6. `WorkspaceSources` must NOT echo `doc.provenance`'s own `raw_input_sha256s` (`R02-F-09`)
    {
        let td = tempfile::tempdir().unwrap();
        let ws = Workspace::new(td.path());
        let mut doc = minimal_doc(Preset::Nature1Col, 60.0);
        let svg_bytes = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60"><rect width="100" height="60" fill="#FFFFFF"/></svg>"##;
        let media_sha = ws.cache_put(svg_bytes).unwrap();
        atomic_write(&ws.root().join("flow.svg"), svg_bytes).unwrap();
        let src_sha = HashHex::new(sha256_hex(svg_bytes)).unwrap();
        let fake_raw = HashHex::new("b".repeat(64)).unwrap();
        let sel = Selector {
            app: App::Flowcyto,
            file: "flow.svg".into(),
            kind: SelectorKind::Gate,
            key: id("g1"),
            artifact_id: None,
        };
        doc.provenance.insert(
            id("src_flow"),
            Source {
                selector: sel.clone(),
                render: RenderSpec {
                    format: RenderFormat::Svg,
                    width_mm: 40.0,
                    height_mm: 24.0,
                    dpi: 72,
                    preset: Preset::Nature1Col,
                },
                history: vec![Evidence {
                    source_sha256: src_sha,
                    raw_input_sha256s: vec![fake_raw],
                    repro_script_sha256: None,
                    app_version: "1.0.0".into(),
                    modality: Modality::Plot,
                    media: Media {
                        sha256: media_sha,
                        mime: Mime::Svg,
                        bytes: svg_bytes.len() as u64,
                        native_px: None,
                        um_per_px: None,
                        embedded_bar_verified: false,
                    },
                    audit: None,
                }],
            },
        );
        let ws_src = WorkspaceSources { ws: &ws, doc: &doc };
        let obs = ws_src.source(&sel);
        match obs {
            SourceObservation::Present { raw_inputs, .. } => {
                assert!(
                    raw_inputs.is_empty(),
                    "WorkspaceSources echoed doc.provenance raw_input_sha256s back! got {raw_inputs:?}"
                );
            }
            SourceObservation::Missing => panic!("source should be present"),
        }
    }
}

// =================================================================================================
// 11. `ShapedMetrics` (`R14-M10`), `copilot` Proxy Strip (`R13-MAJOR-1`), `is_pid_alive` (`R14-m5`),
//     & `atomic_write` vs `atomic_write_private` (`R14-m2`)
// =================================================================================================

#[test]
fn w3a_11_fonts_effective_runs_copilot_proxy_strip_pid_liveness_and_file_modes() {
    // 1. `ShapedMetrics` measures `effective_runs()` when `bio_typeset: Some(true)` (`R14-M10`)
    let mut t_plain: TextNode = {
        let mut v = make_text_json("tp", 0.0, 0.0, 10.0, "H_2O / Ca^2+");
        v.as_object_mut().unwrap().remove("type");
        serde_json::from_value(v).unwrap()
    };
    t_plain.bio_typeset = Some(false);
    let mut t_bio = t_plain.clone();
    t_bio.bio_typeset = Some(true);
    let b_plain = ShapedMetrics.text_box(&t_plain);
    let b_bio = ShapedMetrics.text_box(&t_bio);
    assert!(
        b_bio.w < b_plain.w,
        "bio_typeset should strip '_'/'^' markup and shrink sub/sup width: plain={}, bio={}",
        b_plain.w,
        b_bio.w
    );
    assert!(
        b_bio.h > b_plain.h,
        "bio_typeset should add sub/sup vertical headroom: plain={}, bio={}",
        b_plain.h,
        b_bio.h
    );

    // 2. `copilot::run_prompt(Ollama)` strips proxy env vars on loopback execution (`R13-MAJOR-1`)
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let td = tempfile::tempdir().unwrap();
        let bin_dir = td.path().join("bin");
        fs::create_dir_all(&bin_dir).unwrap();
        let fake_ollama = bin_dir.join("ollama");
        fs::write(
            &fake_ollama,
            "#!/bin/sh\necho \"HTTP=${HTTP_PROXY:-UNSET} HTTPS=${HTTPS_PROXY:-UNSET} ALL=${ALL_PROXY:-UNSET} NO=${NO_PROXY:-UNSET} HOST=${OLLAMA_HOST:-UNSET}\"\n",
        )
        .unwrap();
        fs::set_permissions(&fake_ollama, fs::Permissions::from_mode(0o755)).unwrap();

        let rep = copilot::run_prompt(
            CopilotProvider::Ollama,
            "hello",
            Some("qwen2.5:14b"),
            PrivacyPolicy::default(),
            false,
            std::slice::from_ref(&bin_dir),
        )
        .unwrap();
        assert_eq!(rep.exit_code, Some(0));
        assert!(rep.stdout.contains("HTTP=UNSET"), "stdout={}", rep.stdout);
        assert!(rep.stdout.contains("HTTPS=UNSET"), "stdout={}", rep.stdout);
        assert!(rep.stdout.contains("ALL=UNSET"), "stdout={}", rep.stdout);
        assert!(
            rep.stdout.contains("HOST=http://127.0.0.1:11434"),
            "stdout={}",
            rep.stdout
        );
        assert!(
            rep.stdout.contains("NO=127.0.0.1,localhost,::1"),
            "stdout={}",
            rep.stdout
        );
    }

    // 3. `is_pid_alive` treats EPERM as alive & rejects 0 / u32::MAX overflow (`R14-m5`)
    assert!(is_pid_alive(std::process::id()));
    assert!(!is_pid_alive(0));
    assert!(!is_pid_alive(u32::MAX));
    #[cfg(unix)]
    assert!(
        is_pid_alive(1),
        "PID 1 (EPERM for non-root) must be treated as alive"
    );

    // 4. `atomic_write_private` writes 0600; `atomic_write` refuses leaf symlinks (`R14-m2`)
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let td = tempfile::tempdir().unwrap();
        let priv_f = td.path().join("secret.tok");
        atomic_write_private(&priv_f, b"tok").unwrap();
        assert_eq!(
            fs::symlink_metadata(&priv_f).unwrap().permissions().mode() & 0o777,
            0o600
        );

        let victim = td.path().join("victim.txt");
        let link = td.path().join("link.txt");
        fs::write(&victim, b"keep").unwrap();
        std::os::unix::fs::symlink(&victim, &link).unwrap();
        assert!(atomic_write(&link, b"clobber").is_err());
        assert_eq!(fs::read(&victim).unwrap(), b"keep");
    }
}
