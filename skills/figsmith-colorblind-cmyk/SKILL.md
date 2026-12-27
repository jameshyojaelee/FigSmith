---
name: figsmith-colorblind-cmyk
description: Review FigSmith figures for color vision deficiencies, WCAG AA text contrast, editorial salience and CMYK press gamut. Use for palette changes, simulated proofs and print export.
---

# Accessible color and print proofing

Record category meanings and swatches before editing. Protect quantitative scales, microscopy channels, model confidence colors, linked panels and invariant controls. Preserve category identity across all panels and legends.

## Recolor and test

- Use `apply_theme` with `paletteId` set to `okabe-ito` for the built-in Okabe-Ito palette. For a Tol palette, use a documented variant and its exact swatches as manual overrides when supported. Never invent a theme ID. Pair color with a label, symbol, outline or line style.
- For editorial schematics, use 80/15/5 as a guide to ink area. Aim for 80% quiet context, 15% supporting elements and 5% focal accents. Keep evidence encodings unchanged. Use filter-free editorial shaders with vector paths, clipping and simple gradients. Inspect SVG for unwanted filters and rasterization.
- Run `figsmith audit fig1.figsmith --format pdf --json`. Inspect FIG-004 for categorical separation and FIG-008 for strokes and contrast. Use 4.5:1 as the WCAG AA target for normal text against its worst local background. FigSmith flags ratios below 3:1 as errors and 3:1 to below 4.5:1 as warnings. Check small labels manually against gradients and imagery.
- When previews are permitted, use `simulate_cvd_preview` for protanopia, deuteranopia, tritanopia and grayscale separately. Compare adjacent marks and legend keys at print size. Log ambiguous pairs, change one encoding and repeat all four proofs. If policy blocks pixels, report the missing checks and stay within numeric diagnostics.

## Check print output

Use Studio's CMYK Press Gamut Check. Record out-of-gamut swatches, affected objects and proposed substitutions. The coated-paper gamut model is approximate. Use a printer-supplied ICC proof when press-specific accuracy matters. Repeat contrast and color checks after substitutions.

For an approved EPS delivery, use the export command below. The CLI supports `--cmyk` only for EPS and JPEG.

```sh
figsmith export fig1.figsmith --format eps --cmyk --out fig1-press.eps --json
```

Verify the receipt, output color space, legibility and credits. Return original and final swatches, worst text contrast, simulation results and residual print risks. Distinguish a simulated proof from a printer-approved proof.
