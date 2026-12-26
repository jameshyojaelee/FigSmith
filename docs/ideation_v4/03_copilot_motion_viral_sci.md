# FigSmith V4 Ideation: Spatial Copilot, Motion Studio 2.0 & Viral Scientific Communication

**Author:** Product Vision & Architecture Design Sub-Agent  
**Target Codebase:** `/scratch/jameslee/projects/FigSmith` (integrated with Open BioSuite & Incubation Time)  
**North Star:** Make FigSmith feel **5 years ahead** of BioRender, Adobe Illustrator, Figma, and generic AI image generators—turning every scientist's personal AI subscription (or air-gapped local model) and deterministic Rust vector engine into a **spatial co-designer, scientific film director, and reproducible communication studio** at `$0` extra AI fees.

---

## 0. Grounded Baseline: What FigSmith Already Ships vs. Where the 5-Year Leap Lives

Inspecting the current codebase reveals an extraordinary foundation—and five surgical architectural seams where high-leverage upgrades unlock category-defining capabilities without breaking FigSmith's core guardrails (R-05 `< 35 MiB` installer cap, R-06 `:47861` loopback MCP bridge, R-07 pure-Rust closed-schema MCP, R-18 3-Tier Air-Gapped Privacy Shield):

| Subsystem | Verified Current State in Codebase | The 5-Year Leap Gap |
|---|---|---|
| **Personal AI Copilot** | `apps/desktop/src-tauri/src/copilot.rs`, `apps/web/src/ui/PersonalAiDrawer.tsx`, `apps/web/src/ui/copilotChat.ts`: Streaming thinking/tools/deltas across Claude, Codex, Gemini & Ollama; 1-click OAuth; ephemeral `0600`/`0700` MCP configs; per-doc threads + `/compact` + `/handoff`; Animate mode scoped token (`ANIMATE_MODE_MCP_TOOLS`). | Chat lives in a sidebar `<textarea>` disconnected from canvas coordinates; MCP mutations overwrite `docStore` immediately without a ghost visual diff or per-edit accept/reject; single-pass execution (no Vision Critic self-repair loop); no Paper-to-Figure ingestion. |
| **MCP Toolset & Harness** | `crates/figsmith-cli/src/mcp.rs`, `registry.rs`, `harness.rs`: 35 closed-schema JSON Schema 2020-12 tools (~11k tokens pruned), Damerau-Levenshtein `did_you_mean`, 7 MCP prompts, 8 resources, 3 semantic macros, 15 deterministic `FIG-001..FIG-015` checks, `render_preview_png` & `simulate_cvd_preview`. | Local 7B–32B models struggle with 35 tools & nested `oneOf` schemas; `copilot.rs` runs Ollama via plain `/api/chat` (`copilot.rs:3171`) with **zero tool-calling loop** and explicitly blocks Ollama in Animate mode (`copilot.rs:3718`). |
| **Motion Studio** | `crates/figsmith-core/src/motion.rs`, `apps/web/src/motion/{types,evaluator,recipes,hudPainter,exporter}.ts`, `apps/desktop/src-tauri/src/motion_export.rs`: Pure-Rust declarative `Motion` v1, 5 presets, 13 actions, log-zoom camera, 4 zero-AI recipes, HUD live/export parity, automatic CC-BY credit slates, native `ffmpeg` streaming export. | Hardcoded silent `-an` (`motion_export.rs:743`, `exporter.ts:154`); flat opacity dimming (no depth-of-field or Ken Burns micro-life); parametric membranes & DNA only slice static cached ops (`displayList.ts:832-852`) instead of animating `figsmith-bio`'s live `Spine`/`MembraneParams`/`DnaParams`; no HTML5/WebGL embed; `.pptx` (`crates/figsmith-export/src/pptx.rs`, `universalExport.ts:146`) exports a single flattened `<p:pic>` with zero native build animations. |
| **Collaboration & Exploration** | `apps/web/src/state/studio.ts`, `copilotChat.ts`: Multi-tab `OpenTab` snapshots, linear `DocStore` undo/redo, flat `turns[]` per document. | No branching/forking of figure + chat + motion states; no visual side-by-side branch compare or cherry-picking; no domain prompt recipe library. |

---

## 1. Next-Gen Interactive Spatial Copilot

Today, every AI design tool forces scientists to translate 2D spatial intent into awkward prose (*"move the kinase slightly below the third receptor on the right membrane and add a phosphorylation arrow"*). FigSmith's precision millimetre scene graph + vector hit-testing lets us **invert the interface**: point directly on the biology, preview every edit as a reversible vector ghost, verify every pixel with an adversarial Vision Critic, and ground every schematic arrow in primary literature.

### 1.1 Canvas-Anchored Comments & Lasso-to-Prompt ("Point at Biology, Not Coordinates")

#### UX Vision
- **Lasso-to-Prompt (`Cmd/Ctrl+K` or `L` spatial-prompt wand):** Draw a freehand lasso or drag a bounding box around any region of the canvas (e.g., an RTK cytoplasmic tail + adjacent cytosol). A sleek monochrome Obsidian floating composer snaps right beside the lasso with smart context chips already populated:
  - Selected node IDs + semantic labels (`#rec-egfr [membrane_mid @ t=0.42]`, `#mem-plasma`, `#lbl-egfr`)
  - Exact world-mm crop box (`[42.5, 18.0, 56.0, 34.0] mm`)
  - Available open ports on included nodes (`south`, `east`, `dock_cytoplasmic`)
  - Free whitespace corridors computed deterministically from `worldBounds`
  - **Scope Lock toggle (`Lock outside region`):** When enabled (default for lasso prompts), the MCP bridge enforces a server-side `ScopedSpatialToken` (extending `ScopedAnimateToken` in `apps/desktop/src-tauri/src/bridge.rs:212`) that permits mutations ONLY to nodes inside the lasso or newly created nodes whose bounds stay within `lasso_box + 4 mm` margin!
- **Canvas-Anchored Threaded Comments & `@copilot` Mentions:**
  - Press `C` to drop a pin anywhere on a panel, node, or connector (`CommentAnchor`: either `nodeId + localOffsetMm` so it moves with the node, or `artboardMm` + optional `regionPolygonMm`).
  - Co-authors or PIs leave review comments directly on `.figsmith` files (stored in a non-printing sidecar section or `doc.annotations` excluded from journal export).
  - Typing `@copilot fix spacing here` or clicking **"Resolve with Copilot"** on any pin dispatches that pin's exact spatial neighborhood + comment thread directly to the active provider.
  - Comments can also be auto-populated from **Reviewer #2** (`FIG-001..FIG-015` findings) and **Incubation Time** claim checks, turning every audit failure into an actionable canvas pin with a 1-click **"Fix Pin"** button.

#### Technical Grounding & Contracts
1. **Frontend Spatial Context Extractor (`apps/web/src/ui/Stage.tsx` + new `apps/web/src/ui/SpatialPromptOverlay.tsx`):**
   - Reuse existing `worldBounds` (`apps/web/src/scene/geometry.ts`) and `Stage.tsx` hit-testing to serialize a compact `SpatialSelectionContext`:
     ```ts
     export type SpatialSelectionContext = {
       kind: "lasso" | "node_pin" | "region_box";
       worldBoxMm: { x: number; y: number; w: number; h: number };
       lassoPolygonMm?: [number, number][];
       selectedNodeIds: Id[];
       neighborNodeIds: Id[]; // within 8mm halo for collision avoidance
       availablePorts: { nodeId: Id; ports: string[] }[];
       freeCorridorsMm: { x: number; y: number; w: number; h: number }[];
       lockOutsideScope: boolean;
     };
     ```
2. **Backend Scope Enforcement (`apps/desktop/src-tauri/src/copilot.rs` & `bridge.rs`):**
   - Extend `CopilotPromptRequest` (`copilot.rs:365`) with `spatial_context: Option<SpatialSelectionContext>`.
   - Generalize `animate_scopes` in `BridgeSessionState` (`bridge.rs:206`) into `ScopedRunPolicy { allowed_tools: Option<HashSet<String>>, pinned_doc_id: Option<String>, allowed_node_ids: Option<HashSet<Id>>, allowed_bbox_mm: Option<BoxMm>, allow_create_in_bbox: bool }`.
   - Under `open_local_default`, optionally attach a tight **2× crop PNG** of `worldBoxMm` (+ 10 mm context ring) for vision-capable CLIs; under `metrics_only_redaction` / `airgapped_local_only`, strictly withhold pixels and pass only the opaque geometry/port map (preserving R-18).

---

### 1.2 Ghost Visual Diff Preview with Per-Edit Accept / Reject

Today, `bridge.rs` emits `McpDocSyncEvent` on every tool call and immediately mutates `docStore`, leaving the scientist watching elements jump around live with only coarse undo if the AI goes off the rails. `docs/AI_FIGURE_HARNESS.md §4` already envisioned a session-private proposal branch—let's turn that into the best **Visual Diff UX in any creative tool**.

#### UX Vision ("GitHub PR Review for Vector Biology")
- **Shadow Proposal Branch:** Whenever Copilot starts a Build or Spatial run, Desktop clones the live branch in `Harness` (`bridge.rs`) into an isolated `ProposalBranch` (`proposalId`, `baseRev`). The user's real canvas remains untouched while Copilot executes tools.
- **Live Ghost Rendering on `Stage.tsx`:** As each MCP tool completes in the shadow branch, Studio computes a structural + geometric `SceneDiff` (`baseDoc` vs `proposalDoc`) and paints it directly over the live artboard via a dedicated renderer pass:
  - **Added nodes:** Rendered at `68%` opacity with a crisp emerald-teal hairline pulse (`#2A9D8F`) and tiny `+` corner badge.
  - **Removed nodes:** Kept visible on base canvas at `30%` opacity with subtle crimson diagonal hatch + `−` badge.
  - **Modified nodes (moved/resized/recolored/reworded):** Base pose shown as a faint dashed ghost outline + thin dotted displacement vector pointing to the proposed new pose in amber (`#E9A84C`).
  - **Reviewer #2 Delta Pill:** Floating top-center review bar shows `Before: 3 errors, 2 warnings  →  After: 0 errors, 0 warnings · +4 added · 2 moved · 1 edited · +1 CC-BY credit`.
- **Granular Per-Edit & Per-Cluster Accept / Reject:**
  - Group atomic node changes into **semantic hunks** (e.g., *"Phosphorylation cascade (+3 icons, 3 connectors, 2 +P labels)"*, *"Font floor fixes (FIG-001)"*, *"Membrane gap redocking"*).
  - Clicking any ghost hunk on canvas (or in the compact bottom-center Review Bar) toggles **`Accept (✓)` / `Reject (✕)` / `Inspect`**, plus an interactive **Before/After Swipe Curtain (`Space` hold or drag divider)**!
  - Clicking **"Commit Accepted (4/5)"** deterministically replays ONLY the accepted hunks onto the live `docStore` (checking `baseRev` against concurrent user edits) as **one single atomic Undo transaction** (`Ctrl/Cmd+Z` reverts the entire Copilot batch cleanly).

#### Technical Grounding & Contracts
1. **Shadow Branch in `crates/figsmith-cli/src/engine.rs` & `bridge.rs`:**
   - Add `proposals: HashMap<String, ProposalSession>` to `BridgeSessionState`, holding `{ base_doc: FigSmithDocV1, base_rev: u32, working_branch: Branch, tool_log: Vec<ToolMutationRecord> }`.
   - When a Copilot run uses a `proposal_token`, `/mcp` routes reads and writes to `proposals[id].working_branch` instead of mutating `h.docs[doc_id]`.
   - Emit `figsmith:proposal-diff` events carrying lightweight JSON diffs + `proposal_doc_json` instead of calling `applyMcpDocSync` directly.
2. **Deterministic Hunk Merger (`crates/figsmith-core/src/diff.rs` + mirrored TS helper):**
   - Compute `SceneDiff { added: Vec<Id>, deleted: Vec<Id>, modified: Vec<NodeDelta>, motion_changed: bool, credit_delta: CreditDelta, dependency_groups: Vec<Hunk> }`.
   - **Dependency integrity invariant:** If a user accepts a new connector, its newly added endpoint icons are auto-linked into the same hunk (preventing dangling `Endpoint` references!). Similarly, `dock_receptor` binds the membrane gap carve + receptor pose into one atomic hunk.
   - Partial accept applies selected hunks onto live `doc`, runs `figsmith_core::schema::validate(&merged)`, commits if valid, and discards the shadow branch cleanly on Reject or timeout.

---

### 1.3 Built-In Multi-Agent Critique Loop: Builder + "Reviewer #2 Vision Critic"

Geometric rules (`FIG-001..FIG-015`) catch 6 pt fonts, hairline strokes, and overlapping bounding boxes—but **they cannot see** that a GPCR was placed upside-down relative to the extracellular space, that an arrow visually looks ambiguous even without colliding, that icon styles clash (flat schematic next to heavy 3D organelle), or that Panel B feels cramped compared to Panel A.

#### Architecture: Closed-Loop Self-Repair Before the User Ever Sees a Draft
When the user enables **"Reviewer #2 Auto-Polish"** (toggleable in `PersonalAiDrawer`: `Fast (1-pass)` vs `Publication Polish (Critic Loop)`), `copilot.rs` orchestrates a bounded **2-round Builder ↔ Critic state machine** entirely inside the shadow `ProposalBranch`:

```
User Prompt (+ optional Spatial Lasso)
   │
   ▼
[Stage 1: Builder Agent]  (e.g., Claude Sonnet 5.5 / GPT-6.3 Astra / Qwen3-32B)
   │  Executes semantic macros + atomic MCP tools on ProposalBranch
   ▼
[Stage 2: Deterministic Rust Gate (0 ms, $0)]
   │  Runs `run_reviewer_audit` (FIG-001..015) + `preflight_report`
   │  Auto-applies safe native fixes (`apply_audit_fixes`: stroke_floor, font_floor, isotropic, resequence)
   ▼
[Stage 3: Reviewer #2 Vision Critic Agent]  (FRESH context! Optional cross-model e.g. Gemini 4 / Codex)
   │  Inputs (R-18 gated!):
   │   • Clean `render_preview_png` (1024px) + `overlay:"audit_highlights"` PNG
   │   • `simulate_cvd_preview` (deuteranopia) PNG
   │   • Compact `get_scene_summary` + residual `FIG-*` report
   │   • Original user intent (NO Builder rationale—eliminates confirmation bias!)
   │  Outputs strict JSON `CriticVerdict`:
   │   • Tier-1 Blockers (wrong orientation, missing biological step, illegible text, clipped icon, misleading flow)
   │   • Tier-2 Aesthetic Polish (visual balance, alignment, whitespace symmetry, style consistency)
   │   • Concrete targeted fix directives referencing exact `nodeId`s
   ▼
[Decision Gate]
   │  If Tier-1 blockers == 0 AND FIG errors == 0  ──▶ Present Ghost Diff + "Reviewer #2 Verified ✓" badge
   │  Else (round < 2): feed ONLY the structured CriticVerdict back to Builder for surgical repair, then re-verify!
   │  Regression Guard: If round k+1 increases FIG errors or Critic score drops, auto-revert to best snapshot!
```

#### Key Engineering Safeguards
- **Strict R-18 Privacy Shield Compliance:**
  - Under `open_local_default`: Full Vision Critic runs with rendered PNGs (`render_preview_png`, `simulate_cvd_preview`).
  - Under `metrics_only_redaction`: Vision PNGs are strictly withheld (`PRIVACY_PIXEL_REDACTED`); Critic automatically degrades gracefully to a **Geometry & Topology Critic** inspecting only anonymized bounds, port normals, band assignments, and `FIG-001..015` metrics.
  - Under `airgapped_local_only`: Vision Critic runs **only** if a verified local multimodal model (e.g., `qwen2.5vl:7b`, `gemma3:12b`, `mlx-community/Qwen2.5-VL-*`) is detected on loopback; otherwise uses local Geometry Critic.
- **Cross-Provider Superpower ($0 extra):** Because FigSmith already probes all installed CLIs (`claude`, `codex`, `gemini`, `ollama`), users with two subscriptions can pick **"Builder: Claude Sonnet 5.5 + Critic: Gemini 4 Neon"** (or vice versa) in `PersonalAiDrawer` settings—getting genuine cross-family visual critique automatically!
- **Transparent Thinking UX:** In `PersonalAiDrawer.tsx`, show a compact collapsible **"Critic Round 1 → Fixed 3 visual issues (flipped EGFR extracellular domain, widened panel B gutter, increased +P badge contrast)"** card alongside the Ghost Diff.

---

### 1.4 "Paper PDF / bioRxiv URL → Complete Editable Graphical Abstract + Multi-Panel Draft" with Citation Grounding

This is the single biggest acquisition magnet in scientific publishing: drag in a manuscript PDF or paste a `bioRxiv` / `medRxiv` / `ChemRxiv` / `PMC` URL and watch FigSmith generate a **100% editable, journal-compliant, citation-grounded graphical abstract AND multi-panel figure plate** in under 90 seconds.

#### Shared OpenScienceInfra Pipeline (Zero Reinvention!)
Sibling project **Incubation Time** (`/scratch/jameslee/projects/IncubationTime/packages/{sources,rights,science}`) already implements hardened bioRxiv 2026 (`10.64898`) / PMC AWS S3 / Europe PMC / ChemRxiv ingestion, XXE/SSRF protection, fail-closed rights checking, and **Unicode code-point claim anchoring**. FigSmith should share that exact contract via a lightweight `PaperEvidenceGraph` (PEG) JSON interchange:

1. **Ingest & Ground (`figsmith paper ingest <pdf | doi | biorxiv-url>` / Drop PDF onto Copilot Drawer):**
   - **Local PDF path (works 100% offline/air-gapped!):** Rust `pdf` text+layout extractor extracts section hierarchy (`Abstract`, `Results`, `Figure Legends`, `Methods`), numeric statistics (`n`, `p`, `FC`, `IC50`, doses, timepoints), and page/paragraph bounding spans.
   - **bioRxiv / PMC / DOI path (blocked under `airgapped_local_only` with clear banner):** Fetches JATS XML / abstract + figure legends via hardened HTTPS client with SSRF guards (mirroring Incubation Time's `packages/sources`), producing a canonical `PaperEvidenceGraph` with verbatim `EvidenceSpan { spanId, section, pageOrPara, charStart, charEnd, exactQuote }`.
2. **Claim-to-Visual Blueprint Extraction (Structured Intermediate Representation):**
   - Copilot maps the `PaperEvidenceGraph` into a **Human-Verifiable Visual Plan** BEFORE drawing:
     - **Option A — Graphical Abstract (`cell-graphical-abstract` / `elsevier-graphical-abstract`):** 3-stage visual narrative (`Problem/System → Perturbation/Mechanism → Quantitative Outcome`) mapped directly to `compose_pathway_scaffold` or `compose_workflow_timeline` macros (`crates/figsmith-cli/src/harness.rs`).
     - **Option B — Multi-Panel Manuscript Plate (`nature-2col` / `science-2col` / `cell-2col`):** Maps each Result subsection to a lettered panel (`A: Schematic mechanism`, `B: Experimental timeline`, `C: Placeholder/linked BioSuite plot slot for SigCurve/FlowCyto/pStash/Pixelogy`, `D: Model summary`), calling `compose_manuscript_plate`.
   - **Anti-Hallucination Scientific Guard (extending `AI_FIGURE_HARNESS.md §1`):** Every biological entity, arrow direction (`activation`/`inhibition`/`catalysis`), phosphorylation flag, dose, timepoint, and headline number MUST bind to an `evidenceSpanId`. Any step lacking verbatim paper support is marked `[Author Verify]` with a yellow amber pin—never silently fabricated!
3. **Citation-Grounded Nodes (Hover-to-Verify Provenance):**
   - Add an optional `evidenceRefs?: EvidenceRef[]` sidecar map keyed by `nodeId` (stored alongside `.figsmith` provenance, stripped on journal print export, **preserved in HTML5/Incubation Time interactive embeds!**).
   - Hovering any arrow, receptor, or caption in Studio (or in an exported interactive figure!) pops open the **exact verbatim sentence + section/page/DOI** from the paper that justifies that interaction!
   - One click switches the drafted graphical abstract straight into **Motion Studio** to generate a matching 15s animated X/Bluesky launch thread video with pre-filled `MotionCitation { title, doi }` and key-finding beats.

---

## 2. Motion Studio 2.0 (Viral X/Twitter, Keynote & Video Abstracts)

FigSmith's Motion Studio v1 already has something almost no competitor has: a **deterministic, pure-Rust declarative timeline** (`crates/figsmith-core/src/motion.rs`) that never corrupts the underlying vector print figure, renders with 100% live/export pixel parity (`hudPainter.ts`), enforces CC-BY legal attribution automatically, and encodes broadcast BT.709 H.264 MP4 via native `ffmpeg`.

Motion Studio 2.0 elevates this from "clean animated schematic" to **cinematic scientific storytelling** across social media, talks, preprints, and journals.

### 2.1 Audio Narration & Synchronized Kinetic Caption Tracks

Right now, `motion_export.rs:743` and `exporter.ts:154` hardcode `-an` (audio disabled), and `CaptionType` simply reveals characters linearly across a beat. Real viral X/Bluesky science clips and Cell/Nature video abstracts live or die by **crisp voiceover + punchy word-synced kinetic captions** (since ~70% of social feeds autoplay muted until the hook lands).

#### Schema Extension (`Motion` v2 backwards-compatible optional fields in `motion.rs`)
```rust
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AudioTrack {
    pub id: Id,
    pub kind: AudioTrackKind, // Narration | AmbientBed | SfxCue
    /// Content-addressed local asset inside `.figsmithz` (`media/audio/<sha256>.wav|opus`)
    pub media_sha256: String,
    pub start_s: f64,
    pub trim_in_s: f64,
    pub trim_out_s: f64,
    pub gain_db: f64,          // -48.0..=+6.0
    pub duck_under_voice_db: Option<f64>, // auto-duck ambient bed when narration speaks
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct WordTimestamp {
    pub word: String,
    pub start_s: f64,
    pub end_s: f64,
    pub emphasis: bool, // renders in terracotta/cyan accent pill or bold scale pop
}
```
And extend `MotionBeat` with optional `narration_script: Option<String>`, `word_timings: Vec<WordTimestamp>`, and `caption_style: Option<CaptionStyle>` (`LowerThirdCard` | `KineticKaraoke` | `MinimalSubtitle` | `Off`).

#### Features & Zero-Cloud Privacy Design
1. **3 Ways to Add Narration (All 100% Local-First):**
   - **Record Per-Beat in Studio:** Click the mic icon on any Beat row in `MotionDock.tsx` -> count-in (`3, 2, 1`) -> speak while watching that beat animate live -> Studio automatically trims silence, normalizes loudness to **-14 LUFS** (broadcast/social standard), and **auto-snaps `beat.end_s`** to match your spoken pacing!
   - **Instant Offline Neural TTS Draft:** On macOS, tap system voices or optional local offline **Kokoro-82M / Piper ONNX** voice packs (user-downloaded on demand outside the `< 35 MiB` core installer to honor R-05!) to preview narrated pacing in 2 seconds with exact phoneme/word timestamps—works 100% inside `airgapped_local_only`!
   - **Import Studio Voiceover + Forced Alignment:** Drop a `.wav`/`.m4a` recording; local Whisper-tiny / forced aligner computes word-level `WordTimestamp[]` automatically.
2. **Synchronized Kinetic Captions in `hudPainter.ts`:**
   - Replace uniform character typing with **Active-Word Highlight & Emphasis Pop**: the active spoken word illuminates in accent color (`#DE7454` on Obsidian / `#C85A3A` on Paper), key biological terms (`p < 10⁻⁴`, `CRISPRi`, `EGFR`, `3.2×`) automatically receive `emphasis: true` subtle micro-scale highlights, and every line respects `safeMarginsPx` (especially `reel-9x16` `[180, 144, 320, 72]`) with zero card jitter!
3. **FFmpeg Audio Muxing (`apps/desktop/src-tauri/src/motion_export.rs`):**
   - Replace hardcoded `-an` when `audio_tracks` are non-empty: render a deterministic mixed 48 kHz stereo PCM/WAV temp track (applying fades + voice ducking + `-14 LUFS` gain in pure Rust!) and pass `-i <mixed_audio.wav> -c:a aac -b:a 192k -shortest` for MP4 (or `libopus` for WebM). Also export companion `.srt` / `.vtt` accessibility caption sidecars automatically!

---

### 2.2 Smart Auto-Camera Choreography (Ken Burns + Spotlight Depth-of-Field)

Currently, `evaluateCamera` (`apps/web/src/motion/evaluator.ts:340`) eases between static `[cx, cy, zoom]` stops and holds completely frozen during a 4-second beat, while spotlights dim non-target nodes via flat opacity (`dimFactor`). Adding subtle cinema physics makes scientific figures feel alive without ever distracting from the data.

#### Innovations
1. **Continuous Ken Burns Drift & Subtle Micro-Parallax (`CameraBehavior` on `MotionBeat`):**
   - During a beat hold (`[startS + transDur, endS]`), apply an imperceptible, smooth continuous camera drift (`kenBurns: { panMmPerSec: [dx, dy], zoomRate: 1.04 }`, e.g., slow 3–5% push-in toward the focal binding pocket or slow pan along a horizontal pathway).
   - **Scientific Integrity Lock:** Micro-parallax is strictly disabled on quantitative calibrated panels (`LinkedPanelNode`, `ScaleBarNode`, `MicroplateNode`) so axis alignment and scale bars NEVER distort or drift relative to their imagery!
2. **Optical Spotlight Depth-of-Field (Rack Focus):**
   - Upgrade `MotionSpotlight` (`motion.rs:170`) with optional `blurPx: Option<f64>` (`0.0..=12.0`, default `0.0` for backwards compatibility, `3.5` for cinematic preset) and `desaturate: Option<f64>` (`0.0..=0.8`).
   - In `CanvasRenderer.ts`, split the display list into **two compositing passes** whenever `activeSpots` includes `blurPx > 0`:
     1. Paint dimmed non-spotlighted nodes to an offscreen buffer with `ctx.filter = blur(blurPx * s)` + gentle desaturation.
     2. Paint focused spotlighted nodes + their terracotta/cyan focus brackets + crisp captions directly on top at 100% razor-sharp vector clarity!
   - When camera racks focus from Panel A → Panel B, the blur smoothly cross-fades across the 0.6s transition—creating instant **macro-microscopy optical depth** that guides the viewer's eye effortlessly on a phone screen.
3. **AI-Free + Copilot Saliency Auto-Director (`apps/web/src/motion/recipes.ts`):**
   - Add a 5th recipe: **`cinematic-abstract`** combining topological DAG order (from `buildPathwayRecipe`) + panel hierarchy (from `buildPanelsRecipe`) + automatic focal-point framing using `worldBounds` visual density, generating establishing overview → Ken Burns push-ins with 3.5px rack-focus DoF → full-plate finale automatically.

---

### 2.3 Physics-Driven Biological Motion Curves (Unlocking `figsmith-bio`'s Parametric Superpower!)

This is FigSmith's **unfair moat** that neither Figma, After Effects, nor BioRender can replicate. Look at `crates/figsmith-bio/src/`:
- `membrane.rs` already computes exact curvature-adaptive lipid bilayers along cubic `Spine`s with `tail_sway`, `DockInterval` exclusion carving, and `ReceptorTransform`.
- `nucleic.rs` already computes 130° major/minor groove B-DNA along arbitrary `Spine`s with `phase0` rotation, `depth_swaps`, and `RnaHairpin` / `build_ssrna_along`.
- `spine.rs` already gives `frame_at(s)` with sub-`1e-4 px` arc-length parameterization, unit tangent, unit normal, and signed curvature!

Right now, `displayList.ts:832-852` treats membranes and DNA as frozen static geometry during animation. By adding **5 domain-native `BioMotionAction` variants** (evaluated deterministically in `figsmith-bio` / WASM `figsmith-wasm` at time `t`), FigSmith becomes a **vector biophysical animation engine**:

| Biological Motion Primitive | Schema Parameters (`MotionAction` extension) | Exact Mathematical / `figsmith-bio` Engine Hook | Visual Payoff |
|---|---|---|---|
| **1. `membrane_undulate`** (Fluid Mosaic & Thermal Ripple) | `waveAmplitudeMm`, `wavelengthMm`, `frequencyHz`, `tailThermalHz`, `lateralDriftMmPerS` | Perturbs `Spine` control points smoothly by `A·sin(2πs/λ - ωt)·N(s)` (respecting `seamlessLoop` integer cycles!), shifts `unit_hash` tail sway phase by `sin(phase + 2πf·t)`, and slides non-docked lipid lattice offsets `u += v·t` smoothly around `Exclusions` while **rigidly carrying docked receptors** via live `receptor_transform(spine(t), dock, r)`! | Membranes actually breathe like living lipid bilayers—not dead grey cartoons! |
| **2. `vesicle_bud`** (Endocytosis / Exocytosis Morph) | `budCenterS`, `neckWidthMm`, `lumenRadiusMm`, `startS`, `durationS`, `pinchOff: bool` | Parameterizes a smooth 1D bump deformation on `Spine` transitioning from flat bilayer (`p=0`) → clathrin-coated Ω-pit (`p=0.55`) → constricted dynamin neck (`p=0.85`, safely guarded by `membrane.rs:195` concave cusp guard `h_eff = min(h, 0.82/|kappa|)`) → detached closed circular `Spine::circle` vesicle (`p=1.0`) + healed parent bilayer! | 1-click endocytosis/exocytosis animation that normally takes 3 days in Cinema 4D! |
| **3. `ligand_dock`** (Conformational Binding Physics) | `targetNodeId`, `targetPort`, `approachArcMm`, `brownianJitterMm`, `springStiffness`, `conformationalTiltDeg` | Approaching ligand follows damped Langevin-like biased trajectory (subtle deterministic high-frequency curl noise decaying as distance `d → 0`), snaps into `targetPort` with critically-damped harmonic spring settling, and triggers an optional coupled `conformationalTiltDeg` / `scaleX` squeeze + subtle ATP/binding glow halo on the receptor! | Instantly communicates affinity, docking kinetics, and allosteric activation. |
| **4. `translocate_along_spine`** (Polymerase / Ribosome / Kinesin Walking) | `spineNodeId` (DNA, membrane, or connector), `fromT`, `toT`, `stepHz` (discrete catalytic ratchet vs smooth glide), `orientToTangent: bool`, `normalOffsetMm` | Queries `spine.frame_at(s(t))` directly (`spine.rs:254`)! Adds optional molecular-motor **stepping ratchet curve** (`u + 0.08·sin(2π·steps·u)`) so RNA Pol II or Kinesin visibly "walks" along microtubules/DNA while staying perfectly tangent-locked! | Zero hand-keyframing of curved paths—drag the DNA spline later and the polymerase automatically follows the new curve! |
| **5. `dna_transcribe_bubble`** (Helix Unwinding + Nascent mRNA Extrusion) | `dnaNodeId`, `bubbleCenterT(t)`, `bubbleWidthMm`, `twistRateRadPerS`, `nascentRnaNodeId?` | Modifies `build_bdna` (`nucleic.rs:212`) locally around `s_bubble`: smoothly separates strand 1 & 2 to `±(A + Δ_bubble)` with Gaussian window `exp(-((s-s_b)/σ)²)`, breaks H-bond rungs inside the bubble, rotates `DnaParams.phase0` upstream/downstream for supercoiling relief, and simultaneously grows an attached `build_ssrna_along` / `RnaHairpin` tail out of the polymerase exit channel! | Literally jaw-dropping on X/Bluesky—a single declarative JSON action produces textbook molecular cinema! |

#### Performance & Purity Guarantee
- Keep `figsmith-bio` evaluation inside `crates/figsmith-wasm` (already compiled to WASM!) with a small frame-quantized cache (at 30/60 fps) so scrubbing a 15-second vesicle budding animation stays locked at **60 fps** in Web Studio and renders bit-identically in offline export.
- All 5 bio-motion actions preserve **100% static base artwork immutability**: pausing/disabling Motion returns the exact static print figure for Nature/Science PDF export!

---

### 2.4 Interactive HTML5 / WebGL Embeddable Figures (Preprints, Blogs & Incubation Time)

PDF and MP4 freeze science into passive media. Imagine every FigSmith figure exporting a **self-contained, zero-CDN, single-file `<figsmith-figure>` interactive HTML5 bundle** (`< 150 KB` gzipped for vector figures!) that embeds effortlessly into:
- **Incubation Time** (`IncubationTime/packages/render`—already uses zero-CDN HTML5 interactive previews + Tap-to-Verify JATS evidence anchors!)
- **Quarto / Distill / Jupyter Book / Substack / Lab Websites / GitHub Pages**
- **bioRxiv / eLife Executable Research Articles & Supplementary Interactive Figures**

#### Capabilities Inside the Zero-CDN Embed Bundle (`figsmith-embed.v1.html` / `<figsmith-figure>`)
1. **Interactive Scrollytelling & Beat Stepper:** Readers scroll through the page (or click `01 → 02 → 03` beat pills / scrub the timeline bar) and the camera smoothly flies across panels with rack-focus spotlights and synchronized captions—powered by the exact same pure-TS `compileMotionPlan` + `evaluateMotion` + `CanvasRenderer` / WebGL2 instanced renderer!
2. **Tap-to-Verify Scientific Provenance (Incubation Time Native Interop):**
   - Clicking any annotated node, arrow, or panel opens a crisp popover showing:
     - Verified paper quote & Unicode span anchor (`PaperEvidenceGraph` / Incubation Time DEG format)
     - BioSuite source metadata (e.g., *"Generated by SigCurve v1.x · IC50 = 42.3 nM · n = 6 biological replicates · SHA-256 verified"*)
     - Interactive raw data mini-tooltip (hovering a `MicroplateNode` well displays exact concentration & readout!).
3. **Reader Accessibility Bar (Built-in):**
   - Live **Colorblind Mode Toggle** (Okabe-Ito / Deuteranopia / Protanopia / High-Contrast Monochrome) right in the embed corner!
   - Live **Editorial Matte ↔ Studio 3D** theme toggle + Light/Dark mode auto-matching host blog CSS (`prefers-color-scheme`).
   - Built-in non-ellipsized **CC BY 4.0 TASL Attribution Drawer** (passes Incubation Time `SOC-006` automatically!).
4. **Zero-Dependency, Strict CSP Safety:** Zero external scripts, zero CDN font fetches (subsetted Arimo + STIX Two Math WOFF2 inlined or clean system fallback), strict SVG sanitization, `<iframe sandbox="allow-scripts">` compatible.

---

### 2.5 1-Click Keynote & PowerPoint Native Animated Slide Export (Real Per-Object Builds!)

**The Universal Scientist Pain Point:** Every PI and postdoc builds a gorgeous multi-step pathway or 4-panel figure, then spends 45 agonizing minutes before a Gordon Conference or lab meeting **re-exporting 6 cropped PNGs** or **re-drawing ugly PowerPoint rectangles to cover panels** just so they can click through Panel A → Panel B → Panel C during their talk.

Currently, `crates/figsmith-export/src/pptx.rs` and `apps/web/src/interop/universalExport.ts:146` export **one flattened `<p:pic>`** (single `<a16:svgBlip>` + PNG fallback). Motion Studio 2.0 turns FigSmith's scene graph + `Motion` timeline into **genuine native presentation builds**:

#### A. Native Animated PowerPoint (`.pptx`) Compiler (`crates/figsmith-export/src/pptx_animated.rs`)
1. **Per-Object Decomposed Slide Tree (`<p:spTree>`):**
   - Instead of flattening the entire figure into `image1.svg`, compile each animated node/group (and each static background layer) into its **own positioned OOXML slide object** in exact z-order:
     - **Icons & parametric bio-nodes** → individual `<p:pic>` elements with crisp `<a16:svgBlip>` + 300 DPI PNG fallback placed at exact EMU coordinates (`x_emu`, `y_emu`, `cx_emu`, `cy_emu`).
     - **Editable Text Nodes (`SceneNode::Text`)** → genuine native PowerPoint `<p:sp>` text boxes with exact `<a:rPr>` bold/italic/subscript/superscript runs and Arimo/Helvetica sizing—**so the PI can fix a typo 5 minutes before going on stage right inside PowerPoint!**
     - **SBGN Connectors** → individual vector `<p:pic>` / `<p:cxnSp>` shapes so arrows animate independently of boxes.
2. **Real OOXML `<p:timing>` Build Sequences Mapped from `Motion`:**
   - Every `MotionBeat` compiles to a **click-triggered build step** (`nodeType="clickEffect"`)—or optional auto-advance (`afterEffect`) matching beat timing!
   - Map `MotionAction` directly to native PowerPoint animation presets (works identically in PowerPoint macOS/Windows, Keynote import, AND Google Slides!):
     - `fade_in` → Entrance **Fade** (`presetID="10"`, `presetClass="entr"`)
     - `reveal` / `clip_reveal` / `draw_connector` → Entrance **Wipe** (`presetID="22"`, direction matched to connector tangent vector `from → to`!)
     - `scale_pop` → Entrance **Zoom / Grow & Turn** (`presetID="23"`)
     - `slide_in` → Entrance **Fly In** (`presetID="2"`, direction from `offset_mm`)
     - `move_to` → Native OOXML **Motion Path (`<p:animMotion>`)** encoding the exact quadratic Bézier arc (`path="M 0 0 Q ... ..."` in normalized slide coords)!
     - `pulse_highlight` → Emphasis **Pulse** (`presetID="26"`, `presetClass="emph"`)
     - `fade_out` → Exit **Fade** (`presetID="10"`, `presetClass="exit"`)
   - **Camera Zoom Beats → Multi-Slide Morph Deck Mode:** For `TalkSlide16x9` timelines with camera zooms (`zoom > 1.05`), offer **"PowerPoint Morph / Keynote Magic Move Deck"**: emit 1 slide per `MotionBeat` with the exact same object IDs scaled & repositioned to each beat's `visibleBoxMm` + `<p159:morph/>` slide transition (which Keynote imports directly as **Magic Move**!).
   - **Auto Speaker Notes:** Populate each slide's `notesSlideN.xml` with that beat's `title`, `caption`, `narration_script`, and full CC-BY attribution credits!

#### B. Native Apple Keynote (`.key`) 1-Click Bridge on macOS Desktop
- On macOS Desktop (`apps/desktop/src-tauri/src/macos.rs`), in addition to opening the Morph-compatible `.pptx` directly in Keynote:
  - Offer a 1-click **"Send to Keynote (Native Magic Move)"** action that generates the `.pptx` with Morph metadata + optional deterministic JXA/AppleScript slide-build hydration (zero private binary reverse-engineering, 100% Apple-supported automation) that applies native **Magic Move** transitions between beat slides and sets native Keynote dark/light canvas themes automatically!

---

## 3. Zero-Friction BYO-AI & Local Privacy Experience

FigSmith's **$0 extra AI fees + 3-Tier Air-Gapped Privacy Shield** is a massive competitive wedge in pharma, biotech, clinical hospitals, and academic labs that cannot upload unpublished patient/compound data to SaaS AI tools like BioRender AI. Right now, however, local models are second-class citizens in `copilot.rs`. Let's make **local & air-gapped AI feel as effortless and reliable as Claude/Codex**.

### 3.1 Making Local Ollama & Apple Silicon MLX Tool-Calling Work Reliably in Air-Gapped Labs

#### Root-Cause Diagnosis from Current Source (`apps/desktop/src-tauri/src/copilot.rs`)
Inspecting `copilot.rs:3171-3200` and `copilot.rs:3718-3870` reveals **three concrete reasons** local Ollama fails today:
1. `run_ollama_http_chat_streaming` sends `POST /api/chat` **without a `"tools"` array**—so Ollama can ONLY chat as text and can never invoke FigSmith's 35 MCP tools directly from the Desktop drawer!
2. Animate mode explicitly hard-blocks Ollama (`copilot.rs:3718`).
3. Sending all 35 closed-schema MCP tools (~11k tokens with complex `oneOf` unions like `update_node.change`) overwhelms 7B–14B local models, causing hallucinated parameter names, stale `rev` numbers, or infinite retry loops.
4. No first-class support for **Apple Silicon `mlx-lm.server` / `llama-server` / LM Studio** OpenAI-compatible loopback endpoints (`127.0.0.1`), even though MLX runs 2–3× faster than Ollama on M3/M4/M5 Macs!

#### Architecture: Native Rust `LocalToolAgentLoop` + Smart Schema Distillation
Build a zero-dependency pure-Rust local agentic loop right inside `apps/desktop/src-tauri/src/local_agent.rs` talking strictly to verified loopback (`127.0.0.1` / `::1`) endpoints:

1. **Unified Loopback Local Providers (`CopilotProvider` extension):**
   - **`ollama`** (`http://127.0.0.1:11434/api/chat` with native `"tools"` + streaming `"thinking"` + `"tool_calls"`).
   - **`local_openai`** (auto-detects local **MLX (`mlx_lm.server` / `mlx_vlm.server`)**, **LM Studio (`:1234`)**, and **`llama-server` (`:8080`)** on `127.0.0.1` via `/v1/models`, using `/v1/chat/completions` with `tools` + `tool_choice: "auto"`). All strictly loopback-pinned (`sock.ip().is_loopback()`—zero cloud exfiltration possible under R-18!).
2. **Intent-Routed Micro-Toolsets (The Secret to 95%+ Local Tool Reliability!):**
   - Never dump all 35 tools into a 7B–14B local model! Before turn 1, a fast deterministic Rust router classifies the prompt + mode into a **6-to-8-tool Micro-Profile** (~1.8k tokens total instead of 11k!):
     - *Draft New Pathway / Workflow / Plate* → `search_icons`, `list_journal_presets`, `compose_pathway_scaffold` / `compose_workflow_timeline` / `compose_manuscript_plate`, `run_reviewer_audit`, `apply_audit_fixes` (macros compute ALL coordinates in Rust—local LLMs never fail at spatial math!).
     - *Spatial Edit / Polish* → `get_scene_summary`, `search_icons`, `place_icon`, `add_text_label`, `connect_nodes`, `update_node`, `delete_nodes`, `run_reviewer_audit`.
     - *Animate Mode* → the exact 7 `ANIMATE_MODE_MCP_TOOLS` (finally unlocking Ollama & MLX in Animate mode!).
3. **Auto-Rev Injection & Self-Healing Tool Dispatch:**
   - **Auto-Inject `documentId` and current `rev`:** Local models constantly forget to increment `rev` after each write! In `LocalToolAgentLoop`, strip `rev` from the simplified local tool schema and inject the live shadow branch's `rev` automatically in Rust—eliminating 100% of `REVISION_CONFLICT` errors!
   - **Schema Flattening + Coercion:** Replace deeply nested `oneOf` inputs (e.g., `add_text_label.runs` or `update_node.change`) with flat convenience shims (`text: string`, `xMm`, `yMm`, `fontPt`) in the local tool adapter, translating them cleanly into strict canonical MCP calls before invoking `FigSmithMcpServer`.
   - **Deterministic Micro-Repair on Unknown Args:** When a local model emits a misspelled key, catch `registry::Violation { unknown_key, did_you_mean }` (`registry.rs:212`): if `did_you_mean.len() == 1` with edit distance 1 (e.g., `icon_id` → `iconId`), auto-repair transparently in Rust; otherwise feed a crisp 1-line typed error back to the local model (bounded to max 2 retries per tool call, max 12 tool turns per run).
   - **JSON-Fence Fallback for Non-Tool Models (e.g., DeepSeek-R1 distilled):** If a local model lacks native Ollama `tool_calls` support, enable a grammar-guided / fenced ` ```figsmith-tool ` parser that executes validated semantic macro requests safely.
4. **Air-Gapped Clinical/Pharma Compliance Pack:**
   - Add a **1-Click "Air-Gap Readiness Check"** pill inside `PersonalAiDrawer` verifying: (a) `PrivacyTier::AirgappedLocalOnly` locked, (b) `0` outbound sockets allowed, (c) local loopback model benchmarked on a 2-second synthetic `list_journal_presets` tool-calling probe ("`qwen3:14b` · Tool Calling: Verified ✓ · 48 tok/s"), and (d) signed `privacy-audit.jsonl` export for institutional IRB / InfoSec sign-off.

---

### 3.2 Domain Prompt Library & Scientific Recipes

Scientists rarely want a blank prompt box; they want **domain-exact starting points** calibrated to journal conventions and biological rigor.

#### UX & Architecture (`apps/web/src/ui/PromptRecipeLibrary.tsx` + `skills/recipes/*.toml`)
- **Curated, Versioned Recipe Shelf** accessible via `/` slash autocomplete in `PersonalAiDrawer` AND via a clean category strip above the prompt box (when thread is empty or on `/` trigger):
  - **Molecular & Cell Biology:** `/pathway-rtk` (RTK/MAPK/PI3K membrane cascade), `/crispr-screen` (pooled CRISPRi/a library → selection → NGS workflow), `/vesicle-trafficking` (endocytosis/lysosome cycle), `/transcription` (enhancer looping + Pol II initiation).
  - **Clinical & Translational:** `/consort-trial` (CONSORT flow diagram with `n` tracking), `/km-biomarker-plate` (multi-panel patient cohort + linked SigCurve/FlowCyto panels), `/drug-moa` (mechanism of action + IC50 dose-response).
  - **Single-Cell & Spatial Omics:** `/scrna-pipeline` (tissue dissociation → 10x capture → UMAP + cell-cell communication), `/spatial-niches` (H&E + spatial transcriptomics + ligand-receptor inset).
  - **Journal Polish & Reviewers:** `/nature-1col-tighten` (refit to 89 mm single column, ≥7 pt Arimo, Okabe-Ito CVD pass), `/reviewer2-rebuttal` (audit + highlight all changes vs previous revision for rebuttal letter), `/graphical-abstract` (3-act Cell/Elsevier abstract).
  - **Motion & Talks:** `/tweet-thread-15s`, `/keynote-magic-move`, `/video-abstract-30s` (with auto-script + narration timing).
- **Parameterized Slot Chips:** Selecting `/crispr-screen` inserts structured pill slots (`[Perturbation: CRISPRi] [Cell type: Jurkat T cells] [Readout: FACS + NGS] [Target: Nature 2-col]`) so scientists fill 3 facts in 5 seconds instead of writing 2 paragraphs.
- **Lab-Local Custom Recipes (`.figsmith/recipes/`):** Labs can save their own house-style recipes (e.g., *"Vickovic Lab Spatial Transcriptomics Plate — Okabe-Ito + 183mm Nature 2-col + Scale Bars"*) and share them via Git right inside their manuscript repo—zero cloud account required.

---

### 3.3 Session Branching & Forking ("Git for Scientific Figures")

When iterating on a high-stakes Nature cover or Figure 1, scientists constantly explore competing directions: *"What if we try a vertical 1-column layout?"*, *"What if we switch to Cell Vibrant vs Okabe-Ito?"*, *"What if we test a 20s narrated abstract vs an 8s looping tweet?"* Today, linear undo (`DocStore`) destroys branch A the moment you undo and try branch B.

#### Architecture: Content-Addressed Figure DAG (`FigureVersionGraph`)
1. **Unified Snapshot Nodes (`crates/figsmith-core/src/history.rs` + `apps/web/src/state/branchStore.ts`):**
   - Every Copilot turn commit, manual milestone, or explicit **"Fork Branch"** creates a lightweight content-addressed node:
     ```ts
     export type FigureCommit = {
       id: string;                 // short SHA-256 of canonical doc + motion + parentId
       parentId: string | null;
       branchName: string;         // e.g. "main", "nature-1col-try", "dark-keynote"
       label: string;              // auto-titled from Copilot prompt or user note
       docCanonicalJson: string;   // deduplicated via structural sharing / zstd in .figsmithz
       threadSnapshotId: string;   // linked CopilotThreadState at this exact fork!
       auditSummary: { errors: number; warnings: number; target: Target };
       createdAt: number;
     };
     ```
   - **Zero schema breakage for static `.figsmith`:** Active `main` HEAD remains byte-identical canonical `FigSmithDocV1`; the DAG lives cleanly in `.figsmithz` (`history/graph.json` + delta blobs) or local workspace cache (`.figsmith/branches/<docId>/`), so journal submission exports stay 100% pure.
2. **Fork from Any Copilot Turn:**
   - Every turn bubble in `PersonalAiDrawer.tsx` gains a subtle **`Fork from here`** icon. Clicking it creates a new branch (`main → try-dark-theme`), switches the active canvas + Copilot thread cleanly to that fork, and lets you test a different model (e.g., hand off Branch B to Codex GPT-6.3 Astra while keeping Branch A on Claude Sonnet 5.5!).
3. **2×2 Visual Contact Sheet & Cherry-Pick Merge:**
   - Press `Cmd/Ctrl+Shift+B` to open the **Branch Contact Sheet**: renders crisp live thumbnails of up to 4 branches side-by-side with their Reviewer #2 badges (`0 err · 89 mm` vs `0 err · 183 mm`).
   - **Selective Cherry-Pick:** Love the color theme from Branch B and the Panel C pathway from Branch C, while keeping Branch A's grid? Click **"Cherry-pick into `main`"** and pick `[x] Panel C nodes`, `[x] Motion timeline`, or `[ ] Palette`—merged cleanly via the exact same Ghost Visual Diff UI from §1.2!

---

## 4. Top 5 Killer Workflows That Will Make Scientists Share FigSmith on X/Bluesky & Adopt It Daily

These five end-to-end workflows are engineered specifically for **immediate "Wait—HOW did you make that?!" virality** on Science X/Bluesky and daily stickiness in real labs:

### Workflow 1: "bioRxiv Drop → Animated Paper Launch Thread in 90 Seconds" (The Viral Growth Engine)
- **Trigger:** Scientist publishes a preprint and drops the PDF or `bioRxiv` URL into FigSmith.
- **Magic:**
  1. FigSmith extracts the `PaperEvidenceGraph`, drafts a clean Nature/Cell-grade editable Graphical Abstract with verbatim citation pins, and passes Reviewer #2 Vision Critic (`0 errors`, Okabe-Ito CVD safe).
  2. Scientist clicks **"Launch Motion Studio → Viral Paper Thread (16:9 + 9:16)"**, picks `membrane_undulate` + `dna_transcribe_bubble` or `cinematic-abstract` rack-focus camera choreography, records a 15-second voiceover (or triggers offline neural TTS), and gets word-synced kinetic captions + automatic non-ellipsized CC-BY credit slate.
  3. 1-click export produces: (a) razor-sharp BT.709 H.264 MP4 for X/Bluesky with `-14 LUFS` audio, (b) a vertical 9:16 clip + interactive HTML5 `<figsmith-figure>` embed for their lab blog / Incubation Time, and (c) the print-ready PDF/SVG graphical abstract for the journal submission.
- **Why it goes viral:** Every post carries a tiny tasteful *"Assembled with FigSmith · Open BioSuite"* credit slate and looks like a $5,000 Nature Video custom agency animation—made by a grad student in 90 seconds at `$0` extra cost.

### Workflow 2: "Lasso-to-Mechanistic-Edit with Ghost PR Review" (Daily Habit Builder)
- **Trigger:** Mid-drafting Figure 1, the PI says *"Add PI3K/AKT downstream of the receptor and show mTORC1 inhibition by rapamycin, without touching panels B–D."*
- **Magic:**
  1. Scientist lassos the empty cytosol below the docked receptor (`L`), leaving `Lock outside region` on, and types *"Add PI3K → PIP3 → AKT (+P) → mTORC1 with rapamycin ⊣ inhibition"*.
  2. Copilot runs in a shadow branch, invokes verified catalog icons + SBGN connectors, runs Reviewer #2 Vision Critic to verify zero label overlaps and clean phosphorylation `+P` placement, and paints a live **Ghost Visual Diff** right inside the lasso.
  3. Scientist swipes Before/After, rejects one redundant text box with a single click, accepts the rest in one atomic commit, and never loses a single hand-tuned coordinate elsewhere on the page.

### Workflow 3: "One Figure → Live Conference Talk Deck (Native Animated PPTX + Keynote Magic Move)" (The Conference Trojan Horse)
- **Trigger:** It's 11 PM before a Keystone/Cold Spring Harbor talk. The scientist already finished Figure 2 in FigSmith.
- **Magic:**
  1. Scientist opens Motion Studio, clicks the 1-click `panels` or `pathway` recipe (4 narrative beats: Context → Panel A → Panel B → Mechanism Summary), tweaks beat captions into speaker talking points.
  2. Clicks **Export → Native Animated Slides (`.pptx` / Send to Keynote)**.
  3. Opens Keynote or PowerPoint to find **real editable vector objects, live editable text, click-triggered Wipe/Fade/Motion-Path builds, smooth Magic Move/Morph camera zooms across panels, and auto-populated speaker notes**—zero ugly white cover-up boxes, zero flattened blurry videos!
- **Why it spreads like wildfire:** Every attendee in a 500-person auditorium watches a seamless animated multi-panel biological figure zoom cleanly inside Keynote and asks the speaker at the coffee break *"What software did you make those slides in?!"*

### Workflow 4: "Living Reproducible Manuscript Plate + Interactive Tap-to-Verify Preprint Embed" (BioSuite Ecosystem Lock-In)
- **Trigger:** A lab analyzes flow cytometry in **FlowCyto**, dose-response curves in **SigCurve**, spatial maps in **pStash**, and microscopy in **Pixelogy**, assembling Figure 3 in FigSmith.
- **Magic:**
  1. Copilot runs `compose_manuscript_plate`, binding all four live BioSuite panels with calibrated `ScaleBarNode`s and automatic SHA-256 provenance, passing `FIG-001..015` + `preflight_report` (`osi.preflight/1`).
  2. When a reviewer asks to exclude one outlier mouse and re-run stats, the scientist clicks **`Refresh Linked Panels`**—every plot updates cleanly without breaking annotations or Motion Studio camera beats!
  3. Exporting the **Interactive HTML5 `<figsmith-figure>`** lets readers on the lab's Quarto site or **Incubation Time** click any panel or pathway arrow to inspect the exact underlying assay stats, paper quote, and live CVD simulation.

### Workflow 5: "Air-Gapped Pharma / Clinical Lab Local Copilot + Visual Branch Compare" (Enterprise & Institutional Adoption)
- **Trigger:** A translational oncology team at a hospital or pharma company needs an unpublished mechanism figure for an IND / Nature Medicine draft—cloud AI tools are strictly prohibited by InfoSec.
- **Magic:**
  1. Scientist toggles **R-18 Privacy Shield → Air-Gapped Local Only** (`PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED` verified).
  2. FigSmith auto-detects their local Apple Silicon **MLX (`qwen3-32b`)** or **Ollama** server on `127.0.0.1`, runs the 2-second tool-calling self-test, and routes prompts through the **Micro-Toolset + Macro-First Local Agent Loop**.
  3. Scientist forks 3 layout explorations (`main` Nature 2-col vs `branch-cell-ga` Cell Graphical Abstract vs `branch-okabe` Colorblind Monochrome), compares all three in the **2×2 Branch Contact Sheet**, cherry-picks the best elements into `main`, and exports a signed `privacy-audit.jsonl` receipt alongside the print-ready CMYK TIFF/PDF.

---

## 5. Phased Implementation Roadmap & Architectural Risk Control

To ship this without bloating FigSmith's `< 35 MiB` installer (R-05) or destabilizing the canonical `.figsmith` v1 contract:

| Phase | Deliverables | Exact Codebase Touchpoints | Verification & Risk Gate |
|---|---|---|---|
| **Phase 1: Spatial Trust & Local Tool Parity** *(Highest immediate ROI)* | • Ghost Visual Diff + Shadow `ProposalBranch` + Per-Hunk Accept/Reject<br>• Lasso-to-Prompt + `ScopedRunPolicy`<br>• Native Rust `LocalToolAgentLoop` (Ollama `/api/chat` `tools` + MLX/OpenAI loopback + Micro-Toolset + auto-`rev` injection)<br>• Slash Domain Recipe Library | `apps/desktop/src-tauri/src/{bridge.rs,copilot.rs,local_agent.rs}`<br>`crates/figsmith-core/src/diff.rs`<br>`apps/web/src/ui/{Stage.tsx,SpatialPromptOverlay.tsx,PersonalAiDrawer.tsx,PromptRecipeLibrary.tsx}` | Deterministic unit tests for partial-hunk dependency closure; live loopback Ollama tool-calling integration test in `airgapped_local_only` mode (assert 0 outbound sockets, 0 `REVISION_CONFLICT`). |
| **Phase 2: Presentation & Viral Motion 2.0** *(Maximum viral sharing)* | • Native Animated `.pptx` (`<p:timing>`, per-object `<a16:svgBlip>` + live `<p:sp>` text + Morph/Magic Move multi-slide deck) & macOS Keynote bridge<br>• Audio narration recording + `-14 LUFS` Rust mixer + FFmpeg AAC/Opus muxing + word-synced kinetic captions<br>• Ken Burns drift + 2-pass Spotlight Depth-of-Field blur | `crates/figsmith-export/src/pptx_animated.rs`<br>`crates/figsmith-core/src/motion.rs`<br>`apps/desktop/src-tauri/src/{motion_export.rs,macos.rs}`<br>`apps/web/src/motion/{types.ts,evaluator.ts,hudPainter.ts,exporter.ts}` | Round-trip OOXML schema validation + real open/play smoke test in PowerPoint, Keynote, and LibreOffice Impress; audio/video A/V sync test (`±1 frame`) and CC-BY non-truncation test on 9:16 & 16:9. |
| **Phase 3: Biophysical Motion, Vision Critic & Paper-to-Figure** *(5-year moat)* | • 5 `figsmith-bio` physics motion primitives (`membrane_undulate`, `vesicle_bud`, `ligand_dock`, `translocate_along_spine`, `dna_transcribe_bubble`) via WASM<br>• Built-in Builder ↔ Reviewer #2 Vision Critic 2-round self-repair loop<br>• Paper PDF / bioRxiv URL → `PaperEvidenceGraph` → Citation-Grounded Draft<br>• Zero-CDN Interactive HTML5 `<figsmith-figure>` Embed (Incubation Time DEG interop)<br>• Content-Addressed Figure DAG (`FigureVersionGraph` + 2×2 Contact Sheet + Cherry-Pick) | `crates/figsmith-bio/src/{membrane.rs,nucleic.rs,spine.rs}`<br>`crates/figsmith-wasm/src/display.rs`<br>`apps/web/src/render/displayList.ts`<br>`apps/desktop/src-tauri/src/critic_loop.rs`<br>`apps/web/src/interop/htmlEmbed.ts`<br>`apps/web/src/state/branchStore.ts` | 60 fps WASM benchmark on 15s vesicle budding + DNA transcription; R-18 redaction proof ensuring Vision Critic never leaks pixels under `metrics_only_redaction`; zero-CDN CSP compliance check + Incubation Time `SOC-001..010` QA pass. |

---

## 6. Hard Invariants That Must Never Be Violated

1. **Static Print Figure Purity:** Every new capability (spatial comments, ghost diffs, audio tracks, physics motion curves, citation anchors, branch DAGs) MUST leave canonical print export (SVG/PDF/TIFF/EPS) and `FIG-001..FIG-015` print compliance untouched and byte-deterministic.
2. **R-18 Privacy Shield Monotonicity:** No cloud Vision Critic PNGs under `metrics_only_redaction`; zero non-loopback sockets or online bioRxiv fetches under `airgapped_local_only`; all local Ollama/MLX endpoints strictly validated `ip().is_loopback()`.
3. **Zero Paid API Lock-In & R-05 Installer Cap:** Every AI feature runs on the scientist's existing CLI subscriptions or local loopback models (`$0` FigSmith API margin); optional offline TTS/alignment voice packs download only on explicit user opt-in outside the `< 35 MiB` core installer.
4. **Scientific Integrity Over Flash:** No invented doses, statistics, or pathway directions; every Paper-to-Figure claim binds to an explicit `EvidenceSpan` or flags `[Author Verify]`; calibrated `LinkedPanelNode`s and `ScaleBarNode`s remain optically undistorted during motion choreography.
