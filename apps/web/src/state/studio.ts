// V2 Bio for Humanity Studio state (per window).
// The scene lives in DocStore; view, chrome, proof, camera and mode never dirty the file.
import { useSyncExternalStore } from "react";
import type { FileSystemFileHandleLike, PrivacyTier } from "../bridge/platform";
import { creditFor, type IconCategoryId } from "../catalog/catalog";
import type { CvdMode } from "../color/color";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import { emptyDoc } from "../scene/factory";
import { DocStore } from "../scene/store";
import type { ConnectorKind, FigSmithDocV1, Id, Preset, Target } from "../scene/types";
import { validateDoc } from "../scene/validate";
import {
  curatedModeToStudioMode,
  fetchCuratedTemplateDoc,
  resolveTemplateById,
  SHOWCASE_STARTERS,
  TEMPLATES,
  type CuratedTemplateEntry,
  type StudioMode,
} from "../templates/templates";
import { viewport } from "./viewport";

export type Tool = "select" | "hand" | "text" | "connector" | "membrane" | "dna" | "frame";
export type LeftTab = "icons" | "brushes" | "biosuite" | "layers" | "templates";
export type InspectorTab = "design" | "canvas" | "layers";
export type ReviewerTab = "checks" | "credits";
export type Proof = "off" | CvdMode | "cmyk";
export type SaveState = "new" | "disk" | "downloaded" | "opened";
export type IconStyleFilter = "all" | "editorial" | "studio";
export type RenderStyle = "studio" | "editorial";

export type RecentDocEntry = {
  id: string;
  title: string;
  preset: Preset;
  widthMm: number;
  heightMm: number;
  updatedAt: number;
  docJson: string;
};

export type StudioState = {
  view: "home" | "studio";
  homeSection: "home" | "recent";
  hasActiveDoc: boolean;
  chrome: "dark" | "light";
  mode: StudioMode;
  tool: Tool;
  selection: Id[];
  leftTab: LeftTab;
  leftCollapsed: boolean;
  leftWidth: number;
  browserOpen: boolean;
  inspectorTab: InspectorTab;
  inspectorOpen: boolean;
  inspectorHidden: boolean;
  inspectorWidth: number;
  reviewerOpen: boolean;
  reviewerTab: ReviewerTab;
  biosuiteOpen: boolean;
  aiDrawerOpen: boolean;
  privacyTier: PrivacyTier;
  showGrid: boolean;
  snapEnabled: boolean;
  zeroOnly: boolean;
  proof: Proof;
  showOriginal: boolean;
  paletteOpen: boolean;
  started: boolean;
  target: Target;
  fileName: string;
  fileHandle: FileSystemFileHandleLike | null;
  saveState: SaveState;
  toast: { text: string; tone: "info" | "warn" | "error" } | null;
  connectorKind: ConnectorKind;
  editingText: Id | null;
  focusBox: { x: number; y: number; w: number; h: number } | null;
  shortcutsOpen: boolean;
  creditsOpen: boolean;
  iconQuery: string;
  iconCategory: IconCategoryId;
  iconStyle: IconStyleFilter;
  renderStyle: RenderStyle;
  iconFocusedId: string | null;
  libraryOpen: boolean;
  plateBuilderOpen: boolean;
  selectionBarDockedInInspector: boolean;
  recentDocs: RecentDocEntry[];
};

function loadPref<T>(key: string, fallback: T): T {
  try {
    const v = localStorage.getItem(`figsmith.${key}`);
    return v === null ? fallback : (JSON.parse(v) as T);
  } catch {
    return fallback;
  }
}
function savePref(key: string, v: unknown) {
  try {
    localStorage.setItem(`figsmith.${key}`, JSON.stringify(v));
  } catch {
    /* private mode or quota */
  }
}

function initialBootView(): { view: "home" | "studio"; hasActiveDoc: boolean } {
  if (typeof window === "undefined") return { view: "studio", hasActiveDoc: true };
  try {
    const params = new URLSearchParams(window.location.search);
    const v = params.get("view");
    if (v === "home" || params.get("start") === "1") return { view: "home", hasActiveDoc: false };
    if (v === "studio" || params.has("template") || params.get("start") === "0") {
      return { view: "studio", hasActiveDoc: true };
    }
  } catch {
    /* ignore */
  }
  return { view: "home", hasActiveDoc: false };
}

const boot = initialBootView();

let state: StudioState = {
  view: boot.view,
  homeSection: "home",
  hasActiveDoc: boot.hasActiveDoc,
  chrome: loadPref<"dark" | "light">("chrome", "dark"),
  mode: "plate",
  tool: "select",
  selection: [],
  leftTab: "icons",
  leftCollapsed: false,
  leftWidth: loadPref<number>("leftWidth", 260),
  browserOpen: false,
  inspectorTab: "canvas",
  inspectorOpen: false,
  inspectorHidden: false,
  inspectorWidth: loadPref<number>("inspectorWidth", 320),
  reviewerOpen: false,
  reviewerTab: "checks",
  biosuiteOpen: false,
  aiDrawerOpen: false,
  privacyTier: loadPref<PrivacyTier>("privacyTier", "open_local_default"),
  showGrid: false,
  snapEnabled: true,
  zeroOnly: false,
  proof: "off",
  showOriginal: false,
  paletteOpen: false,
  started: true,
  target: { format: "svg", dpi: null },
  fileName: "Drug mechanism & viability.figsmith",
  fileHandle: null,
  saveState: "new",
  toast: null,
  connectorKind: "activation",
  editingText: null,
  focusBox: null,
  shortcutsOpen: false,
  creditsOpen: false,
  iconQuery: "",
  iconCategory: "all",
  iconStyle: "all",
  renderStyle: loadPref<RenderStyle>("renderStyle", "studio"),
  iconFocusedId: null,
  libraryOpen: false,
  plateBuilderOpen: false,
  selectionBarDockedInInspector: false,
  recentDocs: loadPref<RecentDocEntry[]>("recentDocs", []),
};
const listeners = new Set<() => void>();

export const studio = {
  get: () => state,
  set(patch: Partial<StudioState>) {
    const next = { ...state, ...patch };
    // §3 contextual Inspector tab switching:
    // Selecting art opens Design unless user is navigating Layers; clearing selection returns Design -> Canvas.
    if ("selection" in patch && !("inspectorTab" in patch)) {
      const selLen = patch.selection?.length ?? 0;
      if (selLen > 0 && state.inspectorTab !== "layers") {
        next.inspectorTab = "design";
      } else if (selLen === 0 && state.inspectorTab === "design") {
        next.inspectorTab = "canvas";
      }
    }
    state = next;
    if ("chrome" in patch) savePref("chrome", state.chrome);
    if ("started" in patch) savePref("started", state.started);
    if ("privacyTier" in patch) savePref("privacyTier", state.privacyTier);
    if ("renderStyle" in patch) savePref("renderStyle", state.renderStyle);
    if ("leftWidth" in patch) savePref("leftWidth", state.leftWidth);
    if ("inspectorWidth" in patch) savePref("inspectorWidth", state.inspectorWidth);
    if ("recentDocs" in patch) savePref("recentDocs", state.recentDocs);
    listeners.forEach((l) => l());
  },
  subscribe(fn: () => void) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
};

let toastTimer: ReturnType<typeof setTimeout> | undefined;
export function toast(text: string, tone: "info" | "warn" | "error" = "info") {
  studio.set({ toast: { text, tone } });
  if (toastTimer !== undefined) clearTimeout(toastTimer);
  toastTimer = globalThis.setTimeout(() => studio.set({ toast: null }), 4200);
}

export function useStudio<T>(sel: (s: StudioState) => T): T {
  return useSyncExternalStore(studio.subscribe, () => sel(state));
}

// One document per window. Starts with a live editable showcase figure in DocStore.
export const docStore = new DocStore(TEMPLATES[0].build(), creditFor);
export function useDoc() {
  return useSyncExternalStore(docStore.subscribe, docStore.getSnapshot);
}

export function recordRecentDoc(doc: FigSmithDocV1) {
  try {
    const json = encodeCanonical(doc);
    if (json.length > 260_000) return;
    const entry: RecentDocEntry = {
      id: doc.documentId,
      title: doc.title,
      preset: doc.journalPreset,
      widthMm: doc.artboard.widthMm,
      heightMm: doc.artboard.heightMm,
      updatedAt: Date.now(),
      docJson: json,
    };
    const next = [entry, ...state.recentDocs.filter((r) => r.id !== doc.documentId)].slice(0, 8);
    studio.set({ recentDocs: next });
  } catch {
    /* ignore storage limits */
  }
}

export function confirmReplaceUnsaved(): boolean {
  if (!state.hasActiveDoc || !docStore.dirty) return true;
  if (typeof window === "undefined" || typeof window.confirm !== "function") return true;
  return window.confirm(`Replace unsaved edits in “${docStore.doc.title}”?`);
}

export function goHome() {
  if (state.hasActiveDoc) recordRecentDoc(docStore.doc);
  studio.set({ view: "home", reviewerOpen: false });
}

export function resumeDocument() {
  if (!state.hasActiveDoc) return;
  studio.set({ view: "studio" });
}

/** Mode changes preserve current document content (§2). */
export function selectStudioMode(mode: StudioMode) {
  studio.set({ mode });
}

export function newBlankDocument(mode: StudioMode, skipConfirm = false) {
  if (!skipConfirm && !confirmReplaceUnsaved()) return;
  const preset = mode === "workflow" ? "cell-graphical-abstract" : "nature-2col";
  const nextDoc = emptyDoc(
    `figure-${Date.now().toString(36)}`,
    preset,
    preset === "cell-graphical-abstract" ? 101.6 : 120,
    "Untitled Figure",
  );
  docStore.replace(nextDoc);
  studio.set({
    view: "studio",
    hasActiveDoc: true,
    mode,
    selection: [],
    inspectorTab: "canvas",
    fileName: "Untitled Figure.figsmith",
    fileHandle: null,
    saveState: "new",
    started: true,
    reviewerOpen: false,
  });
  viewport.fit(nextDoc.artboard.widthMm, nextDoc.artboard.heightMm);
  recordRecentDoc(nextDoc);
}

/** Fork a live editable copy of any of the 6 Showcase figures directly into Studio at Fit. */
export function openShowcase(id: string, skipConfirm = false) {
  const s = SHOWCASE_STARTERS.find((x) => x.id === id);
  if (!s) return;
  if (!skipConfirm && !confirmReplaceUnsaved()) return;
  const built = s.build();
  const forked: FigSmithDocV1 = {
    ...built,
    documentId: `${built.documentId}-${Date.now().toString(36)}`,
  };
  docStore.replace(forked);
  studio.set({
    view: "studio",
    hasActiveDoc: true,
    mode: s.mode,
    renderStyle: "studio",
    selection: [],
    inspectorTab: "canvas",
    fileName: `${s.title}.figsmith`,
    fileHandle: null,
    saveState: "new",
    started: true,
    reviewerOpen: false,
  });
  viewport.fit(forked.artboard.widthMm, forked.artboard.heightMm);
  recordRecentDoc(forked);
}

export async function openEditorialFigure(
  id: string,
  title: string,
  filePath: string,
  skipConfirm = false,
) {
  if (!skipConfirm && !confirmReplaceUnsaved()) return;
  try {
    const base = import.meta.env?.BASE_URL ?? "./";
    const resp = await fetch(`${base}${filePath.replace(/^\/+/, "")}`);
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const text = await resp.text();
    const parsed = validateDoc(parseStrict(text));
    const forked: FigSmithDocV1 = {
      ...parsed,
      documentId: `${id}-${Date.now().toString(36)}`,
    };
    docStore.replace(forked);
    studio.set({
      view: "studio",
      hasActiveDoc: true,
      mode: "plate",
      renderStyle: "editorial",
      iconStyle: "editorial",
      selection: [],
      inspectorTab: "canvas",
      fileName: `${title}.figsmith`,
      fileHandle: null,
      saveState: "new",
      started: true,
      reviewerOpen: false,
    });
    viewport.fit(forked.artboard.widthMm, forked.artboard.heightMm);
    recordRecentDoc(forked);
  } catch (e) {
    toast(`Could not load editorial figure: ${(e as Error).message}`, "error");
  }
}

export function openRecentDoc(entry: RecentDocEntry) {
  if (!confirmReplaceUnsaved()) return;
  try {
    const parsed = validateDoc(parseStrict(entry.docJson));
    docStore.replace(parsed);
    studio.set({
      view: "studio",
      hasActiveDoc: true,
      selection: [],
      inspectorTab: "canvas",
      fileName: `${parsed.title}.figsmith`,
      fileHandle: null,
      saveState: "opened",
      started: true,
      reviewerOpen: false,
    });
    viewport.fit(parsed.artboard.widthMm, parsed.artboard.heightMm);
  } catch (e) {
    toast(`Could not reopen recent file: ${(e as Error).message}`, "error");
  }
}

export function openTemplate(id: string) {
  const t = resolveTemplateById(id) ?? TEMPLATES.find((x) => x.id === id);
  if (!t) return;
  const nextDoc = t.build();
  docStore.replace(nextDoc);
  studio.set({
    view: "studio",
    hasActiveDoc: true,
    mode: t.mode,
    selection: [],
    inspectorTab: "canvas",
    fileName: `${t.title}.figsmith`,
    fileHandle: null,
    saveState: "new",
    started: true,
    reviewerOpen: false,
  });
  viewport.fit(nextDoc.artboard.widthMm, nextDoc.artboard.heightMm);
  recordRecentDoc(nextDoc);
}

export async function openCuratedTemplate(entry: CuratedTemplateEntry) {
  try {
    const nextDoc = await fetchCuratedTemplateDoc(entry);
    docStore.replace(nextDoc);
    studio.set({
      view: "studio",
      hasActiveDoc: true,
      mode: curatedModeToStudioMode(entry.mode),
      selection: [],
      inspectorTab: "canvas",
      fileName: `${entry.documentId}.figsmith`,
      fileHandle: null,
      saveState: "new",
      started: true,
      reviewerOpen: false,
    });
    viewport.fit(nextDoc.artboard.widthMm, nextDoc.artboard.heightMm);
    recordRecentDoc(nextDoc);
    toast(`Opened template: ${entry.title} (${entry.journalPreset}).`);
  } catch (e) {
    toast(`Could not load template ${entry.title}: ${(e as Error).message}`, "error");
  }
}
