//! Strict JSON intake (duplicate-key rejection) and the deterministic canonical
//! `.figsmith` writer defined in `docs/SCENE_SCHEMA_V1.md` §1.
//!
//! Canonical form: UTF-8, no BOM, LF, two spaces per level, keys sorted by unsigned
//! UTF-8 bytes, one member / element per line, empty containers inline, one space
//! after the colon, JSON short escapes for BS/TAB/LF/FF/CR, lowercase `\u00xx` for
//! the remaining C0 controls, everything else literal, and exactly one final LF.

use std::fmt;

use serde::de::{self, DeserializeSeed, MapAccess, SeqAccess, Visitor};
use serde_json::{Map, Number, Value};

/// Error raised by the strict parser or canonical writer.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CanonError {
    pub message: String,
}

impl fmt::Display for CanonError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}

impl std::error::Error for CanonError {}

/// Maximum nesting depth accepted by the strict parser (scene depth 64 plus record nesting).
pub const MAX_JSON_DEPTH: usize = 256;

struct StrictValue {
    depth: usize,
}

impl<'de> DeserializeSeed<'de> for StrictValue {
    type Value = Value;
    fn deserialize<D: de::Deserializer<'de>>(self, d: D) -> Result<Value, D::Error> {
        d.deserialize_any(StrictVisitor { depth: self.depth })
    }
}

struct StrictVisitor {
    depth: usize,
}

impl<'de> Visitor<'de> for StrictVisitor {
    type Value = Value;

    fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("any JSON value without duplicate object keys")
    }
    fn visit_bool<E>(self, v: bool) -> Result<Value, E> {
        Ok(Value::Bool(v))
    }
    fn visit_i64<E>(self, v: i64) -> Result<Value, E> {
        Ok(Value::Number(v.into()))
    }
    fn visit_u64<E>(self, v: u64) -> Result<Value, E> {
        Ok(Value::Number(v.into()))
    }
    fn visit_f64<E: de::Error>(self, v: f64) -> Result<Value, E> {
        Number::from_f64(v)
            .map(Value::Number)
            .ok_or_else(|| E::custom("non-finite number"))
    }
    fn visit_str<E>(self, v: &str) -> Result<Value, E> {
        Ok(Value::String(v.to_owned()))
    }
    fn visit_string<E>(self, v: String) -> Result<Value, E> {
        Ok(Value::String(v))
    }
    fn visit_unit<E>(self) -> Result<Value, E> {
        Ok(Value::Null)
    }
    fn visit_none<E>(self) -> Result<Value, E> {
        Ok(Value::Null)
    }
    fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Value, A::Error> {
        if self.depth >= MAX_JSON_DEPTH {
            return Err(de::Error::custom("JSON nesting too deep"));
        }
        let mut out = Vec::new();
        while let Some(v) = seq.next_element_seed(StrictValue {
            depth: self.depth + 1,
        })? {
            out.push(v);
        }
        Ok(Value::Array(out))
    }
    fn visit_map<A: MapAccess<'de>>(self, mut map: A) -> Result<Value, A::Error> {
        if self.depth >= MAX_JSON_DEPTH {
            return Err(de::Error::custom("JSON nesting too deep"));
        }
        let mut out = Map::new();
        while let Some(key) = map.next_key::<String>()? {
            if out.contains_key(&key) {
                return Err(de::Error::custom(format!("duplicate object key {key:?}")));
            }
            let v = map.next_value_seed(StrictValue {
                depth: self.depth + 1,
            })?;
            out.insert(key, v);
        }
        Ok(Value::Object(out))
    }
}

/// Parse JSON bytes, rejecting duplicate object keys anywhere in the tree (§1), a BOM,
/// invalid UTF-8 and trailing garbage.
pub fn parse_strict(bytes: &[u8]) -> Result<Value, CanonError> {
    if bytes.starts_with(&[0xEF, 0xBB, 0xBF]) {
        return Err(err("byte order mark is not allowed"));
    }
    let text = std::str::from_utf8(bytes).map_err(|_| err("input is not valid UTF-8"))?;
    let mut de = serde_json::Deserializer::from_str(text);
    let v = StrictValue { depth: 0 }
        .deserialize(&mut de)
        .map_err(|e| err(&e.to_string()))?;
    de.end().map_err(|e| err(&e.to_string()))?;
    Ok(v)
}

fn err(msg: &str) -> CanonError {
    CanonError {
        message: msg.to_owned(),
    }
}

/// Serialize a JSON value tree into canonical `.figsmith` bytes (including the final LF).
pub fn to_canonical_bytes(v: &Value) -> Result<Vec<u8>, CanonError> {
    let mut out = String::with_capacity(4096);
    write_value(&mut out, v, 0)?;
    out.push('\n');
    Ok(out.into_bytes())
}

fn indent(out: &mut String, level: usize) {
    for _ in 0..level {
        out.push_str("  ");
    }
}

fn write_value(out: &mut String, v: &Value, level: usize) -> Result<(), CanonError> {
    match v {
        Value::Null => out.push_str("null"),
        Value::Bool(b) => out.push_str(if *b { "true" } else { "false" }),
        Value::Number(n) => out.push_str(&format_number(n)?),
        Value::String(s) => write_string(out, s),
        Value::Array(items) => {
            if items.is_empty() {
                out.push_str("[]");
            } else {
                out.push_str("[\n");
                for (i, item) in items.iter().enumerate() {
                    indent(out, level + 1);
                    write_value(out, item, level + 1)?;
                    if i + 1 < items.len() {
                        out.push(',');
                    }
                    out.push('\n');
                }
                indent(out, level);
                out.push(']');
            }
        }
        Value::Object(map) => {
            if map.is_empty() {
                out.push_str("{}");
            } else {
                // Sort explicitly by unsigned UTF-8 bytes; never rely on the map's own order
                // (serde_json `preserve_order` may be unified on elsewhere in the build).
                let mut keys: Vec<&String> = map.keys().collect();
                keys.sort_by(|a, b| a.as_bytes().cmp(b.as_bytes()));
                out.push_str("{\n");
                for (i, k) in keys.iter().enumerate() {
                    indent(out, level + 1);
                    write_string(out, k);
                    out.push_str(": ");
                    write_value(out, &map[*k], level + 1)?;
                    if i + 1 < keys.len() {
                        out.push(',');
                    }
                    out.push('\n');
                }
                indent(out, level);
                out.push('}');
            }
        }
    }
    Ok(())
}

/// Format a JSON number canonically: integers verbatim, floats as the exact shortest
/// IEEE-754 round-trip fixed decimal (no exponent, no negative zero, no redundant trailing
/// fractional zeros).
///
/// Cross-language canonical number contract (matched bit-for-bit by TypeScript
/// `apps/web/src/scene/canonical.ts::encodeNumber`):
/// - Non-finite numbers (`NaN`, `±Infinity`) return `Err(CanonError)`.
/// - Both `+0.0` and `-0.0` format as `"0"`.
/// - Finite integer `u64`/`i64` values format verbatim as base-10 integers.
/// - Finite `f64` values format via Rust `Display` (`format!("{f}")`), which implements
///   exact IEEE-754 shortest round-trip decimal conversion with no scientific exponent
///   (e.g., `1e-9` -> `"0.000000001"`, `1e-8` -> `"0.00000001"`, `1e-7` -> `"0.0000001"`,
///   `1e21` -> `"1000000000000000000000"`, `135.0` -> `"135"`).
/// - Domain-specific 3-dp / 6-dp limits for millimeter/point/unit geometry fields are
///   enforced at edit/validation boundaries (`schema.rs`, `round_mm`, `round_pt`,
///   `round_unit`), never by silently truncating scientific floats (such as
///   `DataBoundPlotNode` concentrations or p-values `< 5e-7`) during serialization.
pub fn format_number(n: &Number) -> Result<String, CanonError> {
    if let Some(u) = n.as_u64() {
        return Ok(u.to_string());
    }
    if let Some(i) = n.as_i64() {
        return Ok(i.to_string());
    }
    let f = n.as_f64().ok_or_else(|| err("unrepresentable number"))?;
    format_f64(f)
}

/// Shortest lossless fixed-decimal rendering of a finite `f64` (see [`format_number`]).
pub fn format_f64(f: f64) -> Result<String, CanonError> {
    if !f.is_finite() {
        return Err(err("non-finite number"));
    }
    if f == 0.0 {
        return Ok("0".to_owned());
    }
    // Rust's `Display` for f64 emits the exact IEEE-754 shortest round-trip fixed-decimal
    // representation with no scientific exponent, no trailing `.0`, and no trailing
    // fractional zeros — matching ECMAScript `Number.prototype.toString()` expanded to
    // fixed decimal in `canonical.ts::encodeNumber`.
    Ok(format!("{f}"))
}

/// Round to `dp` decimal places, ties away from zero (§1 edit-boundary rounding).
pub fn round_dp(v: f64, dp: u32) -> f64 {
    let m = 10f64.powi(dp as i32);
    let r = (v * m).round() / m;
    if r == 0.0 {
        0.0
    } else {
        r
    }
}

/// True when `v` has at most `dp` fractional decimal places (and is not `-0.0`).
pub fn has_max_dp(v: f64, dp: u32) -> bool {
    v.is_finite() && !(v == 0.0 && v.is_sign_negative()) && round_dp(v, dp) == v
}

/// Canonical edit-boundary rounding for millimeter coordinates (3 decimal places, no `-0.0`).
pub fn round_mm(v: f64) -> f64 {
    round_dp(v, 3)
}

/// Canonical edit-boundary rounding for point widths/sizes (3 decimal places, no `-0.0`).
pub fn round_pt(v: f64) -> f64 {
    round_dp(v, 3)
}

/// Canonical edit-boundary rounding for unitless ratios / opacities (6 decimal places, no `-0.0`).
pub fn round_unit(v: f64) -> f64 {
    round_dp(v, 6)
}

/// Round all coordinates and optional handles of a [`crate::schema::PathAnchor`] to 3 dp.
pub fn canonicalize_path_anchor(a: &mut crate::schema::PathAnchor) {
    a.x = round_mm(a.x);
    a.y = round_mm(a.y);
    a.in_x = a.in_x.map(round_mm);
    a.in_y = a.in_y.map(round_mm);
    a.out_x = a.out_x.map(round_mm);
    a.out_y = a.out_y.map(round_mm);
}

/// Round an [`crate::schema::ArtboardGuide`] position to 3 dp.
pub fn canonicalize_artboard_guide(g: &mut crate::schema::ArtboardGuide) {
    g.pos_mm = round_mm(g.pos_mm);
}

fn write_string(out: &mut String, s: &str) {
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\u{08}' => out.push_str("\\b"),
            '\t' => out.push_str("\\t"),
            '\n' => out.push_str("\\n"),
            '\u{0C}' => out.push_str("\\f"),
            '\r' => out.push_str("\\r"),
            c if (c as u32) < 0x20 => {
                out.push_str(&format!("\\u{:04x}", c as u32));
            }
            c => out.push(c),
        }
    }
    out.push('"');
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_duplicate_keys_at_any_depth() {
        assert!(parse_strict(br#"{"a":1,"a":2}"#).is_err());
        assert!(parse_strict(br#"{"n":{"x":{"k":1,"k":1}}}"#).is_err());
        assert!(parse_strict(br#"{"a":[{"b":1},{"b":2}]}"#).is_ok());
    }

    #[test]
    fn rejects_bom_and_trailing_garbage() {
        assert!(parse_strict(b"\xEF\xBB\xBF{}").is_err());
        assert!(parse_strict(b"{} x").is_err());
    }

    #[test]
    fn canonical_number_and_string_format() {
        let v: Value = serde_json::json!({
            "b": 135.0, "a": -0.0, "c": 0.1, "d": 1e21, "e": 12.5,
            "s": "q\"\\\u{8}\t\n\u{c}\r\u{1}\u{7f}é"
        });
        let s = String::from_utf8(to_canonical_bytes(&v).unwrap()).unwrap();
        assert_eq!(
            s,
            "{\n  \"a\": 0,\n  \"b\": 135,\n  \"c\": 0.1,\n  \"d\": 1000000000000000000000,\n  \"e\": 12.5,\n  \"s\": \"q\\\"\\\\\\b\\t\\n\\f\\r\\u0001\u{7f}é\"\n}\n"
        );
        assert_eq!(format_f64(0.1 + 0.2).unwrap(), "0.30000000000000004");
        assert_eq!(format_f64(round_dp(0.1 + 0.2, 6)).unwrap(), "0.3");
        assert_eq!(format_f64(1e-9).unwrap(), "0.000000001");
        assert_eq!(format_f64(1e-8).unwrap(), "0.00000001");
        assert_eq!(format_f64(1e-7).unwrap(), "0.0000001");
        assert_eq!(format_f64(-0.0).unwrap(), "0");
        assert!(has_max_dp(12.345, 3));
        assert!(!has_max_dp(12.3456, 3));
        // Exact binary ties round away from zero.
        assert_eq!(round_dp(1.0625, 3), 1.063);
        assert_eq!(round_dp(-1.0625, 3), -1.063);
    }
}
