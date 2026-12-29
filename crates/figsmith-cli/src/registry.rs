//! The grounded MCP registry (38 tools: 29 V1 static + 6 Motion Studio + 3 V4 scientific authoring)
//! and the AI_FIGURE_HARNESS §1 wire schema, plus a closed JSON Schema 2020-12 validator for
//! exactly the keyword subset those documents use. Every `pattern` maps to a hand-written matcher
//! (the file pattern needs look-ahead, which `regex` lacks); an unknown pattern fails closed.

use std::collections::BTreeSet;
use std::sync::OnceLock;

use serde_json::{Map, Value};

pub const MCP_INPUTS_JSON: &str = include_str!("../schemas/mcp_inputs_v1.json");
pub const HARNESS_JSON: &str = include_str!("../schemas/harness_v1.json");

/// Tool names with their `readOnly/destructive/idempotent/openWorld` flags (Scene §7 + V4 table).
pub const TOOLS: [(&str, &str); 38] = [
    ("search_icons", "1010"),
    ("list_journal_presets", "1010"),
    ("create_journal_plate", "0000"),
    ("open_document", "0010"),
    ("get_scene_summary", "1010"),
    ("save_document", "0000"),
    ("place_icon", "0000"),
    ("draw_membrane", "0000"),
    ("dock_receptor", "0000"),
    ("draw_dna", "0000"),
    ("create_microplate", "0000"),
    ("draw_labware", "0000"),
    ("draw_shape", "0000"),
    ("add_text_label", "0000"),
    ("connect_nodes", "0000"),
    ("add_scale_bar", "0000"),
    ("link_biosuite_panel", "0000"),
    ("refresh_linked_panels", "0000"),
    ("update_node", "0010"),
    ("delete_nodes", "0100"),
    ("align_distribute", "0010"),
    ("apply_theme", "0010"),
    ("run_reviewer_audit", "1010"),
    ("apply_audit_fixes", "0000"),
    ("render_preview_png", "1010"),
    ("simulate_cvd_preview", "1010"),
    ("export_figure", "0000"),
    ("generate_attribution_credit", "1010"),
    ("list_motion_presets", "1010"),
    ("configure_motion", "0010"),
    ("add_motion_beat", "0010"),
    ("animate_nodes", "0010"),
    ("clear_motion", "0110"),
    ("validate_motion", "1010"),
    ("preflight_report", "0010"),
    ("add_data_plot", "0000"),
    ("add_protein", "0000"),
    ("add_vector_path", "0000"),
];

/// One-line descriptions shown to hosts.
pub fn description(name: &str) -> &'static str {
    match name {
        "search_icons" => "Search the installed verified icon catalog (exact ID, title, alias/ontology, prefix, trigram).",
        "list_journal_presets" => "List all 18 immutable journal specs (including card-16x10 and card-4x5) in ID byte order.",
        "create_journal_plate" => "Create a new document with a rows x cols lettered panel grid at a journal preset.",
        "open_document" => "Open a .figsmith or portable .figsmithz under the workspace read grant.",
        "get_scene_summary" => "Paint-order node summary with world bounds and link states.",
        "save_document" => "Atomically save canonical .figsmith or portable .figsmithz (no revision change).",
        "place_icon" => "Place a verified catalog icon at exact aspect, copying its credit ledger record.",
        "draw_membrane" => "Draw a parametric phospholipid bilayer along a cubic spine.",
        "dock_receptor" => "Dock a placed receptor icon (membrane_mid port) into a membrane gap.",
        "draw_dna" => "Draw a parametric B-DNA helix (130 deg grooves, 10.5 bp/turn).",
        "create_microplate" => "Create an SBS microplate from full wells or a bound SigCurve plate.",
        "draw_labware" => "Draw a generic labware silhouette with liquid fill fraction.",
        "draw_shape" => "Draw a closed primitive (rect, ellipse, line).",
        "add_text_label" => "Add literal rich-text runs (explicit LF breaks, no auto-wrap).",
        "connect_nodes" => "Connect two sibling ports with an SBGN-style connector.",
        "add_scale_bar" => "Attach a calibrated scale bar to a calibrated PNG linked panel.",
        "link_biosuite_panel" => "Link a granted BioSuite or local image rendition as a panel.",
        "refresh_linked_panels" => "Refresh bindings (capability, CLI, then verified cache); report link states.",
        "update_node" => "Replace exactly one applicable property of one node.",
        "delete_nodes" => "Delete nodes; cascade removes descendants and dependent connectors/bars.",
        "align_distribute" => "Align or distribute unlocked posed siblings.",
        "apply_theme" => "Apply a registry palette, preserving overrides, protected and linked art.",
        "run_reviewer_audit" => "Run all 15 Reviewer #2 checks (FIG-001..FIG-015) for an exact target.",
        "apply_audit_fixes" => "Apply listed native fixes from the current report and rerun all rules.",
        "render_preview_png" => "Render a PNG proof (512-1024 px) with an optional overlay.",
        "simulate_cvd_preview" => "Render a color-vision-deficiency simulated PNG proof.",
        "export_figure" => "Export SVG/PDF/PNG/TIFF after final preflight, with an attribution sidecar.",
        "generate_attribution_credit" => "Generate the attribution credit ledger text and banner state.",
        "list_motion_presets" => "List the 5 immutable FigSmith Motion Studio output presets (dimensions, fps, safe margins).",
        "configure_motion" => "Create or update document motion preset, duration, loop mode, backdrop, and optional citation.",
        "add_motion_beat" => "Upsert one narrative beat (timing, title, caption, optional camera and spotlight) into the motion timeline.",
        "animate_nodes" => "Atomically set complete declarative motion tracks for one or more existing scene nodes.",
        "clear_motion" => "Remove the entire motion timeline or selected node tracks.",
        "validate_motion" => "Validate motion structure, timing, loop continuity, and export readiness (including credit count).",
        "preflight_report" => "Evaluate and optionally export structured osi.preflight/1 journal column preflight report (Nature/Science/Cell/PLOS single/1.5/double-col mm bounds, raster DPI floor, >=7 pt font floor, Okabe-Ito CVD, and osi-handoff-v2 panel provenance).",
        "add_data_plot" => "Add a V4 live data-bound quantitative plot (scatter, volcano, dot_plot, violin_box, kaplan_meier, dose_response, bar_points).",
        "add_protein" => "Add a V4 parametric 3D protein structure node from PDB or mmCIF atomic coordinates.",
        "add_vector_path" => "Add a V4 cubic Bezier vector path with optional dash, markers, variable width profile, or calligraphic nib.",
        _ => "",
    }
}

fn parse(s: &str) -> Value {
    serde_json::from_str(s).expect("embedded registry JSON is valid")
}

/// The MCP input registry container.
pub fn mcp_registry() -> &'static Value {
    static R: OnceLock<Value> = OnceLock::new();
    R.get_or_init(|| parse(MCP_INPUTS_JSON))
}

/// The harness wire schema container.
pub fn harness_registry() -> &'static Value {
    static R: OnceLock<Value> = OnceLock::new();
    R.get_or_init(|| parse(HARNESS_JSON))
}

/// Collect all `#/$defs/<key>` references reachable from `v`.
fn collect_def_refs(v: &Value, all_defs: &Map<String, Value>, needed: &mut BTreeSet<String>) {
    match v {
        Value::Object(m) => {
            if let Some(r) = m.get("$ref").and_then(Value::as_str) {
                if let Some(key) = r.strip_prefix("#/$defs/") {
                    if needed.insert(key.to_owned()) {
                        if let Some(target) = all_defs.get(key) {
                            collect_def_refs(target, all_defs, needed);
                        }
                    }
                }
            }
            for child in m.values() {
                collect_def_refs(child, all_defs, needed);
            }
        }
        Value::Array(arr) => {
            for item in arr {
                collect_def_refs(item, all_defs, needed);
            }
        }
        _ => {}
    }
}

/// Published `inputSchema` for one tool: `inputs[name]` with `$schema` and ONLY the
/// transitively referenced `$defs` (`P0-FS-5`: prunes `tools/list` from ~101k to ~11k tokens).
pub fn input_schema(name: &str) -> Option<Map<String, Value>> {
    let r = mcp_registry();
    let mut obj = r["inputs"].get(name)?.as_object()?.clone();
    obj.insert("$schema".into(), r["$schema"].clone());
    if let Some(all_defs) = r["$defs"].as_object() {
        let mut needed = BTreeSet::new();
        collect_def_refs(&Value::Object(obj.clone()), all_defs, &mut needed);
        if !needed.is_empty() {
            let mut pruned = Map::new();
            for key in needed {
                if let Some(def) = all_defs.get(&key) {
                    pruned.insert(key, def.clone());
                }
            }
            obj.insert("$defs".into(), Value::Object(pruned));
        }
    }
    Some(obj)
}

/// A schema violation with a JSON Pointer into the instance, plus optional unknown-argument
/// diagnostics (`UNKNOWN_ARGUMENT` + `did_you_mean`) per OSI v2 closed-schema safety rules.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Violation {
    pub pointer: String,
    pub unknown_key: Option<String>,
    pub did_you_mean: Vec<String>,
}

impl Violation {
    fn at(pointer: impl Into<String>) -> Self {
        Self {
            pointer: pointer.into(),
            unknown_key: None,
            did_you_mean: Vec::new(),
        }
    }
}

/// Damerau-Levenshtein edit distance for closed-schema `did_you_mean` suggestions.
fn damerau_levenshtein(a: &str, b: &str) -> usize {
    let a: Vec<char> = a.chars().collect();
    let b: Vec<char> = b.chars().collect();
    let (m, n) = (a.len(), b.len());
    if m == 0 {
        return n;
    }
    if n == 0 {
        return m;
    }
    let mut d = vec![vec![0usize; n + 1]; m + 1];
    for (i, row) in d.iter_mut().enumerate().take(m + 1) {
        row[0] = i;
    }
    for (j, cell) in d[0].iter_mut().enumerate().take(n + 1) {
        *cell = j;
    }
    for i in 1..=m {
        for j in 1..=n {
            let cost = usize::from(a[i - 1] != b[j - 1]);
            let mut best = (d[i - 1][j] + 1)
                .min(d[i][j - 1] + 1)
                .min(d[i - 1][j - 1] + cost);
            if i > 1 && j > 1 && a[i - 1] == b[j - 2] && a[i - 2] == b[j - 1] {
                best = best.min(d[i - 2][j - 2] + 1);
            }
            d[i][j] = best;
        }
    }
    d[m][n]
}

fn normalize_key_alnum(s: &str) -> String {
    s.chars()
        .filter(|c| *c != '_' && *c != '-')
        .flat_map(|c| c.to_lowercase())
        .collect()
}

/// Suggest up to 3 valid parameter names for a misspelled/unknown key using both
/// case-insensitive Damerau-Levenshtein (`<= 3`) and snake_case/kebab-case normalization.
pub fn suggest_keys_from_iter<'a>(
    unknown: &str,
    candidates: impl IntoIterator<Item = &'a str>,
) -> Vec<String> {
    let u_lower = unknown.to_ascii_lowercase();
    let u_alnum = normalize_key_alnum(unknown);
    let mut scored: Vec<(usize, String)> = candidates
        .into_iter()
        .filter_map(|cand| {
            let c_lower = cand.to_ascii_lowercase();
            let c_alnum = normalize_key_alnum(cand);
            let raw_d = damerau_levenshtein(&u_lower, &c_lower);
            let alnum_d = if !u_alnum.is_empty() && !c_alnum.is_empty() {
                damerau_levenshtein(&u_alnum, &c_alnum)
            } else {
                usize::MAX
            };
            let best = raw_d.min(alnum_d);
            (best <= 3).then(|| (best, cand.to_owned()))
        })
        .collect();
    scored.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
    scored.dedup_by(|a, b| a.1 == b.1);
    scored.into_iter().take(3).map(|(_, k)| k).collect()
}

fn suggest_keys(unknown: &str, valid_props: Option<&Map<String, Value>>) -> Vec<String> {
    let Some(props) = valid_props else {
        return Vec::new();
    };
    suggest_keys_from_iter(unknown, props.keys().map(String::as_str))
}

fn ptr_push(base: &str, seg: &str) -> String {
    format!("{base}/{}", seg.replace('~', "~0").replace('/', "~1"))
}

fn pattern_matches(pattern: &str, s: &str) -> Option<bool> {
    Some(match pattern {
        "^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$" => figsmith_core::schema::is_valid_id(s),
        "^(#[0-9A-F]{6}|slot[1-6]|stroke)$" => {
            figsmith_core::schema::is_valid_hex_color(s)
                || s == "stroke"
                || (s.len() == 5 && s.starts_with("slot") && matches!(s.as_bytes()[4], b'1'..=b'6'))
        }
        "^#[0-9A-Fa-f]{6}$" => {
            let b = s.as_bytes();
            b.len() == 7 && b[0] == b'#' && b[1..].iter().all(|c| c.is_ascii_hexdigit())
        }
        "^(?!/)(?!.*(?:^|/)\\.{1,2}(?:/|$))(?!.*//)(?!.*\\/$)[^:\\\\\\x00]+$"
        | "^(?:vault://)?(?!/)(?!.*(?:^|/)\\.{1,2}(?:/|$))(?!.*//)(?!.*\\/$)[^:\\\\\\x00]+$" => {
            figsmith_core::schema::is_valid_workspace_file(s)
        }
        "^[a-z0-9][a-z0-9-]{0,63}$" => figsmith_core::schema::App::from_slug(s).is_ok(),
        "^(?:/(?:[^~/]|~[01])*)*$" => {
            (s.is_empty() || s.starts_with('/')) && {
                let b = s.as_bytes();
                let mut ok = true;
                for (i, c) in b.iter().enumerate() {
                    if *c == b'~' && !matches!(b.get(i + 1), Some(b'0') | Some(b'1')) {
                        ok = false;
                    }
                }
                ok
            }
        }
        "^FIG-(00[1-9]|01[0-5])$" => {
            s.len() == 7
                && s.starts_with("FIG-")
                && s[4..].parse::<u32>().is_ok_and(|n| (1..=15).contains(&n))
                && s[4..].bytes().all(|b| b.is_ascii_digit())
        }
        "^[^\\u0000-\\u0009\\u000B-\\u001F]+$" => {
            !s.is_empty() && s.chars().all(|c| !(c <= '\u{1F}' && c != '\n'))
        }
        _ => return None,
    })
}

/// Validator bound to one schema document (for `$ref` resolution).
pub struct Validator<'a> {
    root: &'a Value,
}

impl<'a> Validator<'a> {
    pub fn new(root: &'a Value) -> Self {
        Validator { root }
    }

    fn resolve(&self, r: &str) -> Option<&'a Value> {
        let path = r.strip_prefix("#/")?;
        let mut cur = self.root;
        for seg in path.split('/') {
            cur = cur.get(seg)?;
        }
        Some(cur)
    }

    pub fn validate(&self, schema: &Value, inst: &Value) -> Result<(), Violation> {
        self.check(schema, inst, "")
    }

    fn fail(p: &str) -> Result<(), Violation> {
        Err(Violation::at(p))
    }

    fn check(&self, schema: &Value, inst: &Value, p: &str) -> Result<(), Violation> {
        let Some(s) = schema.as_object() else {
            return Self::fail(p);
        };
        if let Some(r) = s.get("$ref").and_then(Value::as_str) {
            let target = self.resolve(r).ok_or_else(|| Violation::at(p))?;
            self.check(target, inst, p)?;
        }
        if let Some(t) = s.get("type").and_then(Value::as_str) {
            let ok = match t {
                "object" => inst.is_object(),
                "array" => inst.is_array(),
                "string" => inst.is_string(),
                "number" => inst.is_number(),
                "integer" => inst.as_i64().is_some() || inst.as_u64().is_some(),
                "boolean" => inst.is_boolean(),
                "null" => inst.is_null(),
                _ => false,
            };
            if !ok {
                return Self::fail(p);
            }
        }
        if let Some(c) = s.get("const") {
            if !json_eq(c, inst) {
                return Self::fail(p);
            }
        }
        if let Some(e) = s.get("enum").and_then(Value::as_array) {
            if !e.iter().any(|v| json_eq(v, inst)) {
                return Self::fail(p);
            }
        }
        if let Some(x) = inst.as_f64() {
            if let Some(m) = s.get("minimum").and_then(Value::as_f64) {
                if x < m {
                    return Self::fail(p);
                }
            }
            if let Some(m) = s.get("maximum").and_then(Value::as_f64) {
                if x > m {
                    return Self::fail(p);
                }
            }
        }
        if let Some(st) = inst.as_str() {
            let len = st.chars().count() as u64;
            if s.get("minLength").and_then(Value::as_u64).is_some_and(|m| len < m)
                || s.get("maxLength").and_then(Value::as_u64).is_some_and(|m| len > m)
            {
                return Self::fail(p);
            }
            if let Some(pat) = s.get("pattern").and_then(Value::as_str) {
                if pattern_matches(pat, st) != Some(true) {
                    return Self::fail(p);
                }
            }
        }
        if let Some(arr) = inst.as_array() {
            let len = arr.len() as u64;
            if s.get("minItems").and_then(Value::as_u64).is_some_and(|m| len < m)
                || s.get("maxItems").and_then(Value::as_u64).is_some_and(|m| len > m)
            {
                return Self::fail(p);
            }
            if s.get("uniqueItems").and_then(Value::as_bool) == Some(true) {
                let mut seen = BTreeSet::new();
                for v in arr {
                    if !seen.insert(v.to_string()) {
                        return Self::fail(p);
                    }
                }
            }
            if let Some(prefix) = s.get("prefixItems").and_then(Value::as_array) {
                for (i, sub) in prefix.iter().enumerate() {
                    if let Some(v) = arr.get(i) {
                        self.check(sub, v, &format!("{p}/{i}"))?;
                    }
                }
            }
            if let Some(items) = s.get("items") {
                for (i, v) in arr.iter().enumerate() {
                    self.check(items, v, &format!("{p}/{i}"))?;
                }
            }
        }
        if let Some(obj) = inst.as_object() {
            let props = s.get("properties").and_then(Value::as_object);
            // Check unknown keys BEFORE missing required keys so a misspelled required
            // argument surfaces `UNKNOWN_ARGUMENT` + `didYouMean` (OSI v2 §4.3).
            if s.get("additionalProperties").and_then(Value::as_bool) == Some(false) {
                for k in obj.keys() {
                    if !props.is_some_and(|pp| pp.contains_key(k)) {
                        return Err(Violation {
                            pointer: ptr_push(p, k),
                            unknown_key: Some(k.clone()),
                            did_you_mean: suggest_keys(k, props),
                        });
                    }
                }
            }
            if let Some(req) = s.get("required").and_then(Value::as_array) {
                for k in req.iter().filter_map(Value::as_str) {
                    if !obj.contains_key(k) {
                        return Self::fail(&ptr_push(p, k));
                    }
                }
            }
            if let Some(pp) = props {
                for (k, sub) in pp {
                    if let Some(v) = obj.get(k) {
                        self.check(sub, v, &ptr_push(p, k))?;
                    }
                }
            }
        }
        if let Some(any) = s.get("anyOf").and_then(Value::as_array) {
            let mut errs: Vec<Violation> = Vec::with_capacity(any.len());
            let mut any_ok = false;
            for sub in any {
                match self.check(sub, inst, p) {
                    Ok(()) => {
                        any_ok = true;
                        break;
                    }
                    Err(e) => errs.push(e),
                }
            }
            if !any_ok {
                // Propagate nested `UNKNOWN_ARGUMENT` + `did_you_mean` (or deepest pointer) out of
                // `anyOf` unions such as `selector | null`, `target | null`, `motionCitation | null`.
                if let Some(best_unknown) = errs
                    .iter()
                    .filter(|v| v.unknown_key.is_some())
                    .max_by_key(|v| v.pointer.len())
                {
                    return Err(best_unknown.clone());
                }
                if let Some(deepest) = errs
                    .into_iter()
                    .filter(|v| v.pointer.len() > p.len())
                    .max_by_key(|v| v.pointer.len())
                {
                    return Err(deepest);
                }
                return Self::fail(p);
            }
        }
        if let Some(one) = s.get("oneOf").and_then(Value::as_array) {
            let ok = one.iter().filter(|sub| self.check(sub, inst, p).is_ok()).count();
            if ok != 1 {
                // Resolve `$ref` on each candidate before discriminator matching (`#52 #5`).
                let resolved_one: Vec<&Value> = one
                    .iter()
                    .map(|sub| {
                        sub.get("$ref")
                            .and_then(Value::as_str)
                            .and_then(|r| self.resolve(r))
                            .unwrap_or(sub)
                    })
                    .collect();

                // Union of all property keys across object candidates (for rich `did_you_mean`
                // when an untagged `oneOf` like `update_node.change` fails on a typo key).
                let mut union_prop_keys: BTreeSet<&str> = BTreeSet::new();
                for res in &resolved_one {
                    if let Some(pp) = res.get("properties").and_then(Value::as_object) {
                        for k in pp.keys() {
                            union_prop_keys.insert(k.as_str());
                        }
                    }
                }

                let mut matched_candidates: Vec<&Value> = Vec::new();
                if let Some(obj) = inst.as_object() {
                    // Check standard tagged-union discriminator keys first; if present on instance
                    // and declared by any candidate, filter strictly or point directly at the key
                    // when its value matches 0 candidates.
                    const DISC_KEYS: [&str; 4] = ["kind", "format", "macro", "ok"];
                    let mut used_discriminator = false;
                    for dk in DISC_KEYS {
                        let Some(inst_val) = obj.get(dk) else {
                            continue;
                        };
                        let any_declares = resolved_one.iter().any(|sub| {
                            sub.get("properties")
                                .and_then(Value::as_object)
                                .and_then(|pp| pp.get(dk))
                                .is_some_and(|prop| {
                                    prop.get("const").is_some()
                                        || prop.get("enum").and_then(Value::as_array).is_some()
                                })
                        });
                        if !any_declares {
                            continue;
                        }
                        used_discriminator = true;
                        matched_candidates = one
                            .iter()
                            .zip(resolved_one.iter())
                            .filter(|(_, res)| {
                                let Some(prop) = res
                                    .get("properties")
                                    .and_then(Value::as_object)
                                    .and_then(|pp| pp.get(dk))
                                else {
                                    return false;
                                };
                                prop.get("const").is_some_and(|c| json_eq(c, inst_val))
                                    || prop
                                        .get("enum")
                                        .and_then(Value::as_array)
                                        .is_some_and(|arr| arr.iter().any(|c| json_eq(c, inst_val)))
                            })
                            .map(|(orig, _)| orig)
                            .collect();
                        if matched_candidates.is_empty() {
                            return Err(Violation::at(ptr_push(p, dk)));
                        }
                        break;
                    }
                    // When no tagged discriminator matched (e.g. `update_node.change` with
                    // `{"originMm": [1,2], "extra": 1}` or `{"orignMm": [1,2]}`), narrow to the
                    // candidate(s) sharing the greatest number of known keys (`> 0`).
                    if !used_discriminator {
                        let mut max_overlap = 0usize;
                        for (_, res) in one.iter().zip(resolved_one.iter()) {
                            let overlap = res
                                .get("properties")
                                .and_then(Value::as_object)
                                .map(|pp| obj.keys().filter(|k| pp.contains_key(*k)).count())
                                .unwrap_or(0);
                            if overlap > max_overlap {
                                max_overlap = overlap;
                            }
                        }
                        if max_overlap > 0 {
                            matched_candidates = one
                                .iter()
                                .zip(resolved_one.iter())
                                .filter(|(_, res)| {
                                    res.get("properties")
                                        .and_then(Value::as_object)
                                        .map(|pp| obj.keys().filter(|k| pp.contains_key(*k)).count())
                                        .unwrap_or(0)
                                        == max_overlap
                                })
                                .map(|(orig, _)| orig)
                                .collect();
                        }
                    }
                }
                let use_union_suggestions = matched_candidates.is_empty() && !union_prop_keys.is_empty();
                let pool: Vec<&Value> = if matched_candidates.is_empty() {
                    one.iter().collect()
                } else {
                    matched_candidates
                };
                let errs: Vec<Violation> = pool
                    .iter()
                    .filter_map(|sub| self.check(sub, inst, p).err())
                    .collect();
                let mut chosen = errs
                    .iter()
                    .filter(|v| v.unknown_key.is_some())
                    .max_by_key(|v| v.pointer.len())
                    .cloned()
                    .or_else(|| errs.into_iter().max_by_key(|v| v.pointer.len()))
                    .unwrap_or_else(|| Violation::at(p));
                if use_union_suggestions {
                    if let Some(uk) = &chosen.unknown_key {
                        chosen.did_you_mean =
                            suggest_keys_from_iter(uk, union_prop_keys.iter().copied());
                    }
                }
                return Err(chosen);
            }
        }
        Ok(())
    }
}

fn json_eq(a: &Value, b: &Value) -> bool {
    match (a, b) {
        (Value::Number(x), Value::Number(y)) => x.as_f64() == y.as_f64(),
        _ => a == b,
    }
}

/// Validate MCP tool arguments against the published schema.
pub fn validate_tool_input(name: &str, args: &Value) -> Result<(), Violation> {
    let r = mcp_registry();
    let schema = r["inputs"].get(name).ok_or_else(|| Violation::at(""))?;
    Validator::new(r).validate(schema, args)
}

/// Validate a harness document against `#/$defs/<def>` of the harness schema.
pub fn validate_harness(def: &str, inst: &Value) -> Result<(), Violation> {
    let r = harness_registry();
    let schema = r["$defs"].get(def).ok_or_else(|| Violation::at(""))?;
    Validator::new(r).validate(schema, inst)
}

/// Recursively verify that EVERY JSON Schema sub-object declaring `"type": "object"`
/// (or `"properties"`) explicitly sets `"additionalProperties": false` (closed-schema invariant).
pub fn verify_recursive_closed_object_schemas(schema: &Value, path: &str) -> Result<(), String> {
    match schema {
        Value::Object(m) => {
            let is_object_schema = m.get("type").and_then(Value::as_str) == Some("object")
                || m.contains_key("properties");
            if is_object_schema
                && m.get("additionalProperties").and_then(Value::as_bool) != Some(false)
            {
                return Err(format!(
                    "open object schema missing additionalProperties=false at {path}"
                ));
            }
            if let Some(props) = m.get("properties").and_then(Value::as_object) {
                for (k, sub) in props {
                    verify_recursive_closed_object_schemas(sub, &format!("{path}/properties/{k}"))?;
                }
            }
            if let Some(defs) = m.get("$defs").and_then(Value::as_object) {
                for (k, sub) in defs {
                    verify_recursive_closed_object_schemas(sub, &format!("{path}/$defs/{k}"))?;
                }
            }
            if let Some(items) = m.get("items") {
                verify_recursive_closed_object_schemas(items, &format!("{path}/items"))?;
            }
            for kw in ["prefixItems", "anyOf", "oneOf", "allOf"] {
                if let Some(arr) = m.get(kw).and_then(Value::as_array) {
                    for (i, sub) in arr.iter().enumerate() {
                        verify_recursive_closed_object_schemas(sub, &format!("{path}/{kw}/{i}"))?;
                    }
                }
            }
            Ok(())
        }
        Value::Array(arr) => {
            for (i, sub) in arr.iter().enumerate() {
                verify_recursive_closed_object_schemas(sub, &format!("{path}/{i}"))?;
            }
            Ok(())
        }
        _ => Ok(()),
    }
}

/// Every pattern used by either schema has a matcher (fail-closed check for tests).
pub fn all_patterns_supported() -> Result<(), String> {
    fn walk(v: &Value, out: &mut Vec<String>) {
        match v {
            Value::Object(m) => {
                for (k, x) in m {
                    if k == "pattern" {
                        if let Some(s) = x.as_str() {
                            out.push(s.to_owned());
                        }
                    }
                    walk(x, out);
                }
            }
            Value::Array(a) => a.iter().for_each(|x| walk(x, out)),
            _ => {}
        }
    }
    let mut pats = Vec::new();
    walk(mcp_registry(), &mut pats);
    walk(harness_registry(), &mut pats);
    for p in pats {
        if pattern_matches(&p, "x").is_none() {
            return Err(p);
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn doc_block(rel: &str, marker: &str) -> String {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join(rel);
        let t = std::fs::read_to_string(path).unwrap();
        let i = t.find(marker).unwrap();
        let j = i + t[i..].find("```json\n").unwrap() + 8;
        let k = j + t[j..].find("```").unwrap();
        t[j..k].to_owned()
    }

    #[test]
    fn embedded_registries_match_binding_docs_byte_for_byte() {
        let doc_mcp: Value =
            serde_json::from_str(&doc_block("../../docs/SCENE_SCHEMA_V1.md", "### Inputs"))
                .expect("SCENE_SCHEMA_V1 inputs JSON parses");
        // All original V1.0 tools from SCENE_SCHEMA_V1.md must remain present in mcp_inputs_v1.json
        // (extended additively with card-16x10/card-4x5 presets, overwrite guard, and V4 authoring tools).
        let doc_tools: BTreeSet<&str> = doc_mcp["inputs"]
            .as_object()
            .unwrap()
            .keys()
            .map(String::as_str)
            .collect();
        assert_eq!(
            HARNESS_JSON,
            doc_block("../../docs/AI_FIGURE_HARNESS.md", "### Closed wire schema")
        );
        let names: BTreeSet<&str> = mcp_registry()["inputs"]
            .as_object()
            .unwrap()
            .keys()
            .map(String::as_str)
            .collect();
        assert!(
            doc_tools.is_subset(&names),
            "V1.0 tools missing from registry: {:?}",
            doc_tools.difference(&names).collect::<Vec<_>>()
        );
        let ours: BTreeSet<&str> = TOOLS.iter().map(|t| t.0).collect();
        assert_eq!(names, ours);
        assert_eq!(ours.len(), 38);
        all_patterns_supported().unwrap();
        for (tool, _) in TOOLS {
            let schema = Value::Object(input_schema(tool).unwrap());
            verify_recursive_closed_object_schemas(&schema, tool).unwrap();
        }
        verify_recursive_closed_object_schemas(&harness_registry()["$defs"], "harness_v1/$defs")
            .unwrap();
    }

    #[test]
    fn validator_enforces_closed_objects_patterns_and_oneof() {
        let ok = serde_json::json!({"query":"receptor","zeroOnly":false,"limit":5});
        validate_tool_input("search_icons", &ok).unwrap();
        let extra = serde_json::json!({"query":"x","zeroOnly":false,"limit":5,"evil":1});
        assert_eq!(validate_tool_input("search_icons", &extra).unwrap_err().pointer, "/evil");
        let lim = serde_json::json!({"query":"x","zeroOnly":false,"limit":51});
        assert_eq!(validate_tool_input("search_icons", &lim).unwrap_err().pointer, "/limit");
        let t = serde_json::json!({"documentId":"d","rev":0,"target":{"format":"svg","dpi":300}});
        assert!(validate_tool_input("run_reviewer_audit", &t).is_err());
        let t = serde_json::json!({"documentId":"d","rev":0,"target":{"format":"png","dpi":300}});
        validate_tool_input("run_reviewer_audit", &t).unwrap();
        let f = serde_json::json!({"file":"../etc/passwd"});
        assert!(validate_tool_input("open_document", &f).is_err());
        let f = serde_json::json!({"file":"figs/a.figsmith"});
        validate_tool_input("open_document", &f).unwrap();
    }
}
