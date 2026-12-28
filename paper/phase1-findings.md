# FigSmith Paper — Phase 0 & Phase 1 Audit Findings and Go/No-Go Synthesis

- **Repository / Branch:** `/scratch/jameslee/projects/FigSmith` (`feat/paper-phase0-phase1`)
- **Baseline Pre-Fix Commit:** `c1af481` (`c1af4812f9811c1d745c514d6fa4c88e97d19fdc`)
- **Post-Fix Engine Version:** `figsmith 0.4.0` (schema `figsmith-v1.0.0`, `435/435` workspace Rust tests passing across `33` suites, `cargo clippy --workspace --all-targets -- -D warnings` clean)
- **Frozen Evidence Artifacts:**
  - `paper/data/templates_95_preflix.json` (immutable pre-fix baseline on `figsmith-prefix`)
  - `paper/data/templates_95_postfix.json` (post-fix strict audit on `figsmith-postfix`)
  - `paper/data/controlled_3000.json` (3,000-case isolated defect benchmark on `figsmith-postfix`)
  - `paper/data/pmc_120_dev_audit.json` (120-figure PMC OA dev-only audit on `figsmith-postfix`; 480 locked untouched)
  - `paper/data/chem_stereochem_audit.json` (41,000-compound RDKit `2026.09.3` / InChI stereochemical audit)
  - `paper/data/catalog_83k_audit.json` (83,433-entry / 77,020-icon reconciliation, normalization IoU, 287-query search scaling)
  - `paper/data/export_roundtrip.json` (16-preset × 8-format external parity + V4 specialized benchmarks on `figsmith-postfix`)
  - `paper/manifests/pmc_600.json` & `paper/manifests/datasets.json`
  - `paper/blinded_grading_kit/` (`RUBRIC.md`, `annotator_{A,B}_{dev_120,locked_480}.csv`, `score_agreement.py`)

---

## 1. Executive Summary & Go/No-Go Gate Status

Phase 0 and Phase 1 executed exhaustive, reproducible, external-verifier audits across every core claim of FigSmith (`Reviewer #2` deterministic auditing, 95 curated templates, 600-figure PMC Open-Access blinded study frame, 41,000-compound chemical structure library, 83,433-entry / 77,020-icon vector catalog, 16-preset multi-format export engine, and V4 parametric bio/plot/duplication engines).

**Headline verdict:** The Rust core engine, deterministic `Reviewer #2` auditor, 95-template library, 16-preset external export pipeline, `DataBoundPlotNode`, `ParametricProteinNode`, and SVG normalization pipeline **pass all engineering and verification gates**. Two **critical scientific/data findings** surfaced during Phase 1 that MUST be resolved before unblinding the held-out PMC evaluation or making publication claims:
1. **41,000-Compound Stereochemistry (RED / NO-GO FOR STEREO CLAIM):** While constitutional connectivity/formula/bond-order/charge fidelity on valid SMILES is **98.661%** (`35,806/36,292`), strict IUPAC tetrahedral CIP `R`/`S` molecule-level fidelity is only **3.927%** (`380/9,676`; **16.060%** lenient after reorienting backwards wedges), `E`/`Z` alkene fidelity is **33.424%** (`741/2,217`), and **842** V2 SMILES fail RDKit sanitization. Six concrete bugs in `scripts/editorial_generators/chem_kit.py` were isolated.
2. **PMC S3 Web-JPEG Resolution Cap (AMBER / RETRIEVAL UPGRADE REQUIRED):** `s3://pmc-oa-opendata/` serves web-display JPEG renditions capped at `<= 800 px` width (median `734 px`) despite preserving `300`/`600 DPI` EXIF tags, triggering `FIG-003 LOW_DPI` on `120/120` dev figures. Archival high-resolution publisher TIFF/PDF packages are required in Phase 2 to measure authentic submission DPI before unblinding the 480 locked figures.

| Phase 1 Track | Pre-Registered Gate / Criterion | Observed Post-Fix Result | Status | Primary Evidence |
| :--- | :--- | :--- | :---: | :--- |
| **Workspace Engine, Clippy & P0/P1 Fixes** | `cargo test --workspace` 100% pass; `clippy -D warnings` clean; zero panics | **435/435** tests pass (33 suites); clippy clean; 1-ULP `data_plot.rs` clamp panic fixed + regression tested | **GO** | `crates/figsmith-core/src/{auditor,data_plot}.rs`, `crates/figsmith-svg/src/normalizer.rs` |
| **95-Template Strict Audit & CI Gate** | `95/95` PASS (`0` errors, `0` warnings, `0` null scores); CI enforces strict audit | Pre-fix `67/95` → Post-fix **95/95 PASS** (`0E/0W`, `0` null scores, `8,084` nodes, `732` icon placements) | **GO** | `paper/data/templates_95_{preflix,postfix}.json`, `.github/workflows/ci.yml` |
| **3,000-Case Controlled Defect Benchmark** | Exact rule + node ID + boundary fidelity across `FIG-001..FIG-015` (`>= 0.99` F1) | **3,000/3,000** exact (`TP=1,500`, `FP=0`, `TN=1,500`, `FN=0`, F1 = **1.0000**, Wilson 95% CI `[0.9974, 1.0000]`; boundary **993/993**) | **GO** | `paper/data/controlled_3000.json` |
| **600-Figure PMC OA Frame & Blinded Kit** | 600 distinct commercial-OA articles, 120 dev / 480 locked, zero audit leakage | **600** articles across **101** journals (`120` dev / `480` locked untouched); blinded kit clean; **caveat:** S3 web-JPEG `<= 800 px` cap triggers `FIG-003` on `120/120` | **AMBER** *(upgrade to archival high-res in Phase 2)* | `paper/manifests/pmc_600.json`, `paper/data/pmc_120_dev_audit.json`, `paper/blinded_grading_kit/` |
| **41,000-Compound RDKit/InChI Audit** | High constitutional + stereochemical fidelity (`R`/`S`, `E`/`Z`) | Constitution **98.661%**; strict tetrahedral **3.927%** (lenient **16.060%**); `E`/`Z` **33.424%**; **842** invalid V2 SMILES | **NO-GO (FORK)** *(Option A RDKit regen vs Option B rescope)* | `paper/data/chem_stereochem_audit.json` |
| **83,433-Entry / 77,020-Icon Catalog & Search** | Exact count reconciliation; separate active vs fallback IoU; 287-query scaling & trademark audit | Counts reconciled (`83,433` / `79,970` / `77,020` / `76,836`); active median IoU **0.9974** (corpus 500) & **0.9952** (unseen 30); `Hit@5` **1.000**, `P@1` **0.840**; 3 `"falcon"` titles + 1 `"nanopore"` false positive disclosed; `1.86–1.94×` search latency overhead from 40k chem | **GO WITH CAVEATS** *(Phase 2 `"falcon"` scrub + search indexing)* | `paper/data/catalog_83k_audit.json` |
| **16-Preset Export Parity & V4 Benchmarks** | External verifier pass across 16 presets × 8 formats; `<= 0.1 mm` plot parity; real PDB/mmCIF; D4 `FIG-013` | **126/126** policy-permitted exports PASS (`elsevier-graphical-abstract` passes directly at `widthMm=30.731`); max PDF err **0.00004 pt**; PLOS step-down `600→300 DPI` **7.79 MB**; plot max err **0.000098 mm**; PDB **15/15**; D4 **8/8** + `SCOPE_CROSS_PANEL_ONLY` verified | **GO** *(optional Inkscape CLI check deferred)* | `paper/data/export_roundtrip.json` |

---

## 2. P0/P1 Engine, Harness & 95-Template Fixes

### 2.1 Engine & Harness Defects Resolved
1. **`crates/figsmith-core/src/auditor.rs` (P0 Auditor Fixes):**
   - **`FIG-008` translucent background compositing (`background_at`):** Replaced the blanket `None` (`incomplete`) return on translucent solid fills with exact SVG Porter-Duff `source-over` alpha compositing (`alpha * fg + (1 - alpha) * bg`) for `BlendMode::Normal` solid fills painted over known artboard/solid backgrounds. Preserves honest `incomplete` status strictly for genuinely indeterminate backgrounds (rasters, icons, microplates, labware, non-Normal blend modes, translucent gradients/patterns, or non-rectangular clips).
   - **`FIG-006` continuous preset width ranges:** Aligned `plos-pace` artboard width auditing with `figsmith-export::journals` and `preflight` permitted width intervals rather than rejecting valid multi-column widths against a single scalar.
   - **Anisotropic transform composition (`chain_scale`):** Fixed composition of opposing anisotropic ancestor transforms so effective typography and stroke-weight calculations remain exact under nested scaling.
   - Added focused unit regression tests (`fig008_background_at_composites_translucent_normal_solid_overlays`, `fig006_plos_pace_honors_permitted_width_range`, `chain_scale_composes_opposing_anisotropic_transforms_accurately`).
2. **`crates/figsmith-svg/src/normalizer.rs` (Normalization QA Provenance Separation):**
   - Added explicit `NormalizationMode` (`Restyled`, `VerbatimIdentity`, `KillSwitchFallback`) plus `attempted_silhouette_iou`, `before_recall`, `attempted_before_recall`, and `fallback_used` fields to `QaMetrics` so reporting pipelines can never silently conflate `1.000` identity fallbacks with actively restyled SVGs.
3. **`crates/figsmith-core/src/data_plot.rs` (Wave 2 Fix — 1-ULP `f64::clamp` Runtime Panic):**
   - P1-D uncovered a live panic at `data_plot.rs:1135` (`(px + pw / 2.0).clamp(max_title_w / 2.0 + 1.6, w - max_title_w / 2.0 - 1.6)`): for `elsevier-graphical-abstract` (`width_mm = 30.731` with a non-empty title), `max_title_w = w - 3.2 = 27.531`, yielding `min = 15.3655 > max = 15.365499999999999` by 1 ULP, panicking inside Rust's `f64::clamp` (and likewise for narrow plots with `w < 11.2 mm`).
   - Fixed cleanly with `let lo = (max_title_w / 2.0 + 1.6).min(w / 2.0); let hi = (w - max_title_w / 2.0 - 1.6).max(lo); let cx = (px + pw / 2.0).clamp(lo, hi);` and added unit regression test `title_center_clamp_handles_1ulp_and_narrow_widths_without_panic` covering both `w = 30.731` and `w = 10.0`.
   - Removed the temporary `0.5 mm` quantization workaround in `paper/scripts/run_export_roundtrip.py` and verified `elsevier-graphical-abstract` passes `8/8` formats directly at `widthMm = 30.731`.
4. **`scripts/validate_public_data.py` (Validation Harness Hardening):**
   - Replaced hardcoded `PASS` summary strings with programmatic `evaluate_track_gates(metrics)`.
   - Added external verifier checks (`pypdf` + Poppler `pdffonts` TrueType embedding verification, binary ICC v2/v4 `acsp`/`RGB`/`sRGB` profile parsing for TIFF, physical mm SVG dimension parsing), added Trap 6 (`FIG-010` `CREDIT` attribution defect on exact node ID), updated Track 8 to verify all **35** MCP tools (`29` static including `preflight_report` + `6` Motion Studio tools), `7` prompts, and `8` resources, and corrected Track 7 `Hit@5` vs true `P@5` reporting.
5. **Documentation & Strict CI Gate (`README.md`, `scripts/validate_templates.py`, `.github/workflows/ci.yml`):**
   - Corrected `README.md` MCP tool count from `34` → `35`.
   - Added `--audit-bin` mode to `scripts/validate_templates.py` and wired `.github/workflows/ci.yml` to build `figsmith` and enforce strict `95/95` template auditing (`0` errors, `0` warnings, non-null `pass` status) on every push/PR.

### 2.2 Pre-Fix (`67/95`) vs. Post-Fix (`95/95`) Template Audit Results

The frozen pre-fix audit (`paper/data/templates_95_preflix.json`, untouched baseline on `figsmith-prefix`) vs. post-fix audit (`paper/data/templates_95_postfix.json` on `figsmith-postfix`, cross-verified by `python3 scripts/validate_templates.py --audit-bin /scratch/jameslee/paper-data/figsmith/bin/figsmith-postfix`):

| Category / Directory | Total | Pre-Fix Pass | Pre-Fix Review | Pre-Fix Blocked | Pre-Fix Incomplete | Pre-Fix Null Score | Post-Fix Pass | Post-Fix Errors / Warnings / Null |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `v1` (`pathways`) | 10 | 4 | 0 | 6 | 0 | 1 | **10** | `0 / 0 / 0` |
| `v1` (`plates`) | 10 | 0 | 0 | 10 | 0 | 10 | **10** | `0 / 0 / 0` |
| `v1` (`workflows`) | 10 | 5 | 1 | 2 | 2 | 3 | **10** | `0 / 0 / 0` |
| `editorial_v2` | 6 | 2 | 3 | 1 | 0 | 0 | **6** | `0 / 0 / 0` |
| `showcase_v2` | 16 | 13 | 1 | 2 | 0 | 0 | **16** | `0 / 0 / 0` |
| `v3_figures` | 40 | 40 | 0 | 0 | 0 | 0 | **40** | `0 / 0 / 0` |
| `v4_fusion` | 3 | 3 | 0 | 0 | 0 | 0 | **3** | `0 / 0 / 0` |
| **Total** | **95** | **67** | **5** | **21** | **2** | **14** | **95** | **`0 / 0 / 0`** |

**Pre-fix findings eliminated (post-fix `by_rule_code = {}`):**
- `FIG-011` (`11` templates, `28` errors / `28` warnings) + cascaded `missing_source` incompletes on `FIG-001/002/003/004/008/013`: caused by **11 placeholder-linked plates** (`10` files in `plates/` plus `workflows/workflow_96well_dose_response.figsmith`) that referenced non-existent external source files. **Full transparency:** In `scripts/build_templates.py`, those 11 plates were materialized from dangling placeholder `linked_panel` stubs into self-contained native `DataBoundPlotNode` (`type: "data_plot"`) and vector panel scenes so every shipped template is standalone, reproducible, and auditable offline. (All 95 templates validate cleanly: `8,084` total nodes, `732` icon placements, `68` zero-attribution templates, `0` schema/icon/license errors.)
- `FIG-004` (`10` error / `4` warning templates; `13` error / `235` warning findings), `FIG-008` (`1` error / `6` warning / `14` incomplete templates), `FIG-001` (`9` warning templates), `FIG-003` (`1` error), `FIG-005`/`FIG-006` (`1` error each on `plate_plos_pace_assay_validation.figsmith`), and `FIG-015` (`1` warning): resolved via the P0 auditor fixes (`FIG-008` alpha compositing, `FIG-006` PLOS width range) and template palette/contrast/typography repairs in `scripts/build_templates.py` and the curated `.figsmith` scenes.

---

## 3. 600-Figure PMC Open-Access Blinded Study & 3,000-Case Controlled Benchmark

### 3.1 600-Figure PMC OA Sampling Frame & Blinded Dual-Annotator Kit
- **Manifest (`paper/manifests/pmc_600.json`, seed `20261228`):** Discovered via Europe PMC REST API (`PUB_YEAR 2022–2024`, `OPEN_ACCESS:y`, `HAS_FT:y`) and fetched from `s3://pmc-oa-opendata/`. Screened `6,840` candidates (`2,280` per journal group) → `6,117` license- and integrity-valid (`2,107` eLife, `2,134` PLOS, `1,876` other OA) → stratified draw of **600 figures from 600 distinct articles** (`1` figure/article, uniform random within article before classification) spanning **101 distinct journals** (top journals: eLife `200`, PLOS Genetics `45`, PLOS Pathogens `41`, PLOS Biology `38`, PLOS Computational Biology `38`, PLOS ONE `38`, Biomedicines `14`, Medicine `8`, Viruses `8`, etc.).
- **Commercial-open license purity:** `586` `CC-BY-4.0`, `13` `CC0-1.0`, `1` `CC-BY-3.0`; `0` NC/ND figures (verified against both S3 metadata JSON and JATS XML `<license>`).
- **Stratification & strict blinding:**
  - `dev` split: **120** figures (`40` eLife, `40` PLOS, `40` other OA; `33` quantitative plots, `28` multipanel mixed, `24` diagrams/schematics, `24` microscopy, `11` blots/gels).
  - `locked` held-out split: **480** figures (`160` eLife, `160` PLOS, `160` other OA; `135` quantitative plots, `113` multipanel mixed, `95` diagrams/schematics, `95` microscopy, `42` blots/gels). Verified for SHA-256 and Pillow readability only; **never audited or inspected** (`locked_split_touched: false`).
- **Blinded grading kit (`paper/blinded_grading_kit/`):** `RUBRIC.md` (`9,216 B`), `annotator_A_dev_120.csv` & `annotator_B_dev_120.csv` (`120` rows each), `annotator_A_locked_480.csv` & `annotator_B_locked_480.csv` (`480` rows each), and `score_agreement.py` (syntax-checked via `py_compile`). Programmatically verified to contain **zero** FigSmith audit outputs, status fields, or finding codes (`audit_leak = False` across all 6 files).

### 3.2 Dev-120 Audit Findings & Critical PMC S3 `<= 800 px` Web-Rendition Discovery
Running `paper/scripts/run_pmc_dev_audit.py` on `figsmith-postfix` across the **120 dev figures only** (`paper/data/pmc_120_dev_audit.json`) revealed a crucial upstream data artifact:

- **Critical Discovery (`s3://pmc-oa-opendata/` `<= 800 px` cap):** Every image hosted in `s3://pmc-oa-opendata/` is a PMC web-display JPEG rendition capped at `<= 800 px` wide (`width_px`: min `202`, median `734`, p90 `790`, max `800`; `height_px`: min `147`, median `560`, max `2,154`), even though `61` images still carry `300×300` EXIF DPI and `31` carry `600×600` EXIF DPI from original submissions (`17` none, `11` other).
- **Direct impact on dev-120 audit:** When placed at authentic target journal column width (`132.1–183.0 mm`), effective print DPI spans `49.53–273.56` (median `110.34`, `120/120` below `300 DPI`), triggering:
  - `FIG-003`: `120/120` assessable → `120/120` (`100%`) `error:LOW_DPI`, `33/120` (`27.5%`) `warning:LINE_DPI` → `120/120` audit `blocked` and `120/120` `preflight-report` failed.
  - `FIG-009`: `24/120` assessable (microscopy) → `24/24` (`100%` of microscopy) `error:NO_BAR` (raw PMC rasters lack FigSmith `ScaleBarNode` or `embeddedBarVerified = true`).
  - `FIG-006`: `120/120` assessable → `7/120` (`5.83%`) `warning:CAPTION_SPACE`, `0` errors.
  - `FIG-011`, `FIG-013`, `FIG-014`: `120/120` assessable → `0/120` findings.
  - `FIG-015`: `33/120` assessable (plot modality) → `0/33` findings.
  - **Honest raster boundary:** Vector-DOM/typography/color/icon rules (`FIG-001`, `FIG-002`, `FIG-004`, `FIG-005`, `FIG-007`, `FIG-008`, `FIG-010`, `FIG-012`) are cleanly marked `not_applicable` (`120/120`, `0` false positives) on raster-only linked panels rather than silently claiming `pass`.
- **Phase 2 Recommendation:** Before unblinding the 480 locked figures, upgrade the PMC fetcher to pull archival high-resolution TIFF/PDF source packages from the PMC OA FTP `oa_package` tarballs (or direct publisher full-res endpoints) for the exact same 600 PMCIDs/figure IDs so `FIG-003` evaluates true publisher resolution rather than web thumbnails.

### 3.3 3,000-Case Isolated Controlled Defect Benchmark (`figsmith-postfix`)
`paper/scripts/run_controlled_3000.py` (`seed = 20261228`, `paper/data/controlled_3000.json`) generated `100` positive (single defect injected) + `100` negative (clean / near-threshold passing boundary) `.figsmith` documents for each of `FIG-001..FIG-015` (`3,000` cases total) and verified BOTH exact rule/finding codes AND exact mutated node IDs:

- **Overall:** `TP = 1,500`, `FP = 0`, `TN = 1,500`, `FN = 0`, **Precision = `1.0000`** (95% Wilson CI `[0.9974, 1.0000]`), **Recall = `1.0000`** (`[0.9974, 1.0000]`), **F1 = `1.0000`**, **Accuracy = `1.0000`** (`[0.9987, 1.0000]`), **Near-threshold boundary accuracy = `993/993` (`100.0%`)**, `0` execution errors. *(Note: concurrent-run latency p50 `12.67 s` / p95 `23.10 s` reflects shared-node CPU contention across 56 concurrent verification workers, not isolated single-process audit latency.)*

| Rule | Positive (`TP / FN`) | Negative (`TN / FP`) | Precision / Recall / F1 | Boundary Accuracy | Exec Errors |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `FIG-001` Typography floor & sans-serif | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `110 / 110` | `0` |
| `FIG-002` Panel label case/sequence/caption | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `n/a (categorical)` | `0` |
| `FIG-003` Raster effective DPI & aspect | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `140 / 140` | `0` |
| `FIG-004` CVD separability & contrast | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `110 / 110` | `0` |
| `FIG-005` Clipping & node overlap | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `55 / 55` | `0` |
| `FIG-006` Artboard column/height bounds | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `135 / 135` | `0` |
| `FIG-007` Minimum hairline stroke weight | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `95 / 95` | `0` |
| `FIG-008` Text-over-background contrast | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `73 / 73` | `0` |
| `FIG-009` Microscopy scale bar & range | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `55 / 55` | `0` |
| `FIG-010` Icon license & attribution credit | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `n/a (categorical)` | `0` |
| `FIG-011` Linked source / cache provenance | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `n/a (categorical)` | `0` |
| `FIG-012` Zero-attribution eligibility | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `n/a (categorical)` | `0` |
| `FIG-013` Cross-panel image duplication | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `n/a (categorical)` | `0` |
| `FIG-014` Target export format policy | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `140 / 140` | `0` |
| `FIG-015` Non-uniform plot scale distortion | `100 / 0` | `100 / 0` | `1.0000 / 1.0000 / 1.0000` | `80 / 80` | `0` |
| **Total** | **`1,500 / 0`** | **`1,500 / 0`** | **`1.0000 / 1.0000 / 1.0000`** | **`993 / 993 (100%)`** | **`0`** |

---

## 4. 41,000-Compound RDKit/InChI Stereochemical Audit (Critical Scientific Finding)

`paper/scripts/audit_chem_stereochem.py` reconstructed molecular graphs, 2D coordinates, wedges/dashes, and Standard InChI strings directly from the rendered SVGs of all **41,000** chemical records across 9 shards (`40,000` V2 in `shard_v2_13..20.jsonl.zst` + `1,000` V3 in `shard_v3_16.jsonl.zst`) using **RDKit `2026.09.3`** (`7.37 s` wall time; `paper/data/chem_stereochem_audit.json`).

### 4.1 Quantitative Breakdown (All 41,000 Compounds)

| Metric | All 41k (`9` shards) | V2 40k (`shard_v2_13..20`) | V3 1k (`shard_v3_16`) |
| :--- | :---: | :---: | :---: |
| Total records | `41,000` | `40,000` | `1,000` |
| Records with SMILES / custom builders without SMILES | `37,134` / `3,866` | `36,134` / `3,866` | `1,000` / `0` |
| RDKit-valid source SMILES (`%` of with-SMILES) | `36,292` (`97.733%`) | `35,292` (`97.670%`) | `1,000` (`100.000%`) |
| RDKit-invalid source SMILES | **`842`** (`2.267%`) | **`842`** (`2.330%`) | `0` (`0.000%`) |
| SVG reconstructed & RDKit-sanitized (`%` of valid SMILES) | `36,154` (`99.620%`) | `35,154` (`99.609%`) | `1,000` (`100.000%`) |
| Constitutional match: bond/H/charge/isotope (`%` of valid SMILES) | **`35,806` (`98.661%`)** | `34,832` (`98.697%`) | `974` (`97.400%`) |
| Full InChI exact match — Strict (`%` of valid SMILES) | `23,839` (`65.687%`) | `23,091` (`65.428%`) | `748` (`74.800%`) |
| Full InChI exact match — Lenient reoriented (`%` of valid SMILES) | `25,013` (`68.922%`) | `24,230` (`68.656%`) | `783` (`78.300%`) |
| **Tetrahedral CIP `R`/`S` exact — Strict (`%` of const-OK chiral)** | **`380 / 9,676` (`3.927%`)** | `379 / 9,471` (`4.002%`) | `1 / 205` (`0.488%`) |
| **Tetrahedral CIP `R`/`S` exact — Lenient (`%` of const-OK chiral)** | **`1,554 / 9,676` (`16.060%`)** | `1,517 / 9,471` (`16.017%`) | `37 / 205` (`18.049%`) |
| **`E`/`Z` double-bond stereo exact (`%` of const-OK `E`/`Z`)** | **`741 / 2,217` (`33.424%`)** | `728 / 2,169` (`33.564%`) | `13 / 48` (`27.083%`) |

**Key diagnostic details:**
- **Invalid V2 SMILES (`842` records):** `569` kekulization errors, `208` double-slash `E`/`Z` syntax errors (e.g., `/C=C//C=C/`), `47` valence errors, `18` SMILES syntax errors.
- **Wedge orientation & per-center stereochemistry (`34,833` rendered wedges/dashes across `9,841` valid chiral compounds, `34,457` chiral centers):**
  - `12,856 / 34,833` (**36.908%**) wedges/dashes are drawn **backwards** (narrow tip on a non-chiral substituent, violating IUPAC 2006 graphical conventions; `20,544` forward; `1,433` between two chiral centers).
  - **Strict per-center:** `13,367` (`38.793%`) exact, `7,820` (`22.695%`) inverted, `13,270` (`38.512%`) lost/unassigned (`2,713` completely unassigned molecules, `6,430` partially unassigned, `122` enantiomer inverted, `31` diastereomer mismatch).
  - **Lenient (reoriented tip) per-center:** `18,321` (`53.171%`) exact, `14,679` (`42.601%`) inverted — essentially random coin-flip `R`/`S` parity! Molecule-level: `6,138` diastereomer mismatch, `831` enantiomer inverted, `1,152` partially unassigned, `1` completely unassigned.
- **Stereoisomer family collapse (`1,236` families, `3,312` stereoisomers, `4,430` distinct stereoisomer pairs):** `0` pixel-identical SVG pairs, but `352` (`7.946%`) strict / `108` (`2.438%`) lenient pairs collapse to identical reconstructed InChI, `65` strict / `114` lenient pairs are swapped enantiomers, and only `181/4,430` (`4.086%`) strict / `272/4,430` (`6.140%`) lenient have both members rendered accurately.
- **Worst-hit chemical classes (strict / lenient tetrahedral exact match):** sugars & carbohydrates (`n=5,628`, `2.255%` / `3.420%`), charged (`n=2,815`, `2.124%` / `11.776%`), zwitterionic (`n=2,336`, `2.282%` / `12.656%`), multi-chiral (`n=8,709`, `3.664%` / `10.293%`), fused rings (`n=11,531`, `4.593%` / `12.551%`), amino acids & peptides (`n=3,032`, `5.457%` / `37.633%`), single-chiral (`n=1,132`, `5.962%` / `60.705%`), steroids (`n=637`, `46.154%` / `46.154%`).

### 4.2 Root-Cause Bugs Isolated in `scripts/editorial_generators/chem_kit.py`
1. **`BUG-1_BACKWARDS_WEDGE_ORIGIN` (`chem_kit.py:421-433`, `1534-1554`):** `_assign_chiral_wedges` picks `cands[0]` from `adj[atom.idx]` (typically the incoming parent bond where `bd.a = prev_atom`, `bd.b = chiral_center`), while `render_molecule_svg` unconditionally draws the narrow tip at `bd.a` and wide base at `bd.b` — rendering 36.9% of wedges backwards from an achiral atom toward the stereocenter.
2. **`BUG-2_PARITY_BLIND_AT_MAPPING` (`chem_kit.py:432`):** Maps SMILES `@` → `'dash'` and `@@` → `'wedge'` **before** 2D layout runs, ignoring the 2D cyclic clockwise/counterclockwise neighbor ordering, wedged neighbor index, implicit H placement, and ring/zigzag projection — causing ~43% per-center `R`/`S` inversion even after tip reorientation.
3. **`BUG-3_ADJACENT_CHIRAL_COLLISION` (`chem_kit.py:431`):** When two adjacent stereocenters share an acyclic single bond, the second center hits `cands[0].stereo is not None` and skips stereochemical wedge assignment.
4. **`BUG-4_EZ_DOUBLE_BOND_PARITY_BLIND` (`chem_kit.py:345-353`, `888-891`):** Maps `/` → `+1` and `\` → `-1` directly onto the BFS outgoing branch angle without tracking double-bond traversal direction or relative cis/trans parity across `C=C`, and overwrites `pending_stereo` on malformed `//` or `\/` tokens.
5. **`BUG-5_NO_KEKULIZATION_OR_SMILES_GRAMMAR_VALIDATION` (`chem_kit.py:299-419`, `474-487`):** Custom SMILES parser accepts malformed stereo slashes, unkekulizable aromatic heterocycles, and hypervalent nitrogen errors (`842` invalid V2 SMILES) without failing.
6. *(Secondary constitutional bug)* **`BUG-6_OMITTED_HETEROATOM_HYDROGENS_WITH_AROMATIC_CIRCLES` (`chem_kit.py:1480-1500`, `1587-1598`):** Draws aromatic 5/6-membered N-heterocycles with an inner π-circle plus bare `N` labels (omitting explicit `NH`), accounting for `275` aromatic-NH/bond-order constitutional mismatches and `150` ambiguous tautomer cases.

### 4.3 Mandatory Phase 2 Decision Fork
- **Option A (Recommended for publication rigor):** Replace `chem_kit.py`'s custom SMILES parser, 2D coordinate layout, and wedge/`E`/`Z` assignment with RDKit (`Chem.MolFromSmiles` sanitization + `rdDepictor.Compute2DCoords` + `Chem.WedgeMolBonds` + explicit aromatic `NH` Kekulé bonds), repair or quarantine the `842` invalid V2 SMILES, regenerate all 9 chemistry shards and affected `.fspack` archives, and re-run `paper/scripts/audit_chem_stereochem.py` to achieve `>= 99.5%` strict CIP `R`/`S` and `E`/`Z` fidelity before manuscript submission.
- **Option B (Immediate claim rescope):** Retain current shards strictly as 2D constitutional/connectivity schematics, remove the `842` invalid V2 SMILES, and explicitly retract/avoid any stereochemical (`R`/`S`, `E`/`Z`, enantiomer/diastereomer) claim for the 40k/41k chemical icon library in the manuscript and UI metadata.

---

## 5. 83,433-Entry / 77,020-Icon Catalog Reconciliation, Normalization IoU & Search Scaling

All measurements come directly from `paper/data/catalog_83k_audit.json` (`295.81 s` runtime).

### 5.1 Exact Multi-Pack Catalog Reconciliation & 184 Shared-Hash Taxonomy
- **All 8 `.fspack` packs (`corpus/packs/`):** **`83,433`** total manifest entries (`pack-core-hero` `57,020`, `pack-editorial-v3` `20,000`, `pack-bioicons-community` `2,264`, `pack-zero-attribution-cc0` `1,763`, `pack-niaid-bioart` `818`, `pack-reactome-molecular` `647`, `pack-health-clinical-cc0` `484`, `pack-scidraw-models` `437`).
- **Cross-pack deduplication:** `3,463` cross-pack duplicate ID extra entries across `2,881` multi-pack unique IDs (`0` hash divergences across packs) → **`79,970` unique icon IDs** (`79,786` unique `sha256_norm` SVGs). Integrity: `0` missing SVGs, `0` SHA-256 mismatches, `79,786/79,786` (`100%`) XML well-formed & asset-firewall pass, `0` disallowed SPDX licenses (`77,083/79,970` = `96.39%` zero-attribution eligible: `76,273` CC0-1.0, `810` US-Gov-PD, `1,522` CC-BY-4.0, `1,357` CC-BY-3.0, `8` MIT).
- **Web 2-pack catalog (`pack-core-hero` + `pack-editorial-v3`):** **`77,020`** unique icon IDs (exact SHA-256 parity between `corpus/packs/` and `apps/web/public/`, exact 1:1 ID parity with `v4_search_index`, `75,902/77,020` = `98.55%` zero-attribution eligible; `40,000` chemistry `fs_ed_chm_*` icons + `37,020` non-chemistry icons; `2,950` specialty-only IDs reside solely in the other 6 packs).
- **Unique normalized SVGs (`76,836`) & exact taxonomy of the `184` shared-hash extra entries:** Identical `166` collision groups (`350` IDs, `184` extra entries: `149` pairs, `16` triples, `1` quad; zero additional collisions among the `2,950` specialty-only icons):
  1. `chemical_exact_synonym_cross_submodule`: **`9` extra entries** (`9` groups, `18` IDs — identical compound across two chemistry submodules, e.g., `ino+org`, `nat+org`, `met+nat`).
  2. `chemical_synonym_or_isomer_cross_submodule`: **`89` extra entries** (`86` groups, `175` IDs — primarily `fs_ed_chm_ino+org` `50` groups and `gly+met` `24` groups).
  3. `editorial_parametric_template_reuse`: **`86` extra entries** (`71` groups, `157` IDs — parametric template reuse across `fs_ed_str` `44` groups, `fs_ed_met` `25` groups, `fs_ed_neu` `2` groups).

### 5.2 Normalization Silhouette IoU Separation (Active Restyling vs. Identity Fallback)

| Cohort | Total | Actively Restyled (`n` / `%`) | Active Silhouette IoU (Median / Mean / P10) | Active FG Recall (Median / Mean) | Kill-Switch Fallback (`n` / `%`) | Pre-Fallback IoU (Median / Mean) | Pre-Classified Verbatim (`n` / `%`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Historical `ingest_report` (1,206 raw→norm) | `1,206` | `1,032` (`85.57%`) | **`0.9830` / `0.9581` / `0.8925`** *(pooled incl. fallbacks was `0.9940`)* | — | `100` (`8.29%`) | *(post-fallback trivially `1.000`)* | `74` (`6.14%`) |
| Live Stratified Corpus (`500` icons, `500/500` pass) | `500` | `395` (`79.00%`) | **`0.9974` / `0.9741` / `0.8914`** *(pooled `1.0000` / `0.9796`)* | **`1.0000` / `0.9966`** | `50` (`10.00%`) | `0.8995` / `0.8649` *(recall `0.9015`)* | `55` (`11.00%`) |
| Live Unseen External SVGs (`30` PhyloPic + Reactome, `30/30` pass) | `30` | `29` (`96.67%`) | **`0.9952` / `0.9772` / `0.9405`** *(contour `n=18`: `0.9918`; no-contour `n=11`: `1.0000`)* | **`1.0000` / `1.0000`** | `1` (`3.33%`) | `0.8380` / `0.8380` | `0` (`0.00%`) |

### 5.3 287-Query Ontology Search Scaling, Chemistry Dilution & Trademark Disclosure
Benchmark across `287` queries (`50` gold-labeled biomedical queries + `233` CL/GO/MeSH/wet-lab queries + `4` hidden trademark probes):

| Search Arm | Entries | Startup Load | `Hit@5` (50 gold) | `true P@1` (50 gold) | `true P@5` (50 gold) | `MRR@5` | Chem Slots Top-5 (Gold / All 287) | Latency p50 / p95 / p99 | Trademark Hits |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `web_2_packs_bio_only_37020` | `37,020` | `2.91 s` | `1.000` | `0.840` | `0.804` | `0.9150` | `0.0%` / `0.00%` | `374.0 / 654.0 / 1,496.6 ms` | `3` (`falcon`) |
| `web_2_packs_77020` | `77,020` | `5.26 s` | `1.000` | `0.840` | `0.800` | `0.9150` | `0.4%` (`1/250`) / `3.14%` | `724.9 / 1,464.8 / 2,903.0 ms` | `3` (`falcon`) |
| `bio_only_8_packs_43433` | `43,433` | `6.81 s` | `1.000` | `0.840` | `0.684` | `0.9133` | `0.0%` / `0.00%` | `396.9 / 713.5 / 1,567.4 ms` | `2` (`falcon`) |
| `full_8_packs_83433` | `83,433` | `9.10 s` | `1.000` | `0.840` | `0.684` | `0.9133` | `0.0%` (`0/250`) / `1.11%` | `736.3 / 1,520.5 / 3,415.6 ms` | `2` (`falcon`) |

- **Chemistry dilution vs. latency finding:** Including the `40,000` chemistry icons causes negligible biomedical ranking dilution (`ΔP@1 = 0.000`, `ΔHit@5 = 0.000`, `ΔMRR@5 = 0.000`, `ΔP@5 = -0.004` on web 2-pack / `0.000` on 8-pack), **but nearly doubles query latency** (`1.938×` p50 / `2.240×` p95 on web 2-pack; `1.855×` p50 / `2.131×` p95 on 8-pack) and adds `2.3 s` to cold startup load due to linear manifest scanning.
- **Honest trademark firewall disclosure:**
  1. **3 upstream Servier/BioIcons titles containing `"falcon"`** (`bioicons_servier_servier_falcon_15ml_empty`, `falcon_15ml_pink`, `falcon_50ml_empty` in web 2-pack; plus `bioicons_community_andi_wilson_falcon_conidia_germlings_mycelia` in 8-pack). Phase 2 action: scrub conical-tube titles to `"conical centrifuge tube"` while keeping `"falcon"` only as an internal search alias if desired.
  2. **1 trademark-scanner false positive (`"nanopore"`):** `fs_studio_protein_nanopore` (`"Protein nanopore"`, `pack-core-hero`) is a generic structural-biology term (transmembrane protein pore), not Oxford Nanopore branding. Phase 2 action: allowlist `"protein nanopore"` in the trademark scanner.

---

## 6. 16-Preset External Export Parity & V4 Specialized Benchmarks

All post-fix measurements come from `paper/data/export_roundtrip.json` run on `figsmith-postfix` and verified independently with **Poppler `26.05.0`** (`pdfinfo`, `pdffonts`, `pdftotext`, `pdftoppm`), **Ghostscript `10.01.2`**, **Pillow `13.0.0`**, **lxml `6.2.1`**, **pypdf `7.4.2`**, **python-pptx `1.0.2`**, and **matplotlib `3.11.2`**. *(Note: `inkscape` CLI is not installed on `ne1-node0` (`inkscape_cli_available: false`); optional Inkscape SVG-to-PDF cross-verification is deferred to MacBook/CI if installed.)*

### 6.1 All 16 Journal Presets × 8 Export Formats
- **Overall scorecard:** **`126 / 126` (`100%`) policy-permitted exports PASS** (`126 / 128` raw attempts across `pdf`, `svg`, `ai-svg`, `tiff`, `eps`, `cmyk-jpeg`, `pptx`, `png`). The **2** non-passing attempts are intentional `FIG-014` policy rejections (exit code `4`) on `plos-pace` for `cmyk-jpeg` and `png` (PLOS PACE permits TIFF/EPS/PDF/SVG).
- **`elsevier-graphical-abstract` Wave 2 verification:** Passed **`8 / 8`** formats directly at exact `DataBoundPlotNode` `widthMm = 30.731` (`heightMm = 33.336`, title `"Dose-Response"`) with **zero workaround and zero panic**.
- **Maximum dimensional errors across all 16 presets:**
  - PDF MediaBox (Poppler `pdfinfo`): **`0.00004 pt`**
  - SVG physical mm (`lxml`): **`0.00000 mm`**
  - Illustrator `ai-svg` 72-DPI ViewBox (`lxml`): **`0.00005 pt`** (`0.000%` 72-DPI shrink)
  - EPS HiResBoundingBox (Ghostscript `10.01.2`): **`0.00005 pt`**
- **PLOS-PACE high-res automatic DPI step-down stress test:** **PASS** — full-height `132.1 × 215.0 mm` NIH HeLa fluorescence plate automatically stepped down from `600 → 300 DPI`, outputting a `1,560 × 2,539 px` 3-channel RGB LZW TIFF (`compression_tag = 5`, `0` alpha/extra samples), embedded `2,580 B` `sRGB IEC61966-2.1 (FigSmith CC0)` ICC profile, final size **`7.7937 MB`** (strictly below the `10 MB` PACE cap).

### 6.2 `DataBoundPlotNode` Coordinate Parity vs. `matplotlib` (All 7 Kinds)
- **`7 / 7` plot kinds PASS** (`scatter`, `volcano`, `dot_plot`, `violin_box`, `kaplan_meier`, `dose_response`, `bar_points`; `48` total physical landmarks), with overall maximum residual **`0.000098 mm`** (`<= 0.00010 mm`, **>1,000×** tighter than the `0.1 mm` publication gate).

### 6.3 `ParametricProteinNode` on Real RCSB PDB & mmCIF Structures
- **`15 / 15` PASS** (`100%` XML valid, `0` placeholder fallbacks) across 3 real RCSB structures (`1CRN`, `4OO8`, `6VXX`) × 4 PDB render styles (`cartoon_ribbon`, `goodsell_silhouette`, `backbone_tube`, `surface_dots`) + mmCIF `cartoon_ribbon`:

| PDB ID | Macromolecule | Atoms / Cα / Chains | `cartoon_ribbon` Paths (PDB / mmCIF) | `goodsell_silhouette` Paths | `backbone_tube` Paths | `surface_dots` Paths | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `1CRN` | Crambin (46 aa) | `327 / 46 / 1` | `275 / 275` (`55.1 KB`) | `665` (`167.3 KB`) | `271` (`54.2 KB`) | `658` (`185.4 KB`) | **5/5 PASS** |
| `4OO8` | SpCas9–sgRNA–DNA complex | `24,009 / 2,464 / 6` | `14,912 / 14,910` (`2.94 MB`) | `32,883` (`8.35 MB`) | `14,705` (`2.90 MB`) | `32,735` (`9.22 MB`) | **5/5 PASS** |
| `6VXX` | SARS-CoV-2 Spike trimer | `22,812 / 2,916 / 3` | `17,524 / 17,524` (`3.45 MB`) | `30,030` (`7.58 MB`) | `17,306` (`3.40 MB`) | `28,727` (`8.06 MB`) | **5/5 PASS** |

### 6.4 `WorkspaceDuplicationScanner` (`FIG-013`) D4 Dihedral, Crop-Overlap Sensitivity & Boundary
Algorithm audited: exact SHA-256 + `16×16` zero-mean unit-norm luminance grid D4 dihedral normalized cross-correlation (`threshold >= 0.96`).
- **D4 dihedral group invariance:** **`8 / 8` (`100%`)** detected (`identity` + `hflip` × `{0°, 90°, 180°, 270°}`, analytical `NCC = 1.0000`).
- **Negative control (unrelated NIH microscopy):** `detected = False` (`NCC = 0.1184`).
- **Intra-panel splice control (25% linear / 6.25% area patch duplicated inside same panel):** `detected = False` with `SCOPE_CROSS_PANEL_ONLY` info notice emitted on both single-panel and paired-panel audits (`honest_boundary_verified = True`).
- **Crop-overlap sensitivity curve (honest limitation disclosed):**

| Requested Overlap | By Area Overlap (`detected` / `16×16 D4 NCC`) | By Linear Side (`detected` / `16×16 D4 NCC`) |
| :---: | :---: | :---: |
| `100%` | **`True`** (`1.0000`) | **`True`** (`1.0000`) |
| `90%` | **`True`** (`0.9633`) | `False` (`0.8839`) |
| `75%` | `False` (`0.8237`) | `False` (`0.5954`) |
| `60%` | `False` (`0.6266`) | `False` (`0.3739`) |
| `50%` | `False` (`0.5382`) | `False` (`0.2364`) |
| `40%` | `False` (`0.4221`) | `False` (`0.2290`) |
| `33%` | `False` (`0.3443`) | `False` (`0.3097`) |
| `25%` | `False` (`0.2364`) | `False` (`0.3350`) |

*Interpretation:* The global `16×16` D4 NCC scanner achieves `100%` sensitivity on full-frame duplicates (including all rotations/flips) and near-full crops (`>= 90%` area overlap), while partial sub-region crops (`<= 75%` area) and intra-panel splices fall outside its design envelope and are honestly bounded by `SCOPE_CROSS_PANEL_ONLY` (not claimed as a forensic partial-crop/splice detector).

---

## 7. Phase 2/3 Readiness & Handoff to FlowCyto Dogfooding (`osi-handoff-v2`)

Prioritized action checklist before unblinding the **480 locked PMC figures** or assembling the **8 manuscript plates** via FlowCyto dogfooding:

1. **P0 — Execute the 41,000-Compound Chemistry Decision Fork:**
   - **Recommended (Option A):** Replace `scripts/editorial_generators/chem_kit.py` coordinate/wedge/`E`/`Z` layout with RDKit `Compute2DCoords` + `WedgeMolBonds` + Kekulé `NH` + strict SMILES validation, repair/quarantine the `842` invalid V2 SMILES, rebuild the 9 shards and `.fspack` archives, and verify `>= 99.5%` strict CIP `R`/`S` and `E`/`Z` fidelity with `paper/scripts/audit_chem_stereochem.py`.
   - **Fallback (Option B):** Explicitly rescope chemistry claims to connectivity-only depictions and remove the `842` invalid V2 SMILES before drafting manuscript tables.
2. **P0 — Upgrade PMC OA Acquisition to Archival High-Res Packages & Run Blinded Dual Annotation:**
   - Fetch archival high-resolution TIFF/PDF source figures (PMC OA FTP `oa_package` tarballs or publisher full-res endpoints) for the exact 600 manifest PMCIDs so `FIG-003` DPI evaluation reflects original submissions rather than `<= 800 px` S3 web JPEGs.
   - Complete blinded dual-annotator grading (`annotator_A` & `annotator_B`) on `dev_120` first to calibrate inter-rater agreement via `paper/blinded_grading_kit/score_agreement.py` (target `κ >= 0.80`), then score and unblind `locked_480` once in a single pre-registered evaluation pass.
3. **P1 — Catalog Polish & Search Performance:**
   - Rename the 3 Servier `"falcon"` tube titles to `"conical centrifuge tube"` (keeping search synonym mapping cleanly separated from display titles) and allowlist `"protein nanopore"` in the trademark scanner.
   - Add an inverted/trigram token index (or tiered chemistry search shard) to bring 77k/83k search latency from `~730 ms` p50 down to `< 50 ms`.
4. **P2 — Optional Inkscape CLI Cross-Check:**
   - Run `paper/scripts/run_export_roundtrip.py` on a host with `inkscape` CLI installed (MacBook or CI runner) to append Inkscape SVG→PDF parity alongside Poppler/Ghostscript.
5. **Phase 2/3 FlowCyto Dogfooding (`osi-handoff-v2`) & Manuscript Plate Assembly:**
   - Connect FlowCyto outputs (`osi-handoff-v2` linked panels + `DataBoundPlotNode` statistical overlays + `ParametricProteinNode` / verified CC0 icons) to assemble all 8 manuscript plates directly inside FigSmith.
   - Gate every manuscript figure through `figsmith audit --json` (`100/100` PASS, `0E/0W`) and external Poppler + Ghostscript + Pillow preflight checks before submission.
