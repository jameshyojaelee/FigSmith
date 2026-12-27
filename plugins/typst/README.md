# FigSmith Typst Package (`plugins/typst`)

Embed deterministic, Reviewer #2-audited `.figsmith` scientific figures inside Typst manuscripts with `#figsmith-figure(...)`.

## Mode 1: Pre-Compiled SVG Sidecar (Recommended)

Compile your `.figsmith` figures alongside their source files using `figsmith render` (with `--watch` for live editing and `--prose` for `FIG-015` panel citation verification):

```bash
# One-shot build with Make/Ninja depfile + manuscript prose verification
figsmith render --format svg --strict-audit --depfile build/figures.d --prose manuscript.typ figures/

# Or incremental watch mode while writing in Typst
figsmith render --format svg --strict-audit --watch figures/
```

Then include figures in `manuscript.typ`:

```typst
#import "plugins/typst/lib.typ": figsmith-figure

As illustrated in the multiome atlas (Fig. 1a–d), joint RNA and ATAC profiling
maps cellular differentiation trajectories.

#figsmith-figure(
  "figures/v3_scspatial_multiome_atlas.figsmith",
  width: 100%,
  height: auto,
  out-dir: "build/figures",
  caption: [Single-cell joint RNA and ATAC multiome atlas (panels a–d).],
  format: "svg",
  strict: true,
) <fig-multiome>
```

When `out-dir` is omitted, `#figsmith-figure` resolves `figures/v3_scspatial_multiome_atlas.figsmith` to `figures/v3_scspatial_multiome_atlas.svg` alongside the source file. Passing `out-dir: "build/figures"` resolves it to `build/figures/v3_scspatial_multiome_atlas.svg` so it pairs directly with `figsmith render --out-dir build/figures` and `pixi run build-typst`.

## Mode 2: Optional Typst WASM Plugin (`figsmith_typst.wasm`)

For fully self-contained Typst builds without pre-compiled sidecars, load a compiled Typst WASM plugin implementing the `render_strict_svg(bytes) -> bytes` and `render_svg(bytes) -> bytes` exports:

```typst
#import "plugins/typst/lib.typ": figsmith-figure

#let fs-wasm = plugin("figsmith_typst.wasm")

#figsmith-figure(
  "figures/v3_aibio_generative_protein_design.figsmith",
  width: 100%,
  caption: [De novo protein binder design and validation (panels A–D).],
  format: "svg",
  strict: true,
  wasm-plugin: fs-wasm,
) <fig-protein>
```

### Building the Optional WASM Plugin

Typst plugins use Typst's `wasm-minimal-protocol` ABI (raw `bytes -> bytes` exports) rather than the JS/browser `wasm-bindgen` ABI used by `crates/figsmith-wasm`. To enable Mode 2, compile a thin `wasm-minimal-protocol` wrapper crate around `figsmith-core` + `figsmith-export` for `wasm32-unknown-unknown` exporting `render_strict_svg(bytes) -> bytes` and `render_svg(bytes) -> bytes`:

```bash
rustup target add wasm32-unknown-unknown
# Build your thin `wasm-minimal-protocol` wrapper crate (not `figsmith-wasm`, which targets wasm-bindgen):
cargo build --release --target wasm32-unknown-unknown --manifest-path path/to/figsmith-typst-plugin/Cargo.toml
```

Place the resulting `figsmith_typst.wasm` next to your `.typ` manuscript (or pass its relative path to `plugin(...)`).

## API Summary

- `#figsmith-figure(path, width: auto, height: auto, caption: none, format: "svg", out-dir: none, strict: true, wasm-plugin: none, source-bytes: none, alt: none, placement: none, supplement: auto)`
- `#figsmith-image(path, width: auto, height: auto, format: "svg", out-dir: none, strict: true, alt: none, wasm-plugin: none, source-bytes: none)`
- `#figsmith-sidecar-path(path, format: "svg", out-dir: none)`
- `#figsmith-wasm-bytes(source-bytes, wasm-plugin, format: "svg", strict: true)`
