# FigSmith Phase-0 Dossier 01: Incumbent Teardown, Product Vision & Go-to-Market Strategy

> **Instrument:** **FigSmith** — 5th Open-Source Instrument in the **Bio for Humanity** Suite (`bioforhumanity.com`), joining [`pStash`](https://github.com/jameshyojaelee/pStash) (plasmids & cloning), [`FlowCyto`](https://github.com/jameshyojaelee/FlowCyto) (cytometry), [`SigCurve`](https://github.com/jameshyojaelee/SigCurve) (biostatistics & graphing), and [`Pixelogy`](https://github.com/jameshyojaelee/Pixelogy) (bio-imaging & integrity).  
> **License Firewall:** **100% MIT** codebase · **0% GPL / LGPL / AGPL / CC-BY-NC / CC-BY-SA / Commons Clause** across code, crates, fonts, and bundled/indexed artwork (**CC0 / Public Domain / CC-BY-4.0 / MIT / Apache-2.0 / BSD only**).  
> **Scope:** Live 2025–2026 competitive teardown, "10x better than BioRender" product architecture & vision, personas, Day-1 adoption wedges, phased V1/V2/V3 roadmap, explicit anti-goals, and adversarial risk register.

---

## Executive Summary

Scientific figure creation in 2026 is trapped in a **three-way market failure**:

1. **BioRender** owns biological schematics by making PhD students feel like illustrators in 20 minutes — but locks labs into escalating subscriptions ($420/yr academic individual, ~$1,188+/yr lab bundles, extra AI add-on fees), holds figure revisions hostage across peer-review cycles if a subscription lapses, blocks native editable SVG/EPS export, traps open-access CC-BY 4.0 papers in a proprietary citation loophole, and forces pre-publication IP into a laggy browser cloud.
2. **Generic vector suites** — **Adobe Illustrator** ($264/yr+ with punitive cancellation fees and zero Linux support), **Affinity by Canva** (unified free desktop app launched October 2025, but tethered to mandatory Canva logins, launch telemetry, AI-terms distrust, proprietary `.af` binaries, and zero Linux support), **Inkscape** (GPL, clunky macOS UX & print preflight), and **Graphite** (promising Rust procedural alpha) — understand bezier paths, not biology, millimeter journal plates, or live experimental data. Meanwhile, the viral 2026 **ArtCraft / VectorCraft** (`storytold`) Rust wave proved massive appetite for fast native + MCP-enabled vector tools while demonstrating how "vibe-coded slopware" sprawl destroys engineering trust.
3. **Generative raster AI diagrammers** (**PaperBanana / Nano-Banana-Pro**, raw text-to-image tools, and thin SaaS wrappers) produce flashy first impressions that collapse at manuscript submission: uneditable flat pixels ("Malicious Tetris" when fixing a single gene typo), subtle signaling/anatomical hallucinations, and direct collision with **Nature**, **Science**, and **Cell Press** bans/restrictions on generative AI artwork.

**FigSmith's thesis:** Do *not* build another generic vector clone or another hallucinating raster image generator. Build the **local-first, Git-diffable, live-linked scientific illustration and multi-panel manuscript plate instrument** — unifying **BioRender's zero-learning-curve biological ergonomics**, **Illustrator's millimeter/Type-42 vector rigor**, **native live links to `pStash`, `FlowCyto`, `SigCurve`, `Pixelogy`, and R/Python plots**, and **MCP-driven vetted-vector AI composition** (zero pixel hallucination, 100% publisher-compliant).

---

## 1. Incumbent UX & Business-Model Teardown (2025–2026 Market Reality)

### 1.1 Comparative Competitive Matrix

| Platform | 2025–2026 Pricing & Model | License / Privacy Posture | True Editable Vector Export (SVG / Type-42 PDF) | Native OS Coverage | Biological Primitives & Journal Guardrails | Live Data / Multi-Panel Link | AI Approach & Journal Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BioRender** (+ Leo AI) | Free (3–5 figs, watermarked, **no pub rights**); Academic Indiv ~$35/mo annual ($39/mo); Lab ~$99–$129/mo (5 seats); Industry ~$95–$115/mo; Leo AI +$4+/mo + credits | Proprietary cloud SaaS; CC-BY 4.0 "caption-link trap"; rights tied to active plan at export | **No native SVG/EPS** on standard tiers; PDF often wraps rasterized icons/brushes | Browser only (+ PowerPoint add-in) | **Best-in-class** (50k+ icons, 5k+ templates, curved membranes/DNA, connectors) | BioRender Graphing only (walled garden); no Flow/Blot/Plasmid links | **Leo AI**: editable BioRender icons, but slow multi-step Q&A, credit-metered, object bloat, locked exports |
| **Adobe Illustrator** | ~$22.99/mo annual ($263.88/yr) or ~$31.49–34.49/mo; Student CC Pro $19.99→$39.99/mo; 50% early-cancel penalty | Proprietary cloud-licensed desktop; Creative Cloud daemon | **Gold standard** (AI, EPS, SVG, Type-42 PDF, CMYK) | macOS, Windows (**No Linux**) | None (generic design tool; scaling warps 7 pt fonts) | Static linked PDFs only (manual re-export/re-crop; fragile scripts) | Firefly vector gen (generic art; non-scientific; publisher disclosure risk) |
| **Affinity (by Canva)** *(Oct 2025 unified relaunch)* | **Free for individuals** (Pixel + Vector + Layout Studios in one app); paid Canva Pro/Enterprise for Canva AI Studio | Proprietary binary `.af`; **mandatory Canva login**, telemetry pings, opt-in AI terms backlash | Good SVG/PDF/EPS (some scientific PDF import quirks vs Illustrator) | macOS, Windows, iPad (**No Linux**) | None (generic print/design suite) | Static linked files; no scientific data or CLI/MCP | Paid Canva AI Studio (raster/gen-fill; publisher risk) |
| **Inkscape** | $0 Free | **GPLv2+** (copyleft); local-first | Native SVG; PDF/EPS ok, weak CMYK & Matplotlib clip-mask quirks | Linux, Windows, macOS (clunky GTK feel on Mac) | None built-in (community Bioicons extension only; mismatched styles) | None | None native |
| **Graphite** (`GraphiteEditor/Graphite`) | $0 Free | Dual **MIT / Apache-2.0**; local-first | SVG, PNG, JPG (alpha; PDF/print maturing) | Web (Rust/WASM) + native Desktop (Win/Mac/Linux) | None (generic procedural node-graph 2D editor) | Procedural nodes, no bio-suite links | None native |
| **ArtCraft / VectorCraft** (`storytold`) | $0 Open-source code + cloud compute marketing funnel | MIT/Apache-2.0 code + proprietary `LICENSE-brand.txt` | SVG/vector (rapidly evolving; uneven edge-case parity) | Desktop + Web (Rust/WASM) | None (generic Illustrator clone) | None | Native **MCP server** for live agent vector drawing |
| **PaperBanana / Nano-Banana-Pro** | API / research / SaaS credits | Cloud VLM + raster image generation | **Raster pixels** (or Python plots); post-hoc vectorization breaks editing | Cloud / Python pipeline | Implicit style prompt (NeurIPS/ML focus; poor wet-lab precision) | None (generates synthetic pixels from text) | 5-agent loop; **conflicts with Nature/Science/Cell gen-AI artwork bans** |
| **DrawPlotia** (`GPTchatly/DrawPlotia`) | $0 Free | **Apache-2.0** code (mixed asset notices); browser local-first (IndexedDB) | SVG / raster (Fabric.js web canvas ceiling) | Browser only (no native desktop/HPC CLI) | Open icons (Bioicons/NIH/Servier — unharmonized) + basic CSV plots | Built-in CSV plot only; no Flow/Blot/Plasmid links | Limited |
| **FigSmith (Target)** | **$0 Free Forever** | **100% MIT** code; **CC0 / CC-BY-4.0** art only; **zero accounts, zero telemetry, air-gap ready** | **True unflattened SVG, Type-42 Vector PDF 1.4, EPS, Editable PPTX, 600 DPI TIFF/PNG** | **macOS (Universal), Windows, Linux (`.deb`/`.AppImage`/`.rpm`), Web Studio, CLI** | **Parametric bio-brushes, Style Harmonizer, Nature/Cell/Science mm grids & Reviewer #2 Preflight** | **Live loopback bridges** (`pStash`, `FlowCyto`, `SigCurve`, `Pixelogy`) + R/Python file watchers | **Vetted-Vector MCP Studio** (zero synthetic pixels; human-in-the-loop proposals; 100% journal-safe) |

---

### 1.2 BioRender Deep Teardown: Exact Pain Points vs. Genuine Excellence

#### A. Structural & Business-Model Pain Points (Why Scientists Want Out)

1. **Escalating Subscription Creep & Author-Order Traps:**
   - **Free / Basic Tier:** Capped at ~3–5 figures, low-resolution watermarked exports, and **explicitly prohibited from publication or commercial use**.
   - **Academic Individual (~$35/mo billed annually = $420/yr; ~$39/mo monthly):** Unlocks high-res export and Publication Licenses, *but* traditionally restricts individual publication licensing to **first, co-first, or last authors**. Middle authors, core facility staff, or postdocs contributing a panel to a collaborative paper are pushed onto multi-seat **Academic Lab** plans (~$99/mo annual for a 5-seat base bundle = **$1,188+/yr**, or ~$119–$129/mo monthly, scaling higher with additional seats).
   - **Industry Tiers:** Starting at ~$95–$115/mo ($1,140+/yr) per individual seat and thousands annually for biotech teams.
   - **Auto-Renewal & Refund Friction:** Recurrent complaints across `r/labrats` and `r/bioinformatics` highlight researchers forgetting to cancel rushed grant-deadline trials, getting charged annual renewals, and hitting strict single-billing-cycle refund ceilings.

2. **The "Hostage Figure" Peer-Review Lapse Trap:**
   - BioRender's licensing rule ties publication rights strictly to account status **at the moment of export**. While an already-exported figure + archived Publication License PDF remains valid if a subscription later ends, reality in academic publishing is **Revise & Resubmit (R0 → R1 → R2)** spanning 6–18 months.
   - If a PhD student graduates, switches institutions, or a lab's grant lapses between submission and Reviewer #2 requesting a single renamed label or shifted pathway arrow, the figure reverts to **"Preview Only"** — legally blocking re-export until the lab pays again. Scientists cannot take their editable source file offline.

3. **The CC-BY 4.0 Open-Access Legal Limbo ("Pseudo-Open-Access"):**
   - Funders (NIH, Wellcome, Plan S) and open-access journals (*Nature Communications*, *eLife*, *PLOS*, *Cell Reports*) mandate **CC-BY 4.0**, which legally grants any reader the right to copy, extract, adapt, and remix published material for *any* purpose (including commercial) with attribution.
   - BioRender's entire valuation rests on preventing third parties from extracting and reusing its proprietary icons. Even after BioRender updated its policy to waive per-article OA surcharges for paid Academic plans, the compromise requires embedding a **proprietary BioRender Publication License URL** in the caption. Readers who click that URL to reuse or adapt the figure under CC-BY 4.0 are funneled back into BioRender's ecosystem (requesting permission and needing a paid BioRender seat to modify). Open-science legal analysts and the Bioicons community have widely documented this unresolved contradiction.

4. **No Native Editable Vector Export (SVG / EPS) & Rasterized PDFs:**
   - Standard Academic Individual and Lab plans **do not offer direct `.svg` or `.eps` export**.
   - Even Premium `.pdf` exports frequently flatten complex gradients, textured icons, curved membranes, and DNA brushes into embedded raster bitmaps. Zooming in for a conference poster reveals pixelation; opening the PDF in Illustrator yields uneditable bitmap masks instead of clean vector paths, forcing researchers to either export bloated 5000px PNGs or redraw arrows and labels from scratch in Illustrator.

5. **Browser-Canvas Sluggishness, Cloud IP Exposure & "BioRender Clipart Fatigue":**
   - Large multi-panel canvases (>70–100 objects) bog down inside browser tabs; there is **no offline or air-gapped desktop mode** for unpublished drug targets, pre-IND clinical figures, or patent filings.
   - Peer reviewers increasingly joke about and critique the ubiquitous **"BioRender clipart look"** — identical pastel cells and stock arrows copy-pasted across thousands of papers, eroding visual distinction.

6. **BioRender Leo AI Limitations (2025–2026):**
   - **Double-dip monetization:** Requires a paid BioRender tier *plus* a separate **AI Add-On** (starting ~$4/mo academic, higher in industry) with metered AI credits burned during iterative sketches.
   - **Slow time-to-first-draft:** Forces a multi-step wizard (prompt → clarifying questions → wireframe sketch → color draft → editable canvas).
   - **Object sprawl & biological auditing:** Complex mechanisms frequently explode past 70–80 ungrouped canvas objects, making manual cleanup tedious when Leo misplaces an intermediate signaling step or reverses a pathway polarity.
   - **Inherited lock-in:** Outputs remain trapped inside BioRender's non-SVG, subscription-gated export wall.

#### B. What BioRender Gets *Genuinely Right* (Non-Negotiable Bar for FigSmith)

Dismissing BioRender as "just paywalled clipart" is a fatal strategic error. BioRender captured millions of biologists because it solved **five deeply real UX problems** that every generic vector tool ignored:

1. **Visual Cohesion Out of the Box:** Every BioRender icon shares calibrated stroke weights, consistent perspective/lighting, soft depth cues, and harmonious biological palettes. A first-year PhD student with zero design training produces a journal-presentable schematic in 20 minutes — whereas pulling random SVGs off the web produces an ugly "Frankenstein collage."
2. **Parametric Biological Brushes:** Drawing a curved phospholipid bilayer, circular bacterial membrane, double-helix DNA strand, or peptide chain by hand in Illustrator takes hours. BioRender's bendable membrane/DNA/vessel brushes turn a 2-hour torture session into a 5-second spline drag.
3. **Magnetic Snapping & Sticky Pathway Connectors:** Curved activation arrows, inhibition T-bars, and translocation arcs snap cleanly to objects and bend smoothly around labels.
4. **Curated Color Presets (Not Raw Color Wheels):** Clicking an icon offers 6–8 pre-tested biological color variants (e.g., T-cell teal, B-cell indigo, macrophage amber) rather than forcing scientists to manually restyle 47 nested SVG sub-paths.
5. **Fast Synonym Search, Starting Templates & PowerPoint Sync:** Searching `"CAR-T"`, `"CRISPR"`, or `"Western blot"` surfaces relevant templates immediately, eliminating blank-canvas anxiety, while the PowerPoint add-in bridges manuscripts to lab-meeting slides.

> **Design Rule for FigSmith:** We must match or surpass all five of BioRender's genuine strengths *structurally* (via parametric geometry + our Unified Vector Style Harmonizer), while obliterating every single one of its paywall, format, privacy, and data-link defects.

---

### 1.3 Generic Vector Editors & Open Challengers Teardown

#### Adobe Illustrator — Why It Survives, and Why Bench Biologists Resent It
- **Pricing & Lock-in (2025–2026):** Single-app Illustrator costs **$22.99/mo** on an annual commitment ($263.88/yr) or **$31.49–$34.49/mo** month-to-month, with a notorious **50% early-termination penalty** after 14 days. Students cannot buy discounted single-app Illustrator; they are funneled into **Creative Cloud Pro for Students** ($19.99/mo Year 1 → **$39.99/mo** Year 2). Zero native Linux support.
- **Why labs still suffer through it:** Journals (*Nature*, *Cell*, *Science*) demand exact millimeter artboards, vector PDF/EPS/AI files, and **Type-42 editable Helvetica/Arial fonts** (as documented right in our own lab guidelines at [`publication_theme_guidelines.md`](file:///Users/hyojaelee/Projects/publication_theme_guidelines.md)).
- **Why it fails bench biologists:**
  - *Font-scaling catastrophe:* Drag-resizing an imported `ggplot2`/`matplotlib`/Prism plot silently scales 7 pt tick labels into illegible 3.8 pt text (or inconsistent 6.1 pt vs 8.4 pt across panels).
  - *Zero data live-linking:* When Reviewer #2 asks to exclude a contaminated well or adjust a FlowJo gate, the scientist re-runs R/Prism/FlowJo, re-exports PDF, re-imports into Illustrator, ungroups nested clipping masks, re-crops, re-aligns, and re-applies panel letters — losing hours per revision.
  - *Fragile automation:* Even technical labs resort to macOS-only AppleScript + ExtendScript hacks (cf. local [`illustrator-mcp-server`](file:///Users/hyojaelee/Projects/illustrator-mcp-server/README.md)) because Illustrator lacks a clean, cross-platform semantic scene API.

#### Affinity by Canva (Unified Free App — Late October 2025 Shockwave)
- **What changed:** In late October 2025, Canva merged Affinity Designer, Photo, and Publisher into a single unified **Affinity** app (`.af` file format with Pixel, Vector, and Layout Studios) and made the entire pro manual toolset **100% free for individuals** on macOS, Windows, and iPadOS, monetizing via paid **Canva AI Studio** (Canva Pro/Teams/Enterprise).
- **Why Affinity does NOT solve scientific figures (and triggered backlash):**
  1. *Mandatory Canva account + telemetry + AI-policy anxiety:* Users must log into a Canva account; network audits noted telemetry/error beacons (e.g., Sentry) on launch, and community backlash on Reddit/HN targeted opt-in-by-default AI improvement settings inside linked Canva profiles — a non-starter for air-gapped biotech/pharma and privacy-strict labs.
  2. *Zero Linux support:* Completely abandons Linux computational biologists and bioinformatics workstations.
  3. *Opaque binary `.af` format & zero automation:* Cannot be Git-diffed, scripted in Snakemake/Nextflow, or driven via MCP.
  4. *Zero scientific semantics:* No biological icons, no phospholipid/DNA brushes, no *Nature/Cell/Science* typography locks, and no live links to cytometry/biostats/microscopy tools.
- **Strategic Implication for FigSmith:** Affinity killed the rationale for building "another free generic vector editor." FigSmith must never compete on generic graphic-design features; it wins as a **purpose-built scientific figure engineering workbench**.

#### Inkscape & Graphite (`GraphiteEditor/Graphite`)
- **Inkscape (GPLv2+):** The Linux open-source stalwart, natively SVG, $0. Fails mainstream wet-lab adoption due to sluggish macOS UX, fragile Matplotlib/R PDF clipping-mask imports, weak CMYK print preflight, zero bio-brushes, and unharmonized icon extensions. *(Also GPLv2+ — strictly excluded from our MIT architecture.)*
- **Graphite (MIT / Apache-2.0, Rust + WASM/Desktop):** Proves a **pure-Rust + WebAssembly 2D vector engine** runs smoothly across browser and native desktop. Its non-destructive procedural node graph ("Blender of 2D") is architecturally inspiring, *but* remains alpha-stage for publishing and exposes a node-graph UX far too technical for wet-lab biologists. **Key lesson for FigSmith:** Adopt Graphite's *internal* procedural/non-destructive geometry model for membranes, DNA, and connectors, while keeping the *user-facing UX* as effortless as BioRender's 3-slider inspector!

#### ArtCraft / VectorCraft (`storytold` — 2026 Viral Case Study)
In 2026, the `storytold` GitHub organization triggered a firestorm by releasing an AI-built pure-Rust creative suite — **PhotoCraft (~85k stars)** and **VectorCraft (~13k stars)** (dual MIT/Apache-2.0 code + proprietary `LICENSE-brand.txt`) — alongside video/CAD clones.

| What FigSmith Should **COPY** from VectorCraft | What FigSmith Must **STRICTLY AVOID** ("Slopware Backlash") |
| :--- | :--- |
| **Pure-Rust + WASM speed:** Effortless rendering of thousands of vector primitives across native Desktop & Browser, demolishing laggy JS web canvases. | **Multi-app hype sprawl past 40% parity:** Launching flashy clones where core reliability (undo/redo, save integrity, PDF export fidelity) crumbles under real files. |
| **First-class MCP server:** Exposing live vector creation/manipulation to AI agents proved massive organic excitement from technical users. | **Opaque vibe-coded debt & star-funnel distrust:** Hacker News and developer forums banned unvetted AI clones over security/supply-chain fears and unmaintainable architecture. |
| **Aggressive real-world corpus fuzzing:** Independent audits praised VectorCraft's automated crash-testing against thousands of real files — *this* matches Bio for Humanity's existing benchmark ethos (`Pixelogy`: 1,170 real runs; `SigCurve`: 26,262 public checks + 37,734 R/SciPy oracle checks). | **Split proprietary brand-license traps (`LICENSE-brand.txt`):** FigSmith stays cleanly **100% MIT** with transparent `NOTICE` records, human-architected module boundaries, strict `cargo-deny` audits, and verifiable public test suites. |

---

### 1.4 AI Scientific Figure Generators (2025–2026): Why Raster Fails & Vector MCP Wins

#### The 2025–2026 Wave: PaperBanana, Nano-Banana-Pro, SciFig & DrawPlotia
- **PaperBanana (early 2026, Google Research / arXiv / ICML 2026)** & **Nano-Banana-Pro**: Uses a 5-agent pipeline (*Retriever → Planner → Stylist → Visualizer → Critic*) benchmarked on **PaperBananaBench** (292 NeurIPS-style methodology cases). Even with multi-turn visual critique, its Visualizer outputs **flat raster pixels** via Nano-Banana-Pro (falling back to executable Python/Matplotlib code specifically because image models hallucinate quantitative charts!).
- **SciFig (`scifig.ai` / academic multi-agent XML framework):** Moves toward structured editable layouts (SVG/PPTX export), proving strong researcher demand for *editable* AI drafts, but remains a closed SaaS/academic prototype disconnected from wet-lab data instruments and native local workflows.
- **DrawPlotia (`GPTchatly/DrawPlotia`, Apache-2.0, formerly OpenBRender / OpenBioFigure):** Admirable local-first browser editor (IndexedDB, Fabric.js SVG editing, open icons from Bioicons/NIH/Servier, basic CSV plotting with ANOVA). However, it hits Fabric.js performance/export ceilings, lacks visual cohesion across heterogeneous open icons, has no native desktop/macOS polish, no live BioSuite bridges, and no Git semantic diffing or MCP studio.

#### The 4 Fatal Flaws of Raster AI Figure Generators in Biology
1. **"Malicious Tetris" Uneditability:** Reviewers *always* request surgical edits ("change `WT` to `Control`", "swap the order of Panel B and C", "show MAPK upstream of ERK"). Flat PNGs or auto-traced bezier soup cannot be edited without corrupting typography and alignment — forcing scientists to redraw the whole figure from scratch.
2. **Subtle Scientific Hallucinations:** Diffusion/image models optimize for visual plausibility, not biological truth. They routinely hallucinate extra transmembrane helices, invert activation vs. inhibition arrows, misspell subscripts (`H2O2`, `IFN-γ`, `Ca²⁺`), or draw anatomically nonsensical organelles that pass casual glance and embarrass authors in peer review.
3. **Direct Collision with *Nature*, *Science*, and *Cell Press* AI Policies (2025–2026):**
   - **Primary data:** Strictly prohibited across all major publishers (generating/altering blots, gels, microscopy, or clinical plots = scientific misconduct).
   - ***Nature* (Springer Nature):** Prohibits generative AI-created illustrations, photos, and videos (except when AI generation itself is the subject of the paper) due to provenance, verification, and copyright risks.
   - ***Science* (AAAS) & *Cell Press*:** Conceptual/explanatory generative AI artwork is not permitted without explicit prior editorial permission, mandatory Methods/Acknowledgements disclosure, and full author legal accountability.
4. **Data vs. Illustration Confusion:** Scientists need quantitative plots grounded in deterministic raw data (`SigCurve`, `FlowCyto`, `Pixelogy`, R/Python) seamlessly composed *next to* vector schematics — never hallucinated charts.

#### FigSmith's Category Flip: Vetted-Icon Vector Composition Over MCP

```mermaid
flowchart LR
    subgraph Bad["Raster AI Generators (PaperBanana / Nano-Banana)"]
        P1["Text Prompt"] --> V1["Diffusion / Pixel Model"] --> R1["Flat Raster PNG"]
        R1 --> F1["Uneditable + Hallucinated Bio + Banned by Nature/Science"]
    end

    subgraph Good["FigSmith Vetted-Vector MCP Paradigm"]
        P2["Scientist + Personal AI\n(Claude / Codex / Gemini / Local Ollama)"] --> MCP["figsmith-mcp\n(3-Tier Air-Gapped Privacy Shield)"]
        MCP --> ONT["Audited CC0 / CC-BY-4.0\nBiological Symbol Ontology"]
        MCP --> BRUSH["Parametric Rust Bio-Brushes\n(Membranes, DNA, Pathways)"]
        MCP --> LIVE["Live BioSuite & R/Python\nPrimary Data Panels"]
        ONT --> SG[".figsmith Canonical JSON\nScene Graph (status: proposed)"]
        BRUSH --> SG
        LIVE --> SG
        SG --> H["Human Scientist Review & Polish\n(100% Editable Vector SVG / Type-42 PDF)"]
    end
```

In FigSmith, AI agents **never synthesize pixels**. Instead, your existing AI subscription (Claude Code/Desktop, Codex, Gemini/Antigravity, ChatGPT, or offline Ollama — zero extra BioRender-style AI add-on fee!) calls typed MCP tools to assemble **100% editable, deterministic vector scene graphs** from **human-vetted CC0/CC-BY-4.0 biological icons, mathematically exact parametric bio-brushes, and verified primary data panels**. Every AI action lands as a reviewable diff (`status: "proposed"`), preserves crisp Type-42 typography, carries a full open-license provenance trail, and stays **100% compliant with *Nature*, *Science*, and *Cell Press* policies**.

---

## 2. Ambitious "10x Better Than BioRender" Product Vision

FigSmith will not win by cloning 80% of BioRender for $0. It wins by delivering **five structural superpowers that BioRender, Illustrator, Affinity, and raster AI tools structurally cannot copy.**

### 2.1 Moat 1 — Live-Linked Bio for Humanity Manuscript Assembly ("Zero Re-Layout on Revise & Resubmit")

BioRender lives in an isolated browser silo; Illustrator links dead static PDFs. FigSmith is the **5th and capstone instrument** of the **Bio for Humanity** suite, occupying loopback bridge port **`:47861`** (HTTP MCP **`:47862`**, runtime manifest `~/.figsmith/desktop-runtime.json`, inbox `~/.figsmith/inbox/`), completing a seamless local-first scientific pipeline:

```mermaid
flowchart TD
    PS["pStash (:47821)\n.pstash.json\nPlasmid Maps, CRISPR, Gels"] -->|"Vector SVG + Sequence Metadata"| FS
    FC["FlowCyto (:47831)\n.flowcyto.json\nBiaxial Gates, UMAP, % Stats"] -->|"Live Vector Plots + Gate SHA"| FS
    SC["SigCurve (:47841)\n.sigcurve.json\nSuperPlots, 4PL/5PL, KM, Brackets"] -->|"Live Vector Charts + p-Values"| FS
    PX["Pixelogy (:47851)\n.pixelogy.recipe.json\nBlots, Confocal, IHC + Integrity QC"] -->|"Calibrated 300-600 DPI Crops\n+ Scale Bars + Uncropped Source Pack"| FS
    EXT["R (ggplot2) / Python (matplotlib)\nLocal File Watcher + Sidecar SHA"] -->|"Vector PDF / SVG Panels"| FS

    FS["FigSmith (:47861)\n.figsmith Canonical Scene Graph\nPhysical mm Grid + Locked 6-7pt Type + Semantic Schematics"]
    FS -->|"1-Click Double-Click Round-Trip"| PS
    FS -->|"1-Click Double-Click Round-Trip"| FC
    FS -->|"1-Click Double-Click Round-Trip"| SC
    FS -->|"1-Click Integrity Scan + Edit"| PX
    FS --> OUT["Publication Bundle:\nNature/Cell/Science Type-42 PDF, SVG, EPS, PPTX\n+ Uncropped Source Data ZIP + CC-BY Attribution Sheet"]
```

**What this enables that feels like sci-fi to every wet-lab and computational biologist:**
- **Update Data Once → Manuscript Plate Auto-Updates:** Shift a CD8⁺ polygon gate in `FlowCyto`, re-fit a 4PL IC50 curve with a new replicate in `SigCurve`, adjust confocal brightness/LUT (without altering raw quantification) in `Pixelogy`, edit a promoter in `pStash`, or re-run `Rscript fig1.R` → FigSmith detects the update over localhost WebSocket / file watch and refreshes the exact panel in-place in `<200 ms`, **preserving every callout arrow, panel letter (`a, b, c`), highlight box, and millimeter grid alignment**.
- **Locked Physical Typography Engine (Solving Illustrator's #1 Nightmare):** Every manuscript plate is authored in **true physical millimeters** matching real publisher specifications:
  - ***Nature*:** Single-col `89 mm` · 1.5-col `120–136 mm` · Double-col `183 mm` (max height `247 mm`) · Body `5–7 pt` · Panel labels `8 pt bold lowercase (a, b, c)`.
  - ***Cell* (Cell Press):** Single-col `85 mm` · 1.5-col `114 mm` · Double-col `174 mm` · Body `6–8 pt` · Panel labels `uppercase bold (A, B, C)`.
  - ***Science* (AAAS):** Single-col `57 mm` · 1.5-col `121 mm` · Full 3-col `184 mm` · Body `~7 pt` (strictly `≥ 5 pt`) · Panel labels `uppercase bold (A, B, C)`.
  - When a linked BioSuite panel is resized from 1-column to 1.5-column (or swapped from *Nature* to *Cell* preset during resubmission!), FigSmith re-requests or re-flows the panel's vector typography at **locked 6–7 pt physical print size** instead of naively stretching/shrinking text!
- **1-Click "Round-Trip Edit in Source App":** Double-click any linked `SigCurve` plot, `FlowCyto` gate, `Pixelogy` blot, or `pStash` plasmid directly on the FigSmith canvas to jump straight into the source instrument at that exact view.
- **1-Click Submission & Source Data Packager:** Exports the submission-ready vector PDF/SVG/TIFF *plus* an automatically assembled `Figure_1_Source_Data.zip` pulling uncropped raw blots (with PLOS `"X"`/splice markers) from `Pixelogy`, raw replicate tables from `SigCurve`, gating provenance JSON from `FlowCyto`, plasmid `.gb` sequences from `pStash`, and FigSmith's auto-generated CC-BY-4.0 attribution block.
- **Offline-Safe Hybrid Linking:** Every linked panel stores **both** a cached vector/high-res snapshot *and* its relative source URI + SHA-256 digest inside the `.figsmith` package/JSON — so emailing a `.figsmith` file to a co-author on another OS renders 100% identically even without the source files present, and gracefully marks links as *"Snapshot Cached (Click to Relink)"* rather than displaying broken red boxes!

---

### 2.2 Moat 2 — Git-Friendly Diffable `.figsmith` Format & 1-Click "Reviewer Response Diff" (R0 → R1)

BioRender files are trapped in proprietary cloud databases; Illustrator `.ai` and Affinity `.af` files are opaque multi-megabyte binaries that make Git useless.

- **Canonical Human-Readable `.figsmith` Scene Graph:** Deterministic, sorted-key JSON with stable semantic node IDs (`"id": "panel_b_ic50"`, `"id": "receptor_pd1_01"`, `"id": "conn_tcr_zap70"`), physical millimeter coordinates rounded cleanly, shared style-token references, and SHA-256 content-addressed external asset references. Changing one arrow label produces a **3-line readable Git diff**, never a 50,000-line binary blob.
- **Suite-Standard Git Semantic Diff Driver:** `figsmith git-init .` (matching `pStash` and `FlowCyto`) configures `.gitattributes` so `git diff` prints clean biological summaries (`Panel B: linked SigCurve hash updated; Node 'IL-6': label changed 'IL6' -> 'IL-6'; Added connector 'IL-6 --activates--> STAT3'`).
- **1-Click "Reviewer Response Visual Diff" (R0 vs. R1):**
  - Open any two `.figsmith` revisions (or select two Git commits: `submitted-R0` vs. `revised-R1`).
  - FigSmith generates a **Visual Delta Overlay** (green = added elements/panels, amber = modified labels/data links, red ghost = removed) AND exports a **1-Click Reviewer Response Diff Sheet (PDF/PNG + Markdown changelog)** ready to paste straight into the Point-by-Point Response to Reviewers!
  - Even tracks *upstream data changes*: *"Panel C (`FlowCyto`) updated: Lymphocyte parent gate unchanged; CD8⁺PD-1⁺ gate refined (n=6 → n=8 donors, SHA `9e41c...`)."*

---

### 2.3 Moat 3 — Semantic Biology Canvas, Parametric Bio-Geometry & Unified Style Engine

1. **Parametric Bio-Brushes (Graphite Procedural Math Behind BioRender-Simple Controls):**
   - **Membrane & Bilayer Brush:** Draw any open curve or closed loop (plasma membrane, curved endosome, budding vesicle, nuclear envelope with nuclear pore complexes, Gram-negative dual membrane, mitochondrial inner cristae). Exposed controls: 3 intuitive sliders (*lipid scale*, *bilayer style: flat/detailed/minimal*, *leaflet tint*).
   - **Smart Membrane-Receptor Docking:** Drag any transmembrane receptor, GPCR, ion channel, or pore onto a parametric bilayer → it **automatically aligns normal to the membrane tangent, cleanly parts/masks the underlying lipid heads, and moves/rotates smoothly if you later reshape the membrane curve!**
   - **Nucleic Acid & Chromatin Brush:** Parametric B-DNA double helix (tunable base-pair pitch, major/minor groove coloring, highlighted sequence spans), ssRNA stem-loops, CRISPR-Cas9 R-loop with customizable protospacer/PAM callout, chromatin/nucleosomes, and circular plasmid arcs (optionally driven by real bp coordinates from `pStash`!).
   - **Polypeptide & Protein Domain Track:** Instant publication-style linear domain architecture diagrams (N-term → C-term scale in amino acids, colored Pfam/UniProt-style rounded domain boxes, catalytic site triangles, and phosphorylation/ubiquitination/acetylation PTM lollipops!).
   - **Vessel, ECM & Tissue-Layer Brushes:** Capillary lumens, collagen fibers, epithelial tight-junction sheets.

2. **Unified Vector Style Engine ("The Anti-Frankenstein Harmonizer"):**
   - The historic reason open-source icon libraries (NIH BioArt, Servier Medical Art, Bioicons, SciDraw) lost to BioRender is **aesthetic incoherence** — placing a flat-line Bioicons antibody next to a heavily shaded Servier macrophage looks amateurish.
   - FigSmith normalizes icons on ingestion and at render time through **Semantic Style Tokens** (`--bio-stroke-primary`, `--bio-fill-base`, `--bio-fill-highlight`, `--bio-shadow-mode`), allowing 1-click switching of an *entire figure* between cohesive journal aesthetics:
     - *Nature Clean Flat* (crisp thin strokes, desaturated publication pastels)
     - *Cell Modern Depth* (soft subtle gradients, crisp silhouette contrast)
     - *Science Crisp Line-Art* (high-contrast editorial vector)
     - *Monochrome Print / Patent* (pure black/white/hatch)
     - *CVD-Safe Palettes* (Okabe–Ito, Paul Tol, Viridis, or custom lab palettes like the Sanjana Lab palette in `publication_theme_guidelines.md`)
   - Users get BioRender-level **1-click palette variants** on every biological icon without ever ungrouping 40 SVG sub-paths.

3. **Smart Semantic Pathway Connectors:**
   - Biological connector vocabulary built natively into the toolbar: **Activation** (`→`), **Inhibition / Repression** (`⊣`), **Catalysis / Enzymatic** (`—○`), **Binding / Dimerization**, **Phosphorylation / PTM** (`+P`, `+Ub`, `+Ac` badges auto-attached to midpoint), **Transcription bent promoter arrow**, **Translocation / Membrane crossing** (dashed), **Cleavage** (scissors glyph).
   - Magnetic semantic anchor ports (`extracellular`, `intracellular`, `catalytic`, `5'`, `3'`, `N-term`, `C-term`) plus obstacle-aware orthogonal/curved routing.

4. **Automatic Legend, Abbreviation, Scale & CC-BY Attribution Engine:**
   - **Auto-Drafted Figure Legend & Acronym Audit:** Extracts every panel title, biological entity tag, and pathway arrow into a structured legend draft, and flags undefined abbreviations (`"MAPK appears in Panel A but is not defined in legend"`).
   - **Biological Scale-Awareness Guardrail:** Knows canonical physical scales (antibody ~10 nm, ribosome ~25 nm, virus ~100 nm, bacterium ~2 µm, mammalian cell ~15 µm) and gently warns when objects are mixed across >2 orders of magnitude without a zoom-inset callout or `"Not to scale"` schematic badge; also audits microscopy panel scale bars for unit/thickness consistency.
   - **1-Click Zero-Friction CC-BY-4.0 Attribution Generator:** Tracks exact SPDX license metadata (`CC0-1.0`, `Public Domain`, `CC-BY-4.0`), creator name, source library, and DOI for every icon placed on the canvas. Exports a clean, copy-ready 1–2 line journal Methods/Acknowledgements credit block (e.g., *"Schematic elements adapted from NIAID NIH BioArt Source (Public Domain) and Servier Medical Art (CC-BY-4.0)"*) — 100% legally airtight for open-access publishing, with **zero BioRender tracking links**.

5. **Real-Time "Reviewer #2" Journal Preflight Checklist:**
   - Runs live (and via headless `figsmith preflight --journal nature-2col --json` in CI/agents) checking:
     - Exact millimeter canvas width/height vs. target journal spec.
     - Minimum font size compliance (`≥ 5 pt` Nature/Science; `≥ 6 pt` Cell), font family uniformity (Helvetica/Arial Type-42), zero clipped/overlapping text bounding boxes.
     - Panel lettering sequence & style (`a, b, c` lowercase bold for *Nature* vs `A, B, C` uppercase bold for *Cell/Science*), baseline/left-edge grid alignment tolerance (`±0.2 mm`).
     - Embedded raster DPI audit (`≥ 300 DPI` color/microscopy; `≥ 500–600 DPI` grayscale/blot; warns on upsampled images!).
     - **Color Vision Deficiency (CVD) & Grayscale Print Simulator:** Real-time Brettel/Viénot Deuteranopia, Protanopia, Tritanopia, and Luminance Grayscale overlay + automatic red/green clash warning.
     - **1-Click Pixelogy Integrity Handoff:** Invokes `Pixelogy`'s local cross-panel duplication & blot-splice scanner (`:47851` or CLI) right before final export so accidental copy-pasted microscopy controls are caught *locally* before submission!

---

### 2.4 Moat 4 — Dual-Mode Workflow, 5 Studio Modes & First-Class Cross-OS (macOS-Crafted) UX

Matching the Bio for Humanity visual heritage (`SigCurve`, `FlowCyto`, `Pixelogy`):
- **Light Paper (Default for Manuscript Plates)** & **Dark Graphite Studio** themes — with a critical scientific color safeguard: in Dark Graphite Studio, toolbars and chrome adopt calm low-glare graphite while the **physical artboard stays true white paper** by default (with an optional toggle for dark-slide decks), ensuring color perception and contrast judgment never drift!
- **5 Clean Studio Modes** built on **one single shared Rust/WASM scene-graph engine** (different workspace toolbars, presets, and inspectors — *not* 5 disconnected codebases):

| # | Studio Mode | Primary Canvas & Specialized Tooling | Core Output |
| :-: | :--- | :--- | :--- |
| **1** | **Multi-Panel Manuscript Plate** *(V1 Flagship)* | Physical mm *Nature/Cell/Science/PNAS/eLife* grids, live BioSuite & R/Python panel slots, locked 6–7 pt typography, auto panel lettering (`a,b,c`/`A,B,C`) with drag-to-swap reflow, Reviewer #2 Preflight | Type-42 Vector PDF 1.4, SVG, EPS, 600 DPI TIFF + Source Data ZIP |
| **2** | **Pathway & Mechanism** *(V1 Flagship)* | Parametric bilayers/membranes, DNA/RNA/protein tracks, transmembrane receptor docking, biological signaling connectors (`→`, `⊣`, `+P`), curated Style Harmonizer, organelle compartments | Vector SVG/PDF/PNG + auto Legend & CC-BY Attribution |
| **3** | **Experimental Workflow & Timeline** *(V1 Flagship)* | Auto-spacing horizontal/serpentine timelines, cohort swimlanes (`Vehicle` vs `Drug`), day/hour milestone pills, wet-lab apparatus icons (mice, plates, FACS, sequencers), numbered step badges | Vector SVG/PDF/PPTX for Methods & Grant Figures (NIH R01!) |
| **4** | **Graphical Abstract & Cover** *(V1 Presets → V2 Polish)* | Exact *Cell Press* / *Elsevier* (`1328×531 px` / `531×1328 px`) & *Nature/ACS* aspect-ratio artboards, **Live 200 px ToC Thumbnail Legibility Preview**, visual hierarchy zones, depth/gradient presets | High-DPI PNG/TIFF + Vector SVG/PDF |
| **5** | **Poster & Slide Deck** *(V2)* | Conference poster grids (`A0`, `48×36 in`, `#BetterPoster`), 16:9 slide decks, **1-Click "Paper Plate → Talk Slide" Transformer** (re-flows dense 7 pt multi-panel plates into 14–18 pt legible slides while keeping data links live!) | Editable `.pptx`, Keynote-ready vector PDF, Print PDF |

#### First-Class Cross-OS Craftsmanship (All OSes, Special macOS Excellence)
- **macOS (Apple Silicon + Intel Universal `.dmg`):** Native 120 Hz ProMotion smooth pan/zoom/pinch via GPU rendering; native **Quick Look thumbnail & preview extension** so `.figsmith` files preview crisp figures right in Finder & Spacebar; native **NSPasteboard multi-format copy** (copy any schematic or panel and paste crisp editable vector PDF/SVG straight into Keynote, PowerPoint, Illustrator, or Word); clean notarization/Gatekeeper documentation; native macOS menu bar & `Cmd` shortcuts.
- **Windows (10/11 x64 + ARM64 `.exe` & Enterprise `.msi`):** Crisp HiDPI scaling, EMF/SVG clipboard paste into Microsoft PowerPoint/Word, zero runtime dependencies.
- **Linux (x64 & ARM64 `.deb`, `.AppImage`, `.rpm` + Headless HPC CLI):** Native Wayland/X11 support with FlowCyto/Pixelogy's proven NVIDIA DMA-BUF guard, plus headless `figsmith` CLI for CI/Snakemake/Nextflow/Quarto reproducible paper builds!
- **Zero-Install Web Studio (`jameshyojaelee.github.io/FigSmith/`):** Exact same Rust WASM engine running 100% locally in Chrome, Safari, Firefox, or Edge — try FigSmith in 3 seconds with zero download and zero data upload!

---

### 2.5 Moat 5 — AI-Native Vetted-Vector MCP Studio (Zero Extra Subscription, Air-Gapped Ready)

Following the exact proven Bio for Humanity pattern (`pStash`: 54 tools, `FlowCyto`: 26 tools, `SigCurve`: 37 tools, `Pixelogy`: 43 tools):
- **`figsmith-mcp`** (STDIO + origin/host/token-hardened Streamable HTTP on `127.0.0.1:47862/mcp`) + `figsmith install-agent --host all` (Claude Code, Claude Desktop, Codex, Antigravity, ChatGPT Connectors, Cursor, local Ollama).
- **3-Tier Air-Gapped Privacy Shield** (matching Pixelogy):
  - `open`: Local-first, zero telemetry; token-budgeted 512–1024 px PNG visual feedback to user's chosen MCP host so the AI can visually inspect spacing/overlap just like PaperBanana's Critic — *while editing clean vectors*!
  - `metrics_only`: Hard-blocks raster image previews (e.g., unpublished microscopy panels); exposes only bounding-box geometry, overlap telemetry, font-size audits, and semantic scene-graph JSON so cloud LLMs can fix layout/alignment without ever seeing unpublished wet-lab images!
  - `airgapped`: Blocks all non-loopback traffic; local Ollama/LM Studio/vLLM only, with `0600` local audit log.
- **Human-in-the-Loop Safety:** AI-generated schematics or layout rearrangements land as inspectable proposals (`status: "proposed"`) with visual diff highlighting until accepted by the researcher.

---

## 3. Target Personas, Day-1 Adoption Wedges & Phased Roadmap

### 3.1 Target Personas

| Persona | Core Daily Pain Today | FigSmith Killer Hook |
| :--- | :--- | :--- |
| **1. Wet-Lab PhD Student / Postdoc** *("The BioRender Hostage")* | Blocked by BioRender's watermarked free tier, $420/yr price, middle-author licensing limbo, or lapsed license during R1 revisions; spends nights fighting Illustrator fonts. | **$0 MIT forever**, instant BioRender-simple pathway & grant-workflow diagrams, true SVG/PDF export, zero subscription anxiety at R1. |
| **2. Computational / Multi-Omics Biologist** *("The Illustrator Refugee")* | Works on macOS or Linux; generates 12 `ggplot2`/`matplotlib` PDFs; wastes 5+ hours re-aligning and re-lettering Illustrator plates every time a script updates. | **Live-linked millimeter manuscript plates** + file watchers for R/Python PDFs + locked 6–7 pt typography + `figsmith` CLI in Snakemake/Quarto pipelines. |
| **3. Principal Investigator / Lab Head** *("The Grant Steward")* | Paying $1,200–$3,000+/yr for BioRender Lab + Illustrator + Prism + FlowJo seats; stressed about pre-submission image integrity and CC-BY open-access compliance. | Entire lab runs on **Bio for Humanity ($0 MIT)**; 1-click Reviewer Response Diff (R0→R1); inline `Pixelogy` integrity check + clean CC-BY attribution blocks. |
| **4. Biotech / Pharma Scientist** *("The Air-Gapped IP Guardian")* | Legal/InfoSec prohibits uploading confidential drug mechanisms, MoAs, or pre-IND figures to cloud BioRender, Affinity/Canva login, or cloud AI diagrammers. | **100% offline MIT desktop binary**, zero accounts, zero telemetry, enterprise `.msi`/`.dmg`, local Ollama MCP support. |
| **5. AI-Augmented Researcher** *("The Agentic Lab Power User")* | Already uses Claude Code / Codex / Gemini to analyze data; frustrated by Nano-Banana/PaperBanana's uneditable hallucinated PNGs. | `figsmith-mcp` turns Methods text + live `SigCurve`/`FlowCyto` outputs into **editable, publisher-legal vector figures** in seconds. |

---

### 3.2 How FigSmith Wins Day-1 Adoption *Without* 50,000 Icons

A classic trap when challenging BioRender is assuming you must hand-illustrate 50,000 icons before launch. That is a multi-year distraction and **strategically unnecessary**. FigSmith wins Day-1 adoption via **four asymmetric wedges**:

1. **Wedge 1 — The Multi-Panel Manuscript Plate Assembler (Zero Icons Required!):**
   - *100% of publishing scientists* — wet-lab, clinical, computational, structural, ML — must assemble multi-panel figures into *Nature / Cell / Science* millimeter grids.
   - BioRender is terrible at quantitative multi-panel plates; PowerPoint destroys resolution and vector text; Illustrator is $264/yr and breaks typography on resize; Affinity lacks journal guardrails, Linux support, and live links.
   - Shipping an **unbelievably fast, live-linked millimeter Plate Assembler with locked 6–7 pt typography, auto panel lettering, and Reviewer #2 Preflight** gives FigSmith immediate, daily, indispensable utility on Day 1 — *even if a user never places a single biological icon*.

2. **Wedge 2 — Pareto Core Library (~1,500–2,500 Harmonized Essentials) + Parametric Bio-Generators:**
   - BioRender's 50,000-icon catalog has an extreme Pareto tail: **~800–1,500 core biological entities + ~8 parametric generators** (membranes, DNA/RNA, protein domain tracks, cells/organelles, immune cells, receptors/antibodies, model organisms, wet-lab benchware/tubes/plates/mice, signaling arrows) cover **~85–90% of real grant and manuscript schematics**.
   - By curating strictly **CC0 / Public Domain / CC-BY-4.0** assets (NIAID NIH BioArt Source, Servier Medical Art CC-BY-4.0, license-filtered Bioicons & SciDraw, plus a bespoke MIT "FigSmith Core" foundational pack — **zero CC-BY-SA / CC-BY-NC**) and unifying them through our **Style Harmonizer**, 2,000 visually cohesive, recolorable vector symbols + parametric membranes/DNA feel vastly more powerful than a raw 10,000-icon unstyled dump.
   - Plus **1-Click Custom Icon Import & Auto-Harmonize:** Drop any local SVG (or PDB/AlphaFold protein ribbon silhouette in V2/V3!) into your lab's local Bio-Pack vault and it immediately adopts your figure's palette and stroke weight.

3. **Wedge 3 — Bio for Humanity Suite Pull-Through:**
   - Every user of `pStash`, `FlowCyto`, `SigCurve`, and `Pixelogy` gets a native **"Send Panel to FigSmith"** action over loopback bridges (`:47821`–`:47861`), turning FigSmith into the natural destination for all four sibling instruments.

4. **Wedge 4 — Collaborator-Safe Zero-Lock-In Escape Hatches:**
   - **Illustrator-Clean Export:** True unflattened SVG, Type-42 Vector PDF 1.4, EPS, and editable PPTX so a postdoc can hand a figure to an Illustrator-loyal PI or a PowerPoint-loyal clinician without forcing them to install FigSmith first.
   - **Familiar Keymaps:** Optional **Illustrator / Figma / BioRender** keyboard shortcut presets + zero-install browser Web Studio for 3-second zero-friction trials.

---

### 3.3 Phased Product Roadmap (V1 → V2 → V3)

```mermaid
flowchart LR
    V1["V1: The Daily Manuscript\n& Pathway Instrument\n(Ship Fast, 10/10 Polish)"] --> V2["V2: Full Semantic Bio-Canvas,\nLive Suite & Reviewer Diff"] --> V3["V3: Community Ecosystem,\n3D-to-Vector & Team Workflows"]
```

#### **V1 — The Indispensable Day-1 Instrument (Zero Bloat, 10/10 Craft)**
- **Core Rust/WASM Vector Engine:** Deterministic `.figsmith` JSON scene graph, 60–120 Hz pan/zoom/snapping, bulletproof undo/redo, crisp vector primitives, Bezier/curved paths, grouping, layers, alignment/distribution guides.
- **Studio Modes Shipped in V1:**
  1. **Multi-Panel Manuscript Plate Mode:** Exact *Nature / Cell / Science / PNAS / eLife* millimeter canvases, auto panel lettering (`a,b,c` / `A,B,C`), drag-to-swap panel slots, locked physical font sizing, live file watchers for R/Python PDF/SVG/TIFF + live loopback bridge listeners (`:47861`) for `pStash`, `FlowCyto`, `SigCurve`, and `Pixelogy`.
  2. **Pathway & Mechanism Mode:** Curated ~1,500–2,500 license-audited **CC0/CC-BY-4.0** biological symbols + Unified Vector Style Harmonizer (4 publication themes + CVD-safe palettes), **Core Parametric Bio-Brushes** (curved/closed phospholipid bilayer, B-DNA helix, polypeptide domain track), and **Semantic Pathway Connectors** (`→`, `⊣`, `—○`, `+P` badges, magnetic snapping).
  3. **Experimental Workflow & Timeline Mode:** Auto-spaced study timeline blocks, milestone chips, cohort tracks, wet-lab apparatus icons — plus **Graphical Abstract preset canvases** (Elsevier/Cell/Nature dimensions + 200 px thumbnail legibility preview).
- **Publication Export & Guardrails:**
  - Unflattened **SVG**, **Type-42 Vector PDF 1.4**, **EPS**, **300/600 DPI PNG/TIFF**, and native clipboard vector copy (macOS PDF/SVG paste to Keynote/PowerPoint/Illustrator; Windows SVG/EMF).
  - **Reviewer #2 Preflight** (mm size, min font pt, panel letter consistency, raster DPI check, CVD/grayscale live simulator, auto CC-BY-4.0 attribution block generator).
- **AI-Native CLI & MCP:** Headless `figsmith` CLI (`export`, `preflight`, `git-init`, `install-agent`) + `figsmith-mcp` (~25–35 core tools) with 3-tier Privacy Shield and `status: "proposed"` human review.
- **All-OS Releases:** Signed/packaged macOS Universal `.dmg` (with Quick Look preview), Windows `.exe`/`.msi`, Linux `.deb`/`.AppImage`/`.rpm`, zero-install Web Studio.
- **Verification Gate:** Zero GPL/LGPL/NC/SA (`cargo-deny` + icon SPDX manifest gate), automated roundtrip fuzz corpus across real Matplotlib/ggplot2/BioSuite PDFs & SVGs, Playwright E2E dark/light checks (`0 px` overflow).

#### **V2 — Category-Defining Semantic Intelligence & Reviewer Diff**
- **1-Click Reviewer Response Visual Diff (R0 → R1):** Side-by-side & onion-skin Git/revision delta inspector + exportable Point-by-Point Reviewer Response Diff PDF.
- **Transmembrane Receptor Auto-Docking & Advanced Bio-Brushes:** Smart bilayer cleaving/normal-alignment when docking receptors, nuclear envelopes with pores, chromatin/nucleosomes, CRISPR R-loops linked directly to `pStash` gRNA coordinates, blood vessels & tissue sheets.
- **Deep Bi-Directional BioSuite Integration:** Double-click round-trip editing to `pStash`/`FlowCyto`/`SigCurve`/`Pixelogy`, inline 1-click `Pixelogy` Manuscript Integrity Scanner panel audit, and 1-click **Journal Source Data Packager** (`.zip`).
- **Auto Legend, Acronym Auditor & Biological Scale-Awareness Guardrails.**
- **Poster & Slide Deck Studio Mode:** A0 / 48×36 in / `#BetterPoster` templates, editable `.pptx` export, and **1-Click "Manuscript Plate → Talk Slide" Reflow** (auto-upscaling 7 pt paper fonts to 14–18 pt talk fonts).
- **1-Click Graphical Abstract Depth/Gradient Presets & Scientific Equation/LaTeX Renderer** (inline `Ca²⁺`, `p < 0.001`, reaction stoichiometry, clean MIT math typesetting).

#### **V3 — Community Bio-Packs, 3D-to-Vector Proteins & Self-Hosted Team Vaults**
- **Sandboxed `@figsmith/biopack-sdk` & Open Icon Registry:** Labs and illustrators publish versioned, SPDX-verified (`CC0`/`CC-BY-4.0`/`MIT`) Bio-Packs (e.g., *Plant Biology*, *Structural Cryo-EM*, *Neuro-Circuitry*, *Microfluidics*, *Clinical Trial Schematics*) installable with 1 click or via Git URL.
- **PDB / AlphaFold 3D-to-Crisp-2D Vector Protein Importer:** Load a local `.pdb`/`.cif` structure, rotate interactively to the exact view angle, and bake a **clean, stylized, palette-harmonized 2D vector silhouette/ribbon** directly onto your mechanism canvas (a huge leap beyond generic stock protein blobs!).
- **Self-Hosted Optional Lab Sync Server (MIT, matching `pStash` `sync-server`):** Real-time multi-author CRDT collaboration for labs that want shared template folders on their own university/company server — still 0% mandatory cloud, 100% local-first by default.
- **Quarto / LaTeX / Typst Live Build Plugin:** Recompile an entire manuscript with `figsmith render` automatically regenerating updated figures whenever upstream analysis scripts or BioSuite files change.

---

### 3.4 Explicit Anti-Goals (What We Refuse to Bloat V1 With)

To avoid the ArtCraft "40% parity sprawl" trap and keep FigSmith razor-sharp, fast (`< 40 MB` desktop binary target), and maintainable, we explicitly **refuse** to build the following in V1 (or ever):

1. **NO Raster Painting / Photo Retouching Studio:** Never compete with Photoshop, Procreate, or Affinity Pixel Studio. Scientific image processing belongs in **`Pixelogy`**; FigSmith places, crops, annotates, and composes calibrated panels.
2. **NO Embedded Biostatistics / Chart-Fitting Engine:** Never duplicate GraphPad Prism or build a mediocre "BioRender Graphing" clone inside FigSmith. **`SigCurve`** owns statistical accuracy (49 verified algorithms); FigSmith *links* `SigCurve`, `FlowCyto`, `R`, and `Python` charts cleanly.
3. **NO Mandatory Cloud Accounts, Telemetry, or SaaS Asset Store:** Zero sign-in walls, zero analytics beacons, zero paywalled templates. Even optional V3 lab sync must be self-hostable and off by default.
4. **NO Bundled Generative Text-to-Pixel Diffusion Models:** Violates *Nature/Science/Cell* artwork policies, hallucinates biological anatomy, produces uneditable pixels, and bloats installers by gigabytes. AI operates exclusively via **MCP over audited vectors**.
5. **NO In-House Race to Hand-Draw 50,000 Bespoke Icons Before Launch:** Beat BioRender via the Multi-Panel Plate wedge + ~2,000 harmonized CC0/CC-BY-4.0 essentials + parametric bio-brushes + open Bio-Pack SDK.
6. **NO Exposed Blender/Graphite Node-Graph UI in V1:** Keep procedural geometry clean under the hood; expose only 2–4 intuitive biological sliders in the inspector.
7. **NO Copyleft or Restricted-Commercial Assets or Code:** Hard CI block against GPL, LGPL, AGPL, CC-BY-NC, CC-BY-SA, and Commons Clause across every crate, npm package, font, and icon file.

---

## 4. Key Risks & Open Questions for the Adversarial Critic

1. **The "Affinity Free + BioRender Institutional Deal" Squeeze:** Universities with campus-wide BioRender site licenses reduce individual PhD price sensitivity, while Affinity is now free for generic vector layout. *Question for critic:* Is our **Live-Linked Multi-Panel Plate + Git/Reviewer Diff + Zero-Hallucination MCP** combination strong enough to pull scientists *even at institutions that already pay for BioRender*?
2. **SVG Style Harmonization Fragility Across Heterogeneous Open Libraries:** Real-world SVGs from NIH BioArt, Servier Medical Art, Bioicons, and SciDraw use wildly inconsistent internals (nested `<clipPath>`, complex `<linearGradient>`, raster `<image>` embeds, hairline strokes vs. filled shapes). *Question for critic:* How much upfront curation/normalization pipeline work (semi-automated build-time SVG canonicalization into semantic color slots) is needed so the Style Harmonizer never mangles detailed anatomical illustrations?
3. **SPDX License Hygiene on Aggregated Repositories (Bioicons / SciDraw):** Bioicons hosts a mix of `CC0`, `CC-BY`, `MIT`, and **`CC-BY-SA`** icons. A single misclassified `CC-BY-SA` icon inside a bundled pack would violate the Bio for Humanity firewall. *Mitigation to stress-test:* Maintain a strict machine-verifiable `manifest.json` allowlist (`CC0-1.0`, `Public-Domain`, `CC-BY-4.0`, `MIT`) verified in CI before any asset enters the build, and treat `CC-BY-SA` / `CC-BY-NC` as hard build failures.
4. **PDF/EPS Import & Type-42 Font Fidelity Trap:** Importing arbitrary vector PDFs from `R (ggplot2)`, `Python (matplotlib)`, `Prism`, and `Illustrator` and re-exporting them inside a composite `Nature`-compliant **Type-42 editable-text PDF 1.4** without corrupting glyph kerning, clipping paths, or font metrics (`Helvetica` vs `Arial` vs MIT/OFL metrically compatible fallbacks like `Liberation Sans` / `Inter` / system fonts) is notoriously difficult in pure Rust/WASM. *(Deep technical architecture to be resolved in Dossiers 02 & 04.)*
5. **Cross-Machine Live-Link Portability:** If a student links `/Users/alice/lab/fig1.sigcurve.json` on macOS and pushes `.figsmith` to Git for a Windows PI, absolute paths break. *Proposed solution to validate:* Enforce **project-relative paths** + **embedded fallback vector snapshots** + SHA-256 provenance digests inside `.figsmith` (with an optional self-contained `.figsmith.zip` bundle export for email/journal archiving).
6. **V1 Scope Discipline vs. 5 Studio Modes:** Shipping 5 thin modes risks recreating ArtCraft's shallow-parity critique. *Recommendation to validate:* Ship **V1** with **3 rock-solid modes** (*Multi-Panel Plate*, *Pathway & Mechanism*, *Workflow/Timeline*) + *Graphical Abstract* as preset artboards inside Mode 2, deferring *Poster & Slide Deck* (Mode 5) + `.pptx` slide reflow cleanly to **V2**.
7. **Journal AI Disclosure Ambiguity for MCP Vector Composition:** Even though FigSmith's MCP creates zero synthetic pixels and uses human-vetted icons, conservative journals may ask whether AI-assisted layout requires a Methods disclosure. *Mitigation:* Record `provenance.aiAssisted: true/false` per node/commit in `.figsmith` and provide a 1-click compliant **Methods Disclosure Generator** (honest, transparent, zero surprises during peer review).

---

*Dossier 01 complete. Feeds directly into Dossier 02 (Graphics Engine & Rendering Architecture), Dossier 03 (Open Scientific Icon Ecosystem & License Firewall), Dossier 04 (PDF/SVG/EPS/PPTX Interop & Journal Typography), and Dossier 05 (BioSuite Live Bridges, MCP & macOS/Cross-OS UX).*
