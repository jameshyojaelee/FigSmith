// V2 Bio for Humanity Studio state (per window) with multi-document tabs.
// Each open tab preserves its own DocStore snapshot (document + undo/redo + dirty state),
// viewport camera, selection, studio mode, and Editorial/Studio rendering style.
import { useSyncExternalStore } from "react";
import {
  checkForAppUpdate,
  DEFAULT_SYSTEM_FONTS,
  installAppUpdate,
  type AppUpdateInfo,
  type FileSystemFileHandleLike,
  type McpDocSyncEvent,
  type PrivacyTier,
  type UpdateProgressPayload,
} from "../bridge/platform";
import { creditFor, type IconCategoryId } from "../catalog/catalog";
import type { CvdMode } from "../color/color";
import { playbackStore } from "../motion/playbackStore";
import { MOTION_PRESETS } from "../motion/types";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import { emptyDoc } from "../scene/factory";
import { DocStore, type DocStoreSnapshot } from "../scene/store";
import type { ConnectorKind, FigSmithDocV1, Id, Preset, Target } from "../scene/types";
import { validateDoc } from "../scene/validate";
import {
  curatedModeToStudioMode,
  fetchCuratedTemplateDoc,
  loadCuratedTemplatesIndex,
  resolveTemplateById,
  SHOWCASE_STARTERS,
  TEMPLATES,
  type CuratedTemplateEntry,
  type StudioMode,
} from "../templates/templates";
import { buildFlawedReviewer2DemoDoc, shouldLaunchReviewer2Demo } from "../ui/Reviewer2DemoTour";
import type { DistanceReadout, EqualSpacingGuide, SmartGuideLine } from "../ui/smartGuides";
import { viewport } from "./viewport";

export type Tool =
  | "select"
  | "direct-select"
  | "hand"
  | "pen"
  | "pencil"
  | "eyedropper"
  | "text"
  | "connector"
  | "membrane"
  | "dna"
  | "frame"
  | "polygon"
  | "star"
  | "bracket"
  | "callout"
  | "scissors"
  | "knife"
  | "shape-builder"
  | "free-transform";
export type ExportHubTabId = "journal" | "illustrator" | "slides" | "archive";
export type LeftTab = "icons" | "brushes" | "biosuite" | "layers" | "templates";
export type InspectorTab = "design" | "canvas" | "layers";
export type ReviewerTab = "checks" | "credits";
export type Proof = "off" | CvdMode | "cmyk";
export type SaveState = "new" | "disk" | "downloaded" | "opened";
export type IconStyleFilter = "all" | "editorial" | "studio";
export type RenderStyle = "studio" | "editorial";

export type OpenTab = {
  tabId: string;
  title: string;
  preset: Preset;
  dirty: boolean;
  fileName: string;
  fileHandle: FileSystemFileHandleLike | null;
  saveState: SaveState;
  mode: StudioMode;
  renderStyle: RenderStyle;
  selection: Id[];
  snapshot: DocStoreSnapshot;
  camera: { cx: number; cy: number; zoom: number } | null;
  fitMode: boolean;
  motionTimeSec?: number;
};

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
  tabs: OpenTab[];
  activeTabId: string | null;
  closedTabs: OpenTab[];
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
  aiDrawerMode: "build" | "animate";
  aiAnimatePrefill: string | null;
  motionDockOpen: boolean;
  motionDockHeight: number;
  motionShowFramingGuide: boolean;
  motionExportOpen: boolean;
  motionSelectedBeatId: string | null;
  motionSelectedTrackNodeId: string | null;
  privacyTier: PrivacyTier;
  showGrid: boolean;
  showRulers: boolean;
  snapEnabled: boolean;
  guidebookOpen: boolean;
  guidebookChapter: string | null;
  exportHubOpen: boolean;
  exportHubTab: ExportHubTabId;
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
  updateDialogOpen: boolean;
  appUpdate: AppUpdateInfo | null;
  updateChecking: boolean;
  updateInstalling: boolean;
  updateProgress: UpdateProgressPayload | null;
  selectionBarDockedInInspector: boolean;
  recentDocs: RecentDocEntry[];
  keyObjectId: Id | null;
  isolatedGroupId: Id | null;
  cmykSoftProof: boolean;
  activeArtboardId: Id | null;
  systemFonts: string[];
  activeSmartGuides: SmartGuideLine[];
  activeEqualSpacingGuides: EqualSpacingGuide[];
  altDistances: DistanceReadout[];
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

export function initialBootView(search?: string): { view: "home" | "studio"; hasActiveDoc: boolean } {
  if (search === undefined && typeof window === "undefined") {
    return { view: "studio", hasActiveDoc: true };
  }
  try {
    const rawSearch = search ?? window.location.search;
    if (shouldLaunchReviewer2Demo(rawSearch)) {
      return { view: "studio", hasActiveDoc: true };
    }
    let query = rawSearch.trim();
    const qIdx = query.indexOf("?");
    if (qIdx >= 0) query = query.slice(qIdx + 1);
    const hashIdx = query.indexOf("#");
    if (hashIdx >= 0) query = query.slice(0, hashIdx);
    const params = new URLSearchParams(query);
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

let tabCounter = 1;
function nextTabId(): string {
  return `tab-${Date.now().toString(36)}-${tabCounter++}`;
}

const boot = initialBootView();
const bootReviewer2Demo = typeof window !== "undefined" && shouldLaunchReviewer2Demo(window.location.search);

// One active DocStore proxy per window; switching tabs swaps its full snapshot + undo history in <1 ms.
export const docStore = new DocStore(
  bootReviewer2Demo ? buildFlawedReviewer2DemoDoc() : TEMPLATES[0].build(),
  creditFor,
);
export function useDoc() {
  return useSyncExternalStore(docStore.subscribe, docStore.getSnapshot);
}

const initialRenderStyle: RenderStyle = bootReviewer2Demo
  ? "editorial"
  : loadPref<RenderStyle>("renderStyle", "studio");
const initialTabs: OpenTab[] = boot.hasActiveDoc
  ? [
      {
        tabId: nextTabId(),
        title: docStore.doc.title,
        preset: docStore.doc.journalPreset,
        dirty: false,
        fileName: `${docStore.doc.title}.figsmith`,
        fileHandle: null,
        saveState: "new",
        mode: "plate",
        renderStyle: initialRenderStyle,
        selection: [],
        snapshot: docStore.exportSnapshot(),
        camera: null,
        fitMode: true,
      },
    ]
  : [];

let state: StudioState = {
  view: boot.view,
  homeSection: "home",
  hasActiveDoc: boot.hasActiveDoc,
  tabs: initialTabs,
  activeTabId: initialTabs[0]?.tabId ?? null,
  closedTabs: [],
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
  aiDrawerMode: "build",
  aiAnimatePrefill: null,
  motionDockOpen: false,
  motionDockHeight: Math.max(190, Math.min(320, loadPref<number>("motionDockHeight", 224))),
  motionShowFramingGuide: true,
  motionExportOpen: false,
  motionSelectedBeatId: null,
  motionSelectedTrackNodeId: null,
  privacyTier: loadPref<PrivacyTier>("privacyTier", "open_local_default"),
  showGrid: false,
  showRulers: loadPref<boolean>("showRulers", false),
  snapEnabled: true,
  guidebookOpen: false,
  guidebookChapter: null,
  exportHubOpen: false,
  exportHubTab: "journal",
  zeroOnly: false,
  proof: "off",
  showOriginal: false,
  paletteOpen: false,
  started: true,
  target: { format: "svg", dpi: null },
  fileName: initialTabs[0]?.fileName ?? "Drug mechanism & viability.figsmith",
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
  renderStyle: initialRenderStyle,
  iconFocusedId: null,
  libraryOpen: false,
  plateBuilderOpen: false,
  updateDialogOpen: false,
  appUpdate: null,
  updateChecking: false,
  updateInstalling: false,
  updateProgress: null,
  selectionBarDockedInInspector: false,
  recentDocs: loadPref<RecentDocEntry[]>("recentDocs", []),
  keyObjectId: null,
  isolatedGroupId: null,
  cmykSoftProof: false,
  activeArtboardId: null,
  systemFonts: [...DEFAULT_SYSTEM_FONTS],
  activeSmartGuides: [],
  activeEqualSpacingGuides: [],
  altDistances: [],
};
const listeners = new Set<() => void>();

function notifyStudio() {
  listeners.forEach((l) => l());
}

/** Snapshot current active doc + viewport + selection back into its OpenTab slot. */
function captureActiveTabInList(tabs: OpenTab[]): OpenTab[] {
  if (!state.activeTabId) return tabs;
  const idx = tabs.findIndex((t) => t.tabId === state.activeTabId);
  if (idx < 0) return tabs;
  const vp = viewport.get();
  const updated: OpenTab = {
    ...tabs[idx],
    title: docStore.doc.title,
    preset: docStore.doc.journalPreset,
    dirty: docStore.dirty,
    fileName: state.fileName,
    fileHandle: state.fileHandle,
    saveState: state.saveState,
    mode: state.mode,
    renderStyle: state.renderStyle,
    selection: state.selection,
    snapshot: docStore.exportSnapshot(),
    camera: { ...vp.camera },
    fitMode: vp.fitMode,
    motionTimeSec: playbackStore.getState().tSec,
  };
  const copy = [...tabs];
  copy[idx] = updated;
  return copy;
}

// Keep active tab's title/preset/dirty dot live whenever docStore commits, undoes, or marks saved.
docStore.subscribe(() => {
  if (!state.activeTabId) return;
  const idx = state.tabs.findIndex((t) => t.tabId === state.activeTabId);
  if (idx < 0) return;
  const cur = state.tabs[idx];
  const nextTitle = docStore.doc.title;
  const nextPreset = docStore.doc.journalPreset;
  const nextDirty = docStore.dirty;
  if (cur.title === nextTitle && cur.preset === nextPreset && cur.dirty === nextDirty) return;
  const copy = [...state.tabs];
  copy[idx] = { ...cur, title: nextTitle, preset: nextPreset, dirty: nextDirty };
  state = { ...state, tabs: copy };
  notifyStudio();
});

function configurePlaybackForDoc(doc: FigSmithDocV1) {
  const m = doc.motion;
  if (m) {
    const spec = MOTION_PRESETS[m.preset];
    playbackStore.configure(m.durationS, spec.fps, m.seamlessLoop);
  } else {
    playbackStore.configure(15, 30, false);
  }
}

export const studio = {
  get: () => state,
  set(patch: Partial<StudioState>) {
    const closingMotion = patch.motionDockOpen === false && state.motionDockOpen;
    const openingExport = patch.motionExportOpen === true && !state.motionExportOpen;
    const next = { ...state, ...patch };
    if ("motionDockHeight" in patch) {
      next.motionDockHeight = Math.round(Math.max(190, Math.min(320, next.motionDockHeight)));
    }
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
    if ("selection" in patch && !("keyObjectId" in patch)) {
      if (next.keyObjectId !== null && !(next.selection ?? []).includes(next.keyObjectId)) {
        next.keyObjectId = null;
      }
    }
    if ("proof" in patch && !("cmykSoftProof" in patch)) {
      next.cmykSoftProof = next.proof === "cmyk";
    } else if ("cmykSoftProof" in patch && !("proof" in patch)) {
      next.proof = next.cmykSoftProof ? "cmyk" : state.proof === "cmyk" ? "off" : state.proof;
    }
    if (closingMotion || openingExport) {
      playbackStore.pause();
    }
    state = next;
    if ("chrome" in patch) savePref("chrome", state.chrome);
    if ("started" in patch) savePref("started", state.started);
    if ("privacyTier" in patch) savePref("privacyTier", state.privacyTier);
    if ("renderStyle" in patch) savePref("renderStyle", state.renderStyle);
    if ("leftWidth" in patch) savePref("leftWidth", state.leftWidth);
    if ("inspectorWidth" in patch) savePref("inspectorWidth", state.inspectorWidth);
    if ("motionDockHeight" in patch) savePref("motionDockHeight", state.motionDockHeight);
    if ("showRulers" in patch) savePref("showRulers", state.showRulers);
    if ("recentDocs" in patch) savePref("recentDocs", state.recentDocs);
    notifyStudio();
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

/** Retained as a non-blocking helper for callers; multi-tab editing never discards unsaved work. */
export function confirmReplaceUnsaved(): boolean {
  return true;
}

/** Open a document in a brand-new tab while preserving every other open project & its undo stack. */
export function openDocInNewTab(
  doc: FigSmithDocV1,
  opts: {
    fileName?: string;
    fileHandle?: FileSystemFileHandleLike | null;
    saveState?: SaveState;
    mode?: StudioMode;
    renderStyle?: RenderStyle;
    iconStyle?: IconStyleFilter;
    reuseIfSameDocId?: boolean;
    openMotionDock?: boolean;
  } = {},
): string {
  const savedTabs = captureActiveTabInList(state.tabs);
  const openMotionDock = Boolean(opts.openMotionDock);

  // If re-opening a document that is already open in a tab, switch straight to it.
  if (opts.reuseIfSameDocId) {
    const existing = savedTabs.find((t) => t.snapshot.doc.documentId === doc.documentId);
    if (existing) {
      state = { ...state, tabs: savedTabs };
      switchTab(existing.tabId, { openMotionDock });
      return existing.tabId;
    }
  }

  docStore.replace(doc);
  playbackStore.pause();
  configurePlaybackForDoc(doc);
  playbackStore.seek(0);
  const tabId = nextTabId();
  const mode = opts.mode ?? state.mode;
  const renderStyle = opts.renderStyle ?? state.renderStyle;
  const fileName = opts.fileName ?? `${doc.title}.figsmith`;
  const saveState = opts.saveState ?? "new";

  const newTab: OpenTab = {
    tabId,
    title: doc.title,
    preset: doc.journalPreset,
    dirty: false,
    fileName,
    fileHandle: opts.fileHandle ?? null,
    saveState,
    mode,
    renderStyle,
    selection: [],
    snapshot: docStore.exportSnapshot(),
    camera: null,
    fitMode: true,
  };

  const patch: Partial<StudioState> = {
    view: "studio",
    hasActiveDoc: true,
    tabs: [...savedTabs, newTab],
    activeTabId: tabId,
    mode,
    renderStyle,
    selection: [],
    inspectorTab: "canvas",
    fileName,
    fileHandle: opts.fileHandle ?? null,
    saveState,
    started: true,
    reviewerOpen: false,
    editingText: null,
    keyObjectId: null,
    isolatedGroupId: null,
    activeArtboardId: null,
    activeSmartGuides: [],
    activeEqualSpacingGuides: [],
    altDistances: [],
    motionDockOpen: openMotionDock,
    motionSelectedBeatId: null,
    motionSelectedTrackNodeId: null,
  };
  if (opts.iconStyle) patch.iconStyle = opts.iconStyle;

  studio.set(patch);
  viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm);
  recordRecentDoc(doc);
  return tabId;
}

/** Switch to an already-open document tab, preserving outgoing edits, selection, undo stack & camera. */
export function switchTab(tabId: string, opts: { openMotionDock?: boolean } = {}) {
  const openMotionDock = Boolean(opts.openMotionDock);
  if (tabId === state.activeTabId && state.view === "studio") {
    if (state.motionDockOpen !== openMotionDock) {
      studio.set({ motionDockOpen: openMotionDock });
    }
    return;
  }
  const savedTabs = captureActiveTabInList(state.tabs);
  const target = savedTabs.find((t) => t.tabId === tabId);
  if (!target) return;

  docStore.restoreSnapshot(target.snapshot);
  playbackStore.pause();
  configurePlaybackForDoc(target.snapshot.doc);
  playbackStore.seek(target.motionTimeSec ?? 0);
  studio.set({
    view: "studio",
    hasActiveDoc: true,
    tabs: savedTabs,
    activeTabId: target.tabId,
    mode: target.mode,
    renderStyle: target.renderStyle,
    selection: target.selection,
    inspectorTab: target.selection.length > 0 && state.inspectorTab !== "layers" ? "design" : "canvas",
    fileName: target.fileName,
    fileHandle: target.fileHandle,
    saveState: target.saveState,
    reviewerOpen: false,
    editingText: null,
    keyObjectId: null,
    isolatedGroupId: null,
    activeArtboardId: null,
    activeSmartGuides: [],
    activeEqualSpacingGuides: [],
    altDistances: [],
    motionDockOpen: openMotionDock,
    motionSelectedBeatId: null,
    motionSelectedTrackNodeId: null,
  });

  if (target.camera && !target.fitMode) {
    viewport.set({ camera: target.camera, fitMode: false });
  } else {
    viewport.fit(target.snapshot.doc.artboard.widthMm, target.snapshot.doc.artboard.heightMm);
  }
}

/** Close a tab safely (saved to closedTabs so ⌘⇧T can reopen it immediately with full undo history). */
export function closeTab(tabId: string) {
  const savedTabs = captureActiveTabInList(state.tabs);
  const idx = savedTabs.findIndex((t) => t.tabId === tabId);
  if (idx < 0) return;

  const closing = savedTabs[idx];
  recordRecentDoc(closing.snapshot.doc);
  const remaining = savedTabs.filter((t) => t.tabId !== tabId);
  const closedTabs = [closing, ...state.closedTabs].slice(0, 10);

  if (remaining.length === 0) {
    playbackStore.pause();
    playbackStore.seek(0);
    studio.set({
      view: "home",
      hasActiveDoc: false,
      tabs: [],
      activeTabId: null,
      closedTabs,
      selection: [],
      reviewerOpen: false,
      editingText: null,
      keyObjectId: null,
      isolatedGroupId: null,
      activeArtboardId: null,
      activeSmartGuides: [],
      activeEqualSpacingGuides: [],
      altDistances: [],
      motionDockOpen: false,
      motionSelectedBeatId: null,
      motionSelectedTrackNodeId: null,
    });
    toast(`Closed “${closing.title}” · Press ⌘⇧T to reopen.`);
    return;
  }

  if (state.activeTabId === tabId) {
    const nextTab = remaining[Math.min(idx, remaining.length - 1)];
    docStore.restoreSnapshot(nextTab.snapshot);
    playbackStore.pause();
    configurePlaybackForDoc(nextTab.snapshot.doc);
    playbackStore.seek(nextTab.motionTimeSec ?? 0);
    studio.set({
      tabs: remaining,
      activeTabId: nextTab.tabId,
      hasActiveDoc: true,
      closedTabs,
      mode: nextTab.mode,
      renderStyle: nextTab.renderStyle,
      selection: nextTab.selection,
      fileName: nextTab.fileName,
      fileHandle: nextTab.fileHandle,
      saveState: nextTab.saveState,
      editingText: null,
      keyObjectId: null,
      isolatedGroupId: null,
      activeArtboardId: null,
      activeSmartGuides: [],
      activeEqualSpacingGuides: [],
      altDistances: [],
      motionDockOpen: false,
      motionSelectedBeatId: null,
      motionSelectedTrackNodeId: null,
    });
    if (nextTab.camera && !nextTab.fitMode) {
      viewport.set({ camera: nextTab.camera, fitMode: false });
    } else {
      viewport.fit(nextTab.snapshot.doc.artboard.widthMm, nextTab.snapshot.doc.artboard.heightMm);
    }
  } else {
    studio.set({ tabs: remaining, closedTabs });
  }
  toast(`Closed “${closing.title}” · Press ⌘⇧T to reopen.`);
}

/** Restore the most recently closed tab with its full undo stack intact. */
export function reopenClosedTab() {
  const [tab, ...rest] = state.closedTabs;
  if (!tab) return;
  const savedTabs = captureActiveTabInList(state.tabs);
  docStore.restoreSnapshot(tab.snapshot);
  playbackStore.pause();
  configurePlaybackForDoc(tab.snapshot.doc);
  playbackStore.seek(tab.motionTimeSec ?? 0);
  studio.set({
    view: "studio",
    hasActiveDoc: true,
    tabs: [...savedTabs, tab],
    activeTabId: tab.tabId,
    closedTabs: rest,
    mode: tab.mode,
    renderStyle: tab.renderStyle,
    selection: tab.selection,
    fileName: tab.fileName,
    fileHandle: tab.fileHandle,
    saveState: tab.saveState,
    editingText: null,
    motionDockOpen: false,
    motionSelectedBeatId: null,
    motionSelectedTrackNodeId: null,
  });
  if (tab.camera && !tab.fitMode) {
    viewport.set({ camera: tab.camera, fitMode: false });
  } else {
    viewport.fit(tab.snapshot.doc.artboard.widthMm, tab.snapshot.doc.artboard.heightMm);
  }
  toast(`Reopened “${tab.title}”.`);
}

export function cycleTab(delta: 1 | -1) {
  if (state.tabs.length < 2 || !state.activeTabId) return;
  const idx = state.tabs.findIndex((t) => t.tabId === state.activeTabId);
  if (idx < 0) return;
  const nextIdx = (idx + delta + state.tabs.length) % state.tabs.length;
  switchTab(state.tabs[nextIdx].tabId);
}

export function goHome() {
  playbackStore.pause();
  const savedTabs = captureActiveTabInList(state.tabs);
  if (state.hasActiveDoc) recordRecentDoc(docStore.doc);
  studio.set({
    view: "home",
    tabs: savedTabs,
    reviewerOpen: false,
    motionDockOpen: false,
    motionSelectedBeatId: null,
    motionSelectedTrackNodeId: null,
  });
}

export function toggleMotionDock(force?: boolean) {
  const next = force ?? !state.motionDockOpen;
  if (!next) {
    playbackStore.pause();
    studio.set({ motionDockOpen: false, motionSelectedBeatId: null, motionSelectedTrackNodeId: null });
  } else {
    studio.set({ motionDockOpen: true });
  }
}

export function openAnimateCopilot(prefill?: string | null) {
  studio.set({
    aiDrawerOpen: true,
    aiDrawerMode: "animate",
    aiAnimatePrefill: prefill ?? null,
  });
}

export function resumeDocument() {
  if (!state.hasActiveDoc) return;
  if (state.activeTabId) {
    switchTab(state.activeTabId, { openMotionDock: false });
  } else if (state.tabs[0]) {
    switchTab(state.tabs[0].tabId, { openMotionDock: false });
  } else {
    studio.set({ view: "studio", motionDockOpen: false });
  }
}

export async function runUpdateCheck(opts: { silent?: boolean; openDialog?: boolean } = {}) {
  if (opts.openDialog) studio.set({ updateDialogOpen: true });
  if (state.updateChecking) return;
  studio.set({ updateChecking: true });
  try {
    const info = await checkForAppUpdate();
    if (!info) {
      studio.set({ updateChecking: false });
      return;
    }
    studio.set({ appUpdate: info, updateChecking: false });
    if (!opts.silent) {
      if (info.status === "update_available" && info.latestVersion) {
        toast(`FigSmith v${info.latestVersion} is available.`);
      } else if (info.status === "up_to_date") {
        toast(`FigSmith v${info.currentVersion} is up to date.`);
      } else if (info.status === "blocked_airgap") {
        toast("Update check blocked by Air-Gapped Privacy Shield.", "warn");
      }
    }
  } catch (e) {
    const msg = (e as Error).message;
    studio.set({
      updateChecking: false,
      appUpdate: {
        status: "error",
        currentVersion: state.appUpdate?.currentVersion ?? "0.4.0",
        latestVersion: null,
        releaseNotes: null,
        pubDate: null,
        error: msg,
        endpoint: "https://github.com/jameshyojaelee/FigSmith/releases/latest/download/latest.json",
        signedVerification: true,
      },
    });
    if (!opts.silent) toast(`Update check failed: ${msg}`, "error");
  }
}

export async function runUpdateInstall() {
  if (state.updateInstalling) return;
  studio.set({ updateInstalling: true, updateProgress: { phase: "started", downloadedBytes: 0, totalBytes: null } });
  try {
    await installAppUpdate();
  } catch (e) {
    const msg = (e as Error).message;
    studio.set({ updateInstalling: false, updateProgress: null });
    toast(`Update failed: ${msg}`, "error");
  }
}

/** Mode changes preserve current document content (§2). */
export function selectStudioMode(mode: StudioMode) {
  studio.set({ mode });
}

export function newBlankDocument(mode: StudioMode) {
  const preset = mode === "workflow" ? "cell-graphical-abstract" : "nature-2col";
  const untitledNum = state.tabs.filter((t) => t.title.startsWith("Untitled Figure")).length + 1;
  const title = untitledNum === 1 ? "Untitled Figure" : `Untitled Figure ${untitledNum}`;
  const nextDoc = emptyDoc(
    `figure-${Date.now().toString(36)}`,
    preset,
    preset === "cell-graphical-abstract" ? 101.6 : 120,
    title,
  );
  openDocInNewTab(nextDoc, { fileName: `${title}.figsmith`, saveState: "new", mode });
}

/** Fork a live editable copy of any of the 6 Showcase figures into a new tab at Fit. */
export function openShowcase(id: string) {
  const s = SHOWCASE_STARTERS.find((x) => x.id === id);
  if (!s) return;
  const built = s.build();
  const forked: FigSmithDocV1 = {
    ...built,
    documentId: `${built.documentId}-${Date.now().toString(36)}`,
  };
  openDocInNewTab(forked, {
    fileName: `${s.title}.figsmith`,
    saveState: "new",
    mode: s.mode,
    renderStyle: "studio",
  });
}

export async function openEditorialFigure(id: string, title: string, filePath: string) {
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
    openDocInNewTab(forked, {
      fileName: `${title}.figsmith`,
      saveState: "new",
      mode: "plate",
      renderStyle: "editorial",
      iconStyle: "editorial",
    });
  } catch (e) {
    toast(`Could not load editorial figure: ${(e as Error).message}`, "error");
  }
}

export async function openStudioMotionFigure(
  id: string,
  title: string,
  filePath: string,
  mode: StudioMode = "pathway",
  opts: { openMotionDock?: boolean } = {},
) {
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
    openDocInNewTab(forked, {
      fileName: `${title}.figsmith`,
      saveState: "new",
      mode,
      renderStyle: "editorial",
      iconStyle: "editorial",
      openMotionDock: Boolean(opts.openMotionDock && forked.motion),
    });
  } catch (e) {
    toast(`Could not load motion showcase figure: ${(e as Error).message}`, "error");
  }
}

export function openRecentDoc(entry: RecentDocEntry) {
  try {
    const parsed = validateDoc(parseStrict(entry.docJson));
    openDocInNewTab(parsed, {
      fileName: `${parsed.title}.figsmith`,
      saveState: "opened",
      reuseIfSameDocId: true,
    });
  } catch (e) {
    toast(`Could not reopen recent file: ${(e as Error).message}`, "error");
  }
}

export function openTemplate(id: string) {
  const t = resolveTemplateById(id) ?? TEMPLATES.find((x) => x.id === id);
  if (t) {
    const nextDoc = t.build();
    openDocInNewTab(nextDoc, {
      fileName: `${t.title}.figsmith`,
      saveState: "new",
      mode: t.mode,
    });
    return;
  }
  if (!/^[a-zA-Z0-9_-]{1,96}$/.test(id)) return;
  void loadCuratedTemplatesIndex().then(async (idx) => {
    if (!idx) return;
    const entry = idx.templates.find(
      (e) =>
        e.id === id ||
        e.documentId === id ||
        e.file.replace(/^.*\//, "").replace(/\.figsmith$/i, "") === id,
    );
    if (!entry) return;
    try {
      const nextDoc = await fetchCuratedTemplateDoc(entry);
      openDocInNewTab(nextDoc, {
        fileName: `${entry.title || id}.figsmith`,
        saveState: "new",
        mode: curatedModeToStudioMode(entry.mode),
        renderStyle: entry.style ?? (entry.file.includes("editorial_v2") || entry.category === "v3_figures" || entry.category === "v4_fusion" ? "editorial" : undefined),
      });
    } catch {
      // Ignore network/parse errors on invalid deep link
    }
  });
}

/** Apply a live document creation or edit emitted by the local Desktop MCP server (`:47861/mcp`). */
let activeCopilotSquashKey: string | null = null;
let activeShadowDocId: string | null = null;
let lastMcpAppliedKey = "";
let suppressUiSyncUntil = 0;

export function setActiveCopilotRunKey(key: string | null) {
  activeCopilotSquashKey = key;
}

/**
 * Guard live MCP document sync events for `docId` while a ShadowProposalBranch / GhostDiff run
 * is executing so proposals never mutate the user's live canvas, `docStore.rev`, or `localStorage`
 * until explicitly reviewed and accepted (R13-FATAL-4, R15-MAJOR-7).
 */
export function setShadowProposalGuard(docId: string | null) {
  activeShadowDocId = docId;
}

export function isShadowProposalGuardActive(docId?: string): boolean {
  if (!activeShadowDocId) return false;
  return docId === undefined ? true : activeShadowDocId === docId;
}

export function shouldSuppressUiMcpEcho(): boolean {
  return Date.now() < suppressUiSyncUntil || activeCopilotSquashKey !== null || activeShadowDocId !== null;
}

export function applyMcpDocSync(ev: McpDocSyncEvent, squashKey?: string): boolean {
  try {
    if (activeShadowDocId && !ev.created && ev.documentId === activeShadowDocId) {
      // Held strictly inside ShadowProposalBranch until Ghost Diff review completes
      return true;
    }
    const dedupeKey = `${ev.documentId}:${ev.rev}:${ev.docJson.length}`;
    if (dedupeKey === lastMcpAppliedKey && docStore.doc.documentId === ev.documentId) {
      return true;
    }
    const parsed = validateDoc(parseStrict(ev.docJson));
    lastMcpAppliedKey = dedupeKey;
    suppressUiSyncUntil = Date.now() + 800;

    const icons = Object.values(parsed.nodes).filter((n) => n.type === "icon");
    const hasEditorial = icons.some((n) => n.iconId.startsWith("fs_ed_"));
    const hasStudio3d = icons.some((n) => !n.iconId.startsWith("fs_ed_"));
    const inferredStyle: RenderStyle = hasEditorial && !hasStudio3d ? "editorial" : state.renderStyle;

    const effectiveKey = squashKey ?? activeCopilotSquashKey ?? undefined;

    // 1. Update active tab in place (live node-by-node rendering with one squashed undo step).
    if (state.hasActiveDoc && docStore.doc.documentId === parsed.documentId) {
      docStore.commitReplace(parsed, `Copilot: ${ev.tool}`, effectiveKey);
      if (state.view !== "studio" || state.renderStyle !== inferredStyle) {
        studio.set({ view: "studio", renderStyle: inferredStyle });
      }
      if (ev.created) {
        viewport.fit(parsed.artboard.widthMm, parsed.artboard.heightMm);
      }
      recordRecentDoc(parsed);
      return true;
    }

    // 2. If another open tab owns this documentId, switch to it and update live.
    const existingTab = state.tabs.find((t) => t.snapshot.doc.documentId === parsed.documentId);
    if (existingTab) {
      switchTab(existingTab.tabId);
      docStore.commitReplace(parsed, `Copilot: ${ev.tool}`, effectiveKey);
      if (state.renderStyle !== inferredStyle) {
        studio.set({ renderStyle: inferredStyle });
      }
      recordRecentDoc(parsed);
      return true;
    }

    // 3. Brand-new document created by MCP (`create_journal_plate`) -> open in a NEW tab,
    //    preserving the user's currently open tab and all its edits completely untouched!
    openDocInNewTab(parsed, {
      fileName: `${parsed.title}.figsmith`,
      saveState: "new",
      mode: "workflow",
      renderStyle: inferredStyle,
      iconStyle: hasEditorial && !hasStudio3d ? "editorial" : undefined,
    });
    return true;
  } catch (e) {
    const msg = (e as Error)?.message ?? String(e);
    console.error(`[FigSmith MCP sync] Failed to apply ${ev.tool} (${ev.documentId} rev ${ev.rev}):`, e);
    toast(`Live MCP sync rejected (${ev.tool}): ${msg}`, "error");
    return false;
  }
}

export async function openCuratedTemplate(entry: CuratedTemplateEntry) {
  try {
    const nextDoc = await fetchCuratedTemplateDoc(entry);
    const isEditorial =
      entry.style === "editorial" ||
      entry.file.includes("editorial_v2") ||
      entry.documentId.startsWith("ed0");
    openDocInNewTab(nextDoc, {
      fileName: `${entry.documentId}.figsmith`,
      saveState: "new",
      mode: curatedModeToStudioMode(entry.mode),
      renderStyle: isEditorial ? "editorial" : "studio",
      iconStyle: isEditorial ? "editorial" : undefined,
      openMotionDock: false,
    });
    toast(`Loaded curated template: ${entry.title}`);
  } catch (e) {
    toast(`Could not load template: ${(e as Error).message}`, "error");
  }
}
