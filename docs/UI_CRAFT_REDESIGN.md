# FigSmith | Flagship UI craft redesign

**Design decision** · Keep the document and its modes in the titlebar, drawing tools below the paper, and object actions next to the selection. Make the library browsable before the user knows a search term. The white sheet remains the brightest continuous surface in Dark Studio.

**Verified baseline** · In the supplied 1440×900 dark and light captures, the title truncates, license strips cover the artwork and the mode hint occupies the canvas. In Personal AI, the 372 px sheet overlaps the 340 px inspector and cuts off zoom controls. The screenshot's “120 of 919” and “900 loaded” have different denominators. At inspection, [base catalog](../apps/web/src/catalog/catalog.json) ∪ [pack index](../apps/web/public/packs/core-web-catalog.json) contained 919 distinct IDs. 280 local files + 153 inline SVGs − 74 shared IDs = **359 with direct artwork**. The **2,500+ distinct renderable SVGs** below are a release target.

## 1. Surface and type tokens

Proposed changes to [styles.css](../apps/web/src/styles.css). Keep existing semantic severity colors, art fonts and document palettes. All dimensions below are CSS px, border-box.

```css
:root {
  --bar-h: 46px; --status-h: 28px; --accent: #34D399; --accent-ink: #052E26;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  --ui: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", system-ui, sans-serif;
}
[data-chrome="dark"] {
  --well: #0C0E12; --panel: #111419; --lift: #181C24; --line: #292F39;
  --ink: #F1F5F9; --muted: #A3B1C7; --action-ink: #6EE7B7; --boundary: #748094;
  --dot: rgb(175 193 221 / 14%); --glass: rgb(24 28 36 / 94%);
  --float: 0 2px 5px #0004, 0 12px 30px #0005;
  --paper-shadow: 0 2px 4px #0006, 0 14px 36px #0005, 0 32px 72px #0003;
}
[data-chrome="light"] {
  --well: #E8ECF2; --panel: #FFFFFF; --lift: #F1F5F9; --line: #D9E1EC;
  --ink: #0F172A; --muted: #475569; --action-ink: #065F46; --boundary: #64748B;
  --dot: rgb(53 72 99 / 15%); --glass: rgb(255 255 255 / 94%);
  --float: 0 2px 5px #0F172A12, 0 12px 30px #0F172A1F;
  --paper-shadow: 0 1px 3px #0F172A24, 0 10px 28px #0F172A1A, 0 28px 64px #0F172A0F;
}
.studio { font: 13px/18px var(--ui); font-variant-numeric: tabular-nums lining-nums; }
.workbench { background: radial-gradient(circle, var(--dot) .75px, transparent 1px) 0 0/20px 20px var(--well); }
.glass {
  background: var(--glass); box-shadow: inset 0 0 0 1px var(--line), var(--float);
  -webkit-backdrop-filter: blur(20px) saturate(125%); backdrop-filter: blur(20px) saturate(125%);
}
```

- **Contrast checked** · On dark/light lift respectively, primary text 15.58/16.30∶1, muted 7.86/6.92∶1, action 11.20/7.01∶1. Use dark ink on emerald (7.66∶1). White on emerald is 1.92∶1. Reserve hairlines for grouping. Essential boundaries use `--boundary` (4.27/4.34∶1). Require ≥4.5∶1 for text on composited surfaces and ≥3∶1 for control edges. Use a 2 px action focus ring with 2 px opaque panel gap.
- **Rhythm** · 4 px base, 8 gaps, 12 panel padding, 16 between groups. Section heading 14/20 weight 600, labels 12/16 weight 500, captions 11/16. Lucide 16 px, 1.75 stroke. Targets ≥28 square, ≥44 coarse. Fields 32 high, radius 8. Popovers radius 12, padding 6, shadow `--float`.
- **Feedback** · Hover 120 ms, press 80 ms to scale .97, enter 160 ms from opacity 0 and y +4, exit 100 ms. Use `--ease` on color, opacity and transform only. No camera easing. Reduced motion disables transitions and lifts. Reduced transparency, forced colors or missing blur use opaque panels, visible system outlines and no blur.

## 2. Window and titlebar

- [ ] **App + layout** · Replace the 44 px constant, inline grid row, toolbar and sheet offsets together. Use [layout.ts](../apps/web/src/ui/layout.ts) to feed CSS variables in [App.tsx](../apps/web/src/ui/App.tsx). Rows are `46px auto minmax(0,1fr) 28px`. Deduct actual wrapped notice heights from stage height. This updates the [prior sizing contract](DESIGN_SYSTEM_AND_UX.md#2-window-and-density) and [layout tests](../apps/web/src/__tests__/layout.test.ts).

| Client | Left | Stage before notices | Right |
|---|---:|---:|---:|
| 1280×720 | 48 rail | 932×646 | 300 |
| 1440×900 | 248 browser | 852×826 | 340 |

- [ ] **[Chrome.tsx](../apps/web/src/ui/Chrome.tsx)** · Full-width grid `minmax(0,1fr) 228px minmax(0,1fr)`, centerline y=23. Put Mac Tauri's **78 px** inset inside the left track only, zero elsewhere. After 8 px clearance, show 18 px mark, editable title (13/18 medium, 220 max, ellipsis, scroll within field on focus), 20 high status pill. Dirty takes precedence. Otherwise map new/opened/disk/downloaded to New/Open/Saved/Downloaded. Keep draft and CC-BY notices in their own rows.
- [ ] **Center and right** · Plate | Pathway | Workflow in a 228×32 capsule, 2 inset, 28 high selected surface with action underline. Route both compact and full modes through the same mode/tab change. Right-align Undo, Redo, ⌘K, Personal AI sparkles, Theme, Proof, Privacy shield with 6 px dot, More, Export. Seven 28 square icons + 44 command + 84 emerald Export + eight 4 gaps + 12 right inset = 368 px. At 1280 each side has 526 px. Keep the remaining 158 px of the right track draggable. Expose tier text on hover/focus and in the accessible name. Keep every menu and command.
- [ ] **Native hit testing** · Leave the traffic-light rectangle untouched. Mark every empty track, gap and padded region outside it with `data-tauri-drag-region` on the actual hit element. Let decorative spans pass through. Exclude inputs, buttons, popovers and their descendants. Use one native drag path, preserve system double-click behavior. Verify `core:window:allow-start-dragging` in [desktop capabilities](../apps/desktop/src-tauri/capabilities/default.json) for main and doc windows in a packaged build.
- [ ] **[Personal AI](../apps/web/src/ui/PersonalAiDrawer.tsx)** · Swap into the right track, retain inspector scroll/selection on return. 44 high heading with connection state and Close, then Provider, Privacy Shield, prompt, action and collapsed setup. Wrap tier labels, retain Copy Brief fallback. Escape restores trigger focus. Below 1080 use a single sheet inside the center row.
- [ ] **Compression** · Give all flexible children `min-width:0; min-height:0`. At text zoom or narrower widths collapse title, move Undo/Redo to More, then use a mode menu. Keep Export and Privacy visible. Move secondary status fields into Details before clipping zoom or preflight. Preserve existing rail/sheet breakpoints and shortcuts. No page-level overflow masking.

## 3. Workbench and floating tools

- [ ] **[Stage.tsx](../apps/web/src/ui/Stage.tsx)** · Layer workbench dots → empty, pointer-transparent shadow rectangle → paint → proof → guides and handles → interactive HUD. Project the paper rectangle including bleed with `toScreen` and apply `--paper-shadow` there. Remove the old single shadow pass in [CanvasRenderer](../apps/web/src/render/CanvasRenderer.ts), retain the opaque fill. No filter on paint. Journal Print White stays **#FFFFFF** across chrome changes. Preserve explicit Dark Slide. Keep all chrome outside scene, undo, clipboard and export.
- [ ] **Scale** · On top and left outside paper, draw 1 px ticks of length 3/5/8 for 1/5/10 mm, anchored to document zero. Hide minor intervals below 6 px spacing. Keep the optional in-paper Grid separate. Move all three mode hints to Help and mode tooltips. Remove the canvas card and Skip.
- [ ] **CanvasToolDock** · Absolute bottom 16, centered on the visible stage with translateX(−50%). Glass capsule radius 24, 6 padding, 4 gaps, 36 square tools with 18 glyphs. Order Select V, Hand H, Text T, Connector L/C, Membrane M, B-DNA D, Shapes ▾. Shapes lists Rectangle R, Ellipse O, Line ⇧L and Frame F. Preserve immediate insert versus persistent draw semantics from [commands.ts](../apps/web/src/ui/commands.ts). Active tool gets a solid emerald capsule, dark glyph and pressed state. Show name and live shortcut after 350 ms or immediately on focus.
- [ ] **Zoom** · After a 1×20 divider, use 32 square minus, plus, Fit and Grid buttons with a 60 wide live percentage between minus and plus. Clicking the percentage invokes 100% print size. Total width **501** (252 + 1 + 188 + 48 gaps + 12 padding). Below 525 available, fold zoom controls into the percentage menu, then tools into More. Keep Space-pan, pinch and pointer zoom.
- [ ] **Fit and collisions** · At rail size, reserve 264 left when the floating library opens (8 + 248 + 8). Center dock in the unobscured region, 668 wide at 1280 with library open. Reserve 80 bottom for dock and clearance. Fit paper with 24 padding inside the remainder. In [viewport.fit](../apps/web/src/state/viewport.ts), after computing scale `k` in px/mm, shift camera center by `(fullCenter - usableCenter) / k` per axis. Refit only in Fit mode. Keep toasts above the dock. Mount controls outside stage gesture listeners so clicks, wheel and drags never start canvas edits.
- [ ] **SelectionBar** · Glass, 40 high, 4 padding, radius 14, 32 targets. Project the union of selected world bounds and include handles (rotate extends 30 above). Center 10 above, flip below if blocked, clamp 12 from usable edges. Avoid proof label, dock and open panels. If neither side fits, put actions in an inspector row. Hide during gestures, text editing or offscreen selection. Use z-index 6 for dock, 7 for selection and 8 for tooltips, below text editing. Animate first entry only.
- [ ] **Actions** · Duplicate, Group/Ungroup, Bring to Front, Send to Back, Studio/Original, Align ▾, Delete. Reuse command guards and undo. Require same-parent siblings for grouping and ordering, exclude panel frames from Ungroup. Six align actions for 2+, distribute for 3+. Show style only for icons, reflect Mixed, skip locked and protected verbatim artwork in the shared action. Keep single-step layer movement in commands. Announce disabled reasons.

## 4. Icon discovery

- [ ] **[LeftDock.tsx](../apps/web/src/ui/LeftDock.tsx)** · Keep all five tabs. On the 48 rail give Icons a visible caption and add a direct Expand button. In Icons pin a 32 high search field (`⌘I`), a full-width 30 high **Expand Full Icon Library** action with expand glyph, one scrollable chip row, then the CC0/PD switch and filtered count. Keep the number needing credit and Review link when applicable.
- [ ] **Categories** · 28 high, radius 14, 8 horizontal inset, 6 gap, tiny real specimen glyph and label. Use a local horizontal scroller with visible next chevron, arrow navigation and scroll-to-focus. **Featured · All · Cells & Immune · Receptors · DNA & RNA · Organelles · Microbes · Animals & Organs · Labware · Molecules · Clinical**. Open Featured with curated examples and a visible All count. Typing from Featured searches All. Preserve explicitly chosen biology filters. Map normalized category and public tags to multiple facets. Keep unmapped entries in All.
- [ ] **AssetTile** · Three equal columns `repeat(3,minmax(0,1fr))`, 10 outside, 8 gaps. A 68 high radius-10 well, 6 inset, 4 gap and a single 16 high ellipsized caption give a 96 row pitch including gutter. Replace the white tile with `--lift`. For black or low-contrast line art use a soft #DCE4EE paper well, selected by asset metadata. Keep original colors and aspect ratio, center with `object-fit:contain`. On hover/focus lift 2 px, add 1 px action inset and 3 px emerald halo at 14%. Replace the license strip with a 6 px corner dot on hover/focus. Include full title and license in the button name.
- [ ] **AssetPreview** · Replace sticky footer with a 264 wide, radius-14 card, 12 padding, 180 high illustration, full title, author/source, SPDX license, public tags, tier and ports. Open 250 ms after hover or immediately on keyboard focus. Portal beside the tile within the active overlay, flip and clamp 12 from edges. Allow pointer travel onto the card, dismiss on Escape, scroll or drag. Never expose hidden search aliases as tags.
- [ ] **LibraryDialog** · Share query, category, license and focused ID across both views. Modal `width:min(1120px,100vw - 64px)`, `height:min(780px,100dvh - 64px)`, radius 20. Header 64 with search, count, license picker and Close. Sidebar 192 with category counts. Results padding 20, gap 12, six equal columns at both sizes, 116 high wells, 148 row pitch. Reduce columns at larger text sizes. Focus search, trap Tab, make background inert, suspend canvas hotkeys. Escape restores opener and scroll anchor.
- [ ] **Place once** · Native button activation handles click, Enter and Space. Remove the duplicate tile Enter handler. Search Enter chooses the first current result. Recheck eligibility, call `A.placeIcon` once into the selected panel or camera center. Close gallery only on successful insert, focus canvas, keep sidebar drag MIME `application/x-figsmith-icon`. Retain global Zero-Attribution across surfaces. Clearing a query must never relax it.

### Data and rendering contract

1. **Search all IDs first.** Remove both 120 limits in IconBrowser. Use full installed count for local and WASM ranking, page if the engine caps results. Merge local-only and pack hits by stable ID, prefer pack rank, break ties by ID. Apply category and license before counting. Display the length of this exact result list. Discard stale responses by query, filters and catalog revision. Preserve ontology and alias search. Keep decode completion out of ranking.
2. **Virtualize rows only.** Use fixed pitches above, three overscan rows each side, spacer height `ceil(count / columns) × pitch`. Pin focused row. Arrow keys move by item/row, Home/End reach first/last. Scroll before focusing recycled nodes. Recalculate pitch on font scaling. No viewport-sized cap on searchable IDs.
3. **Resolve real vectors.** Use verified inline/local art first, then request visible IDs in batches of 24 via a [bridge](../apps/web/src/bridge/engine.ts) binding to [get_icon_svgs_json](../crates/figsmith-wasm/src/lib.rs). Deduplicate in flight, cache by pack hash and ID, retain placed art independently of thumbnail eviction. Bypass the initials fallback in [iconUrl](../apps/web/src/catalog/catalog.ts). Render decoded art only. While waiting show one list-level loading status. Exclude failures from placeable results and show an unavailable count with Retry. No substitute art, invented attribution or network fallback. Test the same IDs in preview, placement and editable export.

## 5. Inspector and visual plate builder

- [ ] **[Inspector.tsx](../apps/web/src/ui/Inspector.tsx)** · Hairline-separated sections, no nested cards. No selection shows Journal, paper, Theme Recolor, output and Build Plate. Selection retains Transform, contextual controls, mixed values, units and nudges. Keep Reviewer #2 and Credits available in both states.
- [ ] **Picker** · Replace visible native selects across inspector, brushes, generator and AI with a shared labeled 32 high button, chevron and anchored listbox. At least as wide as its trigger, viewport clamp 12, max height 320, 36 high rows, selected check. Support typeahead, arrows, Home/End, Enter, Escape, outside click and focus return. Stop global canvas shortcuts while open.
- [ ] **Journal Preset** · Read [JOURNAL_SPECS](../apps/web/src/scene/registry.ts) and labels. Show column width and badge pill, e.g. Nature 2 col · 183 mm · **a,b,c 8 pt** or Cell 2 col · 174 mm · **A,B,C 12 pt**. Wrap long labels. Retain preview of width, height and type changes with Apply/Cancel for existing documents. Preserve DPI, fixed pixel and paper restrictions.
- [ ] **Theme Recolor** · Move the inline list to a popover with six 12 px swatches and names. Hover/focus calls `previewTheme`, clear preview on every exit. Click commits once. Keep Original Artist scope and protected count.
- [ ] **PlateBuilder** · Replace `PlateGeneratorCard` in Templates with one shared 640 wide dialog, also opened from inspector, More and `generate-plate`. Cap at viewport minus 48, scroll body, sticky footer. Journal chips for Nature, Science, Cell and All presets. Display exact variant and width. Four columns × two rows, 12 gaps, 88 high radio tiles. Draw 84×52 SVG diagrams from [generator geometry](../apps/web/src/templates/plateGenerator.ts), using row × column order and actual hero proportions.
  - Row 1 · **2×2**, **2×3**, **1×3**, **2×1**
  - Row 2 · **Hero Top + 2**, **Hero Left + 2**, **Hero Left + 3**, **3-Stage GA**
- [ ] **Preview and generate** · Distinguish GA from the strip with stage numerals. Hover/focus previews, click selects and updates a labeled miniature with actual badges. Keep palette, Populated Starters / Clean Drop Frames and expandable per-slot overrides. Show resulting paper color and dimensions. **Generate Plate** calls `generateAndApplyPlate` once, replaces the current figure in one undo step and fits on success. Say “Replaces current figure · Undo available” beside the button. Preview never edits the document.

- [ ] **Reviewer #2 · Live preflight** · 40 square SVG ring, r=17, stroke 3, `pathLength=100`, dash offset `100 − score`, centered 13 px semibold numerals. Use an emerald arc with an ink numeral **100** only for a reported 100 with passing gate. Use warning/error state with icon and text for issues, empty track and “—” for null score. Keep gate label, target, DPI, revision and engine visible. Expand errors first, then warnings, incomplete checks and info. Use `report.checks.length` for total. Preserve jump, Fix, report credits and ledger. A score describes evaluated checks only.

## Release checks

- [ ] Capture both target sizes × both chrome themes × all three modes. Repeat with notices, long title, open library, AI, proof and 200% text. Assert `document.documentElement.scrollWidth <= innerWidth`, unobscured actions and centered modes within 1 px. Only the chip strip scrolls horizontally.
- [ ] In the packaged Mac app drag both gaps and padding, rename, use every titlebar control and test traffic lights. Verify keyboard-only entry, focus return, reduced motion and contrast on glass over black and white.
- [ ] Offline, decode every bundled ID. Require ≥2,500 unique renderable assets and zero placeholder tiles. Reach result 121 and the last by keyboard. Test rapid searches, CC0/PD filtering, failed decode, one placement per Enter and one Undo.
- [ ] Check all eight diagrams against generated frames. Undo replacement, jump to a failing check, verify nested credits. Compare the same scene before/after chrome changes with proof off. Sample blank paper RGB 255/255/255 and verify clean editable SVG/PDF output without guides, dots, shadows or controls.
