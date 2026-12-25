//! Cross-platform OS system font family discovery for FigSmith Desktop.
//!
//! Enumerates standard OS font directories without shelling out or adding external dependencies,
//! parses OpenType / TrueType (`sfnt` and `ttcf`) `name` tables directly using bounded reads,
//! sanitizes family names against FigSmith's strict `fontFamily` schema
//! (`/^[A-Za-z0-9 _.\-+]{1,64}$/`), deduplicates, and pins bundled publication fonts
//! (`"Arimo"`, `"STIX Two Math"`) first.

use std::collections::{BTreeMap, HashSet};
use std::fs::{self, File};
use std::io::{Read, Seek, SeekFrom};
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

/// Bundled publication fonts pinned at the top of the system font list.
pub const PINNED_FONT_FAMILIES: [&str; 2] = ["Arimo", "STIX Two Math"];

/// Maximum recursion depth when walking OS font directories.
const MAX_DIR_DEPTH: usize = 4;

/// Maximum font files inspected in one scan (DoS / huge-mount guardrail).
const MAX_FONT_FILES: usize = 4096;

/// Maximum `name` table bytes read from a single font face (256 KiB).
const MAX_NAME_TABLE_BYTES: usize = 256 * 1024;

/// Maximum sub-fonts inspected inside a single TrueType Collection (`.ttc`/`.otc`).
const MAX_TTC_FACES: usize = 64;

/// Maximum table directory entries inspected in one `sfnt` face.
const MAX_SFNT_TABLES: usize = 256;

static CACHED_SYSTEM_FONTS: OnceLock<Vec<String>> = OnceLock::new();

/// Returns `true` iff `name` matches FigSmith's strict `fontFamily` schema regex
/// `/^[A-Za-z0-9 _.\-+]{1,64}$/`, is non-empty after trimming, and is not a hidden OS UI font
/// (such as macOS `.SF NS` internal fonts).
pub fn is_valid_font_family(name: &str) -> bool {
    let trimmed = name.trim();
    if trimmed.is_empty() || trimmed.starts_with('.') {
        return false;
    }
    let len = name.len();
    if len == 0 || len > 64 {
        return false;
    }
    name.bytes()
        .all(|b| b.is_ascii_alphanumeric() || matches!(b, b' ' | b'_' | b'.' | b'-' | b'+'))
}

/// Sanitize a raw font family string into a FigSmith-schema-valid name, or `None` if invalid.
pub fn sanitize_font_family(raw: &str) -> Option<String> {
    let trimmed = raw.trim();
    if is_valid_font_family(trimmed) {
        Some(trimmed.to_string())
    } else {
        None
    }
}

/// Normalize, filter, deduplicate, and sort font families with `"Arimo"` and `"STIX Two Math"`
/// pinned first.
pub fn finalize_font_families<I, S>(families: I) -> Vec<String>
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    let mut pinned_lower: HashSet<String> = HashSet::new();
    let mut out = Vec::new();
    for pinned in PINNED_FONT_FAMILIES {
        pinned_lower.insert(pinned.to_ascii_lowercase());
        out.push(pinned.to_string());
    }

    // Deduplicate case-insensitively while preserving the cleanest spelling, then sort
    // alphabetically (case-insensitive primary, exact ASCII tie-breaker).
    let mut unique: BTreeMap<(String, String), String> = BTreeMap::new();
    let mut seen_lower: HashSet<String> = pinned_lower;

    for raw in families {
        let Some(clean) = sanitize_font_family(raw.as_ref()) else {
            continue;
        };
        let lower = clean.to_ascii_lowercase();
        if seen_lower.insert(lower.clone()) {
            unique.insert((lower, clean.clone()), clean);
        }
    }

    out.extend(unique.into_values());
    out
}

/// Standard OS font directories for the current platform.
pub fn default_system_font_dirs() -> Vec<PathBuf> {
    let mut dirs = Vec::new();

    #[cfg(target_os = "macos")]
    {
        dirs.push(PathBuf::from("/System/Library/Fonts"));
        dirs.push(PathBuf::from("/Library/Fonts"));
        if let Some(home) = std::env::var_os("HOME") {
            dirs.push(PathBuf::from(home).join("Library").join("Fonts"));
        }
    }

    #[cfg(target_os = "windows")]
    {
        let windir = std::env::var_os("WINDIR").unwrap_or_else(|| "C:\\Windows".into());
        dirs.push(PathBuf::from(windir).join("Fonts"));
        if let Some(local_app_data) = std::env::var_os("LOCALAPPDATA") {
            dirs.push(
                PathBuf::from(local_app_data)
                    .join("Microsoft")
                    .join("Windows")
                    .join("Fonts"),
            );
        }
    }

    #[cfg(all(unix, not(target_os = "macos")))]
    {
        dirs.push(PathBuf::from("/usr/share/fonts"));
        dirs.push(PathBuf::from("/usr/local/share/fonts"));
        if let Some(xdg) = std::env::var_os("XDG_DATA_HOME") {
            dirs.push(PathBuf::from(xdg).join("fonts"));
        } else if let Some(home) = std::env::var_os("HOME") {
            dirs.push(PathBuf::from(&home).join(".local").join("share").join("fonts"));
            dirs.push(PathBuf::from(home).join(".fonts"));
        }
    }

    dirs
}

fn read_u16_be(buf: &[u8], off: usize) -> Option<u16> {
    let slice = buf.get(off..off + 2)?;
    Some(u16::from_be_bytes([slice[0], slice[1]]))
}

fn read_u32_be(buf: &[u8], off: usize) -> Option<u32> {
    let slice = buf.get(off..off + 4)?;
    Some(u32::from_be_bytes([slice[0], slice[1], slice[2], slice[3]]))
}

fn decode_utf16_be(bytes: &[u8]) -> Option<String> {
    if bytes.len() < 2 || !bytes.len().is_multiple_of(2) {
        return None;
    }
    let (chunks, _) = bytes.as_chunks::<2>();
    let units: Vec<u16> = chunks
        .iter()
        .map(|&c| u16::from_be_bytes(c))
        .collect();
    String::from_utf16(&units).ok()
}

fn decode_name_string(platform_id: u16, encoding_id: u16, raw: &[u8]) -> Option<String> {
    match (platform_id, encoding_id) {
        // Unicode (0) or Windows UTF-16BE (3 / 1 or 10)
        (0, _) | (3, 1) | (3, 10) | (3, 0) => decode_utf16_be(raw),
        // Macintosh Roman (1 / 0) — ASCII subset covers all schema-valid names
        (1, 0) if raw.iter().all(|b| *b < 0x80) => std::str::from_utf8(raw).ok().map(String::from),
        _ => None,
    }
}

/// Parse preferred English family name (`nameID == 16` typographic family, falling back to
/// `nameID == 1` font family) from a raw OpenType `name` table buffer.
pub fn parse_name_table_family(name_table: &[u8]) -> Option<String> {
    if name_table.len() < 6 {
        return None;
    }
    let count = read_u16_be(name_table, 2)? as usize;
    let string_offset = read_u16_be(name_table, 4)? as usize;
    if string_offset > name_table.len() {
        return None;
    }

    let mut best: Option<(u8, String)> = None;
    let max_records = count.min((name_table.len().saturating_sub(6)) / 12);

    for i in 0..max_records {
        let rec = 6 + i * 12;
        let platform_id = read_u16_be(name_table, rec)?;
        let encoding_id = read_u16_be(name_table, rec + 2)?;
        let language_id = read_u16_be(name_table, rec + 4)?;
        let name_id = read_u16_be(name_table, rec + 6)?;
        let length = read_u16_be(name_table, rec + 8)? as usize;
        let offset = read_u16_be(name_table, rec + 10)? as usize;

        if name_id != 16 && name_id != 1 {
            continue;
        }
        // Skip unreadable records (out-of-range string, non-ASCII MacRoman, unsupported script)
        // instead of dropping the whole face: a later record often holds a usable family name.
        // u16 operands widened to usize, so these sums cannot overflow.
        let start = string_offset + offset;
        let Some(raw) = name_table.get(start..start + length) else {
            continue;
        };
        let Some(clean) = decode_name_string(platform_id, encoding_id, raw)
            .and_then(|decoded| sanitize_font_family(&decoded))
        else {
            continue;
        };

        // Rank: typographic family (16) beats legacy family (1); English beats other locales.
        let is_english =
            (platform_id == 3 && language_id == 0x0409) || (platform_id == 1 && language_id == 0) || platform_id == 0;
        let priority = (if name_id == 16 { 4 } else { 0 })
            + (if is_english { 2 } else { 0 })
            + (if platform_id == 3 { 1 } else { 0 });

        if best.as_ref().map(|(p, _)| priority > *p).unwrap_or(true) {
            best = Some((priority, clean));
        }
    }

    best.map(|(_, name)| name)
}

fn read_sfnt_family_at<R: Read + Seek>(reader: &mut R, sfnt_offset: u64) -> Option<String> {
    reader.seek(SeekFrom::Start(sfnt_offset)).ok()?;
    let mut header = [0u8; 12];
    reader.read_exact(&mut header).ok()?;
    let tag = &header[0..4];
    let is_sfnt = matches!(
        tag,
        b"\x00\x01\x00\x00" | b"OTTO" | b"true" | b"typ1"
    );
    if !is_sfnt {
        return None;
    }
    let num_tables = (read_u16_be(&header, 4)? as usize).min(MAX_SFNT_TABLES);
    let mut dir = vec![0u8; num_tables * 16];
    reader.read_exact(&mut dir).ok()?;

    let (entries, _) = dir.as_chunks::<16>();
    for entry in entries {
        if &entry[0..4] != b"name" {
            continue;
        }
        let table_offset = read_u32_be(entry, 8)? as u64;
        let table_len = read_u32_be(entry, 12)? as usize;
        if !(6..=MAX_NAME_TABLE_BYTES).contains(&table_len) {
            return None;
        }
        reader.seek(SeekFrom::Start(table_offset)).ok()?;
        let mut table_buf = vec![0u8; table_len];
        reader.read_exact(&mut table_buf).ok()?;
        return parse_name_table_family(&table_buf);
    }

    None
}

/// Extract one or more font family names from a `.ttf`, `.otf`, `.ttc`, or `.otc` stream.
pub fn extract_families_from_reader<R: Read + Seek>(reader: &mut R) -> Vec<String> {
    if reader.seek(SeekFrom::Start(0)).is_err() {
        return Vec::new();
    }
    let mut magic = [0u8; 12];
    if reader.read_exact(&mut magic).is_err() {
        return Vec::new();
    }

    if &magic[0..4] == b"ttcf" {
        let Some(num_fonts) = read_u32_be(&magic, 8) else {
            return Vec::new();
        };
        let count = (num_fonts as usize).min(MAX_TTC_FACES);
        let mut offsets_raw = vec![0u8; count * 4];
        if reader.read_exact(&mut offsets_raw).is_err() {
            return Vec::new();
        }
        let mut out = Vec::new();
        let (off_chunks, _) = offsets_raw.as_chunks::<4>();
        for &chunk in off_chunks {
            let off = u32::from_be_bytes(chunk);
            if let Some(name) = read_sfnt_family_at(reader, off as u64) {
                out.push(name);
            }
        }
        return out;
    }

    read_sfnt_family_at(reader, 0).into_iter().collect()
}

fn is_font_file(path: &Path) -> bool {
    let Some(ext) = path.extension().and_then(|e| e.to_str()) else {
        return false;
    };
    matches!(
        ext.to_ascii_lowercase().as_str(),
        "ttf" | "otf" | "ttc" | "otc"
    )
}

fn scan_dir_recursive(
    dir: &Path,
    depth: usize,
    files_seen: &mut usize,
    out: &mut Vec<String>,
) {
    if depth > MAX_DIR_DEPTH || *files_seen >= MAX_FONT_FILES {
        return;
    }
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    for entry in entries.flatten() {
        if *files_seen >= MAX_FONT_FILES {
            break;
        }
        let path = entry.path();
        let Ok(meta) = fs::symlink_metadata(&path) else {
            continue;
        };
        if meta.file_type().is_symlink() {
            continue;
        }
        if meta.is_dir() {
            scan_dir_recursive(&path, depth + 1, files_seen, out);
        } else if meta.is_file() && is_font_file(&path) {
            *files_seen += 1;
            if let Ok(mut file) = File::open(&path) {
                let names = extract_families_from_reader(&mut file);
                out.extend(names);
            }
        }
    }
}

/// Discover, sanitize, deduplicate, and sort font families from the provided directories,
/// with `"Arimo"` and `"STIX Two Math"` pinned first.
pub fn discover_fonts_in_dirs<P: AsRef<Path>>(dirs: &[P]) -> Vec<String> {
    let mut raw_families = Vec::new();
    let mut files_seen = 0usize;
    for dir in dirs {
        scan_dir_recursive(dir.as_ref(), 0, &mut files_seen, &mut raw_families);
    }
    finalize_font_families(raw_families)
}

/// Discover system fonts from standard OS font directories (cached after the first scan).
pub fn discover_system_fonts() -> Vec<String> {
    CACHED_SYSTEM_FONTS
        .get_or_init(|| {
            let dirs = default_system_font_dirs();
            discover_fonts_in_dirs(&dirs)
        })
        .clone()
}

/// Tauri v2 command returning installed system font family names sanitized for FigSmith's schema,
/// with `"Arimo"` and `"STIX Two Math"` pinned first.
#[tauri::command]
pub async fn list_system_fonts() -> Vec<String> {
    tauri::async_runtime::spawn_blocking(discover_system_fonts)
        .await
        .unwrap_or_else(|_| {
            PINNED_FONT_FAMILIES
                .iter()
                .map(|s| (*s).to_string())
                .collect()
        })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    /// Build a minimal valid TrueType `sfnt` byte buffer containing a single `name` table.
    fn build_synthetic_ttf(entries: &[(u16, u16, u16, u16, Vec<u8>)]) -> Vec<u8> {
        let mut name_table = Vec::new();
        let count = entries.len() as u16;
        let string_offset = (6 + entries.len() * 12) as u16;
        name_table.extend_from_slice(&0u16.to_be_bytes()); // format 0
        name_table.extend_from_slice(&count.to_be_bytes());
        name_table.extend_from_slice(&string_offset.to_be_bytes());

        let mut string_storage = Vec::new();
        for (platform_id, encoding_id, language_id, name_id, bytes) in entries {
            let off = string_storage.len() as u16;
            let len = bytes.len() as u16;
            name_table.extend_from_slice(&platform_id.to_be_bytes());
            name_table.extend_from_slice(&encoding_id.to_be_bytes());
            name_table.extend_from_slice(&language_id.to_be_bytes());
            name_table.extend_from_slice(&name_id.to_be_bytes());
            name_table.extend_from_slice(&len.to_be_bytes());
            name_table.extend_from_slice(&off.to_be_bytes());
            string_storage.extend_from_slice(bytes);
        }
        name_table.extend_from_slice(&string_storage);

        let table_offset = 12u32 + 16u32;
        let mut sfnt = Vec::new();
        sfnt.extend_from_slice(b"\x00\x01\x00\x00");
        sfnt.extend_from_slice(&1u16.to_be_bytes()); // numTables
        sfnt.extend_from_slice(&16u16.to_be_bytes()); // searchRange
        sfnt.extend_from_slice(&0u16.to_be_bytes()); // entrySelector
        sfnt.extend_from_slice(&0u16.to_be_bytes()); // rangeShift
        // Table record for "name"
        sfnt.extend_from_slice(b"name");
        sfnt.extend_from_slice(&0u32.to_be_bytes());
        sfnt.extend_from_slice(&table_offset.to_be_bytes());
        sfnt.extend_from_slice(&(name_table.len() as u32).to_be_bytes());
        sfnt.extend_from_slice(&name_table);
        sfnt
    }

    fn utf16be(s: &str) -> Vec<u8> {
        s.encode_utf16().flat_map(|u| u.to_be_bytes()).collect()
    }

    #[test]
    fn pins_bundled_fonts_deduplicates_sorts_and_sanitizes() {
        let long_name = "A".repeat(65);
        let result = finalize_font_families([
            "Times New Roman",
            "Helvetica",
            "arimo",
            "Arimo",
            "STIX Two Math",
            ".SF NS",
            "Bad/Font<script>",
            "   ",
            "JetBrains Mono",
            "helvetica",
            "Source Sans 3.0",
            "IBM Plex Sans-Bold+1",
            long_name.as_str(),
        ]);

        assert_eq!(result[0], "Arimo");
        assert_eq!(result[1], "STIX Two Math");
        assert_eq!(
            &result[2..],
            &[
                "Helvetica",
                "IBM Plex Sans-Bold+1",
                "JetBrains Mono",
                "Source Sans 3.0",
                "Times New Roman",
            ]
        );
    }

    #[test]
    fn extracts_typographic_family_from_synthetic_ttf_and_dir_scan() {
        let ttf_bytes = build_synthetic_ttf(&[
            (3, 1, 0x0409, 1, utf16be("Helvetica Neue Light")),
            (3, 1, 0x0409, 16, utf16be("Helvetica Neue")),
        ]);
        let mut cursor = Cursor::new(&ttf_bytes);
        let extracted = extract_families_from_reader(&mut cursor);
        assert_eq!(extracted, vec!["Helvetica Neue".to_string()]);

        let dir = tempfile::tempdir().expect("tempdir");
        fs::write(dir.path().join("HelveticaNeue.ttf"), &ttf_bytes).expect("write ttf");
        fs::write(
            dir.path().join("Georgia.otf"),
            build_synthetic_ttf(&[(1, 0, 0, 1, b"Georgia".to_vec())]),
        )
        .expect("write otf");
        fs::write(
            dir.path().join("Hidden.ttf"),
            build_synthetic_ttf(&[(3, 1, 0x0409, 1, utf16be(".SystemPrivate"))]),
        )
        .expect("write hidden ttf");

        let scanned = discover_fonts_in_dirs(&[dir.path()]);
        assert_eq!(
            scanned,
            vec!["Arimo", "STIX Two Math", "Georgia", "Helvetica Neue"]
        );
    }

    #[test]
    fn skips_unreadable_name_records_and_keeps_later_valid_family() {
        let extract = |bytes: &[u8]| extract_families_from_reader(&mut Cursor::new(bytes));

        // Undecodable first records: non-ASCII MacRoman, MacJapanese, odd-length UTF-16BE.
        let undecodable: [(u16, u16, u16, u16, Vec<u8>); 3] = [
            (1, 0, 0, 1, vec![0x8e, 0x41]),
            (1, 1, 11, 1, b"Hiragino".to_vec()),
            (3, 1, 0x0409, 1, vec![0x00, 0x41, 0x00]),
        ];
        for bad in undecodable {
            let label = format!("bad record {}/{}", bad.0, bad.1);
            let utf16 = build_synthetic_ttf(&[
                bad.clone(),
                (3, 1, 0x0409, 1, utf16be("Hiragino Sans")),
            ]);
            assert_eq!(extract(&utf16), vec!["Hiragino Sans"], "{label} then UTF-16BE");

            let mac_roman = build_synthetic_ttf(&[bad, (1, 0, 0, 1, b"Geneva".to_vec())]);
            assert_eq!(extract(&mac_roman), vec!["Geneva"], "{label} then MacRoman");
        }

        // First record whose string offset points past the end of the name table.
        let mut out_of_range = build_synthetic_ttf(&[
            (1, 0, 0, 1, b"Broken".to_vec()),
            (3, 1, 0x0409, 1, utf16be("Menlo")),
        ]);
        let first_record_offset = 12 + 16 + 6 + 10; // sfnt header + table dir + name header + field
        out_of_range[first_record_offset..first_record_offset + 2]
            .copy_from_slice(&u16::MAX.to_be_bytes());
        assert_eq!(extract(&out_of_range), vec!["Menlo"]);
    }

    #[test]
    fn discovers_real_system_fonts_with_bundled_pinned_first() {
        let fonts = discover_system_fonts();
        assert!(fonts.len() >= 2);
        assert_eq!(fonts[0], "Arimo");
        assert_eq!(fonts[1], "STIX Two Math");
        for f in &fonts {
            assert!(
                is_valid_font_family(f),
                "discovered font '{f}' violates FigSmith fontFamily schema"
            );
        }
    }
}
