// V2 Bio for Humanity Shell Chrome (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §1–§2):
// 1. Pixelogy-matched 54 px draggable Header
// 2. 42 px Studio Canvas Ribbon (replaces retired CanvasToolDock & floating SelectionBar)
// 3. 28 px Open BioSuite Footer + BioSuite Handoff Sheet
import {
  AlertCircle,
  AlertTriangle,
  Boxes,
  Check,
  ChevronDown,
  Circle,
  CircleHelp,
  Clapperboard,
  Clock3,
  Dna,
  FileUp,
  FlaskConical,
  Frame,
  Grid2x2,
  Grid3x3,
  Hand,
  House,
  LayoutGrid,
  LockKeyhole,
  Menu,
  Minus,
  Moon,
  MoreHorizontal,
  MousePointer2,
  MoveUpRight,
  Network,
  PanelLeft,
  PanelRight,
  Plus,
  Redo2,
  RefreshCw,
  Search,
  ShieldCheck,
  ShieldHalf,
  Square,
  Sun,
  Terminal,
  Type,
  Undo2,
  Upload,
  Waves,
  Workflow,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { assets } from "../bridge/assets";
import { useWasmStatus } from "../bridge/engine";
import {
  discoverNativeBioSuitePeers,
  env,
  getDesktopRuntimeInfo,
  type DesktopRuntimeInfo,
  type PrivacyTier,
  type VerifiedBioSuitePeer,
} from "../bridge/platform";
import { getApprovedCatalogCount, isFullCatalogHydrated, useCatalogVersion } from "../catalog/catalog";
import type { Id, LabwareKind, PlateFormat } from "../scene/types";
import * as A from "../state/actions";
import {
  closeTab,
  docStore,
  goHome,
  newBlankDocument,
  runUpdateCheck,
  selectStudioMode,
  studio,
  switchTab,
  toggleMotionDock,
  useDoc,
  useStudio,
  type Tool,
} from "../state/studio";
import { useViewport, viewport } from "../state/viewport";
import type { StudioMode } from "../templates/templates";
import { FigSmithMark } from "./BrandMark";
import { COMMANDS, shortcutLabel } from "./commands";
import type { StudioLayout } from "./layout";
import { useReportState } from "./ReviewerSheet";

const MODES: { id: StudioMode; label: string; icon: typeof Network; hint: string }[] = [
  {
    id: "pathway",
    label: "Schematic",
    icon: Network,
    hint: "Schematic & pathway mode — curved bilayers, docked receptors, SBGN signaling arrows",
  },
  {
    id: "plate",
    label: "Manuscript Plate",
    icon: LayoutGrid,
    hint: "Manuscript plate mode — exact journal widths, lettered frames, linked BioSuite panels",
  },
  {
    id: "workflow",
    label: "Graphical Abstract",
    icon: Workflow,
    hint: "Graphical abstract & workflow mode — multi-stage schematics, labware, microplates",
  },
];

const PRIVACY_META: Record<PrivacyTier, { short: string; label: string; desc: string; icon: typeof ShieldCheck }> = {
  open_local_default: {
    short: "Open local",
    label: "Open Local Default",
    desc: "Zero FigSmith telemetry or servers (cloud CLIs use your provider; use Air-Gapped + Ollama for offline AI)",
    icon: ShieldCheck,
  },
  metrics_only_redaction: {
    short: "Metrics only",
    label: "Metrics-Only Redaction",
    desc: "Hard-blocks previews with PRIVACY_PIXEL_REDACTED",
    icon: ShieldHalf,
  },
  airgapped_local_only: {
    short: "Air-gapped",
    label: "Air-Gapped Local Only",
    desc: "Local Ollama only; blocks non-loopback & cloud CLIs",
    icon: LockKeyhole,
  },
};

export const BIOSUITE_PEERS = [
  { id: "sigcurve", app: "SigCurve", port: 47841, kind: "Dose-response plots & plate values" },
  { id: "flowcyto", app: "FlowCyto", port: 47831, kind: "Gating & cytometry plots" },
  { id: "pixelogy", app: "Pixelogy", port: 47851, kind: "Calibrated microscopy panels" },
  { id: "pstash", app: "pStash", port: 47821, kind: "Plasmid & sequence maps" },
] as const;

const NO_DRAG_SELECTOR =
  'button, input, textarea, select, a, [role="button"], [role="combobox"], [role="listbox"], [role="menu"], [role="dialog"], [data-no-drag]';

type TauriGlobalWindow = {
  __TAURI__?: {
    window?: {
      getCurrentWindow?: () => {
        startDragging?: () => Promise<void> | void;
        toggleMaximize?: () => Promise<void> | void;
      };
    };
  };
};

function handleHeaderMouseDown(e: React.MouseEvent<HTMLElement>) {
  if (e.button !== 0 || e.detail !== 1) return;
  const target = e.target as HTMLElement | null;
  if (!target || target.closest(NO_DRAG_SELECTOR)) return;
  const tauriWin = (window as unknown as TauriGlobalWindow).__TAURI__?.window?.getCurrentWindow?.();
  void tauriWin?.startDragging?.();
}

function handleHeaderDoubleClick(e: React.MouseEvent<HTMLElement>) {
  const target = e.target as HTMLElement | null;
  if (!target || target.closest(NO_DRAG_SELECTOR)) return;
  const tauriWin = (window as unknown as TauriGlobalWindow).__TAURI__?.window?.getCurrentWindow?.();
  void tauriWin?.toggleMaximize?.();
}

function sc(id: string) {
  return shortcutLabel(COMMANDS.find((c) => c.id === id)?.keys);
}

// =========================================================================================
// 1. 54 px Pixelogy-Matched Draggable Header
// =========================================================================================
export function Header({ layout }: { layout: StudioLayout }) {
  const view = useStudio((s) => s.view);
  const hasActiveDoc = useStudio((s) => s.hasActiveDoc);
  const chrome = useStudio((s) => s.chrome);
  const leftCollapsed = useStudio((s) => s.leftCollapsed);
  const aiOpen = useStudio((s) => s.aiDrawerOpen);
  const reviewerOpen = useStudio((s) => s.reviewerOpen);
  const privacyTier = useStudio((s) => s.privacyTier);
  const snap = useDoc();

  const [menu, setMenu] = useState<null | "privacy">(null);
  const [editingTitle, setEditingTitle] = useState<string | null>(null);

  useEffect(() => {
    if (!menu) return;
    const onDown = (e: PointerEvent) => !(e.target as HTMLElement).closest(".menu, [data-menu-trigger]") && setMenu(null);
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenu(null);
    window.addEventListener("pointerdown", onDown);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [menu]);

  const privacyMeta = PRIVACY_META[privacyTier];
  const ShieldIcon = privacyMeta.icon;
  const condense = layout.header.condenseLabels;
  const canReview = view === "studio" || hasActiveDoc;
  const dirty = hasActiveDoc && docStore.dirty;

  return (
    <header
      className="app-header"
      data-tauri-drag-region=""
      data-testid="app-header"
      onMouseDown={handleHeaderMouseDown}
      onDoubleClick={handleHeaderDoubleClick}
    >
      {/* Left: 25 px emblem + FigSmith 18/640, sidebar toggle, Home, document title */}
      <div className="header-left" data-tauri-drag-region="">
        <div className="brand" data-tauri-drag-region="">
          <FigSmithMark size={25} className="brand-emblem" />
          <span className="brand-wordmark" data-tauri-drag-region="">
            FigSmith
          </span>
        </div>

        <button
          type="button"
          className={`icon ${leftCollapsed ? "" : ""}`}
          title={leftCollapsed ? "Expand sidebar (⌘\\)" : "Collapse sidebar (⌘\\)"}
          aria-label="Toggle sidebar"
          aria-pressed={!leftCollapsed}
          onClick={() => studio.set({ leftCollapsed: !leftCollapsed })}
        >
          {leftCollapsed ? <Menu size={16} /> : <PanelLeft size={16} />}
        </button>

        <button
          type="button"
          className={`icon ${view === "home" ? "active" : ""}`}
          title="Home workspace (preserves open figure for Resume)"
          aria-label="Home"
          data-testid="header-home-btn"
          onClick={() => (view === "home" && hasActiveDoc ? studio.set({ view: "studio" }) : goHome())}
        >
          <House size={16} />
        </button>

        {hasActiveDoc && layout.header.showTitle && (
          <div className="doc-title-wrap" data-tauri-drag-region="">
            {editingTitle !== null ? (
              <input
                autoFocus
                className="filename-input"
                aria-label="Document title"
                value={editingTitle}
                onChange={(e) => setEditingTitle(e.target.value)}
                onBlur={() => {
                  const trimmed = editingTitle.trim();
                  if (trimmed && trimmed !== snap.doc.title) {
                    A.commit([{ op: "title", title: trimmed }], "Rename");
                  }
                  setEditingTitle(null);
                }}
                onKeyDown={(e) => {
                  e.stopPropagation();
                  if (e.key === "Enter") (e.target as HTMLInputElement).blur();
                  if (e.key === "Escape") setEditingTitle(null);
                }}
              />
            ) : (
              <button
                type="button"
                className="filename-btn"
                title={`${snap.doc.title}${dirty ? " · Unsaved changes" : ""} — Click to rename`}
                aria-label={`Document title: ${snap.doc.title}`}
                data-testid="doc-title-btn"
                onClick={() => setEditingTitle(snap.doc.title)}
              >
                <span className="truncate">{snap.doc.title}</span>
                {dirty && <i className="dirty-dot" aria-label="Unsaved changes" />}
              </button>
            )}
            <button
              type="button"
              className="icon xs new-tab-btn"
              title="New figure tab (⌘T)"
              aria-label="New figure tab"
              data-testid="header-new-tab-btn"
              onClick={() => newBlankDocument("pathway")}
            >
              <Plus size={14} />
            </button>
          </div>
        )}
      </div>

      {/* Center: Pixelogy signature 32 px Search commands ⌘ K pill */}
      <button
        type="button"
        className="cmd-search"
        data-testid="header-command-search"
        title={`Search commands (${sc("palette") || "⌘ K"})`}
        aria-label="Search commands"
        onClick={() => studio.set({ paletteOpen: true })}
      >
        <Search size={15} />
        <span>Search commands</span>
        <kbd>{env.isMac ? "⌘ K" : "Ctrl K"}</kbd>
      </button>

      {/* Right: Privacy pill, divider, theme toggle, Help ?, >_ Copilot ⌘J, quiet Reviewer #2 */}
      <div className="header-right" data-tauri-drag-region="">
        <div className="menu-anchor">
          <button
            type="button"
            className="shield-btn"
            data-menu-trigger
            aria-haspopup="dialog"
            aria-expanded={menu === "privacy"}
            title={`Privacy Shield · ${privacyMeta.label}`}
            aria-label={`Privacy Shield: ${privacyMeta.label}`}
            onClick={() => setMenu(menu === "privacy" ? null : "privacy")}
          >
            <ShieldIcon size={15} />
            {!condense && <span>{privacyMeta.short}</span>}
            <ChevronDown size={12} />
          </button>
          {menu === "privacy" && (
            <div className="menu" role="dialog" aria-label="Privacy Shield" style={{ width: 296, padding: 10 }}>
              <div style={{ padding: "2px 6px 6px" }}>
                <strong>Privacy Shield · {privacyMeta.label}</strong>
                <small style={{ marginTop: 2 }}>
                  Zero FigSmith telemetry or servers. Monotonic R-18 policy:
                </small>
              </div>
              {(Object.keys(PRIVACY_META) as PrivacyTier[]).map((id) => {
                const m = PRIVACY_META[id];
                const Icon = m.icon;
                return (
                  <button
                    key={id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={privacyTier === id}
                    onClick={() => {
                      void A.updatePrivacyTier(id);
                      setMenu(null);
                    }}
                  >
                    <Icon size={14} />
                    <div className="grow" style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 500, fontSize: 12 }}>{m.label}</div>
                      <small>{m.desc}</small>
                    </div>
                    {privacyTier === id && <Check size={14} />}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <i className="divider" data-tauri-drag-region="" />

        <button
          type="button"
          className="icon"
          title={chrome === "dark" ? "Switch to Light Print" : "Switch to Dark Studio"}
          aria-label={chrome === "dark" ? "Light Print" : "Dark Studio"}
          data-testid="header-theme-toggle"
          onClick={() => studio.set({ chrome: chrome === "dark" ? "light" : "dark" })}
        >
          {chrome === "dark" ? <Sun size={16} /> : <Moon size={16} />}
        </button>

        <button
          type="button"
          className="icon"
          title="Keyboard shortcuts & help (?)"
          aria-label="Help and shortcuts"
          onClick={() => studio.set({ shortcutsOpen: true })}
        >
          <CircleHelp size={16} />
        </button>

        <button
          id="personal-ai-trigger"
          type="button"
          className={`ai-pill ${aiOpen ? "active" : ""}`}
          aria-label="Copilot"
          aria-pressed={aiOpen}
          title="Personal AI Copilot & MCP Hub (⌘J)"
          data-testid="header-copilot-btn"
          onClick={() => studio.set({ aiDrawerOpen: !aiOpen })}
        >
          <Terminal size={15} />
          {!condense && (
            <>
              <span>Copilot</span>
              <kbd>{env.isMac ? "⌘ J" : "Ctrl J"}</kbd>
            </>
          )}
        </button>

        <button
          type="button"
          className={`reviewer-header-btn ${reviewerOpen ? "active" : ""}`}
          disabled={!canReview}
          title={canReview ? "Reviewer #2 Checks & Credits" : "Open a figure to run Reviewer #2"}
          aria-label="Reviewer #2"
          data-testid="header-reviewer-btn"
          onClick={() => studio.set({ reviewerOpen: !reviewerOpen, reviewerTab: "checks" })}
        >
          <ShieldCheck size={15} />
          {!condense && <span>Reviewer #2</span>}
        </button>
      </div>
    </header>
  );
}

// =========================================================================================
// 1b. Multi-Document Tab Bar (renders cleanly at 32 px when >= 2 projects are open)
// =========================================================================================
export function DocumentTabBar() {
  const tabs = useStudio((s) => s.tabs);
  const activeTabId = useStudio((s) => s.activeTabId);

  if (tabs.length < 2) return null;

  return (
    <div className="doc-tab-bar" role="tablist" aria-label="Open figure tabs" data-testid="doc-tab-bar">
      <div className="doc-tab-scroll">
        {tabs.map((tab) => {
          const active = tab.tabId === activeTabId;
          return (
            <div
              key={tab.tabId}
              className={`doc-tab ${active ? "active" : ""}`}
              data-testid={`doc-tab-${tab.tabId}`}
            >
              <button
                type="button"
                role="tab"
                aria-selected={active}
                className="doc-tab-select"
                title={`${tab.title}${tab.dirty ? " · Unsaved changes" : ""} (${tab.preset})`}
                onClick={() => switchTab(tab.tabId)}
              >
                <span className="truncate">{tab.title}</span>
                {tab.dirty && <i className="dirty-dot" aria-label="Unsaved changes" />}
              </button>
              <button
                type="button"
                className="doc-tab-close"
                aria-label={`Close ${tab.title}`}
                title={`Close ${tab.title} (⌘W)`}
                onClick={(e) => {
                  e.stopPropagation();
                  closeTab(tab.tabId);
                }}
              >
                <X size={11} />
              </button>
            </div>
          );
        })}
      </div>
      <button
        type="button"
        className="doc-tab-add"
        aria-label="New figure tab"
        title="New figure tab (⌘T)"
        data-testid="tabbar-new-tab-btn"
        onClick={() => newBlankDocument("pathway")}
      >
        <Plus size={13} />
      </button>
    </div>
  );
}

// =========================================================================================
// 2. 42 px Studio Canvas Ribbon (replaces retired CanvasToolDock & floating SelectionBar)
// =========================================================================================
export function CanvasRibbon({ layout }: { layout: StudioLayout }) {
  const mode = useStudio((s) => s.mode);
  const tool = useStudio((s) => s.tool);
  const showGrid = useStudio((s) => s.showGrid);
  const inspectorHidden = useStudio((s) => s.inspectorHidden);
  const inspectorOpen = useStudio((s) => s.inspectorOpen);
  const reviewerOpen = useStudio((s) => s.reviewerOpen);
  const motionDockOpen = useStudio((s) => s.motionDockOpen);
  const zoom = useViewport((v) => v.camera.zoom);
  const docSnap = useDoc();
  const hasMotion = Boolean(
    docSnap.doc.motion && (docSnap.doc.motion.beats.length > 0 || docSnap.doc.motion.tracks.length > 0),
  );
  const { report, checking } = useReportState();

  const [menu, setMenu] = useState<null | "mode" | "shape" | "plate" | "export" | "more">(null);
  const close = () => setMenu(null);

  useEffect(() => {
    if (!menu) return;
    const onDown = (e: PointerEvent) => !(e.target as HTMLElement).closest(".menu, [data-menu-trigger]") && close();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("pointerdown", onDown);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("keydown", onKey);
    };
  }, [menu]);

  const setTool = (t: Tool) => {
    studio.set({ tool: t });
    close();
  };

  const activeMode = MODES.find((m) => m.id === mode) ?? MODES[0];
  const ActiveModeIcon = activeMode.icon;
  const zoomPct = Math.round(zoom * 100);
  const zoomBy = (factor: number) => {
    const v = viewport.get();
    viewport.zoomAt(factor, v.cssW / 2, v.cssH / 2);
  };
  const fitSheet = () => viewport.fit(docSnap.doc.artboard.widthMm, docSnap.doc.artboard.heightMm);
  const actualSheet = () => viewport.actual(docSnap.doc.artboard.widthMm, docSnap.doc.artboard.heightMm);

  const toggleInspector = () => {
    if (layout.inspector.mode === "dock") {
      studio.set({ inspectorHidden: !inspectorHidden, aiDrawerOpen: false });
    } else {
      studio.set({ inspectorOpen: !inspectorOpen, aiDrawerOpen: false });
    }
  };
  const isInspectorVisible = layout.inspector.mode === "dock" ? !inspectorHidden : inspectorOpen;

  // Reviewer #2 score pill status (never shows an old pass after edits!)
  let scoreTone: "neutral" | "green" | "amber" | "danger" = "neutral";
  let scoreText = "Checking…";
  if (!checking) {
    if (report.status === "pass" && report.score !== null) {
      scoreTone = "green";
      scoreText = `${report.score}`;
    } else if (report.status === "blocked") {
      scoreTone = "danger";
      scoreText = `${report.errors.length} err`;
    } else if (report.status === "review" && report.score !== null) {
      scoreTone = "amber";
      scoreText = `${report.score}`;
    } else {
      scoreTone = "neutral";
      scoreText = "Incomplete";
    }
  }

  return (
    <div
      className={`canvas-ribbon ${layout.ribbon.compact ? "compact" : ""}`}
      role="toolbar"
      aria-label="Canvas tools"
      data-testid="canvas-ribbon"
    >
      {/* Segmented mode control (Pixelogy signature: active shows icon + label + 2 px underline; inactive shows icon only) */}
      {layout.ribbon.modeMenu ? (
        <div className="menu-anchor">
          <button
            type="button"
            className="ribbon-mode-trigger"
            data-menu-trigger
            aria-haspopup="menu"
            aria-label={`Studio mode: ${activeMode.label}`}
            title={`Studio mode: ${activeMode.label}`}
            onClick={() => setMenu(menu === "mode" ? null : "mode")}
          >
            <ActiveModeIcon size={15} />
            {!layout.ribbon.compact && <span>{activeMode.label}</span>}
            <ChevronDown size={12} />
          </button>
          {menu === "mode" && (
            <div className="menu left" role="menu" aria-label="Studio modes">
              {MODES.map((m) => {
                const Icon = m.icon;
                return (
                  <button
                    key={m.id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={mode === m.id}
                    onClick={() => {
                      selectStudioMode(m.id);
                      close();
                    }}
                  >
                    <Icon size={15} />
                    <span className="grow">{m.label}</span>
                    {mode === m.id && <Check size={14} />}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      ) : (
        <div className="mode-switch" role="radiogroup" aria-label="Studio mode" data-testid="mode-switch">
          {MODES.map((m) => {
            const Icon = m.icon;
            const isActive = mode === m.id;
            return (
              <button
                key={m.id}
                type="button"
                role="radio"
                aria-checked={isActive}
                aria-label={m.label}
                title={m.hint}
                className={isActive ? "mode-active" : ""}
                data-testid={`mode-${m.id}`}
                onClick={() => selectStudioMode(m.id)}
              >
                <Icon size={15} />
                {isActive && <span>{m.label}</span>}
              </button>
            );
          })}
        </div>
      )}

      <i className="divider" />

      {/* Primary drawing tools */}
      <button
        type="button"
        className={`icon ${tool === "select" ? "active" : ""}`}
        aria-label="Select (V)"
        aria-pressed={tool === "select"}
        title="Select (V)"
        data-testid="tool-select"
        onClick={() => setTool("select")}
      >
        <MousePointer2 size={16} />
      </button>

      <button
        type="button"
        className={`icon ${tool === "hand" ? "active" : ""}`}
        aria-label="Hand pan (H)"
        aria-pressed={tool === "hand"}
        title="Hand / Pan (H · hold Space)"
        data-testid="tool-hand"
        onClick={() => setTool("hand")}
      >
        <Hand size={16} />
      </button>

      <button
        type="button"
        className={`icon ${tool === "text" ? "active" : ""}`}
        aria-label="Text (T)"
        aria-pressed={tool === "text"}
        title="Text label (T)"
        data-testid="tool-text"
        onClick={() => setTool("text")}
      >
        <Type size={16} />
      </button>

      <button
        type="button"
        className={`icon ${tool === "connector" ? "active" : ""}`}
        aria-label="Curved Arrow (L)"
        aria-pressed={tool === "connector"}
        title="SBGN Curved Arrow / Connector (L)"
        data-testid="tool-connector"
        onClick={() => setTool("connector")}
      >
        <MoveUpRight size={16} />
      </button>

      <button
        type="button"
        className={`icon ${tool === "membrane" ? "active" : ""}`}
        aria-label="Membrane (M)"
        aria-pressed={tool === "membrane"}
        title="Phospholipid Bilayer (M)"
        data-testid="tool-membrane"
        onClick={() => setTool("membrane")}
      >
        <Waves size={16} />
      </button>

      <button
        type="button"
        className={`icon ${tool === "dna" ? "active" : ""}`}
        aria-label="B-DNA (D)"
        aria-pressed={tool === "dna"}
        title="B-DNA Double Helix (D)"
        data-testid="tool-dna"
        onClick={() => setTool("dna")}
      >
        <Dna size={16} />
      </button>

      {/* Secondary tools: Shape ▾, Plate, Import SVG — collapse to More on very narrow viewports */}
      {!layout.ribbon.collapseSecondary ? (
        <>
          <div className="menu-anchor">
            <button
              type="button"
              className={`ribbon-split ${menu === "shape" ? "active" : ""}`}
              data-menu-trigger
              data-testid="tool-shapes"
              aria-haspopup="menu"
              aria-expanded={menu === "shape"}
              aria-label="Shape and labware"
              title="Shapes, Panel Frame & Labware"
              onClick={() => setMenu(menu === "shape" ? null : "shape")}
            >
              <Square size={15} />
              <ChevronDown size={11} />
            </button>
            {menu === "shape" && <ShapesMenu close={close} />}
          </div>

          <div className="menu-anchor">
            <button
              type="button"
              className={`icon ${menu === "plate" ? "active" : ""}`}
              data-menu-trigger
              data-testid="tool-plate"
              aria-haspopup="menu"
              aria-expanded={menu === "plate"}
              aria-label="Insert microplate"
              title="Insert Microplate (6 / 12 / 24 / 48 / 96 / 384-well)"
              onClick={() => setMenu(menu === "plate" ? null : "plate")}
            >
              <Grid3x3 size={16} />
            </button>
            {menu === "plate" && <PlateInsertMenu close={close} />}
          </div>

          <button
            type="button"
            className="icon"
            aria-label="Import SVG"
            title="Import Editable SVG (Illustrator / Artcraft / Inkscape)"
            data-testid="tool-import-svg"
            onClick={() => void A.importSvgFile()}
          >
            <FileUp size={16} />
          </button>
        </>
      ) : (
        <div className="menu-anchor">
          <button
            type="button"
            className="icon"
            data-menu-trigger
            aria-haspopup="menu"
            aria-label="More tools"
            title="More drawing tools"
            onClick={() => setMenu(menu === "more" ? null : "more")}
          >
            <MoreHorizontal size={16} />
          </button>
          {menu === "more" && (
            <div className="menu left" role="menu" aria-label="More drawing tools">
              <button type="button" role="menuitem" onClick={() => (A.addBrush("rect"), close())}>
                <Square size={14} /> Rectangle <kbd className="ml-auto">R</kbd>
              </button>
              <button type="button" role="menuitem" onClick={() => (A.addBrush("ellipse"), close())}>
                <Circle size={14} /> Ellipse <kbd className="ml-auto">O</kbd>
              </button>
              <button type="button" role="menuitem" onClick={() => (A.addBrush("line"), close())}>
                <Minus size={14} /> Line <kbd className="ml-auto">⇧L</kbd>
              </button>
              <button type="button" role="menuitem" onClick={() => setTool("frame")}>
                <Frame size={14} /> Panel Frame <kbd className="ml-auto">F</kbd>
              </button>
              <hr />
              <button type="button" role="menuitem" onClick={() => (A.addBrush("plate", { format: 96 }), close())}>
                <Grid3x3 size={14} /> 96-well Microplate
              </button>
              <button type="button" role="menuitem" onClick={() => (void A.importSvgFile(), close())}>
                <FileUp size={14} /> Import SVG…
              </button>
            </div>
          )}
        </div>
      )}

      <i className="divider" />

      {/* Undo / Redo */}
      <button
        type="button"
        className="icon"
        aria-label="Undo"
        title={`Undo (${sc("undo")})`}
        disabled={!docStore.canUndo}
        onClick={() => docStore.undo()}
      >
        <Undo2 size={16} />
      </button>
      <button
        type="button"
        className="icon"
        aria-label="Redo"
        title={`Redo (${sc("redo")})`}
        disabled={!docStore.canRedo}
        onClick={() => docStore.redo()}
      >
        <Redo2 size={16} />
      </button>

      {/* Right cluster: Zoom (− 100% + Fit), Grid, Reviewer #2 score pill, crisp white Export CTA, Inspector toggle */}
      <div className="ribbon-right">
        <div className="ribbon-zoom" role="group" aria-label="Canvas zoom">
          <button
            type="button"
            className="icon sm"
            aria-label="Zoom out"
            title={`Zoom out (${sc("zoom-out")})`}
            onClick={() => zoomBy(0.8)}
          >
            <Minus size={14} />
          </button>
          <button
            type="button"
            className="ribbon-zoom-pct mono"
            aria-label={`Zoom ${zoomPct} percent, reset to 100 percent`}
            title={`Actual print size 100% (${sc("actual")})`}
            data-testid="ribbon-zoom-pct"
            onClick={actualSheet}
          >
            {zoomPct}%
          </button>
          <button
            type="button"
            className="icon sm"
            aria-label="Zoom in"
            title={`Zoom in (${sc("zoom-in")})`}
            onClick={() => zoomBy(1.25)}
          >
            <Plus size={14} />
          </button>
          <button
            type="button"
            className="ribbon-fit"
            aria-label="Fit to canvas"
            title={`Fit artboard (${sc("fit")})`}
            data-testid="ribbon-fit-btn"
            onClick={fitSheet}
          >
            Fit
          </button>
        </div>

        <button
          type="button"
          className={`icon ${showGrid ? "active" : ""}`}
          aria-label="Grid"
          aria-pressed={showGrid}
          title="Toggle 1 mm Artboard Grid"
          data-testid="ribbon-grid-btn"
          onClick={() => studio.set({ showGrid: !showGrid })}
        >
          <Grid2x2 size={16} />
        </button>

        <button
          type="button"
          className={`reviewer-pill ${scoreTone} ${reviewerOpen ? "active" : ""}`}
          data-testid="ribbon-reviewer-pill"
          aria-label={`Reviewer #2 preflight: ${scoreText}`}
          title="Open Reviewer #2 Checks & Credits"
          onClick={() => studio.set({ reviewerOpen: !reviewerOpen, reviewerTab: "checks" })}
        >
          {scoreTone === "green" ? (
            <Check size={13} strokeWidth={2.3} />
          ) : scoreTone === "danger" ? (
            <AlertCircle size={13} />
          ) : scoreTone === "amber" ? (
            <AlertTriangle size={13} />
          ) : (
            <Clock3 size={13} />
          )}
          <span className="mono">{scoreText}</span>
        </button>

        <button
          type="button"
          className={`animate-pill ${motionDockOpen ? "active" : ""}`}
          data-testid="ribbon-animate-btn"
          aria-pressed={motionDockOpen}
          aria-label="Animate timeline"
          title={`Motion Studio Timeline (${sc("toggle-motion-dock")})`}
          onClick={() => toggleMotionDock()}
        >
          <Clapperboard size={14} />
          {!layout.ribbon.modeMenu && <span>Animate</span>}
          {hasMotion && <i className="led on" aria-hidden="true" />}
        </button>

        <div className="menu-anchor">
          <button
            type="button"
            className="primary ribbon-export"
            data-menu-trigger
            data-testid="ribbon-export-btn"
            aria-haspopup="menu"
            aria-expanded={menu === "export"}
            onClick={() => setMenu(menu === "export" ? null : "export")}
          >
            <Upload size={14} strokeWidth={2} />
            <span>Export</span>
          </button>
          {menu === "export" && <ExportMenu close={close} />}
        </div>

        <button
          type="button"
          className={`icon ${isInspectorVisible ? "active" : ""}`}
          aria-label="Toggle inspector"
          aria-pressed={isInspectorVisible}
          title="Toggle Inspector"
          data-testid="ribbon-inspector-toggle"
          onClick={toggleInspector}
        >
          <PanelRight size={16} />
        </button>
      </div>
    </div>
  );
}

function ShapesMenu({ close }: { close: () => void }) {
  const labware: LabwareKind[] = ["tube", "flask", "beaker", "syringe", "dish"];
  return (
    <div className="menu left" role="menu" aria-label="Insert shape or labware" data-testid="shapes-popover">
      <button type="button" role="menuitem" onClick={() => (A.addBrush("rect"), close())}>
        <Square size={14} /> <span className="grow">Rectangle</span> <kbd>R</kbd>
      </button>
      <button type="button" role="menuitem" onClick={() => (A.addBrush("ellipse"), close())}>
        <Circle size={14} /> <span className="grow">Ellipse</span> <kbd>O</kbd>
      </button>
      <button type="button" role="menuitem" onClick={() => (A.addBrush("line"), close())}>
        <Minus size={14} /> <span className="grow">Line</span> <kbd>⇧L</kbd>
      </button>
      <button type="button" role="menuitem" onClick={() => (studio.set({ tool: "frame" }), close())}>
        <Frame size={14} /> <span className="grow">Panel Frame</span> <kbd>F</kbd>
      </button>
      <hr />
      <div className="menu-heading">Labware</div>
      {labware.map((k) => (
        <button key={k} type="button" role="menuitem" onClick={() => (A.addBrush(k), close())}>
          <FlaskConical size={14} />
          <span className="grow" style={{ textTransform: "capitalize" }}>
            {k}
          </span>
        </button>
      ))}
    </div>
  );
}

function PlateInsertMenu({ close }: { close: () => void }) {
  const formats: PlateFormat[] = [6, 12, 24, 48, 96, 384];
  return (
    <div className="menu left" role="menu" aria-label="Insert microplate">
      <div className="menu-heading">Insert Microplate</div>
      {formats.map((f) => (
        <button key={f} type="button" role="menuitem" onClick={() => (A.addBrush("plate", { format: f }), close())}>
          <Grid3x3 size={14} />
          <span className="grow">{f}-well SBS plate</span>
        </button>
      ))}
      <hr />
      <button type="button" role="menuitem" onClick={() => (studio.set({ plateBuilderOpen: true }), close())}>
        <LayoutGrid size={14} />
        <span className="grow">Build Journal Plate…</span>
      </button>
    </div>
  );
}

function MenuItem({ id, close, label }: { id: string; close: () => void; label?: string }) {
  const c = COMMANDS.find((x) => x.id === id);
  if (!c) return null;
  const reason = c.disabled?.() ?? null;
  return (
    <button
      type="button"
      role="menuitem"
      aria-disabled={!!reason}
      disabled={!!reason}
      title={reason ?? undefined}
      onClick={() => {
        if (reason) return;
        c.run();
        close();
      }}
    >
      <span className="grow">
        {label ?? c.title}
        {reason && <small>{reason}</small>}
      </span>
      {c.keys && <kbd>{shortcutLabel(c.keys)}</kbd>}
    </button>
  );
}

function ExportMenu({ close }: { close: () => void }) {
  const { report, checking } = useReportState();
  const wasm = useWasmStatus();
  return (
    <div className="menu" role="menu" aria-label="Export" style={{ minWidth: 296 }}>
      <div className="menu-heading" style={{ paddingBottom: 6 }}>
        Preflight: {checking ? "checking…" : report.status} · {report.errors.length}E · {report.warnings.length}W
        {wasm.status === "ready" ? " · Rust WASM" : ""}
      </div>
      <MenuItem id="export-svg" close={close} />
      <MenuItem id="export-pdf" close={close} />
      <MenuItem id="export-tiff" close={close} />
      <MenuItem id="export-tiff600" close={close} />
      <MenuItem id="export-png" close={close} />
      <MenuItem id="export-png600" close={close} />
      <MenuItem id="export-motion-video" close={close} />
      <hr />
      <MenuItem id="save" close={close} label="Save .figsmith (canonical JSON)" />
      <MenuItem id="export-portable" close={close} label="Export .figsmithz (portable ZIP)" />
      <hr />
      <MenuItem id="copy-svg" close={close} />
      <MenuItem id="copy-png" close={close} />
      <MenuItem id="credits" close={close} />
      <MenuItem id="legend" close={close} />
    </div>
  );
}

// =========================================================================================
// 3. 28 px Open BioSuite Footer + Live BioSuite Handoff Sheet
// =========================================================================================
export function Footer() {
  const view = useStudio((s) => s.view);
  const pointerMm = useViewport((v) => v.pointerMm);
  const wasm = useWasmStatus();
  useCatalogVersion();
  const [peers, setPeers] = useState<VerifiedBioSuitePeer[]>([]);

  useEffect(() => {
    let cancelled = false;
    void discoverNativeBioSuitePeers().then((found) => {
      if (!cancelled) setPeers(found);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const approvedCount = getApprovedCatalogCount();
  const hydrated = isFullCatalogHydrated();
  const engineReady = wasm.status === "ready";
  const engineText =
    engineReady && hydrated
      ? `Rust WASM · ${approvedCount.toLocaleString()} medical illustrations`
      : engineReady
        ? `Rust WASM · ${wasm.loadedIcons.toLocaleString()} loaded`
        : hydrated
          ? `Local workspace · ${approvedCount.toLocaleString()} medical illustrations`
          : "Local workspace";

  const appUpdate = useStudio((s) => s.appUpdate);
  const hasUpdate = appUpdate?.status === "update_available" && Boolean(appUpdate.latestVersion);
  const currentVersion = appUpdate?.currentVersion ?? "0.1.0";

  return (
    <footer className="app-footer" aria-label="Status bar" data-testid="app-footer">
      <div className="footer-left truncate" data-testid="wasm-status-pill" title={engineText}>
        <i className={`led ${engineReady ? "on" : ""}`} aria-hidden="true" />
        <span>{engineText}</span>
        <button
          type="button"
          className={`footer-update-btn ${hasUpdate ? "available" : ""}`}
          data-testid="footer-update-btn"
          title={
            hasUpdate
              ? `FigSmith v${appUpdate?.latestVersion} available — click to download & restart`
              : `FigSmith v${currentVersion} — Check for signed updates`
          }
          onClick={() => {
            if (hasUpdate) studio.set({ updateDialogOpen: true });
            else void runUpdateCheck({ openDialog: true });
          }}
        >
          {hasUpdate ? `Update v${appUpdate?.latestVersion}` : `v${currentVersion}`}
        </button>
      </div>

      {view === "studio" && pointerMm && (
        <div className="footer-coords mono" aria-label="Cursor coordinates">
          <i className="divider" />
          <span>
            {pointerMm[0].toFixed(1)}, {pointerMm[1].toFixed(1)} mm
          </span>
        </div>
      )}

      <div className="footer-right">
        <button
          type="button"
          className="footer-suite-btn"
          data-testid="footer-biosuite-btn"
          onClick={() => studio.set({ biosuiteOpen: true })}
        >
          <Network size={13} />
          Open BioSuite
        </button>
        {BIOSUITE_PEERS.map((b) => {
          const live = peers.find((p) => p.app === b.id);
          return (
            <button
              key={b.id}
              type="button"
              className="footer-peer-btn"
              title={`${b.app} · ${live ? `Connected (PID ${live.pid})` : env.isTauri ? "Not running locally" : "Desktop bridge"}`}
              onClick={() => studio.set({ biosuiteOpen: true })}
            >
              <i className={`led ${live ? "on" : ""}`} aria-hidden="true" />
              {b.app} <span>:{b.port}</span>
            </button>
          );
        })}
        <button
          type="button"
          className="icon footer-workflow-btn"
          aria-label="Open BioSuite bridges"
          title="Open BioSuite bridges & linked panels"
          onClick={() => studio.set({ biosuiteOpen: true })}
        >
          <Workflow size={13} />
        </button>
      </div>
    </footer>
  );
}

export function BioSuiteSheet() {
  const open = useStudio((s) => s.biosuiteOpen);
  const d = useDoc().doc;
  const [um, setUm] = useState("");
  const [refresh, setRefresh] = useState<{ nodeId: Id; state: string }[] | null>(null);
  const [runtime, setRuntime] = useState<DesktopRuntimeInfo | null>(null);
  const [peers, setPeers] = useState<VerifiedBioSuitePeer[]>([]);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    void Promise.all([getDesktopRuntimeInfo(), discoverNativeBioSuitePeers()]).then(([rt, found]) => {
      if (cancelled) return;
      setRuntime(rt);
      setPeers(found);
    });
    return () => {
      cancelled = true;
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") studio.set({ biosuiteOpen: false });
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open]);

  if (!open) return null;

  const linked = Object.values(d.nodes).filter((n) => n.type === "linked_panel" || (n.type === "microplate" && n.sourceId));
  const fallbackReason = runtime
    ? "Peer not running locally"
    : env.isTauri
      ? "Desktop loopback bridge (:47861) initializing"
      : "Loopback bearer bridge requires FigSmith Desktop";

  return (
    <div className="curtain drawer" onClick={() => studio.set({ biosuiteOpen: false })}>
      <div
        className="sheet"
        role="dialog"
        aria-modal="true"
        aria-label="Open BioSuite bridges"
        data-modal-open="true"
        data-testid="biosuite-sheet"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sheet-title">
          <Network size={16} />
          <h3>Open BioSuite</h3>
          {runtime && <span className="tag green">:{runtime.port} Live</span>}
          <button type="button" className="icon" aria-label="Close Open BioSuite" onClick={() => studio.set({ biosuiteOpen: false })}>
            <X size={16} />
          </button>
        </div>

        <div className="sheet-body scroll stack">
          <small>
            Live local-first handoff with Bio for Humanity apps. Linked panels preserve source SHA-256 hashes and calibration metadata.
          </small>

          <div className="stack" style={{ gap: 8 }}>
            {BIOSUITE_PEERS.map((p) => {
              const live = peers.find((x) => x.app === p.id);
              return (
                <div key={p.id} className="card">
                  <div className="row">
                    <span className="row" style={{ gap: 7 }}>
                      <i className={`led ${live ? "on" : ""}`} />
                      <strong>{p.app}</strong>
                      <span className="mono muted">:{p.port}</span>
                    </span>
                    <span className={`tag ${live ? "green" : ""}`}>
                      {live ? "Connected" : runtime ? "Offline" : "Desktop bridge"}
                    </span>
                  </div>
                  <small style={{ marginTop: 4 }}>{p.kind}</small>
                  <small>{live ? `PID ${live.pid} · ${live.wsUrl}` : fallbackReason}</small>
                </div>
              );
            })}
          </div>

          <div className="card">
            <div className="row">
              <strong>Local image panel (PNG)</strong>
              <span className="tag green">Available</span>
            </div>
            <small style={{ marginTop: 4 }}>
              Explicit file grant with optional µm/px calibration for scale bars and FIG-009 checks.
            </small>
            <div className="row" style={{ marginTop: 8 }}>
              <label className="field grow">
                <span className="k">µm/px</span>
                <input
                  inputMode="decimal"
                  value={um}
                  placeholder="none"
                  onChange={(e) => setUm(e.target.value)}
                  aria-label="Calibration micrometers per pixel"
                />
              </label>
              <button
                type="button"
                className="secondary"
                onClick={() => void A.linkLocalImage(Number(um) > 0 ? Number(um) : null)}
              >
                Link PNG…
              </button>
            </div>
          </div>

          <div>
            <h4 style={{ marginBottom: 8 }}>Linked panels in this figure ({linked.length})</h4>
            {linked.length === 0 ? (
              <small>No linked panels yet.</small>
            ) : (
              <div className="stack" style={{ gap: 6 }}>
                {linked.map((n) => {
                  const src = d.provenance[(n as { sourceId: string }).sourceId];
                  const ev = src?.history.at(-1);
                  const ok = ev && (ev.media.mime === "application/json" || assets.has(ev.media.sha256));
                  const st = refresh?.find((r) => r.nodeId === n.id)?.state ?? (ok ? "cached" : "missing");
                  return (
                    <button
                      key={n.id}
                      type="button"
                      className="finding"
                      onClick={() => {
                        studio.set({ selection: [n.id], biosuiteOpen: false, view: "studio" });
                      }}
                    >
                      <Boxes size={14} />
                      <div style={{ minWidth: 0 }}>
                        <div className="truncate" style={{ fontSize: 12, fontWeight: 500 }}>
                          {n.name}
                        </div>
                        <small className="mono">
                          {src?.selector.app}/{src?.selector.kind} · {ev?.media.sha256.slice(0, 10)}…
                        </small>
                      </div>
                      <span className={`tag ${st === "cached" ? "green" : "danger"}`}>{st}</span>
                    </button>
                  );
                })}
              </div>
            )}
            <button
              type="button"
              className="secondary"
              style={{ marginTop: 10, width: "100%" }}
              onClick={() => setRefresh(A.refreshLinkedPanels())}
            >
              <RefreshCw size={13} /> Refresh all linked panels
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
