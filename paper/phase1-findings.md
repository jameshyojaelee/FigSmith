# FigSmith Paper — Phase 0 & Phase 1 Audit Findings, Wave A–D Remediation & Phase 2 Readiness

- **Repository / Branch:** `FigSmith` (`feat/paper-phase0-phase1`)
- **Base Commit (plus Wave A–D uncommitted fixes verified live):** `ce2e299` (`ce2e29981912098cb39c2c28dfe3b4413d51ebca`)
- **Post-Fix Engine:** `figsmith 0.4.0` (`schema_version = 1.0.0`, binary SHA-256 `a208167e4e01f07baa7574c9c92ac0de715bda56125973190fbe41e0a2badddf`, **38** live MCP tools, **7** prompts, **8** resources)
- **Verified Evidence Artifacts (regenerated post-fix; every number below programmatically cross-checked with 0 mismatches):**
  - `paper/data/templates_95_preflix.json` (immutable pre-fix baseline on `figsmith-prefix`)
  - `paper/data/templates_95_postfix.json` (post-fix strict audit on `figsmith-postfix`)
  - `paper/data/controlled_3000.json` (3,050-case deduplicated deterministic adversarial conformance suite on `figsmith-postfix`)
  - `paper/data/pmc_120_dev_audit.json` (120-figure PMC OA dev-only diagnostic audit on `figsmith-postfix`; `locked_480` untouched)
  - `paper/data/chem_stereochem_audit.json` (post-W1-E 41,000-compound RDKit `2026.09.3` Fixed-H InChI stereochemical audit)
  - `paper/data/catalog_83k_audit.json` (post-W3-D 83,341-entry / 76,934-icon reconciliation, raw-vs-renorm IoU separation, 293-query MCP search scaling)
  - `paper/data/export_roundtrip.json` (16-preset × 8-format external parity + real parsed matplotlib SVG plot parity + real RCSB protein structural geometry + `FIG-013` adversarial/Western-blot FP suite)
  - `docs/public_validation_metrics.json` & `docs/PUBLIC_DATA_VALIDATION_REPORT.md` (8-track live public-data validation suite, `overall_status = PASS`)
  - `paper/manifests/pmc_600.json` & `paper/blinded_grading_kit/` (`RUBRIC.md`, leak-free `annotator_{A,B}_{dev_120,locked_480}.csv`, `score_agreement.py`)

---

## 1. Executive Summary & Go/No-Go Gate Status

Phase 0, Phase 1, and the Wave A–D audit-remediation cycle evaluated every claim of FigSmith using independent external verifiers (`RDKit 2026.09.3`, `Poppler 26.05.0`, `Ghostscript 10.01.2`, `Pillow 13.0.0`, `lxml 6.2.1`, `pypdf 7.4.2`, `python-pptx 1.0.2`, `matplotlib 3.11.2`). Two severe Phase-1 failures — **3.927% pre-rebuild stereochemical fidelity on the 41k chemistry library** and **catalog/search latency (`736.3 ms` p50), 184 shared-hash collisions, and `"falcon"` trademark leaks** — were remediated in Waves A–C and independently re-verified below. One Phase-1 experimental design flaw — **passing flattened single-panel PMC OA web JPEGs through an authoring-time scene-graph auditor** — has been resolved methodologically by **decoupling Phase 2** into (a) a human PMC OA defect-prevalence study on archival full-resolution figures and (b) automated `Reviewer #2` validation on native multi-panel vector/hybrid `.figsmith` scenes (`locked_480` remains strictly unblinded and untouched).

| Verification Track | Pre-Fix Phase-1 Baseline | Observed Post-Fix Result | Status | Primary Evidence |
| :--- | :--- | :--- | :---: | :--- |
| **95-Template Strict Audit & Restored Multimodal Plates** | `67/95` PASS (`5` review, `21` blocked, `2` incomplete, `14` null scores) | **`95/95` PASS** (`0` errors, `0` warnings, `0` incomplete, `0` null scores; `8,077` nodes, `723` icons, `69` zero-attribution; restored `linked_panel`/`scale_bar`/`provenance` across 5 plates) | **GO** | `paper/data/templates_95_{preflix,postfix}.json` |
| **Deduplicated Adversarial Conformance Suite (`FIG-001..015`)** | `3,000` cases with `1,186` verbatim duplicates, 6 omitted codes, invalid Wilson CIs | **`3,050/3,050`** 100% structurally unique (`0` duplicates): `3,000/3,000` isolated (`TP=1,500`, `FP=0`, `TN=1,500`, `FN=0`, `712/712` boundary, `3,000/3,000` `complete`), `40/40` multi-defect composites, `10/10` schema defense-in-depth, all 6 omitted codes + `CHIRALITY_INVERTED` verified (no Wilson CIs) | **GO** | `paper/data/controlled_3000.json` |
| **41,000-Compound RDKit Fixed-H Stereochemical Rebuild** | **NO-GO pre-rebuild:** `842` invalid SMILES; `3.927%` strict CIP `R`/`S`; `33.424%` `E`/`Z`; `36.9%` backwards wedges | **ALL HARD GATES PASSED:** `39,400/39,400` (`100.0%`) RDKit-valid SMILES, raw SVG sanitized, Fixed-H constitutional, IUPAC GR-2.1.2 H, formula & MW; **`12,700/12,700` (`100.0%`)** strict CIP `R`/`S` (`48,886/48,886` centers; `0/48,934` backwards wedges); **`3,814/3,814` (`100.0%`)** `E`/`Z`; `39,384/39,400` (`99.959%`) full Fixed-H InChI (`1,000/1,000` V3); `1,600` typed inorganic schematics; `0` duplicates | **GO** | `paper/data/chem_stereochem_audit.json` |
| **83,341-Entry / 76,934-Icon Catalog, Norm IoU & MCP Search** | `83,433` entries (`184` shared-hash collisions), `736.3 ms` p50 search, `3` `"falcon"` leaks | **`83,341`** entries / **`79,880`** unique IDs = **`79,880`** unique `sha256_norm` (**`0` hash collisions**); web 2-pack **`76,934`** (`56,934` + `20,000`); **`0` trademark leaks**; live unseen raw `30/30` active (median IoU `0.9539`, `0` fallbacks); `293`-query 8-pack search **`0.821 ms` p50** (`~897×` faster), `100.0%` hit, `98.0%` `true P@1`/`P@5`, `0.0%` gold chem dilution | **GO** *(note: `17/500` legacy bioicons renorm fallbacks disclosed)* | `paper/data/catalog_83k_audit.json` |
| **16-Preset Export Parity & V4 Bio/Plot/FIG-013 Benchmarks** | `126/126` exports; hollow protein `path >= 10` check; unparsed mpl SVG; `16×16` FIG-013 | **`125/125`** permitted exports PASS + **`3/3`** PLOS-PACE disallowed formats blocked by `FIG-014 FORMAT` (`128/128` matrix pass); strict UTF-8 `IC₅₀`; PLOS step-down `7.7937 MB` (`7.4327 MiB`); **`7/7`** real parsed `matplotlib` SVG plot parity (`max 0.000098 mm`, all biostats pass); **`15/15`** PDB/mmCIF + real structural geometry (`1CRN`/`4OO8`/`6VXX`); `FIG-013` `8/8` D4 + inverted blot + blue DAPI + zoom spoof + **`0/10` Western-blot FPs** | **GO** *(optional Inkscape CLI deferred)* | `paper/data/export_roundtrip.json` |
| **8-Track Live Public-Data Validation Suite** | Broken (`KeyError: 'hit_at_5'`, missing `raw` cache, stale `35`-tool count) | **`overall_status = PASS`** across all 8 tracks: **`38/38`** MCP tools, `7/7` prompts, `8/8` resources, `95/95` templates, `16/16` presets, `0` trademark leaks, `1,199/1,200` fallback corpus (`niaid_866` firewall depth-4 rejection disclosed) | **GO** | `docs/public_validation_metrics.json`, `docs/PUBLIC_DATA_VALIDATION_REPORT.md` |
| **600-Figure PMC OA Frame & Decoupled Phase-2 Study** | `<= 800 px` S3 web JPEGs saturated `FIG-003` (`120/120`); annotator CSVs leaked metadata; 6 bugs in `score_agreement.py` | `locked_480` **strictly untouched**; all 6 scoring bugs fixed (cluster-bootstrap CIs, exact `(rule, code)` mapping, 3×3 contingency); leak-free `annotator_{A,B}` CSVs regenerated; Phase 2 formally **decoupled** (archival high-res human prevalence vs native vector/hybrid automated validation) | **AMBER (PHASE 2 READY)** *(requires archival high-res fetch + dual human grading)* | `paper/manifests/pmc_600.json`, `paper/data/pmc_120_dev_audit.json`, `paper/blinded_grading_kit/` |

---

## 2. 95-Template Strict Audit & Restored Multimodal Rule Applicability

Comparing the frozen pre-fix baseline (`paper/data/templates_95_preflix.json` on `figsmith-prefix`) against the post-fix audit (`paper/data/templates_95_postfix.json` on `figsmith-postfix`):

| Category / Directory | Total | Pre-Fix Pass | Pre-Fix Review | Pre-Fix Blocked | Pre-Fix Incomplete | Pre-Fix Null Score | Post-Fix Pass | Post-Fix Errors / Warnings / Null |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `v1` (`pathways`) | `10` | `4` | `0` | `6` | `0` | `1` | **`10`** | `0 / 0 / 0` |
| `v1` (`plates`) | `10` | `0` | `0` | `10` | `0` | `10` | **`10`** | `0 / 0 / 0` |
| `v1` (`workflows`) | `10` | `5` | `1` | `2` | `2` | `3` | **`10`** | `0 / 0 / 0` |
| `editorial_v2` | `6` | `2` | `3` | `1` | `0` | `0` | **`6`** | `0 / 0 / 0` |
| `showcase_v2` | `16` | `13` | `1` | `2` | `0` | `0` | **`16`** | `0 / 0 / 0` |
| `v3_figures` | `40` | `40` | `0` | `0` | `0` | `0` | **`40`** | `0 / 0 / 0` |
| `v4_fusion` | `3` | `3` | `0` | `0` | `0` | `0` | **`3`** | `0 / 0 / 0` |
| **Total** | **`95`** | **`67`** | **`5`** | **`21`** | **`2`** | **`14`** | **`95`** | **`0 / 0 / 0`** |

**Post-fix template corpus inventory & per-rule applicability (`paper/data/templates_95_postfix.json`):**
- **Inventory:** `8,077` total nodes, `723` icon placements, `69` zero-attribution templates, **`5` templates with real `linked_panel` + `provenance` fixtures** (`corpus/templates/plates/fixtures/` + `.figsmith-cache/`), **`4` templates with calibrated `scale_bar` nodes**, **`14` templates with `DataBoundPlotNode`**, `0` with `ParametricProteinNode` (proteins are independently benchmarked on real RCSB PDB/mmCIF structures in Section 6.3).
- **Exact per-rule applicability across all 95 templates (`0` `incomplete` across all 15 rules):**
  - `FIG-001`, `FIG-002`, `FIG-004`, `FIG-005`, `FIG-006`, `FIG-008`, `FIG-010`, `FIG-014`, `FIG-015`: **`95` complete / `0` not_applicable**
  - `FIG-007`: **`74` complete / `21` not_applicable** (single-panel schematics without multi-panel grids)
  - `FIG-011`: **`8` complete / `87` not_applicable** (`5` linked-panel plates + `3` provenance-bound `v4_fusion` plots)
  - `FIG-003`, `FIG-012`, `FIG-013`: **`5` complete / `90` not_applicable** (restored real multimodal plates, up from `0` in the pre-Wave-C draft!)
  - `FIG-009`: **`4` complete / `91` not_applicable** (restored microscopy plates with calibrated scale bars, up from `0`!)

---

## 3. Deduplicated Deterministic Adversarial Conformance Suite (`FIG-001..FIG-015`)

**Methodological framing (correcting Phase-1 `R01-MAJOR-04` and `R02-F-01`):** `paper/scripts/run_controlled_3000.py` (`seed = 20261229`, `paper/data/controlled_3000.json`) is a **deterministic software-engineering and mathematical adversarial conformance suite**, NOT a random sample from published scientific figures. Accordingly, all invalid i.i.d. binomial Wilson confidence intervals have been removed; we report exact deterministic pass counts and rates across **3,050 100% structurally unique test documents** (`0` verbatim duplicates, verified by canonical JSON SHA-256 after stripping `documentId`/`title` — eliminating all `1,186` verbatim duplicates from Phase 1).

**Headline conformance result (`all_conformance_gates_passed = true`, `15.03 s` across 32 workers):**
- **Isolated 15-rule suite (`3,000` unique cases = `100` pos + `100` neg per rule):** `TP = 1,500`, `FP = 0`, `TN = 1,500`, `FN = 0` (**`3,000/3,000` = `100.0%` exact rule + code + node ID match**), **`3,000/3,000`** target `check.status == "complete"`, **`3,000/3,000`** `report.status != "incomplete"`, **`3,000/3,000`** info assertions passed, **`0`** off-target findings on negatives, **`712/712` (`100.0%`)** near-threshold boundary pass rate (latency p50 `19.72 ms`, p95 `176.85 ms`, p99 `3,889.48 ms`).
- **Multi-defect composite scenes (`40` unique cases):** **`20/20`** 5-rule simultaneous positive composites (`FIG-001 + FIG-004 + FIG-006 + FIG-008 + FIG-010` all detected without masking) and **`20/20`** clean 4-panel multimodal composites (`0` findings across `DataPlot` + calibrated microscopy + `ScaleBar` + `ParametricProtein` + `Icon` + Western blot).
- **Schema defense-in-depth (`10` unique cases for `FIG-005 INVALID_BOUNDS`):** **`10/10`** malformed `DataBoundPlotNode` ranges (`xRange[0] >= xRange[1]` or `yRange[0] >= yRange[1]`) are rejected at JSON schema load (`INVALID_INPUT` in `crates/figsmith-core/src/schema.rs`), confirming `FIG-005 INVALID_BOUNDS` is a defense-in-depth invariant unreachable from valid `.figsmith` files.
- **All 6 previously omitted codes + `CHIRALITY_INVERTED` live-verified:** `FIG-003:LINE_DPI` (`20`), `FIG-005:INVALID_BOUNDS` (`10` schema-defended), `FIG-010:CREDITS_PRESENT` (`200`), `FIG-013:SCOPE_CROSS_PANEL_ONLY` (`975`), `FIG-014:SIZE` (`10`), `FIG-014:STEPPED_DOWN` (`17`), `FIG-015:CHIRALITY_INVERTED` (`15`).

### 3.1 Exact Per-Rule Conformance Table (Authoritative Rule Names from `auditor.rs`)

| Rule | Authoritative Rule Scope (`crates/figsmith-core/src/auditor.rs`) | Pos (`TP / FN`) | Neg (`TN / FP`) | Exact Pass | Boundary Pass | `check == complete` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `FIG-001` | Effective print type size (incl. shear/SVD, `DataPlot` ticks, scaled linked SVGs) | `100 / 0` | `100 / 0` | `200 / 200` | `95 / 95` | `200 / 200` |
| `FIG-002` | Glyph coverage & portable font families (incl. `DataPlot` & linked SVG CSS lists) | `100 / 0` | `100 / 0` | `200 / 200` | `n/a (categorical)` | `200 / 200` |
| `FIG-003` | Embedded raster DPI (`LOW_DPI`, `LINE_DPI`, `PLOS_HIGH`) & aspect (`STRETCH`) | `100 / 0` | `100 / 0` | `200 / 200` | `133 / 133` | `200 / 200` |
| `FIG-004` | CVD-safe categorical colors (Machado 2009 + Brettel 1997 tritan) & perceptual R/G | `100 / 0` | `100 / 0` | `200 / 200` | `70 / 70` | `200 / 200` |
| `FIG-005` | Text overlap (exact OBB), panel clipping & obscuring (incl. `DataPlot` & `<g opacity>`) | `100 / 0` | `100 / 0` | `200 / 200` | `50 / 50` | `200 / 200` |
| `FIG-006` | Artboard width/height (`plos-pace` `66.8–190.5 mm`), caption space & `OUTSIDE` geometry | `100 / 0` | `100 / 0` | `200 / 200` | `65 / 65` | `200 / 200` |
| `FIG-007` | Panel letters, label size & grid alignment jitter | `100 / 0` | `100 / 0` | `200 / 200` | `80 / 80` | `200 / 200` |
| `FIG-008` | Hairline strokes (incl. world-space `Connector` & shear) & WCAG contrast (incl. opacity/halo/group) | `100 / 0` | `100 / 0` | `200 / 200` | `53 / 53` | `200 / 200` |
| `FIG-009` | Calibrated scale bars on microscopy panels (`NO_BAR`, `BAD_BAR`) | `100 / 0` | `100 / 0` | `200 / 200` | `55 / 55` | `200 / 200` |
| `FIG-010` | License gate & credit ledger (`CREDIT`, `CREDITS_PRESENT` info) | `100 / 0` | `100 / 0` | `200 / 200` | `n/a (categorical)` | `200 / 200` |
| `FIG-011` | Provenance staleness & media integrity (linked panels + `DataPlot` `sourceFile`) | `100 / 0` | `100 / 0` | `200 / 200` | `n/a (categorical)` | `200 / 200` |
| `FIG-012` | Upstream audit roll-up (`UPSTREAM_ERROR`, `UPSTREAM_WARNING`) | `100 / 0` | `100 / 0` | `200 / 200` | `n/a (categorical)` | `200 / 200` |
| `FIG-013` | Visible raster duplication screening (D4, inverted blot, blue DAPI, zoom spoof, blot FP) | `100 / 0` | `100 / 0` | `200 / 200` | `n/a (categorical)` | `200 / 200` |
| `FIG-014` | Target-format preflight & size budget (`FORMAT`, `SIZE`, `STEPPED_DOWN`) | `100 / 0` | `100 / 0` | `200 / 200` | `56 / 56` | `200 / 200` |
| `FIG-015` | Plot distortion, connector clutter, caption refs & protein chirality (`CHIRALITY_INVERTED`) | `100 / 0` | `100 / 0` | `200 / 200` | `55 / 55` | `200 / 200` |
| **Total (Isolated)** | **All 15 rules (`0` verbatim duplicates)** | **`1,500 / 0`** | **`1,500 / 0`** | **`3,000 / 3,000`** | **`712 / 712`** | **`3,000 / 3,000`** |

**Adversarial stress families embedded in the 3,000 isolated cases (all `100.0%` pass):** `dataplot_node` (`130/130`), `omitted_codes` (`160/160`), `rotated_geometry` (`75/75`), `fig013_adversarial` (`70/70`, incl. `30/30` independent Western blots with `0%` FPs), `linked_svg_transform` (`60/60`), `plos_width_range` (`60/60`), `protein_node` (`60/60`), `extra_strokes_translucent` (`50/50`), `group_isolation` (`37/37`), `text_opacity_and_halo` (`33/33`), `connector_scaled_group` (`30/30`), `shear_svd` (`25/25`), and `cvd_perceptual_rg` (`20/20`).

---

## 4. 600-Figure PMC Open-Access Frame, Dev-120 Diagnosis & Decoupled Phase-2 Study

- **Manifest (`paper/manifests/pmc_600.json`):** `600` figures from `600` distinct commercial-OA articles across `101` journals (`120` dev / `480` locked strictly untouched; `locked_split_touched: false`).
- **Correction of Phase-1 resolution claim:** In `paper/manifests/pmc_600.json`, **`591 / 600`** figures have `width_px <= 800`, while **`9 / 600`** (all in `locked_480`) exceed `800 px` (ranging from `1,500 × 1,339` up to `6,633 × 2,292` and `5,924 × 7,837`).
- **Exact dev-120 pixel & effective-DPI distributions (`paper/data/pmc_120_dev_audit.json`, fixed even-$n$ medians via `statistics.median`):**
  - `width_px`: min `202`, median **`733.5`**, p90 **`790.4`**, max `800`.
  - `height_px`: min `147`, median **`559.5`**, max `2,154`.
  - Embedded EXIF DPI tags: `61` at `300×300`, `31` at `600×600`, `17` none, `11` other.
  - Effective print DPI at journal 2-column width: min **`49.53`**, p25 **`103.72`**, median **`110.275`**, p75 **`134.593`**, max **`273.56`** (`120/120` below `300 DPI`).
- **Diagnostic dev-120 audit outcome (proving single-panel raster modality mismatch):**
  - `120/120` `audit` blocked (`FIG-003 error:LOW_DPI = 120/120`, `warning:LINE_DPI = 33/120`), `120/120` `preflight-report` failed.
  - `FIG-009 error:NO_BAR = 24/24` regex-classified microscopy figures (`20.0%` overall) — fires deterministically ONLY because `embeddedBarVerified = false` is hardcoded when wrapping raw rasters, NOT from pixel-level scale-bar detection.
  - `FIG-006 warning:CAPTION_SPACE = 7/120` (`5.83%`).
  - `FIG-011`, `FIG-013`, `FIG-014` (`120/120` complete, `0` findings); `FIG-015` (`33/120` complete, `0` findings); vector rules `FIG-001/002/004/005/007/008/010/012` cleanly `not_applicable` (`120/120`).
- **Decoupled Phase-2 design & hardened blinded grading kit (`paper/blinded_grading_kit/`):**
  - Because `0/8` human rubric categories have a valid, non-constant automated `Reviewer #2` classifier on flattened single-panel web JPEGs, Phase 2 cleanly **decouples**: (1) the blinded dual-annotator **PMC OA human defect-prevalence study** (upgraded to archival high-res TIFF/PDF via `fetch_pmc_600.py --from-manifest`, excluding rebuttal `sa*fig*`, appendix, boxed, and third-party copyrighted figures) from (2) **automated `Reviewer #2` validation** on native multi-panel vector/hybrid `.figsmith` scenes.
  - `score_agreement.py` has been hardened (strict duplicate/typo/key-alignment assertions, `cohens_kappa` returns `None` on `0/0` zero variance, `F1 = 0.0` on `TP = 0`, exact `(rule, code)` mapping preventing `FIG-003 LOW_DPI` from polluting `aspect_distortion`, full 3×3 contingency accounting with conditional and end-to-end metrics, and stratified figure-level cluster-bootstrap 95% CIs replacing Wilson CIs).
  - Leak-free `annotator_{A,B}_{dev_120,locked_480}.csv` contain ONLY `blind_id`, `blind_image`, and redacted `caption_text` (zero `pmcid`/`figure_id`/journal/split leaks); sealed blinding keys reside strictly outside Git.

---

## 5. 41,000-Compound RDKit Fixed-H Stereochemical Audit (Post-W1-E Rebuild)

**Historical Phase-1 baseline disclosure:** Prior to Wave A (`W1-E`), the initial Phase-1 RDKit audit revealed critical stereochemical failures in the custom `chem_kit.py` renderer: `842` invalid V2 SMILES, only `3.927%` (`380/9,676`) strict tetrahedral CIP `R`/`S` exact match (`36.908%` backwards wedges), and `33.424%` (`741/2,217`) `E`/`Z` match. **Option A was executed in Wave A (`W1-E`):** `scripts/editorial_generators/chem_kit.py` was rebuilt on RDKit `2026.09.3` (`Chem.MolFromSmiles`, `rdDepictor.Compute2DCoords`, `Chem.WedgeMolBonds`, explicit IUPAC GR-2.1.2 Kekulé heteroatom H), all 9 chemistry shards (`41,000` records) were regenerated and deduplicated, and `paper/scripts/audit_chem_stereochem.py` (`v2_hardened_fixed_h_no_nh_rescue`, `4.94 s`) verified every record (`paper/data/chem_stereochem_audit.json`, **`ALL_HARD_GATES_PASSED: true`**).

### 5.1 Quantitative Post-Rebuild Breakdown (`paper/data/chem_stereochem_audit.json`)

| Metric | All 41k (`9` shards) | V2 40k (`shard_v2_13..20`) | V3 1k (`shard_v3_16`) |
| :--- | :---: | :---: | :---: |
| Total records | `41,000` | `40,000` | `1,000` |
| Records with SMILES / typed inorganic schematics | `39,400` / `1,600` | `38,400` / `1,600` | `1,000` / `0` |
| RDKit-valid source SMILES (`0` invalid) | **`39,400 / 39,400` (`100.0%`)** | `38,400 / 38,400` (`100.0%`) | `1,000 / 1,000` (`100.0%`) |
| Raw SVG RDKit-sanitized (no NH rescue) | **`39,400 / 39,400` (`100.0%`)** | `38,400 / 38,400` (`100.0%`) | `1,000 / 1,000` (`100.0%`) |
| Fixed-H constitutional match (`%` of valid SMILES) | **`39,400 / 39,400` (`100.0%`)** | `38,400 / 38,400` (`100.0%`) | `1,000 / 1,000` (`100.0%`) |
| IUPAC GR-2.1.2 heteroatom-H compliant | **`39,400 / 39,400` (`100.0%`)** | `38,400 / 38,400` (`100.0%`) | `1,000 / 1,000` (`100.0%`) |
| Reported formula & MW match RDKit | **`39,400 / 39,400` (`100.0%`)** | `38,400 / 38,400` (`100.0%`) | `1,000 / 1,000` (`100.0%`) |
| **Strict tetrahedral CIP `R`/`S` (molecules)** | **`12,700 / 12,700` (`100.0%`)** | `12,462 / 12,462` (`100.0%`) | `238 / 238` (`100.0%`) |
| **Strict tetrahedral CIP `R`/`S` (chiral centers)** | **`48,886 / 48,886` (`100.0%`)** | `48,354 / 48,354` (`100.0%`) | `532 / 532` (`100.0%`) |
| **`E`/`Z` double-bond stereo exact (molecules)** | **`3,814 / 3,814` (`100.0%`)** | `3,762 / 3,762` (`100.0%`) | `52 / 52` (`100.0%`) |
| **Full Fixed-H InChI exact match (strict)** | **`39,384 / 39,400` (`99.959%`)** | `38,384 / 38,400` (`99.958%`) | `1,000 / 1,000` (`100.0%`) |
| Flat steroids (`0` allowed) | **`0`** | `0` | `0` |

**Diagnostic & deduplication verification:**
- **Wedge orientation (`48,934` rendered wedges/dashes):** `48,925` forward (narrow tip on chiral center), `9` between two chiral centers, **`0` (`0.0%`) backwards IUPAC violations**.
- **Global deduplication across all 41,000 records:** `41,000` unique IDs (`0` duplicates), `39,400` unique Fixed-H InChIKeys (`0` duplicates), `41,000` unique SVG geometry hashes (`0` duplicates).
- **Stereoisomer family separation (`1,444` families, `4,095` stereoisomers, `6,475` pairs):** **`6,475 / 6,475` (`100.0%`)** pairs have both members rendered exact (`0` pixel-identical pairs, `0` collapsed InChIs, `0` swapped enantiomers).
- **Inorganic coordination schematics (`shard_v2_20.jsonl.zst`):** `1,600 / 1,600` typed `chemistry_inorganic_schematic` with formula & MW, `120 / 120` porphyrins with 11 double bonds, `0` unknown glyphs, `0` overlapping atoms (`< 0.15`), `0` clipped viewBoxes.
- **Exact residual caveat disclosed (`16 / 39,400` = `0.041%`):** Sixteen V2 SMILES with unspecified alkene geometry acquire a fixed 2D `E`/`Z` conformation in the rendered SVG (`spurious_ez_count = 16`, `0` on V3), accounting for the entire gap between `39,384/39,400` (`99.959%`) full Fixed-H InChI and `100.0%`.
- **Per-chemical-class counts (exact post-rebuild `n`, all `100.0%` raw-sanitized & Fixed-H constitutional):** `achiral_no_stereo` (`24,225`), `fused_ring_systems` (`12,092`), `multi_chiral_center` (`11,073`), `sugars_carbohydrates` (`6,440`), `ez_alkenes` (`3,814`), `charged` (`3,707`), `zwitterionic` (`3,201`), `amino_acids_peptides` (`3,012`), `single_chiral_center` (`1,627`), `steroids` (`621`), `multicharged` (`1`).

---

## 6. 83,341-Entry / 76,934-Icon Catalog, Normalization IoU & Sub-ms MCP Search

All post-W3-D measurements come directly from `paper/data/catalog_83k_audit.json` run on `figsmith-postfix` and rebuilt `norm_bench` (`54.59 s`).

### 6.1 Multi-Pack Catalog Reconciliation & Zero-Leak Trademark Firewall
- **All 8 `.fspack` packs (`corpus/packs/`):** **`83,341`** total manifest entries (`pack-core-hero` `56,934`, `pack-editorial-v3` `20,000`, `pack-bioicons-community` `2,264`, `pack-zero-attribution-cc0` `1,761`, `pack-niaid-bioart` `818`, `pack-reactome-molecular` `647`, `pack-health-clinical-cc0` `482`, `pack-scidraw-models` `435`).
- **Cross-pack deduplication & zero hash collisions:** `3,461` cross-pack duplicate ID extra entries across `2,879` multi-pack IDs (`0` hash divergences) → **`79,880` unique icon IDs = `79,880` unique `sha256_norm` SVGs** (**`0` shared-hash collision groups**, down from `184` extra entries pre-W3-D!). Integrity: `0` missing SVGs, `0` SHA-256 mismatches, `79,880/79,880` (`100.0%`) XML well-formed & firewall pass, `0` disallowed SPDX licenses (`76,995/79,880` = `96.39%` zero-attribution eligible: `76,185` CC0-1.0, `810` US-Gov-PD, `1,520` CC-BY-4.0, `1,357` CC-BY-3.0, `8` MIT).
- **Web 2-pack catalog (`pack-core-hero` + `pack-editorial-v3`):** **`76,934`** unique icon IDs = `76,934` unique `sha256_norm` SVGs (`40,000` chemistry `fs_ed_chm_*` + `36,934` non-chemistry; `75,816/76,934` = `98.55%` zero-attribution; exact SHA-256 parity with `apps/web/public/` and exact 1:1 ID parity with `v4_search_index`; `2,946` specialty-only IDs reside solely in the other 6 packs).
- **Trademark firewall audit (`83,341` entries across `id`, `title`, `author`, AND `semantics.synonyms`):** **`0` brand leaks** (all 3 Phase-1 `"falcon"` leaks scrubbed; denylist expanded with `falcon`, `illumina`, `sybr`, `matrigel`, `ficoll`, `sephadex`, `tween-80`).

### 6.2 Normalization Fidelity: Raw→Norm vs. Re-Normalization Idempotency (`norm(norm(x))`)

| Measurement Type & Cohort | Total | Actively Restyled (`n` / `%`) | Active Silhouette IoU (Median / Mean / P10) | Active FG Recall (Median / Mean) | Kill-Switch Fallback (`n` / `%`) | Pre-Fallback IoU (Median / Mean) | Pre-Classified Verbatim (`n` / `%`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Raw → Norm:** Historical `ingest_report` (1,206 raw upstream SVGs) | `1,206` | `1,032` (`85.57%`) | **`0.9830` / `0.9581` / `0.8925`** *(pooled `0.9940`)* | — | `100` (`8.29%`) | *(post-fallback `1.000`)* | `74` (`6.14%`) |
| **Raw → Norm:** Live unseen public raw SVGs (PhyloPic + Reactome) | `30` | **`30` (`100.0%`)** | **`0.9539` / `0.9491` / `0.8535`** | **`1.0000` / `1.0000`** | **`0` (`0.00%`)** | — | `0` (`0.00%`) |
| **Re-Norm Idempotency (`norm(pack_svg)`):** Stratified corpus (`500`) | `500` | `429` (`85.80%`) | **`1.0000` / `0.9967` / `0.9922`** *(pooled `1.0000` / `0.9972`)* | **`1.0000` / `0.9990`** | **`17` (`3.40%`)** *(down from `50` / `10.0%`)* | `0.9000` / `0.8814` | `54` (`10.80%`) |

*Honest disclosure:* Re-normalizing already-packed SVGs (`norm(pack_svg)`) dropped kill-switch fallback from `50/500` (`10.0%`) pre-W1-C to `17/500` (`3.40%`) post-W1-C, and live unseen raw SVGs dropped to `0/30` fallbacks (`30/30` actively restyled, `1.0000` foreground recall). The residual `17/500` fallbacks occur on legacy pre-W1-C `pack-bioicons-community` icons containing deeply nested matrix transforms; those icons safely fall back verbatim without silhouette loss.

### 6.3 293-Query Live MCP Ontology Search Scaling & Token-Bounded Accuracy
Evaluated via `figsmith-postfix mcp stdio` across `293` queries (`50` gold-labeled biomedical queries with token-boundary matching fixing the `"er"`→`"sERviER"` substring bug, `233` ontology/wet-lab queries, and `10` trademark probes):

| Search Arm | Entries | Startup Load | Overall Hit Rate (`293`) | `true P@1` (`50` gold) | `true P@5` (`50` gold) | `Hit@5` (`50` gold) | `MRR@5` | Chem Dilution (Gold / All 293) | Latency p50 / p95 / p99 | Trademark Leaks |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `web_2_packs_bio_only_36934` | `36,934` | `2.168 s` | `98.29%` (`288/293`) | `98.0%` | `97.6%` | `98.0%` | `0.980` | `0.0%` / `0.00%` | `0.172 / 1.221 / 9.570 ms` | **`0`** |
| `web_2_packs_76934` | `76,934` | `4.038 s` | `98.29%` (`288/293`) | `98.0%` | `97.6%` | `98.0%` | `0.980` | `0.0%` / `0.35%` | `0.213 / 2.396 / 9.676 ms` | **`0`** |
| `bio_only_8_packs_43341` | `43,341` | `4.961 s` | `100.0%` (`293/293`) | `98.0%` | `98.0%` | `98.0%` | `0.980` | `0.0%` / `0.00%` | `0.595 / 1.817 / 11.875 ms` | **`0`** |
| `full_8_packs_83341` | `83,341` | `9.785 s` | **`100.0%`** (`293/293`) | **`98.0%`** | **`98.0%`** | **`98.0%`** | **`0.980`** | **`0.0%`** / `0.14%` | **`0.821 / 4.033 / 16.038 ms`** | **`0`** |

Wave C's inverted search index reduced 8-pack p50 query latency from `736.3 ms` to **`0.821 ms`** (~**897×** speedup) while raising `true P@1` from `84.0%` to **`98.0%`**, `true P@5` from `68.4%` to **`98.0%`**, and maintaining **`0.0%`** gold-query chemistry dilution and **`0`** trademark leaks.

---

## 7. 16-Preset Export Parity, Real `matplotlib` SVG Plot Parity, Structural Protein Geometry & `FIG-013`

All measurements come directly from `paper/data/export_roundtrip.json` (`all_gates_passed = true`, exit code `0`, `117.36 s`) verified with **Poppler `26.05.0`**, **Ghostscript `10.01.2`**, **Pillow `13.0.0`**, **lxml `6.2.1`**, **pypdf `7.4.2`**, **python-pptx `1.0.2`**, **numpy `2.5.5`**, and **matplotlib `3.11.2`** (`inkscape_cli_available = false`).

### 7.1 All 16 Journal Presets × 8 Export Formats
- **Scorecard:** **`125 / 125` (`100.0%`)** permitted exports PASS (`16/16` PDF, SVG, AI-SVG, TIFF, EPS; `15/15` CMYK-JPEG, PPTX, PNG) plus **`3 / 3`** PLOS-PACE disallowed formats (`png`, `cmyk-jpeg`, `pptx`) verified intentionally blocked by `FIG-014 FORMAT` (`rc = 4`) → **`128 / 128` matrix cells PASS (`0` failures)**.
- **Strict Unicode & press-ready verification:** Every PDF passes strict UTF-8 `IC₅₀`, `ΔΔCt`, and `⇌` extraction (`pdftotext`), 100% embedded `Arimo` + `STIX Two Math` subsets (`pdffonts`), and `pdftoppm` rasterization; every CMYK JPEG verifies `mode = CMYK`, Adobe APP14, and embedded CMYK ICC profile.
- **Max dimensional errors across all 16 presets:** PDF MediaBox **`0.00004 pt`**, SVG physical mm **`0.00000 mm`**, AI-SVG 72-DPI ViewBox **`0.00005 pt`** (`0.000%` shrink), EPS HiResBoundingBox **`0.00005 pt`**.
- **PLOS-PACE high-res automatic DPI step-down stress test:** **PASS** — `132.1 × 215.0 mm` NIH HeLa fluorescence plate stepped down from `600 → 300 DPI`, producing `1,560 × 2,539 px` 3-channel RGB LZW TIFF (`compression_tag = 5`, `0` alpha channels, `2,580 B` `sRGB IEC61966-2.1 (FigSmith CC0)` ICC profile) at `7,793,714 bytes` = **`7.7937 MB` (SI decimal)** / **`7.4327 MiB` (binary)** (below the `10 MB` SI PACE cap).

### 7.2 `DataBoundPlotNode` Parity vs. Real Parsed `matplotlib 3.11.2` SVGs (All 7 Kinds)
Every `DataPlotKind` was compared directly against coordinates parsed from real rendered `mpl_{kind}.svg` files (NOT `ax.transData` alone) plus analytical checks — **`7 / 7` PASS**, overall max residual **`0.000098 mm`** (`< 0.1 mm` gate):

| Plot Kind | Max Error vs Real `mpl` SVG (mm) | Max Error vs Analytical (mm) | Biostatistical & Clipping Invariants Verified | Status |
| :--- | :---: | :---: | :--- | :---: |
| `scatter` | `0.000079` | `0.000079` | OLS trend line + translucent 95% $t$-CI band present | **PASS** |
| `volcano` | `0.000064` | `0.000065` | 3 dashed threshold reference lines (`x = ±1`, `y = 1.301`) | **PASS** |
| `dot_plot` | `0.000041` | `0.000041` | Area-proportional radius scaling: `r(1.0)/r(0.25) = 2.0000` (exact **Lie Factor = `1.0000`**) | **PASS** |
| `violin_box` | `0.000025` | `0.000042` | Tukey Q1/Q2/Q3 box & median + 2 KDE polygons strictly clipped inside `yRange` | **PASS** |
| `kaplan_meier` | `0.000063` | `0.000063` | Horizon clipped at `xRange[1]` (no mortality cliff) + `2` disjoint CI segments across missing `(yLow, yHigh)` | **PASS** |
| `dose_response` | `0.000098` | `0.000098` | `18` replicates aggregated into `6` dose means + SD whiskers + smooth curve clipped inside `plot_rect` | **PASS** |
| `bar_points` | `0.000059` | `0.000059` | Sample SD ($n - 1$) whisker max err `0.00004 mm` + multi-series non-overlapping dodge verified | **PASS** |

### 7.3 `ParametricProteinNode` Structural Geometry Verification (`1CRN`, `4OO8`, `6VXX`)
All **`15 / 15`** renders (`4` PDB styles + mmCIF `cartoon_ribbon` × 3 RCSB structures) passed XML validation AND real structural-biology geometry assertions directly on exported SVGs:

| PDB ID | Macromolecule | Atoms / Cα / nt / Chains | `cartoon_ribbon` Paths (PDB == mmCIF) | `goodsell` / `tube` / `dots` Paths | Structural Geometry Assertions Verified |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `1CRN` | Crambin (46 aa) | `327 / 46 / 0 / 1` | `810 / 810` | `447 / 802 / 1,640` | `201` ribbon quads, **`0` concave**, **`0` self-crossing** (canonical & 90° ortho), face-to-edge width ratio **`1.2575`**, PDB==mmCIF quad parity |
| `4OO8` | SpCas9–sgRNA–DNA | `24,009 / 2,464 / 238 / 6` | `103,167 / 103,167` | `16,944 / 47,462 / 35,247` | **`238` nt** chains `B,C,E,F` rendered (**`+24,631` NA ribbon quads**: `37,323` full vs `12,692` protein-only), **`75/75` `3_10` helix PDB==mmCIF parity**, Goodsell culled **`6,922`** disks (`< 9,500`) |
| `6VXX` | SARS-CoV-2 Spike trimer | `22,812 / 2,916 / 0 / 3` | `52,374 / 52,374` | `10,508 / 51,097 / 30,626` | **`66/66` `3_10` helix PDB==mmCIF parity**, PDB==mmCIF quad parity, **`LYS444→GLY447` `4.113 Å` C–N break** yields **`2` disjoint ribbon components** on res 440–452 |

### 7.4 `WorkspaceDuplicationScanner` (`FIG-013`) Whole-Panel D4 Scope & Honest Limitations
Post-W2-D algorithm: exact SHA-256 + `32×32` per-channel variance-normalized grid (`max(std_r, std_g, std_b, std_luma) >= 2.0`) + doubly-centered 2D Laplacian residual gating + signed D4 dihedral `|NCC| >= 0.96` (`Error` for exact/near-1.0, `Warning` for heuristic cross-file matches).
- **D4 dihedral group invariance:** **`8 / 8` (`100.0%`)** detected (`error`, score `1.0`).
- **Adversarial duplication & false-positive controls:**
  - Inverted Western blot (`255 - I`): **detected** (`error`, score `1.0`).
  - Sparse blue-channel DAPI (90° rotated): **detected** (`warning`, score `0.996784`).
  - Zoom spoof (`cropRect.w = 0.999998`): **detected** (`error`, score `1.0`).
  - **10 independent multi-lane Western blot pairs:** **`0 / 10` (`0.0%`) false positives** (`0` warnings, `0` blocking errors).
  - Unrelated NIH microscopy control: `detected = False` (`32×32 |NCC| = 0.095781`).
  - Intra-panel splice control (25% linear / 6.25% area): `detected = False` with `SCOPE_CROSS_PANEL_ONLY` info notice verified (`honest_boundary_verified = True`).
- **Crop-overlap sensitivity curve (`32×32` + Laplacian gating — explicit scope boundary):**

| Requested Overlap | By Area Overlap (`detected` / `32×32 D4 |NCC|`) | By Linear Side (`detected` / `32×32 D4 |NCC|`) |
| :---: | :---: | :---: |
| `100%` | **`True`** (`1.000000`) | **`True`** (`1.000000`) |
| `90%` | `False` (`0.928392`) | `False` (`0.806649`) |
| `75%` | `False` (`0.739535`) | `False` (`0.535295`) |
| `60%` | `False` (`0.567735`) | `False` (`0.340337`) |
| `50%` | `False` (`0.490583`) | `False` (`0.206108`) |
| `40%` | `False` (`0.394252`) | `False` (`0.208079`) |
| `33%` | `False` (`0.301765`) | `False` (`0.281877`) |
| `25%` | `False` (`0.206108`) | `False` (`0.292473`) |

*Honest scope claim:* `FIG-013` is a deterministic **whole-panel D4 near-duplicate, intensity-inversion, and sparse-channel screening gate** with `0%` false-positive blocking on independent Western blots; partial sub-region crops (`<= 90%` area) and intra-panel splices fall outside its design scope and are transparently bounded by `SCOPE_CROSS_PANEL_ONLY`.

---

## 8. Live 8-Track Public-Data Validation Suite (`docs/public_validation_metrics.json`)

Re-executed live via `scripts/validate_public_data.py` on `figsmith-postfix` (`360.14 s`, **`overall_status = PASS`** across all 8 tracks):
- **Track 1 (Open SVG Corpus & Themes):** `1,199/1,200` (`99.92%` fallback packs corpus — disclosing 1 expected post-W1-C firewall rejection on `niaid_866` exceeding `url(#id)` nesting depth `4`), `56/56` unseen SVGs, `15/15` adversarial SVG bombs blocked, `880/880` theme passes, median silhouette IoU `1.0`.
- **Track 2 (Bio-Geometry):** `30` pass + `2` graceful unsupported / `32` RNA structures, `20/20` gene/plasmid loci, `15/15` vesicles, `22` SVG / `22` PDF / `22` PNG verified.
- **Track 3 (PubChem Microplates):** All `6` formats (`6..384`-well), continuous & categorical clean, corrupted ramp & red/green traps caught.
- **Track 4 (Reactome + 16 Presets + 95 Templates):** `10/10` Reactome composed (`10` `0`-err after fix), `16/16` presets PDF verified, `95/95` templates PDF verified (`95` pass/warn, `0` blocked).
- **Track 5 (Wikimedia Microscopy & External QC):** `14` real images (`L`/`RGB`/`RGBA`), `SVG_QC = True`, `PDF_QC = True`, `PLOS_TIFF = True` (`450 DPI`, `9,180 KB`), `8/8` traps caught.
- **Track 6 (PubMed Unicode Typography):** `65/65` PMIDs selectable in PDF, `12/12` wet-lab tokens, `Arimo` + `STIXTwoMath` embedded, glyph traps caught.
- **Track 7 (293-Query MCP Search):** `83,341` entries (`8` packs): `100.0%` hit, `98.0%` `P@1`, `98.0%` `Hit@5`, `98.0%` `Precision@5`, `0.629 ms` p50, `12.015 ms` p99, `0` trademark leaks.
- **Track 8 (MCP, Privacy & Git-Diff):** **`38/38`** MCP tools advertised and executed uniquely, `7/7` prompts, `8/8` resources, `.figsmithz` stored ZIP verified, `1`-line Git diff verified, privacy pixel redaction & air-gapped cloud block verified.

---

## 9. Phase 2 Readiness Checklist

1. **Archival High-Resolution PMC Acquisition & Blinded Dual Grading:** Use `paper/scripts/fetch_pmc_600.py --from-manifest` (with archival `.tif`/full-res priority and rebuttal/appendix/copyright filters) to acquire archival PMC OA packages for the frozen 600 PMCIDs, calibrate dual annotators on `annotator_{A,B}_dev_120.csv` via `paper/blinded_grading_kit/score_agreement.py` (cluster-bootstrap CIs, Gwet's AC1 + Cohen's $\kappa$), and run the single pre-registered evaluation on `locked_480` only after calibration locks.
2. **Automated `Reviewer #2` Native-Scene Study:** Evaluate `Reviewer #2` precision/recall on native multi-panel vector/hybrid `.figsmith` scenes (including FlowCyto `osi-handoff-v2` dogfooding plates) where all 15 rules are genuinely assessable.
3. **Optional External Cross-Checks:** Run `paper/scripts/run_export_roundtrip.py` on a host with `inkscape` CLI installed if Inkscape SVG→PDF parity is requested in Supplementary Methods, and optionally re-pack the 17 legacy `pack-bioicons-community` icons through post-W1-C `figsmith-svg` to bring re-normalization idempotency fallback from `3.40%` to `0.0%`.
