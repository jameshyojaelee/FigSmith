# FigSmith — Architecture & Research Masterplan

**Document Status:** Phase-0 Master Architecture Blueprint (Red-Teamed & Binding)  
**Target Ecosystem:** **Bio for Humanity** (`bioforhumanity.com`) — 5th open-source instrument joining [`pStash`](https://github.com/jameshyojaelee/pStash) (`:47821`), [`FlowCyto`](https://github.com/jameshyojaelee/FlowCyto) (`:47831`), [`SigCurve`](https://github.com/jameshyojaelee/SigCurve) (`:47841`), and [`Pixelogy`](https://github.com/jameshyojaelee/Pixelogy) (`:47851`)  
**License Policy:** 100% Permissive **MIT** Core (`0%` GPL, LGPL, AGPL, CC-BY-NC, CC-BY-SA, Commons Clause; `0%` MPL-2.0 in core/WASM crates)  
**Platforms:** **macOS-First** (Apple Silicon ARM64 + Intel Universal `.dmg`, Homebrew Cask) · **Windows** (x64/ARM64 `.exe` & enterprise `.msi`) · **Linux** (x64/ARM64 `.deb`, `.AppImage`, `.rpm`, zero-GUI HPC CLI) · **Browser Web Studio** (GitHub Pages, pure Rust WASM + SIMD128, zero data uploads)  
**Target Repo & Runtime:** `/Users/hyojaelee/Projects/FigSmith` · `org.figsmith.desktop` · `@figsmith/cli` · loopback **`:47861`** · `< 22 MB` target macOS `.dmg` (hard cap `< 35 MB`) · Workspace MSRV **`1.92`**

> **Source Dossiers & Red-Team Audit:** Synthesized from 5 parallel Gemini Neon (Extra High) specialist dossiers ([`01`](research/01-incumbent-teardown-and-vision.md), [`02`](research/02-open-svg-corpus-and-license-firewall.md), [`03`](research/03-svg-normalizer-procedural-and-pdb.md), [`04`](research/04-mac-first-cross-platform-rendering-ux.md), [`05`](research/05-export-auditor-mcp-and-biosuite.md)) and adjudicated by an independent adversarial red-team critique ([`06-adversarial-critique.md`](research/06-adversarial-critique.md)). All **18 Binding Architectural Rulings (`R-01`–`R-18`)** are embedded as non-negotiable constraints below.

---

## 1. Executive Thesis & Category-Defining Vision

Scientific figure preparation suffers from a three-way trap:
1. **BioRender's Subscription & Copyright Hostage Model:** ~$420–$588/yr solo (restricted to first/last authors) and ~$1.2K–$5K+/yr lab tiers; figures created on the free tier cannot be published; lapsed subscriptions during peer-review R1 revisions lock authors out of re-export; standard tiers block native editable SVG export; and BioRender's commercial license clashes with open-access CC-BY 4.0 journal reuse.
2. **Adobe Illustrator & Generic Vector Editors (Inkscape, Affinity, ArtCraft VectorCraft):** Free Affinity (Canva account + telemetry + proprietary `.af` + no Linux) and open vector editors lack biological primitives (membranes, B-DNA, microplates, vetted bio-icons) and force scientists to manually re-align multi-panel figures and re-fix 7 pt labels every time upstream data changes.
3. **Raster AI Figure Generators (PaperBanana / Nano Banana / Diffusion):** Produce flat, uneditable pixels prone to subtle anatomical and signaling hallucinations, colliding directly with *Nature*, *Science*, and *Cell Press* bans/restrictions on generative AI artwork.

**FigSmith's 10× Thesis:** Ship a **local-first, macOS-crafted, cross-platform biological schematic & multi-panel manuscript figure studio** built on four pillars BioRender and pixel-AI structurally cannot copy:
- **Live-Linked Bio for Humanity Manuscript Plates (`:47861`):** Link panels live from `pStash` (plasmids), `FlowCyto` (gating plots), `Pixelogy` (blots/microscopy with SHA-256 raw provenance), and `SigCurve` (4PL curves/stats). Updating a gate, curve, or contrast refreshes exact *Nature / Science / Cell / eLife / PLOS* millimeter plates with **locked 5–7 pt physical print typography** and 1-click Source Data bundles.
- **Cohesive, Legally Bulletproof Open Bio-Icons + Exact Parametric Biology:** Ingest and non-destructively style-harmonize thousands of human-illustrated open scientific SVGs (`NIH BioArt`, `Reactome v99`, `Health Icons`, `SciDraw`, filtered `Bioicons`) under a fail-closed **`0% NC/SA/GPL/Trademark` firewall** with automatic CC-BY attribution ledgers and a 1-click **Zero-Attribution (CC0/PD Only) Mode** — paired with exact mathematical bio-brushes (curvature-adaptive lipid bilayers with receptor docking, 130° major/minor-groove B-DNA, `SigCurve`-bound 6–384-well plates, SBGN pathway connectors).
- **Deterministic "Reviewer #2" Pre-Submission Auditor (`FIG-001`–`FIG-015`):** Catches undersized print fonts, missing scientific glyphs (tofu), Viénot/Brettel colorblind failures, red/green adjacencies, low-DPI microscopy panels, text overlaps, panel label mismatches, missing scale bars, license/attribution gaps, and triggers `Pixelogy`'s local Manuscript Integrity Scanner before submission.
- **Vetted-Vector MCP AI Paradigm (Distribution Engine, Zero Hallucinated Pixels):** One pure-Rust MCP server (`rmcp 3.16.0`, 28 grounded V1.0 tools) lets Claude Code, Codex, Gemini, Cursor, and local Ollama compose **100% editable vector figures strictly from vetted icons, parametric brushes, and linked BioSuite panels**, self-correcting layout overlaps against `run_reviewer_audit` behind Pixelogy's 3-Tier Air-Gapped Privacy Shield.

---

## 2. Unified Monorepo Architecture (`R-01`, `R-02`, `R-07`, `R-15`)

```mermaid
flowchart TD
    subgraph Rust["Pure-Rust Core Workspace (MIT/Apache/BSD Only · MSRV 1.92 · 0% MPL/GPL/C-FFI)"]
        SVG["crates/figsmith-svg\nSecurity Firewall (<use> bomb guard),\n4-Tier Oklab Style Normalizer, Anchor Ports"]
        BIO["crates/figsmith-bio\nCurvature-Adaptive Lipid Bilayer + Docking,\n130° B-DNA, SigCurve Microplates, SBGN Arrows"]
        CORE["crates/figsmith-core\nFigSmithDocV1 AST (.figsmith / .figsmithz),\nrstar 0.14 Spatial Index, Reviewer #2 FIG-001..015,\nruzstd .fspack Loader, Provenance Ledger"]
        PDF["crates/figsmith-pdf\nLean Internal usvg 0.51 -> krilla 0.8.2 Bridge\n(Type-42 Editable Text PDF, Zero memmap2)"]
        EXP["crates/figsmith-export\nClean SVG, krilla PDF, PLOS-PACE LZW TIFF/PNG,\nArimo + STIX Two Math (OFL-1.1 Unmodified)"]
        WASM["crates/figsmith-wasm\nDedicated Web Worker WASM + SIMD128\n(Zero resvg in interactive bundle; lazy export)"]
        CLI["crates/figsmith-cli\nSingle Authoritative CLI + rmcp 3.16.0 MCP\n(:47861 / :47862 fallback, install-agent, HPC)"]
        INGEST["crates/figsmith-ingest (Native Dev Only)\nCorpus Fetcher, zstd Pack Builder,\nresvg Split-Backdrop Contact Sheets"]
    end

    subgraph DesktopWeb["Tauri v2 Desktop (Mac-First + Win/Linux) & Web Studio"]
        TAURI["apps/desktop/src-tauri\nTauri 2.13.1, Lazy NSPasteboard / Win SVG / Linux\n0700 Clipboard, :47861 Loopback, figasset://"]
        WEB["apps/web (React 19 + Tailwind v4)\nHybrid Tri-Layer Canvas (Rust AST +\n128MB Canvas2D ImageBitmap LRU + Thin DOM Text)"]
        NPM["packages/cli (@figsmith/cli <15 KB)\nZero-Logic npx Wrapper -> Native Rust Binary"]
    end

    CORE --> SVG
    CORE --> BIO
    PDF --> CORE
    EXP --> PDF
    WASM --> CORE
    WASM --> EXP
    CLI --> EXP
    TAURI --> EXP
    TAURI --> CLI
    WEB --> WASM
    NPM --> CLI
```

### Binding Stack & Dependency Rulings
- **Single SVG/Shaping/PDF Engine (`R-01`):** Workspace unified on **`usvg 0.51.0` + `resvg 0.51.0` + `fontdb 0.24.0`** (`default-features = false`, zero `memmap2`/`fontconfig`) + **`krilla 0.8.2`** (`default-features = false, features = ["raster-images"]`). **`krilla-svg 0.8.1` is dropped** (it pulls `usvg ^0.47` + `fontdb ^0.23` with default `memmap2`, breaking WASM and creating dual-engine shaper drift); lean internal `crates/figsmith-pdf` bridges `usvg 0.51` → `krilla 0.8.2` directly over shared `tiny-skia-path 0.12.0`.
- **Two-Tier License Firewall & Pure-Rust Zstd (`R-02`):** Strict root [`deny.toml`](../deny.toml) (`0%` MPL/GPL/LGPL, explicit bans on `tree_magic_db` [GPL-2.0 hidden optional dep of `wl-clipboard-rs`], `cairo-rs`, `cairo-sys-rs`, `openslide`, `poppler`, `librsvg`, `ghostscript`) + `apps/desktop/src-tauri/deny.toml` isolating Tauri v2's upstream Linux GTK/MPL shell crates. Runtime & WASM decompress `.fspack` archives strictly via pure-Rust **`ruzstd 0.9.1`** (`MIT`, dictionary support); C-backed `zstd` is restricted solely to offline native `figsmith-ingest`.
- **Unified Unmodified Font Bundle (`R-04`):** Bundle ONLY **two unmodified `SIL OFL-1.1` fonts** (`<= 1.0 MB` compressed): **`Arimo`** (4 weights, zero RFN, 100% Arial-metric + Greek parity) and **`STIX Two Math`** (unmodified Regular, preserving RFN `"TM Math"`; lazy-loaded/OPFS-cached in Web Studio). Studio UI chrome uses native OS system fonts (`-apple-system, "SF Pro Text", "Segoe UI", system-ui`).
- **Dual File Formats (`R-03`):**
  - **`.figsmith`** — Plain-text canonical sorted-key UTF-8 JSON (100% Git-diffable, `<= 3` line diff on a label edit; heavy caches >32 KB live in gitignored `.figsmith-cache/<sha256>`).
  - **`.figsmithz`** — Portable ZIP archive (`File → Export Portable Bundle`) bundling `scene.figsmith` + embedded `icons/` + `assets/` + `preview/{thumbnail.png, preview.pdf}` for email, journal archiving, and notarized Quick Look. Loader sniffs magic bytes (`{` vs `PK\x03\x04`).

---

## 3. Mac-First Craft & All-OS Parity Specification (`R-08`–`R-13`, `R-18`)

### Interactive Rendering Engine — Hybrid Tri-Layer Canvas
- **Layer 1 (Rust `figsmith-core`):** Canonical `FigSmithDocV1` AST, `rstar 0.14` spatial R-tree, `kurbo 0.13` parametric bio-geometry, `usvg 0.51` + `harfrust` layout, and mipmapped 600-DPI microscopy tile pyramid (`figasset://`).
- **Layer 2 (Hardware `Canvas2D`, Demand-Driven `rAF` / 0 Hz Idle):** Multi-LOD power-of-2 `ImageBitmap` sprite cache capped at **`96 MB` on WebKit/Safari (`128 MB` Desktop/Chromium)** with monotonic `cacheEpoch` stale-resolution `bmp.close()` guards (`R-12`) to prevent Apple Silicon IOSurface leaks. Delivers `~3.6 ms/frame` (120 Hz capable) on 500+ SVG icons + 4× 600-DPI microscopy panels, `< 450 MB` RSS, `0%` idle GPU.
- **Layer 3 (Ultra-Thin DOM/SVG Overlay, ~5–30 Nodes):** Selection handles, magnetic anchor ports, smart alignment guides, and one active DOM rich-text editor (native macOS spellcheck/IME/Greek/sub-sup/italics) committing back to Rust `usvg`/`harfrust` with calibrated `< 0.5 px` baseline lock.

### OS-Specific Engineering Guardrails
| Platform | Delivery & Native Craft | Hardened Edge-Case Guardrails |
| :--- | :--- | :--- |
| **macOS** *(First-Class)* | Apple Silicon ARM64 + Intel Universal `.dmg` (CI universal; ARM64-only locally per `R-15`), Homebrew Cask (`brew install --cask figsmith`), unified overlay titlebar (`--titlebar-inset: 78px`), native menu bar, `Cmd+K`, native trackpad pinch/inertia pan, Apple Pencil/Sidecar pen events. | **`R-08`:** Hard-ban `.appex` Quick Look/Spotlight plugins from unsigned V1.0 `.dmg` (prevents Sequoia/Tahoe `"App is damaged"` Gatekeeper lockouts); ship `.appex` ONLY in Apple-notarized V1.1 builds.<br>**`R-09`:** `macos-promotion-120hz` gated to direct DMG + runtime `majorVersion < 26` (macOS 26 Tahoe already unlocked 120 Hz natively!).<br>**`R-10`:** Lazy `NSPasteboardItemDataProvider` (`< 1 ms` `Cmd+C`; PDF + PNG default, explicit `Copy as Editable SVG`; never write `<svg>` to `public.utf8-plain-text`), validated against 7-app matrix (Keynote, PowerPoint Mac, Word Mac, Illustrator, Figma, Slack, Google Slides). |
| **Windows 10/11** | x64 (NSIS `.exe` + WiX `.msi`) & ARM64 (`.exe`), fractional HiDPI pixel snapping (`125%/150%/200%`), `Ctrl` keybindings. | **`R-11`:** Drop lossy GDI `CF_ENHMETAFILE` in V1; write `["org.figsmith.selection+json", "SVG", "image/svg+xml", "PNG", CF_DIBV5]` for native PowerPoint 365 *Convert to Shape*. |
| **Linux** | x64/ARM64 `.deb`, `.AppImage`, `.rpm`, `xdg-portal` dialogs, zero-GUI static Rust `figsmith` HPC/CI binary. | **`R-13`:** Port `SigCurve`'s pre-GTK `WEBKIT_DISABLE_DMABUF_RENDERER=1` guard on NVIDIA/no-DRI; store Wayland/LibreOffice `text/uri-list` clipboard SVGs strictly in **`0700` `$XDG_RUNTIME_DIR/figsmith-clip/`** (never `/tmp`). |
| **Web Studio** | GitHub Pages, pure-Rust WASM + SIMD128, Chrome/Safari/Firefox/Edge, 100% local zero uploads. | **`R-12`:** Dedicated Worker-only OPFS (`createSyncAccessHandle`) with Safari Private Browsing IndexedDB/memory fallback; honest *"Browser Draft — Download `.figsmith`"* indicator when `showSaveFilePicker` is unavailable. |

### Default Studio Theme & UX (`R-18`)
- Launch defaults to **Dark Studio Chrome** (matching Bio for Humanity) paired with a **True Journal Print White (`#FFFFFF`) Artboard** (with 1-click Light Chrome, Dark Slide Artboard, CMYK Gamut Soft-Proof, and CVD simulation overlays).

---

## 4. Open Biological SVG Corpus, Style Unification & Legal Firewall (`R-05`, `R-16`, `R-17`)

Full technical rules live in [`SVG_STYLE_CONTRACT.md`](SVG_STYLE_CONTRACT.md).
- **V1.0 Native-SVG Corpus (~5,300 clean vectors, zero `.pptx` parser, zero LibreOffice):**
  1. **NIH NIAID BioArt** — **943 Public Domain** (Collection 1) + **28 CC-BY 4.0** (Collection 2: Human Reference Atlas — strictly separated so HRA never enters Zero-Attribution Mode!).
  2. **Reactome v99** — **2,571 CC-BY 4.0** ultra-clean single-artist vectors (`0.3–6 KB` each).
  3. **Health Icons** — **~500 bio/clinical `CC0-1.0`** vectors (zero attribution).
  4. **SciDraw** — **~614 true SVGs** (`CC0` + `CC-BY 4.0`, 160 rasters rejected).
  5. **Bioicons (Firewall-Filtered)** — Community-unique + Servier subset (**39 `CC-BY-SA` rejected**, **~24+ software/hardware trademarked logos rejected**, **embedded base64 PNG raster bombs & `>2,000`-path scatter plots rejected**).
- **Installer Pack Split (`R-05`):** Bundle `pack-core-hero.fspack` (**800–1,000 hero icons + 100 PhyloPic model organisms + 30 templates `<= 6.5 MB`**) inside the `< 22 MB` macOS `.dmg`; serve specialty packs on demand via **Cloudflare R2 ($0 egress) + GitHub Releases** with SHA-256 + Ed25519 verification.
- **4-Tier Non-Destructive Normalization (`R-16`):** `HarmonizeFull` → `HarmonizePreserveShading` → `CompositeMultiSlot` → `PreserveVerbatimSanitized`, with an automated **Before-vs-After SSIM + Multimodal Vision-QA Kill Switch** and a per-icon `Studio Harmonized / Original Artist Style` toggle.
- **CC-BY 3.0/4.0 Provenance (`R-17`):** Append-only `modifications_history: string[]`, persistent non-dismissible attribution badge whenever **CC-BY 3.0** (zero 30-day cure period) icons are placed, automatic copy-paste Methods/Legend credit generator + PDF XMP metadata, and a 1-click **Zero-Attribution Mode** (Public Domain / CC0 only).

---

## 5. Publication Export, "Reviewer #2" Auditor, BioSuite Bridge & MCP (`R-06`, `R-07`, `R-18`)

- **Journal Presets (9 Verified Specs):** `nature-1col` (`89 mm`), `nature-2col` (`183 mm`, `5–7 pt`, bold lowercase `a, b, c`), `science-1col` (`57 mm`, plus `science-compact-1col` `55 mm`), `science-2col` (`121 mm`), `science-3col` (`184 mm`), `cell-1col` (`85 mm`), `cell-2col` (`174 mm`, `12 pt` uppercase `A, B, C`), `cell-graphical-abstract` (`1200×1200 px`), `elsevier-graphical-abstract` (`1328×531 px`), `pnas`, `elife`, `plos-pace` (300–600 DPI flat RGB8 LZW+Predictor=2 TIFF `<= 10 MB`), `nih-r01`, `biorxiv`, and `poster-48x36`.
- **Reviewer #2 Auditor (`FIG-001`–`FIG-015`):** Scaled print font size (`< 5 pt` fail / `< 6 pt` warn), glyph tofu check (`skrifa`), embedded raster DPI & aspect distortion, linear-RGB Viénot/Brettel CVD + red/green adjacency, glyph-bbox overlap/clip check, panel label sequence/alignment, stroke hairlines (`< 0.5 pt`) & WCAG contrast, missing microscopy scale bars, SPDX & attribution completeness, BioSuite SHA-256 staleness, `Pixelogy` local manuscript duplication scan (`FIG-013`), and PLOS 10 MB size ceiling with deterministic `600 → 450 → 300 DPI` step-down.
- **Loopback Bridge (`:47861`, `R-06`) & 28 Grounded MCP Tools (`R-07`, `R-14`, `R-18`):** Single-port multiplexed loopback (`127.0.0.1:47861`, `0600` `~/.figsmith/desktop-runtime.json`, pre-auth `Host`/`Origin` `403` guard). One pure-Rust CLI + `rmcp 3.16.0` MCP binary (+ `< 15 KB` `npx @figsmith/cli` launcher) exposing 28 grounded tools (`search_icons`, `place_icon`, `draw_membrane`, `dock_receptor`, `draw_dna`, `create_microplate`, `connect_nodes`, `create_journal_plate`, `link_biosuite_panel`, `refresh_linked_panels`, `align_distribute`, `apply_theme`, `run_reviewer_audit`, `render_preview_png`, `export_figure`, etc.). Under `metrics_only_redaction`, `render_preview_png` and `simulate_cvd_preview` hard-block (`PRIVACY_PIXEL_REDACTED`) whenever any raster/linked panel is present (`100%` Pixelogy parity).

---

## 6. Phased Roadmap & M3 Pro Build Guardrails (`R-14`, `R-15`)

| Phase | Scope (Strict Anti-Sprawl Lock) | Exit Gate |
| :--- | :--- | :--- |
| **Phase 0** *(Now)* | Masterplan, [`SVG_STYLE_CONTRACT.md`](SVG_STYLE_CONTRACT.md), pure-Rust `crates/figsmith-svg` + `crates/figsmith-ingest`, **50-icon mixed-source normalization spike** with Before/After split-backdrop contact sheets. | `cargo test` green, `0` security bypasses (`<use>` bomb rejected `< 1 ms`), visual cohesion verified on real rendered contact sheets. |
| **V1.0 Release** | 3 Modes (*Manuscript Plate*, *Pathway & Mechanism*, *Workflow & Abstract*); ~5,300 clean native-SVG corpus (`<= 6.5 MB` bundled core pack); Bilayer+Docking, 130° B-DNA, `SigCurve` Microplates, SBGN arrows; Hybrid Tri-Layer Canvas; SVG + `krilla` Type-42 PDF + PLOS-PACE TIFF/PNG; Reviewer #2 `FIG-001`–`FIG-015`; BioSuite `:47861` live links; 28 real MCP tools; Mac/Win/Linux/Web Studio (`< 22 MB` macOS `.dmg`, unsigned-safe with zero `.appex`). | Zero stub commands; 7-app macOS clipboard matrix green; `0` leaked `ImageBitmap`s in 60 s zoom soak; `cargo deny` 100% clean. |
| **V1.1 Release** | Apple-Notarized macOS `FigSmithQuickLook.appex` + Spotlight extension; Servier 49-kit `.pptx` DrawingML extractor (~3,020 CC-BY 4.0); DBCLS TogoTV HTTP ingestor (2,260 CC-BY 4.0); PhyloPic v2 packs (11,400 clean); Editable `.pptx` export (`asvg:svgBlip`); opt-in `moxcms 0.9.3` ICC CMYK print mode. | `spctl --assess` green on notarized `.dmg`; PowerPoint/Keynote round-trip tests pass. |
| **V2.0 Release** | `crates/figsmith-pdb` `< 200 ms` local mmCIF/AlphaFold v6 toon vectorizer + Top-500 offline `.fsbio` 3D skeletons; Git-backed **R0 → R1 Reviewer Response Visual Diff PDF**; SwissBioPics `SLxxxx` organelle heatmaps; 7 pt → 18 pt Slide/Poster Auto-Reflow. | PDB vectorization `< 200 ms` WASM / `< 60 ms` native; R0→R1 diff deterministic. |

### Local M3 Pro Hardware Discipline (`R-15`)
- **`CARGO_BUILD_JOBS=4`**, max **1 concurrent Rust build** across agents.
- `[profile.dev] debug = "line-tables-only"` and `[profile.dev.package."*"] debug = 0` (keeps `target/` `< 6 GiB`).
- **Never** compile `x86_64-apple-darwin` Universal locally (CI only); total repo + target + scratch stays **`< 10 GiB`**; zero LibreOffice installation.
