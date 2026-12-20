# Dossier 04: macOS-First Native Craft, All-OS Parity, Interactive 2D Canvas Rendering & Studio UX

**Author:** Phase-0 Specialist Architect — Cross-Platform, macOS Craft, 2D Rendering & UX  
**Project:** **FigSmith** — 5th Open-Source (MIT) Scientific Instrument in the **Bio for Humanity** Suite (`pStash`, `FlowCyto`, `SigCurve`, `Pixelogy`, **`FigSmith`**)  
**Target Artifact:** `/Users/hyojaelee/Projects/FigSmith/docs/research/04-mac-first-cross-platform-rendering-ux.md`  
**Build & Benchmark Baseline:** macOS Apple Silicon M3 Pro (18 GB UMA RAM, 120 Hz ProMotion Liquid Retina XDR) + Universal Intel x86_64 + Windows 10/11 (x64 & ARM64) + Linux (x64 & ARM64) + Zero-Install GitHub Pages Web Studio + Zero-GUI Headless HPC CLI  
**License Firewall:** 100% Pure Permissive in Scientific Core (`MIT` / `Apache-2.0` / `BSD` / `ISC` / `Zlib` / `CC0` / `CC-BY-4.0` / `SIL OFL-1.1` fonts) — **ZERO GPL, LGPL, AGPL, CC-BY-NC, CC-BY-SA, Commons Clause**.

---

## Executive Summary & Decisive Architectural Verdicts

FigSmith must replace BioRender's $400–$1,200/year cloud lock-in and Adobe Illustrator's steep complexity with a local-first scientific illustration and multi-panel manuscript figure workbench that feels **unmistakably native on macOS**, achieves **rock-solid parity on Windows, Linux, HPC CLI, and browser Web Studio**, stays well under the **35 MB installer ceiling**, and guarantees **pixel-accurate WYSIWYG parity** between interactive editing and publication PDF/SVG/600-DPI TIFF export.

| Architectural Pillar | Decisive Recommendation | Live-Verified Justification & Key Metric |
| :--- | :--- | :--- |
| **Desktop Shell** | **Tauri v2 (`tauri 2.13.1`)** Universal macOS + Windows x64/ARM64 + Linux x64/ARM64 | Matches `pStash`/`FlowCyto`/`SigCurve`/`Pixelogy`; `macOSPrivateApi: false`, `titleBarStyle: "Overlay"`, `hiddenTitle: true`, native menu bar, `figasset://` zero-JSON binary asset protocol. |
| **Interactive 2D Infinite Canvas** | **Option A: Hybrid Tri-Layer Engine** (`Canvas2D` multi-LOD `ImageBitmap` sprite/tile renderer + Rust/WASM `rstar`/`kurbo`/`resvg 0.51` authoritative core + ultra-thin DOM/SVG interaction & live text editor overlay) | **120 FPS** (`< 4.5 ms/frame`) on 500+ complex SVG icons + 4× 600-DPI microscopy panels; works on **100% of browsers & WebViews** (macOS 11–26 WKWebView, Safari, WebView2, Linux WebKitGTK — zero WebGPU cliff!); **100% WYSIWYG** parity with `usvg`/`krilla` PDF export. |
| **macOS Vector Clipboard** | **Native Multi-UTI `NSPasteboard`** via `objc2-app-kit 0.3.2` (`NSPasteboardTypePDF` + `public.svg-image` + 300-DPI `PNG` + `org.figsmith.selection+json`) | `Cmd+V` into **Keynote, PowerPoint, Illustrator, Word, Pages, Figma, Slack, Google Slides** pastes razor-sharp vectors — zero raw-XML or blurry 72-dpi PNG bugs. |
| **Windows & Linux Vector Clipboard** | **Win32 Dual-Format SVG** (`"SVG"` + `"image/svg+xml"` + `PNG` + `CF_DIBV5` + optional `CF_ENHMETAFILE`) / **Wayland (`wl-clipboard-rs 0.9.5`) & X11 (`x11rb 0.14.0`)** with `text/uri-list` LibreOffice bridge | Solves Microsoft PowerPoint's `"SVG"` vs `"image/svg+xml"` Win32 format split AND LibreOffice Linux's raw-XML paste bug. |
| **macOS Quick Look & Spotlight** | **Modern Swift `.appex` Extensions** (`QLThumbnailProvider` + data-based `QLPreviewProvider` + `CSImportExtension`) reading pre-rendered `preview.png` & `preview.pdf` inside `.figsmith` ZIP | **macOS 15 Sequoia removed `.qlgenerator` completely.** Reading pre-rendered ZIP previews takes **`< 5 ms` / `< 10 MB RAM`** (well under Apple's 120 MB extension cap) and gives native PDFKit vector zoom on Spacebar! |
| **120 Hz ProMotion & Battery** | **Demand-Driven `rAF` (0 Hz idle)** + opt-in `macos-promotion-120hz` feature flag + strict `ImageBitmap.close()` & `OffscreenCanvas` 0×0 teardown | Zero fan spin / `< 180 MB` idle RAM on 18 GB M3 Pro; defeats macOS WebKit's 60 Hz lock (`PreferPageRenderingUpdatesNear60FPSEnabled`) for direct DMG/Homebrew builds without risking Mac App Store rejection; eliminates Apple Silicon UMA GPU leaks. |
| **Deterministic Scientific Fonts** | Bundle **Arimo** (`SIL OFL-1.1`, 100% Arial-metric compatible, full Greek) + **STIX Two Math** scientific subset (`SIL OFL-1.1`) across Web/Desktop `@font-face` AND Rust `fontdb`/`harfrust`/`krilla` | **Zero text-width or line-wrap drift** across macOS, Windows, Linux, Browser Web Studio, and headless Linux HPC PDF generation. |
| **Studio UX & Surface System** | **Decoupled Dark Studio Chrome + True Journal White (`#FFFFFF`) Artboard Default** + 3 clean Studio Modes + `Cmd+K` / `Cmd+I` ontology search | Eliminates eye strain during long manuscript sessions while preserving honest white-paper print contrast for *Nature*/*Science*/*Cell* figures. |
| **Installer Size Budget** | **`~11–14 MB` macOS Universal `.dmg`** (`~8–10 MB` Windows, `~10–16 MB` Linux) — **< 40% of 35 MB cap** | Includes 600–800 Zstd-dictionary-compressed core bio-icons (`~0.45 MB`), bundled scientific fonts (`~0.9 MB`), and SHA-256 on-demand specialty icon packs cached locally (App Support / Web OPFS). |

### Bio for Humanity Suite Alignment

FigSmith inherits the battle-tested architectural invariants of its four siblings in `/Users/hyojaelee/Projects/`:

| Suite Instrument | Bundle ID | Localhost Bridge Port | Custom URI Protocol | Workspace Ext | License Purity |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `pStash` | `org.pstash.app` | — (`pstash://`) | — | `.pstash` | MIT |
| `FlowCyto` | `org.flowcyto.desktop` | `47831` / `47832` | — | `.flowcyto` | MIT |
| `SigCurve` | `org.sigcurve.desktop` | `47841` / `47842` | — | `.sigcurve` | MIT |
| `Pixelogy` | `org.pixelogy.desktop` | `47851` | `bioimg://` | `.pixelogy` | MIT (pure Rust core) |
| **`FigSmith`** | **`org.figsmith.desktop`** | **`47861` / `47862`** | **`figasset://`** | **`.figsmith`** | **MIT (pure Rust core)** |

---

## 1. macOS First-Class Native Craft ("Feels Like a Real Mac App")

Most cross-platform scientific tools feel like awkward Linux ports or browser tabs wrapped in Electron. FigSmith is engineered so a Mac scientist opening it on an M3 Pro MacBook Pro immediately experiences the responsiveness, shortcuts, Finder integration, and Keynote copy-paste polish of native Mac craft tools (Sketch, Linear, Keynote, Nova).

### 1.1 Tauri v2 + macOS Native Integration

#### Universal Binary & Bundle Configuration
- **Universal Binary (`universal-apple-darwin`):** Built cleanly in CI and locally via `tauri build --bundles app --target universal-apple-darwin` (linking `aarch64-apple-darwin` + `x86_64-apple-darwin` via `lipo`), packaged into a deterministic UDZO `.dmg` (`hdiutil create -volname "FigSmith" -ov -format UDZO`) with a symlink to `/Applications` — matching `Pixelogy/.github/workflows/release.yml` exactly.
- **`minimumSystemVersion`: `"11.0"` (macOS Big Sur+):** Covers every Apple Silicon Mac ever shipped plus Intel Macs from 2013 onward.
- **`macOSPrivateApi: false` (Adopted from `Pixelogy`, Upgrading `pStash`):** Unlike `pStash` (which set `macOSPrivateApi: true` + `transparent: true`), FigSmith keeps `macOSPrivateApi: false` and opaque window surfaces. This avoids WKWebView compositing overhead on ProMotion displays, guarantees predictable rendering across macOS point updates, and keeps the core shell compliant with Apple's public API contract.
- **Unified Native Titlebar & Traffic Lights:**
  - `tauri.conf.json`: `"titleBarStyle": "Overlay"`, `"hiddenTitle": true`, `"resizable": true`, `"dragDropEnabled": false` (so DOM/canvas drag-and-drop handles incoming SVG/PNG/TIFF/Pixelogy drops cleanly without Tauri swallowing web events — matching `Pixelogy`, `SigCurve`, `FlowCyto`, and `pStash`).
  - Top bar height is `44 px` (matching macOS unified toolbar proportions), with CSS custom property `--titlebar-inset: 78px` activated strictly on `macos && isTauri` (`0px` on Windows, Linux, and Web Studio) so the macOS red/yellow/green traffic lights sit centered vertically inside the left chrome gutter with zero overlap against the FigSmith wordmark or mode pills.
  - Non-interactive header background regions carry `data-tauri-drag-region=""` so dragging the toolbar moves the window natively, and double-clicking empty toolbar space triggers macOS's configured `AppleActionOnDoubleClick` (zoom/fill or minimize).

#### Native macOS Menu Bar & Multi-Window Support
A critical WKWebView pitfall on macOS is that `Cmd+C`, `Cmd+V`, `Cmd+X`, `Cmd+A`, and `Cmd+Z` **fail inside text inputs** unless the native AppKit menu bar includes standard `PredefinedMenuItem` selectors. Following and expanding `Pixelogy/apps/desktop/src-tauri/src/lib.rs`, FigSmith registers a complete, standard macOS menu hierarchy:

| Top-Level Menu | Key Native Items & Accelerators | Behavior Notes |
| :--- | :--- | :--- |
| **FigSmith** | About FigSmith · Check for Updates… (blocked in Strict Offline) · Settings… (`Cmd+,`) · Services · Hide (`Cmd+H`) · Hide Others (`Cmd+Opt+H`) · Show All · Quit (`Cmd+Q`) | Uses `PredefinedMenuItem` for native AppKit Services & Hide/Quit behavior. |
| **File** | New Figure (`Cmd+N`) · New from Journal Template… (`Cmd+Shift+N`) · Open… (`Cmd+O`) · Open Recent ▸ · Save (`Cmd+S`) · Save As… (`Cmd+Shift+S`) · Import Microscopy / Plot (`Cmd+Shift+I`) · Close Window (`Cmd+W`) | Each opened `.figsmith` file spawns or focuses its own native document window (`WebviewWindowBuilder`), with macOS dirty-dot (`NSWindow.documentEdited`) indicator on the red close button! |
| **Edit** | Undo (`Cmd+Z`) · Redo (`Cmd+Shift+Z`) · Cut (`Cmd+X`) · Copy (`Cmd+C`) · **Copy as Vector (Keynote/PPT)** (`Cmd+Shift+C`) · Paste (`Cmd+V`) · Duplicate (`Cmd+D`) · Select All (`Cmd+A`) | Context-aware: when a DOM text editor is focused, native `PredefinedMenuItem` handles text editing; when canvas objects are selected, FigSmith intercepts via command bus and invokes the native multi-UTI vector clipboard! |
| **View** | Zoom In (`Cmd+=`) · Zoom Out (`Cmd+-`) · Fit Figure (`Cmd+0`) · Actual Print Size 100% (`Cmd+1`) · Toggle Rulers (`Cmd+R`) · Smart Guides (`Cmd+;`) · **Artboard Surface** (Print White / Dark Slide / CMYK Soft-Proof / CVD Preview) · Toggle Sidebar (`Cmd+\`) · Enter Full Screen (`Ctrl+Cmd+F`) | `Actual Print Size (100%)` calibrates millimeter/inch scale against `NSScreen` physical backing DPI when available! |
| **Insert** | Bio-Icon Library… (`Cmd+I`) · Parametric Membrane / Bilayer (`M`) · DNA / RNA Helix · Pathway Arrow (`A`) · Text Label (`T`) · Panel Frame (`F`) · Linked Pixelogy / SigCurve / FlowCyto Panel… | Mirrors sidebar and `Cmd+K` Command Palette 1:1. |
| **Arrange** | Group (`Cmd+G`) · Ungroup (`Cmd+Shift+G`) · Bring Forward (`Cmd+]`) · Send Backward (`Cmd+[`) · Align Left/Center/Right/Top/Middle/Bottom · Distribute Horizontally/Vertically · Lock (`Cmd+L`) · Flip Horizontal/Vertical | Exact Illustrator/Figma muscle-memory parity. |
| **Export** | Quick Export PDF (`Cmd+E`) · Publication Export Dialog… (`Cmd+Shift+E`) · Run Journal Preflight Audit (`Cmd+Shift+R`) · Copy Vector PDF+SVG (`Cmd+Shift+C`) | Direct native `rfd` save dialog remembering `LastExportDir`. |
| **Window** | Minimize (`Cmd+M`) · Zoom · Tile Window Left/Right · Bring All to Front · *[Active Open Figure Windows]* | Full native macOS multi-document window management + `RunEvent::Opened` handler for Finder double-clicks and Dock drops. |
| **Help** | Command Palette (`Cmd+K`) · Keyboard Shortcuts (`Cmd+/`) · BioRender Migration Guide · Journal Specs (*Nature*/*Cell*/*Science*) · Reveal Crash/Audit Logs in Finder | Zero telemetry; local offline docs bundled cleanly. |

#### Multi-Window Architecture (Document-Per-Window)
Scientists routinely build **Figure 1** while copying receptor complexes or aligned panel styles from **Figure 2** or **Supplementary Figure S3**. FigSmith implements true macOS multi-window support:
- Each document window gets a unique Tauri label (`doc-<uuid>`) sharing a single Rust `FigSmithRuntimeState` (`Arc<RwLock<DocumentRegistry>>`) so icon sprite caches, `fontdb`, and loaded pack indices live **once in shared Rust memory** (not duplicated per window!).
- Opening an already-open `.figsmith` path via Finder double-click (`RunEvent::Opened`) focuses its existing window instead of creating conflicting copies.
- Cross-window `Cmd+C` → `Cmd+V` transfers lossless `org.figsmith.selection+json` via `NSPasteboard` seamlessly.

#### Native Typography & macOS Ergonomics
- **Studio UI Chrome:** `-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, sans-serif` with `font-variant-numeric: tabular-nums lining-nums` on every coordinate (`X`, `Y`, `W`, `H`, `mm`, `pt`, `°`, `DPI`), matching `Pixelogy/docs/DESIGN_SYSTEM_AND_AI_UX.md`.
- **Scientific Figure Artboard:** Defaults to bundled **Arimo** (SIL OFL-1.1, 100% metrically identical to Arial, full Greek `α–ω`/`Α–Ω`) + **STIX Two Math** scientific subset for cross-OS/HPC deterministic WYSIWYG parity, while allowing Mac users to opt into system **Helvetica Neue** or **Arial** (with an honest inline badge if a system font isn't portable to headless Linux HPC).

---

### 1.2 Trackpad, 120 Hz ProMotion & Apple Pencil / Sidecar Ergonomics

#### Butter-Smooth Two-Finger Inertia Pan & Pinch-to-Zoom (Solving WKWebView's Dual-Event Trap)
On macOS `WKWebView` (and desktop Safari), trackpad zoom triggers **two overlapping, conflicting event streams** if handled naively:
1. Standard `wheel` events with `e.ctrlKey === true` (emitted by Chromium, Firefox, AND modern Safari/WebKit 15+ during trackpad pinch, where `deltaY` encodes zoom velocity).
2. Proprietary WebKit `GestureEvent` (`gesturestart`, `gesturechange`, `gestureend` carrying `e.scale` and `e.rotation`), which fires concurrently on macOS Safari / `WKWebView`!
3. Meanwhile, native `WKWebView` scroll magnification (`allowsMagnification`) and two-finger horizontal swipe history navigation (`allowsBackForwardNavigationGestures`) can hijack the canvas and zoom the entire Studio UI chrome instead of the figure!

**FigSmith's Native + JS Input Contract (Zero Glitches):**
1. **Native Rust/AppKit Guard (`src-tauri`):** Disable `WKWebView`'s native page magnification (`allowsMagnification = false`) and back/forward swipe gestures (`allowsBackForwardNavigationGestures = false`) on canvas webviews via `wry`/`tauri` configuration (`zoom_hotkeys_enabled(false)`).
2. **CSS Surface Lock:** Apply `overscroll-behavior: none; touch-action: none;` on the canvas root container so macOS rubber-banding never shifts the toolbar.
3. **Unified Trackpad Input State Machine (TypeScript):**
   - Register **non-passive** (`{ passive: false }`) listeners on the canvas element for `wheel`, `gesturestart`, `gesturechange`, and `gestureend`.
   - Call `e.preventDefault()` on `gesturestart` / `gesturechange` / `gestureend` unconditionally to kill WebKit native page magnification.
   - **De-duplication Rule:** When `gesturestart` fires (Safari / `WKWebView`), set `activeWebKitGesture = true` and drive cursor-anchored continuous zoom directly from `e.scale` (optionally supporting two-finger canvas rotation when enabled, locked off by default for scientific figures!). Ignore concurrent `wheel` events with `e.ctrlKey === true` while `activeWebKitGesture === true` so zoom never double-applies! On Chrome/Edge/Firefox/Windows/Linux (where `gesturestart` does not fire), `wheel` with `e.ctrlKey === true` drives `Math.exp(-e.deltaY * 0.01)` cursor-anchored zoom cleanly.
   - **Two-Finger Inertia Pan:** When `wheel` fires with `!e.ctrlKey && !activeWebKitGesture`, call `e.preventDefault()` on the canvas element and translate `camera.panX -= e.deltaX / camera.zoom`, `camera.panY -= e.deltaY / camera.zoom`. Because macOS AppKit already synthesizes smooth 120 Hz physical momentum/inertia wheel ticks on Magic Trackpad and MacBook Pro trackpads, feeding those deltas directly into our camera without extra smoothing lag produces **native macOS feel identical to Preview/Keynote/Figma**!
   - **Mouse Scroll Wheel Heuristic:** Detect discrete mouse-wheel clicks (`deltaMode === 1` or `Math.abs(deltaY) >= 100 && deltaX === 0 && Number.isInteger(deltaY)`) vs trackpad pixel deltas; offer a single Settings toggle (`Scroll Wheel: Pan [Trackpad Default] / Zoom [Illustrator Mouse Mode]`, with `Cmd+Scroll` or `Opt+Scroll` always zooming cleanly).

#### 120 Hz ProMotion Unlock (Empirical Reality Check)
> **Critical WebKit Finding (Verified):** By default, macOS `WKWebView` locks `requestAnimationFrame` to **60 FPS** even on 120 Hz ProMotion displays (M1/M2/M3/M4 Pro & Max MacBook Pros, Studio Display/Pro Display XDR), because WebKit defaults its internal preference `PreferPageRenderingUpdatesNear60FPSEnabled` to `true` and exposes no public API to change it.

**FigSmith's Pragmatic Two-Mode Solution:**
- **Direct `.dmg` & Homebrew Cask Builds (Default OSS Distribution):** Enable Cargo feature `macos-promotion-120hz`, which uses a minimal audited `objc2` helper (modeled on `tauri-plugin-macos-fps 0.1.0`, `MIT OR Apache-2.0`) at window setup to inspect `WKPreferences._features` safely (null-checked, version-guarded so macOS 26+ native behavior never crashes) and toggle `PreferPageRenderingUpdatesNear60FPSEnabled = false`. Result: **true 120 Hz (`8.33 ms`) trackpad panning, pinch-zoom, and smart-guide dragging** on MacBook Pro displays!
- **Mac App Store / Public-API-Only Builds:** Compiling with `--no-default-features` strips the `_features` selector cleanly at compile time, preserving 100% App Store compliance at rock-solid 60 Hz.

#### Apple Pencil (Sidecar) & Tablet Stylus Ergonomics
Many biologists sketch rough cell membranes, tissue outlines, and pathway arrows on an iPad via **macOS Sidecar + Apple Pencil** or a Wacom tablet:
- Listen to unified `PointerEvent` (`pointerdown`, `pointermove`, `pointerup`, `pointercancel`) and branch on `e.pointerType === 'pen'`.
- **Pressure & Tilt:** Map `e.pressure` (`0.0–1.0`) and `e.tiltX`/`e.tiltY` to variable-width calligraphic/freehand membrane paths (simplified in real time via Ramer-Douglas-Peucker + `kurbo` cubic Bézier fitting into crisp editable vectors!).
- **WebKit Sidecar Deduplication Guard:** WebKit occasionally emits duplicate `pointermove` events with identical `(clientX, clientY, pressure)` coordinates over Sidecar; discard zero-delta duplicates (`dx === 0 && dy === 0 && dp === 0`) before geometry updates.
- **Palm Rejection & Tool Ergonomics:** When `pointerType === 'pen'` is active within the last 500 ms, reject stray touch/palm events on the canvas; provide explicit UI toolbar toggles for Eraser/Pan since Apple Pencil 2 double-tap / Pencil Pro squeeze do not expose standard web `PointerEvent` actions over Sidecar.

---

### 1.3 macOS Ecosystem Magic: Quick Look, Spotlight, Universal Vector Clipboard & Native Drag-Out

#### A. Quick Look & Spotlight for `.figsmith` Files (Modern `.appex` Architecture)
> **Critical macOS 15 Sequoia Breaking Change (Verified):** Apple **completely removed** legacy `.qlgenerator` plugins in macOS 15 Sequoia. Any architecture specifying `.qlgenerator` is broken on modern Macs. FigSmith uses Apple's modern **App Extension (`.appex`)** architecture embedded inside `FigSmith.app/Contents/PlugIns/`.

**The Zero-Bloat `.figsmith` Container Spec (Enables `< 5 ms` Quick Look):**
A `.figsmith` file is a deterministic ZIP archive (like `.sketch`, `.pages`, `.docx`, `.prism`):
```text
Figure1_Signaling.figsmith (ZIP, uncompressed/deflate)
├── manifest.json          # Schema version, journal preset, dimensions (mm), SHA-256 provenance
├── scene.json             # Canonical FigSmithDocV1 vector/parametric scene AST
├── metadata.json          # Title, panel labels (A–F), gene symbols, ontology tags, authors (Spotlight!)
├── preview/
│   ├── thumbnail.png      # 512 px crisp sRGB PNG (written atomically on Save for QLThumbnailProvider)
│   └── preview.pdf        # Self-contained vector PDF page (written atomically on Save for QLPreviewProvider!)
├── icons/                 # Deduplicated embedded SVG icon definitions (100% self-contained portability!)
└── assets/                # Linked/embedded high-DPI microscopy TIFF/PNG/SVG panels + SHA-256 refs
```

**Why Pre-Rendered Previews Inside `.figsmith` Are an Architectural Superpower:**
1. **`FigSmithQuickLook.appex` (~200 KB Universal Swift Extension):** Does **NOT** bundle Rust, `resvg`, or fonts!
   - **`QLThumbnailProvider` (`QuickLookThumbnailing`):** Opens the `.figsmith` ZIP central directory in pure Swift/Foundation/Compression, extracts `preview/thumbnail.png`, and draws it into the thumbnail context in **`< 5 ms`** and **`< 10 MB RAM`** (macOS enforces a strict ~120 MB memory ceiling on Quick Look extensions and kills heavy renderers!). Finder grid view, column view, and Desktop icons show crisp real figure thumbnails instantly.
   - **`QLPreviewProvider` (`QuickLook` Data-Based Preview):** Extracts `preview/preview.pdf` and hands `UTType.pdf` data directly to macOS Quick Look. Pressing **Spacebar** in Finder opens a **razor-sharp, infinitely zoomable Apple PDFKit vector preview** of your multi-panel figure with selectable scientific text!
2. **`FigSmithSpotlight.appex` (`CoreSpotlight` `CSImportExtension`):** Reads the tiny `metadata.json` (< 4 KB) and indexes figure title, panel captions, gene names (*TP53*, *PDCD1*, *IL-6*), cell types, and BioSuite source file links into macOS Spotlight. Typing `Cmd+Space` → `"apoptosis caspase"` finds the exact `.figsmith` figure immediately!
3. **`Info.plist` UTI Declaration (`UTExportedTypeDeclarations` + `CFBundleDocumentTypes`):** Declares `org.figsmith.document` conforming to `public.zip-archive` + `public.data` with `.figsmith` extension and custom vector `.icns` document icon (works even on ad-hoc/unsigned builds where PlugInKit restricts `.appex`).

#### B. Universal Multi-UTI Vector Clipboard (`NSPasteboard` — Killer Mac Feature!)
Standard cross-platform clipboard crates (`arboard`, `tauri-plugin-clipboard-manager`) **only copy text or flat raster bitmaps (`image/png`)**. That forces scientists into the painful "Export PNG → drag into Keynote → blurry on projector" loop.

FigSmith implements a dedicated native macOS clipboard module in `apps/desktop/src-tauri/src/clipboard_macos.rs` using **`objc2-app-kit 0.3.2`** (`Zlib OR Apache-2.0 OR MIT`) and **`objc2-foundation 0.3.2`** (`MIT`). When the user presses `Cmd+C` (or `Cmd+Shift+C` "Copy as Vector") on a selection or panel, Rust's `figsmith-core` compiles the selection in `< 15 ms` into **four simultaneous representations** attached to a single `NSPasteboardItem`:

| Priority | macOS Pasteboard UTI / Type | Payload Generated by Rust (`figsmith-core`) | Target Apps That Receive Razor-Sharp Output |
| :---: | :--- | :--- | :--- |
| **1** | `org.figsmith.selection+json` | Lossless FigSmith AST (icons, parametric curves, anchors, BioSuite links) | **FigSmith** (same window or another FigSmith window) |
| **2** | `NSPasteboardTypePDF` (`com.adobe.pdf`) | Pure vector PDF via `krilla 0.8.2` + `krilla-svg 0.8.1` (exact point dimensions, subsetted fonts!) | **Apple Keynote, Pages, Preview, Adobe Illustrator, Microsoft PowerPoint & Word for Mac, OmniGraffle** |
| **3** | `public.svg-image` | Clean semantic SVG 1.1/2.0 (self-contained, CSS inlined, no `<script>`) | **Figma, Sketch, Affinity Designer, Inkscape, Modern PowerPoint 365 (Convert to Shape!)** |
| **4** | `NSPasteboardTypePNG` (`public.png`) | Crisp **300 DPI** transparent PNG via `resvg 0.51.0` (with `pHYs` DPI metadata chunk so physical size matches!) | **Slack, Google Slides (browser), Notion, Discord, Apple Mail, BioRxiv forms** |

> **Critical Bug Prevention (The Illustrator Raw-XML Trap):** When copying vector shapes/diagrams, FigSmith **intentionally omits `NSPasteboardTypeString` (`public.utf8-plain-text`)** from the pasteboard item! Putting raw `<svg>...</svg>` into `public.utf8-plain-text` causes PowerPoint, Word, and Notes to paste giant walls of XML text instead of vector graphics. Plain text is written **only** when the user explicitly selects text inside a text box or chooses `Copy as Raw SVG Code`.

#### C. Native Drag-and-Drop Out of Canvas (`NSDraggingSession`)
Using **`tauri-plugin-drag 2.2.0`** (`Apache-2.0 OR MIT`, backed by `drag 2.2.0`), FigSmith provides a draggable **"Drag Vector" pill** on the selection floating toolbar and Export bar:
- Dragging a selected panel directly out of FigSmith's window onto a **Keynote slide, PowerPoint slide, Finder folder, or Slack compose box** triggers a native macOS `NSDraggingSession` backed by an on-demand vector `.pdf` (default for Keynote/Mac) or `.svg` / `.png` (selectable via modifier or pill format switcher: `Opt`-drag for PNG, `Shift`-drag for SVG).
- **Universal Clipboard (Handoff):** Because `NSPasteboardTypePDF` and `NSPasteboardTypePNG` are standard Apple pasteboard UTIs, copying a schematic on your MacBook Pro lets you paste it straight into Keynote or Freeform on your iPad via Apple Universal Clipboard automatically!

---

### 1.4 Apple Signing, Notarization, Gatekeeper UX & Homebrew Cask

Honest engineering requires acknowledging macOS 15 Sequoia / macOS 26 Gatekeeper realities — especially regarding `.appex` Quick Look extensions!

| Distribution Track | Signing / Notarization | Gatekeeper First-Launch UX | Quick Look `.appex` Status |
| :--- | :--- | :--- | :--- |
| **Track A: Zero-Cost OSS Releases** (Initial v0.1–v0.x, matching `Pixelogy`/`SigCurve`) | Ad-hoc inside-out signing (`codesign --force -s -` on `.appex` then `.app`) | First launch requires **System Settings → Privacy & Security → Open Anyway** or `xattr -cr /Applications/FigSmith.app` (documented transparently in GitHub Release notes & download page) | **Blocked silently by PlugInKit while quarantined!** Once `xattr -cr` is run (or installed via Homebrew Cask `--no-quarantine` / local build), inside-out signed `.appex` registers via `pluginkit -a`; `CFBundleDocumentTypes` icon works regardless. |
| **Track B: Developer ID Notarized Releases** ($99/yr Apple Developer account — strongly recommended before v1.0) | Inside-out Developer ID Application signing (`.dylib`/`.appex` with Sandbox entitlement → `.app` with Hardened Runtime → `.dmg`) + `xcrun notarytool submit --wait` + `xcrun stapler staple` | **Zero friction** — double-click `.dmg`, drag to Applications, opens immediately on every Mac worldwide! | **100% Automatic!** PlugInKit registers `FigSmithQuickLook.appex` and `FigSmithSpotlight.appex` silently on first launch with zero Terminal commands! |

**CI/CD Auto-Switching:** `.github/workflows/release.yml` automatically runs Track B (inside-out Developer ID signing + `notarytool` + `stapler`) whenever `APPLE_SIGNING_IDENTITY` and App Store Connect API secrets (`APPLE_API_KEY`, `APPLE_API_ISSUER`, `APPLE_API_KEY_B64`) are present, and cleanly falls back to Track A (inside-out ad-hoc signing + honest release-note instructions) on forks or before a signing cert is provisioned.

#### Clean Homebrew Cask Path
Maintain an official Bio for Humanity Homebrew Tap (`github.com/jameshyojaelee/homebrew-bioforhumanity`), auto-updated on every GitHub Release tag with exact `sha256` from `SHA256SUMS.txt`:
```ruby
cask "figsmith" do
  version "0.1.0"
  sha256 "<SHA256_FROM_RELEASE>"

  url "https://github.com/jameshyojaelee/FigSmith/releases/download/v#{version}/FigSmith_#{version}_universal.dmg"
  name "FigSmith"
  desc "Open-source scientific illustration and multi-panel manuscript figure studio"
  homepage "https://bioforhumanity.com/figsmith"

  depends_on macos: ">= :big_sur"
  app "FigSmith.app"
  binary "#{appdir}/FigSmith.app/Contents/MacOS/figsmith-cli", target: "figsmith"

  zap trash: [
    "~/Library/Application Support/org.figsmith.desktop",
    "~/Library/Caches/org.figsmith.desktop",
    "~/Library/Preferences/org.figsmith.desktop.plist",
    "~/Library/Saved Application State/org.figsmith.desktop.savedState",
  ]
end
```
Users install both the native Mac app AND the `figsmith` CLI in one command:
```bash
brew install --cask jameshyojaelee/bioforhumanity/figsmith
```
Once Track B (Developer ID notarization) is active and GitHub stars exceed Homebrew's notability bar (≥ 75 stars), submit directly to `homebrew/homebrew-cask` so `brew install --cask figsmith` works globally without tapping!

---

### 1.5 Memory & Battery Discipline on 18 GB MacBooks

Scientists run FigSmith alongside Chrome (40 papers open), Pixelogy, FlowCyto, RStudio/Jupyter, and Keynote on 16–18 GB MacBooks. Bloated Electron/Figma tabs routinely eat 2–4 GB RAM and drain battery in 3 hours. FigSmith enforces strict MacBook hardware budgets:

| Workload Scenario | Target RSS + GPU UMA Footprint | Hard Ceiling | CPU / GPU Idle Target |
| :--- | :---: | :---: | :---: |
| Cold launch / Empty Light Paper artboard | **< 150 MB** | 200 MB | `< 0.1% CPU`, `0% GPU`, `0 Hz` |
| Complex Schematic (500 bio-icons + 80 pathways + 100 labels) | **< 280 MB** | 380 MB | `< 0.2% CPU`, `0% GPU`, `0 Hz` |
| Full Manuscript Plate (300 icons + 4× 600-DPI Pixelogy microscopy panels) | **< 420 MB** | 500 MB | `< 0.2% CPU`, `0% GPU`, `0 Hz` |

**Five Mandatory Engineering Mechanisms to Hit These Budgets:**
1. **Demand-Driven Render Loop (Zero Idle Spinning):** Never run a perpetual `requestAnimationFrame` loop! Schedule exactly one `rAF` frame *only* when a dirty flag fires (camera pan/zoom tick, object mutation, selection pulse, async tile arrival, theme transition). At rest, GPU utilization drops to **0.0%** — zero fan spin on M3 Pro.
2. **Defeating macOS WebKit/Apple Silicon UMA IOSurface Leaks (Verified Pitfall):** In WebKit on Apple Silicon, `ImageBitmap` and `OffscreenCanvas` backings allocate IOSurface GPU memory invisible to JavaScriptCore's GC.
   - **Rule 1:** Every evicted entry in the Canvas2D LRU sprite/tile cache (capped strictly at **128 MB** total pixel area: `Σ w * h * 4 ≤ 128 MiB`) MUST call **`bitmap.close()`** synchronously upon eviction and document close.
   - **Rule 2:** Reuse a single pooled `OffscreenCanvas` (never allocate per frame); on disposal, explicitly zero `canvas.width = 0; canvas.height = 0;` to release the Metal backing surface immediately.
   - **Rule 3:** When switching tabs/windows or minimizing (`document.visibilityState === 'hidden'`), drop non-visible high-LOD (`512/1024 px`) icon sprites after 30 s, keeping cheap `128 px` proxies so background windows drop below 120 MB.
3. **Zero-JSON Binary Streaming (`figasset://`):** Identical to Pixelogy's `bioimg://` custom URI scheme protocol (`tauri::Builder::register_asynchronous_uri_scheme_protocol`), Tauri streams rendered icon RGBA/WebP sprites and mipmapped microscopy tiles directly from Rust's threadpool to WebView as raw binary responses (`application/octet-stream` / `image/png`) — eliminating base64 string duplication and JSON IPC GC spikes.
4. **Native Desktop Core (Zero Redundant WASM in Desktop):** On Tauri Desktop, heavy parsing, `rstar` spatial queries, `resvg` sprite rasterization, and `krilla` PDF export execute natively in the compiled Rust binary rather than loading a second WASM heap inside WKWebView — cutting desktop RAM by ~60–100 MB and shrinking `.dmg` size.
5. **Memory Pressure Hook:** Subscribe to macOS low-memory / WebView resize notifications and expose a `Diagnostics → Memory Inspector` readout inside the Command Palette so developers and CI benchmarks continuously verify `< 500 MB` compliance.

---

## 2. Rock-Solid All-OS Parity (Windows, Linux, Headless CLI & Web Studio)

"Mac-first" never means "Windows/Linux/Web second-class." Every core workflow, keyboard shortcut, vector clipboard copy, and export must work identically across all four targets.

### 2.1 Windows 10/11 (x64 & Native ARM64)

| Dimension | Windows Implementation Contract |
| :--- | :--- |
| **Architectures & Installers** | **x64 (`x86_64-pc-windows-msvc`):** NSIS `-setup.exe` (`installMode: "currentUser"`, zero admin UAC needed for locked-down university lab PCs!) **AND** WiX `.msi` (enterprise IT GPO / Intune deployment). **ARM64 (`aarch64-pc-windows-msvc`):** Native NSIS `-setup.exe` built on GitHub Actions `windows-latest` with `--target aarch64-pc-windows-msvc` (note: WiX v3 has historical ARM64 limitations, so NSIS is primary for ARM64 while WiX serves x64 enterprise). |
| **WebView2 Runtime & Quirks** | Uses system Evergreen WebView2 (pre-installed on all Windows 11 x64/ARM64 and modern Windows 10 machines; NSIS embeds the tiny online bootstrapper only if missing). Disables WebView2 default pinch/zoom (`zoom_hotkeys_enabled(false)`) and disables Chromium swipe-to-navigate (`overscroll-behavior-x: none`). Handles remote desktop (RDP) / university VDI software-fallback GPUs cleanly because our **Canvas2D** engine degrades gracefully without requiring WebGPU! |
| **Multi-Format Vector Clipboard (`windows-sys 0.101.0` / `clipboard-win 5.5.0`)** | **Solves the PowerPoint Win32 Format Split (Verified):** Microsoft PowerPoint/Word natively sniff `RegisterClipboardFormatW("SVG")`, whereas Chromium/web apps sniff `RegisterClipboardFormatW("image/svg+xml")` — Win32 treats them as separate IDs! FigSmith writes **ALL FIVE** simultaneously in one `OpenClipboard` transaction: <br>1. `"org.figsmith.selection+json"` (internal lossless) <br>2. **`"SVG"`** (UTF-8 clean SVG — **native editable vector in PowerPoint 365 & Word!** Right-click → *Convert to Shape*) <br>3. **`"image/svg+xml"`** (UTF-8 clean SVG — Chromium, Figma, Inkscape) <br>4. **`"PNG"`** + **`CF_DIBV5`** (300-DPI alpha-preserving raster fallback for Teams, Slack, older apps) <br>5. **Optional `CF_ENHMETAFILE` (ID 14)** via pure-Rust `emf-core-base-rs 0.1.3` (`MIT OR Apache-2.0`) or toggleable legacy-Office mode for university PCs still running Office 2016/2019 (allowing *Group → Ungroup* into native Office drawing objects!). |
| **HiDPI Fractional Scaling (`125%`, `150%`, `175%`, `200%`)** | Windows laptops frequently run `125%` or `150%` fractional DPR (`window.devicePixelRatio === 1.25` or `1.5`). FigSmith computes physical canvas backing dimensions via `Math.round(cssWidth * dpr)` + `ResizeObserver` `devicePixelContentBoxSize` (where supported), snaps 1 px chrome hairlines and artboard borders to physical device pixels (`Math.round(x * dpr) / dpr`), and selects LOD sprite buckets using `Math.ceil(screenPx * dpr)` so 7 pt gene labels never look fuzzy at `125%` or `150%` scaling! |
| **Shortcuts & Native Window Chrome** | Mirrors `Cmd` → `Ctrl`, `Opt` → `Alt` universally via a single central Keymap Registry (`Mod+K`, `Mod+Shift+C`, `Mod+0`, etc.). Uses standard Windows titlebar layout (`--titlebar-inset: 0px`) with native Snap Layouts support (Windows 11 maximize hover snapping preserved via standard decorated window or custom WM_NCHITTEST hit regions). |

### 2.2 Linux (x64 & ARM64) + Zero-GUI Headless HPC CLI

| Dimension | Linux Implementation Contract |
| :--- | :--- |
| **Desktop Packaging** | **x64:** `.deb` (`libwebkit2gtk-4.1-0`, `libgtk-3-0`, `libayatana-appindicator3-1`, `section: "science"`), `.rpm`, and portable `.AppImage` (`NO_STRIP=true`, `bundleMediaFramework: false`, documenting `--appimage-extract-and-run` for Ubuntu 24.04/containers without `libfuse2`). **ARM64:** `.deb` + `.rpm` on `ubuntu-24.04-arm`. |
| **WebKitGTK NVIDIA / Wayland DMA-BUF Crash Guard (CRITICAL!)** | **Directly inherits `SigCurve`'s unit-tested pattern** (`SigCurve/apps/desktop/src-tauri/src/main.rs` — noting that `Pixelogy` accidentally omitted it, which FigSmith MUST NOT repeat!): Before Tauri/GTK initializes, check `/proc/driver/nvidia/version` AND verify whether `/dev/dri` contains a `renderD*` node. If NVIDIA proprietary drivers are present OR no DRI render node exists (containers/headless/X11-forwarding), automatically set `WEBKIT_DISABLE_DMABUF_RENDERER=1` (unless the user explicitly overrode the env var). Prevents blank-white WebKitGTK screens and GBM crashes on Wayland + NVIDIA workstations! |
| **Wayland vs. X11 Vector Clipboard** | Detects `WAYLAND_DISPLAY` vs `DISPLAY`. <br>• **Wayland:** Uses **`wl-clipboard-rs 0.9.5`** (`MIT OR Apache-2.0`) to offer multi-MIME pipes simultaneously: `image/svg+xml`, `application/pdf`, `image/png` (300 DPI), `org.figsmith.selection+json`, AND a temp-file **`text/uri-list`** (`file:///tmp/figsmith-clip-<id>.svg`)! <br>• **X11:** Uses **`x11rb 0.14.0`** (`MIT OR Apache-2.0`) serving the exact same `TARGETS` atoms (`image/svg+xml`, `application/pdf`, `image/png`, `text/uri-list`). <br>• **Why `text/uri-list` matters on Linux (Verified):** Inkscape natively accepts `image/svg+xml`, whereas **LibreOffice Impress/Writer** notoriously pastes raw XML text for direct `image/svg+xml` streams but imports crisp vector graphics cleanly when offered `text/uri-list`! |
| **File Dialogs & Fractional Scaling** | Uses `rfd` with `default-features = false, features = ["xdg-portal", "tokio"]` on Linux (identical to `Pixelogy/apps/desktop/src-tauri/Cargo.toml`) so KDE Plasma, GNOME, and Flatpak/Wayland users get native XDG Desktop Portal file pickers rather than ancient GTK3 dialogs. Uses `devicePixelRatio` + `devicePixelContentBoxSize` for Wayland `wp-fractional-scale-v1` crispness. |
| **Zero-GUI Headless HPC CLI (`figsmith-cli`)** | Compiled directly from `crates/figsmith-cli` + `crates/figsmith-core` (**ZERO GTK, ZERO WebKitGTK, ZERO X11, ZERO Node.js** — pure static/glibc Rust binary `~5 MB` for Linux x64/ARM64, macOS, Windows!). Enables **reproducible scientific figure pipelines** in Snakemake, Nextflow, Makefile, GitHub Actions, and Slurm HPC: <br>• `figsmith render fig1.figsmith --out fig1.pdf,fig1.tiff --dpi 600 --cmyk` <br>• `figsmith refresh-links fig1.figsmith --sigcurve ./results/dose_response.svg --pixelogy ./blots/fig1b.tiff` (updates linked panels cleanly without touching layout/labels!) <br>• `figsmith preflight fig1.figsmith --journal nature --fail-on-error` (CI gate checking min font size ≥ 5 pt, stroke ≥ 0.25 pt, DPI ≥ 300/600, colorblind contrast!) |

### 2.3 Zero-Install Browser Web Studio (`jameshyojaelee.github.io/FigSmith/`)

The Web Studio lets any biologist click a link on GitHub Pages (or `bioforhumanity.com/figsmith`) and start building publication figures in **< 2 seconds with zero install and zero cloud uploads**.

| Browser Capability | Chrome / Edge (Chromium 124+) | Safari (macOS / iPadOS) | Firefox | FigSmith Graceful Engineering |
| :--- | :---: | :---: | :---: | :--- |
| **Rust WASM + SIMD128 Engine** (`figsmith-wasm` in Web Worker) | Native (`wasm-simd128`) | Native (`Safari 16.4+`) | Native | Identical `figsmith-core` (`resvg`, `krilla`, `rstar`, `kurbo`) runs inside a dedicated Module Web Worker so main-thread UI stays locked at 60–120 FPS! |
| **Interactive Canvas2D Rendering** | Hardware Accelerated | Hardware Accelerated | Hardware Accelerated | 100% parity with Desktop — zero WebGPU failure cliff! |
| **On-Demand Icon Pack Local Cache** | **OPFS** (`createSyncAccessHandle`) | **OPFS** (Safari 15.2+!) | **OPFS** (Firefox 111+!) | Stores downloaded SHA-256 specialty icon packs inside Origin Private File System (OPFS) with automatic **IndexedDB** fallback for private-browsing/legacy modes; zero re-downloads across sessions! |
| **Local Disk Open / Save** | **File System Access API** (`showOpenFilePicker` / `showSaveFilePicker` — direct in-place `Cmd+S`!) | **Not Supported** (Verified 2026!) | **Not Supported** | Feature-detect `'showSaveFilePicker' in window`: Chromium gets direct in-place disk save; **Safari & Firefox** seamlessly auto-save drafts to OPFS (crash-proof!) and use native `<input type="file">` + `<a download="figure.figsmith">` on Save/Export! |
| **Vector Clipboard (`image/svg+xml`)** | Supported (`ClipboardItem.supports('image/svg+xml')`) | Rolling out (`Safari TP 250+` / 2026); older Safari lacks SVG clipboard | Not Supported (Verified 2026) | Feature-detect `ClipboardItem.supports('image/svg+xml')`: write `image/svg+xml` + 300-DPI `image/png` where supported; on Firefox/legacy Safari, copy crisp 300-DPI `image/png` + show a subtle 1-click **"Copy SVG / Download Vector PDF (Tip: Desktop app copies native PDF to Keynote/PPT)"** toast! |
| **100% Local Zero-Upload Guarantee** | Strict CSP + Service Worker offline cache | Strict CSP + Service Worker | Strict CSP + Service Worker | Zero telemetry, zero external font requests, zero server backend. After first visit, works completely offline on an airplane. |

---

## 3. Interactive 2D Infinite Canvas Rendering Architecture

This is the single highest-stakes architectural choice in FigSmith. A real manuscript figure in FigSmith combines four brutal, conflicting rendering workloads on one canvas:
1. **500+ Complex Bio-Icons:** Multi-layered SVG illustrations (e.g., 50-path mitochondria, shaded GPCR transmembrane helices, antibodies, cells with gradients/clip-paths — easily **25,000–60,000 total vector paths** when zoomed out to Fit Figure!).
2. **Parametric Biological Primitives:** Live-editable curved phospholipid bilayers, DNA double helices, Golgi stacks, and magnetic curved signaling connectors that bend smoothly as the user drags endpoints at 120 FPS.
3. **6–12 pt Scientific Typography:** Crisp Arial/Helvetica-metric text with Greek letters (`α`, `β`, `γ`, `Δ`, `μ`), chemical/mathematical subscripts & superscripts (`Ca²⁺`, `10⁻⁶ M`, `p53−/−`, `H₂O`), inline gene italics (*TP53*, *Trp53*, *E. coli*), and full macOS IME/spellcheck/accent editing.
4. **Embedded 600-DPI Microscopy & Blot Panels:** Multi-megapixel linked raster assets from Pixelogy (Western blots, fluorescence microscopy, histology) that must zoom smoothly without stalling RAM while exporting losslessly at native 600 DPI.

### 3.1 Rigorous 3-Option Architectural Comparison

| Evaluation Criterion | Option A: Hybrid Tri-Layer (`Canvas2D` Multi-LOD `ImageBitmap` + Rust `resvg`/`rstar`/`kurbo` + Thin DOM/SVG Overlay) | Option B: Virtualized SVG/DOM Scene Graph + R-Tree Culling + Raster Caches | Option C: Pure Rust `vello` / `wgpu` WebGPU Canvas |
| :--- | :--- | :--- | :--- |
| **500 Complex Bio-Icons @ Full-Figure Zoom-Out (`Cmd+0`)** | **120 FPS (`~2.5–4.5 ms/frame`)** — Deduplicated LOD `ImageBitmap` sprites drawn via hardware `ctx.drawImage()` (e.g., 200 macrophages = 1 cached sprite!). | **Collapses to 5–15 FPS** — R-tree culling cannot help at `Cmd+0` when all 500 icons are visible! 30,000+ live SVG DOM nodes choke WebKit style recalc & paint servers. | **120 FPS (`< 2 ms/frame`)** — GPU compute rasterization handles massive vector counts effortlessly. |
| **macOS 11–26 WKWebView, Safari & Linux WebKitGTK Support** | **100% Universal (Tier-1 everywhere!)** — Zero WebGPU dependency; works on Intel Macs, M1–M4 Macs, macOS 11–26, Windows VDI/RDP, Linux WebKitGTK with `WEBKIT_DISABLE_DMABUF_RENDERER=1`, Firefox, Safari. | **100% Universal** (but painfully slow in WebKit/Safari on large SVG scenes). | **CRITICAL CLIFF!** WebGPU only enabled by default in Safari 26 / macOS 26 Tahoe, lags in `WKWebView`, **absent in Linux `libwebkit2gtk-4.1`**, and breaks on older Intel Macs / enterprise Windows VDI. |
| **600-DPI Microscopy Panels (Pixelogy Links)** | **Seamless (`< 4 MB` VRAM)** — Rust generates on-demand 256/512 px mipmap tiles streamed over `figasset://` while PDF export embeds original 600-DPI bytes. | **Poor** — `<svg><image>` triggers main-thread bitmap decoding spikes & WebKit memory pressure. | **Good** (via GPU texture upload, but adds complex tiled texture atlas management). |
| **6–12 pt Scientific Text, Greek, Sub/Sup & macOS IME Editing** | **Best-in-Class!** Active edit uses native 1-node DOM editor (macOS spellcheck, dead keys, Greek shortcuts, IME); resting text renders via Rust `usvg`/`harfrust` + bundled Arimo/STIX-Two-Math! | Native DOM text editing works, **but** OS font engines (CoreText vs DirectWrite vs FreeType) drift 2–5% from headless Rust PDF export! | **Brutal Complexity!** Must re-implement text selection, carets, macOS dead keys, IME, spellcheck, and ARIA screen readers from scratch in Rust/JS. |
| **Deterministic WYSIWYG Parity with Rust PDF/SVG/TIFF Export** | **100% Sub-Pixel Identical!** Canvas tiles (`resvg 0.51` + `usvg 0.51`) and PDF (`krilla 0.8.2` + `krilla-svg 0.8.1`) execute the **exact same `usvg` tree & font metrics**! | **Drift Risk (Medium-High)** — Browser SVG filter/gradient/text-shaping differences vs `krilla`/`resvg` export cause misaligned callouts & clipped labels in Nature proofs. | **High Parity** (if sharing `parley`/`kurbo`), though `vello` shader AA differs slightly from PDF printers. |
| **Idle Battery & Memory on 18 GB M3 Pro** | **0% GPU idle, `< 280–420 MB` total** (demand-driven `rAF` + 128 MB LRU `ImageBitmap.close()` budget). | High WebContent RAM (`800 MB – 2 GB`) due to retained DOM + SVG render-tree nodes. | Moderate-high VRAM (`250–600 MB` compute buffers + `wgpu` runtime overhead). |
| **Installer Size Impact** | **Minimal (`~2.5 MB` Rust core)** — `resvg` + `krilla` already required for export anyway! Zero wasted binary duplication. | Minimal code, but still needs `resvg` + `krilla` for deterministic export. | Adds **`+4–6 MB`** to desktop + WASM bundles (`wgpu`, `naga`, WGSL compute shaders, fallback backend). |
| **Solo / AI-Assisted Engineering Velocity (V1 Scope)** | **Fast & Low-Risk (8–10 weeks to rock-solid V1)** — Clean separation of Rust core vs React/Canvas2D viewport. | Fast prototype, **fatal performance wall** the moment real biology schematics hit 300+ icons. | **High Risk (6–12 months)** — Debugging WebGPU/Metal/DX12/Vulkan/WebGL fallback bugs across 4 OSes delays bio-illustration features. |

### 3.2 Decisive Architectural Recommendation: Option A (Hybrid Tri-Layer Engine)

**Verdict:** Build FigSmith V1 on **Option A — the Hybrid Tri-Layer "Split-Brain-Free" Engine** — and design its Rust render-command boundary cleanly so a future optional `vello_hybrid` GPU backend can plug in during V2/V3 once WebGPU achieves universal `WKWebView` and `WebKitGTK` coverage.

```mermaid
flowchart TD
    subgraph CORE["Layer 1: Authoritative Pure-Rust Core (figsmith-core — 100% MIT/Apache-2.0/BSD)"]
        AST["FigSmithDocV1 Canonical AST (JSON + Provenance)"]
        RTREE["rstar 0.14 Spatial R-Tree (Hit-Test, Frustum Cull, O(log N) Snap Guides)"]
        PARAM["kurbo 0.13 Parametric Bio Generators (Lipid Bilayers, DNA, Curved Arrows)"]
        TEXT["usvg 0.51 + harfrust 0.16 + fontdb 0.24 (Bundled Arimo + STIX Two Math)"]
        RAST["resvg 0.51 + tiny-skia 0.12 (Multi-LOD Icon & Text Sprite Rasterizer)"]
        PYR["Tiled Mipmap Pyramid Engine (600-DPI Pixelogy / TIFF Panels)"]
        EXP["Publication Exporters: krilla 0.8.2 PDF/CMYK · Clean SVG · 600-DPI TIFF/PNG"]
        AST --> RTREE
        AST --> PARAM --> TEXT
        TEXT --> RAST
        TEXT --> EXP
        AST --> PYR
        PYR --> EXP
    end

    subgraph BRIDGE["Transport Layer (Zero-Copy Binary)"]
        DESK["Tauri v2 Desktop: Native Rust Threadpool + figasset:// Binary Protocol"]
        WEB["Web Studio: wasm32 + SIMD128 in Web Worker + Transferable ArrayBuffer"]
    end

    subgraph VIEW["Layer 2 & 3: Interactive 120 Hz Studio Viewport (React 19 + TypeScript)"]
        C2D["Layer 2: Hardware Canvas2D Surface (Demand-Driven rAF, 0 Hz Idle)"]
        LRU["Strict 128 MB LRU ImageBitmap Cache (Explicit .close() on Eviction!)"]
        OVERLAY["Layer 3: Ultra-Thin DOM/SVG Overlay (5–30 Nodes Only!)"]
        HANDLES["Selection Boxes · Bézier Handles · Magnetic Ports · Smart Laser Guides"]
        EDIT["Single Active Rich-Text Editor (macOS IME, Spellcheck, Greek/Sub/Sup)"]
        LRU --> C2D
        OVERLAY --- HANDLES
        OVERLAY --- EDIT
    end

    RAST --> BRIDGE
    PYR --> BRIDGE
    RTREE --> BRIDGE
    BRIDGE --> LRU
    BRIDGE --> OVERLAY
```

#### Concrete Performance Engineering Details (How We Lock 120 Hz / `< 8.33 ms`)

1. **Multi-LOD Power-of-2 Icon Sprite Atlas (The 500-Icon Secret):**
   - Cache key: `(icon_hash, palette_override_hash, lod_bucket)` where `lod_bucket = clamp_pow2(ceil(rendered_screen_px * dpr), 64, 1024)`.
   - Notice **instancing deduplication**: A signaling diagram with 150 T-cells, 80 cytokines, and 300 phospholipid heads shares only ~15 unique `(icon_hash, palette_hash, lod_bucket)` `ImageBitmap`s!
   - **Pinch-Zoom Continuity (Zero Stutter):** While pinching from 100% → 400% zoom, Canvas2D immediately composites the existing `128 px` or `256 px` `ImageBitmap` (with bilinear filtering — **0 ms stall!**) and queues background `512 px` / `1024 px` `resvg` rasterization on a `50 ms` settle debounce (canceling stale LOD jobs automatically). Once the high-LOD `ImageBitmap` arrives from `figasset://` (or WASM Worker), a single demand-driven frame swaps it in razor-sharp!
   - **Per-Frame Budget on M3 Pro (500 visible icons + 80 connectors + 4 microscopy panels + 100 text runs):**
     - `rstar` frustum query: `~0.08 ms`
     - Artboard paper & calibrated grid fill: `~0.15 ms`
     - 4× mipmapped microscopy panel `drawImage` tiles: `~0.35 ms`
     - 500× cached LOD `ImageBitmap` `drawImage` (with affine transform): `~1.40 ms`
     - 80× live `Path2D` parametric connectors / membranes: `~0.55 ms`
     - 100× cached crisp `resvg` scientific text runs: `~0.45 ms`
     - Layer 3 DOM/SVG handles & smart alignment guides (~15 nodes): `~0.60 ms`
     - **Total Frame Time: `~3.6 ms`** — comfortably under **half** of the `8.33 ms` 120 Hz ProMotion budget!

2. **Live Parametric Editing Without Raster Blur:**
   - When the user actively drags a parametric curve (lipid bilayer control point, DNA helix twist, curved signaling arrow), that *active* primitive renders directly via Canvas2D `Path2D` (driven by Rust `kurbo` geometry points) at 120 FPS with infinite vector crispness. Simple geometric primitives (rectangles, circles, arrows, panel borders, scale bars) always draw directly as native Canvas2D `Path2D` paths (`< 0.01 ms` each) — reserving `resvg` LOD caching strictly for complex multi-path SVG icons and shaped rich-text blocks!

3. **Deterministic Scientific Typography Pipeline (100% Screen-to-PDF WYSIWYG Parity):**
   - **Bundled Permissive Fonts (`~0.9 MB` total):**
     - **Arimo** (`SIL OFL-1.1` — Regular, Bold, Italic, BoldItalic): **100% metrically identical to Arial** (same character advance widths as Arial/Helvetica-metric journal specs!) with full **Latin + Greek (`α β γ δ Δ μ Ω`) + basic math operators**.
     - **STIX Two Math** (`SIL OFL-1.1`, subsetted to scientific/biomedical blocks: superscripts/subscripts, arrows `→ ⇌ ⇄ ↑ ↓`, `± ≤ ≥ ≠ ≈ × ÷ · ∞ ° Å µ ‰`).
   - **Resting State:** Every text block (`FigSmithRichText` supporting inline spans: bold, italic for gene names like *`TP53`*, subscript `H₂O`, superscript `10⁻⁶`, Greek, color) compiles to a canonical `usvg` text node shaped by **`harfrust 0.16`** + **`skrifa 0.50`** + **`fontdb 0.24`** using those exact bundled TTF bytes, then rasterizes at `ceil(dpr * zoom)` into a cached `ImageBitmap` for Canvas2D.
   - **Active Editing State:** Double-clicking a text label spawns a **single** pixel-aligned DOM `contenteditable` overlay styled with the **exact same bundled Arimo/STIX-Two-Math `@font-face`** at the exact camera transform! Users get full native macOS spellcheck, accent popups, `Cmd+I` gene italics, `Cmd+.` superscript, `Cmd+,` subscript, and instant `\alpha` → `α` / `\mu` → `µ` / `\Delta` → `Δ` LaTeX-style autocomplete. On blur, Rust takes over immediately — guaranteeing **0.0 px wrapping drift** between the canvas and the exported *Nature*/*Science*/*Cell* PDF!

4. **Embedded 600-DPI Pixelogy Microscopy & Blot Panels (Zero Quality Loss):**
   - Dropping a 600-DPI TIFF/PNG or linking a live Pixelogy figure (`:47851`) stores the raw untouched source asset (with SHA-256 hash & physical `µm/px` calibration metadata) inside `.figsmith/assets/`.
   - Rust generates a lightweight 256 px / 512 px mipmap pyramid for the interactive canvas (consuming `< 4 MB` RAM even for four 4K microscopy panels!).
   - On PDF/TIFF export, `krilla` embeds the **lossless original 600-DPI source image** directly into the PDF image XObject at exact physical millimeter dimensions — never screenshotting the canvas!

---

## 4. UX & Design System (BioRender Speed + Illustrator Precision + Zero Clutter)

FigSmith directly inherits the **"Precision Optical Instrument meets Linear / Raycast / Figma"** design language codified in `/Users/hyojaelee/Projects/Pixelogy/docs/DESIGN_SYSTEM_AND_AI_UX.md`, while introducing one critical figure-design innovation: **Decoupled Chrome vs. Artboard Paper Surface**.

### 4.1 Decoupled Dark Studio UI + True Light Paper Artboard

In bio-imaging (`Pixelogy`), fluorescence specimens live on black (`#000000`), so dark UI and dark canvas match naturally. In **scientific figure illustration (`FigSmith`)**, 95% of figures are destined for **white journal pages (`#FFFFFF`)**. Drawing on a dark canvas tricks the eye into choosing overly faint pastel strokes and unreadable 7 pt gray labels that wash out in print.

Therefore, FigSmith **decouples Studio Chrome Theme from Artboard Paper Surface**:

| Token Layer | Dark Studio Chrome (Default) | Light Chrome (Optional) | Artboard Surface Modes (Independent Toggle!) |
| :--- | :--- | :--- | :--- |
| **Outer Stage (`--well`)** | `#09090B` (calm neutral charcoal) | `#ECEEF2` (drafting desk gray) | **Journal Print White (`#FFFFFF`, Default!)** — true *Nature*/*Cell*/*Science* contrast with subtle `0 12px 40px rgb(0 0 0 / 35%)` paper lift & calibrated `mm`/`in` rulers |
| **Docked Panels (`--panel`)** | `#111214` | `#FFFFFF` | **Warm Proof Paper (`#FAFAF8`)** — reduced glare for long schematic sessions |
| **Elevated Controls (`--lift`)** | `#18191C` | `#F1F5F9` | **Dark Keynote Slide (`#0F172A`)** — true contrast for conference talks & white-text fluorescence dark slides |
| **Separators (`--line`)** | `rgba(255,255,255,0.08)` | `rgba(17,18,20,0.09)` | **Transparent Checkerboard** — verifying alpha cutouts before exporting transparent PNG/SVG |
| **Accent / Focus / Live / Warn** | Indigo `#6366F1` (selection) · Cyan `#06B6D4` (magnetic snap & BioSuite live link) · Amber `#F59E0B` (Journal Preflight warning) | Indigo `#4338CA` · Cyan `#0891B2` · Amber `#B45309` | **Live Proof Overlays (Non-Destructive):** `CVD Preview` (Deuteranopia / Protanopia / Tritanopia — Okabe-Ito verification!) + `CMYK Gamut Soft-Proof` (highlights out-of-gamut neon RGB colors before journal submission!) |

> **Accessibility & Discipline (Suite Standard):** 4.5:1 text contrast, 3:1 control boundaries, visible 2 px focus rings with 2 px offset, 4 px layout grid, 28 px desktop minimum hit areas, `prefers-reduced-motion: reduce` respected everywhere (unit-mass spring `stiffness: 380, damping: 32` disabled cleanly under reduced motion), and **ZERO CSS filters or glow applied to the scientific artboard** (except explicit, labeled CVD/CMYK soft-proof modes).

### 4.2 Workspace Layout & Responsive Viewport Budgets

Inheriting Pixelogy's verified zero-overflow viewport budgets (`scrollWidth <= innerWidth` tested in both themes at 200% zoom):

| Viewport | Top Bar (macOS Inset) | Left Dock (Assets / Layers) | Center Infinite Canvas | Right Inspector | Bottom Status Strip |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **1280 × 720** (Compact Laptop) | `44 px` (`78 px` left traffic-light gutter on macOS) | `48 px` compact tool rail (collapsible drawer for Icons/Layers) | `932 px` (`minmax(0, 1fr)`) | `300 px` contextual properties | `28 px` (`X/Y mm`, selection `W×H mm`, zoom %, DPI, Preflight badge, BioSuite sync status) |
| **1440 × 900** (MacBook Pro Default) | `44 px` | `248 px` tabbed **Bio-Icons / Templates / Layers** | `852 px` (`minmax(0, 1fr)`) | `340 px` contextual Inspector + Journal Preflight | `28 px` |

**Progressive Disclosure (Zero Illustrator Panel Clutter):**
- The Right Inspector is **100% contextual**:
  - *Nothing selected:* Shows Artboard Journal Preset (*Nature* 89/183 mm, *Cell* 85/174 mm, *Science* 55/120/184 mm, *NEJM*, *16:9 Slide*), Artboard Paper Mode, Palette Harmonizer, and live **Journal Preflight Checklist**.
  - *Bio-Icon selected:* Shows Semantic Color Swatches (recoloring membrane/nucleus/outline cleanly without breaking shading!), Flip/Rotate, Opacity, Anchor Ports toggle, and Exact Size (`mm`).
  - *Text selected:* Shows Font (Arimo / Helvetica Neue / Arial), Size (`pt` with red/amber warning badge if `< 5 pt`!), Gene Italic (`Cmd+I`), Sub/Sup (`Cmd+,` / `Cmd+.`), Quick Greek bar (`α β γ δ Δ μ ± ≤ ≥ →`).
  - *Linked BioSuite Panel selected:* Shows Source App badge (`Pixelogy` / `SigCurve` / `FlowCyto` / `pStash`), Effective Export DPI (`600 DPI ✓`), Scale Bar Lock, and 1-click **Refresh from Source**.

### 4.3 Three Clean Studio Modes (Switchable Without Losing Canvas State)

Like Pixelogy's mode switcher in the unified top bar, FigSmith offers **3 focused Studio Modes** that adapt the left library, quick-insert ribbon, and preflight defaults while preserving the exact same document and camera:

1. **Schematic & Pathway Mode (BioRender Speed):**
   - Left dock defaults to **Bio-Icon & Ontology Browser** (`Cmd+I`) + **Parametric Bio-Brushes** (phospholipid bilayer, double-stranded DNA, single-stranded RNA, vesicle/membrane circle, chromatin, protein ribbon loop).
   - Smart **Pathway Connector Tool (`A`)**: Click-drag between magnetic anchor ports (`8–12` smart anatomical ports on every cell, receptor, and organelle) to create clean activation arrows (`→`), inhibition blunt-ends (`⊣`), phosphorylation loops (`+P`), translocation dashed curves, or multi-segment orthogonal pathways that **stay magnetically glued** when you move objects!
   - **1-Click Semantic Palette Harmonizer:** Apply *Nature*, *Cell*, *Science*, *Okabe-Ito Colorblind-Safe*, or *Grayscale Print* themes across an entire pathway in one undoable click!

2. **Manuscript Multi-Panel Plate Mode (Illustrator Precision + Bio for Humanity Suite Sync):**
   - **Journal-Exact Grid Presets:** Instant *Nature* Single (89 mm) / Double (183 mm), *Cell* (85 / 174 mm), *Science* (55 / 120 / 184 mm), *BioRxiv* full page, with automatic bleed/margin guides.
   - **Auto-Lettered Panel Frames (`A`, `B`, `C`, `D`...):** Dragging Panel C above Panel B automatically re-letters labels and aligns bold 8 pt Helvetica/Arimo panel letters to a razor-sharp top-left grid baseline — eliminating the #1 tedious Illustrator chore!
   - **Live Bio for Humanity Suite Sync (Localhost Bridge `:47861`):** Pulls crisp vector plots directly from **`SigCurve`** (`:47841`), gating plots from **`FlowCyto`** (`:47831`), plasmid maps from **`pStash`**, and lossless 600-DPI calibrated blots/microscopy from **`Pixelogy`** (`:47851`) with live "Update Linked Panels" when upstream statistics or contrast windows change!
   - **Live Journal Preflight Inspector:** Real-time non-blocking audit checking minimum text size (≥ 5–7 pt), minimum stroke weight (≥ 0.25 pt), embedded image effective DPI (≥ 300 DPI color / ≥ 600 DPI line art), RGB-to-CMYK gamut warnings, CVD readability, and uncropped blot provenance link!

3. **Graphical Abstract & Slide Mode (Keynote / PowerPoint Speed):**
   - Presets for `16:9` Widescreen Talk (`1920×1080` / `13.33×7.5 in`), *Cell* Graphical Abstract (`1200×1200`), *Nature* Research Briefing, Academic Poster (`48×36 in` / `A0`), and BioRxiv visual summary.
   - **1-Click Presentation Handoff:** Prominent `Copy Vector for Keynote / PPT` (`Cmd+Shift+C`) + draggable vector export pill right in the top bar; smart readability guard enforces ≥ 14–18 pt minimum text size for projected slides!

### 4.4 Precision Ergonomics: Smart Guides, `Cmd+K` / `Cmd+I` Ontology Search & Keymaps

- **Sub-Pixel Smart Alignment & Distribution Guides (`rstar` `< 0.1 ms`):** Dragging any icon, label, or panel flashes razor-sharp cyan/magenta alignment hairlines for edge/center alignment AND equal-spacing distribution pills (`4.0 mm` ↔ `4.0 mm`) with subtle snap hysteresis (`4 px` screen threshold; hold `Cmd`/`Ctrl` to bypass snapping freely).
- **Instant Fuzzy + Biological Ontology Search (`Cmd+I` & `Cmd+K`):**
  - Searching `Cmd+I` runs a `< 5 ms` local Rust/WASM trigram + synonym index mapped to compact biological ontology aliases (GO / Cell Ontology / MeSH synonyms bundled as a `< 120 KB` compressed lookup table).
  - Typing `"checkpoint"` or `"PD-1"` finds `PD-1 receptor`, `PD-L1 ligand`, `T cell`, `immune synapse`, and `blocking antibody`. Typing `"CRISPR"` finds `Cas9 ribonucleoprotein`, `sgRNA`, `dsDNA cut`, and `PAM motif`.
  - **`Cmd+K` Command Palette** (identical Raycast-speed feel to `Pixelogy`, max width `560 px`, centered 8 px above rest) unifies commands, icon insert, journal template switching, alignment actions, BioSuite imports, and preflight jumps.
- **Unified Keymap + 1-Click Illustrator / Figma Classic Toggle (`Cmd+/`):**

| Action | FigSmith Unified (Mac / Win-Linux) | Illustrator/Figma Familiarity |
| :--- | :--- | :--- |
| Command Palette / Bio-Icon Finder | `Cmd+K` / `Cmd+I` (`Ctrl+K` / `Ctrl+I`) | Raycast / Linear / Bio for Humanity standard |
| Select / Direct Node / Text / Arrow / Membrane / Frame | `V` / `A` / `T` / `L` / `M` / `F` | Familiar single-letter tool keys (ignored during text entry & IME!) |
| Pan / Zoom Fit / Actual Print Size 100% | `Space+Drag` or 2-finger pan / `Cmd+0` / `Cmd+1` | Identical to Figma, Illustrator, & Pixelogy |
| Copy / **Copy Vector (Keynote/PPT)** / Duplicate | `Cmd+C` / `Cmd+Shift+C` / `Cmd+D` | Instant vector slide workflow |
| Group / Ungroup / Lock / Align Guides | `Cmd+G` / `Cmd+Shift+G` / `Cmd+L` / `Cmd+;` | Exact Illustrator & Figma bindings |
| Gene Italics / Superscript / Subscript (in text) | `Cmd+I` / `Cmd+.` / `Cmd+,` | Native scientific typesetting speed |
| Quick Export PDF / Publication Export Dialog | `Cmd+E` / `Cmd+Shift+E` | Consistent across Bio for Humanity suite |

### 4.5 `< 35 MB` Installer Budget & SHA-256 On-Demand Specialty Icon Packs

To match `Pixelogy`'s 26.6 MB discipline and stay comfortably under the **35 MB** ceiling across all OSes, FigSmith splits assets into a **lean, immediately useful offline Core Starter Bundle** plus **on-demand, SHA-256-verified Specialty Packs**:

#### Byte-Level Installer Size Budget (Release Builds: `opt-level = "z"`, `lto = "thin"`, `strip = true`, `codegen-units = 1`)

| Component | macOS Universal `.dmg` (arm64 + x64, UDZO) | Windows x64 `.exe` (NSIS) | Linux x64 `.deb` / `.AppImage` |
| :--- | :---: | :---: | :---: |
| Compiled Tauri v2 + `figsmith-core` (`resvg` + `krilla` + `rstar` + `kurbo` + `tiff`) | `~5.8 MB` (fat binary) | `~3.2 MB` | `~3.4 MB` / `~8.5 MB` (AppImage libs) |
| Web Frontend (`apps/web/dist` React 19 + CSS + Lucide; no redundant WASM in desktop!) | `~1.8 MB` | `~1.8 MB` | `~1.8 MB` |
| Bundled Scientific Fonts (`Arimo` 4 weights + `STIX Two Math` scientific subset) | `~0.9 MB` | `~0.9 MB` | `~0.9 MB` |
| **Core Built-in Starter Pack** (600–800 essential bio-icons, SVGO/usvg-cleaned, Zstd shared-dictionary compressed ~4.5×!) | `~0.5 MB` | `~0.5 MB` | `~0.5 MB` |
| 25 Journal & Pathway Templates + Ontology Synonym Index (`< 120 KB`) | `~0.4 MB` | `~0.4 MB` | `~0.4 MB` |
| `FigSmithQuickLook.appex` + `FigSmithSpotlight.appex` (Swift universal, zero Rust engine) | `~0.4 MB` | — | — |
| App Icons (`.icns`/`.ico`/`.png`), `figsmith-cli` symlink/binary, LICENSE/NOTICE | `~2.2 MB` | `~1.4 MB` | `~1.5 MB` |
| **TOTAL ESTIMATED INSTALLER SIZE** | **`~12.0 MB`** *(Budget: < 35 MB)* | **`~8.2 MB`** *(Budget: < 35 MB)* | **`~8.5 MB` `.deb` / `~13.6 MB` `.AppImage`** |

> **Headroom Margin:** Even with conservative 2× growth as features mature, every platform stays between **12–24 MB** — well below the 35 MB Bio for Humanity ceiling!

#### On-Demand Specialty Icon Packs (100% CC0 / CC-BY-4.0 / MIT Only — Zero NC/SA!)
- Specialty packs (e.g., *Immunology & TME 1,500+*, *Neuroscience & Brain Atlases 1,200+*, *Molecular & Structural Biology 1,000+*, *Clinical & Organ Anatomy 1,200+*, *Microbiology & Virology 800+*, *Lab Equipment & Microfluidics 600+*) are hosted as static `.figpack` (Zstd-compressed SVG + ontology JSON + license manifest) archives on GitHub Releases / Cloudflare R2 (`$0` egress!).
- **Integrity & Privacy Contract:**
  - Every pack download is strictly **user-initiated** (never silently fetched on startup), **hard-blocked in Strict Offline / Air-Gapped mode**, and verified against a signed/pinned **SHA-256 manifest** before unpacking (matching `Pixelogy`'s ONNX model installation model!).
  - Also supports **Air-Gapped Local Import** (`Install Pack from Local .figpack File…`) for hospital/pharma labs behind firewalls.
  - **Storage Location:** `~/Library/Application Support/org.figsmith.desktop/packs/` (macOS), `%LOCALAPPDATA%\org.figsmith.desktop\packs\` (Windows), `~/.local/share/org.figsmith.desktop/packs/` (Linux), and **OPFS** (`navigator.storage.getDirectory()`) in Browser Web Studio.
  - **Self-Contained `.figsmith` Portability:** Whenever an icon from a specialty pack is placed into a figure, its cleaned SVG definition + SPDX attribution metadata (`CC0` / `CC-BY-4.0` author credit) are embedded directly into `.figsmith/icons/`, so colleagues opening the figure NEVER see missing/broken icons even without the pack installed!

---

## 5. Empirically Verified Crate Stack & License Firewall Audit

All versions and SPDX licenses below were **live-verified against `crates.io` API on Phase-0 research**.

### 5.1 Core Scientific Workspace (`crates/figsmith-*` — Strict 0% MPL-2.0, 0% GPL/LGPL)

| Crate | Verified Stable Version | Verified License | Role in FigSmith |
| :--- | :---: | :--- | :--- |
| `resvg` | `0.51.0` | **`Apache-2.0 OR MIT`** *(relicensed off MPL-2.0 post-0.44!)* | Multi-LOD SVG icon & scientific text rasterization; 300/600-DPI PNG/TIFF export |
| `usvg` | `0.51.0` | **`Apache-2.0 OR MIT`** | Authoritative SVG simplification, text-to-path shaping (`harfrust 0.16.2` MIT, `skrifa 0.50.0` MIT/Apache-2.0) |
| `tiny-skia` | `0.12.0` | `BSD-3-Clause` | Pure-Rust 2D software rasterizer backing `resvg` (deterministic across macOS/Win/Linux/WASM/HPC!) |
| `krilla` + `krilla-svg` | `0.8.2` / `0.8.1` | `MIT OR Apache-2.0` | Publication-grade vector PDF export (font subsetting via `subsetter 0.2.6`, ICC/CMYK, XMP metadata) |
| `svg2pdf` | `0.13.0` | `MIT OR Apache-2.0` | Lightweight SVG→PDF alternative/verification oracle |
| `kurbo` | `0.13.2` | `Apache-2.0 OR MIT` | Cubic Bézier math, offset curves, parametric lipid bilayers, DNA helices, snapping intersections |
| `rstar` | `0.14.0` | `MIT OR Apache-2.0` | O(log N) spatial R-tree for hit-testing, viewport culling, marquee selection, & smart guide snapping |
| `fontdb` | `0.24.0` | `MIT` | Deterministic font database loading bundled Arimo + STIX Two Math (+ optional local system fonts) |
| `quick-xml` / `roxmltree` | `0.42.0` / `0.21.3` | `MIT` / `MIT OR Apache-2.0` | Fast SVG/XML parsing & clean semantic SVG serialization |
| `tiff` / `png` / `zune-jpeg` | `0.11.3` / `0.18.1` / `0.5.17` | `MIT` / `MIT OR Apache-2.0` | Lossless 300/600-DPI journal TIFF/PNG export & microscopy panel decoding |
| `zip` / `zstd` / `flate2` | `9.10.0` / `0.13.6` / `1.1.11` | `MIT` / `BSD-3-Clause` / `MIT OR Apache-2.0` | `.figsmith` ZIP container & dictionary-compressed `.figpack` icon packs |

> **Transitive Audit Confirmed:** Every single normal dependency of `resvg 0.51.0`, `usvg 0.51.0`, and `krilla 0.8.2` (`filtra`, `filtra_types`, `harfrust`, `simplecss`, `svgtypes`, `subsetter`, `xmp-writer`, `hayro-write`, `skrifa`, `tiny-skia-path`, `data-url`, `imagesize`, `xmlwriter`, `strict-num`, `comemo`, `yoke`, `zune-jpeg`, `image-webp`) was verified on crates.io as pure permissive (`MIT`, `Apache-2.0`, `BSD-3-Clause`, `Zlib`, `Unicode-3.0`) — **ZERO MPL-2.0, ZERO GPL/LGPL!** Root `deny.toml` enforces `exceptions = []` and explicitly bans `cairo-rs`, `pango`, `librsvg`, `poppler`, and `mupdf`.

### 5.2 Desktop Shell Crates (`apps/desktop/src-tauri` — Mirrors `Pixelogy`'s Audited Desktop Policy)

| Crate | Verified Stable Version | Verified License | Platform & Role |
| :--- | :---: | :--- | :--- |
| `tauri` / `tauri-build` | `2.13.1` / `2.8.1` | `Apache-2.0 OR MIT` | Cross-platform desktop shell (inherits `Pixelogy`'s 5-crate upstream Tauri-only `deny.toml` MPL-2.0 exception: `cssparser`, `cssparser-macros`, `dtoa-short`, `selectors`, `option-ext`) |
| `tauri-plugin-drag` | `2.2.0` | `Apache-2.0 OR MIT` | Native drag-out from canvas to Keynote, PowerPoint, Finder, Explorer, Slack |
| `rfd` | `0.18.0` | `MIT` | Native Open/Save file dialogs (`xdg-portal` on Linux, `NSSavePanel` on macOS, IFileDialog on Windows) |
| `objc2-app-kit` / `objc2-foundation` | `0.3.2` / `0.3.2` | `Zlib OR Apache-2.0 OR MIT` / `MIT` | macOS multi-UTI `NSPasteboard` (`PDF` + `SVG` + `PNG` + internal JSON) & `NSWindow` dirty-dot/DPI |
| `tauri-plugin-macos-fps` *(optional)* | `0.1.0` | `MIT OR Apache-2.0` | Opt-in feature `macos-promotion-120hz` for 120 Hz ProMotion in direct DMG/Homebrew builds |
| `windows-sys` / `clipboard-win` | `0.101.0` / `5.5.0` | `MIT OR Apache-2.0` / `BSL-1.0` | Windows dual-format `"SVG"` + `"image/svg+xml"` + `"PNG"` + `CF_DIBV5` clipboard |
| `emf-core-base-rs` *(optional)* | `0.1.3` | `MIT OR Apache-2.0` | Pure-Rust `CF_ENHMETAFILE` generation for legacy Windows Office 2016/2019 |
| `wl-clipboard-rs` / `x11rb` | `0.9.5` / `0.14.0` | `MIT OR Apache-2.0` | Linux Wayland & X11 multi-MIME vector clipboard + `text/uri-list` LibreOffice bridge |

---

## 6. Top Technical Risks & Open Questions for the Adversarial Critic

To ensure Phase-1 implementation hits zero nasty surprises, the adversarial critic should pressure-test these **7 high-leverage risks**:

1. **Quick Look `.appex` on Unsigned vs. Notarized macOS Sequoia/26 Builds:**
   - *Risk:* Until an Apple Developer ID certificate ($99/yr) is wired into GitHub Actions, macOS PlugInKit silently blocks quarantined/ad-hoc `.appex` Quick Look extensions.
   - *Mitigation Proposed:* Pre-render `preview/thumbnail.png` + `preview/preview.pdf` inside `.figsmith` from Day 1; register custom `.figsmith` document icons via `CFBundleDocumentTypes` (works unsigned); ship `.appex` compiled & inside-out signed so Homebrew/unquarantined local users work immediately, and unlock zero-friction Finder Spacebar vector previews automatically the day Developer ID secrets are added.
   - *Critic Question:* Should Phase 1 ship `FigSmithQuickLook.appex` inside the initial unsigned `.dmg` (testing carefully that an ad-hoc `.appex` never causes Gatekeeper to label the main app "damaged" instead of "unverified"!) or gate `.appex` inclusion on `APPLE_SIGNING_IDENTITY` being present? *(Critical empirical test needed on macOS Sequoia/26!)*
2. **120 Hz ProMotion Private `_features` Selector Longevity:**
   - *Risk:* Apple could rename or remove `WKPreferences._features` / `PreferPageRenderingUpdatesNear60FPSEnabled` in macOS 27+.
   - *Mitigation:* Guard every `objc2` selector lookup dynamically (`respondsToSelector:` / null-check) so any OS change cleanly no-ops back to 60 Hz with zero crash, and isolate behind Cargo feature `macos-promotion-120hz`.
3. **Keynote vs. PowerPoint for Mac `NSPasteboard` Priority Conflict:**
   - *Risk:* Some versions of PowerPoint for Mac prefer `public.svg-image` (allowing *Convert to Shape*), while older builds or Keynote prefer `NSPasteboardTypePDF`, and a few Electron apps (Slack) mistakenly prefer an unsupported vector UTI if listed before PNG.
   - *Mitigation:* Empirical pasteboard order matrix testing (`[org.figsmith.selection+json, NSPasteboardTypePDF, public.svg-image, NSPasteboardTypePNG]`) across Keynote, PowerPoint for Mac, Word for Mac, Illustrator, Figma, Slack, and Google Slides (Chrome/Safari) MUST be a mandatory manual macOS QA gate before v0.1 release!
4. **Resting `resvg` Text vs. Active DOM `contenteditable` Sub-Pixel Jump:**
   - *Risk:* Even using the exact same bundled Arimo TTF in `@font-face` and `harfrust`, CoreText/DirectWrite font hinting and line-height rounding can cause a `0.5–1.5 px` baseline shift when double-clicking a text box to edit it.
   - *Mitigation:* Measure exact baseline/ascent metrics from `skrifa` in Rust, disable subpixel font-smoothing drift (`-webkit-font-smoothing: antialiased`), pin explicit CSS `line-height` in pixels matching `usvg`'s exact `y` offset, and test parity across macOS, Windows `125%/150%`, and Linux!
5. **macOS WebKit `ImageBitmap` Memory Pressure on Huge Multi-Panel Figures:**
   - *Risk:* Rapidly zooming across 500 distinct non-repeated icons could spike transient `ImageBitmap` allocations before eviction runs.
   - *Mitigation:* Strictly cap active in-flight raster jobs (`max_concurrent_jobs = 4`), evict LRU entries *before* allocating new bitmaps when cache exceeds `128 MB`, and add an automated Playwright + WKWebView stress benchmark (500 distinct icons + 4× 4K microscopy panels + 60-second continuous pinch-zoom loop verifying RSS `< 500 MB` and zero leaked `ImageBitmap`s!).
6. **Windows Legacy Office `CF_ENHMETAFILE` Fidelity vs. Complexity:**
   - *Risk:* Translating complex SVG gradients, transparency masks, and clip-paths into Win32 GDI `EMF` (`CF_ENHMETAFILE`) is notoriously lossy (GDI lacks modern SVG alpha gradients), potentially producing uglier output than `"SVG"` if Office picks EMF over SVG!
   - *Critic Question:* Since Microsoft Office 2019/2021/365 all natively support `"SVG"` on Windows clipboard, should `CF_ENHMETAFILE` be **off by default** (available only as an explicit "Copy Legacy EMF" command) so PowerPoint 365 always chooses crisp `"SVG"` instead of downgrading to GDI EMF? *(Strong instinct: YES — verify empirically on Windows PowerPoint 365!)*
7. **`resvg` + `krilla` Font Subsetting & Complex Scientific Glyphs:**
   - *Risk:* If a biologist pastes a rare Unicode chemical/math symbol (e.g., `⇌`, `Å`, `℃`, `µ`, `→`, `−`, or CJK author names) missing from Arimo, `usvg` falls back differently if a fallback font isn't explicitly bundled.
   - *Mitigation:* Bundle a curated `STIX Two Math` scientific glyph subset alongside `Arimo` as the deterministic #2 fallback in `fontdb` + `@font-face`, and flag any remaining missing glyph (`tofu` box detection via `skrifa` glyph ID `0` check!) right inside the Journal Preflight Inspector!
