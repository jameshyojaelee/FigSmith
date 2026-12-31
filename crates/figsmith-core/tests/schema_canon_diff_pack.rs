//! Schema, canonicalization, diff, and pack regression & verification suite covering:
//! - `canon.rs` & `io.rs` (`C4` FATAL-03): lossless scientific float serialization & `.figsmithz` round-trip
//! - `commands.rs` (`C4` FATAL-01, FATAL-06): `motionHooks` pruning on node deletion + `Symbols`/`Artboards`/`MotionHooks` edits
//! - `diff.rs` (`C4` FATAL-04, FATAL-05): `motionHooks`/`layers`/`provenance` hunks + all 4 merge-crash classes
//! - `motion.rs` (`C4` FATAL-02, MAJOR-01, MAJOR-03): group `staggerS` overflow, `spring(u)` monotonic/arc clamping, NaN/Inf rejection
//! - `schema.rs` (`C4` FATAL-06, `C1-M03`, `R02` M-03): `cameraQuat` overflow rejection, `DataPlotPoint.size >= 0.0`, `series.id`, journal presets
//! - `pack.rs` (`C3` FATAL-4, FATAL-5, MAJOR-3, MAJOR-4): morphology, Greek transliteration, Stage 2 > Stage 3 ranking, Jaccard >= 0.25, `search_scored`, and latency

use std::collections::BTreeMap;
use std::time::Instant;

use figsmith_core::canon::{format_f64, parse_strict, to_canonical_bytes};
use figsmith_core::commands::{Edit, Session};
use figsmith_core::diff::{
    apply_selected_hunks, diff_documents, modify_provenance_hunk_id, resolve_hunk_selection,
    MODIFY_LAYERS_HUNK_ID, MODIFY_MOTION_HOOKS_HUNK_ID, MODIFY_MOTION_HUNK_ID,
};
use figsmith_core::io::{decode_plain, encode_plain, read_portable, write_portable, PortableBundle};
use figsmith_core::motion::{
    effective_stagger_s, eval_action_progress, eval_arc_bulge, spring_easing, validate_motion,
    Motion, MotionAction, MotionBackdrop, MotionBeat, MotionEasing, MotionPreset, MotionSpotlight,
    NodeTrack,
};
use figsmith_core::pack::{
    normalize_query, singularize_token, FsPack, DEFAULT_MAX_TAR_BYTES, STAGE4_MIN_JACCARD,
};
use figsmith_core::schema::{
    id, validate, App, ArtboardSpec, Background, BoxMm, ConnectorKind, ConnectorNode, Corner,
    Credit, CreditPort, DataBoundPlotNode, DataPlotKind, DataPlotPoint, DataPlotRefLine,
    DataPlotSeries, DataPlotShape, Endpoint, Evidence, FigSmithDocV1, GroupNode, HashHex, IconNode,
    IconStyle, Id, LabelCase, Layer, License, LinkedPanelNode, Media, Mime, Modality, MotionHook,
    NormalizationTier, Paint, Panel, ParametricProteinNode, Preset, RenderFormat, RenderSpec,
    Route, ScaleBarNode, ScaleUnit, SceneNode, Selector, SelectorKind, ShapeKind, ShapeNode,
    Source,
};
use figsmith_core::sha256_hex;

fn dummy_hash() -> HashHex {
    HashHex::new("a".repeat(64)).unwrap()
}

fn minimal_pdb() -> String {
    concat!(
        "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 80.00           C  \n",
        "ATOM      2  CA  GLY A  42       3.800   0.000   0.000  1.00 85.00           C  \n",
        "ATOM      3  CA  VAL A  43       7.600   1.000   0.000  1.00 90.00           C  \n"
    )
    .to_owned()
}

fn rect_node(nid: &str, x: f64, y: f64) -> SceneNode {
    SceneNode::Shape(ShapeNode {
        id: id(nid),
        name: nid.to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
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
        editorial_shader: None,
        kind: ShapeKind::Rect,
        width_mm: 20.0,
        height_mm: 12.0,
        radius_mm: 0.0,
        fill: Some(Paint::new("slot1").unwrap()),
        stroke: Some(Paint::new("stroke").unwrap()),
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
}

fn group_node(nid: &str, children: Vec<Id>, panel: Option<Panel>) -> SceneNode {
    SceneNode::Group(GroupNode {
        id: id(nid),
        name: nid.to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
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
        children,
        panel,
        clip_child_id: None,
        symbol_ref: None,
        repeat: None,
        boolean_op: None,
    })
}

fn protein_node(nid: &str, pinned: Option<Vec<String>>, quat: Option<[f64; 4]>) -> SceneNode {
    SceneNode::ParametricProtein(ParametricProteinNode {
        id: id(nid),
        name: nid.to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        origin_mm: [10.0, 10.0],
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
        width_mm: 40.0,
        height_mm: 40.0,
        pdb_or_cif: minimal_pdb(),
        format: Some("pdb".into()),
        render_style: Some("cartoon_ribbon".into()),
        color_mode: Some("secondary_structure".into()),
        camera_quat: quat,
        zoom: Some(1.0),
        pinned_residues: pinned,
    })
}

fn connector_node(nid: &str, from: (&str, &str), to: (&str, &str)) -> SceneNode {
    SceneNode::Connector(ConnectorNode {
        id: id(nid),
        name: nid.to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        blend_mode: None,
        visual_role: None,
        editorial_shader: None,
        from: Endpoint {
            node_id: id(from.0),
            port: id(from.1),
        },
        to: Endpoint {
            node_id: id(to.0),
            port: id(to.1),
        },
        kind: ConnectorKind::Activation,
        route: Route::AutoOrthogonal,
        stroke: Paint::new("stroke").unwrap(),
        stroke_pt: 0.75,
        bend_mm: None,
        badge: None,
    })
}

fn linked_panel_with_source(nid: &str, um_per_px: Option<f64>) -> (SceneNode, Source) {
    let lp = SceneNode::LinkedPanel(LinkedPanelNode {
        id: id(nid),
        name: nid.to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        origin_mm: [10.0, 10.0],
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
        source_id: id(nid),
        width_mm: 40.0,
        height_mm: 30.0,
        crop_rect: None,
        clip_shape: None,
        clip_radius_mm: None,
        zoom_source: None,
    });
    let src = Source {
        selector: Selector {
            app: App::Local,
            file: "microscopy.png".into(),
            kind: SelectorKind::Image,
            key: id("img1"),
            artifact_id: None,
        },
        render: RenderSpec {
            preset: Preset::Nature1Col,
            width_mm: 40.0,
            height_mm: 30.0,
            dpi: 300,
            format: RenderFormat::Png,
        },
        history: vec![Evidence {
            source_sha256: dummy_hash(),
            raw_input_sha256s: Vec::new(),
            repro_script_sha256: None,
            app_version: "0.4.0".into(),
            modality: Modality::Fluorescence,
            audit: None,
            media: Media {
                mime: Mime::Png,
                sha256: dummy_hash(),
                bytes: 24,
                native_px: Some([800, 600]),
                um_per_px,
                embedded_bar_verified: false,
            },
        }],
    };
    (lp, src)
}

fn scale_bar_node(nid: &str, panel_id: &str) -> SceneNode {
    SceneNode::ScaleBar(ScaleBarNode {
        id: id(nid),
        name: nid.to_owned(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        blend_mode: None,
        visual_role: None,
        editorial_shader: None,
        panel_id: id(panel_id),
        length_um: 50.0,
        unit: ScaleUnit::Um,
        corner: Corner::Br,
        inset_mm: [2.0, 2.0],
        ink: Paint::new("#FFFFFF").unwrap(),
        stroke_pt: 1.5,
        font_pt: 7.0,
    })
}

fn tiny_png(w: u32, h: u32) -> Vec<u8> {
    let mut v = vec![0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A, 0, 0, 0, 13];
    v.extend_from_slice(b"IHDR");
    v.extend_from_slice(&w.to_be_bytes());
    v.extend_from_slice(&h.to_be_bytes());
    v.extend_from_slice(&[8, 2, 0, 0, 0, 0, 0, 0, 0]);
    v
}

// =============================================================================================
// 1. canon.rs & io.rs (C4 FATAL-03)
// =============================================================================================

#[test]
fn canon_and_io_preserve_scientific_floats_and_roundtrip_figsmithz() {
    assert_eq!(format_f64(1e-9).unwrap(), "0.000000001");
    assert_eq!(format_f64(1e-8).unwrap(), "0.00000001");
    assert_eq!(format_f64(1e-7).unwrap(), "0.0000001");
    assert_eq!(format_f64(5e-7).unwrap(), "0.0000005");
    assert_eq!(format_f64(-1e-9).unwrap(), "-0.000000001");
    assert_eq!(format_f64(-0.0).unwrap(), "0");
    assert_eq!(format_f64(0.0).unwrap(), "0");
    assert_eq!(format_f64(135.0).unwrap(), "135");
    assert_eq!(format_f64(1e21).unwrap(), "1000000000000000000000");

    let mut doc = FigSmithDocV1::new_empty(id("doc_sci"), "Dose Response", Preset::Nature1Col, 80.0);
    let plot = DataBoundPlotNode {
        id: id("dp1"),
        name: "Dose Response".into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        origin_mm: [8.0, 10.0],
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
        width_mm: 72.0,
        height_mm: 50.0,
        plot_kind: DataPlotKind::DoseResponse,
        title: Some("Picomolar/Nanomolar IC50".into()),
        x_label: Some("Concentration (M)".into()),
        y_label: Some("p-value".into()),
        x_range: Some([1e-12, 1e-6]),
        y_range: Some([1e-15, 1.0]),
        font_size_pt: Some(7.5),
        show_legend: Some(true),
        show_trend: None,
        show_individuals: None,
        series: vec![DataPlotSeries {
            id: "drug_a".into(),
            label: "Drug A".into(),
            color: "#0072B2".into(),
            shape: Some(DataPlotShape::Circle),
            points: vec![
                DataPlotPoint {
                    x: 1e-9,
                    y: 1e-12,
                    size: Some(0.0),
                    label: None,
                    highlight: None,
                    y_low: None,
                    y_high: None,
                },
                DataPlotPoint {
                    x: 1e-8,
                    y: 2.5e-10,
                    size: Some(12.5),
                    label: None,
                    highlight: None,
                    y_low: None,
                    y_high: None,
                },
                DataPlotPoint {
                    x: 1e-7,
                    y: 3.141592653589793e-8,
                    size: Some(50.0),
                    label: None,
                    highlight: None,
                    y_low: None,
                    y_high: None,
                },
            ],
        }],
        reference_lines: Some(vec![DataPlotRefLine {
            axis: "x".into(),
            value: 5e-9,
            label: Some("IC50".into()),
            dashed: Some(true),
            color: Some("#D55E00".into()),
        }]),
        source_file: None,
        source_sha256: None,
    };
    doc.nodes.insert(id("dp1"), SceneNode::DataPlot(plot));
    doc.layers[0].roots.push(id("dp1"));

    let plain = encode_plain(&doc).expect("canonical encode");
    let text = std::str::from_utf8(&plain).unwrap();
    assert!(text.contains("\"x\": 0.000000001"), "1e-9 must not collapse to 0");
    assert!(text.contains("\"x\": 0.00000001"), "1e-8 must not collapse to 0");
    assert!(text.contains("\"x\": 0.0000001"), "1e-7 must not collapse to 0");
    assert!(text.contains("\"value\": 0.000000005"), "5e-9 ref line preserved");

    let decoded = decode_plain(&plain).expect("plain roundtrip");
    assert_eq!(decoded, doc);

    // Portable `.figsmithz` round-trip (`io::read_portable` checks `encode_plain(&doc) == scene`)
    let bundle = PortableBundle {
        document: doc.clone(),
        icons: BTreeMap::new(),
        assets: BTreeMap::new(),
        thumbnail_png: tiny_png(512, 300),
        preview_pdf: b"%PDF-1.7\n%%EOF\n".to_vec(),
    };
    let zip_bytes = write_portable(&bundle).expect("write_portable must succeed");
    let reloaded = read_portable(&zip_bytes).expect("read_portable must accept canonical 1e-9 scene");
    assert_eq!(reloaded.document, doc);
}

// =============================================================================================
// 2. commands.rs (C4 FATAL-01, FATAL-06)
// =============================================================================================

#[test]
fn commands_prune_motion_hooks_on_delete_and_support_symbols_artboards_edits() {
    let mut doc = FigSmithDocV1::new_empty(id("doc_cmd"), "Hooks", Preset::Nature1Col, 80.0);
    doc.nodes.insert(id("s1"), rect_node("s1", 10.0, 10.0));
    doc.nodes.insert(id("s2"), rect_node("s2", 40.0, 10.0));
    doc.layers[0].roots = vec![id("s1"), id("s2")];
    let mut hooks = BTreeMap::new();
    hooks.insert(
        id("s1"),
        MotionHook {
            key: "step_one".into(),
            role: "focus".into(),
            origin_mm: Some([20.0, 16.0]),
        },
    );
    hooks.insert(
        id("s2"),
        MotionHook {
            key: "step_two".into(),
            role: "flow".into(),
            origin_mm: None,
        },
    );
    doc.motion_hooks = Some(hooks);

    let mut sess = Session::open(doc).unwrap();
    // Non-cascade delete of node with motionHook must NOT deadlock at /motionHooks/s1
    sess.delete_nodes(0, &[id("s1")], false)
        .expect("deleting node with motionHook must prune dangling hook");
    assert!(sess.document().motion_hooks.as_ref().unwrap().get(&id("s1")).is_none());
    assert!(sess.document().motion_hooks.as_ref().unwrap().get(&id("s2")).is_some());

    // Direct Edit::Remove on last hooked node clears motion_hooks to None
    sess.apply(1, &[Edit::Remove { node_id: id("s2") }])
        .expect("Edit::Remove must prune motionHook");
    assert!(sess.document().motion_hooks.is_none());

    // Undo restores s2 and its hook; set_motion_hook updates & removes cleanly
    sess.undo(2).unwrap();
    assert!(sess.document().motion_hooks.as_ref().unwrap().contains_key(&id("s2")));
    sess.set_motion_hook(
        3,
        id("s2"),
        Some(MotionHook {
            key: "step_two_v2".into(),
            role: "reveal".into(),
            origin_mm: None,
        }),
    )
    .unwrap();
    assert_eq!(
        sess.document().motion_hooks.as_ref().unwrap()[&id("s2")].key,
        "step_two_v2"
    );

    // Wire deserialization & application of Edit::Symbols and Edit::Artboards (TS parity)
    let mut sym_nodes = BTreeMap::new();
    sym_nodes.insert(id("sr1"), rect_node("sr1", 0.0, 0.0));
    let sym_edit: Edit = serde_json::from_value(serde_json::json!({
        "op": "symbols",
        "symbols": {
            "sym1": {
                "id": "sym1",
                "name": "Unit",
                "widthMm": 20.0,
                "heightMm": 12.0,
                "nodes": sym_nodes,
                "rootIds": ["sr1"]
            }
        }
    }))
    .expect("Edit::Symbols wire JSON");
    sess.apply(4, &[sym_edit]).unwrap();
    assert!(sess.document().symbol(&id("sym1")).is_some());

    // Omitted `symbols` clears cleanly (matching JS JSON.stringify({ op: "symbols", symbols: undefined }))
    let clear_sym: Edit = serde_json::from_value(serde_json::json!({ "op": "symbols" })).unwrap();
    sess.apply(5, &[clear_sym]).unwrap();
    assert!(sess.document().symbols.is_none());

    let board = ArtboardSpec {
        id: id("ab2"),
        name: "Panel B".into(),
        preset: Preset::Nature1Col,
        origin_mm: [100.0, 0.0],
        width_mm: 89.0,
        height_mm: 80.0,
        bleed_mm: 0.0,
        background_hex: Background::White,
        guides: None,
    };
    let ab_edit: Edit = serde_json::from_value(serde_json::json!({
        "op": "artboards",
        "artboards": [board]
    }))
    .expect("Edit::Artboards wire JSON");
    sess.apply(6, &[ab_edit]).unwrap();
    assert_eq!(sess.document().artboards.as_ref().unwrap().len(), 1);

    let clear_ab: Edit = serde_json::from_value(serde_json::json!({ "op": "artboards" })).unwrap();
    sess.apply(7, &[clear_ab]).unwrap();
    assert!(sess.document().artboards.is_none());
}

// =============================================================================================
// 3. diff.rs (C4 FATAL-04 & FATAL-05)
// =============================================================================================

#[test]
fn diff_preserves_motion_hooks_layers_and_provenance_on_accept_all() {
    let mut base = FigSmithDocV1::new_empty(id("doc_diff4"), "Diff4", Preset::Nature1Col, 80.0);
    base.nodes.insert(id("s1"), rect_node("s1", 10.0, 10.0));
    let (lp, src) = linked_panel_with_source("lp1", Some(0.5));
    base.nodes.insert(id("lp1"), lp);
    base.provenance.insert(id("lp1"), src);
    base.layers[0].roots = vec![id("s1"), id("lp1")];

    let mut prop = base.clone();
    // 1. Add motionHooks
    let mut hooks = BTreeMap::new();
    hooks.insert(
        id("s1"),
        MotionHook {
            key: "k1".into(),
            role: "focus".into(),
            origin_mm: None,
        },
    );
    prop.motion_hooks = Some(hooks);
    // 2. Rename, hide, lock layer 0, swap root z-order, and add layer 2
    prop.layers[0].name = "Renamed Layer".into();
    prop.layers[0].visible = false;
    prop.layers[0].locked = true;
    prop.layers[0].roots = vec![id("lp1"), id("s1")];
    prop.layers.push(Layer {
        id: id("overlay"),
        name: "Overlay".into(),
        visible: true,
        locked: false,
        roots: Vec::new(),
    });
    // 3. Recalibrate provenance without changing LinkedPanelNode itself
    prop.provenance.get_mut(&id("lp1")).unwrap().history[0]
        .media
        .um_per_px = Some(0.25);

    let report = diff_documents(&base, &prop);
    assert!(report.hunk_by_id.contains_key(MODIFY_MOTION_HOOKS_HUNK_ID));
    assert!(report.hunk_by_id.contains_key(MODIFY_LAYERS_HUNK_ID));
    assert!(report
        .hunk_by_id
        .contains_key(&modify_provenance_hunk_id("lp1")));
    assert_eq!(report.summary.total_hunks, 3);

    // Accept-All must reproduce proposed_doc bit-for-bit
    let all_ids: Vec<&str> = report.hunks.iter().map(|h| h.id()).collect();
    let applied = apply_selected_hunks(&base, &prop, all_ids, []).unwrap();
    assert_eq!(applied.doc.motion_hooks, prop.motion_hooks);
    assert_eq!(applied.doc.layers, prop.layers);
    assert_eq!(
        applied.doc.provenance[&id("lp1")].history[0].media.um_per_px,
        Some(0.25)
    );
    assert_eq!(
        encode_plain(&applied.doc).unwrap(),
        encode_plain(&prop).unwrap()
    );
}

#[test]
fn diff_apply_selected_hunks_handles_all_four_fatal05_crash_classes() {
    // --- Crash (a): Protein pinned_residues port removal & Icon credit port removal ---
    let mut base_a = FigSmithDocV1::new_empty(id("doc_a"), "Port", Preset::Nature2Col, 80.0);
    base_a.nodes.insert(
        id("prot1"),
        protein_node("prot1", Some(vec!["A:42".into()]), Some([1.0, 0.0, 0.0, 0.0])),
    );
    base_a.nodes.insert(id("r1"), rect_node("r1", 80.0, 10.0));
    base_a
        .nodes
        .insert(id("conn1"), connector_node("conn1", ("prot1", "A:42"), ("r1", "west")));
    base_a.layers[0].roots = vec![id("prot1"), id("r1"), id("conn1")];

    let mut prop_a = base_a.clone();
    if let Some(SceneNode::ParametricProtein(p)) = prop_a.nodes.get_mut(&id("prot1")) {
        p.pinned_residues = None;
        // Also strip residue 42 from PDB so "A:42" is no longer a valid residue port
        p.pdb_or_cif = "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 80.00           C  \n".into();
    }
    if let Some(SceneNode::Connector(c)) = prop_a.nodes.get_mut(&id("conn1")) {
        c.from.port = id("east");
    }
    // Partial subset 1: accept only modify-node:prot1 -> auto-pulls modify-node:conn1
    let app_a1 = apply_selected_hunks(&base_a, &prop_a, ["modify-node:prot1"], []).unwrap();
    assert!(validate(&app_a1.doc).is_ok());
    // Partial subset 2: accept modify-node:prot1 while rejecting modify-node:conn1 -> excludes prot1
    let app_a2 =
        apply_selected_hunks(&base_a, &prop_a, ["modify-node:prot1"], ["modify-node:conn1"])
            .unwrap();
    assert!(validate(&app_a2.doc).is_ok());

    // Icon Credit.ports removal variant of Crash (a)
    let mut base_ai = FigSmithDocV1::new_empty(id("doc_ai"), "IconPort", Preset::Nature2Col, 80.0);
    base_ai.attribution.insert(
        id("ic1"),
        Credit {
            id: id("ic1"),
            title: "Receptor".into(),
            source: "Test".into(),
            source_url: "https://example.org".into(),
            author: "Tester".into(),
            spdx: License::Cc0,
            zero_attribution_eligible: true,
            normalization_tier: NormalizationTier::HarmonizeFull,
            sha256_raw: dummy_hash(),
            sha256_norm: dummy_hash(),
            sha256_verbatim: dummy_hash(),
            modifications_history: Vec::new(),
            tags: Vec::new(),
            view_box: [128.0, 128.0],
            ports: vec![CreditPort {
                name: id("binding_site"),
                x: 64.0,
                y: 16.0,
            }],
            notice: String::new(),
        },
    );
    base_ai.nodes.insert(
        id("icon1"),
        SceneNode::Icon(IconNode {
            id: id("icon1"),
            name: "Receptor".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![id("ic1")],
            origin_mm: [10.0, 10.0],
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
            icon_id: id("ic1"),
            width_mm: 20.0,
            style: IconStyle::Studio,
            overrides: BTreeMap::new(),
            tint_hex: None,
            tint_amount: None,
        }),
    );
    base_ai.nodes.insert(id("r1"), rect_node("r1", 60.0, 10.0));
    base_ai.nodes.insert(
        id("conn1"),
        connector_node("conn1", ("icon1", "binding_site"), ("r1", "west")),
    );
    base_ai.layers[0].roots = vec![id("icon1"), id("r1"), id("conn1")];
    let mut prop_ai = base_ai.clone();
    prop_ai.attribution.get_mut(&id("ic1")).unwrap().ports.clear();
    if let Some(SceneNode::Connector(c)) = prop_ai.nodes.get_mut(&id("conn1")) {
        c.from.port = id("east");
    }
    let app_ai = apply_selected_hunks(&base_ai, &prop_ai, ["modify-credits:ic1"], []).unwrap();
    assert!(validate(&app_ai.doc).is_ok());

    // --- Crash (b): Nested panel group promotion (`/nodes/g_in/panel`) ---
    let mut base_b = FigSmithDocV1::new_empty(id("doc_b"), "Panels", Preset::Nature2Col, 80.0);
    let panel_a = Panel {
        letter: "a".into(),
        frame: BoxMm {
            x: 5.0,
            y: 5.0,
            w: 60.0,
            h: 40.0,
        },
        label_pt: 8.0,
        offset_mm: [0.0, 0.0],
    };
    base_b.nodes.insert(id("leaf"), rect_node("leaf", 10.0, 10.0));
    base_b.nodes.insert(
        id("g_in"),
        group_node("g_in", vec![id("leaf")], Some(panel_a.clone())),
    );
    base_b
        .nodes
        .insert(id("g_out"), group_node("g_out", vec![id("g_in")], None));
    base_b.layers[0].roots = vec![id("g_out")];

    let mut prop_b = base_b.clone();
    if let Some(SceneNode::Group(g)) = prop_b.nodes.get_mut(&id("g_out")) {
        g.panel = Some(panel_a);
    }
    if let Some(SceneNode::Group(g)) = prop_b.nodes.get_mut(&id("g_in")) {
        g.panel = None;
    }
    let app_b1 = apply_selected_hunks(&base_b, &prop_b, ["modify-node:g_out"], []).unwrap();
    assert!(validate(&app_b1.doc).is_ok());
    let app_b2 =
        apply_selected_hunks(&base_b, &prop_b, ["modify-node:g_out"], ["modify-node:g_in"])
            .unwrap();
    assert!(validate(&app_b2.doc).is_ok());

    // --- Crash (c): Same-ID node variant replacement (`LinkedPanel` -> `Shape`) ---
    let mut base_c = FigSmithDocV1::new_empty(id("doc_c"), "Variant", Preset::Nature2Col, 80.0);
    let (lp, src) = linked_panel_with_source("lp1", Some(0.5));
    base_c.nodes.insert(id("lp1"), lp);
    base_c.provenance.insert(id("lp1"), src);
    base_c.nodes.insert(id("sb1"), scale_bar_node("sb1", "lp1"));
    base_c.layers[0].roots = vec![id("lp1"), id("sb1")];

    let mut prop_c = FigSmithDocV1::new_empty(id("doc_c"), "Variant", Preset::Nature2Col, 80.0);
    prop_c.nodes.insert(id("lp1"), rect_node("lp1", 10.0, 10.0));
    prop_c.layers[0].roots = vec![id("lp1")];

    let app_c1 = apply_selected_hunks(&base_c, &prop_c, ["modify-node:lp1"], []).unwrap();
    assert!(validate(&app_c1.doc).is_ok());
    let app_c2 =
        apply_selected_hunks(&base_c, &prop_c, ["modify-node:lp1"], ["remove-node:sb1"]).unwrap();
    assert!(validate(&app_c2.doc).is_ok());

    // --- Crash (d): `sanitize_motion` `ScaleBar` `FadeOut.scale_end` ---
    let mut base_d = FigSmithDocV1::new_empty(id("doc_d"), "FadeOutSB", Preset::Nature2Col, 80.0);
    let (lp_d, src_d) = linked_panel_with_source("lp1", Some(0.5));
    base_d.nodes.insert(id("lp1"), lp_d);
    base_d.provenance.insert(id("lp1"), src_d);
    base_d.nodes.insert(id("x1"), rect_node("x1", 55.0, 10.0));
    base_d.layers[0].roots = vec![id("lp1"), id("x1")];
    base_d.motion = Some(Motion {
        version: 1,
        preset: MotionPreset::Tweet16x9,
        duration_s: 10.0,
        seamless_loop: false,
        backdrop: MotionBackdrop::Paper,
        citation: None,
        beats: Vec::new(),
        tracks: vec![NodeTrack {
            node_id: id("x1"),
            actions: vec![MotionAction::FadeOut {
                start_s: 1.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseOut,
                to_opacity: Some(0.0),
                scale_end: Some(0.5),
                hold_end: Some(true),
                stagger_s: None,
            }],
        }],
    });
    let mut prop_d = base_d.clone();
    prop_d.nodes.insert(id("x1"), scale_bar_node("x1", "lp1"));
    prop_d.motion.as_mut().unwrap().tracks[0].actions = vec![MotionAction::FadeOut {
        start_s: 1.0,
        duration_s: 1.0,
        easing: MotionEasing::EaseOut,
        to_opacity: Some(0.0),
        scale_end: None,
        hold_end: Some(true),
        stagger_s: None,
    }];
    let app_d =
        apply_selected_hunks(&base_d, &prop_d, ["modify-node:x1"], [MODIFY_MOTION_HUNK_ID])
            .unwrap();
    assert!(validate(&app_d.doc).is_ok());

    // Verify all subsets of hunks for Crash (a) resolve cleanly without panicking or failing validate
    let rep_a = diff_documents(&base_a, &prop_a);
    let n = rep_a.hunks.len();
    for mask in 0..(1usize << n) {
        let mut acc = Vec::new();
        let mut rej = Vec::new();
        for (i, h) in rep_a.hunks.iter().enumerate() {
            if (mask >> i) & 1 == 1 {
                acc.push(h.id());
            } else {
                rej.push(h.id());
            }
        }
        let _ = resolve_hunk_selection(&rep_a, acc.iter().copied(), rej.iter().copied());
        let merged =
            apply_selected_hunks(&base_a, &prop_a, acc.iter().copied(), rej.iter().copied())
                .unwrap();
        assert!(validate(&merged.doc).is_ok());
    }
}

// =============================================================================================
// 4. motion.rs (C4 FATAL-02, MAJOR-01, MAJOR-03)
// =============================================================================================

#[test]
fn motion_stagger_overflow_spring_clamping_and_nan_rejection() {
    // FATAL-02: 6-child group stagger overflow
    let mut doc = FigSmithDocV1::new_empty(id("doc_m"), "Motion", Preset::Nature2Col, 80.0);
    let mut kids = Vec::new();
    for i in 0..6 {
        let cid = format!("c{i}");
        doc.nodes.insert(id(&cid), rect_node(&cid, 5.0 + i as f64 * 12.0, 10.0));
        kids.push(id(&cid));
    }
    doc.nodes.insert(id("g1"), group_node("g1", kids, None));
    doc.layers[0].roots = vec![id("g1")];

    doc.motion = Some(Motion {
        version: 1,
        preset: MotionPreset::Tweet16x9,
        duration_s: 5.0,
        seamless_loop: false,
        backdrop: MotionBackdrop::Paper,
        citation: None,
        beats: Vec::new(),
        tracks: vec![NodeTrack {
            node_id: id("g1"),
            actions: vec![MotionAction::FadeIn {
                start_s: 1.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseOut,
                stagger_s: Some(1.5),
            }],
        }],
    });
    assert_eq!(
        validate(&doc).unwrap_err().pointer,
        "/motion/tracks/0/actions/0/staggerS"
    );
    let rep = validate_motion(&doc);
    assert!(!rep.valid);
    assert!(rep.issues.iter().any(|i| i.code == "ACTION_EXCEEDS_DURATION"));

    // Clamping helper keeps all 6 children inside [1.0, 5.0]
    let safe_step = effective_stagger_s(1.0, 1.0, 5.0, 6, 1.5);
    assert!((safe_step - 0.6).abs() < 1e-9);
    doc.motion.as_mut().unwrap().tracks[0].actions[0].set_stagger_s(Some(0.5));
    assert!(validate(&doc).is_ok());
    assert!(validate_motion(&doc).valid);

    // MAJOR-01: spring overshoot clamping & C1 settlement
    assert_eq!(spring_easing(0.0), 0.0);
    assert_eq!(spring_easing(1.0), 1.0);
    assert_eq!(spring_easing(f64::NAN), 0.0);
    let slope_end = (spring_easing(1.0) - spring_easing(0.9999)) / 0.0001;
    assert!(slope_end.abs() < 1e-4, "spring'(1^-) should settle smoothly: {slope_end}");

    // Monotonic progress under Spring never saturates at u = 0.305 and never shrinks at u = 0.781
    let mut prev = 0.0;
    for step in 0..=1000 {
        let u = step as f64 / 1000.0;
        let p = MotionEasing::Spring.eval_monotonic(u);
        assert!(p >= prev - 1e-12 && (0.0..=1.0).contains(&p));
        prev = p;
    }
    assert!(
        MotionEasing::Spring.eval_monotonic(0.305) < 0.85,
        "caption_type / membrane reveal must not saturate at 30.5% duration"
    );
    let cap_act = MotionAction::CaptionType {
        start_s: 0.0,
        duration_s: 1.0,
        easing: MotionEasing::Spring,
        beat_id: id("b1"),
    };
    assert!(eval_action_progress(&cap_act, 0.305) < 0.85);
    assert!(eval_action_progress(&cap_act, 0.781) > eval_action_progress(&cap_act, 0.5));

    // arcMm bulge never inverts sign across u in [0, 1]
    for step in 1..1000 {
        let u = step as f64 / 1000.0;
        assert!(eval_arc_bulge(MotionEasing::Spring, u, -15.0) <= 0.0);
        assert!(eval_arc_bulge(MotionEasing::Spring, u, 15.0) >= 0.0);
    }
    assert_eq!(eval_arc_bulge(MotionEasing::Spring, 0.0, 15.0), 0.0);
    assert_eq!(eval_arc_bulge(MotionEasing::Spring, 1.0, 15.0), 0.0);

    // MAJOR-03: NaN/Inf rejected in all motion parameters + FadeOut.scale_end loop discontinuity
    let mut nan_doc = doc.clone();
    nan_doc.motion = Some(Motion {
        version: 1,
        preset: MotionPreset::Tweet16x9,
        duration_s: 10.0,
        seamless_loop: false,
        backdrop: MotionBackdrop::Paper,
        citation: None,
        beats: vec![MotionBeat {
            id: id("b1"),
            title: "Beat".into(),
            caption: "Cap".into(),
            start_s: 0.0,
            end_s: 5.0,
            camera: Some([f64::NAN, 40.0, 1.0]),
            spotlight: Some(MotionSpotlight {
                node_ids: vec![id("c0")],
                dim_opacity: f64::INFINITY,
            }),
        }],
        tracks: vec![NodeTrack {
            node_id: id("c0"),
            actions: vec![MotionAction::PulseHighlight {
                start_s: 0.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseOut,
                strength: f64::NAN,
                stagger_s: None,
            }],
        }],
    });
    assert!(validate(&nan_doc).is_err());
    let nan_rep = validate_motion(&nan_doc);
    assert!(!nan_rep.valid);
    assert!(nan_rep.issues.iter().filter(|i| i.code == "NON_FINITE_VALUE").count() >= 3);

    // Seamless loop FadeOut.scale_end != 1.0 caught
    let mut loop_doc = doc.clone();
    loop_doc.motion = Some(Motion {
        version: 1,
        preset: MotionPreset::Tweet16x9,
        duration_s: 10.0,
        seamless_loop: true,
        backdrop: MotionBackdrop::Paper,
        citation: None,
        beats: Vec::new(),
        tracks: vec![NodeTrack {
            node_id: id("c0"),
            actions: vec![MotionAction::FadeOut {
                start_s: 1.0,
                duration_s: 1.0,
                easing: MotionEasing::EaseOut,
                to_opacity: Some(1.0),
                scale_end: Some(0.4),
                hold_end: Some(true),
                stagger_s: None,
            }],
        }],
    });
    let loop_rep = validate_motion(&loop_doc);
    assert!(!loop_rep.valid);
    assert!(loop_rep.issues.iter().any(|i| i.code == "LOOP_DISCONTINUITY"));
}

// =============================================================================================
// 5. schema.rs (C4 FATAL-06, C1-M03, R02 M-03)
// =============================================================================================

#[test]
fn schema_rejects_overflow_camera_quat_allows_zero_dot_size_and_aligns_presets() {
    // cameraQuat: [1e200, 0, 0, 0] rejected (square overflows f64::INFINITY)
    let mut doc_q = FigSmithDocV1::new_empty(id("doc_q"), "Quat", Preset::Nature1Col, 80.0);
    doc_q.nodes.insert(
        id("p1"),
        protein_node("p1", None, Some([1.0e200, 0.0, 0.0, 0.0])),
    );
    doc_q.layers[0].roots.push(id("p1"));
    assert_eq!(validate(&doc_q).unwrap_err().pointer, "/nodes/p1/cameraQuat");

    // Normal finite non-zero quaternion accepted
    if let Some(SceneNode::ParametricProtein(p)) = doc_q.nodes.get_mut(&id("p1")) {
        p.camera_quat = Some([0.5, 0.5, 0.5, 0.5]);
    }
    assert!(validate(&doc_q).is_ok());

    // DataPlotPoint.size == 0.0 accepted (C1-M03), negative / NaN rejected, series.id validated
    let mut doc_dp = FigSmithDocV1::new_empty(id("doc_dp"), "DotPlot", Preset::Nature1Col, 80.0);
    let dp = DataBoundPlotNode {
        id: id("dp1"),
        name: "DotPlot".into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: Vec::new(),
        origin_mm: [5.0, 5.0],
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
        width_mm: 60.0,
        height_mm: 40.0,
        plot_kind: DataPlotKind::DotPlot,
        title: None,
        x_label: None,
        y_label: None,
        x_range: None,
        y_range: None,
        font_size_pt: Some(7.5),
        show_legend: None,
        show_trend: None,
        show_individuals: None,
        series: vec![DataPlotSeries {
            id: "cd8_t".into(),
            label: "CD8+ T".into(),
            color: "#0072B2".into(),
            shape: None,
            points: vec![DataPlotPoint {
                x: 0.0,
                y: 0.0,
                size: Some(0.0),
                label: None,
                highlight: None,
                y_low: None,
                y_high: None,
            }],
        }],
        reference_lines: None,
        source_file: None,
        source_sha256: None,
    };
    doc_dp.nodes.insert(id("dp1"), SceneNode::DataPlot(dp));
    doc_dp.layers[0].roots.push(id("dp1"));
    assert!(validate(&doc_dp).is_ok());

    // Negative size rejected
    if let Some(SceneNode::DataPlot(p)) = doc_dp.nodes.get_mut(&id("dp1")) {
        p.series[0].points[0].size = Some(-0.01);
    }
    assert_eq!(
        validate(&doc_dp).unwrap_err().pointer,
        "/nodes/dp1/series/0/points/0/size"
    );

    // Invalid series.id ("CD8+ T") rejected (aligned with TS ID_RE)
    if let Some(SceneNode::DataPlot(p)) = doc_dp.nodes.get_mut(&id("dp1")) {
        p.series[0].points[0].size = Some(0.0);
        p.series[0].id = "CD8+ T".into();
    }
    assert_eq!(
        validate(&doc_dp).unwrap_err().pointer,
        "/nodes/dp1/series/0/id"
    );

    // Journal preset alignment (R02 M-03)
    assert_eq!(Preset::NihR01.spec().min_font_pt, 7.0);
    assert_eq!(Preset::Biorxiv.spec().label_case, LabelCase::Upper);
    assert_eq!(Preset::PlosPace.width_range_mm(), Some((66.8, 190.5)));
    assert_eq!(Preset::Pnas.spec().width_mm, 178.0);
    assert_eq!(Preset::Elife.spec().width_mm, 180.0);
}

// =============================================================================================
// 6. pack.rs (C3 FATAL-4, FATAL-5, MAJOR-3, MAJOR-4)
// =============================================================================================

fn tar_append(out: &mut Vec<u8>, name: &str, data: &[u8]) {
    let mut h = [0u8; 512];
    let nb = name.as_bytes();
    h[..nb.len()].copy_from_slice(nb);
    h[100..108].copy_from_slice(b"0000644\0");
    h[108..116].copy_from_slice(b"0000000\0");
    h[116..124].copy_from_slice(b"0000000\0");
    let sz = format!("{:011o}\0", data.len());
    h[124..136].copy_from_slice(sz.as_bytes());
    h[136..148].copy_from_slice(b"00000000000\0");
    h[148..156].fill(b' ');
    h[156] = b'0';
    h[257..263].copy_from_slice(b"ustar\0");
    h[263..265].copy_from_slice(b"00");
    let sum: u32 = h.iter().map(|b| *b as u32).sum();
    let cs = format!("{sum:06o}\0 ");
    h[148..156].copy_from_slice(cs.as_bytes());
    out.extend_from_slice(&h);
    out.extend_from_slice(data);
    out.resize(out.len().div_ceil(512) * 512, 0);
}

fn build_ir_test_pack() -> FsPack {
    let items: &[(&str, &str, &[&str])] = &[
        ("bioicons-a-dna", "A DNA", &["Cas9", "CRISPR"]),
        ("bioicons-ligand-1", "Antibody ligand 1", &["Cas9"]),
        ("fs-ed-cas9-rnp", "Cas9 RNP", &["CRISPR"]),
        ("fs-ed-mouse", "Mouse", &[]),
        ("fs-ed-antibody", "Antibody", &[]),
        ("fs-ed-nucleus", "Nucleus", &[]),
        ("fs-ed-mitochondrion", "Mitochondrion", &[]),
        ("fs-ed-beta-cell", "Perturb Beta Cell Reg", &[]),
        ("fs-ed-cell-cycle", "Cell Cycle Reg", &[]),
        ("fs-ed-alpha-helix", "Alpha Helix Bundle", &[]),
        ("fs-ed-mu-opioid", "Mu Opioid Receptor", &[]),
        ("healthicons-fingernail", "Fingernail", &[]),
    ];
    let mut tar = Vec::new();
    let mut recs = Vec::new();
    let mut svgs = Vec::new();
    for (i, (id_, title, syns)) in items.iter().enumerate() {
        let svg = format!(
            "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 128 128\"><rect width=\"{}\" height=\"10\"/></svg>",
            i + 5
        );
        let path = format!("svgs/{id_}.svg");
        recs.push(serde_json::json!({
            "id": id_,
            "title": title,
            "source": "test",
            "source_url": "https://example.org",
            "author": "t",
            "spdx": "CC0-1.0",
            "zero_attribution_eligible": true,
            "category": "bio",
            "tier": "HarmonizeFull",
            "viewbox_width": 128.0,
            "viewbox_height": 128.0,
            "sha256_raw": sha256_hex(b"raw"),
            "sha256_norm": sha256_hex(svg.as_bytes()),
            "modifications_history": [],
            "anchor_ports": [],
            "semantics": {
                "ontology_ids": [],
                "synonyms": syns,
                "hidden_search_aliases": []
            },
            "svg_path": path
        }));
        svgs.push((path, svg));
    }
    let manifest = serde_json::json!({
        "schema_version": "figsmith.fspack.v1",
        "pack_id": "pack-ir-test",
        "title": "IR Test Pack",
        "icon_count": recs.len(),
        "icons": recs
    });
    tar_append(
        &mut tar,
        "manifest.v1.json",
        manifest.to_string().as_bytes(),
    );
    for (path, svg) in svgs {
        tar_append(&mut tar, &path, svg.as_bytes());
    }
    tar.extend_from_slice(&[0u8; 1024]);
    let zst = ruzstd::encoding::compress_to_vec(&tar[..], ruzstd::encoding::CompressionLevel::Fastest);
    FsPack::load(&zst, None, DEFAULT_MAX_TAR_BYTES).unwrap()
}

#[test]
fn pack_search_fixes_morphology_greek_ranking_jaccard_and_scored_api() {
    // Normalization & morphology helpers
    assert_eq!(normalize_query("β-cell"), "beta cell");
    assert_eq!(normalize_query("α-helix"), "alpha helix");
    assert_eq!(normalize_query("γ-ray"), "gamma ray");
    assert_eq!(normalize_query("δ-cell"), "delta cell");
    assert_eq!(normalize_query("μ-opioid"), "micro opioid");
    assert_eq!(normalize_query("κ-chain"), "kappa chain");
    assert_eq!(normalize_query("λ-phage"), "lambda phage");
    assert_eq!(normalize_query("ω-3"), "omega 3");
    assert_eq!(singularize_token("mice"), "mouse");
    assert_eq!(singularize_token("cells"), "cell");
    assert_eq!(singularize_token("antibodies"), "antibody");
    assert_eq!(singularize_token("nuclei"), "nucleus");
    assert_eq!(singularize_token("mitochondria"), "mitochondrion");

    let pack = build_ir_test_pack();

    // FATAL-5: Stage 2 title-token match ("Cas9 RNP") strictly outranks Stage 3 poisoned synonym ("A DNA")
    let cas9_scored = pack.search_scored("cas9", false, 5);
    assert_eq!(cas9_scored[0].2.icon_id.as_str(), "fs-ed-cas9-rnp");
    assert_eq!(cas9_scored[0].0, 2, "Cas9 RNP must be Stage 2 title token match");
    assert!(
        cas9_scored[1..].iter().all(|(stage, _, _)| *stage >= 3),
        "poisoned synonym matches must rank at Stage >= 3"
    );

    // MAJOR-4: singularization & UTF-8 Greek queries
    assert_eq!(pack.search("mice", false, 5)[0].icon_id.as_str(), "fs-ed-mouse");
    assert_eq!(
        pack.search("antibodies", false, 5)[0].icon_id.as_str(),
        "fs-ed-antibody"
    );
    assert_eq!(
        pack.search("nuclei", false, 5)[0].icon_id.as_str(),
        "fs-ed-nucleus"
    );
    assert_eq!(
        pack.search("mitochondria", false, 5)[0].icon_id.as_str(),
        "fs-ed-mitochondrion"
    );
    assert_eq!(
        pack.search("β-cell", false, 5)[0].icon_id.as_str(),
        "fs-ed-beta-cell"
    );
    assert_eq!(
        pack.search("α-helix", false, 5)[0].icon_id.as_str(),
        "fs-ed-alpha-helix"
    );
    assert_eq!(
        pack.search("μ-opioid", false, 5)[0].icon_id.as_str(),
        "fs-ed-mu-opioid"
    );

    // FATAL-4: Stage 4 Jaccard floor >= 0.25 rejects "Fingernail" for "rna"
    let floor = STAGE4_MIN_JACCARD;
    assert!(floor >= 0.25);
    let rna = pack.search_scored("rna", false, 5);
    assert!(
        rna.iter().all(|(_, _, h)| h.icon_id.as_str() != "healthicons-fingernail"),
        "Fingernail must never match rna: {rna:?}"
    );

    // search() and search_scored() return identical ordering
    let plain_hits = pack.search("cas9", false, 5);
    let scored_hits: Vec<_> = cas9_scored.into_iter().map(|(_, _, h)| h).collect();
    assert_eq!(plain_hits, scored_hits);

    // Real corpus benchmark & regression check when packs exist on disk
    let pack_dir = std::path::Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../corpus/packs"));
    let health_path = pack_dir.join("pack-health-clinical-cc0.fspack");
    if let Ok(bytes) = std::fs::read(&health_path) {
        let hp = FsPack::load(&bytes, None, DEFAULT_MAX_TAR_BYTES).unwrap();
        let rna_h = hp.search("rna", false, 5);
        assert!(
            rna_h
                .iter()
                .all(|h| !h.title.eq_ignore_ascii_case("Fingernail")),
            "Fingernail must not match 'rna' in real health-clinical pack: {rna_h:?}"
        );
    }
    let hero_path = pack_dir.join("pack-core-hero.fspack");
    if let Ok(bytes) = std::fs::read(&hero_path) {
        let hero = FsPack::load(&bytes, None, DEFAULT_MAX_TAR_BYTES).unwrap();
        let t0 = Instant::now();
        for q in ["cas9", "mice", "β-cell", "α-helix", "rna", "treg", "macrophage", "96-well"] {
            let hits = hero.search_scored(q, false, 5);
            assert!(!hits.is_empty(), "expected hits for {q} in pack-core-hero");
        }
        let elapsed_ms = t0.elapsed().as_secs_f64() * 1000.0;
        assert!(
            elapsed_ms < 250.0,
            "8 queries on 57k-icon pack-core-hero took {elapsed_ms:.1} ms (expected < 250 ms)"
        );
        // Verify "cas9" top hit actually mentions cas9 in its title (Stage 1 or 2)
        let cas9_hero = hero.search_scored("cas9", false, 5);
        assert!(
            cas9_hero[0].0 <= 2
                && normalize_query(&cas9_hero[0].2.title).contains("cas9"),
            "top hit for 'cas9' in pack-core-hero must have cas9 in title: {:?}",
            cas9_hero[0]
        );
        // Verify "mice" top hit actually matches mouse
        let mice_hero = hero.search_scored("mice", false, 5);
        assert!(
            normalize_query(&mice_hero[0].2.title).contains("mouse")
                || normalize_query(&mice_hero[0].2.title).contains("mice"),
            "top hit for 'mice' in pack-core-hero must match mouse: {:?}",
            mice_hero[0]
        );
    }

    // Verify canonical JSON determinism for a full doc with motionHooks + DataPlot
    let mut d = FigSmithDocV1::new_empty(id("canon_check"), "Check", Preset::Nature1Col, 60.0);
    d.nodes.insert(id("r1"), rect_node("r1", 5.0, 5.0));
    d.layers[0].roots.push(id("r1"));
    let v = serde_json::to_value(&d).unwrap();
    let b1 = to_canonical_bytes(&v).unwrap();
    let b2 = to_canonical_bytes(&parse_strict(&b1).unwrap()).unwrap();
    assert_eq!(b1, b2);
}

#[test]
fn all_corpus_templates_validate_and_roundtrip_under_w2c_rules() {
    let tpl_dir = std::path::Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../corpus/templates"));
    if !tpl_dir.exists() {
        return;
    }
    let mut stack = vec![tpl_dir.to_path_buf()];
    let mut count = 0usize;
    while let Some(dir) = stack.pop() {
        let Ok(rd) = std::fs::read_dir(&dir) else {
            continue;
        };
        for entry in rd.flatten() {
            let p = entry.path();
            if p.is_dir() {
                stack.push(p);
            } else if p.extension().is_some_and(|e| e == "figsmith") {
                let bytes = std::fs::read(&p).unwrap();
                let doc = decode_plain(&bytes)
                    .unwrap_or_else(|e| panic!("template {} failed decode/validate: {e:?}", p.display()));
                let reencoded = encode_plain(&doc)
                    .unwrap_or_else(|e| panic!("template {} failed encode_plain: {e:?}", p.display()));
                let doc2 = decode_plain(&reencoded).unwrap();
                assert_eq!(doc, doc2, "round-trip mismatch on {}", p.display());
                count += 1;
            }
        }
    }
    assert!(count > 0, "expected corpus templates to be validated");
}
