# FigSmith v0.4 → v1.0 Architecture & Ideation Dossier: Next-Gen Vector Engine, Mathematical Bio-Primitives & Reactive BioSuite Figures

> **Scope:** Grounded architecture blueprint pushing **FigSmith** (`v0.3.2`) from *Pro Illustrator Parity* to a category-defining **10× leap** over both **BioRender** (static raster/clip-art lock-in) and **Adobe Illustrator** (general-purpose Bezier editor blind to biological geometry, live scientific data, and journal compliance).
> **Authoring Constraints Respected:** Pure-Rust MIT core (zero GPL/LGPL/C-zstd/memmap2, `wasm32-unknown-unknown` compatible), physical millimeter canonical AST (`FigSmithDocV1` / `v1.1` additive evolution, closed `deny_unknown_fields`, 3-dp mm precision), deterministic byte-identical export, and strict Reviewer #2 (`FIG-001`–`FIG-019`) + Privacy Shield (`R-18`) compliance.

---

## 0. Codebase Ground-Truth Audit (`v0.3.2`) & The 4 Structural Glass Ceilings

Before proposing v0.4+ architecture, every gap below is anchored directly to the current repository state:

| Subsystem | What FigSmith `v0.3.2` Already Ships | Verified Codebase Location | Structural Glass Ceiling Blocking a 10× Leap |
| :--- | :--- | :--- | :--- |
| **Parametric Biology** | Arc-length cubic `Spine` (3-pt Gauss-Legendre, 48 knots/seg), curvature-adaptive lipid bilayer + receptor docks, 130° depth-swapped B-DNA, ANSI/SLAS SigCurve microplates, 9 SBGN connectors, single-stem RNA hairpin, linear `GeneTrackSpec`, `TimelineSpec` | [crates/figsmith-bio/src/](../../crates/figsmith-bio/src/), [apps/web/src/bio/primitives.ts](../../apps/web/src/bio/primitives.ts) | **1. Scope & Dual-Engine Drift:** `RnaHairpin` rejects multibranch loops/pseudoknots (`UnsupportedTopology`), and neither `RnaHairpin`, `GeneTrackSpec`, nor `TimelineSpec` is wired into `SceneNode`. Worse, TS `primitives.ts` re-implements Studio 3D shaded bilayers/glossy DNA separately from Rust `figsmith-bio` (called by `figsmith-wasm/src/lower.rs`), creating screen-vs-export visual drift. |
| **Scene AST & Spatial Index** | 12 `SceneNode` variants, `VectorPathNode` (`subpaths ≤ 64`, `anchors ≤ 4096`), `FillGradient` (linear/radial), `FillPattern`, `ExtraStroke`, `BlendMode`, `clipChildId`, live `SymbolDef` + `RepeatSpec` (`MAX_EXPANDED_NODES = 20_000`), `rstar 0.14` R-tree | [crates/figsmith-core/src/schema.rs](../../crates/figsmith-core/src/schema.rs), [spatial.rs](../../crates/figsmith-core/src/spatial.rs), [instances.rs](../../crates/figsmith-core/src/instances.rs) | **2. Destructive Polygonized Ops & Blind Routing:** Pathfinder/Offset/ShapeBuilder ([compoundOps.ts](../../apps/web/src/scene/compoundOps.ts)) destructively flattens cubics to `0.005 mm` polygons (erasing Bezier handles and hitting `MAX_ANCHORS`). Connector routing ([spatial.rs:610](../../crates/figsmith-core/src/spatial.rs#L610)) uses a blind midpoint-X dogleg with zero obstacle avoidance. |
| **Interactive Renderer & Export** | Hybrid Canvas2D (`CanvasRenderer.ts`) + 96/128 MiB `ImageBitmap` `SpriteCache`; pure-Rust `usvg 0.51 → krilla 0.8.2` Type-42 PDF, 72-dpi Illustrator SVG, EPS, PPTX, CMYK JPEG, PLOS TIFF; pure-TS vector PDF import (`MAX_PDF_NODES = 10_000`) | [apps/web/src/render/CanvasRenderer.ts](../../apps/web/src/render/CanvasRenderer.ts), [crates/figsmith-pdf/src/lib.rs](../../crates/figsmith-pdf/src/lib.rs), [crates/figsmith-export/src/](../../crates/figsmith-export/src/) | **3. Main-Thread Canvas2D Throughput Cliff:** `CanvasRenderer.ts` allocates fresh `Path2D` objects per item per frame and full-viewport offscreen canvases per blend group. 50k–1M single-cell UMAP / spatial points collapse Canvas2D to `< 1 FPS`, and `MAX_EXPANDED_NODES = 20_000` blocks native high-density data plots. |
| **BioSuite Interop** | Loopback `:47861` + `osi-handoff-v2` (SHA-256 provenance, `umPerPx`, 3-tier refresh cascade) with `pStash` (`:47821`), `FlowCyto` (`:47831`), `SigCurve` (`:47841`), `Pixelogy` (`:47851`), plus sibling `BondSmith`, `ChromSmith` (`:47871`), `CytoCount`, `Voltomics` | [crates/figsmith-core/src/biosuite.rs](../../crates/figsmith-core/src/biosuite.rs), [docs/BIOSUITE_INTEROP.md](../BIOSUITE_INTEROP.md) | **4. Static Blob Binding Ceiling:** `LinkedPanelNode` embeds pre-baked SVG/PNG blobs. Resizing a panel from `nature-2col` (183 mm) to `science-1col` (57 mm) scales fonts down below the `FIG-001` floor; palette switches cannot recolor continuous/categorical plot data natively without out-of-process regeneration. |

**Architectural Principle for v0.4+:** **Collapse the dual engine immediately.** `crates/figsmith-bio` and `crates/figsmith-core` become the **single source of truth** emitting rich, style-aware (`Studio3D` vs `EditorialFlat`) intermediate primitives into a binary SoA buffer consumed directly by both the interactive WebGPU/Canvas2D renderer and the SVG/PDF/EPS exporters.

---

## 1. Next-Gen Mathematical Bio-Primitives (Rust `crates/figsmith-bio`)

Static clip-art tools (BioRender) cannot adapt topology, sequence, biophysical curvature, or 3D camera angles. Adobe Illustrator cannot enforce biological invariants (groove asymmetry, Murray's law, Watson-Crick pairing, hydraulic resistance, or residue-anchored ports). Below are **10 pure-Rust parametric engines** designed to compile cleanly to native and `wasm32-unknown-unknown` over `kurbo 0.13` with zero C FFI.

> **Schema Evolution Convention:** All 10 primitives extend `SceneNode` additively (`schemaVersion: "figsmith-v1.1.0"` or backward-compatible tagged variants in `crates/figsmith-core/src/schema.rs`), inherit `Base + Pose` (`originMm`, `rotationDeg`, `scale`, `flipX/Y`, `shadow`, `blendMode`), resolve colors exclusively through `Paint` (`slot1..slot6 | stroke | #RRGGBB`), expose semantic `AnchorPort`s for magnetic SBGN connectors, and implement the unified `BioPrimitive::evaluate_rich(&self, theme: &BioTheme, style: RenderStyle) -> BioResult<RichGroup>` trait (upgrading `svg_emit.rs` to carry radial/linear gradients, clipping paths, and `data-bio-token` metadata).

---

### 1.1 3D-to-2D Molecular Ribbon, Surface & Goodsell-Cartoon Vector Projector (`protein.rs`)

**Why BioRender & Illustrator Fail:** Scientists currently screenshot PyMOL/ChimeraX as fuzzy 300-DPI PNGs (non-editable, unscalable, mismatched lighting, orphaned callouts when rotated). BioRender offers generic blob icons that bear no resemblance to the actual protein structure.

**Mathematical Formulation:**
1. **Zero-Copy Structure Parsing & Secondary Structure (DSSP-lite):** Parse PDB (`ATOM`/`HETATM`/`HELIX`/`SHEET`) and mmCIF (`_atom_site`, `_struct_conf`, `_struct_sheet_range`) directly in Rust. Extract AlphaFold per-residue `pLDDT` from the B-factor column. When secondary structure records are absent, infer backbone H-bonds via the exact Kabsch–Sander electrostatic criterion (amide $H$ placed at $1.01\,\text{\AA}$ along the bisector of $\vec{CN}$ and $\vec{C_\alpha N}$):
   $$E_{\text{HB}} = q_1 q_2 \left(\frac{1}{r_{ON}} + \frac{1}{r_{CH}} - \frac{1}{r_{OH}} - \frac{1}{r_{CN}}\right) \cdot 332 = 27.888\left(\frac{1}{r_{ON}} + \frac{1}{r_{CH}} - \frac{1}{r_{OH}} - \frac{1}{r_{CN}}\right) < -0.5\;\text{kcal/mol}$$
   identifying $n \to n+4$ $\alpha$-helices and parallel/antiparallel $\beta$-ladders.
2. **Peptide-Plane-Aligned Bishop Ribbon Frame:** Interpolate $C_\alpha$ coordinates $\mathbf{p}_i \in \mathbb{R}^3$ via centripetal Catmull–Rom spline ($\alpha = 0.5$, zero cusps). Avoid Frenet–Serret torsion flips on flat $\beta$-strands by computing a **rotation-minimizing Bishop frame** $(\mathbf{T}(s), \mathbf{U}(s), \mathbf{V}(s))$ locked to the peptide carbonyl normal $\mathbf{n}_i = \text{unit}((\mathbf{O}_i - \mathbf{C}_i) \times \mathbf{T}_i)$ with sign continuity enforced ($\mathbf{n}_i \leftarrow -\mathbf{n}_i$ if $\mathbf{n}_i \cdot \mathbf{n}_{i-1} < 0$, averaged over a 3-residue window on $\beta$-strands to iron out pleat zig-zags).
3. **Orthographic / Weak-Perspective Camera & Analytical Visibility Splitting:** Rotate by unit quaternion $\mathbf{q} \in \mathbb{S}^3$ and project $\mathbf{x}_{\text{2D}} = s_0 \Pi_{xy}(\mathbf{q} \mathbf{x} \mathbf{q}^*)$, storing depth $z_i$. Tessellate ribbons into $N$ parametric quad strips (width $w_\alpha = 2.2\,\text{\AA}$, tapered $\beta$-arrowheads $w_\beta \in [1.8, 3.4]\,\text{\AA}$, coil tube radius $r_c = 0.55\,\text{\AA}$). Perform exact **2D segment intersection splitting** (Bentley–Ottmann sweep over quad edges) before back-to-front painter sorting so intertwined helices/strands never exhibit Z-fighting artifacts, then merge co-visible contiguous back/front faces into minimal smooth `kurbo::BezPath` contours.
4. **David Goodsell Silhouette & Ambient-Occlusion Vector Mode (`goodsell_silhouette`):** Project each heavy atom $i$ as disk $D_i = (\mathbf{c}_i, r_i^{\text{vdW}} + r_{\text{probe}})$ sorted by depth $z_i$. Compute exact **2D analytical disk-union silhouette** via circular-arc envelope (power diagram / Laguerre–Voronoi clipping) to emit crisp vector outer contours, plus **screen-space depth-discontinuity crease lines** wherever $|z_i - z_j| > \Delta z_{\text{crease}}$ (`3.5 Å`). Apply Oklab depth fogging $L'(z) = L_0 + \gamma_{\text{fog}}(1 - \tilde{z})$ and contour stroke weighting $w(z) = w_0(0.65 + 0.55\tilde{z})$.

**Scene Schema Design (`ParametricProteinNode`):**
```rust
node_struct!(
    ParametricProteinNode, pose {
        source_sha256: HashHex,               // content-addressed PDB/mmCIF in bundle or .figsmith-cache
        pdb_id: Option<String>,               // optional provenance tag e.g. "AF-P04637-F1" or "6VXX"
        width_mm: f64,
        camera_quat: [f64; 4],                // unit quaternion [w, x, y, z]
        representation: ProteinRep,           // Ribbon | GoodsellSilhouette | TubePlddt | SurfaceAo
        color_mode: ProteinColorMode,         // ByChain | BySecondary | ByPlddt | ByDomain | SingleSlot
        chain_paints: BTreeMap<String, Paint>,// "A" -> "slot1", "B" -> "slot2"
        domain_ranges: Vec<ResidueSpanPaint>, // { chain, start_res, end_res, paint }
        show_ligands: bool,
        depth_fog: f64,                       // 0.0..=0.5 Oklab lightness attenuation
        silhouette_pt: f64,                   // outer Goodsell ink weight
        pinned_residues: Vec<ResiduePin>,     // exposes AnchorPort "A:LYS42" that tracks 3D rotation!
    }
);
```
*Killer workflow:* Pin a mutation callout (`"R175H"`, `AnchorPort("A:ARG175")`) or a ubiquitination arrow to a lysine, rotate the protein live with trackball drag, and every connector and label glides in 3D while exporting as 100% crisp vector paths in PDF/SVG.

---

### 1.2 Full Multibranch & Pseudoknot RNA Secondary Structure Engine (`nucleic_rna.rs`)

**Why Current Code & BioRender Fail:** `crates/figsmith-bio/src/nucleic.rs:564` already parses simple `( ) .` hairpins, but explicitly fails with `UnsupportedTopology("multi-branch loop")` on tRNAs, riboswitches, CRISPR sgRNAs, rRNAs, or pseudoknots.

**Mathematical Formulation:**
1. **Extended Dot-Bracket + Loop Tree Decomposition:** Parse multi-tier brackets `()`, `[]`, `{}`, `<>`, `Aa..Zz`. Decompose the nested primary tier `()` into a rooted ordered tree of structural elements (stems, bulges, internal loops, $k$-way multibranch junctions, exterior loop); retain crossing tiers as pseudoknot edges $E_{\text{PK}}$.
2. **Exact Transcendental Multibranch Polygon Solver (NAView Geometry):** At any $k$-way junction with $k$ stems of width $d_s$ and $m$ total unpaired nucleotides (yielding $m+k$ backbone chords of length $d_{\text{nt}}$), solve for the unique junction circumradius $R^* > R_{\min} = \frac{1}{2}\max(d_s, d_{\text{nt}})$ satisfying:
   $$f(R) = 2k\arcsin\!\left(\frac{d_s}{2R}\right) + 2(m + k)\arcsin\!\left(\frac{d_{\text{nt}}}{2R}\right) - 2\pi = 0$$
   Because $f'(R) < 0$ strictly on $(R_{\min}, \infty)$, 12 iterations of safeguarded Newton–Raphson converge to `< 1e-11` precision. Each stem exits strictly normal to its chord on the junction circle.
3. **Deterministic Global Steric Clash Resolution:** Long multi-domain RNAs (e.g., 400-nt riboswitches or CRISPR-Cas9 sgRNAs) can have distant stems collide. Run bounded deterministic **branch-angle spring relaxation** ($\le 40$ iterations, rotating stem subtrees rigidly around their junction pivots $\Delta\theta_j = -\eta \frac{\partial E_{\text{rep}}}{\partial \theta_j}$ where $E_{\text{rep}} = \sum_{u,v} \max(0, d_{\min} - \|\mathbf{x}_u - \mathbf{x}_v\|)^2$, keeping stem lengths and base-pair angles rigid!).
4. **Pseudoknot Arcs & Leontis–Westhof Glyphs:** Route crossing pairs $E_{\text{PK}}$ as exterior cubic Bézier bundles with knockout halos; render non-canonical pairs with standard Leontis–Westhof symbols (filled/hollow circles, squares, triangles for WC/Hoogsteen/Sugar edges); map SHAPE/DMS probing values $r_i \in [0, 2]$ onto an Oklab sequential ramp.

**Scene Schema Design (`ParametricRnaNode`):**
```rust
node_struct!(
    ParametricRnaNode, pose {
        dot_bracket: String,                  // extended notation supporting (), [], {}, <>
        sequence: Option<String>,
        nt_pitch_mm: f64,
        stem_width_mm: f64,
        layout_mode: RnaLayoutMode,           // RadialJunction | LinearArcDiagram | CircularChord
        show_letters: bool,
        reactivity: Option<Vec<f64>>,         // optional SHAPE/DMS reactivity per nt
        reactivity_ramp: Option<ColorRamp>,
        lw_pairs: Vec<LeontisWesthofPair>,    // non-canonical geometric pair annotations
        stem_paints: BTreeMap<u32, Paint>,    // color individual stems/domains (e.g. spacer vs scaffold)
        backbone: Paint,
    }
);
```

---

### 1.3 Parametric Chromatin 3D Genome, TAD & Cohesin Loop-Extrusion Engine (`chromatin.rs`)

**Why BioRender & Illustrator Fail:** Every modern epigenomics / 3D genome paper draws chromatin loops, cohesin rings, convergent CTCF motifs, nucleosome beads, and aligned triangular Hi-C TAD heatmaps by hand—and redraws them completely when coordinates or models change.

**Mathematical Formulation:**
1. **Planar Euler-Elastica Loop Extrusion:** Model a loop of genomic length $L_{\text{bp}}$ extruded to fraction $\tau \in (0, 1]$ as a symmetric teardrop curve pinned at anchor $\mathbf{p}_0$ with tangent separation angle $\alpha(\tau)$ governed by the planar elastica ODE $\theta''(s) + \lambda \sin\theta(s) = 0$. Evaluate analytically via a 2-cubic canonical teardrop parameterized by arc-length scale $S(\tau) = S_{\max}\sqrt{\tau}$ (preserving 2D area $\propto L_{\text{extruded}}$):
   $$B_L(t) = \mathbf{p}_0 + S(\tau)\!\left[\text{cubic}\big((0,0), (-0.42, -0.58), (-0.52, -1.18), (0, -1.25)\big)\right]$$
   mirrored across the loop axis, rotated to the local `SpineFrame` normal, with a vector **cohesin ring** (front-over/back-under depth split identical to `nucleic.rs`!) clamped at the neck and directional **CTCF motif arrowheads** (`>` / `<`) snapped to flanking base anchors.
2. **Nucleosome Beads-on-a-String Fiber:** Sample the chromatin spine at spacing $\Delta s_{\text{nuc}}$ (modulated by local compaction factor $c(s) \in [0.2, 1.0]$ for euchromatin vs heterochromatin); render each octamer disk (radial Oklab gradient) with 1.65 superhelical DNA wrap bands split cleanly front/back, plus optional histone-tail PTM lollipops (`H3K27ac`, `H3K4me3`, `H3K27me3`, `H3K9me3`).
3. **Coordinate-Locked Triangular Hi-C Contact Dome:** Given an upper-triangular $N \times N$ contact matrix $C_{ij}$ over genomic interval $[g_0, g_1]$ spanning horizontal axis $[0, W_{\text{mm}}]$, map bin pair $(i, j)$ ($i \le j$) directly to a $45^\circ$-rotated diamond centered at:
   $$x_{ij} = \frac{i + j + 1}{2N} W_{\text{mm}}, \qquad y_{ij} = -\frac{j - i}{2N} W_{\text{mm}}$$
   with height $H = W_{\text{mm}}/2$, Oklab log-intensity shading, dashed TAD boundary projection rays dropping straight onto the CTCF anchors below, and exact `AnchorPort`s at every TAD summit and enhancer-promoter loop apex.

**Scene Schema Design (`ParametricChromatinNode`):**
```rust
node_struct!(
    ParametricChromatinNode, pose {
        mode: ChromatinMode,                  // NucleosomeFiber | LoopExtrusion | HicTadCoupled
        spine: Spine,                         // baseline fiber or linear chromosome axis
        genomic_span_bp: [u64; 2],
        extrusion_progress: f64,              // 0.0..=1.0 (keyframe-animatable in Motion Studio!)
        loops: Vec<ChromatinLoopSpec>,        // { start_bp, end_bp, height_mm, cohesin: bool, ctcf_orient: [Strand; 2] }
        marks: Vec<EpigeneticMark>,           // { bp, kind: H3k27ac | H3k4me3 | H3k27me3 | Enhancer | Promoter, label }
        nucleosome_density: f64,              // compaction 0..1
        hic_source_id: Option<Id>,            // optional live .cool / contact-matrix source
        dna_paint: Paint,
        histone_paint: Paint,
        cohesin_paint: Paint,
    }
);
```

---

### 1.4 Multi-Compartment Cell & Organelle Cross-Section Engine with Automatic Bilayer Budding (`cell_organelle.rs`)

**Why BioRender & Illustrator Fail:** Drawing a eukaryotic cell with double-membrane nuclear pores, concentric rough ER sheets, fenestrated Golgi cisternae, invaginated mitochondrial cristae, and an actively budding clathrin vesicle takes hours—and you cannot tweak vesicle scission progress or organelle geometry without redrawing hundreds of lipid heads.

**Mathematical Formulation:**
1. **Curvature-Adaptive Organelle Generators Reusing `membrane.rs`:**
   - *Mitochondrial Cristae:* Outer membrane ellipse $E_{\text{out}}(a, b)$ + inner membrane constructed in polar coordinates via Gaussian inward-folding troughs:
     $$r_{\text{in}}(\theta) = r_{\text{base}}(\theta) - \sum_{m=1}^{M} A_m \exp\!\left(-\frac{\sin^2((\theta - \theta_m)/2)}{2\sigma_m^2}\right)$$
     fitted to a closed cubic `Spine` and passed directly to `membrane::build_bilayer`—automatically invoking the existing cusp guard $h_{\text{eff}} = \min(h, 0.82/|\kappa|)$ so inner cristae folds never crush or self-intersect!
   - *Concentric ER & Golgi Stacks:* Signed-distance parallel offsets $\Gamma_k = \{\mathbf{x} : \phi_{\text{nuc}}(\mathbf{x}) = d_0 + k\Delta d\}$ clipped to angular sectors $[\theta_a, \theta_b]$ with semicircular end-caps (cisternal lumens) and deterministic arc-length ribosome bead placement on the cytosolic leaflet.
   - *Nuclear Envelope:* Double concentric bilayer with automated **Nuclear Pore Complex (NPC)** `DockInterval` exclusions aligned synchronously across inner and outer leaflets!
2. **Topological Budding / Endocytosis Neck Surgery ($\tau \in [0, 1]$):** Given parent bilayer spine $C(s)$, bud site $s_0$, vesicle radius $R_v$, and scission parameter $\tau$:
   - For $\tau < \tau_{\text{scission}}$ (`0.82`): Construct an $\Omega$-shaped bud by replacing the arc $[s_0 - w(\tau), s_0 + w(\tau)]$ with a **$G^2$-continuous catenoid-neck transition** joined to a circular arc of sweep $\psi(\tau) = 2\pi \cdot \text{smoothstep}(0.15, 0.82, \tau)$ and neck half-width $d_{\text{neck}}(\tau) = R_v(1 - \tau/\tau_{\text{scission}})^{0.65}$.
   - For $\tau \ge \tau_{\text{scission}}$: Topologically bifurcate into two closed `Spine`s: repaired parent spine $C_{\text{parent}}$ + detached spherical vesicle $C_{\text{vesicle}}$ drifting inward along $-N(s_0)$ by $\delta(\tau) = 2R_v(\tau - \tau_{\text{scission}})$, automatically re-packing lipid heads and optional clathrin/COPI/COPII polygonal triskelion coat segments around the bud arc!

**Scene Schema Design (`ParametricCellNode`):**
```rust
node_struct!(
    ParametricCellNode, pose {
        cortex_spine: Spine,                  // closed plasma membrane boundary
        membrane_params: MembraneStyleRef,    // shared thickness/head_radius/style
        cytoplasm_paint: Paint,
        organelles: Vec<OrganelleSpec>,       // Nucleus { pores, spine }, Mitochondrion { cristae_count, box },
                                              // ErStack { cisternae, rough_ribosomes }, Golgi { stacks, vesicles }
        budding_events: Vec<BuddingEvent>,    // { t_spine, side, vesicle_radius_mm, progress: 0..1, coat, cargo_icons }
        docks: Vec<Dock>,                     // transmembrane receptors on cortex
    }
);
```

---

### 1.5 Phylogenetic Tree, Cladogram, Circular Fan & Tip-Track Engine (`phylo.rs`)

**Why BioRender & Illustrator Fail:** Researchers export brittle PDFs from FigTree/iTOL/ggtree, manually fight upside-down circular labels in Illustrator, and break font-floor compliance whenever they resize the column width.

**Mathematical Formulation:**
1. **Pure-Rust Newick / Extended NHX Parser:** Builds arena-indexed tree $T=(V, E)$ with branch lengths $\ell_e \ge 0$, support values $b_v \in [0, 100]$, and clade tags. Supports deterministic ladderization (`up`/`down` by subtree leaf count) and rerooting/clade collapsing into proportional-height triangles.
2. **4 Exact Analytic Projections in Physical Millimeters:**
   - *Rectangular Phylogram / Cladogram:* Leaf $i \in \{0,\dots,N-1\}$ placed at $y_i = i \cdot \Delta y$ where $\Delta y = H / \max(1, N-1)$ (emitting a `FIG-001` density warning if $\Delta y < 1.15 \cdot \text{fontPt} \cdot \text{MM\_PER\_PT}$). Internal node $y_u = \frac{1}{2}(y_{\text{first}(u)} + y_{\text{last}(u)})$ and $x_u = \text{scale}_x \sum_{e \in \text{path}(u)} \ell_e$.
   - *Circular / Fan Layout:* Map leaf $i$ to angle $\theta_i = \theta_0 + \frac{i}{N} \Delta\Theta$ (leaving optional open wedge $\Delta\Theta < 2\pi$ for radial axis ticks). Connect child angles $[\theta_{\min}, \theta_{\max}]$ at parent radius $r_u$ via exact multi-segment circular-arc cubics (subdivided every $\le \pi/2$ using `KAPPA_CIRCLE`). Automatically flip tip text by $180^\circ$ with `TextAlign::Right` whenever $\cos\theta_i < 0$ so every label reads left-to-right.
   - *Unrooted Equal-Daylight Layout (Felsenstein):* Initialize via equal-angle sweep $\Delta\theta_u \propto |\text{leaves}(u)|$, then run 5 deterministic passes maximizing inter-clade daylight gaps $\beta_{\text{gap}}$ around every internal vertex.
3. **Synchronized Tip-Data Tracks:** Aligned heatmaps, bar charts, or presence-absence dot matrices positioned at exact radial offsets $r_{\max} + \delta_k$ (circular) or $x_{\max} + \delta_k$ (rectangular), sharing leaf geometry 1:1 with zero manual alignment.

**Scene Schema Design (`ParametricPhyloNode`):**
```rust
node_struct!(
    ParametricPhyloNode, pose {
        newick: String,
        width_mm: f64,
        height_mm: f64,
        layout: PhyloLayout,                  // Rectangular | Slanted | Circular { start_deg, sweep_deg } | Unrooted
        use_branch_lengths: bool,
        ladderize: Ladderize,                 // None | Up | Down
        tip_font_pt: f64,                     // locked to journal bodyPt, never stretched!
        support_threshold: Option<f64>,       // draw bootstrap dot/label when >= threshold
        clade_highlights: Vec<CladeHighlight>,// { mrca_tips: [String; 2], paint, label, collapse: bool }
        tip_tracks: Vec<TipTrackSpec>,        // aligned heatmap / bar / symbol tracks bound to CSV/sourceId
        show_scale_bar: bool,
        scale_units: Option<String>,          // e.g. "subst/site" or "Myr"
    }
);
```

---

### 1.6 Parametric Neural Circuits, Dendritic Arbors & Cortical Connectomes (`neuro.rs`)

**Why BioRender & Illustrator Fail:** BioRender's 3 generic cartoon neurons look identical in every neuroscience figure; rendering realistic pyramidal, Purkinje, retinal ganglion, or reconstructed NeuroMorpho `.swc` arbors as crisp, recolorable, variable-taper vector paths is effectively impossible in Illustrator.

**Mathematical Formulation:**
1. **SWC Reconstruction + Rall's $3/2$ Power-Law Tapered Ribbons:** Parse standard 7-column SWC (`id, type, x, y, z, r, parent`) directly in Rust. Project via orthographic/PCA plane with Z-depth ordering. Enforce smooth diameter continuity across bifurcations (and synthesize physiological taper for procedural trees) via **Rall's $3/2$ power law**:
   $$d_{\text{parent}}^{3/2} = \sum_{k \in \text{children}} d_{k}^{3/2}$$
   Convert each branch chain into a **variable-width smooth ribbon** (Section 2.2) instead of uniform-stroke polylines, eliminating bulbous round-cap artifacts at fine distal dendrites.
2. **Procedural Cuntz Minimum-Wiring Tree Generator:** Given a user-drawn dendritic canopy polygon $\Omega$, soma position $\mathbf{s}_0$, target carrier points $P = \{\mathbf{p}_j\} \subset \Omega$ (Poisson-disk sampled deterministically), and **balancing factor** $bf \in [0, 1]$ (Cuntz et al., *PLoS Comput. Biol.* 2010), greedily connect the carrier point $\mathbf{p}^*$ to existing tree node $v^*$ minimizing:
   $$\text{cost}(v, \mathbf{p}) = \|\mathbf{p} - \mathbf{x}_v\| + bf \cdot L_{\text{path}}(\mathbf{s}_0 \to v)$$
   Low $bf \approx 0.15$ yields wide, space-filling Purkinje/amacrine trees; high $bf \approx 0.75$ yields direct radial stellate/apical-tuft pyramidal arbors! Apply deterministic Strahler-order jitter, auto-place mushroom/thin dendritic spines along higher-order branches, and wrap axonal `Spine`s with **myelin internode sheaths** separated by exact `Nodes of Ranvier` gaps.

**Scene Schema Design (`ParametricNeuronNode`):**
```rust
node_struct!(
    ParametricNeuronNode, pose {
        source: NeuronSource,                 // Swc { source_sha256, projection_quat }
                                              // | Procedural { class: Pyramidal|Purkinje|Stellate|Interneuron|Microglia,
                                              //                canopy: Spine, balancing_factor: f64, carrier_count: u32, seed: u64 }
        soma_radius_mm: f64,
        rall_exponent: f64,                   // default 1.5
        axon_spine: Option<Spine>,
        myelin_internode_mm: Option<f64>,     // None = unmyelinated; Some(d) = Schwann/oligo sheaths + Nodes of Ranvier
        spine_density_per_mm: f64,
        soma_paint: Paint,
        myelin_paint: Paint,
        synapse_ports: Vec<SynapsePortSpec>,  // excitatory/inhibitory contact AnchorPorts
    }
);
```

---

### 1.7 Parametric Chemical Structures, Reaction Schemes & 3D Conformers (`chem.rs`, Shared with `BondSmith`)

**Why BioRender & Illustrator Fail:** Chemists paste low-res screenshots or broken ChemDraw EPS files whose bond lengths and Helvetica fonts clash horribly with *Nature*/*Cell* figures. Even better: sibling repo **`BondSmith`** (`/scratch/jameslee/projects/BondSmith`) already houses pure-Rust `chem-model`, `chem-layout`, and `chem-render` crates!

**Mathematical Formulation:**
1. **Exact Publication Stereochemistry Layout (ACS Document 1996 / RSC Standards):** Parse SMILES, SMIRKS reactions, and V2000/V3000 Molfiles/SDF. Lay out ring systems via SSSR (Smallest Set of Smallest Rings) fused-template + Kamada–Kawai spring refinement locked to exact physical **ACS 1996 fixed bond length $L_b = 5.08\,\text{mm}$** ($14.4\,\text{pt}$, or scalable `bondLengthMm`), double-bond offset $0.18 L_b$, bold stereo-wedge tip-to-base width $0.16 L_b$, hashed wedge with $N = \text{clamp}(\lfloor L_b / 0.8\,\text{mm} \rfloor, 5, 8)$ parallel strokes, and automatic heteroatom hydrogen-count / charge placement (`NH₃⁺`, `CO₂⁻`) using FigSmith's bundled `Arimo` + `STIX Two Math` fonts.
2. **Electron-Pushing Curved Arrows:** Given donor `(bond_id | atom_id)` and acceptor `(atom_id | bond_id)`, compute collision-avoiding cubic Bézier arcs departing orthogonally from the donor lone-pair / $\pi$-bond midpoint on the less-sterically-crowded side (evaluated via angular density of incident bonds), tipped with full double-barb (2-electron) or single-barb fishhook (radical) stealth heads.
3. **3D Conformer Vector Projection:** For 3D SDF/XYZ conformers, project ball-and-stick / stick / chair representations under quaternion $\mathbf{q}$ with Z-sorted white crossing knockouts (`0.35 mm` halo) and atom-specific CPK-to-theme harmonized shading.

**Scene Schema Design (`ParametricChemNode`):**
```rust
node_struct!(
    ParametricChemNode, pose {
        notation: ChemNotation,               // Smiles(String) | Smirks(String) | MolfileRef(HashHex)
        style_preset: ChemStylePreset,        // Acs1996 | Rsc | NatureMinimal | Conformer3D
        bond_length_mm: f64,                  // default 5.08 mm (ACS 1996)
        conformer_quat: Option<[f64; 4]>,     // active in Conformer3D mode
        electron_arrows: Vec<CurvedArrowSpec>,// { from_atom_or_bond, to_atom_or_bond, electrons: 1 | 2, side }
        substructure_highlights: Vec<ChemHighlight>, // SMARTS or atom-index soft halo pills mapped to Paint slots
        reagent_annotations: Vec<ReactionStepLabel>, // above/below reaction arrow conditions
        ink: Paint,
    }
);
```

---

### 1.8 Parametric Microfluidics & Lab-on-a-Chip Network Engine (`microfluidics.rs`)

**Why BioRender & Illustrator Fail:** Bioengineering, Drop-seq/10x Chromium, organ-on-a-chip, and spatial-barcoding papers spend days hand-drawing parallel channel walls, filleted junctions, serpentine resistance mixers, and laminar co-flow streams in Illustrator—only to restart when a single channel width changes from `50 µm` to `80 µm`.

**Mathematical Formulation:**
1. **Planar Channel Graph → Exact Filleted Double-Wall Geometry:** Given a graph $G=(V, E)$ with per-channel physical width $w_e$ (µm converted via `scaleUmPerMm`) and height $h$ (µm), synthesize exact **serpentine channels** from alternating straight runs and $180^\circ$ circular-arc turns matching target length $L_e$, then offset every centerline left/right by $\pm w_e/2$ and resolve $k$-way junctions via exact ray-ray fillet arcs of radius $r_{\text{fillet}}$—producing a single clean compound outline (`evenodd` fill) ready for both figure illustration and direct CAD/photomask DXF/SVG export!
2. **Analytical Hagen–Poiseuille Kirchhoff Flow Solver:** Compute exact rectangular-channel hydraulic resistance (Bruus Fourier series, accurate to `< 0.1%` for all aspect ratios $h \le w$):
   $$R_h(L, w, h) = \frac{12\,\mu L}{w h^3 \left[1 - \frac{192\,h}{\pi^5 w}\sum_{n=1,3,5}\frac{1}{n^5}\tanh\!\left(\frac{n\pi w}{2h}\right)\right]}$$
   Assemble the sparse nodal conductance Laplacian $\mathbf{G}\mathbf{p} = \mathbf{q}$ ($G_{ij} = -R_{h,ij}^{-1}$, $G_{ii} = \sum_j R_{h,ij}^{-1}$ with Dirichlet pressure/flowrate boundary conditions at inlets/outlets) and solve via pure-Rust Cholesky/LU in `< 0.1 ms` for typical `< 200`-node chips.
3. **Physics-Driven Visualization:** From solved flow rates $Q_e$, automatically render:
   - **Laminar Co-Flow Interface Widths:** At a $k$-inlet confluence, stream $m$ occupies lateral channel fraction $f_m = Q_m / \sum_j Q_j$ (neglecting diffusion) with optional Péclet-number Gaussian mixing blur $\sigma(x) = \sqrt{2 D x / \bar{v}}$ along the channel!
   - **Droplet Train Generation:** At flow-focusing junctions, emit monodisperse droplets spaced by pitch $\propto Q_{\text{cont}}/Q_{\text{disp}}$ along downstream spines.

**Scene Schema Design (`ParametricMicrofluidicNode`):**
```rust
node_struct!(
    ParametricMicrofluidicNode, pose {
        scale_um_per_mm: f64,                 // physical scale -> auto-binds calibrated ScaleBar!
        channel_height_um: f64,
        nodes: Vec<FluidNode>,                // { id, pos_mm, kind: Inlet|Outlet|Junction, pressure_kpa, flow_ul_min, fluid_paint }
        channels: Vec<FluidChannel>,          // { from, to, width_um, geometry: Straight|Bezier|Serpentine { turns, pitch_um }, fillet_um }
        render_mode: FluidRenderMode,         // BlueprintWall | LaminarCoflow | PressureHeatmap | DropletTrain
        wall_stroke_pt: f64,
        wall_ink: Paint,
    }
);
```

---

### 1.9 Multi-Scale Circular Plasmid / Circos & Multi-Track Genomic Locus Engine (`genomics_locus.rs`)

**Why Current Code & BioRender Fail:** `crates/figsmith-bio/src/nucleic.rs:849` only implements a single linear `GeneTrackSpec` (unwired in `schema.rs`). Researchers still stitch IGV/UCSC browser screenshots with manually typed gene names in Illustrator, losing crisp vector ticks and breaking alignment when comparing loci or splicing isoforms.

**Mathematical Formulation:**
1. **Circular Plasmid & Circos Synteny Ribbons:** Place concentric rings at radii $r_k = R_0 - k\Delta r$. For any synteny/fusion link joining angular spans $[\theta_1, \theta_2]$ and $[\theta_3, \theta_4]$ on inner radius $r_{\text{in}}$, construct a twist-free 4-edge ribbon whose two interior edges are quadratic Béziers with control point at the weighted origin $(1 - \beta)\mathbf{0}$ (guaranteeing orthogonal rim entry and graceful chord curvature). Place radial feature labels on left/right hemispheres via **monotonic interval-packing (pool-adjacent-violators quadratic program)** minimizing $\sum_i (y_i - y_i^{\text{anchor}})^2$ subject to $y_{i+1} - y_i \ge h_{\text{label}}$, eliminating overlapping plasmid annotations deterministically.
2. **Synchronized Multi-Track Linear Browser + Sashimi Splice Arcs:** Align heterogeneous tracks to one shared physical-mm coordinate transform $x(g) = \frac{g - g_{\text{start}}}{g_{\text{end}} - g_{\text{start}}} W_{\text{mm}}$:
   - *Exon/Intron Isoforms:* Thick CDS boxes, half-height UTR boxes, evenly spaced directional intron chevrons (`>`/`<`).
   - *Wiggle / Coverage Signal:* Min-max bin pyramid downsampling to `0.15 mm` horizontal resolution (exact peaks preserved, zero path-count explosion!).
   - *Sashimi Splice Arcs:* Cubic arcs connecting donor/acceptor coordinates $(x_a, x_b)$ with apex height $h = h_0 + c\sqrt{x_b - x_a}$ and stroke width $w = w_{\min} + k\log_2(1 + \text{reads})$, carrying centered white-halo read count badges.
   - *Cross-Species Synteny Trapezoids:* Filled translucent Bezier ribbons linking homologous coordinates between stacked tracks (inverted orientations shaded in `slot3` vs collinear in `slot1`).

**Scene Schema Design (`ParametricGenomicLocusNode`):**
```rust
node_struct!(
    ParametricGenomicLocusNode, pose {
        geometry: LocusGeometry,              // Linear { width_mm } | Circular { radius_mm, start_deg }
        region: GenomicRegion,                // { chrom, start_bp, end_bp }
        tracks: Vec<GenomicTrackSpec>,        // GeneModel | SignalWiggle | SashimiJunctions | PeakBeds | SyntenyRibbons | RestrictionSites
        source_id: Option<Id>,                // live pStash / BED / GTF / bigWig / TSV binding
        tick_font_pt: f64,
        highlight_windows: Vec<LocusWindow>,  // translucent vertical highlight bands across all tracks
    }
);
```

---

### 1.10 Murray's Law Branching Vasculature & Voronoi-Vertex Epithelial Tissue Engine (`tissue_vasculature.rs`)

**Why BioRender & Illustrator Fail:** Drawing tumor microenvironments, epithelial monolayers, intestinal crypts, or angiogenic capillary beds in BioRender means copy-pasting identical cartoon cells one by one (looking unmistakably artificial and rigid).

**Mathematical Formulation:**
1. **Clipped Centroidal Voronoi Tessellation (Lloyd's Relaxation) + Vertex-Model Cell Biology:** Given any closed user-drawn tissue boundary `Spine` $\Omega$ and target cell diameter $d_c$ (mm):
   - Seed $N \approx \text{Area}(\Omega) / (\frac{\sqrt{3}}{2} d_c^2)$ sites via deterministic Bridson Poisson-disk sampling (with configurable disorder $\sigma \in [0, 1]$: $\sigma = 0$ produces crystalline hexagonal packing; $\sigma = 0.7$ produces disordered mesenchymal/tumor packing).
   - Compute the exact clipped Voronoi diagram inside $\Omega$ (half-plane Sutherland–Hodgman clipping per cell over `rstar`-accelerated neighbors) and run $k_{\text{Lloyd}} \in [0, 8]$ relaxation iterations toward cell centroids.
   - Shrink each cell polygon inward by intercellular junction gap $\delta_{\text{gap}}/2$, round vertices via quadratic/cubic corner fillets (mimicking cortical actomyosin tension), and place an oriented elliptical nucleus at each cell centroid (with optional **EMT elongation** along a user-defined gradient vector field and cell-type state colors bound to spatial transcriptomics clusters!).
2. **Murray's Law Vascular Trees:** Recursively bifurcate vessels from parent radius $r_0$ down to capillary threshold $r_{\min}$ obeying minimal work dissipation:
   $$r_0^3 = r_1^3 + r_2^3, \qquad \cos\theta_1 = \frac{r_0^4 + r_1^4 - r_2^4}{2 r_0^2 r_1^2}, \qquad \cos\theta_2 = \frac{r_0^4 + r_2^4 - r_1^4}{2 r_0^2 r_2^2}$$
   with smooth quadratic bifurcation fillets, automatic arterial-to-venous Oklab interpolation, and optional cutaway lumen exposing arc-length-spaced RBCs/immune cells.

**Scene Schema Design (`ParametricTissueNode`):**
```rust
node_struct!(
    ParametricTissueNode, pose {
        mode: TissueMode,                     // EpithelialVoronoi | StratifiedSheet { layers } | MurrayVasculature { root_radius_mm, asymmetry }
        boundary_spine: Spine,
        cell_diameter_mm: f64,
        packing_disorder: f64,                // 0.0 (hexagonal) .. 1.0 (disordered tumor)
        lloyd_iterations: u8,
        junction_gap_mm: f64,
        show_nuclei: bool,
        cell_state_weights: Vec<(Paint, f64)>,// stochastic or spatial-field state mixture
        spatial_source_id: Option<Id>,        // optional live Voltomics spatial cluster binding
        seed: u64,
    }
);
```

---

## 2. True Illustrator-Killer Vector Engine (Beyond v0.3 Pro Parity)

FigSmith v0.3 already shipped Pen/Pencil, compound paths, gradients, patterns, extra strokes, clipping masks, live symbols, radial/grid/path repeats, text-on-path, multi-artboards, and vector PDF import. Here are the **6 deep graphics-engine upgrades** required to make Illustrator genuinely unnecessary for 99% of scientific figures:

### 2.1 Live Non-Destructive Boolean Groups + Curve-Preserving Rust Boolean Kernel

**Current Gap:** [apps/web/src/scene/compoundOps.ts](../../apps/web/src/scene/compoundOps.ts) performs `unite`/`subtract`/`intersect`/`exclude`, `offsetPath`, `expandStroke`, and `shapeBuilderMerge` destructively in TS by flattening every cubic Bézier to polylines (`FLATNESS_MM = 0.005`), destroying editable curves and frequently breaching `MAX_ANCHORS = 4096`.

**Architecture (`crates/figsmith-geom`):**
- **Schema Extension:** Add optional `boolean_op: Option<BooleanOp>` (`Unite | Subtract | Intersect | Exclude | Divide`) to `GroupNode` (`crates/figsmith-core/src/schema.rs`). Unlike destructive Pathfinder, children remain live `ShapeNode`, `VectorPathNode`, `TextNode` (outlined), or even parametric bio-primitives inside the group—dragging a child updates the boolean silhouette at 60 FPS!
- **Exact Curve-Preserving Planar Arrangement (Pure Rust over `kurbo 0.13`):**
  1. Split all input cubic curves at $x$- and $y$-extrema so every curve segment is $xy$-monotone (at most 3 splits/cubic).
  2. Find all pairwise intersections using `rstar` AABB broad-phase + **fat-line Bézier clipping** (Sederberg–Nishita) with Newton polishing to `1e-9 mm` tolerance (never polygonizing smooth curves!).
  3. Subdivide curves at exact intersection parameters $t^*$ via `CubicBez::subsegment`, construct a planar half-edge DCEL graph, compute exact winding numbers per input operand at each edge midpoint, filter half-edges matching the boolean predicate, and stitch maximal cycles back into exact `PathAnchor[]` contours!
  4. Memoize evaluated boolean contours in `SceneGeometry` keyed by `(group_id, hash(children_geometry))`. Provide a 1-click **"Flatten / Expand Boolean"** command that bakes the exact cubic result into a standard `VectorPathNode`.

### 2.2 Variable-Width Calligraphic & Pressure-Sensitive Strokes

**Current Gap:** `VectorPathNode` and `ExtraStroke` only support constant scalar `strokePt`. Anatomical illustrations, tapered axons, blood vessels, dynamic pathway arrows, and inked outlines look mechanical without width modulation.

**Architecture:**
- **Schema Extension on `VectorPathNode`:**
  ```rust
  pub struct WidthStop {
      pub t: f64,         // normalized arc length in [0.0, 1.0]
      pub left_mm: f64,   // half-width left of tangent
      pub right_mm: f64,  // half-width right of tangent (allows asymmetric tapered ribbons!)
  }
  pub struct CalligraphicNib {
      pub angle_deg: f64,
      pub roundness: f64, // 0.05 (chisel) .. 1.0 (circular)
  }
  // Added as optional fields on VectorPathNode:
  pub width_profile: Option<Vec<WidthStop>>,
  pub nib: Option<CalligraphicNib>,
  ```
- **Pure-Rust Analytic Variable-Offset Expander:** Interpolate `left_mm(s)` and `right_mm(s)` via monotone Fritsch–Carlson Hermite cubic splines (zero negative-width overshoot!). For calligraphic nibs, project local half-width onto the ellipse normal $w(\theta) = \frac{w_0}{2}\sqrt{\cos^2(\theta - \alpha) + r^2 \sin^2(\theta - \alpha)}$. Sample offset curves $\mathbf{C}_\pm(s) = \mathbf{C}(s) \pm w_\pm(s)\mathbf{N}(s)$ with the same cusp-trimming loop removal as `figsmith-geom`, then fit smooth cubic Béziers (`kurbo::fit_to_bezpath_opt`, tolerance `0.005 mm`).
- **Canvas & Export Parity:** Interactive Width Tool lets users grab any point along a stroke and drag symmetric/asymmetric width handles live; SVG/PDF/EPS exporters automatically emit the exact expanded filled silhouette so Illustrator and printers see zero stroke-width discrepancies.

### 2.3 Freeform Mesh Gradients & Procedural Vector Scientific Shading (Stipple / Engraving)

**Current Gap:** `FillGradient` (`schema.rs:1066`) only supports 1D linear and circular radial gradients. Organic organs, 3D vesicles, lipid bilayers, and botanical/anatomical shading require multi-point 2D color fields and scientific stippling.

**Architecture:**
- **Schema Extension (`FillMesh` + `FillStipple` alongside `FillGradient`/`FillPattern`):**
  1. **`FillMesh::CoonsGrid { rows, cols, vertices: Vec<MeshVertex> }`** — classic Illustrator-compatible bicubic tensor-product Coons patch mesh where each grid cell $(u, v) \in [0, 1]^2$ interpolates boundary curves $C_0, C_1, D_0, D_1$ and corner colors in **Oklab** (never muddy sRGB midpoint gray!):
     $$S(u, v) = (1-v)C_0(u) + vC_1(u) + (1-u)D_0(v) + uD_1(v) - \begin{bmatrix}1-u & u\end{bmatrix}\begin{bmatrix}P_{00} & P_{01}\\ P_{10} & P_{11}\end{bmatrix}\begin{bmatrix}1-v\\ v\end{bmatrix}$$
  2. **`FillMesh::FreeformPins { pins: Vec<ColorPin>, boundary_falloff: f64 }`** — drop arbitrary color pins inside any organic shape; solved via **Biharmonic / Mean-Value Coordinate (MVC) or Radial Basis Function (thin-plate spline $\phi(r) = r^2\ln r$)** interpolation in Oklab space.
  3. **`FillStipple { light_angle_deg, density_dots_per_mm2, min_dot_mm, max_dot_mm, mode: StippleDots | CurvatureHatch | Mezzotint, ink: Paint, seed: u64 }`** — computes an analytic **inflated distance-field normal map** $\mathbf{n}(\mathbf{x}) = \text{unit}(\nabla d_{\partial\Omega}(\mathbf{x}), z_{\text{dome}})$ inside any closed `VectorPathNode`, shades via Lambertian tone $I(\mathbf{x}) = \max(0, \mathbf{n}\cdot\mathbf{L})$, and runs **Secord's Weighted Centroidal Voronoi Stippling** (8 Lloyd iterations weighted by $1 - I(\mathbf{x})$) to emit 100% pure vector circles or contour-following hatch strokes!
- **Multi-Backend Export Strategy (Crucial Format Truth):**
  - **PDF (`crates/figsmith-pdf` / `krilla`):** Emit native PDF **Type 6 (Coons Patch)** and **Type 7 (Tensor-Product Patch Mesh)** `/Shading` streams directly! Adobe Illustrator natively opens PDF Type 6/7 shadings as **live editable Gradient Mesh objects**.
  - **WebGPU Interactive Canvas:** Evaluate Coons/Freeform meshes natively in a WGSL fragment shader at `120 FPS` with zero tessellation lag.
  - **SVG 1.1 Export:** Because SVG 1.1/browsers/Illustrator SVG import lack `<meshgradient>`, emit either a clipped exact-target-DPI embedded PNG patch (600 DPI) OR an optional adaptive subdivided Oklab Gouraud triangle mesh (for pure-vector SVG requirements), while `FillStipple` exports as 100% crisp vector paths everywhere!

### 2.4 Live Scientific Raster-to-Editable-Vector Tracer ("BioRender Escape Hatch")

**Current Gap:** Scientists switching from BioRender, PowerPoint, or legacy journal papers hold thousands of locked raster PNGs. Standard generic tracers (Potrace/Illustrator Image Trace) create ugly white anti-aliasing cracks between adjacent shapes, thousands of jittery anchor points, and garbled outlined text.

**Architecture (`crates/figsmith-trace`, pure Rust + WASM Worker):**
1. **Stage 1 — Edge-Preserving Pre-Filter & Theme-Snapped Oklab Quantization:** Run fast separable bilateral / Kuwahara smoothing to crush JPEG ringing while keeping biological outlines razor sharp. Quantize colors via **Oklab K-Means++** ($K \in [2, 32]$), with an optional **"Harmonize to Active Journal Palette"** toggle that snaps quantized clusters directly to `slot1..slot6` + `stroke` (`ΔE` Hungarian assignment!).
2. **Stage 2 — Crack-Free Topological Partition Graph (Zero Seam Gaps):** Instead of tracing each color mask independently (which causes sub-pixel gaps when curves fit slightly differently), extract the **planar region adjacency graph** (pixel-corner vertex graph where junctions have degree $\ge 3$). Trace each shared boundary arc between region $A$ and region $B$ **once**, fit cubic Béziers (`kurbo` Schneider/iterative least-squares with $G^1$ corner detection at turning angles $> 38^\circ$), and assemble closed region contours by stitching the exact shared arcs forward/reverse—**mathematically guaranteeing 0.000 mm seam cracks!**
3. **Stage 3 — Scientific Semantic Recovery (FigSmith's Unfair Advantage):** Run lightweight geometric detectors over the traced vector graph:
   - Circles of uniform radius arranged along a curve $\to$ offer 1-click upgrade to live `ParametricMembraneNode`.
   - Straight perpendicular line pairs + ticks $\to$ flag axis frames for live re-labeling.
   - Isolated high-frequency dark glyph clusters aligned horizontally $\to$ group as replaceable text regions (with local optional OCR / quick-replace `Arimo` `TextNode` overlay) so traced diagrams immediately pass `FIG-001`/`FIG-002` typography checks.

### 2.5 WebGPU / WASM Hybrid Tile & Instanced Renderer (50k–1M+ Primitive Engine)

**Current Gap:** [CanvasRenderer.ts](../../apps/web/src/render/CanvasRenderer.ts) iterates a JS `LocalDraw[]` array on the main thread, rebuilds `Path2D` objects every frame, and hits catastrophic GC/raster stalls above `~5,000` vector nodes. Meanwhile `instances.rs:19` hard-caps `MAX_EXPANDED_NODES = 20_000` and `pdfVectorImport.ts:15` hard-caps `MAX_PDF_NODES = 10_000`. Single-cell UMAPs (200k cells), Xenium/CosMx/Visium HD spatial maps (500k–2M cells), and FlowCyto `.fcs` clouds (1M events) cannot live natively on the canvas today.

**Architecture (`crates/figsmith-render-gpu` + Binary SoA Frame Protocol):**
1. **Kill the Dual-Engine JSON Tax:** Move display-list lowering 100% into Rust `figsmith-wasm` (eliminating TS `displayList.ts` and `bio/primitives.ts` duplication). Emit a compact, deterministic **Structure-of-Arrays (SoA) Binary Display Buffer** (`PathHeader[]`, `f32` vertex/cubic arena, `InstancedScatterBatch[]`, `GradientLUT[]`) read directly via zero-copy `Uint8Array` view from WASM linear memory.
2. **Tri-Tier GPU Rendering Pipeline (WebGPU primary $\to$ WebGL2 fallback $\to$ Canvas2D fallback):**
   - **Vector Path Layer (Tile-Cached Compute / Analytic AA):** Partition the viewport into `256 × 256` physical-pixel tiles indexed against `rstar` (`SpatialIndex`). Static background artwork and complex bio-primitives rasterize into a GPU tile atlas (LRU capped at `96 MiB` WebKit / `128 MiB` Chromium, honoring existing `R-12` Apple Silicon UMA discipline). Dragging a single label invalidates only overlapping tiles (`< 0.5 ms` frame time!).
   - **Dedicated `InstancedPointCloud` / `SpatialPolygonBatch` Pass:** Bypass per-node `SceneNode` overhead completely for data-bound scatter/spatial layers! Upload packed `f32` `(x_mm, y_mm, value_norm, category_u16, flags_u16)` buffers once to GPU VRAM (`16 bytes/cell` $\implies$ **1,000,000 cells = 16 MiB!**). Render via GPU instanced anti-aliased SDF markers (circle/square/diamond/hex) with **Oklab 1D colormap LUT** and optional **GPU Density Accumulation (`Datashader`-style atomic/float16 render target)** so 500k overlapping cells reveal true density structure instead of solid overplotted blobs—at **120 FPS**!
   - **Smart Hybrid Export (Zero 400 MB Crashing PDFs):** When exporting a 200k-cell plot to PDF/SVG/Illustrator, FigSmith keeps **100% of axes, ticks, labels, cluster hulls, gate polygons, trajectories, and legends as crisp editable vectors**, while offering two configurable data-layer modes:
     1. *Publication Hybrid (Default for $N > 10{,}000$):* Exact clipped `600 DPI` lossless rasterized point-cloud layer inside the vector plot frame (standard *Nature*/*Cell* practice—`1.2 MB` PDF that opens instantaneously in Illustrator!).
     2. *Blue-Noise Topology-Preserving Vector Subsample:* Stratifies by cluster & spatial cell density (preserving rare cell populations & convex-hull outliers 100%) to emit $\le 15{,}000$ true vector markers when strict 100% vector output is required.

### 2.6 Smart Connector Obstacle-Avoidance Auto-Routing (`rstar` + Visibility Graphs)

**Current Gap:** [crates/figsmith-core/src/spatial.rs:610](../../crates/figsmith-core/src/spatial.rs#L610) routes `Route::Orthogonal` as a single midpoint-X dogleg `[a, [mx, a.y], [mx, b.y], b]` and `Route::Curve` as a blind 1/3-distance normal cubic, routinely cutting straight across icons, receptors, and text labels.

**Architecture (`crates/figsmith-core/src/routing.rs`, pure Rust over existing `rstar 0.14`):**
- **Schema Extension on `ConnectorNode`:** Add `route: Route::AutoOrthogonal | Route::AutoOrganic`, `avoidObstacles: bool` (default `true` on new connectors), `clearanceMm: f64` (default `2.0 mm`), and `crossingStyle: CrossingStyle::None | HaloKnockout | BridgeHop`.
- **Algorithm 1 — Orthogonal Visibility Graph + Channel Nudging (`AutoOrthogonal`):**
  1. Query `SpatialIndex` (`rstar`) within the expanded bounding box of `(from, to)` plus `20 mm` margin to fetch visible sibling obstacles (excluding source/target nodes and background framing shapes).
  2. Inflate each obstacle AABB by `clearanceMm`, construct a pruned **Hanan / Orthogonal Visibility Graph** (vertical & horizontal scanlines along obstacle boundaries + port stub extensions, strictly omitting segments penetrating any inflated obstacle).
  3. Run deterministic **A\* Search** over `(vertex, incoming_axis)` states minimizing:
     $$J(P) = \sum_{e \in P} \text{len}(e) + \lambda_{\text{bend}} \cdot N_{\text{90°}} + \lambda_{\text{cross}} \cdot N_{\text{connector\_crossings}} + \lambda_{\text{detour}} \cdot d_{\text{port\_alignment}}$$
     where $\lambda_{\text{bend}} = 6.0\,\text{mm}$ and $\lambda_{\text{cross}} = 15.0\,\text{mm}$ strongly prefer clean minimal-bend, zero-crossing signaling layouts.
  4. **Global Parallel-Bus Nudging Pass:** When multiple connectors share the same horizontal/vertical channel corridor, sort them topologically by endpoint order (minimizing crossings!) and space them symmetrically by `max(1.4 mm, 2.5 * stroke_mm)` inside the available corridor width.
  5. Round corners with `corner_radius = min(2.5 mm, 0.4 * seg_len)` cubics and emit automatic **white halo knockouts** or **semicircular bridge hops** at residual crossings.
- **Algorithm 2 — Corridor-Constrained Organic Splines (`AutoOrganic`):** Compute the shortest obstacle-free polyline on the **tangent visibility graph** of inflated obstacle octagons, then smooth interior waypoints via **corridor-clamped centripetal Catmull–Rom cubics** (recursively reducing handle tension on any segment whose Bézier convex hull touches an obstacle), preserving exact port departure/arrival normals.
- **Reviewer #2 Integration:** `FIG-005` (Overlap/Occlusion) detects connectors piercing text/icons and exposes a 1-click auto-fix `FixAction::RerouteConnectors`.

---

## 3. BioSuite Live Data-Driven Figures (Reactive Scientific Bindings)

Today, **BioSuite** already forms an extraordinary local-first scientific operating system: `pStash` (plasmids, `:47821`), `FlowCyto` (flow/spectral/mass cytometry, `:47831`), `SigCurve` (4PL/biostatistics/SuperPlots/plates, `:47841`), `Pixelogy` (blots/microscopy/integrity, `:47851`), `FigSmith` (figures/preflight, `:47861`), `ChromSmith` (HPLC/SEC/LC-MS, `:47871`), `BondSmith` (chem/NMR), `CytoCount` (cell counting), and **`Voltomics`** (native out-of-core Rust single-cell & spatial omics engine).

**The Missing Link:** Right now, FigSmith consumes sibling outputs as *frozen visual renditions* (`LinkedPanelNode` SVG/PNG blobs) except for `MicroplateNode` (which binds raw SigCurve JSON). To achieve a **10× workflow leap**, FigSmith v0.4+ introduces **Reactive Data-Bound Figures**—separating **Data & Statistical Provenance** from **Physical-mm Publication Rendering**.

### 3.1 The Reactive Data Architecture (`DataSourceRegistry` + `DataBoundPlotNode`)

```mermaid
flowchart LR
  subgraph Upstream["Upstream Raw Data & Live BioSuite Studios (Loopback 127.0.0.1)"]
    V["Voltomics / .h5ad / Zarr\n(Single-Cell & Spatial)"]
    FC["FlowCyto / .fcs\n(Gated Events & Polygons)"]
    SC["SigCurve / CSV / Parquet\n(4PL, SuperPlots, ANOVA)"]
    CS["ChromSmith / .chrom\n(HPLC, SEC, LC-MS)"]
    BS["BondSmith / PDB / mmCIF\n(Structures & NMR)"]
    PS["pStash / GenBank / BED\n(Plasmids & Loci)"]
  end

  subgraph Contract["OSI v2.1 Columnar Data Handoff (Zero-Cloud, SHA-256 Verified)"]
    IPC["Typed Columnar Frames\nArrow IPC / Compact Binary\n+ Evidence & Audit Ledger"]
  end

  subgraph Core["FigSmith Reactive Scene Engine (Rust figsmith-core + figsmith-plot)"]
    REG["DataSourceRegistry\n(Content-Addressed Cache\n+ Watch / Live Push)"]
    SCALE["Shared Scale & Theme Bus\n(Synchronized ColorScaleId,\nPalette Slots, Journal Preset)"]
    PLOT["DataBoundPlotNode\n(Exact Physical-mm PlotBox\n+ Fixed-pt Typography)"]
    BIO["Parametric Bio-Primitives\n(Protein / Chromatin / Tissue /\nGenomic Locus / Microplate)"]
  end

  subgraph Out["Unified Output & Verification"]
    GPU["WebGPU 120 FPS Canvas\n(Instanced 1M+ Points\n+ Linked Brushing)"]
    REV["Reviewer #2 Extended\nFIG-001..019\n(Stats + Replication Audit)"]
    EXP["Exact Physical Export\nType-42 PDF / 72-dpi AI SVG\nHybrid 600-DPI Raster+Vector"]
  end

  V & FC & SC & CS & BS & PS --> IPC --> REG
  REG --> SCALE --> PLOT & BIO
  PLOT & BIO --> GPU & REV & EXP
```

### 3.2 Native File & Live BioSuite Bindings (All Pure-Rust, Offline, Privacy-Shield Compliant)

| Upstream Source / Modality | Direct File Ingestion (Zero External Runtime) | Live Loopback OSI v2.1 Contract | Native FigSmith Reactive Renderers |
| :--- | :--- | :--- | :--- |
| **Single-Cell & Spatial Omics** (`Voltomics` / Scanpy / Seurat) | Pure-Rust Zarr v2/v3 + lightweight HDF5 reader (`obsm`, `obs`, sparse `X` gene columns via on-demand slice—never loading dense matrices into RAM!) | `osi.dataset.anndata/1` (Arrow IPC column slice from `Voltomics`) | GPU-instanced UMAP/t-SNE/Spatial tissue maps (1M+ cells), Marker DotPlot matrices (size = `% expr`, Oklab color = mean z-score), Pseudobulk Violin/Raincloud + Donor SuperPlots, Volcano/MA plots with `ggrepel`-style collision-free gene labels |
| **Flow & Mass Cytometry** (`FlowCyto` / FlowJo) | Pure-Rust FCS 2.0/3.0/3.1/3.2 parser + biexponential/arcsinh transform + WSP gate geometry | `osi.dataset.fcs-gate/1` (`:47831` live push/pull) | Density-contour & pseudocolor scatter plots (GPU density accumulation), live editable polygon/quadrant/bisector gates with automatic `% Parent` & MFI callout badges |
| **Biostatistics & Assays** (`SigCurve` / CSV / TSV / Parquet) | Pure-Rust CSV/TSV/Parquet reader with strict numeric/missing/overflow typing | `osi.dataset.table/1` & `osi.plate/1` (`:47841`) | 4PL/5PL dose-response curves with `IC50`/`EC50` drop-lines, Lord-style **SuperPlots** (transparent cell/technical replicates + bold donor means + SEM/CI), Kaplan–Meier survival curves with at-risk tables, clustered heatmaps with dendrograms, ANSI/SLAS microplates |
| **Structural Biology** (RCSB / AlphaFold) | Pure-Rust PDB / mmCIF / PAE JSON parser | `osi.dataset.structure/1` | Live `ParametricProteinNode` (Section 1.1) + PAE 2D contact heatmaps + domain architecture tracks |
| **Chromatography & Chemistry** (`ChromSmith` / `BondSmith`) | `.chrom` / CSV / SMILES / SDF / 1D NMR JCAMP-DX | `osi.dataset.chrom/1` (`:47871`), `osi.dataset.chem/1` | Multi-trace UV/MS chromatograms with shaded peak integration & fraction bars (`ChromSmith`), ACS reaction schemes + stacked 1D/2D NMR spectra (`BondSmith`) |
| **Molecular Cloning & Genomics** (`pStash` / BED / GTF) | GenBank `.gb`, FASTA, BED, GTF, Newick `.nwk` | `osi.dataset.genomic/1` (`:47821`) | `ParametricGenomicLocusNode` (circular plasmids, multi-track browser, Sashimi arcs) & `ParametricPhyloNode` |

### 3.3 Exact Physical-Millimeter Typography & Reflow-Without-Scaling (`crates/figsmith-plot`)

The fatal flaw of matplotlib, R/ggplot2, GraphPad Prism, and FlowJo exports is **scale-coupled typography**: if you export a 100 mm figure at 7 pt and squeeze it into a 57 mm `science-1col` column inside Illustrator, the text shrinks to 4.0 pt and strokes drop to 0.28 pt.

**FigSmith's Grammar-of-Graphics in Physical Millimeters:**
1. **Fixed Physical Typography Margins + Elastic Data Frame:** Every `DataBoundPlotNode` defines its total outer footprint `(widthMm, heightMm)` in mm. The layout solver allocates **exact physical typography gutters first** (`leftGutterMm` from shaped tick-label widths via `TextMetrics` + `Arimo` metrics, `bottomGutterMm` from `bodyPt` + tick length, `legendGutterMm`), and assigns the remaining inner rectangle `plotAreaMm` to the data coordinate projection!
2. **Automatic Journal Preset Reflow:** Switching a whole manuscript plate from `nature-2col` (183 mm, `bodyPt: 7.0`, `labelCase: "lower"`) to `poster-48x36` (1219 mm, `bodyPt: 30.0`, `labelCase: "upper"`) or `cell-1col` (85 mm) instantly:
   - Re-locks every axis title, tick label, significance bracket, and legend entry to the new preset's exact `bodyPt` and `minFontPt`.
   - Recomputes optimal Wilkinson/1-2-5 tick density so ticks never crowd or collide.
   - Re-runs deterministic **repulsive label placement** (simulated annealing over `rstar` bounding boxes for volcano/UMAP gene callouts) inside the new `plotAreaMm`.
   - Keeps every panel's inner `plotAreaMm` aligned to a shared **Plate Grid Baseline** (e.g., all 3 row panels align their Y-axes to the exact same `x_mm` coordinate regardless of whether Panel A's tick labels are `0..10` and Panel B's are `0..10000`!).
3. **Cross-Panel Shared Scales (`doc.scales`):** A new top-level `scales: BTreeMap<Id, SharedScale>` registry in `FigSmithDocV1` lets Panel A (UMAP), Panel B (Spatial Map), Panel C (Violin SuperPlot), and Panel D (Schematic Cell Legend) subscribe to `scaleId: "cell_types"`. Recoloring `"CD8_Exhausted"` from `slot3` to `slot5` or switching `Editorial → Okabe-Ito` atomically updates all 4 panels, legends, and inline schematic annotations—with `FIG-004` verifying CVD `ΔE` separation across every linked panel simultaneously!

### 3.4 Concrete `DataBoundPlotNode` Schema & Statistical Integrity Rules (`FIG-016`–`FIG-019`)

```rust
node_struct!(
    DataBoundPlotNode, pose {
        source_id: Id,                        // references doc.provenance[source_id] (SHA-256 + rawInputSha256s)
        width_mm: f64,
        height_mm: f64,
        plot_kind: PlotKind,                  // ScatterEmbedding | SpatialMap | DotPlot | SuperPlot | Volcano
                                              // | DoseResponse4pl | FlowDensity | Chromatogram | Heatmap | KaplanMeier
        bindings: DataBindings,               // { x_col, y_col, color_col, size_col, group_col, donor_col, filter_expr }
        shared_scale_id: Option<Id>,          // links categorical/continuous colormap across sibling panels
        axes: PlotAxesSpec,                   // { x_label, y_label, x_scale: Linear|Log10|Symsinh|Biexp, ticks, zero_origin }
        typography_mode: PlotTypographyMode,  // InheritJournalPreset (default) | Custom { body_pt, tick_pt, stroke_pt }
        annotations: Vec<PlotAnnotation>,     // { SignificanceBracket, RepelLabel, GatePolygon, ThresholdLine, FitCurve }
        render_density_mode: DensityMode,     // AutoHybridRasterVector | VectorOnly | GpuDensityAccum
        stats_metadata: Option<StatsContract>,// { n_unit: "donors"|"mice"|"wells"|"cells", n_per_group, test_name, mtc_family }
    }
);
```

**Reviewer #2 Extended Statistical Preflight (`FIG-016`–`FIG-019`, deterministic, zero-LLM):**
- **`FIG-016` Pseudoreplication Guard:** Flags `Warning`/`Error` if a `DataBoundPlotNode` bound to an `.h5ad`/`.fcs` source carries a significance bracket (`p < ...`) where `donor_col` has $n_{\text{donors}} \ge 2$ yet `stats_metadata.n_unit == "cells"` (enforcing pseudobulk/sample-level replication!).
- **`FIG-017` Uncorrected Multiple Testing / Missing `n`:** Flags significance annotations displaying bare `p = ...` without naming the multiple-testing correction (`BH-FDR`, `Bonferroni`, `Holm`) when $> 1$ comparison exists, or error bars without declared `n` and spread metric (`SD` vs `SEM` vs `95% CI`).
- **`FIG-018` Misleading Axis / Bar Truncation:** Flags bar charts whose baseline does not start at `0`, or dual-Y axes with mismatched distortion ratios.
- **`FIG-019` Data-to-Figure Drift & Privacy Audit:** Extends `FIG-011` staleness checks directly to `.h5ad`/CSV/PDB/FCS SHA-256 digests and integrates with `PrivacyPolicy::metrics_only` so AI copilots inspect only aggregate plot bounds/summary stats (`n`, axis ranges, label overlaps) and never raw patient/unpublished data rows.

---

## 4. Top 5 Moonshot Bets Ranked by Impact × Effort

### Ranking Matrix

| Rank | Moonshot Bet | Scientific Differentiation (1–10) | BioRender / Illustrator Leap (1–10) | Ecosystem Leverage (1–10) | Engineering Effort (1–10, lower = easier) | Composite Priority Score | Target Milestone |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **#1** | **Pure-Rust 3D-to-2D PDB / mmCIF / AlphaFold Molecular Vector Projector** | **10** | **10** | 8 | **6** | **9.6** | `v0.4.0` |
| **#2** | **Reactive BioSuite Live Data-Bound Subplots with Exact Physical-mm Typography** | **10** | **10** | **10** | **7** | **9.5** | `v0.5.0` |
| **#3** | **Unified Rust-First Display Pipeline + WebGPU Instanced/Tile Renderer (1M+ Points)** | 9 | **10** | **10** | **8** | **9.1** | `v0.4.5` |
| **#4** | **Live Curve-Preserving Booleans + Variable-Width Strokes + `rstar` Obstacle-Avoiding Connectors** | 8 | **10** | 8 | **6** | **8.9** | `v0.4.0` |
| **#5** | **Scientific Raster-to-Vector Bio-Tracer ("BioRender Escape Hatch") + RNA/Chromatin/Cell Pack** | **10** | **9** | 8 | **5** | **8.8** | `v0.4.0`–`v0.5.0` |

*(Ordering rationale: Bet #1 has the highest immediate viral "jaw-drop" impact-to-effort ratio because it lives cleanly inside `crates/figsmith-bio` with zero renderer rewrite needed to ship an initial version; Bet #3 unlocks the massive-data ceiling for Bet #2; Bet #4 + #5 crush both Illustrator friction and BioRender switching costs immediately.)*

---

### Blueprint #1: Pure-Rust 3D-to-2D PDB / mmCIF / AlphaFold Molecular Vector Projector

- **Why It Wins:** Every structural, molecular, cell, and translational biologist needs publication-grade protein figures. Today they suffer PyMOL/ChimeraX fuzzy raster screenshots or fake generic blobs in BioRender. Dropping `AF-P04637-F1.cif` or `6VXX.pdb` directly onto a FigSmith canvas, rotating it live in 3D, toggling **Ribbon / Goodsell Silhouette / AlphaFold pLDDT**, pinning mutation callouts to `A:ARG175`, and exporting a 180 KB Type-42 editable vector PDF is an unmistakable **10× moment**.
- **Crate & File Changes:**
  - `crates/figsmith-bio/src/protein/parser.rs` — zero-copy PDB & mmCIF parser (`_atom_site`, `HELIX`/`SHEET`, B-factor pLDDT, ligands/HETATM) + Kabsch–Sander DSSP-lite fallback.
  - `crates/figsmith-bio/src/protein/ribbon.rs` — centripetal Catmull–Rom $C_\alpha$ spline, carbonyl-locked Bishop frames, $\alpha$-helix/$\beta$-arrow/coil quad strip extrusion, Bentley–Ottmann 2D visibility splitting, smooth `kurbo::BezPath` contour merging.
  - `crates/figsmith-bio/src/protein/goodsell.rs` — 2D projected vdW+probe circular-arc envelope + depth-discontinuity crease extraction + Oklab depth fogging.
  - `crates/figsmith-core/src/schema.rs` — add `SceneNode::ParametricProtein(ParametricProteinNode)` + residue `AnchorPort` resolver in `spatial.rs`.
  - `apps/web/src/ui/ProteinTrackballOverlay.tsx` — virtual arcball handle on canvas updating `cameraQuat` at 60 FPS (fast wireframe/tube LOD during drag, full Goodsell/ribbon vector commit on pointer-up).
- **Dependency & Performance Budget:** **0 new external crates** (pure `kurbo 0.13` + `serde`). WASM binary delta `< +95 KB` gzipped. Target: 500-residue AlphaFold monomer parses in `< 12 ms` and projects to crisp SVG/DisplayList paths in `< 20 ms` (`< 3 ms` interactive drag LOD); 4-chain antibody (`~1,300 aa`) `< 45 ms`.
- **Verification Gate:** Benchmark on real RCSB PDB (`1CRN`, `4HHB` hemoglobin tetramer, `6VXX` SARS-CoV-2 spike trimer) + AlphaFold (`AF-P04637-F1` p53) files; verify 0 NaN/Inf coordinates, 0 self-intersecting Z-order inversions at helix crossings, exact residue `AnchorPort` tracking under 360° quaternion rotation, Illustrator 72-dpi SVG round-trip, and `FIG-001`–`FIG-015` `0E·0W·100`.

---

### Blueprint #2: Reactive BioSuite Live Data-Bound Subplots with Exact Physical-mm Typography

- **Why It Wins:** Closes the biggest productivity black hole in modern science: the endless R/Python/Prism/FlowJo $\to$ PDF $\to$ Illustrator manual font-fixing loop. Turns the entire OpenScienceInfra BioSuite (`Voltomics`, `FlowCyto`, `SigCurve`, `ChromSmith`, `pStash`, `BondSmith`) into a single live reactive manuscript studio where journal presets enforce typography and statistical rigor automatically.
- **Crate & File Changes:**
  - **New crate `crates/figsmith-plot`** (pure Rust, MIT, `wasm32` compatible):
    - `data.rs`: Lightweight columnar `DataFrameLite` (typed `f64`/`f32`/`i32`/`Utf8`/dictionary columns) + pure-Rust CSV/TSV, Arrow IPC reader (`arrow-ipc` minimal pure-Rust or zero-dep IPC decoder), FCS 3.x parser, and Zarr/HDF5-lite slice loader for `.h5ad` (`obsm` + `obs` + single-gene sparse CSR column fetch).
    - `layout.rs`: Physical-mm gutter allocator coupled to `figsmith-core::spatial::TextMetrics` (`Arimo` + `STIX Two Math`), 1-2-5 Wilkinson ticks, cross-panel axis baseline alignment, and `rstar`-backed simulated-annealing label repeller (`repel.rs`).
    - `renderers/`: Modular deterministic renderers for Wave 1 (`ScatterEmbedding`, `SpatialMap`, `SuperPlot`, `DotPlot`, `Volcano`, `DoseResponse4pl`, `FlowDensity`, `Chromatogram`, `Heatmap`).
  - `crates/figsmith-core/src/schema.rs` & `biosuite.rs`: Add `SceneNode::DataBoundPlot(DataBoundPlotNode)`, `doc.scales: BTreeMap<Id, SharedScale>`, and `osi.dataset.*` loopback handoff schemas.
  - `crates/figsmith-core/src/auditor.rs`: Add `FIG-016`–`FIG-019` statistical integrity checks (pseudoreplication, MTC disclosure, zero-origin bars, data-digest staleness).
- **Dependency & Performance Budget:** Pure-Rust MIT crates only (zero C HDF5/Arrow bindings). Memory cap: streaming column-slice `.h5ad` read keeps peak RAM `< 64 MiB` for 500k-cell UMAP + 5 marker genes. Reflow on column-width resize `< 15 ms`.
- **Verification Gate:** End-to-end real-data test suite: (1) PBMC 3k + 100k `.h5ad` UMAP/DotPlot/Pseudobulk-Violin plate switched live between `nature-2col` and `science-1col` with `0` `FIG-001` violations and exact `7.0 pt` / `5.0 pt` Arimo text; (2) live push from `SigCurve` (`:47841`) & `FlowCyto` (`:47831`) updating multi-panel figures with verified SHA-256 `Evidence` history; (3) synthetic pseudoreplication trap caught deterministically by `FIG-016`.

---

### Blueprint #3: Unified Rust-First Display Pipeline + WebGPU Instanced/Tile Renderer

- **Why It Wins:** Eliminates the structural dual-engine parity debt (`apps/web/src/bio/primitives.ts` + `displayList.ts` vs `crates/figsmith-bio` + `figsmith-wasm/src/lower.rs`), lifts the `20,000`-node ceiling to **1,000,000+ instanced data points at 60–120 FPS**, and unlocks live GPU mesh gradients and zero-lag panning/zooming on massive spatial transcriptomics plates.
- **Crate & File Changes:**
  - `crates/figsmith-bio/src/svg_emit.rs` & `membrane.rs` / `nucleic.rs`: Promote rich fills (`RadialGradient`, `LinearGradient`, `ClipGroup`, `ShadowSpec`) and `RenderStyle::{Studio3D, EditorialFlat}` directly into Rust `figsmith-bio` so screen and print share **100.0% identical geometry and shading**—then deprecate & delete duplicate TS generators in `apps/web/src/bio/primitives.ts`.
  - `crates/figsmith-wasm/src/frame_bin.rs`: Binary SoA display-list encoder (`FSDL` v1 magic header + flat `f32` path/cubic buffers + `InstancedScatterBatch` descriptors + `rstar` dirty-rect diffing) exposed as zero-copy WASM memory slice.
  - `apps/web/src/render/WebGpuRenderer.ts` (with clean automatic fallback to upgraded `CanvasRenderer.ts` with cached `Path2D`s):
    - WGSL instanced SDF scatter + GPU float16 density-accumulation shader (`1M` cells in `< 2 ms`).
    - WGSL Coons/Freeform Oklab mesh-gradient fragment shader.
    - `256 × 256` tile-atlas LRU cache (`96 MiB` WebKit / `128 MiB` Chromium cap, monotonic `cacheEpoch` leak guard matching `SpriteCache.ts` `R-12`).
  - `crates/figsmith-export/src/hybrid_scatter.rs`: Automated hybrid 600-DPI clipped raster point-cloud + crisp vector axes/labels export path for PDF/SVG/Illustrator.
- **Dependency & Performance Budget:** Zero heavy JS WebGL frameworks (raw WebGPU API + ~900 lines of deterministic WGSL shaders). Target: `< 4 ms` frame time panning/zooming a 500k-cell spatial plate + 50 vector bio-primitives on Apple M3 Pro & integrated laptop GPUs; `0` leaked `GPUTexture`/`ImageBitmap` allocations over 1,000 invalidation cycles.
- **Verification Gate:** Visual pixel-diff parity check (`ΔE < 1.0`, `PSNR > 45 dB`) between WebGPU canvas, Canvas2D fallback, and Rust `resvg`/`krilla` PDF export across the full showcase corpus; Playwright 60 FPS soak test with 250k instanced points + memory ceiling check.

---

### Blueprint #4: Live Curve-Preserving Booleans + Variable-Width Strokes + `rstar` Obstacle-Avoiding Connectors

- **Why It Wins:** Kills the last three daily reasons researchers drop out of FigSmith into Adobe Illustrator: destructive polygonized Pathfinder ops, uniform robotic stroke weights, and manually dragging pathway arrows around boxes every time a layout shifts.
- **Crate & File Changes:**
  - **New crate `crates/figsmith-geom`** (pure Rust over `kurbo 0.13` + `rstar 0.14`):
    - `boolean.rs`: Monotone cubic subdivision, fat-line Bézier clipping intersection, planar DCEL half-edge arrangement, exact cubic cycle extraction (`Unite`, `Subtract`, `Intersect`, `Exclude`, `Divide`).
    - `width_profile.rs`: Fritsch–Carlson monotone spline width profiles + calligraphic nib offset + self-intersection trimming + `kurbo::fit_to_bezpath_opt` outline emission.
    - `routing.rs`: `rstar`-queried orthogonal visibility graph + A\* (`AutoOrthogonal`), global parallel-bus channel nudger, tangent-hull organic spline router (`AutoOrganic`), and crossing halo/bridge-hop generator.
  - `crates/figsmith-core/src/schema.rs` & `instances.rs`: Add `GroupNode.boolean_op`, `VectorPathNode.{width_profile, nib}`, `ConnectorNode.{route: AutoOrthogonal | AutoOrganic, clearance_mm, crossing_style}`, and wire live evaluation into `SceneGeometry` + `FIG-005` `FixAction::RerouteConnectors`.
  - `crates/figsmith-wasm/src/rpc.rs` & `apps/web/src/scene/compoundOps.ts`: Route all TS Pathfinder/Offset/Expand-Stroke operations through Rust `figsmith-geom` WASM bindings (retiring lossy `0.005 mm` TS polygonization).
- **Dependency & Performance Budget:** `0` new external crates (`kurbo 0.13` + `rstar 0.14` already in workspace!). Target: live boolean of two 32-anchor curved shapes `< 1.5 ms`; obstacle-avoiding routing of a 40-node / 60-connector signaling pathway `< 8 ms`.
- **Verification Gate:** Exact geometric invariant tests: (1) `Unite(Circle, Circle)` preserves true cubic curves (`<= 8` anchors instead of `400+` polyline vertices) with `< 0.002 mm` Hausdorff error; (2) 100-seed randomized pathway stress test confirming **0 obstacle intersections** across 1,000 auto-routed connectors and exact deterministic output across native + `wasm32`.

---

### Blueprint #5: Scientific Raster-to-Vector Bio-Tracer ("BioRender Escape Hatch") + Chromatin / Multibranch-RNA / Cell-Organelle Expansion Pack

- **Why It Wins:** Highest near-term user-acquisition wedge. Scientists won't abandon years of existing BioRender figures unless migration takes 3 seconds—and once inside FigSmith, **multibranch RNA, TAD/cohesin chromatin loops, and budding multi-compartment cells** prove instantaneously why parametric biology crushes static clip-art.
- **Crate & File Changes:**
  - **New crate `crates/figsmith-trace`** (pure Rust, zero C deps, runs inside existing `wasmWorker.ts`):
    - `quantize.rs`: Edge-preserving Kuwahara/bilateral filter + Oklab K-Means++ + Hungarian journal-palette slot snapping.
    - `topology.rs`: Crack-free planar region-adjacency graph + shared-arc cubic Bézier fitting (`kurbo`) + `PathAnchor.smooth` corner tagging.
    - `semantic.rs`: Circle-chain membrane detector, axis-line detector, and text-block detector for one-click `Arimo` live-text upgrade.
  - `crates/figsmith-bio/src/`:
    - Upgrade `nucleic.rs` $\to$ `nucleic_rna.rs` (NAView exact multibranch solver + pseudoknots + Leontis–Westhof glyphs + SHAPE reactivity).
    - Add `chromatin.rs` (Euler-elastica cohesin loop extrusion + nucleosome fiber + coordinate-locked Hi-C triangle dome).
    - Add `cell_organelle.rs` (mitochondrial cristae, concentric ER/Golgi, nuclear pores, topological $\tau \in [0, 1]$ vesicle budding/scission).
    - Add `phylo.rs` (Newick/NHX rectangular/circular/unrooted trees + tip tracks) as fast-follow `v0.5.0`.
  - `crates/figsmith-core/src/schema.rs`: Wire `ParametricRnaNode`, `ParametricChromatinNode`, `ParametricCellNode`, and `ParametricPhyloNode` into `SceneNode` + Motion Studio keyframe hooks (e.g., animating `extrusionProgress` and `buddingEvents[i].progress` from `0.0 → 1.0`!).
- **Dependency & Performance Budget:** `0` C dependencies; WASM delta `< +110 KB` gzipped. Target: trace a `1200 × 900` BioRender PNG into a crack-free, theme-harmonized editable FigSmith scene in `< 350 ms` inside the Web Worker; evaluate a 500-nt multibranch RNA or full multi-organelle budding cell in `< 10 ms`.
- **Verification Gate:** (1) Trace benchmark on 15 public CC-BY / synthetic pathway PNGs checking `0` inter-region white-gap pixels, `< 15%` anchor bloat vs hand-drawn reference, and `> 0.96` SSIM reconstruction; (2) RNA test suite on real Rfam tRNA, SAM-I riboswitch, and Cas9 sgRNA dot-brackets confirming `0` overlapping stems; (3) continuous `t ∈ [0, 1]` sweep of vesicle budding and cohesin loop extrusion confirming `0` self-intersecting lipid heads (`min_head_distance >= 2r - 1e-9`) across all 100 animation frames.

---

## 5. Recommended Sequenced Delivery Cadence

1. **Wave A (`v0.4.0` — Immediate Killer Differentiation & Engine Consolidation):**
   - Collapse TS/Rust bio-primitive parity into Rust `figsmith-bio` (Rich DisplayList).
   - Ship **Bet #1** (`ParametricProteinNode`: PDB/mmCIF/AlphaFold 3D-to-2D Ribbon & Goodsell Projector).
   - Ship **Bet #4** (`figsmith-geom`: curve-preserving live booleans, variable-width strokes, `rstar` obstacle-avoiding connectors).
   - Ship **Bet #5a** (`figsmith-trace` BioRender-PNG-to-vector tracer + multibranch `ParametricRnaNode` + `ParametricChromatinNode`).
2. **Wave B (`v0.4.5` — Massive-Scale Graphics Engine):**
   - Ship **Bet #3** (Zero-copy binary SoA `FSDL` + WebGPU instanced/tile renderer supporting 1M+ scatter points + native Coons/Freeform mesh gradients + PDF Type 6/7 mesh export + Voronoi stippling).
3. **Wave C (`v0.5.0` — Reactive BioSuite Data-Driven Publication Platform):**
   - Ship **Bet #2** (`crates/figsmith-plot`, `DataBoundPlotNode`, `doc.scales`, native `.h5ad`/FCS/CSV/PDB/Newick + live `Voltomics`/`FlowCyto`/`SigCurve`/`ChromSmith`/`pStash`/`BondSmith` bindings, and Reviewer #2 `FIG-016`–`FIG-019` statistical preflight).
   - Ship **Bet #5b** (`ParametricCellNode`, `ParametricPhyloNode`, `ParametricMicrofluidicNode`, `ParametricNeuronNode`, `ParametricGenomicLocusNode`, `ParametricTissueNode`).

Together, these upgrades transform FigSmith from an open-source vector alternative into the **first computational-biology-native graphics engine**: one where molecules rotate in 3D as crisp vectors, biological membranes bud topologically, million-cell spatial omics datasets reflow cleanly to *Nature*/*Science*/*Cell* millimeter typography, and Reviewer #2 audits both visual craft and statistical validity before a figure ever leaves the researcher's machine.
