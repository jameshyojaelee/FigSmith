//! Clap CLI command surface for the authoritative `figsmith` pure-Rust binary (Ruling R-07).

use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use clap::{Parser, Subcommand, ValueEnum};
use figsmith_core::auditor::{GateStatus, Target, TargetFormat};
use figsmith_core::biosuite::{Peer, PrivacyPolicy};
use figsmith_core::io::{self, Loaded};
use figsmith_core::schema::{Id, Preset};
use serde_json::{json, Value};

use crate::biosuite_client;
use crate::catalog::Catalog;
use crate::copilot::{self, CopilotProvider};
use crate::engine::{self, Branch};
use crate::fonts;
use crate::harness;
use crate::install_agent::{self, AgentHost, InstallOptions};
use crate::mcp::{self, privacy_label_str};
use crate::render::{self, ExportKind, Overlay, RenderInputs};
use crate::tools::{canonical_text, Harness};
use crate::workspace::{atomic_write, Workspace};

#[path = "render_cmd.rs"]
pub mod render_cmd;

#[derive(Debug, Parser)]
#[command(
    name = "figsmith",
    version = crate::CLI_VERSION,
    about = "FigSmith — Pure-Rust biological schematic studio CLI, headless HPC renderer, and Vetted-Vector MCP server."
)]
pub struct Cli {
    /// Override active privacy shield tier (open_local_default | metrics_only_redaction | airgapped_local_only).
    #[arg(long, global = true)]
    pub privacy: Option<String>,

    /// Explicit .fspack file or directory to load (repeatable).
    #[arg(long = "pack", global = true)]
    pub packs: Vec<PathBuf>,

    /// Granted workspace root (defaults to current working directory).
    #[arg(long, global = true)]
    pub workspace: Option<PathBuf>,

    #[command(subcommand)]
    pub command: Commands,
}

#[derive(Debug, Clone, Copy, ValueEnum)]
pub enum FormatArg {
    Svg,
    Pdf,
    Png,
    Tiff,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, ValueEnum)]
pub enum ExportFormatArg {
    Svg,
    Pdf,
    Png,
    Tiff,
    Eps,
    Pptx,
    Jpeg,
    Webp,
    #[value(name = "ai-svg", alias = "illustrator-svg")]
    AiSvg,
}

impl From<FormatArg> for TargetFormat {
    fn from(f: FormatArg) -> Self {
        match f {
            FormatArg::Svg => TargetFormat::Svg,
            FormatArg::Pdf => TargetFormat::Pdf,
            FormatArg::Png => TargetFormat::Png,
            FormatArg::Tiff => TargetFormat::Tiff,
        }
    }
}

#[derive(Debug, Subcommand)]
pub enum Commands {
    /// Print build, schema, loopback port, and bundled font metadata.
    Info {
        #[arg(long)]
        json: bool,
    },
    /// Diagnose bundled fonts, verified icon packs, BioSuite loopback peers, and local AI CLIs.
    Doctor {
        #[arg(long)]
        json: bool,
    },
    /// Search installed verified .fspack icon catalogs (supports CL/GO/MeSH & wet-lab synonyms).
    Search {
        query: String,
        #[arg(long)]
        zero_only: bool,
        #[arg(long, default_value_t = 20)]
        limit: usize,
        #[arg(long)]
        json: bool,
    },
    /// Run Reviewer #2 pre-submission audit (FIG-001..FIG-015). Exits 4 on blocking errors/incomplete checks.
    Audit {
        file: PathBuf,
        #[arg(long, value_enum, default_value_t = FormatArg::Pdf)]
        format: FormatArg,
        #[arg(long)]
        dpi: Option<u32>,
        /// Run up to 2 bounded native auto-repair rounds and write fixed canonical .figsmith/.figsmithz in place.
        #[arg(long)]
        fix: bool,
        /// Permit `--fix` to resequence panel letters (`FixAction::Resequence`). Disabled by default to avoid inverting panel/caption references.
        #[arg(long)]
        allow_resequence: bool,
        #[arg(long)]
        json: bool,
    },
    /// Export a .figsmith / .figsmithz figure to SVG, Type-42 PDF, PNG, PLOS-PACE TIFF, EPS, PPTX, JPEG, WebP, or Illustrator 72-dpi SVG.
    Export {
        file: PathBuf,
        #[arg(short, long)]
        out: PathBuf,
        #[arg(long, value_enum)]
        format: Option<ExportFormatArg>,
        #[arg(long)]
        dpi: Option<u32>,
        /// Emit press-ready CMYK color space (supported for EPS and JPEG exports).
        #[arg(long)]
        cmyk: bool,
        #[arg(long)]
        allow_warnings: bool,
        #[arg(long)]
        json: bool,
    },
    /// Figures-as-Code compiler: batch/incremental render `.figsmith` files or directories with `--strict-audit`, `--depfile`, `--prose`, and `--watch`.
    Render(render_cmd::RenderArgs),
    /// Semantic composition macros (`compose plate|pathway|workflow`) reading closed JSON request.
    Compose {
        #[command(subcommand)]
        kind: ComposeKind,
    },
    /// Native AI Figure Harness stdin/stdout adapter (`harness compose|repairs`).
    Harness {
        #[command(subcommand)]
        op: HarnessOp,
    },
    /// Initialize FigSmith Git-friendly .gitignore (.figsmith-cache/) and .gitattributes in a directory.
    GitInit {
        #[arg(default_value = ".")]
        dir: PathBuf,
    },
    /// Run the authoritative pure-Rust rmcp 3.16.0 MCP server (`mcp stdio|http`).
    Mcp {
        #[command(subcommand)]
        transport: McpTransport,
    },
    /// Install FigSmith MCP registration + SKILL.md into local AI hosts (non-destructive .bak backups).
    InstallAgent {
        /// Target host: all|claude-code|claude-desktop|codex|cursor|antigravity|gemini-cli|windsurf|vscode|ollama
        #[arg(long = "target", alias = "host", default_value = "all")]
        target: String,
        #[arg(long)]
        dry_run: bool,
        #[arg(long)]
        home_dir: Option<PathBuf>,
        #[arg(long)]
        binary: Option<PathBuf>,
        #[arg(long)]
        json: bool,
    },
    /// Detect or invoke user's installed local AI subscription CLIs / Ollama ($0 extra API fees).
    Copilot {
        #[command(subcommand)]
        op: CopilotOp,
    },
    /// Inspect or validate declarative Motion Studio timelines (`motion validate <file>`).
    Motion {
        #[command(subcommand)]
        op: MotionOp,
    },
    /// Verify an `osi-handoff-v2` Vault panel directory and print its structured verification summary.
    VerifyHandoff {
        dir: PathBuf,
        /// Require explicit `cleanSha256` on `osi.panel.svg/1` and `osi.panel.svg-raster/1` envelopes.
        #[arg(long)]
        strict_clean_sha256: bool,
        /// Verify read-only without writing `<dir>/receipts/figsmith.json`.
        #[arg(long)]
        no_receipt: bool,
        #[arg(long)]
        json: bool,
    },
    /// Generate and optionally export a structured `osi.preflight/1` journal preflight report (`Nature`, `Science`, `Cell`, `PLOS` single/1.5/double-col bounds, DPI floor, >=7 pt font floor, Okabe-Ito CVD, and `osi-handoff-v2` provenance). Exits 4 if preflight fails.
    #[command(name = "preflight-report", alias = "preflight_report")]
    PreflightReport {
        file: PathBuf,
        /// Journal column preset slug (e.g. nature-1col, nature-1.5col, nature-2col, science-1col, science-1.5col, science-3col, cell-1col, cell-1.5col, cell-2col, plos-1col, plos-1.5col, plos-2col). Defaults to document preset.
        #[arg(long)]
        preset: Option<String>,
        #[arg(long, value_enum)]
        format: Option<FormatArg>,
        #[arg(long)]
        dpi: Option<u32>,
        /// Require every linked panel in the document to carry verified `osi-handoff-v2` provenance.
        #[arg(long)]
        require_handoff_v2: bool,
        /// Optional output path to write the `osi.preflight/1` JSON report atomically.
        #[arg(short, long)]
        out: Option<PathBuf>,
        #[arg(long)]
        json: bool,
    },
}

#[derive(Debug, Subcommand)]
pub enum MotionOp {
    /// Validate a figure's motion timeline for structure, timing, loop continuity, and export readiness.
    Validate {
        file: PathBuf,
        #[arg(long)]
        json: bool,
    },
}

#[derive(Debug, Subcommand)]
pub enum ComposeKind {
    Plate {
        /// Path to JSON request file, or `-` for stdin.
        #[arg(short, long, default_value = "-")]
        input: String,
        #[arg(short, long)]
        out: Option<PathBuf>,
        #[arg(long)]
        json: bool,
    },
    Pathway {
        #[arg(short, long, default_value = "-")]
        input: String,
        #[arg(short, long)]
        out: Option<PathBuf>,
        #[arg(long)]
        json: bool,
    },
    Workflow {
        #[arg(short, long, default_value = "-")]
        input: String,
        #[arg(short, long)]
        out: Option<PathBuf>,
        #[arg(long)]
        json: bool,
    },
}

#[derive(Debug, Subcommand)]
pub enum HarnessOp {
    /// Read one closed semantic composition request on stdin and emit result JSON on stdout.
    Compose,
    /// Read a Reviewer #2 audit request on stdin and emit disposable repair advice JSON on stdout.
    Repairs,
}

#[derive(Debug, Subcommand)]
pub enum McpTransport {
    /// Standard input/output MCP transport (default for local AI hosts).
    Stdio,
    /// Loopback-only Streamable HTTP MCP server (:47862 fallback when Desktop holds :47861).
    Http {
        #[arg(long, default_value_t = crate::FALLBACK_LOOPBACK_PORT)]
        port: u16,
        #[arg(long)]
        token: Option<String>,
        /// Optional path to read or persist (`0600`) the bearer token instead of passing `--token` in argv.
        #[arg(long = "token-file")]
        token_file: Option<PathBuf>,
    },
}

#[derive(Debug, Subcommand)]
pub enum CopilotOp {
    /// Detect installed local CLIs (claude, codex, gemini, ollama) and privacy tier allowance.
    Detect {
        #[arg(long)]
        json: bool,
    },
    /// Run a prompt non-interactively through an allowed local CLI or isolated Ollama.
    Run {
        #[arg(long)]
        provider: String,
        #[arg(long)]
        prompt: String,
        #[arg(long)]
        model: Option<String>,
        #[arg(long)]
        effort: Option<String>,
        #[arg(long)]
        dry_run: bool,
        #[arg(long)]
        json: bool,
    },
}

/// Parse one privacy tier string (treating unset/empty as `OpenLocalDefault` and failing closed
/// to `MetricsOnlyRedaction` on unrecognized non-empty values).
fn parse_privacy_policy_single(raw: Option<&str>) -> PrivacyPolicy {
    let Some(val) = raw.map(str::trim).filter(|s| !s.is_empty()) else {
        return PrivacyPolicy::default();
    };
    let lowered = val.to_ascii_lowercase();
    let normalized = match lowered.as_str() {
        "open" => "open_local_default",
        "metrics" => "metrics_only_redaction",
        "airgap" | "airgapped" => "airgapped_local_only",
        other => other,
    };
    PrivacyPolicy::from_config(Some(normalized))
}

/// Parse active PrivacyPolicy monotonically from BOTH `FIGSMITH_PRIVACY_TIER` and
/// `FIGSMITH_PRIVACY_MODE` plus optional CLI `--privacy` override (`#53 #6`).
/// Callers may escalate via `--privacy`, NEVER downgrade below an environment-enforced floor.
pub fn resolve_privacy_policy(cli_override: Option<&str>) -> PrivacyPolicy {
    let env_tier = std::env::var("FIGSMITH_PRIVACY_TIER").ok();
    let env_mode = std::env::var("FIGSMITH_PRIVACY_MODE").ok();
    let env_floor = parse_privacy_policy_single(env_tier.as_deref())
        .compose(parse_privacy_policy_single(env_mode.as_deref()));
    env_floor.compose(parse_privacy_policy_single(cli_override))
}

fn infer_export_format(path: &Path) -> Option<ExportFormatArg> {
    match path
        .extension()
        .and_then(|s| s.to_str())
        .map(|s| s.to_ascii_lowercase())
        .as_deref()
    {
        Some("svg") => Some(ExportFormatArg::Svg),
        Some("pdf") => Some(ExportFormatArg::Pdf),
        Some("png") => Some(ExportFormatArg::Png),
        Some("tif" | "tiff") => Some(ExportFormatArg::Tiff),
        Some("eps") => Some(ExportFormatArg::Eps),
        Some("pptx") => Some(ExportFormatArg::Pptx),
        Some("jpg" | "jpeg") => Some(ExportFormatArg::Jpeg),
        Some("webp") => Some(ExportFormatArg::Webp),
        _ => None,
    }
}

fn build_target(fmt: TargetFormat, dpi: Option<u32>) -> Result<Target, String> {
    match fmt {
        TargetFormat::Svg | TargetFormat::Pdf => {
            if dpi.is_some() {
                return Err("SVG and PDF targets require null/omitted --dpi".into());
            }
            Ok(Target { format: fmt, dpi: None })
        }
        TargetFormat::Png | TargetFormat::Tiff => Ok(Target {
            format: fmt,
            dpi: Some(dpi.unwrap_or(300)),
        }),
    }
}

/// Load a `.figsmith` / `.figsmithz` file using workspace confinement (when `--workspace` is set),
/// bounded `O_NOFOLLOW | O_NONBLOCK` reads, and an isolated temporary extraction cache for
/// `.figsmithz` bundles so source directories are never polluted (`R14-M7`).
#[allow(clippy::type_complexity)]
fn load_scene_confined(
    path: &Path,
    granted_ws: Option<&Workspace>,
) -> Result<
    (
        PathBuf,
        Vec<u8>,
        figsmith_core::schema::FigSmithDocV1,
        bool,
        Workspace,
        render_cmd::PortableTempGuard,
    ),
    (i32, String),
> {
    let resolved = match granted_ws {
        Some(ws) => render_cmd::confine_path_to_workspace(path, ws, true, "input")
            .map_err(|e| (2, e))?,
        None => path.to_path_buf(),
    };
    let (raw_bytes, doc, portable, ws, guard) =
        render_cmd::load_scene(&resolved, granted_ws, None).map_err(|e| (1, e))?;
    Ok((resolved, raw_bytes, doc, portable, ws, guard))
}

/// Repack a repaired document back into its portable `.figsmithz` archive, preserving original
/// embedded icons and linked media while regenerating thumbnails and preview PDF (`R14-F4`).
fn repack_portable_bytes(
    orig_bytes: &[u8],
    fixed_doc: &figsmith_core::schema::FigSmithDocV1,
    ws: &Workspace,
    catalog: &Catalog,
) -> Result<Vec<u8>, String> {
    let Loaded::Portable(mut bundle) = io::load_any(orig_bytes)
        .map_err(|f| format!("reopen portable archive ({}): {}", f.code.as_str(), f.pointer))?
    else {
        return Err("expected portable .figsmithz archive".to_owned());
    };
    bundle.document = fixed_doc.clone();
    let inputs = RenderInputs {
        catalog: Some(catalog),
        workspace: Some(ws),
        overlay: Overlay::None,
        report: None,
    };
    let low = render::lower(fixed_doc, &inputs)
        .map_err(|f| format!("lower repaired portable scene ({}): {}", f.code.as_str(), f.pointer))?;
    let (thumb, _) = render::preview_png(fixed_doc, &low.svg, 512, None)
        .map_err(|f| format!("render portable thumbnail ({}): {}", f.code.as_str(), f.pointer))?;
    let pdf = render::encode(fixed_doc, &low.svg, ExportKind::Pdf, None, false)
        .map_err(|f| format!("render portable preview pdf ({}): {}", f.code.as_str(), f.pointer))?;
    bundle.thumbnail_png = thumb;
    bundle.preview_pdf = pdf.bytes;
    io::write_portable(&bundle)
        .map_err(|f| format!("encode portable archive ({}): {}", f.code.as_str(), f.pointer))
}

fn read_input_json(input: &str) -> Result<Value, String> {
    let text = if input == "-" {
        let mut s = String::new();
        std::io::stdin()
            .read_to_string(&mut s)
            .map_err(|e| format!("stdin read failed: {e}"))?;
        s
    } else {
        fs::read_to_string(input).map_err(|e| format!("read {input}: {e}"))?
    };
    figsmith_core::canon::parse_strict(text.as_bytes())
        .map_err(|e| format!("invalid JSON: {e}"))
}

/// Run the `git-init` command in `dir`: creates/updates `.gitignore` (`.figsmith-cache/`) and `.gitattributes`.
pub fn run_git_init(dir: &Path) -> Result<Value, String> {
    fs::create_dir_all(dir).map_err(|e| format!("create dir {}: {e}", dir.display()))?;
    let gi_path = dir.join(".gitignore");
    let existing_gi = fs::read_to_string(&gi_path).unwrap_or_default();
    let mut new_gi = existing_gi.clone();
    let mut gi_changed = false;
    for line in [".figsmith-cache/", "*.figsmith-tmp-*"] {
        if !new_gi.lines().any(|l| l.trim() == line) {
            if !new_gi.is_empty() && !new_gi.ends_with('\n') {
                new_gi.push('\n');
            }
            new_gi.push_str(line);
            new_gi.push('\n');
            gi_changed = true;
        }
    }
    if gi_changed || !gi_path.exists() {
        atomic_write(&gi_path, new_gi.as_bytes()).map_err(|e| format!("write .gitignore: {e}"))?;
    }

    let ga_path = dir.join(".gitattributes");
    let existing_ga = fs::read_to_string(&ga_path).unwrap_or_default();
    let mut new_ga = existing_ga.clone();
    let mut ga_changed = false;
    for line in [
        "*.figsmith text eol=lf diff=json",
        "*.figsmithz binary",
        "*.fspack binary",
    ] {
        if !new_ga.lines().any(|l| l.trim() == line) {
            if !new_ga.is_empty() && !new_ga.ends_with('\n') {
                new_ga.push('\n');
            }
            new_ga.push_str(line);
            new_ga.push('\n');
            ga_changed = true;
        }
    }
    if ga_changed || !ga_path.exists() {
        atomic_write(&ga_path, new_ga.as_bytes())
            .map_err(|e| format!("write .gitattributes: {e}"))?;
    }

    Ok(json!({
        "directory": dir.display().to_string(),
        "gitignore": gi_path.display().to_string(),
        "gitattributes": ga_path.display().to_string(),
    }))
}

/// Execute the parsed CLI and return process exit code (`0` = ok, `4` = audit blocked/incomplete, `1` = error).
pub fn execute(cli: Cli) -> i32 {
    let policy = resolve_privacy_policy(cli.privacy.as_deref());
    let granted_ws = cli.workspace.as_deref().map(Workspace::new);
    let ws_root = cli
        .workspace
        .clone()
        .unwrap_or_else(|| std::env::current_dir().unwrap_or_else(|_| PathBuf::from(".")));

    match cli.command {
        Commands::Info { json: as_json } => {
            let info = crate::cli_info();
            if as_json {
                println!("{}", serde_json::to_string_pretty(&info).unwrap());
            } else {
                println!(
                    "{} {} (schema {}, loopback :{} / fallback :{}, fonts: {})",
                    info.name,
                    info.version,
                    info.schema_version,
                    info.loopback_port,
                    info.fallback_port,
                    info.bundled_fonts.join(" + ")
                );
            }
            0
        }

        Commands::Doctor { json: as_json } => {
            let catalog = Catalog::discover(&cli.packs);
            let bundle = fonts::font_bundle();
            let home = crate::catalog::home_dir();
            let peers: Vec<Value> = [Peer::Pstash, Peer::Flowcyto, Peer::Sigcurve, Peer::Pixelogy]
                .into_iter()
                .map(|p| {
                    let discovered = home
                        .as_deref()
                        .and_then(|h| biosuite_client::discover(p, h).ok());
                    json!({
                        "app": format!("{p:?}").to_ascii_lowercase(),
                        "port": p.port(),
                        "discovered": discovered.is_some(),
                    })
                })
                .collect();
            let copilot_report = copilot::detect_providers(policy, &[]);
            let report = json!({
                "ok": true,
                "version": crate::CLI_VERSION,
                "schemaVersion": figsmith_core::SCENE_SCHEMA_VERSION,
                "privacyTier": privacy_label_str(policy),
                "fonts": {
                    "bundledFamilies": figsmith_export::BUNDLED_FONT_FAMILIES,
                    "loadedFaces": bundle.faces().len(),
                },
                "catalog": {
                    "packsLoaded": catalog.loaded.len(),
                    "totalIcons": catalog.icon_count(),
                    "packs": catalog.loaded,
                    "errors": catalog.errors,
                },
                "mcp": {
                    "toolsCount": crate::registry::TOOLS.len(),
                    "promptsCount": mcp::PROMPTS.len(),
                    "resourcesCount": mcp::RESOURCES.len(),
                    "desktopPort": crate::DEFAULT_LOOPBACK_PORT,
                    "fallbackPort": crate::FALLBACK_LOOPBACK_PORT,
                },
                "biosuitePeers": peers,
                "copilot": copilot_report,
            });
            if as_json {
                println!("{}", serde_json::to_string_pretty(&report).unwrap());
            } else {
                println!(
                    "FigSmith {} doctor: fonts={} faces, packs={} ({} icons), privacy={}",
                    crate::CLI_VERSION,
                    bundle.faces().len(),
                    catalog.loaded.len(),
                    catalog.icon_count(),
                    privacy_label_str(policy)
                );
            }
            0
        }

        Commands::Search {
            query,
            zero_only,
            limit,
            json: as_json,
        } => {
            let catalog = Catalog::discover(&cli.packs);
            let hits = catalog.search(&query, zero_only, limit.clamp(1, 50));
            if as_json {
                println!(
                    "{}",
                    serde_json::to_string_pretty(&json!({"query": query, "zeroOnly": zero_only, "items": hits})).unwrap()
                );
            } else {
                for h in &hits {
                    println!("{} | {} | {:?} | ports={:?}", h.icon_id, h.title, h.spdx, h.ports);
                }
            }
            0
        }

        Commands::Audit {
            file,
            format,
            dpi,
            fix,
            allow_resequence,
            json: as_json,
        } => {
            let target = match build_target(format.into(), dpi) {
                Ok(t) => t,
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            };
            let (resolved_file, raw_bytes, doc, portable, ws, _portable_guard) =
                match load_scene_confined(&file, granted_ws.as_ref()) {
                    Ok(v) => v,
                    Err((rc, e)) => {
                        eprintln!("Error: {e}");
                        return rc;
                    }
                };
            let catalog = Catalog::discover(&cli.packs);
            let mut h = Harness::new(ws.clone(), catalog, policy);
            let doc_id = doc.document_id.as_str().to_owned();
            let mut branch = match Branch::open(doc) {
                Ok(b) => b,
                Err(e) => {
                    eprintln!("Error: scene invalid ({})", e.code.as_str());
                    return 1;
                }
            };
            branch.portable = portable;
            h.docs.insert(Id::new(doc_id.clone()).unwrap(), branch);

            let report = if fix {
                match harness::repair_loop_with_options(&mut h, &doc_id, target, allow_resequence) {
                    Ok(run) => {
                        if !run.applied.is_empty() {
                            let fixed_doc = match h.branch(&doc_id) {
                                Ok(b) => b.doc.clone(),
                                Err(e) => {
                                    eprintln!("Error reading repaired branch ({})", e.code.as_str());
                                    return 1;
                                }
                            };
                            let out_bytes = if portable {
                                match repack_portable_bytes(&raw_bytes, &fixed_doc, &ws, &h.catalog) {
                                    Ok(b) => b,
                                    Err(e) => {
                                        eprintln!("Error encoding repaired .figsmithz: {e}");
                                        return 1;
                                    }
                                }
                            } else {
                                match io::encode_plain(&fixed_doc) {
                                    Ok(b) => b,
                                    Err(e) => {
                                        eprintln!(
                                            "Error encoding repaired scene ({})",
                                            e.code.as_str()
                                        );
                                        return 1;
                                    }
                                }
                            };
                            if let Err(e) = atomic_write(&resolved_file, &out_bytes) {
                                eprintln!(
                                    "Error writing repaired file {}: {e}",
                                    resolved_file.display()
                                );
                                return 1;
                            }
                        }
                        run.final_report
                    }
                    Err(e) => {
                        eprintln!("Error: repair failed ({})", e.code.as_str());
                        return 1;
                    }
                }
            } else {
                // Measure exact target consistently with `--fix`, `export`, `render`, and MCP (`R14-F3`, `R02-M-06`).
                match h.audit_branch(&doc_id, target) {
                    Ok(r) => r,
                    Err(e) => {
                        eprintln!("Error: audit failed ({})", e.code.as_str());
                        return 1;
                    }
                }
            };

            if as_json {
                println!("{}", serde_json::to_string_pretty(&report).unwrap());
            } else {
                println!(
                    "Audit {}: status={:?} errors={} warnings={} score={:?}",
                    resolved_file.display(),
                    report.status,
                    report.errors.len(),
                    report.warnings.len(),
                    report.score
                );
            }
            match report.status {
                GateStatus::Blocked | GateStatus::Incomplete => 4,
                GateStatus::Review | GateStatus::Pass => 0,
            }
        }

        Commands::Export {
            file,
            out,
            format,
            dpi,
            cmyk,
            allow_warnings,
            json: as_json,
        } => {
            let fmt = match format.or_else(|| infer_export_format(&out)) {
                Some(f) => f,
                None => {
                    eprintln!(
                        "Error: specify --format svg|pdf|png|tiff|eps|pptx|jpeg|webp|ai-svg or matching output extension"
                    );
                    return 2;
                }
            };
            if cmyk && !matches!(fmt, ExportFormatArg::Eps | ExportFormatArg::Jpeg) {
                eprintln!("Error: --cmyk is only supported for --format eps or --format jpeg");
                return 2;
            }
            if dpi.is_some()
                && matches!(
                    fmt,
                    ExportFormatArg::Svg
                        | ExportFormatArg::Pdf
                        | ExportFormatArg::Eps
                        | ExportFormatArg::AiSvg
                )
            {
                eprintln!("Error: SVG, PDF, EPS, and AI-SVG targets require omitted --dpi");
                return 2;
            }
            let resolved_out = match &granted_ws {
                Some(ws) => match render_cmd::confine_path_to_workspace(&out, ws, false, "out") {
                    Ok(p) => p,
                    Err(e) => {
                        eprintln!("Error: {e}");
                        return 2;
                    }
                },
                None => out.clone(),
            };
            let (_resolved_file, _raw_bytes, doc, portable, ws, _portable_guard) =
                match load_scene_confined(&file, granted_ws.as_ref()) {
                    Ok(v) => v,
                    Err((rc, e)) => {
                        eprintln!("Error: {e}");
                        return rc;
                    }
                };
            let catalog = Catalog::discover(&cli.packs);
            let kind = match fmt {
                ExportFormatArg::Svg => ExportKind::Svg,
                ExportFormatArg::Pdf => ExportKind::Pdf,
                ExportFormatArg::Png => ExportKind::Png,
                ExportFormatArg::Tiff => {
                    if doc.journal_preset == Preset::PlosPace {
                        ExportKind::PlosTiff
                    } else {
                        ExportKind::Tiff
                    }
                }
                ExportFormatArg::Eps if cmyk => ExportKind::EpsCmyk,
                ExportFormatArg::Eps => ExportKind::Eps,
                ExportFormatArg::Pptx => ExportKind::Pptx,
                ExportFormatArg::Jpeg if cmyk => ExportKind::JpegCmyk,
                ExportFormatArg::Jpeg => ExportKind::Jpeg,
                ExportFormatArg::Webp => ExportKind::Webp,
                ExportFormatArg::AiSvg => ExportKind::AiSvg,
            };
            let audit_target = kind.target(dpi);
            let inputs = RenderInputs {
                catalog: Some(&catalog),
                workspace: Some(&ws),
                overlay: Overlay::None,
                report: None,
            };
            let lowered = match render::lower(&doc, &inputs) {
                Ok(l) => l,
                Err(e) => {
                    eprintln!("Error: export lower failed ({})", e.code.as_str());
                    return 1;
                }
            };
            let encode_dpi = match kind {
                ExportKind::Pptx => dpi,
                _ => audit_target.dpi,
            };
            let encoded = match render::encode(&doc, &lowered.svg, kind, encode_dpi, false) {
                Ok(e) => e,
                Err(e) => {
                    eprintln!("Error: export render failed ({})", e.code.as_str());
                    return 1;
                }
            };
            let report = match engine::run_audit(&doc, 0, audit_target, &ws, Some(encoded.output()), portable) {
                Ok(r) => r,
                Err(e) => {
                    eprintln!("Error: preflight audit failed ({})", e.code.as_str());
                    return 1;
                }
            };
            let blocked = match report.status {
                GateStatus::Blocked | GateStatus::Incomplete => true,
                GateStatus::Review => !allow_warnings,
                GateStatus::Pass => false,
            };
            if blocked {
                if as_json {
                    println!("{}", serde_json::to_string_pretty(&report).unwrap());
                } else {
                    eprintln!(
                        "AUDIT_BLOCKED: status={:?} errors={} warnings={} (pass --allow-warnings for review)",
                        report.status,
                        report.errors.len(),
                        report.warnings.len()
                    );
                }
                return 4;
            }
            if let Err(e) = atomic_write(&resolved_out, &encoded.bytes) {
                eprintln!("Error writing {}: {e}", resolved_out.display());
                return 1;
            }
            let credits = figsmith_core::auditor::generate_credits(&doc);
            if !credits.text.is_empty() {
                let sidecar = PathBuf::from(format!("{}.ATTRIBUTION.md", resolved_out.display()));
                let md = crate::tools::attribution_markdown(&doc, &credits);
                if let Err(e) = atomic_write(&sidecar, md.as_bytes()) {
                    eprintln!("Error writing {}: {e}", sidecar.display());
                    return 1;
                }
            }
            let reported_target = Target {
                format: audit_target.format,
                dpi: if audit_target.dpi.is_some() {
                    encoded.dpi.or(audit_target.dpi)
                } else {
                    None
                },
            };
            let out_json = json!({
                "ok": true,
                "file": resolved_out.display().to_string(),
                "bytes": encoded.bytes.len(),
                "sha256": figsmith_core::sha256_hex(&encoded.bytes),
                "format": kind.extension(),
                "cmyk": cmyk,
                "target": reported_target,
                "actualDpi": encoded.dpi,
                "status": report.status,
                "strictBanner": credits.strict_banner,
            });
            if as_json {
                println!("{}", serde_json::to_string_pretty(&out_json).unwrap());
            } else {
                println!(
                    "Exported {} ({} B, {:?}, status={:?})",
                    resolved_out.display(),
                    encoded.bytes.len(),
                    kind,
                    report.status
                );
            }
            0
        }

        Commands::Render(args) => {
            render_cmd::execute_render(args, &cli.packs, cli.workspace.as_deref())
        }

        Commands::Compose { kind } => {
            let (expected_macro, input, out, as_json) = match kind {
                ComposeKind::Plate { input, out, json } => ("compose_manuscript_plate", input, out, json),
                ComposeKind::Pathway { input, out, json } => ("compose_pathway_scaffold", input, out, json),
                ComposeKind::Workflow { input, out, json } => ("compose_workflow_timeline", input, out, json),
            };
            let req = match read_input_json(&input) {
                Ok(v) => v,
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            };
            if req.get("macro").and_then(Value::as_str) != Some(expected_macro) {
                eprintln!("Error: expected request macro '{expected_macro}'");
                return 2;
            }
            let catalog = Catalog::discover(&cli.packs);
            let mut h = Harness::new(Workspace::new(&ws_root), catalog, policy);
            let res = harness::compose(&mut h, &req);
            if res["ok"].as_bool() == Some(true) {
                if let Some(out_path) = out {
                    if let Some(doc_id) = res["documentId"].as_str() {
                        if let Ok(b) = h.branch(doc_id) {
                            if let Ok(bytes) = io::encode_plain(&b.doc) {
                                if let Err(e) = atomic_write(&out_path, &bytes) {
                                    eprintln!("Error writing {}: {e}", out_path.display());
                                    return 1;
                                }
                            }
                        }
                    }
                }
                if as_json {
                    println!("{}", serde_json::to_string_pretty(&res).unwrap());
                } else {
                    println!("{}", canonical_text(&res));
                }
                0
            } else {
                println!("{}", canonical_text(&res));
                1
            }
        }

        Commands::Harness { op } => {
            let req = match read_input_json("-") {
                Ok(v) => v,
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            };
            let catalog = Catalog::discover(&cli.packs);
            let mut h = Harness::new(Workspace::new(&ws_root), catalog, policy);
            match op {
                HarnessOp::Compose => {
                    let res = harness::compose(&mut h, &req);
                    println!("{}", canonical_text(&res));
                    if res["ok"].as_bool() == Some(true) { 0 } else { 1 }
                }
                HarnessOp::Repairs => {
                    if let Some(file) = req.get("file").and_then(Value::as_str) {
                        match load_scene_confined(Path::new(file), granted_ws.as_ref()) {
                            Ok((_p, _raw, doc, portable, ws, _guard)) => {
                                let target: Target = req
                                    .get("target")
                                    .and_then(|t| serde_json::from_value(t.clone()).ok())
                                    .unwrap_or(Target {
                                        format: TargetFormat::Pdf,
                                        dpi: None,
                                    });
                                let doc_id = doc.document_id.as_str().to_owned();
                                let mut repair_h = Harness::new(ws.clone(), Catalog::discover(&cli.packs), policy);
                                if let Ok(mut b) = Branch::open(doc.clone()) {
                                    b.portable = portable;
                                    repair_h.docs.insert(Id::new(doc_id.clone()).unwrap(), b);
                                    if let Ok(rep) = repair_h.audit_branch(&doc_id, target) {
                                        let adv = harness::repairs(&repair_h, &doc, &rep);
                                        println!("{}", canonical_text(&adv));
                                        return 0;
                                    }
                                }
                            }
                            Err((2, _)) => {
                                println!(
                                    "{}",
                                    canonical_text(&json!({
                                        "v": 1,
                                        "ok": false,
                                        "code": "FORBIDDEN",
                                        "reason": "workspace",
                                        "pointer": "/file",
                                        "currentRev": null
                                    }))
                                );
                                return 2;
                            }
                            Err(_) => {}
                        }
                    }
                    println!(
                        "{}",
                        canonical_text(&json!({
                            "v": 1,
                            "ok": false,
                            "code": "INVALID_INPUT",
                            "reason": "schema",
                            "pointer": "",
                            "currentRev": null
                        }))
                    );
                    1
                }
            }
        }

        Commands::GitInit { dir } => match run_git_init(&dir) {
            Ok(v) => {
                println!("{}", serde_json::to_string_pretty(&v).unwrap());
                0
            }
            Err(e) => {
                eprintln!("Error: {e}");
                1
            }
        },

        Commands::Mcp { transport } => {
            let catalog = Catalog::discover(&cli.packs);
            let h = Arc::new(Mutex::new(Harness::new(
                Workspace::new(&ws_root),
                catalog,
                policy,
            )));
            let rt = match tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
            {
                Ok(r) => r,
                Err(e) => {
                    eprintln!("Error: tokio runtime init failed: {e}");
                    return 1;
                }
            };
            let res = match transport {
                McpTransport::Stdio => rt.block_on(mcp::run_stdio(h)),
                McpTransport::Http {
                    port,
                    token,
                    token_file,
                } => {
                    let env_tok = std::env::var("FIGSMITH_MCP_TOKEN")
                        .ok()
                        .map(|s| s.trim().to_owned())
                        .filter(|s| !s.is_empty());
                    let file_tok = if token.is_none() && env_tok.is_none() {
                        if let Some(tf) = token_file.as_deref().filter(|p| p.exists()) {
                            match Workspace::read_regular_no_follow_bounded(tf, 4096, "/tokenFile") {
                                Ok(bytes) => {
                                    let s = String::from_utf8_lossy(&bytes).trim().to_owned();
                                    (!s.is_empty()).then_some(s)
                                }
                                Err(f) => {
                                    eprintln!("Error reading token file ({}): {}", f.code.as_str(), tf.display());
                                    return 1;
                                }
                            }
                        } else {
                            None
                        }
                    } else {
                        None
                    };
                    let (tok, generated) = match token.or(env_tok).or(file_tok) {
                        Some(t) => (t, false),
                        None => match mcp::generate_bearer_token() {
                            Ok(t) => (t, true),
                            Err(_) => {
                                eprintln!("Error: failed to generate CSPRNG bearer token");
                                return 1;
                            }
                        },
                    };
                    if generated {
                        if let Some(tf) = &token_file {
                            if let Err(e) = crate::workspace::atomic_write_private(tf, tok.as_bytes()) {
                                eprintln!("Error writing token file {}: {e}", tf.display());
                                return 1;
                            }
                            eprintln!("FigSmith headless MCP bearer token written (0600): {}", tf.display());
                        } else {
                            eprintln!("FigSmith headless MCP bearer token (auto-generated): {tok}");
                        }
                    }
                    rt.block_on(mcp::run_http(h, port, tok))
                }
            };
            if let Err(e) = res {
                eprintln!("MCP server error: {e}");
                return 1;
            }
            0
        }

        Commands::InstallAgent {
            target,
            dry_run,
            home_dir,
            binary,
            json: as_json,
        } => {
            let targets = match AgentHost::parse_target(&target) {
                Ok(t) => t,
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            };
            let home = home_dir
                .or_else(crate::catalog::home_dir)
                .unwrap_or_else(|| PathBuf::from("."));
            let bin = binary
                .or_else(|| std::env::current_exe().ok())
                .unwrap_or_else(|| PathBuf::from("figsmith"));
            let opts = InstallOptions {
                targets,
                dry_run,
                home_dir: home,
                binary_path: bin,
            };
            match install_agent::run_install(&opts) {
                Ok(rep) => {
                    if as_json {
                        println!("{}", serde_json::to_string_pretty(&rep).unwrap());
                    } else {
                        println!(
                            "install-agent (dry_run={}): {} host(s) processed -> {}",
                            rep.dry_run,
                            rep.hosts.len(),
                            rep.home_dir
                        );
                        for h in &rep.hosts {
                            for c in &h.components {
                                println!("  [{}] {}: {} ({})", h.host.as_str(), c.kind, c.action, c.path);
                            }
                        }
                    }
                    0
                }
                Err(e) => {
                    eprintln!("Error: {e}");
                    1
                }
            }
        }

        Commands::Copilot { op } => match op {
            CopilotOp::Detect { json: as_json } => {
                let rep = copilot::detect_providers(policy, &[]);
                if as_json {
                    println!("{}", serde_json::to_string_pretty(&rep).unwrap());
                } else {
                    println!("Copilot providers (privacy={}):", rep.privacy_tier);
                    for p in &rep.providers {
                        println!(
                            "  {}: available={} allowed={} path={}",
                            p.binary_name,
                            p.available,
                            p.allowed_under_privacy,
                            p.binary_path.as_deref().unwrap_or("-")
                        );
                    }
                }
                0
            }
            CopilotOp::Run {
                provider,
                prompt,
                model,
                effort,
                dry_run,
                json: as_json,
            } => {
                let prov = match CopilotProvider::parse(&provider) {
                    Ok(p) => p,
                    Err(e) => {
                        eprintln!("Error: {e}");
                        return 2;
                    }
                };
                match copilot::run_prompt_with_effort(
                    prov,
                    &prompt,
                    model.as_deref(),
                    effort.as_deref(),
                    policy,
                    dry_run,
                    &[],
                ) {
                    Ok(rep) => {
                        if as_json {
                            println!("{}", serde_json::to_string_pretty(&rep).unwrap());
                        } else if rep.dry_run {
                            println!("DRY-RUN: {} {}", rep.binary_path, rep.args.join(" "));
                        } else {
                            print!("{}", rep.stdout);
                            if !rep.stderr.is_empty() {
                                eprint!("{}", rep.stderr);
                            }
                        }
                        rep.exit_code.unwrap_or(0)
                    }
                    Err(f) => {
                        if as_json {
                            println!("{}", serde_json::to_string_pretty(&f).unwrap());
                        } else {
                            eprintln!("Error: {} ({})", f.code.as_str(), f.pointer);
                        }
                        1
                    }
                }
            }
        },

        Commands::Motion { op } => match op {
            MotionOp::Validate {
                file,
                json: as_json,
            } => {
                let bytes = match fs::read(&file) {
                    Ok(b) => b,
                    Err(e) => {
                        let msg = format!("read {}: {e}", file.display());
                        if as_json {
                            println!(
                                "{}",
                                serde_json::to_string_pretty(&json!({
                                    "valid": false,
                                    "error": msg,
                                }))
                                .unwrap()
                            );
                        } else {
                            eprintln!("Error: {msg}");
                        }
                        return 1;
                    }
                };
                let doc = match io::load_any_lenient_motion(&bytes) {
                    Ok(d) => d,
                    Err(e) => {
                        let msg = format!(
                            "decode {}: {} ({})",
                            file.display(),
                            e.code.as_str(),
                            e.pointer
                        );
                        if as_json {
                            println!(
                                "{}",
                                serde_json::to_string_pretty(&json!({
                                    "valid": false,
                                    "error": msg,
                                }))
                                .unwrap()
                            );
                        } else {
                            eprintln!("Error: {msg}");
                        }
                        return 1;
                    }
                };
                let report = figsmith_core::motion::validate_motion(&doc);
                if as_json {
                    println!("{}", serde_json::to_string_pretty(&report).unwrap());
                } else {
                    println!(
                        "motion validate: valid={} frames={} duration={}s credits={} issues={}",
                        report.valid,
                        report.frame_count,
                        report.duration_s,
                        report.credit_count,
                        report.issues.len()
                    );
                    for issue in &report.issues {
                        println!(
                            "  [{:?}] {} ({}): {}",
                            issue.severity, issue.code, issue.pointer, issue.message
                        );
                    }
                }
                if report.valid {
                    0
                } else {
                    4
                }
            }
        },

        Commands::VerifyHandoff {
            dir,
            strict_clean_sha256,
            no_receipt,
            json: as_json,
        } => match biosuite_client::ingest_osi_handoff_v2_with_options(
            &dir,
            strict_clean_sha256,
            !no_receipt,
        ) {
            Ok((_env, _verified, summary)) => {
                if as_json {
                    println!("{}", serde_json::to_string_pretty(&summary).unwrap());
                } else {
                    println!(
                        "osi-handoff-v2 verified: handoff={} from={} contract={} cleanSha256={} ({:?}) calibration={:?}",
                        summary.handoff_id,
                        summary.from_app,
                        summary.payload_contract,
                        summary.clean_sha256,
                        summary.clean_digest_status,
                        summary.calibration_status
                    );
                }
                0
            }
            Err(f) => {
                if as_json {
                    println!(
                        "{}",
                        serde_json::to_string_pretty(&json!({
                            "ok": false,
                            "code": f.code.as_str(),
                            "pointer": f.pointer,
                        }))
                        .unwrap()
                    );
                } else {
                    eprintln!("Error: {} ({})", f.code.as_str(), f.pointer);
                }
                1
            }
        },

        Commands::PreflightReport {
            file,
            preset,
            format,
            dpi,
            require_handoff_v2,
            out,
            json: as_json,
        } => {
            let resolved_out = match (&out, &granted_ws) {
                (Some(out_path), Some(ws)) => {
                    match render_cmd::confine_path_to_workspace(out_path, ws, false, "out") {
                        Ok(p) => Some(p),
                        Err(e) => {
                            eprintln!("Error: {e}");
                            return 2;
                        }
                    }
                }
                (Some(out_path), None) => Some(out_path.clone()),
                (None, _) => None,
            };
            let (resolved_file, _raw_bytes, doc, portable, ws, _portable_guard) =
                match load_scene_confined(&file, granted_ws.as_ref()) {
                    Ok(v) => v,
                    Err((rc, e)) => {
                        eprintln!("Error: {e}");
                        return rc;
                    }
                };
            let effective_slug = preset
                .as_deref()
                .unwrap_or_else(|| doc.journal_preset.as_str());
            let Some(preset_spec) =
                figsmith_core::preflight::resolve_preflight_preset(effective_slug)
            else {
                eprintln!("Error: INVALID_INPUT (/preset)");
                return 2;
            };
            let fmt: TargetFormat = match format {
                Some(f) => f.into(),
                None if preset_spec.journal == "PLOS" => TargetFormat::Tiff,
                None => TargetFormat::Pdf,
            };
            let target = match build_target(fmt, dpi) {
                Ok(t) => t,
                Err(e) => {
                    eprintln!("Error: {e}");
                    return 2;
                }
            };
            let catalog = Catalog::discover(&cli.packs);
            let h = Harness::new(ws.clone(), catalog, policy);
            let encoded = h
                .measure_for_preset(&doc, target, &preset_spec)
                .ok()
                .map(|e| e.output());
            let redact_sensitive = policy.metrics_only || policy.airgapped;
            let report = match engine::run_preflight_report(
                &doc,
                0,
                preset.as_deref(),
                target,
                figsmith_core::preflight::PreflightOptions {
                    require_handoff_v2,
                    redact_sensitive,
                },
                &ws,
                encoded,
                portable,
            ) {
                Ok(r) => r,
                Err(f) => {
                    eprintln!("Error: {} ({})", f.code.as_str(), f.pointer);
                    return 2;
                }
            };
            let pretty = match serde_json::to_vec_pretty(&report) {
                Ok(b) => b,
                Err(e) => {
                    eprintln!("Error serializing preflight report: {e}");
                    return 1;
                }
            };
            if let Some(out_path) = &resolved_out {
                if let Err(e) = atomic_write(out_path, &pretty) {
                    eprintln!("Error writing {}: {e}", out_path.display());
                    return 1;
                }
            }
            match (as_json, resolved_out.as_ref()) {
                (false, Some(out_path)) => {
                    println!(
                        "osi.preflight/1 {}: preset={} passed={} status={:?} -> {}",
                        resolved_file.display(),
                        report.evaluated_preset.id,
                        report.passed,
                        report.status,
                        out_path.display()
                    );
                }
                _ => {
                    println!("{}", String::from_utf8_lossy(&pretty));
                }
            }
            if report.passed {
                0
            } else {
                4
            }
        }
    }
}
