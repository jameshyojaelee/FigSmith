//! Deterministic bundled font stack (`Ruling R-04`): exactly two unmodified `SIL OFL-1.1`
//! families, **Arimo** (Regular / Bold / Italic / BoldItalic) and **STIX Two Math** (Regular).
//!
//! Fonts are always injected as bytes (`fontdb 0.24` with `default-features = false`: zero
//! `memmap2`, zero `fontconfig`, zero system font scans), so Desktop, CLI and `wasm32` Web
//! Studio resolve text identically. On the web, STIX Two Math can be lazy-loaded and passed to
//! [`FontBundle::from_faces`] later.
//!
//! Generic families (`serif`, `sans-serif`, `monospace`, `cursive`, `fantasy`) and the usvg
//! default family all map to Arimo, so SVGs asking for `Arial` / `Helvetica` / `Liberation Sans`
//! (absent from the bundle) fall back to the metric-compatible Arimo instead of silently
//! dropping text.
//!
//! Codepoints missing from Arimo (math arrows, `⇌`, `⊣`, ...) are rendered with STIX Two Math.
//! usvg 0.51's own fallback (`text/layout.rs::shape_text`) re-shapes the *whole span* with the
//! fallback face whenever that face covers every character, which would turn an entire
//! `IC50 α→β ⇌` label into serif STIX. [`FontBundle::isolate_fallback_runs`] therefore wraps only
//! the runs Arimo cannot render in `<tspan font-family="STIX Two Math">` before parsing, so the
//! fallback is genuinely per codepoint.

use std::borrow::Cow;
use std::sync::Arc;

use skrifa::{FontRef, MetadataProvider};

use crate::PdfBridgeError;

/// Primary bundled sans-serif family (Arial metric-compatible).
pub const PRIMARY_FAMILY: &str = "Arimo";
/// Bundled math / symbol fallback family.
pub const MATH_FAMILY: &str = "STIX Two Math";

/// Role of a face in the bundle.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FaceRole {
    /// Arimo (any style).
    Primary,
    /// STIX Two Math.
    Math,
    /// Any other injected face.
    Other,
}

/// One loaded font file.
#[derive(Clone)]
pub struct FontFace {
    /// File name (for diagnostics / attribution only).
    pub file_name: String,
    /// Raw, unmodified font bytes.
    pub data: Arc<Vec<u8>>,
    /// Role derived from the face's family name.
    pub role: FaceRole,
}

impl std::fmt::Debug for FontFace {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("FontFace")
            .field("file_name", &self.file_name)
            .field("bytes", &self.data.len())
            .field("role", &self.role)
            .finish()
    }
}

/// An immutable set of bundled fonts plus the `fontdb` database built from them.
#[derive(Clone)]
pub struct FontBundle {
    faces: Vec<FontFace>,
    db: Arc<fontdb::Database>,
}

impl std::fmt::Debug for FontBundle {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("FontBundle")
            .field("faces", &self.faces)
            .field("families", &self.families())
            .finish()
    }
}

fn looks_like_sfnt(data: &[u8]) -> bool {
    matches!(
        data.get(0..4),
        Some([0x00, 0x01, 0x00, 0x00]) | Some(b"OTTO") | Some(b"true") | Some(b"ttcf")
    )
}

impl FontBundle {
    /// Build a bundle from `(file_name, bytes)` pairs. Every entry must be a valid TrueType /
    /// OpenType file that `fontdb` can parse; anything else is rejected (no silent skips).
    pub fn from_faces<I, S>(faces: I) -> Result<Self, PdfBridgeError>
    where
        I: IntoIterator<Item = (S, Vec<u8>)>,
        S: Into<String>,
    {
        let mut db = fontdb::Database::new();
        let mut loaded = Vec::new();
        for (name, bytes) in faces {
            let name = name.into();
            if !looks_like_sfnt(&bytes) {
                return Err(PdfBridgeError::Font(format!(
                    "{name}: not a TrueType/OpenType file (bad magic bytes)"
                )));
            }
            let before = db.len();
            db.load_font_data(bytes.clone());
            if db.len() == before {
                return Err(PdfBridgeError::Font(format!(
                    "{name}: fontdb could not parse face"
                )));
            }
            let family = db
                .faces()
                .nth(before)
                .and_then(|f| f.families.first().map(|(n, _)| n.clone()))
                .unwrap_or_default();
            let role = if family.eq_ignore_ascii_case(PRIMARY_FAMILY) {
                FaceRole::Primary
            } else if family.eq_ignore_ascii_case(MATH_FAMILY) {
                FaceRole::Math
            } else {
                FaceRole::Other
            };
            loaded.push(FontFace {
                file_name: name,
                data: Arc::new(bytes),
                role,
            });
        }
        if loaded.is_empty() {
            return Err(PdfBridgeError::Font("no fonts supplied".into()));
        }
        db.set_serif_family(PRIMARY_FAMILY);
        db.set_sans_serif_family(PRIMARY_FAMILY);
        db.set_monospace_family(PRIMARY_FAMILY);
        db.set_cursive_family(PRIMARY_FAMILY);
        db.set_fantasy_family(PRIMARY_FAMILY);
        Ok(Self {
            faces: loaded,
            db: Arc::new(db),
        })
    }

    /// Native convenience loader for the repository layout `assets/fonts/{arimo,stix-two-math}/`.
    /// Loads every `.ttf` / `.otf` file found (sorted by path, so load order is deterministic).
    #[cfg(not(target_arch = "wasm32"))]
    pub fn from_dir(dir: impl AsRef<std::path::Path>) -> Result<Self, PdfBridgeError> {
        fn walk(dir: &std::path::Path, out: &mut Vec<std::path::PathBuf>) -> std::io::Result<()> {
            for entry in std::fs::read_dir(dir)? {
                let path = entry?.path();
                if path.is_dir() {
                    walk(&path, out)?;
                } else if path
                    .extension()
                    .and_then(|e| e.to_str())
                    .map(|e| e.eq_ignore_ascii_case("ttf") || e.eq_ignore_ascii_case("otf"))
                    .unwrap_or(false)
                {
                    out.push(path);
                }
            }
            Ok(())
        }
        let dir = dir.as_ref();
        let mut paths = Vec::new();
        walk(dir, &mut paths)
            .map_err(|e| PdfBridgeError::Font(format!("{}: {e}", dir.display())))?;
        paths.sort();
        let mut faces = Vec::with_capacity(paths.len());
        for p in paths {
            let bytes = std::fs::read(&p)
                .map_err(|e| PdfBridgeError::Font(format!("{}: {e}", p.display())))?;
            let name = p
                .file_name()
                .map(|n| n.to_string_lossy().into_owned())
                .unwrap_or_default();
            faces.push((name, bytes));
        }
        Self::from_faces(faces)
    }

    /// The loaded font files.
    pub fn faces(&self) -> &[FontFace] {
        &self.faces
    }

    /// Shared `fontdb` database (generic families mapped to Arimo).
    pub fn database(&self) -> Arc<fontdb::Database> {
        self.db.clone()
    }

    /// Sorted, de-duplicated family names present in the bundle.
    pub fn families(&self) -> Vec<String> {
        let mut v: Vec<String> = self
            .db
            .faces()
            .filter_map(|f| f.families.first().map(|(n, _)| n.clone()))
            .collect();
        v.sort();
        v.dedup();
        v
    }

    /// `true` if the given family name is present in the bundle.
    pub fn has_family(&self, family: &str) -> bool {
        self.db.faces().any(|f| {
            f.families
                .iter()
                .any(|(n, _)| n.eq_ignore_ascii_case(family))
        })
    }

    /// usvg parsing options with Arimo as the default family. `resources_dir` stays `None`.
    pub fn usvg_options(&self) -> usvg::Options {
        usvg::Options {
            resources_dir: None,
            font_family: PRIMARY_FAMILY.to_string(),
            ..usvg::Options::default()
        }
    }

    /// Parse SVG text into a `usvg` tree using only the bundled fonts.
    ///
    /// External `href`s (file paths, URLs) are never resolved: only `data:` URLs are honoured,
    /// so parsing cannot read the local filesystem.
    pub fn parse_svg(&self, svg: &str) -> Result<usvg::Tree, PdfBridgeError> {
        self.parse_svg_with(svg, &self.usvg_options())
    }

    /// Like [`Self::parse_svg`] with caller-supplied options.
    pub fn parse_svg_with(
        &self,
        svg: &str,
        options: &usvg::Options,
    ) -> Result<usvg::Tree, PdfBridgeError> {
        let svg = self.isolate_fallback_runs(svg);
        let db = self.db.clone();
        let resolver = BundleResolver {
            inner: usvg::FontdbResolver::new(move || db),
            auto_fallback: !self.has_math_face(),
        };
        let resolvers = usvg::Resolvers {
            image_href: usvg::ImageHrefResolver {
                resolve_data: usvg::ImageHrefResolver::default_data_resolver(),
                resolve_string: Box::new(|_, _, _| None),
            },
            font: &resolver,
        };
        usvg::Tree::from_str(&svg, options, &resolvers)
            .map_err(|e| PdfBridgeError::SvgParse(e.to_string()))
    }

    fn has_math_face(&self) -> bool {
        self.faces.iter().any(|f| f.role == FaceRole::Math)
    }

    /// Wrap every run of characters that no Arimo style can render (but STIX Two Math can) in
    /// `<tspan font-family="STIX Two Math">`, inside `<text>` / `<tspan>` / `<textPath>` only.
    /// Returns the input unchanged when nothing needs isolating, when the bundle has no math
    /// face, or when the XML does not parse (usvg then reports the error).
    pub fn isolate_fallback_runs<'s>(&self, svg: &'s str) -> Cow<'s, str> {
        let primary: Vec<FontRef> = self
            .faces
            .iter()
            .filter(|f| f.role == FaceRole::Primary)
            .filter_map(|f| FontRef::new(f.data.as_slice()).ok())
            .collect();
        let math: Vec<FontRef> = self
            .faces
            .iter()
            .filter(|f| f.role == FaceRole::Math)
            .filter_map(|f| FontRef::new(f.data.as_slice()).ok())
            .collect();
        if primary.is_empty() || math.is_empty() {
            return Cow::Borrowed(svg);
        }
        let primary_maps: Vec<_> = primary.iter().map(|f| f.charmap()).collect();
        let math_maps: Vec<_> = math.iter().map(|f| f.charmap()).collect();
        let needs_math = |c: char| {
            !c.is_whitespace()
                && !primary_maps.iter().all(|m| m.map(c).is_some())
                && math_maps.iter().any(|m| m.map(c).is_some())
        };

        let opts = usvg::roxmltree::ParsingOptions {
            allow_dtd: !svg.contains("<!ENTITY"),
            nodes_limit: 500_000,
            ..Default::default()
        };
        let Ok(doc) = usvg::roxmltree::Document::parse_with_options(svg, opts) else {
            return Cow::Borrowed(svg);
        };
        const SVG_NS: &str = "http://www.w3.org/2000/svg";
        let mut edits: Vec<(std::ops::Range<usize>, String)> = Vec::new();
        for node in doc.descendants().filter(|n| n.is_text()) {
            let Some(parent) = node.parent_element() else {
                continue;
            };
            let tn = parent.tag_name();
            if tn.namespace() != Some(SVG_NS) || !matches!(tn.name(), "text" | "tspan" | "textPath")
            {
                continue;
            }
            let start = node.range().start;
            let end = if let Some(next) = node.next_sibling() {
                next.range().start
            } else {
                let p_end = parent.range().end;
                svg.get(start..p_end)
                    .and_then(|tail| tail.rfind("</").map(|rel| start + rel))
                    .unwrap_or(node.range().end)
            };
            if end < start || end > svg.len() {
                continue;
            }
            let range = start..end;
            let raw = &svg[range.clone()];
            let normalized = normalize_cdata_in_raw_text(raw);
            if let Some(rewritten) = wrap_math_runs(&normalized, &needs_math) {
                edits.push((range, rewritten));
            }
        }
        if edits.is_empty() {
            return Cow::Borrowed(svg);
        }
        let mut out = String::with_capacity(svg.len() + edits.len() * 48);
        let mut last = 0;
        for (r, text) in edits {
            out.push_str(&svg[last..r.start]);
            out.push_str(&text);
            last = r.end;
        }
        out.push_str(&svg[last..]);
        Cow::Owned(out)
    }
}

/// Font resolver used for every parse.
///
/// When STIX Two Math is bundled, usvg's automatic fallback is disabled: usvg 0.51 shapes a
/// whole text chunk with the first span's font and, as soon as one glyph is missing, replaces
/// *every* glyph with the first fallback face that covers the full chunk (STIX covers Latin), see
/// `usvg/src/text/layout.rs` `shape_text` / `process_chunk`. Instead, uncovered codepoints are
/// pre-isolated into STIX `<tspan>`s by [`FontBundle::isolate_fallback_runs`], and usvg's span
/// merge overwrites exactly those clusters.
struct BundleResolver {
    inner: usvg::FontdbResolver,
    auto_fallback: bool,
}

impl usvg::FontResolver for BundleResolver {
    fn select_font(&self, font: &usvg::Font) -> Option<usvg::FontKey> {
        self.inner.select_font(font)
    }

    fn select_fallback(
        &self,
        c: char,
        font: &usvg::Font,
        used: &[usvg::FontKey],
    ) -> Option<usvg::FontKey> {
        if self.auto_fallback {
            self.inner.select_fallback(c, font, used)
        } else {
            None
        }
    }

    fn load(&self, key: usvg::FontKey) -> Option<usvg::FontData> {
        self.inner.load(key)
    }
}

/// Decode one XML entity at the start of `s` (`&amp;`, `&#x21CC;`, ...). Returns the char (if
/// known) and the raw byte length.
fn decode_entity(s: &str) -> Option<(Option<char>, usize)> {
    let end = s.find(';')?;
    if end > 12 {
        return None;
    }
    let body = &s[1..end];
    let c = match body {
        "amp" => Some('&'),
        "lt" => Some('<'),
        "gt" => Some('>'),
        "quot" => Some('"'),
        "apos" => Some('\''),
        b if b.starts_with("#x") || b.starts_with("#X") => u32::from_str_radix(&b[2..], 16)
            .ok()
            .and_then(char::from_u32),
        b if b.starts_with('#') => b[1..].parse::<u32>().ok().and_then(char::from_u32),
        _ => None,
    };
    Some((c, end + 1))
}

/// Replace any `<![CDATA[...]]>` segments inside a raw XML text slice with XML-escaped plain text
/// so `wrap_math_runs` never injects `<tspan>` markup inside a CDATA block and still isolates
/// fallback math glyphs inside pure or mixed CDATA text nodes.
fn normalize_cdata_in_raw_text(raw: &str) -> Cow<'_, str> {
    if !raw.contains("<![CDATA[") {
        return Cow::Borrowed(raw);
    }
    let mut out = String::with_capacity(raw.len());
    let mut rest = raw;
    while let Some(start) = rest.find("<![CDATA[") {
        out.push_str(&rest[..start]);
        let after_open = &rest[start + 9..];
        let Some(end) = after_open.find("]]>") else {
            out.push_str(&rest[start..]);
            return Cow::Owned(out);
        };
        for ch in after_open[..end].chars() {
            match ch {
                '&' => out.push_str("&amp;"),
                '<' => out.push_str("&lt;"),
                '>' => out.push_str("&gt;"),
                _ => out.push(ch),
            }
        }
        rest = &after_open[end + 3..];
    }
    out.push_str(rest);
    Cow::Owned(out)
}

fn wrap_math_runs(raw: &str, needs_math: &dyn Fn(char) -> bool) -> Option<String> {
    let mut out = String::with_capacity(raw.len() + 48);
    let mut in_run = false;
    let mut changed = false;
    let mut i = 0;
    while i < raw.len() {
        let rest = &raw[i..];
        let (c, len) = if rest.starts_with('&') {
            match decode_entity(rest) {
                Some(v) => v,
                None => (Some('&'), 1),
            }
        } else {
            let ch = rest.chars().next()?;
            (Some(ch), ch.len_utf8())
        };
        let math = c.map(needs_math).unwrap_or(false);
        if math && !in_run {
            out.push_str("<tspan font-family=\"");
            out.push_str(MATH_FAMILY);
            out.push_str("\">");
            in_run = true;
            changed = true;
        } else if !math && in_run {
            out.push_str("</tspan>");
            in_run = false;
        }
        out.push_str(&rest[..len]);
        i += len;
    }
    if in_run {
        out.push_str("</tspan>");
    }
    changed.then_some(out)
}
