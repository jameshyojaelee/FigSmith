//! Integration-style unit tests for figsmith-core (schema, IO, spatial, commands, pack,
//! BioSuite/privacy and every Reviewer #2 rule, positive and negative).

use std::collections::BTreeMap;

use crate::auditor::*;
use crate::biosuite::*;
use crate::commands::*;
use crate::error::FailureCode;
use crate::io::*;
use crate::pack::*;
use crate::schema::*;
use crate::sha256_hex;
use crate::spatial::*;

// ---------------------------------------------------------------------------------------------
// Fixture builders
// ---------------------------------------------------------------------------------------------

const EMPTY_FIXTURE: &str = r##"{
  "artboard": {
    "backgroundHex": "#FFFFFF",
    "bleedMm": 0,
    "heightMm": 135,
    "unit": "mm",
    "widthMm": 183
  },
  "attribution": {},
  "captionPanelRefs": null,
  "documentId": "fig1",
  "journalPreset": "nature-2col",
  "layers": [
    {
      "id": "main",
      "locked": false,
      "name": "Main",
      "roots": [],
      "visible": true
    }
  ],
  "nodes": {},
  "provenance": {},
  "schemaVersion": "figsmith-v1.0.0",
  "theme": {
    "paletteId": "editorial",
    "slots": [
      "#47A3B8",
      "#5B8CD6",
      "#E06A65",
      "#E89C52",
      "#5EB386",
      "#8B7ACC"
    ],
    "stroke": "#233044"
  },
  "title": "Figure 1"
}
"##;

fn paint(s: &str) -> Paint {
    Paint::new(s).unwrap()
}
fn hh(seed: &str) -> HashHex {
    HashHex::new(sha256_hex(seed.as_bytes())).unwrap()
}

fn doc_for(preset: Preset) -> FigSmithDocV1 {
    let s = preset.spec();
    let h = if preset.fixed_height() {
        s.max_height_mm
    } else {
        s.safe_height_mm.min(135.0)
    };
    FigSmithDocV1::new_empty(id("fig1"), "Figure 1", preset, h)
}

fn add(d: &mut FigSmithDocV1, n: SceneNode) {
    d.layers[0].roots.push(n.id().clone());
    d.nodes.insert(n.id().clone(), n);
}

fn text(i: &str, x: f64, y: f64, pt: f64, s: &str) -> SceneNode {
    SceneNode::Text(TextNode {
        id: id(i),
        name: i.into(),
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
        runs: vec![Run {
            text: s.into(),
            bold: false,
            italic: false,
            baseline: Baseline::Normal,
            ink: paint("#111111"),
        }],
        font_pt: pt,
        align: TextAlign::Left,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        font_family: None,
        box_width_mm: None,
        line_height: None,
        letter_spacing_em: None,
        path_id: None,
        path_offset: None,
        halo_hex: None,
        halo_pt: None,
        outlined: None,
        bio_typeset: None,
        species_mode: None,
        visual_role: None,
        editorial_shader: None,
    })
}

#[allow(clippy::too_many_arguments)]
fn shape(
    i: &str,
    x: f64,
    y: f64,
    w: f64,
    h: f64,
    fill: Option<&str>,
    stroke: Option<&str>,
    spt: f64,
) -> SceneNode {
    SceneNode::Shape(ShapeNode {
        id: id(i),
        name: i.into(),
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
        kind: ShapeKind::Rect,
        width_mm: w,
        height_mm: h,
        radius_mm: 0.0,
        fill: fill.map(paint),
        stroke: stroke.map(paint),
        stroke_pt: spt,
        stroke_dash: None,
        corner_radius_mm: None,
        dash: None,
        sides: None,
        inner_radius_ratio: None,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        fill_gradient: None,
        fill_pattern: None,
        extra_strokes: None,
        visual_role: None,
        editorial_shader: None,
    })
}

fn credit(i: &str, lic: License) -> Credit {
    let notice = match lic {
        License::CcBy4 => {
            "Licensed CC BY 4.0 https://creativecommons.org/licenses/by/4.0/".to_owned()
        }
        License::CcBy3 => {
            "Licensed CC BY 3.0 https://creativecommons.org/licenses/by/3.0/".to_owned()
        }
        _ => "Public domain".to_owned(),
    };
    Credit {
        id: id(i),
        title: format!("Icon {i}"),
        source: "Bioicons".into(),
        source_url: format!("https://bioicons.com/{i}"),
        author: "A. Author".into(),
        spdx: lic,
        zero_attribution_eligible: lic.zero_attribution(),
        normalization_tier: NormalizationTier::HarmonizeFull,
        sha256_raw: hh(&format!("{i}-raw")),
        sha256_norm: hh(&format!("{i}-norm")),
        sha256_verbatim: hh(&format!("{i}-verb")),
        modifications_history: vec!["harmonized palette".into()],
        tags: vec!["cell".into(), "receptor".into()],
        view_box: [128.0, 128.0],
        ports: vec![CreditPort {
            name: id("membrane_mid"),
            x: 64.0,
            y: 64.0,
        }],
        notice,
    }
}

fn icon(i: &str, credit_id: &str, x: f64, y: f64, w: f64) -> SceneNode {
    SceneNode::Icon(IconNode {
        id: id(i),
        name: i.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![id(credit_id)],
        origin_mm: [x, y],
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        icon_id: id(credit_id),
        width_mm: w,
        style: IconStyle::Studio,
        overrides: BTreeMap::new(),
        tint_hex: None,
        tint_amount: None,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        visual_role: None,
        editorial_shader: None,
    })
}

fn add_icon(d: &mut FigSmithDocV1, i: &str, cid: &str, lic: License, x: f64, y: f64) {
    d.attribution.insert(id(cid), credit(cid, lic));
    add(d, icon(i, cid, x, y, 10.0));
}

#[allow(clippy::too_many_arguments)]
fn panel_node(i: &str, x: f64, y: f64, w: f64, h: f64) -> SceneNode {
    SceneNode::LinkedPanel(LinkedPanelNode {
        id: id(i),
        name: i.into(),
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
        source_id: id(i),
        width_mm: w,
        height_mm: h,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        crop_rect: None,
        clip_shape: None,
        clip_radius_mm: None,
        zoom_source: None,
        visual_role: None,
        editorial_shader: None,
    })
}

fn png_source(
    i: &str,
    px: [u32; 2],
    um: Option<f64>,
    modality: Modality,
    w: f64,
    h: f64,
) -> Source {
    Source {
        selector: Selector {
            app: App::Pixelogy,
            file: format!("data/{i}.pixelogy.json"),
            kind: SelectorKind::Panel,
            key: id(i),
            artifact_id: None,
        },
        render: RenderSpec {
            preset: Preset::Nature2Col,
            width_mm: w,
            height_mm: h,
            dpi: 300,
            format: RenderFormat::Png,
        },
        history: vec![Evidence {
            source_sha256: hh(&format!("{i}-src")),
            raw_input_sha256s: vec![],
            repro_script_sha256: None,
            app_version: "1.0.0".into(),
            modality,
            audit: Some(vec![]),
            media: Media {
                mime: Mime::Png,
                sha256: hh(&format!("{i}-media")),
                bytes: 1000,
                native_px: Some(px),
                um_per_px: um,
                embedded_bar_verified: false,
            },
        }],
    }
}

fn svg_source(i: &str, modality: Modality, w: f64, h: f64) -> Source {
    Source {
        selector: Selector {
            app: App::Sigcurve,
            file: format!("stats/{i}.sigcurve.json"),
            kind: SelectorKind::Plot,
            key: id(i),
            artifact_id: None,
        },
        render: RenderSpec {
            preset: Preset::Nature2Col,
            width_mm: w,
            height_mm: h,
            dpi: 300,
            format: RenderFormat::Svg,
        },
        history: vec![Evidence {
            source_sha256: hh(&format!("{i}-src")),
            raw_input_sha256s: vec![],
            repro_script_sha256: None,
            app_version: "2.1.0".into(),
            modality,
            audit: Some(vec![]),
            media: Media {
                mime: Mime::Svg,
                sha256: hh(&format!("{i}-media")),
                bytes: 900,
                native_px: None,
                um_per_px: None,
                embedded_bar_verified: false,
            },
        }],
    }
}

fn add_png_panel(
    d: &mut FigSmithDocV1,
    i: &str,
    at: [f64; 2],
    size: [f64; 2],
    px: [u32; 2],
    um: Option<f64>,
    m: Modality,
) {
    add(d, panel_node(i, at[0], at[1], size[0], size[1]));
    d.provenance
        .insert(id(i), png_source(i, px, um, m, size[0], size[1]));
}

fn scale_bar(i: &str, panel: &str, um: f64) -> SceneNode {
    SceneNode::ScaleBar(ScaleBarNode {
        id: id(i),
        name: i.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        panel_id: id(panel),
        length_um: um,
        unit: ScaleUnit::Um,
        corner: Corner::Br,
        inset_mm: [1.0, 1.0],
        ink: paint("#FFFFFF"),
        stroke_pt: 1.0,
        font_pt: 7.0,
        blend_mode: None,
        visual_role: None,
        editorial_shader: None,
    })
}

fn group(i: &str, x: f64, y: f64, children: &[&str], panel: Option<Panel>) -> SceneNode {
    SceneNode::Group(GroupNode {
        id: id(i),
        name: i.into(),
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
        children: children.iter().map(|c| id(c)).collect(),
        panel,
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        clip_child_id: None,
        symbol_ref: None,
        repeat: None,
        boolean_op: None,
        visual_role: None,
        editorial_shader: None,
    })
}

fn lettered(i: &str, x: f64, y: f64, w: f64, h: f64, letter: &str, pt: f64) -> SceneNode {
    group(
        i,
        x,
        y,
        &[],
        Some(Panel {
            frame: BoxMm {
                x: 0.0,
                y: 0.0,
                w,
                h,
            },
            letter: letter.into(),
            label_pt: pt,
            offset_mm: [1.5, 4.0],
        }),
    )
}

fn connector(i: &str, from: (&str, &str), to: (&str, &str), route: Route) -> SceneNode {
    SceneNode::Connector(ConnectorNode {
        id: id(i),
        name: i.into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        from: Endpoint {
            node_id: id(from.0),
            port: id(from.1),
        },
        to: Endpoint {
            node_id: id(to.0),
            port: id(to.1),
        },
        kind: ConnectorKind::Activation,
        route,
        stroke: paint("stroke"),
        stroke_pt: 1.0,
        bend_mm: None,
        badge: None,
        blend_mode: None,
        visual_role: None,
        editorial_shader: None,
    })
}

fn set_text(d: &mut FigSmithDocV1, i: &str, f: impl FnOnce(&mut TextNode)) {
    if let Some(SceneNode::Text(t)) = d.nodes.get_mut(i) {
        f(t)
    }
}

/// A document containing all eleven node types.
fn all_types_doc() -> FigSmithDocV1 {
    let mut d = doc_for(Preset::Nature2Col);
    add_icon(&mut d, "ic1", "bioicon-receptor", License::CcBy4, 5.0, 40.0);
    add(
        &mut d,
        SceneNode::Membrane(ParametricMembraneNode {
            id: id("mem1"),
            name: "mem1".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [5.0, 30.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            spine: Spine {
                start: [0.0, 0.0],
                segments: vec![Segment {
                    c1: [10.0, -2.0],
                    c2: [20.0, 2.0],
                    end: [30.0, 0.0],
                }],
                closed: false,
            },
            thickness_mm: 3.4,
            head_radius_mm: 0.85,
            spacing_mm: 1.7,
            head: paint("slot1"),
            tail: paint("slot2"),
            docks: vec![Dock {
                icon_id: id("ic1"),
                t: 0.5,
                gap_mm: 2.0,
                side: Side::Left,
            }],
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    add(
        &mut d,
        SceneNode::Dna(ParametricDnaNode {
            id: id("dna1"),
            name: "dna1".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [50.0, 10.0],
            rotation_deg: 15.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            spine: Spine {
                start: [0.0, 0.0],
                segments: vec![Segment {
                    c1: [10.0, 0.0],
                    c2: [20.0, 0.0],
                    end: [30.0, 0.0],
                }],
                closed: false,
            },
            pitch_mm: 3.4,
            amplitude_mm: 1.0,
            phase_deg: 130.0,
            bp_per_turn: 10.5,
            rungs: true,
            strands: [paint("slot1"), paint("slot3")],
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    add(
        &mut d,
        SceneNode::Microplate(MicroplateNode {
            id: id("plate1"),
            name: "plate1".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [90.0, 10.0],
            rotation_deg: 0.0,
            scale: 1.0,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            flip_x: false,
            flip_y: false,
            shadow: false,
            format: 6,
            width_mm: 40.0,
            wells: (0..6)
                .map(|k| Well {
                    value: Some(k as f64 * 0.5),
                    status: WellStatus::Ok,
                    fill: None,
                })
                .collect(),
            source_id: None,
            color_encoding: None,
            color_ramp: None,
            show_colorbar: None,
            units: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    add(
        &mut d,
        SceneNode::Labware(LabwareNode {
            id: id("tube1"),
            name: "tube1".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [40.0, 40.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            kind: LabwareKind::Tube,
            width_mm: 6.0,
            height_mm: 20.0,
            fraction: 0.4,
            liquid: paint("slot4"),
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    add(
        &mut d,
        connector("c1", ("ic1", "east"), ("tube1", "west"), Route::Orthogonal),
    );
    add(&mut d, text("t1", 5.0, 70.0, 7.0, "Hepatocyte"));
    add(
        &mut d,
        shape(
            "s1",
            60.0,
            60.0,
            20.0,
            10.0,
            Some("slot5"),
            Some("stroke"),
            1.0,
        ),
    );
    add_png_panel(
        &mut d,
        "p1",
        [100.0, 60.0],
        [40.0, 30.0],
        [1600, 1200],
        Some(0.25),
        Modality::Fluorescence,
    );
    add(&mut d, scale_bar("bar1", "p1", 50.0));
    let t2 = text("t2", 2.0, 6.0, 7.0, "Inset");
    d.nodes.insert(id("t2"), t2);
    add(
        &mut d,
        group(
            "g1",
            5.0,
            90.0,
            &["t2"],
            Some(Panel {
                frame: BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: 60.0,
                    h: 30.0,
                },
                letter: "a".into(),
                label_pt: 8.0,
                offset_mm: [1.5, 4.0],
            }),
        ),
    );
    d
}

// Providers ----------------------------------------------------------------------------------

struct Shaped;
impl TextMetrics for Shaped {
    fn text_box(&self, n: &TextNode) -> BoxMm {
        HeuristicTextMetrics::default().text_box(n)
    }
    fn is_shaped(&self) -> bool {
        true
    }
}

/// Covers ASCII only.
struct AsciiGlyphs;
impl GlyphCoverage for AsciiGlyphs {
    fn missing_glyphs(&self, t: &str, _: bool, _: bool) -> Vec<char> {
        t.chars().filter(|c| !c.is_ascii()).collect()
    }
}

struct Art(LinkedArt);
impl LinkedArtInspector for Art {
    fn inspect(&self, _: &HashHex) -> Option<LinkedArt> {
        Some(self.0.clone())
    }
}

#[derive(Default)]
struct Resolver {
    sources: BTreeMap<String, SourceObservation>,
    media: BTreeMap<String, MediaObservation>,
}
impl SourceResolver for Resolver {
    fn source(&self, s: &Selector) -> SourceObservation {
        self.sources
            .get(&s.file)
            .cloned()
            .unwrap_or(SourceObservation::Missing)
    }
    fn media(&self, h: &HashHex) -> MediaObservation {
        self.media
            .get(h.as_str())
            .copied()
            .unwrap_or(MediaObservation::Missing)
    }
}
fn resolver_for(d: &FigSmithDocV1) -> Resolver {
    let mut r = Resolver::default();
    for s in d.provenance.values() {
        let ev = s.current().unwrap();
        r.sources.insert(
            s.selector.file.clone(),
            SourceObservation::Present {
                sha256: ev.source_sha256.clone(),
                raw_inputs: ev.raw_input_sha256s.clone(),
            },
        );
        r.media.insert(
            ev.media.sha256.as_str().to_owned(),
            MediaObservation::Verified,
        );
    }
    r
}

struct Scanner(Vec<ScanFinding>);
impl DuplicationScanner for Scanner {
    fn scan(&self, _: &[(Id, HashHex)]) -> Vec<ScanFinding> {
        self.0.clone()
    }
}

fn full<'a>(res: &'a Resolver, sc: &'a Scanner) -> AuditInputs<'a> {
    AuditInputs {
        rev: 0,
        text_metrics: Some(&Shaped),
        glyphs: Some(&AsciiGlyphs),
        linked_art: None,
        sources: Some(res),
        scanner: Some(sc),
        encoded: None,
        portable_snapshot: false,
    }
}

fn run(d: &FigSmithDocV1) -> Report {
    run_target(d, Target::svg())
}
fn run_target(d: &FigSmithDocV1, t: Target) -> Report {
    let res = resolver_for(d);
    let sc = Scanner(vec![]);
    audit(d, t, &full(&res, &sc)).expect("audit")
}

/// Clean Nature figure that passes every applicable rule.
fn clean_doc() -> FigSmithDocV1 {
    let mut d = doc_for(Preset::Nature2Col);
    add(&mut d, text("label", 10.0, 20.0, 7.0, "Hepatocyte"));
    add(
        &mut d,
        shape(
            "box",
            10.0,
            40.0,
            30.0,
            20.0,
            Some("#0072B2"),
            Some("#111827"),
            1.0,
        ),
    );
    d
}

fn has(r: &Report, rule: Rule, code: &str) -> bool {
    r.codes(rule).contains(&code)
}

// ---------------------------------------------------------------------------------------------
// Schema + canonical IO
// ---------------------------------------------------------------------------------------------

#[test]
fn empty_scene_fixture_is_byte_exact_both_ways() {
    let d = FigSmithDocV1::new_empty(id("fig1"), "Figure 1", Preset::Nature2Col, 135.0);
    let bytes = encode_plain(&d).unwrap();
    assert_eq!(String::from_utf8(bytes).unwrap(), EMPTY_FIXTURE);
    let back = decode_plain(EMPTY_FIXTURE.as_bytes()).unwrap();
    assert_eq!(back, d);
}

#[test]
fn single_label_edit_changes_at_most_three_git_lines() {
    let mut d = all_types_doc();
    let before = String::from_utf8(encode_plain(&d).unwrap()).unwrap();
    set_text(&mut d, "t1", |t| {
        t.runs[0].text = "Hepatocyte (LNP-treated)".into()
    });
    let after = String::from_utf8(encode_plain(&d).unwrap()).unwrap();
    let (a, b): (Vec<&str>, Vec<&str>) = (before.lines().collect(), after.lines().collect());
    assert_eq!(a.len(), b.len());
    let changed: Vec<usize> = (0..a.len()).filter(|i| a[*i] != b[*i]).collect();
    assert!(changed.len() <= 3, "changed lines: {changed:?}");
    assert_eq!(changed.len(), 1);
    assert!(b[changed[0]].contains("\"text\": \"Hepatocyte (LNP-treated)\""));
}

#[test]
fn all_eleven_node_types_round_trip_with_identical_bounds() {
    let d = all_types_doc();
    let tags: std::collections::BTreeSet<&str> = d.nodes.values().map(|n| n.type_name()).collect();
    assert_eq!(tags.len(), 11, "{tags:?}");
    let bytes = encode_plain(&d).unwrap();
    let back = decode_plain(&bytes).unwrap();
    assert_eq!(back, d);
    assert_eq!(
        encode_plain(&back).unwrap(),
        bytes,
        "re-encode is byte identical"
    );
    let m = HeuristicTextMetrics::default();
    let g1 = SceneGeometry::build(&d, &SceneTree::build(&d).unwrap(), &m);
    let g2 = SceneGeometry::build(&back, &SceneTree::build(&back).unwrap(), &m);
    assert_eq!(g1.bounds, g2.bounds);
    assert_eq!(
        g1.bounds.len(),
        12,
        "every node (incl. nested text) has bounds"
    );
}

#[test]
fn decoder_rejects_unknown_fields_tags_duplicates_and_missing_nullables() {
    let good = String::from_utf8(encode_plain(&all_types_doc()).unwrap()).unwrap();
    // Unknown top-level field.
    let bad = good.replacen(
        "\"attribution\": {",
        "\"extra\": 1,\n  \"attribution\": {",
        1,
    );
    assert_eq!(
        decode_plain(bad.as_bytes()).unwrap_err().code,
        FailureCode::InvalidInput
    );
    // Unknown field inside an internally tagged node.
    let bad = good.replacen(
        "\"fontPt\": 7,",
        "\"fontPt\": 7,\n      \"fontFamily\": \"Comic\",",
        1,
    );
    assert!(decode_plain(bad.as_bytes()).is_err());
    // Unknown node tag.
    let bad = good.replacen("\"type\": \"labware\"", "\"type\": \"pdb\"", 1);
    assert!(decode_plain(bad.as_bytes()).is_err());
    // Duplicate key.
    let bad = good.replacen(
        "\"title\": \"Figure 1\"",
        "\"title\": \"Figure 1\",\n  \"title\": \"X\"",
        1,
    );
    assert!(decode_plain(bad.as_bytes()).is_err());
    // Missing required-nullable key.
    let bad = EMPTY_FIXTURE.replacen("  \"captionPanelRefs\": null,\n", "", 1);
    assert!(decode_plain(bad.as_bytes()).is_err());
    // Invalid null on a non-nullable field.
    let bad = EMPTY_FIXTURE.replacen("\"title\": \"Figure 1\"", "\"title\": null", 1);
    assert!(decode_plain(bad.as_bytes()).is_err());
    // Version handling.
    let bad = EMPTY_FIXTURE.replacen("figsmith-v1.0.0", "figsmith-v2.0.0", 1);
    assert_eq!(
        decode_plain(bad.as_bytes()).unwrap_err().code,
        FailureCode::UnsupportedVersion
    );
    // FIG-010 LICENSE positive case: an excluded SPDX never passes admission.
    let bad = good.replacen("\"spdx\": \"CC-BY-4.0\"", "\"spdx\": \"GPL-3.0\"", 1);
    assert_ne!(bad, good);
    assert!(decode_plain(bad.as_bytes()).is_err());
    // BOM and non-`{` first byte.
    assert!(decode_plain(format!("\u{feff}{EMPTY_FIXTURE}").as_bytes()).is_err());
}

#[test]
fn decoder_rejects_invalid_scalars_precision_and_literals() {
    let good = EMPTY_FIXTURE;
    for (from, to) in [
        ("\"widthMm\": 183", "\"widthMm\": 183.0005"), // > 3 dp on mm
        ("\"#47A3B8\"", "\"#47a3b8\""),                // lowercase hex
        (
            "\"backgroundHex\": \"#FFFFFF\"",
            "\"backgroundHex\": \"#FFFFFE\"",
        ),
        ("\"id\": \"main\"", "\"id\": \"-main\""), // invalid id
        ("\"bleedMm\": 0", "\"bleedMm\": -1"),
    ] {
        let bad = good.replacen(from, to, 1);
        assert!(decode_plain(bad.as_bytes()).is_err(), "{to}");
    }
    let mut d = all_types_doc();
    if let Some(SceneNode::Dna(n)) = d.nodes.get_mut("dna1") {
        n.phase_deg = 120.0;
    }
    assert!(validate(&d).is_err());
    let mut d = all_types_doc();
    if let Some(SceneNode::Membrane(m)) = d.nodes.get_mut("mem1") {
        m.head_radius_mm = 1.0; // diameter 2.0 > spacing 1.7
    }
    assert!(validate(&d).is_err());
}

#[test]
fn validation_rejects_cycles_dangling_and_duplicate_placement() {
    let mut d = doc_for(Preset::Nature2Col);
    add(&mut d, group("ga", 0.0, 0.0, &["gb"], None));
    d.nodes
        .insert(id("gb"), group("gb", 0.0, 0.0, &["ga"], None));
    assert!(validate(&d).is_err(), "cycle");
    let mut d = doc_for(Preset::Nature2Col);
    add(&mut d, group("ga", 0.0, 0.0, &["ghost"], None));
    assert!(validate(&d).is_err(), "dangling");
    let mut d = doc_for(Preset::Nature2Col);
    add(&mut d, text("t", 1.0, 1.0, 7.0, "x"));
    d.layers[0].roots.push(id("t"));
    assert!(validate(&d).is_err(), "duplicate placement");
    let mut d = doc_for(Preset::Nature2Col);
    d.nodes
        .insert(id("orphan"), text("orphan", 1.0, 1.0, 7.0, "x"));
    assert!(validate(&d).is_err(), "orphan");
    let mut d = all_types_doc();
    d.attribution
        .insert(id("unused"), credit("unused", License::Cc0));
    assert!(
        validate(&d).is_err(),
        "ledger holds referenced records only"
    );
}

#[test]
fn journal_registry_matches_spec_table() {
    let reg = journal_registry();
    assert_eq!(reg.len(), 18);
    let ids: Vec<&str> = reg.iter().map(|s| s.id.as_str()).collect();
    let mut sorted = ids.clone();
    sorted.sort();
    assert_eq!(ids, sorted, "byte order");
    let c16 = Preset::Card16x10.spec();
    assert_eq!((c16.width_mm, c16.max_height_mm, c16.min_dpi), (180.0, 112.5, 150));
    let c45 = Preset::Card4x5.spec();
    assert_eq!((c45.width_mm, c45.max_height_mm, c45.min_dpi), (120.0, 150.0, 150));
    let cga = Preset::CellGraphicalAbstract.spec();
    assert_eq!((cga.width_mm, cga.target_px), (101.6, Some([1200, 1200])));
    let e = Preset::ElsevierGraphicalAbstract.spec();
    assert_eq!(
        (
            (1328.0 / 300.0 * 25.4 * 1000.0f64).round() / 1000.0,
            e.width_mm
        ),
        (112.437, 112.437)
    );
    let plos = Preset::PlosPace.spec();
    assert_eq!(
        (plos.min_dpi, plos.target_dpi, plos.max_dpi, plos.max_bytes),
        (300, 600, Some(600), Some(10_000_000))
    );
    assert_eq!(Preset::Science1Col.spec().width_mm, 57.0);
    assert_eq!(Preset::Nature1Col.spec().label_case, LabelCase::Lower);
    assert_eq!(PaletteId::OkabeIto.theme().slots[0].as_str(), "#0072B2");
}

// ---------------------------------------------------------------------------------------------
// Portable bundle
// ---------------------------------------------------------------------------------------------

fn tiny_png(w: u32, h: u32) -> Vec<u8> {
    let mut v = vec![0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A, 0, 0, 0, 13];
    v.extend_from_slice(b"IHDR");
    v.extend_from_slice(&w.to_be_bytes());
    v.extend_from_slice(&h.to_be_bytes());
    v.extend_from_slice(&[8, 2, 0, 0, 0, 0, 0, 0, 0]);
    v
}

fn bundle() -> PortableBundle {
    let mut d = doc_for(Preset::Nature2Col);
    let svg_norm = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><circle cx="64" cy="64" r="40" fill="#47A3B8"/></svg>"##.to_vec();
    let svg_verb = br##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><circle cx="64" cy="64" r="40" fill="#123456"/></svg>"##.to_vec();
    let mut c = credit("cell", License::CcBy4);
    c.sha256_norm = HashHex::new(sha256_hex(&svg_norm)).unwrap();
    c.sha256_verbatim = HashHex::new(sha256_hex(&svg_verb)).unwrap();
    d.attribution.insert(id("cell"), c.clone());
    add(&mut d, icon("i1", "cell", 10.0, 10.0, 12.0));
    let png = tiny_png(800, 600);
    let mut src = png_source("p1", [800, 600], None, Modality::Blot, 40.0, 30.0);
    src.history[0].media.sha256 = HashHex::new(sha256_hex(&png)).unwrap();
    src.history[0].media.bytes = png.len() as u64;
    add(&mut d, panel_node("p1", 50.0, 10.0, 40.0, 30.0));
    d.provenance.insert(id("p1"), src.clone());
    let mut icons = BTreeMap::new();
    icons.insert(c.sha256_norm.clone(), svg_norm);
    icons.insert(c.sha256_verbatim.clone(), svg_verb);
    let mut assets = BTreeMap::new();
    assets.insert(src.history[0].media.sha256.clone(), png);
    PortableBundle {
        document: d,
        icons,
        assets,
        thumbnail_png: tiny_png(512, 384),
        preview_pdf: b"%PDF-1.7\n%%EOF\n".to_vec(),
    }
}

#[test]
fn figsmithz_round_trip_is_deterministic_stored_and_1980_dated() {
    let b = bundle();
    let z1 = write_portable(&b).unwrap();
    let z2 = write_portable(&b).unwrap();
    assert_eq!(z1, z2, "deterministic bytes");
    assert!(z1.starts_with(b"PK\x03\x04"));
    // First local header: method 0 (stored), DOS time 0x0000, date 0x0021, no extra field.
    let u16_at = |o: usize| u16::from_le_bytes([z1[o], z1[o + 1]]);
    assert_eq!(u16_at(8), 0, "stored");
    assert_eq!(u16_at(10), 0x0000, "time");
    assert_eq!(u16_at(12), 0x0021, "1980-01-01");
    assert_eq!(u16_at(28), 0, "no extra field");
    let members = read_zip_strict(&z1).unwrap();
    let names: Vec<&str> = members.iter().map(|m| m.name.as_str()).collect();
    let mut sorted = names.clone();
    sorted.sort();
    assert_eq!(names, sorted, "lexically sorted");
    assert!(members.iter().all(|m| m.method == 0));
    assert_eq!(names.len(), 6);
    let back = read_portable(&z1).unwrap();
    assert_eq!(back, b);
    match load_any(&z1).unwrap() {
        Loaded::Portable(p) => assert_eq!(p.document, b.document),
        _ => panic!("sniff"),
    }
    assert!(matches!(
        load_any(EMPTY_FIXTURE.as_bytes()).unwrap(),
        Loaded::Plain(_)
    ));
    assert!(load_any(b"GIF89a").is_err());
}

#[test]
fn figsmithz_rejects_tamper_traversal_unexpected_and_incomplete() {
    let b = bundle();
    let z = write_portable(&b).unwrap();
    // Flip one byte inside the stored PNG asset payload -> CRC mismatch.
    let pos = z.windows(4).position(|w| w == b"IHDR").unwrap();
    let mut t = z.clone();
    t[pos + 6] ^= 0xFF;
    assert!(read_portable(&t).is_err());
    // Incomplete bundle creation is rejected.
    let mut missing = b.clone();
    missing.assets.clear();
    assert!(write_portable(&missing).is_err());
    let mut bad_hash = b.clone();
    let k = bad_hash.icons.keys().next().unwrap().clone();
    bad_hash
        .icons
        .insert(k, b"<svg xmlns=\"http://www.w3.org/2000/svg\"/>".to_vec());
    assert_eq!(
        write_portable(&bad_hash).unwrap_err().code,
        FailureCode::HashMismatch
    );
    // Archives with traversal or unexpected entries are rejected before extraction.
    for name in [
        "../evil",
        "notes.txt",
        "icons/../../x.svg",
        "SCENE.FIGSMITH",
    ] {
        let mut zw = zip::ZipWriter::new(std::io::Cursor::new(Vec::new()));
        let opts = zip::write::SimpleFileOptions::default()
            .compression_method(zip::CompressionMethod::Stored)
            .last_modified_time(zip::DateTime::DEFAULT);
        zw.start_file(name, opts).unwrap();
        std::io::Write::write_all(&mut zw, b"x").unwrap();
        let bytes = zw.finish().unwrap().into_inner();
        assert!(read_zip_strict(&bytes).is_err(), "{name}");
    }
}

// ---------------------------------------------------------------------------------------------
// Spatial
// ---------------------------------------------------------------------------------------------

fn spatial_doc() -> FigSmithDocV1 {
    let mut d = doc_for(Preset::Nature2Col);
    add(
        &mut d,
        shape("back", 10.0, 10.0, 40.0, 40.0, Some("#E2E8F0"), None, 0.0),
    );
    add(
        &mut d,
        shape("front", 20.0, 20.0, 10.0, 10.0, Some("#0072B2"), None, 0.0),
    );
    add(
        &mut d,
        shape("far", 120.0, 100.0, 10.0, 10.0, Some("#009E73"), None, 0.0),
    );
    let mut hidden = shape("hidden", 22.0, 22.0, 4.0, 4.0, Some("#000000"), None, 0.0);
    hidden.set_visible(false);
    add(&mut d, hidden);
    d
}

#[test]
fn rstar_hit_test_returns_frontmost_first_and_skips_hidden() {
    let d = spatial_doc();
    let idx = SpatialIndex::build(
        &d,
        &SceneTree::build(&d).unwrap(),
        &HeuristicTextMetrics::default(),
    );
    assert_eq!(idx.hit([25.0, 25.0], 0.0), vec![id("front"), id("back")]);
    assert_eq!(idx.hit([12.0, 12.0], 0.0), vec![id("back")]);
    assert!(idx.hit([60.0, 60.0], 0.0).is_empty());
    assert_eq!(idx.hit([51.0, 30.0], 1.5), vec![id("back")], "tolerance");
}

#[test]
fn rstar_viewport_culling_preserves_paint_order() {
    let d = spatial_doc();
    let idx = SpatialIndex::build(
        &d,
        &SceneTree::build(&d).unwrap(),
        &HeuristicTextMetrics::default(),
    );
    assert_eq!(
        idx.cull(&BoxMm {
            x: 0.0,
            y: 0.0,
            w: 60.0,
            h: 60.0
        }),
        vec![id("back"), id("front")]
    );
    assert_eq!(
        idx.cull(&BoxMm {
            x: 100.0,
            y: 90.0,
            w: 50.0,
            h: 50.0
        }),
        vec![id("far")]
    );
    assert_eq!(
        idx.cull(&BoxMm {
            x: 0.0,
            y: 0.0,
            w: 183.0,
            h: 135.0
        })
        .len(),
        3
    );
}

#[test]
fn world_transforms_compose_group_rotation_and_scale() {
    let mut d = doc_for(Preset::Nature2Col);
    d.nodes.insert(
        id("s"),
        shape("s", 0.0, 0.0, 10.0, 4.0, Some("#0072B2"), None, 0.0),
    );
    let mut g = group("g", 50.0, 50.0, &["s"], None);
    if let SceneNode::Group(gg) = &mut g {
        gg.rotation_deg = 90.0;
        gg.scale = 2.0;
    }
    add(&mut d, g);
    let geo = SceneGeometry::build(
        &d,
        &SceneTree::build(&d).unwrap(),
        &HeuristicTextMetrics::default(),
    );
    let b = geo.bounds[&id("s")];
    // 10x4 box scaled 2x and rotated 90° clockwise about (50,50) -> x in [42,50], y in [50,70].
    assert!(
        (b.x - 42.0).abs() < 1e-9
            && (b.y - 50.0).abs() < 1e-9
            && (b.w - 8.0).abs() < 1e-9
            && (b.h - 20.0).abs() < 1e-9,
        "{b:?}"
    );
    let inv = geo.world[&id("s")].inverse().unwrap();
    let p = inv.apply(geo.world[&id("s")].apply([3.0, 1.0]));
    assert!((p[0] - 3.0).abs() < 1e-9 && (p[1] - 1.0).abs() < 1e-9);
}

#[test]
fn magnetic_port_snapping_and_laser_guides() {
    let d = all_types_doc();
    let tree = SceneTree::build(&d).unwrap();
    let idx = SpatialIndex::build(&d, &tree, &HeuristicTextMetrics::default());
    // Icon ic1 at (5,40) width 10: manifest port membrane_mid at (64,64)/128 -> (10,45).
    let hit = idx.snap_port(&d, [10.3, 45.2], 1.0, &[]).unwrap();
    assert_eq!(
        (hit.node_id.as_str(), hit.port.as_str()),
        ("ic1", "membrane_mid")
    );
    assert!(idx.snap_port(&d, [10.3, 45.2], 0.1, &[]).is_none());
    let snap = idx.guides(
        &d,
        &BoxMm {
            x: 60.4,
            y: 75.0,
            w: 3.0,
            h: 3.0,
        },
        &[],
        0.5,
    );
    // Left edge 60.4 snaps to shape s1's left edge at 60 (g1's right edge 65 is 1.6 mm away).
    assert!((snap.dx + 0.4).abs() < 1e-9, "{snap:?}");
    assert_eq!(
        snap.guides
            .iter()
            .find(|g| g.axis == GuideAxis::X)
            .unwrap()
            .partner,
        Some(id("s1"))
    );
    assert!(snap
        .guides
        .iter()
        .any(|g| g.axis == GuideAxis::X && (g.at - 60.0).abs() < 1e-9));
    // Connector route is resolved in world mm.
    let geo = &idx.geometry;
    assert_eq!(geo.routes[&id("c1")].len(), 4, "orthogonal dogleg");
}

// ---------------------------------------------------------------------------------------------
// Commands
// ---------------------------------------------------------------------------------------------

#[test]
fn undo_redo_is_deterministic_and_revision_exact() {
    let start = all_types_doc();
    let mut s = Session::open(start.clone()).unwrap();
    let b0 = encode_plain(s.document()).unwrap();
    assert_eq!(s.rev(), 0);
    s.move_nodes(0, &[id("s1")], [1.25, -2.0]).unwrap();
    let mut t = match &s.document().nodes[&id("t1")] {
        SceneNode::Text(t) => t.clone(),
        _ => unreachable!(),
    };
    t.runs[0].text = "Edited".into();
    let ch = s
        .apply(
            1,
            &[Edit::Put {
                node: SceneNode::Text(t.clone()),
            }],
        )
        .unwrap();
    assert_eq!(ch.ids, vec![id("t1")]);
    let b2 = encode_plain(s.document()).unwrap();
    assert_eq!(s.rev(), 2);
    // No-op leaves revision unchanged.
    assert!(s
        .apply(
            2,
            &[Edit::Put {
                node: SceneNode::Text(t)
            }]
        )
        .unwrap()
        .ids
        .is_empty());
    assert_eq!(s.rev(), 2);
    // Stale write.
    let err = s
        .apply(1, &[Edit::Title { title: "x".into() }])
        .unwrap_err();
    assert_eq!(
        (err.code, err.current_rev),
        (FailureCode::RevisionConflict, Some(2))
    );
    s.undo(2).unwrap();
    s.undo(3).unwrap();
    assert_eq!(s.rev(), 4);
    assert_eq!(encode_plain(s.document()).unwrap(), b0);
    s.redo(4).unwrap();
    s.redo(5).unwrap();
    assert_eq!(encode_plain(s.document()).unwrap(), b2);
    assert!(s.redo(6).is_err());
    // Movement of a connector endpoint reports the dependent connector.
    let ch = s.move_nodes(6, &[id("tube1")], [1.0, 0.0]).unwrap();
    assert_eq!(ch.ids, vec![id("c1"), id("tube1")]);
    // Edit serde shape.
    let e: Edit = serde_json::from_str(r#"{"op":"remove","nodeId":"s1"}"#).unwrap();
    assert_eq!(e, Edit::Remove { node_id: id("s1") });
    assert!(serde_json::from_str::<Edit>(r#"{"op":"remove","nodeId":"s1","x":1}"#).is_err());
}

#[test]
fn align_and_distribute_follow_registry_semantics() {
    let mut d = doc_for(Preset::Nature2Col);
    add(
        &mut d,
        shape("a", 10.0, 10.0, 10.0, 10.0, Some("#0072B2"), None, 0.0),
    );
    add(
        &mut d,
        shape("b", 35.0, 22.0, 20.0, 5.0, Some("#0072B2"), None, 0.0),
    );
    add(
        &mut d,
        shape("c", 90.0, 15.0, 10.0, 10.0, Some("#0072B2"), None, 0.0),
    );
    let mut s = Session::open(d).unwrap();
    s.align_distribute(0, &[id("a"), id("b"), id("c")], AlignAction::Top)
        .unwrap();
    let ys: Vec<f64> = ["a", "b", "c"]
        .iter()
        .map(|k| s.document().nodes[&id(k)].pose().unwrap().origin_mm[1])
        .collect();
    assert_eq!(ys, vec![10.0, 10.0, 10.0]);
    s.align_distribute(1, &[id("a"), id("b"), id("c")], AlignAction::DistributeH)
        .unwrap();
    // span 10..100 = 90, widths 40 -> gap 25: b.x = 20 + 25 = 45.
    assert_eq!(
        s.document().nodes[&id("b")].pose().unwrap().origin_mm[0],
        45.0
    );
    s.align_distribute(2, &[id("a"), id("c")], AlignAction::CenterX)
        .unwrap();
    // Union 10..100 has center 55; a 10 mm wide box centered there has origin x = 50.
    assert_eq!(
        s.document().nodes[&id("a")].pose().unwrap().origin_mm[0],
        50.0
    );
    assert!(
        s.align_distribute(3, &[id("a"), id("b")], AlignAction::DistributeV)
            .is_err(),
        "needs 3"
    );
    assert!(
        s.align_distribute(3, &[id("a")], AlignAction::Left)
            .is_err(),
        "needs 2"
    );
}

#[test]
fn locks_block_edits_and_delete_respects_dependents() {
    let mut d = all_types_doc();
    if let Some(n) = d.nodes.get_mut("s1") {
        n.set_locked(true);
    }
    let mut s = Session::open(d).unwrap();
    let err = s.move_nodes(0, &[id("s1")], [1.0, 0.0]).unwrap_err();
    assert_eq!(err.code, FailureCode::Locked);
    let err = s.delete_nodes(0, &[id("s1")], false).unwrap_err();
    assert_eq!(err.code, FailureCode::Locked);
    // Unlocking alone is permitted.
    let mut n = s.document().nodes[&id("s1")].clone();
    n.set_locked(false);
    s.apply(0, &[Edit::Put { node: n }]).unwrap();
    // Dependents: tube1 has connector c1; p1 has bar1.
    assert!(s.delete_nodes(1, &[id("tube1")], false).is_err());
    let ch = s.delete_nodes(1, &[id("p1")], true).unwrap();
    assert_eq!(ch.ids, vec![id("bar1"), id("p1")]);
    assert!(!s.document().provenance.contains_key("p1"));
    // Deleting the docked icon detaches the dock and prunes its now-unreferenced credit.
    let ch = s.delete_nodes(2, &[id("ic1")], true).unwrap();
    assert!(ch.ids.contains(&id("mem1")) && ch.ids.contains(&id("c1")));
    assert!(s.document().attribution.is_empty());
    match &s.document().nodes[&id("mem1")] {
        SceneNode::Membrane(m) => assert!(m.docks.is_empty()),
        _ => unreachable!(),
    }
}

// ---------------------------------------------------------------------------------------------
// .fspack
// ---------------------------------------------------------------------------------------------

fn tar_header(name: &str, size: usize, typeflag: u8) -> [u8; 512] {
    let mut h = [0u8; 512];
    let nb = name.as_bytes();
    h[..nb.len().min(100)].copy_from_slice(&nb[..nb.len().min(100)]);
    h[100..108].copy_from_slice(b"0000644\0");
    h[108..116].copy_from_slice(b"0000000\0");
    h[116..124].copy_from_slice(b"0000000\0");
    h[124..136].copy_from_slice(format!("{size:011o}\0").as_bytes());
    h[136..148].copy_from_slice(b"00000000000\0");
    h[156] = typeflag;
    h[257..263].copy_from_slice(b"ustar\0");
    h[263..265].copy_from_slice(b"00");
    h[148..156].copy_from_slice(b"        ");
    let sum: u32 = h.iter().map(|b| *b as u32).sum();
    h[148..156].copy_from_slice(format!("{sum:06o}\0 ").as_bytes());
    h
}

fn tar_append(out: &mut Vec<u8>, name: &str, data: &[u8]) {
    if name.len() > 100 {
        let mut ln = name.as_bytes().to_vec();
        ln.push(0);
        out.extend_from_slice(&tar_header("././@LongLink", ln.len(), b'L'));
        out.extend_from_slice(&ln);
        out.resize(out.len().div_ceil(512) * 512, 0);
    }
    out.extend_from_slice(&tar_header(name, data.len(), b'0'));
    out.extend_from_slice(data);
    out.resize(out.len().div_ceil(512) * 512, 0);
}

fn build_pack(tamper: bool) -> Vec<u8> {
    let icons = [
        (
            "niaid-treg-001",
            "Regulatory T cell",
            "US-Gov-PD",
            vec!["CL:0000815"],
            vec!["Treg", "regulatory T cell"],
            vec![],
        ),
        (
            "servier-macrophage-002",
            "Macrophage",
            "CC-BY-4.0",
            vec!["CL:0000235"],
            vec!["M1 macrophage", "M2 macrophage"],
            vec![],
        ),
        (
            "reactome-cas9-003",
            "Cas9 nuclease",
            "CC-BY-4.0",
            vec![],
            vec!["CRISPR", "Cas9"],
            vec![],
        ),
        (
            "bioicons-lnp-004",
            "Lipid nanoparticle",
            "CC0-1.0",
            vec![],
            vec!["LNP"],
            vec![],
        ),
        (
            "bioicons-aav-005",
            "Adeno-associated virus",
            "CC-BY-3.0",
            vec![],
            vec!["AAV"],
            vec![],
        ),
        (
            "healthicons-plate-006",
            "96-well microplate",
            "CC0-1.0",
            vec![],
            vec!["96-well plate"],
            vec![],
        ),
        (
            "scidraw-tube-007",
            "Microcentrifuge tube",
            "CC0-1.0",
            vec![],
            vec![],
            vec!["eppendorf"],
        ),
        (
            "gpl-thing-008",
            "Forbidden",
            "GPL-3.0",
            vec![],
            vec![],
            vec![],
        ),
    ];
    let mut tar = Vec::new();
    let mut recs = Vec::new();
    let mut svgs = Vec::new();
    for (i, (id_, title, spdx, onto, syn, hidden)) in icons.iter().enumerate() {
        let svg = format!("<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 128 128\"><rect width=\"{}\" height=\"10\"/></svg>", i + 10);
        let path = if i == 0 {
            format!(
                "svgs/{}/{}.svg",
                "deeply-nested-directory-name-to-force-a-gnu-long-name-record-in-the-tar-stream-x",
                id_
            )
        } else {
            format!("svgs/{id_}.svg")
        };
        recs.push(serde_json::json!({
            "id": id_, "title": title, "source": "test", "source_url": "https://example.org", "author": "t",
            "collection": null, "doi": null, "spdx": spdx, "zero_attribution_eligible": true,
            "cc_by_3_strict_warning": false, "category": "cell", "tier": "HarmonizeFull",
            "viewbox_width": 128.0, "viewbox_height": 128.0, "sha256_raw": sha256_hex(b"raw"),
            "sha256_norm": sha256_hex(svg.as_bytes()), "raw_bytes": 1, "norm_bytes": svg.len(),
            "silhouette_iou": 0.99, "kill_switch_triggered": false, "modifications_history": [],
            "anchor_ports": [{"name": "membrane_mid", "x": 64.0, "y": 64.0}],
            "semantics": {"ontology_ids": onto, "synonyms": syn, "hidden_search_aliases": hidden},
            "svg_path": path,
        }));
        svgs.push((path, svg));
    }
    let manifest = serde_json::json!({
        "schema_version": "figsmith.fspack.v1", "pack_id": "pack-test", "title": "Test", "description": "",
        "zstd_level": 1, "ruzstd_compatible": true, "icon_count": recs.len(), "zero_attribution_only": false,
        "zero_attribution_count": 4, "cc_by_3_count": 1, "source_counts": {}, "license_counts": {}, "icons": recs,
    });
    let ont = serde_json::json!({"schema_version": "x", "total_terms": 1, "total_ontology_ids": 0,
        "term_to_icons": {"96-well": ["healthicons-plate-006"]}, "ontology_to_icons": {}, "hidden_alias_to_icons": {}});
    tar_append(
        &mut tar,
        "manifest.v1.json",
        manifest.to_string().as_bytes(),
    );
    tar_append(&mut tar, "ontology_index.json", ont.to_string().as_bytes());
    for (k, (path, svg)) in svgs.iter().enumerate() {
        let mut bytes = svg.clone().into_bytes();
        if tamper && k == 1 {
            bytes[20] ^= 1;
        }
        tar_append(&mut tar, path, &bytes);
    }
    tar.extend_from_slice(&[0u8; 1024]);
    ruzstd::encoding::compress_to_vec(&tar[..], ruzstd::encoding::CompressionLevel::Fastest)
}

#[test]
fn fspack_ruzstd_round_trip_verifies_hashes_and_licenses() {
    let bytes = build_pack(false);
    assert!(bytes.starts_with(&crate::ZSTD_FRAME_MAGIC));
    let sha = sha256_hex(&bytes);
    let pack = FsPack::load(&bytes, Some(&sha), DEFAULT_MAX_TAR_BYTES).unwrap();
    assert_eq!(pack.icons.len(), 7, "GPL icon rejected");
    assert!(pack.rejected.iter().any(|r| r.icon_id == "gpl-thing-008"));
    assert!(
        pack.get("niaid-treg-001").is_some(),
        "GNU long-name member resolved"
    );
    assert!(
        FsPack::load(&bytes, Some(&"0".repeat(64)), DEFAULT_MAX_TAR_BYTES).is_err(),
        "pack sha"
    );
    let tampered = FsPack::load(&build_pack(true), None, DEFAULT_MAX_TAR_BYTES).unwrap();
    assert!(
        tampered.get("servier-macrophage-002").is_none(),
        "sha256_norm mismatch rejected"
    );
    assert!(
        decompress_zstd(&bytes, 100).is_err(),
        "output bound enforced"
    );
    assert!(decompress_zstd(b"not zstd", 100).is_err());
}

#[test]
fn fspack_search_expands_wet_lab_synonyms_and_zero_attribution_filter() {
    let pack = FsPack::load(&build_pack(false), None, DEFAULT_MAX_TAR_BYTES).unwrap();
    let first = |q: &str, z: bool| {
        pack.search(q, z, 5)
            .first()
            .map(|h| h.icon_id.as_str().to_owned())
    };
    assert_eq!(
        first("niaid-treg-001", false).as_deref(),
        Some("niaid-treg-001"),
        "raw id"
    );
    assert_eq!(first("Treg", false).as_deref(), Some("niaid-treg-001"));
    assert_eq!(
        first("CL:0000815", false).as_deref(),
        Some("niaid-treg-001"),
        "ontology id"
    );
    assert_eq!(
        first("M1/M2", false).as_deref(),
        Some("servier-macrophage-002")
    );
    assert_eq!(first("cas9", false).as_deref(), Some("reactome-cas9-003"));
    assert_eq!(first("LNP", false).as_deref(), Some("bioicons-lnp-004"));
    assert_eq!(first("AAV", false).as_deref(), Some("bioicons-aav-005"));
    assert_eq!(
        first("96-well", false).as_deref(),
        Some("healthicons-plate-006")
    );
    assert_eq!(
        first("Eppendorf", false).as_deref(),
        Some("scidraw-tube-007"),
        "hidden brand alias"
    );
    assert_eq!(
        first("macrophag", false).as_deref(),
        Some("servier-macrophage-002"),
        "prefix"
    );
    // Zero-attribution recomputed from SPDX (manifest flag claims true for all).
    assert!(pack
        .search("Macrophage", true, 5)
        .iter()
        .all(|h| h.spdx.zero_attribution()));
    // CC-BY-3.0 AAV icon is excluded; any trigram-similar remainder must be zero-attribution.
    let aav = pack.search("AAV", true, 5);
    assert!(aav
        .iter()
        .all(|h| h.icon_id.as_str() != "bioicons-aav-005" && h.spdx.zero_attribution()));
    assert_eq!(pack.zero_attribution_ids().len(), 4);
    assert_eq!(pack.search("cell", false, 2).len(), 2, "limit applied last");
    assert_eq!(normalize_query("  96-Well  Plate!! "), "96 well plate");
    assert_eq!(trigram_jaccard("", ""), 0.0);
    assert!((trigram_jaccard("macrophage", "macrophage") - 1.0).abs() < 1e-12);
}

#[test]
fn fspack_corpus_smoke_test_when_present() {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../corpus/packs");
    let Ok(entries) = std::fs::read_dir(dir) else {
        eprintln!("corpus packs absent; skipping");
        return;
    };
    let mut paths: Vec<std::path::PathBuf> = entries
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| p.extension().is_some_and(|x| x == "fspack"))
        .collect();
    paths.sort();
    for path in paths {
        let bytes = std::fs::read(&path).unwrap();
        let tar = decompress_zstd(&bytes, DEFAULT_MAX_TAR_BYTES).expect("ruzstd decodes CLI frame");
        let members = parse_tar(&tar).expect("tar parses");
        let manifest: PackManifest = serde_json::from_slice(&members[MANIFEST_ENTRY]).unwrap();
        let pack = FsPack::load(&bytes, Some(&sha256_hex(&bytes)), DEFAULT_MAX_TAR_BYTES)
            .expect("pack loads");
        let mut reasons: BTreeMap<&str, usize> = BTreeMap::new();
        for r in &pack.rejected {
            *reasons.entry(r.reason).or_default() += 1;
        }
        let mut tiers: BTreeMap<String, usize> = BTreeMap::new();
        for i in &manifest.icons {
            *tiers.entry(i.tier.clone()).or_default() += 1;
        }
        eprintln!(
            "PACK {} loaded={} manifest={} rejected={:?} tiers={:?}",
            pack.pack_id,
            pack.icons.len(),
            manifest.icons.len(),
            reasons,
            tiers
        );
        assert_eq!(pack.icons.len() + pack.rejected.len(), manifest.icons.len());
        assert!(pack.rejected.is_empty(), "{}: {:?}", pack.pack_id, reasons);
        assert!(
            tiers.keys().all(|t| NormalizationTier::parse(t).is_some()),
            "unknown tier spelling {tiers:?}"
        );
        if pack.pack_id.ends_with("-cc0") {
            assert!(pack.icons.values().all(|i| i.zero_attribution()));
        }
    }
}

// ---------------------------------------------------------------------------------------------
// BioSuite + privacy
// ---------------------------------------------------------------------------------------------

#[test]
fn biosuite_descriptors_parse_all_sibling_variants() {
    let tok = "ab".repeat(32);
    let p = parse_descriptor(Peer::Pstash, br#"{"port":47821,"token":"t0k","pid":4242}"#).unwrap();
    assert_eq!((p.port, p.pid), (47821, 4242));
    assert!(!format!("{p:?}").contains("t0k"), "token redacted in Debug");
    assert_eq!(
        parse_descriptor(Peer::Pstash, br#"{"port":47999,"token":"t","pid":1}"#)
            .unwrap()
            .port,
        47999,
        "pStash fallback loopback port accepted dynamically"
    );
    assert!(
        parse_descriptor(Peer::Pstash, br#"{"port":80,"token":"t","pid":1}"#).is_err(),
        "privileged port rejected"
    );
    let s = format!(
        r#"{{"version":"1","pid":7,"wsUrl":"ws://127.0.0.1:47841/ws","handoffToken":"{tok}"}}"#
    );
    assert_eq!(
        parse_descriptor(Peer::Sigcurve, s.as_bytes()).unwrap().port,
        47841
    );
    let bad = s.replace("127.0.0.1", "evil.example");
    assert!(parse_descriptor(Peer::Sigcurve, bad.as_bytes()).is_err());
    let px = format!(
        r#"{{"version":1,"app":"pixelogy","appVersion":"1.2.0","pid":9,"startedAt":"2026-12-20T09:00:00Z","wsUrl":"ws://127.0.0.1:47851/ws","mcpHttpUrl":"http://127.0.0.1:47851/mcp","handoffToken":"{tok}","privacyMode":"metrics_only_redaction","protocols":["biosuite-panel-pull-v1"]}}"#
    );
    let d = parse_descriptor(Peer::Pixelogy, px.as_bytes()).unwrap();
    assert_eq!(
        (d.port, d.privacy),
        (47851, Some(Privacy::MetricsOnlyRedaction))
    );
    assert_eq!(
        parse_descriptor(
            Peer::Pixelogy,
            px.replace(":47851/ws", ":47852/ws").as_bytes()
        )
        .unwrap()
        .port,
        47852
    );
    assert!(parse_descriptor(
        Peer::Pixelogy,
        px.replace(":47851/ws", ":80/ws").as_bytes()
    )
    .is_err());
    let fc = format!(r#"{{"pid":5,"wsUrl":"ws://127.0.0.1:47831/","handoffToken":"{tok}"}}"#);
    assert_eq!(
        parse_descriptor(Peer::Flowcyto, fc.as_bytes())
            .unwrap()
            .port,
        47831
    );
    let rt = format!(
        r#"{{"version":1,"app":"figsmith","appVersion":"0.1.0","pid":11,"startedAt":"2026-12-20T09:00:00Z","wsUrl":"ws://127.0.0.1:47861/ws","mcpHttpUrl":"http://127.0.0.1:47861/mcp","handoffToken":"{tok}","privacyMode":"open_local_default","protocols":["figsmith-panel-push-v1"]}}"#
    );
    assert_eq!(
        parse_descriptor(Peer::Figsmith, rt.as_bytes())
            .unwrap()
            .port,
        47861
    );
    assert!(
        parse_runtime(rt.replace("\"pid\":11", "\"pid\":11,\"x\":1").as_bytes()).is_err(),
        "closed record"
    );
    assert!(parse_loopback_url("ws://user@127.0.0.1:47861/ws").is_none());
    assert!(parse_loopback_url("http://127.0.0.1:47861/mcp?x=1").is_none());
    assert!(parse_loopback_url("http://localhost.evil.com:47861/").is_none());
    assert!(
        tokens_equal("abc", "abc") && !tokens_equal("abc", "abd") && !tokens_equal("abc", "abcd")
    );
}

#[test]
fn privacy_shield_redacts_hidden_nested_panels_and_composes() {
    let mut d = doc_for(Preset::Nature2Col);
    add(
        &mut d,
        shape("s", 1.0, 1.0, 5.0, 5.0, Some("#0072B2"), None, 0.0),
    );
    let metrics = PrivacyPolicy::from_config(Some("metrics_only_redaction"));
    assert!(
        enforce_pixel_preview(&d, metrics).is_ok(),
        "pure public vector schematic"
    );
    // Hidden linked vector panel nested inside a hidden group.
    let mut p = panel_node("p1", 0.0, 0.0, 10.0, 10.0);
    p.set_visible(false);
    d.nodes.insert(id("p1"), p);
    d.provenance
        .insert(id("p1"), svg_source("p1", Modality::Plot, 10.0, 10.0));
    let mut g = group("g", 300.0, 300.0, &["p1"], None);
    g.set_visible(false);
    add(&mut d, g);
    validate(&d).unwrap();
    let err = enforce_pixel_preview(&d, metrics).unwrap_err();
    assert_eq!(err.code, FailureCode::PrivacyPixelRedacted);
    assert!(enforce_pixel_preview(&d, PrivacyPolicy::default()).is_ok());
    // Malformed config imposes at least metrics_only; composition never relaxes.
    assert!(PrivacyPolicy::from_config(Some("garbage")).metrics_only);
    let air = PrivacyPolicy::from_config(Some("airgapped_local_only"));
    let both = air.compose(metrics);
    assert!(both.metrics_only && both.airgapped);
    assert_eq!(both.label(), Privacy::AirgappedLocalOnly);
    assert_eq!(
        enforce_egress(air, "https://api.example.com/v1")
            .unwrap_err()
            .code,
        FailureCode::PrivacyAirgapCloudCliBlocked
    );
    assert!(enforce_egress(air, "http://127.0.0.1:47851/mcp").is_ok());
    assert!(enforce_egress(PrivacyPolicy::default(), "https://api.example.com").is_ok());
}

#[test]
fn biosuite_staleness_states() {
    let src = png_source("p1", [100, 100], None, Modality::Blot, 10.0, 10.0);
    let ev = src.current().unwrap().clone();
    let same = SourceObservation::Present {
        sha256: ev.source_sha256.clone(),
        raw_inputs: vec![],
    };
    let changed = SourceObservation::Present {
        sha256: hh("new"),
        raw_inputs: vec![],
    };
    assert_eq!(
        check_staleness(&src, &same, MediaObservation::Verified).link_state(),
        LinkState::Cached
    );
    assert_eq!(
        check_staleness(&src, &changed, MediaObservation::Verified).link_state(),
        LinkState::Stale
    );
    assert_eq!(
        check_staleness(&src, &same, MediaObservation::Mismatch).link_state(),
        LinkState::Blocked
    );
    assert_eq!(
        check_staleness(&src, &SourceObservation::Missing, MediaObservation::Missing).link_state(),
        LinkState::Missing
    );
    assert_eq!(
        observe_media(Some(b"abc"), &HashHex::new(sha256_hex(b"abc")).unwrap()),
        MediaObservation::Verified
    );
    assert_eq!(
        observe_media(Some(b"abd"), &HashHex::new(sha256_hex(b"abc")).unwrap()),
        MediaObservation::Mismatch
    );
}

// ---------------------------------------------------------------------------------------------
// Reviewer #2 auditor
// ---------------------------------------------------------------------------------------------

#[test]
fn audit_clean_doc_passes_with_fifteen_ordered_checks() {
    let r = run(&clean_doc());
    assert_eq!(r.checks.len(), 15);
    for (i, c) in r.checks.iter().enumerate() {
        assert_eq!(c.rule, Rule::ALL[i]);
        assert_eq!(c.reason.is_some(), c.status == CheckStatus::Incomplete);
    }
    assert!(r.errors.is_empty() && r.warnings.is_empty(), "{:#?}", r);
    assert_eq!(
        (r.status, r.score, r.exit_code()),
        (GateStatus::Pass, Some(100), 0)
    );
    assert_eq!(r.check(Rule::Fig003).status, CheckStatus::NotApplicable);
    assert!(r.may_publish(false));
    // Report serializes and round-trips through the closed wire schema.
    let v = serde_json::to_value(&r).unwrap();
    let back: Report = serde_json::from_value(v).unwrap();
    assert_eq!(back, r);
}

#[test]
fn audit_without_engines_is_incomplete_never_pass() {
    let d = all_types_doc();
    let r = audit(&d, Target::svg(), &AuditInputs::default()).unwrap();
    assert_eq!(r.checks.len(), 15);
    for rule in [Rule::Fig002, Rule::Fig005, Rule::Fig011, Rule::Fig013] {
        let c = r.check(rule);
        assert_eq!(c.status, CheckStatus::Incomplete, "{rule:?}");
        assert!(c.reason.is_some());
    }
    assert_eq!(r.check(Rule::Fig011).reason, Some(Reason::MissingSource));
    assert_eq!(r.check(Rule::Fig013).reason, Some(Reason::MissingEngine));
    assert_eq!(r.score, None);
    assert!(matches!(
        r.status,
        GateStatus::Incomplete | GateStatus::Blocked
    ));
    assert_eq!(r.exit_code(), 4);
    assert!(!r.may_publish(true));
}

#[test]
fn fig001_effective_type_thresholds_on_both_sides() {
    for (pt, scale, code) in [
        (4.999, 1.0, Some("SMALL_TYPE")),
        (5.0, 1.0, Some("NEAR_FLOOR")),
        (5.999, 1.0, Some("NEAR_FLOOR")),
        (6.0, 1.0, None),
        (10.0, 0.5, Some("NEAR_FLOOR")),
        (9.0, 0.5, Some("SMALL_TYPE")),
    ] {
        let mut d = clean_doc();
        d.nodes.remove("label");
        d.layers[0].roots.retain(|r| r.as_str() != "label");
        d.nodes
            .insert(id("label"), text("label", 2.0, 5.0, pt, "Hepatocyte"));
        add(&mut d, group("g", 10.0, 20.0, &["label"], None));
        if let Some(SceneNode::Group(g)) = d.nodes.get_mut("g") {
            g.scale = scale;
        }
        let r = run(&d);
        let codes = r.codes(Rule::Fig001);
        match code {
            Some(c) => assert_eq!(codes, vec![c], "{pt}@{scale}"),
            None => assert!(codes.is_empty(), "{pt}@{scale}: {codes:?}"),
        }
    }
    // Fix: font_floor raises editable type to minFontPt + 1 effective.
    let mut d = clean_doc();
    set_text(&mut d, "label", |t| t.font_pt = 4.0);
    let mut s = Session::open(d).unwrap();
    let res = resolver_for(s.document());
    let sc = Scanner(vec![]);
    let inputs = full(&res, &sc);
    let r = audit(s.document(), Target::svg(), &inputs).unwrap();
    let f = r.errors.iter().find(|f| f.rule == Rule::Fig001).unwrap();
    let fix = f.fix.clone().unwrap();
    assert_eq!(
        (fix.id.as_str(), fix.action),
        ("fix-001-1", FixAction::FontFloor)
    );
    let (changed, r2) = apply_fixes(&mut s, &r, std::slice::from_ref(&fix.id), &inputs).unwrap();
    assert_eq!(changed.ids, vec![id("label")]);
    assert!(r2.codes(Rule::Fig001).is_empty());
    assert_eq!(r2.rev, 1);
    // Stale report is rejected.
    assert_eq!(
        apply_fixes(&mut s, &r, &[fix.id], &inputs)
            .unwrap_err()
            .code,
        FailureCode::RevisionConflict
    );
}

#[test]
fn fig002_missing_glyphs_and_linked_families() {
    let mut d = clean_doc();
    set_text(&mut d, "label", |t| t.runs[0].text = "TNF-\u{3b1}".into());
    assert!(has(&run(&d), Rule::Fig002, "MISSING_GLYPH"));
    assert!(!has(&run(&clean_doc()), Rule::Fig002, "MISSING_GLYPH"));
    let mut d = clean_doc();
    add(&mut d, panel_node("plot", 100.0, 10.0, 60.0, 40.0));
    d.provenance
        .insert(id("plot"), svg_source("plot", Modality::Plot, 60.0, 40.0));
    let res = resolver_for(&d);
    let sc = Scanner(vec![]);
    let art = Art(LinkedArt {
        min_font_pt: Some(7.0),
        families: vec!["Comic Sans MS".into(), "Arial".into()],
        missing_glyphs: 0,
        ..LinkedArt::default()
    });
    let inputs = AuditInputs {
        linked_art: Some(&art),
        ..full(&res, &sc)
    };
    let r = audit(&d, Target::svg(), &inputs).unwrap();
    assert!(has(&r, Rule::Fig002, "FAMILY"));
    assert_eq!(r.check(Rule::Fig002).status, CheckStatus::Complete);
    // Linked SVG at 7 pt rendered 60 mm wide but placed at 30 mm -> 3.5 pt effective.
    if let Some(SceneNode::LinkedPanel(p)) = d.nodes.get_mut("plot") {
        p.width_mm = 30.0;
        p.height_mm = 20.0;
    }
    let r = audit(&d, Target::svg(), &inputs).unwrap();
    assert!(has(&r, Rule::Fig001, "SMALL_TYPE"));
    // Without the inspector FIG-001/002 cannot be complete.
    let r = run(&d);
    assert_eq!(r.check(Rule::Fig001).status, CheckStatus::Incomplete);
}

#[test]
fn fig003_raster_dpi_stretch_and_spec_fixture() {
    // §9: 1200x600 px over 101.6x50.8 mm -> 300 DPI both axes.
    let (dx, dy) = raster_dpi([1200, 600], 101.6, 50.8);
    assert!((dx - 300.0).abs() < 1e-9 && (dy - 300.0).abs() < 1e-9);
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "img",
        [60.0, 10.0],
        [101.6, 50.8],
        [1200, 600],
        Some(0.25),
        Modality::Blot,
    );
    assert!(run(&d).codes(Rule::Fig003).is_empty());
    // Double print width and height -> 150 DPI -> LOW_DPI under Nature.
    if let Some(SceneNode::LinkedPanel(p)) = d.nodes.get_mut("img") {
        p.width_mm = 120.0;
        p.height_mm = 60.0;
    }
    d.artboard.height_mm = 135.0;
    let r = run(&d);
    assert!(has(&r, Rule::Fig003, "LOW_DPI"));
    // Anisotropic placement -> STRETCH with isotropic fix.
    if let Some(SceneNode::LinkedPanel(p)) = d.nodes.get_mut("img") {
        p.width_mm = 101.6;
        p.height_mm = 40.0;
    }
    let r = run(&d);
    let f = r
        .errors
        .iter()
        .find(|f| f.code.as_str() == "STRETCH")
        .unwrap();
    assert_eq!(f.fix.as_ref().unwrap().action, FixAction::Isotropic);
    // §9 scale bar: 50 µm at 0.25 µm/px spans 200 px = 16.933 mm on a 1200 px / 101.6 mm panel.
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "img",
        [60.0, 10.0],
        [101.6, 50.8],
        [1200, 600],
        Some(0.25),
        Modality::Fluorescence,
    );
    add(&mut d, scale_bar("bar", "img", 50.0));
    let SceneNode::ScaleBar(b) = &d.nodes[&id("bar")] else {
        unreachable!()
    };
    let lb = scale_bar_local_box(&d, b).unwrap();
    assert_eq!(crate::canon::round_dp(lb.w, 3), 16.933);
    if let Some(SceneNode::LinkedPanel(p)) = d.nodes.get_mut("img") {
        p.width_mm = 203.2;
    }
    let SceneNode::ScaleBar(b) = &d.nodes[&id("bar")] else {
        unreachable!()
    };
    assert_eq!(
        crate::canon::round_dp(scale_bar_local_box(&d, b).unwrap().w, 3),
        33.867
    );
}

#[test]
fn fig004_red_green_adjacency_and_cvd_pairs() {
    let mut d = clean_doc();
    add(
        &mut d,
        shape("red", 60.0, 40.0, 10.0, 10.0, Some("#E01010"), None, 0.0),
    );
    add(
        &mut d,
        shape("green", 70.0, 40.0, 10.0, 10.0, Some("#10C020"), None, 0.0),
    );
    let r = run(&d);
    let f = r
        .errors
        .iter()
        .find(|f| f.code.as_str() == "RED_GREEN")
        .expect("error on Nature");
    assert_eq!(f.node_ids, vec![id("green"), id("red")]);
    assert!(has(&r, Rule::Fig004, "COLOR_PAIR"));
    d.journal_preset = Preset::Biorxiv;
    d.artboard.width_mm = 180.0;
    let r = run(&d);
    assert!(
        r.warnings.iter().any(|f| f.code.as_str() == "RED_GREEN"),
        "warning elsewhere"
    );
    // Separated and Okabe–Ito: clean.
    let mut d = clean_doc();
    add(
        &mut d,
        shape("o1", 60.0, 40.0, 10.0, 10.0, Some("#E69F00"), None, 0.0),
    );
    add(
        &mut d,
        shape("o2", 90.0, 40.0, 10.0, 10.0, Some("#009E73"), None, 0.0),
    );
    let r = run(&d);
    assert!(
        r.codes(Rule::Fig004).is_empty(),
        "{:?}",
        r.codes(Rule::Fig004)
    );
}

#[test]
fn fig005_overlap_clip_and_obscured() {
    let mut d = clean_doc();
    add(&mut d, text("t2", 12.0, 20.5, 7.0, "Overlapping"));
    let r = run(&d);
    let f = r
        .errors
        .iter()
        .find(|f| f.code.as_str() == "OVERLAP")
        .unwrap();
    assert_eq!(f.node_ids, vec![id("label"), id("t2")]);
    assert!(f.bounds_mm.is_some());
    let mut d = clean_doc();
    add(
        &mut d,
        shape("cover", 9.0, 17.0, 20.0, 5.0, Some("#FFFFFF"), None, 0.0),
    );
    assert!(has(&run(&d), Rule::Fig005, "OBSCURED"));
    let mut d = clean_doc();
    d.nodes.insert(
        id("cap"),
        text("cap", 2.0, 5.0, 7.0, "A very long caption overflowing"),
    );
    add(&mut d, lettered("pa", 100.0, 10.0, 20.0, 20.0, "a", 8.0));
    if let Some(SceneNode::Group(g)) = d.nodes.get_mut("pa") {
        g.children.push(id("cap"));
    }
    assert!(has(&run(&d), Rule::Fig005, "CLIP"));
    assert!(run(&clean_doc()).codes(Rule::Fig005).is_empty());
}

#[test]
fn fig006_width_height_caption_space_and_outside() {
    let mut d = clean_doc();
    d.artboard.width_mm = 180.0;
    assert!(has(&run(&d), Rule::Fig006, "WIDTH"));
    d.artboard.width_mm = 182.5; // exactly 0.5 deviation is allowed
    assert!(!has(&run(&d), Rule::Fig006, "WIDTH"));
    let mut d = clean_doc();
    d.artboard.height_mm = 200.0;
    assert!(r_warn(&run(&d), "CAPTION_SPACE"));
    d.artboard.height_mm = 170.0; // equal to safe height: clean
    assert!(run(&d).codes(Rule::Fig006).is_empty());
    d.artboard.height_mm = 250.0;
    assert!(has(&run(&d), Rule::Fig006, "HEIGHT"));
    let mut d = clean_doc();
    add(
        &mut d,
        shape("off", 175.0, 10.0, 20.0, 10.0, Some("#0072B2"), None, 0.0),
    );
    assert!(has(&run(&d), Rule::Fig006, "OUTSIDE"));
    d.artboard.bleed_mm = 15.0;
    assert!(!has(&run(&d), Rule::Fig006, "OUTSIDE"), "within bleed");
}

fn r_warn(r: &Report, code: &str) -> bool {
    r.warnings.iter().any(|f| f.code.as_str() == code)
}

#[test]
fn fig007_panel_letters_casing_grid_and_resequence() {
    let mut d = clean_doc();
    add(&mut d, lettered("p1", 5.0, 70.0, 80.0, 30.0, "a", 8.0));
    add(&mut d, lettered("p2", 95.0, 70.0, 80.0, 30.0, "b", 8.0));
    add(&mut d, lettered("p3", 5.0, 102.0, 80.0, 30.0, "c", 8.0));
    assert!(run(&d).codes(Rule::Fig007).is_empty());
    // Uppercase on Nature and skipped letter.
    if let Some(SceneNode::Group(g)) = d.nodes.get_mut("p2") {
        g.panel.as_mut().unwrap().letter = "B".into();
    }
    if let Some(SceneNode::Group(g)) = d.nodes.get_mut("p3") {
        g.panel.as_mut().unwrap().letter = "d".into();
        g.panel.as_mut().unwrap().label_pt = 9.0;
    }
    let mut s = Session::open(d).unwrap();
    let res = resolver_for(s.document());
    let sc = Scanner(vec![]);
    let inputs = full(&res, &sc);
    let r = audit(s.document(), Target::svg(), &inputs).unwrap();
    let f = r
        .errors
        .iter()
        .find(|f| f.code.as_str() == "LETTER")
        .unwrap();
    assert_eq!(f.node_ids, vec![id("p2"), id("p3")]);
    assert!(r_warn(&r, "LABEL_SIZE"));
    let fix = f.fix.clone().unwrap();
    assert!(fix.id.as_str().starts_with("fix-007-"));
    let (_, r2) = apply_fixes(&mut s, &r, &[fix.id], &inputs).unwrap();
    assert!(
        r2.codes(Rule::Fig007).is_empty(),
        "{:?}",
        r2.codes(Rule::Fig007)
    );
    // Grid jitter: 1 mm row offset.
    let mut d = clean_doc();
    add(&mut d, lettered("p1", 5.0, 70.0, 80.0, 30.0, "a", 8.0));
    add(&mut d, lettered("p2", 95.0, 71.0, 80.0, 30.0, "b", 8.0));
    assert!(r_warn(&run(&d), "GRID"));
}

#[test]
fn fig008_hairline_thin_and_contrast() {
    for (w, code) in [
        (0.2, Some("HAIRLINE")),
        (0.25, Some("THIN")),
        (0.499, Some("THIN")),
        (0.5, None),
    ] {
        let mut d = clean_doc();
        if let Some(SceneNode::Shape(s)) = d.nodes.get_mut("box") {
            s.stroke_pt = w;
        }
        let r = run(&d);
        let codes: Vec<&str> = r
            .codes(Rule::Fig008)
            .into_iter()
            .filter(|c| *c == "HAIRLINE" || *c == "THIN")
            .collect();
        assert_eq!(codes.first().copied(), code, "{w}");
    }
    let mut d = clean_doc();
    set_text(&mut d, "label", |t| t.runs[0].ink = paint("#CCCCCC"));
    assert!(has(&run(&d), Rule::Fig008, "CONTRAST"));
    let mut d = clean_doc();
    set_text(&mut d, "label", |t| t.runs[0].ink = paint("#888888"));
    assert!(r_warn(&run(&d), "LOW_CONTRAST"));
    // Black text over a dark filled shape.
    let mut d = doc_for(Preset::Nature2Col);
    add(
        &mut d,
        shape("dark", 0.0, 0.0, 100.0, 100.0, Some("#0F172A"), None, 0.0),
    );
    add(&mut d, text("t", 10.0, 20.0, 7.0, "Label"));
    assert!(has(&run(&d), Rule::Fig008, "CONTRAST"));
}

#[test]
fn fig009_microscopy_scale_bars() {
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "img",
        [60.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        Some(0.25),
        Modality::Fluorescence,
    );
    assert!(has(&run(&d), Rule::Fig009, "NO_BAR"));
    add(&mut d, scale_bar("bar", "img", 50.0));
    assert!(
        run(&d).codes(Rule::Fig009).is_empty(),
        "{:?}",
        run(&d).codes(Rule::Fig009)
    );
    // A 2000 µm bar overflows the 40 mm panel.
    if let Some(SceneNode::ScaleBar(b)) = d.nodes.get_mut("bar") {
        b.length_um = 2000.0;
    }
    assert!(has(&run(&d), Rule::Fig009, "BAD_BAR"));
    // Missing calibration.
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "img",
        [60.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        None,
        Modality::Histology,
    );
    add(&mut d, scale_bar("bar", "img", 50.0));
    let r = run(&d);
    assert!(has(&r, Rule::Fig009, "BAD_BAR") && has(&r, Rule::Fig009, "NO_BAR"));
    // Verified embedded bar satisfies the rule; non-microscopy needs no bar.
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "img",
        [60.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        None,
        Modality::Em,
    );
    d.provenance.get_mut("img").unwrap().history[0]
        .media
        .embedded_bar_verified = true;
    assert!(run(&d).codes(Rule::Fig009).is_empty());
}

#[test]
fn fig010_license_ledger_and_attribution_credits() {
    let mut d = clean_doc();
    add_icon(&mut d, "i1", "servier-cell", License::CcBy4, 100.0, 10.0);
    add_icon(&mut d, "i2", "niaid-virus", License::UsGovPd, 120.0, 10.0);
    let r = run(&d);
    assert_eq!(r.codes(Rule::Fig010), vec!["CREDITS_PRESENT"]);
    assert_eq!(r.info.len(), 1);
    // Hidden placement with a broken BY notice and forged eligibility still fails.
    if let Some(n) = d.nodes.get_mut("i1") {
        n.set_visible(false);
    }
    d.attribution.get_mut("servier-cell").unwrap().notice = "no url".into();
    d.attribution
        .get_mut("niaid-virus")
        .unwrap()
        .zero_attribution_eligible = false;
    let r = run(&d);
    let credit_findings: Vec<&Finding> = r
        .errors
        .iter()
        .filter(|f| f.code.as_str() == "CREDIT")
        .collect();
    assert_eq!(credit_findings.len(), 2);
    // Credits text: nonzero assets only, ID order, history joined with arrows, banner for BY-3.0.
    let mut d = clean_doc();
    add_icon(&mut d, "i1", "b-servier", License::CcBy4, 100.0, 10.0);
    add_icon(&mut d, "i2", "a-cc0", License::Cc0, 120.0, 10.0);
    d.attribution
        .get_mut("b-servier")
        .unwrap()
        .modifications_history = vec!["recolored".into(), "cropped".into()];
    let c = generate_credits(&d);
    assert_eq!(c.ids, vec![id("a-cc0"), id("b-servier")]);
    assert_eq!(c.text.lines().count(), 1);
    assert!(c.text.ends_with("| recolored \u{2192} cropped\n"));
    assert!(!c.strict_banner);
    let mut hidden3 = icon("i3", "c-by3", 140.0, 10.0, 10.0);
    hidden3.set_visible(false);
    d.attribution
        .insert(id("c-by3"), credit("c-by3", License::CcBy3));
    add(&mut d, hidden3);
    assert!(
        generate_credits(&d).strict_banner,
        "CC-BY-3.0 banner even when hidden"
    );
}

#[test]
fn fig011_tampered_stale_and_missing_sources() {
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "img",
        [60.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        None,
        Modality::Blot,
    );
    assert!(run(&d).codes(Rule::Fig011).is_empty());
    let sc = Scanner(vec![]);
    let mut res = resolver_for(&d);
    let media = d.provenance[&id("img")].history[0]
        .media
        .sha256
        .as_str()
        .to_owned();
    res.media.insert(media.clone(), MediaObservation::Mismatch);
    assert!(has(
        &audit(&d, Target::svg(), &full(&res, &sc)).unwrap(),
        Rule::Fig011,
        "HASH_MISMATCH_TAMPERED"
    ));
    let mut res = resolver_for(&d);
    res.sources.insert(
        "data/img.pixelogy.json".into(),
        SourceObservation::Present {
            sha256: hh("changed"),
            raw_inputs: vec![],
        },
    );
    let r = audit(&d, Target::svg(), &full(&res, &sc)).unwrap();
    assert!(r_warn(&r, "SOURCE_MODIFIED_STALE"));
    let mut res = resolver_for(&d);
    res.sources.clear();
    let r = audit(&d, Target::svg(), &full(&res, &sc)).unwrap();
    assert!(r_warn(&r, "MISSING_SOURCE_FILE"));
    let r = audit(
        &d,
        Target::svg(),
        &AuditInputs {
            portable_snapshot: true,
            ..full(&res, &sc)
        },
    )
    .unwrap();
    assert!(
        r.info
            .iter()
            .any(|f| f.code.as_str() == "MISSING_SOURCE_FILE"),
        "info with intact snapshot"
    );
    res.media.clear();
    assert!(has(
        &audit(&d, Target::svg(), &full(&res, &sc)).unwrap(),
        Rule::Fig011,
        "MISSING_MEDIA"
    ));
}

#[test]
fn fig012_upstream_audit_rollup_and_null_audit() {
    let mut d = clean_doc();
    add(&mut d, panel_node("plot", 100.0, 10.0, 60.0, 40.0));
    let mut src = svg_source("plot", Modality::Plot, 60.0, 40.0);
    src.history[0].audit = Some(vec![
        UpstreamFinding {
            code: id("SC-PSEUDOREP"),
            severity: UpstreamSeverity::Error,
        },
        UpstreamFinding {
            code: id("SC-NORMALITY"),
            severity: UpstreamSeverity::Warning,
        },
    ]);
    d.provenance.insert(id("plot"), src);
    let res = resolver_for(&d);
    let sc = Scanner(vec![]);
    let art = Art(LinkedArt {
        min_font_pt: Some(7.0),
        families: vec!["Arial".into()],
        missing_glyphs: 0,
        ..LinkedArt::default()
    });
    let inputs = AuditInputs {
        linked_art: Some(&art),
        ..full(&res, &sc)
    };
    let r = audit(&d, Target::svg(), &inputs).unwrap();
    assert!(has(&r, Rule::Fig012, "UPSTREAM_ERROR") && r_warn(&r, "UPSTREAM_WARNING"));
    d.provenance.get_mut("plot").unwrap().history[0].audit = None;
    let r = audit(&d, Target::svg(), &inputs).unwrap();
    assert_eq!(
        (r.check(Rule::Fig012).status, r.check(Rule::Fig012).reason),
        (CheckStatus::Incomplete, Some(Reason::Unsupported))
    );
    d.provenance.get_mut("plot").unwrap().history[0].audit = Some(vec![]);
    let r = audit(&d, Target::svg(), &inputs).unwrap();
    assert!(
        r.codes(Rule::Fig012).is_empty() && r.check(Rule::Fig012).status == CheckStatus::Complete
    );
}

#[test]
fn fig013_duplicates_seams_and_missing_scanner() {
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "b1",
        [60.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        None,
        Modality::Blot,
    );
    add_png_panel(
        &mut d,
        "b2",
        [110.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        None,
        Modality::Blot,
    );
    assert!(run(&d).codes(Rule::Fig013).is_empty());
    let shared = d.provenance[&id("b1")].history[0].media.sha256.clone();
    d.provenance.get_mut("b2").unwrap().history[0].media.sha256 = shared;
    let r = run(&d);
    let f = r
        .errors
        .iter()
        .find(|f| f.code.as_str() == "DUPLICATE")
        .unwrap();
    assert_eq!(f.node_ids, vec![id("b1"), id("b2")]);
    let res = resolver_for(&d);
    let sc = Scanner(vec![ScanFinding {
        seam: true,
        node_ids: vec![id("b1")],
        score: 0.93,
    }]);
    assert!(has(
        &audit(&d, Target::svg(), &full(&res, &sc)).unwrap(),
        Rule::Fig013,
        "SEAM"
    ));
    let r = audit(
        &d,
        Target::svg(),
        &AuditInputs {
            scanner: None,
            ..full(&res, &sc)
        },
    )
    .unwrap();
    assert_eq!(r.check(Rule::Fig013).status, CheckStatus::Incomplete);
    assert!(
        has(&r, Rule::Fig013, "DUPLICATE"),
        "hash duplicates still reported"
    );
}

#[test]
fn fig014_target_format_plos_budget_and_step_down() {
    let mut d = doc_for(Preset::PlosPace);
    add(&mut d, text("label", 10.0, 20.0, 10.0, "Label"));
    let res = resolver_for(&d);
    let sc = Scanner(vec![]);
    let tiff = Target::raster(TargetFormat::Tiff, 600);
    // No encoded measurement on a byte-budget preset -> incomplete.
    assert_eq!(
        audit(&d, tiff, &full(&res, &sc))
            .unwrap()
            .check(Rule::Fig014)
            .status,
        CheckStatus::Incomplete
    );
    let over = AuditInputs {
        encoded: Some(EncodedOutput {
            bytes: 12_000_000,
            dpi: Some(300),
            format_ok: true,
        }),
        ..full(&res, &sc)
    };
    let r = audit(&d, tiff, &over).unwrap();
    assert!(has(&r, Rule::Fig014, "SIZE") && r_warn(&r, "STEPPED_DOWN"));
    let ok = AuditInputs {
        encoded: Some(EncodedOutput {
            bytes: 10_000_000,
            dpi: Some(600),
            format_ok: true,
        }),
        ..full(&res, &sc)
    };
    assert!(
        audit(&d, tiff, &ok).unwrap().codes(Rule::Fig014).is_empty(),
        "equality is within budget"
    );
    assert!(has(
        &audit(&d, Target::raster(TargetFormat::Tiff, 500), &ok).unwrap(),
        Rule::Fig014,
        "FORMAT"
    ));
    assert!(has(
        &audit(&d, Target::raster(TargetFormat::Png, 600), &ok).unwrap(),
        Rule::Fig014,
        "FORMAT"
    ));
    let c = clean_doc();
    assert!(has(
        &run_target(
            &c,
            Target {
                format: TargetFormat::Svg,
                dpi: Some(300)
            }
        ),
        Rule::Fig014,
        "FORMAT"
    ));
    assert!(run_target(&c, Target::pdf()).codes(Rule::Fig014).is_empty());
    // Pixel preset: exact grid at 300 DPI.
    let mut g = doc_for(Preset::CellGraphicalAbstract);
    add(&mut g, text("label", 10.0, 20.0, 8.0, "GA"));
    assert!(run_target(&g, Target::raster(TargetFormat::Png, 300))
        .codes(Rule::Fig014)
        .is_empty());
    assert!(has(
        &run_target(&g, Target::raster(TargetFormat::Png, 600)),
        Rule::Fig014,
        "FORMAT"
    ));
}

#[test]
fn fig015_distortion_crossings_and_caption() {
    let mut d = clean_doc();
    add_png_panel(
        &mut d,
        "plot",
        [60.0, 10.0],
        [40.0, 30.0],
        [1600, 1200],
        None,
        Modality::Plot,
    );
    if let Some(e) = d.provenance.get_mut("plot") {
        e.history[0].media.native_px = Some([3200, 2400]);
    }
    assert!(!r_warn(&run(&d), "DISTORTION"));
    if let Some(SceneNode::LinkedPanel(p)) = d.nodes.get_mut("plot") {
        p.height_mm = 25.0;
    }
    assert!(r_warn(&run(&d), "DISTORTION"));
    // Five interior crossings among connectors on the page.
    let mut d = clean_doc();
    for k in 0..3 {
        add(
            &mut d,
            shape(
                &format!("l{k}"),
                20.0,
                70.0 + 10.0 * k as f64,
                4.0,
                4.0,
                Some("#0072B2"),
                None,
                0.0,
            ),
        );
        add(
            &mut d,
            shape(
                &format!("r{k}"),
                80.0,
                90.0 - 10.0 * k as f64,
                4.0,
                4.0,
                Some("#0072B2"),
                None,
                0.0,
            ),
        );
    }
    add(
        &mut d,
        shape("m", 20.0, 100.0, 4.0, 4.0, Some("#0072B2"), None, 0.0),
    );
    add(
        &mut d,
        shape("n", 80.0, 60.0, 4.0, 4.0, Some("#0072B2"), None, 0.0),
    );
    for k in 0..3 {
        let (c, l, r) = (format!("c{k}"), format!("l{k}"), format!("r{k}"));
        add(
            &mut d,
            connector(&c, (&l, "east"), (&r, "west"), Route::Straight),
        );
    }
    let r = run(&d);
    assert!(!r_warn(&r, "CROSSINGS"), "3 crossings is fine");
    add(
        &mut d,
        connector("c3", ("m", "east"), ("n", "west"), Route::Straight),
    );
    assert!(r_warn(&run(&d), "CROSSINGS"));
    // Caption set difference.
    let mut d = clean_doc();
    add(&mut d, lettered("p1", 5.0, 70.0, 80.0, 30.0, "a", 8.0));
    add(&mut d, lettered("p2", 95.0, 70.0, 80.0, 30.0, "b", 8.0));
    d.caption_panel_refs = Some(vec!["a".into(), "b".into()]);
    assert!(!r_warn(&run(&d), "CAPTION"));
    d.caption_panel_refs = Some(vec!["a".into(), "c".into()]);
    let r = run(&d);
    let f = r
        .warnings
        .iter()
        .find(|f| f.code.as_str() == "CAPTION")
        .unwrap();
    assert_eq!(f.node_ids, vec![id("p2")]);
}

#[test]
fn report_gate_score_ordering_fix_ids_and_latency() {
    let mut d = clean_doc();
    set_text(&mut d, "label", |t| t.font_pt = 4.0); // FIG-001 error
    if let Some(SceneNode::Shape(s)) = d.nodes.get_mut("box") {
        s.stroke_pt = 0.3; // FIG-008 warning
    }
    let r = run(&d);
    assert_eq!(r.status, GateStatus::Blocked);
    assert_eq!(
        r.score,
        Some(100 - 10 * r.errors.len() as i64 - 2 * r.warnings.len() as i64)
    );
    let all: Vec<&Finding> = r.all_findings().collect();
    let fixes: Vec<&str> = all
        .iter()
        .filter_map(|f| f.fix.as_ref().map(|x| x.id.as_str()))
        .collect();
    assert!(fixes.contains(&"fix-001-1"));
    let thin_pos = all.iter().position(|f| f.code.as_str() == "THIN").unwrap() + 1;
    assert!(fixes.contains(&format!("fix-008-{thin_pos}").as_str()));
    for w in r.errors.windows(2) {
        assert!((w[0].rule, w[0].code.as_str()) <= (w[1].rule, w[1].code.as_str()));
    }
    // Warnings only -> review; publish only with allowWarnings.
    let mut d = clean_doc();
    if let Some(SceneNode::Shape(s)) = d.nodes.get_mut("box") {
        s.stroke_pt = 0.3;
    }
    let r = run(&d);
    assert_eq!((r.status, r.score), (GateStatus::Review, Some(98)));
    assert!(!r.may_publish(false) && r.may_publish(true));
    // Latency on a ~400-node scene (debug build; budget is 50 ms in release).
    let mut big = clean_doc();
    big.artboard.height_mm = 170.0;
    for k in 0..400 {
        let (x, y) = (5.0 + (k % 20) as f64 * 8.5, 5.0 + (k / 20) as f64 * 8.0);
        add(
            &mut big,
            shape(
                &format!("s{k}"),
                x,
                y,
                6.0,
                6.0,
                Some(["#0072B2", "#E69F00", "#009E73"][k % 3]),
                Some("#111827"),
                0.6,
            ),
        );
    }
    let t0 = std::time::Instant::now();
    let r = run(&big);
    let ms = t0.elapsed().as_secs_f64() * 1000.0;
    eprintln!(
        "FIG audit latency (debug, {} nodes): {ms:.2} ms",
        big.nodes.len()
    );
    assert_eq!(r.checks.len(), 15);
}

/// Alignment finding: the shipped `editorial` palette is not CVD-separable under the literal
/// FIG-004 threshold (ΔE2000 < 12 protan/deutan), so default-slot fills block on Nature.
#[test]
fn fig004_default_editorial_palette_self_collides_under_cvd() {
    let theme = PaletteId::Editorial.theme();
    let mut colliding = Vec::new();
    for i in 0..6 {
        for j in (i + 1)..6 {
            let (a, b) = (&theme.slots[i], &theme.slots[j]);
            let p = crate::color::simulated_delta_e(a, b, crate::color::CvdMode::Protanopia);
            let q = crate::color::simulated_delta_e(a, b, crate::color::CvdMode::Deuteranopia);
            if p.min(q) < 12.0 {
                colliding.push((i + 1, j + 1));
            }
        }
    }
    assert_eq!(
        colliding,
        vec![(1, 2), (1, 6), (2, 6), (3, 4), (3, 5), (4, 5)]
    );
    let r = run(&all_types_doc());
    let pairs: Vec<Vec<&str>> = r
        .errors
        .iter()
        .filter(|f| f.code.as_str() == "COLOR_PAIR")
        .map(|f| f.node_ids.iter().map(|n| n.as_str()).collect())
        .collect();
    // Astra 6.3 semantic scope: membrane heads & DNA strands belong to separate structural
    // encodings (dna1 strands slot1/slot3 are CVD-safe internally), while categorical nodes
    // (s1 slot5, tube1 slot4) in the shared categorical encoding still collide on COLOR_PAIR!
    assert_eq!(pairs, vec![vec!["s1", "tube1"]]);
    assert_eq!(r.status, GateStatus::Blocked);
    // Okabe–Ito has no such collision for the same slots.
    let mut d = all_types_doc();
    d.theme = PaletteId::OkabeIto.theme();
    assert!(!has(&run(&d), Rule::Fig004, "COLOR_PAIR"));
}

/// Astra 6.3 binding FIG-004 regression suite (a)–(e):
/// (a) Nature-style starter plate (membrane + continuous 96-well OKLab plate + 130° B-DNA) -> 0E · 0W · 100
/// (b) Categorical Editorial slots 1 & 2 still block on FIG-004 / COLOR_PAIR
/// (c) Unsafe cross-panel shared legend still blocks on FIG-004 / COLOR_PAIR
/// (d) Adjacent red/green wells (even on a continuous plate) still block on FIG-004 / RED_GREEN
/// (e) Falsely declared colorEncoding: "continuous" plate with >1 RGB deviation still blocks on COLOR_PAIR
#[test]
fn fig004_astra_6_3_semantic_scope_and_continuous_ramp_regressions() {
    use crate::color::oklab_lerp_hex;

    let low = HexColor::new("#E6F4F1").unwrap();
    let high = HexColor::new("#1E6091").unwrap();

    // (a) Nature 2-col starter: structural membrane + 130° B-DNA (slot1/slot3) + verified continuous 96-well plate.
    let mut starter = FigSmithDocV1::new_empty(
        id("nature_starter"),
        "Nature Starter Plate",
        Preset::Nature2Col,
        120.0,
    );
    starter.theme = PaletteId::Editorial.theme();
    add(
        &mut starter,
        SceneNode::Membrane(ParametricMembraneNode {
            id: id("mem_a"),
            name: "Plasma Membrane".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 20.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            spine: Spine {
                start: [0.0, 0.0],
                segments: vec![Segment {
                    c1: [20.0, 4.0],
                    c2: [40.0, -4.0],
                    end: [60.0, 0.0],
                }],
                closed: false,
            },
            thickness_mm: 5.0,
            head_radius_mm: 0.9,
            spacing_mm: 2.0,
            head: paint("slot1"),
            tail: paint("stroke"),
            docks: vec![],
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    add(
        &mut starter,
        SceneNode::Dna(ParametricDnaNode {
            id: id("dna_b"),
            name: "B-DNA".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0, 55.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            spine: Spine {
                start: [0.0, 0.0],
                segments: vec![Segment {
                    c1: [20.0, 0.0],
                    c2: [40.0, 0.0],
                    end: [60.0, 0.0],
                }],
                closed: false,
            },
            pitch_mm: 10.0,
            amplitude_mm: 3.0,
            phase_deg: 130.0,
            bp_per_turn: 10.5,
            rungs: true,
            strands: [paint("slot1"), paint("slot3")],
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let cont_wells: Vec<Well> = (0..96)
        .map(|k| {
            let v = crate::canon::round_dp((k as f64) / 95.0, 6);
            let h = oklab_lerp_hex(&low, &high, v);
            Well {
                value: Some(v),
                status: WellStatus::Ok,
                fill: Some(Paint::hex(&h)),
            }
        })
        .collect();
    add(
        &mut starter,
        SceneNode::Microplate(MicroplateNode {
            id: id("plate_c"),
            name: "Dose-Response 96-Well".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [95.0, 20.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            format: 96,
            width_mm: 72.0,
            wells: cont_wells,
            source_id: None,
            color_encoding: Some(MicroplateColorEncoding::Continuous),
            color_ramp: Some(ColorRamp {
                low: low.clone(),
                high: high.clone(),
                min: Some(0.0),
                max: Some(1.0),
            }),
            show_colorbar: None,
            units: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let r_starter = run(&starter);
    assert!(
        r_starter.errors.is_empty() && r_starter.warnings.is_empty(),
        "expected 0E 0W on Nature starter, got E={:?} W={:?}",
        r_starter.errors,
        r_starter.warnings
    );
    assert_eq!(r_starter.score, Some(100));
    assert_eq!(r_starter.status, GateStatus::Pass);

    // (b) Categorical Editorial slots 1 & 2 still block on FIG-004 / COLOR_PAIR.
    let mut cat_doc = clean_doc();
    cat_doc.theme = PaletteId::Editorial.theme();
    add(
        &mut cat_doc,
        shape("cat_a", 15.0, 35.0, 12.0, 10.0, Some("slot1"), None, 0.0),
    );
    add(
        &mut cat_doc,
        shape("cat_b", 40.0, 35.0, 12.0, 10.0, Some("slot2"), None, 0.0),
    );
    let r_cat = run(&cat_doc);
    assert!(has(&r_cat, Rule::Fig004, "COLOR_PAIR"));
    assert_eq!(r_cat.status, GateStatus::Blocked);

    // (c) Unsafe cross-panel shared legend (two shapes in separate panel frames sharing categorical slots 1 & 2) still blocks.
    let mut xpanel = FigSmithDocV1::new_empty(
        id("xpanel_legend"),
        "Cross-Panel Shared Legend",
        Preset::Nature2Col,
        90.0,
    );
    xpanel.theme = PaletteId::Editorial.theme();
    xpanel.nodes.insert(
        id("leg_a"),
        shape("leg_a", 10.0, 10.0, 10.0, 10.0, Some("slot1"), None, 0.0),
    );
    xpanel.nodes.insert(
        id("leg_b"),
        shape("leg_b", 10.0, 10.0, 10.0, 10.0, Some("slot2"), None, 0.0),
    );
    add(
        &mut xpanel,
        SceneNode::Group(GroupNode {
            id: id("panel_a"),
            name: "Panel a".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [5.0, 5.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            children: vec![id("leg_a")],
            panel: Some(Panel {
                frame: BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: 80.0,
                    h: 70.0,
                },
                letter: "a".into(),
                label_pt: 8.0,
                offset_mm: [1.5, 4.0],
            }),
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            clip_child_id: None,
            symbol_ref: None,
            repeat: None,
            boolean_op: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    add(
        &mut xpanel,
        SceneNode::Group(GroupNode {
            id: id("panel_b"),
            name: "Panel b".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [95.0, 5.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            children: vec![id("leg_b")],
            panel: Some(Panel {
                frame: BoxMm {
                    x: 0.0,
                    y: 0.0,
                    w: 80.0,
                    h: 70.0,
                },
                letter: "b".into(),
                label_pt: 8.0,
                offset_mm: [1.5, 4.0],
            }),
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            clip_child_id: None,
            symbol_ref: None,
            repeat: None,
            boolean_op: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let r_xpanel = run(&xpanel);
    assert!(has(&r_xpanel, Rule::Fig004, "COLOR_PAIR"));
    assert_eq!(r_xpanel.status, GateStatus::Blocked);

    // (d) Adjacent red/green wells still block on FIG-004 / RED_GREEN (even if continuous is declared).
    let mut rg_plate = clean_doc();
    let red = HexColor::new("#E01010").unwrap();
    let green = HexColor::new("#10C020").unwrap();
    let rg_wells: Vec<Well> = (0..6)
        .map(|k| Well {
            value: Some(if k == 0 { 0.0 } else { 1.0 }),
            status: WellStatus::Ok,
            fill: Some(Paint::hex(if k == 0 { &red } else { &green })),
        })
        .collect();
    add(
        &mut rg_plate,
        SceneNode::Microplate(MicroplateNode {
            id: id("rg_plate"),
            name: "RG Plate".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [20.0, 35.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            format: 6,
            width_mm: 40.0,
            wells: rg_wells,
            source_id: None,
            color_encoding: Some(MicroplateColorEncoding::Continuous),
            color_ramp: Some(ColorRamp {
                low: red,
                high: green,
                min: Some(0.0),
                max: Some(1.0),
            }),
            show_colorbar: None,
            units: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let r_rg = run(&rg_plate);
    assert!(has(&r_rg, Rule::Fig004, "RED_GREEN"));
    assert_eq!(r_rg.status, GateStatus::Blocked);

    // (e) Falsely declared colorEncoding: "continuous" plate with non-ramp fills (>1 RGB off) still blocks on COLOR_PAIR!
    let mut fake_cont = clean_doc();
    fake_cont.theme = PaletteId::Editorial.theme();
    let fake_wells: Vec<Well> = (0..6)
        .map(|k| Well {
            value: Some((k as f64) / 5.0),
            status: WellStatus::Ok,
            // Completely ignores the declared low->high OKLab ramp; uses colliding Editorial slot1/slot2!
            fill: Some(if k % 2 == 0 {
                paint("slot1")
            } else {
                paint("slot2")
            }),
        })
        .collect();
    add(
        &mut fake_cont,
        SceneNode::Microplate(MicroplateNode {
            id: id("fake_cont"),
            name: "Fake Continuous Plate".into(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [20.0, 35.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: false,
            flip_y: false,
            shadow: false,
            format: 6,
            width_mm: 40.0,
            wells: fake_wells,
            source_id: None,
            color_encoding: Some(MicroplateColorEncoding::Continuous),
            color_ramp: Some(ColorRamp {
                low,
                high,
                min: Some(0.0),
                max: Some(1.0),
            }),
            show_colorbar: None,
            units: None,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            visual_role: None,
            editorial_shader: None,
        }),
    );
    let r_fake = run(&fake_cont);
    assert!(has(&r_fake, Rule::Fig004, "COLOR_PAIR"));
    assert_eq!(r_fake.status, GateStatus::Blocked);
}

// ---------------------------------------------------------------------------------------------
// V2 Pixelology Craft backward-compatible design properties
// ---------------------------------------------------------------------------------------------

#[test]
fn v2_defaults_emit_zero_json_noise_and_roundtrip_legacy_files_byte_for_byte() {
    // 1. Legacy §9 empty fixture round-trips byte-for-byte.
    let empty = decode_plain(EMPTY_FIXTURE.as_bytes()).unwrap();
    let empty_out = String::from_utf8(encode_plain(&empty).unwrap()).unwrap();
    assert_eq!(empty_out, EMPTY_FIXTURE);

    // 2. All 11 node types with default V2 fields emit ZERO V2 keys in canonical JSON.
    let doc = all_types_doc();
    let encoded = String::from_utf8(encode_plain(&doc).unwrap()).unwrap();
    for forbidden in [
        "\"flipX\"",
        "\"flipY\"",
        "\"shadow\"",
        "\"strokeDash\"",
        "\"tintHex\"",
        "\"tintAmount\"",
        "\"bendMm\"",
        "\"badge\"",
        "\"showColorbar\"",
        "\"units\"",
        "\"guides\"",
        "\"cornerRadiusMm\"",
        "\"dash\"",
        "\"sides\"",
        "\"innerRadiusRatio\"",
    ] {
        assert!(
            !encoded.contains(forbidden),
            "default V2 key {forbidden} leaked into canonical JSON"
        );
    }
    let decoded = decode_plain(encoded.as_bytes()).unwrap();
    assert_eq!(decoded, doc);
    assert_eq!(encode_plain(&decoded).unwrap(), encoded.as_bytes());

    // 3. Real existing .figsmith templates in corpus/templates decode cleanly with zero
    //    schema drift and round-trip byte-for-byte once canonicalized!
    let tpl_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../corpus/templates");
    if tpl_dir.is_dir() {
        let mut checked = 0usize;
        for entry in std::fs::read_dir(&tpl_dir).unwrap() {
            let sub = entry.unwrap().path();
            if !sub.is_dir() {
                continue;
            }
            for file in std::fs::read_dir(&sub).unwrap() {
                let path = file.unwrap().path();
                if path.extension().and_then(|e| e.to_str()) == Some("figsmith") {
                    let raw = std::fs::read(&path).unwrap();
                    let parsed = decode_plain(&raw)
                        .unwrap_or_else(|e| panic!("failed to decode {}: {e:?}", path.display()));
                    let reencoded = encode_plain(&parsed).unwrap();
                    let canonical_raw = crate::canon::to_canonical_bytes(
                        &crate::canon::parse_strict(&raw).unwrap(),
                    )
                    .unwrap();
                    assert_eq!(
                        reencoded,
                        canonical_raw,
                        "legacy template {} changed keys/values on round-trip",
                        path.display()
                    );
                    let reparsed = decode_plain(&reencoded).unwrap();
                    assert_eq!(reparsed, parsed);
                    assert_eq!(
                        encode_plain(&reparsed).unwrap(),
                        reencoded,
                        "template {} failed idempotent canonical round-trip",
                        path.display()
                    );
                    checked += 1;
                }
            }
        }
        assert!(checked >= 51, "expected at least 51 .figsmith templates, got {checked}");
    }
}

#[test]
fn v2_posed_flip_and_shadow_roundtrip_and_lock_guard() {
    let mut doc = all_types_doc();
    let posed_ids = [
        "ic1", "mem1", "dna1", "plate1", "tube1", "t1", "s1", "p1", "g1",
    ];
    for nid in posed_ids {
        let node = doc.nodes.get_mut(nid).unwrap();
        assert!(!node.flip_x() && !node.flip_y() && !node.shadow());
        assert!(node.set_flip_x(true));
        assert!(node.set_flip_y(true));
        assert!(node.set_shadow(true));
        assert!(node.flip_x() && node.flip_y() && node.shadow());
    }
    // Non-posed nodes ignore flip/shadow setters and return false.
    assert!(!doc.nodes.get_mut("c1").unwrap().set_flip_x(true));
    assert!(!doc.nodes.get_mut("bar1").unwrap().set_shadow(true));

    let bytes = encode_plain(&doc).unwrap();
    let json_text = std::str::from_utf8(&bytes).unwrap();
    assert!(json_text.contains("\"flipX\": true"));
    assert!(json_text.contains("\"flipY\": true"));
    assert!(json_text.contains("\"shadow\": true"));

    let back = decode_plain(&bytes).unwrap();
    assert_eq!(back, doc);
    for nid in posed_ids {
        let node = &back.nodes[nid];
        assert!(node.flip_x() && node.flip_y() && node.shadow());
    }

    // Flipping a group that contains a locked child must be rejected with Locked.
    let mut d2 = doc_for(Preset::Nature2Col);
    let mut child = text("child", 2.0, 5.0, 7.0, "Locked");
    child.set_locked(true);
    d2.nodes.insert(id("child"), child);
    add(&mut d2, group("grp", 10.0, 10.0, &["child"], None));
    let mut sess = Session::open(d2).unwrap();
    let mut grp_flipped = sess.document().nodes["grp"].clone();
    grp_flipped.set_flip_x(true);
    let err = sess
        .apply(0, &[Edit::Put { node: grp_flipped }])
        .unwrap_err();
    assert_eq!(err.code, FailureCode::Locked);
}

#[test]
fn v2_shape_icon_connector_and_microplate_fields_roundtrip_and_validate() {
    let mut doc = all_types_doc();

    // ShapeNode::stroke_dash
    if let Some(SceneNode::Shape(s)) = doc.nodes.get_mut("s1") {
        s.stroke_dash = Some(StrokeDash::Dashed);
    }
    // IconNode::tint_hex & tint_amount
    if let Some(SceneNode::Icon(ic)) = doc.nodes.get_mut("ic1") {
        ic.tint_hex = Some("#4B93B2".into());
        ic.tint_amount = Some(0.2);
    }
    // ConnectorNode::kind (new SBGN variants), bend_mm & badge
    if let Some(SceneNode::Connector(c)) = doc.nodes.get_mut("c1") {
        c.kind = ConnectorKind::NecessaryStimulation;
        c.route = Route::Curve;
        c.bend_mm = Some(12.5);
        c.badge = Some("+P".into());
    }
    // MicroplateNode::show_colorbar & units
    if let Some(SceneNode::Microplate(m)) = doc.nodes.get_mut("plate1") {
        m.show_colorbar = Some(true);
        m.units = Some("% viability".into());
    }

    let bytes = encode_plain(&doc).unwrap();
    let text = std::str::from_utf8(&bytes).unwrap();
    assert!(text.contains("\"strokeDash\": \"dashed\""));
    assert!(text.contains("\"tintHex\": \"#4B93B2\""));
    assert!(text.contains("\"tintAmount\": 0.2"));
    assert!(text.contains("\"kind\": \"necessary_stimulation\""));
    assert!(text.contains("\"bendMm\": 12.5"));
    assert!(text.contains("\"badge\": \"+P\""));
    assert!(text.contains("\"showColorbar\": true"));
    assert!(text.contains("\"units\": \"% viability\""));
    assert_eq!(decode_plain(&bytes).unwrap(), doc);

    // Check all 3 StrokeDash values and all 9 ConnectorKind variants serialize & parse cleanly.
    for (dash, wire) in [
        (StrokeDash::Solid, "solid"),
        (StrokeDash::Dashed, "dashed"),
        (StrokeDash::Dotted, "dotted"),
    ] {
        assert_eq!(dash.as_str(), wire);
        assert_eq!(StrokeDash::parse(wire), Some(dash));
    }
    assert_eq!(ConnectorKind::ALL.len(), 9);
    for (kind, wire) in [
        (ConnectorKind::Stimulation, "stimulation"),
        (ConnectorKind::Modulation, "modulation"),
        (ConnectorKind::NecessaryStimulation, "necessary_stimulation"),
    ] {
        assert_eq!(kind.as_str(), wire);
        assert_eq!(ConnectorKind::parse(wire), Some(kind));
        let mut d = doc.clone();
        if let Some(SceneNode::Connector(c)) = d.nodes.get_mut("c1") {
            c.kind = kind;
        }
        let enc = encode_plain(&d).unwrap();
        assert_eq!(decode_plain(&enc).unwrap(), d);
    }

    // Curved connector bend_mm modifies the computed cubic control points relative to Auto (None).
    let tree = SceneTree::build(&doc).unwrap();
    let g_bent = SceneGeometry::build(&doc, &tree, &HeuristicTextMetrics::default());
    let mut doc_auto = doc.clone();
    if let Some(SceneNode::Connector(c)) = doc_auto.nodes.get_mut("c1") {
        c.bend_mm = None;
    }
    let g_auto = SceneGeometry::build(
        &doc_auto,
        &SceneTree::build(&doc_auto).unwrap(),
        &HeuristicTextMetrics::default(),
    );
    assert_eq!(g_bent.routes["c1"].len(), 4);
    assert_ne!(g_bent.routes["c1"], g_auto.routes["c1"]);

    // Negative validation cases:
    // 1. Invalid tintHex
    for bad_hex in ["red", "#FFF", "4B93B2", "#GGGGGG", ""] {
        let mut d = doc.clone();
        if let Some(SceneNode::Icon(ic)) = d.nodes.get_mut("ic1") {
            ic.tint_hex = Some(bad_hex.into());
        }
        let err = validate(&d).unwrap_err();
        assert_eq!(err.pointer, "/nodes/ic1/tintHex");
    }
    // 2. Invalid tintAmount (outside 0.0..=0.25 or non-finite)
    for bad_amt in [-0.01, 0.251, 1.0, f64::NAN, f64::INFINITY] {
        let mut d = doc.clone();
        if let Some(SceneNode::Icon(ic)) = d.nodes.get_mut("ic1") {
            ic.tint_amount = Some(bad_amt);
        }
        let err = validate(&d).unwrap_err();
        assert_eq!(err.pointer, "/nodes/ic1/tintAmount");
    }
    // Boundary tintAmount 0.0 and 0.25 are valid.
    for ok_amt in [0.0, 0.25] {
        let mut d = doc.clone();
        if let Some(SceneNode::Icon(ic)) = d.nodes.get_mut("ic1") {
            ic.tint_amount = Some(ok_amt);
        }
        assert!(validate(&d).is_ok());
    }
    // 3. Invalid bendMm (outside -120.0..=120.0 or non-finite)
    for bad_bend in [-120.1, 120.1, f64::NAN, f64::NEG_INFINITY] {
        let mut d = doc.clone();
        if let Some(SceneNode::Connector(c)) = d.nodes.get_mut("c1") {
            c.bend_mm = Some(bad_bend);
        }
        let err = validate(&d).unwrap_err();
        assert_eq!(err.pointer, "/nodes/c1/bendMm");
    }
    for ok_bend in [-120.0, 0.0, 120.0] {
        let mut d = doc.clone();
        if let Some(SceneNode::Connector(c)) = d.nodes.get_mut("c1") {
            c.bend_mm = Some(ok_bend);
        }
        assert!(validate(&d).is_ok());
    }
    // 4. Invalid badge (>24 chars or control char)
    for bad_badge in ["1234567890123456789012345", "+P\nline2"] {
        let mut d = doc.clone();
        if let Some(SceneNode::Connector(c)) = d.nodes.get_mut("c1") {
            c.badge = Some(bad_badge.into());
        }
        let err = validate(&d).unwrap_err();
        assert_eq!(err.pointer, "/nodes/c1/badge");
    }
    // Exact 24-char badge is valid.
    {
        let mut d = doc.clone();
        if let Some(SceneNode::Connector(c)) = d.nodes.get_mut("c1") {
            c.badge = Some("123456789012345678901234".into());
        }
        assert!(validate(&d).is_ok());
    }
    // 5. Invalid microplate units (>64 chars or control char)
    {
        let mut d = doc.clone();
        if let Some(SceneNode::Microplate(m)) = d.nodes.get_mut("plate1") {
            m.units = Some("x".repeat(65));
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/plate1/units");
    }
    // 6. Invalid strokeDash literal in JSON rejected by strict closed decoder.
    let bad_dash = text.replacen("\"strokeDash\": \"dashed\"", "\"strokeDash\": \"wavy\"", 1);
    assert!(decode_plain(bad_dash.as_bytes()).is_err());
}

// ---------------------------------------------------------------------------------------------
// Pro Vector Path AST, Extended Shapes/Brushes & Artboard Guides
// ---------------------------------------------------------------------------------------------

fn sample_vector_path(i: &str) -> SceneNode {
    SceneNode::VectorPath(VectorPathNode {
        id: id(i),
        name: "Membrane Curve".into(),
        visible: true,
        locked: false,
        opacity: 1.0,
        credit_ids: vec![],
        origin_mm: [12.5, 20.0],
        rotation_deg: 0.0,
        scale: 1.0,
        flip_x: false,
        flip_y: false,
        shadow: false,
        anchors: vec![
            PathAnchor {
                x: 0.0,
                y: 0.0,
                in_x: None,
                in_y: None,
                out_x: Some(10.0),
                out_y: Some(-12.0),
                smooth: Some(true),
            },
            PathAnchor {
                x: 30.0,
                y: 0.0,
                in_x: Some(20.0),
                in_y: Some(-12.0),
                out_x: None,
                out_y: None,
                smooth: Some(false),
            },
        ],
        closed: false,
        fill: None,
        stroke: Some(paint("stroke")),
        stroke_pt: 1.25,
        dash: Some(vec![3.0, 1.5]),
        line_cap: Some(PathLineCap::Round),
        line_join: Some(PathLineJoin::Round),
        marker_start: Some(StrokeMarker::Circle),
        marker_end: Some(StrokeMarker::Arrow),
        blend_mode: None,
        scale_x: None,
        scale_y: None,
        skew_x_deg: None,
        skew_y_deg: None,
        fill_gradient: None,
        fill_pattern: None,
        extra_strokes: None,
        subpaths: None,
        fill_rule: None,
        width_profile: None,
        nib_angle_deg: None,
        visual_role: None,
        editorial_shader: None,
    })
}

#[test]
fn vector_path_serialization_roundtrip_bounds_and_session_commands() {
    let mut doc = doc_for(Preset::Nature2Col);
    add(&mut doc, sample_vector_path("vp1"));

    let bytes = encode_plain(&doc).unwrap();
    let text = std::str::from_utf8(&bytes).unwrap();
    assert!(text.contains("\"type\": \"vector_path\""));
    assert!(text.contains("\"lineCap\": \"round\""));
    assert!(text.contains("\"lineJoin\": \"round\""));
    assert!(text.contains("\"markerStart\": \"circle\""));
    assert!(text.contains("\"markerEnd\": \"arrow\""));
    assert!(text.contains("\"outX\": 10"));
    assert!(text.contains("\"outY\": -12"));
    assert!(text.contains("\"smooth\": true"));
    // Default flipX / flipY omitted.
    assert!(!text.contains("\"flipX\""));
    assert!(!text.contains("\"flipY\""));

    let decoded = decode_plain(&bytes).unwrap();
    assert_eq!(decoded, doc);
    assert_eq!(encode_plain(&decoded).unwrap(), bytes);

    // Tight analytical cubic Bézier bounds: symmetric arch with c1=(10,-12), c2=(20,-12)
    // reaches y = 0.75 * (-12) = -9.0 at t = 0.5, NOT -12.0 (control hull) and NOT 0.0 (anchors).
    let tree = SceneTree::build(&doc).unwrap();
    let geom = SceneGeometry::build(&doc, &tree, &HeuristicTextMetrics::default());
    let b = geom.bounds["vp1"];
    assert!((b.x - 12.5).abs() < 1e-6);
    assert!((b.y - (20.0 - 9.0)).abs() < 1e-6);
    assert!((b.w - 30.0).abs() < 1e-6);
    assert!((b.h - 9.0).abs() < 1e-6);

    // Session update_vector_path canonicalizes >3dp coordinates and supports undo/redo.
    let mut sess = Session::open(doc).unwrap();
    let new_anchors = vec![
        PathAnchor {
            x: -0.0,
            y: 1.23456,
            in_x: None,
            in_y: None,
            out_x: Some(5.5555),
            out_y: Some(-2.2224),
            smooth: Some(true),
        },
        PathAnchor {
            x: 19.9996,
            y: 10.0004,
            in_x: Some(15.0),
            in_y: Some(8.0),
            out_x: None,
            out_y: None,
            smooth: None,
        },
        PathAnchor {
            x: 10.0,
            y: 20.0,
            in_x: None,
            in_y: None,
            out_x: None,
            out_y: None,
            smooth: None,
        },
    ];
    let ch = sess
        .update_vector_path(0, &id("vp1"), new_anchors, Some(true))
        .unwrap();
    assert_eq!(ch.ids, vec![id("vp1")]);
    assert_eq!(sess.rev(), 1);
    if let SceneNode::VectorPath(vp) = &sess.document().nodes["vp1"] {
        assert!(vp.closed);
        assert_eq!(vp.anchors[0].x, 0.0);
        assert!(!vp.anchors[0].x.is_sign_negative());
        assert_eq!(vp.anchors[0].y, 1.235);
        assert_eq!(vp.anchors[0].out_x, Some(5.556));
        assert_eq!(vp.anchors[0].out_y, Some(-2.222));
        assert_eq!(vp.anchors[1].x, 20.0);
        assert_eq!(vp.anchors[1].y, 10.0);
    } else {
        panic!("expected VectorPath");
    }
    // Move + flip + undo/redo work seamlessly on VectorPath.
    sess.move_nodes(1, &[id("vp1")], [2.5, -1.5]).unwrap();
    assert_eq!(sess.document().nodes["vp1"].pose().unwrap().origin_mm, [15.0, 18.5]);
    sess.undo(2).unwrap();
    assert_eq!(sess.document().nodes["vp1"].pose().unwrap().origin_mm, [12.5, 20.0]);
    sess.redo(3).unwrap();
    assert_eq!(sess.document().nodes["vp1"].pose().unwrap().origin_mm, [15.0, 18.5]);
}

#[test]
fn vector_path_validation_rejects_degenerate_and_out_of_precision_paths() {
    let mut base = doc_for(Preset::Nature2Col);
    add(&mut base, sample_vector_path("vp1"));
    assert!(validate(&base).is_ok());

    // < 2 anchors rejected.
    {
        let mut d = base.clone();
        if let Some(SceneNode::VectorPath(vp)) = d.nodes.get_mut("vp1") {
            vp.anchors.truncate(1);
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/vp1/anchors");
    }
    // > 3 decimal places on anchor coordinate or handle rejected.
    {
        let mut d = base.clone();
        if let Some(SceneNode::VectorPath(vp)) = d.nodes.get_mut("vp1") {
            vp.anchors[0].x = 1.2345;
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/vp1/anchors/0/x");
    }
    {
        let mut d = base.clone();
        if let Some(SceneNode::VectorPath(vp)) = d.nodes.get_mut("vp1") {
            vp.anchors[0].out_y = Some(-3.24159);
        }
        assert_eq!(
            validate(&d).unwrap_err().pointer,
            "/nodes/vp1/anchors/0/outY"
        );
    }
    // Neither fill nor visible stroke rejected.
    {
        let mut d = base.clone();
        if let Some(SceneNode::VectorPath(vp)) = d.nodes.get_mut("vp1") {
            vp.fill = None;
            vp.stroke = None;
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/vp1/stroke");
    }
    // Empty or all-zero dash rejected.
    {
        let mut d = base.clone();
        if let Some(SceneNode::VectorPath(vp)) = d.nodes.get_mut("vp1") {
            vp.dash = Some(vec![]);
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/vp1/dash");
    }
    {
        let mut d = base.clone();
        if let Some(SceneNode::VectorPath(vp)) = d.nodes.get_mut("vp1") {
            vp.dash = Some(vec![0.0, 0.0]);
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/vp1/dash");
    }
    // All marker/cap/join enum literals parse cleanly.
    for m in StrokeMarker::ALL {
        assert_eq!(StrokeMarker::parse(m.as_str()), Some(*m));
    }
    for c in PathLineCap::ALL {
        assert_eq!(PathLineCap::parse(c.as_str()), Some(*c));
    }
    for j in PathLineJoin::ALL {
        assert_eq!(PathLineJoin::parse(j.as_str()), Some(*j));
    }
}

#[test]
fn extended_shape_brush_kinds_and_optional_fields_roundtrip_and_validate() {
    let mut doc = doc_for(Preset::Nature2Col);
    for (idx, (kind, sides, ratio, cr)) in [
        (BrushKind::Polygon, Some(6), None, Some(1.5)),
        (BrushKind::Star, Some(5), Some(0.45), None),
        (BrushKind::Callout, None, None, Some(2.0)),
        (BrushKind::Bracket, None, None, None),
    ]
    .into_iter()
    .enumerate()
    {
        let nid = format!("sh_{idx}");
        let node: BrushNode = ShapeNode {
            id: id(&nid),
            name: nid.clone(),
            visible: true,
            locked: false,
            opacity: 1.0,
            credit_ids: vec![],
            origin_mm: [10.0 + idx as f64 * 25.0, 20.0],
            rotation_deg: 0.0,
            scale: 1.0,
            flip_x: idx % 2 == 1,
            flip_y: idx == 3,
            shadow: false,
            kind,
            width_mm: 20.0,
            height_mm: 16.0,
            radius_mm: if kind == BrushKind::Callout { 2.0 } else { 0.0 },
            fill: if kind == BrushKind::Bracket {
                None
            } else {
                Some(paint("slot1"))
            },
            stroke: Some(paint("stroke")),
            stroke_pt: 1.0,
            stroke_dash: None,
            corner_radius_mm: cr,
            dash: if idx == 0 { Some(vec![2.0, 1.0]) } else { None },
            sides,
            inner_radius_ratio: ratio,
            blend_mode: None,
            scale_x: None,
            scale_y: None,
            skew_x_deg: None,
            skew_y_deg: None,
            fill_gradient: None,
            fill_pattern: None,
            extra_strokes: None,
            visual_role: None,
            editorial_shader: None,
        };
        add(&mut doc, SceneNode::Shape(node));
    }

    let bytes = encode_plain(&doc).unwrap();
    let text = std::str::from_utf8(&bytes).unwrap();
    for needle in [
        "\"kind\": \"polygon\"",
        "\"kind\": \"star\"",
        "\"kind\": \"callout\"",
        "\"kind\": \"bracket\"",
        "\"cornerRadiusMm\": 1.5",
        "\"sides\": 6",
        "\"innerRadiusRatio\": 0.45",
        "\"flipX\": true",
        "\"flipY\": true",
    ] {
        assert!(text.contains(needle), "missing {needle}");
    }
    let decoded = decode_plain(&bytes).unwrap();
    assert_eq!(decoded, doc);
    assert_eq!(encode_plain(&decoded).unwrap(), bytes);

    // Negative validations: sides out of range, innerRadiusRatio out of (0,1), cornerRadiusMm > min/2.
    {
        let mut d = doc.clone();
        if let Some(SceneNode::Shape(s)) = d.nodes.get_mut("sh_0") {
            s.sides = Some(2);
        }
        assert_eq!(validate(&d).unwrap_err().pointer, "/nodes/sh_0/sides");
    }
    {
        let mut d = doc.clone();
        if let Some(SceneNode::Shape(s)) = d.nodes.get_mut("sh_1") {
            s.inner_radius_ratio = Some(1.0);
        }
        assert_eq!(
            validate(&d).unwrap_err().pointer,
            "/nodes/sh_1/innerRadiusRatio"
        );
    }
    {
        let mut d = doc.clone();
        if let Some(SceneNode::Shape(s)) = d.nodes.get_mut("sh_0") {
            s.corner_radius_mm = Some(9.0); // > 16.0 / 2.0
        }
        assert_eq!(
            validate(&d).unwrap_err().pointer,
            "/nodes/sh_0/cornerRadiusMm"
        );
    }
}

#[test]
fn artboard_guides_roundtrip_canonical_rounding_and_validation() {
    let doc = FigSmithDocV1::new_empty(id("fig1"), "Figure 1", Preset::Nature2Col, 135.0);
    // Empty guides emit zero JSON noise and stay byte-exact with EMPTY_FIXTURE.
    assert_eq!(
        String::from_utf8(encode_plain(&doc).unwrap()).unwrap(),
        EMPTY_FIXTURE
    );

    let mut sess = Session::open(doc).unwrap();
    sess.set_guides(
        0,
        vec![
            ArtboardGuide {
                id: id("g_v1"),
                axis: ArtboardGuideAxis::X,
                pos_mm: 91.5004,
            },
            ArtboardGuide {
                id: id("g_h1"),
                axis: ArtboardGuideAxis::Y,
                pos_mm: -0.0,
            },
        ],
    )
    .unwrap();
    assert_eq!(sess.rev(), 1);
    assert_eq!(sess.document().artboard.guides.len(), 2);
    assert_eq!(sess.document().artboard.guides[0].pos_mm, 91.5);
    assert_eq!(sess.document().artboard.guides[1].pos_mm, 0.0);

    let bytes = encode_plain(sess.document()).unwrap();
    let text = std::str::from_utf8(&bytes).unwrap();
    assert!(text.contains("\"guides\": ["));
    assert!(text.contains("\"axis\": \"x\""));
    assert!(text.contains("\"axis\": \"y\""));
    assert!(text.contains("\"posMm\": 91.5"));
    assert_eq!(decode_plain(&bytes).unwrap(), *sess.document());
    assert_eq!(encode_plain(&decode_plain(&bytes).unwrap()).unwrap(), bytes);

    // Undo restores empty guides and byte-exact EMPTY_FIXTURE.
    sess.undo(1).unwrap();
    assert!(sess.document().artboard.guides.is_empty());
    assert_eq!(
        String::from_utf8(encode_plain(sess.document()).unwrap()).unwrap(),
        EMPTY_FIXTURE
    );

    // Duplicate guide ID rejected.
    let mut bad = sess.document().clone();
    bad.artboard.guides = vec![
        ArtboardGuide {
            id: id("dup"),
            axis: ArtboardGuideAxis::X,
            pos_mm: 10.0,
        },
        ArtboardGuide {
            id: id("dup"),
            axis: ArtboardGuideAxis::Y,
            pos_mm: 20.0,
        },
    ];
    assert_eq!(validate(&bad).unwrap_err().pointer, "/artboard/guides/1/id");

    // > 3 dp guide position rejected.
    bad.artboard.guides[1].id = id("ok2");
    bad.artboard.guides[1].pos_mm = 20.1234;
    assert_eq!(
        validate(&bad).unwrap_err().pointer,
        "/artboard/guides/1/posMm"
    );
}

#[test]
fn canonical_rounding_helpers_normalize_coords_and_anchors() {
    use crate::canon::{
        canonicalize_artboard_guide, canonicalize_path_anchor, round_mm, round_pt, round_unit,
    };
    assert_eq!(round_mm(-0.0), 0.0);
    assert!(!round_mm(-0.0).is_sign_negative());
    assert_eq!(round_mm(12.3456), 12.346);
    assert_eq!(round_pt(0.7505), 0.751);
    assert_eq!(round_unit(0.1234567), 0.123457);

    let mut a = PathAnchor {
        x: 1.0006,
        y: -0.0,
        in_x: Some(-2.3456),
        in_y: Some(0.0004),
        out_x: Some(4.5555),
        out_y: None,
        smooth: Some(true),
    };
    canonicalize_path_anchor(&mut a);
    assert_eq!(a.x, 1.001);
    assert_eq!(a.y, 0.0);
    assert_eq!(a.in_x, Some(-2.346));
    assert_eq!(a.in_y, Some(0.0));
    assert_eq!(a.out_x, Some(4.556));
    assert_eq!(a.out_y, None);

    let mut g = ArtboardGuide {
        id: id("g1"),
        axis: ArtboardGuideAxis::X,
        pos_mm: 45.6789,
    };
    canonicalize_artboard_guide(&mut g);
    assert_eq!(g.pos_mm, 45.679);
}
