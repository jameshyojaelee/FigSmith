<div align="center">
  <img src="assets/brand/figsmith-app-icon.svg" alt="FigSmith" width="88" height="88" />
  <h1>FigSmith</h1>
  <p>Free, open-source software for drawing biological figures and animations.<br/>
  Runs on your computer, in a browser, or from the command line.</p>

  <p>
    <a href="https://jameshyojaelee.github.io/FigSmith/download/"><img src="assets/btn-download.svg" alt="Download Desktop" height="40" /></a>&nbsp;&nbsp;
    <a href="https://jameshyojaelee.github.io/FigSmith/"><img src="assets/btn-web.svg" alt="Launch Web Studio" height="40" /></a>&nbsp;&nbsp;
    <a href="https://jameshyojaelee.github.io/FigSmith/guide/"><img src="assets/btn-guide.svg" alt="Interactive Guide Book" height="40" /></a>&nbsp;&nbsp;
    <a href="https://jameshyojaelee.github.io/FigSmith/showcase/"><img src="assets/btn-showcase.svg" alt="Interactive Showcase" height="40" /></a>&nbsp;&nbsp;
    <a href="#quick-start"><img src="assets/btn-cli.svg" alt="CLI &amp; MCP Setup" height="40" /></a>
  </p>
  <p>
    <sub><strong>macOS (skips Gatekeeper warning):</strong> <code>curl -fsSL https://jameshyojaelee.github.io/FigSmith/install.sh | sh</code> · Downloaded the <code>.dmg</code>? Drag to Applications, then run <code>xattr -cr /Applications/FigSmith.app</code>.</sub>
  </p>
  <p>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-C85A3A?style=flat-square&labelColor=201E1B" alt="MIT License" /></a>
    <a href="https://github.com/jameshyojaelee/FigSmith/actions/workflows/ci.yml"><img src="https://github.com/jameshyojaelee/FigSmith/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
    <a href="https://github.com/jameshyojaelee/FigSmith/releases"><img src="https://img.shields.io/github/v/release/jameshyojaelee/FigSmith?style=flat-square&labelColor=201E1B" alt="Latest release" /></a>
  </p>

  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="assets/figsmith-commercial-poster.png" />
    <img src="assets/figsmith-commercial.webp" alt="FigSmith demo: 76,934 illustrations, membranes, DNA and proteins drawn from parameters, 18 journal and card presets, the Reviewer #2 check going from 50 to 100, Motion Studio, and 38 local MCP tools." width="100%" />
  </picture>
</div>

## What you can do

- Draw with 76,934 deduplicated web illustrations (56,934 hero + 20,000 V3; 83,341 entries across 8 `.fspack` archives; 75,042 flat and 1,892 shaded 3D-style; 100% explicit `license_url`, 0 trademark/logo leaks, 0 disallowed licenses). They cover biology, anatomy, lab equipment, and 41,000 chemistry records: 39,400 RDKit-depicted IUPAC 2006 organic/biochemical SMILES structures (100.0% valid SMILES, strict CIP `R`/`S` & `E`/`Z`, Fixed-H constitutional & IUPAC GR-2.1.2 explicit heteroatom H, 0 duplicates) plus 1,600 typed inorganic/coordination schematics (including 120 18-π metalloporphyrins).
- Start from one of 95 templates, or generate lipid bilayers, B-DNA, 3D protein projections, data plots and microplates.
- Lay out panels in millimeters with 18 journal and card presets, including *Nature*, *Science*, *Cell*, *PNAS*, *eLife*, PLOS, NIH R01, `card-16x10`, and `card-4x5`.
- Check a figure before you submit it. The "Reviewer #2" audit (`FIG-001`–`FIG-015`) looks at printed font size, colorblind legibility, overlapping text, scale bars, image resolution, whole-panel exact & D4 near-duplicate screening (`FIG-013`), and required credits.
- Animate a figure for a talk or video abstract and export it as MP4, WebP, GIF or WebM.
- Export editable PDF, layered SVG for Illustrator or Inkscape, 600 DPI PNG, or TIFF for PLOS. Project files are plain JSON, so they work with Git.

Turn on the CC0/public domain filter if you only want illustrations that need no attribution. FigSmith also takes linked panels from [pStash](https://github.com/jameshyojaelee/pStash), [FlowCyto](https://github.com/jameshyojaelee/FlowCyto), [SigCurve](https://github.com/jameshyojaelee/SigCurve) and [Pixelogy](https://github.com/jameshyojaelee/Pixelogy).

<a id="quick-start"></a>
## Command line and AI assistants

Grab the [static Linux cluster build](https://github.com/jameshyojaelee/FigSmith/releases/latest/download/figsmith-hpc-linux-x64.tar.gz), or run `cargo build --release -p figsmith-cli` in a clone and add `target/release` to your `PATH`.

```bash
figsmith audit figure1.figsmith --json      # exits with code 4 on blocking problems
figsmith export figure1.figsmith --format pdf --out figure1.pdf

figsmith install-agent --host all --dry-run # preview AI client changes
figsmith install-agent --host all           # connect all supported AI clients
figsmith mcp stdio                          # or start the MCP server yourself
```

The MCP server gives your existing assistant 38 tools (`29` V1 static + `6` Motion Studio + `3` V4 authoring: `add_data_plot`, `add_protein`, `add_vector_path`) for building, checking and animating figures. FigSmith adds no AI charge of its own.

## Documentation

- Guides: [interactive showcase](https://jameshyojaelee.github.io/FigSmith/showcase/), [guide book](https://jameshyojaelee.github.io/FigSmith/guide/), [user guide](docs/USER_GUIDE.md), [field guide](docs/FIELD_GUIDE.md)
- Connecting tools: [AI assistants](docs/AGENT_INTEGRATION.md), [AI figure harness](docs/AI_FIGURE_HARNESS.md), [companion apps](docs/BIOSUITE_INTEROP.md), [Illustrator, Artcraft and Inkscape](docs/INTEROP_ILLUSTRATOR_ARTCRAFT.md)
- Reference: [file format](docs/SCENE_SCHEMA_V1.md), [SVG style](docs/SVG_STYLE_CONTRACT.md), [validation on public data](docs/PUBLIC_DATA_VALIDATION_REPORT.md), [`llms.txt`](docs/llms.txt)

To run the Rust tests from a clone, use `CARGO_BUILD_JOBS=4 cargo test --workspace`.

## Citation

If you use FigSmith in your research, please cite it:

> Lee, J. H., & FigSmith Contributors. *FigSmith* [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25662923

This DOI covers all versions. To cite the exact version you used, take its DOI from the [Zenodo page](https://doi.org/10.5281/zenodo.25662923).

## License

[MIT](LICENSE). Some illustrations need attribution; see [third-party notices](docs/THIRD_PARTY_NOTICES.md).

<sub>BioRender, Adobe Illustrator, Artcraft, Nature, Science, Cell and other third-party names are trademarks of their owners. FigSmith is independent and is not affiliated with or endorsed by any commercial vendor.</sub>
