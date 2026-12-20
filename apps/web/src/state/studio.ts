// Studio UI state (per window). The scene itself lives in DocStore; chrome,
// proof, camera and mode never dirty the file (§1 "four independent choices").
import { useSyncExternalStore } from "react";
import type { FileSystemFileHandleLike, PrivacyTier } from "../bridge/platform";
import { creditFor, type IconCategoryId } from "../catalog/catalog";
import type { CvdMode } from "../color/color";
import { emptyDoc } from "../scene/factory";
import { DocStore } from "../scene/store";
import type { ConnectorKind, Id, Target } from "../scene/types";
import {
  curatedModeToStudioMode,
  fetchCuratedTemplateDoc,
  TEMPLATES,
  type CuratedTemplateEntry,
  type StudioMode,
} from "../templates/templates";
import { viewport } from "./viewport";

export type Tool = "select" | "hand" | "text" | "connector" | "membrane" | "dna" | "frame";
export type LeftTab = "icons" | "brushes" | "biosuite" | "layers" | "templates";
export type Proof = "off" | CvdMode | "cmyk";
export type SaveState = "new" | "disk" | "downloaded" | "opened";

export type StudioState = {
  chrome: "dark" | "light";
  mode: StudioMode;
  tool: Tool;
  selection: Id[];
  leftTab: LeftTab;
  browserOpen: boolean;
  inspectorOpen: boolean;
  aiDrawerOpen: boolean;
  privacyTier: PrivacyTier;
  showGrid: boolean;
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
  iconFocusedId: string | null;
  libraryOpen: boolean;
  plateBuilderOpen: boolean;
  selectionBarDockedInInspector: boolean;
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
    /* private mode */
  }
}

let state: StudioState = {
  chrome: loadPref<"dark" | "light">("chrome", "dark"),
  mode: "plate",
  tool: "select",
  selection: [],
  leftTab: "icons",
  browserOpen: false,
  inspectorOpen: false,
  aiDrawerOpen: false,
  privacyTier: loadPref<PrivacyTier>("privacyTier", "open_local_default"),
  showGrid: false,
  zeroOnly: false,
  proof: "off",
  showOriginal: false,
  paletteOpen: false,
  started: loadPref("started", false),
  target: { format: "svg", dpi: null },
  fileName: "Figure 1.figsmith",
  fileHandle: null,
  saveState: "new",
  toast: null,
  connectorKind: "activation",
  editingText: null,
  focusBox: null,
  shortcutsOpen: false,
  creditsOpen: false,
  iconQuery: "",
  iconCategory: "featured",
  iconFocusedId: null,
  libraryOpen: false,
  plateBuilderOpen: false,
  selectionBarDockedInInspector: false,
};
const listeners = new Set<() => void>();

export const studio = {
  get: () => state,
  set(patch: Partial<StudioState>) {
    state = { ...state, ...patch };
    if ("chrome" in patch) savePref("chrome", state.chrome);
    if ("started" in patch) savePref("started", state.started);
    if ("privacyTier" in patch) savePref("privacyTier", state.privacyTier);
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

// One document per window. Starts on the Plate template so the Studio is alive on Day 1.
export const docStore = new DocStore(TEMPLATES[0].build(), creditFor);
export function useDoc() {
  return useSyncExternalStore(docStore.subscribe, docStore.getSnapshot);
}

export function selectStudioMode(mode: StudioMode) {
  studio.set({
    mode,
    leftTab: mode === "pathway" ? "icons" : "templates",
  });
}

export function newBlankDocument(mode: StudioMode) {
  const preset = mode === "workflow" ? "cell-graphical-abstract" : "nature-2col";
  docStore.replace(emptyDoc(`figure-${Date.now().toString(36)}`, preset, preset === "cell-graphical-abstract" ? 101.6 : 135));
  studio.set({
    mode,
    selection: [],
    fileName: "Untitled.figsmith",
    fileHandle: null,
    saveState: "new",
    started: true,
    leftTab: mode === "plate" ? "templates" : mode === "pathway" ? "icons" : "templates",
  });
}

export function openTemplate(id: string) {
  const t = TEMPLATES.find((x) => x.id === id);
  if (!t) return;
  const nextDoc = t.build();
  docStore.replace(nextDoc);
  studio.set({ mode: t.mode, selection: [], fileName: `${t.title}.figsmith`, fileHandle: null, saveState: "new", started: true });
  viewport.fit(nextDoc.artboard.widthMm, nextDoc.artboard.heightMm);
}

export async function openCuratedTemplate(entry: CuratedTemplateEntry) {
  try {
    const nextDoc = await fetchCuratedTemplateDoc(entry);
    docStore.replace(nextDoc);
    studio.set({
      mode: curatedModeToStudioMode(entry.mode),
      selection: [],
      fileName: `${entry.documentId}.figsmith`,
      fileHandle: null,
      saveState: "new",
      started: true,
    });
    viewport.fit(nextDoc.artboard.widthMm, nextDoc.artboard.heightMm);
    toast(`Opened template: ${entry.title} (${entry.journalPreset}).`);
  } catch (e) {
    toast(`Could not load template ${entry.title}: ${(e as Error).message}`, "error");
  }
}
