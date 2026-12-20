//! Minimal RFC 8259 JSON reader for SigCurve plate handoff payloads.
//!
//! `figsmith-bio`'s manifest carries `serde` but not `serde_json`; this ~200
//! line reader keeps the crate dependency-light while accepting the exact
//! `PlateImportResult` / `ParsedPlateRead` shapes. Object keys keep insertion
//! order (Vec, not HashMap) for determinism. Nesting depth is capped.

use crate::{BioGeometryError, BioResult};

#[derive(Debug, Clone, PartialEq)]
pub enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>),
}

impl Json {
    pub fn get(&self, key: &str) -> Option<&Json> {
        match self {
            Json::Obj(kv) => kv.iter().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }
    pub fn as_str(&self) -> Option<&str> {
        match self {
            Json::Str(s) => Some(s),
            _ => None,
        }
    }
    pub fn as_arr(&self) -> Option<&[Json]> {
        match self {
            Json::Arr(a) => Some(a),
            _ => None,
        }
    }
}

const MAX_DEPTH: usize = 64;

struct P<'a> {
    b: &'a [u8],
    i: usize,
}

fn err<T>(msg: &str, i: usize) -> BioResult<T> {
    Err(BioGeometryError::Parse(format!("json: {msg} at byte {i}")))
}

impl<'a> P<'a> {
    fn ws(&mut self) {
        while self.i < self.b.len() && matches!(self.b[self.i], b' ' | b'\t' | b'\n' | b'\r') {
            self.i += 1;
        }
    }
    fn eat(&mut self, lit: &str) -> bool {
        if self.b[self.i..].starts_with(lit.as_bytes()) {
            self.i += lit.len();
            true
        } else {
            false
        }
    }
    fn value(&mut self, depth: usize) -> BioResult<Json> {
        if depth > MAX_DEPTH {
            return err("nesting too deep", self.i);
        }
        self.ws();
        let Some(&c) = self.b.get(self.i) else {
            return err("unexpected end", self.i);
        };
        match c {
            b'{' => {
                self.i += 1;
                let mut kv = Vec::new();
                self.ws();
                if self.b.get(self.i) == Some(&b'}') {
                    self.i += 1;
                    return Ok(Json::Obj(kv));
                }
                loop {
                    self.ws();
                    if self.b.get(self.i) != Some(&b'"') {
                        return err("expected key", self.i);
                    }
                    let k = self.string()?;
                    self.ws();
                    if self.b.get(self.i) != Some(&b':') {
                        return err("expected ':'", self.i);
                    }
                    self.i += 1;
                    let v = self.value(depth + 1)?;
                    kv.push((k, v));
                    self.ws();
                    match self.b.get(self.i) {
                        Some(b',') => self.i += 1,
                        Some(b'}') => {
                            self.i += 1;
                            return Ok(Json::Obj(kv));
                        }
                        _ => return err("expected ',' or '}'", self.i),
                    }
                }
            }
            b'[' => {
                self.i += 1;
                let mut arr = Vec::new();
                self.ws();
                if self.b.get(self.i) == Some(&b']') {
                    self.i += 1;
                    return Ok(Json::Arr(arr));
                }
                loop {
                    arr.push(self.value(depth + 1)?);
                    self.ws();
                    match self.b.get(self.i) {
                        Some(b',') => self.i += 1,
                        Some(b']') => {
                            self.i += 1;
                            return Ok(Json::Arr(arr));
                        }
                        _ => return err("expected ',' or ']'", self.i),
                    }
                }
            }
            b'"' => Ok(Json::Str(self.string()?)),
            b't' if self.eat("true") => Ok(Json::Bool(true)),
            b'f' if self.eat("false") => Ok(Json::Bool(false)),
            b'n' if self.eat("null") => Ok(Json::Null),
            b'-' | b'0'..=b'9' => {
                let st = self.i;
                while self.i < self.b.len()
                    && matches!(
                        self.b[self.i],
                        b'-' | b'+' | b'.' | b'e' | b'E' | b'0'..=b'9'
                    )
                {
                    self.i += 1;
                }
                let s = std::str::from_utf8(&self.b[st..self.i]).unwrap_or("");
                s.parse::<f64>()
                    .map(Json::Num)
                    .or_else(|_| err("bad number", st))
            }
            _ => err("unexpected character", self.i),
        }
    }
    fn hex4(&mut self) -> BioResult<u32> {
        let Some(h) = self.b.get(self.i..self.i + 4) else {
            return err("short \\u escape", self.i);
        };
        let s = std::str::from_utf8(h).unwrap_or("");
        let v = u32::from_str_radix(s, 16).or_else(|_| err("bad \\u escape", self.i))?;
        self.i += 4;
        Ok(v)
    }
    fn string(&mut self) -> BioResult<String> {
        self.i += 1; // opening quote
        let mut out = String::new();
        loop {
            let Some(&c) = self.b.get(self.i) else {
                return err("unterminated string", self.i);
            };
            match c {
                b'"' => {
                    self.i += 1;
                    return Ok(out);
                }
                b'\\' => {
                    self.i += 1;
                    let Some(&e) = self.b.get(self.i) else {
                        return err("bad escape", self.i);
                    };
                    self.i += 1;
                    match e {
                        b'"' => out.push('"'),
                        b'\\' => out.push('\\'),
                        b'/' => out.push('/'),
                        b'b' => out.push('\u{8}'),
                        b'f' => out.push('\u{c}'),
                        b'n' => out.push('\n'),
                        b'r' => out.push('\r'),
                        b't' => out.push('\t'),
                        b'u' => {
                            let mut cp = self.hex4()?;
                            if (0xD800..0xDC00).contains(&cp) && self.eat("\\u") {
                                let lo = self.hex4()?;
                                cp = 0x10000
                                    + ((cp - 0xD800) << 10)
                                    + (lo.wrapping_sub(0xDC00) & 0x3FF);
                            }
                            out.push(char::from_u32(cp).unwrap_or('\u{FFFD}'));
                        }
                        _ => return err("bad escape", self.i),
                    }
                }
                _ => {
                    // copy one UTF-8 scalar
                    let st = self.i;
                    let len = match c {
                        0x00..=0x7F => 1,
                        0xC0..=0xDF => 2,
                        0xE0..=0xEF => 3,
                        _ => 4,
                    };
                    let end = (st + len).min(self.b.len());
                    out.push_str(std::str::from_utf8(&self.b[st..end]).unwrap_or("\u{FFFD}"));
                    self.i = end;
                }
            }
        }
    }
}

/// Parse a JSON document (BOM tolerated).
pub fn parse(text: &str) -> BioResult<Json> {
    let text = text.strip_prefix('\u{FEFF}').unwrap_or(text);
    let mut p = P {
        b: text.as_bytes(),
        i: 0,
    };
    let v = p.value(0)?;
    p.ws();
    if p.i != p.b.len() {
        return err("trailing characters", p.i);
    }
    Ok(v)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_nested() {
        let v = parse(r#"{"a":[1,-2.5e1,null,"xµ"],"b":{"c":true}}"#).unwrap();
        assert_eq!(v.get("a").unwrap().as_arr().unwrap()[1], Json::Num(-25.0));
        assert_eq!(
            v.get("a").unwrap().as_arr().unwrap()[3],
            Json::Str("x\u{b5}".into())
        );
        assert!(parse("[1,]").is_err());
        assert!(parse(&"[".repeat(100)).is_err());
    }
}
