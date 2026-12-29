# FigSmith User Guide (V1.0)

FigSmith is a local-first, MIT-licensed biological schematic, multi-panel manuscript figure, and scientific animation studio for **macOS**, **Windows**, **Linux**, and **Browser Web Studio** — the 5th open-source instrument in **Bio for Humanity**. Every document starts locally with zero FigSmith account requirement and zero FigSmith telemetry or servers (user-configured cloud AI CLIs talk directly to your provider; switch to **Air-Gapped Local Only** with local Ollama for strictly offline AI).

---

## 1. The 3 Studio Modes & Starter Templates

On launch, choose one of three task-focused Studio Modes (switching modes in an open document changes only the left browser tab and suggested commands — never reflowing your finished figure or altering scene bytes):

| Studio Mode | Best For | Primary Starting Surface | Built-In V1.0 Templates (`corpus/templates/`) |
| :--- | :--- | :--- | :--- |
| **Manuscript Multi-Panel Plate** | Journal figures with exact mm widths, lettered cells, scale bars & linked plots | Panels, Journal Specs (`nature-2col` `183 mm` default) | **11 plates** (`Nature 1/2-col`, `Science 1/2-col`, `Cell 1/2-col`, `PNAS`, `eLife`, `PLOS PACE`, `NIH R01`, plus showcase plate) |
| **Pathway & Mechanism** | Membranes, docked receptors, B-DNA helices, signaling cascades & SBGN arrows | Icons (`Mod+I`) & Bio-Brushes | **25 pathways** (`CAR-T/TCR`, `CRISPR-Cas9`, `GPCR/MAPK`, `Viral Entry`, `Mito Apoptosis`, `Innate TLR`, `ADC MoA`, `LNP-mRNA`, `Synapse`, `Cell Cycle`, plus 15 Studio & Editorial showcase figures) |
| **Workflow & Graphical Abstract** | Experimental timelines, 6–384-well plates & journal graphical abstracts | Templates & Bio-Brushes | **16 workflows/abstracts** (`Mouse Immunization`, `scRNA-seq/FACS`, `96-Well Dose-Response`, `WB/qPCR`, `Cell 1200×1200`, `Elsevier 1328×531`, `Clinical Trial`, `Organoid`, `Cloning`, `Zero-Attribution CC0`, plus 6 Editorial & Studio workflows) |

All **95 curated templates** are indexed in `corpus/templates/index.json` and use only verified illustrations from the bundled **76,934-icon** deduplicated web catalog (`56,934` in `pack-core-hero.fspack` + `20,000` in `pack-editorial-v3.fspack`; `83,341` entries across all 8 `.fspack` archives). AI assistants connect locally via **38 closed-schema MCP tools** (`29` V1 static figure tools + `6` Motion Studio animation tools + `3` V4 authoring tools: `add_data_plot`, `add_protein`, `add_vector_path`) — see [AGENT_INTEGRATION.md](AGENT_INTEGRATION.md).

---

## 2. Four Independent Studio Controls

1. **Chrome Theme (Toolbar Sun/Moon):** Toggles **Dark Studio** (default) vs. **Light Chrome**. App preference only — never dirties your document or changes exported pixels.
2. **Artboard Paper (Inspector → Journal Specs):** **Journal Print White (`#FFFFFF`)** (default; required by PLOS) or **Dark Slide (`#0F172A`)**. Persisted in the document and undoable.
3. **Theme Recolor (7 Built-In Palettes):** `editorial` (default), `classic`, `nature-pastel`, `cell-vibrant`, `okabe-ito` (CVD-safe), `monochrome`, and `dark-presentation` (cleanly inverts `#233044` monochrome silhouettes/strokes to `#E2E8F0`).
   - **Natural-Hue Protection (`preserve_natural_hue`):** Realistic animals, plants, and skin-tone anatomy auto-preserve their natural hues under categorical themes like Okabe-Ito (horses stay brown, sunflowers stay yellow) while still harmonizing gently under FigSmith Editorial.
   - **Non-Destructive Toggle:** Every placed icon stores both harmonized and sanitized verbatim variants (`Studio Harmonized` ↔ `Original Artist Style`).
4. **View → Proof:** Local non-destructive viewport simulation (**Off**, **Protanopia**, **Deuteranopia**, **Tritanopia**, **Grayscale**, and **CMYK Soft-Proof · estimate** hatching RGB high-chroma risk where `max(R,G,B) - min(R,G,B) >= 0.80`). Proof views never alter saved files, clipboard, or exports.

---

## 3. Journal Presets & Parametric Bio-Brushes

### Supported Journal Presets (`SCENE_SCHEMA_V1.md §2`)
- **Nature:** `nature-1col` (`89 mm`), `nature-2col` (`183 mm`), `5 pt` min / `7 pt` body, bold lowercase `a, b, c` (`8 pt`).
- **Science:** `science-1col` (`57 mm`), `science-compact-1col` (`55 mm`), `science-2col` (`121 mm`), `science-3col` (`184 mm`), `5 pt` min / `7 pt` body, uppercase `A, B, C` (`9 pt`).
- **Cell Press:** `cell-1col` (`85 mm`), `cell-2col` (`174 mm`), `6 pt` min / `7 pt` body, uppercase `A, B, C` (`12 pt`); `cell-graphical-abstract` (`1200×1200 px` at 300 DPI).
- **Other Journals & Grants:** `elsevier-graphical-abstract` (`1328×531 px`), `pnas` (`178 mm`), `elife` (`180 mm`), `plos-pace` (`132.1 mm`, `8 pt` min, flat RGB8 LZW TIFF `<= 10 MB`), `nih-r01` (`190.5 mm`, monochrome check), `biorxiv` (`180 mm`), `poster-48x36` (`1219.2×914.4 mm`).

### Parametric Biology Primitives
- **Lipid Bilayer + Receptor Docking (`M`):** Cubic Bézier spine (open or closed), `0.5–12 mm` thickness, `0.1–2 mm` head radius, `0.2–6 mm` spacing. Dock transmembrane icons carrying a raycast `membrane_mid` port at arc parameter `t ∈ [0, 1]` with automatic `0.1–20 mm` lipid exclusion gap and live reseating on curve edits.
- **B-DNA Double Helix:** Exact `130°` major/minor-groove phase offset and `10.5` bp/turn (`1–40 mm` pitch, `0.1–10 mm` amplitude, optional base-pair rungs).
- **Microplates & Generic Labware:** `6`, `12`, `24`, `48`, `96`, or `384`-well plates (`127.76 × 85.48 mm` aspect) with explicit `ok` / `missing` / `overflow` / `undetermined` states and live `SigCurve` bindings; generic unbranded tubes, flasks, beakers, syringes, and dishes (`0–100%` fill).
- **SBGN Pathway Connectors (`L`):** `activation` (arrow), `inhibition` (bar), `catalysis` (open circle), `transport` (dashed arrow), `binding` (plain), and `bidirectional` over `straight`, `orthogonal`, or `curve` routes snapping to opaque-pixel raycast ports (`north`, `south`, `east`, `west`, `extracellular`, `membrane_mid`, `intracellular`).
- **Typography:** Uses exclusively two unmodified `SIL OFL-1.1` fonts (`Arimo` 4 weights + `STIX Two Math` Regular) shaped via Rust `harfrust` for identical print positioning across Desktop, Web, and PDF.

---

## 4. Platform Craft: Shortcuts, Trackpad & Vector Clipboard

`Mod` = `Cmd` on macOS, `Ctrl` on Windows/Linux.

### Core Shortcuts
| Action | Shortcut | Action | Shortcut |
| :--- | :--- | :--- | :--- |
| Command Palette | `Mod+K` | Find Icon (`Icons` tab) | `Mod+I` |
| New / New from Template | `Mod+N` / `Mod+Shift+N` | Open / Save / Save As | `Mod+O` / `Mod+S` / `Mod+Shift+S` |
| Copy (Standard) | `Mod+C` | **Copy as Editable SVG** | **`Mod+Shift+C`** |
| Undo / Redo / Duplicate | `Mod+Z` / `Mod+Shift+Z` / `Mod+D` | Group / Ungroup / Lock | `Mod+G` / `Mod+Shift+G` / `Mod+L` |
| Fit / 100% / Rulers / Guides | `Mod+0` / `Mod+1` / `Mod+R` / `Mod+;` | Select / Points / Connect / Membrane | `V` / `A` / `L` / `M` |
| Panel Frame / Text | `F` / `T` | Quick PDF / Publication Export | `Mod+E` / `Mod+Shift+E` |
| Run Reviewer #2 Preflight | `Mod+Shift+R` | Nudge (`0.1` / `1.0` / `0.01 mm`) | `Arrows` / `Shift+Arrows` / `Alt+Arrows` |

In an active text editor: `Mod+B` bold, `Mod+I` italic, `Mod+.` superscript, `Mod+,` subscript.

### Trackpad, Zoom & Direct Manipulation
- **Pinch & Pan:** Native WebKit/trackpad pinch-to-zoom anchored at cursor (`1%–6400%`), ordinary wheel/two-finger pan, `Space`+drag pan, `Ctrl`+wheel zoom, and Sidecar/Apple Pencil palm rejection (`500 ms` suppression after pen samples).
- **Magnetic Snapping:** Edges, centers, anchor ports, and equal gaps engage within `4 CSS px` and release beyond `6 px` (hold `Mod` to bypass).

### Cross-Platform Vector Clipboard (`R-10`, `R-11`, `R-13`)
- **macOS (Lazy `NSPasteboardItemDataProvider`):**
  - `Cmd+C` (`Standard`): Lazily promises `org.figsmith.selection+json`, `com.adobe.pdf` (native CoreGraphics vector for Keynote/Pages/Illustrator), and `public.png` (`< 1 ms` copy; materialized eagerly on `Cmd+Q`).
  - `Cmd+Shift+C` (`Copy as Editable SVG`): Prioritizes `public.svg-image` first (for PowerPoint *Convert to Shape* and Figma) alongside internal JSON, PDF, and PNG.
  - `Edit → Copy as 300-DPI PNG`: Raster-first for Slack, Notion, or slide decks.
  - Graphic selections are **never** written to `public.utf8-plain-text` (preventing raw `<svg>` XML walls in Word/PowerPoint).
- **Windows:** Writes `["org.figsmith.selection+json", "SVG", "image/svg+xml", "PNG"]` (no legacy GDI `CF_ENHMETAFILE`, preserving gradients and crisp Office 365 *Convert to Shape*).
- **Linux:** Writes Wayland/X11 multi-MIME (`org.figsmith.selection+json`, `image/svg+xml`, `application/pdf`, `image/png`) plus LibreOffice `text/uri-list` scratch `.svg` files stored strictly inside owner-only `0700` `$XDG_RUNTIME_DIR/figsmith-clip/` (`0600` files, auto-cleaned on next copy and exit; **never** `/tmp`). Also applies the pre-GTK `WEBKIT_DISABLE_DMABUF_RENDERER=1` guard on NVIDIA/missing-DRI systems.
- **Browser Web Studio:** Dedicated Worker OPFS storage with automatic fallback to IndexedDB / memory (for Safari Private Browsing). When `showSaveFilePicker` is unavailable, displays an explicit **Browser Draft — Download `.figsmith`** notice.

---

## 5. Zero-Attribution Mode & CC-BY 3.0 / 4.0 Credits

- **Fail-Closed Open Corpus:** The bundled web catalog (**76,934** deduplicated illustrations: **56,934** in `pack-core-hero.fspack` + **20,000** in `pack-editorial-v3.fspack`; **83,341** entries across all 8 `.fspack` archives; 100% explicit `license_url`, 0 trademark/logo leaks, 0 disallowed licenses) curates cohesive biomedical & chemical art across **4 sources**: FigSmith Studio (`192`, `CC0-1.0`), FigSmith Editorial (`55,042` hero + `20,000` V3, `CC0-1.0` — including `39,400` RDKit-depicted IUPAC 2006 organic/biochemical SMILES structures + `1,600` typed inorganic/coordination schematics), NIH NIAID BioArt (`586`: Collection 1 `US-Gov-PD` strictly separated from Collection 2 Human Reference Atlas `CC-BY-4.0`), and Servier Medical Art (`1,114`, `CC-BY-3.0`). Optional standalone packs additionally support Reactome v99 (`CC-BY-4.0`), Health Icons (`CC0-1.0`), SciDraw (`CC0-1.0`/`CC-BY-4.0`), and firewall-filtered Bioicons community icons (`MIT`, `CC0-1.0`, `CC-BY-4.0`). All `CC-BY-SA`, `CC-BY-NC`, `CC-BY-ND`, `GPL/LGPL/AGPL`, and trademarked logos are rejected at intake.
- **Zero-Attribution · CC0/PD Only Mode:** Toggle in the Icons browser to restrict search, templates, paste, and agent icon insertions strictly to `CC0-1.0`, `PDM-1.0`, and verified `US-Gov-PD` (excluding NIH HRA, MIT, BSD, and CC-BY).
- **Non-Dismissible CC-BY-3.0 Warning (`R-17`):** Because CC-BY 3.0 has **no 30-day automatic cure period**, placing any `CC-BY-3.0` icon (even in a hidden layer or nested group) displays a persistent, non-dismissible **CC-BY-3.0 credit required · Review and copy credits** banner until the last such placement is removed.
- **Automatic Credits & Append-Only Provenance:** `Export → Copy Credits` generates deduplicated **Figure Legend** and **Methods** text plus `<file>.ATTRIBUTION.md`, SVG `<metadata>`, and PDF XMP `dc:rights`, preserving the full append-only `modifications_history` array required by CC-BY 4.0 §3(a)(1)(B).

---

## 6. Reviewer #2 Pre-Submission Auditor (`FIG-001`–`FIG-015`)

Press `Mod+Shift+R` (or run `figsmith audit <file>`) to audit the figure at its final physical print dimensions. Publication export requires a matching final report; blocking errors or incomplete checks return CLI exit code `4`.

| Rule | What It Checks | Safe Auto-Fix |
| :--- | :--- | :--- |
| **`FIG-001`** | Effective print font size (`< minFontPt` error, `< minFontPt + 1` warning) | `font_floor` |
| **`FIG-002`** | Unresolved glyph tofu after `Arimo` + `STIX Two Math` fallback | — |
| **`FIG-003`** | Linked raster DPI (`< minDpi`), aspect stretch (`> 2%`), PLOS `> 600 DPI` | `isotropic` |
| **`FIG-004`** | Viénot/Brettel CVD separation (`ΔE2000 < 12` protan/deutan, `< 8` NIH gray) & red/green pairs | — |
| **`FIG-005`** | Shaped text label overlaps (`> 0.25 mm²` / `IoU > 0.02`), clipping, or occlusion | — |
| **`FIG-006`** | Artboard preset width/height conformance, bleed overflow & caption space | — |
| **`FIG-007`** | Panel label sequence/casing (`a,b,c` vs `A,B,C`), label pt & row/column misalignment | `resequence` |
| **`FIG-008`** | Hairline strokes (`< 0.25 pt` error, `< 0.5 pt` warning) & WCAG contrast (`< 3:1` / `< 4.5:1`) | `stroke_floor` |
| **`FIG-009`** | Missing or miscalibrated microscopy scale bars (`fluorescence`/`brightfield`/`histology`/`em`/`spatial_if`) | — |
| **`FIG-010`** | Disallowed/unknown licenses, missing credits, or broken `modifications_history` | — |
| **`FIG-011`** | Cache digest tamper (`HASH_MISMATCH_TAMPERED`), stale upstream source, or missing media | — |
| **`FIG-012`** | Unresolved upstream audit findings from linked BioSuite apps | — |
| **`FIG-013`** | Whole-panel exact & D4 near-duplicate screening across raster panels | — |
| **`FIG-014`** | Output target conformance & PLOS-PACE `<= 10 MB` LZW TIFF (`600 → 450 → 300 DPI` step-down) | — |
| **`FIG-015`** | Icon/plot aspect distortion (`> 3%`), `> 4` connector crossings, & `captionPanelRefs` mismatch | — |

Score formula (when all 15 checks are complete): `max(0, 100 - 10 * errors - 2 * warnings)`.

---

## 7. File Formats: `.figsmith` (Git) vs. `.figsmithz` (Portable Bundle)

| Format | Encoding & Magic | Best For | Offline / Collaboration Behavior |
| :--- | :--- | :--- | :--- |
| **`.figsmith`** | Plain-text canonical sorted-key UTF-8 JSON (`{`, 2-space indent, LF) | **Git & reproducible science** — editing one label changes `<= 3` lines | Heavy media/caches (`> 32 KiB`) live in gitignored `.figsmith-cache/<sha256>` by SHA-256 digest |
| **`.figsmithz`** | Deterministic stored ZIP archive (`PK\x03\x04`, `File → Export Portable Bundle`) | **Emailing co-authors & journal archiving** | Bundles `scene.figsmith` + `icons/<sha256>.svg` + `assets/<sha256>` + `preview/{thumbnail.png,preview.pdf}` for 100% offline reopening |

FigSmith's loader sniffs magic bytes (`{` vs. `PK\x03\x04`) automatically and re-sanitizes all vectors and licenses offline on open.

---

## 8. Two-Way Interop with Illustrator, Artcraft, Inkscape & Affinity

FigSmith enforces zero lock-in: export physical-mm SVGs with preserved named layers and panels (`data-name` + `inkscape:groupmode="layer"`), export Type-42 editable-text PDFs, copy vectors via lazy macOS `NSPasteboard` / Windows dual-SVG / Linux `0700` clipboard bridges, or drag-and-drop / paste external `.svg` artwork right back into FigSmith with original artist styling preserved verbatim. See [INTEROP_ILLUSTRATOR_ARTCRAFT.md](INTEROP_ILLUSTRATOR_ARTCRAFT.md) for shortcuts, clipboard behavior, and step-by-step round-trip recipes.

---

<sub><strong>License:</strong> MIT (core workspace: `0%` GPL, LGPL, AGPL, MPL-2.0, CC-BY-NC, CC-BY-SA). All third-party product names are trademarks of their respective owners. FigSmith is an independent open-source project and is not affiliated with or endorsed by any commercial vendor.</sub>
