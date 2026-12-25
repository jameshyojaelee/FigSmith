//! Pro Illustrator fields: validation, canonical round trips, instance expansion, geometry,
//! editing and auditing. Rendering is probed by the WASM and CLI suites on the same scenes.

use serde_json::{json, Value};

use crate::auditor::*;
use crate::commands::{Edit, Session};
use crate::error::{Failure, FailureCode};
use crate::instances::{expand, MAX_EXPANDED_NODES};
use crate::io::{decode_plain, encode_plain};
use crate::pro_fixtures::{self as pro, cases, group, path, rect, scene, shape, text};
use crate::schema::*;
use crate::spatial::*;

fn decode(v: &Value) -> Result<FigSmithDocV1, Failure> {
    decode_plain(serde_json::to_string(v).unwrap().as_bytes())
}

fn ok(v: &Value) -> FigSmithDocV1 {
    decode(v).unwrap_or_else(|e| panic!("{e}"))
}

fn geometry(doc: &FigSmithDocV1) -> SceneGeometry {
    let tree = SceneTree::build(doc).unwrap();
    SceneGeometry::build(doc, &tree, &HeuristicTextMetrics::default())
}

fn near(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-6, "{a} vs {b}");
}

/// One document that uses every new field.
fn everything() -> Value {
    let paint = json!({
        "blendMode": "multiply",
        "scaleX": 1.5, "scaleY": 0.5, "skewXDeg": 10, "skewYDeg": -10,
        "fillGradient": {"kind": "radial", "cx": 0.4, "cy": 0.4, "fx": 0.3, "fy": 0.3, "r": 0.8,
            "stops": [{"offset": 0, "color": "slot1", "opacity": 0.5}, {"offset": 1, "color": "stroke"}]},
        "fillPattern": {"kind": "crosshatch", "color": "slot2", "background": null, "spacingMm": 2,
            "strokePt": 0.5},
        "extraStrokes": [{"stroke": "#FFFFFF", "strokePt": 3, "dash": [1, 2], "opacity": 0.5,
            "underFill": true}]
    });
    let mut doc = pro::panel_case(&"a".repeat(64), 10, 200).doc;
    let extra = scene(
        vec![
            rect("s", [10.0, 60.0, 10.0, 10.0], "#FF0000", paint),
            path("p", &[[20.0, 60.0], [60.0, 60.0], [60.0, 80.0]], true, json!({
                "fillRule": "evenodd",
                "fillGradient": {"kind": "linear", "angleDeg": 360,
                    "stops": [{"offset": 0, "color": "#FF0000"}, {"offset": 0, "color": "#0000FF"}]},
                "subpaths": [{"anchors": pro::anchors(&[[30.0, 62.0], [40.0, 62.0]]), "closed": false}]})),
            text("t", 0.0, 0.0, "curved", 8.0, json!({
                "fontFamily": "STIX Two Math", "lineHeight": 1.5, "letterSpacingEm": 0.1,
                "pathId": "p", "pathOffset": 0.25, "haloHex": "#FFFFFF", "haloPt": 2,
                "outlined": true})),
            text("w", 70.0, 60.0, "wrapped words", 8.0, json!({"boxWidthMm": 12})),
            shape("mask", "ellipse", [0.0, 0.0, 20.0, 20.0], json!("#FF0000"), json!({})),
            rect("art", [0.0, 0.0, 20.0, 20.0], "#00FF00", json!({})),
            group("g", 90.0, 60.0, &["mask", "art"], json!({
                "clipChildId": "mask", "symbolRef": "sym",
                "repeat": {"kind": "grid", "rows": 1, "cols": 2, "gapXMm": 25, "gapYMm": -1}})),
            group("ring", 60.0, 80.0, &[], json!({"symbolRef": "sym", "repeat": {
                "kind": "radial", "count": 3, "radiusMm": 5, "startAngleDeg": -90,
                "rotateItems": false}})),
            group("rail", 0.0, 0.0, &[], json!({"symbolRef": "sym", "repeat": {
                "kind": "path", "pathId": "p", "count": 2, "alignTangent": false}})),
        ],
        json!({
            "artboards": [{"id": "ab2", "name": "Graphical abstract", "preset": "nature-1col",
                "originMm": [200, 0], "widthMm": 89, "heightMm": 60, "bleedMm": 0,
                "backgroundHex": "#0F172A", "guides": [{"id": "gd", "axis": "x", "posMm": 10}]}],
            "symbols": {"sym": {"id": "sym", "name": "Dot", "widthMm": 4, "heightMm": 4,
                "rootIds": ["dot"],
                "nodes": {"dot": rect("dot", [0.0, 0.0, 4.0, 4.0], "#0000FF", json!({}))}}}
        }),
    );
    let mut roots = doc["layers"][0]["roots"].as_array().unwrap().clone();
    roots.extend(extra["layers"][0]["roots"].as_array().unwrap().clone());
    doc = pro::merge(doc, extra);
    doc["layers"][0]["roots"] = json!(roots);
    doc
}

fn set(doc: &mut Value, ptr: &str, v: Value) {
    let (parent, key) = ptr.rsplit_once('/').unwrap();
    let at = doc.pointer_mut(parent).unwrap_or_else(|| panic!("no {parent}"));
    match at {
        Value::Array(a) => a[key.parse::<usize>().unwrap()] = v,
        Value::Object(o) => {
            o.insert(key.into(), v);
        }
        _ => panic!("{parent} is a leaf"),
    }
}

fn with(ptr: &str, v: Value) -> Value {
    let mut d = everything();
    set(&mut d, ptr, v);
    d
}

#[test]
fn every_scene_validates_and_round_trips_canonically() {
    let scenes = cases().into_iter().map(|c| c.doc).chain([everything()]);
    for v in scenes {
        let doc = ok(&v);
        let bytes = encode_plain(&doc).unwrap();
        let again = decode_plain(&bytes).unwrap();
        assert_eq!(doc, again);
        assert_eq!(bytes, encode_plain(&again).unwrap());
        // Nothing was dropped, defaulted or renamed on the way through the typed model.
        let back: Value = serde_json::from_slice(&bytes).unwrap();
        assert_eq!(normalize(back), normalize(v));
    }
}

/// Integral floats and integers compare equal.
fn normalize(v: Value) -> Value {
    match v {
        Value::Number(n) => json!(n.as_f64().unwrap()),
        Value::Array(a) => a.into_iter().map(normalize).collect(),
        Value::Object(o) => Value::Object(o.into_iter().map(|(k, v)| (k, normalize(v))).collect()),
        v => v,
    }
}

#[test]
fn v1_documents_gain_no_keys() {
    let v1 = scene(
        vec![
            rect("a", [1.0, 1.0, 5.0, 5.0], "#FF0000", json!({})),
            path("b", &[[1.0, 1.0], [5.0, 5.0]], false, json!({})),
            text("c", 1.0, 20.0, "x", 8.0, json!({})),
            group("d", 0.0, 0.0, &["a"], json!({})),
        ],
        json!({}),
    );
    let doc = ok(&v1);
    let back: Value = serde_json::from_slice(&encode_plain(&doc).unwrap()).unwrap();
    assert_eq!(normalize(back), normalize(v1));
    assert!(expand(&doc).unwrap().is_none());
    assert!(geometry(&doc).expanded.is_none());
}

#[test]
fn bounds_are_inclusive() {
    for (ptr, v) in [
        ("/nodes/s/skewXDeg", json!(80)),
        ("/nodes/s/skewYDeg", json!(-80)),
        ("/nodes/s/scaleX", json!(1000)),
        ("/nodes/s/scaleY", json!(0.000001)),
        ("/nodes/s/fillPattern/spacingMm", json!(20)),
        ("/nodes/s/extraStrokes", json!([])),
        ("/nodes/s/extraStrokes/0/dash", json!([])),
        ("/nodes/s/fillGradient/r", json!(1)),
        ("/nodes/p/fillGradient/angleDeg", json!(-180)),
        ("/nodes/p/subpaths", json!([])),
        ("/nodes/t/lineHeight", json!(0.8)),
        ("/nodes/t/lineHeight", json!(3)),
        ("/nodes/t/letterSpacingEm", json!(-0.2)),
        ("/nodes/t/letterSpacingEm", json!(1)),
        ("/nodes/t/pathOffset", json!(1)),
        ("/nodes/t/pathId", json!("s")),
        ("/nodes/inset/cropRect", json!({"x": 0.5, "y": 0, "w": 0.5001, "h": 1})),
        ("/nodes/round/clipRadiusMm", json!(0)),
        ("/nodes/ring/repeat/count", json!(64)),
        ("/nodes/ring/repeat/radiusMm", json!(0)),
        ("/nodes/ring/repeat/startAngleDeg", json!(360)),
        ("/artboards/0/guides", json!([])),
    ] {
        decode(&with(ptr, v)).unwrap_or_else(|e| panic!("{ptr}: {e}"));
    }
}

#[test]
fn invalid_values_are_rejected_at_their_pointer() {
    let stop = |o: f64| json!({"offset": o, "color": "#FF0000"});
    let many = |n: usize| -> Value { (0..n).map(|_| stop(0.5)).collect() };
    let strokes = |n: usize| -> Value {
        (0..n).map(|_| json!({"stroke": "#FF0000", "strokePt": 1})).collect()
    };
    let dash = |n: usize| -> Value { (0..n).map(|_| json!(1)).collect() };
    let sub = json!({"anchors": pro::anchors(&[[0.0, 0.0], [1.0, 1.0]]), "closed": false});
    let subs: Value = (0..65).map(|_| sub.clone()).collect();
    for (ptr, v, at) in [
        ("/nodes/s/scaleX", json!(0), ""),
        ("/nodes/s/scaleX", json!(-1), ""),
        ("/nodes/s/scaleY", json!(1000.5), ""),
        ("/nodes/s/skewXDeg", json!(80.001), ""),
        ("/nodes/s/skewYDeg", json!(-81), ""),
        ("/nodes/s/skewYDeg", json!(1.0001), ""),
        ("/nodes/s/fillGradient/cx", json!(1.1), ""),
        ("/nodes/s/fillGradient/fy", json!(-0.1), ""),
        ("/nodes/s/fillGradient/r", json!(0), ""),
        ("/nodes/s/fillGradient/stops", many(1), ""),
        ("/nodes/s/fillGradient/stops", many(17), ""),
        ("/nodes/s/fillGradient/stops", json!([stop(0.6), stop(0.5)]), "/1/offset"),
        ("/nodes/s/fillGradient/stops/0/opacity", json!(2), ""),
        ("/nodes/p/fillGradient/angleDeg", json!(360.5), ""),
        ("/nodes/p/fillGradient/angleDeg", json!(-181), ""),
        ("/nodes/s/fillPattern/spacingMm", json!(0), ""),
        ("/nodes/s/fillPattern/spacingMm", json!(20.001), ""),
        ("/nodes/s/fillPattern/strokePt", json!(0), ""),
        ("/nodes/s/extraStrokes", strokes(9), ""),
        ("/nodes/s/extraStrokes/0/strokePt", json!(0), ""),
        ("/nodes/s/extraStrokes/0/opacity", json!(1.5), ""),
        ("/nodes/s/extraStrokes/0/dash", dash(17), ""),
        ("/nodes/s/extraStrokes/0/dash", json!([1, 0]), "/1"),
        ("/nodes/p/subpaths", subs, ""),
        ("/nodes/p/subpaths/0/anchors", json!([{"x": 0, "y": 0}]), ""),
        ("/nodes/p/subpaths/0/anchors/1/x", json!(0.0001), ""),
        ("/nodes/t/fontFamily", json!(""), ""),
        ("/nodes/t/fontFamily", json!("x\"onload="), ""),
        ("/nodes/t/fontFamily", json!("x".repeat(65)), ""),
        ("/nodes/t/lineHeight", json!(0.79), ""),
        ("/nodes/t/lineHeight", json!(3.01), ""),
        ("/nodes/t/letterSpacingEm", json!(-0.21), ""),
        ("/nodes/t/letterSpacingEm", json!(1.01), ""),
        ("/nodes/t/pathOffset", json!(1.01), ""),
        ("/nodes/t/pathId", json!("nope"), ""),
        ("/nodes/t/pathId", json!("w"), ""),
        ("/nodes/t/haloPt", json!(0), ""),
        ("/nodes/w/boxWidthMm", json!(0), ""),
        ("/nodes/w/boxWidthMm", json!(-5), ""),
        ("/nodes/inset/cropRect/w", json!(0), ""),
        ("/nodes/inset/cropRect", json!({"x": 0.6, "y": 0, "w": 0.5, "h": 1}), "/w"),
        ("/nodes/inset/cropRect", json!({"x": 0, "y": 0.6, "w": 1, "h": 0.5}), "/h"),
        ("/nodes/round/clipRadiusMm", json!(-1), ""),
        ("/nodes/inset/zoomSource/panelId", json!("s"), ""),
        ("/nodes/inset/zoomSource/panelId", json!("nope"), ""),
        ("/nodes/inset/zoomSource/strokePt", json!(0), ""),
        ("/nodes/inset/zoomSource/rectNorm/h", json!(1.2), ""),
        ("/nodes/g/clipChildId", json!("s"), ""),
        ("/nodes/g/clipChildId", json!("nope"), ""),
        ("/nodes/frame/clipChildId", json!("src"), ""),
        ("/nodes/g/symbolRef", json!("nope"), ""),
        ("/nodes/ring/repeat/count", json!(1), ""),
        ("/nodes/ring/repeat/count", json!(65), ""),
        ("/nodes/ring/repeat/radiusMm", json!(-1), ""),
        ("/nodes/ring/repeat/startAngleDeg", json!(-181), ""),
        ("/nodes/g/repeat/rows", json!(0), ""),
        ("/nodes/g/repeat/cols", json!(33), ""),
        ("/nodes/g/repeat/gapXMm", json!(1000.5), ""),
        ("/nodes/rail/repeat/pathId", json!("t"), ""),
        ("/nodes/rail/repeat/count", json!(1), ""),
        ("/artboards/0/widthMm", json!(0), ""),
        ("/artboards/0/bleedMm", json!(-1), ""),
        ("/artboards/0/name", json!("a\nb"), ""),
        ("/symbols/sym/id", json!("other"), ""),
        ("/symbols/sym/widthMm", json!(0), ""),
        ("/symbols/sym/nodes/dot/widthMm", json!(-1), ""),
        ("/symbols/sym/rootIds", json!([]), "!/symbols/sym/nodes/dot"),
        ("/symbols/sym/rootIds", json!(["dot", "nope"]), "/1"),
    ] {
        let e = decode(&with(ptr, v.clone())).expect_err(ptr);
        let want = match at.strip_prefix('!') {
            Some(p) => p.to_owned(),
            None => format!("{ptr}{at}"),
        };
        assert_eq!((e.code, e.pointer), (FailureCode::InvalidInput, want), "{ptr} = {v}");
    }
    for (x, y, valid) in [(45, 45, false), (-80, -80, false), (43, 45, true), (80, -80, true)] {
        let mut lean = everything();
        set(&mut lean, "/nodes/s/skewXDeg", json!(x));
        set(&mut lean, "/nodes/s/skewYDeg", json!(y));
        match decode(&lean) {
            Ok(_) => assert!(valid, "{x}/{y} collapses the node"),
            Err(e) => assert_eq!((valid, e.pointer.as_str()), (false, "/nodes/s")),
        }
    }
    let mut grid = everything();
    set(&mut grid, "/nodes/g/repeat/rows", json!(17));
    set(&mut grid, "/nodes/g/repeat/cols", json!(16));
    assert!(decode(&grid).is_err(), "rows * cols is capped at 256");
    let mut twin = everything();
    let board = twin["artboards"][0].clone();
    twin["artboards"].as_array_mut().unwrap().push(board);
    assert_eq!(decode(&twin).unwrap_err().pointer, "/artboards/1/id");
}

#[test]
fn records_stay_closed() {
    for (ptr, v) in [
        ("/nodes/s/blendMode", json!("dodge")),
        ("/nodes/s/blendMode", Value::Null),
        ("/nodes/s/scaleX", Value::Null),
        ("/nodes/s/fillGradient", json!({"kind": "conic", "stops": []})),
        ("/nodes/s/fillGradient/angleDeg", json!(3)),
        ("/nodes/s/fillGradient/stops/0/hex", json!("#FF0000")),
        ("/nodes/s/fillPattern/kind", json!("waves")),
        ("/nodes/s/fillPattern/angle", json!(1)),
        ("/nodes/s/extraStrokes/0/color", json!("#FF0000")),
        ("/nodes/p/fillRule", json!("winding")),
        ("/nodes/p/subpaths/0/fill", json!("#FF0000")),
        ("/nodes/t/haloHex", json!("red")),
        ("/nodes/t/repeat", json!({})),
        ("/nodes/inset/clipShape", json!("star")),
        ("/nodes/inset/cropRect/z", json!(0)),
        ("/nodes/g/repeat/count", json!(3)),
        ("/nodes/ring/repeat/kind", json!("spiral")),
        ("/artboards/0/unit", json!("mm")),
        ("/symbols/sym/locked", json!(true)),
        ("/swatches", json!([])),
    ] {
        assert!(decode(&with(ptr, v.clone())).is_err(), "{ptr} = {v}");
    }
}

#[test]
fn paint_requirements_accept_rich_fills_and_extra_strokes() {
    let bare = |own: Value| {
        let base = json!({"fill": null, "stroke": null, "strokePt": 0});
        scene(
            vec![rect("r", [0.0, 0.0, 5.0, 5.0], "#FF0000", pro::merge(base, own))],
            json!({}),
        )
    };
    assert!(decode(&bare(json!({}))).is_err());
    assert!(decode(&bare(json!({"extraStrokes": []}))).is_err());
    let dots = json!({"kind": "dots", "color": "#FF0000", "spacingMm": 1});
    ok(&bare(json!({"fillPattern": dots})));
    ok(&bare(json!({"extraStrokes": [{"stroke": "#FF0000", "strokePt": 1}]})));
}

#[test]
fn symbol_cycles_and_runaway_expansions_are_rejected() {
    let symbol = |id: &str, next: &str| {
        json!({"id": id, "name": id, "widthMm": 1, "heightMm": 1, "rootIds": ["g"],
            "nodes": {"g": group("g", 0.0, 0.0, &[], json!({"symbolRef": next}))}})
    };
    // Rejected even though nothing on the page places the symbols.
    for symbols in [
        json!({"a": symbol("a", "a")}),
        json!({"a": symbol("a", "b"), "b": symbol("b", "c"), "c": symbol("c", "a")}),
    ] {
        let e = decode(&scene(vec![], json!({"symbols": symbols}))).unwrap_err();
        assert!(e.pointer.ends_with("/nodes/g/symbolRef"), "{e}");
    }
    // 64^3 instances from three nested groups.
    let ring = json!({"repeat": {"kind": "radial", "count": 64, "radiusMm": 1}});
    let bomb = scene(
        vec![
            rect("r", [0.0, 0.0, 1.0, 1.0], "#FF0000", json!({})),
            group("a", 0.0, 0.0, &["r"], ring.clone()),
            group("b", 0.0, 0.0, &["a"], ring.clone()),
            group("c", 0.0, 0.0, &["b"], ring),
        ],
        json!({}),
    );
    assert_eq!(decode(&bomb).unwrap_err().code, FailureCode::Limit);
    const { assert!(MAX_EXPANDED_NODES < 64 * 64 * 64) };
}

#[test]
fn pose_matrix_follows_the_contract_order() {
    let pose = Pose {
        origin_mm: [7.0, -3.0],
        rotation_deg: 30.0,
        scale: 2.0,
        scale_x: Some(1.5),
        scale_y: Some(0.25),
        skew_x_deg: Some(20.0),
        skew_y_deg: Some(-35.0),
    };
    let p = [4.0, 5.0];
    // Scale, then skew, then rotate, then translate, written out by hand.
    let (x, y) = (p[0] * 2.0 * 1.5, p[1] * 2.0 * 0.25);
    let (tx, ty) = (20f64.to_radians().tan(), (-35f64).to_radians().tan());
    let (x, y) = (x + tx * y, ty * x + y);
    let (s, c) = 30f64.to_radians().sin_cos();
    let want = [c * x - s * y + 7.0, s * x + c * y - 3.0];
    let got = pose_affine(&pose).apply(p);
    near(got[0], want[0]);
    near(got[1], want[1]);
    // Any affine, mirrored ones included, survives the trip through a pose.
    let mirrored = Affine {
        a: -1.2,
        b: 0.3,
        c: 0.7,
        d: 2.0,
        e: 1.0,
        f: 2.0,
    };
    for m in [pose_affine(&pose), mirrored] {
        let r = pose_affine(&affine_pose(&m));
        for (a, b) in [(m.a, r.a), (m.b, r.b), (m.c, r.c), (m.d, r.d), (m.e, r.e), (m.f, r.f)] {
            near(a, b);
        }
    }
}

#[test]
fn bounds_cover_instances_wrapped_text_and_glyphs_on_a_path() {
    let case = |name: &str| ok(&cases().into_iter().find(|c| c.name == name).unwrap().doc);
    let g = geometry(&case("repeats"));
    let b = g.bounds[&id("grid")];
    for (got, want) in [(b.x, 70.0), (b.y, 15.0), (b.w, 36.0), (b.h, 18.0)] {
        near(got, want);
    }
    let b = g.bounds[&id("along")];
    near(b.x, 67.0);
    near(b.w, 106.0);
    // The authored child still reports its first instance.
    near(g.bounds[&id("cell")].x, 70.0);

    let g = geometry(&case("symbols"));
    let b = g.bounds[&id("two")];
    near(b.x, 60.0);
    near(b.w, 60.0);

    let doc = case("typography");
    let g = geometry(&doc);
    let lines = &g.text_lines[&id("area")];
    let line = |i: usize| lines[i].iter().map(|r| r.text.as_str()).collect::<String>();
    assert!(lines.len() >= 2, "{lines:?}");
    assert_eq!(line(0), "alpha beta");
    near(g.bounds[&id("area")].w, 25.0);
    let (start, down) = (g.bounds[&id("start")], g.bounds[&id("down")]);
    assert!(start.x >= 19.9 && start.max_y() < 73.0 && start.w > start.h);
    assert!(down.h > down.w && down.x > 173.0, "{down:?}");
}

#[test]
fn text_that_outruns_its_path_reports_overflow() {
    let mut v = everything();
    v["nodes"]["t"]["pathOffset"] = json!(1);
    let g = geometry(&ok(&v));
    assert!(g.path_text[&id("t")].overflow > 1.0);
}

#[test]
fn removing_a_referenced_node_detaches_its_dependents() {
    let doc = ok(&everything());
    let mut s = Session::open(doc.clone()).unwrap();
    let remove = |s: &mut Session, n: &str| {
        let rev = s.rev();
        s.apply(rev, &[Edit::Remove { node_id: id(n) }]).unwrap()
    };
    let changed = remove(&mut s, "p");
    assert!(changed.ids.contains(&id("t")) && changed.ids.contains(&id("rail")));
    let SceneNode::Text(t) = &s.document().nodes[&id("t")] else {
        panic!()
    };
    assert_eq!((&t.path_id, t.path_offset), (&None, None));
    let SceneNode::Group(g) = &s.document().nodes[&id("rail")] else {
        panic!()
    };
    assert_eq!(g.repeat, None);
    remove(&mut s, "mask");
    let SceneNode::Group(g) = &s.document().nodes[&id("g")] else {
        panic!()
    };
    assert_eq!(g.clip_child_id, None);
    remove(&mut s, "src");
    let SceneNode::LinkedPanel(p) = &s.document().nodes[&id("inset")] else {
        panic!()
    };
    assert_eq!(p.zoom_source, None);
    for _ in 0..3 {
        let rev = s.rev();
        s.undo(rev).unwrap();
    }
    assert_eq!(s.document(), &doc);

    // A locked dependent is never edited behind the user's back.
    let mut v = everything();
    v["nodes"]["t"]["locked"] = json!(true);
    let mut s = Session::open(ok(&v)).unwrap();
    let e = s.apply(0, &[Edit::Remove { node_id: id("p") }]).unwrap_err();
    assert_eq!((e.code, e.pointer.as_str()), (FailureCode::Locked, "/nodes/t"));
}

#[test]
fn moving_a_guide_path_marks_its_followers_changed() {
    let mut s = Session::open(ok(&everything())).unwrap();
    let c = s.move_nodes(0, &[id("p")], [1.0, 0.0]).unwrap();
    assert_eq!(c.ids, vec![id("p"), id("rail"), id("t")]);
}

fn run(v: &Value) -> Report {
    audit(&ok(v), Target::pdf(), &AuditInputs::default()).unwrap()
}

/// Heuristic boxes presented as shaped, so FIG-005 runs without fonts.
struct Shaped(HeuristicTextMetrics);
impl TextMetrics for Shaped {
    fn text_box(&self, node: &TextNode) -> BoxMm {
        self.0.text_box(node)
    }
    fn is_shaped(&self) -> bool {
        true
    }
}

fn run_shaped(v: &Value) -> Report {
    let m = Shaped(HeuristicTextMetrics::default());
    let inputs = AuditInputs {
        text_metrics: Some(&m),
        ..AuditInputs::default()
    };
    audit(&ok(v), Target::pdf(), &inputs).unwrap()
}

#[test]
fn audits_report_instances_on_page_nodes() {
    let tiny = text("tiny", 0.0, 0.0, "x", 2.0, json!({}));
    let v = scene(
        vec![
            tiny.clone(),
            group("rep", 10.0, 10.0, &["tiny"], json!({"repeat": {
                "kind": "grid", "rows": 1, "cols": 3, "gapXMm": 10, "gapYMm": 0}})),
            group("sym", 10.0, 50.0, &[], json!({"symbolRef": "s"})),
        ],
        json!({"symbols": {"s": {"id": "s", "name": "S", "widthMm": 5, "heightMm": 5,
            "rootIds": ["tiny"], "nodes": {"tiny": tiny}}}}),
    );
    let r = run(&v);
    let small: Vec<_> = r.errors.iter().filter(|f| f.code.as_str() == "SMALL_TYPE").collect();
    let nodes: Vec<_> = small.iter().map(|f| f.node_ids.clone()).collect();
    assert_eq!(nodes, vec![vec![id("sym")], vec![id("tiny")]]);
    // Only the page node can be repaired in place.
    assert!(small[0].fix.is_none() && small[1].fix.is_some());
    let mut s = Session::open(ok(&v)).unwrap();
    let fix = small[1].fix.clone().unwrap().id;
    let (_, after) = apply_fixes(&mut s, &r, &[fix], &AuditInputs::default()).unwrap();
    let left: Vec<_> = after.errors.iter().filter(|f| f.code.as_str() == "SMALL_TYPE").collect();
    assert_eq!(left.len(), 1);
    assert_eq!(left[0].node_ids, vec![id("sym")]);
}

#[test]
fn audits_squeezed_type_by_its_smallest_axis() {
    let v = scene(
        vec![text("t", 10.0, 10.0, "x", 10.0, json!({"scaleY": 0.3}))],
        json!({}),
    );
    assert!(run(&v).codes(Rule::Fig001).contains(&"SMALL_TYPE"));
}

#[test]
fn audits_cropped_panels_by_visible_pixels_and_accept_declared_reuse() {
    let mut v = pro::panel_case(&"a".repeat(64), 10, 600).doc;
    // 600 px over 40 mm is 381 dpi; the 2x crop halves it horizontally.
    let of = |r: &Report, code: &str| -> Vec<Id> {
        r.all_findings()
            .filter(|f| f.code.as_str() == code)
            .flat_map(|f| f.node_ids.clone())
            .collect()
    };
    let r = run(&v);
    assert_eq!(of(&r, "LOW_DPI"), vec![id("inset")]);
    assert!(of(&r, "STRETCH").contains(&id("inset")));
    // src, disc and round really are three copies; the inset declares what it magnifies.
    let dup = of(&r, "DUPLICATE");
    assert!(dup.contains(&id("src")) && !dup.contains(&id("inset")));
    v["nodes"]["inset"].as_object_mut().unwrap().remove("zoomSource");
    assert!(of(&run(&v), "DUPLICATE").contains(&id("inset")));

    // Instances of one panel are not duplicates of each other.
    let mut v = pro::panel_case(&"a".repeat(64), 10, 600).doc;
    for n in ["disc", "round"] {
        v["nodes"].as_object_mut().unwrap().remove(n);
        v["provenance"].as_object_mut().unwrap().remove(n);
    }
    v["layers"][0]["roots"] = json!(["frame", "frame2"]);
    v["nodes"]["frame"]["repeat"] =
        json!({"kind": "grid", "rows": 2, "cols": 1, "gapXMm": 0, "gapYMm": 50});
    assert!(of(&run(&v), "DUPLICATE").is_empty());
}

#[test]
fn audits_masks_halos_families_and_curved_text() {
    let on = |own: Value| {
        scene(
            vec![
                rect("bg", [0.0, 0.0, 60.0, 40.0], "#777777", json!({})),
                text("t", 10.0, 20.0, "label", 10.0, pro::merge(
                    json!({"runs": [{"text": "label", "bold": false, "italic": false,
                        "baseline": "normal", "ink": "#777777"}]}), own)),
            ],
            json!({}),
        )
    };
    assert!(run(&on(json!({}))).codes(Rule::Fig008).contains(&"CONTRAST"));
    let halo = run(&on(json!({"haloHex": "#FFFFFF"})));
    assert!(!halo.codes(Rule::Fig008).contains(&"CONTRAST"));
    let family = |f: &str| run(&on(json!({"fontFamily": f}))).codes(Rule::Fig002).contains(&"FAMILY");
    assert!(family("Georgia") && !family("Helvetica"));

    // An unpainted mask neither hides text nor counts as a color.
    let mask = |clip: Value| {
        scene(
            vec![
                text("t", 5.0, 10.0, "under", 10.0, json!({})),
                rect("m", [0.0, 0.0, 40.0, 20.0], "#FF0000", json!({})),
                rect("art", [0.0, 15.0, 5.0, 5.0], "#00FF00", json!({})),
                group("g", 0.0, 0.0, &["art", "m"], clip),
            ],
            json!({}),
        )
    };
    let plain = run_shaped(&mask(json!({})));
    assert!(plain.codes(Rule::Fig005).contains(&"OBSCURED"));
    assert!(plain.codes(Rule::Fig004).contains(&"RED_GREEN"));
    let masked = run_shaped(&mask(json!({"clipChildId": "m"})));
    assert!(masked.codes(Rule::Fig005).is_empty(), "{:?}", masked.codes(Rule::Fig005));
    assert!(!masked.codes(Rule::Fig004).contains(&"RED_GREEN"));

    // A ring of text around a label does not overlap it; a mask that cuts text does clip it.
    let ring = scene(
        vec![
            shape("o", "ellipse", [10.0, 10.0, 50.0, 50.0], json!("#FFFFFF"), json!({})),
            text("round", 0.0, 0.0, "text running around the ring", 10.0, json!({"pathId": "o"})),
            text("mid", 30.0, 36.0, "core", 10.0, json!({})),
        ],
        json!({}),
    );
    assert!(!run_shaped(&ring).codes(Rule::Fig005).contains(&"OVERLAP"));
    let cut = scene(
        vec![
            rect("m", [0.0, 0.0, 10.0, 20.0], "#FFFFFF", json!({})),
            text("t", 5.0, 10.0, "longer than its mask", 10.0, json!({})),
            group("g", 0.0, 0.0, &["m", "t"], json!({"clipChildId": "m"})),
        ],
        json!({}),
    );
    assert!(run_shaped(&cut).codes(Rule::Fig005).contains(&"CLIP"));
}

// ---- Phase 1A review regressions --------------------------------------------------------------

/// Reports every same-hash pair, like the workspace scanner, plus one seam per panel it is shown.
#[derive(Default)]
struct PairScanner(std::cell::RefCell<Vec<Id>>);
impl DuplicationScanner for PairScanner {
    fn scan(&self, panels: &[(Id, HashHex)]) -> Vec<ScanFinding> {
        let finding = |seam, node_ids| ScanFinding { seam, node_ids, score: 1.0 };
        let mut out = Vec::new();
        for (i, (a, ha)) in panels.iter().enumerate() {
            self.0.borrow_mut().push(a.clone());
            out.push(finding(true, vec![a.clone()]));
            for (b, _) in panels[i + 1..].iter().filter(|(_, hb)| hb == ha) {
                out.push(finding(false, vec![a.clone(), b.clone()]));
            }
        }
        out
    }
}

/// FIG-013 node sets by code, with the scanner above and without any scanner.
fn fig013(v: &Value, code: &str) -> [Vec<Vec<Id>>; 2] {
    let sc = PairScanner::default();
    let scanned = AuditInputs {
        scanner: Some(&sc),
        ..AuditInputs::default()
    };
    [scanned, AuditInputs::default()].map(|inputs| {
        let r = audit(&ok(v), Target::pdf(), &inputs).unwrap();
        r.all_findings()
            .filter(|f| f.rule == Rule::Fig013 && f.code.as_str() == code)
            .map(|f| f.node_ids.clone())
            .collect()
    })
}

/// Copies of one raster; every panel is `(id, own fields)`.
fn raster_panels(panels: &[(&str, Value)]) -> Value {
    let base = pro::panel_case(&"a".repeat(64), 10, 2000).doc;
    let (mut nodes, mut provenance) = (Vec::new(), serde_json::Map::new());
    for (i, (name, own)) in panels.iter().enumerate() {
        let mut n = base["nodes"]["src"].clone();
        for (k, v) in [("id", json!(name)), ("name", json!(name)), ("sourceId", json!(name)),
            ("originMm", json!([45 * i, 5]))]
        {
            n[k] = v;
        }
        nodes.push(pro::merge(n, own.clone()));
        provenance.insert((*name).into(), base["provenance"]["src"].clone());
    }
    scene(nodes, json!({"provenance": provenance}))
}

fn zoom(of: &str, x: f64, w: f64) -> Value {
    let r = json!({"x": x, "y": 0.25, "w": w, "h": 0.5});
    json!({"cropRect": r, "zoomSource": {"panelId": of, "rectNorm": r}})
}

#[test]
fn fig013_accepts_declared_zoom_insets_but_still_screens_them_for_seams() {
    let v = raster_panels(&[("inset", zoom("src", 0.25, 0.5)), ("src", json!({}))]);
    for dup in fig013(&v, "DUPLICATE") {
        assert!(dup.is_empty(), "{dup:?}");
    }
    let [seams, _] = fig013(&v, "SEAM");
    assert_eq!(seams, vec![vec![id("inset")], vec![id("src")]]);

    // Different regions of one source, and an inset of an inset, are declared as well.
    let v = raster_panels(&[
        ("a", zoom("src", 0.0, 0.5)),
        ("b", zoom("src", 0.5, 0.5)),
        ("c", zoom("b", 0.6, 0.2)),
        ("src", json!({})),
    ]);
    for dup in fig013(&v, "DUPLICATE") {
        assert!(dup.is_empty(), "{dup:?}");
    }
    // An undeclared copy is still reported next to a declared inset.
    let v = raster_panels(&[
        ("copy", json!({})),
        ("inset", zoom("src", 0.25, 0.5)),
        ("src", json!({})),
    ]);
    for dup in fig013(&v, "DUPLICATE") {
        assert_eq!(dup, vec![vec![id("copy"), id("src")]]);
    }
}

#[test]
fn fig013_rejects_zoom_cycles_uncropped_insets_and_repeated_regions() {
    // Every panel is properly cropped, so only the cycle gives these away.
    let v = raster_panels(&[("a", zoom("b", 0.0, 0.5)), ("b", zoom("a", 0.5, 0.5))]);
    for dup in fig013(&v, "DUPLICATE") {
        assert_eq!(dup, vec![vec![id("a"), id("b")]]);
    }
    // A chain that merely runs into a cycle has no root either.
    let v = raster_panels(&[
        ("a", zoom("b", 0.0, 0.5)),
        ("b", zoom("a", 0.5, 0.5)),
        ("c", zoom("a", 0.2, 0.2)),
    ]);
    let [_, dup] = fig013(&v, "DUPLICATE");
    assert_eq!(dup, vec![vec![id("a"), id("b"), id("c")]]);

    // The whole image again is a copy, whatever it claims to zoom.
    for own in [
        json!({"zoomSource": {"panelId": "src", "rectNorm": {"x": 0, "y": 0, "w": 1, "h": 1}}}),
        json!({"cropRect": {"x": 0, "y": 0, "w": 1, "h": 1},
            "zoomSource": {"panelId": "src", "rectNorm": {"x": 0, "y": 0, "w": 0.5, "h": 0.5}}}),
    ] {
        let v = raster_panels(&[("full", own), ("src", json!({}))]);
        for dup in fig013(&v, "DUPLICATE") {
            assert_eq!(dup, vec![vec![id("full"), id("src")]]);
        }
    }
    // Two insets of one region duplicate each other, not their source.
    let v = raster_panels(&[
        ("a", zoom("src", 0.25, 0.5)),
        ("b", zoom("src", 0.25, 0.5)),
        ("src", json!({})),
    ]);
    for dup in fig013(&v, "DUPLICATE") {
        assert_eq!(dup, vec![vec![id("a"), id("b")]]);
    }
}

#[test]
fn fig013_compares_distinct_placements_of_one_symbol() {
    let v = raster_panels(&[("inset", zoom("src", 0.25, 0.5)), ("src", json!({}))]);
    let placed = |groups: Vec<Value>| {
        scene(
            groups,
            json!({"provenance": v["provenance"], "symbols": {"blot": {"id": "blot",
                "name": "Blot", "widthMm": 85, "heightMm": 45, "rootIds": ["src", "inset"],
                "nodes": v["nodes"]}}}),
        )
    };
    let two = placed(vec![
        group("g1", 0.0, 0.0, &[], json!({"symbolRef": "blot"})),
        group("g2", 0.0, 50.0, &[], json!({"symbolRef": "blot"})),
    ]);
    for dup in fig013(&two, "DUPLICATE") {
        assert!(dup.contains(&vec![id("g1"), id("g2")]), "{dup:?}");
    }
    // Repeat instances of a single group are one placement, whichever copy survives.
    let many = placed(vec![group("g", 0.0, 0.0, &[], json!({"symbolRef": "blot", "repeat": {
        "kind": "grid", "rows": 1, "cols": 12, "gapXMm": 1, "gapYMm": 0}}))]);
    for dup in fig013(&many, "DUPLICATE") {
        assert!(dup.is_empty(), "{dup:?}");
    }
    let sc = PairScanner::default();
    let inputs = AuditInputs {
        scanner: Some(&sc),
        ..AuditInputs::default()
    };
    audit(&ok(&many), Target::pdf(), &inputs).unwrap();
    assert_eq!(sc.0.borrow().len(), 2, "source and inset are both screened once");
}

#[test]
fn unused_symbols_obey_the_expansion_budget() {
    let ring = |child: Value| pro::merge(child, json!({"repeat": {
        "kind": "radial", "count": 64, "radiusMm": 1}}));
    let symbol = |id: &str, node: Value| {
        json!({"id": id, "name": id, "widthMm": 1, "heightMm": 1, "rootIds": ["g"],
            "nodes": {"g": node}})
    };
    let nest = |next: &str| ring(group("g", 0.0, 0.0, &[], json!({"symbolRef": next})));
    let leaf = json!({"id": "leaf", "name": "leaf", "widthMm": 1, "heightMm": 1,
        "rootIds": ["r"], "nodes": {"r": rect("r", [0.0, 0.0, 1.0, 1.0], "#FF0000", json!({}))}});
    let two = json!({"leaf": leaf, "one": symbol("one", nest("leaf")), "two": symbol("two", nest("one"))});
    ok(&scene(vec![], json!({"symbols": two})));
    let bomb = pro::merge(two, json!({"three": symbol("three", nest("two"))}));
    let e = decode(&scene(vec![], json!({"symbols": bomb}))).unwrap_err();
    assert_eq!((e.code, e.pointer.as_str()), (FailureCode::Limit, "/symbols/three"));

    // Exactly at and one above the cap: 99 copies of 202 nodes plus the holder is 19,999.
    let sized = |extra: usize| {
        let names: Vec<String> = (0..202).map(|i| format!("r{i}")).collect();
        let mut nodes = serde_json::Map::new();
        for n in &names {
            nodes.insert(n.clone(), rect(n, [0.0, 0.0, 1.0, 1.0], "#FF0000", json!({})));
        }
        let kids: Vec<&str> = names.iter().map(String::as_str).collect();
        nodes.insert("g".into(), group("g", 0.0, 0.0, &kids, json!({"repeat": {
            "kind": "grid", "rows": 9, "cols": 11, "gapXMm": 1, "gapYMm": 1}})));
        let mut roots = vec!["g".to_owned()];
        for i in 0..extra {
            let n = format!("x{i}");
            nodes.insert(n.clone(), rect(&n, [0.0, 0.0, 1.0, 1.0], "#FF0000", json!({})));
            roots.push(n);
        }
        scene(vec![], json!({"symbols": {"s": {"id": "s", "name": "s", "widthMm": 1,
            "heightMm": 1, "rootIds": roots, "nodes": nodes}}}))
    };
    ok(&sized(1));
    assert_eq!(decode(&sized(2)).unwrap_err().pointer, "/symbols/s");
}

fn runs(parts: &[(&str, &str)]) -> Value {
    parts
        .iter()
        .map(|(t, b)| json!({"text": t, "bold": false, "italic": false, "baseline": b, "ink": "#000000"}))
        .collect()
}

#[test]
fn word_wrap_never_breaks_inside_a_word_that_spans_runs() {
    let wrapped = |width: f64, parts: &[(&str, &str)]| -> Vec<String> {
        let v = scene(
            vec![text("t", 10.0, 10.0, "", 10.0, json!({"runs": runs(parts),
                "boxWidthMm": (width * 1000.0).round() / 1000.0}))],
            json!({}),
        );
        geometry(&ok(&v)).text_lines[&id("t")]
            .iter()
            .map(|l| l.iter().map(|r| r.text.as_str()).collect())
            .collect()
    };
    let em = 10.0 * MM_PER_PT;
    let formula = [("Dissolved CO", "normal"), ("2", "sub"), (" rises", "normal")];
    // Wide enough for "Dissolved CO" (12 glyphs) but not for the subscript as well.
    assert_eq!(wrapped(0.55 * em * 12.1, &formula), ["Dissolved", "CO2 rises"]);
    // A word wider than the box overflows it in one piece.
    assert_eq!(wrapped(0.55 * em * 2.1, &formula), ["Dissolved", "CO2", "rises"]);
    // Whitespace split over runs is one break and never starts a line.
    let gap = [("ab ", "normal"), (" ", "sub"), (" cd", "normal")];
    assert_eq!(wrapped(0.55 * em * 4.0, &gap), ["ab", "cd"]);
}

#[test]
fn arc_length_skips_moves_between_contours() {
    use crate::outline::{ArcSampler, Seg};
    let s = ArcSampler::new(&[
        Seg::M([0.0, 0.0]),
        Seg::L([10.0, 0.0]),
        Seg::M([110.0, 0.0]),
        Seg::L([120.0, 0.0]),
    ]);
    near(s.length(), 20.0);
    for i in 0..=40 {
        let ([x, y], deg) = s.at(f64::from(i) * 0.5);
        assert!((0.0..=10.0).contains(&x) || (110.0..=120.0).contains(&x), "{x} is in the gap");
        near(y, 0.0);
        near(deg, 0.0);
    }
    near(s.at(10.0).0[0], 10.0);
    near(s.at(15.0).0[0], 115.0);
    // Leading, repeated and trailing moves draw nothing and never define a tangent.
    let s = ArcSampler::new(&[
        Seg::M([50.0, 50.0]),
        Seg::M([0.0, 0.0]),
        Seg::L([0.0, 4.0]),
        Seg::M([90.0, 90.0]),
    ]);
    near(s.length(), 4.0);
    for (d, y) in [(0.0, 0.0), (2.0, 2.0), (4.0, 4.0)] {
        let (p, deg) = s.at(d);
        near(p[0], 0.0);
        near(p[1], y);
        near(deg, 90.0);
    }
}

#[test]
fn font_families_are_ascii_like_the_web_studio() {
    for (f, valid) in [("STIX Two Math", true), ("A-b_c.d+1", true), ("Größe", false), ("明朝", false)] {
        assert_eq!(is_valid_font_family(f), valid, "{f}");
    }
}

#[test]
fn path_repeats_inherit_the_transform_of_enclosing_groups() {
    let boxes = |outer: Value, align: bool| {
        let v = scene(
            vec![
                path("rail", &[[50.0, 50.0], [150.0, 50.0]], false, json!({})),
                rect("bead", [0.0, 0.0, 4.0, 2.0], "#00FF00", json!({})),
                group("along", 7.0, 3.0, &["bead"], json!({"repeat": {
                    "kind": "path", "pathId": "rail", "count": 2, "alignTangent": align}})),
                group("outer", 20.0, 20.0, &["along"], outer),
            ],
            json!({}),
        );
        // The authored child reports the first instance, placed at the start of the rail.
        geometry(&ok(&v)).bounds[&id("bead")]
    };
    let at = |b: BoxMm, want: [f64; 4]| {
        for (got, want) in [b.x, b.y, b.w, b.h].into_iter().zip(want) {
            near(got, want);
        }
    };
    at(boxes(json!({"scale": 3}), true), [50.0, 50.0, 12.0, 6.0]);
    at(boxes(json!({"scale": 3}), false), [50.0, 50.0, 12.0, 6.0]);
    // Aligned items follow the page tangent; the others keep the turn of their ancestors.
    at(boxes(json!({"rotationDeg": 90}), true), [50.0, 50.0, 4.0, 2.0]);
    at(boxes(json!({"rotationDeg": 90}), false), [48.0, 50.0, 2.0, 4.0]);
    at(boxes(json!({"flipX": true}), true), [50.0, 50.0, 4.0, 2.0]);
    at(boxes(json!({"flipX": true}), false), [46.0, 50.0, 4.0, 2.0]);
}

#[test]
fn lines_of_text_on_a_path_are_joined_by_one_space() {
    let glyphs = |s: &str| {
        let v = scene(
            vec![
                path("rail", &[[10.0, 50.0], [170.0, 50.0]], false, json!({})),
                text("t", 0.0, 0.0, s, 10.0, json!({"pathId": "rail"})),
            ],
            json!({}),
        );
        geometry(&ok(&v)).path_text[&id("t")].glyphs.len()
    };
    assert_eq!(glyphs("ab\ncd"), 5);
    // Existing whitespace is not doubled, and blank lines add nothing.
    for s in ["ab \ncd", "ab\n cd", "ab\n\ncd"] {
        assert_eq!(glyphs(s), 5, "{s:?}");
    }
}
