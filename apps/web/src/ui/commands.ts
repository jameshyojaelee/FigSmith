// One command registry drives Header Search, Ribbon menus, tooltips, Cmd+K and the keymap (§2).
// Mod = Cmd on macOS, Ctrl elsewhere.
import { wasmRuntime } from "../bridge/engine";
import { env } from "../bridge/platform";
import { playbackStore } from "../motion/playbackStore";
import { canEmbedSelection, describeBreakApart } from "../scene/breakApart";
import { JOURNAL_SPECS, PALETTE_LABEL, PRESET_LABEL } from "../scene/registry";
import type { Palette, Preset } from "../scene/types";
import * as A from "../state/actions";
import {
  docStore,
  goHome,
  newBlankDocument,
  openShowcase,
  runUpdateCheck,
  selectStudioMode,
  studio,
  toast,
  toggleMotionDock,
  type Tool,
} from "../state/studio";
import { viewport } from "../state/viewport";
import { SHOWCASE_STARTERS } from "../templates/templates";

export type Command = {
  id: string;
  title: string;
  group: string;
  keys?: string;
  run: () => void;
  disabled?: () => string | null;
};

export function shortcutLabel(keys?: string): string {
  if (!keys) return "";
  return keys
    .split("+")
    .map((k) =>
      k === "Mod"
        ? env.isMac
          ? "⌘"
          : "Ctrl"
        : k === "Shift"
          ? env.isMac
            ? "⇧"
            : "Shift"
          : k === "Alt"
            ? env.isMac
              ? "⌥"
              : "Alt"
            : k,
    )
    .join(env.isMac ? "" : "+");
}

const fitDoc = () => viewport.fit(docStore.doc.artboard.widthMm, docStore.doc.artboard.heightMm);
const tool = (t: Tool) => () => studio.set({ tool: t });
const needDoc = () => (studio.get().hasActiveDoc ? null : "Open a figure first");
const needSel = () => (studio.get().selection.length ? null : "Select an object first");
const needWasm = () =>
  wasmRuntime.isReady()
    ? null
    : wasmRuntime.getState().status === "loading"
      ? "Loading Rust WASM engine…"
      : "Rust WASM unavailable in this environment";

export function buildCommands(): Command[] {
  const cmds: Command[] = [
    { id: "palette", title: "Search commands", group: "Help", keys: "Mod+K", run: () => studio.set({ paletteOpen: true }) },
    { id: "personal-ai", title: "Toggle Copilot & MCP Hub", group: "AI", keys: "Mod+J", run: () => studio.set({ aiDrawerOpen: !studio.get().aiDrawerOpen }) },
    { id: "go-home", title: "Go to Home Workspace", group: "File", run: () => goHome() },
    { id: "new-plate", title: "New Blank Figure (Manuscript Plate)", group: "File", keys: "Mod+N", run: () => newBlankDocument("plate") },
    { id: "new-pathway", title: "New Blank Figure (Schematic)", group: "File", run: () => newBlankDocument("pathway") },
    { id: "new-workflow", title: "New Blank Figure (Graphical Abstract)", group: "File", run: () => newBlankDocument("workflow") },
    { id: "generate-plate", title: "Build Journal Figure Plate…", group: "File", run: () => studio.set({ plateBuilderOpen: true }) },
    { id: "open-library", title: "Expand Full Medical Illustration Library…", group: "Insert", keys: "Mod+Shift+I", run: () => studio.set({ libraryOpen: true }) },
    { id: "open", title: "Open .figsmith / .figsmithz / .svg…", group: "File", keys: "Mod+O", run: () => void A.openDocument() },
    { id: "import-svg", title: "Import SVG (Illustrator / Inkscape)…", group: "File", run: () => void A.importSvgFile() },
    { id: "save", title: "Save", group: "File", keys: "Mod+S", run: () => void A.saveDocument(false) },
    { id: "save-as", title: "Save As…", group: "File", keys: "Mod+Shift+S", run: () => void A.saveDocument(true) },
    { id: "export-portable", title: "Export Portable Bundle (.figsmithz ZIP)", group: "File", run: () => void A.exportPortableBundle(), disabled: needWasm },
    { id: "export-hub", title: "Open Export & Handoff Hub…", group: "Export", keys: "Mod+E", run: () => studio.set({ exportHubOpen: true, exportHubTab: "journal" }) },
    { id: "export-svg", title: "Export Editable SVG (Illustrator / Inkscape)", group: "Export", run: () => void A.exportFigure("svg") },
    { id: "export-pdf", title: "Export Vector PDF (Type-42, Print)", group: "Export", keys: "Mod+Shift+E", run: () => void A.exportFigure("pdf"), disabled: needWasm },
    { id: "export-eps", title: "Export Vector EPS (RGB / CMYK)", group: "Export", run: () => void A.runExportRequest({ format: "eps", cmyk: false }) },
    { id: "export-pptx", title: "Export PowerPoint Slide (.pptx)", group: "Export", run: () => void A.runExportRequest({ format: "pptx" }) },
    { id: "export-tiff", title: "Export PLOS-PACE LZW TIFF · 300 DPI", group: "Export", run: () => void A.exportFigure("tiff", 300), disabled: needWasm },
    { id: "export-tiff600", title: "Export PLOS-PACE LZW TIFF · 600 DPI", group: "Export", run: () => void A.exportFigure("tiff", 600), disabled: needWasm },
    { id: "export-png", title: "Export PNG · 300 DPI", group: "Export", run: () => void A.exportFigure("png", 300) },
    { id: "export-png600", title: "Export PNG · 600 DPI", group: "Export", run: () => void A.exportFigure("png", 600) },
    {
      id: "export-motion-video",
      title: "Export Animated Video…",
      group: "Export",
      disabled: needDoc,
      run: () => {
        if (!studio.get().hasActiveDoc) return;
        playbackStore.pause();
        studio.set({ view: "studio", motionDockOpen: true, motionExportOpen: true });
      },
    },
    {
      id: "toggle-motion-dock",
      title: "Toggle Motion Studio Timeline",
      group: "Motion",
      keys: "Mod+Shift+M",
      disabled: needDoc,
      run: () => {
        if (!studio.get().hasActiveDoc) return;
        toggleMotionDock();
      },
    },
    {
      id: "preflight",
      title: "Open Reviewer #2 (Checks & Credits)",
      group: "Export",
      keys: "Mod+Shift+R",
      run: () => studio.set({ reviewerOpen: true, reviewerTab: "checks" }),
    },
    { id: "credits", title: "Copy Credits (Methods ledger)", group: "Export", run: () => void A.copyCredits("ledger") },
    { id: "legend", title: "Copy figure-legend credit", group: "Export", run: () => void A.copyCredits("legend") },
    { id: "undo", title: "Undo", group: "Edit", keys: "Mod+Z", run: () => docStore.undo(), disabled: () => (docStore.canUndo ? null : "Nothing to undo") },
    { id: "redo", title: "Redo", group: "Edit", keys: "Mod+Shift+Z", run: () => docStore.redo(), disabled: () => (docStore.canRedo ? null : "Nothing to redo") },
    { id: "copy-standard", title: "Copy Selection (PDF + PNG)", group: "Edit", keys: "Mod+C", run: () => void A.copySelection("standard") },
    { id: "copy-svg", title: "Copy for Adobe Illustrator (72 pt/in SVG)", group: "Edit", keys: "Mod+Shift+C", run: () => void A.copyForIllustratorAction() },
    { id: "copy-png", title: "Copy as 300-DPI PNG", group: "Edit", run: () => void A.copySelection("png_300dpi") },
    { id: "duplicate", title: "Duplicate", group: "Edit", keys: "Mod+D", run: A.duplicateSelection, disabled: needSel },
    { id: "delete", title: "Delete", group: "Edit", keys: "Backspace", run: A.deleteSelection, disabled: needSel },
    { id: "select-all", title: "Select All", group: "Edit", keys: "Mod+A", run: () => studio.set({ selection: docStore.doc.layers.flatMap((l) => l.roots) }) },
    { id: "group", title: "Group Selection", group: "Arrange", keys: "Mod+G", run: () => void A.groupSelection(), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects to group") },
    { id: "ungroup", title: "Ungroup Selection", group: "Arrange", keys: "Mod+Shift+G", run: () => void A.ungroupSelection(), disabled: needSel },
    { id: "bring-forward", title: "Arrange: Bring Forward", group: "Arrange", keys: "Mod+]", run: () => void A.arrangeSelection("forward"), disabled: needSel },
    { id: "send-backward", title: "Arrange: Send Backward", group: "Arrange", keys: "Mod+[", run: () => void A.arrangeSelection("backward"), disabled: needSel },
    { id: "bring-front", title: "Arrange: Bring to Front", group: "Arrange", keys: "Mod+Shift+]", run: () => void A.arrangeSelection("front"), disabled: needSel },
    { id: "send-back", title: "Arrange: Send to Back", group: "Arrange", keys: "Mod+Shift+[", run: () => void A.arrangeSelection("back"), disabled: needSel },
    { id: "align-left", title: "Align Left", group: "Arrange", run: () => void A.alignSelection("left"), disabled: needSel },
    { id: "align-cx", title: "Align Center Horizontally", group: "Arrange", run: () => void A.alignSelection("center-x"), disabled: needSel },
    { id: "align-right", title: "Align Right", group: "Arrange", run: () => void A.alignSelection("right"), disabled: needSel },
    { id: "align-top", title: "Align Top", group: "Arrange", run: () => void A.alignSelection("top"), disabled: needSel },
    { id: "align-cy", title: "Align Middle Vertically", group: "Arrange", run: () => void A.alignSelection("center-y"), disabled: needSel },
    { id: "align-bottom", title: "Align Bottom", group: "Arrange", run: () => void A.alignSelection("bottom"), disabled: needSel },
    { id: "dist-h", title: "Distribute Horizontally", group: "Arrange", run: () => void A.alignSelection("distribute-h"), disabled: () => (studio.get().selection.length >= 3 ? null : "Select 3+ objects") },
    { id: "dist-v", title: "Distribute Vertically", group: "Arrange", run: () => void A.alignSelection("distribute-v"), disabled: () => (studio.get().selection.length >= 3 ? null : "Select 3+ objects") },
    { id: "fit", title: "Zoom to Fit", group: "View", keys: "Mod+0", run: fitDoc },
    { id: "actual", title: "Zoom 100% (print size)", group: "View", keys: "Mod+1", run: () => viewport.actual(docStore.doc.artboard.widthMm, docStore.doc.artboard.heightMm) },
    { id: "zoom-in", title: "Zoom In", group: "View", keys: "Mod+=", run: () => viewport.zoomAt(1.25, viewport.get().cssW / 2, viewport.get().cssH / 2) },
    { id: "zoom-out", title: "Zoom Out", group: "View", keys: "Mod+-", run: () => viewport.zoomAt(0.8, viewport.get().cssW / 2, viewport.get().cssH / 2) },
    { id: "chrome", title: "Toggle Dark Studio / Light Print", group: "View", run: () => studio.set({ chrome: studio.get().chrome === "dark" ? "light" : "dark" }) },
    { id: "artboard-dark", title: "Artboard: Dark Presentation", group: "View", run: () => A.setArtboardBackground("#0F172A") },
    { id: "artboard-white", title: "Artboard: Print White #FFFFFF", group: "View", run: () => A.setArtboardBackground("#FFFFFF") },
    { id: "toggle-grid", title: "Toggle 1 mm Artboard Grid", group: "View", run: () => studio.set({ showGrid: !studio.get().showGrid }) },
    { id: "toggle-rulers", title: "Toggle Millimeter Rulers & Guides", group: "View", keys: "Mod+R", run: () => studio.set({ showRulers: !studio.get().showRulers }) },
    { id: "toggle-snap", title: "Toggle Snap to Objects", group: "View", run: () => studio.set({ snapEnabled: !studio.get().snapEnabled }) },
    { id: "proof-off", title: "Proof: Off", group: "View", run: () => studio.set({ proof: "off" }) },
    { id: "proof-protan", title: "Proof: Protanopia", group: "View", run: () => studio.set({ proof: "protanopia" }) },
    { id: "proof-deutan", title: "Proof: Deuteranopia", group: "View", run: () => studio.set({ proof: "deuteranopia" }) },
    { id: "proof-tritan", title: "Proof: Tritanopia", group: "View", run: () => studio.set({ proof: "tritanopia" }) },
    { id: "proof-gray", title: "Proof: Grayscale", group: "View", run: () => studio.set({ proof: "grayscale" }) },
    { id: "proof-cmyk", title: "Proof: CMYK Soft-Proof · estimate", group: "View", run: () => studio.set({ proof: "cmyk" }) },
    { id: "sidebar", title: "Toggle Sidebar", group: "View", keys: "Mod+\\", run: () => studio.set({ leftCollapsed: !studio.get().leftCollapsed }) },
    { id: "shortcuts", title: "Field Guide & Keyboard Shortcuts", group: "Help", keys: "Mod+/", run: () => studio.set({ guidebookOpen: true, guidebookChapter: null }) },
    { id: "check-updates", title: "Check for Updates…", group: "Help", run: () => void runUpdateCheck({ openDialog: true }) },
    {
      id: "find-icon",
      title: "Search Medical Illustrations",
      group: "Insert",
      keys: "Mod+I",
      run: () => {
        studio.set({ view: "studio", leftCollapsed: false, browserOpen: true });
        setTimeout(() => document.getElementById("icon-search")?.focus(), 30);
      },
    },
    { id: "t-select", title: "Select tool", group: "Tools", keys: "V", run: tool("select") },
    { id: "t-direct-select", title: "Direct Select (edit Bézier anchors & handles)", group: "Tools", keys: "A", run: tool("direct-select") },
    { id: "t-hand", title: "Hand tool (pan)", group: "Tools", keys: "H", run: tool("hand") },
    { id: "t-pen", title: "Pen tool (cubic Bézier paths)", group: "Tools", keys: "P", run: tool("pen") },
    { id: "t-pencil", title: "Pencil tool (freehand smooth curve)", group: "Tools", keys: "B", run: tool("pencil") },
    { id: "t-eyedropper", title: "Eyedropper (sample color & style)", group: "Tools", keys: "I", run: tool("eyedropper") },
    { id: "t-text", title: "Text tool", group: "Tools", keys: "T", run: tool("text") },
    { id: "t-connector", title: "Curved Arrow / SBGN Connector", group: "Tools", keys: "L", run: tool("connector") },
    { id: "t-connector-c", title: "Connector tool (alias)", group: "Tools", keys: "C", run: tool("connector") },
    { id: "t-membrane", title: "Membrane brush", group: "Tools", keys: "M", run: tool("membrane") },
    { id: "t-dna", title: "B-DNA brush", group: "Tools", keys: "D", run: tool("dna") },
    { id: "t-frame", title: "Panel Frame", group: "Tools", keys: "F", run: tool("frame") },
    { id: "t-polygon", title: "Draw Polygon", group: "Tools", run: tool("polygon") },
    { id: "t-star", title: "Draw Star", group: "Tools", run: tool("star") },
    { id: "t-bracket", title: "Draw Scientific Bracket", group: "Tools", run: tool("bracket") },
    { id: "t-callout", title: "Draw Annotation Callout", group: "Tools", run: tool("callout") },
    { id: "flip-h", title: "Flip Horizontal", group: "Arrange", run: () => void A.flipSelection("x"), disabled: needSel },
    { id: "flip-v", title: "Flip Vertical", group: "Arrange", run: () => void A.flipSelection("y"), disabled: needSel },
    { id: "rotate-cw", title: "Rotate +90° Clockwise", group: "Arrange", run: () => void A.rotateSelectionBy(90), disabled: needSel },
    { id: "rotate-ccw", title: "Rotate −90° Counter-Clockwise", group: "Arrange", run: () => void A.rotateSelectionBy(-90), disabled: needSel },
    { id: "convert-to-path", title: "Convert Shape to Editable Bézier Path", group: "Arrange", run: () => void A.convertSelectionToPath(), disabled: needSel },
    {
      id: "break-apart",
      title: "Break Apart / Expand (Release Compound Path)",
      group: "Arrange",
      keys: "Mod+Shift+B",
      run: () => void A.breakApartSelectionAction(),
      disabled: () => describeBreakApart(docStore.doc, studio.get().selection).disabledReason,
    },
    {
      id: "break-apart-flatten",
      title: "Break Apart & Flatten (Ungroup to Sibling Paths)",
      group: "Arrange",
      run: () => void A.breakApartSelectionAction({ flatten: true }),
      disabled: () => describeBreakApart(docStore.doc, studio.get().selection).disabledReason,
    },
    {
      id: "embed-panel-raster",
      title: "Embed Linked Image into Document",
      group: "Arrange",
      run: () => void A.embedSelectionAction("raster"),
      disabled: () => canEmbedSelection(docStore.doc, studio.get().selection).disabledReason,
    },
    {
      id: "embed-panel-vectors",
      title: "Embed Linked SVG as Editable Vectors",
      group: "Arrange",
      run: () => void A.embedSelectionAction("vectors"),
      disabled: () => {
        const cap = canEmbedSelection(docStore.doc, studio.get().selection);
        return cap.canEmbedVectors ? null : (cap.disabledReason ?? "Select a linked SVG panel");
      },
    },
    { id: "pathfinder-unite", title: "Pathfinder: Unite Shapes", group: "Arrange", run: () => void A.applyPathfinder("unite"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ shapes or paths") },
    { id: "pathfinder-subtract", title: "Pathfinder: Minus Front", group: "Arrange", run: () => void A.applyPathfinder("subtract"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ shapes or paths") },
    { id: "pathfinder-intersect", title: "Pathfinder: Intersect", group: "Arrange", run: () => void A.applyPathfinder("intersect"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ shapes or paths") },
    { id: "pathfinder-exclude", title: "Pathfinder: Exclude Overlap", group: "Arrange", run: () => void A.applyPathfinder("exclude"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ shapes or paths") },
    { id: "add-rect", title: "Insert Rectangle", group: "Insert", keys: "R", run: () => A.addBrush("rect") },
    { id: "add-ellipse", title: "Insert Ellipse", group: "Insert", keys: "O", run: () => A.addBrush("ellipse") },
    { id: "add-line", title: "Insert Vector Line", group: "Insert", keys: "Shift+L", run: () => A.addBrush("line") },
    { id: "add-plate", title: "Insert 96-well Microplate", group: "Insert", run: () => A.addBrush("plate") },
    { id: "add-membrane", title: "Insert Lipid Bilayer", group: "Insert", run: () => A.addBrush("membrane") },
    { id: "add-dna", title: "Insert B-DNA Helix", group: "Insert", run: () => A.addBrush("dna") },
    { id: "add-tube", title: "Insert Tube", group: "Insert", run: () => A.addBrush("tube") },
    { id: "add-flask", title: "Insert Flask", group: "Insert", run: () => A.addBrush("flask") },
    { id: "add-connector", title: "Connect Two Selected Objects", group: "Insert", run: () => A.addBrush("connector") },
    { id: "add-scalebar", title: "Add Calibrated Scale Bar", group: "Insert", run: () => A.addBrush("scalebar") },
    { id: "link-image", title: "Link Local PNG Panel…", group: "Insert", run: () => void A.linkLocalImage(null) },
    { id: "biosuite", title: "Open BioSuite Bridges", group: "Insert", run: () => studio.set({ biosuiteOpen: true }) },
    { id: "refresh", title: "Refresh All Linked Panels", group: "Insert", run: () => void A.refreshLinkedPanels() },
    {
      id: "zero-only",
      title: "Toggle Zero-Attribution · CC0/PD only",
      group: "Insert",
      run: () => {
        const z = !studio.get().zeroOnly;
        studio.set({ zeroOnly: z });
        toast(z ? "Zero-Attribution on: admitting CC0-1.0, PDM-1.0 and US-Gov-PD only." : "Zero-Attribution off.");
      },
    },
    { id: "mode-pathway", title: "Mode: Schematic", group: "Mode", run: () => selectStudioMode("pathway") },
    { id: "mode-plate", title: "Mode: Manuscript Plate", group: "Mode", run: () => selectStudioMode("plate") },
    { id: "mode-workflow", title: "Mode: Graphical Abstract", group: "Mode", run: () => selectStudioMode("workflow") },
  ];
  for (const p of Object.keys(PALETTE_LABEL) as Palette[]) {
    cmds.push({ id: `theme-${p}`, title: `Color Harmony: ${PALETTE_LABEL[p]}`, group: "Theme", run: () => A.applyTheme(p) });
  }
  cmds.push({ id: "theme-original", title: "Restore Original Shaded Artwork (all icons)", group: "Theme", run: () => A.setIconStyle("original", "all") });
  for (const p of Object.keys(JOURNAL_SPECS) as Preset[]) {
    cmds.push({ id: `preset-${p}`, title: `Journal: ${PRESET_LABEL[p]}`, group: "Journal", run: () => A.setPreset(p) });
  }
  for (const s of SHOWCASE_STARTERS) {
    cmds.push({ id: `showcase-${s.id}`, title: `Showcase: ${s.title}`, group: "Showcase", run: () => openShowcase(s.id) });
  }
  return cmds;
}

export const COMMANDS = buildCommands();

export function matches(e: KeyboardEvent, keys: string): boolean {
  const parts = keys.split("+");
  const key = parts[parts.length - 1];
  const mod = parts.includes("Mod");
  const shift = parts.includes("Shift");
  const alt = parts.includes("Alt");
  const modDown = env.isMac ? e.metaKey : e.ctrlKey;
  if (mod !== modDown || alt !== e.altKey) return false;
  if (!mod && (e.metaKey || e.ctrlKey)) return false;
  const k = e.key.length === 1 ? e.key.toUpperCase() : e.key;
  if (key === "=" && (k === "=" || k === "+")) return true;
  if (key === "]" && (k === "]" || (shift && k === "}"))) return shift === e.shiftKey;
  if (key === "[" && (k === "[" || (shift && k === "{"))) return shift === e.shiftKey;
  if (key.length === 1 && /[A-Z]/.test(key)) return k === key && shift === e.shiftKey;
  if (key === "Backspace") return (k === "Backspace" || k === "Delete") && !e.shiftKey;
  return k === key && (key === "\\" || key === "/" || key === "-" || shift === e.shiftKey);
}
