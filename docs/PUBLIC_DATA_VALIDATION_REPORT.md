# FigSmith V1.0 — Public Scientific Data End-to-End Validation Report

**Generated:** `2026-12-29T02:17:07.700816+00:00`  
**Overall Gate:** **`PASS`**  
**Runner:** [`scripts/validate_public_data.py`](../scripts/validate_public_data.py)  
**Machine-Readable Metrics:** [`docs/public_validation_metrics.json`](./public_validation_metrics.json)  
**Visual Showcase:** [`corpus/qa/public_validation_showcase.png`](../corpus/qa/public_validation_showcase.png)  
**Repo Disk Usage (R-15 `< 10 GiB`):** `1.8G` (all raw public downloads isolated in `/tmp/figsmith-public-validation/`)

---

## Executive Summary

| Track | Scope & Real Public Data | Result | Headline Metric |
|---|---|---|---|
| **1. Open-SVG Corpus + Unseen + Security** | 1200 corpus (corpus/packs+packs-index.json) + 56 unseen (PhyloPic CC0, Wikimedia, Reactome v99) + 15 adversarial bombs | **PASS** | Corpus `1199/1200` (`99.9%`), Unseen `56/56`, Adversarial blocked **`15/15` (100%)**, Attempted IoU **`1.0`** (all `1.0`), Recall **`1.0`**, `880/880` themed runs |
| **2. Bio-Geometry Stress** | 32 real RNA dot-bracket + 20 real gene/plasmid loci + 15 vesicles (r=12–200 mm) | **PASS** | **`67/67`** (0 panics, 0 NaN/Inf; `2` multi-branch RNAs gracefully returned `UnsupportedTopology`); `22` PDFs & `22` PNGs externally verified |
| **3. PubChem BioAssay Plates** | 6 live PubChem PUG-REST AIDs across 6-, 12-, 24-, 48-, 96-, and 384-well SBS plates | **PASS** | Continuous OKLab clean=`True`, Categorical clean=`True`, Corrupted ramp caught=`True`, Adjacent red/green caught=`True` |
| **4. Reactome Pathways + 16 Presets + Templates** | 10 live Reactome ContentService pathways, all 16 journal presets (incl. 48×36 Poster guard), all 95 templates | **PASS** | Pathways `10/10` composed (`10` zero-error after `--fix`), Presets **`16/16`** PDF MediaBox verified, Templates **`95/95`** PDF ok |
| **5. Microscopy Plates + Traps + External QC** | 14 live CC0/PD Wikimedia images (`L, RGB, RGBA`) + 8 injected traps | **PASS** | `pypdf` PDF-1.7=`True`, Clean SVG=`True`, PLOS TIFF LZW+Pred2+sRGB=`True` (`450` DPI, `9180` KB ≤ 10 MB), Traps **`8/8`** caught |
| **6. NCBI PubMed Unicode Typography** | 65 live PubMed titles + wet-lab math/Greek notations + CJK/emoji traps | **PASS** | `65/65` PMIDs selectable via `pypdf`, `12/12` wet-lab tokens verified, `FIG-002` glyph traps **`True`** |
| **7. Ontology & Wet-Lab Search** | 293 real CL/GO/MeSH/wet-lab queries across 83,341 entries (8 packs) & 56,934-icon core hero | **PASS** | All packs hit=`100.0%`, P@1=`98.0%`, Hit@5=`98.0%`, Precision@5=`98.0%`, p50=`0.629 ms`, p99=`12.015 ms`, Trademark leaks=`0` |
| **8. 38-Tool Live MCP + Privacy + Git-Diff** | Live STDIO MCP (38 tools, 7 prompts, 8 resources), R-18 Privacy Shield, `.figsmithz`, Git diff | **PASS** | **`38/38`** tools, `7/7` prompts, `8/8` resources, 1-line Git diff=`True`, Privacy Shield=`True` |

---

## Track Details & Dataset Provenance

### Track 1 — Open-SVG Corpus + Unseen Public SVGs + Adversarial Firewall
- **Live unseen sources:** PhyloPic API v2 (`https://api.phylopic.org/`, CC0/PDM), Wikimedia Commons API (`https://commons.wikimedia.org/w/api.php`, CC0/PD/CC-BY-4.0/3.0), Reactome v99 (`https://download.reactome.org/99/icons/svg/`, CC-BY-4.0).
- **Throughput:** `14.4 SVGs/sec` (`88.03s` total for `1271` inputs + `880` multi-theme passes across `editorial`, `nature_pastel`, `okabe_ito`, `dark_presentation`, `original_artist`).
- **Visual fidelity:** Attempted restyle median silhouette IoU = **`1.0`** (p10 = `0.9786`, n = `1017`), overall final median IoU = `1.0` (p10 = `0.994`), median `before_recall` = **`1.0`**, median `ink_coverage` = `0.3043`. Unseen attempted median IoU = **`0.9643`** (all `0.999`).
- **Adversarial Firewall (`15/15` = 100% blocked):** XXE, `<script>`, `onload`, `<foreignObject>`, `2^30` `<use>` bomb, SSRF external `<image>`, embedded PNG data-URI, `javascript:` href, CSS `@import`, 2,600-path scatter bomb, CC-BY-NC-4.0, CC-BY-SA-4.0, GPL-3.0-only, Proprietary, and brand trademark (`BioRender Eppendorf Falcon`).

### Track 2 — Real Public RNA, Gene/Plasmid Tracks & Curved Lipid Vesicles
- **RNA dot-bracket (`30` single-branch passed + `2` multi-branch graceful `UnsupportedTopology`):** HIV-1 TAR/RRE, SARS-CoV-2 5'-UTR SL1–SL5b, SpCas9 sgRNA stem-loops, human pri-miR-21/let-7a/miR-155/122/146a/17, *E. coli* terminators, MS2/PP7/boxB, Ferritin IRE, GPX4 SECIS, riboswitches, ssRNA control, plus yeast tRNA-Phe cloverleaf & hammerhead ribozyme.
- **Gene/Plasmid tracks (`20/20`):** *E. coli* lac/ara/trp operons, pUC19, AAV2-CMV-EGFP-WPRE, CD19-41BB-CD3z CAR-T, pX459 SpCas9-P2A-Puro, pET-28a(+), 3rd-gen SIN Lentivirus, ABE8e, SARS-CoV-2 Spike, *S. cerevisiae* GAL1/10, and human TP53/BRCA1/EGFR/KRAS/PDCD1/CD274/MYCN/BCL2.
- **Curved/closed vesicles (`15/15`):** Radii 12–200 mm, open arcs & closed vesicles, 0–6 docked receptors including seam-spanning receptors at `s = 0`.

### Track 3 — Live PubChem BioAssay Microplates (`pubchem.ncbi.nlm.nih.gov`)
| PubChem AID | Plate Format | Continuous OKLab (`nature-2col`) | Categorical (`okabe-ito`) | External Export QC |
|---|---|---|---|---|
| AID `504332` | 96-well | `pass` (score 100, FIG-004: 0) | `pass` (score 100) | SVG=True PDF=True PNG=True |
| AID `2551` | 384-well | `pass` (score 100, FIG-004: 0) | `pass` (score 100) | SVG=True PDF=True PNG=True |
| AID `651635` | 48-well | `pass` (score 100, FIG-004: 0) | `pass` (score 100) | SVG=True PDF=True PNG=True |
| AID `1996` | 24-well | `pass` (score 100, FIG-004: 0) | `pass` (score 100) | SVG=True PDF=True PNG=True |
| AID `1409585` | 12-well | `pass` (score 100, FIG-004: 0) | `pass` (score 100) | SVG=True PDF=True PNG=True |
| AID `1508612` | 6-well | `pass` (score 100, FIG-004: 0) | `pass` (score 100) | SVG=True PDF=True PNG=True |

- **Corrupted continuous ramp trap caught (`FIG-004`):** `True`
- **Adjacent red/green well trap caught (`FIG-004`):** `True`

### Track 4 — Live Reactome Signaling Pathways (`reactome.org/ContentService`) & 16 Journal Presets
| Reactome ID | Pathway | Preset | Participants / Events | Audit -> `--fix` Convergence | Exports |
|---|---|---|---|---|---|
| `R-HSA-202403` | TCR signaling | `nature-2col` | 99 / 56 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-5673001` | RAF/MAP kinase cascade | `science-2col` | 151 / 81 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-1257604` | PIP3 activates AKT signaling | `cell-2col` | 181 / 105 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-109606` | Intrinsic Pathway for Apoptosis | `plos-pace` | 107 / 82 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True TIFF=True |
| `R-HSA-70171` | Glycolysis | `pnas` | 59 / 25 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-69620` | Cell Cycle Checkpoints | `elife` | 114 / 82 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-166016` | Toll Like Receptor 4 (TLR4) Cascade | `nih-r01` | 215 / 135 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-909733` | Interferon alpha/beta signaling | `biorxiv` | 83 / 26 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-5693532` | DNA Double-Strand Break Repair | `nature-1col` | 241 / 141 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |
| `R-HSA-9694516` | SARS-CoV-2 Infection | `cell-1col` | 425 / 235 | `pass` (0E) -> `pass` (0E, score 100) | PDF=True PNG=True |

- **All 16 journal presets PDF MediaBox verified (`<= 0.05 pt`):** `16/16`
- **Poster `48x36` 600 DPI raster memory-guard triggered cleanly:** `{'returncode': 1, 'guarded': True, 'msg': 'Error: export render failed (LIMIT)\n'}`
- **All 95 templates:** `95/95` PDF exported, `95/95` SVG exported, `95/95` pass/warn under audit.

### Track 5 — Live Wikimedia Commons Microscopy & Independent External Artifact QC
- **External `pypdf` PDF-1.7 QC:** Header `%PDF-1.7`=`True`, MediaBox error=`[0.0, 0.0]` pt, Embedded fonts=`['/MORMNG+Arimo-Regular', '/OSLTBR+Arimo-Bold', 'MORMNG+Arimo-Regular', 'OSLTBR+Arimo-Bold']`, XMP=`True`, Embedded `figsmith-attribution.json`=`False`.
- **External `Pillow` PLOS-PACE TIFF IFD QC:** Compression=`5` (LZW=5), Predictor=`2` (=2), Mode=`RGB` (3 channels, NO alpha), sRGB ICC=`True` (`2580` B), Automatic step-down DPI=`450`, Size=`9180` KB (`<= 10 MB`).
- **External Clean SVG QC:** XML valid=`True`, mm viewBox=`True`, forbidden hits=`{}`.

| Injected Trap | Status | Rules / Exit Code |
|---|---|---|
| `FIG-003_low_72dpi` | **CAUGHT** | `['FIG-003', 'FIG-013']` |
| `FIG-001_micro_font_3.2pt` | **CAUGHT** | `['FIG-001']` |
| `FIG-009_missing_scale_bar` | **CAUGHT** | `['FIG-003', 'FIG-009', 'FIG-013']` |
| `FIG-004_red_green_fluorescence` | **CAUGHT** | `['FIG-004']` |
| `FIG-006_clipped_text_outside` | **CAUGHT** | `['FIG-006']` |
| `FIG-010_broken_icon_credit` | **CAUGHT** | `['FIG-010']` |
| `ZIP_path_traversal_rejected` | **CAUGHT** | `1` |
| `FIG-013_duplicated_microscopy` | **CAUGHT** | `['FIG-003', 'FIG-013']` |

### Track 6 — Live NCBI PubMed Typography (`eutils.ncbi.nlm.nih.gov`)
- Tested `65` real live PubMed titles + wet-lab Unicode notations (`IC₅₀`, `ΔΔCt`, `µM`, `°C`, `CO₂`, `α-SMA⁺/CD8⁺`, `⇌`, `→`, `⊣`, `±`, `≥`, `×10⁶ cells·mL⁻¹`, full Greek α–ω/Α–Ω).
- Selectable PMID extraction via `pypdf`: **`65/65`**; Wet-lab tokens verified: **`12/12`**; Embedded TrueType fonts: `['/CEYVKI+Arimo-Regular', '/GEXJBL+STIXTwoMath-Regular', '/KIEHTC+Arimo-Regular', '/MTYPMC+Arimo-Regular', '/QFLTEJ+Arimo-Bold', '/ZPYQHG+Arimo-Regular', 'CEYVKI+Arimo-Regular', 'GEXJBL+STIXTwoMath-Regular', 'KIEHTC+Arimo-Regular', 'MTYPMC+Arimo-Regular', 'QFLTEJ+Arimo-Bold', 'ZPYQHG+Arimo-Regular']`.
- Deliberate uncovered-glyph traps (`CJK` & `🧬` emoji): `{'cjk_han': True, 'emoji_dna': True}`.

### Track 7 — Biomedical Ontology & Wet-Lab Search Benchmark
- **All 8 Packs (83,341 entries):** `293/293` hits (`100.0%`), Gold P@1=`98.0%`, Hit@5=`98.0%`, Precision@5=`98.0%`, p50=`0.629 ms`, p95=`2.915 ms`, p99=`12.015 ms`, Trademark leaks=`0`.
- **Core Hero Pack (56,934 icons):** `287/293` hits (`98.0%`), Gold P@1=`96.0%`, Hit@5=`98.0%`, Precision@5=`95.6%`, p50=`0.186 ms`, p99=`4.677 ms`, Trademark leaks=`0`.

### Track 8 — 38-Tool Live MCP + Privacy Shield + Git-Diff Determinism
- **MCP STDIO Discovery & Execution:** `38/38` grounded tools executed end-to-end on real PubChem + Wikimedia + PubMed data, `7/7` prompts rendered, `8/8` resources read.
- **Portable `.figsmithz` round-trip:** Valid stored ZIP (`4` entries, `stored_ok=True`), reopened cleanly via `open_document`.
- **Git-diff determinism (`figsmith git-init` + 1-label edit):** `git diff --numstat` = `1	1	fig.figsmith` (`1-line diff = True`).
- **R-18 Privacy Shield:** `metrics_only_redaction` returned `PRIVACY_PIXEL_REDACTED` (`True`); `airgapped_local_only` blocked cloud CLI with `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED` (`True`).

---

## Honest Edge Cases & Findings Observed

- **Genuine Bug #1 Uncovered & Fixed (`crates/figsmith-cli/src/engine.rs`):** Live Wikimedia microscopy plates exposed `scanner: None` in `engine::run_audit` / `apply_fixes`, which caused `FIG-013: incomplete (missing_engine)` and blocked export of EVERY microscopy/blot figure in `figsmith` CLI/MCP. Fixed by implementing a pure-Rust `WorkspaceDuplicationScanner` (exact SHA-256 + 8-orientation dihedral D4 16×16 normalized grayscale cross-correlation via `tiny-skia::Pixmap::decode_png`, zero new dependencies) — verified passing clean multi-modal microscopy exports AND catching injected duplicate panels (`FIG-013`).
- **Genuine Bug #2 Uncovered & Fixed (`scripts/build_templates.py` & `corpus/templates/`):** Running all 30 starter templates through strict Rust `figsmith-core::schema::validate` revealed 11 templates (`plate_*.figsmith` + `workflow_96well_dose_response.figsmith`) whose `provenance` keys (`src_*`) did not match their `linked_panel`/`microplate` node IDs (`INVALID_INPUT: /nodes/<id>/sourceId`). Fixed `add_linked_panel`/`add_microplate` to key `provenance` by node ID and regenerated `corpus/templates/` (`30/30` load cleanly in Rust `figsmith-core`!).
