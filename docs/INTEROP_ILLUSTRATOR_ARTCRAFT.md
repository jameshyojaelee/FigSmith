# Zero-Lock-In Vector Ecosystem — Illustrator, Artcraft, Inkscape & Affinity Interop

FigSmith is built as an open alternative to proprietary subscription figure platforms and export lock-in without trapping scientists inside another walled garden. Every figure lives in plain-text canonical JSON (`.figsmith`) or an open stored ZIP bundle (`.figsmithz`), and moves cleanly **both ways** between FigSmith and **Adobe Illustrator**, **Artcraft**, **Inkscape**, **Affinity Designer**, **Apple Keynote**, and **Microsoft PowerPoint** with zero schema breakage and zero proprietary lock-in.

---

## 1. Everyday Illustrator Ergonomics Built Directly Into FigSmith

For 90% of manuscript figure assembly, you do not need to leave FigSmith at all. The canvas includes standard vector-editor ergonomics backed by single-step undo/redo and exact physical millimeter coordinates:

| Action | Shortcut (`Mod` = `Cmd` on macOS, `Ctrl` on Win/Linux) | Where to Find It |
| :--- | :--- | :--- |
| **Group / Ungroup** | `Mod+G` / `Mod+Shift+G` | Native `Arrange` menu · Command Palette (`Mod+K`) |
| **Bring Forward / Send Backward** | `Mod+]` / `Mod+[` | Native `Arrange` menu · Command Palette |
| **Bring to Front / Send to Back** | `Mod+Shift+]` / `Mod+Shift+[` | Native `Arrange` menu · Command Palette |
| **Align (6 axes)** | Left · Center X · Right · Top · Middle Y · Bottom | Multi-select Inspector · Command Palette |
| **Distribute (2 axes)** | Distribute Horizontally · Distribute Vertically | Multi-select Inspector · Command Palette |
| **Quick Vector Shapes** | `R` (Rounded Rect) · `O` (Ellipse) · `Shift+L` (Line) | Keyboard · Bio-Brushes dock · Command Palette |
| **Shape Styling** | Fill · Stroke · Stroke width (`pt`) · Corner radius (`mm`) | Contextual Inspector when shape selected |

Jump to Illustrator, Artcraft, Inkscape, or Affinity only when you want heavy freehand Bézier pen work, custom painterly shading, or journal cover illustration — and bring the finished vector right back into your live-linked FigSmith manuscript plate.

---

## 2. Exporting from FigSmith → Illustrator, Artcraft, Inkscape & Affinity

### A. Named-Layer Physical-mm SVG (`Export Editable SVG (Illustrator / Artcraft / Inkscape)`)
FigSmith's standalone SVG exporter (`Export → SVG`, `figsmith export --format svg`) emits clean, physical-size SVGs (`width="183mm" height="..." viewBox="0 0 183 ..."`) engineered for lossless opening in external vector editors:

- **Intact Named Layers & Manuscript Panels:** Every FigSmith layer and lettered panel frame is wrapped in semantic `<g>` containers carrying `id`, `data-name` (read natively by **Adobe Illustrator** and **Artcraft**), and `inkscape:groupmode="layer"` + `inkscape:label` (read natively by **Inkscape** and **Affinity**, with `xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"` declared on `<svg>`). Figures open as organized layer hierarchies — never a flat soup of unnamed `<path>` elements.
- **Zero Editor Hazards:** Output strictly avoids `<foreignObject>`, `<style>` stylesheets, `class=` selectors, CSS `var(...)` custom properties, and `vector-effect` attributes that break Illustrator or Inkscape importers.
- **Editable Scientific Text:** Labels remain live `<text>`/`<tspan>` runs set in unmodified SIL OFL-1.1 **`Arimo`** (100% Arial-metric compatible) and **`STIX Two Math`** fallback, preserving superscripts, subscripts, Greek letters, and math arrows.
- **Embedded Provenance:** Attribution metadata is preserved in SVG `<metadata>` alongside a `<file>.ATTRIBUTION.md` sidecar when credits are non-empty.

### B. Type-42 Editable-Text Vector PDF (`Export Vector PDF (Type-42, Illustrator / Print)`)
Generated directly in pure Rust (`usvg 0.51 → krilla 0.8.2` via `crates/figsmith-pdf`), FigSmith's PDF output is simultaneously print-ready for *Nature*/*Science*/*Cell* and cleanly editable in Illustrator:

- **Exact Physical `MediaBox`:** Matches the journal preset width and height within `0.02 pt` (`nature-1col` `89 mm`, `nature-2col` `183 mm`, `science-1col` `57 mm`, `cell-2col` `174 mm`, etc.).
- **Type-42 TrueType Text (Not Outlined):** Embeds subsetted `Arimo` and `STIX Two Math` TrueType outlines so text remains searchable, selectable, and editable in Illustrator, Acrobat, and macOS Preview.
- **XMP & JSON Provenance:** Embeds XMP `dc:rights` and `figsmith-attribution.json` inside the PDF container.

---

## 3. Importing from Illustrator, Artcraft & Inkscape → FigSmith

Bring any custom organ, cartoon, assay schematic, or cleaned plot back into FigSmith in three ways:

1. **Menu / Command Palette:** Open `Mod+K` (or the toolbar `More` menu) and select **`Import SVG (Illustrator / Artcraft / Inkscape)…`**.
2. **Drag & Drop:** Drag one or more `.svg` files from Finder/Explorer straight onto the FigSmith artboard.
3. **Direct Clipboard Paste (`Mod+V`):** Copy artwork as SVG in Illustrator, Artcraft, or Inkscape and press `Mod+V` on the FigSmith canvas.

### What Happens Automatically on Import
- **Fail-Closed SVG Sanitization:** Before any bytes reach the canvas, FigSmith strips `<script>`, `on*` event handlers, `<foreignObject>`, `javascript:` / `data:text/html` URIs, remote `http(s)://` references, and DTD/`<!ENTITY>` blocks. Unsafe or empty files are rejected cleanly with a status toast without touching the open document.
- **Exact Physical Aspect Ratio & Content Addressing:** FigSmith parses the SVG's `viewBox` (or physical `mm`/`pt`/`px` dimensions), hashes the sanitized bytes with SHA-256 into the local asset store, and places the graphic without stretching.
- **Original Artist Colors Preserved Verbatim:** Imported external SVGs default to `style: "original"` (`normalization_tier: "PreserveVerbatimSanitized"`, `source: "Imported Vector SVG"`, `spdx: "CC0-1.0"`), so your exact Illustrator/Artcraft fills, gradients, and strokes remain untouched. You can still toggle `Studio Harmonized` in the Inspector at any time to match a journal palette, and switch back with one click.

---

## 4. Native Cross-OS Vector Clipboard (Zero Raw-XML Paste Bugs)

| Platform | Default Copy (`Mod+C`) | `Copy as Editable SVG` (`Mod+Shift+C`) | Engineering Guardrails |
| :--- | :--- | :--- | :--- |
| **macOS** *(Desktop)* | Lazy `NSPasteboardItemDataProvider` (`< 1 ms`) promising `org.figsmith.selection+json`, `com.adobe.pdf`, `public.png` (300 DPI) | Prioritizes `public.svg-image` first alongside selection JSON, PDF, and PNG | **Never** writes `<svg>` to `public.utf8-plain-text` (eliminates raw-XML paste walls in Word/PowerPoint/Notes); eagerly materializes promises on exit (`R-10`). |
| **Windows** *(Desktop)* | Writes `org.figsmith.selection+json`, `"SVG"`, `"image/svg+xml"`, `"PNG"` | Same dual-SVG Office + MIME formats | Drops lossy legacy GDI `CF_ENHMETAFILE` (`R-11`); enables native PowerPoint 365 *Convert to Shape*. |
| **Linux** *(Desktop)* | Multi-MIME Wayland/X11 (`image/svg+xml`, `application/pdf`, `image/png`) + `text/uri-list` | Prioritizes `image/svg+xml` + `text/uri-list` | Scratch SVGs for LibreOffice `text/uri-list` live strictly in owner-only `0700` `$XDG_RUNTIME_DIR/figsmith-clip/` (never `/tmp`, wiped on next copy & exit, `R-13`). |
| **Web Studio** *(Browser)* | Feature-detected `image/svg+xml` + 300-DPI `image/png` | Copies sanitized SVG markup / downloads clean SVG | 100% local in-browser; zero uploads. |

---

## 5. Two-Way Workflow Recipes

### Recipe 1: Assemble & Preflight in FigSmith → Final Polish in Adobe Illustrator
1. Build your multi-panel manuscript plate in FigSmith with live BioSuite links (`pStash`, `FlowCyto`, `SigCurve`, `Pixelogy`), parametric bilayers/B-DNA/microplates, and calibrated scale bars.
2. Run **Reviewer #2 (`Mod+Shift+R`)** to verify `0E · 0W · 100` (print font floor `>= 5–7 pt`, DPI `>= 300/600`, CVD separation, panel alignment, and attribution credits).
3. Export via **`Export Editable SVG (Illustrator / Artcraft / Inkscape)`** or **`Export Vector PDF (Type-42, Illustrator / Print)`**.
4. Open in Illustrator — every FigSmith layer and panel frame appears as a named layer, and every label remains editable `Arimo` / `STIX Two Math` text.

### Recipe 2: Draw a Custom Illustration in Artcraft / Illustrator → Dock Inside a Live FigSmith Plate
1. Illustrate a bespoke anatomical structure, instrument, or signaling complex in Artcraft, Illustrator, or Inkscape and export or copy as clean SVG (convert proprietary live effects to standard SVG paths/fills).
2. Drop the `.svg` onto your FigSmith canvas or paste with `Mod+V`.
3. FigSmith sanitizes the vector, preserves your original artist colors verbatim (`style: "original"`), and snaps it cleanly beside your live-linked BioSuite plots and parametric lipid bilayers.
4. When upstream experimental data updates in `SigCurve`, `FlowCyto`, or `Pixelogy`, refresh the linked panels in FigSmith without ever re-exporting or re-aligning your custom Illustrator artwork.

---

<sub><strong>License:</strong> MIT (core workspace: `0%` GPL, LGPL, AGPL, MPL-2.0, CC-BY-NC, CC-BY-SA). All third-party product names are trademarks of their respective owners. FigSmith is an independent open-source project and is not affiliated with or endorsed by any commercial vendor.</sub>
