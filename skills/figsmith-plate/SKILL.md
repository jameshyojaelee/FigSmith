---
name: figsmith-plate
description: Compose a FigSmith multi-panel journal plate from linked plots, images and schematics. Use for physical column widths, aligned axes, panel letters and strict manuscript builds.
---

# Multi-panel plates

Use `list_journal_presets` and the chosen document preset. These are FigSmith layout defaults. Check the submitted article's instructions separately.

| Preset | Width in mm | Bold letters |
| --- | --- | --- |
| `nature-1col` / `nature-2col` | 89 / 183 | a, b, c at 8 pt |
| `science-1col` / `science-2col` | 57 / 121 | A, B, C at 9 pt |
| `science-compact-1col` / `science-3col` | 55 / 184 | A, B, C at 9 pt |
| `cell-1col` / `cell-2col` | 85 / 174 | A, B, C at 12 pt |
| `plos-pace` | 132.1 | A, B, C at 10 pt |

For NEJM or Lancet, obtain the target width, height and lettering from the applicable brief. If absent from the installed registry, measure the output against the brief and identify any unmet requirement. Never invent a preset slug or silently substitute another journal.

## Stage the grid

Compute cell width as `(widthMm - 2 × marginMm - (cols - 1) × gapMm) / cols`. Apply the same calculation vertically. This two-slot `plate.json` gives 87.5 mm per cell and leaves both slots empty for binding.

```json
{"v":1,"macro":"compose_manuscript_plate","documentId":"fig1","rev":null,"preset":"nature-2col","heightMm":100,"marginMm":3,"gapMm":2,"target":{"format":"pdf","dpi":null},"zeroOnly":true,"content":{"kind":"plate","rows":1,"cols":2,"badgePt":null,"slots":[{"id":"a","content":{"kind":"empty"}},{"id":"b","content":{"kind":"empty"}}]}}
```

```sh
figsmith compose plate --input plate.json --out fig1.figsmith --json
```

Use unique slot IDs in reading order and `badgePt` null for defaults. Check the reported dimensions. Fill each slot with approved content in Studio. For granted sources use `link_biosuite_panel` and retain the selector, hash, aspect, calibration and upstream status. Keep the original pixels and units. A successful empty grid is only a draft.

Measure the inner plot spines in page coordinates. Match left spines down each column and baselines across each row, allowing for tick labels and legends. Adjust outer padding or the upstream plotting layout. Never stretch a data axis or crop labels to align boxes. Check letters, gutters and caption order at final size.

## Compile the accepted plate

```sh
figsmith render fig1.figsmith --format pdf,svg --strict-audit --prose manuscript.qmd --depfile build/figures.d --out-dir build --json
```

For PLOS PACE use `figsmith render fig1.figsmith --format tiff --dpi 600 --strict-audit --out-dir build --json` on the PLOS document. Check a white lossless TIFF and the 10,000,000-byte limit. Fail CI on nonzero exit. Verify the manifest and physical output before reporting panel order, size, sources and any remaining alignment exceptions.
