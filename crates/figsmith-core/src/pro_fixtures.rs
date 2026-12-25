//! Test scenes for the Pro Illustrator fields, shared by the core, WASM and CLI test suites
//! (included with `#[path]`). Every scene carries pixel probes, so both renderers are held to
//! the same picture instead of to their own markup.
#![allow(dead_code)] // Each suite uses its own subset.

use serde_json::{json, Map, Value};

/// Raster resolution the probes are evaluated at.
pub const PX_PER_MM: f64 = 4.0;
/// Page size in mm.
pub const PAGE: [f64; 2] = [183.0, 100.0];

pub enum Probe {
    /// Color at a page point, ±12 per channel.
    Px(f64, f64, [u8; 3]),
    /// Something other than the white page is painted inside `(x, y, w, h)`.
    Ink(f64, f64, f64, f64),
    /// Nothing is painted inside `(x, y, w, h)`.
    Blank(f64, f64, f64, f64),
}
use Probe::{Blank, Ink, Px};

pub struct Case {
    pub name: &'static str,
    pub doc: Value,
    pub probes: Vec<Probe>,
}

const WHITE: [u8; 3] = [255, 255, 255];
const RED: [u8; 3] = [255, 0, 0];
const GREEN: [u8; 3] = [0, 255, 0];
const BLUE: [u8; 3] = [0, 0, 255];
const YELLOW: [u8; 3] = [255, 255, 0];
const BLACK: [u8; 3] = [0, 0, 0];

/// Recursively overlay `patch` onto `base`.
pub fn merge(mut base: Value, patch: Value) -> Value {
    match (&mut base, patch) {
        (Value::Object(b), Value::Object(p)) => {
            for (k, v) in p {
                let old = b.remove(&k).unwrap_or(Value::Null);
                b.insert(k, if old.is_object() { merge(old, v) } else { v });
            }
            base
        }
        (_, p) => p,
    }
}

fn node(id: &str, kind: &str, x: f64, y: f64, own: Value) -> Value {
    merge(
        json!({
            "id": id, "name": id, "type": kind, "visible": true, "locked": false, "opacity": 1,
            "creditIds": [], "originMm": [x, y], "rotationDeg": 0, "scale": 1
        }),
        own,
    )
}

pub fn shape(id: &str, kind: &str, b: [f64; 4], fill: Value, own: Value) -> Value {
    let base = json!({
        "kind": kind, "widthMm": b[2], "heightMm": b[3], "radiusMm": 0, "fill": fill,
        "stroke": null, "strokePt": 0
    });
    node(id, "shape", b[0], b[1], merge(base, own))
}

pub fn rect(id: &str, b: [f64; 4], fill: &str, own: Value) -> Value {
    shape(id, "rect", b, json!(fill), own)
}

pub fn anchors(pts: &[[f64; 2]]) -> Value {
    pts.iter().map(|p| json!({"x": p[0], "y": p[1]})).collect()
}

pub fn path(id: &str, pts: &[[f64; 2]], closed: bool, own: Value) -> Value {
    let base = json!({
        "anchors": anchors(pts), "closed": closed, "fill": null, "stroke": "#000000", "strokePt": 1
    });
    node(id, "vector_path", 0.0, 0.0, merge(base, own))
}

pub fn text(id: &str, x: f64, y: f64, s: &str, pt: f64, own: Value) -> Value {
    let base = json!({
        "runs": [{"text": s, "bold": false, "italic": false, "baseline": "normal", "ink": "#000000"}],
        "fontPt": pt, "align": "left"
    });
    node(id, "text", x, y, merge(base, own))
}

pub fn group(id: &str, x: f64, y: f64, children: &[&str], own: Value) -> Value {
    node(id, "group", x, y, merge(json!({"children": children, "panel": null}), own))
}

/// Complete document around `nodes`; nodes named by no group become layer roots in order.
pub fn scene(nodes: Vec<Value>, extra: Value) -> Value {
    let nested: Vec<String> = nodes
        .iter()
        .filter_map(|n| n["children"].as_array())
        .flatten()
        .filter_map(|c| c.as_str().map(str::to_owned))
        .collect();
    let id = |n: &Value| n["id"].as_str().expect("id").to_owned();
    let roots: Vec<String> = nodes.iter().map(id).filter(|i| !nested.contains(i)).collect();
    let map: Map<String, Value> = nodes.into_iter().map(|n| (id(&n), n)).collect();
    merge(
        json!({
            "artboard": {"backgroundHex": "#FFFFFF", "bleedMm": 0, "heightMm": PAGE[1],
                "unit": "mm", "widthMm": PAGE[0]},
            "attribution": {}, "captionPanelRefs": null, "documentId": "pro",
            "journalPreset": "nature-2col",
            "layers": [{"id": "main", "locked": false, "name": "Main", "roots": roots, "visible": true}],
            "nodes": map, "provenance": {}, "schemaVersion": "figsmith-v1.0.0",
            "theme": {"paletteId": "editorial",
                "slots": ["#47A3B8", "#5B8CD6", "#E06A65", "#E89C52", "#5EB386", "#8B7ACC"],
                "stroke": "#233044"},
            "title": "Pro"
        }),
        extra,
    )
}

fn stops(list: &[(f64, &str)]) -> Value {
    list.iter().map(|(o, c)| json!({"offset": o, "color": c})).collect()
}

/// 1 mm in points.
const MM_PT: f64 = 2.835;

pub fn cases() -> Vec<Case> {
    let case = |name, nodes, extra, probes| Case {
        name,
        doc: scene(nodes, extra),
        probes,
    };
    let red_blue = stops(&[(0.0, "#FF0000"), (1.0, "#0000FF")]);
    let square = |x0: f64, y0: f64, s: f64| [[x0, y0], [x0 + s, y0], [x0 + s, y0 + s], [x0, y0 + s]];
    vec![
        case(
            "linear_gradient",
            vec![
                rect("h", [10.0, 10.0, 60.0, 20.0], "#00FF00", json!({
                    "fillGradient": {"kind": "linear", "angleDeg": 0, "stops": red_blue}})),
                rect("v", [80.0, 10.0, 20.0, 60.0], "#00FF00", json!({
                    "fillGradient": {"kind": "linear", "angleDeg": 90, "stops": red_blue}})),
                rect("fade", [110.0, 10.0, 60.0, 20.0], "#00FF00", json!({
                    "fillGradient": {"kind": "linear", "angleDeg": 0, "stops": [
                        {"offset": 0, "color": "#FF0000"},
                        {"offset": 1, "color": "#FF0000", "opacity": 0}]}})),
            ],
            json!({}),
            vec![
                Px(10.6, 20.0, [252, 0, 3]),
                Px(40.0, 20.0, [128, 0, 128]),
                Px(69.4, 20.0, [3, 0, 252]),
                Px(90.0, 10.6, [252, 0, 3]),
                Px(90.0, 69.4, [3, 0, 252]),
                Px(110.6, 20.0, [255, 3, 3]),
                Px(169.4, 20.0, [255, 252, 252]),
            ],
        ),
        case(
            "radial_gradient",
            vec![rect("r", [10.0, 10.0, 60.0, 60.0], "#00FF00", json!({
                "fillGradient": {"kind": "radial", "r": 0.5, "stops": red_blue}}))],
            json!({}),
            vec![
                Px(40.0, 40.0, [255, 0, 0]),
                Px(55.0, 40.0, [128, 0, 128]),
                Px(12.0, 12.0, BLUE),
                Px(69.0, 40.0, [9, 0, 246]),
            ],
        ),
        // Tiles are anchored to the page, whatever the node's own origin or rotation.
        case(
            "pattern_and_precedence",
            vec![
                rect("h", [11.0, 11.0, 40.0, 40.0], "#00FF00", json!({
                    "fillGradient": {"kind": "linear", "angleDeg": 0, "stops": red_blue},
                    "fillPattern": {"kind": "horizontal", "color": "#0000FF",
                        "background": "#FFFF00", "spacingMm": 4, "strokePt": MM_PT}})),
                rect("open", [61.0, 11.0, 40.0, 40.0], "#00FF00", json!({
                    "fillPattern": {"kind": "vertical", "color": "#0000FF",
                        "spacingMm": 4, "strokePt": MM_PT}})),
                rect("turned", [150.0, 11.0, 30.0, 30.0], "#00FF00", json!({
                    "rotationDeg": 90,
                    "fillPattern": {"kind": "horizontal", "color": "#0000FF",
                        "background": null, "spacingMm": 4, "strokePt": MM_PT}})),
                rect("diag", [20.0, 60.0, 30.0, 30.0], "#00FF00", json!({
                    "fillPattern": {"kind": "hatch45", "color": "#0000FF",
                        "background": "#FFFF00", "spacingMm": 8, "strokePt": MM_PT}})),
                rect("dots", [60.0, 60.0, 30.0, 30.0], "#00FF00", json!({
                    "fillPattern": {"kind": "dots", "color": "#0000FF",
                        "background": "#FFFF00", "spacingMm": 8, "strokePt": 5.67}})),
            ],
            json!({}),
            vec![
                Px(30.0, 22.0, BLUE),
                Px(30.0, 24.0, YELLOW),
                Px(30.0, 46.0, BLUE),
                Px(82.0, 30.0, BLUE),
                Px(84.0, 30.0, WHITE),
                Px(135.0, 22.0, BLUE),
                Px(135.0, 24.0, WHITE),
                // Hatch lines run where x + y is a multiple of the spacing.
                Px(28.0, 76.0, BLUE),
                Px(32.0, 72.0, BLUE),
                Px(28.0, 80.0, YELLOW),
                Px(68.0, 68.0, BLUE),
                Px(72.0, 72.0, YELLOW),
            ],
        ),
        case(
            "extra_strokes",
            vec![
                // 4 mm knockout under the fill, 1 mm keyline above it.
                rect("a", [20.0, 20.0, 40.0, 30.0], "#00FF00", json!({"extraStrokes": [
                    {"stroke": "#FF0000", "strokePt": 11.34, "underFill": true},
                    {"stroke": "#0000FF", "strokePt": MM_PT}]})),
                path("p", &square(80.0, 20.0, 30.0), true, json!({"fill": "#00FF00",
                    "stroke": "#000000", "strokePt": MM_PT, "extraStrokes": [
                    {"stroke": "#FF0000", "strokePt": 17.01, "underFill": true, "opacity": 0.5}]})),
                shape("l", "line", [20.0, 70.0, 60.0, 0.0], json!(null), json!({"extraStrokes": [
                    {"stroke": "#FF0000", "strokePt": 5.67, "dash": [5, 5]}]})),
            ],
            json!({}),
            vec![
                Px(18.75, 35.0, RED),
                Px(20.0, 35.0, BLUE),
                Px(21.25, 35.0, GREEN),
                Px(17.5, 35.0, WHITE),
                Px(78.5, 35.0, [255, 128, 128]),
                Px(80.0, 35.0, BLACK),
                Px(82.0, 35.0, GREEN),
                Px(22.0, 70.0, RED),
                Px(27.5, 70.0, WHITE),
                Px(32.0, 70.0, RED),
            ],
        ),
        case(
            "clip_mask",
            vec![
                shape("mask", "ellipse", [0.0, 0.0, 40.0, 40.0], json!("#FFFF00"), json!({})),
                rect("art", [-10.0, -10.0, 40.0, 60.0], "#FF0000", json!({})),
                group("g", 20.0, 20.0, &["art", "mask"], json!({"clipChildId": "mask"})),
                shape("ring", "ellipse", [0.0, 0.0, 40.0, 40.0], json!("#FFFF00"), json!({
                    "stroke": "#0000FF", "strokePt": 5.67})),
                rect("art2", [-10.0, -10.0, 80.0, 60.0], "#FF0000", json!({})),
                group("g2", 80.0, 20.0, &["ring", "art2"], json!({"clipChildId": "ring"})),
                path("donut", &square(0.0, 0.0, 30.0), true, json!({"fillRule": "evenodd",
                    "stroke": null, "fill": "#FFFF00",
                    "subpaths": [{"anchors": anchors(&square(10.0, 10.0, 10.0)), "closed": true}]})),
                rect("art3", [0.0, 0.0, 30.0, 30.0], "#00FF00", json!({})),
                group("g3", 140.0, 20.0, &["donut", "art3"], json!({"clipChildId": "donut"})),
            ],
            json!({}),
            vec![
                Px(35.0, 40.0, RED),
                // Inside the mask but beside the artwork: the mask's own fill must not show.
                Px(55.0, 40.0, WHITE),
                Px(21.0, 21.0, WHITE),
                Px(15.0, 40.0, WHITE),
                Px(100.0, 40.0, RED),
                Px(80.6, 40.0, BLUE),
                Px(79.4, 40.0, BLUE),
                Px(81.0, 21.0, WHITE),
                Px(145.0, 35.0, GREEN),
                Px(155.0, 35.0, WHITE),
            ],
        ),
        case(
            "compound_path",
            vec![
                path("even", &square(10.0, 10.0, 40.0), true, json!({"fill": "#FF0000",
                    "stroke": null, "fillRule": "evenodd",
                    "subpaths": [{"anchors": anchors(&square(20.0, 20.0, 20.0)), "closed": true}]})),
                path("nonzero", &square(70.0, 10.0, 40.0), true, json!({"fill": "#FF0000",
                    "stroke": null,
                    "subpaths": [{"anchors": anchors(&square(80.0, 20.0, 20.0)), "closed": true},
                        {"anchors": anchors(&square(130.0, 20.0, 20.0)), "closed": true}]})),
            ],
            json!({}),
            vec![
                Px(15.0, 30.0, RED),
                Px(30.0, 30.0, WHITE),
                Px(90.0, 30.0, RED),
                Px(140.0, 30.0, RED),
                Px(120.0, 30.0, WHITE),
            ],
        ),
        case(
            "scale_and_skew",
            vec![
                rect("wide", [10.0, 10.0, 10.0, 10.0], "#FF0000", json!({"scale": 2, "scaleX": 3, "scaleY": 0.5})),
                rect("lean", [10.0, 40.0, 20.0, 20.0], "#0000FF", json!({"skewXDeg": 45})),
                rect("tilt", [80.0, 40.0, 20.0, 20.0], "#00FF00", json!({"skewYDeg": 45})),
                rect("inner", [0.0, 0.0, 10.0, 10.0], "#FF0000", json!({})),
                group("turned", 160.0, 10.0, &["inner"], json!({"rotationDeg": 90, "scaleX": 4})),
            ],
            json!({}),
            vec![
                Px(68.0, 15.0, RED),
                Px(72.0, 15.0, WHITE),
                Px(40.0, 22.0, WHITE),
                Px(12.0, 41.0, BLUE),
                Px(12.0, 58.0, WHITE),
                Px(47.0, 59.0, BLUE),
                Px(98.0, 41.0, WHITE),
                Px(98.0, 70.0, GREEN),
                Px(82.0, 45.0, GREEN),
                Px(155.0, 48.0, RED),
                Px(155.0, 52.0, WHITE),
                Px(145.0, 30.0, WHITE),
            ],
        ),
        case(
            "blend_modes",
            vec![
                rect("y", [10.0, 10.0, 30.0, 30.0], "#FFFF00", json!({})),
                rect("c", [25.0, 10.0, 30.0, 30.0], "#00FFFF", json!({"blendMode": "multiply"})),
                rect("n", [70.0, 10.0, 30.0, 30.0], "#FFFF00", json!({"blendMode": "normal"})),
                rect("s", [85.0, 10.0, 30.0, 30.0], "#0000FF", json!({"blendMode": "screen"})),
            ],
            json!({}),
            vec![
                Px(17.0, 25.0, YELLOW),
                Px(32.0, 25.0, GREEN),
                Px(48.0, 25.0, [0, 255, 255]),
                Px(77.0, 25.0, YELLOW),
                Px(92.0, 25.0, WHITE),
            ],
        ),
        case(
            "symbols",
            vec![
                group("one", 10.0, 10.0, &[], json!({"symbolRef": "outer"})),
                group("two", 60.0, 10.0, &["own"], json!({"symbolRef": "outer", "scale": 2})),
                rect("own", [0.0, 30.0, 5.0, 5.0], "#00FF00", json!({})),
            ],
            json!({"symbols": {
                "outer": {"id": "outer", "name": "Outer", "widthMm": 30, "heightMm": 20,
                    "rootIds": ["own", "nest"],
                    "nodes": {
                        // Same ID as a page node: symbol namespaces are separate.
                        "own": rect("own", [0.0, 0.0, 10.0, 10.0], "#FF0000", json!({})),
                        "nest": group("nest", 20.0, 0.0, &[], json!({"symbolRef": "inner"}))}},
                "inner": {"id": "inner", "name": "Inner", "widthMm": 10, "heightMm": 10,
                    "rootIds": ["dot"],
                    "nodes": {"dot": rect("dot", [0.0, 0.0, 10.0, 10.0], "#0000FF", json!({}))}},
                "unused": {"id": "unused", "name": "Unused", "widthMm": 10, "heightMm": 10,
                    "rootIds": [], "nodes": {}}
            }}),
            vec![
                Px(15.0, 15.0, RED),
                Px(25.0, 15.0, WHITE),
                Px(35.0, 15.0, BLUE),
                Px(75.0, 25.0, RED),
                Px(115.0, 25.0, BLUE),
                Px(65.0, 75.0, GREEN),
                Px(65.0, 65.0, WHITE),
            ],
        ),
        case(
            "repeats",
            vec![
                rect("petal", [-2.0, -4.0, 4.0, 8.0], "#FF0000", json!({})),
                group("radial", 30.0, 40.0, &["petal"], json!({"repeat": {
                    "kind": "radial", "count": 4, "radiusMm": 20}})),
                rect("cell", [0.0, 0.0, 6.0, 6.0], "#0000FF", json!({})),
                group("grid", 70.0, 15.0, &["cell"], json!({"repeat": {
                    "kind": "grid", "rows": 2, "cols": 3, "gapXMm": 15, "gapYMm": 12}})),
                path("rail", &[[70.0, 60.0], [170.0, 60.0]], false, json!({"stroke": "#FFFFFF"})),
                rect("bead", [-3.0, -3.0, 6.0, 6.0], "#00FF00", json!({})),
                group("along", 0.0, 0.0, &["bead"], json!({"repeat": {
                    "kind": "path", "pathId": "rail", "count": 3}})),
            ],
            json!({}),
            vec![
                Px(50.0, 43.0, RED),
                Px(53.0, 40.0, WHITE),
                // Items turn with the ring, so the tall petal lies flat at the bottom and top.
                Px(33.0, 60.0, RED),
                Px(30.0, 63.0, WHITE),
                Px(10.0, 37.0, RED),
                Px(27.0, 20.0, RED),
                Px(30.0, 40.0, WHITE),
                Px(73.0, 18.0, BLUE),
                Px(103.0, 30.0, BLUE),
                Px(81.0, 18.0, WHITE),
                Px(103.0, 42.0, WHITE),
                Px(72.0, 58.0, GREEN),
                Px(120.0, 62.0, GREEN),
                Px(168.0, 58.0, GREEN),
                Px(95.0, 62.0, WHITE),
            ],
        ),
        case(
            "typography",
            vec![
                text("halo", 10.0, 30.0, "I", 72.0, json!({"haloHex": "#FF0000", "haloPt": 11.34})),
                text("area", 40.0, 20.0, "alpha beta gamma delta epsilon", 12.0, json!({"boxWidthMm": 25})),
                text("tall", 80.0, 20.0, "one\ntwo", 12.0, json!({"lineHeight": 3})),
                text("wide", 110.0, 20.0, "iiiiii", 12.0, json!({"letterSpacingEm": 1})),
                text("super", 110.0, 32.0, "", 12.0, json!({"letterSpacingEm": 0.5, "runs": [
                    {"text": "x", "bold": false, "italic": false, "baseline": "normal", "ink": "#000000"},
                    {"text": "2", "bold": true, "italic": true, "baseline": "super", "ink": "#FF0000"}]})),
                path("rail", &[[20.0, 70.0], [160.0, 70.0]], false, json!({"stroke": "#FFFFFF"})),
                text("start", 0.0, 0.0, "MMMM", 20.0, json!({"pathId": "rail"})),
                text("half", 0.0, 0.0, "MMMM", 20.0, json!({"pathId": "rail", "pathOffset": 0.5})),
                path("drop", &[[175.0, 10.0], [175.0, 90.0]], false, json!({"stroke": "#FFFFFF"})),
                text("down", 0.0, 0.0, "MMMM", 20.0, json!({"pathId": "drop", "align": "center",
                    "pathOffset": 0.5})),
            ],
            json!({}),
            vec![
                // 72 pt "I": stem 2.4..4.8 mm from the origin, halo 2 mm to either side.
                Px(13.55, 20.0, BLACK),
                Px(11.3, 20.0, RED),
                Px(15.8, 20.0, RED),
                Px(18.5, 20.0, WHITE),
                Ink(40.0, 16.0, 25.0, 5.0),
                Ink(40.0, 21.5, 25.0, 4.0),
                Blank(66.0, 10.0, 10.0, 40.0),
                Ink(80.0, 16.0, 10.0, 5.0),
                Blank(80.0, 21.5, 10.0, 7.5),
                Ink(80.0, 28.0, 10.0, 6.0),
                // Six 'i' span under 6 mm unspaced and about 27 mm at one em of tracking.
                Ink(125.0, 16.0, 12.0, 5.0),
                Ink(20.0, 62.0, 25.0, 8.0),
                Blank(50.0, 60.0, 35.0, 10.0),
                Ink(90.0, 62.0, 25.0, 8.0),
                // Downward path: glyph tops point right, centered on the middle.
                Ink(175.0, 40.0, 6.0, 20.0),
                Blank(160.0, 38.0, 13.0, 24.0),
                Blank(174.0, 10.0, 8.0, 22.0),
            ],
        ),
    ]
}

/// Assert every probe against a white-backed RGB8 raster of the page at [`PX_PER_MM`].
pub fn check(case: &Case, rgb: &[u8], width: usize) {
    let px = |x: f64, y: f64| {
        let i = ((y * PX_PER_MM) as usize * width + (x * PX_PER_MM) as usize) * 3;
        [rgb[i], rgb[i + 1], rgb[i + 2]]
    };
    let painted = |x: f64, y: f64, w: f64, h: f64| {
        let n = |v: f64| (v * PX_PER_MM) as usize;
        (0..n(h))
            .flat_map(|j| (0..n(w)).map(move |i| (i, j)))
            .filter(|(i, j)| {
                let at = |o: f64, k: &usize| o + (*k as f64 + 0.5) / PX_PER_MM;
                px(at(x, i), at(y, j)).iter().any(|c| *c < 200)
            })
            .count()
    };
    for p in &case.probes {
        match *p {
            Px(x, y, want) => {
                let got = px(x, y);
                let close = got.iter().zip(want).all(|(a, b)| a.abs_diff(b) <= 12);
                assert!(close, "{}: ({x}, {y}) is {got:?}, expected {want:?}", case.name);
            }
            Ink(x, y, w, h) => {
                assert!(painted(x, y, w, h) > 4, "{}: no ink in {x},{y} {w}x{h}", case.name)
            }
            Blank(x, y, w, h) => {
                let n = painted(x, y, w, h);
                assert!(n == 0, "{}: {n} px of ink in {x},{y} {w}x{h}", case.name)
            }
        }
    }
}

/// Raster size of the page.
pub fn raster() -> (u32, u32) {
    (
        (PAGE[0] * PX_PER_MM) as u32,
        (PAGE[1] * PX_PER_MM) as u32,
    )
}

/// Linked panels over a quadrant image (red, green / blue, black) of `side` px: a plain source in
/// a lettered frame, a cropped inset with callouts, a circle and a rounded rectangle.
pub fn panel_case(sha: &str, bytes: u64, side: u32) -> Case {
    let panel = |id: &str, b: [f64; 4], own: Value| {
        let base = json!({"sourceId": id, "widthMm": b[2], "heightMm": b[3]});
        node(id, "linked_panel", b[0], b[1], merge(base, own))
    };
    let source = json!({
        "selector": {"app": "local", "file": "img.png", "kind": "image", "key": "img"},
        "render": {"widthMm": 40, "heightMm": 40, "dpi": 300, "format": "png", "preset": "nature-2col"},
        "history": [{
            "sourceSha256": "1".repeat(64), "rawInputSha256s": [], "reproScriptSha256": null,
            "appVersion": "1", "modality": "other", "audit": null,
            "media": {"sha256": sha, "mime": "image/png", "bytes": bytes,
                "nativePx": [side, side], "umPerPx": null, "embeddedBarVerified": false}
        }]
    });
    let ids = ["src", "inset", "disc", "round"];
    let provenance: Map<String, Value> =
        ids.iter().map(|i| (i.to_string(), source.clone())).collect();
    Case {
        name: "linked_panels",
        doc: scene(
            vec![
                panel("src", [5.0, 5.0, 40.0, 40.0], json!({})),
                group("frame", 5.0, 5.0, &["src"], json!({"panel": {
                    "frame": {"x": 0, "y": 0, "w": 50, "h": 50}, "letter": "a", "labelPt": 8,
                    "offsetMm": [0, 0]}})),
                // Shows the middle half of the source, i.e. all four quadrants at 2x.
                panel("inset", [5.0, 5.0, 40.0, 40.0], json!({
                    "cropRect": {"x": 0.25, "y": 0.25, "w": 0.5, "h": 0.25},
                    "zoomSource": {"panelId": "src", "stroke": "#FF00FF", "strokePt": MM_PT,
                        "rectNorm": {"x": 0.25, "y": 0.25, "w": 0.5, "h": 0.25}}})),
                group("frame2", 85.0, 5.0, &["inset"], json!({"panel": {
                    "frame": {"x": 0, "y": 0, "w": 50, "h": 50}, "letter": "b", "labelPt": 8,
                    "offsetMm": [0, 0]}})),
                panel("disc", [140.0, 5.0, 40.0, 20.0], json!({"clipShape": "circle"})),
                panel("round", [140.0, 40.0, 40.0, 40.0], json!({
                    "clipShape": "rounded_rect", "clipRadiusMm": 10})),
            ],
            json!({"provenance": provenance}),
        ),
        probes: vec![
            Px(12.0, 12.0, RED),
            Px(48.0, 12.0, GREEN),
            Px(12.0, 48.0, BLUE),
            Px(48.0, 48.0, BLACK),
            // The crop is the lower half of the top quadrants: red | green only.
            Px(95.0, 45.0, RED),
            Px(125.0, 45.0, GREEN),
            // Source box, inset border, and a callout crossing the gap between the two frames.
            Px(20.0, 25.0, [255, 0, 255]),
            Px(90.0, 30.0, [255, 0, 255]),
            Ink(62.0, 12.0, 2.0, 12.0),
            Ink(62.0, 30.0, 2.0, 12.0),
            Px(157.0, 10.0, RED),
            Px(163.0, 20.0, BLACK),
            Px(145.0, 15.0, WHITE),
            Px(141.0, 41.0, WHITE),
            Px(141.0, 65.0, BLUE),
            Px(150.0, 45.0, RED),
        ],
    }
}
