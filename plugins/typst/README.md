# FigSmith Typst Package (`plugins/typst`)

Embed deterministic, Reviewer #2-audited `.figsmith` scientific figures inside Typst manuscripts with `#figsmith-figure(...)`.

## Pre-Compiled Vector SVG / PDF Workflow

Compile your `.figsmith` figures into `build/figures` using `figsmith render` (with `--strict-audit` for Reviewer #2 gating, `--depfile` for Make/Ninja tracking, `--prose` for `FIG-015` panel citation verification, or `--watch` for live editing):

```bash
# One-shot build into build/figures with Make/Ninja depfile + manuscript prose verification
figsmith render --format svg --strict-audit --out-dir build/figures --depfile build/figures.d --prose manuscript.typ figures/

# Or incremental watch mode while writing in Typst
figsmith render --format svg --strict-audit --out-dir build/figures --watch figures/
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

When `out-dir` is omitted (matching `figsmith render --format svg --strict-audit figures/` without `--out-dir`), `#figsmith-figure` resolves `figures/v3_scspatial_multiome_atlas.figsmith` to `figures/v3_scspatial_multiome_atlas.svg` beside the source file. Passing `out-dir: "build/figures"` resolves it to `build/figures/v3_scspatial_multiome_atlas.svg` so it pairs directly with `figsmith render --out-dir build/figures` and `pixi run build-typst`.

## API Summary

- `#figsmith-figure(path, width: auto, height: auto, caption: none, format: "svg", out-dir: none, strict: true, alt: none, placement: none, supplement: auto)`
- `#figsmith-image(path, width: auto, height: auto, format: "svg", out-dir: none, strict: true, alt: none)`
- `#figsmith-sidecar-path(path, format: "svg", out-dir: none)`
