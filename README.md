<div align="center">
  <img src="assets/brand/figsmith-app-icon.svg" alt="FigSmith" width="88" height="88" />
  <h1>FigSmith</h1>
  <p>Free, open-source software for drawing biological figures and animations.<br/>
  Runs on your computer, in a browser, or from the command line.</p>

  <p>
    <a href="https://jameshyojaelee.github.io/FigSmith/download/"><img src="assets/btn-download.svg" alt="Download Desktop" height="40" /></a>&nbsp;&nbsp;
    <a href="https://jameshyojaelee.github.io/FigSmith/"><img src="assets/btn-web.svg" alt="Launch Web Studio" height="40" /></a>&nbsp;&nbsp;
    <a href="https://jameshyojaelee.github.io/FigSmith/showcase/"><img src="assets/btn-showcase.svg" alt="Interactive Showcase" height="40" /></a>&nbsp;&nbsp;
    <a href="#quick-start"><img src="assets/btn-cli.svg" alt="CLI &amp; MCP Setup" height="40" /></a>
  </p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-C85A3A?style=flat-square&labelColor=201E1B" alt="MIT License" /></a>
    <a href="https://github.com/jameshyojaelee/FigSmith/actions/workflows/ci.yml"><img src="https://github.com/jameshyojaelee/FigSmith/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
    <a href="https://github.com/jameshyojaelee/FigSmith/releases"><img src="https://img.shields.io/github/v/release/jameshyojaelee/FigSmith?style=flat-square&labelColor=201E1B" alt="Latest release" /></a>
  </p>

  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/figsmith-commercial-poster.png" />
    <img src="assets/figsmith-commercial.webp" alt="FigSmith demo showing biological schematics, the illustration library, journal layouts, the AI copilot, animation tools and the pre-submission check." width="100%" />
  </picture>
</div>

## What you can do

- Draw with 77,020 license-checked illustrations: 75,128 flat and 1,892 shaded 3D-style. They cover biology, anatomy, lab equipment and 40,000 exact 2D chemical structures.
- Start from one of 95 templates, or generate lipid bilayers, B-DNA, 3D protein projections, data plots and microplates.
- Lay out panels in millimeters with 16 journal presets, including *Nature*, *Science*, *Cell*, *PNAS*, *eLife*, PLOS and NIH R01.
- Check a figure before you submit it. The "Reviewer #2" audit looks at printed font size, colorblind legibility, overlapping text, scale bars, image resolution and required credits.
- Animate a figure for a talk or video abstract and export it as MP4, WebP, GIF or WebM.
- Export editable PDF, layered SVG for Illustrator or Inkscape, 600 DPI PNG, or TIFF for PLOS. Project files are plain JSON, so they work with Git.

Turn on the CC0/public domain filter if you only want illustrations that need no attribution. FigSmith also takes linked panels from [pStash](https://github.com/jameshyojaelee/pStash), [FlowCyto](https://github.com/jameshyojaelee/FlowCyto), [SigCurve](https://github.com/jameshyojaelee/SigCurve) and [Pixelogy](https://github.com/jameshyojaelee/Pixelogy). It is part of [Open Science Infra](https://openscienceinfra.com).

<a id="quick-start"></a>
## Quick start

Open the [web studio](https://jameshyojaelee.github.io/FigSmith/) with no install (your figures are not uploaded), or download the desktop app:

- macOS: [Apple Silicon](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-macOS-arm64.dmg) or [Intel](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-macOS-x64.dmg)
- Windows: [x64 installer](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-Windows-x64-Setup.exe)
- Linux: [.deb](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-Linux-x64.deb) or [.AppImage](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/FigSmith-Linux-x64.AppImage)
- Linux clusters: [static command-line build](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/figsmith-hpc-linux-x64.tar.gz)

If macOS blocks an unsigned build, allow it in Privacy & Security or run `xattr -cr /Applications/FigSmith.app`. ARM64 and other installers are on the [releases page](https://github.com/jameshyojaelee/FigSmith/releases).

### Command line and AI assistants

Use the cluster build above, or run `cargo build --release -p figsmith-cli` in a clone and add `target/release` to your `PATH`.

```bash
figsmith audit figure1.figsmith --json      # exits with code 4 on blocking problems
figsmith export figure1.figsmith --format pdf --out figure1.pdf

figsmith install-agent --host all --dry-run # preview AI client changes
figsmith install-agent --host all           # connect all supported AI clients
figsmith mcp stdio                          # or start the MCP server yourself
```

The MCP server gives your existing assistant 34 tools for building, checking and animating figures. FigSmith adds no AI charge of its own.

## Documentation

- Guides: [interactive showcase](https://jameshyojaelee.github.io/FigSmith/showcase/), [guide book](https://jameshyojaelee.github.io/FigSmith/guide/), [user guide](docs/USER_GUIDE.md), [field guide](docs/FIELD_GUIDE.md)
- Connecting tools: [AI assistants](docs/AGENT_INTEGRATION.md), [AI figure harness](docs/AI_FIGURE_HARNESS.md), [companion apps](docs/BIOSUITE_INTEROP.md), [Illustrator, Artcraft and Inkscape](docs/INTEROP_ILLUSTRATOR_ARTCRAFT.md)
- Reference: [file format](docs/SCENE_SCHEMA_V1.md), [SVG style](docs/SVG_STYLE_CONTRACT.md), [validation on public data](docs/PUBLIC_DATA_VALIDATION_REPORT.md), [`llms.txt`](llms.txt)

To run the Rust tests from a clone, use `CARGO_BUILD_JOBS=4 cargo test --workspace`.

## Citation

If you use FigSmith in your research, please cite it:

> Lee, J. H., & FigSmith Contributors. *FigSmith* [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25662923

This DOI covers all versions. To cite the exact version you used, take its DOI from the [Zenodo page](https://doi.org/10.5281/zenodo.25662923).

## License

[MIT](LICENSE). Some illustrations need attribution; see [third-party notices](THIRD_PARTY_NOTICES.md).

<sub>BioRender, Adobe Illustrator, Artcraft, Nature, Science, Cell and other third-party names are trademarks of their owners. FigSmith is independent and is not affiliated with or endorsed by any commercial vendor.</sub>
