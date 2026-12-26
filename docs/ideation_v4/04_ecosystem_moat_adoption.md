# FigSmith Strategic Roadmap: Competitive Moat, Ecosystem Integrations & Open-Science Adoption Flywheel

**Document:** `docs/ideation_v4/04_ecosystem_moat_adoption.md`  
**Scope:** Ecosystem Moat, Incumbent Migration, Open-Science Network Effects, Distribution & 90-Day Execution  
**Baseline Audited:** FigSmith `v0.3.2` / `SCENE_SCHEMA_V1` (`figsmith-v1.0.0`), Zenodo Concept DOI [`10.5281/zenodo.25662923`](https://doi.org/10.5281/zenodo.25662923)  
**Core Invariants Preserved:** `MIT` Core (`R-01`/`R-02`), Fail-Closed `CC0`/Open Corpus (`R-05`/`R-17`), Pure-Rust Authoritative Engine & `<15 KB` CLI Wrapper (`R-07`), Vetted-Vector MCP (`R-14`), Untrusted SVG Firewall (`R-16`), 3-Tier Air-Gapped Privacy Shield (`R-18`).

---

## Executive Thesis: Counter-Positioning Where Incumbents Cannot Follow

Scientific figure creation is trapped between two structurally misaligned incumbents:

1. **BioRender ($35–$99/seat/month closed SaaS):** Monetizes **publication anxiety and license lock-in**. Free and low-tier users cannot legally publish in journals; exported graphics require per-figure "Publication Licenses" tied to active paid subscriptions; proprietary icon terms conflict with CC-BY 4.0 open-access reuse mandates (*PLOS*, *eLife*, *Nature Communications*, *bioRxiv*); cloud-only storage blocks pre-IND biopharma targets and unblinded clinical data; and flat exports sever provenance from upstream code and raw measurements.
2. **Adobe Illustrator ($22.99–$35/month general creative tool):** Monetizes **generalist graphic design**. It has zero biological primitives (drawing a curved phospholipid bilayer with docked transmembrane receptors or a `10.5 bp/turn` B-DNA helix requires 30–45 minutes of manual Bézier surgery), zero awareness of journal physical millimeter specs or Reviewer #2 failure modes (`<5 pt` shrunk labels, red/green CVD collisions, uncalibrated microscopy scale bars), zero live bindings to R/Python/BioSuite data, and zero headless CI/manuscript compilation.

**FigSmith's Strategic Counter-Position:**  
Neither incumbent can copy FigSmith without cannibalizing its business model. BioRender cannot open-source a **75,000+ CC0/Zero-Attribution vector library**, allow zero-account local/air-gapped execution, or make figures Plain-Text Git JSON without destroying seat-and-license SaaS revenue. Illustrator cannot become a deterministic Rust/WASM scientific manuscript compiler (`figsmith render`) or enforce cryptographic data provenance (`osi-handoff-v2` + Zenodo DOIs).

Our moat is **not** a feature checklist—it is a **four-gear compounding flywheel** where every migrated slide, compiled manuscript, lab style kit, and published *Nature*/*Cell*/*bioRxiv* paper recruits the next lab at $0 customer acquisition cost.

```mermaid
flowchart LR
    A["1. Zero-Friction Migration\nLegacy PNG/SVG/AI/PPTX/KEY Decomposer\n+ 1-Click 96-Template Web Studio"] --> B["2. Figures-as-Code Compilation\nfigsmith render in Quarto, Typst,\nOverleaf, VS Code, RStudio & Jupyter"]
    B --> C["3. Published Provenance Loop\nCryptographic .figsmithz + Zenodo DOI\n+ Auto CITATION.cff in Source Data"]
    C --> D["4. Community & Consortium Pull\n75k+ CC0 Git Registry (6-Gate CI)\n+ .figsmith-kit Lab Style Bundles"]
    D --> A
```

### Verified V0.3.2 Foundation vs. V4 Expansion Targets

| Capability Pillar | Verified Baseline in Repo Today (`v0.3.2`) | V4 Target State (90-Day Horizon) |
| :--- | :--- | :--- |
| **Open Icon Corpus** | `57,020` verified icons in `pack-core-hero.fspack` (`55,902` Zero-Attribution `CC0-1.0` + `US-Gov-PD`, incl. `55,128` flat editorial & `40,000` 2D chemical structures) across 7 `.fspack` archives | **`75,000+` CC0/Zero-Attribution icons** + open Git-backed Community Registry with automated 6-gate scientific & `lint_editorial_svg.py` CI and ORCID contributor minting |
| **Curated Templates** | `52` templates (`11` plates, `25` pathways, `16` workflows; `27/52` CC0/PD) in `corpus/templates/index.json` | **`96` 1-click journal/grant templates** across 12 verticals with `<1.8 MB` progressive Web Studio cold start (`<1.5 s` TTI) |
| **Vector & Office Interop** | `illustratorBridge.ts` (72-dpi physical-mm SVG + PDF-`.ai` stream parser), `pdfVectorImport.ts` (zero-dep RFC 1951 PDF vector importer), `universalImport.ts` (TIFF/EPS/CSV), `universalExport.ts` (`<a16:svgBlip>` `.pptx` + RGB/CMYK `.eps`) | **Clean-room Legacy PNG/SVG/PDF Scene Decomposer** (`figsmith migrate`) + native DrawingML shape `.pptx` round-trip + `.key` Keynote bridge + dual-stream `.ai` layer preservation |
| **Manuscript & IDE Integration** | `figsmith-cli` (`audit`, `export`, `compose`, `harness`, `git-init`, `mcp`, `install-agent` for 9 AI hosts, `verify-handoff`, `preflight-report`) | **`figsmith render`** deterministic build/watch/depfile compiler + **Quarto**, **Typst WASM (`@preview/figsmith`)**, **Overleaf**, **VS Code**, **JupyterLab**, and **RStudio** extensions |
| **Packaging & Enterprise** | GitHub Pages WASM Web Studio, Tauri v2 `.dmg`/`.exe`/`.msi`/`.deb`/`.rpm`/`.AppImage` (`<80 MiB`), musl HPC CLI (`<35 MiB`), `packaging/homebrew/figsmith.rb`, `build_ios_module.mjs` | **Apple-notarized + Authenticode signed** builds, mainline **Homebrew Cask / Winget / Flathub / Conda-Forge**, **iPadOS Apple Pencil Bio-Ink**, and **Air-Gapped Pharma MDM/Docker/SBOM Kit** |

---

## 1. Switching-Cost Killers (BioRender & Illustrator Migration)

Researchers stay locked into BioRender and Illustrator because they have **hundreds of existing lab slides, grant schematics, and half-finished manuscript plates** trapped in flat PNGs, PDFs, `.ai` files, `.pptx` decks, and `.key` presentations. Killing switching costs requires making old figures *more editable inside FigSmith in 10 seconds* than they were in the tool that created them.

### 1.1 Clean-Room Legacy Figure Decomposer (`figsmith migrate` & Drag-and-Drop Decomposition)

When a scientist drags a flat legacy PNG, exported BioRender PDF/SVG, or old lab slide onto FigSmith (or runs `figsmith migrate old_pathway.png --out pathway.figsmith --zero-only`), FigSmith reconstructs a **100% native, semantically wired `.figsmith` scene** without retaining a single proprietary third-party vector or pixel sprite.

> [!IMPORTANT]
> **Hard Legal & License Guardrail (`R-17` Clean-Room Replacement Rule):** The decomposer **never** auto-traces, extracts, or redistributes third-party proprietary icon artwork. Every detected biological entity in a foreign PNG/PDF/SVG is matched by semantic & visual similarity against FigSmith's **75,000+ CC0/Zero-Attribution catalog** (or converted to a parametric `figsmith-bio` membrane/DNA/microplate primitive) and **swapped cleanly**. Unmatched proprietary clip-art regions are flagged as unresolved placeholder boxes until the user picks a verified CC0 replacement or confirms the crop is their own experimental data (`Selector: local/image`).

#### Two-Track Decomposition Pipeline

1. **Track A — Vector SVG / PDF / `.ai` Semantic Lifting (Builds directly on `pdfVectorImport.ts` & `illustratorBridge.ts`):**
   - **Panel & Grid Recovery:** Detects axis-aligned rectangular frames, whitespace gutters, and bold corner glyphs (`a, b, c` / `A, B, C` in 8–14 pt) → lifts into true `GroupNode`s carrying `Panel` metadata and maps the artboard to the closest `JournalSpec` preset (`nature-2col` `183 mm`, `cell-2col` `174 mm`, `science-3col` `184 mm`).
   - **Typography Consolidation:** Merges fragmented per-glyph PDF `Tj`/`TJ` runs (`ToUnicode` CMap decoded in `pdfVectorImport.ts`) into unified multi-run `TextNode`s (`bold`, `italic`, `sub`/`super` baselines detected from vertical offsets $\Delta y$ and `0.65–0.75×` font-size ratios), mapping Arial/Helvetica/Calibri metrics 1:1 onto bundled SIL OFL-1.1 **`Arimo` + `STIX Two Math`**.
   - **Arrow & SBGN Topology Recovery:** Identifies open stroked paths paired with terminal triangular arrowheads, perpendicular inhibition T-bars, open catalysis circles, or dashed segments → converts raw geometry into port-snapped `ConnectorNode`s (`activation`, `inhibition`, `catalysis`, `transport`, `bidirectional`) anchored to nearest node raycast ports!
   - **Biological Primitive & 75k+ CC0 Icon Matching:** Clusters remaining `<g>`/XObject vector islands by spatial containment; detects periodic phospholipid head-tail arrays (`→ ParametricMembraneNode` fitted via least-squares cubic Bézier spine) and sinusoidal double strands (`→ ParametricDnaNode`); embeds each candidate icon cluster using a compact dual descriptor (**Hu/Zernike silhouette moments + quantized local visual/text embedding**) to retrieve top-5 matches from the **75,000+ CC0 library** (`zero_attribution_eligible: true`).

2. **Track B — Flat Raster PNG / TIFF Scene Decomposer (100% Local Rust/WASM + Optional Local ONNX Pack):**
   - **Privacy-First Local Execution (`R-18`):** Zero cloud vision API calls. Core layout segmentation runs deterministically in pure Rust/WASM (`<5 MB`), with an optional downloadable `<35 MB` quantized ONNX pack (`tiny-ocr` + `bioclip-int8` cached in `~/.figsmith/models/` or browser OPFS) for dense raster slides:
     1. *Background & Panel Splitting:* Otsu/adaptive background matting + horizontal/vertical projection-profile gutter detection splits multi-panel figures into individual panel bounding boxes in physical `mm`.
     2. *Text Box & Label Extraction:* Stroke-width / connected-component text-line detector + local OCR lifts titles, gene/protein symbols (cross-checked against `ontology_synonyms.json` and HGNC/MGI dictionaries so `IL-6R` is never misread as `1L-6R`), concentrations (`10 µM`, `24 h`), and panel letters into editable `TextNode`s, then inpaints/clears those text pixels from the icon-matching mask.
     3. *Connector Skeletonization:* Medial-axis thinning on elongated thin strokes between entity bounding boxes classifies solid vs. dashed shafts and terminal tips (`arrow` vs. `tbar`) into live `ConnectorNode`s.
     4. *75k+ CC0 Icon Retrieval & Pose Estimation:* Crops each isolated biological sprite, estimates scale and orientation (`rotationDeg`), queries the 75k+ CC0 embedding + ontology index (boosted by nearby OCR labels—e.g., an adjacent `"CD8+ T cell"` label boosts `CL:0000794` candidates!), and places harmonized `IconNode`s (`style: "studio"`).
   - **Interactive Ghost-Underlay Triage UI:** Opens in Studio with the original PNG/PDF as a **non-exportable 25%-opacity reference underlay** (`Toggle Ghost Reference: G`). Every swapped node shows a confidence pill (`97% CC0 Match · Swap ▾` with 1-click top-5 alternatives), letting a researcher convert a 40-element legacy BioRender PNG into a clean, publication-legal CC0 `.figsmith` schematic in **under 90 seconds**.

---

### 1.2 Lossless `.ai` / `.eps` / `.pptx` / `.key` Round-Trip Fidelity

FigSmith already ships foundational pure-TypeScript & Rust vector interop (`apps/web/src/interop/{illustratorBridge,pdfVectorImport,universalImport,universalExport}.ts` and `crates/figsmith-export`). Phase V4 closes the remaining "last-10% friction" gaps so collaborators who refuse to leave Illustrator, PowerPoint, or Apple Keynote never break a FigSmith pipeline:

| Format | Current `v0.3.2` Capability | V4 Round-Trip Upgrade (Zero-Loss Bidirectional Fidelity) |
| :--- | :--- | :--- |
| **`.ai` (Adobe Illustrator)** | `illustratorBridge.ts` exports 72-dpi physical-mm `ai-svg` (`<0.001 mm`) with `<metadata id="figsmith-roundtrip">` and parses PDF-compatible `.ai` `/FlateDecode` path streams. | **Dual-Stream Hybrid `.ai`/PDF 1.6 & Full OCG Layer Import:** (1) Route PDF-compatible `.ai` imports through the full `pdfVectorImport` + Rust `krilla`/`roxmltree` pipeline to preserve `/OCProperties` Illustrator layer trees, `ToUnicode` editable text, clipping masks, and CMYK colors; (2) embed compressed canonical `figsmith-scene.json` inside exported PDF/SVG XMP + PDF EmbeddedFile streams (`crates/figsmith-pdf`) so re-importing an unedited or lightly annotated `.ai`/`.pdf` restores parametric membranes, receptor docks, and BioSuite `Source` links verbatim (diffing any new Illustrator Bézier layers as `PreserveVerbatimSanitized` sibling groups). |
| **`.eps` (Press CMYK & Legacy)** | `universalImport.ts` parses PostScript paths; `universalExport.ts` & `figsmith export --format eps --cmyk` emit DSC `EPSF-3.0`. | **True Press Typography & GCR Black Separation:** Embed `Arimo` / `STIX Two Math` Type-42 / clean cubic glyph outlines on text export, enforce pure-black `0 0 0 1 setcmykcolor` on dark body text and axis ticks (preventing 4-plate offset press registration blur on `6 pt` labels), and embed `%%FigSmithScene:` DSC trailer comments for lossless `.eps → .figsmith` round-trip. |
| **`.pptx` (PowerPoint & Google Slides)** | `buildPptxBytes` (`universalExport.ts`) embeds dual `<a16:svgBlip>` vector + high-DPI PNG + speaker-note credits. | **Native OOXML DrawingML Shape Lowering + `.pptx` Importer:** Add `--pptx-mode shapes` that lowers `GroupNode` panels to `<p:grpSp>`, `TextNode`s to native editable `<p:sp><p:txBody>` boxes (preserving sub/superscripts), `ConnectorNode`s to live `<p:cxnSp>` elastic connectors (`<a:stCxn>`/`<a:endCxn>` so dragging a cell in PowerPoint stretches the signaling arrow!), and `IconNode`s to individual per-icon `<a16:svgBlip>` + `<a:custGeom>` vectors—plus `customXml/figsmith-scene.xml` inside the `.pptx` ZIP and `figsmith import deck.pptx --slide 3` to pull any collaborator's PowerPoint edits straight back into `.figsmith`! |
| **`.key` (Apple Keynote — PI Default)** | macOS lazy `NSPasteboard` (`R-10`) promises `com.adobe.pdf` + `public.svg-image` + `public.png` in `<1 ms`. | **Native `.key` Bundle Extractor & Keynote Deck Exporter:** Modern `.key` packages are ZIP archives (`Index/Slide*.iwa` Snappy-Protobufs + `Data/*.pdf` & `Data/*.svg` vector assets). Ship a pure-Rust/TS `.key` importer that extracts vector `Data/*.pdf`/`*.svg` assets, slide geometry, and text runs into editable `.figsmith` scenes, paired with Keynote-tuned DrawingML `.pptx` export + macOS Desktop `Export to Keynote (.key)` one-click handoff. |

---

### 1.3 "Figures-as-Code" Manuscript & IDE Extensions (`figsmith render`)

Computational and wet-dry hybrid labs write papers and preprints in **Quarto, R Markdown/RStudio, Overleaf/LaTeX, Typst, JupyterLab, and VS Code**. Today, schematics are the **only non-reproducible binary blob** in a computational manuscript repo (`fig1_final_v9_REAL.png`).

We introduce **`figsmith render`** to `crates/figsmith-cli` as the universal manuscript figure compiler:

```bash
# Deterministic manuscript build: compiles only changed .figsmith scenes, verifies linked BioSuite/script hashes,
# enforces Reviewer #2 (FIG-001..FIG-015), writes figure1.pdf + figure1.ATTRIBUTION.md + Make/Ninja/Snakemake depfile
figsmith render figures/*.figsmith --target pdf --out-dir build/figs --depfile build/figs.d --strict-audit

# Live watch daemon during manuscript writing (<40 ms incremental re-export via persistent Rust core)
figsmith render --watch figures/ --target svg,pdf --out-dir manuscript/figs/
```

#### Six High-Distribution Authoring Extensions

1. **Quarto & R Markdown (`quarto add jameshyojaelee/figsmith`):**
   - Lua filter supporting native `![CAR-T synapse schematic.](figures/fig1.figsmith){#fig-cart preset="nature-2col"}` references and inline semantic ```` ```{figsmith} ```` blocks.
   - Automatically compiles Type-42 vector PDF for `format: pdf` (LaTeX), responsive vector SVG + optional Motion Studio WebM toggle for `format: html` preprints, appends CC-BY credits to the Acknowledgements appendix, and **cross-checks manuscript prose `(Fig. 1a–e)` citations against `captionPanelRefs` (`FIG-015`) at build time!**
2. **Typst Zero-Setup WASM Package (`#import "@preview/figsmith:0.1.0"`):**
   - Because `figsmith-core`, `figsmith-bio`, and `figsmith-svg` already compile cleanly to `wasm32-unknown-unknown` (`release.yml`), we ship a **pure-WASM Typst Universe package** (`<3.5 MB` with core font shaper).
   - Authors compile `.figsmith` JSON straight into vector Typst figures inside `typst compile` or the **Typst Web App** with **zero external CLI binary and zero shell-escape flags**:
     ```typst
     #import "@preview/figsmith:0.1.0": render-figsmith
     #figure(
       render-figsmith(read("figures/fig1.figsmith"), preset: "nature-2col"),
       caption: [Mechanism of LNP endosomal escape and mRNA translation.]
     ) <fig-lnp>
     ```
3. **VS Code / Positron / Cursor Extension (`figsmith.figsmith-studio`):**
   - Registers a Custom Editor for `*.figsmith` and `*.figsmithz` embedding the local Web Studio bundle directly in an editor tab—backed by real-time disk sync (`<= 3`-line canonical JSON Git diffs!).
   - Streams **Reviewer #2 (`FIG-001`..`FIG-015`)** findings directly into VS Code's **Problems** pane with 1-click Quick Fixes (`Apply font_floor -> 6 pt`, `Switch palette -> okabe-ito`) and auto-registers `figsmith mcp stdio` for Copilot/Cursor/Claude Code.
4. **JupyterLab & Python `anywidget` (`pip install figsmith-jupyter`):**
   - Interactive `%figsmith figures/plate1.figsmith` cell magic + `figsmith.bind_plot(fig, "figures/plate1.figsmith", slot="b")` helper for `matplotlib`, `seaborn`, and `scanpy`. Re-running a Scanpy UMAP or PyDESeq2 volcano cell updates the `osi-handoff-v2` SHA-256 evidence and refreshes Panel `b` inside the multi-panel *Nature* plate automatically—preserving Panel `a`'s biological schematic, scale bars, and `8 pt` bold letters!
5. **RStudio / Positron R Package (`figsmithr` on CRAN / R-universe):**
   - `figsmithr::push_ggplot(p, "figures/fig2.figsmith", slot = "c")` emits dimension-exact SVG at the target slot's physical `widthMm × heightMm` (`7 pt` `Arimo` base text so `ggplot2` axes never shrink when placed!) and pushes live over loopback `:47861` (`figsmith-panel-push-v1`) or Tier-2 CLI cache.
6. **Overleaf Git Bridge Action + Browser Companion (`jameshyojaelee/figsmith-overleaf-action@v1`):**
   - Turnkey GitHub Action for Overleaf-synced repos: compiles `figures/*.figsmith` → `figures/*.pdf` + `figures/figsmith_credits.tex`, fails PR checks on Reviewer #2 exit code `4`, and pairs with a lightweight Manifest-V3 browser extension adding an **"Open in FigSmith Studio"** button next to any `.figsmith` file inside Overleaf's sidebar (100% client-side OPFS transfer, zero FigSmith server).

---

## 2. Community & Open Science Network Effects

Open-source developer tools win permanently when user contributions compound the product's value faster than a proprietary vendor's salaried art team can draw. BioRender employs illustrators behind a paywall; FigSmith turns **every domain PhD, medical illustrator, and consortium working group** into a peer-reviewed, ORCID-credited co-creator.

### 2.1 Open Git-Backed Community Icon & Template Registry (57k → 75k+ CC0)

We launch **`github.com/jameshyojaelee/figsmith-registry`**—a zero-server, GitOps-compiled public registry serving content-addressed `.fspack` packs and templates via GitHub Pages / static CDN (`$0/mo` hosting at global scale, 100% mirrorable offline).

#### Closing the 57,020 → 75,000+ CC0 Asset Gap
Today's `pack-core-hero.fspack` (`57,020` icons; `55,902` Zero-Attribution `CC0-1.0` + `US-Gov-PD`) already leads on 2D chemical structures (`40,000`) and core flat schematics (`55,128`). To surpass BioRender across specialized wet-lab frontiers, we run structured **"Most-Wanted Biology Bounties"** targeting `+18,000` net-new `CC0-1.0` assets across 8 high-demand packs:
1. `pack-spatial-singlecell-cc0` (Visium HD/Xenium/MERFISH slides, microfluidics droplet junctions, UMAP/trajectory glyphs, multiplex cyclic IF cycles).
2. `pack-gene-cell-therapy-cc0` (AAV capsid serotypes, LNP ionizable lipid cores, prime/base/epigenome editors, CAR-T / CAR-NK / TCR-T / BiTE / ADC modular domain builders).
3. `pack-neuro-electrophys-cc0` (Neuropixels probes, optogenetic fiber cannulae, patch-clamp pipettes, rodent/organoid brain stereotaxic planes, Allen-aligned coronal slices).
4. `pack-structural-cryoem-cc0` (Cryo-EM holey carbon grids, vitrification plungers, density map contours, PROTAC / molecular-glue ternary complexes, de novo binder scaffolds).
5. `pack-microbiome-infectious-cc0` (Bacteriophages, biofilm matrices, BSL-3/4 containment workflows, mucosal barrier cross-sections, AMR efflux pumps).
6. `pack-developmental-model-orgs-cc0` (*C. elegans*, *Drosophila*, zebrafish, *Xenopus*, *Arabidopsis*, mouse embryonic E6.5–E18.5 & human organoid stages).
7. `pack-clinical-consort-cc0` (CONSORT flow blocks, trial arm randomization badges, biopsy/liquid-biopsy collection timelines, anatomical tumor staging diagrams).
8. `pack-servier-cc0-replacements` (**Strategic Priority:** Clean-room `CC0-1.0` replacements for the `1,114` `CC-BY-3.0` Servier icons currently in `pack-core-hero.fspack`, eliminating the last attribution-friction dependency in the hero pack!).

#### The 6-Gate Automated Scientific Peer-Review CI Pipeline

Every Pull Request adding an icon (`icons/<category>/<slug>.svg` + `<slug>.toml`) or template (`templates/<slug>.figsmith`) must pass six deterministic GitHub Actions gates before merge:

```mermaid
flowchart TD
    PR["Community PR\nSVG + Metadata TOML + Contributor ORCID"] --> G1["Gate 1: Legal & Anti-Plagiarism (R-17)\nCC0-1.0 DCO Waiver + Trademark Denylist\n+ Perceptual/Path Dedup vs Proprietary Sheets"]
    G1 --> G2["Gate 2: Rust SVG Firewall (R-16)\nroxmltree <= 2 MiB, Zero DTD/Scripts,\n<use> DAG Depth <= 4, Zero Raster/External URLs"]
    G2 --> G3["Gate 3: Anti-Slop Visual Style CI\nlint_editorial_svg.py (128x128, 0 Gradients,\nMuted Slate Strokes <= 1.85 px) + Silhouette IoU >= 0.94"]
    G3 --> G4["Gate 4: Ontology & Port Physics\nValid CL/GO/UBERON/ChEBI/MeSH CURIEs\n+ Raycast Anchor Ports & Bilayer Dock Test"]
    G4 --> G5["Gate 5: Multi-Theme Contact Sheet Bot\nRenders 7 Palettes + Protan/Deutan CVD\n+ 8 mm Print-Size Proof Comment on PR"]
    G5 --> G6["Gate 6: Domain Maintainer Approval\n1 Subfield Scientist Sign-Off -> Auto-Build .fspack\n+ Mint Contributor ORCID in Zenodo CITATION.cff"]
```

- **Why Contributors Contribute (Citable Academic Credit):** Scientific trainees and illustrators rarely contribute to closed SaaS, but they *eagerly* contribute to peer-reviewed open registries that mint **ORCID-linked Zenodo DOIs** (`CITATION.cff` contributor rollups per release + personal contributor profile cards in Studio's Icon Inspector: *"Illustrated by Dr. Maya Patel, ORCID 0000-0002-… · CC0-1.0"*). Contributions count directly toward open-science CV outputs and NSF/NIH Broader Impacts!

---

### 2.2 Lab & Consortium Style Kits (`.figsmith-kit`)

BioRender locks "Team Brand Kits" behind $99/mo enterprise tiers. FigSmith makes **`.figsmith-kit`** an open, Git-versioned specification that spreads organically from PIs to trainees and across multi-lab consortia.

#### `.figsmith-kit` Bundle Anatomy (`figsmith-kit-v1`)
A portable stored ZIP (or Git directory installable via `figsmith kit install gh:<org>/<repo>` or drag-and-drop into Web/Desktop Studio):

```text
vickovic-spatial-lab.figsmith-kit/
├── kit.manifest.json        # ID, lab name, ROR/ORCID, defaultPreset ("nature-2col"), zeroOnlyPolicy: true
├── palettes/
│   └── lab-conditions.json  # Named condition colors (e.g. Control=#9E9E9E, Perturbed=#C85A3A, Rescue=#3E6B8E)
│                            # Pre-certified at build time against FIG-004 (Vienot/Brettel ΔE2000 >= 12)
├── templates/
│   ├── lab-meeting-16x9.figsmith
│   ├── nature-spatial-plate.figsmith
│   └── nih-r01-specific-aims.figsmith
├── packs/
│   └── custom-spatial-chips.fspack   # Lab's bespoke microfluidic / assay icons (R-16/R-17 verified)
└── nomenclature.toml        # Gene/protein casing & unit rules (e.g. human TP53 italic vs mouse Tp53 vs p53)
```

#### Viral Consortium Multiplier
- **Lab Onboarding:** A PI puts `.figsmith/kit.lock.json` in the lab's shared manuscript template repo. Every new postdoc or rotation student opening the repo gets the lab's exact condition palette (`Control = #9E9E9E`), approved journal presets, custom assay icons, and `zeroOnlyPolicy: true` automatically.
- **Flagship Open-Science Consortium Partnerships:** Ship co-branded official `.figsmith-kit` bundles for **scverse** (Scanpy/AnnData/SpatialData workflows), **nf-core** ( standardized pipeline metro-map & QC schematics—using generic unbranded symbols or consortium-authorized open badges), **Human Cell Atlas**, **Allen Brain**, and **OpenScienceInfra**. One consortium adoption onboards **500–2,000 downstream labs**.

---

### 2.3 Reproducible Figure Provenance (Cryptographic `.figsmithz` + Zenodo DOI + ORCID)

Top journals (*Nature*, *Cell*, *Science*, *eLife*, *EMBO*, *PLOS*) now police three things aggressively at acceptance: **(1) Source Data availability**, **(2) blot/microscopy duplication & scale-bar integrity**, and **(3) unambiguous CC-BY / open-access figure licensing**. BioRender is a compliance *headache* for journals; FigSmith becomes **the gold-standard compliance receipt**.

#### Cryptographic `.figsmithz` Source-Data Bundle (`provenance/attestation.v1.json`)
Building directly on `SCENE_SCHEMA_V1.md §4`, `osi-handoff-v2` (`figsmith verify-handoff`), and `osi.preflight/1` (`figsmith preflight-report`), `figsmith publish` emits a submission-ready `.figsmithz` archive containing an immutable cryptographic receipt:

1. **End-to-End SHA-256 Evidence Merkle Tree:**
   - Binds `documentSha256` (`scene.figsmith` canonical bytes) to every `LinkedPanelNode` and `MicroplateNode`'s `Evidence` chain (`sourceSha256`, `rawInputSha256s` of upstream `.fcs`/`.tif`/`.h5ad`/`.csv` files without bundling private raw patient data, `reproScriptSha256` Git commit/script digest, and `umPerPx` microscopy calibration).
2. **Machine-Verifiable Reviewer #2 & Integrity Certificate (`osi.preflight/1`):**
   - Records deterministic pass status across `FIG-001`..`FIG-015`, including `FIG-010` (`100%` verified SPDX license ledger, zero proprietary/NC/SA assets) and `FIG-013` (local `Pixelogy` cross-panel duplication and blot-splice seam screening status—executed 100% locally with zero unpublished data uploaded).
3. **ORCID + Keyless Sigstore / Ed25519 Author Attestation:**
   - Signs the attestation digest via local Ed25519 key or keyless GitHub/ORCID OIDC (`cosign`-compatible envelope), binding the figure revision to the first/corresponding author's **ORCID**.
4. **1-Command Zenodo DOI Deposit & Interactive Reader Acquisition Loop (`figsmith publish --zenodo`):**
   - Uploads the `.figsmithz` Source Data bundle (or generates a ready-to-upload Zenodo deposit JSON + `CITATION.cff`), mints/reserves a versioned **Zenodo DOI**, embeds `dc:identifier` (`doi:...`) into the exported *Nature*/*Cell* PDF XMP metadata, and outputs copy-paste **Figure Legend / Data Availability / Methods** text that cites both the figure's Zenodo DOI and **FigSmith (`Lee, J. H., & FigSmith Contributors, Zenodo, https://doi.org/10.5281/zenodo.25662923`)**.
   - **The Viral Reader Loop:** Anyone reading a preprint or paper clicks `https://jameshyojaelee.github.io/FigSmith/#doi=10.5281/zenodo.XXXXXXX`. Web Studio fetches the public `.figsmithz` CORS-cleanly from Zenodo into browser OPFS in `<2 seconds`, letting readers inspect provenance hashes, toggle CVD proofs, or click **"Fork Schematic (CC0)"** to adapt the pathway for their own paper!

---

## 3. Distribution & Onboarding Polish

Even the best open-source engine loses 80% of casual academic visitors if Web Studio takes 12 seconds to load a 42 MB icon pack, if macOS Gatekeeper flashes *"FigSmith.app is damaged / unverified developer"*, or if pharma IT rejects an installer lacking an SBOM and MDM air-gap locks.

### 3.1 Zero-Install Instant Web Studio Showcase (`<1.5 s` TTI & 96 1-Click Templates)

Currently `pack-core-hero.fspack` weighs `42.5 MB` (`core-web-catalog.json` `16.9 MB`), and `corpus/templates/` ships `52` templates. We re-architect Web Studio (`apps/web`) for **instantaneous cold-boot gratification**:

1. **Two-Stage Progressive Streaming (`<1.8 MB` Boot Budget):**
   - **Stage 0 (`<1.8 MB` brotli, `<1.5 s` Time-to-Interactive):** Loads `figsmith-wasm`, UI shell, subsetted web-display `Arimo` + `STIX Two Math` (while lazy-fetching full unmodified TTFs in background for PDF export per `R-04`), a **compact binary prefix/inverted search index (`<850 KB`)** covering all `75,000+` icon titles, CL/GO/MeSH CURIEs, and zero-attribution flags, plus pre-bundled inline SVGs for the landing hero template.
   - **Stage 1 (Content-Addressed Shard Streaming into OPFS):** Splits `.fspack` archives into `256`-icon Zstandard (`ruzstd 0.9.1`) static chunks (`packs/shards/<prefix2>.fspack.zst`). Searching `"CAR-T"` returns hits in `<3 ms` locally; placing an icon fetches only its `<40 KB` shard and persists it in Worker OPFS permanently for offline flights.
2. **96 Editable *Nature* / *Cell* / *Science* / *NIH R01* Showcase Gallery (`1-Click Launch`):**
   - Expand `52` → **`96` flagship templates** (`>= 75%` pure `CC0-1.0`/`US-Gov-PD` Zero-Attribution!), organized by researcher intent with instant URL deep-links (`https://jameshyojaelee.github.io/FigSmith/?template=<slug>`):
     - *Pathways & Mechanisms (`36`):* CAR-T immunological synapse, Prime/CRISPR-Cas9/Epigenome editing, LNP-mRNA endosomal escape, ADC bystander killing, GPCR/cAMP & RTK/MAPK, cGAS-STING innate sensing, PROTAC ubiquitin-proteasome degradation, ferroptosis/apoptosis, synaptic vesicle cycle, gut-brain-microbiome axis, TCR-pMHC structural dock, viral fusion.
     - *Multi-Panel Journal Plates (`28`):* Exact millimeter plates for *Nature* (`89` / `183 mm`), *Science* (`57` / `121` / `184 mm`), *Cell* (`85` / `174 mm`), *PNAS*, *eLife*, *PLOS PACE*, *NEJM* clinical summary, and *bioRxiv*—pre-populated with realistic synthetic single-cell/dose-response/blot panels demonstrating live `osi-handoff-v2` bindings and calibrated `50 µm` scale bars.
     - *Workflows, Grants & Graphical Abstracts (`32`):* NIH R01 Specific Aims visual header (`190.5 mm`), ERC Consolidator graphical roadmap, *Cell* `1200×1200` & *Elsevier* `1328×531` graphical abstracts, Visium/Xenium spatial omics workflow, Perturb-seq pooled CRISPR screen, organoid drug screening `384`-well timeline, clinical Phase I/II CONSORT diagram, and 6 **Motion Studio** animated video-abstract starters!
3. **3-Second "Aha!" Interactive Landing Hooks (Zero Sign-Up):**
   - **"Fix This Rejected Figure" (`?demo=reviewer2`):** Loads a figure containing 4 classic journal desk-reject errors (`4.2 pt` shrunk label, red/green deuteranopia collision, stretched blot aspect ratio, uncalibrated microscopy crop). Visitor presses **`Run Reviewer #2` → `Auto-Fix`** and watches the score jump to `100/100` in real time.
   - **"Drop Any Legacy Figure" (`?demo=migrate`):** Drag an old PNG/SVG/PDF onto the landing banner to watch live client-side clean-room CC0 decomposition with an explicit badge: **`100% Local WASM · 0 Bytes Uploaded`**.

---

### 3.2 Native Desktop Signing, Package Managers & iPadOS Apple Pencil Companion

#### Zero-Warning Native Installers & Every Researcher's Package Manager

| Channel | Current `v0.3.2` State | V4 Polish Deliverable |
| :--- | :--- | :--- |
| **macOS Signed & Notarized** | `release.yml` builds universal/arch `.dmg` (`<80 MiB`), enforces `R-08` (no unsigned `.appex`), and supports conditional `APPLE_SIGNING_IDENTITY`. | Provision Apple Developer ID Application cert + `xcrun notarytool` + `xcrun stapler staple` in `release.yml` **eliminating `xattr -cr` Gatekeeper friction forever**; enable signed Tauri v2 delta auto-updates (`latest.json`). |
| **Homebrew (`brew`)** | `packaging/homebrew/figsmith.rb` (`sha256 :no_check`). | Auto-stamp exact `sha256` digests in `release.yml`, publish `jameshyojaelee/homebrew-tap` immediately, and submit upstream to **`homebrew/cask` (`brew install --cask figsmith`)** + formula `brew install figsmith-cli`. |
| **Windows Authenticode & `winget`** | `release.yml` builds NSIS `.exe` + WiX `.msi` (`x64` & `arm64`). | Sign `.exe`, `.msi`, and `figsmith.exe` via Azure Trusted Signing / EV Authenticode (zero SmartScreen warning) + automated PR to `microsoft/winget-pkgs` (**`winget install FigSmith.FigSmith`**). |
| **Linux Flathub & Conda-Forge** | `.deb`, `.rpm`, `.AppImage` (`<180 MiB`), and `<35 MiB` static musl `figsmith-hpc-linux-*.tar.gz`. | Publish verified Flatpak on **Flathub (`org.figsmith.FigSmith`)** with XDG Desktop Portal file grants + publish headless `figsmith` CLI to **`conda-forge` / `pixi` (`mamba install -c conda-forge figsmith`)** for instant Slurm/HPC cluster adoption. |

#### iPadOS Apple Pencil Companion Workflow (`OpenScienceInfra-iOS` Studio Module)
`scripts/build_ios_module.mjs` already compiles `apps/web/dist-ios/` with `studio.manifest.json` (`supportsApplePencil: true`, `minRamMb: 512`, `WKWebView` `96 MiB` tile cache cap per `SCENE_SCHEMA_V1 §5`, and `500 ms` palm-rejection pen window). We turn iPad + Apple Pencil into a **superpower BioRender's desktop-web UI cannot match**:

1. **On-Device "Bio-Ink" Gesture Recognition (100% Offline, `<500 KB` Stroke Classifier):**
   - Draw a wavy double curve → snaps instantly into a smooth cubic-Bézier **`ParametricMembraneNode`** (`figsmith-bio`).
   - Draw a double-loop helix → snaps into an exact `10.5 bp/turn` **`ParametricDnaNode`**.
   - Draw a stroke ending in `>` or `|` or `o` between two placed icons → snaps into an orthogonal or curved SBGN **`ConnectorNode`** (`activation` `→`, `inhibition` `⊣`, `catalysis` `○`).
   - Draw a rectangle and write `A` or `b` in its top-left corner → creates a millimeter-locked **`Panel` frame** (`GroupNode`).
   - Sketch a rough circle/Y-shape/mouse silhouette + scribble `"T cell"` or `"IgG"` (Apple Scribble text input) → pops a radial 3-icon CC0 picker right at the Apple Pencil tip!
2. **PI Redline Review Layer (`review_ink` Non-Destructive Markup):**
   - A PI opens a trainee's `.figsmithz` from Files / iCloud / Git Working Copy / AirDrop on an iPad during a flight, marks up arrows and panel order on an isolated non-printing `review_ink` overlay (or directly nudges vector nodes with Pencil Pro squeeze tool-switching), and AirDrops it back—zero raster flattening, zero lost BioSuite SHA-256 provenance.

---

### 3.3 Institutional IT & Air-Gapped Biopharma Deployment Story

Top-20 pharmaceutical companies, biotech R&D sites, defense/national labs (NIH, DOE, DARPA performers), and clinical genomics centers represent the highest-leverage institutional champions—and they **despise cloud-only SaaS** for pre-patent discovery figures.

FigSmith wins enterprise InfoSec approval in **days rather than 9-month SaaS vendor audits** because **data sovereignty is enforced mathematically in Rust (`R-18`), not by a SaaS Terms-of-Service promise**:

1. **MDM Policy-Locked Air-Gap Installers (Jamf `.pkg`/`.mobileconfig` & Intune/GPO `.msi`/`.admx`):**
   - IT administrators deploy a read-only system policy (`/etc/figsmith/policy.json`, macOS Managed Preferences `org.figsmith.desktop`, or Windows `HKLM\Software\Policies\FigSmith`) enforcing:
     - `privacyTier = "airgapped_local_only"` (**immutable by end users or agents**, honoring `R-18` monotonic tightening—hard-blocking all non-loopback sockets, updater checks, external URLs, and cloud CLIs with `PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`),
     - `zeroOnlyRequired = true` (optional legal policy locking all corporate decks/publications strictly to `CC0-1.0`/`PDM-1.0`/`US-Gov-PD` so corporate legal never worries about missing `CC-BY-3.0` credits in investor or FDA IND filings!),
     - `allowedMcpEndpoints = ["http://127.0.0.1:11434"]` (permitting local workstation Ollama or an approved on-prem VPC vLLM gateway while blocking public LLM egress),
     - `internalRegistryDir = "/mnt/corp-share/figsmith-packs"` (pre-loading corporate `.figsmith-kit` brand templates and proprietary compound/target icon packs offline).
2. **Self-Hosted Zero-Egress Intranet Web Studio (`figsmith-web-airgap.oci.tar`):**
   - Single `<90 MB` rootless, read-only container image serving Web Studio + all `75,000+` `.fspack` shards internally over HTTPS with strict Content-Security-Policy (`default-src 'self' blob: data:; connect-src 'self'; frame-ancestors 'none'`), zero external CDN/font requests, and zero analytics scripts.
3. **Day-1 InfoSec & Regulatory Audit Bundle (`docs/enterprise/`):**
   - Every GitHub Release automatically attaches:
     - **Signed CycloneDX 1.6 & SPDX 2.3 SBOMs** (`cargo-sbom` + `npm sbom`),
     - **`cargo-deny` Zero-Copyleft & License Compliance Receipt** (`R-01`/`R-02`),
     - **GitHub Artifact Attestation (`SLSA Build Level 3`, verifiable offline via `gh attestation verify`)**,
     - **Data-Flow & Threat-Model Whitepaper** documenting the `roxmltree` SVG Firewall (`R-16`), loopback bearer-token pre-auth firewall (`:47861`, `R-06`), and `0600` metadata-only `~/.figsmith/privacy-audit.jsonl` audit trail.

---

## 4. 90-Day High-Leverage Execution Sequence

We sequence execution strictly by **compounding leverage**: first remove every onboarding and trust barrier (Days 1–30), then destroy BioRender/Illustrator switching costs and embed into daily manuscript builds (Days 31–60), then ignite multi-player community, citation, and institutional network effects (Days 61–90).

### Phase-by-Phase Execution Roadmap

| Window | Strategic Theme | High-Leverage Deliverables | Compounding Adoption Loop Unlocked |
| :--- | :--- | :--- | :--- |
| **Days 1–30**<br/>*Friction Zero & Manuscript Compiler* | **Instant Onboarding, Signed Trust & Build-Time Stickiness** | 1. **Streaming Web Studio (`<1.8 MB` cold boot, `<1.5 s` TTI)** with shard-on-demand `.fspack` loading into Worker OPFS.<br/>2. **Expand `52` → `96` 1-Click Templates** + `?demo=reviewer2` interactive landing fixer.<br/>3. **Apple Notarization + Windows Authenticode** in `release.yml` + mainline **Homebrew Cask**, **Winget**, **Flathub**, and **Conda-Forge / Pixi** (`figsmith` CLI).<br/>4. **`figsmith render` (`--watch`, `--depfile`, `--strict-audit`)** + **Quarto Extension**, **Typst WASM (`@preview/figsmith`)**, and **VS Code Custom Editor**. | Visitors hit an editable *Nature* template in `<1.5 s` with zero Gatekeeper/SmartScreen popups; computational labs wire `figsmith render` into Git/CI so FigSmith runs on **every manuscript commit**. |
| **Days 31–60**<br/>*Switching-Cost Destruction* | **Legacy Migration, Office/Adobe Round-Trip & Notebook Loops** | 1. **Clean-Room Legacy Figure Decomposer (`figsmith migrate` + Studio Drag-and-Drop)** for PNG/PDF/SVG → editable `Arimo` text, SBGN connectors, panels & matched CC0 icons with Ghost-Underlay triage.<br/>2. **Native DrawingML `.pptx` Shape Lowering + `.pptx` / `.key` Slide Importers** + dual-stream `.ai`/CMYK `.eps` lossless round-trip.<br/>3. **`jupyterlab-figsmith` (`anywidget`), `figsmithr` (RStudio/Positron), & Overleaf Git Action / Companion**.<br/>4. **Air-Gapped Biopharma Kit** (MDM plist/ADMX policies, offline OCI Web Studio container, signed SBOM + SLSA L3 attestations). | Labs convert years of trapped BioRender PNGs, Illustrator `.ai` plates, and PI Keynote/PowerPoint decks in minutes; R/Python analysts push `ggplot2`/Scanpy panels straight into live multi-panel plates; enterprise IT greenlights site-wide rollouts. |
| **Days 61–90**<br/>*Network Effects & Citation Flywheel* | **75k+ CC0 Registry, Lab Kits, Zenodo DOIs & iPad Bio-Ink** | 1. **Open Git-Backed Community Registry (`figsmith-registry`)** with 6-gate PR CI (`R-16`/`R-17`, `lint_editorial_svg.py`, CL/GO/MeSH port physics, contact-sheet bot, ORCID minting) + clean-room CC0 replacements for `1,114` `CC-BY-3.0` Servier icons (**scaling corpus to `75,000+` CC0**).<br/>2. **`.figsmith-kit` Lab & Consortium Style Kits** (launching 6 flagship kits with scverse, nf-core, spatial, CRISPR, structural & clinical communities).<br/>3. **Cryptographic `.figsmithz` Provenance + `figsmith publish --zenodo`** (`#doi=...` 1-click Web Studio reader fork links + automatic `CITATION.cff` citation boilerplate).<br/>4. **iPadOS Apple Pencil Bio-Ink & PI Redline Layer** in `OpenScienceInfra-iOS`. | Every published preprint/paper carrying a `.figsmithz` Zenodo DOI becomes an interactive 1-click Web Studio demo & forkable template; consortium `.figsmith-kit`s onboard entire subfields; community PRs compound the CC0 library faster than any closed SaaS art team. |

---

### North-Star Metrics & Instrumentation (100% Zero-Telemetry Compliant)

Because FigSmith enforces **zero user telemetry**, we measure traction exclusively through verifiable public open-source, package-registry, and scholarly citation signals:

| Funnel Stage | Metric | Day-30 Target | Day-90 Target | Verification Source |
| :--- | :--- | :---: | :---: | :--- |
| **1. Zero-Friction Trial** | Web Studio cold-start TTI / Boot payload | `< 1.5 s` / `< 1.8 MB` | `< 1.2 s` / `< 1.5 MB` | Playwright CI Lighthouse gate on `apps/web/dist` |
| **2. Distribution Reach** | Cumulative CLI + Desktop installs across GitHub Releases, Homebrew, Winget, Flathub, Conda-Forge & npm `@figsmith/cli` | `5,000+` | `25,000+` | Public GitHub Release asset counters, Conda-Forge/npm/Flathub download stats |
| **3. Corpus & Template Moat** | Verified Zero-Attribution (`CC0-1.0` + `US-Gov-PD`) icons / Curated 1-click templates | `60,000` / `96` | **`75,000+` (`100%` hero CC0)** / `120+` | `corpus/packs/packs-index.json` & `figsmith-registry` CI manifest |
| **4. Figures-as-Code Stickiness** | Public GitHub/GitLab/Overleaf repos containing `*.figsmith`, `_extensions/figsmith`, or `@preview/figsmith` | `150+` repos | `1,000+` repos | Public GitHub code search & Typst Universe / Quarto extension stats |
| **5. Scholarly Citation Flywheel** | Preprints & peer-reviewed papers citing Zenodo DOI `10.5281/zenodo.25662923` or depositing `.figsmithz` Source Data on Zenodo | `25+` preprints | `150+` papers/preprints & `5` consortium `.figsmith-kit`s | Zenodo / OpenAlex / EuropePMC full-text DOI & `.figsmithz` query |

---

### Explicit Strategic Anti-Goals (Protecting the Moat)

To keep velocity high and trust unassailable, FigSmith **explicitly refuses** the following traps:

1. **No Hosted SaaS Accounts, Cloud Sync Databases, or Paid "Pro" Tiers:** Adding accounts immediately destroys our strongest differentiation against BioRender (instant zero-login Web Studio + zero-audit Pharma InfoSec adoption). Multi-player collaboration runs over tools labs already trust: **Git, iCloud/Dropbox/OneDrive `.figsmithz` files, `.figsmith-kit` repos, and Zenodo DOIs**.
2. **No Generative Raster AI ("Text-to-JPEG Scientific Slop"):** Generative diffusion images hallucinate deformed anatomy, illegible gibberish labels, fake Western blot bands, and uneditable pixels—triggering journal misconduct rejections. FigSmith doubles down strictly on **Vetted-Vector MCP (`R-14`)**: deterministic Rust layout over verified CC0 vectors, exact `figsmith-bio` geometry, and SHA-256-evidenced BioSuite data.
3. **No Dilution of License Purity (`R-01`, `R-02`, `R-17`):** Never accept `CC-BY-NC`, `CC-BY-SA`, `CC-BY-ND`, `GPL`, scraped third-party vectors, or unverified community uploads. Replacing the remaining `1,114` `CC-BY-3.0` Servier icons in `pack-core-hero.fspack` with clean-room `CC0-1.0` equivalents makes FigSmith's default workspace **100% Zero-Attribution Eligible**—turning legal peace of mind into an insurmountable competitive moat.
