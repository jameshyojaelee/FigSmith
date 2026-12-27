# FigSmith Quarto Extension (`plugins/quarto`)

Compile `.figsmith` and `.figsmithz` biological schematics directly inside Quarto (`.qmd`) manuscripts with Reviewer #2 pre-submission auditing and content-addressed SHA-256 caching.

## Features

- **Format-aware vector compilation**: Automatically emits vector **PDF** for LaTeX / PDF / Beamer / Typst targets and crisp **SVG** for HTML / RevealJS / EPUB targets.
- **Reviewer #2 strict gate**: Runs `figsmith render --strict-audit` by default so failing typography, contrast, clipping, or panel-reference checks fail the manuscript build early (exit code `4`).
- **Content-addressed caching**: Caches rendered artifacts in `.figsmith-cache/<stem>-<sha256>.<ext>` (already ignored by `figsmith git-init`). Unchanged figures rebuild in milliseconds.
- **Metadata propagation**: Propagates the `.figsmith` `title` into `fig-alt` / caption defaults (never overwriting author-provided captions) and annotates `data-figsmith-panels` and `data-figsmith-sha256`.

## Installation

Copy this directory into your Quarto project's `_extensions/figsmith/` folder (or install from the FigSmith repository):

```bash
mkdir -p _extensions/figsmith
cp plugins/quarto/_extension.yml plugins/quarto/figsmith.lua _extensions/figsmith/
```

Ensure `figsmith` is on your `PATH` (or set the host environment variable `FIGSMITH_BIN`; document YAML `figsmith.binary` overrides are intentionally ignored for security).

## Usage

Enable the filter in `_quarto.yml` or document front matter:

```yaml
---
title: "Single-Cell Multiome Atlas"
format:
  html: default
  pdf: default
filters:
  - figsmith
figsmith:
  strict-audit: true
  cache-dir: .figsmith-cache
  # packs:
  #   - corpus/packs/pack-core-hero.fspack
---

As shown in our multiome atlas (Fig. 1a–d), joint RNA and ATAC profiling
resolves lineage trajectories across tissue compartments.

![Single-cell joint RNA and ATAC multiome atlas.](figures/v3_scspatial_multiome_atlas.figsmith){#fig-atlas width="100%"}
```

Per-figure overrides are supported via image attributes:

```markdown
![Protein binder design.](figures/v3_aibio_generative_protein_design.figsmith){format="svg" strict-audit="true"}
```

## Manuscript Prose Panel Verification (`FIG-015`)

Pair the Quarto filter with `figsmith render --prose` in CI or a Makefile to verify that every `(Fig. 1a–d)` citation in your `.qmd` manuscript matches actual panel badges in your `.figsmith` figures:

```bash
figsmith render --format pdf,svg --strict-audit --prose manuscript.qmd --depfile build/figures.d --out-dir build/figures figures/
```
