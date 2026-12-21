// Interactive Field Guide content, Illustrator transition cheatsheet, and search helpers.
// Chapter IDs are stable slugs matched by RichTooltip's `guideSection` links.

export type GuideChapterId =
  | "quickstart"
  | "vector-editing"
  | "bio-primitives"
  | "styles-licenses"
  | "illustrator-interop"
  | "data-formats"
  | "byo-ai"
  | "motion-studio"
  | "reviewer-export";

export type GuideActionId =
  | "new-blank"
  | "open-lnp-motion"
  | "activate-pen"
  | "activate-membrane"
  | "open-export-hub"
  | "open-copilot"
  | "open-reviewer"
  | "toggle-rulers"
  | "import-file";

export type GuideIllustrationKind =
  | "quickstart-plate"
  | "vector-bezier"
  | "bio-primitives"
  | "styles-cc0"
  | "illustrator-roundtrip"
  | "data-format-hub"
  | "byo-ai-privacy"
  | "motion-beats"
  | "reviewer-export";

export interface GuideActionDescriptor {
  label: string;
  actionId: GuideActionId;
}

export interface GuideSnippet {
  label: string;
  code: string;
}

export interface GuideStep {
  title: string;
  body: string;
  shortcuts?: string[];
  snippet?: GuideSnippet;
}

export interface GuideShortcutPill {
  keys: string;
  label: string;
}

export interface GuideChapter {
  id: GuideChapterId;
  number: string;
  shortTitle: string;
  title: string;
  subtitle: string;
  readTimeMin: number;
  tags: string[];
  illustrationKind: GuideIllustrationKind;
  steps: GuideStep[];
  proTips: string[];
  shortcuts: GuideShortcutPill[];
  action: GuideActionDescriptor;
  secondaryAction?: GuideActionDescriptor;
}

export type IllustratorRowCategory = "tools" | "arrange" | "pathfinder" | "interop";

export interface IllustratorMappingRow {
  id: string;
  category: IllustratorRowCategory;
  illustratorShortcut: string;
  illustratorFeature: string;
  figsmithShortcut: string;
  figsmithFeature: string;
  notes: string;
}

export interface ShortcutItem {
  keys: string;
  label: string;
  context?: string;
}

export interface ShortcutGroup {
  id: string;
  title: string;
  items: ShortcutItem[];
}

export const GUIDE_CHAPTER_IDS: readonly GuideChapterId[] = [
  "quickstart",
  "vector-editing",
  "bio-primitives",
  "styles-licenses",
  "illustrator-interop",
  "data-formats",
  "byo-ai",
  "motion-studio",
  "reviewer-export",
] as const;

export const GUIDE_CHAPTERS: readonly GuideChapter[] = [
  {
    id: "quickstart",
    number: "01",
    shortTitle: "3-Minute Quickstart",
    title: "Your First Nature/Cell Figure in 3 Minutes",
    subtitle:
      "Start at exact journal millimeter dimensions, lay out lettered panels, drop verified illustrations, and finish with a print-ready audit.",
    readTimeMin: 3,
    tags: [
      "quickstart",
      "nature",
      "cell",
      "science",
      "plate",
      "template",
      "panels",
      "getting started",
      "beginner",
      "mm",
    ],
    illustrationKind: "quickstart-plate",
    steps: [
      {
        title: "Pick a journal preset or starter plate",
        body: "Start from Home or press ⌘N to open an artboard locked to real physical dimensions—such as Nature 2-column (183 mm), Cell 2-column (174 mm), or Science 1-column (57 mm). Every font size and stroke width is measured at true print scale from minute one.",
        shortcuts: ["⌘N", "⌘K"],
      },
      {
        title: "Lay out lettered panel frames",
        body: "Press F to draw panel frames or open Build Journal Figure Plate from ⌘K to auto-grid rows and columns with consistent gutters and journal-matched panel letters (bold lowercase a, b, c for Nature; uppercase A, B, C for Science and Cell).",
        shortcuts: ["F", "⌘K"],
      },
      {
        title: "Insert illustrations, plots, or parametric biology",
        body: "Press ⌘I to search 57,020 curated scientific & chemical icons, drag CSV/TIFF/SVG data straight onto the artboard, or sketch lipid bilayers (M) and B-DNA helices (D). Objects magnetically snap to edges, centers, and equal gaps.",
        shortcuts: ["⌘I", "M", "D"],
      },
      {
        title: "Check Reviewer #2 and export",
        body: "Press ⌘⇧R to run the 15-rule journal preflight (font floor, 300/600 DPI, colorblind separation, overlaps, credits), apply one-click safe auto-fixes, and export Type-42 PDF, EPS, PPTX, or PLOS TIFF.",
        shortcuts: ["⌘⇧R", "⌘⇧E"],
      },
    ],
    proTips: [
      "Switch between Dark Studio and Light Print chrome anytime—chrome theme never alters your artboard paper color or exported pixels.",
      "Press ⌘1 to inspect your figure at true 100% physical print size before submitting; if a 6 pt label feels cramped at 100%, reviewers will notice too.",
    ],
    shortcuts: [
      { keys: "⌘N", label: "New blank figure" },
      { keys: "⌘K", label: "Command palette" },
      { keys: "F", label: "Panel frame tool" },
      { keys: "⌘I", label: "Search illustrations" },
      { keys: "⌘⇧R", label: "Reviewer #2 preflight" },
    ],
    action: {
      label: "New blank journal plate",
      actionId: "new-blank",
    },
  },
  {
    id: "vector-editing",
    number: "02",
    shortTitle: "Vector Editing",
    title: "Illustrator-Grade Vector Editing (Pen, Bézier Anchors, Pathfinder, Eyedropper, Rulers)",
    subtitle:
      "Draw custom scientific schematics directly in millimeters with cubic Bézier anchors, boolean Pathfinder operations, style sampling, and snap-to-guide rulers.",
    readTimeMin: 4,
    tags: [
      "vector",
      "pen",
      "bezier",
      "anchors",
      "direct selection",
      "pathfinder",
      "boolean",
      "unite",
      "subtract",
      "eyedropper",
      "rulers",
      "guides",
      "shapes",
      "handles",
      "break apart",
      "expand",
      "release compound path",
      "embed",
      "flatten",
    ],
    illustrationKind: "vector-bezier",
    steps: [
      {
        title: "Draw crisp paths with Pen (P) & Pencil/Brush (B)",
        body: "Select Pen (P) to click corner vertices or click-and-drag smooth cubic Bézier handles. Press Enter to finish an open path or click the first anchor to close it. Use B for freehand sketches that auto-simplify into clean cubic curves.",
        shortcuts: ["P", "B", "Enter"],
      },
      {
        title: "Refine curves with Direct Selection (A)",
        body: "Press A to select individual PathAnchors, drag symmetric or broken handles, convert corner points to smooth curves, add or delete anchors, and toggle end markers (arrow, T-bar, circle, diamond) or dash patterns.",
        shortcuts: ["A", "V"],
      },
      {
        title: "Combine shapes with Pathfinder & Transform controls",
        body: "Draw primitives with R (Rectangle), O (Ellipse), or polygon/star tools, select two or more closed paths, and run Pathfinder Unite, Subtract, Intersect, or Exclude. Flip horizontally/vertically or set exact X, Y, W, H, and rotation in mm.",
        shortcuts: ["R", "O", "⌘G", "⌘⇧G"],
      },
      {
        title: "Sample styles with Eyedropper (I) & align with Rulers (⌘R)",
        body: "Press I to copy fill, stroke color, stroke pt, and dash style from any object onto your selection. Toggle millimeter Rulers with ⌘R and drag horizontal or vertical guides straight off the ruler bar for exact panel alignment.",
        shortcuts: ["I", "⌘R", "⌘D"],
      },
      {
        title: "Break Apart / Expand (⌘⇧B) & Embed Linked Panels",
        body: "Select any icon, lipid bilayer, B-DNA helix, microplate, labware, group, or compound path and press ⌘⇧B (Break Apart / Expand) to decompose it into individual movable, recolorable vector nodes—or use Flatten to drop pieces directly as siblings. For linked panels, choose Embed Image (self-contained .figsmith) or Embed as Editable Vectors (for SVGs). Every expansion and embed undoes cleanly in a single ⌘Z step.",
        shortcuts: ["⌘⇧B", "⌘Z"],
      },
    ],
    proTips: [
      "Hold Shift while dragging a Bézier handle or drawing a line to constrain angles to 45° increments; hold Alt/Option to break handle symmetry for sharp cusps.",
      "Arrow keys nudge by 0.1 mm, Shift+Arrow nudges by 1.0 mm, and Alt+Arrow micro-nudges by 0.01 mm.",
    ],
    shortcuts: [
      { keys: "P", label: "Pen tool" },
      { keys: "A", label: "Direct Selection (anchors)" },
      { keys: "B", label: "Freehand Brush / Pencil" },
      { keys: "I", label: "Eyedropper" },
      { keys: "⌘⇧B", label: "Break Apart / Expand / Release Compound" },
      { keys: "⌘R", label: "Toggle mm Rulers & Guides" },
    ],
    action: {
      label: "Activate Pen tool (P)",
      actionId: "activate-pen",
    },
    secondaryAction: {
      label: "Toggle mm Rulers (⌘R)",
      actionId: "toggle-rulers",
    },
  },
  {
    id: "bio-primitives",
    number: "03",
    shortTitle: "Parametric Biology",
    title: "Parametric Biology (Phospholipid Bilayers, 130° B-DNA, Microplates, SBGN Connectors)",
    subtitle:
      "Replace tedious manual copy-pasting of lipids and base pairs with geometry-aware biological primitives that reflow live as you bend curves.",
    readTimeMin: 4,
    tags: [
      "biology",
      "membrane",
      "phospholipid",
      "bilayer",
      "receptor",
      "dna",
      "b-dna",
      "helix",
      "130",
      "microplate",
      "96-well",
      "384-well",
      "sbgn",
      "connector",
      "pathway",
      "scale bar",
    ],
    illustrationKind: "bio-primitives",
    steps: [
      {
        title: "Sketch phospholipid bilayers & dock receptors (M)",
        body: "Press M to draw open plasma membranes or closed vesicles along a cubic Bézier spine. Adjust thickness (0.5–12 mm), head radius, and tail spacing in the Inspector. Drag any transmembrane icon onto the bilayer to dock it at arc parameter t with an automatic lipid exclusion gap.",
        shortcuts: ["M"],
      },
      {
        title: "Generate anatomically accurate 130° B-DNA helices (D)",
        body: "Press D to draw a double helix rendered with the true 130° major/minor-groove phase offset and 10.5 base pairs per turn. Tune pitch, amplitude, and optional base-pair rungs without losing vector crispness.",
        shortcuts: ["D"],
      },
      {
        title: "Drop 6–384-well microplates & generic labware",
        body: "Insert ANSI/SLAS-proportioned 6, 12, 24, 48, 96, or 384-well microplates with explicit ok, missing, overflow, and undetermined well states—ready for live SigCurve plate bindings—plus fillable tubes, flasks, beakers, and syringes.",
        shortcuts: ["⌘K"],
      },
      {
        title: "Route SBGN pathway connectors (L)",
        body: "Press L (or C) to connect icons via opaque-pixel raycast ports (north, south, east, west, extracellular, membrane_mid, intracellular). Switch semantics cleanly between activation (arrow), inhibition (T-bar), catalysis (open circle), transport (dashed), and binding.",
        shortcuts: ["L", "C"],
      },
    ],
    proTips: [
      "Editing a membrane spine automatically reseats every docked receptor along its curve tangent and updates the exclusion gap—no manual re-rotation needed.",
      "Attach calibrated Scale Bars directly to linked microscopy panels that carry µm/px metadata so Reviewer #2 rule FIG-009 verifies automatically.",
    ],
    shortcuts: [
      { keys: "M", label: "Membrane bilayer brush" },
      { keys: "D", label: "130° B-DNA helix brush" },
      { keys: "L", label: "SBGN pathway connector" },
      { keys: "⌘I", label: "Insert transmembrane receptor" },
    ],
    action: {
      label: "Draw a lipid bilayer (M)",
      actionId: "activate-membrane",
    },
  },
  {
    id: "styles-licenses",
    number: "04",
    shortTitle: "Styles & CC0",
    title: "Editorial Flat vs. Studio 3D & 1-Click CC0 Zero-Attribution",
    subtitle:
      "Switch cohesively between crisp Nature/Cell Editorial flat vectors and depth-shaded Studio 3D artwork, with fail-closed license tracking and zero-attribution filtering.",
    readTimeMin: 3,
    tags: [
      "style",
      "editorial",
      "studio 3d",
      "palette",
      "okabe-ito",
      "colorblind",
      "cvd",
      "cc0",
      "zero-attribution",
      "license",
      "cc-by",
      "credits",
      "servier",
      "niaid",
    ],
    illustrationKind: "styles-cc0",
    steps: [
      {
        title: "Choose Editorial Flat or Studio 3D artwork",
        body: "The bundled 57,020-icon library spans FigSmith Editorial (55,128 clean flat journal vectors across biology, anatomy, biophysics, and 40,000 exact 2D chemical structures, CC0-1.0), FigSmith Studio (depth-shaded 3D scientific objects, CC0-1.0), NIH NIAID BioArt, and Servier Medical Art. Toggle any icon non-destructively between Studio Harmonized and Original Artist Style.",
        shortcuts: ["⌘I"],
      },
      {
        title: "Harmonize palettes with natural-hue protection",
        body: "Apply any of 7 built-in color harmonies—Editorial, Classic, Nature Pastel, Cell Vibrant, Okabe-Ito (CVD-safe), Monochrome, or Dark Presentation. Realistic animals, plants, and anatomical tones automatically preserve natural hues under categorical themes.",
        shortcuts: ["⌘K"],
      },
      {
        title: "Enable 1-Click Zero-Attribution (CC0 / PD Only)",
        body: "Toggle Zero-Attribution mode in the Icons browser (or via ⌘K) to restrict search, templates, paste, and AI insertions strictly to CC0-1.0, PDM-1.0, and verified US-Gov-PD assets—guaranteeing zero license obligations for commercial filings, patents, or press kits.",
      },
      {
        title: "Automatic credits & CC-BY-3.0 safety guardrails",
        body: "Whenever a CC-BY-3.0 or CC-BY-4.0 asset is used, FigSmith tracks deduplicated Figure Legend and Methods credits, embeds XMP dc:rights and <file>.ATTRIBUTION.md, and displays a persistent banner for CC-BY-3.0 placements until credits are reviewed.",
        shortcuts: ["⌘⇧R"],
      },
    ],
    proTips: [
      "Use View → Proof (Protanopia, Deuteranopia, Tritanopia, Grayscale, CMYK estimate) to check visual legibility without altering a single byte of your document.",
      "Fail-closed intake blocks CC-BY-SA, CC-BY-NC, CC-BY-ND, GPL, and trademarked assets before they can ever enter your figure.",
    ],
    shortcuts: [
      { keys: "⌘I", label: "Open illustration library" },
      { keys: "⌘⇧I", label: "Expand full library dialog" },
      { keys: "⌘⇧R", label: "Open Credits & Licenses tab" },
    ],
    action: {
      label: "Review Credits & Licenses",
      actionId: "open-reviewer",
    },
  },
  {
    id: "illustrator-interop",
    number: "05",
    shortTitle: "Illustrator Round-Trip",
    title: "Adobe Illustrator ↔ FigSmith Round-Trip (⌘⇧C Copy, .ai/.svg Import, Layer Parity)",
    subtitle:
      "Move figures effortlessly between FigSmith and Adobe Illustrator, Inkscape, or Affinity at 100.0% physical millimeter scale with named layers and editable text intact.",
    readTimeMin: 4,
    tags: [
      "illustrator",
      "adobe",
      "ai",
      "svg",
      "round-trip",
      "clipboard",
      "copy",
      "paste",
      "layers",
      "72 dpi",
      "inkscape",
      "affinity",
      "keynote",
      "powerpoint",
    ],
    illustrationKind: "illustrator-roundtrip",
    steps: [
      {
        title: "Copy directly to Illustrator with ⌘⇧C",
        body: "Select any objects and press ⌘⇧C (Copy as Editable SVG) to place clean vector SVG on the native clipboard—or ⌘C for macOS lazy PDF + PNG vector paste into Keynote and Pages. FigSmith never dumps raw <svg> XML into plain text.",
        shortcuts: ["⌘⇧C", "⌘C"],
      },
      {
        title: "Exact 72 pt/in millimeter parity (zero DPI drift)",
        body: "Illustrator SVG export writes width='{W}mm' height='{H}mm' with viewBox scaled at 72 pt/in (Adobe Illustrator's exact internal point grid), so a 183 mm Nature 2-column figure opens at exactly 183.00 mm—never scaled by 72/96.",
        shortcuts: ["⌘E"],
      },
      {
        title: "Named layers, live text & round-trip metadata",
        body: "Every FigSmith layer and panel exports as <g id='Layer_...' data-name='...'> (plus inkscape:label for Inkscape) with live Arimo and STIX Two Math <text> elements and compact <metadata id='figsmith-roundtrip'> JSON for lossless re-import.",
      },
      {
        title: "Import .ai or .svg artwork back onto your plate",
        body: "Drag and drop .svg or PDF-compatible .ai files onto the canvas, paste with ⌘V, or choose Import from the toolbar. External vectors are fail-closed sanitized and keep their original artist colors verbatim while docking next to live data panels.",
        shortcuts: ["⌘V", "⌘O"],
      },
    ],
    proTips: [
      "For .ai files, keep 'Create PDF Compatible File' checked in Illustrator's Save dialog so FigSmith can import paths cleanly without requiring Illustrator to be running.",
      "Keep biological data panels live-linked in FigSmith and round-trip only bespoke hand-drawn illustrations through Illustrator so upstream plot updates never require re-exporting your whole figure.",
    ],
    shortcuts: [
      { keys: "⌘⇧C", label: "Copy as Editable SVG (Illustrator)" },
      { keys: "⌘C", label: "Copy Selection (PDF + PNG)" },
      { keys: "⌘E", label: "Export Editable SVG" },
      { keys: "⌘O", label: "Open / Import .ai or .svg" },
    ],
    action: {
      label: "Import .ai or .svg file",
      actionId: "import-file",
    },
    secondaryAction: {
      label: "Toggle mm Rulers (⌘R)",
      actionId: "toggle-rulers",
    },
  },
  {
    id: "data-formats",
    number: "06",
    shortTitle: "Data & Format Hub",
    title: "Data & Format Hub (CSV/TSV Auto-Plots, TIFF Blots, EPS, PPTX, PDF, BioSuite Links)",
    subtitle:
      "Ingest raw experimental tables, high-bit-depth microscopy TIFFs, and live BioSuite links—then deliver every format journals and collaborators ask for.",
    readTimeMin: 4,
    tags: [
      "data",
      "csv",
      "tsv",
      "plot",
      "chart",
      "tiff",
      "western blot",
      "microscopy",
      "eps",
      "pptx",
      "powerpoint",
      "pdf",
      "cmyk",
      "jpeg",
      "biosuite",
      "pstash",
      "flowcyto",
      "sigcurve",
      "pixelogy",
      "import",
      "export",
    ],
    illustrationKind: "data-format-hub",
    steps: [
      {
        title: "Drop CSV or TSV files for instant vector auto-plots",
        body: "Import tabular .csv or .tsv datasets directly onto the canvas to generate crisp, publication-styled editable vector charts (bar, scatter, line, box/violin summaries) in your active journal typography and colorblind-safe palette.",
        shortcuts: ["⌘O"],
      },
      {
        title: "Place TIFF blots & calibrated microscopy panels",
        body: "Drop lossless PNG or TIFF Western blots and fluorescence/brightfield microscopy crops directly into panel frames. Aspect ratio lock prevents unintentional stretching (monitored by FIG-003), and µm/px calibration powers verified scale bars.",
      },
      {
        title: "Live-link upstream BioSuite apps on loopback (:47861)",
        body: "Connect local pStash (:47821 plasmid maps), FlowCyto (:47831 FACS gates), SigCurve (:47841 4PL curves & plate tables), and Pixelogy (:47851 blots & integrity scans). Click Refresh All to pull updated plots into existing frames without losing panel letters or annotations.",
        shortcuts: ["⌘K"],
      },
      {
        title: "Export to every journal & slide format",
        body: "Open the Universal Export Hub to emit Type-42 vector PDF, Illustrator-grade SVG, PostScript EPS, editable PowerPoint PPTX, CMYK JPEG, 300/600-DPI PNG, PLOS-PACE LZW TIFF (<= 10 MB), or portable .figsmithz ZIP bundles.",
        shortcuts: ["⌘⇧E"],
      },
    ],
    proTips: [
      "Use .figsmith (canonical plain-text JSON) for Git version control and code review; use .figsmithz (stored ZIP bundle) when emailing a self-contained figure package to co-authors.",
      "BioSuite refresh follows a deterministic 3-tier cascade (Live Loopback → Local CLI → Verified SHA-256 Cache) and never silently overwrites tampered media.",
    ],
    shortcuts: [
      { keys: "⌘O", label: "Import CSV / TSV / TIFF / SVG / .ai" },
      { keys: "⌘⇧E", label: "Open Export Hub" },
      { keys: "⌘K", label: "Refresh All Linked Panels" },
    ],
    action: {
      label: "Import CSV, TIFF, or SVG",
      actionId: "import-file",
    },
    secondaryAction: {
      label: "Open Export Hub",
      actionId: "open-export-hub",
    },
  },
  {
    id: "byo-ai",
    number: "07",
    shortTitle: "BYO AI & Privacy",
    title: "Bring Your Own AI Subscription (Claude Code, Codex, Gemini, Local Ollama + 3 Privacy Tiers)",
    subtitle:
      "Build or animate figures using the AI CLI subscription you already pay for—at $0 FigSmith AI markup—over 34 closed-schema local MCP tools and strict data-privacy controls.",
    readTimeMin: 3,
    tags: [
      "ai",
      "copilot",
      "byo",
      "claude",
      "claude code",
      "codex",
      "gemini",
      "ollama",
      "local",
      "mcp",
      "privacy",
      "air-gap",
      "redaction",
      "cli",
    ],
    illustrationKind: "byo-ai-privacy",
    steps: [
      {
        title: "Connect your own CLI in one command",
        body: "Press ⌘J to open the Copilot & MCP Hub. FigSmith auto-detects installed Claude Code, OpenAI Codex, Gemini CLI, and local Ollama binaries—or wires external agent hosts to localhost:47861/mcp with one command.",
        shortcuts: ["⌘J"],
        snippet: {
          label: "Register FigSmith MCP across installed AI CLIs",
          code: "npx @figsmith/cli install-agent --host all",
        },
      },
      {
        title: "Choose one of 3 explicit Privacy Tiers",
        body: "1) Open Local Default: full scene access via your chosen CLI. 2) Metrics-Only Redaction: strips unpublished labels/images and sends only structural bounding metrics. 3) Air-Gapped Local Only: blocks all cloud CLIs and restricts execution strictly to local Ollama models.",
      },
      {
        title: "Use Build Figure or Animate Figure mode",
        body: "In Build mode, ask your assistant to lay out a signaling pathway, align a 6-panel plate, or fix Reviewer #2 findings through 28 deterministic static MCP tools. Switch to Animate mode to direct 4-beat Motion Studio scenes via 6 animation MCP tools.",
        shortcuts: ["⌘J"],
      },
      {
        title: "Inspect every mutation with single-step Undo",
        body: "Every AI tool call passes schema validation and records live activity in the Copilot drawer. If a generated layout misses the mark, press ⌘Z to revert cleanly in one step.",
        shortcuts: ["⌘Z"],
      },
    ],
    proTips: [
      "FigSmith runs zero proprietary cloud proxies and charges $0 in AI token markups—your CLI talks directly to your own provider or local Ollama daemon.",
      "Under Air-Gapped Local Only, models like qwen2.5:14b or deepseek-r1:14b run 100% offline for sensitive pre-publication clinical or patent figures.",
    ],
    shortcuts: [
      { keys: "⌘J", label: "Toggle Copilot & MCP Hub" },
      { keys: "⌘Z", label: "Undo AI edit" },
    ],
    action: {
      label: "Open BYO-AI Copilot (⌘J)",
      actionId: "open-copilot",
    },
  },
  {
    id: "motion-studio",
    number: "08",
    shortTitle: "Motion Studio",
    title: "Motion Studio: Paper-Launch & Video Abstract Animations (4 Beats, Offline Recipes, MP4/WebP/GIF)",
    subtitle:
      "Turn any static manuscript figure into a smooth 16-second paper-launch reel, talk slide, or graphical video abstract—without rebuilding a single vector.",
    readTimeMin: 4,
    tags: [
      "motion",
      "animation",
      "video",
      "abstract",
      "timeline",
      "beats",
      "recipes",
      "mp4",
      "webp",
      "gif",
      "lnp",
      "showcase",
      "camera",
      "playback",
    ],
    illustrationKind: "motion-beats",
    steps: [
      {
        title: "Open the Motion Timeline or LNP Showcase",
        body: "Press ⌘⇧M to toggle the collapsible Motion Studio timeline dock—or launch the built-in LNP-mRNA 16-second showcase to experience a complete 4-beat scientific animation immediately.",
        shortcuts: ["⌘⇧M", "Space"],
      },
      {
        title: "Apply an instant Offline Recipe (no AI needed)",
        body: "Pick from 4 deterministic offline recipes: Pathway Walkthrough (sequential stages + arrow draw-on), Panel-by-Panel Reveal (log-zoom camera tour + spotlight), Zoom Spotlight Tour, or Looping Abstract (seamless from frame 0).",
      },
      {
        title: "Choreograph 4 beats, camera pans & backdrops",
        body: "Scrub the 60 Hz playhead, jump between beats with [ and ], step single frames with , and ., and switch stage backdrops between Obsidian Studio, Journal Paper, and Warm Desk—without altering your static print document.",
        shortcuts: ["Space", "[", "]", ",", "."],
      },
      {
        title: "Export crisp MP4, Animated WebP, or GIF",
        body: "Open Export Animated Video from the Motion dock (or ⌘K) to render publication-crisp MP4 (H.264), high-efficiency Animated WebP, or slide-friendly GIF at 16:9, 1:1, or 9:16 aspect ratios.",
        shortcuts: ["Home"],
      },
    ],
    proTips: [
      "Motion tracks reference your existing scene node IDs non-destructively—updating a protein label or linked plot automatically updates both your print PDF and your video abstract.",
      "Use Home to snap the playhead back to 0.0 s and Space to preview timing in real time.",
    ],
    shortcuts: [
      { keys: "⌘⇧M", label: "Toggle Motion Studio dock" },
      { keys: "Space", label: "Play / Pause timeline" },
      { keys: "Home", label: "Rewind to 0.0 s" },
      { keys: "[ · ]", label: "Previous / Next beat" },
      { keys: ", · .", label: "Step −1 / +1 frame" },
    ],
    action: {
      label: "Open LNP Motion Showcase",
      actionId: "open-lnp-motion",
    },
  },
  {
    id: "reviewer-export",
    number: "09",
    shortTitle: "Reviewer #2 & Export",
    title: "Reviewer #2 Pre-Submission Audit & Journal Export (Type-42 PDF, EPS, PPTX, PLOS TIFF)",
    subtitle:
      "Catch sub-minimum fonts, stretched blots, red/green CVD collisions, missing scale bars, and license gaps before editors do—then export journal-verified files.",
    readTimeMin: 4,
    tags: [
      "reviewer",
      "preflight",
      "audit",
      "fig-001",
      "fig-015",
      "pdf",
      "type-42",
      "eps",
      "pptx",
      "tiff",
      "plos",
      "pace",
      "cmyk",
      "export",
      "submission",
      "100 pass",
    ],
    illustrationKind: "reviewer-export",
    steps: [
      {
        title: "Run all 15 deterministic checks (FIG-001 to FIG-015)",
        body: "Press ⌘⇧R to audit your figure at final physical print scale. Reviewer #2 checks font floors (FIG-001), missing glyphs (FIG-002), raster DPI & stretch (FIG-003), Viénot/Brettel colorblind separation (FIG-004), label overlaps (FIG-005), panel alignment (FIG-007), hairlines & contrast (FIG-008), scale bars (FIG-009), licenses (FIG-010), and blot integrity (FIG-013).",
        shortcuts: ["⌘⇧R"],
      },
      {
        title: "Click any finding to zoom & apply safe auto-fixes",
        body: "Selecting a finding centers the canvas directly on the offending object. One-click safe auto-fixes resolve font floors, isotropic raster scaling, panel letter resequencing, and hairline stroke minimums until you reach 100 PASS (0E · 0W).",
      },
      {
        title: "Verify headless CI or CLI parity",
        body: "Run the same Rust preflight engine from the command line or CI pipelines—blocking errors return exit code 4 so no broken figure enters a manuscript bundle.",
        snippet: {
          label: "Audit & export from terminal",
          code: "figsmith audit figure1.figsmith && figsmith export figure1.figsmith --format pdf",
        },
      },
      {
        title: "Export publication-ready files from the Export Hub",
        body: "Emit subsetted Type-42 TrueType PDF (editable text, exact MediaBox within 0.02 pt), PostScript EPS, native PowerPoint PPTX, CMYK JPEG, or PLOS-PACE RGB8 LZW TIFF automatically stepped down to stay <= 10 MB, with attribution metadata embedded.",
        shortcuts: ["⌘⇧E", "⌘E"],
      },
    ],
    proTips: [
      "Score formula when all 15 checks are complete: max(0, 100 − 10 × errors − 2 × warnings). Incomplete checks are explicitly flagged—never silently counted as passed.",
      "Copy both the Figure Legend credit line and full Methods attribution ledger in one click from the Credits tab.",
    ],
    shortcuts: [
      { keys: "⌘⇧R", label: "Run Reviewer #2 preflight" },
      { keys: "⌘⇧E", label: "Export Vector PDF / Export Hub" },
      { keys: "⌘E", label: "Export Editable SVG" },
    ],
    action: {
      label: "Open Export Hub",
      actionId: "open-export-hub",
    },
    secondaryAction: {
      label: "Run Reviewer #2 Preflight",
      actionId: "open-reviewer",
    },
  },
] as const;

export const ILLUSTRATOR_CHEATSHEET: readonly IllustratorMappingRow[] = [
  {
    id: "ai-v",
    category: "tools",
    illustratorShortcut: "V",
    illustratorFeature: "Selection Tool",
    figsmithShortcut: "V",
    figsmithFeature: "Select & Transform Tool",
    notes: "Identical muscle memory. Drag to marquee-select; Shift+click to multi-select.",
  },
  {
    id: "ai-a",
    category: "tools",
    illustratorShortcut: "A",
    illustratorFeature: "Direct Selection Tool",
    figsmithShortcut: "A",
    figsmithFeature: "Direct Selection (Bézier Anchors)",
    notes: "Edit individual PathAnchors, smooth/corner handles, and curve tangents in mm.",
  },
  {
    id: "ai-p",
    category: "tools",
    illustratorShortcut: "P",
    illustratorFeature: "Pen Tool",
    figsmithShortcut: "P",
    figsmithFeature: "Cubic Bézier Pen Tool",
    notes: "Click for sharp vertices, drag for smooth cubic handles; Enter ends open path.",
  },
  {
    id: "ai-b",
    category: "tools",
    illustratorShortcut: "B",
    illustratorFeature: "Paintbrush / Pencil Tool",
    figsmithShortcut: "B",
    figsmithFeature: "Freehand Vector Brush",
    notes: "Auto-simplifies hand strokes into clean editable cubic Bézier curves.",
  },
  {
    id: "ai-i",
    category: "tools",
    illustratorShortcut: "I",
    illustratorFeature: "Eyedropper Tool",
    figsmithShortcut: "I",
    figsmithFeature: "Style Eyedropper",
    notes: "Samples fill, stroke color, stroke pt, and dash style onto selected objects.",
  },
  {
    id: "ai-t",
    category: "tools",
    illustratorShortcut: "T",
    illustratorFeature: "Type Tool",
    figsmithShortcut: "T",
    figsmithFeature: "Scientific Text Tool (Arimo + STIX Math)",
    notes: "Supports ⌘B bold, ⌘I italic, ⌘. superscript, ⌘, subscript, and Greek/math runs.",
  },
  {
    id: "ai-r",
    category: "tools",
    illustratorShortcut: "R (M in Ai)",
    illustratorFeature: "Rectangle Tool",
    figsmithShortcut: "R",
    figsmithFeature: "Rounded Rectangle Tool",
    notes: "Note: M in FigSmith is the Membrane Bilayer Brush; press R for rectangles.",
  },
  {
    id: "ai-o",
    category: "tools",
    illustratorShortcut: "O (L in Ai)",
    illustratorFeature: "Ellipse Tool",
    figsmithShortcut: "O",
    figsmithFeature: "Ellipse / Circle Tool",
    notes: "Note: L in FigSmith is the SBGN Pathway Connector; press O for ellipses.",
  },
  {
    id: "ai-h",
    category: "tools",
    illustratorShortcut: "H / Space",
    illustratorFeature: "Hand Tool (Pan)",
    figsmithShortcut: "H / Space+Drag",
    figsmithFeature: "Hand Tool & Temporary Pan",
    notes: "Also supports two-finger trackpad pan and cursor-anchored pinch zoom.",
  },
  {
    id: "ai-group",
    category: "arrange",
    illustratorShortcut: "⌘G",
    illustratorFeature: "Group",
    figsmithShortcut: "⌘G",
    figsmithFeature: "Group Selection",
    notes: "Groups preserve named <g> hierarchy when exported back to Illustrator.",
  },
  {
    id: "ai-ungroup",
    category: "arrange",
    illustratorShortcut: "⌘⇧G",
    illustratorFeature: "Ungroup",
    figsmithShortcut: "⌘⇧G",
    figsmithFeature: "Ungroup Selection",
    notes: "Single-step undoable; keeps exact world mm coordinates.",
  },
  {
    id: "ai-duplicate",
    category: "arrange",
    illustratorShortcut: "⌘D",
    illustratorFeature: "Transform Again / Duplicate",
    figsmithShortcut: "⌘D",
    figsmithFeature: "Duplicate Selection",
    notes: "Clones selection cleanly with deterministic offset and full metadata.",
  },
  {
    id: "ai-arrange",
    category: "arrange",
    illustratorShortcut: "⌘] / ⌘[",
    illustratorFeature: "Bring Forward / Send Backward",
    figsmithShortcut: "⌘] / ⌘[",
    figsmithFeature: "Arrange Forward / Backward",
    notes: "Add Shift (⌘⇧] / ⌘⇧[) for Bring to Front and Send to Back.",
  },
  {
    id: "ai-pathfinder-unite",
    category: "pathfinder",
    illustratorShortcut: "Pathfinder → Unite",
    illustratorFeature: "Merge overlapping shapes",
    figsmithShortcut: "Inspector → Pathfinder: Unite",
    figsmithFeature: "Boolean Union (VectorPath)",
    notes: "Merges selected closed paths into a single crisp VectorPath in mm.",
  },
  {
    id: "ai-pathfinder-subtract",
    category: "pathfinder",
    illustratorShortcut: "Pathfinder → Minus Front",
    illustratorFeature: "Punch top shape out of bottom",
    figsmithShortcut: "Inspector → Pathfinder: Subtract",
    figsmithFeature: "Boolean Difference (VectorPath)",
    notes: "Ideal for custom membrane cutouts, cross-sections, and annular shapes.",
  },
  {
    id: "ai-pathfinder-intersect",
    category: "pathfinder",
    illustratorShortcut: "Pathfinder → Intersect / Exclude",
    illustratorFeature: "Overlap or XOR cutout",
    figsmithShortcut: "Inspector → Pathfinder: Intersect / Exclude",
    figsmithFeature: "Boolean Intersect & Exclude",
    notes: "Non-destructive via full undo history; outputs clean cubic outlines.",
  },
  {
    id: "ai-break-apart",
    category: "pathfinder",
    illustratorShortcut: "Object → Expand / Release Compound Path",
    illustratorFeature: "Expand artwork or split compound paths",
    figsmithShortcut: "⌘⇧B",
    figsmithFeature: "Break Apart / Expand (Release Compound Path)",
    notes: "Decomposes icons, bilayers, B-DNA, plates, shapes, groups, and compound paths into editable vectors (1-step ⌘Z undo).",
  },
  {
    id: "ai-embed",
    category: "interop",
    illustratorShortcut: "Links → Embed",
    illustratorFeature: "Embed linked image or vector file",
    figsmithShortcut: "Inspector → Embed Image / Embed Vectors",
    figsmithFeature: "Embed Linked Image / Embed as Editable Vectors",
    notes: "Bakes linked micrographs self-contained into .figsmith, or expands linked SVGs directly into editable vector paths.",
  },
  {
    id: "ai-rulers",
    category: "interop",
    illustratorShortcut: "⌘R",
    illustratorFeature: "Show / Hide Rulers",
    figsmithShortcut: "⌘R",
    figsmithFeature: "Millimeter Rulers & Drag Guides",
    notes: "Rulers display exact physical mm; drag from either ruler to drop snap guides.",
  },
  {
    id: "ai-copy-svg",
    category: "interop",
    illustratorShortcut: "⌘C → Paste in Ai",
    illustratorFeature: "Copy vector artwork across apps",
    figsmithShortcut: "⌘⇧C",
    figsmithFeature: "Copy as Editable SVG (72 pt/in mm parity)",
    notes: "Paste straight into Illustrator at 100.0% physical scale with named layers intact.",
  },
  {
    id: "ai-zoom",
    category: "interop",
    illustratorShortcut: "⌘0 / ⌘1",
    illustratorFeature: "Fit Artboard / Actual Size",
    figsmithShortcut: "⌘0 / ⌘1",
    figsmithFeature: "Zoom to Fit / 100% Print Size",
    notes: "⌘1 renders true print size so you can judge 5–7 pt journal typography accurately.",
  },
] as const;

export const ALL_SHORTCUT_GROUPS: readonly ShortcutGroup[] = [
  {
    id: "tools",
    title: "Drawing & Bio Tools",
    items: [
      { keys: "V", label: "Select & Transform" },
      { keys: "A", label: "Direct Selection (Bézier anchors)" },
      { keys: "P", label: "Cubic Bézier Pen" },
      { keys: "B", label: "Freehand Brush / Pencil" },
      { keys: "I", label: "Style Eyedropper" },
      { keys: "T", label: "Scientific Text (Arimo + STIX)" },
      { keys: "R", label: "Rectangle" },
      { keys: "O", label: "Ellipse" },
      { keys: "⇧L", label: "Vector Line" },
      { keys: "M", label: "Phospholipid Bilayer Brush" },
      { keys: "D", label: "130° B-DNA Helix Brush" },
      { keys: "L · C", label: "SBGN Pathway Connector" },
      { keys: "F", label: "Panel Frame" },
      { keys: "H", label: "Hand Tool (Pan)" },
    ],
  },
  {
    id: "edit",
    title: "Edit, Clipboard & Arrange",
    items: [
      { keys: "⌘Z / ⌘⇧Z", label: "Undo / Redo" },
      { keys: "⌘C", label: "Copy Selection (PDF + PNG)" },
      { keys: "⌘⇧C", label: "Copy as Editable SVG (Illustrator)" },
      { keys: "⌘D", label: "Duplicate Selection" },
      { keys: "⌘A", label: "Select All" },
      { keys: "⌫", label: "Delete Selection" },
      { keys: "⌘G / ⌘⇧G", label: "Group / Ungroup" },
      { keys: "⌘⇧B", label: "Break Apart / Expand / Release Compound" },
      { keys: "⌘] / ⌘[", label: "Bring Forward / Send Backward" },
      { keys: "⌘⇧] / ⌘⇧[", label: "Bring to Front / Send to Back" },
      { keys: "Arrows", label: "Nudge 0.1 mm (⇧ 1 mm · ⌥ 0.01 mm)" },
    ],
  },
  {
    id: "view",
    title: "Canvas, Rulers & Text",
    items: [
      { keys: "⌘0 / ⌘1", label: "Zoom to Fit / 100% Print Size" },
      { keys: "⌘= / ⌘-", label: "Zoom In / Zoom Out" },
      { keys: "⌘R", label: "Toggle Millimeter Rulers & Guides" },
      { keys: "⌘\\", label: "Toggle Left Sidebar" },
      { keys: "Space + Drag", label: "Pan Canvas Temporarily" },
      { keys: "⌘B / ⌘I", label: "Bold / Italic", context: "Text editor" },
      { keys: "⌘. / ⌘,", label: "Superscript / Subscript", context: "Text editor" },
    ],
  },
  {
    id: "files-ai",
    title: "Files, Library, AI & Preflight",
    items: [
      { keys: "⌘K", label: "Command Palette" },
      { keys: "⌘/ · ?", label: "Interactive Field Guide" },
      { keys: "⌘N", label: "New Blank Figure" },
      { keys: "⌘O", label: "Open / Import (.figsmith, .ai, .svg, .csv)" },
      { keys: "⌘S / ⌘⇧S", label: "Save / Save As" },
      { keys: "⌘I / ⌘⇧I", label: "Search Icons / Full Library" },
      { keys: "⌘J", label: "Toggle BYO-AI Copilot & MCP Hub" },
      { keys: "⌘⇧R", label: "Run Reviewer #2 Preflight" },
      { keys: "⌘E / ⌘⇧E", label: "Export SVG / Export Vector PDF" },
    ],
  },
  {
    id: "motion",
    title: "Motion Studio Timeline",
    items: [
      { keys: "⌘⇧M", label: "Toggle Motion Studio Dock" },
      { keys: "Space", label: "Play / Pause Animation" },
      { keys: "Home", label: "Rewind to 0.0 s" },
      { keys: "[ · ]", label: "Jump to Previous / Next Beat" },
      { keys: ", · .", label: "Step −1 / +1 Frame" },
    ],
  },
] as const;

export function getChapterById(id?: string): GuideChapter {
  if (id) {
    const match = GUIDE_CHAPTERS.find((c) => c.id === id);
    if (match) return match;
  }
  return GUIDE_CHAPTERS[0];
}

function tokenizeQuery(query: string): string[] {
  return query
    .trim()
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean);
}

function chapterSearchHaystack(ch: GuideChapter): string {
  const stepText = ch.steps
    .map((s) => `${s.title} ${s.body} ${(s.shortcuts ?? []).join(" ")} ${s.snippet?.code ?? ""}`)
    .join(" ");
  const shortcutText = ch.shortcuts.map((s) => `${s.keys} ${s.label}`).join(" ");
  return [
    ch.id,
    ch.number,
    ch.shortTitle,
    ch.title,
    ch.subtitle,
    ch.tags.join(" "),
    stepText,
    ch.proTips.join(" "),
    shortcutText,
    ch.action.label,
    ch.secondaryAction?.label ?? "",
  ]
    .join(" ")
    .toLowerCase();
}

export function searchGuideChapters(query: string): GuideChapter[] {
  const tokens = tokenizeQuery(query);
  if (tokens.length === 0) return [...GUIDE_CHAPTERS];
  return GUIDE_CHAPTERS.filter((ch) => {
    const hay = chapterSearchHaystack(ch);
    return tokens.every((t) => hay.includes(t));
  });
}

export function searchIllustratorCheatsheet(
  query: string,
  category: IllustratorRowCategory | "all" = "all",
): IllustratorMappingRow[] {
  const tokens = tokenizeQuery(query);
  return ILLUSTRATOR_CHEATSHEET.filter((row) => {
    if (category !== "all" && row.category !== category) return false;
    if (tokens.length === 0) return true;
    const hay = [
      row.category,
      row.illustratorShortcut,
      row.illustratorFeature,
      row.figsmithShortcut,
      row.figsmithFeature,
      row.notes,
    ]
      .join(" ")
      .toLowerCase();
    return tokens.every((t) => hay.includes(t));
  });
}

export function searchAllShortcuts(query: string): ShortcutGroup[] {
  const tokens = tokenizeQuery(query);
  if (tokens.length === 0) {
    return ALL_SHORTCUT_GROUPS.map((g) => ({ ...g, items: [...g.items] }));
  }
  const results: ShortcutGroup[] = [];
  for (const group of ALL_SHORTCUT_GROUPS) {
    const groupHit = tokens.every((t) => group.title.toLowerCase().includes(t));
    const items = groupHit
      ? [...group.items]
      : group.items.filter((item) => {
          const hay = `${group.title} ${item.keys} ${item.label} ${item.context ?? ""}`.toLowerCase();
          return tokens.every((t) => hay.includes(t));
        });
    if (items.length > 0) {
      results.push({ ...group, items });
    }
  }
  return results;
}
