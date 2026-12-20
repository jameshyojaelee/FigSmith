# FigSmith Studio · Design system and UX

**V1 design specification | Desktop and Web Studio**

A scientist should be able to place a plot at its final printed width, check a label at that width and export the same composition. Keep the artboard visible throughout. The first useful action is local and requires no account.

[Masterplan](ARCHITECTURE_AND_RESEARCH_MASTERPLAN.md) and [R-01 through R-18](research/06-adversarial-critique.md#section-6-binding-resolution-ledger-r-01-through-r-18) govern scope. [Scene v1](SCENE_SCHEMA_V1.md) owns persisted values, presets, privacy and diagnostics. [SVG contract](SVG_STYLE_CONTRACT.md) owns icon eligibility. This document resolves interaction choices from [04](research/04-mac-first-cross-platform-rendering-ux.md) and [05](research/05-export-auditor-mcp-and-biosuite.md). Timings and screenshots below are acceptance criteria.

## 1. Four independent choices

| Control | Initial value | What changes | Lifetime |
|---|---|---|---|
| Chrome, sun/moon in toolbar | Dark Studio | Tools, docks, stage, rulers and dialogs | App preference, one click, never dirties the file |
| Artboard, Inspector → Journal Specs | Journal Print White `#FFFFFF` | Actual paper fill, including in output. Dark Slide is `#0F172A` | Document edit, undoable. No automatic text inversion. PLOS requires white |
| Theme Recolor | FigSmith Editorial | Selected eligible semantic slots, or whole artwork with explicit scope | Preview before commit. One undo. No change to paper or source pixels |
| View → Proof | Off | Local composite inside paper bounds only | Per window. Exclude from file, undo history, thumbnail, clipboard, preview RPC and export |

Journal Print White means opaque byte RGB (255,255,255) before display color management. No texture, glow, CSS filter or transition on the figure. Shadow outside paper only, `0 12px 40px rgb(0 0 0 / 35%)`. Separate hairline and handle layers stay legible over either paper color.

Proof is a single-choice menu with Off, Protanopia, Deuteranopia, Tritanopia, Grayscale and **CMYK Soft-Proof · estimate**. Label the active view above the page, with **Show original** on press and **Exit proof**. CVD and gray use the FIG-004 transform. V1 CMYK is a high-chroma risk overlay only. For each composited sRGB pixel in [0,1], hatch where max(R,G,B) minus min(R,G,B) ≥ 0.80. Draw 1 CSS px alternating black/white diagonal guides every 6 px, 50% opacity. Legend reads “High RGB chroma. No printer profile applied.” This heuristic cannot establish gamut coverage. ICC proof and CMYK export are deferred by R-14. Proof changes never clear an audit finding.

### Tokens

Use the following CSS values without deriving artwork colors from UI variables. The suite mark appears once. Suite badge swatches in FigSmith are pStash violet `#A78BFA`, FlowCyto cyan `#38BDF8`, SigCurve cobalt `#60A5FA`, Pixelogy amber `#F59E0B` and FigSmith Emerald/Mint `#34D399`. Pair each dot with a name. Keep connection state separate.

| Token | Dark Studio | Light Chrome | Assignment |
|---|---|---|---|
| `--well` | `#09090B` | `#ECEEF2` | Stage |
| `--panel` | `#111214` | `#FFFFFF` | Opaque toolbar, docks and footer |
| `--lift` | `#18191C` | `#F1F5F9` | Hover, inputs, floating palette |
| `--line` | `#292A2D` | `#D9E1EC` | Decorative separators only |
| `--boundary` | `#748094` | `#64748B` | Interactive field edges and unchecked states |
| `--ink` | `#F1F5F9` | `#0F172A` | Readings and labels |
| `--muted` | `#A3B1C7` | `#475569` | Units, hints, secondary names |
| `--accent` | `#34D399` | `#34D399` | Mark, primary fill with `#052E26` text and action-ink border |
| `--action-ink` | `#6EE7B7` | `#065F46` | Focus, selected item rail and text action |
| `--live-ink` | `#67E8F9` | `#155E75` | Live link and snap readout |
| `--review-ink` | `#FCD34D` | `#92400E` | Warning, attribution and stale state |
| `--error-ink` | `#FDA4AF` | `#9F1239` | Blocking issue or failed transfer |

- Match Pixelogy's controls. Local `-apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, sans-serif`. Controls 13/18 px, labels 12/16, section headings 15/20 at 600. Sentence case. Right-align tabular lining numbers, reserve unit width, reveal exact values on focus and copy. Art uses only bundled unmodified Arimo (regular, bold, italic, bold italic) and STIX Two Math Regular.
- Use a 4 px grid, 8 px gaps, 12 px section padding and 16 px section spacing. Fields radius 6 px, sheets 10 px, palette 14 px. Icons 16 px, desktop targets ≥28×28 px, coarse input ≥44×44 px. Use solid opaque surfaces in forced colors and reduced transparency. Text ≥4.5∶1, boundaries ≥3∶1, focus ring 2 px with 2 px offset. Selected controls have an inset bar and pressed state. Warnings have a triangle, text and count.
- Mode actions fade out over 70 ms and enter from 6 px using a unit-mass spring (380 stiffness, 32 damping). Chrome crossfades over 180 ms. Direct manipulation follows input. Reduced motion cancels all travel, springs, pulses and crossfades immediately. Never animate data, geometry corrections or audit counts.

## 2. Window and density

One document per native window. Focus an existing canonical path on reopen. Show the dirty dot and prompt Save / Discard / Cancel on close. On macOS set Tauri Overlay, hidden title, resizable, DOM drop handling. In a **44 px** unified compact toolbar reserve `--titlebar-inset: 78px` exclusively for native traffic lights at the left, centerline y = 22 px. No custom lights, hidden buttons or drag hitboxes in that inset. Every other shell, including Safari, sets `--titlebar-inset: 0px`. Windows and Linux retain system decorations outside the client rectangle.

Place mark and elidable document title, Plate / Pathway / Workflow selector, Commands, Chrome, Privacy Shield, More and Export in one row. Controls are 28 px tall centered at y = 22. Keep 8 px edge padding after inset, 8 px gaps and at least 32 px empty drag space on Mac. Only empty header regions carry `data-tauri-drag-region`. Double-click delegates to the system preference. Export and the privacy indicator stay reachable. Collapse title, then move text labels into tooltips, then use one mode menu. Restore full filename on focus. No secondary persistent ribbon.

| CSS client size | Left dock | Canvas viewport | Inspector | Vertical rows |
|---|---:|---:|---:|---|
| 1280 × 720 | 48 px rail | 932 × 648 px | 300 px | 44 + 648 + 28 |
| 1440 × 900 | 248 px browser | 852 × 828 px | 340 px | 44 + 828 + 28 |

Borders included. Use `minmax(0,1fr)`, `min-width:0`, `min-height:0` and a single shared border. Center is a clipped camera with pan, never a scrollable page. At ≥1400 px use full docks. At 1080–1399 use the rail with a 248 px floating browser. Below 1080 the inspector becomes a sheet. Below 760 move rail actions to More, retain a browser trigger and show a single sheet capped at viewport width. Below 480 use one menu for all except Export, Privacy and the current mode. Recompute from available width at text zoom, falling back one step whenever contents no longer fit. Allow vertical growth for wrapped notices, coarse targets and large text. Vertical scrolling belongs to dock bodies and sheets. Do not hide overflow to pass layout checks.

The 28 px status strip reads X/Y mm, selection W×H mm, zoom, effective DPI, link state and preflight count. Collapse in that order into Details except zoom and preflight. Insert each active notice in a separate minimum 32 px row below the toolbar, subtract its measured height from the center row. Keep both attribution and draft status reachable at every width. Fit recomputes only if Fit mode is active.

### Native commands

One registry drives native menus, web menus, tooltips, context actions, Cmd+/ and Cmd+K. Mod means Cmd on macOS and Ctrl elsewhere. Use Alt for Option. Keep focusable commands for browser-reserved chords.

| Menu | Commands, in order |
|---|---|
| FigSmith | About, Check for Updates (policy gated), Settings Cmd+comma, Services, Hide Cmd+H, Hide Others Cmd+Opt+H, Show All, Quit Cmd+Q |
| File | New Mod+N, New from Template Mod+Shift+N, Open Mod+O, Open Recent, Save Mod+S, Save As Mod+Shift+S, Import Mod+Shift+I, Export Portable Bundle, Close Mod+W |
| Edit | Undo Mod+Z, Redo Mod+Shift+Z, Cut/Copy/Paste Mod+X/C/V, Copy as Editable SVG Mod+Shift+C, Copy as 300-DPI PNG, Duplicate Mod+D, Select All Mod+A |
| View | Zoom ±, Fit Mod+0, 100% Mod+1, Rulers Mod+R, Guides Mod+semicolon, Chrome, Artboard, Proof, Sidebar Mod+backslash, Full Screen Ctrl+Cmd+F |
| Insert | Find Icon Mod+I, Bio-Brushes, Panel Frame F, Connector L, Text T, Shape, Linked Panel, Scale Bar |
| Arrange | Group Mod+G, Ungroup Mod+Shift+G, Forward/Backward Mod+]/[, Align, Distribute, Lock Mod+L |
| Export | Quick PDF Mod+E, Publication Export Mod+Shift+E, Run Preflight Mod+Shift+R, Copy Credits |
| Window | Minimize Cmd+M, Zoom, Tile, Bring All to Front, open windows |
| Help | Command Palette Mod+K, Shortcuts Mod+/, Journal Specs, Local Help, Reveal Audit Log |

Preserve AppKit predefined text editing selectors. Priority is composition → modal → focused editor → canvas. In text, Mod+I toggles italic, Mod+B bold, Mod+period superscript, Mod+comma subscript. Bare keys never interrupt typing. Outside text V selects, A edits points, L connects, M draws a membrane. Tab traverses toolbar, browser, canvas, inspector and status. Arrow keys roam lists and ports. Enter activates. Escape cancels the innermost preview and restores focus. Provide a keyboard-selectable layer tree and numeric positioning for every draggable object.

## 3. Start with one task

On first launch show three mode choices with New, Open and Try example. Use Plate as default. A labeled synthetic example opens a separate unsaved document. Choosing a mode in an existing window changes browser tab and suggested commands only. Preserve selection, camera, source links, journal, undo stack, proof and scene bytes. Never silently reflow a finished figure.

| Mode | Starting surface | First completed action | Precision controls |
|---|---|---|---|
| **Manuscript Multi-Panel Plate** | Panels, Journal Specs, Nature two-column 183 mm | Choose rows and columns, drop a plot into a lettered cell | Width, gutters, panel order, effective pt/DPI, Refresh All |
| **Pathway & Mechanism** | Icons, then Brushes | Place a membrane, dock a receptor by its port, connect a target | Arc position, gap, activation or inhibition tip, routing, palette |
| **Workflow & Graphical Abstract** | Templates, then Brushes | Place a plate or tube and connect two steps | Equal spacing, step labels, Cell 1200×1200 or Elsevier 1328×531 output |

Show one contextual hint until its event occurs. Skip and replay are local. Invalid drops leave the figure intact and explain the failing check beside the drop target.

### Left browser

- **Icons** opens with Mod+I. Local fuzzy search over names, hidden aliases and GO, Cell Ontology and MeSH identifiers uses the same ranking as `search_icons`. Target warm query p95 <5 ms excluding paint. Suppress stale responses. Sort ties by ID. Show title, source, license and available ports on focus. Enter places at camera center or in the selected frame. Drag previews silhouette and final mm size. No results offers clear filters. Separate unavailable packs from installed results. Fetch only on explicit request under policy, verify hash and signature before indexing.
- **Zero-Attribution · CC0/PD only** constrains search, recent items, templates, paste and new icon insertion, including agent insertions in the same session. Admit only CC0-1.0, PDM-1.0 and verified US-Gov-PD. NIH HRA, MIT and BSD remain excluded. Retain existing artwork and show the existing noneligible count with Review. Never certify a whole figure from a search filter.
- **Bio-Brushes** provides bilayer, B-DNA, plate, generic labware and connector previews. Preview without committing on hover. Click to place or drag a spine. Invalid geometry shows the last valid result and the constraint.
- **BioSuite Panels** groups pStash maps, FlowCyto gates, SigCurve plots or well values and Pixelogy images. Show Live, CLI, Cached, Stale, Missing or Blocked plus source hash details. Drop links into the frame without stretching. Review changed hashes before refresh. Preserve frame, annotations and labels. Offline use keeps a verified cached rendition. Never substitute example data.
- **Layers and Templates** share the browser through More on the rail. Reorder with drag or keyboard. Lock and hide independently. Templates display inherited credits before insertion.

**Command Palette** opens centered, width `min(560px, calc(100% - 32px))`, height at most 70vh. Focus search immediately. Enter from 8 px above rest. Rank available commands, verified icons, journal presets, panels and finding jumps. Show disabled reasons, shortcut and scope. Up/Down selects, Enter executes, Escape restores prior focus. Changes that alter multiple objects preview the affected count before commit.

### Right Inspector

Keep Transform at the top when selected and Reviewer #2 accessible at the bottom. Only the middle changes. Numeric fields accept typed mm, pt or degrees, with unit shown at all times. Enter commits, Escape restores. Arrow nudge 0.1 mm, Shift 1 mm, Option 0.01 mm. Respect locks. Mixed fields display “Mixed” until edited. One drag or multi-selection edit is one undo.

| Context | Primary fields and behavior |
|---|---|
| None | Journal Specs, paper, physical size, safe area, theme and output. Preview old/new bounds, letter case and effective type before applying preset. Science single is 57 mm, Compact 55 mm |
| Frame or several items | Origin and dimensions, alignment, equal gaps, lock, panel order and badge. Moving across cells previews row-major resequencing. Keep label type at print size |
| Icon | Aspect lock, angle, opacity, ports, Studio Harmonized / Original Artist Style, source and credit. Theme Recolor shows editable slots, preserves gradients, skips protected colors and lists skipped count |
| Membrane and docking | Thickness 0.5–12 mm, radius 0.1–2 mm, spacing 0.2–6 mm in 0.1 mm steps. Dock position 0–1 in 0.001 steps, gap 0.1–20 mm. Reject colliding slots. Reseat attached ports on curve edits |
| B-DNA | Pitch 1–40 mm and amplitude 0.1–10 mm in 0.1 mm steps. Show fixed 130° phase and 10.5 bp/turn. Toggle rungs |
| Plate and labware | 6/12/24/48/96/384 wells, selected coordinate, fill and SigCurve binding. Explicit missing well marker. Labware silhouette and fill 0–100% in 1% steps |
| Connector | Source/target ports, route, tip, width in pt. Changing inhibition to activation requires a deliberate tip choice |
| Text | Arimo, style, baseline, effective pt, Greek and math strip. Double-click opens one IME-aware editor. Commit on blur after composition ends. Keep baselines within 0.5 CSS px of Rust layout |
| Linked panel or bar | Source, hashes, upstream flags, native pixels, effective DPI, µm/px and bar length. Missing calibration disables bar creation. Recompute on resize. Show Open Source only if supported |

**CC-BY-3.0 credit required · Review and copy credits** is a non-dismissible banner whenever any placed asset requires it, including hidden layers and nested groups. Count distinct assets. No close, timeout, preference or filter can hide it. Mirror in export and full-screen sheets. Clear only when the last such placement leaves the document. Undo restores it. All applicable licenses appear in Credits, including CC-BY-4.0. Copy author, title, source, license and retained changes. Embed metadata and include the credit text with output. Copying never marks publication compliance.

**Reviewer #2 · Live Preflight** invalidates the old result on any relevant edit. Run cheap checks on commit. Show Checking or Incomplete while encoding and local integrity checks are pending. List errors, warnings and incomplete checks before information. Rows show rule, object, observed value, threshold and units. Jump focuses the affected node and outlines the region without moving artwork. Preview a safe fix, apply once, re-audit. Never repair scientific pixels or resolve an upstream warning by hiding it. Publication export requires the matching final report. Offer draft save on failure.

**Privacy Shield** stays separate from preflight. Name the effective policy, recipient and payload before enabling a host. No probes on launch. An agent proposal has dashed bounds and a change list. Accept commits one transaction if revision still matches, Reject drops it. A blocked preview displays `PRIVACY_PIXEL_REDACTED` and offers numeric diagnostics. Never retry with weaker settings.

## 4. Direct manipulation and platform handoff

- At nominal 100% use 96 CSS px/in. Label physical calibration separately if available. Fit leaves 24 px padding. Clamp zoom to 1–6400%. Anchor zoom at pointer, keep pan deltas fractional, use native momentum once. Space-drag pans. Magnetic edges, centers, ports and equal gaps engage within 4 CSS px and release beyond 6 px. Mod bypasses. Show gaps in mm. Draw cyan guides with a contrasting keyline outside export.
- Canvas alone owns non-passive wheel and WebKit gesture listeners, touch-action and overscroll suppression. Disable native magnification and history swipe in the desktop surface. During a WebKit gesture use start zoom × event scale, suppress concurrent Ctrl-wheel and clear state on end, cancel or blur. Else Ctrl-wheel multiplies zoom by exp(−0.01 × normalized vertical CSS delta). Ordinary wheel pans. No automatic rotation. Deduplicate identical Sidecar pen samples and suppress palm touch for 500 ms after pen input.
- Coalesce on demand via rAF. Target 8.33 ms at 120 Hz on capable hardware, fall back to panel cadence, idle at 0 Hz. Private ProMotion feature only on opted-in direct DMG below macOS 26 with selector checks. Keep off for App Store and macOS 26+. Follow the worker cache and teardown rules in Scene v1.
- macOS Cmd+C lazily promises internal selection, PDF and PNG via NSPasteboardItemDataProvider. Materialize before exit. Editable SVG places public.svg-image first. PNG-only uses 300 DPI. Never offer SVG as plain text. No unsigned V1 Quick Look extension.
- Windows uses native snapping, backing-pixel aligned controls and internal selection, SVG, image/svg+xml, PNG and CF_DIBV5 in order. No EMF. Linux uses portal dialogs, Wayland/X11 SVG, PDF and PNG. URI clipboard files go only under owner-only `0700 $XDG_RUNTIME_DIR/figsmith-clip/`, cleared on next copy and exit. Omit URI if unavailable. Honor R-13 pre-GTK rendering guard.
- Web Studio keeps files local. Feature-detect picker and clipboard flavors. Without in-place save show **Browser Draft — Download `.figsmith`** and offer portable download when assets are external. Worker OPFS → IndexedDB → volatile memory with explicit loss warning. Do not mark a download as a confirmed disk save. Offer PNG and vector download if SVG clipboard fails.

## 5. Visual parity release checklist

Playwright exercises the shared UI with deterministic platform adapters. Native window screenshots and input tests are separate gates. A WebKit browser snapshot alone cannot verify AppKit behavior.

- [ ] Matrix each of macOS (WebKit, DPR 2), Windows (Chromium, 1/1.25/1.5/2), Linux (WebKit and Chromium, 1/2) and Web (Chromium, Firefox, WebKit, 1/2) at **both** client sizes, both chrome themes and all three modes. Also run 200% text scale, reduced motion, long filename, keyboard only and high contrast.
- [ ] Pin OS image, browser build, fonts, local fixture hashes, language and DPR. Disable network and animations, freeze time, hide caret, await fonts, matching scene revision, settled tiles and two frames. Save full UI and paper crops per platform/engine/DPR/size/theme/mode/state. Never share OS font goldens. Compare via `toHaveScreenshot` with `threshold: 0.1` and `maxDiffPixelRatio: 0.001`. No masks over controls, credits or art. Require review of every changed baseline.
- [ ] Assert exact dock rectangles above at normal scale, zero root horizontal overflow (`scrollWidth <= innerWidth`), no clipped controls, accessible collapsed controls, no overlap with the Mac 78 px inset. Check narrow fallback with both notices. Measure focus and contrast separately.
- [ ] Capture new plate, active ontology search, empty results, CC0/PD filter excluding HRA, nested CC-BY-3.0 banner, undo, palette, mixed selection, snapped gaps, editing Greek/subscripts, docked receptor, DNA, plate with missing value, stale link, uncalibrated image and final preflight error jump.
- [ ] Toggle chrome and each mode. Require identical canonical scene bytes and identical settled paper pixels at a fixed camera. Check white and dark backgrounds by sampling empty centers. Capture each proof, restore original, compare exported bytes before/after. Compare cross-OS Rust layout coordinates exactly and editor baseline drift <0.5 CSS px.
- [ ] Capture blocked AI preview, offline cached link, missing pack, browser draft fallback, rejected proposal, accepted change and undo. Exercise private browsing on real Safari. Verify zero disallowed requests.
- [ ] On native Mac check drag, traffic lights, menu editing, one pinch stream and paste into Keynote, PowerPoint, Word, Illustrator, Figma, Slack and Google Slides. Verify Windows Convert to Shape and Linux clipboard cleanup. Run a 60 s zoom soak with 500 distinct icons and four 4K panels. Record frame distribution, <450 MB RSS, zero leaked bitmaps and idle frame count zero.
