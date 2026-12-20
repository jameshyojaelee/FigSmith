# Phase-0 Specialist Dossier 05: Publication Export Engine, "Reviewer #2" Auditor, Open BioSuite Bridges & AI-Native MCP Server

> **Document:** `docs/research/05-export-auditor-mcp-and-biosuite.md`  
> **Project:** **FigSmith** — 5th Open-Source Instrument in **Bio for Humanity** (`MIT`, `0%` GPL/LGPL/AGPL/NC/SA)  
> **Suite Loopback Topology:** `pStash` (`:47821`) · `FlowCyto` (`:47831`) · `SigCurve` (`:47841`) · `Pixelogy` (`:47851`) · **`FigSmith` (`:47861`)**  
> **Research Date:** December 20, 2026 (all crate versions, SPDX licenses, journal specs, and sibling repo protocols empirically verified)

---

## Executive Summary

BioRender locked scientific illustration behind cloud SaaS subscriptions, watermarks, restrictive commercial/publication licensing tiers, and raster-first exports that break downstream editing. Meanwhile, generative AI pixel tools hallucinate impossible anatomy, corrupt text, and produce flat uneditable bitmaps rejected by peer-reviewed journals.

**FigSmith** defeats both incumbents through four tightly coupled, deterministic Rust subsystems specified in this dossier:

1. **Deterministic Publication Export Engine (`crates/figsmith-export`):** Pure-Rust, zero-GPL export directly from physical millimeter (`mm`) / typographic point (`pt`) coordinates into **Illustrator/Inkscape-clean SVG**, **editable-text subsetted PDF** (`krilla 0.8.2` + `krilla-svg 0.8.1` + bundled SIL OFL 1.1 `Liberation Sans` / `Inter` / `STIX Two Math`), **PLOS-PACE certified flattened 300/600 DPI LZW+Predictor=2 TIFF & physical-DPI PNG** (`resvg 0.47` + `tiny-skia 0.12` + `tiff 0.11.3` + `png 0.18.1` + clean-room CC0 sRGB ICC profile), and **native editable PowerPoint (`.pptx`)** (`zip 9.10` + `quick-xml 0.42` DrawingML text/shapes + `asvg:svgBlip` with 300 DPI PNG fallback) plus native macOS multi-flavor clipboard/Keynote handoff.
2. **"Reviewer #2" Pre-Submission Compliance & Integrity Auditor (`crates/figsmith-audit`):** 15 deterministic, zero-LLM rules (`FIG-001`–`FIG-015`) catching effective scaled font sizes `< 5 pt`, Viénot/Brettel colorblindness collisions (`ΔE2000`), sub-300 DPI or stretched rasters, text overlaps/clipping, misaligned/out-of-sequence panel letters, missing microscopy scale bars, forbidden asset licenses, stale BioSuite data links, and cross-panel image duplication via Pixelogy's 100% local Manuscript Integrity Scanner — plus auto-generated copy-paste journal CC-BY attribution credits and CI exit code `4` gating.
3. **Live Open BioSuite Interop Bridges (`:47861`):** A plain-text, Git-diffable `.figsmith` JSON scene graph featuring `LinkedPanelNode` references into `.sigcurve.json`, `.flowcyto.json`, `.pixelogy.json` / `.pix`, and `.pstash.json` / `.dna` with SHA-256 provenance chains and a 3-tier **1-Click "Refresh All Linked Panels"** cascade (Live loopback RPC → Headless sibling CLI fallback → Offline cached preview), protected by Bio for Humanity's hardened loopback security (`127.0.0.1` only, `0600` `~/.figsmith/desktop-runtime.json`, strict `Host`/`Origin` `403` firewall).
4. **AI-Native MCP Server (`figsmith-mcp`):** A single-binary pure-Rust MCP server (`rmcp 3.16.0`, `Apache-2.0`) exposing **36 grounded, annotated MCP tools**, **8 live resources**, and **6 workflow prompts** behind Bio for Humanity's **3-Tier Air-Gapped Privacy Shield** and one-command `figsmith install-agent --target all`. Agents cannot hallucinate raw biology—they compose exclusively from verified icon IDs, mathematical procedural primitives, PDB accessions, and live BioSuite panels, then self-correct in a closed `run_reviewer_audit` + `render_preview_png` loop until `0` errors remain.

---

## Verified Crate, Font & License Audit (Bio for Humanity License Firewall)

Every crate, font, and color profile in the export, audit, bridge, and MCP stack was verified directly against `crates.io` (`2026-12-20`) and upstream license files. **Zero** GPL, LGPL, AGPL, Commons Clause, CC-BY-NC, or CC-BY-SA dependencies exist anywhere in the dependency graph.

| Component | Crate / Asset | Verified Version | SPDX License | MSRV | Role & Key Feature Flags |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Vector PDF Engine** | `krilla` | `0.8.2` | `MIT OR Apache-2.0` | `1.92` | Native PDF writer (`pdf-writer 0.15`, `subsetter 0.2.6`, `skrifa 0.42`, `xmp-writer 0.3.3`); features: `["raster-images", "simple-text"]` + `rustybuzz` shaping |
| **SVG → PDF Bridge** | `krilla-svg` | `0.8.1` | `MIT OR Apache-2.0` | `1.92` | Embeds icons & linked BioSuite SVGs onto `krilla::Surface` with verified `SvgSettings { embed_text: true, filter_scale: 4.0 }` |
| **SVG Tree / Raster** | `usvg` / `resvg` | `0.47.0`* | `Apache-2.0 OR MIT` | `1.87` | *Pinned to `0.47` to share one dependency tree with `krilla-svg 0.8.1` (latest standalone is `0.51.0`). Features: `["text", "raster-images"]` |
| **2D Software Raster** | `tiny-skia` | `0.12.0` | `BSD-3-Clause` | — | Anti-aliased CPU rasterizer (`std`, `simd`) for TIFF/PNG & MCP visual self-critique previews; identical output on macOS/Win/Linux/WASM |
| **TIFF Encoder** | `tiff` | `0.11.3` | `MIT` | `1.85` | `default-features = false, features = ["lzw", "deflate"]`; supports `RGB8`, `RGB16`, `CMYK8`, `Compression::Lzw`, `Predictor::Horizontal`, Tag `34675` (`IccProfile`) |
| **PNG Encoder** | `png` | `0.18.1` | `MIT OR Apache-2.0` | `1.73` | Lossless PNG with `pHYs` physical DPI chunk + `iCCP`/`sRGB` chunks (used for standalone PNG, SVG/PDF lossless embedding, PPTX fallbacks, MCP previews) |
| **OOXML `.pptx` Zip** | `zip` | `9.10.0` | `MIT` | `1.89` | `default-features = false, features = ["deflate-flate2"]` (pure Rust `flate2 1.1.11`, zero C `bzip2`/`zstd` FFI) |
| **XML Serializer/Parser** | `quick-xml` / `roxmltree` | `0.42.0` / `0.21.3` | `MIT` / `MIT OR Apache-2.0` | `1.86` / `1.60` | Strict OOXML DrawingML emitter (`pptx`), clean SVG sanitizer/rewriter, linked-SVG `<text>` inspector |
| **Font Metrics & Text** | `ttf-parser` / `fontdb` | `0.25.1` / `0.23.0`* | `MIT OR Apache-2.0` / `MIT` | `1.63` / `1.71` | Exact glyph advance/bbox collision checks (`FIG-005`), tofu coverage checks (`FIG-002`); *`fontdb 0.23` aligns with `krilla-svg 0.8.1` |
| **Color Mgmt (V1.1 CMYK)** | `moxcms` | `0.9.3` | `BSD-3-Clause OR Apache-2.0` | `1.89` | Pure-Rust ICC v2/v4 profile engine for optional V1.1 CMYK separation + gamut proofing using clean-room CC0 CGATS profiles |
| **MCP Server SDK** | `rmcp` | `3.16.0` | `Apache-2.0` | `1.88` | Official Rust MCP SDK; features: `["server", "macros", "schemars", "transport-io", "transport-streamable-http-server"]` |
| **Cryptography / Hashing** | `sha2` / `blake3` | `0.11.3` / `1.8.9` | `MIT OR Apache-2.0` / `CC0-1.0 OR Apache-2.0` | `1.88` / — | SHA-256 provenance chains (`LinkedPanelNode`, XMP metadata, raw BioSuite file verification) & fast content addressing |
| **Bundled Font: Arial Parity** | **Liberation Sans** | `2.1.5` | `OFL-1.1` | — | Regular/Bold/Italic/BoldItalic (~550 KB TTF total); exact Arial metric parity for Nature/Cell/Science/PNAS/PLOS across all OSes |
| **Bundled Font: Modern UI** | **Inter** | `4.1` | `OFL-1.1` | — | Regular/SemiBold/Bold (~620 KB TTF static subset); crisp modern sans for NIH grants, posters, bioRxiv, and Studio UI |
| **Bundled Font: Math/Greek** | **STIX Two Math** | `2.13b171` | `OFL-1.1` | — | Regular (~1.05 MB TTF); complete Unicode Greek (`α β Δ μ Ω`), reaction arrows (`→ ⇌ ⊣`), and math operators (`± ≤ ≥ × ∞`) |
| **sRGB ICC Profile** | Clean-room IEC 61966-2.1 | v2.1 | `CC0-1.0` | — | Synthesized in Rust (2.4 KB, 1024-entry exact piecewise sRGB TRC LUT + D50 Bradford primaries); zero Adobe/ECI EULA risk |

> **Cargo MSRV & `deny.toml` Alignment:** Because `krilla 0.8.2` requires Rust `1.92` (matching sibling `pStash`'s `1.94+`), `FigSmith`'s workspace `Cargo.toml` pins `rust-version = "1.92"`. `deny.toml` inherits Pixelogy's strict allowlist plus `OFL-1.1` for bundled static font files (tracked in `NOTICE`), explicitly banning `cairo-rs`, `cairo-sys-rs`, `poppler`, `ghostscript`, `librsvg`, and any `GPL`/`LGPL`/`AGPL`/`CC-BY-NC`/`CC-BY-SA` crate or asset.

---

## 1. Deterministic Publication Export Engine (`crates/figsmith-export`)

### 1.1 Verified Journal Submission Specification Matrix

Unlike Illustrator (defaults to `pt`/`px` artboards) or BioRender (exports screen-scale rasters that distort when resized in Word), FigSmith stores every artboard natively in **physical millimeters (`mm`)** and every font/stroke in **typographic points (`pt`, exact `1 pt = 25.4 / 72 mm`)**. Selecting a journal preset locks exact print widths, safe margins, panel label casing, and Reviewer #2 thresholds.

| Preset ID | Publication / Target | Standard Widths (`mm` / `in`) | Max Height (`mm`) | Body Font & Size (`pt` at print) | Panel Label Style & Size | Min / Target DPI | Color Mode | Primary / Accepted Formats & Special Production Rules |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `nature-1col` / `1.5col` / `2col` | **Nature Portfolio** (*Nature*, *Nat. Biotech.*, *Nat. Methods*, *Nat. Comms.*) | **89 mm** (1-col) · **120–136 mm** (1.5-col) · **183 mm** (2-col) | **170 mm** (with legend) · **247 mm** (full page) | Sans-serif (Arial / Helvetica / Liberation Sans), **5–7 pt** (`< 5 pt` error) | **Bold lowercase `a, b, c`** (`8 pt`, top-left) | **300 DPI** (raster) · Vector preferred | **RGB (sRGB)** | **Editable-text PDF / EPS / AI** (Nature explicitly prohibits outlining text!) or 300 DPI TIFF; colorblind-safe palette required |
| `science-1col` / `2col` / `3col` | **Science (AAAS)** (*Science*, *Sci. Transl. Med.*, *Sci. Immunol.*) | **57 mm** (2.25 in, 1-col)* · **121 mm** (4.75 in, 2-col)* · **184 mm** (7.25 in, 3-col)* | **220 mm** (225 mm max) | Helvetica / Arial, **7 pt target** (`< 5 pt` error; `6–8 pt` ideal) | **Bold uppercase `A, B, C`** (`9–10 pt`) | **300 DPI** (photos) · **1200 DPI** or vector (line art) | **RGB** | **Vector PDF / AI / EPS** preferred; minimum stroke weight **≥ 0.5 pt**. *\*Legacy/Sci. Advances compact variants `55 / 120 / 174 mm` offered as sub-presets (`science-compact-*`) to support older templates & *Science Advances*.* |
| `cell-1col` / `1.5col` / `2col` | **Cell Press** (*Cell*, *Mol. Cell*, *Immunity*, *Neuron*, *Cell Rep.*) | **85 mm** (1-col) · **114 mm** (1.5-col) · **174 mm** (2-col) | **234 mm** (~200 mm caption-safe) | Arial / Helvetica, **6–8 pt** (`< 6 pt` error) | **Bold uppercase `A, B, C`** (`12 pt`) | **300 DPI** (color) · **500 DPI** (combo/B&W) · **1000 DPI** (line) | **RGB** (CMYK only on print request) | **Editable PDF** or **LZW TIFF** (no lossy JPEG for microscopy); RGB strongly preferred for online + digital fidelity |
| `pnas-1col` / `1.5col` / `2col` | **PNAS** | **87 mm** (3.42 in) · **114 mm** (4.5 in) · **178 mm** (7.0 in) | **225 mm** (9.0 in) | Arial / Helvetica, **6–12 pt** (`< 6 pt` error) | **Bold uppercase `A, B, C`** (`10–12 pt`) | **300 DPI** (photo) · **600–900 DPI** (combo) · **1000–1200 DPI** (line) | **RGB + ICC profile** | **High-res PDF** or **LZW TIFF** (zero JPEG inside TIFF); fonts embedded or optionally outlined; no legend text inside image file |
| `elife-1col` / `2col` | **eLife** | **90 mm** (1-col) · **180 mm** (2-col; up to 200 mm) | **200 mm** | Sans-serif (Arial / Helvetica), **6–8 pt** | **Bold uppercase `A, B, C`** (`10 pt`) | **≥ 300 DPI** (screen-first) | **RGB (sRGB)** | **Vector PDF / EPS** or **8-bit TIFF / PNG**; embedded fonts; strict figure-supplement naming (`Figure 3—figure supplement 1`) & raw blot source data |
| `plos-pace` | **PLOS (PACE Certified)** (*PLOS ONE*, *PLOS Biol.*, *PLOS Pathog.*) | Min **66.8 mm** (2.63 in) · Text-col **132.1 mm** (5.2 in) · Max **190.5 mm** (7.5 in) | **222.3 mm** (8.75 in, excl. whitespace) | **Arial, Times, or Symbol**, **8–12 pt** | **Bold uppercase `A, B, C`** (`10–12 pt`) | **Strictly 300–600 DPI** (`<300` or `>600` fails PACE!) | **8-bit RGB (sRGB)** | **Flattened single-layer LZW TIFF (`Predictor=2`), ZERO alpha channels, ZERO layers, white bg, ≤ 10 MB**, exact filename `Fig1.tif` (or clean EPS) |
| `nih-r01-full` / `nih-r01-half` | **NIH R01 / SF424 (R&R) Grant** | **190.5 mm** (7.5 in max inside 0.5 in Letter margins) · **89 mm** (wrap) | **254 mm** (10.0 in max; typical 70–130 mm inline) | Arial / Helvetica / Georgia; body ≥ 11 pt; **figures exempt if legible at 100%** (target **8–10 pt**, warn `< 7 pt`) | **Bold uppercase `A, B, C`** (`10–11 pt`) | **300 DPI** (keep embedded PDFs compact for eRA Commons) | **RGB + B&W print safe** | **Vector PDF** or **300 DPI PNG**; zero content in 0.5 in page margins; **mandatory monochrome/grayscale contrast pass** (reviewers print grants on B&W lasers!) |
| `biorxiv-1col` / `2col` | **bioRxiv Preprint** | **89 mm** (1-col) · **180 mm** (2-col, Letter/A4 safe) | **230 mm** | Sans-serif (Liberation Sans / Inter), **6–8 pt** | **Bold lowercase or uppercase** (`8–10 pt`, consistent) | **≥ 300 DPI** (raster) · Vector preferred | **RGB (sRGB)** | **Editable Vector PDF / PNG / TIFF**; fast-rendering vector streams (no oversized raster filter bloat) |
| `poster-48x36` / `poster-a0` | **Conference Poster** (US 48×36 in / EU A0) | **1219.2 × 914.4 mm** (48×36 in) · **841 × 1189 mm** (A0) | `914.4 mm` / `1189 mm` | Sans-serif (Inter / Liberation Sans): **Title 72–120 pt**, **Headings 36–48 pt**, **Body 24–36 pt**, **Min ≥ 18 pt** | **Bold uppercase `A, B, C`** (`36–48 pt`) | **150–300 DPI** at 1:1 print scale (warn `< 150`, cap `300` to prevent RIP OOM) | **sRGB** (optional V1.1 CMYK soft-proof) | **Vector PDF** (optional 3 mm bleed & crop marks); keeps large-format poster files `< 40 MB` while razor-sharp at 1–2 m viewing distance |

> **Why FigSmith's Preset Engine Eliminates Production Rejections:** Every `JournalSpec` struct in `crates/figsmith-export/src/journals.rs` feeds **both** the exporter (page size, DPI bounds, TIFF flattening, panel label formatting) **and** the Reviewer #2 Auditor (`FIG-001`..`FIG-015`). Switching a completed figure from `nature-2col` (`183 mm`, lowercase `a, b, c`, `5–7 pt`) to `cell-2col` (`174 mm`, uppercase `A, B, C`, `6–8 pt`) automatically reflows panel bounds, re-cases panel badges, scales typography within legal bounds, and re-runs preflight verification in one undoable transaction.

---

### 1.2 Pure-Rust Export Pipeline Architecture (`crates/figsmith-export`)

```mermaid
flowchart LR
    Scene[".figsmith JSON Scene Graph<br/>(Physical mm & pt, Theme Tokens,<br/>Icons, Procedural Paths, Linked Panels)"] --> Resolve["Deterministic Lowering Pass<br/>1. Resolve Theme Tokens -> Hex RGBA<br/>2. Expand Procedural Primitives (Membrane/DNA/PDB)<br/>3. Hydrate Linked BioSuite Panels (SVG/PNG)<br/>4. Shape Rich Text & Math Runs (ttf-parser/skrifa)"]
    Resolve --> Audit{"Reviewer #2 Audit<br/>(FIG-001..FIG-015)"}
    Audit -->|"Pass / Allowed"| SVG["svg.rs<br/>Clean Editable SVG 1.1<br/>(0 foreignObjects, opt. outline)"]
    Audit -->|"Pass / Allowed"| PDF["pdf.rs<br/>krilla 0.8.2 + krilla-svg 0.8.1<br/>(Subsetted OFL Fonts, Flate PNG, XMP)"]
    Audit -->|"Pass / Allowed"| RASTER["raster.rs<br/>resvg 0.47 + tiny-skia 0.12<br/>-> tiff 0.11.3 (LZW+Pred2+sRGB ICC)<br/>-> png 0.18.1 (pHYs DPI + sRGB)"]
    Audit -->|"Pass / Allowed"| PPTX["pptx.rs<br/>zip 9.10 + quick-xml 0.42<br/>(Native DrawingML Text/Arrows +<br/>asvg:svgBlip + 300 DPI PNG Fallback)"]
```

#### Target A: Clean Editable SVG (`crates/figsmith-export/src/svg.rs`)
Web canvas editors (Excalidraw, Konva, Fabric, BioRender Web) routinely export SVGs filled with `<foreignObject>` HTML snippets, CSS `var(--...)` variables, nested `clip-path` bloat, and `<style>` blocks that shatter in Adobe Illustrator, Inkscape, and Keynote. FigSmith's SVG exporter guarantees **zero-defect cross-editor compatibility**:

- **Exact Physical Coordinates:** Emits `width="{w_mm:.3}mm" height="{h_mm:.3}mm" viewBox="0 0 {w_mm:.3} {h_mm:.3}"` with deterministic 3-decimal (`1 µm`) precision so Illustrator/Inkscape import at 100% physical journal width.
- **Zero `<foreignObject>` Elements:** Rich text (bold, italic *in vivo* / *E. coli*, subscripts `Ca²⁺` / `IC₅₀`, superscripts `10⁻⁴`, Greek/math symbols) is lowered deterministically into pure SVG 1.1 `<text>` + positioned `<tspan>` elements (`font-style="italic"`, `font-weight="700"`, explicit baseline offset `dy` + scaled `font-size` rather than flaky `baseline-shift` which Illustrator CS6/Inkscape sometimes mishandle!).
- **Flattened Theme Tokens & Styles:** All CSS variables (`--palette-membrane`, `--ink-primary`) are resolved to explicit presentation attributes (`fill="#2B6CB0" fill-opacity="0.85"`), never inline `<style>` classes that collide when pasting two SVGs into the same Illustrator artboard.
- **Clean Layer Hierarchy:** Preserves user layers and panel groups as semantic `<g id="panel-a" inkscape:groupmode="layer" inkscape:label="Panel a">` so Illustrator's **Layers** panel mirrors FigSmith's Layer Tree 1:1.
- **Optional Outline-Text Toggle (`outline_text: bool`):** Defaults to `false` (editable text for Nature/Cell/Illustrator). When `true`, outlines every glyph directly via `ttf-parser` / `skrifa` path extraction against the bundled SIL OFL fonts into exact `<path d="...">` curves—ensuring identical rendering on machines lacking math fonts.
- **Lossless Embedded Rasters:** Linked microscopy/Western blot rasters are base64-encoded strictly as **lossless PNG** (`data:image/png;base64,...`, never JPEG) with `preserveAspectRatio="none"` matched to aspect-verified boxes (`FIG-003`).

#### Target B: Editable-Text Vector PDF via `krilla 0.8.2` + `krilla-svg 0.8.1` (`crates/figsmith-export/src/pdf.rs`)
Empirically checking `docs.rs/krilla-svg/0.8.1/krilla_svg/struct.SvgSettings.html` confirmed a critical capability often misrepresented in older `usvg`/`svg2pdf` discussions: **`krilla-svg 0.8.1` natively exposes `pub struct SvgSettings { pub embed_text: bool, pub filter_scale: f32 }`**, allowing selectable, subsetted glyph runs (`embed_text: true`) or vector outlines (`embed_text: false`)!

Even better, because FigSmith owns its native scene graph rather than merely converting an opaque SVG, `pdf.rs` uses a **Hybrid Native + `krilla-svg` Pipeline**:

1. **Native `krilla` Drawing (All First-Class FigSmith Nodes):**
   - Page dimensions set via `PageSettings::from_wh(mm_to_pt(w_mm), mm_to_pt(h_mm))` (`MM_TO_PT = 72.0 / 25.4`).
   - All FigSmith text labels, rich scientific formulas, panel badges (`a, b, c`), callout labels, scale bars, shapes, connectors, and procedural curves (phospholipid bilayers, DNA double helices, arrowheads) draw **directly** to `krilla::surface::Surface` using `draw_path(...)` and `draw_text(...)` / `draw_glyphs(...)` (with `rustybuzz` shaping + `subsetter 0.2.6` TrueType/OpenType subsetting and `/ToUnicode` CMaps).
   - Result: **100% selectable, searchable, Adobe Illustrator-editable live Type 0/TrueType text** (meeting Nature/Cell/eLife's strict editable-text requirement and matching Sanjana Lab's `pdf.fonttype = 42` standard!).
   - All raster microscopy/blot panels embed via `krilla::image::Image::from_png(...)` → strictly `/FlateDecode` lossless PDF streams (**zero `/DCTDecode` JPEG compression**).
2. **`krilla-svg 0.8.1` Sub-Tree Drawing (Biological Icons & Linked BioSuite SVGs):**
   - Complex Bioicons/SciDraw/Servier/Reactome vector icons and linked `SigCurve` / `FlowCyto` / `pStash` SVG panels are parsed into `usvg::Tree` populated with FigSmith's bundled `fontdb` (guaranteeing zero OS font-lookup variance across macOS, Windows, Linux HPC, and WASM!) and drawn onto `krilla::Surface` via `SurfaceExt::draw_svg(&tree, target_size, SvgSettings { embed_text: !opts.outline_text, filter_scale: 4.0 })`.
   - For linked BioSuite SVGs (`SigCurve` plots, `FlowCyto` gate plots, `pStash` plasmid maps), because `embed_text: true` preserves glyph runs using our bundled `Liberation Sans` + `STIX Two Math`, axis titles and tick labels remain editable text inside the final PDF too!
3. **Deterministic Cross-OS Bundled Font Stack (SIL OFL 1.1):**
   - Every FigSmith binary (Desktop, CLI, WASM bundle) embeds three permissive **SIL OFL 1.1** typefaces (~2.2 MB raw TTF, ~1.1 MB compressed in app binary, subsetted to just **15–60 KB** per exported PDF):
     - **Liberation Sans** (`Regular`, `Bold`, `Italic`, `BoldItalic`): Exact metric clone of Arial/Helvetica—guarantees zero line-wrap drift between macOS, Windows, and fontless Linux HPC containers.
     - **Inter** (`Regular`, `SemiBold`, `Bold`): Crisp scientific sans-serif for grants, posters, and bioRxiv preprints.
     - **STIX Two Math** (`Regular`): Automatic per-codepoint glyph fallback (via `skrifa`/`ttf-parser` cmap lookup) for every Greek letter (`α, β, γ, δ, Δ, μ, π, σ, Ω`), chemical/math symbol (`±, ≤, ≥, ≈, ×, ·, ∞, °, ′, ″`), and arrow (`→, ←, ⇌, ⊣, ↑, ↓`). Eliminates missing-glyph "tofu" boxes (`□`) forever.
   - Optional system-font passthrough on Desktop (e.g., native macOS `Helvetica Neue` / `Arial`) is opt-in, with a deterministic warning if the user selects a non-bundled font when sharing `.figsmith` files across platforms.
4. **Embedded Provenance & License XMP Metadata:**
   - Uses `krilla`'s `Metadata` + `xmp-writer 0.3.3` to write FigSmith version, journal preset, `.figsmith` SHA-256 digest, linked BioSuite source hashes, and the complete CC-BY/CC0/MIT attribution ledger directly into the PDF XMP packet (supports optional **PDF/A-2b** archival compliance via `krilla`'s built-in validator!).

#### Target C: Print TIFF & PNG (`crates/figsmith-export/src/raster.rs`)
Building directly on the pure-Rust pipeline proven in sibling `Pixelogy` (`crates/pixelogy-export/src/tiff_pace.rs`), FigSmith's raster engine renders the lowered SVG via `resvg 0.47` + `tiny-skia 0.12` (using the identical bundled `fontdb` so rasterized text matches PDF geometry to the sub-pixel):

- **Exact Physical Pixel Dimensions:** `px_w = round((width_mm / 25.4) * dpi)`, `px_h = round((height_mm / 25.4) * dpi)` at selectable `150` (posters), `300` (standard journals), `600` (PLOS max / high-res combo), or `1200` DPI (line art, guarded by a `32,768 px` / `1 GiB` RAM OOM ceiling).
- **PLOS-PACE Certified Flattened TIFF (`tiff 0.11.3`):**
  - Strictly **flattened single-page, single-layer 8-bit `RGB8`** (`SamplesPerPixel = 3`, **zero `ExtraSamples` / alpha channels**, pre-composited onto opaque white or artboard background). Optional 16-bit `RGB16` for microscopy archival plates (blocked on `plos-pace` preset).
  - **Lossless LZW + Horizontal Differencing:** `Compression::Lzw` (`Tag 259 = 5`) + `Predictor::Horizontal` (`Tag 317 = 2`), shrinking scientific diagrams by 35–60% vs unpredicted LZW while staying 100% lossless and PACE-compliant.
  - **Physical Resolution Tags:** `XResolution = dpi/1`, `YResolution = dpi/1`, `ResolutionUnit = ResolutionUnit::Inch` (`Tag 296 = 2`).
  - **Embedded Clean-Room CC0 IEC 61966-2.1 sRGB ICC v2.1 Profile:** Written into TIFF `Tag 34675` (`IccProfile`) with `Type::UNDEFINED` (type `7`, matching ICC.1/TIFF spec—not `Type::BYTE`!). *Upgrade over Pixelogy's single-entry `γ = 2.2` `curv` tag:* FigSmith emits a **1,024-entry exact piecewise IEC 61966-2.1 sRGB TRC table** (`2,060 bytes`, still 100% clean-room CC0!) so dark-background fluorescence panels preserve exact linear toe shadows (`c ≤ 0.0031308`).
- **Print-Ready PNG (`png 0.18.1`):**
  - Writes exact `pHYs` chunk (`ppm = round(dpi / 0.0254)`, `Unit::Meter`) so Word, PowerPoint, Keynote, and LaTeX place figures at exact physical millimeters without manual resizing.
  - Writes `sRGB` rendering-intent chunk (`Perceptual`) + optional `iCCP` chunk, with toggleable opaque vs transparent background for slides.

#### Honest Analysis: RGB vs. CMYK Print Requirements (V1 vs. V1.1)
A frequent trap in scientific illustration tools is shipping fake naive CMYK (`C = 1-R, M = 1-G, Y = 1-B`, producing muddy blacks and 400% total ink coverage that printers reject) or bundling proprietary Adobe `.icc` files (violating open-source licensing).

| Dimension | Empirical Reality (2025–2026 Journals) | FigSmith Architectural Decision |
| :--- | :--- | :--- |
| **Do major journals want RGB or CMYK?** | *Nature*, *Cell*, *Science*, *PNAS*, *eLife*, *PLOS*, *NIH*, and *bioRxiv* ALL explicitly prefer or require **sRGB** (tagged with an ICC profile). Over 95% of consumption is digital, and fluorescence greens/magentas/cyans sit far outside CMYK ink gamut—pre-converting to CMYK permanently destroys vibrancy. Publishers run press-specific RIP separation for print runs. | **V1 Default: Tagged sRGB everywhere** (PDF, TIFF, PNG, SVG) + **V1 CMYK Gamut-Warning Soft-Proof Overlay** in Studio (highlights hyper-saturated RGB colors that will shift noticeably in CMYK offset printing, using pure-Rust math). |
| **When IS true CMYK genuinely required?** | Select legacy society journals (certain clinical pathology, chemistry, and medical print journals), textbook publishers (PDF/X-1a), and some university poster print shops requesting CMYK TIFF/PDF. | **V1.1 Opt-In True ICC CMYK Export:** Pure-Rust **`moxcms 0.9.3`** (`BSD-3-Clause OR Apache-2.0`) + **`krilla::color::cmyk::Color`** + **`tiff::encoder::colortype::CMYK8`**, paired strictly with **clean-room `CC0-1.0` ICC profiles** synthesized from public CGATS **FOGRA39** (EU) & **SWOP 2006 / GRACoL** (US) characterization datasets (zero Adobe/ECI EULA contamination!). |

---

#### Target D: Native Editable PowerPoint (`.pptx`) & macOS Keynote Handoff (`crates/figsmith-export/src/pptx.rs`)

Scientists constantly repurpose manuscript figures for lab meetings, thesis defenses, and R01 talks. BioRender exports flat rasters or uneditable PDFs—forcing trainees to draw ugly white boxes over old labels in PowerPoint. FigSmith exports **true native OOXML `.pptx`** in pure Rust (`zip 9.10` + `quick-xml 0.42`, zero LibreOffice/Python/Node):

- **Exact EMU Coordinate Mapping:** `1 mm = 36,000 EMU`, `1 pt = 12,700 EMU`, `1 in = 914,400 EMU`. Supports three slide modes: **16:9 Widescreen** (`12,192,000 × 6,858,000 EMU`, figure auto-centered with title headroom), **4:3 Classic**, or **1:1 Physical Artboard** (`w_mm * 36000 × h_mm * 36000 EMU`).
- **Dual-Fidelity Hybrid Mapping:**
  1. **Editable Native DrawingML (`<p:sp>`, `<p:cxnSp>`):** Every text label, panel header (`a, b, c`), title, callout box, scale bar + caption, geometric box/circle/rounded-rect, and straight/elbow/curved connector arrow exports as a **real native PowerPoint object** (`<a:txBody>` with exact font family, size in hundredths of a point `sz="700"` = 7 pt, bold/italic, sub/superscript `baseline="-25000"`/`"30000"`, exact RGB `<a:srgbClr>`, and `<a:headEnd>`/`<a:tailEnd>` arrowheads). PIs can double-click and edit any typo or recolor any arrow natively in PowerPoint, Keynote, or Google Slides!
  2. **Scalable Vector Icons & Linked Panels via Dual-Layer `asvg:svgBlip` (`<p:pic>`):** Complex biological icons, procedural phospholipid bilayers, DNA helices, PDB ribbons, and linked BioSuite plots embed as `<p:pic>` elements using Microsoft's official OOXML SVG Blip extension (`uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}"`, `xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main"`):
     ```xml
     <p:blipFill>
       <!-- Mandatory 300 DPI lossless PNG fallback for Keynote, Google Slides, PPT 2016 -->
       <a:blip r:embed="rIdPng1">
         <a:extLst>
           <a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">
             <!-- Crisp infinite vector SVG for PowerPoint 2019 / 365 (macOS & Windows) -->
             <asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" r:embed="rIdSvg1"/>
           </a:ext>
         </a:extLst>
       </a:blip>
       <a:stretch><a:fillRect/></a:stretch>
     </p:blipFill>
     ```
     - In **PowerPoint 2019+/365 (macOS & Windows)**: icons render as crisp infinite vectors AND users can right-click *"Convert to Shape"* to ungroup sub-paths!
     - In **Apple Keynote & Google Slides**: because `asvg:svgBlip` is a Microsoft extension namespace, Keynote cleanly falls back to the paired **300 DPI lossless PNG** (`rIdPng1`) while keeping **100% of FigSmith's text labels, callouts, panel letters, and arrows natively editable** as DrawingML shapes!
  3. **Panel Grouping (`<p:grpSp>`):** Each multi-panel container (`Panel a`, `Panel b`) is grouped so speakers can animate panels sequentially with PowerPoint/Keynote *Appear* builds!
- **First-Class macOS Keynote & Illustrator Clipboard Handoff:**
  - On macOS Desktop (`apps/desktop`), **⌘⇧C ("Copy Vector for Keynote / Illustrator")** populates `NSPasteboard` simultaneously with four flavors:
    1. `com.adobe.pdf` (lossless `krilla` vector PDF — **Apple Keynote pastes `com.adobe.pdf` as infinitely scalable native CoreGraphics vector!**),
    2. `public.svg-image` (editable SVG for Illustrator, Affinity, Figma),
    3. `public.png` (300 DPI Retina PNG for Slack, Notion, Mail, Word),
    4. `com.bioforhumanity.figsmith.nodes+json` (lossless round-trip paste inside FigSmith).

---

## 2. "Reviewer #2" Pre-Submission Figure Compliance & Integrity Auditor (`crates/figsmith-audit`)

Harmonizing with sibling `Pixelogy`'s `INT-001`–`INT-011` imaging integrity engine and `SigCurve`'s 10-point statistical peer-review auditor, FigSmith introduces a deterministic, zero-LLM **15-rule Figure Compliance & Integrity Auditor (`FIG-001`–`FIG-015`)**. It runs locally in `< 50 ms` on every figure (and on entire manuscript folders via `figsmith audit`), produces a `0–100` readiness score, exits with code **`4`** on blocking `ERROR` findings in CI/CLI pipelines (matching `pixelogy audit` & `pixelogy scan-manuscript`), and attaches deterministic **1-click Auto-Fix patches** wherever safe.

### 2.1 Complete 15-Rule Matrix (`FIG-001` through `FIG-015`)

| Rule ID | Rule Name | Default Severity | Deterministic Detection Criterion | Auto-Fix Available? |
| :--- | :--- | :--- | :--- | :--- |
| **`FIG-001`** | **Effective Print Font Size** | `ERROR` / `WARNING` | Computes exact compounded scale for every native `TextNode` AND every `<text>` inside linked BioSuite SVGs: `effective_pt = nominal_pt × min(|sx|, |sy|) × panel_scale`. Flags `< spec.min_font_pt` (e.g., `< 5.0 pt` Nature/Science, `< 6.0 pt` Cell/PNAS/eLife) as `ERROR`; `< spec.min_font_pt + 1.0 pt` (e.g., `< 6.0 pt` Nature, `< 7.0 pt` NIH) as `WARNING`. | Yes (clamps text to journal floor + re-runs overlap check) |
| **`FIG-002`** | **Typography & Missing-Glyph ("Tofu") Check** | `ERROR` / `WARNING` | Checks every character codepoint against `ttf-parser`/`skrifa` cmap tables of the resolved primary + `STIX Two Math` fallback fonts (`ERROR` if any glyph missing). Flags serif/decorative body fonts on strict sans-serif journals, or non-Arial/Times/Symbol fonts on `plos-pace` (`WARNING`/`ERROR`). | Yes (normalizes family to `Liberation Sans` + `STIX Two Math`) |
| **`FIG-003`** | **Embedded Raster Resolution & Aspect Integrity** | `ERROR` / `WARNING` | For every `RasterNode` & raster `LinkedPanelNode`, computes `dpi_x = px_w / (w_mm / 25.4)` and `dpi_y = px_h / (h_mm / 25.4)`. Flags `min(dpi_x, dpi_y) < spec.min_dpi` (`< 300` journals / `< 150` posters) as `ERROR`; `< 600` on line-art tagged rasters as `WARNING`; `> 600` on `plos-pace` as `ERROR`; non-isotropic stretch `|dpi_x / dpi_y - 1.0| > 0.02` as `ERROR` (catches accidentally warped blots/microscopy!). | Partial (reset isotropic aspect ratio; flags re-export if source too low-res) |
| **`FIG-004`** | **Colorblind Safety (Viénot/Brettel CVD + Red/Green Adjacency)** | `ERROR` / `WARNING` | Simulates all categorical palette colors, strokes, legend swatches, and raster LUT metadata in linear-RGB **Viénot (1999)** Protanopia & Deuteranopia, **Brettel (1997)** two-plane Tritanopia, and **Rec. 709 Grayscale** (identical math to Pixelogy `integrity.rs`!). Computes pairwise **CIEDE2000 `ΔE2000`**; flags indistinguishable categorical pairs (`ΔE2000 < 12.0` under Protanopia/Deuteranopia or `< 8.0` on NIH monochrome) and explicitly alerts **Red + Green adjacency** (two touching/overlapping/legend-paired red/green fills or fluorescence channels) as `ERROR` (on Nature/Cell/NIH) or `WARNING`. | Yes (1-click remap to Okabe–Ito / Paul Tol / Magenta–Cyan fluorescence palette) |
| **`FIG-005`** | **Overlapping Text & Clipped Labels** | `ERROR` | Computes exact shaped bounding boxes (`ttf-parser` glyph advances + ascender/descender + rotation OBB) for all text nodes & linked SVG labels without requiring a browser DOM. Flags pairwise text-vs-text intersection (`area > 0.25 mm²` or `IoU > 0.02`), text crossing panel borders/clip rects (`overflow > 0.2 mm`), or labels obscured by opaque foreground shapes. | Yes (deterministic greedy nudge + label repel solver) |
| **`FIG-006`** | **Artboard Print Dimensions, Bleed & Margin Guard** | `ERROR` / `WARNING` | Verifies `artboard.widthMm` matches journal preset column width (`±0.5 mm`) and `heightMm <= spec.max_height_mm` (`WARNING` above caption-safe height e.g., `170 mm` Nature; `ERROR` above full-page max `247 mm`). Flags non-bleed geometry extending outside artboard bounds `[0, W] × [0, H]` or violating NIH `0.5 in` margin safety. | Yes (snap artboard to exact column width or fit content with margin) |
| **`FIG-007`** | **Panel Label Sequence, Casing & Grid Alignment** | `ERROR` / `WARNING` | Inspects all `PanelFrameNode` labels: verifies journal casing (`a, b, c` bold lowercase for Nature vs `A, B, C` bold uppercase for Cell/Science/PNAS/eLife), flags duplicate (`a, b, b`) or skipped (`a, b, d`) sequence letters (`ERROR`), flags inconsistent panel-letter font sizes (`WARNING`), and catches sub-millimeter row/column misalignment jitter (`0.25 mm < Δ < 3.5 mm` between aligned panel origins, `WARNING`). | Yes (auto-resequence, re-case, normalize pt size, and snap-align grid) |
| **`FIG-008`** | **Hairline Stroke Dropout & Text Contrast Legibility** | `ERROR` / `WARNING` | Flags rendered stroke widths `< 0.25 pt` (`ERROR` — drops out in print/PDF viewers) or `< 0.5 pt` (`WARNING` on *Science*/*Cell*). Checks WCAG-style relative luminance contrast of text against local background/panel color (`< 3.0:1` `ERROR`, `< 4.5:1` `WARNING` — catches black labels over dark microscopy images!). | Yes (clamp min stroke to `0.5 pt`; add dark/light halo or flip label ink) |
| **`FIG-009`** | **Missing Scale Bar on Linked Microscopy Panels** | `ERROR` | Inspects every `LinkedPanelNode` from `Pixelogy` (`modality: fluorescence | brightfield | histology | em | spatial_if`) or user-tagged microscopy `RasterNode`. Requires either an attached calibrated `ScaleBarNode` with physical unit (`nm`, `µm`, `mm`) or verified embedded scale bar metadata from Pixelogy (`INT-006`), AND verifies panel resize didn't desync scale-bar calibration (`umPerPx`). | Yes (auto-inserts calibrated vector `ScaleBarNode` from Pixelogy `umPerPx`) |
| **`FIG-010`** | **Asset License Purity & Automatic CC-BY Attribution Ledger** | `ERROR` / `INFO` | Audits SPDX license of every placed `IconNode`, `PdbNode`, and template asset. Hard `ERROR` on any non-allowlisted license (`GPL`, `LGPL`, `CC-BY-NC`, `CC-BY-SA`, `Proprietary`, `Unknown`). Emits deterministic deduplicated Attribution Ledger (`CC0-1.0`, `CC-BY-4.0`, `MIT`) and copy-paste journal figure legend credit (`INFO`). | No (requires replacing forbidden asset with verified catalog icon) |
| **`FIG-011`** | **Stale or Broken BioSuite Linked Panel Provenance** | `ERROR` / `WARNING` | Verifies every `LinkedPanelNode`'s `sourceFile` SHA-256 against stored `sourceSha256` and upstream raw-data hashes. Flags `SOURCE_MODIFIED_STALE` (`WARNING` — e.g., a co-author updated a `SigCurve` fit or `FlowCyto` gate without refreshing the figure!), `MISSING_SOURCE_FILE` (`INFO` when sharing portable `.figsmith` offline with intact cached preview, `WARNING` in local strict mode), or `HASH_MISMATCH_TAMPERED` (`ERROR`). | Yes (1-click "Refresh All Linked Panels") |
| **`FIG-012`** | **Upstream BioSuite Scientific Integrity Roll-Up** | `ERROR` / `WARNING` | Reads `upstreamProvenance.auditSummary` attached to every `LinkedPanelNode` and surfaces unresolved upstream flags directly in FigSmith: Pixelogy (`INT-001` saturation, `INT-002` gamma, `INT-004` unannotated blot splice, `INT-005` tight blot crop), SigCurve (pseudoreplication, failed normality/outlier audit), FlowCyto (PeacoQC fail, FMO leakage > 1%), pStash (failed Sanger verification). Prevents visually polishing a scientifically flawed panel! | Link ("Open in Pixelogy / SigCurve / FlowCyto to resolve") |
| **`FIG-013`** | **Local Cross-Panel & Intra-Panel Duplication Screening (Pixelogy Bridge)** | `ERROR` | Screens all embedded raster & linked microscopy/blot panels (across the current figure OR across an entire manuscript directory of `.figsmith` files!) for accidental exact, cropped, or 8-orientation dihedral (0°/90°/180°/270° + flips) panel duplication AND 1D blot splice seams. Delegates to **Pixelogy's Local Manuscript Integrity Scanner** (`:47851` RPC or `pixelogy-hpc scan-manuscript`, proven `100%` recall / `0%` FP) with a built-in pure-Rust `dHash + 8-orientation NCC` fallback inside `figsmith-audit` when Pixelogy isn't installed — **100% local, zero cloud upload**. | No (highlights suspect panel pair with exact NCC score & transform) |
| **`FIG-014`** | **Target Format & PLOS-PACE Production Preflight** | `ERROR` / `WARNING` | Validates export-specific production rules: PLOS-PACE (`300–600 DPI`, 8-bit RGB, zero alpha, zero layers, estimated LZW TIFF size `≤ 10 MB`), Nature/Cell editable-text compliance (warns if `outline_text = true`), zero lossy JPEG re-encoding of scientific rasters, and zero `<foreignObject>` nodes. | Yes (applies journal-compliant export profile flags) |
| **`FIG-015`** | **Aspect Distortion, Connector Clutter & Caption Completeness** | `WARNING` / `INFO` | Flags unintentional non-uniform scaling (`|sx/sy - 1.0| > 0.03`) on biological icons or linked plots (prevents squashed antibodies or distorted bar charts!), detects excessive connector edge crossings (`> 4` crossings in a single schematic zone), and (when optional legend text is provided) flags panel letters referenced in the figure but missing from the caption or vice versa. | Yes (reset uniform icon scale / route orthogonal connectors) |

### 2.2 Viénot (1999) / Brettel (1997) CVD Simulation Math (`FIG-004`)
To guarantee `0`-bit algorithmic drift between `Pixelogy` and `FigSmith`, `crates/figsmith-audit/src/cvd.rs` uses the exact linearized sRGB (`srgb_to_linear` → 3×3 matrix → `linear_to_srgb`) transforms already verified in `Pixelogy/crates/pixelogy-engine/src/integrity.rs`:

- **Protanopia (Viénot 1999):** `L' = 0.152286 R + 1.052583 G - 0.204868 B`, `M' = 0.114503 R + 0.786281 G + 0.099216 B`, `S' = -0.003882 R - 0.048116 G + 1.051998 B`.
- **Deuteranopia (Viénot 1999):** `L' = 0.367322 R + 0.860646 G - 0.227968 B`, `M' = 0.280085 R + 0.672501 G + 0.047413 B`, `S' = -0.011820 R + 0.042940 G + 0.968881 B`.
- **Tritanopia (Brettel 1997 exact two-half-plane projection):** Split along the D65 white continuity plane `p = 0.34478 R - 0.24645 G - 0.09833 B`: half-plane `p ≥ 0` uses `(1.01354, 0.14268, -0.15622; -0.01181, 0.87561, 0.13619; 0.07707, 0.81208, 0.11085)` and `p < 0` uses `(0.93337, 0.19999, -0.13336; 0.05809, 0.82565, 0.11626; -0.37923, 1.13825, 0.24098)`.
- **Red/Green Adjacency Detection:** Beyond global palette pair checks, FigSmith builds a spatial adjacency graph of touching/overlapping nodes and legend items; any pair with one red-dominant hue (`R ≥ 0.70, G ≤ 0.25, B ≤ 0.25`) and one green-dominant hue (`G ≥ 0.65, R ≤ 0.25, B ≤ 0.25`), OR any two distinct legend/category entries whose simulated Protanopia/Deuteranopia **CIEDE2000 `ΔE2000 < 12.0`**, triggers `FIG-004` with exact hex pairs and a 1-click Okabe–Ito / Paul Tol substitution patch.

### 2.3 Automatic CC-BY Attribution & License Ledger (`FIG-010`)
One of the hidden legal landmines of open scientific icon packs (Bioicons mixes `CC0-1.0`, `CC-BY-3.0`, `CC-BY-4.0`, and `MIT`; Servier Medical Art is `CC-BY-4.0`; Reactome is `CC-BY-4.0`; NIH BioArt is `CC0-1.0` / Public Domain) is forgetting required `CC-BY` attribution in published manuscripts. FigSmith automates compliance:

1. **Ingress Firewall:** Every icon pack shipped or imported passes an automated SPDX gate allowing ONLY `CC0-1.0`, `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `CC-BY-3.0`, and `CC-BY-4.0`. Any `CC-BY-NC`, `CC-BY-SA`, `GPL`, or unlicensed asset is rejected at ingest and flagged `ERROR` by `FIG-010`.
2. **Live Deduplicated Ledger:** Every `IconNode` carries immutable `{ iconId, pack, author, spdx, sourceUrl, sha256 }`. FigSmith aggregates all icons in the scene and renders:
   - **Copy-Paste Journal Credit (Markdown / Plain Text):**  
     > *"Schematic elements in Fig. 1a were created with FigSmith (MIT) using vector icons from NIH BioArt (CC0-1.0), Servier Medical Art via Bioicons (CC-BY 4.0, https://smart.servier.com), and the Reactome Icon Library (CC-BY 4.0, https://reactome.org/icon-lib)."*
   - **Zero-Attribution Fast Path:** If a researcher restricts the icon browser filter to **"CC0 / Public Domain Only"** (NIH BioArt + CC0 Bioicons + procedural primitives + PDB), the ledger explicitly confirms: *"All elements are CC0-1.0 / MIT — zero third-party attribution required."*
   - **Embedded Ledger:** Automatically written into PDF XMP metadata, SVG `<metadata>`, and `ATTRIBUTION.md` inside submission ZIP bundles.

### 2.4 Cryptographic Provenance Chain & Pixelogy Duplication Bridge (`FIG-011`–`FIG-013`)
FigSmith closes the final link in Bio for Humanity's end-to-end **Raw Instrument → Published Figure** provenance chain:

```mermaid
flowchart LR
    P["pStash<br/>.dna / .pstash.json<br/>SHA-256 + Sanger QC"] --> F["FigSmith .figsmith<br/>LinkedPanelNode[]<br/>(Cached SVG/PNG + SHA-256)"]
    FC["FlowCyto<br/>.fcs + .flowcyto.json<br/>SHA-256 + PeacoQC/FMO"] --> F
    SC["SigCurve<br/>.sigcurve.json + R/Py script<br/>SHA-256 + Stats Audit"] --> F
    PX["Pixelogy<br/>Raw 16-bit TIFF/CZI + .pixelogy.json<br/>SHA-256 + INT-001..011"] --> F
    F -->|"FIG-013 Local RPC (:47851)<br/>or pixelogy-hpc scan-manuscript"| SCAN["Pixelogy Local Manuscript<br/>Integrity Scanner<br/>(100% Recall / 0% FP / 0 Cloud)"]
    F --> OUT["Publication Bundle<br/>PDF + PLOS TIFF + SVG + PPTX<br/>+ PROVENANCE.json + ATTRIBUTION.md"]
```

---

## 3. Live Open BioSuite Interop Bridges (`:47861` ↔ `:47821` / `:47831` / `:47841` / `:47851`)

### 3.1 Verified Bio for Humanity Suite Port & Discovery Registry

Inspection of all four sibling repositories confirmed the exact loopback topology and runtime discovery files FigSmith must interoperate with on Day 1:

| Suite Instrument | Role | Loopback Port(s) | Runtime Discovery File (`0600`) | Workspace / Native Formats | Verified Export / CLI Hook |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`pStash`** | Cloning & Plasmids | `:47821` (WS) | `~/.pstash/ws-bridge.json` *(schema: `{ port, token, pid }`)* | `.pstash.json`, `.dna`, `.gb`, `.ab1` | `pstash export <file> --format svg --theme light --out <path>` |
| **`FlowCyto`** | Cytometry & Spatial Gating | `:47831` (WS) · `:47832` (HTTP MCP) | `~/.flowcyto/desktop-runtime.json` | `.flowcyto.json`, `.fcs` (2.0–3.2), `.wsp` | `flowcyto` CLI + `flowcyto-mcp` `plot(format="svg")` |
| **`SigCurve`** | Biostatistics & Graphing | `:47841` (WS) · `:47842` (HTTP MCP) | `~/.sigcurve/desktop-runtime.json` | `.sigcurve.json`, `.pzfx`, `.prism` | `sigcurve plot <file> --journal <preset> --out <path.svg>` |
| **`Pixelogy`** | Bio-Imaging & Integrity | `:47851` (Unified WS + HTTP MCP + `/api/*`) | `~/.pixelogy/desktop-runtime.json` | `.pixelogy.json`, `.tif`/OME-TIFF/CZI/ND2/LIF | `pixelogy-hpc export-figure` & `pixelogy-hpc scan-manuscript` |
| **`FigSmith`** | **Scientific Figures & Plates** | **`:47861`** (Unified WS + HTTP MCP + `/api/*`) · *`:47862` standalone fallback* | **`~/.figsmith/desktop-runtime.json`** | **`.figsmith`** (canonical JSON), `.svg`, `.pdf`, `.tiff`, `.pptx` | **`figsmith export` · `figsmith audit` · `figsmith refresh`** |

> **Critical Compatibility Catch from Sibling Code Inspection:** `pStash` writes `~/.pstash/ws-bridge.json` (`{ port, token, pid }`), `SigCurve` writes `~/.sigcurve/desktop-runtime.json` (`{ version: "1", pid, wsUrl, handoffToken }`), and `Pixelogy` writes `~/.pixelogy/desktop-runtime.json` (`{ version: 1, app, appVersion, pid, startedAt, wsUrl, mcpHttpUrl, handoffToken, privacyMode, protocols }`). FigSmith's `BioSuiteDiscoveryClient` (`crates/figsmith-bridge`) explicitly parses **all three schema variants** seamlessly!

### 3.2 Canonical `.figsmith` JSON Scene-Graph Format (`figsmith-v1.0.0`)

Every `.figsmith` file is **plain-text, canonicalized, Git-diffable JSON** (sorted object keys, 2-space indent, deterministic 3-decimal `mm` coordinates). Large cached raster previews (`> 64 KB`) can be stored inline (portable single-file mode) OR externalized into a content-addressed `.figsmith-cache/<sha256>.png` sidecar (Git-friendly mode) so `git diff fig1.figsmith` displays crystal-clear semantic diffs (e.g., moved label, updated linked panel SHA-256, switched journal preset).

```json
{
  "schemaVersion": "figsmith-v1.0.0",
  "documentId": "fig-01-lnp-crispr-efficacy",
  "title": "Figure 1: Hepatocyte-targeted LNP CRISPR-Cas9 editing in vivo",
  "journalPreset": "nature-2col",
  "artboard": {
    "widthMm": 183.0,
    "heightMm": 135.0,
    "unit": "mm",
    "backgroundHex": "#FFFFFF",
    "bleedMm": 0.0
  },
  "theme": {
    "paletteId": "okabe-ito-light",
    "fontPrimary": "Liberation Sans",
    "fontMathFallback": "STIX Two Math",
    "tokens": {
      "--ink-primary": "#111827",
      "--membrane-head": "#0072B2",
      "--membrane-tail": "#56B4E9",
      "--accent-positive": "#009E73",
      "--accent-highlight": "#D55E00"
    }
  },
  "layers": [
    { "id": "layer-panels", "name": "Panel Frames & Linked Data", "visible": true, "locked": false },
    { "id": "layer-schematic", "name": "Panel a Schematic", "visible": true, "locked": false },
    { "id": "layer-annotations", "name": "Labels & Connectors", "visible": true, "locked": false }
  ],
  "nodes": [
    {
      "id": "panel-a",
      "type": "panel_frame",
      "layerId": "layer-panels",
      "label": "a",
      "labelStyle": { "fontPt": 8.0, "bold": true, "case": "lowercase", "offsetMm": [1.5, 4.0] },
      "boundsMm": { "x": 2.0, "y": 2.0, "w": 88.0, "h": 62.0 }
    },
    {
      "id": "icon-hepatocyte-membrane",
      "type": "procedural_membrane",
      "layerId": "layer-schematic",
      "parentId": "panel-a",
      "style": "phospholipid_bilayer",
      "backbonePathMm": "M 8 36 C 30 28, 58 28, 82 36",
      "headRadiusMm": 0.85,
      "thicknessMm": 3.4,
      "headFillToken": "--membrane-head",
      "tailStrokeToken": "--membrane-tail",
      "dockSlots": [{ "id": "slot-ldlr", "t": 0.52, "gapMm": 4.2 }]
    },
    {
      "id": "icon-lnp-1",
      "type": "icon",
      "layerId": "layer-schematic",
      "parentId": "panel-a",
      "iconId": "bioicons:servier:lipid-nanoparticle-v1",
      "license": {
        "spdx": "CC-BY-4.0",
        "pack": "bioicons-servier",
        "author": "Servier Medical Art",
        "sourceUrl": "https://smart.servier.com",
        "assetSha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
      },
      "transform": { "xMm": 36.0, "yMm": 14.0, "wMm": 14.0, "hMm": 14.0, "rotationDeg": 0.0 },
      "colorOverrides": { "--primary": "--accent-highlight" }
    },
    {
      "id": "panel-b-sigcurve",
      "type": "linked_panel",
      "layerId": "layer-panels",
      "label": "b",
      "boundsMm": { "x": 93.0, "y": 2.0, "w": 88.0, "h": 62.0 },
      "link": {
        "sourceApp": "sigcurve",
        "sourceFile": "../analysis/lnp_dose_response.sigcurve.json",
        "sourceSha256": "7f83b1657ff1fc53b92dc18148a1d65dfc2d4b1fa3d677284addd200126d9069",
        "targetSelector": { "kind": "sigcurve_plot", "plotId": "plot-ic50-superplot" },
        "renderFormat": "svg",
        "exportParams": { "journalPreset": "nature-1col", "widthMm": 86.0, "heightMm": 58.0, "fontFamily": "Liberation Sans" },
        "cachedPreview": {
          "storage": "inline_utf8",
          "mimeType": "image/svg+xml",
          "sha256": "a4d9f10c39b08e99d43d7b3a17f0f2f71c4bc4a7b79e3b3f0e06e4742d1a0b31",
          "refreshedAt": "2026-12-20T13:30:00Z",
          "content": "<svg width=\"86mm\" height=\"58mm\" viewBox=\"0 0 86 58\">...</svg>"
        },
        "upstreamProvenance": {
          "appVersion": "0.2.0",
          "rawInputSha256s": ["9c56cc51b374c3ba189210d5b6d4bf57790d351c96c47c02190ecf1e430635ab"],
          "reproScriptSha256": "4b227777d4dd1fc61c6f884f48641d02b4d121d3fd328cb08b5531fcacdabf8a",
          "auditScore": 98,
          "unresolvedErrors": 0,
          "unresolvedWarnings": 0
        }
      }
    },
    {
      "id": "panel-c-pixelogy",
      "type": "linked_panel",
      "layerId": "layer-panels",
      "label": "c",
      "boundsMm": { "x": 2.0, "y": 68.0, "w": 88.0, "h": 64.0 },
      "link": {
        "sourceApp": "pixelogy",
        "sourceFile": "../imaging/liver_section_confocal.pixelogy.json",
        "sourceSha256": "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae",
        "targetSelector": { "kind": "pixelogy_figure_panel", "panelId": "if-merge-gfp-dapi" },
        "renderFormat": "png8",
        "exportParams": { "dpi": 300, "lutLockedGroup": "grp-liver-if", "includeScaleBar": false },
        "cachedPreview": {
          "storage": "sidecar",
          "relativePath": ".figsmith-cache/3a7bd3e2360a3d29eea436fcfb7e44c735d117c42d1c1835420b6b9942dd4f1b.png",
          "mimeType": "image/png",
          "nativePx": [1039, 756],
          "sha256": "3a7bd3e2360a3d29eea436fcfb7e44c735d117c42d1c1835420b6b9942dd4f1b",
          "refreshedAt": "2026-12-20T13:31:00Z"
        },
        "upstreamProvenance": {
          "appVersion": "0.1.0",
          "modality": "fluorescence",
          "umPerPx": 0.325,
          "rawInputSha256s": ["d4735e3a265e16eee03f59718b9b5d03019c07d8b6c51f90da3a666eec13ab35"],
          "unresolvedErrors": 0,
          "unresolvedWarnings": 0
        }
      }
    },
    {
      "id": "scalebar-panel-c",
      "type": "scale_bar",
      "layerId": "layer-annotations",
      "attachedToPanelId": "panel-c-pixelogy",
      "physicalLengthUm": 50.0,
      "labelText": "50 µm",
      "fontPt": 6.5,
      "positionAnchor": "bottom-right",
      "insetMm": [3.0, 3.0],
      "colorHex": "#FFFFFF"
    }
  ],
  "provenance": {
    "createdWith": "FigSmith 0.1.0",
    "historyChain": []
  }
}
```

### 3.3 One-Click "Refresh All Linked Panels" (3-Tier Resolution Cascade)

When Reviewer #2 asks to change a `FlowCyto` lymphocyte gate, re-fit a `SigCurve` 4PL IC50 curve with ROUT outlier flagging, swap a `pStash` promoter annotation, or adjust contrast across a locked `Pixelogy` `DisplayGroup`, the scientist clicks **Refresh All Linked Panels** (or runs `figsmith refresh fig1.figsmith` / MCP `refresh_linked_panels`):

1. **Tier 1 — Live Loopback RPC (`< 150 ms`):** Reads the sibling's `0600` runtime discovery file, checks PID liveness, authenticates using the `handoffToken` bearer header, and pulls fresh SVG/PNG + updated `upstreamProvenance` directly from the running Desktop app (`:47841` SigCurve, `:47831` FlowCyto, `:47851` Pixelogy, `:47821` pStash). Conversely, every sibling app can push live panels directly into FigSmith (`figsmith-panel-push-v1` → `http://127.0.0.1:47861/api/biosuite/push` or `ws://127.0.0.1:47861`), automatically inserting or updating the `LinkedPanelNode` in-place while preserving user-added FigSmith callouts, arrows, and panel letters!
2. **Tier 2 — Deterministic Headless Sibling CLI Fallback (Works When Sibling App Is Closed):** If the sibling Desktop app isn't running, FigSmith resolves the sibling CLI via safe executable allowlist (zero shell interpolation / `Command::new` argv array only!) and renders fresh output at FigSmith's exact physical panel dimensions:
   - **SigCurve:** `sigcurve plot <sourceFile> --journal <preset> --out <tmp.svg>` + `sigcurve audit <sourceFile> --json`
   - **Pixelogy:** `pixelogy-hpc export-figure <scene.json> --format svg|tiff --out <tmp>` + `pixelogy-hpc audit <sourceFile> --json`
   - **pStash:** `pstash export <sourceFile> --format svg --theme light --out <tmp.svg>`
   - **FlowCyto:** `flowcyto analyze <fcs> --workspace <sourceFile> --json` + SVG plot render
3. **Tier 3 — Offline Cached Preview (Web Studio / Collaborator Portability):** If neither the sibling app nor local source file is available (e.g., a co-author opening `.figsmith` in the browser Web Studio), FigSmith renders `cachedPreview` cleanly with a subtle status pill (`Cached · Verified 2026-12-20`)—never displaying broken red X boxes!

### 3.4 Hardened Loopback Bridge Security (`127.0.0.1:47861`)

Matching the exact security invariants audited across `Pixelogy` (`bridge.rs`), `SigCurve` (`ws_bridge.rs`), `FlowCyto` (`ws_bridge.rs`), and `pStash` (`mcp_bridge.rs`):

- **Strict Loopback Bind Only:** Hard-rejects any bind host other than `127.0.0.1` (`assert_loopback_bind_host`). Ephemeral port fallback (`0`) is allowed if `:47861` is occupied, writing the actual bound port to `~/.figsmith/desktop-runtime.json`.
- **Owner-Only `0700` / `0600` Credentials:** `~/.figsmith/` created `0700`; `~/.figsmith/mcp-token` (256-bit OS CSPRNG hex) and `~/.figsmith/desktop-runtime.json` written atomically via `create_new(true).mode(0o600)` + `sync_all()` + atomic rename, refusing symlinks or directories, and cleaned up on drop **only if stored PID matches `std::process::id()`**.
- **Pre-Auth `Host` & `Origin` `403` Firewall (DNS Rebinding & CSWSH Defense):**
  - Executed **before** bearer token check or request body reads.
  - `Host` MUST match `127.0.0.1:<bound_port>`, `localhost:<bound_port>`, or `[::1]:<bound_port>` (rejecting control chars, whitespace, `@`, `/`, `?`, `#`).
  - `Origin` MUST be absent (native CLI / MCP STDIO / Rust peer apps) OR match `tauri://localhost`, `http://tauri.localhost` (Windows WebView2), `https://tauri.localhost`, `http://127.0.0.1[:port]`, `http://localhost[:port]`, or `http://[::1][:port]`. Explicitly returns `403 FORBIDDEN_ORIGIN` on `null`, `https://*`, or `http://localhost.evil.com`.
- **Constant-Time Auth & Resource Bounds:** `Authorization: Bearer <token>` verified via constant-time byte XOR (`timing_safe_eq`). Request limits: `4 MiB` JSON MCP/bridge requests, `32 MiB` raster panel transfers (`HTTP 413`), `16` max concurrent WebSocket clients, `5 s` handshake timeout, `60 s` read idle timeout, `Cache-Control: no-store`, `Vary: Origin`.

---

## 4. AI-Native MCP Server (`figsmith-mcp`) — Turning AI Agents Into a Distribution Engine

### 4.1 Architecture: Single-Binary Rust MCP (`rmcp 3.16.0`)

Whereas earlier BioSuite apps built TypeScript MCP servers (`@sigcurve/mcp-server`, `@flowcyto/mcp-server`, `@pixelogy/mcp-server`), FigSmith's core scene graph, layout engine, auditor, and exporter are **100% pure Rust**. Implementing `figsmith-mcp` directly inside the `figsmith` Rust CLI binary using the official **`rmcp 3.16.0`** (`Apache-2.0`) SDK delivers three decisive advantages:

1. **Zero Runtime Dependencies:** Scientists installing FigSmith Desktop or the `figsmith` binary need **zero Node.js, zero Python, zero Conda** for Claude Desktop, Claude Code, Codex, Cursor, Antigravity, Gemini CLI, or Ollama to connect! (An optional lightweight `npx @figsmith/cli` launcher can still resolve the native binary for npm-first users.)
2. **Sub-10 ms In-Process Rendering & Auditing:** `render_preview_png` and `run_reviewer_audit` invoke `resvg` + `tiny-skia` + `figsmith-audit` directly in memory without IPC serialization or Chromium startup overhead.
3. **Dual Transport + Live 120 Hz Studio Sync:**
   - **STDIO (`figsmith mcp stdio`)**: Default for local CLI/Desktop AI hosts; automatically discovers `~/.figsmith/desktop-runtime.json` and streams real-time CRDT/JSON-Patch canvas updates + `agent_activity` events to `ws://127.0.0.1:47861` so users watch their figure assemble live on screen!
   - **Streamable HTTP (`figsmith mcp http --port 47861`)**: Origin-hardened MCP 2025-03-26 endpoint (`http://127.0.0.1:47861/mcp` inside Desktop, or `:47862/mcp` standalone).
   - Every tool carries official **MCP 2025-03-26 `annotations`** (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`) and standard structured `isError: true` diagnostics.

### 4.2 Complete 36-Tool MCP Catalog

| Category | # | Tool Name | Annotations (`RO / Destr / Idem / Open`) | Purpose & Anti-Hallucination Contract |
| :--- | :---: | :--- | :---: | :--- |
| **A. Discovery & Grounded Search (5)** | 1 | `search_icons` | `T / F / T / F` | Hybrid BM25 + **biological ontology expansion** (MeSH, GO, Cell Ontology, Reactome synonyms: e.g., `"checkpoint blockade"` → `T-cell`, `PD-1`, `PD-L1`, `IgG antibody`, `macrophage`); filters by `spdx` (`cc0_only` toggle) & pack; returns verified `iconId`s + dimensions + license. |
| | 2 | `get_icon_metadata` | `T / F / T / F` | Returns semantic color slots (`--primary`, `--membrane`), default aspect ratio, anchor ports, author, and SPDX license for a verified `iconId`. |
| | 3 | `list_journal_presets` | `T / F / T / F` | Lists all 9 journal/grant/poster specs (`mm`, `pt`, DPI, label casing, PLOS-PACE rules). |
| | 4 | `list_color_palettes` | `T / F / T / F` | Lists CVD-verified palettes (`okabe-ito`, `paul-tol-bright`, `paul-tol-muted`, `nature-sanjana`, `viridis-discrete`, `magenta-cyan-if`). |
| | 5 | `get_privacy_policy` | `T / F / T / F` | Reports active 3-tier Privacy Shield mode (`open_local_default`, `metrics_only_redaction`, `airgapped_local_only`) and whether pixel egress / RCSB fetch is allowed. |
| **B. Document & Plates (5)** | 6 | `create_journal_plate` | `F / F / F / F` | Initializes a new `.figsmith` document sized to an exact `journalPreset` with optional multi-panel grid (`rows × cols`, panel letters auto-cased per journal). |
| | 7 | `open_document` | `T / F / T / F` | Loads an existing `.figsmith` file into the active session (validates schema & hashes). |
| | 8 | `get_scene_summary` | `T / F / T / F` | **Stage-0 (0 vision tokens):** Compact structural JSON tree of artboard, panels, node IDs, exact `mm` bounding boxes, text strings, and link statuses. |
| | 9 | `save_document` | `F / F / T / F` | Atomically saves canonical Git-diffable `.figsmith` JSON (with optional `.bak` backup). |
| | 10 | `manage_layers` | `F / F / T / F` | Create, reorder, rename, lock, or toggle visibility of semantic layers. |
| **C. Grounded Biological Primitives (9)** | 11 | `place_icon` | `F / F / F / F` | Places a **verified catalog `iconId`** only (rejects unknown IDs with top-5 fuzzy matches!) at `(xMm, yMm, wMm)` with aspect-ratio lock & semantic color overrides. |
| | 12 | `draw_membrane` | `F / F / F / F` | Procedural phospholipid bilayer, closed vesicle/liposome, nuclear envelope, or ER/Golgi ribbon along a cubic Bézier spline with configurable `dockSlots` for transmembrane receptors. |
| | 13 | `draw_dna` | `F / F / F / F` | Procedural B-DNA double helix, ssRNA / stem-loop hairpin, chromatin nucleosomes, or CRISPR-Cas9 RNP + sgRNA target duplex with base-pair ticks and highlighted PAM/cut sites. |
| | 14 | `render_pdb_icon` | `F / F / T / T*` | Generates a stylized, journal-clean 2D vector ribbon/surface silhouette SVG from a local `.cif`/`.pdb` file (or opt-in RCSB/AlphaFold accession; **hard-blocked in `airgapped_local_only`**) with chain coloring & PDB DOI/accession provenance. |
| | 15 | `draw_shape` | `F / F / F / F` | Draws precision geometric containers: rounded compartment boxes, dashed ROI zoom frames, ellipses, gradient background zones, or divider lines. |
| | 16 | `add_text_label` | `F / F / F / F` | Places rich scientific text (`<sub>`, `<sup>`, `*italic*`, `**bold**`, Unicode Greek/math) auto-clamped to the active journal's legal `pt` range. |
| | 17 | `connect_nodes` | `F / F / F / F` | Creates semantic biological connectors anchored to node ports: `activation` (`→`), `inhibition` (`⊣`), `catalysis` (`—○`), `transport` (dashed `⇢`), `binding`, or `bidirectional` (`⇌`) with orthogonal/curved auto-routing and optional midpoint label. |
| | 18 | `add_scale_bar` | `F / F / F / F` | Attaches a calibrated vector scale bar (`nm`/`µm`/`mm`) locked to a linked microscopy panel's `umPerPx` metadata so resizing updates bar length accurately! |
| | 19 | `add_annotation_callout` | `F / F / F / F` | Adds publication callouts: zoomed inset zoom-lines, p-value significance brackets (`*`, `**`, `***`, `ns`), or numbered step badges (`① ② ③`). |
| **D. Open BioSuite Interop (4)** | 20 | `get_biosuite_status` | `T / F / T / F` | Probes live loopback ports (`:47821` pStash, `:47831` FlowCyto, `:47841` SigCurve, `:47851` Pixelogy) and installed sibling CLIs. |
| | 21 | `link_biosuite_panel` | `F / F / F / F` | Inserts a `LinkedPanelNode` pointing to a `.sigcurve.json` plot, `.flowcyto.json` gate plot, `.pixelogy.json` microscopy/blot panel, or `.pstash.json`/`.dna` plasmid map—automatically hydrating vector/raster preview + SHA-256 provenance! |
| | 22 | `refresh_linked_panels` | `F / F / T / F` | Executes the 3-tier refresh cascade across one or all `LinkedPanelNode`s and reports hash diffs + any upstream audit changes. |
| | 23 | `run_manuscript_duplication_scan` | `T / F / T / F` | Invokes `Pixelogy`'s 100% local Manuscript Integrity Scanner (`:47851` or `pixelogy-hpc scan-manuscript`, with built-in dHash/NCC fallback) across all embedded rasters in the figure or manuscript folder (`FIG-013`). |
| **E. Layout, Styling & Edits (5)** | 24 | `update_node` | `F / F / T / F` | Updates position, uniform scale, rotation, text, color tokens, or z-order of existing node(s). |
| | 25 | `delete_nodes` | `F / T / T / F` | Removes specified node IDs (and optionally detaches/cleans orphaned connectors). |
| | 26 | `align_distribute` | `F / F / T / F` | Precision alignment (`left`, `center-x`, `right`, `top`, `center-y`, `bottom`), equal spacing (`distribute-h`, `distribute-v`), `grid-pack`, and `snap-panel-labels`. |
| | 27 | `group_nodes` | `F / F / T / F` | Groups/ungroups nodes into reusable biological complexes or panel sub-containers. |
| | 28 | `apply_theme` | `F / F / T / F` | Applies a CVD-safe palette, swaps journal preset (auto-reflowing dimensions & panel label casing), or normalizes all fonts/strokes globally. |
| **F. Visual Self-Critique & Audit (4)** | 29 | `run_reviewer_audit` | `T / F / T / F` | Executes all 15 deterministic rules (`FIG-001`–`FIG-015`), returning `score (0–100)`, blocking `errors[]`, `warnings[]`, exact collision bboxes in `mm`, and auto-fix IDs. |
| | 30 | `apply_audit_fixes` | `F / F / T / F` | Applies safe deterministic fixes returned by `run_reviewer_audit` (font clamps, alignment snaps, CVD palette swaps, stroke floors, panel resequencing). |
| | 31 | `render_preview_png` | `T / F / T / F` | Renders a token-budgeted multimodal `image/png` block (`512–1024 px` max dim, ~250–500 vision tokens) with optional `overlay: "none" | "bounds" | "audit_highlights" | "grid"` so the AI visually inspects spacing, hierarchy, and polish! *(Respects 3-Tier Privacy Shield!)* |
| | 32 | `simulate_cvd_preview` | `T / F / T / F` | Renders a side-by-side or single-mode Viénot/Brettel `Protanopia` / `Deuteranopia` / `Tritanopia` / `Grayscale` preview `image/png` block for visual accessibility sign-off. |
| **G. Export & Attribution (4)** | 33 | `export_figure` | `F / F / T / F` | Exports publication-ready `svg`, `pdf`, `tiff` (PLOS-PACE LZW+Pred2), `png`, or editable `pptx` to a workspace-validated output path; enforces audit gate unless `allowWarnings: true`. |
| | 34 | `export_submission_bundle` | `F / F / T / F` | Emits a complete journal submission `.zip`: vector `PDF`, PLOS-ready `TIFF`, clean `SVG`, lab-meeting `PPTX`, `ATTRIBUTION.md`, `AUDIT_REPORT.json`, and `PROVENANCE.json`. |
| | 35 | `generate_attribution_credit` | `T / F / T / F` | Returns the deduplicated SPDX license table + copy-paste journal figure legend credit (`FIG-010`). |
| | 36 | `push_proposed_layout` | `F / F / F / F` | Stages major AI layout changes into Desktop Studio with `status: "proposed"` for 1-click scientist **Accept / Reject** review (matching Pixelogy's human-in-the-loop guardrail!). |

**8 Live MCP Resources:** `figsmith://document/current`, `figsmith://document/summary`, `figsmith://document/audit`, `figsmith://document/attributions`, `figsmith://document/provenance`, `figsmith://catalog/journals`, `figsmith://catalog/palettes`, `figsmith://biosuite/status`.  
**6 Workflow Prompts:** `build-graphical-abstract`, `assemble-nature-multipanel`, `convert-methods-to-schematic`, `reviewer2-preflight-fix`, `reformat-figure-for-journal`, `prepare-lab-meeting-deck`.

### 4.3 Anti-Hallucination Grounding & Visual Self-Correction Loop

```mermaid
sequenceDiagram
    autonumber
    participant User as Scientist (Claude / Codex / Gemini)
    participant MCP as figsmith-mcp (Pure Rust :47861)
    participant BioSuite as Sibling BioSuite Apps
    participant Studio as FigSmith Desktop (120fps Live Sync)

    User->>MCP: create_journal_plate("nature-2col") + search_icons("LNP hepatocyte CRISPR")
    MCP-->>User: Verified icon IDs (SPDX CC0/CC-BY-4.0) + panel bounds [0 vision tokens]
    User->>MCP: draw_membrane + place_icon + draw_dna + connect_nodes + link_biosuite_panel
    MCP->>BioSuite: Pull live SVG/PNG + SHA-256 provenance (:47841 / :47851)
    MCP-->>Studio: Broadcast JSON-Patch + agent_activity over ws://127.0.0.1:47861
    User->>MCP: run_reviewer_audit()
    MCP-->>User: Found 2 issues: FIG-005 (text overlap in Panel a), FIG-004 (Red/Green adjacency)
    User->>MCP: apply_audit_fixes() + render_preview_png(maxDim=768, overlay="audit_highlights")
    MCP-->>User: Multimodal image/png (~380 vision tokens)
    Note over User: AI visually inspects layout balance, margins & connector routing
    User->>MCP: align_distribute() + update_node() -> run_reviewer_audit()
    MCP-->>User: Score 100/100 (0 errors, 0 warnings) + copy-paste CC-BY credit
    User->>MCP: export_figure("pdf") + export_figure("pptx")
    MCP-->>User: Editable-text Nature PDF + Editable PowerPoint + Attribution Ledger
```

**Why This Architecture Eliminates AI Hallucination:**
- **No Raw Freehand SVG Path Tool:** Agents are structurally prevented from hallucinating malformed mitochondria, 7-fingered mice, or garbled text splines—every object MUST come from (1) a verified catalog `iconId`, (2) a mathematically valid procedural primitive (`draw_membrane`, `draw_dna`, `connect_nodes`), (3) an actual PDB/AlphaFold structure (`render_pdb_icon`), or (4) a cryptographically verified BioSuite data panel!
- **Deterministic Geometry + Multimodal Vision:** Deterministic Rust math (`FIG-001`–`FIG-015`) catches exact sub-millimeter overlaps, font violations, and CVD collisions that multimodal LLMs routinely miss visually, while `render_preview_png` catches high-level aesthetic balance, whitespace symmetry, and storytelling flow that pure rules cannot judge!

### 4.4 One-Command Agent Installer (`figsmith install-agent --target all`)

Following the battle-tested atomic-write + `.bak` backup + surgical JSON/TOML merge pattern established in `Pixelogy` (`agent-installer.ts`) and `SigCurve` (`agent_installer.rs`), `figsmith install-agent --target <host|all> [--scope user|project] [--privacy open|metrics_only|airgapped] [--dry-run]` registers `figsmith` non-destructively without disturbing existing `pstash`, `flowcyto`, `sigcurve`, or `pixelogy` MCP entries:

| Target Host | Format / Root Key | macOS Path | Windows Path | Linux Path | Project Scope (`--scope project`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `claude-code` | JSON (`mcpServers.figsmith`) | `~/.claude.json` | `%USERPROFILE%\.claude.json` | `~/.claude.json` | `./.mcp.json` |
| `claude-desktop` | JSON (`mcpServers.figsmith`) | `~/Library/Application Support/Claude/claude_desktop_config.json` | `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json` *(MSIX)* or `%APPDATA%\Claude\claude_desktop_config.json` | `~/.config/Claude/claude_desktop_config.json` | User-only (skipped cleanly under `--scope project --target all`) |
| `codex` | TOML (`[mcp_servers.figsmith]`) | `~/.codex/config.toml` | `%USERPROFILE%\.codex\config.toml` | `~/.codex/config.toml` | `./.codex/config.toml` |
| `cursor` | JSON (`mcpServers.figsmith`) | `~/.cursor/mcp.json` | `%USERPROFILE%\.cursor\mcp.json` | `~/.cursor/mcp.json` | `./.cursor/mcp.json` |
| `antigravity` | JSON (`mcpServers.figsmith`) | `~/.gemini/config/mcp_config.json` *(+ legacy `~/.gemini/antigravity/mcp_config.json`)* | `%USERPROFILE%\.gemini\config\mcp_config.json` | `~/.gemini/config/mcp_config.json` | `./.agents/mcp_config.json` |
| `gemini-cli` | JSON (`mcpServers.figsmith`) | `~/.gemini/settings.json` | `%USERPROFILE%\.gemini\settings.json` | `~/.gemini/settings.json` | `./.gemini/settings.json` |
| `windsurf` | JSON (`mcpServers.figsmith`) | `~/.codeium/windsurf/mcp_config.json` | `%USERPROFILE%\.codeium\windsurf\mcp_config.json` | `~/.codeium/windsurf/mcp_config.json` | User-only |
| `vscode` | JSON (`servers.figsmith`) | `~/Library/Application Support/Code/User/mcp.json` | `%APPDATA%\Code\User\mcp.json` | `~/.config/Code/User/mcp.json` | `./.vscode/mcp.json` |
| `ollama` | Local Tool Bridge Config | `~/.figsmith/ollama-mcp.json` (auto-defaults to `airgapped_local_only` unless overridden; pins `http://127.0.0.1:11434`) | `%USERPROFILE%\.figsmith\ollama-mcp.json` | `~/.figsmith/ollama-mcp.json` | User-only |
| `chatgpt` | Streamable HTTP Connector Card | Displays loopback connector card (`http://127.0.0.1:47861/mcp` + `0600` bearer token instructions) | Same | Same | User-only |

- Companion command `figsmith init-agent [dir] [--with-project-mcp] [--privacy ...]` writes `AGENTS.md`, `CLAUDE.md`, `SKILL.md`, and optional `.mcp.json` with timestamped `.bak` backups and FigSmith's scientific illustration & license guardrails.

### 4.5 3-Tier Air-Gapped Privacy Shield (Exact Parity with Pixelogy)

Unpublished figures routinely embed clinical microscopy, patient-derived organoids, or proprietary drug-target structures. FigSmith enforces Bio for Humanity's **monotonic, fail-closed 3-Tier Privacy Shield** across Desktop, CLI, and MCP (`FIGSMITH_PRIVACY_TIER` / `~/.figsmith/privacy-policy.json` — malformed config always fails closed to `metrics_only_redaction`!):

| Privacy Tier | Behavior on `render_preview_png` / Visual Previews | External Network (`render_pdb_icon` RCSB Fetch, Updates) | PHI / Local Path Scrubbing & Audit Logging |
| :--- | :--- | :--- | :--- |
| **`open_local_default`** *(default)* | Zero telemetry; token-budgeted `image/png` previews allowed to the user's configured MCP host. | Allowed on explicit user/tool action (RCSB PDB / AlphaFold fetch). | Zero telemetry; local-first. |
| **`metrics_only_redaction`** *(safe for cloud AI on unpublished/clinical data)* | **Redacts all embedded raster microscopy/blot pixels:** Either hard-blocks `image/png` (`PRIVACY_PIXEL_REDACTED`) OR—when `schematicWireframeOnly: true` is opted in—replaces every `RasterNode` / `LinkedPanelNode` bitmap with a **grey placeholder rectangle** showing only pixel dimensions & calibration box so cloud AI can still inspect pure schematic vector layout without ever seeing a single unpublished pixel! | Blocks external image/URL handoffs; blocks RCSB remote fetches unless explicitly allowlisted. | Strips all POSIX/Windows absolute paths (`/Users/...`, `C:\...`), usernames, hostnames, and DICOM/OME PHI metadata keys from every MCP response. |
| **`airgapped_local_only`** *(clinical / IP / defense-grade)* | Hard-blocks all cloud AI CLIs (`PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED`); visual previews permitted **strictly to verified loopback vision endpoints** (`http://127.0.0.1:11434` Ollama, LM Studio, vLLM). | **100% hard-blocked** (zero non-loopback sockets; `render_pdb_icon` accepts local `.cif`/`.pdb` paths only!). | Full PHI/path scrubbing + metadata-only JSONL audit trail written to owner-only `0600` `~/.figsmith/mcp-audit.jsonl`. |

---

## 5. Cross-Platform & macOS-First Craftsmanship

While `crates/figsmith-export`, `crates/figsmith-audit`, and `figsmith-mcp` compile cleanly with **0-bit drift** across **macOS (Apple Silicon + Intel Universal)**, **Windows x64**, **Linux (`.deb` / `.AppImage` + headless HPC CLI)**, and **Web/WASM Studio**, macOS receives dedicated native polish:

1. **Universal macOS Binary Budget:** Keep `FigSmith.app` `< 35 MB` (`arm64` + `x86_64` Universal `.dmg`), matching Pixelogy's `26.6 MB` discipline—bundling compressed SIL OFL fonts (~1.1 MB) and zstd-indexed core icon packs cleanly without bloating binary size.
2. **Native macOS Quick Look Preview (`QLPreviewProvider` / `QLThumbnailProvider`):** Because `.figsmith` files embed/cache compact vector previews, Finder Spacebar Quick Look and Spotlight thumbnails render razor-sharp retina previews of manuscript figures instantaneously without launching the app!
3. **Multi-Flavor `NSPasteboard` Copy:** One shortcut (`⌘⇧C`) copies simultaneous `com.adobe.pdf` (native vector for Keynote & Preview), `public.svg-image` (editable SVG for Illustrator/Figma), `public.png` (300 DPI Retina PNG), and native FigSmith JSON—making Keynote + Illustrator handoffs feel magical on macOS.
4. **ProMotion 120 Hz Live Agent Streaming:** WebSocket updates from `figsmith-mcp` (`:47861`) coalesce via `requestAnimationFrame` on Desktop/Web so watching Claude/Codex/Gemini align panels and route pathway connectors runs silky-smooth at 120 fps on MacBook Pro displays.
5. **Gatekeeper & Windows/Linux Parity:** Document unsigned `xattr -cr /Applications/FigSmith.app` fallback (until Apple Developer ID notarization is wired in release CI), detect Windows MSIX Claude Desktop config paths (`Claude_pzs8sxrjxfjjc`), and guarantee zero-X11 headless execution on Linux Slurm/HPC clusters (`figsmith audit`, `figsmith export`, `figsmith refresh`).

---

## 6. Architectural Risks, Trade-Offs & Open Questions for the Adversarial Critic

1. **`krilla-svg 0.8.1` Pins `usvg`/`resvg 0.47` vs. Latest `0.51` (plus MSRV `1.92`):**
   - *Risk:* Adding `resvg 0.51` directly alongside `krilla-svg 0.8.1` duplicates the entire `usvg`/`resvg`/`fontdb` dependency tree in Cargo, adding compile time and ~3–4 MB binary bloat.
   - *Mitigation:* Pin workspace `resvg = "0.47"` + `usvg = "0.47"` + `fontdb = "0.23"` until `krilla-svg 0.9` bumps upstream; set workspace MSRV `1.92`.
2. **Adobe Illustrator Compatibility of `krilla-svg` `embed_text: true` on Complex Linked SVGs:**
   - *Risk:* Although `krilla-svg 0.8.1` preserves selectable glyph runs (`SvgSettings.embed_text = true`), complex nested `<tspan>` transforms or SVG clip-paths in third-party SVGs can occasionally cause Illustrator to split words into individual character text boxes or display hairline clip artifacts.
   - *Mitigation:* Draw all native FigSmith text via direct `krilla::Surface::draw_text(...)` (clean word/line runs!), add an automated PDF round-trip test harness checking `pdftotext` extraction + Illustrator/Poppler raster parity on linked `SigCurve`/`FlowCyto`/`pStash` SVGs, and retain a 1-click `outline_text: true` escape hatch.
3. **Keynote `.pptx` `asvg:svgBlip` Fallback Behavior:**
   - *Risk:* Apple Keynote does not reliably honor Microsoft's proprietary `asvg:svgBlip` extension on every macOS version; relying solely on SVG inside `.pptx` would show blank icons in Keynote.
   - *Mitigation:* Emit **100% native DrawingML** for all text, arrows, boxes, and panel headers, pair **every** `asvg:svgBlip` with a crisp **300 DPI lossless PNG fallback**, AND provide macOS `com.adobe.pdf` clipboard copy (which Keynote ingests as pure scalable vector).
4. **`render_preview_png` Under `metrics_only_redaction`:**
   - *Open Question for Critic:* When a scientist enables `metrics_only_redaction` to use cloud Claude/Codex on a figure containing **both** public pathway schematics **and** unpublished clinical microscopy panels, should `render_preview_png` (a) strictly return `PRIVACY_PIXEL_REDACTED` for the entire figure (strictest, matches Pixelogy), or (b) offer an explicit opt-in `redactRasters: true` mode that blacks/greys out all `RasterNode`/`LinkedPanelNode` bitmaps while showing pure schematic vector boxes for layout self-critique? *Recommendation:* Default to **(a) strict `PRIVACY_PIXEL_REDACTED`** whenever any raster/linked panel is present, and expose **(b) redacted schematic-only wireframe preview** only as an explicit user-enabled policy flag (`allowRedactedSchematicPreview: true`) verified by unit tests ensuring zero raster bytes ever enter the output pixmap!
5. **Cross-Suite Runtime Discovery & Headless CLI Drift:**
   - *Risk:* Sibling apps currently have two slightly different runtime file conventions (`~/.pstash/ws-bridge.json` vs `~/.{sigcurve,flowcyto,pixelogy}/desktop-runtime.json`), and `FlowCyto`'s CLI currently focuses on `analyze`/`compare`/`notion` rather than a dedicated standalone `flowcyto plot --out fig.svg` subcommand.
   - *Mitigation:* Support both runtime discovery schemas in `figsmith-bridge`, and document a tiny additive `flowcyto plot` / `biosuite-panel-pull-v1` patch PR for sibling repos while keeping Tier-3 cached preview functional even before sibling updates ship.
6. **PLOS-PACE 10 MB Hard Ceiling on High-DPI Full-Page Figures:**
   - *Risk:* A `190.5 × 222.3 mm` figure rendered at `600 DPI` (`4500 × 5251 px`) with dense microscopy photos can exceed PLOS's `10 MB` file size limit even with LZW + `Predictor=2`.
   - *Mitigation:* `FIG-014` measures exact encoded TIFF byte size after LZW+Predictor=2 compression; if `> 10 MB` on `plos-pace`, FigSmith automatically warns and offers a 1-click deterministic step-down from `600 DPI` → `450 DPI` → `300 DPI` (still strictly within PACE's `300–600 DPI` compliant window!) rather than silently applying lossy JPEG.
7. **Single Binary Size vs. Bundled Fonts + Offline Icons:**
   - *Risk:* Bundling `Liberation Sans` + `Inter` + `STIX Two Math` (~2.2 MB raw TTF) plus thousands of vector icons could inflate WASM download time in Web Studio.
   - *Mitigation:* Embed the compressed font subset (~1.1 MB) in the native Desktop/CLI binary, while lazy-loading `STIX Two Math` and zstd-chunked icon packs on demand in Web Studio (cached permanently in IndexedDB / OPFS for offline use).
