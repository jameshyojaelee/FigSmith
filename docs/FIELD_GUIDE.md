# FigSmith Field Guide

A concise, practical guide to building publication-grade scientific figures, multi-panel manuscript plates, and video abstracts in FigSmith. Every document stays local-first in plain-text `.figsmith` JSON or portable `.figsmithz` ZIP bundles, with exact physical millimeter dimensions from start to export.

> **Related Documentation:** [USER_GUIDE.md](USER_GUIDE.md) · [INTEROP_ILLUSTRATOR_ARTCRAFT.md](INTEROP_ILLUSTRATOR_ARTCRAFT.md) · [BIOSUITE_INTEROP.md](BIOSUITE_INTEROP.md) · [AGENT_INTEGRATION.md](AGENT_INTEGRATION.md)

---

## Table of Contents

1. [Your First Nature/Cell Figure in 3 Minutes](#01-your-first-naturecell-figure-in-3-minutes)
2. [Illustrator-Grade Vector Editing](#02-illustrator-grade-vector-editing)
3. [Parametric Biology](#03-parametric-biology)
4. [Editorial Flat vs. Studio 3D & 1-Click CC0 Zero-Attribution](#04-editorial-flat-vs-studio-3d--1-click-cc0-zero-attribution)
5. [Adobe Illustrator ↔ FigSmith Round-Trip](#05-adobe-illustrator--figsmith-round-trip)
6. [Data & Format Hub](#06-data--format-hub)
7. [Bring Your Own AI Subscription & 3 Privacy Tiers](#07-bring-your-own-ai-subscription--3-privacy-tiers)
8. [Motion Studio: Paper-Launch & Video Abstract Animations](#08-motion-studio-paper-launch--video-abstract-animations)
9. [Reviewer #2 Pre-Submission Audit & Journal Export](#09-reviewer-2-pre-submission-audit--journal-export)
10. [Coming from Adobe Illustrator? Cheatsheet](#coming-from-adobe-illustrator-cheatsheet)
11. [Format Compatibility Matrix](#format-compatibility-matrix)

---

## 01. Your First Nature/Cell Figure in 3 Minutes

1. **Choose a journal preset (`⌘N`):** Start with exact physical print dimensions—for example *Nature* 2-column (`183 mm`), *Cell* 2-column (`174 mm`), *Science* 1-column (`57 mm`), or *PLOS PACE* (`132.1 mm`). Font sizes and stroke weights are measured in true print points from the first click.
2. **Create lettered panels (`F` or Plate Builder):** Draw panel frames manually or launch **Build Journal Figure Plate** from the Command Palette (`⌘K`) to generate even gutters and journal-conforming panel letters (`a, b, c` lowercase bold for *Nature*; `A, B, C` uppercase for *Science* and *Cell*).
3. **Populate artwork and data (`⌘I`, `M`, `D`):** Search 76,934 deduplicated web illustrations (56,934 hero + 20,000 V3; 83,341 entries across 8 packs, including 39,400 RDKit-depicted IUPAC 2006 organic/biochemical structures + 1,600 typed inorganic schematics) (`⌘I`), drag CSV/TSV tables, TIFF blots, or SVGs directly onto the canvas, or sketch parametric bilayers (`M`) and B-DNA helices (`D`).
4. **Verify and export (`⌘⇧R` → `⌘⇧E`):** Run **Reviewer #2** to check all 15 journal rules, apply safe one-click auto-fixes, and export print-ready Type-42 PDF, EPS, PPTX, or PLOS TIFF.

*Tip:* Press `⌘1` to inspect your figure at 100% physical print size. Chrome theme (Dark Studio vs. Light Print) is purely a UI preference and never changes your artboard paper or exported pixels.

---

## 02. Illustrator-Grade Vector Editing

Draw bespoke scientific geometry directly in millimeters without switching apps:

- **Pen (`P`) & Freehand Brush (`B`):** Click for sharp vertices, drag for smooth cubic Bézier handles, press `Enter` to finish an open curve, or click the origin anchor to close. Freehand brush strokes auto-simplify into clean cubic paths.
- **Direct Selection (`A`):** Adjust individual `PathAnchor` points and cubic handles (`inX/inY`, `outX/outY`), convert between smooth and corner nodes, and attach stroke markers (`arrow`, `tbar`, `circle`, `diamond`) or dash arrays.
- **Pathfinder Booleans:** Select two or more closed paths and apply **Unite**, **Subtract**, **Intersect**, or **Exclude** from the Inspector to create custom cutouts, organelles, and cross-sections.
- **Eyedropper (`I`):** Sample fill, stroke color, stroke width (`pt`), and dash pattern from any object onto your active selection.
- **Break Apart / Expand (`⌘⇧B`) & Embed:** Decompose icons, phospholipid bilayers, 130° B-DNA helices, microplates, labware, groups, shapes, or multi-subpath compound paths into directly editable vector nodes (or use **Flatten** to drop pieces as sibling paths). For linked panels, use **Embed Image** to bake micrographs self-contained into `.figsmith`, or **Embed as Editable Vectors** to convert linked SVGs into native editable paths—all reversible in a single `⌘Z` undo step.
- **Millimeter Rulers & Guides (`⌘R`):** Toggle exact physical mm rulers and drag snap guides straight onto the artboard. Use Arrow keys to nudge by `0.1 mm` (`Shift+Arrow`: `1.0 mm`, `Alt+Arrow`: `0.01 mm`).

---

## 03. Parametric Biology

Replace repetitive manual cloning with live biological geometry:

- **Phospholipid Bilayer Brush (`M`):** Draw open plasma membranes or closed vesicles on a cubic Bézier spine (`0.5–12 mm` thickness, adjustable head radius and lipid spacing). Drag transmembrane icons carrying a `membrane_mid` port onto the spine to dock them automatically with a clean lipid exclusion gap that reflows whenever you edit the curve.
- **130° B-DNA Helix (`D`):** Renders accurate `130°` major/minor-groove phase offset and `10.5` bp/turn with adjustable pitch, amplitude, and optional base-pair rungs.
- **Microplates & Generic Labware:** ANSI/SLAS-proportioned `6`, `12`, `24`, `48`, `96`, and `384`-well plates (`127.76 × 85.48 mm` ratio) with explicit `ok`, `missing`, `overflow`, and `undetermined` well states plus live `SigCurve` plate bindings, alongside fillable tubes, flasks, beakers, and syringes.
- **SBGN Pathway Connectors (`L` / `C`):** Snap straight, orthogonal, or curved connectors to opaque-pixel raycast ports (`north`, `south`, `east`, `west`, `extracellular`, `membrane_mid`, `intracellular`) with standard semantics (`activation`, `inhibition`, `catalysis`, `transport`, `binding`, `bidirectional`).

---

## 04. Editorial Flat vs. Studio 3D & 1-Click CC0 Zero-Attribution

- **Two Cohesive Visual Styles:** The bundled web catalog (`76,934` deduplicated icons across `pack-core-hero.fspack` `56,934` + `pack-editorial-v3.fspack` `20,000`; `83,341` entries across all 8 `.fspack` archives) pairs **FigSmith Editorial** (flat journal vectors, `CC0-1.0`, including `39,400` RDKit-depicted IUPAC 2006 organic/biochemical structures + `1,600` typed inorganic schematics) and **FigSmith Studio** (depth-shaded 3D art, `CC0-1.0`) with **NIH NIAID BioArt** (`US-Gov-PD` / `CC-BY-4.0`) and **Servier Medical Art** (`CC-BY-3.0`). Toggle any placed icon non-destructively between **Studio Harmonized** and **Original Artist Style**.
- **Color Harmonies & Natural-Hue Protection:** Apply 7 curated palettes (`editorial`, `classic`, `nature-pastel`, `cell-vibrant`, `okabe-ito`, `monochrome`, `dark-presentation`). Realistic organisms and skin tones automatically preserve natural hues under categorical themes.
- **1-Click Zero-Attribution Mode:** Restricts search, templates, paste, and AI tool placements strictly to `CC0-1.0`, `PDM-1.0`, and verified `US-Gov-PD` assets—ideal for patents, commercial decks, and press releases requiring zero credit lines.
- **Fail-Closed License Tracking:** `CC-BY-SA`, `CC-BY-NC`, `CC-BY-ND`, `GPL`, and trademarked assets are blocked at intake. Any `CC-BY-3.0` placement shows a persistent review banner until resolved, and `Export → Copy Credits` generates deduplicated Figure Legend and Methods citations plus `<file>.ATTRIBUTION.md`.

---

## 05. Adobe Illustrator ↔ FigSmith Round-Trip

Move artwork cleanly in both directions with zero scale drift:

- **Copy for Illustrator (`⌘⇧C`):** Places clean editable SVG first on the native OS clipboard (never writing raw `<svg>` XML to plain text). Standard `⌘C` promises lazy native PDF + 300-DPI PNG for Keynote, Pages, and Docs.
- **72 pt/in Millimeter Exactness:** Illustrator SVG export sets `width="{W}mm" height="{H}mm"` and `viewBox="0 0 {W*72/25.4} {H*72/25.4}"`, matching Adobe Illustrator's internal `72 pt/in` coordinate grid so a `183 mm` figure opens at exactly `183.00 mm`.
- **Named Layers & Live Typography:** Layers and panel frames export as `<g id="Layer_..." data-name="...">` (and `inkscape:label` for Inkscape), preserving live `Arimo` and `STIX Two Math` `<text>` elements plus `<metadata id="figsmith-roundtrip">` for lossless re-import.
- **Importing `.ai` & `.svg`:** Drag and drop `.svg` or PDF-compatible `.ai` files onto the artboard (or paste with `⌘V`). All imports pass fail-closed SVG sanitization and retain original artist colors verbatim.

---

## 06. Data & Format Hub

- **CSV / TSV Auto-Plots:** Drop raw `.csv` or `.tsv` files onto the canvas to generate editable vector charts styled automatically to your active journal typography and colorblind-safe palette.
- **TIFF Blots & Calibrated Microscopy:** Import lossless PNG or TIFF Western blots and microscopy crops with aspect-ratio lock (`FIG-003`) and `µm/px` calibration metadata for verified scale bars (`FIG-009`).
- **Live BioSuite Links (`127.0.0.1:47861`):** Pull and refresh live panels from **pStash** (`:47821`), **FlowCyto** (`:47831`), **SigCurve** (`:47841`), and **Pixelogy** (`:47851`) via a deterministic 3-tier cascade (**Live Loopback → Local Allowlisted CLI → Verified SHA-256 Cache**).
- **Multi-Format Delivery:** Export Type-42 PDF, Illustrator SVG, PostScript EPS, native editable PowerPoint PPTX, CMYK JPEG, 300/600-DPI PNG, PLOS-PACE LZW TIFF (`<= 10 MB`), and `.figsmithz` portable bundles from a single Export Hub.

---

## 07. Bring Your Own AI Subscription & 3 Privacy Tiers

Connect your existing AI CLI subscription—**Claude Code**, **OpenAI Codex**, **Gemini CLI**, or local **Ollama**—directly to FigSmith's **38 local closed-schema MCP tools** (`29` V1 static figure tools + `6` Motion Studio tools + `3` V4 authoring tools: `add_data_plot`, `add_protein`, `add_vector_path`) with `$0` FigSmith AI fees:

```bash
npx @figsmith/cli install-agent --host all
```

Choose the privacy posture that matches your manuscript stage in the Copilot & MCP Hub (`⌘J`):

| Privacy Tier | Behavior | Recommended For |
| :--- | :--- | :--- |
| **Open Local Default** | Runs your chosen local CLI with full scene access via `127.0.0.1:47861/mcp`. | Published figures, teaching decks, open preprints |
| **Metrics-Only Redaction** | Strips unpublished labels and embedded media; shares only structural bounding metrics. | Unpublished manuscripts under review |
| **Air-Gapped Local Only** | Blocks all cloud CLIs and allows only local Ollama models (`qwen2.5:14b`, `llama3.3`, `deepseek-r1:14b`). | Clinical datasets, patent filings, air-gapped labs |

Every AI mutation is schema-validated and reversible with a single `⌘Z`.

---

## 08. Motion Studio: Paper-Launch & Video Abstract Animations

Animate any static FigSmith figure without duplicating or redrawing assets:

- **Toggle Timeline (`⌘⇧M`):** Scrub a 60 Hz playhead across 4 structured story beats (`[` / `]` jump beats, `,` / `.` step single frames, `Space` play/pause, `Home` rewind to `0.0 s`).
- **4 Deterministic Offline Recipes:** Generate polished motion instantly with zero AI calls—**Pathway Walkthrough**, **Panel-by-Panel Reveal**, **Zoom Spotlight Tour**, and **Looping Abstract**.
- **Independent Stage Backdrops:** Render animations over **Obsidian Studio** (`#161513`), **Journal Paper** (`#FFFFFF`), or **Warm Desk** (`#F5F1E8`) while keeping your print figure's paper background untouched.
- **Video Export:** Render publication-crisp **MP4**, **Animated WebP**, or **GIF** at `16:9`, `1:1`, or `9:16` for journal video abstracts, talks, and paper-launch posts.

---

## 09. Reviewer #2 Pre-Submission Audit & Journal Export

Press `⌘⇧R` (or run `figsmith audit <file>`) to verify all **15 deterministic rules (`FIG-001`–`FIG-015`)** at exact print dimensions:

- **Typography & Glyphs:** Minimum print font floor (`FIG-001`, safe auto-fix), missing glyph tofu (`FIG-002`), label overlaps & clipping (`FIG-005`).
- **Raster & Microscopy:** Effective DPI & aspect stretch (`FIG-003`, safe auto-fix), calibrated scale bars (`FIG-009`), whole-panel exact & D4 near-duplicate screening (`FIG-013`).
- **Accessibility & Print Geometry:** Viénot/Brettel CVD separation (`FIG-004`), artboard preset & bleed (`FIG-006`), panel letter casing & alignment (`FIG-007`, safe auto-fix), hairline strokes & WCAG contrast (`FIG-008`, safe auto-fix), distortion & crossings (`FIG-015`).
- **Provenance & Targets:** License compliance & `modifications_history` (`FIG-010`), SHA-256 tamper & stale-link detection (`FIG-011`, `FIG-012`), output target & PLOS-PACE `<= 10 MB` LZW TIFF compliance (`FIG-014`).

```bash
figsmith audit figure1.figsmith && figsmith export figure1.figsmith --format pdf --out figure1.pdf
```

Blocking errors exit with code `4`. Score when all 15 checks complete: `max(0, 100 - 10 * errors - 2 * warnings)`.

---

## Coming from Adobe Illustrator? Cheatsheet

`⌘` = `Cmd` on macOS, `Ctrl` on Windows/Linux.

| Adobe Illustrator | FigSmith Equivalent | Key Difference / Tip |
| :--- | :--- | :--- |
| `V` Selection | `V` Select & Transform | Same shortcut; magnetic snap to edges, centers & equal gaps |
| `A` Direct Selection | `A` Direct Selection (Anchors) | Edit cubic `PathAnchor` points & handles in mm |
| `P` Pen Tool | `P` Cubic Bézier Pen | Click corner, drag smooth handle, `Enter` finishes open path |
| `B` Paintbrush / Pencil | `B` Freehand Vector Brush | Auto-simplifies into clean cubic Bézier paths |
| `I` Eyedropper | `I` Style Eyedropper | Copies fill, stroke color, stroke pt & dash style |
| `T` Type Tool | `T` Scientific Text | Bundled `Arimo` + `STIX Two Math`; `⌘.` super / `⌘,` sub |
| `M` Rectangle Tool | `R` Rounded Rectangle | **`M`** is Membrane Bilayer Brush in FigSmith |
| `L` Ellipse Tool | `O` Ellipse / Circle | **`L`** is SBGN Pathway Connector in FigSmith |
| `⌘G` / `⌘⇧G` Group / Ungroup | `⌘G` / `⌘⇧G` Group / Ungroup | Exports as named `<g data-name="...">` layers |
| `⌘D` Transform Again | `⌘D` Duplicate Selection | Exact clone with deterministic offset |
| `⌘R` Show/Hide Rulers | `⌘R` Millimeter Rulers & Guides | Drag horizontal/vertical snap guides from rulers |
| `⌘C` Copy Vector | `⌘⇧C` Copy as Editable SVG | Native `72 pt/in` mm parity straight into Illustrator |
| Pathfinder: Unite / Minus Front / Intersect / Exclude | Inspector → Pathfinder: Unite / Subtract / Intersect / Exclude | Full undo history; clean mm `VectorPath` output |
| `Object → Expand` / `Release Compound Path` | `⌘⇧B` Break Apart / Expand (`Flatten`) | Decomposes icons, bilayers, B-DNA, plates, shapes, groups & compound paths into editable vectors (1-step `⌘Z` undo) |
| `Links → Embed` | Inspector → **Embed Image** / **Embed as Editable Vectors** | Bakes linked micrographs self-contained into `.figsmith`, or converts linked SVGs directly into editable vector paths |

---

## Format Compatibility Matrix

| Format | Import | Export | Key Technical Guarantees |
| :--- | :---: | :---: | :--- |
| **`.figsmith`** | Yes | Yes | Canonical plain-text JSON; deterministic diffs for Git |
| **`.figsmithz`** | Yes | Yes | Open stored ZIP bundle with embedded media & attribution |
| **SVG (`.svg`)** | Yes | Yes | Fail-closed sanitization on import; `72 pt/in` physical mm, named layers & round-trip metadata on export |
| **Adobe Illustrator (`.ai`)** | Yes | Via SVG/PDF | Imports PDF-compatible `.ai` vectors cleanly with original colors preserved |
| **PDF (`.pdf`)** | — | Yes | Pure-Rust Type-42 TrueType subsetted fonts (searchable/editable), exact `MediaBox` (`±0.02 pt`), XMP `dc:rights` |
| **EPS (`.eps`)** | — | Yes | Clean PostScript vector output for legacy publisher workflows |
| **PowerPoint (`.pptx`)** | — | Yes | Native editable slide elements and crisp high-DPI figures |
| **TIFF (`.tif` / `.tiff`)** | Yes | Yes | Lossless blot/microscopy import; PLOS-PACE flat RGB8 LZW TIFF (`300`/`600 DPI`, auto `<= 10 MB`) |
| **PNG / CMYK JPEG** | Yes (PNG) | Yes | `300`/`600 DPI` PNG; print-ready CMYK JPEG export |
| **CSV / TSV (`.csv`, `.tsv`)** | Yes | — | Automatic journal-styled vector chart generation |
| **MP4 / WebP / GIF** | — | Yes | Motion Studio 60 Hz video abstracts (`16:9`, `1:1`, `9:16`) |
| **BioSuite Live Links** | Yes | — | Authenticated loopback (`:47861`) for `pStash`, `FlowCyto`, `SigCurve`, `Pixelogy` |
