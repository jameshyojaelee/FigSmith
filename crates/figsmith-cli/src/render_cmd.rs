//! Figures-as-Code CLI compiler (`figsmith render`): multi-figure batch rendering,
//! deterministic SVG/PDF/PNG/EPS/TIFF/PPTX output, Reviewer #2 `--strict-audit` gating,
//! Make/Ninja `.d` depfile generation, `FIG-015` manuscript prose citation cross-checking,
//! and incremental `--watch` mode.

use std::cmp::Ordering;
use std::collections::{BTreeMap, BTreeSet, HashMap};
use std::fmt::Write as _;
use std::fs;
use std::path::{Component, Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering as AtomicOrdering};
use std::time::{Duration, UNIX_EPOCH};

use clap::{Args, ValueEnum};
use figsmith_core::auditor::{GateStatus, Report};
use figsmith_core::io::{self, Loaded};
use figsmith_core::schema::{FigSmithDocV1, Preset, SceneNode, SceneTree};
use figsmith_core::sha256_hex;
use serde::Serialize;
use sha2::{Digest, Sha256};

use crate::catalog::{default_pack_dirs, Catalog};
use crate::engine;
use crate::render::{self, Encoded, ExportKind, Overlay, RenderInputs};
use crate::workspace::{atomic_write, create_private_dir, Workspace};

static PORTABLE_TMP_SEQ: AtomicU64 = AtomicU64::new(0);

pub(crate) struct PortableTempGuard(pub(crate) Option<PathBuf>);

impl Drop for PortableTempGuard {
    fn drop(&mut self) {
        if let Some(dir) = self.0.take() {
            let _ = fs::remove_dir_all(dir);
        }
    }
}

/// Output formats supported by `figsmith render --format`.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, ValueEnum)]
pub enum RenderFormat {
    Pdf,
    Svg,
    Png,
    Eps,
    #[value(alias = "tif")]
    Tiff,
    Pptx,
}

impl RenderFormat {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Pdf => "pdf",
            Self::Svg => "svg",
            Self::Png => "png",
            Self::Eps => "eps",
            Self::Tiff => "tiff",
            Self::Pptx => "pptx",
        }
    }

    pub fn to_export_kind(self, preset: Preset) -> ExportKind {
        match self {
            Self::Pdf => ExportKind::Pdf,
            Self::Svg => ExportKind::Svg,
            Self::Png => ExportKind::Png,
            Self::Eps => ExportKind::Eps,
            Self::Tiff => {
                if preset == Preset::PlosPace {
                    ExportKind::PlosTiff
                } else {
                    ExportKind::Tiff
                }
            }
            Self::Pptx => ExportKind::Pptx,
        }
    }

    pub fn uses_dpi(self) -> bool {
        matches!(self, Self::Png | Self::Tiff | Self::Pptx)
    }

    pub fn extension(self) -> &'static str {
        match self {
            Self::Pdf => "pdf",
            Self::Svg => "svg",
            Self::Png => "png",
            Self::Eps => "eps",
            Self::Tiff => "tif",
            Self::Pptx => "pptx",
        }
    }
}

/// CLI arguments for `figsmith render`.
#[derive(Debug, Clone, Args)]
pub struct RenderArgs {
    /// One or more `.figsmith`/`.figsmithz` files or directories (searched recursively for `*.figsmith`).
    #[arg(required = true)]
    pub inputs: Vec<PathBuf>,

    /// Output directory (defaults alongside each input `.figsmith` file when omitted).
    #[arg(long = "out-dir")]
    pub out_dir: Option<PathBuf>,

    /// Output format(s): pdf, svg, png, eps, tiff, pptx (repeatable or comma-separated, e.g. `--format pdf,svg`).
    #[arg(
        long = "format",
        short = 'f',
        value_enum,
        value_delimiter = ','
    )]
    pub formats: Vec<RenderFormat>,

    /// Raster / PPTX resolution in DPI (ignored for pure vector formats).
    #[arg(long, default_value_t = 300)]
    pub dpi: u32,

    /// Run Reviewer #2 audit before exporting and fail with exit code 4 on ANY error or warning.
    #[arg(long = "strict-audit")]
    pub strict_audit: bool,

    /// Write a Make/Ninja-compatible `.d` dependency file (`<target>: <source> <linked_media...> <packs...>`).
    #[arg(long)]
    pub depfile: Option<PathBuf>,

    /// Repeatable manuscript prose file(s) (`.md`, `.qmd`, `.tex`, `.typ`) to cross-check panel citations (`FIG-015`).
    #[arg(long = "prose")]
    pub prose: Vec<PathBuf>,

    /// Watch inputs and linked sources by mtime/content-hash, incrementally re-rendering changed figures only.
    #[arg(long)]
    pub watch: bool,

    /// Watch poll interval in milliseconds (default: 500).
    #[arg(long = "poll-ms", default_value_t = 500)]
    pub poll_ms: u64,

    /// Maximum number of watch cycles before exiting cleanly (useful for deterministic CI/tests).
    #[arg(long = "max-cycles")]
    pub max_cycles: Option<usize>,

    /// Emit machine-readable JSON build manifest on stdout.
    #[arg(long)]
    pub json: bool,
}

#[derive(Debug, Clone)]
struct DiscoveredInput {
    path: PathBuf,
    base_dir: Option<PathBuf>,
}

#[derive(Debug, Clone, Serialize)]
pub struct RenderedOutput {
    pub format: String,
    pub path: String,
    pub bytes: usize,
    pub sha256: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attribution_sidecar: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct RenderedFigure {
    pub source: String,
    pub document_id: String,
    pub figure_number: usize,
    pub outputs: Vec<RenderedOutput>,
    pub audit_status: String,
    pub audit_score: Option<i64>,
    pub audit_errors: usize,
    pub audit_warnings: usize,
    pub panel_labels: Vec<String>,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct AuditSummary {
    pub total: usize,
    pub passed: usize,
    pub review: usize,
    pub blocked: usize,
    pub incomplete: usize,
    pub total_errors: usize,
    pub total_warnings: usize,
}

#[derive(Debug, Clone, Serialize)]
pub struct ProseCitation {
    pub file: String,
    pub line: usize,
    pub figure_number: usize,
    pub raw: String,
    pub panels: Vec<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct FigureProseCheck {
    pub figure_number: usize,
    pub source: String,
    pub actual_panels: Vec<String>,
    pub cited_panels: Vec<String>,
    pub missing_panels: Vec<String>,
    pub orphan_panels: Vec<String>,
    pub case_mismatches: Vec<String>,
}

#[derive(Debug, Clone, Serialize)]
pub struct ProseCheckReport {
    pub files: Vec<String>,
    pub citations: Vec<ProseCitation>,
    pub figures: Vec<FigureProseCheck>,
    pub unknown_figure_citations: Vec<ProseCitation>,
    pub errors: Vec<String>,
    pub warnings: Vec<String>,
    pub passed: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct RenderManifest {
    pub ok: bool,
    pub exit_code: i32,
    pub strict_audit: bool,
    pub formats: Vec<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub cycle: Option<usize>,
    pub rendered: Vec<RenderedFigure>,
    pub skipped_unchanged: Vec<String>,
    pub depfile: Option<String>,
    pub audit_summary: AuditSummary,
    pub prose_checks: Option<ProseCheckReport>,
}

type DepEntry = (PathBuf, Vec<PathBuf>);

#[derive(Debug, Clone)]
struct CachedFigureState {
    fingerprint: String,
    figure: RenderedFigure,
    dep_entries: Vec<DepEntry>,
}

struct FigureRenderResult {
    figure: RenderedFigure,
    dep_entries: Vec<DepEntry>,
    audit_failed: bool,
}

/// Deduplicate requested formats while preserving CLI order (defaulting to `[Pdf]`).
fn normalize_formats(raw: &[RenderFormat]) -> Vec<RenderFormat> {
    if raw.is_empty() {
        return vec![RenderFormat::Pdf];
    }
    let mut out = Vec::new();
    for &f in raw {
        if !out.contains(&f) {
            out.push(f);
        }
    }
    out
}

/// Natural numeric string comparison (`fig2` < `fig10`).
pub fn natural_cmp_str(a: &str, b: &str) -> Ordering {
    let ab = a.as_bytes();
    let bb = b.as_bytes();
    let (mut i, mut j) = (0usize, 0usize);
    while i < ab.len() && j < bb.len() {
        if ab[i].is_ascii_digit() && bb[j].is_ascii_digit() {
            let i0 = i;
            while i < ab.len() && ab[i].is_ascii_digit() {
                i += 1;
            }
            let j0 = j;
            while j < bb.len() && bb[j].is_ascii_digit() {
                j += 1;
            }
            let ad = &ab[i0..i];
            let bd = &bb[j0..j];
            let at = ad.iter().position(|&c| c != b'0').map_or(&ad[ad.len()..], |p| &ad[p..]);
            let bt = bd.iter().position(|&c| c != b'0').map_or(&bd[bd.len()..], |p| &bd[p..]);
            let ord = at
                .len()
                .cmp(&bt.len())
                .then_with(|| at.cmp(bt))
                .then_with(|| ad.len().cmp(&bd.len()));
            if ord != Ordering::Equal {
                return ord;
            }
        } else {
            let ac = ab[i].to_ascii_lowercase();
            let bc = bb[j].to_ascii_lowercase();
            if ac != bc {
                return ac.cmp(&bc);
            }
            if ab[i] != bb[j] {
                return ab[i].cmp(&bb[j]);
            }
            i += 1;
            j += 1;
        }
    }
    ab.len().cmp(&bb.len())
}

fn natural_cmp_path(a: &Path, b: &Path) -> Ordering {
    let mut ac = a.components();
    let mut bc = b.components();
    loop {
        match (ac.next(), bc.next()) {
            (Some(x), Some(y)) => {
                let ord = natural_cmp_str(
                    &x.as_os_str().to_string_lossy(),
                    &y.as_os_str().to_string_lossy(),
                );
                if ord != Ordering::Equal {
                    return ord;
                }
            }
            (None, Some(_)) => return Ordering::Less,
            (Some(_), None) => return Ordering::Greater,
            (None, None) => return Ordering::Equal,
        }
    }
}

/// Extract an explicit figure number from a filename prefix such as `fig1_overview.figsmith`,
/// `figure-2-pathway.figsmith`, or `Fig10.figsmith`.
pub fn extract_figure_number(path: &Path) -> Option<usize> {
    let stem = path.file_stem()?.to_str()?;
    let lower = stem.to_ascii_lowercase();
    let rest = lower
        .strip_prefix("figure")
        .or_else(|| lower.strip_prefix("fig"))?;
    let rest = rest
        .strip_prefix('_')
        .or_else(|| rest.strip_prefix('-'))
        .or_else(|| rest.strip_prefix(' '))
        .or_else(|| rest.strip_prefix('.'))
        .unwrap_or(rest);
    let digit_end = rest
        .bytes()
        .take_while(u8::is_ascii_digit)
        .count();
    if digit_end == 0 {
        return None;
    }
    // Require end-of-stem or non-alphanumeric separator after the figure index (so `fig1a` is not misread).
    if let Some(next_ch) = rest[digit_end..].chars().next() {
        if next_ch.is_ascii_alphanumeric() {
            return None;
        }
    }
    let num = rest[..digit_end].parse::<usize>().ok()?;
    (num >= 1).then_some(num)
}

fn assign_figure_numbers(discovered: &[DiscoveredInput]) -> Vec<usize> {
    let mut assigned: Vec<Option<usize>> = vec![None; discovered.len()];
    let mut used = BTreeSet::new();

    for (idx, item) in discovered.iter().enumerate() {
        if let Some(num) = extract_figure_number(&item.path) {
            if used.insert(num) {
                assigned[idx] = Some(num);
            }
        }
    }

    let mut next_free = 1usize;
    assigned
        .into_iter()
        .enumerate()
        .map(|(idx, opt)| {
            if let Some(n) = opt {
                return n;
            }
            let preferred = idx + 1;
            if used.insert(preferred) {
                return preferred;
            }
            while !used.insert(next_free) {
                next_free += 1;
            }
            next_free
        })
        .collect()
}

fn normalize_lexical_path(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for comp in path.components() {
        match comp {
            Component::CurDir => {}
            Component::ParentDir => {
                if !out.pop() {
                    out.push(comp.as_os_str());
                }
            }
            other => out.push(other.as_os_str()),
        }
    }
    out
}

/// Resolve `raw` strictly inside `ws` (refusing `..` escapes and symlinked components under root).
pub(crate) fn confine_path_to_workspace(
    raw: &Path,
    ws: &Workspace,
    must_exist: bool,
    label: &str,
) -> Result<PathBuf, String> {
    let root = ws.root();
    let candidate = if raw.is_absolute() {
        normalize_lexical_path(raw)
    } else if raw.exists() {
        let cwd = std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
        let abs = normalize_lexical_path(&cwd.join(raw));
        if abs.starts_with(root) {
            abs
        } else {
            normalize_lexical_path(&root.join(raw))
        }
    } else {
        normalize_lexical_path(&root.join(raw))
    };

    // Match canonicalized existing ancestor against `ws.root()` so OS root aliases (e.g. /var -> /private/var) work.
    let rel = if let Ok(r) = candidate.strip_prefix(root) {
        r.to_path_buf()
    } else if must_exist {
        let canon_parent = candidate
            .parent()
            .and_then(|p| fs::canonicalize(p).ok())
            .ok_or_else(|| format!("{label} path not found or escapes workspace: {}", raw.display()))?;
        let rejoined = match candidate.file_name() {
            Some(name) => canon_parent.join(name),
            None => canon_parent,
        };
        rejoined
            .strip_prefix(root)
            .map(Path::to_path_buf)
            .map_err(|_| {
                format!(
                    "{label} path escapes granted workspace {}: {}",
                    root.display(),
                    raw.display()
                )
            })?
    } else {
        // Walk upward to the deepest existing ancestor, canonicalize it, and verify containment.
        let mut anc = candidate.as_path();
        let mut tail = Vec::new();
        while !anc.exists() {
            let Some(name) = anc.file_name() else {
                break;
            };
            tail.push(name.to_os_string());
            let Some(parent) = anc.parent() else {
                break;
            };
            anc = parent;
        }
        let mut rebuilt = fs::canonicalize(anc).unwrap_or_else(|_| anc.to_path_buf());
        for seg in tail.into_iter().rev() {
            rebuilt.push(seg);
        }
        rebuilt
            .strip_prefix(root)
            .map(Path::to_path_buf)
            .map_err(|_| {
                format!(
                    "{label} path escapes granted workspace {}: {}",
                    root.display(),
                    raw.display()
                )
            })?
    };

    let checked = Workspace::reject_symlinks_under(root, &rel, "/workspace").map_err(|f| {
        format!(
            "{label} path rejected under workspace ({}): {}",
            f.code.as_str(),
            raw.display()
        )
    })?;
    if must_exist && !checked.exists() {
        return Err(format!("{label} path not found: {}", raw.display()));
    }
    Ok(checked)
}

/// Recursively discover `.figsmith` / `.figsmithz` files from explicit paths and directories.
fn discover_inputs(
    inputs: &[PathBuf],
    granted_ws: Option<&Workspace>,
) -> Result<Vec<DiscoveredInput>, String> {
    let mut found = Vec::new();
    let mut seen = BTreeSet::new();

    for raw in inputs {
        let resolved = match granted_ws {
            Some(ws) => confine_path_to_workspace(raw, ws, true, "input")?,
            None => raw.clone(),
        };
        let md = fs::symlink_metadata(&resolved)
            .map_err(|_| format!("input path not found: {}", raw.display()))?;
        if md.file_type().is_symlink() {
            return Err(format!(
                "refusing symlinked input path: {}",
                raw.display()
            ));
        }
        if md.is_file() {
            let key = fs::canonicalize(&resolved).unwrap_or_else(|_| resolved.clone());
            if seen.insert(key) {
                found.push(DiscoveredInput {
                    path: resolved,
                    base_dir: None,
                });
            }
        } else if md.is_dir() {
            let mut dir_files = Vec::new();
            walk_figsmith_dir(&resolved, &mut dir_files)?;
            dir_files.sort_by(|a, b| natural_cmp_path(a, b));
            for f in dir_files {
                let key = fs::canonicalize(&f).unwrap_or_else(|_| f.clone());
                if seen.insert(key) {
                    found.push(DiscoveredInput {
                        path: f,
                        base_dir: Some(resolved.clone()),
                    });
                }
            }
        } else {
            return Err(format!("unsupported input path: {}", raw.display()));
        }
    }

    if found.is_empty() {
        return Err("no .figsmith files found in inputs".to_owned());
    }
    Ok(found)
}

fn walk_figsmith_dir(dir: &Path, out: &mut Vec<PathBuf>) -> Result<(), String> {
    let rd = fs::read_dir(dir).map_err(|e| format!("read dir {}: {e}", dir.display()))?;
    let mut entries: Vec<PathBuf> = rd
        .filter_map(|e| e.ok().map(|e| e.path()))
        .collect();
    entries.sort_by(|a, b| natural_cmp_path(a, b));

    for p in entries {
        let Ok(md) = fs::symlink_metadata(&p) else {
            continue;
        };
        if md.file_type().is_symlink() {
            continue;
        }
        if md.is_dir() {
            let name = p.file_name().and_then(|s| s.to_str()).unwrap_or("");
            if name.starts_with('.') || matches!(name, "target" | "node_modules") {
                continue;
            }
            walk_figsmith_dir(&p, out)?;
        } else if md.is_file() {
            let is_scene = p
                .extension()
                .and_then(|s| s.to_str())
                .is_some_and(|e| e.eq_ignore_ascii_case("figsmith") || e.eq_ignore_ascii_case("figsmithz"));
            if is_scene {
                out.push(p);
            }
        }
    }
    Ok(())
}

/// Resolve `.fspack` file paths matching `Catalog::discover` priority for depfile + watch tracking.
fn resolve_pack_paths(explicit_packs: &[PathBuf]) -> Vec<PathBuf> {
    let mut out = Vec::new();
    let collect_dir = |dir: &Path, dst: &mut Vec<PathBuf>| {
        if let Ok(rd) = fs::read_dir(dir) {
            let mut files: Vec<PathBuf> = rd
                .filter_map(|e| e.ok().map(|e| e.path()))
                .filter(|p| p.extension().is_some_and(|x| x == "fspack"))
                .collect();
            files.sort();
            dst.extend(files);
        }
    };

    if explicit_packs.is_empty() {
        for d in default_pack_dirs() {
            if d.is_dir() {
                collect_dir(&d, &mut out);
                if !out.is_empty() {
                    break;
                }
            }
        }
    } else {
        for p in explicit_packs {
            if p.is_dir() {
                collect_dir(p, &mut out);
            } else if p.is_file() {
                out.push(p.clone());
            }
        }
    }
    out
}

fn output_path_for(input: &DiscoveredInput, out_dir: Option<&Path>, ext: &str) -> PathBuf {
    let stem = input
        .path
        .file_stem()
        .map(|s| s.to_string_lossy().into_owned())
        .unwrap_or_else(|| "figure".to_owned());
    let filename = format!("{stem}.{ext}");

    match out_dir {
        Some(dir) => {
            if let Some(base) = &input.base_dir {
                if let Ok(rel) = input.path.strip_prefix(base) {
                    if let Some(parent) = rel.parent().filter(|p| !p.as_os_str().is_empty()) {
                        return dir.join(parent).join(filename);
                    }
                }
            }
            dir.join(filename)
        }
        None => input
            .path
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new("."))
            .join(filename),
    }
}

fn check_output_collisions(
    discovered: &[DiscoveredInput],
    formats: &[RenderFormat],
    out_dir: Option<&Path>,
) -> Result<(), String> {
    let mut seen: BTreeMap<PathBuf, PathBuf> = BTreeMap::new();
    for item in discovered {
        for &fmt in formats {
            let target = normalize_lexical_path(&output_path_for(item, out_dir, fmt.extension()));
            if let Some(prev_src) = seen.get(&target) {
                return Err(format!(
                    "duplicate output target collision: {} would be overwritten by both {} and {}",
                    target.display(),
                    prev_src.display(),
                    item.path.display()
                ));
            }
            seen.insert(target.clone(), item.path.clone());
            let sidecar =
                normalize_lexical_path(&PathBuf::from(format!("{}.ATTRIBUTION.md", target.display())));
            if let Some(prev_src) = seen.get(&sidecar) {
                return Err(format!(
                    "duplicate output sidecar collision: {} would be overwritten by both {} and {}",
                    sidecar.display(),
                    prev_src.display(),
                    item.path.display()
                ));
            }
            seen.insert(sidecar, item.path.clone());
        }
    }
    Ok(())
}

pub(crate) fn load_scene(
    path: &Path,
    granted_ws: Option<&Workspace>,
    out_dir: Option<&Path>,
) -> Result<(Vec<u8>, FigSmithDocV1, bool, Workspace, PortableTempGuard), String> {
    let bytes = Workspace::read_regular_no_follow_bounded(
        path,
        io::MAX_SCENE_OR_MEDIA_BYTES,
        "/input",
    )
    .map_err(|f| {
        format!(
            "failed reading {} ({}): {}",
            path.display(),
            f.code.as_str(),
            f.pointer
        )
    })?;
    let ws = match granted_ws {
        Some(gws) => gws.clone(),
        None => {
            let ws_root = path
                .parent()
                .filter(|p| !p.as_os_str().is_empty())
                .unwrap_or(Path::new("."));
            Workspace::new(ws_root)
        }
    };
    match io::load_any(&bytes)
        .map_err(|f| format!("load error {} ({}): {}", path.display(), f.code.as_str(), f.pointer))?
    {
        Loaded::Plain(doc) => Ok((bytes, *doc, false, ws, PortableTempGuard(None))),
        Loaded::Portable(bundle) => {
            // Extract portable `.figsmithz` assets/icons into an isolated temp cache directory
            // (under `--out-dir` or system temp dir) so the input source directory is never mutated.
            let seq = PORTABLE_TMP_SEQ.fetch_add(1, AtomicOrdering::Relaxed);
            let base_tmp = out_dir
                .filter(|d| d.is_dir())
                .map(Path::to_path_buf)
                .unwrap_or_else(std::env::temp_dir);
            let extract_dir = base_tmp.join(format!(
                ".figsmith-portable-{}-{seq}",
                std::process::id()
            ));
            create_private_dir(&extract_dir).map_err(|e| {
                format!(
                    "failed creating portable extraction cache {}: {e}",
                    extract_dir.display()
                )
            })?;
            let portable_ws = Workspace::new(&extract_dir);
            for blob in bundle.assets.values() {
                let _ = portable_ws.cache_put(blob);
            }
            for svg in bundle.icons.values() {
                let _ = portable_ws.cache_put(svg);
            }
            Ok((
                bytes,
                bundle.document,
                true,
                portable_ws,
                PortableTempGuard(Some(extract_dir)),
            ))
        }
    }
}

/// Collect linked provenance source files and `.figsmith-cache/` blobs referenced by `doc`.
fn collect_linked_media(doc: &FigSmithDocV1, ws: &Workspace) -> Vec<PathBuf> {
    let mut deps = BTreeSet::new();
    for src in doc.provenance.values() {
        if let Ok(resolved) = ws.resolve(&src.selector.file, "") {
            deps.insert(resolved);
        }
        if let Some(ev) = src.current() {
            let cached = ws.cache_dir().join(ev.media.sha256.as_str());
            if cached.is_file() {
                deps.insert(cached);
            }
        }
    }
    deps.into_iter().collect()
}

/// Extract ordered panel labels from `captionPanelRefs` and effectively visible panel groups in `doc`.
pub fn extract_panel_labels(doc: &FigSmithDocV1) -> Vec<String> {
    let mut labels = Vec::new();
    let mut seen = BTreeSet::new();

    if let Some(refs) = &doc.caption_panel_refs {
        for r in refs {
            let trimmed = r.trim();
            if !trimmed.is_empty() && seen.insert(trimmed.to_owned()) {
                labels.push(trimmed.to_owned());
            }
        }
    }

    let tree = SceneTree::build(doc).ok();

    // Collect effectively visible panel group badges in deterministic node-ID order.
    let mut group_panels: Vec<(String, String)> = Vec::new();
    for (nid, node) in &doc.nodes {
        if let SceneNode::Group(g) = node {
            let visible = tree
                .as_ref()
                .map_or(g.visible, |t| t.effective_visible(doc, nid));
            if visible {
                if let Some(panel) = &g.panel {
                    let letter = panel.letter.trim();
                    if !letter.is_empty() {
                        group_panels.push((nid.as_str().to_owned(), letter.to_owned()));
                    }
                }
            }
        }
    }
    group_panels.sort();
    for (_, letter) in group_panels {
        if seen.insert(letter.clone()) {
            labels.push(letter);
        }
    }

    labels
}

/// Escape a filesystem path for Make / Ninja `.d` depfiles.
///
/// Rejects `\n`/`\r`, gates Windows drive-letter colon exemptions on `cfg!(windows)`, and doubles
/// consecutive backslashes immediately preceding spaces, `#`, tabs, or end-of-path.
pub fn escape_depfile_path(path: &Path) -> Result<String, String> {
    let s = path.to_string_lossy();
    if s.contains('\n') || s.contains('\r') {
        return Err(format!(
            "depfile path cannot contain newline or carriage return: {:?}",
            path
        ));
    }
    let mut out = String::with_capacity(s.len() + 8);
    let chars: Vec<char> = s.chars().collect();
    let mut pending_bs = 0usize;

    let flush_bs = |out: &mut String, count: &mut usize, double: bool| {
        let total = if double { *count * 2 } else { *count };
        for _ in 0..total {
            out.push('\\');
        }
        *count = 0;
    };

    for (i, &ch) in chars.iter().enumerate() {
        match ch {
            '\\' => {
                pending_bs += 1;
            }
            ' ' | '#' | '\t' => {
                flush_bs(&mut out, &mut pending_bs, true);
                out.push('\\');
                out.push(ch);
            }
            '$' => {
                flush_bs(&mut out, &mut pending_bs, false);
                out.push_str("$$");
            }
            ':' => {
                flush_bs(&mut out, &mut pending_bs, false);
                // Keep Windows drive letter colon (e.g. `C:\...`) unescaped on Windows only.
                let is_drive = cfg!(windows) && i == 1 && chars[0].is_ascii_alphabetic();
                if is_drive {
                    out.push(':');
                } else {
                    out.push_str("\\:");
                }
            }
            _ => {
                flush_bs(&mut out, &mut pending_bs, false);
                out.push(ch);
            }
        }
    }
    // Double any trailing backslashes so they never act as a Make line continuation.
    flush_bs(&mut out, &mut pending_bs, true);
    Ok(out)
}

/// Format Make/Ninja `.d` depfile lines (`<target>: <source> <linked_media...> <packs...>`).
pub fn format_depfile(entries: &[DepEntry]) -> Result<String, String> {
    let mut out = String::new();
    for (target, deps) in entries {
        let _ = write!(out, "{}:", escape_depfile_path(target)?);
        for dep in deps {
            let _ = write!(out, " {}", escape_depfile_path(dep)?);
        }
        out.push('\n');
    }
    Ok(out)
}

fn file_mtime_and_len(path: &Path) -> (u128, u64) {
    match fs::metadata(path) {
        Ok(md) => {
            let nanos = md
                .modified()
                .ok()
                .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
                .map(|d| d.as_nanos())
                .unwrap_or(0);
            (nanos, md.len())
        }
        Err(_) => (0, 0),
    }
}

fn compute_figure_fingerprint(
    source_path: &Path,
    source_bytes: &[u8],
    linked_media: &[PathBuf],
    pack_paths: &[PathBuf],
    formats: &[RenderFormat],
    dpi: u32,
    strict_audit: bool,
) -> String {
    let mut hasher = Sha256::new();
    let (src_mtime, src_len) = file_mtime_and_len(source_path);
    hasher.update(source_path.to_string_lossy().as_bytes());
    hasher.update(src_mtime.to_le_bytes());
    hasher.update(src_len.to_le_bytes());
    hasher.update(source_bytes);
    hasher.update([u8::from(strict_audit)]);
    hasher.update(dpi.to_le_bytes());
    for fmt in formats {
        hasher.update(fmt.as_str().as_bytes());
        hasher.update([0]);
    }
    for media in linked_media {
        hasher.update(b"media:");
        hasher.update(media.to_string_lossy().as_bytes());
        let (m, l) = file_mtime_and_len(media);
        hasher.update(m.to_le_bytes());
        hasher.update(l.to_le_bytes());
        if let Ok(bytes) = Workspace::read_regular_no_follow_bounded(
            media,
            io::MAX_SCENE_OR_MEDIA_BYTES,
            "/media",
        ) {
            hasher.update(sha256_hex(&bytes).as_bytes());
        }
    }
    for pack in pack_paths {
        hasher.update(b"pack:");
        hasher.update(pack.to_string_lossy().as_bytes());
        let (m, l) = file_mtime_and_len(pack);
        hasher.update(m.to_le_bytes());
        hasher.update(l.to_le_bytes());
    }
    let digest = hasher.finalize();
    let mut hex = String::with_capacity(64);
    for b in digest {
        let _ = write!(hex, "{b:02x}");
    }
    hex
}

fn gate_status_str(status: GateStatus) -> &'static str {
    match status {
        GateStatus::Pass => "pass",
        GateStatus::Review => "review",
        GateStatus::Blocked => "blocked",
        GateStatus::Incomplete => "incomplete",
    }
}

/// Merge multiple per-format audit reports for one figure into a single worst-case status.
fn worst_gate_status(a: GateStatus, b: GateStatus) -> GateStatus {
    let rank = |s: GateStatus| match s {
        GateStatus::Pass => 0,
        GateStatus::Review => 1,
        GateStatus::Incomplete => 2,
        GateStatus::Blocked => 3,
    };
    if rank(b) > rank(a) {
        b
    } else {
        a
    }
}

fn is_audit_failed(status: GateStatus, errors: usize, warnings: usize, strict_audit: bool) -> bool {
    if errors > 0 || matches!(status, GateStatus::Blocked | GateStatus::Incomplete) {
        return true;
    }
    if strict_audit && (warnings > 0 || status != GateStatus::Pass) {
        return true;
    }
    false
}

/// Strip fenced code blocks and format-specific comments (`%` for TeX, `//` and nested `/* */`
/// for Typst while preserving `https://` URLs, and `<!-- ... -->` for Markdown/Quarto) into a
/// parallel `(chars, line_of_char)` buffer that preserves exact 1-based line numbers.
fn preprocess_prose_document(content: &str, ext: &str) -> (Vec<char>, Vec<usize>) {
    let is_tex = ext == "tex";
    let is_typ = ext == "typ";
    let is_md = matches!(ext, "md" | "qmd" | "rmd" | "markdown" | "");

    let mut out_chars: Vec<char> = Vec::with_capacity(content.len());
    let mut out_lines: Vec<usize> = Vec::with_capacity(content.len());

    let mut in_fence = false;
    let mut typ_block_depth = 0usize;
    let mut in_html_comment = false;

    for (line_idx, raw_line) in content.split('\n').enumerate() {
        let line_no = line_idx + 1;
        let line = raw_line.strip_suffix('\r').unwrap_or(raw_line);
        let trimmed = line.trim_start();
        if typ_block_depth == 0
            && !in_html_comment
            && (trimmed.starts_with("```") || trimmed.starts_with("~~~"))
        {
            in_fence = !in_fence;
            out_chars.push('\n');
            out_lines.push(line_no);
            continue;
        }
        if in_fence {
            out_chars.push('\n');
            out_lines.push(line_no);
            continue;
        }

        let chars: Vec<char> = line.chars().collect();
        let mut i = 0usize;
        while i < chars.len() {
            if is_typ && typ_block_depth > 0 {
                if i + 1 < chars.len() && chars[i] == '/' && chars[i + 1] == '*' {
                    typ_block_depth += 1;
                    out_chars.push(' ');
                    out_lines.push(line_no);
                    out_chars.push(' ');
                    out_lines.push(line_no);
                    i += 2;
                    continue;
                }
                if i + 1 < chars.len() && chars[i] == '*' && chars[i + 1] == '/' {
                    typ_block_depth -= 1;
                    out_chars.push(' ');
                    out_lines.push(line_no);
                    out_chars.push(' ');
                    out_lines.push(line_no);
                    i += 2;
                    continue;
                }
                out_chars.push(' ');
                out_lines.push(line_no);
                i += 1;
                continue;
            }

            if is_md && in_html_comment {
                if i + 2 < chars.len()
                    && chars[i] == '-'
                    && chars[i + 1] == '-'
                    && chars[i + 2] == '>'
                {
                    in_html_comment = false;
                    for _ in 0..3 {
                        out_chars.push(' ');
                        out_lines.push(line_no);
                    }
                    i += 3;
                    continue;
                }
                out_chars.push(' ');
                out_lines.push(line_no);
                i += 1;
                continue;
            }

            if is_tex && chars[i] == '%' {
                // Count consecutive preceding backslashes: even count means unescaped `%` comment.
                let mut bs = 0usize;
                let mut k = i;
                while k > 0 && chars[k - 1] == '\\' {
                    bs += 1;
                    k -= 1;
                }
                if bs.is_multiple_of(2) {
                    break;
                }
            }

            if is_typ && i + 1 < chars.len() && chars[i] == '/' && chars[i + 1] == '*' {
                typ_block_depth = 1;
                out_chars.push(' ');
                out_lines.push(line_no);
                out_chars.push(' ');
                out_lines.push(line_no);
                i += 2;
                continue;
            }

            if is_typ && i + 1 < chars.len() && chars[i] == '/' && chars[i + 1] == '/' {
                // Ignore `//` preceded by `:` so `https://` / `http://` URLs do not truncate lines.
                if i == 0 || chars[i - 1] != ':' {
                    break;
                }
            }

            if is_md
                && i + 3 < chars.len()
                && chars[i] == '<'
                && chars[i + 1] == '!'
                && chars[i + 2] == '-'
                && chars[i + 3] == '-'
            {
                in_html_comment = true;
                for _ in 0..4 {
                    out_chars.push(' ');
                    out_lines.push(line_no);
                }
                i += 4;
                continue;
            }

            out_chars.push(chars[i]);
            out_lines.push(line_no);
            i += 1;
        }
        out_chars.push('\n');
        out_lines.push(line_no);
    }

    (out_chars, out_lines)
}

fn is_inline_ws(c: char) -> bool {
    matches!(c, ' ' | '\t' | '\r' | '~' | '\u{00A0}')
}

/// Skip horizontal whitespace (` `, `\t`, `~`) and at most ONE newline (allowing single-newline
/// line-wrapped citations like `(Fig.\n1a–d)` without bridging across blank paragraph lines).
fn skip_ws_single_nl(chars: &[char], mut pos: usize) -> usize {
    let mut saw_nl = false;
    while pos < chars.len() {
        if is_inline_ws(chars[pos]) {
            pos += 1;
        } else if chars[pos] == '\n' && !saw_nl {
            saw_nl = true;
            pos += 1;
        } else {
            break;
        }
    }
    pos
}

fn normalize_raw_citation(slice: &[char]) -> String {
    let s: String = slice.iter().collect();
    s.split_whitespace().collect::<Vec<_>>().join(" ")
}

fn parse_figure_number_at(chars: &[char], pos: usize) -> Option<(usize, usize)> {
    let mut j = pos;
    while j < chars.len() && chars[j].is_ascii_digit() {
        j += 1;
    }
    if j == pos {
        return None;
    }
    let num_str: String = chars[pos..j].iter().collect();
    let num = num_str.parse::<usize>().ok()?;
    (num >= 1).then_some((num, j))
}

/// Parse manuscript prose (`.md`, `.qmd`, `.tex`, `.typ`) for figure panel citations such as
/// `(Fig. 1a–d)`, `(Figure 2A, B)`, `(Figs. 1a, 2A--D)`, `(Figs. 1–3)`, `Figures 1 and 2`,
/// `Fig.~1a--d`, `Fig. 1(a–d)`, and single-newline wrapped `(Fig.\n1a–d)`.
/// Ignores fenced code blocks, TeX `%` comments, Typst `//` (preserving `https://`) & `/* */`
/// comments, Markdown `<!-- ... -->` comments, and `Supplementary` / `Extended Data` figures.
pub fn parse_prose_citations(file: &Path, content: &str) -> Vec<ProseCitation> {
    let mut out = Vec::new();
    let ext = file
        .extension()
        .and_then(|s| s.to_str())
        .map(|s| s.to_ascii_lowercase())
        .unwrap_or_default();

    let (chars, line_of_char) = preprocess_prose_document(content, &ext);
    let file_str = file.display().to_string();
    let mut i = 0usize;

    while i < chars.len() {
        // Check word boundary before potential `Fig` / `Figure` keyword.
        if i > 0 && chars[i - 1].is_ascii_alphanumeric() {
            i += 1;
            continue;
        }
        let Some((kw_end, is_plural)) = match_figure_keyword(&chars, i) else {
            i += 1;
            continue;
        };
        // Skip supplementary / extended data figure citations so they do not collide with main figures.
        if preceded_by_supplementary(&chars, i) {
            i = kw_end;
            continue;
        }

        let j0 = skip_ws_single_nl(&chars, kw_end);
        // Must start with ASCII digits (so `Fig. S1a` is naturally excluded).
        let Some((first_fig, after_first_num)) = parse_figure_number_at(&chars, j0) else {
            i = kw_end;
            continue;
        };
        let cite_line = line_of_char.get(i).copied().unwrap_or(1);

        // Parse optional panel labels immediately following the first figure number.
        let (first_panels, mut cur_pos) = parse_panel_list(&chars, after_first_num);

        // Check for plural figure-number range (`Figs. 1–3`, `Figs. 1--3`, `Figures 1-3`).
        let mut emitted_range = false;
        if is_plural && first_panels.is_empty() {
            let dash_start = skip_ws_single_nl(&chars, after_first_num);
            if let Some(after_dash) = consume_range_dash(&chars, dash_start) {
                let end_num_start = skip_ws_single_nl(&chars, after_dash);
                if let Some((end_fig, after_end_num)) = parse_figure_number_at(&chars, end_num_start)
                {
                    if end_fig > first_fig && end_fig - first_fig <= 50 {
                        let raw = normalize_raw_citation(&chars[i..after_end_num]);
                        for fnum in first_fig..=end_fig {
                            out.push(ProseCitation {
                                file: file_str.clone(),
                                line: cite_line,
                                figure_number: fnum,
                                raw: raw.clone(),
                                panels: Vec::new(),
                            });
                        }
                        cur_pos = after_end_num;
                        emitted_range = true;
                    }
                }
            }
        }

        if !emitted_range {
            let raw = normalize_raw_citation(&chars[i..cur_pos]);
            out.push(ProseCitation {
                file: file_str.clone(),
                line: cite_line,
                figure_number: first_fig,
                raw,
                panels: first_panels,
            });
        }

        // Plural multi-figure continuation (`Figs. 1a, 2A--D`, `Figures 1 and 2`, `Figs. 1, 2, and 3`).
        if is_plural {
            loop {
                let mut k = skip_ws_single_nl(&chars, cur_pos);
                let mut saw_conjunction = false;
                let mut saw_sep = false;

                if k < chars.len() && matches!(chars[k], ',' | '&') {
                    saw_sep = true;
                    if chars[k] == '&' {
                        saw_conjunction = true;
                    }
                    k = skip_ws_single_nl(&chars, k + 1);
                    if k < chars.len() && chars[k] == '&' {
                        saw_conjunction = true;
                        k = skip_ws_single_nl(&chars, k + 1);
                    } else if starts_with_word_ci(&chars, k, "and") {
                        saw_conjunction = true;
                        k = skip_ws_single_nl(&chars, k + 3);
                    }
                } else if starts_with_word_ci(&chars, k, "and") {
                    saw_sep = true;
                    saw_conjunction = true;
                    k = skip_ws_single_nl(&chars, k + 3);
                }

                if !saw_sep || match_figure_keyword(&chars, k).is_some() {
                    break;
                }
                let Some((next_fig, after_next_num)) = parse_figure_number_at(&chars, k) else {
                    break;
                };
                if next_fig > 999 {
                    break;
                }
                let (next_panels, next_end) = parse_panel_list(&chars, after_next_num);

                // Check for a chained figure range (e.g. `Figs. 1, 3–5`).
                let mut next_range_end: Option<(usize, usize)> = None;
                if next_panels.is_empty() {
                    let ds = skip_ws_single_nl(&chars, after_next_num);
                    if let Some(ad) = consume_range_dash(&chars, ds) {
                        let ns = skip_ws_single_nl(&chars, ad);
                        if let Some((ef, ae)) = parse_figure_number_at(&chars, ns) {
                            if ef > next_fig && ef - next_fig <= 50 {
                                next_range_end = Some((ef, ae));
                            }
                        }
                    }
                }

                // Avoid false positives like "Figures 1 and 2, 50 cells were counted":
                // bare comma + number with no panels/range must be followed by list/closing punctuation or conjunction.
                if !saw_conjunction && next_panels.is_empty() && next_range_end.is_none() {
                    let look = skip_ws_single_nl(&chars, after_next_num);
                    let valid_bare = look >= chars.len()
                        || matches!(chars[look], ',' | ')' | ']' | ';' | '.' | '&')
                        || starts_with_word_ci(&chars, look, "and");
                    if !valid_bare {
                        break;
                    }
                }

                if let Some((ef, ae)) = next_range_end {
                    let raw = normalize_raw_citation(&chars[k..ae]);
                    for fnum in next_fig..=ef {
                        out.push(ProseCitation {
                            file: file_str.clone(),
                            line: line_of_char.get(k).copied().unwrap_or(cite_line),
                            figure_number: fnum,
                            raw: raw.clone(),
                            panels: Vec::new(),
                        });
                    }
                    cur_pos = ae;
                } else {
                    let raw = normalize_raw_citation(&chars[k..next_end]);
                    out.push(ProseCitation {
                        file: file_str.clone(),
                        line: line_of_char.get(k).copied().unwrap_or(cite_line),
                        figure_number: next_fig,
                        raw,
                        panels: next_panels,
                    });
                    cur_pos = next_end;
                }

                if saw_conjunction {
                    break;
                }
            }
        }

        i = cur_pos;
    }

    out
}

fn match_figure_keyword(chars: &[char], start: usize) -> Option<(usize, bool)> {
    const KEYWORDS: &[(&str, bool)] = &[
        ("figures", true),
        ("figure", false),
        ("figs.", true),
        ("fig.", false),
        ("figs", true),
        ("fig", false),
    ];
    for &(kw, is_plural) in KEYWORDS {
        let kw_chars: Vec<char> = kw.chars().collect();
        if start + kw_chars.len() > chars.len() {
            continue;
        }
        let matches = kw_chars
            .iter()
            .enumerate()
            .all(|(k, &kc)| chars[start + k].to_ascii_lowercase() == kc);
        if !matches {
            continue;
        }
        let end = start + kw_chars.len();
        // If keyword does not end with '.', ensure next char is not an ASCII letter.
        if !kw.ends_with('.') && end < chars.len() && chars[end].is_ascii_alphabetic() {
            continue;
        }
        return Some((end, is_plural));
    }
    None
}

fn preceded_by_supplementary(chars: &[char], kw_start: usize) -> bool {
    // Only inspect up to 32 chars before keyword (stops cleanly at paragraph breaks).
    let win_start = kw_start.saturating_sub(32);
    let prefix: String = chars[win_start..kw_start]
        .iter()
        .collect::<String>()
        .to_ascii_lowercase();
    let trimmed = prefix.trim_end_matches(|c: char| is_inline_ws(c) || c == '\n');
    const SUPP_SUFFIXES: &[&str] = &[
        "supplementary",
        "supplemental",
        "supp.",
        "supp",
        "extended data",
        "ext. data",
    ];
    SUPP_SUFFIXES.iter().any(|s| {
        if let Some(before) = trimmed.strip_suffix(s) {
            before
                .chars()
                .next_back()
                .is_none_or(|c| !c.is_ascii_alphanumeric())
        } else {
            false
        }
    })
}

fn is_range_dash(c: char) -> bool {
    matches!(c, '-' | '\u{2013}' | '\u{2014}' | '\u{2212}')
}

/// Consume a single Unicode/ASCII range dash (`-`, `–`, `—`, `−`) or LaTeX `--` / `---` en/em-dash.
fn consume_range_dash(chars: &[char], pos: usize) -> Option<usize> {
    let &ch = chars.get(pos)?;
    if ch == '-' {
        if chars.get(pos + 1) == Some(&'-') {
            if chars.get(pos + 2) == Some(&'-') {
                return Some(pos + 3);
            }
            return Some(pos + 2);
        }
        return Some(pos + 1);
    }
    if is_range_dash(ch) {
        return Some(pos + 1);
    }
    None
}

fn is_single_panel_letter(chars: &[char], pos: usize) -> Option<char> {
    let &ch = chars.get(pos)?;
    if !ch.is_ascii_alphabetic() {
        return None;
    }
    if chars
        .get(pos + 1)
        .is_some_and(|next| next.is_ascii_alphanumeric())
    {
        return None;
    }
    Some(ch)
}

fn parse_panel_item(chars: &[char], pos: usize) -> Option<(Vec<String>, usize)> {
    let first = is_single_panel_letter(chars, pos)?;
    let next = pos + 1;

    // Optional range: `a–d`, `a-d`, `a--d`, `A—D`, with optional inline whitespace around dash.
    let k = skip_ws_single_nl(chars, next);
    if let Some(after_dash) = consume_range_dash(chars, k) {
        let last_pos = skip_ws_single_nl(chars, after_dash);
        if let Some(last) = is_single_panel_letter(chars, last_pos) {
            if first.is_ascii_lowercase() == last.is_ascii_lowercase() && first <= last {
                let expanded: Vec<String> = (first as u8..=last as u8)
                    .map(|b| (b as char).to_string())
                    .collect();
                return Some((expanded, last_pos + 1));
            }
        }
    }
    Some((vec![first.to_string()], next))
}

fn parse_panel_sequence(chars: &[char], mut pos: usize) -> (Vec<String>, usize) {
    let Some((mut panels, mut end)) = parse_panel_item(chars, pos) else {
        return (Vec::new(), pos);
    };
    pos = end;

    loop {
        let mut k = skip_ws_single_nl(chars, pos);
        let mut saw_sep = false;

        // Separator: `,` (with optional `and`/`&`), `/`, `&`, or ` and `.
        if k < chars.len() && matches!(chars[k], ',' | '/' | '&') {
            saw_sep = true;
            k = skip_ws_single_nl(chars, k + 1);
            if k < chars.len() && chars[k] == '&' {
                k = skip_ws_single_nl(chars, k + 1);
            } else if starts_with_word_ci(chars, k, "and") {
                k = skip_ws_single_nl(chars, k + 3);
            }
        } else if starts_with_word_ci(chars, k, "and") {
            saw_sep = true;
            k = skip_ws_single_nl(chars, k + 3);
        }

        if !saw_sep {
            break;
        }
        // Stop if another figure keyword starts after the separator (e.g. `Fig. 1a, Fig. 2A`).
        if match_figure_keyword(chars, k).is_some() {
            break;
        }
        if let Some((more, next_end)) = parse_panel_item(chars, k) {
            panels.extend(more);
            end = next_end;
            pos = next_end;
        } else {
            break;
        }
    }

    (panels, end)
}

fn starts_with_word_ci(chars: &[char], pos: usize, word: &str) -> bool {
    let w: Vec<char> = word.chars().collect();
    if pos + w.len() > chars.len() {
        return false;
    }
    let ok = w
        .iter()
        .enumerate()
        .all(|(i, &wc)| chars[pos + i].to_ascii_lowercase() == wc);
    if !ok {
        return false;
    }
    chars
        .get(pos + w.len())
        .is_none_or(|c| !c.is_ascii_alphanumeric())
}

fn parse_panel_list(chars: &[char], after_num: usize) -> (Vec<String>, usize) {
    // Case A: panel letter immediately attached to figure number (`1a–d`, `2A, B`).
    if is_single_panel_letter(chars, after_num).is_some() {
        return parse_panel_sequence(chars, after_num);
    }

    let k = skip_ws_single_nl(chars, after_num);

    // Case B: parenthesized panel list (`Fig. 1(a–d)`, `Figure 2 (A, B)`).
    if k < chars.len() && chars[k] == '(' {
        let inner = skip_ws_single_nl(chars, k + 1);
        let (panels, end_inner) = parse_panel_sequence(chars, inner);
        if !panels.is_empty() {
            let close = skip_ws_single_nl(chars, end_inner);
            if close < chars.len() && chars[close] == ')' {
                return (panels, close + 1);
            }
        }
    }

    // Case C: space-separated panel list ONLY when disambiguated from prose articles like
    // `"In Figure 1 a novel method..."` (requires range dash, comma, `&`, `/`, or `)` right after).
    if k > after_num && is_single_panel_letter(chars, k).is_some() {
        let after_letter = k + 1;
        let disambiguated = chars.get(after_letter).is_some_and(|&c| {
            is_range_dash(c) || matches!(c, ',' | '&' | '/' | ')')
        });
        if disambiguated {
            return parse_panel_sequence(chars, k);
        }
    }

    (Vec::new(), after_num)
}

/// Cross-check manuscript prose files against the rendered figures' actual panel labels (`FIG-015`).
pub fn check_prose(
    prose_files: &[PathBuf],
    figures: &[(usize, String, Vec<String>)],
    strict_audit: bool,
) -> Result<ProseCheckReport, String> {
    let mut files_out = Vec::with_capacity(prose_files.len());
    let mut citations = Vec::new();
    for pf in prose_files {
        let raw = Workspace::read_regular_no_follow_bounded(
            pf,
            io::MAX_SCENE_OR_MEDIA_BYTES,
            "/prose",
        )
        .map_err(|f| {
            format!(
                "failed reading prose file {} ({}): {}",
                pf.display(),
                f.code.as_str(),
                f.pointer
            )
        })?;
        let content = String::from_utf8(raw)
            .map_err(|e| format!("prose file {} is not valid UTF-8: {e}", pf.display()))?;
        files_out.push(pf.display().to_string());
        citations.extend(parse_prose_citations(pf, &content));
    }

    let fig_map: BTreeMap<usize, (&String, &Vec<String>)> = figures
        .iter()
        .map(|(num, src, panels)| (*num, (src, panels)))
        .collect();

    let mut cited_by_fig: BTreeMap<usize, Vec<String>> = BTreeMap::new();
    let mut unknown_figure_citations = Vec::new();
    let mut errors = Vec::new();
    let mut warnings = Vec::new();

    for cit in &citations {
        if !fig_map.contains_key(&cit.figure_number) {
            warnings.push(format!(
                "FIG-015: {}:{} cites Fig. {} (`{}`), which is not in the rendered figure set (1..={})",
                cit.file,
                cit.line,
                cit.figure_number,
                cit.raw,
                figures.len()
            ));
            unknown_figure_citations.push(cit.clone());
            continue;
        }
        let entry = cited_by_fig.entry(cit.figure_number).or_default();
        for p in &cit.panels {
            if !entry.contains(p) {
                entry.push(p.clone());
            }
        }
    }

    let mut fig_checks = Vec::with_capacity(figures.len());
    for (fig_num, source, actual_panels) in figures {
        let cited_panels = cited_by_fig.get(fig_num).cloned().unwrap_or_default();
        let actual_exact: BTreeSet<&str> = actual_panels.iter().map(String::as_str).collect();
        let actual_lower: BTreeMap<String, &str> = actual_panels
            .iter()
            .map(|p| (p.to_ascii_lowercase(), p.as_str()))
            .collect();
        let cited_lower: BTreeSet<String> = cited_panels
            .iter()
            .map(|p| p.to_ascii_lowercase())
            .collect();

        let mut missing_panels = Vec::new();
        let mut case_mismatches = Vec::new();
        for cp in &cited_panels {
            if actual_exact.contains(cp.as_str()) {
                continue;
            }
            if let Some(&expected) = actual_lower.get(&cp.to_ascii_lowercase()) {
                case_mismatches.push(format!("{cp} (figure uses {expected})"));
                warnings.push(format!(
                    "FIG-015: Fig. {fig_num} ({source}) prose cites panel '{cp}', but figure uses '{expected}'"
                ));
            } else {
                missing_panels.push(cp.clone());
                errors.push(format!(
                    "FIG-015: Fig. {fig_num} ({source}) prose cites missing panel '{cp}' (available: {})",
                    if actual_panels.is_empty() {
                        "<none>".to_owned()
                    } else {
                        actual_panels.join(", ")
                    }
                ));
            }
        }

        let mut orphan_panels = Vec::new();
        for ap in actual_panels {
            if !cited_lower.contains(&ap.to_ascii_lowercase()) {
                orphan_panels.push(ap.clone());
                warnings.push(format!(
                    "FIG-015: Fig. {fig_num} ({source}) panel '{ap}' is not cited in manuscript prose (orphan panel)"
                ));
            }
        }

        fig_checks.push(FigureProseCheck {
            figure_number: *fig_num,
            source: source.clone(),
            actual_panels: actual_panels.clone(),
            cited_panels,
            missing_panels,
            orphan_panels,
            case_mismatches,
        });
    }

    let passed = errors.is_empty() && (!strict_audit || warnings.is_empty());
    Ok(ProseCheckReport {
        files: files_out,
        citations,
        figures: fig_checks,
        unknown_figure_citations,
        errors,
        warnings,
        passed,
    })
}

/// Render a single figure across all requested formats, running Reviewer #2 audit before writing.
#[allow(clippy::too_many_arguments)]
fn render_one_figure(
    input: &DiscoveredInput,
    figure_number: usize,
    doc: &FigSmithDocV1,
    portable: bool,
    ws: &Workspace,
    catalog: &Catalog,
    formats: &[RenderFormat],
    dpi: u32,
    out_dir: Option<&Path>,
    strict_audit: bool,
    linked_media: &[PathBuf],
    pack_paths: &[PathBuf],
) -> Result<FigureRenderResult, String> {
    let inputs = RenderInputs {
        catalog: Some(catalog),
        workspace: Some(ws),
        overlay: Overlay::None,
        report: None,
    };
    let lowered = render::lower(doc, &inputs)
        .map_err(|e| format!("lower {} failed ({}): {}", input.path.display(), e.code.as_str(), e.pointer))?;

    let mut staged: Vec<(RenderFormat, ExportKind, PathBuf, Encoded, Report)> =
        Vec::with_capacity(formats.len());

    let mut worst_status = GateStatus::Pass;
    let mut min_score: Option<i64> = None;
    let mut max_errors = 0usize;
    let mut max_warnings = 0usize;

    for &fmt in formats {
        let kind = fmt.to_export_kind(doc.journal_preset);
        let fmt_dpi = fmt.uses_dpi().then_some(dpi);
        let audit_target = kind.target(fmt_dpi);
        let encode_dpi = match kind {
            ExportKind::Pptx => fmt_dpi,
            _ => audit_target.dpi,
        };
        let encoded = render::encode(doc, &lowered.svg, kind, encode_dpi, false).map_err(|e| {
            format!(
                "encode {} ({}) failed ({}): {}",
                input.path.display(),
                fmt.as_str(),
                e.code.as_str(),
                e.pointer
            )
        })?;
        let report = engine::run_audit(doc, 0, audit_target, ws, Some(encoded.output()), portable)
            .map_err(|e| {
                format!(
                    "audit {} ({}) failed ({}): {}",
                    input.path.display(),
                    fmt.as_str(),
                    e.code.as_str(),
                    e.pointer
                )
            })?;

        worst_status = worst_gate_status(worst_status, report.status);
        if let Some(sc) = report.score {
            min_score = Some(min_score.map_or(sc, |cur| cur.min(sc)));
        }
        max_errors = max_errors.max(report.errors.len());
        max_warnings = max_warnings.max(report.warnings.len());

        let out_path = output_path_for(input, out_dir, kind.extension());
        staged.push((fmt, kind, out_path, encoded, report));
    }

    let audit_failed = is_audit_failed(worst_status, max_errors, max_warnings, strict_audit);
    let panel_labels = extract_panel_labels(doc);

    let mut outputs = Vec::with_capacity(staged.len());
    let mut dep_entries = Vec::with_capacity(staged.len());

    // Build deduplicated dependency list: <source.figsmith> <linked_media...> <packs...>
    let mut deps = Vec::with_capacity(1 + linked_media.len() + pack_paths.len());
    deps.push(input.path.clone());
    let mut seen_deps = BTreeSet::new();
    seen_deps.insert(input.path.clone());
    for m in linked_media {
        if seen_deps.insert(m.clone()) {
            deps.push(m.clone());
        }
    }
    for p in pack_paths {
        if seen_deps.insert(p.clone()) {
            deps.push(p.clone());
        }
    }

    if !audit_failed {
        let credits = figsmith_core::auditor::generate_credits(doc);
        let sidecar_md = (!credits.text.is_empty())
            .then(|| crate::tools::attribution_markdown(doc, &credits));
        for (fmt, _kind, out_path, encoded, _report) in staged {
            atomic_write(&out_path, &encoded.bytes)
                .map_err(|e| format!("failed writing {}: {e}", out_path.display()))?;
            let attribution_sidecar = if let Some(md) = &sidecar_md {
                let sidecar = PathBuf::from(format!("{}.ATTRIBUTION.md", out_path.display()));
                atomic_write(&sidecar, md.as_bytes())
                    .map_err(|e| format!("failed writing {}: {e}", sidecar.display()))?;
                Some(sidecar.display().to_string())
            } else {
                None
            };
            outputs.push(RenderedOutput {
                format: fmt.as_str().to_owned(),
                path: out_path.display().to_string(),
                bytes: encoded.bytes.len(),
                sha256: sha256_hex(&encoded.bytes),
                attribution_sidecar,
            });
            dep_entries.push((out_path, deps.clone()));
        }
    }

    let fig = RenderedFigure {
        source: input.path.display().to_string(),
        document_id: doc.document_id.as_str().to_owned(),
        figure_number,
        outputs,
        audit_status: gate_status_str(worst_status).to_owned(),
        audit_score: min_score,
        audit_errors: max_errors,
        audit_warnings: max_warnings,
        panel_labels,
    };
    Ok(FigureRenderResult {
        figure: fig,
        dep_entries,
        audit_failed,
    })
}

fn update_audit_summary(summary: &mut AuditSummary, fig: &RenderedFigure) {
    summary.total += 1;
    summary.total_errors += fig.audit_errors;
    summary.total_warnings += fig.audit_warnings;
    match fig.audit_status.as_str() {
        "pass" => summary.passed += 1,
        "review" => summary.review += 1,
        "blocked" => summary.blocked += 1,
        _ => summary.incomplete += 1,
    }
}

fn emit_manifest(manifest: &RenderManifest, as_json: bool, ndjson: bool) {
    if as_json {
        if ndjson {
            println!("{}", serde_json::to_string(manifest).unwrap());
        } else {
            println!("{}", serde_json::to_string_pretty(manifest).unwrap());
        }
    } else {
        let cycle_tag = manifest
            .cycle
            .map(|c| format!(" [cycle {c}]"))
            .unwrap_or_default();
        println!(
            "figsmith render{cycle_tag}: rendered={} skipped={} status={} (errors={} warnings={})",
            manifest.rendered.len(),
            manifest.skipped_unchanged.len(),
            if manifest.ok { "ok" } else { "failed" },
            manifest.audit_summary.total_errors,
            manifest.audit_summary.total_warnings,
        );
        for fig in &manifest.rendered {
            let outs: Vec<String> = fig
                .outputs
                .iter()
                .map(|o| format!("{} ({} B)", o.path, o.bytes))
                .collect();
            println!(
                "  Fig. {} [{}] {} -> {}",
                fig.figure_number,
                fig.audit_status,
                fig.source,
                outs.join(", ")
            );
        }
        if let Some(df) = &manifest.depfile {
            println!("  depfile: {df}");
        }
        if let Some(prose) = &manifest.prose_checks {
            for err in &prose.errors {
                eprintln!("  ERROR {err}");
            }
            for warn in &prose.warnings {
                eprintln!("  WARN  {warn}");
            }
        }
    }
}

/// Execute `figsmith render` and return the process exit code (`0`, `1`, `2`, or `4`).
pub fn execute_render(
    args: RenderArgs,
    explicit_packs: &[PathBuf],
    workspace: Option<&Path>,
) -> i32 {
    if args.dpi == 0 {
        eprintln!("Error: --dpi must be >= 1");
        return 2;
    }
    let granted_ws = workspace.map(Workspace::new);

    let effective_out_dir = match (&args.out_dir, &granted_ws) {
        (Some(od), Some(ws)) => match confine_path_to_workspace(od, ws, false, "out-dir") {
            Ok(p) => Some(p),
            Err(e) => {
                eprintln!("Error: {e}");
                return 2;
            }
        },
        (Some(od), None) => Some(od.clone()),
        (None, _) => None,
    };

    let effective_depfile = match (&args.depfile, &granted_ws) {
        (Some(df), Some(ws)) => match confine_path_to_workspace(df, ws, false, "depfile") {
            Ok(p) => Some(p),
            Err(e) => {
                eprintln!("Error: {e}");
                return 2;
            }
        },
        (Some(df), None) => Some(df.clone()),
        (None, _) => None,
    };

    let effective_prose: Vec<PathBuf> = if let Some(ws) = &granted_ws {
        let mut out = Vec::with_capacity(args.prose.len());
        for pf in &args.prose {
            match confine_path_to_workspace(pf, ws, true, "prose") {
                Ok(p) => out.push(p),
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            }
        }
        out
    } else {
        args.prose.clone()
    };

    let formats = normalize_formats(&args.formats);
    let pack_paths = resolve_pack_paths(explicit_packs);
    let catalog = Catalog::discover(explicit_packs);

    let max_cycles = if args.watch {
        args.max_cycles
    } else {
        Some(1)
    };
    if max_cycles == Some(0) {
        return 0;
    }
    let ndjson = args.watch && max_cycles != Some(1);

    let mut cache: HashMap<PathBuf, CachedFigureState> = HashMap::new();
    let mut cycle = 0usize;

    loop {
        if cycle > 0 {
            std::thread::sleep(Duration::from_millis(args.poll_ms));
        }
        cycle += 1;

        let discovered = match discover_inputs(&args.inputs, granted_ws.as_ref()) {
            Ok(v) => v,
            Err(e) => {
                eprintln!("Error: {e}");
                return 2;
            }
        };

        if let Err(e) = check_output_collisions(&discovered, &formats, effective_out_dir.as_deref())
        {
            eprintln!("Error: {e}");
            return 2;
        }

        let figure_numbers = assign_figure_numbers(&discovered);

        let mut rendered = Vec::new();
        let mut skipped_unchanged = Vec::new();
        let mut all_dep_entries = Vec::new();
        let mut prose_figures: Vec<(usize, String, Vec<String>)> = Vec::with_capacity(discovered.len());
        let mut audit_summary = AuditSummary::default();
        let mut any_audit_failed = false;

        for (idx, input) in discovered.iter().enumerate() {
            let fig_num = figure_numbers[idx];
            let (raw_bytes, doc, portable, ws, _portable_guard) =
                match load_scene(&input.path, granted_ws.as_ref(), effective_out_dir.as_deref()) {
                    Ok(v) => v,
                    Err(e) => {
                        eprintln!("Error: {e}");
                        return 1;
                    }
                };
            let linked_media = collect_linked_media(&doc, &ws);
            let fp = compute_figure_fingerprint(
                &input.path,
                &raw_bytes,
                &linked_media,
                &pack_paths,
                &formats,
                args.dpi,
                args.strict_audit,
            );
            let expected_outputs: Vec<PathBuf> = formats
                .iter()
                .map(|f| {
                    let ext = f.to_export_kind(doc.journal_preset).extension();
                    output_path_for(input, effective_out_dir.as_deref(), ext)
                })
                .collect();
            let all_outputs_present = expected_outputs.iter().all(|p| p.is_file());

            if args.watch && all_outputs_present {
                if let Some(prev) = cache.get(&input.path) {
                    if prev.fingerprint == fp {
                        skipped_unchanged.push(input.path.display().to_string());
                        update_audit_summary(&mut audit_summary, &prev.figure);
                        all_dep_entries.extend(prev.dep_entries.clone());
                        prose_figures.push((
                            fig_num,
                            prev.figure.source.clone(),
                            prev.figure.panel_labels.clone(),
                        ));
                        continue;
                    }
                }
            }

            match render_one_figure(
                input,
                fig_num,
                &doc,
                portable,
                &ws,
                &catalog,
                &formats,
                args.dpi,
                effective_out_dir.as_deref(),
                args.strict_audit,
                &linked_media,
                &pack_paths,
            ) {
                Ok(FigureRenderResult {
                    figure: fig,
                    dep_entries,
                    audit_failed: failed,
                }) => {
                    if failed {
                        any_audit_failed = true;
                    }
                    update_audit_summary(&mut audit_summary, &fig);
                    prose_figures.push((fig_num, fig.source.clone(), fig.panel_labels.clone()));
                    all_dep_entries.extend(dep_entries.clone());
                    if !failed {
                        cache.insert(
                            input.path.clone(),
                            CachedFigureState {
                                fingerprint: fp,
                                figure: fig.clone(),
                                dep_entries,
                            },
                        );
                    }
                    rendered.push(fig);
                }
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 1;
                }
            }
        }

        let prose_checks = if !effective_prose.is_empty() {
            match check_prose(&effective_prose, &prose_figures, args.strict_audit) {
                Ok(report) => Some(report),
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            }
        } else {
            None
        };
        let prose_failed = prose_checks.as_ref().is_some_and(|p| !p.passed);

        let depfile_out = if let Some(df_path) = &effective_depfile {
            if !any_audit_failed && !prose_failed {
                let df_text = match format_depfile(&all_dep_entries) {
                    Ok(s) => s,
                    Err(e) => {
                        eprintln!("Error formatting depfile {}: {e}", df_path.display());
                        return 2;
                    }
                };
                if let Err(e) = atomic_write(df_path, df_text.as_bytes()) {
                    eprintln!("Error writing depfile {}: {e}", df_path.display());
                    return 1;
                }
                Some(df_path.display().to_string())
            } else {
                None
            }
        } else {
            None
        };

        let ok = !any_audit_failed && !prose_failed;
        let exit_code = if ok { 0 } else { 4 };

        let manifest = RenderManifest {
            ok,
            exit_code,
            strict_audit: args.strict_audit,
            formats: formats.iter().map(|f| f.as_str().to_owned()).collect(),
            cycle: args.watch.then_some(cycle),
            rendered,
            skipped_unchanged,
            depfile: depfile_out,
            audit_summary,
            prose_checks,
        };
        emit_manifest(&manifest, args.json, ndjson);

        if let Some(limit) = max_cycles {
            if cycle >= limit {
                return exit_code;
            }
        }
    }
}
