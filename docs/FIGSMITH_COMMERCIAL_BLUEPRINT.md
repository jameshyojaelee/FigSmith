# FigSmith | Commercial blueprint and U.S. copy review

**30.000 s · 1,800 frames · 1920 × 1080 · 60/1 progressive · silent**

Creative lock for the 2026-12-20 checkout, `f76a63c`. Use this cut for timing, copy, figure geometry and QC. Use [the shader notes](FIGSMITH_COMMERCIAL_SHADERS.md) for rendering techniques only. Their 28-second timing, alternate example, counters and 4 × 4 sheet do not apply to this master.

**The idea** is to follow one green point. It starts inside the FigSmith mark, bends a membrane, measures a sheet of paper, becomes the prompt cursor and lands on the preflight result. Keep the illustration still at each decision. The viewer should see the effect of each edit before the next one starts.

**Release status** | Creative copy specified below. Legal clearance, public distribution and final-frame readability remain open. No wording can guarantee U.S. trademark immunity. This is a production risk assessment for counsel review.

## Stage and motion

- Frame `f` starts at `f / 60` seconds. All ranges are half-open, including transitions. Render 0 through 1799. Never append frame 1800. Cuts replace prior overlays unless a hold is specified. A transition uses a frozen clean incoming or outgoing background outside its shot. Never layer two headlines.
- Top-left origin in output pixels. Rectangles are `x,y,w,h`. Text positions are left baseline unless marked C for centered or R for right. Keep all essential ink in x 96–1824, y 72–1008. Keep fine type within x 120–1800, y 96–984. Only paper, masks and ambient light bleed. No audio stream, narration, music or sound cues.
- Match [BondSmith](../../BondSmith/scripts/render-bondsmith-commercial.mjs) for left alignment and dark-to-paper cuts, [Pixelogy](../../Pixelogy/scripts/render-pixelogy-commercial.mjs) for the centered signature, and [Open Science Infra](../../BioForHumanity/scripts/render-osi-commercial.mjs) for font assets and sheet layout. Use the four exact TTFs in the latter's `fonts` array. Load and check each face before frame zero. No synthetic weights.
- **J** = Plus Jakarta Sans. J118/700 and larger track −0.044 em, J64–117/700 −0.035 em, remaining J sizes −0.012 em. **M** = Geist Mono 500, +0.015 em. All sizes below are output px. Use [Arimo Regular](../assets/fonts/arimo/Arimo-Regular.ttf) and [Bold](../assets/fonts/arimo/Arimo-Bold.ttf) inside SVG figures. Draw the check as a path if absent. No fallback glyphs.
- Obsidian `#07090D`, well `#0C0F15`, ink `#111820`, warm desk `#F8F7F3`, ungraded paper `#FFFFFF`, ice `#EEF6FF`, secondary `#BECDE0`, accent `#34D399`, accent on light `#00664E`. Render vectors and type at 2×. Bloom only the mark, moving point and active seam. No bloom, grain, reflection, blur or perspective on reading surfaces. Keep fine strokes ≥2 px in the motion overlay.
- Clamp progress to [0,1]. For an interval [a,b), use `u = clamp((f-a)/(b-a-1))`, `S = u*u*(3-2*u)`, `A = 1-(1-u)^4`. Default text arrival over the first 12 frames is opacity A, y offset 24(1−A), then hold. Static disclosures are at full opacity for their entire associated claim. **Shutter** moves an opaque edge right to left at x = 1920(1−S), incoming on its right. **Laser** is a clipped 3 px emerald rule with a 12 px soft tail. **Paper snap** translates the sheet up 28(1−A) px and scales it from 0.976 to 1 about its center over 12 frames. Snap to integer pixels at rest. Camera is orthographic at 1× unless a move is specified.

## Five-act edit decision list

Backticks in the copy column are exact strings. Separate lines are separate text objects. No added slogans, captions, faux metrics, competitor visuals or decorative code.

### I · Identify the tool | 0.00–5.20 s | 0–312

| Frames | Seconds | Screen copy and placement | Picture |
|---|---|---|---|
| 0–36 | 0.00–0.60 | `FigSmith` J134/700 (120,410) | On obsidian, reveal the 112 px mark centered (176,190). Its center point travels along a cubic through (470,80), (850,140) to (1372,446). Draft the bilayer behind it in the right field (920,96,904,888). |
| 36–114 | 0.60–1.90 | Retain name and mark. `Biological figures.` J72/700 (120,535), `Editable vectors.` J72/700 (120,625) | Pull the bilayer control point up 76 px over frames 36–66. Dock receptor at f66 and hold. Trace B-DNA from (1020,730) to (1724,730), four 176 px turns, ±52 px amplitude. End motion at f84. Poster f96. |
| 114–300 | 1.90–5.00 | Retain name and mark. Replace both lines with `An alternative to BioRender` J50/600 (120,535), `for biological figures.` J50/600 (120,601). Below, `No affiliation or endorsement.` J34/500 (120,699). All three lines cut on together, static. | Hold the illustrated specimen. Place `B-DNA · 10.5 bp/turn` M26 C(1372,862). The point travels along the membrane tangent through f168. Then hold. No fee, price, strike-through, glow or emphasis on the competitor name. |
| 300–312 | 5.00–5.20 | Clear the complete comparison and disclaimer together before the shutter. | Shutter to the warm desk. The point becomes its leading edge. |

### II · Draw and measure | 5.20–12.20 s | 312–732

| Frames | Seconds | Screen copy and placement | Picture |
|---|---|---|---|
| 312–396 | 5.20–6.60 | `2,020 illustrations` J82/700 (120,184), `48 templates` M32 R(1800,174) | Snap six real sheets onto a 3 × 2 grid. Contain ed01–06 in reading order in boxes (144+552c,236+362r,528,338). Preserve aspect and all specimen annotations. Stagger entrances by 3 frames per column. |
| 396–522 | 6.60–8.70 | Keep count. Replace template line with `Editorial Flat` and `Studio 3D` J32/600 C(1315,169) and C(1650,169). | Cut to white (120,240,1680,630). Center the mitochondrion at (530,545), 500 px square. Place the bilayer and dock at (1240,446), width 840. Put plate and pipette at (1100,721) and (1440,721), 202 px square. From f444–468 sweep the diagonal x = 120 + 1680S + 0.18(y−555) across clipped artwork. Replace paired icons and change primitive rendering. Move a 4 px underline between labels. Hold both names. |
| 522–624 | 8.70–10.40 | `16 layout presets` J70/700 (120,178). M30 (120,396/514/632) in order `Nature 2-col · 183 mm`, `Science 3-col · 184 mm`, `Cell 2-col · 174 mm`. | Keep all three rows until f720 exclusive. Highlight one with a left tick and heavier ink at f522, 558, 594. At each onset snap ed01, ed03, ed04 respectively into a center at (1248,550), scaled exactly 6 px/mm. Caliper jaws at x = 1248 ± 3 × width in mm. Span y 190–910. Move jaws over 8 frames. Show the real 6 px total change from 183 to 184. |
| 624–720 | 10.40–12.00 | Retain rows. Add `Okabe-Ito` J38/600 (120,790), `CVD preview` M26 (120,845). | Keep ed04. Open a 3× circular vector loupe, radius 132 at (1400,554), over an existing label. Keep the label's actual pt value. Reveal the six theme slots at (120,880), 56 × 30 each, 10 px gaps. Apply the deuteranopia proof to those swatches at f660. Preserve protected icon colors in the source. |
| 720–732 | 12.00–12.20 | Clear captions. | The caliper top rail sweeps down to y1080 as a horizontal shutter. Reveal dark Studio above the edge. |

### III · Build a figure with Copilot | 12.20–22.40 s | 732–1344

Keep `Animated demo · time compressed` J30/600 R(1800,120) from f732 through f1343, at full contrast. This is a directed reconstruction using an actual local MCP document. No provider response time or autonomous success rate is represented.

| Frames | Seconds | Screen copy and placement | Picture |
|---|---|---|---|
| 732–843 | 12.20–14.05 | `FigSmith Copilot` J42/700 (120,132). `CRISPRi pooled screen workflow — Nature 2-col` J30/600 (120,237), second baseline 283, break before the dash. `Claude Code · Codex CLI · Gemini CLI` M25 C(1264,420), `Local Ollama` M25 C(1264,478), `3 privacy tiers` M26 C(1264,584). `Provider fees may apply.` J30/500 C(1264,666). | Use dark Studio header crop and Copilot drawer crop as match references. Rebuild only the specified chrome. Type the prompt by grapheme from f741 to f819, solid 3 × 34 px caret. Hold the provider lines from f732 through f842. No logos or model versions. |
| 843–873 | 14.05–14.55 | Retain prompt and header. Replace provider lines with `Claude Code · 28 local MCP tools` M28 (744,213) and `127.0.0.1:47861/mcp` M24 (744,264). Row 1 `search_icons`. | Five 84 px CC0 thumbnails appear at (856+204i,539) for i=0…4. Pull the active dot from the cursor into the tool rail. |
| 873–906 | 14.55–15.10 | Row 2 `create_journal_plate`. `Nature 2-col · 183 mm` M26 (744,331). | Clear thumbnails. Snap a blank white sheet into (715,362,1098,384). Use the real 183 × 64 mm artboard including panel letter `a`. |
| 906–1041 | 15.10–17.35 | Row 3 `place_icon ×5`. | Reveal SVG groups i0…i4 at f924, 945, 966, 987, 1008. Centers (856+204i,524), 144 px boxes. Scale 0.88→1.025 over 8 frames, settle to 1 over 6. No raster generation effect. |
| 1041–1119 | 17.35–18.65 | Row 4 `connect_nodes ×4`. | Trace c0…c3 at f1041+16i, 14 frames each. Use 8/6 px dashed traveling guides on the exact paths. Resolve to the exported solid arrows on completion. |
| 1119–1179 | 18.65–19.65 | Row 5 `add_text_label ×5`. Native labels `Library`, `Cells`, `Screen`, `Readout`, `Analysis`. | Unmask t0…t4 at f1119+7i over 8 frames. Arimo Bold 9 pt, centers x = 856+204i, baseline y650. Keep the original file coordinates. |
| 1179–1260 | 19.65–21.00 | Row 6 `run_reviewer_audit`. `Reviewer #2 · SVG preflight` M28 (744,822). | Pulse to the sheet corner. Sweep a clipped horizontal laser from y362 to 746 during f1200–1259. No pending score. |
| 1260–1344 | 21.00–22.40 | Retain preflight line. `✓ 100 PASS · 0 errors` J54/700 (744,912), mint. | Reveal the score in 8 frames, hold completely still. The point becomes the check. Preserve the whole figure and disclosure until the cut. |

Drawer (96,154,560,830), well (704,154,1120,830), radius 14, 2 px border `#27303F`. Tool baselines y = 382 + 86j, j=0…5, M26 at x120. Keep completed rows in secondary ink. Active row in ice with a mint dot at (620,baseline−9). Each row launches one 16-frame cubic pulse, controls (700,sourceY) and (targetX−80,targetY−70), ending at the first affected element. Clip the glow to the gutter and well. Keep type above effects. Rows group repeated operations. The prompt and provider selection are dramatized. The underlying fixture was composed over MCP stdio, independently of any cloud model.

### IV · Take the file with you | 22.40–26.40 s | 1344–1584

| Frames | Seconds | Screen copy and placement | Picture |
|---|---|---|---|
| 1344–1464 | 22.40–24.40 | `Your figure. Your file.` J74/700 (120,273). `.figsmith · Git-friendly JSON` M30 (120,390). `Automatic credits` J38/600 (120,500). `SVG · Type-42 PDF` and `600 dpi PNG · PLOS-PACE TIFF` M30 (120,676/735). | Paper snaps to (962,380,846,296). Five small green registration ticks align beneath the five icons, one per recorded credit, staggered every 6 frames. Stay on dark. Keep all export text visible together. |
| 1464–1584 | 24.40–26.40 | `Free. Local. Open source.` J106/700 C(960,457). `FigSmith license · $0 · MIT` M36 C(960,572). `macOS · Windows · Linux · Web WASM · CLI` M30 C(960,715). `Optional AI services may cost extra.` J30/500 C(960,843). | Clear the sheet. Bring the three phrases up 32 px with 5-frame stagger. Keep the fee qualification and platform line static throughout. The point rests on the period following Local. |

### V · Sign the page | 26.40–30.00 s | 1584–1800

| Frames | Seconds | Screen copy and placement | Picture |
|---|---|---|---|
| 1584–1620 | 26.40–27.00 | `FigSmith` J118/700 C(960,556). `openscienceinfra.com` M36 C(960,659). `Open BioSuite · Open Science Infra` M26 C(960,728). | Move the point into the mark centered (960,334), 152 px. Rotate its two original arcs into register from ±18°. Bring in name at f1584, domain at f1596 and suite line at f1608. |
| 1620–1782 | 27.00–29.70 | Retain lockup. `Research use only.` J28/500 C(960,912). `Third-party names identify their owners’ products. No affiliation or endorsement.` J28/500 C(960,964). | Hold copy static. One restrained highlight crosses the name during f1632–1704. No partner marks or competitor mention. |
| 1782–1800 | 29.70–30.00 | Fade the complete lockup as one unit. | Multiply visible contrast by 1−S. End on solid obsidian. |

## Asset manifest and conform

Paths are relative to the FigSmith root. Render only whitelisted art. Export from the files below and keep SVG text live with Arimo available to the SVG renderer. Use unique ID prefixes when inlining sheets. A white rectangle may cover the background, never a credit, warning or synthetic-data label.

| Source | Use |
|---|---|
| [favicon.svg](../apps/web/public/favicon.svg) | Original 24-unit viewBox, `fs-arc`, `fs-cut`, `fs-node`. Preserve both rotated groups, gradients and central radius 2.55. |
| [Editorial template directory](../apps/web/public/templates/editorial_v2/) | Load the six stems below with extension `.figsmith`. Export each to the same stem with `.svg`. Native sizes in order are 183×116, 183×114, 184×112, 174×112, 183×114 and 174×110 mm. All listed icon credits in these six documents are CC0-1.0. |
| [Editorial vectors](../corpus/editorial_scientific/) | `batch_08/fs_ed_mitochondrion_cutaway.svg`, `batch_11/fs_ed_plate_96well.svg`, `batch_11/fs_ed_micropipette.svg`. |
| [Studio vectors](../corpus/bespoke_studio/) | `batch_08/fs_studio_mitochondrion_cutaway.svg`, `batch_19/fs_studio_96_well_microplate.svg`, `batch_19/fs_studio_single_channel_micropipette.svg`. All three are verified CC0-1.0 FigSmith Studio counterparts (`zero_attribution_eligible: true`) so all four Act II specimens transform cleanly across the Editorial Flat → Studio 3D diagonal wipe. |
| [Primitive renderer](../apps/web/src/bio/primitives.ts) | Matches `membraneRenderOps`, `dnaRenderOps`, `plateRenderOps`, and `spineFrame` geometry (5 mm bilayer thickness, 0.55 mm head radius, 1.3 mm pitch; 10.5 bp/turn B-DNA with 130° groove phase; rendered directly in the 2× Canvas2D WebGL cinema script for deterministic 60 fps interpolation). For Act I use a cubic (978,482) via (1110,250), (1540,688) to (1770,386). Animate first control y from 326 to 250. Use [the GPCR template](../apps/web/public/templates/pathways/pathway_gpcr_mapk_cascade.figsmith) only for the pm/gpcr docking pair, t=0.27. Rotate [niaid_651](../corpus/normalized/niaid_651.svg) to the normal through its membrane_mid port. Catalog credit is Receptor Protein by Alexander Stewart, NIAID BioArt, US-Gov-PD. Keep it in the production ledger. Exclude all other template layers. |
| Studio capture inputs | No tracked Studio stills verified. Capture `studio-dark.png` and `studio-copilot.png` in scratch from a clean 1440×900 logical viewport at 2×, dark theme, ed01, default zoom. Use [layout.spec.ts](../apps/web/e2e/layout.spec.ts) geometry. First shot crop header CSS (0,0,1440,54), second open Copilot and crop the bounding box of `[data-testid="personal-ai-drawer"]`. Use only chrome edges for the f732 reveal, with text, unrelated gallery art, private paths, account UI and status badges excluded. If unavailable, use the exact vector rectangles above. Never show the mocked test session as evidence. |

```text
ed01_nature_in_vivo_crispr_lnp
ed02_nature_car_t_solid_tumor
ed03_science_single_cell_multiome
ed04_cell_protac_ubiquitin_degradation
ed05_nature_neurovascular_microglia
ed06_cell_clinical_biomarker_trial
```

**Verified scratch renders.** All six SVGs plus the hero are in `/tmp/figsmith-blueprint-proof/` on this machine. Scratch is temporary. Re-export using `target/debug/figsmith --pack corpus/packs/pack-core-hero.fspack export INPUT.figsmith --format svg --out OUTPUT.svg --json`. ed02–05 returned `review` and exported only with `--allow-warnings`. Use those for the gallery only. Never extend the hero score to them.

### Rebuild the scored example

No original saved `live_crispri-pooled-screen` was located in the checkout. The named scratch file is a new reconstruction. Its [source schema](../crates/figsmith-cli/schemas/mcp_inputs_v1.json) and exact scene recipe follow. Use `target/debug/figsmith --workspace "$SCRATCH" --pack "$PWD/corpus/packs/pack-core-hero.fspack" mcp stdio` with a fresh scratch directory. Use the JSON-RPC initialization and call wrapper in [validate_public_data.py](../scripts/validate_public_data.py) only. No need to run the validation suite. Keep the returned revision on every mutation. Use document ID `crispri-pooled-screen`, layer `main`, zero-based indices.

1. Search each of the five IDs with `zeroOnly=true`, limit 1. In [the editorial directory](../corpus/editorial_scientific/) the source paths are `batch_01/fs_ed_sgrna_hairpin.svg`, `batch_06/fs_ed_tumor_cell.svg`, `batch_11/fs_ed_plate_96well.svg`, `batch_11/fs_ed_sequencing_flowcell.svg`, `batch_16/fs_ed_heatmap_matrix.svg`. Use file stems as IDs.
2. Create `CRISPRi pooled screen` using `nature-2col`, height 64 mm, 1×1, 4 mm margin, zero gap. Place i0…i4 in that order with style `original`, width 24 mm, origin [11.5+34i,15] mm. Connect c0…c3 from i east to i+1 west, `activation`, `straight`, `#334155`, 0.9 pt.
3. Place t0…t4 with the five labels in Act III at [23.5+34i,48] mm. Centered 9 pt, one bold upright run, normal baseline, `#172033`. Audit revision 14 with target `{"format":"svg","dpi":null}`. Save `live_crispri-pooled-screen.figsmith`, portable false. Export the matching SVG. The scratch [MCP report](/tmp/figsmith-blueprint-proof/mcp-audit.json) and [independent saved-file audit](/tmp/figsmith-blueprint-proof/cli-audit.json) agree. After reopening, the revision resets to zero.
4. Recheck with `target/debug/figsmith --pack corpus/packs/pack-core-hero.fspack audit "$SCRATCH/live_crispri-pooled-screen.figsmith" --format svg --json`. Show the stamp only for that unchanged document, SVG target, status pass, score 100, zero errors, zero warnings and no incomplete checks. Otherwise replace the entire stamp with `Review the findings.` and show the actual status. Never attach the result to a different capture.

## Claim and rights checklist

**[Verified]** Evidence below covers this checkout and the test fixture. **[Inference]** The copy choices reduce confusion and overclaim risk. They carry no legal warranty. Confirm the final commercial context with U.S. trademark counsel before public placement.

| On-screen phrase or reference | Evidence, scope and release condition |
|---|---|
| FigSmith, biological figures, editable vectors | [Project description](../README.md), [scene schema](../crates/figsmith-core/src/schema.rs) and the exported editable groups support the category. Omit V2.1. [Desktop metadata](../apps/desktop/src-tauri/tauri.conf.json) says 0.1.0. |
| An alternative to BioRender for biological figures. | [BioRender describes the same use](https://www.biorender.com/product/illustration). One plain-text identification in the sentence, same weight and color as adjoining words. No pricing, superiority, file compatibility or feature parity implication. No other mention in poster, metadata, URL, closing card or thumbnail. |
| No affiliation or endorsement. Third-party names. Research use only. | Confirm independence with the project owner before release. This is a use limitation and a relationship disclosure, with no clinical or certification claim. No competitor interface, icons, screenshots, logo, distinctive styling, logo-like typography or publisher mastheads. Review every crop. If the disclosure cannot travel with the comparison, replace both comparison lines with `Make biological figures.` and clear the comparison disclosure. |
| 2,020 illustrations, 48 templates, Editorial Flat, Studio 3D | [Web catalog](../apps/web/public/packs/core-web-catalog.json) contains 2,020 unique IDs. [Pack index](../corpus/packs/packs-index.json) digest matched the core pack. License metadata counts 128 editorial and 192 studio CC0, 582 US-Gov-PD, 1,114 CC BY 3.0 and 4 CC BY 4.0. All 48 distinct [indexed template files](../apps/web/public/templates/index.json) matched SHA-256. [Library filters](../apps/web/src/ui/LeftDock.tsx) and [primitive rendering](../apps/web/src/ui/Inspector.tsx) are different controls. No universal conversion, independent biological verification or blanket CC0 claim. |
| B-DNA, docking, plate, labware, arrows | [10.5 is the model default](../crates/figsmith-bio/src/nucleic.rs). [Curved bilayers](../crates/figsmith-bio/src/membrane.rs) and [MCP primitives](../crates/figsmith-cli/src/registry.rs) support docking, microplates, labware and SBGN-style connectors. Docking requires an eligible anchor. The dashed trace is a motion overlay. |
| 16 layout presets, three widths, Okabe-Ito, CVD preview | [Registry](../apps/web/src/scene/registry.ts) includes 13 plate choices, two graphical abstracts and one poster. Values are app defaults. Keep physical mm and pt separate. No automatic acceptance, universal type lock, journal endorsement or accessibility guarantee. Theme selection and soft proof are separate actions. |
| Copilot, providers, three tiers, local endpoint, six tool names | [Provider wiring](../apps/desktop/src-tauri/src/copilot.rs), [privacy tiers](../apps/desktop/src-tauri/src/privacy.rs), [live bridge](../apps/desktop/src-tauri/src/bridge.rs) and [drawer](../apps/web/src/ui/PersonalAiDrawer.tsx). Local MCP returned 28 tools and 16 presets. Port 47861 is the default with fallback. Local applies to editor and bridge. Cloud CLIs can transmit content. Open, metrics redaction and local-only modes differ. Show Claude for the illustrated MCP route. Ollama is a separate local option. Do not promise identical integration, free inference, no extra credentials or universal offline AI. |
| Reviewer #2, 100 PASS, 0 errors | [15 rules](../crates/figsmith-core/src/auditor.rs), nine complete and six inapplicable on this SVG. 100 is a score out of 100. No claim of 100 checks, experimental accuracy, peer review or publisher approval. The heatmap is schematic. |
| Your file, Git-friendly JSON, automatic credits, exports | [Canonical key order](../crates/figsmith-core/src/canon.rs), [placement credits](../crates/figsmith-cli/src/tools.rs), [export modes](../crates/figsmith-export/src/lib.rs) and [TrueType PDF embedding](../crates/figsmith-pdf/src/lib.rs). Type-42 is the app's label for CIDFontType2. 600 dpi qualifies PNG alone. PLOS-PACE is an export target. Credits cover tracked assets. Retain creator, source, license, link and changes for any additional art under [third-party notices](../THIRD_PARTY_NOTICES.md). Do not imply downstream rights to all content. |
| Free. Local. Open source. FigSmith license · $0 · MIT. Platforms. | [MIT grant](../LICENSE) covers this software. [Build targets](../.github/workflows/release.yml), [Web Studio](../apps/web/package.json) and [CLI](../crates/figsmith-cli/) establish targets, not availability of all signed binaries. Omit “Forever” and savings claims. Before launch confirm zero-fee source access and distribution of this build. |
| Open BioSuite, Open Science Infra, domain | [Suite UI](../apps/web/src/ui/Chrome.tsx) and [suite home](https://openscienceinfra.com/) support the signature. The home returned HTTP 200. The proposed public GitHub path returned 404 unauthenticated, so no repository or download CTA. Verify the destination again at release. |

**U.S. review basis.** The [Ninth Circuit's Tabari opinion, p. 9705](https://cdn.ca9.uscourts.gov/datastore/opinions/2010/07/08/07-55344.pdf#page=5) asks whether the product needs identification by name, whether the use exceeds that need, and whether the presentation suggests sponsorship. The named alternative is the only reason to use the word mark. Review the complete ad for likely confusion or misleading commercial claims under [15 USC §1125(a)](https://www.law.cornell.edu/uscode/text/15/1125). Keep supporting records before release under the [FTC substantiation policy](https://www.ftc.gov/legal-library/browse/ftc-policy-statement-regarding-advertising-substantiation). A disclaimer alone cannot establish clearance.

## Delivery and QC

```js
const W = 1920, H = 1080, FPS = 60, DURATION = 30, frames = 1800;
const checks = [
   0.85,  1.60,  2.40,  5.95,
   7.10,  8.35,  9.05,  9.55,
   10.15, 11.55, 13.85, 14.35,
  15.65, 17.20, 18.45, 19.55,
  21.80, 23.50, 25.50, 28.80
];
const POSTER_FRAME = Math.round(1.60 * FPS); // 96
const checkFrames = checks.map(t => Math.round(t * FPS));
```

- Use `figsmith-commercial.mp4`, `figsmith-commercial-poster.png` and `contact-sheet.png`. H.264 High 4.2, CRF 15, yuv420p, BT.709 matrix/transfer/primaries, limited range after a single full-RGB conversion, square pixels, faststart. Poster from RGB frame 96 at full resolution. Decode QC from the delivered movie.
- Contact sheet 1992×1600, four columns by five rows. Tile k at (18+492(k mod 4),18+314 floor(k/4)), 480×270. Burn MM:SS:FF under each tile, M16. Inspect full-resolution frames separately for the comparison, disclosure, artwork edges and score. Also scrub f299–312, 443–469, 719–733, 1259–1268, 1343–1345, 1463–1465, 1583–1585 and 1799.
- Run `ffprobe -v error -count_frames -show_streams -show_format -of json figsmith-commercial.mp4`. Require one video stream, no audio, 60/1, 1800 decoded frames, 30.000 s, correct color tags and dimensions. Reject clipped text, unreadable qualification at intended delivery size, remaining placeholder art, ghost labels, a score inconsistent with the final scene, or altered competitor treatment. Recut small-format placements if the disclosure fails. No rendered master was assessed in this document.
