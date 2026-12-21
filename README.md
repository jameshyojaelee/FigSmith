<div align="center">
  <h1>FigSmith</h1>
  <p><strong>Local-first, MIT-licensed biological schematic &amp; multi-panel manuscript figure studio for Desktop, Browser WASM, and HPC CLI.</strong><br/>
  5th open-source instrument in <strong>Bio for Humanity</strong> — connecting live panels from <a href="https://github.com/jameshyojaelee/pStash"><code>pStash</code></a> (<code>:47821</code>), <a href="https://github.com/jameshyojaelee/FlowCyto"><code>FlowCyto</code></a> (<code>:47831</code>), <a href="https://github.com/jameshyojaelee/SigCurve"><code>SigCurve</code></a> (<code>:47841</code>), and <a href="https://github.com/jameshyojaelee/Pixelogy"><code>Pixelogy</code></a> (<code>:47851</code>) over loopback <code>:47861</code>.</p>

  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/figsmith-commercial-poster.png" />
    <img src="assets/figsmith-commercial.webp" alt="FigSmith commercial: local-first MIT biological figure studio with 2,020 illustrations, Editorial Flat and Studio 3D styles, 16 journal layout presets, Copilot with 28 local MCP tools, and Reviewer #2 preflight." width="100%" />
  </picture>

  <p>
    <sub><strong>30 s Film</strong> — Biological vectors &amp; B-DNA → 2,020 illustrations &amp; Editorial Flat / Studio 3D → 16 journal layout presets &amp; Okabe-Ito CVD preview → Copilot + 28 local MCP tools + Reviewer #2 preflight → Open <code>.figsmith</code> / SVG / Type-42 PDF · Part of <a href="https://openscienceinfra.com"><strong>Open Science Infra</strong></a></sub>
  </p>

  <p>
    <img src="https://img.shields.io/badge/license-MIT-1d4ed8.svg" alt="MIT License" />
    <img src="https://img.shields.io/badge/copyleft-0%25%20GPL%2FLGPL%2FNC%2FSA-0f766e.svg" alt="Zero GPL, LGPL, NC, or SA" />
    <img src="https://img.shields.io/badge/Rust-MSRV%201.92-b45309.svg" alt="Rust MSRV 1.92" />
    <img src="https://img.shields.io/badge/Core%20Icon%20Pack-2%2C020%20Icons%20%C2%B7%2048%20Templates-166534.svg" alt="2,020 Icons · 48 Templates" />
    <img src="https://img.shields.io/badge/MCP-28%20Local%20Tools-0f766e.svg" alt="28 Local MCP Tools" />
    <img src="https://img.shields.io/badge/Installer%20Cap-%3C%2035%20MB-1d4ed8.svg" alt="Hard Installer Cap < 35 MB" />
  </p>
</div>

---

## Why FigSmith (4 Structural Pillars)

- **Live-Linked Bio for Humanity Manuscript Plates (`:47861`):** Assemble *Nature*, *Science*, *Cell*, *PNAS*, *eLife*, *PLOS PACE*, and *NIH R01* figures on exact physical millimeter grids (`5–7 pt` locked typography) with live links to `pStash` plasmids, `FlowCyto` gating plots, `SigCurve` dose-response curves, and `Pixelogy` calibrated blots/microscopy — zero manual re-alignment when upstream data changes.
- **Legally Bulletproof Open Bio-Icons + Exact Parametric Biology:** Fail-closed SPDX & trademark firewall (`0%` CC-BY-NC, CC-BY-SA, GPL/LGPL, or branded hardware logos) across **5 native-SVG open sources** (NIH NIAID BioArt, Reactome v99, Health Icons, SciDraw, firewall-filtered Bioicons) with a 4-tier Oklab style harmonizer, natural-hue preservation, dark-slide monochrome inversion, automatic CC-BY 3.0/4.0 attribution ledgers, and 1-click **Zero-Attribution (PD/CC0 Only) Mode** — paired with exact mathematical bio-primitives (curvature-adaptive lipid bilayers with receptor docking, 130° B-DNA, `SigCurve`-bound microplates, SBGN pathway connectors).
- **Deterministic "Reviewer #2" Pre-Submission Auditor (`FIG-001`–`FIG-015`):** Audits scaled print font sizes, missing glyphs, raster DPI, Viénot/Brettel colorblind legibility, red/green adjacencies, text overlaps, panel label casing/sequence, hairline strokes, microscopy scale bars, attribution completeness, and PLOS-PACE 10 MB TIFF budgets before submission.
- **Vetted-Vector MCP AI Workflow (Zero Hallucinated Pixels):** One pure-Rust CLI & MCP server (`figsmith`, wrapped by the `< 15 KB` `@figsmith/cli` npm launcher) exposes grounded tools so Claude, Codex, Gemini, Cursor, or local Ollama compose 100% editable vector figures strictly from vetted icons, parametric primitives, and linked panels behind a 3-tier Air-Gapped Privacy Shield.

---

## V1.0 Scope

### 3 Studio Modes
1. **Manuscript Plate:** Exact journal column widths (`nature-1col` `89 mm`, `nature-2col` `183 mm`, `science-1col` `57 mm`, `science-compact-1col` `55 mm`, `science-2col` `121 mm`, `science-3col` `184 mm`, `cell-1col` `85 mm`, `cell-2col` `174 mm`, `pnas`, `elife`, `plos-pace`, `nih-r01`, `biorxiv`), calibrated scale bars, and live BioSuite linked panels.
2. **Pathway & Mechanism:** Curvature-adaptive lipid bilayers with transmembrane receptor docking (`extracellular` / `membrane_mid` / `intracellular` raycast anchor ports), 130° major/minor-groove B-DNA helices, SBGN pathway connectors, and 1-click journal themes (`FigSmith Editorial`, `Okabe-Ito CVD-Safe`, `Nature Pastel`, `Monochrome Slate`, `Dark Presentation`, `Original Artist`).
3. **Workflow & Graphical Abstract:** 6–384-well `SigCurve`-bound microplates, `cell-graphical-abstract` (`1200×1200 px`) and `elsevier-graphical-abstract` (`1328×531 px`) presets, and curated starter `.figsmith` templates.

### Dual File Formats & Publication Exports
- **`.figsmith`:** Plain-text canonical sorted-key UTF-8 JSON (Git-diffable; single label edits touch `<= 3` lines).
- **`.figsmithz`:** Self-contained portable ZIP bundle (`scene.figsmith` + embedded icons, assets, and previews).
- **Exports:** Clean named-layer vector `.svg` (`data-name` + `inkscape:groupmode="layer"` for Illustrator, Artcraft, Inkscape & Affinity), editable Type-42 text `.pdf` (pure-Rust `usvg 0.51` → `krilla 0.8.2`, zero `krilla-svg`/`memmap2`), and PLOS-PACE flat RGB8 LZW `.tif` / high-DPI `.png` rendered with two unmodified SIL OFL-1.1 fonts (`Arimo` + `STIX Two Math`). See [Illustrator / Artcraft / Inkscape Two-Way Interop](docs/INTEROP_ILLUSTRATOR_ARTCRAFT.md).

### Open Bio-Icon Corpus & Legal Firewall
- **Verified V1.0 Ingestion Batch (`1,206` normalized icons across all 5 native-SVG sources, `0` `.pptx`/LibreOffice dependencies):**
  - **Core Hero Pack (`corpus/packs/pack-core-hero.fspack`):** **`900` icons · `2.80 MB`** (`<= 6.5 MB` budget), `ruzstd 0.9.1` roundtrip + SHA-256 verified, `2,312` ontology & wet-lab synonym terms (`Treg`, `Cas9`, `LNP`, `AAV`, `96-well`, plus hidden brand-to-generic search aliases).
  - **Strict Provenance Splits:** NIH NIAID BioArt Collection 1 (`US-Gov-PD`) strictly separated from Collection 2 Human Reference Atlas (`CC-BY-4.0`); Health Icons (`CC0-1.0`); `CC-BY-3.0` assets emit non-dismissible attribution warnings; append-only `modifications_history` array per CC-BY 4.0 §3(a)(1)(B).
  - **Untrusted SVG Security Firewall (`crates/figsmith-svg`):** Pure-Rust pre-pass blocking XXE/DTDs (while permitting entity-free W3C SVG DOCTYPE), `<script>`/`<foreignObject>`/`<animate*>`, CSS comment/escape XSS, multi-`url()` & `<style>` SSRF, embedded rasters, and pure-SVG `<use>` Billion-Laughs bombs (`2^30` rejected in `< 1 ms`).

---

## Architecture & Workspace Layout

- `crates/figsmith-svg` — Security firewall, SPDX/trademark data table (`data/trademark_denylist.toml`), 4-tier Oklab style normalizer, opaque-pixel raycast anchor ports, and semantic attribution formatter.
- `crates/figsmith-bio` — Pure-Rust parametric biological geometry (`kurbo 0.13`: lipid bilayers + receptor docking, B-DNA, microplates, SBGN connectors).
- `crates/figsmith-core` — Canonical `FigSmithDocV1` AST (`.figsmith`/`.figsmithz`), `rstar 0.14` spatial index, Reviewer #2 `FIG-001`–`FIG-015` auditor, and `ruzstd 0.9.1` `.fspack` loader.
- `crates/figsmith-pdf` — Lean internal `usvg 0.51` → `krilla 0.8.2` PDF bridge (WASM-clean, zero `memmap2`).
- `crates/figsmith-export` — Clean SVG, Type-42 PDF, and PLOS-PACE TIFF/PNG exporters using unmodified `assets/fonts/` (`Arimo` + `STIX Two Math`).
- `crates/figsmith-wasm` — Dedicated Web Worker WASM bindings for Browser Web Studio.
- `crates/figsmith-cli` — Authoritative pure-Rust CLI, headless HPC renderer, and MCP server (`:47861` / `:47862` fallback).
- `crates/figsmith-ingest` — Offline native-SVG corpus normalizer, `.fspack` bundler, and split-backdrop QA contact-sheet generator.
- `apps/desktop/src-tauri` — Mac-first + Windows/Linux Tauri v2 desktop shell (unsigned-safe V1.0 bundle with zero `.appex`, runtime-gated `macos-promotion-120hz` for `macOS < 26`, lazy `NSPasteboard`, `:47861` loopback bridge).
- `apps/web` — React 19 + Tailwind CSS v4 Hybrid Tri-Layer Canvas Web Studio.
- `packages/cli` — Zero-logic `< 15 KB` `@figsmith/cli` npm wrapper delegating to the native Rust `figsmith` binary.
- `packaging/homebrew/figsmith.rb` — Homebrew Cask formula for macOS Universal `.dmg` releases.

---

## Quick Start

### Install (Tagged Releases)
- **macOS (Apple Silicon & Intel Universal):** Download `FigSmith-macOS.dmg` from [GitHub Releases](https://github.com/jameshyojaelee/FigSmith/releases) or install via Homebrew Cask (`packaging/homebrew/figsmith.rb`). On unsigned open-source builds, allow once via **System Settings → Privacy & Security → Open Anyway** or `xattr -cr /Applications/FigSmith.app`.
- **Windows (x64 / ARM64):** `FigSmith-Windows-x64-Setup.exe` / `.msi` (and ARM64 builds) from [GitHub Releases](https://github.com/jameshyojaelee/FigSmith/releases).
- **Linux (x64 / ARM64) & HPC:** `.deb`, `.AppImage`, `.rpm`, or static musl zero-GUI CLI (`figsmith-hpc-linux-x64.tar.gz` / `arm64`).
- **Browser Web Studio:** Launches locally in Chrome, Safari, Firefox, or Edge via GitHub Pages (pure-Rust WASM, zero data uploads).

### Local Development & Verification

```bash
# Rust workspace checks & two-tier license firewall (0% MPL/GPL/LGPL in root)
CARGO_BUILD_JOBS=4 cargo test --workspace
CARGO_BUILD_JOBS=4 cargo clippy --workspace --all-targets -- -D warnings
cargo deny check licenses bans sources
cargo deny --manifest-path apps/desktop/src-tauri/Cargo.toml check licenses bans sources

# Verify @figsmith/cli zero-logic npm wrapper & <15 KB gate
node --test packages/cli/test/*.test.mjs

# Build WASM + Web Studio
npm ci && npm run build && npm run typecheck
```

---

## Planned Roadmap (Not Yet Shipped in V1.0)

- **V1.1:** Apple-notarized macOS Quick Look & Spotlight `.appex` extensions (strictly gated on Apple notarization per Ruling R-08), Servier 49-kit `.pptx` DrawingML extractor, DBCLS TogoTV & PhyloPic v2 packs, editable `.pptx` (`asvg:svgBlip`) export, and opt-in `moxcms` ICC CMYK print mode.
- **V2.0:** Local pure-Rust `crates/figsmith-pdb` mmCIF/AlphaFold toon vectorizer + offline `.fsbio` protein skeletons, Git-backed R0→R1 reviewer response visual diff PDF, SwissBioPics proteomics organelle heatmaps, and 7 pt → 18 pt slide/poster auto-reflow.

---

## Documentation

- [Architecture & Research Masterplan](docs/ARCHITECTURE_AND_RESEARCH_MASTERPLAN.md)
- [User Guide](docs/USER_GUIDE.md) · [Illustrator / Artcraft / Inkscape Interop](docs/INTEROP_ILLUSTRATOR_ARTCRAFT.md) · [BioSuite Interop](docs/BIOSUITE_INTEROP.md) · [Agent Integration](docs/AGENT_INTEGRATION.md)
- [SVG Style Contract & Security Firewall](docs/SVG_STYLE_CONTRACT.md)
- [Adversarial Audit & Binding Rulings (`R-01`–`R-18`)](docs/research/06-adversarial-critique.md)
- [Third-Party Notices](THIRD_PARTY_NOTICES.md) · [`llms.txt`](llms.txt)

---

<sub><strong>License:</strong> MIT (core workspace: `0%` GPL, LGPL, AGPL, MPL-2.0, CC-BY-NC, CC-BY-SA). All third-party product names are trademarks of their respective owners. FigSmith is an independent open-source project and is not affiliated with or endorsed by any commercial vendor.</sub>
