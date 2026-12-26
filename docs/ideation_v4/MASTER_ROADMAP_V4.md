# FigSmith V4 Master Product & Architecture Roadmap (`v0.4.0` → `v1.0.0`)

> **Status:** Definitive Executive Synthesis (Deduplicated & Reconciled across Tracks 01–04)  
> **Source Dossiers:** [01 · Vector Engine & Bio-Primitives](./01_vector_engine_bioprimitives.md) · [02 · Publication Aesthetics & Reviewer #2](./02_publication_aesthetics_reviewer2.md) · [03 · Spatial Copilot & Motion Studio 2.0](./03_copilot_motion_viral_sci.md) · [04 · Ecosystem Moat & Adoption](./04_ecosystem_moat_adoption.md)  
> **Verified Baseline:** FigSmith `v0.3.2` ([Cargo.toml](../../Cargo.toml), Rust `1.92`, MIT core, 8 workspace crates, `57,020` icons / `55,902` Zero-Attribution, `52` templates, `35` closed-schema MCP tools, `FIG-001`–`FIG-015`, Zenodo Concept DOI [`10.5281/zenodo.25662923`](https://doi.org/10.5281/zenodo.25662923))  
> **Non-Negotiable Guardrails:** Pure-Rust MIT core (`R-01`/`R-02`, zero GPL/C-zstd/`memmap2`), `<35 MiB` CLI / `<80 MiB` Desktop cap (`R-05`), `:47861` loopback auth (`R-06`), `96/128 MiB` GPU/tile UMA cap (`R-12`), Vetted-Vector MCP / zero generative raster slop (`R-14`), `roxmltree` SVG Firewall (`R-16`), Fail-Closed CC0 & Clean-Room Replacement (`R-17`), and Monotonic 3-Tier Air-Gapped Privacy Shield (`R-18`).

---

## 1. Strategic Thesis: Why FigSmith Wins Both Adobe Illustrator AND BioRender

Scientific figure authoring is split between two structurally misaligned incumbents that each fail half the scientific workflow—and **cannot copy FigSmith without cannibalizing their own business models**:

| Strategic Dimension | BioRender (`$35–$99/seat/mo` SaaS) | Adobe Illustrator (`$23–$35/mo` Generalist) | **FigSmith V4 (Computational-Biology-Native Engine)** |
| :--- | :--- | :--- | :--- |
| **Biological Geometry** | Static clip-art stamps; no sequence, 3D structure, curvature, or topology | General Bezier editor blind to bilayers, B-DNA chirality, or SBGN rules | **Pure-Rust parametric bio-primitives** (3D PDB/AlphaFold, multibranch RNA, chromatin loops, budding cells, microfluidics, vasculature) |
| **Live Scientific Data** | Flat screenshots; zero link to R/Python/omics/assays | Frozen PDFs; resizing shrinks fonts below `5 pt`; crashes on `>50k` scatter points | **Reactive `DataBoundPlotNode`** (`.h5ad`, `.fcs`, CSV, BioSuite OSI v2.1) with **fixed-pt physical-mm reflow** & **1M+ WebGPU points** |
| **Publication & Referee Rigor** | No typography, CVD, bio-plausibility, or statistical compliance checks | Blind to journal specs, nomenclature, chirality, and statistical validity | **Deterministic Reviewer #2 2.0** (`FIG`, `BIO`, `STAT`, `CAP`, `PKG`) + **`BioTypesetLexer`** + **80/15/5 editorial art direction** |
| **Licensing, Privacy & Git** | Paid publication licenses; CC-BY conflicts; cloud-only (blocks pharma/clinical); binary lock-in | Proprietary `.ai` binary; zero provenance; zero headless CI compilation | **75k+ CC0 Zero-Attribution**, plain-text Git JSON, **`figsmith render`** CI, **cryptographic `.figsmithz` + Zenodo DOI**, **`R-18` air-gapped local AI (`$0` API fee)** |

### The 4 Converging Moats (Independently Discovered Across All 4 Tracks)

1. **Moat 1 — Pure-Rust Mathematical Bio-Primitives & Biophysical Motion:** Because FigSmith evaluates biology analytically over `kurbo 0.13` + `rstar 0.14` in Rust/WASM, a protein structure rotates live in 3D with residue-pinned vector callouts, a lipid bilayer buds into a clathrin vesicle via $G^2$ catenoid surgery without crushing lipid heads, and B-DNA unwinds into a transcription bubble at 60 FPS—all while exporting crisp millimeter-exact PDF/SVG. Neither static clip-art libraries nor generalist Bezier editors can replicate domain-coupled mathematical geometry.
2. **Moat 2 — Live Data Binding & Figures-as-Code Compilation:** Separating **upstream data provenance** (`osi-handoff-v2` / `osi.dataset.*` across `Voltomics`, `FlowCyto`, `SigCurve`, `ChromSmith`, `Pixelogy`, `pStash`, `BondSmith`) from **physical-millimeter typography rendering** (`DataBoundPlotNode` + `doc.scales` + `figsmith render` in Quarto/Typst/VS Code/Jupyter/RStudio/Overleaf) kills the universal R/Python→Illustrator formatting loop and makes scientific figures reproducible build artifacts.
3. **Moat 3 — Deterministic Reviewer #2 2.0 + Publication Art-Direction Intelligence:** Upgrading FigSmith from print preflight (`FIG-001`–`FIG-015`) into an automated senior scientific referee (`BIO-*`, `STAT-*`, `CAP-*`, `PKG-*`), backed by `BioTypesetLexer`, `DataCoordinateLock` (`<=1e-6` drift), filter-free medical-illustrator shaders, and an opt-in cross-model Vision Critic inside a reversible Ghost Diff branch, turns journal desk-reject anxiety into a 1-click deterministic guarantee.
4. **Moat 4 — CC0/Zero-Attribution Local-First Provenance & Open-Science Flywheel:** Zero accounts, zero telemetry, `$0` BYO-AI (Claude/Codex/Gemini CLIs + local Ollama/Apple Silicon MLX tool calling), fail-closed `75,000+` CC0 icons, Git-versioned `.figsmith-kit` lab bundles, MDM air-gapped pharma deployment, and Zenodo `.figsmithz` DOIs create a **4-gear compounding network effect** where incumbents are economically trapped out:

```mermaid
flowchart LR
    G1["1. Zero-Friction Escape Hatch\nUpgrade My Draft (PDF) + Clean-Room Migrate\n+ <1.5 s Streaming Web Studio (96 Templates)"] --> G2["2. Daily Authoring & Build Lock-In\nParametric Bio-Engine + Spatial Copilot Ghost Diff\n+ figsmith render (Quarto / Typst / VS Code / R / Py)"]
    G2 --> G3["3. Viral Output & Scholarly Provenance\nNative Animated PPTX/Keynote + Motion 2.0 Video\n+ Cryptographic .figsmithz + Zenodo DOI + <figsmith-figure>"]
    G3 --> G4["4. Compounding Community & Institutional Pull\n75k+ CC0 Git Registry (6-Gate CI, ORCID)\n+ .figsmith-kit Consortia + Air-Gapped Pharma MDM"]
    G4 --> G1
```

### Explicit Anti-Goals (Protecting the Moat)
- **No Hosted SaaS Accounts, Cloud Databases, or Paid Licensing Tiers:** Collaboration runs over Git, `.figsmithz`, `.figsmith-kit`, and Zenodo DOIs—preserving zero-login instant onboarding and rapid pharma InfoSec approval.
- **No Generative Raster AI ("Text-to-JPEG Scientific Slop"):** Strictly preserve Vetted-Vector MCP (`R-14`); every visual element is deterministic Rust geometry, vetted CC0 vector art, or SHA-256-evidenced experimental data.
- **No License Dilution (`R-17`):** Zero `CC-BY-NC`, `CC-BY-SA`, `GPL`, or scraped proprietary artwork; replace the final `1,114` `CC-BY-3.0` Servier icons in the hero pack with clean-room `CC0-1.0` equivalents.

---

## 2. Architectural Tensions Resolved

Synthesizing all four independent dossiers exposed **six concrete architectural overlaps and conflicts**. Every tension is resolved below into **one canonical design decision** before implementation begins.

### Tension 1: Dual-Engine Drift vs. Unified Rust `FSDL` + WebGPU Hybrid Rasterization & Anti-Slop Shaders
- **Conflict Identified:** `v0.3.2` duplicates bio-primitives and geometry across TS (`apps/web/src/bio/primitives.ts`, `displayList.ts`, `compoundOps.ts`) and Rust (`figsmith-bio`, `figsmith-wasm/src/lower.rs`). Report 01 proposes WebGPU instanced rendering + Coons/Freeform mesh gradients + `FillStipple` + 600-DPI hybrid scatter export (`>10,000` pts); Report 02 bans all SVG `<filter>`/`<feGaussianBlur>` tags and proposes pure-vector Rim-Bevel, 3-step `AmbientContact` shadows, and `PatternKind::EditorialStipple` + `>8,000`-pt hybrid rasterization; Report 03 adds 2-pass optical Depth-of-Field blur (`blurPx`) in Motion Studio.
- **Canonical Resolution:**
  1. **Single Authoritative Rust Lowering (`FSDL` v1):** `crates/figsmith-bio`, `crates/figsmith-core` (`appearance.rs`), `crates/figsmith-geom`, and `crates/figsmith-plot` become the **sole geometry & shading source of truth**, emitting a style-aware (`Studio3D` | `EditorialFlat`) rich IR compiled both to a zero-copy binary SoA **`FSDL` v1** buffer (`crates/figsmith-wasm/src/frame_bin.rs`) for interactive WebGPU/WebGL2/Canvas2D rendering AND to `usvg 0.51 → krilla 0.8.2` / 72-dpi Illustrator SVG / EPS for export. Deprecate and delete duplicate TS `bio/primitives.ts` and polygonizing TS `compoundOps.ts`.
  2. **Hard Static-Print vs. Motion Shader Boundary:** All static print shaders (`RimBevel`, 3-step `AmbientContact` activating `schema.rs`'s dormant `shadow: bool`, `CutawayOrganelle`, and unified `FillStipple` / `EditorialStipple` Bridson blue-noise dots) emit **100% filter-free pure vector paths/clips/≤3-stop OKLab gradients** (and native PDF Type 6/7 Coons/Tensor shadings for `FillMesh`, with clipped 600-DPI PNG fallback for SVG 1.1). Optical DoF blur (`blurPx`) is **strictly confined to Motion Studio's live/video/HTML5 compositing pass** and is rejected in static print lowering.
  3. **Single Hybrid High-Density Export Engine (`crates/figsmith-export/src/hybrid_scatter.rs`):** Standardize the threshold at **`N > 10,000` points** across both `DataBoundPlotNode` and PDF "Upgrade My Draft", emitting clipped 600-DPI lossless PNG point clouds beneath live vector axes, ticks, contours, and labels (`osi.panel.svg-raster/1`), with an optional blue-noise topology-preserving `<=15,000`-marker pure-vector mode.

### Tension 2: Unifying PDF Deconstruction (`figsmith migrate`), "Upgrade My Draft" (`DataCoordinateLock`) & Clean-Room Bio-Tracer (`figsmith-trace`)
- **Conflict Identified:** Report 01 proposes `crates/figsmith-trace` to Bézier-trace legacy BioRender PNGs directly into vector paths, whereas Report 04 enforces **`R-17` Clean-Room Replacement** (strictly prohibiting tracing or extracting proprietary third-party icons, requiring visual+ontology swap to verified CC0 catalog icons instead). Meanwhile, Report 02 proposes a 6-stage "Upgrade My Draft" pipeline (`PlotMotifParser` + `DataCoordinateLock` + Inner-Spine Guillotine Reflow) for messy R/Python/Prism PDFs.
- **Canonical Resolution — One Unified 3-Mode Ingestion Router (`crates/figsmith-ingest` + `figsmith-pdf` + `figsmith-trace`):**
  - Every dropped or CLI-passed legacy artifact routes through a single **Source-Intent & Legal Classifier**:
    - **Mode A — Computational Plot Polish (`figsmith polish` / "Upgrade My Draft"):** Default for vector PDF/SVG/EPS plots from R (`ggplot2`/`patchwork`/`Seurat`), Python (`matplotlib`/`scanpy`), or Prism. Executes `PlotMotifParser` → SHA-256 **`DataCoordinateLock`** (`max |(x',y')_norm - (x,y)_norm| <= 1e-6`) → chart-junk stripping & `>10k` point hybridization → **Inner-Spine Guillotine Plate Reflow** → OKLab editorial palette + `BioTypesetLexer` + simulated-annealing label de-collision → Before/After curtain with cryptographic lock badge.
    - **Mode B — Clean-Room Schematic Migration (`figsmith migrate --clean-room`, Default for Legacy/BioRender PNG/PDF/SVG):** Strictly enforces **`R-17`**. Segments panels, extracts editable `Arimo` text via CMap/local OCR, recovers SBGN `ConnectorNode`s and `ParametricMembrane`/`ParametricDna` splines, and **replaces** biological icon islands via dual visual+ontology retrieval against the **75k+ CC0 library** over a non-exportable 25% Ghost Underlay with top-5 swap pills. Zero proprietary third-party pixels or traced contours enter the saved document.
    - **Mode C — User-Owned Vectorizer (`crates/figsmith-trace`, Explicit Opt-In):** Explicitly scoped to **researcher-owned hand sketches, whiteboard diagrams, histology outlines, and original lab artwork** (gated behind a clear user-ownership attestation). Runs bilateral/Kuwahara smoothing + Oklab K-Means++ palette snapping + crack-free planar region-adjacency Bézier tracing (`0.000 mm` inter-region gaps) + semantic membrane/axis/text lifting.

### Tension 3: Single `BioTypesetLexer` + Unified Reviewer #2 2.0 (`FIG` / `BIO` / `STAT` / `CAP` / `PKG` + Vision Critic)
- **Conflict Identified:** Report 01 proposed appending statistical checks as `FIG-016`–`FIG-019`, overlapping directly with Report 02's structured `STAT-001`–`STAT-006` namespace; Report 02's `BioTypesetLexer` overlapped with Report 04's `.figsmith-kit/nomenclature.toml`; and Report 03 added an AI Vision Critic loop alongside deterministic Rust auditing.
- **Canonical Resolution — Two-Layer Referee + Unified Rule Taxonomy:**
  - **Freeze `FIG-001`–`FIG-015` as V1 Core:** Zero breaking changes to existing CLI exit codes, JSON schemas, or CI pipelines. Fold Report 01's data-digest staleness (`FIG-019`) directly into **`FIG-011` v2** (extending existing source-staleness to `.h5ad`/FCS/CSV/PDB SHA-256 digests).
  - **Adopt Report 02's Canonical Domain Namespaces (Retiring Duplicate `FIG-016`–`FIG-018` IDs):**
    - `BIO-001`–`BIO-006`: Membrane sidedness/topology, `5'→3'` antiparallelism, right-handed B-DNA chirality (`det(M) < 0` guard), SBGN arrow semantics, zoom-inset scale-bar parity (`<=2%`), chemical valence/CPK integrity.
    - `STAT-001`–`STAT-006`: Sample size & pseudoreplication (`donor_col` vs `cells`), error-bar definition, truncated bar baselines & dynamite plots, exact *P*-values/MTC/control-gray `#9E9E9E`, universal 4-mode CVD (activating existing Tritanopia + Grayscale in `color.rs`) + coated CMYK gamut + rainbow-LUT/merged-fluorescence checks, dual-Y & log-tick integrity.
    - `CAP-001`–`CAP-004`: Pure-Rust `caption.rs` parser checking bijective panel letter/case/order parity, undefined/orphan abbreviations, prose-vs-OKLab visual encoding truth, and scale-bar caption matching.
    - `PKG-*`: 7 flagship venue pre-flight bundles (Nature, Science, Cell, **NEJM**, **The Lancet**, PNAS, NIH R01) emitting Source Data `.xlsx`, CVD/CMYK proofs, and `Cert.json`.
  - **Single `BioTypesetLexer` (`crates/figsmith-core/src/typeset.rs`):** Ships built-in HGNC/MGI/bacterial/IUPAC/SI/typographic-minus rules AND ingests optional overrides from `.figsmith-kit/nomenclature.toml`, paired with HarfRust optical ink-box alignment and weight-compensated sub/superscripts.
  - **Deterministic-First + Opt-In Cross-Model Vision Critic:** Layer 1 (deterministic Rust/WASM `FIG`+`BIO`+`STAT`+`CAP`, `0 ms` network, `$0`) always executes first and applies safe native fixes. Layer 2 (Report 03's fresh-context Builder↔Critic 2-round loop inside the shadow `ProposalBranch`) is opt-in ("Publication Polish"), strictly honors `R-18` (auto-degrading to Geometry-Only Critic under `metrics_only_redaction` and loopback-only multimodal under `airgapped_local_only`), and auto-reverts on regression.

### Tension 4: Unifying Motion Studio 2.0 `figsmith-bio` Physics + Decomposed Native OOXML `.pptx`/`.key` + `<figsmith-figure>` HTML5
- **Conflict Identified:** Report 03 (`pptx_animated.rs`) and Report 04 (`--pptx-mode shapes`) independently proposed decomposing `.pptx` exports into native OOXML objects; Report 01 (`ParametricCellNode.budding_events`, `ParametricChromatinNode.extrusion_progress`) and Report 03 (`vesicle_bud`, `dna_transcribe_bubble`, `membrane_undulate`) proposed parallel biophysical deformation models; and Report 03 (`<figsmith-figure>` HTML5) overlapped with Report 04's Quarto HTML & Zenodo `#doi=...` interactive web reader.
- **Canonical Resolution:**
  1. **One Unified Decomposed OOXML Engine (`crates/figsmith-export/src/pptx.rs` v2):** Always lowers panels to `<p:grpSp>`, text to native editable `<p:sp><p:txBody>` (preserving sub/superscripts), SBGN connectors to elastic `<p:cxnSp>` (`<a:stCxn>`/`<a:endCxn>`), icons to per-object `<a16:svgBlip>` + 300-DPI PNG fallbacks, and embeds `customXml/figsmith-scene.xml` for round-trip import (`figsmith import deck.pptx`). When `Motion` is present, layers `<p:timing>` click builds, `<p:animMotion>` arcs, speaker notes, and optional multi-slide `<p159:morph/>` Keynote Magic Move transitions onto those **exact same object IDs**—paired with a `.key` ZIP/IWA importer and macOS Keynote automation.
  2. **Single Shared Biophysical Deformation Library (`crates/figsmith-bio`):** Catenoid vesicle budding (`membrane::bud_spine`), transcription bubble unwinding (`nucleic::transcribe_bubble`), elastica loop extrusion (`chromatin::extrude`), and spline frame walking (`spine::frame_at`) live **once** in `figsmith-bio`. Static print sets declarative pose parameters (`progress`, `camera_quat`); Motion Studio 2.0 drives those exact parameters over time `t` in WASM at 60 FPS with zero mutation to the static print scene.
  3. **Single Zero-CDN `<figsmith-figure>` Interactive Runtime (`<150 KB` gzipped):** Shared identically across standalone preprint/blog HTML5 embeds, Quarto HTML outputs, Incubation Time Tap-to-Verify cards (`SOC-006` compliant), and Zenodo `#doi=...` Web Studio reader/fork pages.

### Tension 5: Uniting Incubation Time `PaperEvidenceGraph`, BioSuite `osi.dataset.*`, `FigureVersionGraph` & Zenodo `.figsmithz` Provenance
- **Conflict Identified:** Reports 01, 03, and 04 each attach different sidecar/provenance structures (`doc.provenance` / `doc.scales`, `evidenceRefs`, `history/graph.json`, `media/audio/`, `review_ink`, `provenance/attestation.v1.json`) that could bloat plain-text Git `.figsmith` JSON if dumped indiscriminately into the core scene file.
- **Canonical Resolution — Lean `scene.figsmith` (`v1.1.0`) + Unified `.figsmithz` v2 Container:**
  - **`scene.figsmith` (`figsmith-v1.1.0`, strictly additive optional fields with `deny_unknown_fields`):** Contains ONLY lightweight canonical print geometry, `doc.scales`, declarative `Motion` v2, optional `ManuscriptCaption`, `visual_role`/`depth_plane`/`editorial_shader`, and SHA-256 `sourceId` references—staying tiny (`<100 KB`), deterministic, and `<=3`-line Git-diffable.
  - **`.figsmithz` v2 Reproducible Archive (Zero-Blot Clean Compartments):**
    - `scene.figsmith` — authoritative print + motion AST.
    - `provenance/attestation.v1.json` — SHA-256 Merkle tree binding `scene.figsmith`, upstream BioSuite `osi-handoff-v2`/`osi.dataset.*` raw hashes (never bundling private raw patient data), `osi.preflight/1` Reviewer #2 2.0 receipt, and ORCID Ed25519/Sigstore attestation for `figsmith publish --zenodo`.
    - `provenance/evidence_graph.json` — canonical `PaperEvidenceGraph` verbatim Unicode spans (shared directly with Incubation Time; stripped on print PDF export, preserved in `<figsmith-figure>` HTML5 embeds & Zenodo Source Data).
    - `history/graph.json` — content-addressed `FigureVersionGraph` branch DAG & Copilot thread snapshots.
    - `media/{audio,structures,tables}/` — content-addressed local narration tracks (`-14 LUFS`), PDB/mmCIF files, and compact summary tables.
    - `annotations/review.json` — canvas-anchored comments, `@copilot` pins, and iPadOS `review_ink` redlines (never rendered to journal exports).

### Tension 6: Installer Weight (`R-05`), `<1.8 MB` Web Boot & Local-AI Tool Reliability
- **Conflict Identified:** Expanding to `75,000+` icons (`42.5 MB` today), adding local OCR/CLIP raster migration (`~35 MB` ONNX), offline neural TTS/Whisper alignment, and 35 complex MCP tools threatens `R-05` (`<35 MiB` CLI / `<80 MiB` Desktop), Web Studio TTI, and 7B–32B local LLM tool accuracy.
- **Canonical Resolution:**
  - **Core Binary Stays Lean (`<35 MiB` CLI / `<80 MiB` Desktop / `<1.8 MB` Web Cold Boot):** Split `.fspack` into `256`-icon `ruzstd 0.9.1` shards streamed on-demand into OPFS behind an `<850 KB` binary search index. Keep optional local ML packs (Kokoro/Piper TTS, Whisper aligner, `tiny-ocr`/`bioclip-int8`) strictly opt-in user downloads outside the installer (`~/.figsmith/models/` or OPFS).
  - **Local AI Micro-Toolsets (`apps/desktop/src-tauri/src/local_agent.rs`):** Never send 35 nested `oneOf` tools (`~11k` tokens) to Ollama or Apple Silicon MLX (`mlx_lm.server` / LM Studio / `llama-server` on `127.0.0.1`). Route every prompt deterministically to a **6–8 tool Micro-Profile (`~1.8k` tokens)**, strip & auto-inject `documentId`/`rev` in Rust (eliminating `REVISION_CONFLICT`), flatten nested `oneOf` shims, and unlock Ollama/MLX across both Build and Animate modes.

---

## 3. Top 12 Ranked Breakthroughs

Ranked by combined **Scientific/User Impact × Unassailable Competitive Moat × Strategic Sequencing**. Every initiative is deduplicated across all four reports and anchored to concrete workspace crates and a single primary GA release milestone.

| Rank | Initiative | Core Crates / Modules | Impact (1–10) | Moat (1–10) | Effort (S/M/L) | Target Release | Decisive Wedge (Competitor Workflow Killed) |
| :-: | :--- | :--- | :-: | :-: | :-: | :-: | :--- |
| **1** | **"Upgrade My Draft" PDF Deconstructor (`DataCoordinateLock`) + Clean-Room `figsmith migrate` & `figsmith-trace`** | `crates/figsmith-{pdf,ingest,trace}`, `crates/figsmith-core/src/spatial.rs`, `apps/web/src/interop/pdfVectorImport.ts`, `plateGenerator.ts` | **10** | **9** | **L** | `v0.5.0` | Kills the **2-hour R/Python/Prism → Illustrator font/axis/chart-junk slog** AND **BioRender flat-PNG/PDF license lock-in** via `<=1e-6` coordinate-locked reflow & clean-room CC0 swap. |
| **2** | **Reactive BioSuite Live Data-Bound Subplots (`DataBoundPlotNode`, `doc.scales` & Physical-mm Reflow)** | `crates/figsmith-plot` *(new)*, `crates/figsmith-core/src/{schema,biosuite}.rs`, `Voltomics`/`FlowCyto`/`SigCurve`/`ChromSmith`/`pStash` OSI v2.1 | **10** | **10** | **L** | `v0.6.0` | Kills **scale-coupled matplotlib/ggplot2/Prism static exports** where resizing to `science-1col` shrinks labels `<5 pt` and breaks palette consistency across panels. |
| **3** | **Pure-Rust 3D-to-2D Molecular Projector (`ParametricProteinNode`) + Multibranch RNA & Chromatin Engines** | `crates/figsmith-bio/src/{protein/,nucleic_rna.rs,chromatin.rs}`, `crates/figsmith-core/src/schema.rs`, `ProteinTrackballOverlay.tsx` | **10** | **10** | **M** | `v0.4.0` | Kills **fuzzy PyMOL/ChimeraX PNG screenshots** and **generic BioRender protein/chromatin clip-art** with live 3D-rotatable vector ribbons, Goodsell silhouettes & pinned residue ports. |
| **4** | **Reviewer #2 2.0 Scientific Referee (`BIO-*`, `STAT-*`, `CAP-*`) + 7-Venue Pre-Flight Bundles** | `crates/figsmith-core/src/{auditor,caption,color}.rs`, `crates/figsmith-export/src/journals.rs`, `apps/web/src/audit/{reviewer,fixes}.ts` | **9** | **10** | **M** | `v0.5.0` | Kills **journal desk rejects & manual referee checklists** (blocking left-handed B-DNA, inverted docks, pseudoreplication, truncated bars, rainbow LUTs, and caption-color drift). |
| **5** | **Unified Rust `FSDL` Pipeline + WebGPU 1M-Point Instanced/Tile Renderer & Hybrid 600-DPI Export** | `crates/figsmith-wasm/src/frame_bin.rs`, `crates/figsmith-export/src/hybrid_scatter.rs`, `apps/web/src/render/WebGpuRenderer.ts` | **9** | **10** | **L** | `v0.5.0` | Kills **Illustrator/Canvas2D freezes on 100k–1M single-cell UMAP & spatial omics plots**, unlocks native PDF Type 6/7 Coons meshes, and eliminates screen-vs-print drift. |
| **6** | **Unified Decomposed Animated `.pptx`/`.key` Compiler & Motion Studio 2.0 (Audio, DoF & Bio-Physics)** | `crates/figsmith-export/src/pptx.rs`, `crates/figsmith-core/src/motion.rs`, `crates/figsmith-bio`, `motion_export.rs`, `hudPainter.ts` | **9** | **9** | **M** | `v0.5.0` *(bio-physics `v0.6.0`)* | Kills **PowerPoint/Keynote white cover-up rectangles**, flat uneditable slides, and **$5k agency video abstracts** via native Magic Move builds, `-14 LUFS` audio & biophysical cinema. |
| **7** | **Illustrator-Killer Vector Kernel (`figsmith-geom`): Live Curve Booleans, Variable-Width Strokes & `rstar` Routing** | `crates/figsmith-geom` *(new)*, `crates/figsmith-core/src/{schema,routing}.rs`, `crates/figsmith-wasm/src/rpc.rs` | **9** | **9** | **M** | `v0.4.0` | Kills the **last 3 daily reasons scientists open Adobe Illustrator**: destructive polygonized Pathfinder ops, robotic constant strokes, and hand-routing arrows around obstacles. |
| **8** | **Spatial Copilot Trust Stack: Ghost Visual Diff, Lasso-to-Prompt, Local MLX/Ollama Loop & Vision Critic** | `apps/desktop/src-tauri/src/{bridge,copilot,local_agent,critic_loop}.rs`, `crates/figsmith-core/src/diff.rs`, `SpatialPromptOverlay.tsx` | **9** | **9** | **M** | `v0.4.0` *(Critic `v0.6.0`)* | Kills **coordinate-prose prompting, destructive AI overwrites, and paid SaaS AI tiers** via PR-style per-hunk diffing and reliable air-gapped local MLX/Ollama tool calling (`$0`). |
| **9** | **Publication Art-Direction Engine: `BioTypesetLexer`, Optical Ink Alignment, 80/15/5 Salience & Vector Zooms** | `crates/figsmith-core/src/{typeset,appearance}.rs`, `crates/figsmith-wasm/src/shaping.rs`, `crates/figsmith-cli/src/render.rs`, `recolor.ts` | **9** | **8** | **S** | `v0.4.0` | Kills the **"software clip-art collage" uncanny valley** (equal-chroma soup, upright human genes, hyphen minus signs, crooked panel badges, and raster filter bloat). |
| **10** | **Figures-as-Code Compiler (`figsmith render`) + `<1.8 MB` Streaming Web Studio + Quarto/Typst/IDE/Notebook Suite** | `crates/figsmith-cli`, `crates/figsmith-wasm`, Quarto/Typst/VS Code/`jupyterlab-figsmith`/`figsmithr`/Overleaf extensions, `apps/web` OPFS | **9** | **9** | **M** | `v0.4.0` *(IDEs `v0.6.0`)* | Kills **non-reproducible `fig1_FINAL_v9.png` binary blobs** and BioRender's slow login-walled web onboarding (`<1.5 s` cold boot + signed native packages across all OSes). |
| **11** | **Paper-to-Figure (`PaperEvidenceGraph`) + Zero-CDN `<figsmith-figure>` HTML5 Embeds & Content-Addressed Branch DAG** | `crates/figsmith-core/src/history.rs`, `apps/web/src/interop/htmlEmbed.ts`, `branchStore.ts`, Incubation Time DEG contract | **9** | **9** | **M** | `v0.6.0` *(embeds `v1.0.0`)* | Kills **hallucinated AI graphical abstracts** and **dead static PDFs** by anchoring every pathway arrow to verbatim paper quotes with tap-to-verify interactive preprint embeds. |
| **12** | **75k+ CC0 Community Git Registry, `.figsmith-kit`, Cryptographic Zenodo `.figsmithz` & Air-Gapped Pharma/iPad Kit** | `figsmith-registry` 6-gate CI, `crates/figsmith-core/src/provenance.rs`, `OpenScienceInfra-iOS`, MDM/OCI/SBOM/SLSA release pipeline | **8** | **10** | **L** | `v1.0.0` | Kills **BioRender's $99/seat Team Brand Kits, publication licenses, and 9-month pharma SaaS audits** via 100% CC0 provenance, ORCID/Zenodo loops, iPad Bio-Ink & MDM air-gaps. |

---

## 4. Four-Milestone Execution Plan (`v0.4.0` → `v0.5.0` → `v0.6.0` → `v1.0.0`)

### Cross-Milestone Architectural Dependency Graph

```mermaid
flowchart TD
    M1A["v0.4.0 · Engine Consolidation\nRust figsmith-bio Rich IR + figsmith-geom\n(Live Booleans, Widths, rstar Routing)"] --> M2A["v0.5.0 · WebGPU FSDL Engine\nZero-Copy Binary SoA + 1M-Pt Instancing\n+ Hybrid 600-DPI + Coons PDF Type 6/7"]
    M1B["v0.4.0 · Editorial & Typeset\nBioTypesetLexer + Optical Ink Alignment\n+ 80/15/5 Salience + Vector Frustum Zooms"] --> M2B["v0.5.0 · Draft Upgrade & Reviewer #2 2.0\nPDF Polish (DataCoordinateLock) + Clean-Room Migrate\n+ BIO/STAT/CAP Rules + 7-Venue Bundles"]
    M1C["v0.4.0 · Spatial Copilot Trust\nProposalBranch Ghost Diff + Lasso Scope\n+ Local MLX/Ollama Micro-Toolset Loop"] --> M3C["v0.6.0 · Paper-to-Figure & Vision Critic\nPaperEvidenceGraph + 2-Round Critic Loop\n+ FigureVersionGraph Branch DAG"]
    M1D["v0.4.0 · Distribution & Compiler\n<1.8 MB Streaming Web + 96 Templates\n+ Signed Builds + figsmith render / Quarto / Typst"] --> M3D["v0.6.0 · IDE & Notebook Ecosystem\nVS Code + JupyterLab + figsmithr + Overleaf"]
    M1A --> M2C["v0.5.0 · Motion 2.0 & Native Slides\nDecomposed OOXML .pptx/.key + Morph\n+ Audio -14 LUFS + Kinetic Captions + DoF"]
    M2A & M2B --> M3A["v0.6.0 · Reactive BioSuite Plots\nfigsmith-plot (.h5ad/FCS/CSV/OSI v2.1)\n+ doc.scales + Fixed-pt Physical Reflow"]
    M1A & M2C --> M3B["v0.6.0 · Biophysical Cinema & Wave-2 Bio\n5 Bio-Motion Actions + Cell/Locus/Phylo Primitives"]
    M3A & M3B & M3C & M3D --> M4["v1.0.0 · Open-Science Moat & Enterprise Gold\n75k+ CC0 Registry (100% Hero CC0) + .figsmith-kit\n+ Zenodo .figsmithz + <figsmith-figure> + Pharma MDM + iPad Bio-Ink"]
```

---

### Milestone 1: `v0.4.0` — Engine Consolidation, Illustrator-Killer Geometry, Spatial Copilot & Zero-Friction Onboarding

**Objective:** Eliminate dual-engine TS/Rust debt, ship immediate jaw-drop biological & vector differentiation, unlock trustworthy Spatial & Local-AI authoring, and drop cold-start onboarding friction to zero.

#### Concrete Deliverables
1. **Rust Single-Source Bio-Rendering & `crates/figsmith-geom`:**
   - Promote `Studio3D`/`EditorialFlat` rich fills, gradients, clips, and shadows into `crates/figsmith-bio`; retire duplicate TS `apps/web/src/bio/primitives.ts` and lossy polygonizing `compoundOps.ts`.
   - Ship `figsmith-geom`: curve-preserving live Boolean groups (`GroupNode.boolean_op` via monotone cubic subdivision + fat-line clipping + planar DCEL), Fritsch–Carlson variable-width calligraphic strokes (`width_profile`/`nib`), and `rstar` obstacle-avoiding connectors (`AutoOrthogonal` A\* + parallel-bus nudging, `AutoOrganic`, crossing halo/bridge hops, `FIG-005` `RerouteConnectors`).
2. **Wave-1 Parametric Bio-Primitives (`crates/figsmith-bio`):**
   - `ParametricProteinNode`: Zero-copy PDB/mmCIF/AlphaFold parser, Kabsch–Sander DSSP-lite, carbonyl-locked Bishop ribbons with Bentley–Ottmann visibility splitting, Goodsell disk-union silhouette + depth fogging, live trackball drag, and 3D-tracked residue `AnchorPort`s.
   - `ParametricRnaNode`: Extended dot-bracket (`()`, `[]`, `{}`, `<>`), exact Newton–Raphson NAView multibranch junction solver, clash relaxation, pseudoknot arcs, Leontis–Westhof glyphs, SHAPE reactivity ramp.
   - `ParametricChromatinNode`: Planar Euler-elastica cohesin loop extrusion (`extrusion_progress`), nucleosome fiber + PTM lollipops, coordinate-locked 45° triangular Hi-C TAD dome.
3. **Editorial Art Direction & `BioTypesetLexer`:**
   - `BioTypesetLexer` (`crates/figsmith-core/src/typeset.rs`) for HGNC/MGI/bacterial/IUPAC/SI/typographic-minus formatting; HarfRust optical glyph-ink panel alignment (`optical_ink_bounds`) & weight-compensated sub/superscripts (`0.74×` + subtle stem dilation); `1 pt` cross-panel baseline grid.
   - 80/15/5 `FocalSalienceSolver` (`Spotlight Mechanism` 1-click OKLab chroma compression + `Overlay::FocalHeatmap`), 3-plane atmospheric `VectorZoomLens` frustum callouts (`GroupNode.zoom_source`), and filter-free `RimBevel` + 3-step `AmbientContact` shadow (`shadow: bool`) + `CutawayOrganelle`.
4. **Spatial Copilot Trust Stack & Local MLX/Ollama Parity:**
   - Shadow `ProposalBranch` (`bridge.rs`) + deterministic `crates/figsmith-core/src/diff.rs` Ghost Visual Diff overlay with dependency-closed per-hunk Accept/Reject, Before/After curtain, and single-transaction Undo.
   - Lasso-to-Prompt (`L`) + `ScopedRunPolicy` bounding mutations to the lasso + canvas-anchored `@copilot` comments + Slash Domain Recipe Library (`/pathway-rtk`, `/crispr-screen`, `/consort-trial`, `/graphical-abstract`).
   - Pure-Rust `LocalToolAgentLoop` (`local_agent.rs`): native Ollama `/api/chat` `tools` + loopback Apple Silicon MLX / LM Studio / `llama-server` OpenAI adapter, 6–8 tool intent Micro-Profiles (`~1.8k` tokens), auto-`rev` injection, and Animate mode unlock under `airgapped_local_only`.
5. **Instant Streaming Web Studio, Signed Distribution & `figsmith render`:**
   - Two-stage progressive boot (`<1.8 MB` brotli, `<850 KB` binary index, `256`-icon `ruzstd` OPFS shards), expand `52 → 96` templates + `?demo=reviewer2` interactive landing fixer.
   - Apple Developer ID notarized `.dmg`, Windows Authenticode `.exe`/`.msi`, Homebrew Cask/Tap, Winget, Flathub, and Conda-Forge (`figsmith` CLI).
   - `figsmith render` (`--watch`, `--depfile`, `--strict-audit`) + Quarto Lua filter + zero-install pure-WASM Typst package (`@preview/figsmith`).

#### Hard Verification & Kill Gates (`v0.4.0`)
- **Geometry Gate:** `Unite(Circle, Circle)` outputs `<=8` true cubic anchors (`<0.002 mm` Hausdorff error); 100-seed pathway stress test yields **`0` obstacle intersections** across 1,000 `AutoOrthogonal` connectors.
- **Protein & RNA Gate:** Real RCSB/AlphaFold benchmarks (`1CRN`, `4HHB`, `6VXX`, `AF-P04637-F1`) parse `<12 ms`, project `<20 ms` monomer / `<45 ms` tetramer, `0` NaN/Z-inversions, exact residue port tracking across 360°; Rfam tRNA/SAM-I/Cas9 sgRNA yield `0` overlapping stems.
- **Local-AI & Privacy Gate:** Live loopback Ollama & MLX test completes multi-step Build & Animate tasks in `airgapped_local_only` mode with **`0` `REVISION_CONFLICT`s** and **`0` outbound sockets**.
- **Boot & Signing Gate:** Playwright Lighthouse CI asserts **`<1.8 MB` initial payload & `<1.5 s` TTI**; macOS `.dmg` passes `spctl --assess`; zero `<filter>` tags emitted by any editorial shader.
- **Kill Criterion:** Do NOT start `v0.5.0` WebGPU work until `apps/web/src/bio/primitives.ts` is deleted and native vs. WASM rendering achieves `<1.0 ΔE` pixel parity on the full template corpus.

---

### Milestone 2: `v0.5.0` — Draft Upgrade, Reviewer #2 2.0, Native Animated Slides & WebGPU 1M-Point Scale

**Objective:** Destroy both Illustrator and BioRender switching costs, elevate Reviewer #2 into a full scientific referee, ship conference-viral native slides + narrated Motion 2.0, and shatter the 20k-node rendering ceiling.

#### Concrete Deliverables
1. **Unified 3-Mode Ingestion Engine ("Upgrade My Draft" + `figsmith migrate` + `figsmith-trace`):**
   - *Mode A (Computational PDF Polish):* 6-stage `PlotMotifParser` → SHA-256 **`DataCoordinateLock`** → ggplot/matplotlib chart-junk stripping & `>10k`-pt hybridization → **Inner-Spine Guillotine Plate Reflow** → OKLab/control-gray harmonization + simulated-annealing label de-collision → Before/After split verification.
   - *Mode B (Clean-Room Legacy Migration):* `figsmith migrate` + Studio drag-and-drop for PNG/PDF/SVG/EPS/AI with panel/OCR/SBGN recovery and `R-17` clean-room visual+ontology swap to verified CC0 icons over a 25% Ghost Underlay (optional downloadable `<35 MB` local `tiny-ocr`/`bioclip-int8` ONNX pack for dense rasters).
   - *Mode C (User-Owned Vectorizer):* `crates/figsmith-trace` (bilateral/Kuwahara + Oklab K-Means++ + crack-free shared-arc Bézier partition + semantic membrane/axis/text recovery).
2. **Reviewer #2 2.0 & 7-Venue Pre-Flight Packages:**
   - Complete deterministic `BIO-001`–`BIO-006`, `STAT-001`–`STAT-006` (activating Tritanopia, Grayscale, coated CMYK gamut hull, rainbow-LUT/merged-fluorescence checks), and `CAP-001`–`CAP-004` (`crates/figsmith-core/src/caption.rs`) with 1-click safe fixes (`FlipMembraneDock`, `RestoreChirality`, `RecalibrateInsetBar`, `GenerateAbbreviationsFooter`).
   - 7 flagship venue presets & `figsmith bundle` packages: **Nature, Science, Cell, NEJM, The Lancet, PNAS, NIH R01** (including Source Data `.xlsx`, CVD/Grayscale/CMYK proof sheet, and `Cert.json`).
3. **Unified Decomposed OOXML `.pptx`/`.key` Engine & Motion Studio 2.0 Core:**
   - `crates/figsmith-export/src/pptx.rs` v2: per-object `<p:grpSp>`/`<p:sp>`/`<p:cxnSp>`/`<a16:svgBlip>` + embedded `customXml/figsmith-scene.xml` round-trip + `<p:timing>` click builds + `<p159:morph/>` multi-slide Keynote Magic Move + auto speaker notes + `.pptx`/`.key` importers + macOS Keynote bridge + lossless dual-stream `.ai`/GCR-black `.eps` upgrades.
   - Motion Studio 2.0: per-beat studio voice recording + pure-Rust `-14 LUFS` loudness/ducking mixer + FFmpeg AAC/Opus audio muxing + `.srt`/`.vtt` export + opt-in offline Kokoro/Piper TTS & Whisper alignment; active-word kinetic captions (`hudPainter.ts`); Ken Burns drift (locked off on calibrated panels) + 2-pass Spotlight Depth-of-Field blur + `cinematic-abstract` recipe.
4. **Zero-Copy `FSDL` Binary Protocol + WebGPU Instanced/Tile Renderer:**
   - `crates/figsmith-wasm/src/frame_bin.rs` (`FSDL` v1 SoA binary buffer) + `apps/web/src/render/WebGpuRenderer.ts` (WebGPU → WebGL2 → Canvas2D fallback): `256×256` LRU tile atlas (`96/128 MiB` `R-12` cap), `1M+` instanced SDF scatter + float16 GPU density accumulation (`120 FPS`), WGSL Coons/Freeform Oklab mesh gradients (`FillMesh` + PDF Type 6/7 export) + `FillStipple` Voronoi stippling, and unified `hybrid_scatter.rs` 600-DPI export.

#### Hard Verification & Kill Gates (`v0.5.0`)
- **Data-Lock Gate:** Automated regression across 20 real `ggplot2`/`matplotlib`/`Seurat`/`Scanpy` PDFs proves **`max |(x',y')_norm - (x,y)_norm| <= 1e-6`** and `0E · 0W` post-polish Reviewer #2 score.
- **Referee Gate:** Synthetic adversarial corpus catches 100% of injected left-handed B-DNA (`BIO-003`), inverted receptors (`BIO-001`), `5×` inset scale mismatches (`BIO-005`), truncated bar axes (`STAT-003`), pseudoreplication (`STAT-001`), and caption-color mismatches (`CAP-003`) with zero false negatives.
- **OOXML & A/V Gate:** Round-trip OOXML schema validation + live playback smoke test in PowerPoint, Keynote (Magic Move verified), and LibreOffice Impress; audio/video sync within `±1 frame` and non-truncated CC-BY credit slates on `16:9` & `9:16`.
- **WebGPU Scale Gate:** Playwright soak test panning/zooming **500k instanced points + 50 bio-primitives at `<4 ms`/frame** with `0` leaked `GPUTexture`/`ImageBitmap` objects over 1,000 invalidations and `PSNR > 45 dB` vs. Rust `resvg`/`krilla` PDF export.

---

### Milestone 3: `v0.6.0` — Reactive BioSuite Data Engine, Biophysical Cinema, Paper-to-Figure & IDE Suite

**Objective:** Turn the Open BioSuite into a reactive live-data publication studio, deliver physics-driven biological animation, close the Paper-to-Figure & Vision Critic loop, and embed FigSmith inside every computational researcher's daily IDE/notebook.

#### Concrete Deliverables
1. **Reactive BioSuite Live Data-Bound Subplots (`crates/figsmith-plot`):**
   - Pure-Rust streaming readers (zero C HDF5/Arrow deps, `<64 MiB` peak RAM for 500k-cell `.h5ad` slice): Zarr/HDF5-lite `.h5ad`, FCS 3.x + biexponential/arcsinh, CSV/TSV/Parquet, Arrow IPC (`osi.dataset.*` loopback push/pull from `Voltomics`, `FlowCyto`, `SigCurve`, `ChromSmith`, `pStash`, `BondSmith`).
   - `DataBoundPlotNode` + `doc.scales` cross-panel synchronized scales + fixed-pt physical-mm gutter allocator + Wilkinson 1-2-5 ticks + `rstar` label repeller; Wave-1 plot renderers (`ScatterEmbedding`, `SpatialMap`, `SuperPlot`, `DotPlot`, `Volcano`, `DoseResponse4pl`, `FlowDensity`, `Chromatogram`, `Heatmap`, `KaplanMeier`).
   - Live `FIG-011` v2 digest staleness & `STAT-001`–`STAT-006` data-level enforcement directly on plot bindings.
2. **Biophysical Motion Studio Kernels & Wave-2 Bio-Primitives (`crates/figsmith-bio`):**
   - 5 WASM-evaluated `BioMotionAction` primitives (`membrane_undulate`, `vesicle_bud`, `ligand_dock`, `translocate_along_spine`, `dna_transcribe_bubble`) locked at 60 FPS with strict static print immutability.
   - `ParametricCellNode` (mitochondrial cristae, concentric ER/Golgi, nuclear pores, topological catenoid budding), `ParametricGenomicLocusNode` (Circos/plasmids with monotonic PAV label packing, multi-track browser, Sashimi splice arcs, synteny ribbons), and `ParametricPhyloNode` (Newick/NHX rectangular/circular/unrooted trees + synchronized tip-data tracks).
3. **Paper-to-Figure (`PaperEvidenceGraph`), Cross-Model Vision Critic & Content-Addressed Branch DAG:**
   - `figsmith paper ingest <pdf | doi | biorxiv-url>` (offline local PDF parser + SSRF-hardened online fetcher blocked in `airgapped_local_only`) emitting shared Incubation Time `PaperEvidenceGraph` → human-verifiable visual blueprint → citation-grounded Graphical Abstract or Multi-Panel Plate (`[Author Verify]` flag on any unsupported claim).
   - Opt-in 2-round **Builder ↔ Reviewer #2 Vision Critic** loop (`critic_loop.rs`, supporting cross-provider pairing e.g. Claude Builder + Gemini Critic) with strict `R-18` pixel redaction and regression auto-revert.
   - `FigureVersionGraph` (`crates/figsmith-core/src/history.rs`, `history/graph.json`): fork from any Copilot turn, 2×2 visual Branch Contact Sheet (`Cmd/Ctrl+Shift+B`), and selective cherry-pick merge via Ghost Diff.
4. **IDE, Notebook & Overleaf Authoring Suite:**
   - VS Code / Positron / Cursor Custom Editor (`*.figsmith` live disk sync + Reviewer #2 Problems pane + auto MCP registration).
   - `jupyterlab-figsmith` (`anywidget` + `figsmith.bind_plot` for matplotlib/seaborn/scanpy), `figsmithr` (RStudio/Positron `push_ggplot` at exact physical-mm slot dimensions), and `figsmith-overleaf-action@v1` + Overleaf Manifest-V3 companion.

#### Hard Verification & Kill Gates (`v0.6.0`)
- **Reactive Reflow Gate:** Real 100k-cell PBMC `.h5ad` UMAP + DotPlot + Pseudobulk Violin plate reflows live from `nature-2col` (`183 mm`) to `science-1col` (`57 mm`) in `<15 ms` with `0` `FIG-001` violations, exact `7.0/5.0 pt` Arimo typography, and `<64 MiB` peak RAM; `STAT-001` catches cell-level pseudoreplication deterministically.
- **Biophysical Continuity Gate:** 100-frame `t ∈ [0, 1]` sweep of `vesicle_bud`, `membrane_undulate`, and `dna_transcribe_bubble` confirms `0` self-intersecting lipid heads (`min_dist >= 2r - 1e-9`) and `>=60 FPS` WASM scrub.
- **Critic & Grounding Gate:** `R-18` audit confirms `0` rendered PNGs leave memory under `metrics_only_redaction` and `0` web fetches fire under `airgapped_local_only`; Paper-to-Figure flags 100% of synthetic ungrounded claims with `[Author Verify]`.

---

### Milestone 4: `v1.0.0` — Open-Science Network Moat, Interactive Preprints & Enterprise Gold

**Objective:** Lock in compounding multi-player network effects, zero-attribution legal dominance, interactive preprint distribution, iPadOS sketching, and turnkey pharma/clinical enterprise deployment.

#### Concrete Deliverables
1. **Open Git-Backed `75,000+` CC0 Community Registry (`figsmith-registry`) & 100% Hero CC0 Purity:**
   - Automated 6-gate PR CI (`R-17` DCO/anti-plagiarism, `R-16` Rust SVG firewall, `lint_editorial_svg.py` anti-slop + IoU, CL/GO/UBERON/ChEBI/MeSH + port physics, 7-palette + CVD PR contact-sheet bot, subfield maintainer sign-off → auto `.fspack` + Zenodo ORCID `CITATION.cff`).
   - Clean-room `CC0-1.0` replacements for all `1,114` `CC-BY-3.0` Servier icons (making the default workspace **100% Zero-Attribution**) plus 8 specialist CC0 domain packs (spatial/single-cell, gene/cell therapy, neuro, cryo-EM, microbiome, model orgs, clinical CONSORT).
2. **Cryptographic `.figsmithz` v2 Provenance, Zenodo DOI Publishing & Zero-CDN `<figsmith-figure>` HTML5:**
   - `provenance/attestation.v1.json` (SHA-256 Merkle chain + `osi.preflight/1` receipt + ORCID Ed25519/Sigstore signature) + `figsmith publish --zenodo` (XMP DOI embedding, auto Legend/Data Availability citation boilerplate, and `https://jameshyojaelee.github.io/FigSmith/#doi=...` `<2 s` Web Studio reader/fork loop).
   - Zero-CDN `<figsmith-figure>` HTML5 interactive bundle (`<150 KB` gzipped, strict CSP, scrollytelling beat stepper, Tap-to-Verify Incubation Time quotes + BioSuite stats, built-in live CVD & light/dark toggle, `SOC-006` CC-BY drawer).
3. **`.figsmith-kit` Lab/Consortium Bundles & Wave-3 Specialist Bio-Primitives:**
   - Portable `figsmith-kit-v1` specification (`kit.manifest.json`, FIG-004 pre-certified condition palettes, lab templates, custom `.fspack`, `nomenclature.toml`) + 6 flagship consortium kits (`scverse`, `nf-core`, Human Cell Atlas, Allen Brain, OpenScienceInfra, Clinical Trials).
   - Wave-3 pure-Rust bio-primitives: `ParametricChemNode` (sharing `BondSmith` crates, ACS 1996 `5.08 mm` bonds, curved electron arrows, 3D conformers), `ParametricMicrofluidicNode` (exact filleted double-wall geometry + Hagen–Poiseuille Kirchhoff flow solver + laminar co-flow/droplets), `ParametricNeuronNode` (SWC + Rall's $3/2$ taper + Cuntz minimum-wiring + myelin sheaths), and `ParametricTissueNode` (centroidal Voronoi epithelium + Murray's law vasculature bound to `Voltomics` spatial niches).
4. **iPadOS Apple Pencil Bio-Ink & Air-Gapped Biopharma Enterprise Kit:**
   - `OpenScienceInfra-iOS` Studio module: `<500 KB` offline Bio-Ink gesture recognizer (wavy curve → `ParametricMembrane`, helix → `ParametricDna`, arrow/T-bar → `ConnectorNode`, box+letter → `Panel`, rough shape+Scribble → CC0 radial picker) + non-printing `review_ink` PI redline layer.
   - Enterprise MDM Kit: Jamf `.pkg`/`.mobileconfig` & Intune `.msi`/`.admx` read-only policies locking `airgapped_local_only`, `zeroOnlyRequired`, and internal pack mirrors; `<90 MB` rootless zero-egress intranet OCI Web Studio container; signed CycloneDX 1.6 / SPDX 2.3 SBOMs, `cargo-deny` zero-copyleft receipt, and offline-verifiable SLSA Build Level 3 attestations.

#### Hard Verification & Kill Gates (`v1.0.0`)
- **Legal & Corpus Gate:** `pack-core-hero.fspack` passes `R-17` audit with **`100%` Zero-Attribution (`0` CC-BY-3.0 Servier leftovers)** and **`>=75,000` verified CC0/PD icons**; `cargo-deny` confirms zero copyleft/C-zstd/`memmap2` regressions.
- **Embed & Provenance Gate:** `<figsmith-figure>` loads `<150 KB` gzipped under `default-src 'self'` strict CSP with zero network calls, passes Incubation Time `SOC-001`–`010`, and verifies Ed25519/SHA-256 Merkle chain round-trip from live Zenodo `#doi=...`.
- **Enterprise Air-Gap Gate:** MDM policy-locked Desktop + OCI intranet container pass simulated network-severed verification (`0` outbound packets, `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`, signed SBOM + `gh attestation verify` pass).
- **Zero-Telemetry Adoption Targets (90-Day Post-v0.4 Launch):** `25,000+` cumulative installs, `1,000+` public GitHub/Overleaf repos with `*.figsmith`/`@preview/figsmith`, `150+` papers/preprints citing Zenodo DOI `10.5281/zenodo.25662923`, and `5+` adopted consortium `.figsmith-kit`s.

---

## 5. Recommended Immediate Next Sprint (Next 2 Weeks Post-V3)

Immediately after V3 ships, execute **three parallel, independent, maximum-ROI engineering tracks** that eliminate foundational architectural debt, unlock immediate daily visual superiority, and prime the distribution funnel for every subsequent release:

### Track A — Engine Unification, `figsmith-geom` MVP & `ParametricProteinNode` v1 *(High-Leverage Core)*
- **Scope:**
  1. Collapse TS/Rust bio-primitive drift by promoting `Studio3D`/`EditorialFlat` rich shading into `crates/figsmith-bio` and retiring `apps/web/src/bio/primitives.ts`.
  2. Create `crates/figsmith-geom` (`0` new crates; pure `kurbo 0.13` + `rstar 0.14`) delivering curve-preserving `Unite`/`Subtract`/`Intersect`/`Exclude` and `AutoOrthogonal` obstacle-avoiding connector routing (`routing.rs`), retiring lossy TS polygonization in `compoundOps.ts`.
  3. Ship `crates/figsmith-bio/src/protein/` (zero-copy PDB/mmCIF parser + DSSP-lite + Bishop-frame ribbons + Goodsell silhouette + residue `AnchorPort`s) and `ProteinTrackballOverlay.tsx`.
- **Why First:** Pays down the single most dangerous technical debt before `v0.5.0` WebGPU work while delivering the highest-virality single demo in science (dragging an AlphaFold `.cif` into FigSmith and rotating it as editable vector art).
- **2-Week Exit Criteria:** `bio/primitives.ts` removed; `1CRN`/`4HHB`/`AF-P04637-F1` render `<20 ms` (`0` Z-inversions, residue ports track 360°); 100-seed `AutoOrthogonal` connector suite passes with `0` obstacle crossings; `cargo test --workspace` green on compute node.

### Track B — `BioTypesetLexer`, Editorial Polish & Spatial Copilot Ghost-Diff + Local MLX/Ollama Loop *(Daily Craft & Trust)*
- **Scope:**
  1. Implement `BioTypesetLexer` (`crates/figsmith-core/src/typeset.rs`), HarfRust optical glyph-ink panel alignment (`shaping.rs`/`fonts.rs`), weight-compensated sub/superscripts, 80/15/5 `Spotlight Mechanism` (`recolor.ts`), and pure-vector 3-step `AmbientContact` shadow (`render.rs`, zero `<filter>`).
  2. Implement Shadow `ProposalBranch` (`bridge.rs`) + `crates/figsmith-core/src/diff.rs` Ghost Visual Diff UI with dependency-closed per-hunk Accept/Reject and Lasso-to-Prompt (`ScopedRunPolicy`).
  3. Implement pure-Rust `LocalToolAgentLoop` (`apps/desktop/src-tauri/src/local_agent.rs`) enabling native Ollama `/api/chat` `tools` + loopback Apple Silicon MLX (`127.0.0.1`) with 6–8 tool Micro-Profiles and auto-`rev` injection (unlocking local Build & Animate modes).
- **Why First:** Smallest engineering surface (`S–M`) for the largest immediate elevation in figure aesthetics, while removing the #1 barrier to daily Copilot adoption (destructive canvas overwrites and broken air-gapped local tool calling).
- **2-Week Exit Criteria:** Golden HGNC/MGI/IUPAC/SI/minus-sign test suite passes 100%; partial-hunk Ghost Diff dependency-closure tests pass (`0` dangling endpoints); live loopback `airgapped_local_only` Ollama & MLX integration test completes multi-step Build & Animate runs with `0` `REVISION_CONFLICT`s and `0` outbound sockets.

### Track C — `<1.8 MB` Streaming Web Studio, Signed Releases & `figsmith render` CLI *(Compounding Distribution)*
- **Scope:**
  1. Re-architect `apps/web` cold boot to two-stage progressive streaming (`<850 KB` binary search index + `256`-icon `ruzstd 0.9.1` OPFS shards) and ship the `?demo=reviewer2` 3-second interactive landing fixer.
  2. Wire Apple Developer ID notarization (`xcrun notarytool` + `stapler`), Windows Authenticode signing, exact-SHA Homebrew Tap/Cask, and Conda-Forge recipe into `release.yml`.
  3. Add `figsmith render` (`--watch`, `--depfile`, `--strict-audit`) to `crates/figsmith-cli` alongside the initial Quarto Lua filter and pure-WASM Typst `@preview/figsmith` prototype.
- **Why First:** Eliminates the 42.5 MB web load cliff and macOS Gatekeeper friction *before* launching V4 demos—ensuring every X/Bluesky video, bioRxiv mention, and conference talk converts visitors in `<1.5 s` and locks computational labs into Git-backed `figsmith render` workflows from day one.
- **2-Week Exit Criteria:** Playwright CI enforces `<1.8 MB` brotli boot payload & `<1.5 s` TTI; signed `.dmg` passes `spctl --assess`; `figsmith render --depfile --strict-audit` compiles a multi-figure manuscript deterministically with byte-identical PDFs and valid Make/Ninja depfiles.
