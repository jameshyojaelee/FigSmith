// One command registry drives toolbar menus, tooltips, Cmd+K and the keymap (§2).
// Mod = Cmd on macOS, Ctrl elsewhere.
import { wasmRuntime } from "../bridge/engine";
import { env } from "../bridge/platform";
import { PALETTE_LABEL, PLATE_PRESETS, PRESET_LABEL } from "../scene/registry";
import type { Palette } from "../scene/types";
import * as A from "../state/actions";
import { docStore, newBlankDocument, openTemplate, selectStudioMode, studio, toast, type Tool } from "../state/studio";
import { viewport } from "../state/viewport";
import { TEMPLATES } from "../templates/templates";

export type Command = {
  id: string;
  title: string;
  group: string;
  keys?: string; // e.g. "Mod+Shift+Z", "V"
  run: () => void;
  disabled?: () => string | null; // reason when disabled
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
const needSel = () => (studio.get().selection.length ? null : "Select an object first");
const needWasm = () =>
  wasmRuntime.isReady() ? null : wasmRuntime.getState().status === "loading" ? "Loading Rust WASM engine…" : "Rust WASM unavailable in this environment";

export function buildCommands(): Command[] {
  const cmds: Command[] = [
    { id: "palette", title: "Command Palette", group: "Help", keys: "Mod+K", run: () => studio.set({ paletteOpen: true }) },
    { id: "personal-ai", title: "Personal AI Copilot & MCP Setup", group: "AI", run: () => studio.set({ aiDrawerOpen: !studio.get().aiDrawerOpen }) },
    { id: "new-plate", title: "New Manuscript Plate", group: "File", keys: "Mod+N", run: () => newBlankDocument("plate") },
    { id: "new-pathway", title: "New Pathway & Mechanism", group: "File", run: () => newBlankDocument("pathway") },
    { id: "new-workflow", title: "New Workflow & Graphical Abstract", group: "File", run: () => newBlankDocument("workflow") },
    { id: "templates", title: "New from Template… (30 Curated)", group: "File", keys: "Mod+Shift+N", run: () => studio.set({ leftTab: "templates", browserOpen: true }) },
    {
      id: "generate-plate",
      title: "Generate Journal Figure Plate…",
      group: "File",
      run: () => studio.set({ plateBuilderOpen: true }),
    },
    {
      id: "open-library",
      title: "Expand Full Icon Library…",
      group: "Insert",
      keys: "Mod+Shift+I",
      run: () => studio.set({ libraryOpen: true }),
    },
    { id: "open", title: "Open .figsmith / .figsmithz…", group: "File", keys: "Mod+O", run: () => void A.openDocument() },
    { id: "import-svg", title: "Import SVG (Illustrator / Artcraft / Inkscape)…", group: "File", run: () => void A.importSvgFile() },
    { id: "save", title: "Save", group: "File", keys: "Mod+S", run: () => void A.saveDocument(false) },
    { id: "save-as", title: "Save As…", group: "File", keys: "Mod+Shift+S", run: () => void A.saveDocument(true) },
    { id: "export-portable", title: "Export Portable Bundle (.figsmithz ZIP)", group: "File", run: () => void A.exportPortableBundle(), disabled: needWasm },
    { id: "export-svg", title: "Export Editable SVG (Illustrator / Artcraft / Inkscape)", group: "Export", keys: "Mod+E", run: () => void A.exportFigure("svg") },
    { id: "export-pdf", title: "Export Vector PDF (Type-42, Illustrator / Print)", group: "Export", keys: "Mod+Shift+E", run: () => void A.exportFigure("pdf"), disabled: needWasm },
    { id: "export-tiff", title: "Export PLOS-PACE LZW TIFF · 300 DPI", group: "Export", run: () => void A.exportFigure("tiff", 300), disabled: needWasm },
    { id: "export-tiff600", title: "Export PLOS-PACE LZW TIFF · 600 DPI", group: "Export", run: () => void A.exportFigure("tiff", 600), disabled: needWasm },
    { id: "export-png", title: "Export PNG · 300 DPI", group: "Export", run: () => void A.exportFigure("png", 300) },
    { id: "export-png600", title: "Export PNG · 600 DPI", group: "Export", run: () => void A.exportFigure("png", 600) },
    { id: "preflight", title: "Run Preflight", group: "Export", keys: "Mod+Shift+R", run: () => studio.set({ inspectorOpen: true }) },
    { id: "credits", title: "Copy Credits (ledger)", group: "Export", run: () => void A.copyCredits("ledger") },
    { id: "legend", title: "Copy figure-legend credit", group: "Export", run: () => void A.copyCredits("legend") },
    { id: "undo", title: "Undo", group: "Edit", keys: "Mod+Z", run: () => docStore.undo(), disabled: () => (docStore.canUndo ? null : "Nothing to undo") },
    { id: "redo", title: "Redo", group: "Edit", keys: "Mod+Shift+Z", run: () => docStore.redo(), disabled: () => (docStore.canRedo ? null : "Nothing to redo") },
    { id: "copy-standard", title: "Copy Selection (PDF + PNG)", group: "Edit", keys: "Mod+C", run: () => void A.copySelection("standard") },
    { id: "copy-svg", title: "Copy as Editable SVG", group: "Edit", keys: "Mod+Shift+C", run: () => void A.copySelection("editable_svg") },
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
    { id: "align-left", title: "Align Left", group: "Arrange", run: () => void A.alignSelection("left"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects") },
    { id: "align-cx", title: "Align Center Horizontally", group: "Arrange", run: () => void A.alignSelection("center-x"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects") },
    { id: "align-right", title: "Align Right", group: "Arrange", run: () => void A.alignSelection("right"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects") },
    { id: "align-top", title: "Align Top", group: "Arrange", run: () => void A.alignSelection("top"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects") },
    { id: "align-cy", title: "Align Middle Vertically", group: "Arrange", run: () => void A.alignSelection("center-y"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects") },
    { id: "align-bottom", title: "Align Bottom", group: "Arrange", run: () => void A.alignSelection("bottom"), disabled: () => (studio.get().selection.length >= 2 ? null : "Select 2+ objects") },
    { id: "dist-h", title: "Distribute Horizontally", group: "Arrange", run: () => void A.alignSelection("distribute-h"), disabled: () => (studio.get().selection.length >= 3 ? null : "Select 3+ objects") },
    { id: "dist-v", title: "Distribute Vertically", group: "Arrange", run: () => void A.alignSelection("distribute-v"), disabled: () => (studio.get().selection.length >= 3 ? null : "Select 3+ objects") },
    { id: "fit", title: "Zoom to Fit", group: "View", keys: "Mod+0", run: fitDoc },
    { id: "actual", title: "Zoom 100% (print size)", group: "View", keys: "Mod+1", run: () => viewport.actual(docStore.doc.artboard.widthMm, docStore.doc.artboard.heightMm) },
    { id: "zoom-in", title: "Zoom In", group: "View", keys: "Mod+=", run: () => viewport.zoomAt(1.25, viewport.get().cssW / 2, viewport.get().cssH / 2) },
    { id: "zoom-out", title: "Zoom Out", group: "View", keys: "Mod+-", run: () => viewport.zoomAt(0.8, viewport.get().cssW / 2, viewport.get().cssH / 2) },
    { id: "chrome", title: "Toggle Light / Dark Chrome", group: "View", run: () => studio.set({ chrome: studio.get().chrome === "dark" ? "light" : "dark" }) },
    { id: "artboard-dark", title: "Artboard: Dark Slide #0F172A", group: "View", run: () => A.setArtboardBackground("#0F172A") },
    { id: "artboard-white", title: "Artboard: Journal Print White #FFFFFF", group: "View", run: () => A.setArtboardBackground("#FFFFFF") },
    { id: "toggle-grid", title: "Toggle Artboard Millimeter Grid", group: "View", run: () => studio.set({ showGrid: !studio.get().showGrid }) },
    { id: "proof-off", title: "Proof: Off", group: "View", run: () => studio.set({ proof: "off" }) },
    { id: "proof-protan", title: "Proof: Protanopia", group: "View", run: () => studio.set({ proof: "protanopia" }) },
    { id: "proof-deutan", title: "Proof: Deuteranopia", group: "View", run: () => studio.set({ proof: "deuteranopia" }) },
    { id: "proof-tritan", title: "Proof: Tritanopia", group: "View", run: () => studio.set({ proof: "tritanopia" }) },
    { id: "proof-gray", title: "Proof: Grayscale", group: "View", run: () => studio.set({ proof: "grayscale" }) },
    { id: "proof-cmyk", title: "Proof: CMYK Soft-Proof · estimate", group: "View", run: () => studio.set({ proof: "cmyk" }) },
    { id: "sidebar", title: "Toggle Library", group: "View", keys: "Mod+\\", run: () => studio.set({ browserOpen: !studio.get().browserOpen }) },
    { id: "shortcuts", title: "Keyboard Shortcuts", group: "Help", keys: "Mod+/", run: () => studio.set({ shortcutsOpen: true }) },
    {
      id: "find-icon",
      title: "Find Icon",
      group: "Insert",
      keys: "Mod+I",
      run: () => {
        studio.set({ leftTab: "icons", browserOpen: true });
        setTimeout(() => document.getElementById("icon-search")?.focus(), 30);
      },
    },
    { id: "t-select", title: "Select tool", group: "Tools", keys: "V", run: tool("select") },
    { id: "t-hand", title: "Hand tool (pan)", group: "Tools", keys: "H", run: tool("hand") },
    { id: "t-text", title: "Text tool", group: "Tools", keys: "T", run: tool("text") },
    { id: "t-connector", title: "Connector tool (SBGN)", group: "Tools", keys: "L", run: tool("connector") },
    { id: "t-connector-c", title: "Connector tool (alias)", group: "Tools", keys: "C", run: tool("connector") },
    { id: "t-membrane", title: "Membrane brush", group: "Tools", keys: "M", run: tool("membrane") },
    { id: "t-dna", title: "B-DNA brush", group: "Tools", keys: "D", run: tool("dna") },
    { id: "t-frame", title: "Panel Frame", group: "Tools", keys: "F", run: tool("frame") },
    { id: "add-rect", title: "Insert Rectangle / Rounded Box", group: "Insert", keys: "R", run: () => A.addBrush("rect") },
    { id: "add-ellipse", title: "Insert Ellipse", group: "Insert", keys: "O", run: () => A.addBrush("ellipse") },
    { id: "add-line", title: "Insert Vector Line", group: "Insert", keys: "Shift+L", run: () => A.addBrush("line") },
    { id: "add-plate", title: "Insert 96-well microplate", group: "Insert", run: () => A.addBrush("plate") },
    { id: "add-membrane", title: "Insert lipid bilayer", group: "Insert", run: () => A.addBrush("membrane") },
    { id: "add-dna", title: "Insert B-DNA helix", group: "Insert", run: () => A.addBrush("dna") },
    { id: "add-tube", title: "Insert tube", group: "Insert", run: () => A.addBrush("tube") },
    { id: "add-flask", title: "Insert flask", group: "Insert", run: () => A.addBrush("flask") },
    { id: "add-connector", title: "Connect two selected objects", group: "Insert", run: () => A.addBrush("connector") },
    { id: "add-scalebar", title: "Add calibrated scale bar", group: "Insert", run: () => A.addBrush("scalebar") },
    { id: "link-image", title: "Link local PNG panel…", group: "Insert", run: () => void A.linkLocalImage(null) },
    { id: "refresh", title: "Refresh All linked panels", group: "Insert", run: () => void A.refreshLinkedPanels() },
    {
      id: "zero-only",
      title: "Toggle Zero-Attribution · CC0/PD only",
      group: "Insert",
      run: () => {
        const z = !studio.get().zeroOnly;
        studio.set({ zeroOnly: z });
        toast(z ? "Zero-Attribution on: search, templates and new insertions admit CC0-1.0, PDM-1.0 and verified US-Gov-PD only." : "Zero-Attribution off.");
      },
    },
    { id: "mode-plate", title: "Mode: Manuscript Plate", group: "Mode", run: () => selectStudioMode("plate") },
    { id: "mode-pathway", title: "Mode: Pathway & Mechanism", group: "Mode", run: () => selectStudioMode("pathway") },
    { id: "mode-workflow", title: "Mode: Workflow & Graphical Abstract", group: "Mode", run: () => selectStudioMode("workflow") },
  ];
  for (const p of Object.keys(PALETTE_LABEL) as Palette[]) {
    cmds.push({ id: `theme-${p}`, title: `Theme Recolor: ${PALETTE_LABEL[p]}`, group: "Theme", run: () => A.applyTheme(p) });
  }
  cmds.push({ id: "theme-original", title: "Theme Recolor: Original Artist (all icons)", group: "Theme", run: () => A.setIconStyle("original", "all") });
  for (const p of PLATE_PRESETS) cmds.push({ id: `preset-${p}`, title: `Journal: ${PRESET_LABEL[p]}`, group: "Journal", run: () => A.setPreset(p) });
  cmds.push({ id: "preset-cell-ga", title: `Journal: ${PRESET_LABEL["cell-graphical-abstract"]}`, group: "Journal", run: () => A.setPreset("cell-graphical-abstract") });
  cmds.push({ id: "preset-elsevier-ga", title: `Journal: ${PRESET_LABEL["elsevier-graphical-abstract"]}`, group: "Journal", run: () => A.setPreset("elsevier-graphical-abstract") });
  for (const t of TEMPLATES) cmds.push({ id: `tpl-${t.id}`, title: `Template: ${t.title}`, group: "Templates", run: () => openTemplate(t.id) });
  return cmds;
}

export const COMMANDS = buildCommands();

/** Match a KeyboardEvent against "Mod+Shift+Z"-style chords. */
export function matches(e: KeyboardEvent, keys: string): boolean {
  const parts = keys.split("+");
  const key = parts[parts.length - 1];
  const mod = parts.includes("Mod"),
    shift = parts.includes("Shift"),
    alt = parts.includes("Alt");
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
