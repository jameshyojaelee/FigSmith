//! `.figsmith` (canonical plain JSON) and `.figsmithz` (portable ZIP) codecs, R-03 and §4.
//!
//! * Plain: first byte `{`, strict duplicate-key-free JSON, exact `schemaVersion`, closed
//!   records, full semantic validation; written back as canonical bytes.
//! * Portable: magic `PK\x03\x04`; written with the pure-Rust `zip` crate as lexically
//!   sorted **stored** entries dated 1980-01-01 00:00:00 with no extra fields or comments;
//!   read through a strict structural validator (local vs central headers, CRC, names,
//!   limits) with `flate2` (miniz_oxide) inflating any deflated entry from other writers.

use std::collections::{BTreeMap, BTreeSet};
use std::io::{Cursor, Read, Write};

use crate::canon::{parse_strict, to_canonical_bytes};
use crate::error::{Failure, FailureCode};
use crate::schema::{
    validate, validate_without_motion, FigSmithDocV1, HashHex, Mime, SceneTree,
    SCHEMA_VERSION_LITERAL,
};
use crate::sha256_hex;

/// ZIP local file header magic.
pub const ZIP_MAGIC: [u8; 4] = *b"PK\x03\x04";
/// Plain-file cache directory for blobs > 32 KiB (gitignored).
pub const CACHE_DIR: &str = ".figsmith-cache";
/// Bundle limits (§4).
pub const MAX_ENTRIES: usize = 32_768;
pub const MAX_TOTAL_BYTES: u64 = 2 * 1024 * 1024 * 1024;
pub const MAX_SCENE_OR_MEDIA_BYTES: u64 = 32 * 1024 * 1024;
pub const MAX_SVG_BYTES: u64 = 2 * 1024 * 1024;
pub const MAX_PREVIEW_PDF_BYTES: u64 = 128 * 1024 * 1024;
pub const MAX_IMAGE_PIXELS: u64 = 64_000_000;

pub const ENTRY_SCENE: &str = "scene.figsmith";
pub const ENTRY_THUMBNAIL: &str = "preview/thumbnail.png";
pub const ENTRY_PREVIEW_PDF: &str = "preview/preview.pdf";

/// Sniffed container kind.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FileKind {
    /// `.figsmith` plain canonical JSON.
    Plain,
    /// `.figsmithz` portable ZIP bundle.
    Portable,
}

/// Sniff bytes before trusting any extension (§4).
pub fn sniff(bytes: &[u8]) -> Result<FileKind, Failure> {
    if bytes.first() == Some(&b'{') {
        Ok(FileKind::Plain)
    } else if bytes.starts_with(&ZIP_MAGIC) {
        Ok(FileKind::Portable)
    } else {
        Err(Failure::invalid(""))
    }
}

/// Relative cache path for a content-addressed blob (`.figsmith-cache/<sha256>`, no extension).
pub fn cache_path(hash: &HashHex) -> String {
    format!("{CACHE_DIR}/{hash}")
}

/// Decode and fully validate a plain `.figsmith` document.
pub fn decode_plain(bytes: &[u8]) -> Result<FigSmithDocV1, Failure> {
    decode_plain_with_tree(bytes).map(|(d, _)| d)
}

/// Decode plain bytes, returning the document and its resolved scene tree.
pub fn decode_plain_with_tree(bytes: &[u8]) -> Result<(FigSmithDocV1, SceneTree), Failure> {
    if bytes.first() != Some(&b'{') {
        return Err(Failure::invalid(""));
    }
    if bytes.len() as u64 > MAX_SCENE_OR_MEDIA_BYTES {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let value = parse_strict(bytes).map_err(|_| Failure::invalid(""))?;
    match value.get("schemaVersion") {
        Some(serde_json::Value::String(s)) if s == SCHEMA_VERSION_LITERAL => {}
        Some(serde_json::Value::String(s)) if s.starts_with("figsmith-v") => {
            return Err(Failure::new(
                FailureCode::UnsupportedVersion,
                "/schemaVersion",
            ))
        }
        _ => return Err(Failure::invalid("/schemaVersion")),
    }
    let doc: FigSmithDocV1 = serde_json::from_value(value).map_err(|_| Failure::invalid(""))?;
    let tree = validate(&doc)?;
    Ok((doc, tree))
}

/// Validate and encode canonical `.figsmith` bytes.
pub fn encode_plain(doc: &FigSmithDocV1) -> Result<Vec<u8>, Failure> {
    validate(doc)?;
    encode_plain_unchecked(doc)
}

/// Canonical bytes without semantic validation (used for undo snapshots and diffing).
pub fn encode_plain_unchecked(doc: &FigSmithDocV1) -> Result<Vec<u8>, Failure> {
    let v = serde_json::to_value(doc).map_err(|_| Failure::invalid(""))?;
    to_canonical_bytes(&v).map_err(|_| Failure::invalid(""))
}

/// SHA-256 of the canonical document bytes (PDF metadata `document_sha256`).
pub fn document_sha256(doc: &FigSmithDocV1) -> Result<String, Failure> {
    Ok(sha256_hex(&encode_plain(doc)?))
}

// ---------------------------------------------------------------------------------------------
// Portable bundle
// ---------------------------------------------------------------------------------------------

/// Decoded contents of a `.figsmithz` archive.
#[derive(Debug, Clone, PartialEq)]
pub struct PortableBundle {
    pub document: FigSmithDocV1,
    /// `icons/<sha256>.svg`: sanitized original and normalized variants, keyed by digest.
    pub icons: BTreeMap<HashHex, Vec<u8>>,
    /// `assets/<sha256>`: every referenced media blob including retained history.
    pub assets: BTreeMap<HashHex, Vec<u8>>,
    /// `preview/thumbnail.png` (sRGB, longest edge 512 px). Untrusted, never authoritative.
    pub thumbnail_png: Vec<u8>,
    /// `preview/preview.pdf` full-page PDF. Untrusted, never authoritative.
    pub preview_pdf: Vec<u8>,
}

/// Digests the document requires inside a bundle: (icons, assets).
pub fn required_digests(doc: &FigSmithDocV1) -> (BTreeSet<HashHex>, BTreeSet<HashHex>) {
    let mut icons = BTreeSet::new();
    for c in doc.attribution.values() {
        icons.insert(c.sha256_norm.clone());
        icons.insert(c.sha256_verbatim.clone());
    }
    let mut assets = BTreeSet::new();
    for s in doc.provenance.values() {
        for e in &s.history {
            assets.insert(e.media.sha256.clone());
        }
    }
    (icons, assets)
}

fn check_svg(bytes: &[u8], allow_embedded_raster: bool) -> Result<String, Failure> {
    if bytes.len() as u64 > MAX_SVG_BYTES {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let text = std::str::from_utf8(bytes).map_err(|_| Failure::invalid(""))?;
    let cfg = figsmith_svg::firewall::FirewallConfig {
        allow_embedded_raster,
        ..Default::default()
    };
    figsmith_svg::firewall::sanitize_and_validate(text, &cfg)
        .map(|p| p.clean_xml)
        .map_err(|_| Failure::new(FailureCode::Forbidden, ""))
}

/// PNG signature + IHDR dimensions.
pub fn png_dimensions(bytes: &[u8]) -> Option<(u32, u32)> {
    const SIG: [u8; 8] = [0x89, b'P', b'N', b'G', 0x0D, 0x0A, 0x1A, 0x0A];
    if bytes.len() < 24 || bytes[..8] != SIG || &bytes[12..16] != b"IHDR" {
        return None;
    }
    let w = u32::from_be_bytes([bytes[16], bytes[17], bytes[18], bytes[19]]);
    let h = u32::from_be_bytes([bytes[20], bytes[21], bytes[22], bytes[23]]);
    Some((w, h))
}

fn check_png_area(bytes: &[u8]) -> Result<(u32, u32), Failure> {
    let (w, h) = png_dimensions(bytes).ok_or_else(|| Failure::invalid(""))?;
    if w == 0 || h == 0 || (w as u64) * (h as u64) > MAX_IMAGE_PIXELS {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    Ok((w, h))
}

fn check_media_blobs(
    doc: &FigSmithDocV1,
    assets: &BTreeMap<HashHex, Vec<u8>>,
) -> Result<(), Failure> {
    for (k, s) in &doc.provenance {
        for (i, e) in s.history.iter().enumerate() {
            let ptr = format!("/provenance/{k}/history/{i}/media");
            let blob = assets
                .get(&e.media.sha256)
                .ok_or_else(|| Failure::new(FailureCode::NotFound, ptr.clone()))?;
            if blob.len() as u64 != e.media.bytes {
                return Err(Failure::new(FailureCode::HashMismatch, ptr));
            }
            match e.media.mime {
                Mime::Png => {
                    let (w, h) = check_png_area(blob)?;
                    if Some([w, h]) != e.media.native_px {
                        return Err(Failure::invalid(format!("{ptr}/nativePx")));
                    }
                }
                Mime::Svg => {
                    check_svg(blob, true)?;
                }
                Mime::Json => {
                    parse_strict(blob).map_err(|_| Failure::invalid(ptr.clone()))?;
                }
            }
        }
    }
    Ok(())
}

fn check_bundle_contents(b: &PortableBundle) -> Result<(), Failure> {
    validate(&b.document)?;
    let (need_icons, need_assets) = required_digests(&b.document);
    for (h, bytes) in b.icons.iter().chain(b.assets.iter()) {
        if sha256_hex(bytes) != h.as_str() {
            return Err(Failure::new(FailureCode::HashMismatch, ""));
        }
    }
    let have_icons: BTreeSet<HashHex> = b.icons.keys().cloned().collect();
    let have_assets: BTreeSet<HashHex> = b.assets.keys().cloned().collect();
    if have_icons != need_icons || have_assets != need_assets {
        // Missing referenced bytes or unexpected extra entries.
        return Err(Failure::new(FailureCode::NotFound, ""));
    }
    for bytes in b.icons.values() {
        check_svg(bytes, false)?;
    }
    for bytes in b.assets.values() {
        if bytes.len() as u64 > MAX_SCENE_OR_MEDIA_BYTES {
            return Err(Failure::new(FailureCode::Limit, ""));
        }
    }
    check_media_blobs(&b.document, &b.assets)?;
    let (tw, th) = check_png_area(&b.thumbnail_png)?;
    if tw.max(th) != 512 {
        return Err(Failure::invalid("/preview/thumbnail.png"));
    }
    if !b.preview_pdf.starts_with(b"%PDF-") || b.preview_pdf.len() as u64 > MAX_PREVIEW_PDF_BYTES {
        return Err(Failure::invalid("/preview/preview.pdf"));
    }
    Ok(())
}

/// Write a deterministic portable bundle. Rejects incomplete bundles.
pub fn write_portable(b: &PortableBundle) -> Result<Vec<u8>, Failure> {
    check_bundle_contents(b)?;
    let mut entries: Vec<(String, &[u8])> = Vec::new();
    let scene = encode_plain(&b.document)?;
    entries.push((ENTRY_SCENE.to_owned(), &scene));
    for (h, bytes) in &b.icons {
        entries.push((format!("icons/{h}.svg"), bytes));
    }
    for (h, bytes) in &b.assets {
        entries.push((format!("assets/{h}"), bytes));
    }
    entries.push((ENTRY_THUMBNAIL.to_owned(), &b.thumbnail_png));
    entries.push((ENTRY_PREVIEW_PDF.to_owned(), &b.preview_pdf));
    entries.sort_by(|a, b| a.0.as_bytes().cmp(b.0.as_bytes()));

    let mut zw = zip::ZipWriter::new(Cursor::new(Vec::new()));
    let opts = zip::write::SimpleFileOptions::default()
        .compression_method(zip::CompressionMethod::Stored)
        .last_modified_time(zip::DateTime::DEFAULT)
        .unix_permissions(0o644);
    for (name, bytes) in &entries {
        zw.start_file(name.as_str(), opts)
            .map_err(|_| Failure::new(FailureCode::Io, ""))?;
        zw.write_all(bytes)
            .map_err(|_| Failure::new(FailureCode::Io, ""))?;
    }
    let out = zw
        .finish()
        .map_err(|_| Failure::new(FailureCode::Io, ""))?
        .into_inner();
    // Self-check: the bytes we emit must satisfy our own strict reader.
    read_portable(&out)?;
    Ok(out)
}

fn u16_at(b: &[u8], o: usize) -> Option<u16> {
    b.get(o..o + 2).map(|s| u16::from_le_bytes([s[0], s[1]]))
}
fn u32_at(b: &[u8], o: usize) -> Option<u32> {
    b.get(o..o + 4)
        .map(|s| u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
}

/// One validated archive member.
#[derive(Debug, Clone)]
pub struct ZipMember {
    pub name: String,
    pub method: u16,
    pub crc32: u32,
    pub data: Vec<u8>,
}

fn bad() -> Failure {
    Failure::invalid("")
}

fn entry_kind_allowed(name: &str) -> bool {
    if name == ENTRY_SCENE || name == ENTRY_THUMBNAIL || name == ENTRY_PREVIEW_PDF {
        return true;
    }
    if let Some(rest) = name.strip_prefix("icons/") {
        if let Some(h) = rest.strip_suffix(".svg") {
            return crate::schema::is_valid_hash(h);
        }
        return false;
    }
    if let Some(h) = name.strip_prefix("assets/") {
        return crate::schema::is_valid_hash(h);
    }
    false
}

fn entry_limit(name: &str) -> u64 {
    if name.starts_with("icons/") {
        MAX_SVG_BYTES
    } else if name == ENTRY_PREVIEW_PDF {
        MAX_PREVIEW_PDF_BYTES
    } else {
        MAX_SCENE_OR_MEDIA_BYTES
    }
}

/// Strict structural ZIP parse: validates everything before extracting anything.
pub fn read_zip_strict(bytes: &[u8]) -> Result<Vec<ZipMember>, Failure> {
    if !bytes.starts_with(&ZIP_MAGIC) || bytes.len() < 22 {
        return Err(bad());
    }
    // EOCD must be the final 22 bytes (no archive comment).
    let eocd = bytes.len() - 22;
    if u32_at(bytes, eocd) != Some(0x0605_4b50) {
        return Err(bad());
    }
    let disk = u16_at(bytes, eocd + 4).ok_or_else(bad)?;
    let cd_disk = u16_at(bytes, eocd + 6).ok_or_else(bad)?;
    let n_disk = u16_at(bytes, eocd + 8).ok_or_else(bad)? as usize;
    let n_total = u16_at(bytes, eocd + 10).ok_or_else(bad)? as usize;
    let cd_size = u32_at(bytes, eocd + 12).ok_or_else(bad)? as usize;
    let cd_off = u32_at(bytes, eocd + 16).ok_or_else(bad)? as usize;
    let comment_len = u16_at(bytes, eocd + 20).ok_or_else(bad)?;
    if disk != 0 || cd_disk != 0 || n_disk != n_total || comment_len != 0 {
        return Err(bad());
    }
    if n_total == 0xFFFF || cd_off == 0xFFFF_FFFF {
        return Err(bad()); // ZIP64 is never emitted and never accepted.
    }
    if n_total > MAX_ENTRIES {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    if cd_off.checked_add(cd_size) != Some(eocd) {
        return Err(bad());
    }

    let mut members = Vec::with_capacity(n_total);
    let mut seen = BTreeSet::new();
    let mut seen_folded = BTreeSet::new();
    let mut p = cd_off;
    let mut next_local_min = 0usize;
    let mut total: u64 = 0;
    for _ in 0..n_total {
        if u32_at(bytes, p) != Some(0x0201_4b50) {
            return Err(bad());
        }
        let flags = u16_at(bytes, p + 8).ok_or_else(bad)?;
        let method = u16_at(bytes, p + 10).ok_or_else(bad)?;
        let time = u16_at(bytes, p + 12).ok_or_else(bad)?;
        let date = u16_at(bytes, p + 14).ok_or_else(bad)?;
        let crc = u32_at(bytes, p + 16).ok_or_else(bad)?;
        let csize = u32_at(bytes, p + 20).ok_or_else(bad)? as usize;
        let usize_ = u32_at(bytes, p + 24).ok_or_else(bad)? as usize;
        let nlen = u16_at(bytes, p + 28).ok_or_else(bad)? as usize;
        let elen = u16_at(bytes, p + 30).ok_or_else(bad)?;
        let clen = u16_at(bytes, p + 32).ok_or_else(bad)?;
        let disk_start = u16_at(bytes, p + 34).ok_or_else(bad)?;
        let ext_attr = u32_at(bytes, p + 38).ok_or_else(bad)?;
        let local = u32_at(bytes, p + 42).ok_or_else(bad)? as usize;
        let name_bytes = bytes.get(p + 46..p + 46 + nlen).ok_or_else(bad)?;
        if elen != 0 || clen != 0 || disk_start != 0 {
            return Err(bad());
        }
        // Encryption (bit 0), data descriptors (bit 3), strong encryption (bit 6) rejected.
        if flags & 0b0100_1001 != 0 || (method != 0 && method != 8) {
            return Err(bad());
        }
        let unix_mode = ext_attr >> 16;
        let file_type = unix_mode & 0o170000;
        if file_type != 0 && file_type != 0o100000 {
            return Err(bad()); // directories, symlinks and other linked entries
        }
        let name = std::str::from_utf8(name_bytes)
            .map_err(|_| bad())?
            .to_owned();
        if name.starts_with('/')
            || name.contains('\\')
            || name.contains("..")
            || name.ends_with('/')
        {
            return Err(bad());
        }
        if !entry_kind_allowed(&name) {
            return Err(bad());
        }
        if !seen.insert(name.clone()) || !seen_folded.insert(name.to_ascii_lowercase()) {
            return Err(bad()); // duplicates or case collisions
        }
        if usize_ as u64 > entry_limit(&name) || csize as u64 > entry_limit(&name) {
            return Err(Failure::new(FailureCode::Limit, ""));
        }
        total += usize_ as u64;
        if total > MAX_TOTAL_BYTES {
            return Err(Failure::new(FailureCode::Limit, ""));
        }
        // Local header must match the central record exactly.
        if local < next_local_min || u32_at(bytes, local) != Some(0x0403_4b50) {
            return Err(bad());
        }
        let l_flags = u16_at(bytes, local + 6).ok_or_else(bad)?;
        let l_method = u16_at(bytes, local + 8).ok_or_else(bad)?;
        let l_time = u16_at(bytes, local + 10).ok_or_else(bad)?;
        let l_date = u16_at(bytes, local + 12).ok_or_else(bad)?;
        let l_crc = u32_at(bytes, local + 14).ok_or_else(bad)?;
        let l_csize = u32_at(bytes, local + 18).ok_or_else(bad)? as usize;
        let l_usize = u32_at(bytes, local + 22).ok_or_else(bad)? as usize;
        let l_nlen = u16_at(bytes, local + 26).ok_or_else(bad)? as usize;
        let l_elen = u16_at(bytes, local + 28).ok_or_else(bad)? as usize;
        let l_name = bytes.get(local + 30..local + 30 + l_nlen).ok_or_else(bad)?;
        if l_flags != flags
            || l_method != method
            || l_time != time
            || l_date != date
            || l_crc != crc
            || l_csize != csize
            || l_usize != usize_
            || l_name != name_bytes
            || l_elen != 0
        {
            return Err(bad());
        }
        let data_start = local + 30 + l_nlen;
        let data_end = data_start.checked_add(csize).ok_or_else(bad)?;
        if data_end > cd_off {
            return Err(bad());
        }
        next_local_min = data_end;
        let raw = &bytes[data_start..data_end];
        let data = match method {
            0 => {
                if csize != usize_ {
                    return Err(bad());
                }
                raw.to_vec()
            }
            _ => {
                let mut out = Vec::with_capacity(usize_.min(1 << 20));
                flate2::read::DeflateDecoder::new(raw)
                    .take(usize_ as u64 + 1)
                    .read_to_end(&mut out)
                    .map_err(|_| bad())?;
                if out.len() != usize_ {
                    return Err(bad());
                }
                out
            }
        };
        let mut h = crc32fast::Hasher::new();
        h.update(&data);
        if h.finalize() != crc {
            return Err(Failure::new(FailureCode::HashMismatch, ""));
        }
        members.push(ZipMember {
            name,
            method,
            crc32: crc,
            data,
        });
        p += 46 + nlen;
    }
    if p != eocd {
        return Err(bad());
    }
    Ok(members)
}

/// Read and fully validate a `.figsmithz` bundle (offline; no network, packs or sidecars).
pub fn read_portable(bytes: &[u8]) -> Result<PortableBundle, Failure> {
    let members = read_zip_strict(bytes)?;
    let mut scene = None;
    let mut thumb = None;
    let mut pdf = None;
    let mut icons = BTreeMap::new();
    let mut assets = BTreeMap::new();
    for m in members {
        if m.name == ENTRY_SCENE {
            scene = Some(m.data);
        } else if m.name == ENTRY_THUMBNAIL {
            thumb = Some(m.data);
        } else if m.name == ENTRY_PREVIEW_PDF {
            pdf = Some(m.data);
        } else if let Some(rest) = m.name.strip_prefix("icons/") {
            let h = HashHex::new(rest.trim_end_matches(".svg")).map_err(|_| bad())?;
            icons.insert(h, m.data);
        } else if let Some(rest) = m.name.strip_prefix("assets/") {
            let h = HashHex::new(rest).map_err(|_| bad())?;
            assets.insert(h, m.data);
        }
    }
    let scene = scene.ok_or_else(bad)?;
    let document = decode_plain(&scene)?;
    // The scene entry must be the identical canonical bytes.
    if encode_plain(&document)? != scene {
        return Err(bad());
    }
    let bundle = PortableBundle {
        document,
        icons,
        assets,
        thumbnail_png: thumb.ok_or_else(bad)?,
        preview_pdf: pdf.ok_or_else(bad)?,
    };
    check_bundle_contents(&bundle)?;
    Ok(bundle)
}

/// Result of loading either container.
#[derive(Debug, Clone, PartialEq)]
pub enum Loaded {
    Plain(Box<FigSmithDocV1>),
    Portable(Box<PortableBundle>),
}

impl Loaded {
    pub fn document(&self) -> &FigSmithDocV1 {
        match self {
            Loaded::Plain(d) => d,
            Loaded::Portable(b) => &b.document,
        }
    }
}

/// Decode plain bytes validating the base scene while allowing structurally invalid `motion`
/// blocks to pass through for `validate_motion` reporting (CLI `figsmith motion validate`).
pub fn decode_plain_lenient_motion(bytes: &[u8]) -> Result<FigSmithDocV1, Failure> {
    if bytes.first() != Some(&b'{') {
        return Err(Failure::invalid(""));
    }
    if bytes.len() as u64 > MAX_SCENE_OR_MEDIA_BYTES {
        return Err(Failure::new(FailureCode::Limit, ""));
    }
    let value = parse_strict(bytes).map_err(|_| Failure::invalid(""))?;
    match value.get("schemaVersion") {
        Some(serde_json::Value::String(s)) if s == SCHEMA_VERSION_LITERAL => {}
        Some(serde_json::Value::String(s)) if s.starts_with("figsmith-v") => {
            return Err(Failure::new(
                FailureCode::UnsupportedVersion,
                "/schemaVersion",
            ))
        }
        _ => return Err(Failure::invalid("/schemaVersion")),
    }
    let doc: FigSmithDocV1 = serde_json::from_value(value).map_err(|_| Failure::invalid(""))?;
    validate_without_motion(&doc)?;
    Ok(doc)
}

/// Magic-byte loader for `figsmith motion validate`: validates container + base scene without
/// failing early on structural `motion` issues so full `MotionValidationReport` can be emitted.
pub fn load_any_lenient_motion(bytes: &[u8]) -> Result<FigSmithDocV1, Failure> {
    match sniff(bytes)? {
        FileKind::Plain => decode_plain_lenient_motion(bytes),
        FileKind::Portable => {
            let members = read_zip_strict(bytes)?;
            let scene = members
                .into_iter()
                .find(|m| m.name == ENTRY_SCENE)
                .map(|m| m.data)
                .ok_or_else(bad)?;
            decode_plain_lenient_motion(&scene)
        }
    }
}

/// Magic-byte loader: `{` → plain, `PK\x03\x04` → portable.
pub fn load_any(bytes: &[u8]) -> Result<Loaded, Failure> {
    match sniff(bytes)? {
        FileKind::Plain => decode_plain(bytes).map(|d| Loaded::Plain(Box::new(d))),
        FileKind::Portable => read_portable(bytes).map(|b| Loaded::Portable(Box::new(b))),
    }
}
