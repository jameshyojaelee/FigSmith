# FigSmith Ideation v4 · Track 02: Cover-Grade Publication Aesthetics & Reviewer #2 2.0

**Role:** Senior Scientific Art Director (*Nature Reviews* / *Cell Press* / *Science*) & Automated Peer-Review Architect  
**Target Repository:** `/scratch/jameslee/projects/FigSmith`  
**Grounded Baseline Inspected:**
- Core Scene, Appearance & Typography: `crates/figsmith-core/src/{schema.rs, appearance.rs, typeset.rs, color.rs, spatial.rs}`
- Reviewer #2 Engine (Rust + Web Parity): `crates/figsmith-core/src/auditor.rs` (`FIG-001`..`FIG-015`), `apps/web/src/audit/{reviewer.ts, fixes.ts, presentation.ts}`
- Unified Scene → SVG/PDF/TIFF Lowering & Venues: `crates/figsmith-cli/src/render.rs`, `crates/figsmith-export/src/journals.rs`, `apps/web/src/color/{recolor.ts, cmyk.ts}`
- Parametric Bio-Geometry & Editorial Corpus: `crates/figsmith-bio/src/{membrane.rs, nucleic.rs, connectors.rs}`, `scripts/editorial_generators/svg_kit.py`, `corpus/templates/index.json`
- Vector Import & Plate Topologies: `apps/web/src/interop/{pdfVectorImport.ts, universalImport.ts}`, `apps/web/src/templates/plateGenerator.ts`

---

## Executive Diagnosis: Crossing the "Last 15% Uncanny Valley" of Scientific Figures

FigSmith already possesses an unusually strong deterministic foundation: a millimeter-exact `FigSmithDocV1` AST (`MM_PER_PT = 25.4 / 72.0`), curvature-integrated lipid bilayers (`figsmith-bio/src/membrane.rs`), 130°-groove B-DNA with exact depth-swap splitting (`nucleic.rs`), an OWASP-hardened 4-tier icon normalizer (`SVG_STYLE_CONTRACT.md`), 6 muted editorial flat palettes (`svg_kit.py`), a zero-dependency PDF vector parser (`pdfVectorImport.ts`), and a 15-rule deterministic pre-submission auditor (`FIG-001`..`FIG-015`).

Yet if you place a senior *Nature Reviews Molecular Cell Biology* or *Cell* in-house illustrator next to a typical multi-panel scientific figure tool, five immediate tells separate **"clean software vector output"** from **"$500/hr hand-art-directed publication plate"**:

1. **Equal-Chroma Salience Soup:** Every organelle, receptor, arrow, and bar uses `slot1`..`slot6` at comparable saturation. In a real *Nature Reviews* spread, **80% of the canvas is quiet structural context** (warm stone/ivory washes, desaturated slate keylines, neutral `#9E9E9E` controls), reserving high OKLab chroma strictly for the **5–8% causal biological delta**.
2. **Outer-Box vs. Inner-Spine Alignment:** `plateGenerator.ts` and `FIG-007` align outer `GroupNode.panel.frame` rectangles, whereas human art directors align **inner plot axis spines** and **shared horizontal typography baselines** across sibling panels, letting y-axis label margins breathe into gutters.
3. **Flatness Without Atmospheric Scale Separation:** `appearance::zoom_marks` currently draws two bare straight wireframe lines between `LinkedPanelNode` corners, and `node_struct!` carries a dormant `shadow: bool` field (`schema.rs`) that `render.rs` never lowers—because naive `<feDropShadow>` / `<feGaussianBlur>` filters violate `svg_kit.py`'s anti-slop ban and trigger ugly rasterization boxes in Illustrator and journal CMYK RIPs.
4. **Typographic Micro-Slop:** `typeset.rs` shifts sub/superscripts (`+0.2 em` / `-0.35 em` at `0.7×` scale) without optical stroke-weight compensation; `render.rs` places panel letters (`a`, `b`, `c` / `A`, `B`, `C`) by font advance origin `x = 0` rather than shaped glyph ink bounds; and scientists routinely leave human genes upright (`TP53`), negative ticks as hyphens (`-2`), units unspaced (`50µm`), or $K_\text{d}$ fully italicized (*Kd*).
5. **Syntactic Preflight vs. Scientific Refereeing:** `FIG-001`..`FIG-015` verify font floors, DPI, CVD pairs, and `caption_panel_refs` set membership, but cannot yet catch **left-handed reflected B-DNA**, **upside-down transmembrane receptors**, **copy-pasted scale bars on zoomed insets**, **truncated bar-chart y-axes**, **dynamite plots hiding $n=4$ distributions**, or **caption prose saying "red and green" after the figure was recolored to Okabe–Ito**.

Every architecture below preserves FigSmith's core invariants: **100% deterministic Rust/WASM execution**, **zero SVG `<filter>` tags**, **strict `deny_unknown_fields` optional-key compatibility**, **zero data-pixel alteration**, and **R-18 privacy compliance**.

---

## 1. Nature / Cell / Science Art Direction Engine

### 1.1 Visual Hierarchy & Focal-Weight Scoring (`FocalSalienceSolver`)

A $500/hr medical illustrator never colors objects in isolation; they budget **perceptual salience** across the entire artboard so a reader's eye lands on the primary mechanism within **250 ms** (the "arm's-length squint test").

#### Mathematical Formulation (Deterministic over `SceneGeometry` + OKLab)
For every visible painted node $n \in \mathcal{V}$ with painted page bounds $B_n$ (`Ctx::painted_bounds`) and local background surround color $c_{\text{bg}}(n)$ (`auditor::background_at`):

1. **Perceptual Chromatic & Luminance Pop:** Convert resolved fill/stroke paints and surround to OKLab $(L, a, b)$, with chroma $C = \sqrt{a^2 + b^2}$:
   $$\Delta_{\text{pop}}(n) = \sqrt{w_L (L_n - L_{\text{bg}})^2 + w_C (C_n - C_{\text{bg}})^2 + w_H \Delta H_{\text{OKLab}}^2}, \quad (w_L = 1.0,\; w_C = 2.4,\; w_H = 1.2)$$
2. **Contour Contrast Multiplier:** Leverage `svg_kit.py`'s existing `data-stroke-role="contour"|"detail"` contract and effective print stroke width $w_{\text{pt}}(n)$:
   $$\kappa_{\text{edge}}(n) = 1 + 0.35 \cdot \mathbb{I}[\text{contour}] \cdot \min\!\left(\frac{w_{\text{pt}}(n)}{0.75}, 1.8\right)$$
3. **Topological Centrality Boost:** On pathway/workflow graphs induced by `ConnectorNode` endpoints, nodes with nonzero in/out modulation or `PtmKind` / `badge` annotations receive a structural focus prior $\tau(n) \in [1.0, 1.45]$.
4. **Area-Normalized Focal Weight:**
   $$W(n) = \Delta_{\text{pop}}(n) \cdot \kappa_{\text{edge}}(n) \cdot \tau(n) \cdot \left(\frac{\text{Area}_{\text{ink}}(n)}{\text{Area}_{\text{artboard}}}\right)^{0.65}$$
   Normalized across the panel or page into $p_n = W(n) / \sum_k W(k)$, the **Salience Entropy** is:
   $$H_{\text{salience}} = -\frac{1}{\ln |\mathcal{V}|} \sum_{n \in \mathcal{V}} p_n \ln p_n \in [0, 1]$$

#### Concrete Engine Mechanics & Schema Hooks
- **The 80 / 15 / 5 Editorial Chroma Budget:**
  - **80% Structural & Tissue Context (`SemanticHierarchy::Context`):** Restricted to OKLab $L \in [0.88, 0.97], C \le 0.032$ (generalizing `svg_kit.py`'s `TISSUE_HEXES = ("#EFE8DF", "#D6C8B8")` and `#E2E8F0` into automatic background washes for host cells, cytoplasm, lipid bilayers, and wild-type/vehicle controls `#9E9E9E`).
  - **15% Supporting Actors (`SemanticHierarchy::Supporting`):** Muted editorial mid-tones ($C \in [0.04, 0.09]$, e.g., `slate_blue` `#5B84B1`, `sage_teal` `#4E9A8F`, `lab_graphite` `#64748B`).
  - **5–8% Focal Mechanism (`SemanticHierarchy::Focal`):** High-clarity editorial accents ($C \in [0.12, 0.19]$, e.g., Liang magenta `#C9265E`, terracotta `#C86D58`, ochre `#C99A49`, or Cell vibrant `#0077BB`) reserved strictly for the perturbation, catalytic site, edited base, or lead drug curve.
- **Optional AST Role Tag:** Add `#[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")] pub visual_role: Option<VisualRole>` (`Focal | Supporting | Context | Control`) on `GroupNode`, `IconNode`, `ShapeNode`, and `VectorPathNode`.
- **1-Click "Spotlight Mechanism / Quiet Context" Action (`apps/web/src/state/proActions.ts` & `recolor.ts`):** Select 1–3 hero nodes and click **Spotlight**. FigSmith non-destructively attenuates all non-selected `Supporting`/`Context` nodes via `IconNode.tint_amount` and OKLab chroma compression ($C' = 0.38 C,\; L' = \text{lerp}(L, L_{\text{canvas}}, 0.32)$), dropping $H_{\text{salience}}$ from `> 0.92` ("chromatic shout") into the *Nature Reviews* sweet spot `[0.58, 0.74]`.
- **Proof Overlay (`Overlay::FocalHeatmap` in `crates/figsmith-cli/src/render.rs`):** Extends `pub enum Overlay { None, Bounds, AuditHighlights, Grid, FocalHeatmap, RhythmGrid }` to render a monochrome-desaturated figure overlaid with crisp vector iso-contours around the top-3 focal attractors.

---

### 1.2 Negative-Space & Whitespace Rhythm (`EditorialRhythmGrid`)

Amateur figures pack ink wall-to-wall or leave accidental gaps that invert **Gestalt proximity**—making an inner label look closer to the neighboring panel than to its own plot.

#### The 4-Tier Gestalt Spacing Invariant
Enforced deterministically in millimeters scaled by `spec.body_pt / 7.0`:

| Tier | Symbol | Target Range (`nature-2col`) | Architectural Rule |
| :--- | :---: | :---: | :--- |
| **T1 · Micro-Attachment** | $\delta_1$ | `0.8 – 1.4 mm` | Distance from callout leader tip, PTM badge (`+P`), or tick mark to its owning glyph/spine. |
| **T2 · Intra-Panel Grouping** | $\delta_2$ | `1.8 – 2.8 mm` | Clearance between sibling pathway icons, legend keys, or axis title to tick labels ($\delta_2 \ge 1.5\,\delta_1$). |
| **T3 · Panel Safe Padding** | $\delta_3$ | `2.6 – 3.6 mm` | Breathing margin between a panel's content envelope (below badge header) and panel boundary ($\delta_3 \ge 1.3\,\delta_2$). |
| **T4 · Inter-Panel Gutter** | $G$ | `4.8 – 6.8 mm` | Separation between adjacent panel ink envelopes (**hard Gestalt law: $G \ge 1.65\,\delta_3$** when panels lack explicit background cards). |

#### Voronoï Breathing-Room & Local Ink-Density Solver
- Build directly on `crates/figsmith-core/src/spatial.rs` (`rstar::RTree`):
  1. Rasterize exact analytic curve/glyph AABBs onto a fast `0.5 mm × 0.5 mm` occupancy bitfield $I(x,y)$ in Rust (`< 0.4 ms` for 500 nodes).
  2. Convolve with a separable box kernel of radius $R = 6\text{ mm}$ to obtain local ink density $\rho(x,y) \in [0, 1]$.
  3. **Target Editorial Envelope:** Global panel ink occupancy $\bar{\rho} \in [0.18, 0.34]$ (66–82% open breathing space), peak local window $\max \rho(x,y) \le 0.48$, and center-of-mass balance $|\vec{x}_{\text{ink}} - \vec{x}_{\text{center}}| \le 0.08\,[W, H]$.
  4. When an author clicks **"Balance Whitespace"** (or runs `compose_pathway_scaffold`), a small convex Quadratic Program (QP) adjusts inter-rank column pitches (`gap_x_mm`) and row heights (`gap_y_mm`) while preserving topological ordering and connector ports, relieving $\rho > 0.48$ bottlenecks without enlarging the journal artboard.

---

### 1.3 Multi-Scale Depth Layers (Macro Tissue → Cellular Niche → Molecular Inset Zooms)

Cover-grade mechanism figures (like `ed01_nature_in_vivo_crispr_lnp` and `ed05_nature_neurovascular_microglia` in `corpus/templates/index.json`) tell a **3-scale causal story**: *Organ/Tissue* (liver sinusoid) $\rightarrow$ *Cellular Niche* (hepatocyte endosomal escape) $\rightarrow$ *Molecular Atomic Detail* (Cas9–deaminase nicking the target R-loop).

Currently, `ZoomSource` (`schema.rs:1333`) and `appearance::zoom_marks` (`appearance.rs:286`) only connect two `LinkedPanelNode` raster/SVG panels with two thin straight lines.

```
Plane 0: Macro Organ/Tissue       Plane 1: Cellular Niche          Plane 2: Molecular Loupe
┌─────────────────────────┐      ┌──────────────────────────┐     ╭────────────────────────╮
│ Warm stone wash #F6F2EC │ ───► │ Mid-tone editorial fills │ ──► │ Crisp white #FFFFFF    │
│ Muted 0.55pt slate ink  │  ╱   │ 1.0pt #2B4663 contours   │  ╱  │ 1.35pt dark keylines   │
│ Compressed ΔL <= 0.22   │ ╱    │ Bilayer + organelle lumen│ ╱   │ Shaded frustum cone +  │
└─────────────────────────┘╱     └──────────────────────────┘╱    │ knockout halo + "150×" │
                                                                  ╰────────────────────────╯
```

#### Concrete Upgrades to `schema.rs`, `appearance.rs`, and `render.rs`
1. **Promote `ZoomSource` to Any `GroupNode` (`VectorZoomLens`):**
   - Allow `GroupNode` to carry `pub zoom_source: Option<ZoomSource>` pointing to *any* target node or normalized region `(target_id, rect_norm)`—so a pure-vector molecular pathway inset (`GroupNode` clipped to `PanelClipShape::Circle` or `RoundedRect`) can zoom out of an `IconNode` (`fs_ed_liver_organ`) or a `ParametricMembraneNode` dock!
2. **Shaded Frustum Callout Cones & Knockout Bridges (`appearance::zoom_marks` v2):**
   - Upgrade `ZoomMarks` beyond `callouts: Vec<[P; 2]>` to support `ZoomCalloutStyle`:
     - `WireframeTapering`: Two tangent-matched outer rays computed analytically to circular/rounded-rect inset tangents (not corner-to-corner secants that cut through circular loupes!), with a `1.8 pt` background-colored knockout halo (`under_fill: true` via `ExtraStroke` mechanics) wherever the rays cross Plane 0/1 ink.
     - `TranslucentFrustum`: Closed trapezoid/cone polygon connecting the ROI ring on Plane $k$ to the tangent points of the loupe on Plane $k+1$, filled with a 2-stop linear gradient (`opacity: 0.14 → 0.03` in `theme.stroke` or focal slot tint) plus subtle `0.6 pt` outer tangent rails and a double-ring bezel (`#FFFFFF` inner `1.2 pt` + `#233044` outer `0.85 pt`).
3. **3-Plane OKLab Atmospheric Perspective (`depth_plane: Option<u8>` = `0 | 1 | 2`):**
   - Zero blur filters. Atmospheric recession is achieved purely via **value compression and stroke-weight hierarchy** (exactly how medical illustrators paint gouache/vector layers):
     - `depth_plane = 0` (Macro background): Compress lightness toward paper ($L' = 0.88 + 0.10 L$), cap chroma $C' \le 0.035$, scale effective contour strokes by $0.65\times$.
     - `depth_plane = 1` (Cellular foreground): Standard `PaletteId::Editorial` fills, $1.0\times$ stroke weight.
     - `depth_plane = 2` (Molecular callout lens): Crisp `#FFFFFF` (or `#0F172A` on dark) opaque lens floor, $+15\%$ stroke contrast, and a pure-vector multi-step ambient contact shadow separating the lens over Plane 0/1.

---

### 1.4 Editorial Stipple, Rim-Light & Soft-Occlusion Shaders Without "AI Slop"

#### The Anti-Slop Vector Shader Contract
"AI slop" in scientific figures comes from raster diffusion artifacts, muddy 12-stop rainbow meshes, plastic spherical Phong highlights, and SVG `<filter><feGaussianBlur>` tags that break `lint_editorial_svg.py` (`BANNED_TAGS`), bloat PDFs, and rasterize at low DPI inside Adobe Illustrator.  
**Rule:** *Every FigSmith editorial shader must compile deterministically in Rust (`appearance.rs` / `figsmith-bio`) into pure `<path>`, `<clipPath>`, `<pattern>`, and $\le 3$-stop OKLab `<linearGradient>` geometry.*

#### Four High-Craft Medical-Illustrator Shaders
1. **Directional Rim-Light & Crescent Inner Bevel (`EditorialShader::RimBevel`):**
   - Uses `kurbo` parallel offset curves on closed `ShapeNode`, `VectorPathNode`, `Bilayer` heads, and `DnaHelix` front ribbons along a global studio top-left key light $\vec{L} = (-\cos 55^\circ, -\sin 55^\circ)$:
   - Clips two boolean crescent paths inside the silhouette (`clip_path` already managed by `Emitter::clip_path` in `render.rs:1012`):
     - *Sunlit Rim* (`0.35 mm` offset along $-\vec{L}$): flat fill at `oklabShift(base, +0.11 L, -0.02 C)` (`#FFFFFF` at `0.38` opacity or solid pre-blended opaque hex so zero alpha reaches EPS/CMYK!).
     - *Core Terminator Crescent* (`0.55 mm` offset along $+\vec{L}$): solid pre-blended OKLab shade `oklabShift(base, -0.09 L, +0.015 C)`—matching `svg_kit.py`'s 4-tone `tint / base / shade / stroke` discipline automatically!
2. **Pure-Vector Layered Soft Occlusion (`EditorialShader::AmbientContact` — Activating `shadow: bool`):**
   - `schema.rs:1383` already persists `pub shadow: bool` on every posed node! Instead of a blurry raster shadow, lower `shadow: true` (and `EditorialShader::AmbientContact`) in `render.rs` as a **3-tier stepped vector umbra** beneath the node in cool slate-umber (`#1E293B` on light paper):
     - Ring 1: silhouette translated `(0.0, +0.28 mm)` expanded `+0.12 mm`, `opacity="0.09"`
     - Ring 2: silhouette translated `(0.0, +0.52 mm)` expanded `+0.32 mm`, `opacity="0.05"`
     - Ring 3: silhouette translated `(0.0, +0.80 mm)` expanded `+0.58 mm`, `opacity="0.025"`
   - At 300–600 DPI print scale (and in vector PDF viewers), 3 concentric sub-millimeter vector silhouettes fuse optically into a velvety *Cell Press* paper-elevation shadow while remaining 100% crisp vector paths in Illustrator!
   - **Receptor-in-Membrane Ambient Pocket:** In `figsmith-bio/src/membrane.rs`, when carving a `DockInterval` for a transmembrane protein, emit a `0.45 mm` darkened shade collar on the adjacent hydrophobic `core_pieces` boundary so the receptor looks physically embedded *inside* the lipid bilayer rather than pasted as a sticker on top.
3. **Curvature-Modulated Pen-and-Ink Stipple (`PatternKind::EditorialStipple`):**
   - Extend `PatternKind` (`schema.rs:422` & `appearance.rs:155`) with `EditorialStipple { density: f64, seed: u32 }`.
   - Pre-compute a periodic **Blue-Noise / Bridson Poisson-Disk** canonical tile (32 dots per tile, zero grid-aliasing Moiré, deterministic `splitmix64` matching `membrane.rs:184`).
   - For curved anatomical contours or vesicles, modulate dot radii $r_i \in [0.08, 0.22]\text{ mm}$ as a function of signed distance to the terminator edge $(\vec{n}(x,y) \cdot \vec{L})$, producing authentic *Scientific American* / *Nature* pen-and-ink stipple shading in `<40` vector subpaths (`M x y a r r 0 1 0 2r 0 ...` single batched `<path>`, obeying `svg_kit.py`'s primitive budget!).
4. **Cutaway Rind & Lumen Depth (`EditorialShader::CutawayOrganelle`):**
   - One-click appearance modifier on closed `VectorPathNode`s (cells, endosomes, LNPs, nuclei, vessels): uses `ExtraStroke` (`schema.rs:1315`) + inner offset contour to render an outer contour stroke (`1.2 pt #2B4663`), a `0.55 mm` bright tissue-wall cross-section rind (`tint`), an inner rim keyline (`0.7 pt shade`), and a recessed warm interior cavity (`#EFE8DF` $\rightarrow$ `#DDD2C4` subtle radial depth).

---

### 1.5 Typographic Micro-Craft (`typeset.rs`, `shaping.rs`, `render.rs`)

Typography is where *Nature* and *Cell* copy-editors immediately spot amateur figures.

#### A. Scientific Nomenclature Auto-Typesetter (`BioTypesetLexer` in `crates/figsmith-core/src/typeset.rs`)
A deterministic finite-state biological/chemical tokenizer (backed by a compact embedded symbol trie of HGNC/MGI gene stems, IUPAC formulas, and SI units) that offers **live inline lint squiggles + 1-click "Typeset Scientific Nomenclature"** converting flat `Run` strings into structured `Vec<Run>`:

| Raw Scientist Input | Auto-Typeset `Vec<Run>` Output | Rule & Domain Convention |
| :--- | :--- | :--- |
| `TP53 / BRCA1 mRNA` | *TP53* / *BRCA1* mRNA | Human gene/transcript contexts (`mRNA`, `knockout`, `−/−`, `locus`, `promoter`, `CRISPRi`) $\rightarrow$ **ALL-CAPS italic** (HGNC). |
| `Trp53fl/fl; KrasG12D/+` | *Trp53*<sup>fl/fl</sup>; *Kras*<sup>G12D/+</sup> | Mouse/rat allele syntax $\rightarrow$ **Title-case italic** stem + **upright superscript** allele (`+/−` uses true minus `U+2212`). |
| `p53 / KRAS protein` | p53 / KRAS protein | Protein product contexts (`western`, ` phosphorylation`, `p-ERK1/2`, `ChIP`, `complex`) $\rightarrow$ **upright Roman**. |
| `recA, lacZ+, EcoRI` | *recA*, *lacZ*<sup>+</sup>, *Eco*RI | Bacterial locus (lowercase italic) & restriction endonuclease (3-letter italic genus/species prefix + upright strain/Roman). |
| `Ca2+, H2PO4-, [13C6]glucose` | Ca<sup>2+</sup>, H<sub>2</sub>PO<sub>4</sub><sup>−</sup>, [<sup>13</sup>C<sub>6</sub>]glucose | Stoichiometric subscripts, ionic charge superscripts (`2+`, `−`, never `-2`), and leading isotopic mass superscripts. |
| `IC50 = 2.4 uM, Kd = 1.8e-9 M` | IC<sub>50</sub> = 2.4 µM, *K*<sub>d</sub> = 1.8 × 10<sup>−9</sup> M | Italic physical equilibrium *K* with upright subscript d; `uM` $\rightarrow$ `µM` (`U+00B5`); thin space `U+2009` (`0.167 em`) before units; true `×` (`U+00D7`) and `−` (`U+2212`). |
| `p = 3.2e-5 (in vivo, n = 6)` | *P* = 3.2 × 10<sup>−5</sup> (*in vivo*, *n* = 6) | Venue-matched italic statistical symbols (*P*, *n*, *r*, *t*, *F*, $\chi^2$) and Latinisms (*in vivo*, *in vitro*, *ex vivo*, *de novo*, *et al.*). |
| `-10, -5, 0, 5` (axis ticks) | `−10, −5, 0, 5` | Replaces ASCII hyphen-minus `U+002D` (`-`, too narrow and vertically low) on negative numbers with true typographic minus `U+2212` (`−`) matching `+` width and crossbar height. |

#### B. Optical Weight-Compensated Sub/Superscripts
- In `typeset.rs:23` and `render.rs:429`, sub/superscripts currently scale `font-size` by `0.70` and shift `dy` by `+0.20 em` / `-0.35 em`. Scaling a `7 pt` font down to `4.9 pt` thins its stroke stems by 30%, making $\text{IC}_{50}$ or $\text{CD8}^+$ look spindly and detached in print.
- **Upgrade:**
  1. In `figsmith-wasm/src/shaping.rs` and `figsmith-cli/src/fonts.rs` (`harfrust`), probe OpenType `subs` / `sups` / `numr` / `dnom` tables first when available (STIX Two Math carries native optically thickened sub/superscript glyphs).
  2. When synthesizing on Arimo, adjust `size_factor` from `0.70` to **`0.74`**, tighten shifts to **`+0.18 em` (sub) / `-0.31 em` (super)**, add **`+0.015 em` letter-spacing**, and apply a subtle **`0.022 em` same-ink stroke dilation** (`paint-order="stroke fill"`) when base type is $\le 7\text{ pt}$ so stem weight optically matches the parent capitals!

#### C. Optical Glyph-Ink Alignment (Sidebearing & Overhang Compensation)
- In `render.rs:1168`, panel badges `<text x="frame.x + offset_mm[0]" ...>` align the font's advance box origin `x = 0`. Because `A`, `C`, `G`, `J`, `O`, `T`, and `a`, `c`, `d`, `e`, `g`, `o` have very different left sidebearings in Arimo, a column of panel badges **a**, **d**, **h** or **A**, **B**, **C** looks crooked by `0.15–0.28 mm` under magnification.
- **Upgrade (`ShapedMetrics::optical_ink_bounds`):**
  - Extract exact glyph outline `x_min` and cap-height/x-height `y_max` from `harfrust` / `ttf-parser` in `figsmith-export`.
  - Align vertical-stem badges (`B, D, E, F, H, I, K, L, M, N, P, R, b, f, h, i, k, l, m, n, p, r`) strictly to their **leftmost stem ink edge** (`x_ink = 0`).
  - Give curved/pointed-apex glyphs (`C, G, O, Q, S, A, J, T, V, W, c, e, o, s, a, v, w`) a classic typographer's **`-0.035 em` optical overshoot** past the left guide rail so the column reads razor-straight to the human visual cortex.

#### D. Automatic Multi-Panel Baseline Grids
- Add `Artboard::baseline_grid_pt: Option<f64>` (default `1.0 pt = 0.3528 mm` snap quantum when active) and a **Cross-Panel Baseline Solver**:
  - Within each horizontal panel row (clustered by `auditor::PANEL_ROW_TOLERANCE_MM`), automatically snap:
    1. All panel badges (`a, b, c`) to an exact shared cap-top / baseline $Y_{\text{badge}}$;
    2. All panel header titles to $Y_{\text{title}}$;
    3. All plot x-axis spine lines to $Y_{\text{xaxis}}$;
    4. All x-axis tick baselines to $Y_{\text{ticks}}$ and x-axis titles to $Y_{\text{xlabel}}$.

---

## 2. Reviewer #2 2.0: Scientific, Bio-Plausibility & Statistical Rigor Engine

Reviewer #2 v1 (`crates/figsmith-core/src/auditor.rs`, `FIG-001`..`FIG-015`) established an uncompromising gold standard: **deterministic, zero-network, zero-LLM, explicit `Incomplete` reasons whenever an engine/source is absent, and zero pixel tampering**.

**Reviewer #2 2.0** preserves `FIG-001`..`FIG-015` untouched for V1 backward compatibility and adds **three deterministic scientific & statistical rule namespaces** (`BIO-001`..`BIO-006`, `CAP-001`..`CAP-004`, `STAT-001`..`STAT-006`) plus **7 venue pre-flight bundle validators** (`PKG-*`), exposed in `Report.domain_checks` (and opt-in `--profile reviewer2-v2`).

### 2.1 Bio-Plausibility Engine (`BIO-001`..`BIO-006`)

Every biological primitive in `figsmith-bio` and catalog asset in `catalog.json` / `ontology_synonyms.py` already carries exact mathematical geometry and ontology tags (`CL:*`, `GO:*`, `PR:*`, `CHEBI:*`, anchor ports). Reviewer #2 2.0 turns those semantics into mechanical bio-plausibility proofs:

| Rule ID | Check Title | Deterministic Geometric / Ontological Proof | Severity & Auto-Fix |
| :--- | :--- | :--- | :--- |
| **`BIO-001`** | **Membrane Topology, Sidedness & Compartment Localization** | 1. From `figsmith-bio::membrane::Bilayer`, compute the signed normal field $\vec{N}(s)$ and closed-loop `interior: Option<Leaflet>` (lumen/cytoplasm vs exterior).<br>2. For each `Dock` (`icon_id`, `t`, `side`), inspect the icon's `extracellular` and `intracellular` anchor ports (`SVG_STYLE_CONTRACT.md` §5): if the extracellular ligand-binding port projects onto the `interior`/cytoplasmic leaflet (e.g., an antibody receptor or GPCR docked upside-down!), emit `INVERTED_TRANSMEMBRANE_TOPOLOGY`.<br>3. Cross-check compartment polygons (labeled `Nucleus`, `Mitochondria`, `Extracellular`, `Cytosol`) against icon GO cellular-component tags (`GO:0005634` nuclear TF placed outside the cell without transport path).<br>4. Verify `ConnectorKind::Transport` paths crossing a `ParametricMembraneNode` spine (`connectors::membrane_crossings`) have odd crossing parity when moving between compartments (`EVEN_CROSSING_NO_TRANSLOCATION`). | `Error` (upside-down dock $\rightarrow$ `FixAction::FlipMembraneDock`); `Warning` (atypical compartment localization, dismissible with biological note). |
| **`BIO-002`** | **Nucleic Acid `5'→3'` Polarity & Antiparallelism** | 1. On any `ParametricDnaNode`, duplex RNA/DNA track, or CRISPR R-loop (`ed01`, `crispr_prime_base_editing`), locate terminal `TextNode`s matching `/\b[35]\s*[′']/` within `4.0 mm` of strand endpoints.<br>2. Trace strand 1 and strand 2 curves (`nucleic::DnaHelix::segments`): if both paired strands carry `5'` on the same end (`PARALLEL_DUPLEX_POLARITY`) or one strand has `5' ... 5'`, flag immediately.<br>3. If an enzyme icon tagged `polymerase` / `ribosome` / `reverse-transcriptase` has a directional movement `ConnectorNode` along a polarity-labeled template/nascent strand, flag synthesis running `3'→5'` (`REVERSE_POLYMERASE_SYNTHESIS`).<br>4. When explicit nucleotide letters (`A,T,G,C,U`) sit on opposing duplex rungs, verify Watson–Crick pairing (`nucleic::complement`) unless tagged `mismatch` / `base-edit` / `bulge`. | `Error` (`PARALLEL_DUPLEX_POLARITY`, `REVERSE_POLYMERASE_SYNTHESIS` $\rightarrow$ 1-click `SwapPolarityLabels`); `Warning` (unmarked non-WC base pair). |
| **`BIO-003`** | **Right-Handed B-DNA Chirality Guard** | Left-handed B-DNA is the single most mocked mistake on *Nature* and *Science* covers.<br>1. For every `ParametricDnaNode`, check the world affine determinant $\det(M_{\text{world}}) = a d - b c$ (`spatial.rs:88`) combined with `flip_x ^ flip_y` and `phase_deg`. Because an odd reflection flips right-handed strand crossings (`z1 - z2` in `nucleic.rs:14`) into a **left-handed helix**, any reflected `ParametricDnaNode` produces `LEFT_HANDED_BDNA`!<br>2. For catalog `IconNode`s tagged `dna` / `double-helix` (excluding icons explicitly tagged `z-dna`), flag `flip_x ^ flip_y == true` (`MIRRORED_CHIRAL_ICON`—also applies to L-amino-acid $\alpha$-helices and stereochemical structures!).<br>3. Flag symmetric "twisted ladder" groove angle (`|phase_deg - 180°| < 10°` instead of B-DNA's `130°` major/minor groove asymmetry). | `Error` (`LEFT_HANDED_BDNA`, `MIRRORED_CHIRAL_ICON` $\rightarrow$ `FixAction::RestoreChirality` clearing reflection while preserving spine pose); `Warning` (`SYMMETRIC_LADDER_GROOVE`). |
| **`BIO-004`** | **SBGN Arrow & Modulation Semantics** | Audits `ConnectorNode` (`ConnectorKind`) against endpoint ontology classes and mid-shaft badges:<br>1. `Catalysis` (`○` circle tip) must terminate on a process node or enzymatic conversion, never directly from one transcriptional gene locus to another (`SBGN_CATALYSIS_MISUSE`).<br>2. Contradictory sign: `Inhibition` (`⊣` T-bar) paired with activating text/caption label (`"activates"`, `"induces"`, `"+ATP"`), or `Activation` (`→`) paired with `"inhibits"`, `"blocks"`, `"degrades"` (`ARROW_SEMANTIC_CONTRADICTION`).<br>3. `Transport` (dashed shaft in `render.rs:1770`) that neither crosses a membrane/compartment boundary nor changes spatial sub-region (`TRANSPORT_WITHOUT_COMPARTMENT_CROSSING`). | `Warning` (with 1-click `ConnectorKind` swap suggestion, e.g., `Catalysis` $\rightarrow$ `Stimulation` or `Inhibition`). |
| **`BIO-005`** | **Scale-Bar Physical Accuracy & Zoom-Inset Ratio Parity** | Extends `FIG-009` (`auditor.rs:2400`) from presence/bounds to **physical truth**:<br>1. **Zoom-Inset Magnification Parity:** For every `LinkedPanelNode` $B$ with `zoom_source` referencing `rect_norm` $(w_r, h_r)$ on parent panel $A$, compute true geometric magnification $M_{\text{geom}} = \frac{W_B}{w_r W_A} \cdot \frac{s_B}{s_A}$. Verify that if $B$ also carries a `ScaleBarNode` (or `um_per_px`), its effective physical scale $\mu\text{m/mm}$ equals $\mu\text{m/mm}(A) / M_{\text{geom}}$ within $\le 2\%$ (`INSET_SCALE_MISMATCH`—prevents copy-pasting the parent panel's `50 µm` bar onto a `5×` zoomed inset!).<br>2. **Biological Order-of-Magnitude Plausibility:** Compare effective field-of-view width $L_{\text{FOV}} = W_{\text{panel}} \cdot (\mu\text{m/mm})$ against modality & ontology bounds (`Modality::Em` ultrastructure $> 500\,\mu\text{m}$, single mammalian cell labeled `< 0.5 µm` or `> 5 mm`).<br>3. **Clean Human-Readable Bar Quantum:** Warn if `ScaleBarNode.length_um` is an awkward non-1-2-5 multiple (`37.4 µm` instead of `25 µm` or `50 µm`). | `Error` (`INSET_SCALE_MISMATCH` $\rightarrow$ `FixAction::RecalibrateInsetBar`); `Warning` (`IMPLAUSIBLE_BIO_SCALE`, `NON_STANDARD_BAR_QUANTUM`). |
| **`BIO-006`** | **Chemical Valence & CPK Integrity** | On icons/panels from `chem_kit.py` or `App::Bondsmith`: verifies zero 5-bond carbons, zero stripped stereocenters, and verifies CPK heteroatom colors (`N` blue/sage, `O` red/terracotta, `S`/`P` ochre) were not accidentally overwritten by uniform single-slot recoloring. | `Error` (`PENTAVALENT_CARBON`); `Warning` (`CPK_HETEROATOM_OVERWRITTEN`). |

---

### 2.2 Figure-vs-Caption Bijective Consistency Engine (`CAP-001`..`CAP-004`)

Today `FigSmithDocV1` only has `caption_panel_refs: Option<Vec<String>>` (`schema.rs:902`), requiring an external caller to pre-extract panel letters.

**Schema Addition (Backward-Compatible Optional Field on `FigSmithDocV1`):**
```rust
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ManuscriptCaption {
    /// Full figure title + legend prose as pasted from the manuscript (.docx / .tex / .md).
    pub text: String,
    /// Optional structured overrides for declared n, error-bar type, and test per panel letter.
    #[serde(default, skip_serializing_if = "BTreeMap::is_empty")]
    pub panel_clauses: BTreeMap<String, String>,
}
```

A pure-Rust deterministic **Scientific Caption Parser** (`crates/figsmith-core/src/caption.rs`—regex/PEG grammar, zero LLM) parses `ManuscriptCaption.text` into panel clauses (`a, ...`, **(A–C)**, `Panel d:`) and executes four bijective proofs:

1. **`CAP-001` · Bijective Panel Letter, Case & Reading-Order Parity:**
   - Expands range citations (`"a–d"` $\rightarrow$ `["a","b","c","d"]`, `"(B, C)"` $\rightarrow$ `["B","C"]`).
   - Checks exact bijection with visible `GroupNode.panel.letter`s, **case parity** (flags `"(A)"` in caption when `journal_preset = nature-2col` renders lowercase bold **`a`**), and **narrative monotonicity** (warns if caption prose jumps `a` $\rightarrow$ `d` $\rightarrow$ `b`, prompting either panel swap or caption reorder).
2. **`CAP-002` · Bidirectional Abbreviation & Gene/Protein Dictionary Check:**
   - Collects all uppercase/mixed-case domain tokens (`len >= 2`, excluding SI units, Roman numerals, and common English words) rendered across all visible `TextNode`s and `LinkedArt` SVG text.
   - Extracts caption definitions (`"lipid nanoparticle (LNP)"` or `"LNP, lipid nanoparticle"`).
   - Emits `UNDEFINED_FIGURE_ABBREVIATION` (token appears in figure artwork, undefined in caption) and `ORPHAN_CAPTION_ABBREVIATION` (caption defines `"TME"`, which was deleted from the figure three drafts ago!), plus a **1-click "Generate Abbreviations Footer"** copyable straight into the manuscript legend!
3. **`CAP-003` · Visual Encoding vs. Prose TruthCheck (Color, Shape, Dash & Channel):**
   - Matches caption color/style bindings (e.g., `"magenta, KO; gray, WT"`, `"red arrowheads"`, `"dashed line indicates IC50"`, `"green, GFP; blue, DAPI"`) against the actual OKLab hue angle, lightness, `StrokeDash`, and `StrokeMarker` present inside the referenced panel!
   - Eliminates the classic revision disaster where a figure's palette was switched to `okabe-ito` or `editorial`, leaving `"red bars"` in the text when the bars are now `#D55E00` vermilion/orange or `#5B84B1` slate blue.
4. **`CAP-004` · Scale-Bar Value & Modality Disclosure:**
   - Verifies that every `ScaleBarNode` in panel $p$ has a matching numeric disclosure in panel $p$'s caption clause (`"Scale bar, 50 µm"` or `"Scale bars, 20 µm (b, c) and 5 µm (d)"`), flags discrepancy (`50 µm` drawn on canvas vs `100 µm` typed in caption!), and flags forbidden nominal optical magnification claims (`"original magnification, ×400"`) without a physical length unit.

---

### 2.3 Statistical & Perceptual Integrity Engine (`STAT-001`..`STAT-006`)

Built to inspect both BioSuite `Evidence` (`SigCurve`, `FlowCyto`, `CytoCount`), native tabular plots (`universalImport.ts`), and reconstructed plot ASTs from imported R/Python PDFs (`pdfVectorImport.ts`):

1. **`STAT-001` · Sample Size ($n$) & Biological Replication Unit Check:**
   - Every quantitative panel (`Modality::Plot`, `Microplate` assay summary, survival/forest/box/bar plot) must state $n$ either directly on-canvas (`n = 8 mice/group`) or in its matched `CAP-001` panel clause.
   - **Pseudoreplication Scanner:** Flags caption/label clauses pairing single-cell / sub-cellular counts (`"n = 18,420 cells"`, `"n = 300 puncta"`, `"technical triplicates"`) with parametric/donor-level significance stars without stating independent biological replicates (`donors`, `mice`, `litters`, `independent experiments`).
2. **`STAT-002` · Error-Bar & Band Definition Audit:**
   - Detects vertical/horizontal error whiskers (`T`-caps or centered vertical segments bisecting bar tops/points) or confidence ribbons (translucent closed `VectorPathNode` flanking a curve).
   - Raises `UNDEFINED_ERROR_BAR` (`Severity::Error` on Nature/Cell/NEJM/Lancet presets) unless the panel or caption explicitly names the summary & spread (`mean ± s.d.`, `mean ± s.e.m.`, `median ± IQR`, `95% CI`). Warns on `s.e.m.` used purely to shrink descriptive variability across small $n \le 5$.
3. **`STAT-003` · Truncated Y-Axis & "Dynamite Plot" Guard:**
   - **Truncated Bar Baseline (`TRUNCATED_BAR_AXIS`, `Severity::Error`):** Reconstructs filled bar rectangles resting on a common baseline $y_0$ and reads parsed y-axis tick numbers (`pdfVectorImport.ts`). If the plot uses filled area/length bars on a linear scale and $y_{\min} > 0$ (e.g., bars starting at `75%` to exaggerate a `78% vs 84%` difference!), blocks publication and offers a 1-click conversion to a **dot-and-CI / Cleveland dot plot** (where non-zero baselines are statistically valid) or zero-anchored axis!
   - **Dynamite Plot Detector (`DYNAMITE_PLOT_NO_POINTS`, `Severity::Warning` / `Error` for Nature & PLOS):** Flags mean-bar + whisker plots lacking overlaid individual sample points (`< 2` point primitives per bar column), recommending jittered dot + median/box/raincloud overlay (`FIGURE_GUIDELINES.md`).
4. **`STAT-004` · Significance Brackets, Exact *P*-Values & Control-Gray Invariant:**
   - Detects `ShapeKind::Bracket` or horizontal comparison lines topped with `*`, `**`, `***`, `ns`, or `p = ...`:
     - Flags `p = 0.000` / `P = 0` (`ZERO_P_VALUE` $\rightarrow$ suggest `P < 0.0001` or exact scientific exponent).
     - Flags star-only comparisons when target venue requires exact *P*-values (*Nature*, *NEJM*, *Lancet*) or when multiple pairwise brackets (`>= 3` in one panel) lack a named multiple-testing correction (`BH-FDR`, `Tukey`, `Dunnett`, `Bonferroni`, `Šidák`) in the caption.
   - **Control-Group Neutrality Check:** When legend/tick labels match `/^(WT|Wild[- ]?type|Vehicle|DMSO|Control|Mock|Sham|Untreated|Healthy)$/i`, warns if that series is painted in a high-chroma focal color ($C_{\text{OKLab}} > 0.09$) while experimental/disease arms are dimmer—offering 1-click assignment of control to invariant `#9E9E9E` (`FIGURE_GUIDELINES.md`).
5. **`STAT-005` · Universal 4-Mode CVD + Grayscale Print + Coated CMYK + Rainbow-LUT Audit:**
   - Upgrades `FIG-004` (`auditor.rs:1357` & `reviewer.ts:91`) in four concrete ways:
     1. **Activate Brettel Tritanopia & Universal Grayscale:** `crates/figsmith-core/src/color.rs` *already implements* `CvdMode::Tritanopia` (lines 28–36) and `CvdMode::Grayscale` (lines 79–82), yet `fig004` only checks Protanopia + Deuteranopia (and Grayscale solely on `nih-r01`). Enable **all three dichromacies** (`Protanopia`, `Deuteranopia`, `Tritanopia` $\Delta E_{2000} \ge 11.0$) on every preset, and check **Grayscale luminance separation** ($\Delta E_{2000}^{\text{gray}} \ge 7.0$) *unless* the two series carry a **redundant non-color encoding** (distinct `StrokeDash`, `FillPattern`, `StrokeMarker`, or direct text attachment)!
     2. **Coated-Press CMYK Gamut Check (`FIG-004` / `STAT-005`):** Port `apps/web/src/color/cmyk.ts`'s `simulateCmykSoftProof` convex Oklab coated-gamut hull into `crates/figsmith-core/src/color.rs` (`OUT_OF_GAMUT_OKLAB_DE > 0.045`), warning when neon RGB greens/cyans/blues will visibly dull in offset print, with 1-click constant-hue gamut projection.
     3. **Rainbow / Jet Colormap & Dual-Channel Merge Scanner:** Inspects pixel histograms of linked PNG/SVG heatmaps and microscopy panels (`LinkedArtInspector`): flags non-monotonic luminance rainbow/jet LUTs (`RAINBOW_LUT_DETECTED`) and red+green merged fluorescence panels lacking adjacent single-channel grayscale/magenta-green split insets (`MERGED_FLUORESCENCE_NO_SPLIT`).
6. **`STAT-006` · Dual Y-Axis & Log-Scale Tick Audit:**
   - Flags plots with both left and right numeric y-axes of different units (`DECEPTIVE_DUAL_Y_AXIS`, recommending two stacked x-aligned panels), and verifies log-axis tick intervals (`10⁰, 10¹, 10²` vs mislabeled linear steps or zero-crossing log bars).

---

### 2.4 Journal Pre-Flight Submission Packages (`crates/figsmith-export/src/journals.rs`)

Expand `Preset` (`schema.rs:212`) and `journals.rs` to cover **all 7 flagship biomedical venues & grant mechanisms**, encoding not only page dimensions and DPI, but **editorial house aesthetics, statistical disclosure rules, and multi-file submission bundle manifests**:

| Venue Family | Column Widths (mm) & Max Height | Typography & Panel Badge House Style | Venue-Specific Statistical & Aesthetic Rules Enforced | Submission Package (`figsmith bundle`) |
| :--- | :--- | :--- | :--- | :--- |
| **Nature Portfolio**<br>(`nature-1col`, `nature-1.5col`, `nature-2col`) | `89` / `120–136` / `183 mm`<br>Max `247 mm` (`safe: 170 mm`) | `5–7 pt` Arimo/Helvetica; **8 pt bold lowercase** `a, b, c`; upright units, italic genes. | Editable vector text mandatory; exact *P*-values required; zero bar-only dynamite plots for $n < 10$; mandatory **Source Data** `.xlsx` per figure; strict CVD check (`Error`). | `Fig1.pdf` (PDF 1.7 live text) + `Fig1_SourceData.xlsx` + `Fig1_CVD_CMYK_Proof.pdf` + `Attribution.md` + `Cert.json` |
| **Science / AAAS**<br>(`science-1col`, `science-2col`, `science-3col`) | `57` (`55` compact) / `121` / `184 mm`<br>Max `225 mm` | `6–8 pt` Helvetica; **9 pt bold UPPERCASE** `A, B, C`; min stroke **`0.5 pt`** (`Error`). | Ultra-compact `57 mm` 1-col overflow guard; open L-axes (`0.5 pt`), zero background gridlines; scale bars unlabeled on-image or `6 pt` crisp label + caption match. | `Fig1.pdf` + `Fig1.eps` (RGB/CMYK) + `Fig1_600dpi.tif` + `Cert.json` |
| **Cell Press**<br>(`cell-1col`, `cell-1.5col`, `cell-2col`, `cell-ga`) | `85` / `114` / `174 mm` (GA `1200×1200 px` @ 300 DPI)<br>Max `234 mm` | `6–8 pt` Helvetica/Arial; **12 pt bold UPPERCASE** `A, B, C`; editable vector text mandatory. | Strict Pixelogy `FIG-013` seam/splice & blot crop margin check (western blots require visible molecular-weight markers in kDa!); strict CVD (`Error`). | `Fig1.pdf` + `Fig1_600dpi_LZW.tif` + `Fig1_UncroppedBlots_Manifest.pdf` + `Cert.json` |
| **NEJM** *(New)*<br>(`nejm-1col`, `nejm-1.5col`, `nejm-2col`) | `86` / `131` / `178 mm`<br>Max `228 mm` | `6.5–8 pt` clean humanist/grotesque sans; **8.5 pt bold UPPERCASE** `A, B, C` in header band; outward `0.5 pt` ticks. | **NEJM Editorial House Theme** (`PaletteId::NejmClinical`): warm ivory plot canvas `#F7F4EC`, slate/burgundy/navy clinical palette (`#BC3C29`, `#0072B5`, `#E18727`, `#20854E`, `#7876B1`), mandatory 95% CIs (forbids orphaned *P*-values on secondary endpoints!), Kaplan–Meier **No. at Risk** aligned table check. | `Fig1.pdf` + `Fig1_CMYK.eps` + `Fig1_Clinical_CI_Audit.md` + `Cert.json` |
| **The Lancet** *(New)*<br>(`lancet-1col`, `lancet-2col`) | `75` / `154 mm` (full `178 mm`)<br>Max `220 mm` | `6–7.5 pt` sans/serif hybrid support; **8 pt bold UPPERCASE** `A, B`; horizontal y-grid rules allowed in `0.3 pt #D1D5DB`. | **Lancet House Theme** (`PaletteId::LancetEditorial`): signature Lancet navy `#00468B`, crimson `#ED0000`, teal `#42B540` (CVD-adjusted `#0099B4`), forest-plot vertical null-effect line + diamond summary CI check, exact numerator/denominator (`n/N (%)`) check. | `Fig1.pdf` + `Fig1.eps` + `Fig1_300dpi.tif` + `Cert.json` |
| **PNAS**<br>(`pnas-1col`, `pnas-1.5col`, `pnas-2col`) | `87` / `114` / `178 mm`<br>Max `225 mm` | `6–9 pt` sans; **10 pt bold UPPERCASE** `A, B, C`. | Strict caption-height budget (`safe_height_mm` dynamically computed from `ManuscriptCaption.text` line count at PNAS 2-column 8 pt leading!). | `Fig1.pdf` + `Fig1_600dpi.tif` + `Cert.json` |
| **NIH R01 / SF424**<br>(`nih-r01-half`, `nih-r01-full`) | `89` / `190.5 mm` (`7.5 in`, honoring `0.5 in` page margins)<br>Max `254 mm` | **`>= 7.0 pt` hard floor** (`8–9 pt` body, Arial/Helvetica/Palatino/Georgia per NOT-OD-17-035); **10 pt bold** `A, B`. | **Grayscale Laser-Printer Survival (`Error`):** $\Delta E_{2000}^{\text{gray}} \ge 8.0$ on all series + compact caption footprint (`<= 35%` of page budget check for 12-page Research Strategy density). | `Fig1_Embedded_300dpi.pdf` (fast Word/LaTeX placement without 40 MB lag) + `Fig1_GrayscaleProof.png` + `Cert.json` |

---

## 3. One-Click "Upgrade My Draft" Polish Pipeline

Scientists rarely start inside a blank vector canvas. They arrive with either:
- **Case A (Computational Draft):** A messy stitched R (`ggplot2` / `patchwork` / `Seurat`) or Python (`matplotlib` / `scanpy`) PDF with collided `4.2 pt` and `11 pt` labels, gray `#EBEBEB` backgrounds, heavy boxes, rainbow colors, misaligned plot spines, and 80,000 raw scatter vector circles choking Adobe Reader; or
- **Case B (Bench Draft / Sketch):** PowerPoint / BioRender-style rough boxes + arrows (or a whiteboard sketch + raw PNG microscopy/blots + Prism/CSV curves).

FigSmith already has `apps/web/src/interop/pdfVectorImport.ts` (2,356 lines of pure-TS PDF stream, font CMap, and cubic path recovery!) and `universalImport.ts`. We turn this into a deterministic **6-Stage Auto-Layout Reflow & Editorial Polish Pipeline** (`figsmith polish input.pdf --preset nature-2col` / Studio **"✨ Upgrade My Draft"** button):

```
Raw R/Python PDF or Multi-File Drop
  │
  ▼  [Stage 1] Semantic Plot & Panel Deconstruction (pdfVectorImport + RTree Motif Grammar)
  │    ├── Decompose XY whitespace cuts into logical Panels P_1..P_k
  │    ├── Recover AxisFrames, Tick ladders, Data Layers, Error Whiskers, Legends & Brackets
  │    └── Snapshot SHA-256 DataCoordinateLock on normalized (x_i, y_i) data geometry
  ▼  [Stage 2] Chart-Junk Purification & Hybrid High-Density Point Rasterization
  │    ├── Strip #EBEBEB fills, minor/major gridlines, top/right box spines, legend boxes
  │    └── Convert >10,000-point UMAP/volcano clouds into 600-DPI lossless PNG sub-layer + live vector axes
  ▼  [Stage 3] Inner-Spine Guillotine Plate Reflow Solver (Nature 2-Col 183 mm)
  │    ├── Solve optimal slicing-tree grid for P_1..P_k aspect ratios & narrative reading order
  │    └── Align INNER AXIS SPINES (not outer text bboxes!) onto shared horizontal/vertical rails
  ▼  [Stage 4] OKLab Editorial Palette & Stroke Weight Normalization
  │    ├── Pin "Control / WT / Vehicle / NS" -> #9E9E9E; map data arms -> Editorial / Okabe-Ito
  │    └── Normalize axes/ticks -> 0.5 pt, curves -> 1.1 pt, preserve protected microscopy/CPK LUTs
  ▼  [Stage 5] Micro-Typography, BioTypesetLexer & Simulated-Annealing Label De-Collision
  │    ├── Uniform 6.5–7 pt Arimo, 8 pt bold ink-aligned 'a, b, c' badges on 1 pt baseline grid
  │    ├── Auto-format *TP53*, IC₅₀, −10 minus signs, 50 µm thin spaces, direct line labels
  │    └── Resolve all FIG-005 overlaps with 0.5 pt crisp leader lines
  ▼  [Stage 6] Cryptographic Data-Lock Verification & Split-Screen Before/After Proposal
       └── Verify max |(x', y')_norm - (x, y)_norm| <= 1e-6  ──►  Reviewer #2 Score: 100 (0E · 0W)
```

### Deep-Dive Engineering of Each Stage

#### Stage 1: Semantic Plot & Schematic Deconstruction (`PlotMotifParser`)
Operating directly on the `[VectorPathNode | ShapeNode | TextNode]` array emitted by `pdfVectorImport.ts` (and mirrored in `crates/figsmith-pdf`):
1. **Panel Island Segmentation:** Build an XY-cut / connected-component spatial clusterer over `rstar::RTree` (merging labels within `4.5 mm` of an axis or image). Strips legacy panel letters (`A`, `B`, `(a)`) at top-left corners so FigSmith can promote each island into a first-class `GroupNode { panel: Some(Panel { ... }) }`.
2. **Axis & Coordinate Frame Recovery:** Detect orthogonal line pairs (or 4-sided plot frames) accompanied by $\ge 2$ collinear tick marks (`0.4–2.5 mm` perpendicular segments) and monotonic numeric `TextNode` labels. Fit the exact affine mapping $T_{\text{data}\to\text{mm}}$ (or log10 mapping when tick labels follow $10^k$ / $1, 10, 100$).
3. **`DataCoordinateLock` Checksum:** Every primitive inside the plot's clip box that encodes data (scatter glyph centroids, polyline vertices, bar top coordinates, whisker endpoints, survival steps) has its normalized data-space coordinates $(\hat{x}_i, \hat{y}_i) = T_{\text{data}\to\text{mm}}^{-1}(p_i)$ hashed with SHA-256. **Invariant:** Stages 2–5 may scale and translate the panel's affine frame $(T_{\text{new}})$, restyle strokes/fills, and move *annotations*, but **may never alter $(\hat{x}_i, \hat{y}_i)$ beyond $10^{-6}$**.
4. **Rough Sketch / PowerPoint Schematic Upgrade Mode:** When an island contains hand-drawn/rough boxes + arrows + text labels (`!is_quantitative_plot`), match box/label nouns (`"LNP"`, `"hepatocyte"`, `"endosome"`, `"Cas9"`, `"T cell"`, `"96-well"`) against `ontology_synonyms.py` and the 50,000-icon `fs_ed_*` CC0 catalog, proposing a crisp `compose_pathway_scaffold` / `compose_workflow_timeline` upgrade (`AI_FIGURE_HARNESS.md` §1B–C) with curvature-accurate `ParametricMembraneNode`s and SBGN `ConnectorNode`s!

#### Stage 2: Chart-Junk Stripping & Smart `ggrastr`-Style Hybridization
- **Surgical Removal:** Drop `ggplot2` default gray panel rectangles (`#EBEBEB` / `#E5E5E5` + white gridlines), `matplotlib` top and right bounding spines (converting 4-wall boxes into classic *Nature* open L-axes unless the plot is a heatmap, UMAP with border convention, or microscopy image), redundant legend border rectangles, and `useDingbats` PUA character artifacts (remapping ZapfDingbats `q` / `\uF06C` circles to true `ShapeKind::Ellipse` vector markers!).
- **High-Density Scatter Optimization:** If a single UMAP/t-SNE/volcano panel contains `> 8,000` vector point paths, offer automatic **Hybrid Vector-Raster Layering** (`osi.panel.svg-raster/1`, already supported by `auditor.rs:201` `EmbeddedRasterBox`!): rasterize *only* the point cloud at **600 DPI lossless PNG** via `resvg`, while keeping axes, ticks, threshold lines, contours, and gene callout labels as **100% live editable vectors**—shrinking a 38 MB sluggish PDF down to 1.1 MB with zero `FIG-003` warnings!

#### Stage 3: Inner-Spine Guillotine Plate Reflow Solver (`PlateReflowSolver`)
- `plateGenerator.ts` currently offers 8 fixed templates (`grid-2x2`, `hero-left-2`, etc.). `PlateReflowSolver` generalizes this to arbitrary $k \in [1, 16]$ panels on a target `Preset` (default `nature-2col`, `W = 183.0 mm`, `H <= 170.0 mm`):
  1. Enumerate candidate row-partition topologies (e.g., for $k=5$: `[2, 3]`, `[3, 2]`, `[1_hero, 4]`, `[hero_left | 2x2_right]`) preserving the author's reading sequence $P_1 \dots P_k$.
  2. For each candidate topology, solve panel widths $w_i$ and row heights $h_r$ by minimizing aspect-distortion + whitespace variance **subject to**:
     - Intrinsic aspect preservation (`1.000×` locked for microscopy, blots, UMAPs, and anatomical schematics; `[0.75×, 1.35×]` flexible data-frame aspect for standard XY plots, re-projecting point markers isotropically in world space so circles never become ovals!).
     - **Inner-Spine Collinearity Constraint:** Let $[l_i, t_i, r_i, b_i]$ be the margins of panel $P_i$'s y-axis labels, title, right legend, and x-axis labels around its inner plot spine box. Rather than aligning outer bounding boxes, the solver aligns **inner axis top and bottom rails** ($Y_{\text{spine,top}}, Y_{\text{spine,bot}}$) across every plot in row $r$, and **inner left y-axis spines** ($X_{\text{spine,left}}$) down columns whenever panels share stacked x-axes!

#### Stage 4 & 5: Palette Harmonization, Micro-Typography & Label De-Collision
- **Semantic Color Upgrade:** Maps detected control series to `#9E9E9E`, non-significant volcano points to `#CBD5E1` (`opacity: 0.65`), and active experimental series to `PaletteId::Editorial` or `OkabeIto` (passing `FIG-004` and `STAT-005` across Protan/Deutan/Tritan/Grayscale/CMYK).
- **Typography & Direct Labeling:** Scales all panel titles, axis titles, tick numerals, and annotations to exact *Nature* hierarchy (`8 pt bold` lowercase `a, b, c` badge; `7 pt` axis titles; `6 pt` tick labels; zero bold/italic emphasis outside `BioTypesetLexer` gene/math rules).
- **Force-Directed / Grid-Annealed Volcano & Scatter Callout Solver:** Replaces overlapping `geom_text` / `plt.annotate` gene labels (`FIG-005 OVERLAP` / `CLIP`) using a deterministic 2D obstacle-avoiding label placer (candidate anchors on 8 compass rays $\times$ 4 radii, penalized by point-cloud density $\rho(x,y)$, spine crossings, and neighbor IoU), attaching crisp `0.45 pt #64748B` 2-segment leader lines with `0.8 mm` standoff whenever a label moves $> 1.6\text{ mm}$ from its data point.

#### Stage 6: Split-Screen Verification & One-Transaction Commit
- Stages the upgraded `FigSmithDocV1` on a private proposal branch (`AI_FIGURE_HARNESS.md` §4):
  - Shows a live **Before / After Draggable Curtain** in Web Studio;
  - Displays the **`DataCoordinateLock: VERIFIED (0.000000 mm max data drift)`** cryptographic badge so skeptical PIs immediately trust that no data points were distorted;
  - Commits as a single atomic `Session` edit (`Ctrl+Z` reverts cleanly).

---

## 4. Top 5 Highest-Leverage Craft Upgrades (Ranked by Manuscript Visual Impact)

Ranked by **$\text{Leverage} = \frac{\text{Visual Acceptance Lift} \times \text{Manuscript Frequency}}{\text{Engineering Surface}}$**, grounded directly in FigSmith's existing crates and TypeScript modules:

| Rank | Upgrade | Primary Codebase Touchpoints | Visual & Scientific Impact on Real Manuscripts | Effort |
| :---: | :--- | :--- | :--- | :---: |
| **#1** | **"Upgrade My Draft" PDF Deconstructor & Inner-Spine Multi-Panel Reflow Engine** (with `DataCoordinateLock`) | `apps/web/src/interop/pdfVectorImport.ts`, `crates/figsmith-pdf/src/lib.rs`, `crates/figsmith-core/src/spatial.rs`, `apps/web/src/templates/plateGenerator.ts` | **10/10 Impact.** Meets 95% of computational & bench biologists where they actually live (messy R/Python/Prism PDFs). Eliminates mismatched `ggsave` font sizes, ggplot gray boxes, 40 MB scatter bloat, and ragged misaligned axis spines in **one click**, turning a 2-hour Illustrator slog into a 2-second deterministic reflow with mathematically verified zero data drift. | Medium-High (3–4 wks) |
| **#2** | **80/20 Focal-Salience Engine & 3-Plane Atmospheric Scale Zooms** (Vector Frustum Loupes) | `crates/figsmith-core/src/appearance.rs` (`zoom_marks`), `crates/figsmith-cli/src/render.rs` (`Overlay`), `apps/web/src/color/recolor.ts`, `crates/figsmith-core/src/schema.rs` | **9.7/10 Impact.** Directly solves the "clip-art collage" look of BioRender-style diagrams. Quiets 80% of tissue/cellular background into warm OKLab editorial stone (`#EFE8DF` / `#E2E8F0`), spotlights the 5% causal mechanism, and connects Organ $\rightarrow$ Cell $\rightarrow$ Molecule via shaded tangent-matched vector callout cones with automatic knockout halos. | Medium (2 wks) |
| **#3** | **Scientific Nomenclature Auto-Typesetter (`BioTypesetLexer`) + HarfRust Optical Ink-Box & Baseline Grid** | `crates/figsmith-core/src/typeset.rs`, `crates/figsmith-wasm/src/shaping.rs`, `crates/figsmith-cli/src/{fonts.rs, render.rs}` | **9.4/10 Impact.** Instant copy-editor perfection: auto-italicizes human (*TP53*) vs mouse (*Trp53*) genes while keeping proteins (TP53) upright, formats $\text{Ca}^{2+}$, $\text{IC}_{50}$, $K_\text{d}$, true minus signs (`−10`), thin-spaced units (`50 µm`), weight-compensated sub/superscripts, optical overhang on panel letters (`a, b, c`), and row-locked `1 pt` multi-panel baselines. | Low-Medium (1.5–2 wks) |
| **#4** | **Reviewer #2 2.0: Bio-Plausibility (`BIO-*`), Caption Bijectivity (`CAP-*`) & Statistical Integrity (`STAT-*`)** | `crates/figsmith-core/src/{auditor.rs, color.rs}`, `apps/web/src/audit/{reviewer.ts, fixes.ts, presentation.ts}` | **9.2/10 Impact.** Elevates Reviewer #2 from "print preflight" to an **automated senior referee**: blocks left-handed reflected B-DNA, upside-down transmembrane docks, `5'→3'` polarity inversions, zoom-inset scale-bar mismatches, truncated bar-chart y-axes, dynamite plots, rainbow LUTs, Tritanopia/CMYK collapse, and caption-vs-figure abbreviation/color drift. | Medium-High (3 wks) |
| **#5** | **Pure-Vector Medical-Illustrator Appearance Shaders** (Rim-Bevel, 3-Step Contact Occlusion, Cutaway Rinds & Blue-Noise Stippling) + **7-Venue Submission Bundles** (incl. NEJM & Lancet) | `crates/figsmith-core/src/appearance.rs`, `crates/figsmith-bio/src/{membrane.rs, nucleic.rs}`, `scripts/editorial_generators/svg_kit.py`, `crates/figsmith-export/src/journals.rs` | **9.0/10 Impact.** Activates `schema.rs`'s dormant `shadow: bool` and enriches `fs_ed_*` / bio-primitives with tactile gouache/pen-and-ink volume using **100% crisp, filter-free vector paths**, then packages ready-to-upload *Nature*, *Science*, *Cell*, *NEJM*, *Lancet*, *PNAS*, and *NIH R01* `.zip` submission archives complete with Source Data `.xlsx` and 6-panel CVD/Grayscale/CMYK proof sheets. | Medium (2.5 wks) |

---

## Appendix: Zero-Regression Architectural Guardrails for v4 Implementation

1. **Wire Compatibility (`SCENE_SCHEMA_V1.md` §1):** All new AST fields (`visual_role`, `depth_plane`, `editorial_shader`, `caption: Option<ManuscriptCaption>`, `baseline_grid_pt`, `GroupNode.zoom_source`) MUST use `#[serde(default, skip_serializing_if = "Option::is_none", deserialize_with = "non_null")]` so every existing `.figsmith` corpus template in `corpus/templates/index.json` hashes and round-trips bit-identically.
2. **Filter-Free Vector Guarantee (`SVG_STYLE_CONTRACT.md` & `lint_editorial_svg.py`):** Zero `<filter>`, `<feGaussianBlur>`, `<feDropShadow>`, or `<foreignObject>` elements may ever be emitted by any shader or zoom lens; every appearance effect lowers through `appearance.rs` into deterministic `<path>`, `<clipPath>`, `<pattern>`, and $\le 3$-stop OKLab gradients that pass `usvg 0.51`, Illustrator round-trip (`ai-svg`), and CMYK EPS export.
3. **Immutable Scientific Evidence (`DataCoordinateLock` & `R-18`):** "Upgrade My Draft" and Reviewer #2 auto-fixes (`fixes.ts` / `auditor::apply_fixes`) may never warp raster pixels, upsample low-DPI microscopy, or perturb normalized data coordinates; under `metrics_only_redaction` and `airgapped_local_only`, all `BIO-*`, `CAP-*`, and `STAT-*` audits execute 100% locally in Rust/WASM without external network or model calls.
