# Blinded Human Annotation Rubric — PMC Open-Access 600-Figure Study

**Study Design & Blinding Protocol**
- **Corpus:** 600 primary figures sampled from 600 distinct CC-BY / CC0 PubMed Central Open-Access articles (`200` eLife, `200` PLOS, `200` Other OA biomedical journals; 1 randomly chosen figure per article; seed `20261228`).
- **Splits:** `120` development figures (`dev`: 40 eLife / 40 PLOS / 40 Other OA) and `480` locked held-out evaluation figures (`locked`: 160 eLife / 160 PLOS / 160 Other OA).
- **Strict Blinding & Leak-Free Worksheets:** Annotator worksheets (`annotator_A_*.csv`, `annotator_B_*.csv`) contain **ZERO** automated FigSmith Reviewer #2 outputs, scores, rule triggers, predictions, PMCIDs, journal names, figure IDs, or split paths (`dev`/`locked`). Each annotator receives an independently randomized opaque presentation order (`blind_id` = `FIG-{A|B}-NNNN`, anonymized image filename, and full untruncated caption with journal/DOI/copyright strings redacted). Mapping back to `pmcid`/`figure_id` lives exclusively in a sealed key file outside the annotator worksheet.
- **Decoupled Phase 2 Study Architecture:** FigSmith `Reviewer #2` is an **authoring-time scene-graph & linked-asset linter** (requiring vector DOM, typography, panel frames, and calibrated microscopy metadata), **not** a post-hoc computer-vision/OCR detector on flattened web JPEGs. Accordingly, Phase 2 decouples:
  1. **Real-World Published Literature Defect Prevalence (PMC OA 600):** Blinded dual-annotator grading on archival full-resolution TIFF/PDF figures (excluding peer-review rebuttal `sa*fig*`, appendix, box, and third-party copyrighted figures) strictly estimates baseline publication defect prevalence in OA biomedical literature using per-defect rates and stratified figure-level cluster-bootstrap 95% CIs.
  2. **Automated `Reviewer #2` Validation:** Evaluated separately on **authentic multi-panel vector/hybrid `.figsmith` scenes** (where all 15 rules are genuinely assessable) using exact `(rule, code)` matching and full 3×3 contingency tables in `score_agreement.py` — NEVER by passing flattened single-panel web JPEGs through a dummy `linked_panel` wrapper.
- **No Leakage:** Do NOT inspect, discuss, audit, or unblind the `480` locked held-out figures until BOTH annotators have finalized and adjudicated their blinded sheets on the redesigned archival Phase 2 frame.

---

## Grading Scale (Per Defect Column)

Every defect column MUST be filled with exactly one of the following canonical integer/string codes:

| Code | Meaning | When to Use |
| :---: | :--- | :--- |
| `0` | **Absent / Pass** | The rule applies to this figure AND the figure clearly meets publication standards (no defect). |
| `1` | **Present / Defect** | The rule applies to this figure AND a clear, verifiable publication-quality defect is present per the operational definition below. |
| `U` | **Unassessable / Not Applicable** | The defect category does NOT apply to this figure modality (e.g., scale bar on a bar plot; panel letters on a single-panel figure) OR the defect cannot be reliably judged from the raster image alone without raw source data/calibration. |

> **Important:** Distinguish `0` (clean pass) from `U` (unassessable / not applicable). Never leave a cell blank on a completed sheet; if uncertain between `0` and `1` because image content is genuinely ambiguous (not because the modality is inapplicable), grade your best judgment and add a brief note in `notes` for adjudication.

---

## Operational Definitions of Human-Gradable Defects

### 1. `low_dpi_pixelation` (Maps to `FIG-003` — Effective Raster Resolution)
- **Assessable on:** All figures (`U` only if image fails to display properly).
- **Grade `1` (Defect)** if: Visible pixelation, staircase aliasing on diagonal lines/curves, blurry or blocky JPEG compression artifacts on text/axes/micrographs, or raster detail clearly below ~300 DPI when viewed at 100% print column width (132–183 mm).
- **Grade `0` (Pass)** if: Crisp edges, sharp text/ticks, and clean detail at print scale.

### 2. `missing_illegible_scale_bar` (Maps to `FIG-009` — Microscopy Scale Bars)
- **Assessable on:** Microscopy, histology, brightfield, fluorescence, EM, and spatial imaging panels (including multi-panel figures containing at least one microscopy panel).
- **Grade `U`** if: Figure contains NO microscopy/histology/EM/spatial imaging panels (e.g., pure plots, schematics, Western blots).
- **Grade `1` (Defect)** if: Any microscopy/histology/EM panel lacks a scale bar, OR the scale bar is illegible/blended into the background, OR the physical length unit (µm / nm / mm) is missing from both the figure and its caption excerpt.
- **Grade `0` (Pass)** if: Every microscopy panel displays a clearly visible, legible scale bar with stated physical length (either on the panel or explicitly stated in the caption).

### 3. `cvd_red_green_ambiguity` (Maps to `FIG-004` — Color-Vision-Deficiency Safety)
- **Assessable on:** Color figures encoding 2+ categorical groups, fluorescence channels, heatmaps, or legend series via hue.
- **Grade `U`** if: Grayscale/monochrome figure, or color is purely decorative/single-channel with no categorical hue encoding.
- **Grade `1` (Defect)** if: Saturated red and green (e.g., RGB red + pure green fluorescence overlays, red/green heatmaps, or red vs. green plot series/bars without redundant shape/dash/label encoding) are paired to encode distinct categories or channels such that a deuteranope/protanope cannot distinguish them.
- **Grade `0` (Pass)** if: Uses CVD-safe palettes (e.g., Okabe-Ito, Viridis/Magma/Cividis, magenta/cyan/green-free overlays) OR clearly pairs hues with distinct direct labels, marker shapes, or hatching.

### 4. `clipped_overlapping_tiny_labels` (Maps to `FIG-001` & `FIG-005` — Typography & Label Layout)
- **Assessable on:** All figures containing text labels, axis ticks, legends, or annotations (`U` only if figure contains zero text).
- **Grade `1` (Defect)** if ANY of the following occur at print column width:
  1. **Tiny type:** Axis ticks, annotations, or legend text appear effectively smaller than ~5–6 pt (unreadable without zooming >200% at print width);
  2. **Overlap:** Two or more text labels collide/overlap each other;
  3. **Clipping / Obscuring:** Text is cropped at the figure/panel border or covered by a data element/shape so characters are cut off.
- **Grade `0` (Pass)** if: All labels are cleanly legible at print width with no collisions, cropping, or obscuring.

### 5. `contrast_failure` (Maps to `FIG-008` — Text/Line Contrast & Hairlines)
- **Assessable on:** All figures containing text labels, callouts, or fine annotation lines (`U` only if none present).
- **Grade `1` (Defect)** if: Text labels or key annotation lines/arrows have poor visual contrast against their immediate background (e.g., light gray/yellow text on white, dark blue/red text on dark microscopy background without a light halo/box, roughly below WCAG 3:1–4.5:1), OR key structural lines are vanishingly thin hairlines (<0.25 pt).
- **Grade `0` (Pass)** if: All text and structural lines stand out crisply against their background.

### 6. `aspect_distortion` (Maps to `FIG-003` `STRETCH` & `FIG-015` `DISTORTION`)
- **Assessable on:** Figures containing plots, text, circles/markers, gels, or micrographs (`U` only if aspect fidelity cannot be judged).
- **Grade `1` (Defect)** if: Visible non-isotropic stretching or squashing (e.g., visibly stretched/compressed typography, ovalized circular plot markers, or distorted micrographs/schematics).
- **Grade `0` (Pass)** if: Proportions of text, circular markers, and panels appear isotropic and undistorted.

### 7. `missing_incomplete_panel_labels` (Maps to `FIG-007` & `FIG-015` `CAPTION`)
- **Assessable on:** Multi-panel figures (`>= 2` distinct sub-panels).
- **Grade `U`** if: Single-panel figure (no sub-panels to label).
- **Grade `1` (Defect)** if: Sub-panels are missing panel letters, panel letters are out of row-major reading order / skip or duplicate letters, panel label casing/sizing is inconsistent within the figure, OR the caption excerpt references panel letters that do not match the figure.
- **Grade `0` (Pass)** if: All sub-panels have consistent, sequential, legible panel labels matching the caption.

### 8. `potential_panel_duplication` (Maps to `FIG-013` — Raster Panel Duplication)
- **Assessable on:** Multi-panel figures containing `>= 2` photographic/microscopy/blot/gel/flow-cytometry raster sub-panels.
- **Grade `U`** if: Single-panel figure OR purely schematic/plot figure with no photographic/microscopy/blot sub-panels.
- **Grade `1` (Defect)** if: Two or more sub-panels appear to reuse identical, rotated, flipped, or partially overlapping image regions WITHOUT an explicit declared inset/magnification callout box linking them.
- **Grade `0` (Pass)** if: All photographic/microscopy/blot sub-panels appear visually distinct (or any zoom inset is explicitly boxed/indicated as a magnification of its parent panel).

---

## Dual-Annotator Adjudication & Agreement Protocol

1. **Calibration (Dev Split Only):**
   - Both annotators independently grade `annotator_A_dev_120.csv` and `annotator_B_dev_120.csv` (anonymized blind IDs + full untruncated redacted captions).
   - Run `score_agreement.py agreement` (passing the sealed blinding key only to align Annotator A and B) to inspect pre-adjudication per-defect **Cohen's $\kappa$**, **Gwet's AC1**, **assessability agreement (`U` vs `{0, 1}`)**, and **macro-averaged** agreement with **stratified figure-level cluster-bootstrap 95% CIs**. (Zero-variance `0/0` $\kappa$ is reported honestly as `null`, and raw cross-column pooled $\kappa$ is prohibited.)
   - Annotators meet to adjudicate every discordant dev item (`A != B`) and record the consensus ground truth in a separate `adjudicated_dev_120.csv` file, refining edge-case interpretations in this rubric if needed (frozen prior to touching `locked`).
2. **Locked Held-Out Evaluation (`480` Figures — Strictly Untouched Until Phase 2 Archival Redesign):**
   - After archival full-resolution TIFF/PDF re-acquisition and exclusion of non-primary/third-party-copyrighted figures, both annotators independently grade the anonymized `locked_480` sheets using the frozen rubric.
   - Pre-adjudication inter-rater reliability (per-defect Cohen's $\kappa$, Gwet's AC1, assessability agreement, and cluster-bootstrap 95% CIs) is computed and reported verbatim via `score_agreement.py`.
   - Every discordant locked item is adjudicated by consensus (or a 3rd senior tie-breaker) producing `adjudicated_locked_480.csv` for prevalence estimation.
   - Automated `Reviewer #2` precision/recall/F1 evaluation (`score_agreement.py eval`, using exact `(rule, code)` matching, full 3×3 contingency tables, and cluster-bootstrap 95% CIs) is conducted strictly on authentic multi-panel vector/hybrid `.figsmith` scenes, NOT single-panel flattened raster wrappers.
