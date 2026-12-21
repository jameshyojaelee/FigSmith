// Complete scientist-friendly microcopy catalog for FigSmith's interactive icons and controls.
// Every entry pairs a plain-English explanation with optional usage tips, Illustrator/Figma
// familiarity cues, and deep-links into the in-app Field Guide.

export interface TooltipEntry {
  id: string;
  title: string;
  shortcut?: string;
  summary: string;          // 1 clear plain-English sentence of what it does
  howTo?: string;           // Optional concise usage tip (e.g. "Click-drag to pull smooth Bézier curves")
  illustratorHint?: string; // Optional familiarity cue (e.g. "Same shortcut as Illustrator (P)")
  guideSection?: string;    // Deep-link chapter id in the in-app Field Guide
}

/** Valid chapter slugs matching the in-app Field Guide (`guidebookContent.ts`). */
export const VALID_GUIDE_SECTIONS = [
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

export type GuideSectionId = (typeof VALID_GUIDE_SECTIONS)[number];

const GUIDE_SECTION_SET = new Set<string>(VALID_GUIDE_SECTIONS);

export function isValidGuideSection(slug: string): slug is GuideSectionId {
  return GUIDE_SECTION_SET.has(slug);
}

const RAW_ENTRIES: readonly TooltipEntry[] = [
  // ===========================================================================
  // 1. Canvas & Vector Drawing Tools
  // ===========================================================================
  {
    id: "select",
    title: "Select",
    shortcut: "V",
    summary: "Pick, move, resize, and rotate objects on the artboard.",
    howTo: "Drag across empty space to marquee-select; hold Shift to add or remove items.",
    illustratorHint: "Same shortcut as Illustrator and Figma (V).",
    guideSection: "vector-editing",
  },
  {
    id: "direct-select",
    title: "Direct Select",
    shortcut: "A",
    summary: "Select and sculpt individual anchor points and Bézier curve handles.",
    howTo: "Click an anchor to move it, or Alt-drag a handle to break symmetry at a corner.",
    illustratorHint: "Matches Illustrator's white Direct Selection arrow (A).",
    guideSection: "vector-editing",
  },
  {
    id: "hand",
    title: "Hand (Pan)",
    shortcut: "H",
    summary: "Pan freely around the artboard without moving any objects.",
    howTo: "Hold Space from any tool to pan temporarily, then release to return.",
    illustratorHint: "Same shortcut as Illustrator and Figma (H / Space).",
    guideSection: "vector-editing",
  },
  {
    id: "pen",
    title: "Pen Tool",
    shortcut: "P",
    summary: "Draw crisp vector paths for custom organelles, cell outlines, and masks.",
    howTo: "Click for sharp corners, click-drag for smooth Bézier curves, press Enter to finish.",
    illustratorHint: "Same shortcut and curve handles as Illustrator (P).",
    guideSection: "vector-editing",
  },
  {
    id: "pencil",
    title: "Freehand Pencil",
    shortcut: "B",
    summary: "Sketch smooth vector strokes naturally and auto-simplify jagged points.",
    howTo: "Draw freely with mouse or stylus; hold Shift to lock straight segments.",
    illustratorHint: "Like Illustrator's Pencil / Brush sketching tool (B).",
    guideSection: "vector-editing",
  },
  {
    id: "text",
    title: "Text Label",
    shortcut: "T",
    summary: "Place publication-grade live text in Arimo and STIX Two Math.",
    howTo: "Click the canvas to place a label; double-click existing text to edit inline.",
    illustratorHint: "Same shortcut as Illustrator and Figma (T).",
    guideSection: "vector-editing",
  },
  {
    id: "connector",
    title: "Pathway Connector",
    shortcut: "L / C",
    summary: "Draw curved or straight SBGN signaling arrows that stay anchored to objects.",
    howTo: "Drag from one object port to another, then change arrowheads or badges in Design.",
    illustratorHint: "Combines Illustrator's Line tool (L) with auto-routing pathway arrows.",
    guideSection: "bio-primitives",
  },
  {
    id: "membrane",
    title: "Phospholipid Bilayer",
    shortcut: "M",
    summary: "Draw a curved biological lipid bilayer that receptors can dock directly onto.",
    howTo: "Drag across the artboard to set span, then tune curvature and thickness in Design.",
    guideSection: "bio-primitives",
  },
  {
    id: "dna",
    title: "B-DNA Double Helix",
    shortcut: "D",
    summary: "Insert a geometrically accurate B-form double helix with major and minor grooves.",
    howTo: "Drag to set helix length; adjust pitch, turns, and base-pair rungs in Design.",
    guideSection: "bio-primitives",
  },
  {
    id: "plate",
    title: "Microplate",
    summary: "Insert an SBS-standard 6- to 384-well microplate with quantitative heatmaps.",
    howTo: "Choose a plate format from the menu, then assign values and colormaps in Design.",
    guideSection: "bio-primitives",
  },
  {
    id: "eyedropper",
    title: "Eyedropper",
    shortcut: "I",
    summary: "Sample a fill, stroke, or text color from any object on the artboard.",
    howTo: "Click any object to apply its color to your current selection.",
    illustratorHint: "Same shortcut as Illustrator and Figma (I).",
    guideSection: "vector-editing",
  },
  {
    id: "shapes",
    title: "Shapes, Frames & Labware",
    shortcut: "R · O · F",
    summary: "Insert geometric primitives, callouts, lettered panel frames, and lab glassware.",
    howTo: "Click to open the shape menu, or press R, O, Shift+L, or F directly.",
    guideSection: "vector-editing",
  },
  {
    id: "rect",
    title: "Rectangle",
    shortcut: "R",
    summary: "Insert a crisp vector rectangle for compartments, highlights, or legend boxes.",
    howTo: "Hold Shift while resizing for a square; adjust corner radius in Design.",
    illustratorHint: "Like Illustrator's Rectangle tool (M) and Figma (R).",
    guideSection: "vector-editing",
  },
  {
    id: "rounded-rect",
    title: "Rounded Rectangle",
    summary: "Insert a rectangle with soft rounded corners for workflow steps and badges.",
    howTo: "Fine-tune corner radius in millimeters inside the Design inspector.",
    guideSection: "vector-editing",
  },
  {
    id: "ellipse",
    title: "Ellipse",
    shortcut: "O",
    summary: "Insert a vector circle or ellipse for vesicles, nuclei, and spotlight rings.",
    howTo: "Hold Shift while resizing to constrain to a perfect circle.",
    illustratorHint: "Same shortcut as Figma (O); matches Illustrator's Ellipse tool (L).",
    guideSection: "vector-editing",
  },
  {
    id: "polygon",
    title: "Polygon",
    summary: "Insert a regular vector polygon for cyclic rings, capsids, and diagram nodes.",
    howTo: "Change side count (triangle, hexagon, octagon) in the Design inspector.",
    guideSection: "vector-editing",
  },
  {
    id: "star",
    title: "Star",
    summary: "Insert a vector star for activation bursts, ligands, or significance markers.",
    howTo: "Customize point count and inner radius ratio in the Design inspector.",
    guideSection: "vector-editing",
  },
  {
    id: "line",
    title: "Straight Line",
    shortcut: "⇧L",
    summary: "Insert a clean vector rule for dividers, axes, or pointer stems.",
    howTo: "Hold Shift while dragging endpoints to snap to 0°, 45°, or 90°.",
    guideSection: "vector-editing",
  },
  {
    id: "bracket",
    title: "Annotation Bracket",
    summary: "Insert a publication-style bracket for statistical comparisons and p-values.",
    howTo: "Span two bars or groups, then place a text label or asterisk above the center.",
    guideSection: "vector-editing",
  },
  {
    id: "callout",
    title: "Callout Label",
    summary: "Insert a leader line paired with a label box to annotate dense regions cleanly.",
    howTo: "Drag the pointer tip onto a feature while keeping the text in open white space.",
    guideSection: "vector-editing",
  },
  {
    id: "frame",
    title: "Panel Frame",
    shortcut: "F",
    summary: "Draw a lettered manuscript panel (A, B, C…) that clips linked plots and micrographs.",
    howTo: "Drag a frame on the artboard; drop or link images inside it from Open BioSuite.",
    illustratorHint: "Works like Figma Frames (F) with automatic journal panel lettering.",
    guideSection: "reviewer-export",
  },
  {
    id: "import-data",
    title: "Import Data Plot",
    summary: "Turn a local CSV or TSV table into an editable vector chart on your artboard.",
    howTo: "Pick a spreadsheet file to map columns onto bar, scatter, or dose-response axes.",
    guideSection: "data-formats",
  },
  {
    id: "import-svg",
    title: "Import Editable SVG",
    summary: "Import vector art from Illustrator, Inkscape, R, or Python as editable layers.",
    howTo: "Select an SVG file; paths, groups, and live text remain editable in millimeters.",
    illustratorHint: "Preserves 72 pt/in Illustrator physical dimensions with zero DPI drift.",
    guideSection: "illustrator-interop",
  },
  {
    id: "labware",
    title: "Labware Primitive",
    summary: "Insert scalable vector tubes, flasks, beakers, syringes, or Petri dishes.",
    howTo: "Adjust liquid fill fraction or syringe plunger depth from the Design tab.",
    guideSection: "bio-primitives",
  },

  // ===========================================================================
  // 2. Top Bar, Workspace & Studio Modes
  // ===========================================================================
  {
    id: "mode-schematic",
    title: "Schematic Mode",
    summary: "Optimize the workspace for signaling pathways, bilayers, and docked receptors.",
    howTo: "Switches default palettes and starter tools for clean biological schematics.",
    guideSection: "quickstart",
  },
  {
    id: "mode-plate",
    title: "Manuscript Plate Mode",
    summary: "Assemble multi-panel journal figures with exact column widths and panel letters.",
    howTo: "Pair with Build Journal Plate to lock Nature, Science, Cell, or PLOS geometry.",
    guideSection: "reviewer-export",
  },
  {
    id: "mode-workflow",
    title: "Graphical Abstract Mode",
    summary: "Build left-to-right experimental workflows with labware, plates, and stage arrows.",
    howTo: "Great for Cell and Elsevier graphical abstracts or grant Specific Aims pages.",
    guideSection: "quickstart",
  },
  {
    id: "home",
    title: "Home Workspace",
    summary: "Return to starter templates and recent figures while keeping this figure open.",
    howTo: "Click Home again or choose Resume to jump right back to your open artboard.",
    guideSection: "quickstart",
  },
  {
    id: "toggle-sidebar",
    title: "Toggle Illustration Library",
    shortcut: "⌘\\",
    summary: "Collapse or expand the left medical illustration library to maximize canvas space.",
    illustratorHint: "Same sidebar toggle shortcut as Figma (⌘\\).",
    guideSection: "styles-licenses",
  },
  {
    id: "command-palette",
    title: "Command Palette",
    shortcut: "⌘K",
    summary: "Search every tool, journal preset, color harmony, and export action by name.",
    howTo: "Type a keyword like 'Nature', 'TIFF', or 'Align' and press Enter to run.",
    illustratorHint: "Just like Linear, VS Code, and Figma Quick Actions (⌘K).",
    guideSection: "quickstart",
  },
  {
    id: "privacy-shield",
    title: "Privacy Shield",
    summary: "Control local-only execution, preview redaction, and air-gapped AI policies.",
    howTo: "Switch to Air-Gapped Local Only for unpublished patient or embargoed data.",
    guideSection: "byo-ai",
  },
  {
    id: "theme-toggle",
    title: "Dark Studio / Light Print",
    summary: "Switch the app chrome between Dark Studio and Light Print without altering exports.",
    howTo: "Your exported artboard background stays controlled by Artboard Paper in Canvas.",
    guideSection: "quickstart",
  },
  {
    id: "guidebook",
    title: "Field Guide",
    shortcut: "F1",
    summary: "Open the interactive FigSmith Field Guide with workflows and journal tips.",
    howTo: "Press F1 while hovering any button to jump straight to its handbook section.",
    guideSection: "quickstart",
  },
  {
    id: "shortcuts-help",
    title: "Keyboard Shortcuts",
    shortcut: "?",
    summary: "View all keyboard shortcuts for drawing, navigation, arrangement, and export.",
    guideSection: "quickstart",
  },
  {
    id: "copilot",
    title: "Personal AI Copilot",
    shortcut: "⌘J",
    summary: "Connect your own local or CLI AI assistant (Claude, Codex, Gemini, Ollama) via MCP.",
    howTo: "Generate pathway drafts, refine layouts, or choreograph animations from prompts.",
    guideSection: "byo-ai",
  },
  {
    id: "reviewer2",
    title: "Reviewer #2 Preflight",
    shortcut: "⌘⇧R",
    summary: "Audit font floors, colorblind safety, DPI, scale bars, and icon license credits.",
    howTo: "Fix flagged items before export to pass Nature, Science, Cell, and PLOS checks.",
    guideSection: "reviewer-export",
  },
  {
    id: "animate-toggle",
    title: "Motion Studio",
    shortcut: "⌘⇧M",
    summary: "Open the timeline dock to turn this static figure into a narrated talk or social video.",
    howTo: "Use 1-click Auto-Animate recipes or add manual beats and spotlight rings.",
    guideSection: "motion-studio",
  },
  {
    id: "export-hub",
    title: "Export Hub",
    shortcut: "⌘E",
    summary: "Export print-ready SVG, vector PDF, 300/600 DPI TIFF/PNG, EPS, PPTX, or video.",
    howTo: "Open to pick journal-compliant presets, color profiles, and attribution ledgers.",
    guideSection: "illustrator-interop",
  },
  {
    id: "copy-illustrator",
    title: "Copy for Illustrator",
    shortcut: "⌘⇧C",
    summary: "Copy selection as exact-millimeter editable SVG ready to paste into Illustrator.",
    howTo: "Paste directly into Adobe Illustrator at 100% physical mm scale with live text.",
    illustratorHint: "Uses Illustrator's native 72 pt/in coordinate system — zero 72 vs 96 DPI drift.",
    guideSection: "illustrator-interop",
  },
  {
    id: "paste-illustrator",
    title: "Paste from Illustrator",
    shortcut: "⌘⇧V",
    summary: "Paste vector artwork copied from Adobe Illustrator or Inkscape onto this artboard.",
    howTo: "Preserves layer groups, curve handles, and FigSmith round-trip metadata.",
    illustratorHint: "Round-trips seamlessly with Adobe Illustrator's SVG clipboard format.",
    guideSection: "illustrator-interop",
  },
  {
    id: "rulers-toggle",
    title: "Millimeter Rulers",
    shortcut: "⌘R",
    summary: "Show physical millimeter rulers along the canvas edges and drag out alignment guides.",
    howTo: "Drag from the top or left ruler onto the artboard to place a snap guide.",
    illustratorHint: "Same shortcut as Adobe Illustrator (⌘R).",
    guideSection: "vector-editing",
  },
  {
    id: "grid-toggle",
    title: "1 mm Artboard Grid",
    shortcut: "⌘'",
    summary: "Overlay a subtle physical 1 mm grid across the artboard for crisp visual spacing.",
    howTo: "The grid is a guide only and never appears in exported figures.",
    illustratorHint: "Same grid shortcut as Illustrator (⌘').",
    guideSection: "vector-editing",
  },
  {
    id: "snap-toggle",
    title: "Smart Snapping",
    shortcut: "⌘U",
    summary: "Snap dragged objects cleanly to sibling edges, centers, guides, and panel margins.",
    howTo: "Hold Cmd/Ctrl while dragging to bypass snapping temporarily.",
    illustratorHint: "Same Smart Guides toggle as Illustrator (⌘U).",
    guideSection: "vector-editing",
  },
  {
    id: "zoom-in",
    title: "Zoom In",
    shortcut: "⌘=",
    summary: "Magnify the artboard to inspect fine strokes, anchors, and typography.",
    howTo: "Pinch on trackpad or hold Option/Alt and scroll to zoom around the cursor.",
    illustratorHint: "Same shortcut as Illustrator and Figma (⌘+).",
    guideSection: "vector-editing",
  },
  {
    id: "zoom-out",
    title: "Zoom Out",
    shortcut: "⌘-",
    summary: "Step back to evaluate overall figure balance and multi-panel whitespace.",
    illustratorHint: "Same shortcut as Illustrator and Figma (⌘-).",
    guideSection: "vector-editing",
  },
  {
    id: "zoom-fit",
    title: "Zoom to Fit",
    shortcut: "⌘0",
    summary: "Center and scale the entire artboard cleanly inside the available viewport.",
    illustratorHint: "Same Fit Artboard shortcut as Illustrator (⌘0).",
    guideSection: "vector-editing",
  },
  {
    id: "zoom-100",
    title: "Actual Print Size (100%)",
    shortcut: "⌘1",
    summary: "Display the figure at true physical print scale to judge real label legibility.",
    howTo: "Check text readability at 100% before submitting to a journal.",
    illustratorHint: "Same 100% view shortcut as Illustrator (⌘1).",
    guideSection: "reviewer-export",
  },
  {
    id: "undo",
    title: "Undo",
    shortcut: "⌘Z",
    summary: "Step backward through your recent figure edits without losing history.",
    illustratorHint: "Standard Undo shortcut across Illustrator and Figma (⌘Z).",
    guideSection: "quickstart",
  },
  {
    id: "redo",
    title: "Redo",
    shortcut: "⌘⇧Z",
    summary: "Reapply the edit you just undid.",
    illustratorHint: "Standard Redo shortcut (⌘⇧Z).",
    guideSection: "quickstart",
  },
  {
    id: "new-tab",
    title: "New Figure Tab",
    shortcut: "⌘T",
    summary: "Open a fresh blank figure tab alongside your current manuscript figures.",
    guideSection: "quickstart",
  },
  {
    id: "toggle-inspector",
    title: "Toggle Inspector",
    summary: "Show or hide the right Design, Canvas, and Layers inspector panel.",
    guideSection: "quickstart",
  },
  {
    id: "biosuite",
    title: "Open BioSuite Bridges",
    summary: "Link live plots and calibrated microscopy panels from SigCurve, FlowCyto, Pixelogy, and pStash.",
    howTo: "Linked panels retain SHA-256 provenance and pixel calibration for scale bars.",
    guideSection: "byo-ai",
  },

  // ===========================================================================
  // 3. Selection, Transform, Arrange & Pathfinder Actions
  // ===========================================================================
  {
    id: "duplicate",
    title: "Duplicate",
    shortcut: "⌘D",
    summary: "Clone the selected objects in place with a clean offset for rapid repetition.",
    howTo: "Hold Option/Alt while dragging any object to duplicate interactively.",
    illustratorHint: "Matches Figma Duplicate (⌘D) and Illustrator Alt-drag.",
    guideSection: "vector-editing",
  },
  {
    id: "group",
    title: "Group Selection",
    shortcut: "⌘G",
    summary: "Bundle two or more objects so they move, align, and export as one named SVG group.",
    illustratorHint: "Same Group shortcut as Illustrator and Figma (⌘G).",
    guideSection: "vector-editing",
  },
  {
    id: "ungroup",
    title: "Ungroup",
    shortcut: "⌘⇧G",
    summary: "Release grouped objects back into individually selectable items.",
    illustratorHint: "Same Ungroup shortcut as Illustrator and Figma (⌘⇧G).",
    guideSection: "vector-editing",
  },
  {
    id: "bring-front",
    title: "Bring to Front",
    shortcut: "⌘⇧]",
    summary: "Move the selection above all sibling objects on the current layer.",
    illustratorHint: "Same shortcut as Illustrator (⌘⇧]).",
    guideSection: "vector-editing",
  },
  {
    id: "send-back",
    title: "Send to Back",
    shortcut: "⌘⇧[",
    summary: "Move the selection behind all sibling objects on the current layer.",
    illustratorHint: "Same shortcut as Illustrator (⌘⇧[).",
    guideSection: "vector-editing",
  },
  {
    id: "bring-forward",
    title: "Bring Forward",
    shortcut: "⌘]",
    summary: "Raise the selection one step higher in stacking order.",
    illustratorHint: "Same shortcut as Illustrator (⌘]).",
    guideSection: "vector-editing",
  },
  {
    id: "send-backward",
    title: "Send Backward",
    shortcut: "⌘[",
    summary: "Lower the selection one step in stacking order.",
    illustratorHint: "Same shortcut as Illustrator (⌘[).",
    guideSection: "vector-editing",
  },
  {
    id: "flip-h",
    title: "Flip Horizontal",
    summary: "Mirror selected artwork left-to-right to reverse pathway or receptor orientation.",
    howTo: "Disabled for live text so labels always remain readable.",
    guideSection: "vector-editing",
  },
  {
    id: "flip-v",
    title: "Flip Vertical",
    summary: "Mirror selected artwork top-to-bottom across its horizontal centerline.",
    howTo: "Useful for inverting apical/basolateral membranes or mirrored binding pockets.",
    guideSection: "vector-editing",
  },
  {
    id: "align-left",
    title: "Align Left",
    summary: "Line up the left edges of all selected objects to the leftmost item.",
    guideSection: "vector-editing",
  },
  {
    id: "align-center-x",
    title: "Align Center Horizontally",
    summary: "Center all selected objects along their shared vertical axis.",
    guideSection: "vector-editing",
  },
  {
    id: "align-right",
    title: "Align Right",
    summary: "Line up the right edges of all selected objects to the rightmost item.",
    guideSection: "vector-editing",
  },
  {
    id: "align-top",
    title: "Align Top",
    summary: "Line up the top edges of all selected objects to the highest item.",
    guideSection: "vector-editing",
  },
  {
    id: "align-center-y",
    title: "Align Middle Vertically",
    summary: "Center all selected objects along their shared horizontal axis.",
    guideSection: "vector-editing",
  },
  {
    id: "align-bottom",
    title: "Align Bottom",
    summary: "Line up the bottom edges of all selected objects to the lowest item.",
    guideSection: "vector-editing",
  },
  {
    id: "distribute-h",
    title: "Distribute Horizontally",
    summary: "Create equal horizontal spacing across three or more selected objects.",
    howTo: "Select at least 3 objects in a row to even out the gaps between them.",
    guideSection: "vector-editing",
  },
  {
    id: "distribute-v",
    title: "Distribute Vertically",
    summary: "Create equal vertical spacing across three or more selected objects.",
    howTo: "Select at least 3 stacked objects to even out their vertical rhythm.",
    guideSection: "vector-editing",
  },
  {
    id: "pathfinder-unite",
    title: "Pathfinder: Unite",
    summary: "Merge overlapping vector shapes into a single continuous outline.",
    howTo: "Select two or more vector shapes or paths, then click Unite to fuse them.",
    illustratorHint: "Matches Adobe Illustrator's Pathfinder Unite (Union).",
    guideSection: "vector-editing",
  },
  {
    id: "pathfinder-subtract",
    title: "Pathfinder: Subtract",
    summary: "Punch the frontmost vector shape out of the shape behind it.",
    howTo: "Ideal for carving binding pockets, pores, or cross-section cutouts.",
    illustratorHint: "Matches Adobe Illustrator's Pathfinder Minus Front.",
    guideSection: "vector-editing",
  },
  {
    id: "pathfinder-intersect",
    title: "Pathfinder: Intersect",
    summary: "Keep only the overlapping region shared by the selected vector shapes.",
    howTo: "Great for Venn diagram overlaps and clipped anatomical cross-sections.",
    illustratorHint: "Matches Adobe Illustrator's Pathfinder Intersect.",
    guideSection: "vector-editing",
  },
  {
    id: "pathfinder-exclude",
    title: "Pathfinder: Exclude",
    summary: "Keep non-overlapping areas and punch a clean hole where shapes overlap.",
    illustratorHint: "Matches Adobe Illustrator's Pathfinder Exclude.",
    guideSection: "vector-editing",
  },
  {
    id: "icon-style-toggle",
    title: "Artwork Style (Original / Harmonized)",
    summary: "Toggle selected illustrations between Original Shaded art and Studio Harmonized palette.",
    howTo: "Use Original Shaded for rich anatomical depth, or Harmonized to match your color theme.",
    guideSection: "styles-licenses",
  },
  {
    id: "delete",
    title: "Delete",
    shortcut: "⌫",
    summary: "Remove the selected objects from the artboard (undo anytime with ⌘Z).",
    guideSection: "vector-editing",
  },
  {
    id: "visibility-toggle",
    title: "Show / Hide Object",
    summary: "Temporarily hide an object or layer without deleting it from the figure.",
    guideSection: "vector-editing",
  },
  {
    id: "lock-toggle",
    title: "Lock / Unlock Object",
    summary: "Prevent accidental movement or edits on background panels and templates.",
    guideSection: "vector-editing",
  },
  {
    id: "aspect-lock",
    title: "Lock Aspect Ratio",
    summary: "Keep width and height proportional so artwork and micrographs never distort.",
    guideSection: "vector-editing",
  },
  {
    id: "drop-shadow",
    title: "Soft Drop Shadow",
    summary: "Add subtle depth beneath cells, organs, or callout cards for visual separation.",
    guideSection: "vector-editing",
  },
  {
    id: "text-bold",
    title: "Bold",
    summary: "Emphasize panel letters, headings, or key gene names in bold weight.",
    guideSection: "vector-editing",
  },
  {
    id: "text-italic",
    title: "Italic",
    summary: "Italicize species names, gene symbols, and statistical variables like p or n.",
    guideSection: "vector-editing",
  },
  {
    id: "text-align-left",
    title: "Align Text Left",
    summary: "Flush multi-line text labels to the left edge.",
    guideSection: "vector-editing",
  },
  {
    id: "text-align-center",
    title: "Align Text Center",
    summary: "Center multi-line text labels cleanly above or below diagram icons.",
    guideSection: "vector-editing",
  },
  {
    id: "text-align-right",
    title: "Align Text Right",
    summary: "Flush multi-line text labels to the right edge.",
    guideSection: "vector-editing",
  },

  // ===========================================================================
  // 4. Left Library & Inspector Controls
  // ===========================================================================
  {
    id: "style-all",
    title: "All Illustration Styles",
    summary: "Browse both clean Editorial Flat vectors and rich Studio 3D shaded illustrations.",
    guideSection: "styles-licenses",
  },
  {
    id: "style-editorial",
    title: "Editorial Flat Style",
    summary: "Filter the library to crisp flat-vector diagrams tuned for print journals.",
    guideSection: "styles-licenses",
  },
  {
    id: "style-studio",
    title: "Studio 3D Shaded Style",
    summary: "Filter the library to richly shaded medical illustrations with realistic depth.",
    guideSection: "styles-licenses",
  },
  {
    id: "cc0-only",
    title: "Zero-Attribution (CC0 / PD Only)",
    summary: "Show only public-domain and CC0 illustrations that require zero credit lines.",
    howTo: "Ideal for commercial decks, patents, or journals with strict caption limits.",
    guideSection: "styles-licenses",
  },
  {
    id: "expand-library",
    title: "Expand Full Library",
    shortcut: "⌘⇧I",
    summary: "Open the full-screen catalog browser to search all 2,000+ curated scientific icons.",
    howTo: "Drag any icon straight onto the artboard or click once to insert.",
    guideSection: "styles-licenses",
  },
  {
    id: "journal-preset",
    title: "Journal Preset",
    summary: "Lock artboard width, font floor, and DPI to exact Nature, Science, Cell, or NIH specs.",
    howTo: "Select a preset to preview reflow dimensions before committing the change.",
    guideSection: "reviewer-export",
  },
  {
    id: "primitive-style",
    title: "Primitive Rendering Style",
    summary: "Switch parametric bilayers, DNA, and labware between Editorial Flat and Studio 3D.",
    howTo: "Keeps custom biological primitives visually consistent with your chosen icon style.",
    guideSection: "bio-primitives",
  },
  {
    id: "color-harmony",
    title: "Color Harmony",
    summary: "Apply a curated, colorblind-tested scientific palette across shapes and primitives.",
    howTo: "Hover any palette in the list to live-preview before clicking to apply.",
    guideSection: "reviewer-export",
  },
  {
    id: "cvd-soft-proof",
    title: "CVD Soft-Proof",
    summary: "Simulate protanopia, deuteranopia, or grayscale on screen to verify accessibility.",
    howTo: "View-only filter — your exported figure keeps its full-color values.",
    guideSection: "reviewer-export",
  },
  {
    id: "output-target",
    title: "Output Target & DPI",
    summary: "Tell Reviewer #2 which final format and resolution (300 or 600 DPI) to audit against.",
    howTo: "Match your target journal's submission spec (e.g., TIFF 600 DPI for PLOS).",
    guideSection: "reviewer-export",
  },
  {
    id: "artboard-paper",
    title: "Artboard Paper",
    summary: "Switch the figure canvas between Print White for papers and Dark Slide for talks.",
    howTo: "Some presets like PLOS PACE require Print White paper for submission.",
    guideSection: "reviewer-export",
  },
  {
    id: "build-plate",
    title: "Build Journal Plate",
    summary: "Generate a balanced multi-panel grid (A, B, C…) sized to your chosen journal preset.",
    guideSection: "reviewer-export",
  },
  {
    id: "sbgn-arrowhead",
    title: "SBGN Arrowhead",
    summary: "Set standard Systems Biology Graphical Notation markers (activation, inhibition, catalysis).",
    guideSection: "bio-primitives",
  },
  {
    id: "connector-route",
    title: "Connector Routing",
    summary: "Choose straight, smooth curved, or right-angle elbow paths for pathway arrows.",
    guideSection: "bio-primitives",
  },
  {
    id: "connector-badge",
    title: "Reaction Midpoint Badge",
    summary: "Stamp a biochemical modification tag (+P, -P, Ub, Ac) directly on the arrow midpoint.",
    guideSection: "bio-primitives",
  },
  {
    id: "scale-bar",
    title: "Calibrated Scale Bar",
    summary: "Add an accurate physical scale bar computed from the linked micrograph's µm/px.",
    guideSection: "reviewer-export",
  },

  // ===========================================================================
  // 5. Motion Studio Controls
  // ===========================================================================
  {
    id: "motion-play",
    title: "Play / Pause Preview",
    shortcut: "Space",
    summary: "Preview your animated figure in real time directly on the studio canvas.",
    howTo: "Drag the timeline ruler to scrub frame-by-frame to any moment.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-loop",
    title: "Seamless Loop",
    summary: "Repeat playback continuously and craft loop-ready abstracts for slides or social posts.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-preset",
    title: "Video Format & Aspect Ratio",
    summary: "Pick export dimensions and frame rate for 16:9 talks, 1:1 social posts, or 9:16 reels.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-framing",
    title: "Broadcast Framing Guide",
    summary: "Overlay the exact video crop window on the artboard so no labels clip during pans.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-dark-slide",
    title: "Motion Stage Backdrop",
    summary: "Cycle the video backdrop between Obsidian Dark Slide, Journal Paper, and Warm Desk.",
    howTo: "Obsidian Dark Slide looks sharp on conference projectors and social feeds.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-auto-animate",
    title: "Auto-Animate Recipes",
    summary: "Generate a polished multi-beat animation in one click with zero AI required.",
    howTo: "Pick Pathway Walkthrough, Panel Reveal, Spotlight Tour, or Looping Abstract.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-ai-animate",
    title: "AI Animate Choreography",
    summary: "Open your connected AI CLI with a prefilled storyboard prompt for this figure.",
    howTo: "Uses your own local or CLI subscription (Claude, Codex, Gemini, or Ollama).",
    guideSection: "motion-studio",
  },
  {
    id: "motion-export",
    title: "Export Video",
    summary: "Render your animated figure to crisp MP4, WebM, or looping GIF for talks and papers.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-add-beat",
    title: "Add Narrative Beat",
    summary: "Append a timed story beat with its own lower-third caption, camera view, and spotlight.",
    howTo: "Select canvas objects before clicking +Beat to auto-frame and spotlight them.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-spotlight",
    title: "Beat Spotlight",
    summary: "Highlight selected objects during this beat while softly dimming the rest of the figure.",
    howTo: "Select objects on the canvas, then click Spotlight to focus the viewer's eye.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-rewind",
    title: "Rewind to Start",
    shortcut: "Home",
    summary: "Jump the playhead cleanly back to 00:00.0 and stop playback.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-timecode",
    title: "Timecode / Frame Readout",
    summary: "Click to switch between mm:ss.t timecode and exact frame count.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-camera",
    title: "Beat Camera Framing",
    summary: "Aim the virtual camera at the full figure, a specific panel, or your current selection.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-delete-beat",
    title: "Delete Beat",
    summary: "Remove the selected narrative beat and its linked caption track from the timeline.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-add-track",
    title: "Animate Selected Object",
    summary: "Add a smart entrance or draw-on keyframe track for the currently selected object.",
    guideSection: "motion-studio",
  },
  {
    id: "motion-zoom",
    title: "Timeline Zoom",
    summary: "Expand or fit the timeline horizontally for fine sub-second beat retiming.",
    guideSection: "motion-studio",
  },
];

/** Canonical lookup table keyed by tooltip ID. */
export const TOOLTIP_CATALOG: Readonly<Record<string, TooltipEntry>> = Object.freeze(
  Object.fromEntries(RAW_ENTRIES.map((entry) => [entry.id, Object.freeze(entry)])),
);

/** Ordered immutable list of all catalog entries. */
export const TOOLTIP_LIST: readonly TooltipEntry[] = Object.freeze(
  RAW_ENTRIES.map((entry) => TOOLTIP_CATALOG[entry.id]),
);

/** Convenience aliases so legacy command/test IDs resolve cleanly. */
export const TOOLTIP_ALIASES: Readonly<Record<string, string>> = Object.freeze({
  "mode-pathway": "mode-schematic",
  "align-cx": "align-center-x",
  "align-cy": "align-center-y",
  "dist-h": "distribute-h",
  "dist-v": "distribute-v",
  actual: "zoom-100",
  fit: "zoom-fit",
  "t-select": "select",
  "t-hand": "hand",
  "t-text": "text",
  "t-connector": "connector",
  "t-membrane": "membrane",
  "t-dna": "dna",
  "t-frame": "frame",
  "add-rect": "rect",
  "add-ellipse": "ellipse",
  "add-line": "line",
  "add-plate": "plate",
  "toggle-grid": "grid-toggle",
  "toggle-snap": "snap-toggle",
  "toggle-motion-dock": "animate-toggle",
  preflight: "reviewer2",
  "personal-ai": "copilot",
  palette: "command-palette",
  sidebar: "toggle-sidebar",
  chrome: "theme-toggle",
  "zero-only": "cc0-only",
  "open-library": "expand-library",
});

/** Look up a tooltip entry by canonical ID or known alias. */
export function getTooltipEntry(id: string): TooltipEntry | undefined {
  return TOOLTIP_CATALOG[id] ?? TOOLTIP_CATALOG[TOOLTIP_ALIASES[id]];
}

/**
 * Format a shortcut badge for the user's OS.
 * Converts macOS symbols (⌘, ⇧, ⌥, ⌫) to readable Windows/Linux labels when `isMac` is false.
 */
export function formatTooltipShortcut(shortcut: string, isMac = true): string {
  if (isMac) return shortcut;
  return shortcut
    .replace(/⌘/g, "Ctrl+")
    .replace(/⇧/g, "Shift+")
    .replace(/⌥/g, "Alt+")
    .replace(/⌫/g, "Del")
    .replace(/\+\+/g, "+");
}
