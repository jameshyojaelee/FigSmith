<div align="center">
  <img src="assets/brand/figsmith-app-icon.svg" alt="FigSmith" width="88" height="88" />
  <h1>FigSmith</h1>
  <p><strong>Local-first, MIT-licensed biological figure &amp; scientific animation studio.</strong><br/>
  One pure-Rust engine across Desktop, Browser Web Studio (WASM), and static HPC CLI — part of <a href="https://openscienceinfra.com"><strong>Open Science Infra</strong></a>.</p>

  <p>
    <a href="https://jameshyojaelee.github.io/FigSmith/download/"><img src="assets/btn-download.svg" alt="Download Desktop" height="40" /></a>&nbsp;&nbsp;
    <a href="https://jameshyojaelee.github.io/FigSmith/"><img src="assets/btn-web.svg" alt="Launch Web Studio" height="40" /></a>&nbsp;&nbsp;
    <a href="#quick-start"><img src="assets/btn-cli.svg" alt="CLI &amp; MCP Setup" height="40" /></a>
  </p>
  <p>
    <sub><a href="https://jameshyojaelee.github.io/FigSmith/guide/"><strong>Read the Offline Guide Book →</strong></a> (8 Chapters · Mathematical Bio-Primitives · Reviewer #2 · 34 MCP Tools · 1-Page Printable Cheat Sheet)</sub>
  </p>

  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/figsmith-commercial-poster.png" />
    <img src="assets/figsmith-commercial.webp" alt="FigSmith commercial: local-first MIT biological figure and scientific animation studio with 57,020 illustrations, Editorial Flat and Studio 3D styles, 16 journal layout presets, bring-your-own AI Copilot with 34 local MCP tools, and Reviewer #2 preflight." width="100%" />
  </picture>

  <p>
    <sub><strong>44 s Film</strong> — Biological schematics &amp; 130° B-DNA → 57,020 illustrations &amp; 52 templates (Editorial Flat + Studio 3D) → 16 journal presets &amp; Okabe-Ito CVD preview → Bring-your-own AI Copilot (34 MCP tools) + Motion Studio animated Nature plates → Reviewer #2 preflight &amp; Type-42 PDF · Part of <a href="https://openscienceinfra.com"><strong>Open Science Infra</strong></a></sub><br/>
    <sub>Direct download: <a href="https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-macOS-arm64.dmg"><strong>macOS Apple Silicon (.dmg)</strong></a> · <a href="https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-macOS-x64.dmg"><strong>macOS Intel (.dmg)</strong></a> · <a href="https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-Windows-x64-Setup.exe"><strong>Windows (.exe)</strong></a> · <a href="https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-Linux-x64.deb"><strong>Linux (.deb)</strong></a> / <a href="https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-Linux-x64.AppImage"><strong>.AppImage</strong></a> · <a href="https://github.com/jameshyojaelee/FigSmith/releases/latest/download/figsmith-hpc-linux-x64.tar.gz"><strong>HPC CLI</strong></a> · <a href="https://github.com/jameshyojaelee/FigSmith/releases">All releases</a></sub>
  </p>

  <p>
    <img src="https://img.shields.io/badge/license-MIT-C85A3A?style=flat-square&labelColor=201E1B" alt="MIT License" />
    <img src="https://img.shields.io/badge/copyleft-0%25%20GPL%2FLGPL%2FNC%2FSA-3E6B8E?style=flat-square&labelColor=201E1B" alt="Zero GPL, LGPL, NC, or SA" />
    <img src="https://img.shields.io/badge/Library-57%2C020%20Icons%20%C2%B7%2052%20Templates-C85A3A?style=flat-square&labelColor=201E1B" alt="57,020 Icons and 52 Templates" />
    <img src="https://img.shields.io/badge/AI%20%26%20Motion-34%20MCP%20Tools%20%C2%B7%20Motion%20Studio-3E6B8E?style=flat-square&labelColor=201E1B" alt="34 MCP Tools and Motion Studio" />
    <img src="https://img.shields.io/badge/Stack-Rust%20%C2%B7%20Desktop%20%C2%B7%20WASM%20%C2%B7%20CLI-C85A3A?style=flat-square&labelColor=201E1B" alt="Rust Desktop WASM CLI" />
  </p>
</div>

---

## Why FigSmith

- **Exact journal plates &amp; dual-style biology:** 16 physical-mm journal presets (*Nature*, *Science*, *Cell*, *PNAS*, *eLife*, *PLOS PACE*, *NIH R01*), **57,020** license-audited illustrations (**55,128 Editorial Flat** spanning biology, anatomy, biophysics &amp; 40,000 exact 2D chemistry/metabolite/drug/lipid/polymer structures + **1,892 Studio 3D**), **52** templates (including 4 animated *Nature* Motion Studio showcases), mathematical lipid bilayers / 130° B-DNA / microplates, and 1-click **CC0/PD Zero-Attribution Mode**.
- **Bring your own AI subscription — figures &amp; scientific animations (`$0` AI markup):** Connect your existing `Claude Code`, `Codex CLI`, `Gemini CLI`, or `Local Ollama` over loopback `:47861/mcp` (**34** grounded vector &amp; motion tools, 3-tier Privacy Shield) to generate editable figures and paper-launch / video-abstract animations (`MP4`, `WebP`, `GIF`, `WebM`) locally, plus 4 zero-AI offline auto-animate recipes.
- **Deterministic "Reviewer #2" pre-submission audit (`FIG-001`–`FIG-015`):** Checks scaled print font sizes, colorblind legibility (Viénot/Brettel), red/green adjacency, text collisions, calibrated scale bars, raster DPI, and mandatory CC-BY attribution before submission.
- **Open Git-diffable files &amp; BioSuite interop:** Plain JSON `.figsmith`, portable `.figsmithz`, clean named-layer SVG (Illustrator / Artcraft / Inkscape), editable Type-42 PDF, 600 DPI PNG, and PLOS-PACE TIFF — with live panel links to [`pStash`](https://github.com/jameshyojaelee/pStash) (`:47821`), [`FlowCyto`](https://github.com/jameshyojaelee/FlowCyto) (`:47831`), [`SigCurve`](https://github.com/jameshyojaelee/SigCurve) (`:47841`), and [`Pixelogy`](https://github.com/jameshyojaelee/Pixelogy) (`:47851`).

<a id="quick-start"></a>
## Quick Start

Install Desktop from the **[Download Page](https://jameshyojaelee.github.io/FigSmith/download/)** *(unsigned macOS builds: allow once in Privacy &amp; Security or run `xattr -cr /Applications/FigSmith.app`)*, launch **[Web Studio](https://jameshyojaelee.github.io/FigSmith/)** in any browser, or run the CLI &amp; MCP server locally:

```bash
# Auto-configure local MCP (34 tools + live :47861 canvas sync) for Claude, Codex, Gemini, Cursor & Ollama
npx @figsmith/cli install-agent --host all --dry-run && npx @figsmith/cli install-agent --host all

# Headless preflight audit (exit code 4 on blocking issues) & publication export
figsmith audit figure1.figsmith --json
figsmith export figure1.figsmith --format pdf --out figure1.pdf

# Start stdio MCP server directly
figsmith mcp stdio
```

<details>
<summary><strong>Build from source &amp; workspace layout</strong></summary>

```bash
CARGO_BUILD_JOBS=4 cargo test --workspace
CARGO_BUILD_JOBS=4 cargo clippy --workspace --all-targets -- -D warnings
cargo deny check licenses bans sources
cargo deny --manifest-path apps/desktop/src-tauri/Cargo.toml check licenses bans sources
npm ci && npm run build && npm run typecheck && node --test packages/cli/test/*.test.mjs
```

- `crates/figsmith-{svg,bio,core,pdf,export,wasm,cli,ingest}` — Security firewall, Oklab harmonizer, parametric biology, canonical `.figsmith` + motion AST, Reviewer #2, Type-42 PDF/SVG/TIFF export, WASM worker, and CLI/MCP server.
- `apps/desktop/src-tauri` &amp; `apps/web` — Tauri v2 desktop shell (`:47861` loopback bridge, ffmpeg motion export) and React 19 / Canvas2D studio.
- `packages/cli` &amp; `packaging/homebrew/figsmith.rb` — `< 15 KB` `@figsmith/cli` launcher and macOS Homebrew Cask.

</details>

## Documentation

- **[Interactive Offline Guide Book](https://jameshyojaelee.github.io/FigSmith/guide/)** · [Field Guide](docs/FIELD_GUIDE.md) · [User Guide](docs/USER_GUIDE.md) · [Agent &amp; MCP Integration](docs/AGENT_INTEGRATION.md) · [BioSuite Interop](docs/BIOSUITE_INTEROP.md) · [Illustrator / Artcraft / Inkscape Interop](docs/INTEROP_ILLUSTRATOR_ARTCRAFT.md)
- [Scene Schema v1](docs/SCENE_SCHEMA_V1.md) · [SVG Style Contract](docs/SVG_STYLE_CONTRACT.md) · [AI Figure Harness](docs/AI_FIGURE_HARNESS.md) · [Public Data Validation Report](docs/PUBLIC_DATA_VALIDATION_REPORT.md)
- [Third-Party Notices](THIRD_PARTY_NOTICES.md) · [`llms.txt`](llms.txt)

---

<sub><strong>License:</strong> <a href="LICENSE">MIT License</a> (`0%` GPL, LGPL, AGPL, MPL-2.0, CC-BY-NC, or CC-BY-SA in core crates).</sub><br/>
<sub><strong>Trademark Notice:</strong> BioRender, Adobe Illustrator, Artcraft, Nature, Science, Cell, and all third-party tool/vendor names are trademarks of their respective owners; FigSmith is an independent open-source project and is not affiliated with or endorsed by any commercial vendor.</sub>
