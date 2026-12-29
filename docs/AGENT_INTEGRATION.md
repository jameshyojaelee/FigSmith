# FigSmith Agent & MCP Integration Guide (V1.0)

FigSmith follows the **Vetted-Vector MCP** paradigm: AI assistants never hallucinate raster pixels or inject raw `<svg>` markup. Instead, one authoritative pure-Rust MCP server (`figsmith`, wrapped by the `< 15 KB` `@figsmith/cli` npm launcher) exposes **38 closed-schema tools** (`35` core = `29` V1 static figure tools + `6` Motion Studio animation tools, plus `3` V4 scientific authoring tools: `add_data_plot`, `add_protein`, `add_vector_path`) and **7 bundled prompts** that compose and animate 100% editable vector figures strictly from verified open icons, parametric biology primitives, live data plots, 3D protein projections, and BioSuite panels — audited deterministically by Reviewer #2 behind a **3-Tier Air-Gapped Privacy Shield**.

---

## 1. Connecting Your AI Host (`install-agent` & Transports)

FigSmith ships one native pure-Rust CLI/MCP binary (`figsmith`) supporting both **stdio** and **Streamable HTTP** (`http://127.0.0.1:47861/mcp` on Desktop; `:47862` headless fallback when Desktop holds `:47861`).

### Zero-Logic `npx` Launcher (`@figsmith/cli`, Ruling R-07)
`@figsmith/cli` is a `< 15 KB` zero-logic npm wrapper (`packages/cli/bin/figsmith.js`) that delegates straight to the native Rust `figsmith` binary (resolving platform `optionalDependencies`, `FIGSMITH_BIN`, or `PATH` with identical binary SHA-256 and exact exit-code forwarding):

```bash
# Configure MCP hosts (Claude Code, Claude Desktop, Codex, Antigravity, Cursor, Ollama)
npx @figsmith/cli install-agent --host all --dry-run
npx @figsmith/cli install-agent --host all

# Or invoke the native Rust binary directly (macOS Homebrew / Linux HPC / local build)
figsmith mcp stdio
figsmith mcp http --port 47862
```

### Transport & Authentication Security (`SCENE_SCHEMA_V1.md §6`)
- **HTTP `/mcp` (`127.0.0.1:47861/mcp`):** Requires loopback peer IP, pre-auth `Host` validation (`127.0.0.1:<port>`, `localhost:<port>`, or `[::1]:<port>`), absent or allowlisted `Origin` (`403` before body reads on forged/null/`localhost.evil.com` headers), and constant-time `Authorization: Bearer <handoffToken>` (`401` on failure) read from owner-only `0600` `~/.figsmith/desktop-runtime.json`.
- **Human-in-the-Loop Branching:** Agent edits run on a private document branch serialized against the current `rev` (`REVISION_CONFLICT` on stale writes). In Desktop Studio, proposed changes render with dashed bounds and a change list; **Accept** commits one atomic undo transaction if the underlying revision matches, and **Reject** discards the branch. `save_document` and `export_figure` require independent local write grants.

---

## 2. The 38 Grounded MCP Tools (`SCENE_SCHEMA_V1.md §7` + V4 Authoring)

Every tool input is a closed JSON Schema 2020-12 object (`additionalProperties: false`). No unvalidated SVG, arbitrary JSON patch, remote URL, shell execution, or policy-downgrade parameter exists. Tools `1–28` and `35` compose, audit, preflight, and export static figures; tools `29–34` direct declarative **Motion Studio** animations without mutating base artwork; tools `36–38` author V4 data plots, 3D protein projections, and cubic Bézier vector paths.

Flags: `R` = `readOnlyHint`, `D` = `destructiveHint`, `I` = `idempotentHint`, `O` = `openWorldHint` (`1` = true, `0` = false).

| # | Tool Name | Flags (`RDIO`) | Purpose & Key Guardrails |
| :-: | :--- | :-: | :--- |
| 1 | `search_icons` | `1010` | Search installed verified catalog by ID, title, hidden brand aliases, or CL/GO/MeSH CURIEs; `effectiveZeroOnly = request.zeroOnly \|\| session.zeroOnly` |
| 2 | `list_journal_presets` | `1010` | Return all 18 immutable `JournalSpec` presets (including `card-16x10` and `card-4x5`) in byte order |
| 3 | `create_journal_plate` | `0000` | Create a new multi-panel plate (`rows × cols`, `1..16`, `panel-1` onward, default `editorial` theme) |
| 4 | `open_document` | `0010` | Open `.figsmith` or `.figsmithz` under an explicit local read grant |
| 5 | `get_scene_summary` | `1010` | Preorder traversal of nodes, world AABBs (`mm`), artboard, privacy tier & link states |
| 6 | `save_document` | `0000` | Atomic write to `.figsmith` or portable `.figsmithz` (extension must match `portable` flag) |
| 7 | `place_icon` | `0000` | Place a verified catalog icon with exact aspect ratio, `studio`/`original` style, and inherited `Credit` ledger |
| 8 | `draw_membrane` | `0000` | Create a curvature-adaptive lipid bilayer along a cubic Bézier spine (`1..256` segments) |
| 9 | `dock_receptor` | `0000` | Dock an existing sibling icon carrying a `membrane_mid` port at `t ∈ [0,1]` with `0.1–20 mm` gap |
| 10 | `draw_dna` | `0000` | Create a 130° major/minor-groove, `10.5` bp/turn B-DNA helix along an open cubic spine |
| 11 | `create_microplate` | `0000` | Create a `6/12/24/48/96/384`-well plate (inline `wells` or bound `SigCurve` plate snapshot) |
| 12 | `draw_labware` | `0000` | Place generic unbranded `tube`/`flask`/`beaker`/`syringe`/`dish` (`fraction ∈ [0,1]`) |
| 13 | `draw_shape` | `0000` | Place closed primitive `rect`, `ellipse`, or `line` with resolved `Paint` tokens |
| 14 | `add_text_label` | `0000` | Add literal styled runs (`bold`, `italic`, `normal`/`sub`/`super`) shaped with `Arimo` + `STIX Two Math` |
| 15 | `connect_nodes` | `0000` | Connect two distinct existing ports with SBGN `activation`/`inhibition`/`catalysis`/`transport`/`binding`/`bidirectional` |
| 16 | `add_scale_bar` | `0000` | Attach a calibrated scale bar (`nm`/`µm`/`mm`) to a verified PNG `LinkedPanelNode` |
| 17 | `link_biosuite_panel` | `0000` | Link a granted `pStash`/`FlowCyto`/`SigCurve`/`Pixelogy`/`local` panel with verified SHA-256 evidence |
| 18 | `refresh_linked_panels` | `0000` | Run the 3-tier refresh cascade for specified (or all) bound panels and plates |
| 19 | `update_node` | `0010` | Update one unlocked property (`originMm`, `rotationDeg`, `scale`, `opacity`, `runs`, `fontPt`, `visible`) |
| 20 | `delete_nodes` | `0100` | Remove nodes (requires `cascade: true` when dependent connectors/bars exist; never deletes source files) |
| 21 | `align_distribute` | `0010` | Align (`>= 2`) or distribute (`>= 3`) unlocked sibling nodes along union AABBs without negative gaps |
| 22 | `apply_theme` | `0010` | Apply one of the 7 registry palettes while preserving per-icon overrides, protected colors & linked art |
| 23 | `run_reviewer_audit` | `1010` | Execute all 15 `FIG-001`–`FIG-015` checks for an exact export target |
| 24 | `apply_audit_fixes` | `0000` | Apply safe native fixes (`font_floor`, `stroke_floor`, `resequence`, `isotropic`) by exact `fixId` and re-audit |
| 25 | `render_preview_png` | `1010` | Render `512–1024 px` PNG preview (`none`/`bounds`/`audit_highlights`/`grid`) — **gated by Privacy Shield** |
| 26 | `simulate_cvd_preview` | `1010` | Render `512–1024 px` Viénot/Brettel CVD or grayscale preview — **gated by Privacy Shield** |
| 27 | `export_figure` | `0000` | Enforce final Reviewer #2 preflight and write SVG/PDF/PNG/TIFF + `<file>.ATTRIBUTION.md` locally (never returns raw file bytes over MCP) |
| 28 | `generate_attribution_credit` | `1010` | Return sorted credit IDs, deduplicated credit text, and `strictBanner` (`CC-BY-3.0`) flag |
| 29 | `list_motion_presets` | `1010` | List the 5 immutable FigSmith Motion Studio output presets (dimensions, fps, safe margins) |
| 30 | `configure_motion` | `0010` | Create or update document motion preset, duration, loop mode, backdrop, and optional citation |
| 31 | `add_motion_beat` | `0010` | Upsert one narrative beat (timing, title, caption, optional camera and spotlight) into the motion timeline |
| 32 | `animate_nodes` | `0010` | Atomically set complete declarative motion tracks for one or more existing scene nodes |
| 33 | `clear_motion` | `0110` | Remove the entire motion timeline or selected node tracks |
| 34 | `validate_motion` | `1010` | Validate motion structure, timing, loop continuity, and export readiness (including CC-BY credit count) |
| 35 | `preflight_report` | `0010` | Evaluate and optionally export a structured `osi.preflight/1` journal column preflight report (`Nature`, `Science`, `Cell`, `PLOS`) |
| 36 | `add_data_plot` | `0000` | Add a V4 live data-bound quantitative plot (`scatter`, `volcano`, `dot_plot`, `violin_box`, `kaplan_meier`, `dose_response`, `bar_points`) |
| 37 | `add_protein` | `0000` | Add a V4 parametric 3D protein structure node from PDB or mmCIF atomic coordinates |
| 38 | `add_vector_path` | `0000` | Add a V4 cubic Bézier vector path with optional dash, markers, variable width profile, or calligraphic nib |

### Recommended Self-Correcting Agent Loop
1. `search_icons` + `create_journal_plate` (or `open_document`).
2. Compose nodes (`place_icon`, `draw_membrane`, `dock_receptor`, `draw_dna`, `connect_nodes`, `add_text_label`, `link_biosuite_panel`, `align_distribute`).
3. Call `run_reviewer_audit` and apply safe deterministic fixes via `apply_audit_fixes` (`font_floor`, `stroke_floor`, `resequence`, `isotropic`).
4. In `open_local_default` mode (or on pure public schematics), visually inspect via `render_preview_png` (`overlay: "audit_highlights"`) and `simulate_cvd_preview`. Under `metrics_only_redaction`, rely on numeric `Report` coordinates and `get_scene_summary` AABBs instead.
5. Call `generate_attribution_credit` and `export_figure` once `status` is `"pass"` (or `"review"` with explicit `allowWarnings: true`).

---

## 3. 3-Tier Air-Gapped Privacy Shield (`Ruling R-18`)

The Privacy Shield is enforced **server-side** in Rust (`apps/desktop/src-tauri/src/privacy.rs` and `crates/figsmith-cli`) before decode, cache lookup, renderer invocation, and response serialization. Policy composition is strictly **monotonic**: a caller may tighten privacy for a call, never relax it.

Configure via the Studio toolbar **Privacy Shield** control or environment variable `FIGSMITH_PRIVACY_TIER` (alias `FIGSMITH_PRIVACY_MODE`). Unrecognized non-empty values **fail closed** to `metrics_only_redaction`.

| Tier | Env Value | Visual Previews (`render_preview_png`, `simulate_cvd_preview`) | Network / Cloud CLI Egress |
| :--- | :--- | :--- | :--- |
| **Tier 1: Open Local Default** | `open_local_default` *(default when unset)* | Permitted to the user's locally approved MCP host; zero telemetry or automatic uploads | Localhost + user-approved host |
| **Tier 2: Metrics-Only Redaction** | `metrics_only_redaction` | **Hard-blocked with `PRIVACY_PIXEL_REDACTED`** whenever the document contains ANY raster node, `LinkedPanelNode` (even hidden, clipped, nested, off-page, or vector), unknown media, or sensitive user text/bound values. Zero pixel reads, zero thumbnails, zero wireframe overrides. | Numeric diagnostics (`Report`, AABBs, session-safe IDs) only; suppresses user strings, paths, hashes & raw bytes |
| **Tier 3: Air-Gapped Local Only** | `airgapped_local_only` | Permitted **only** for explicitly approved, verified isolated local inference (e.g., loopback Ollama / LM Studio) when metrics-only redaction is not also active; otherwise blocked | **Hard-blocks all non-loopback sockets, proxies, redirects, updates, downloads & cloud CLIs with `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`** |

### Owner-Only Metadata Audit Log
Security and redaction decisions append metadata-only JSON lines (`timestampUtc`, `tier`, `action`, `outcome` — zero pixel bytes, zero user strings, zero absolute file paths) to owner-only `0600` `~/.figsmith/privacy-audit.jsonl` inside `0700` `~/.figsmith/` (refusing symlinked directories or files).
