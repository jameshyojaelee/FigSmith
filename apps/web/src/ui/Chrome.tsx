// Airy 46 px 3-track draggable titlebar, notices, and status strip (docs/UI_CRAFT_REDESIGN.md §2).
import {
  AlertTriangle,
  ChevronDown,
  Download,
  Eye,
  HardDriveDownload,
  Info,
  Moon,
  MoreHorizontal,
  Redo2,
  Shield,
  Sparkles,
  Sun,
  Undo2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { ccBy3Banner } from "../audit/presentation";
import { assets } from "../bridge/assets";
import { engine, useWasmStatus, type EngineInfo } from "../bridge/engine";
import { env, type PrivacyTier } from "../bridge/platform";
import { JOURNAL_SPECS } from "../scene/registry";
import * as A from "../state/actions";
import { docStore, selectStudioMode, studio, useDoc, useStudio, type Proof, type SaveState } from "../state/studio";
import { useViewport } from "../state/viewport";
import type { StudioMode } from "../templates/templates";
import { COMMANDS, shortcutLabel } from "./commands";
import { FigSmithMark } from "./BrandMark";
import { selectedSummary, useReport } from "./Inspector";
import type { StudioLayout } from "./layout";

const MODES: { id: StudioMode; label: string; short: string; hint: string }[] = [
  {
    id: "plate",
    label: "Manuscript Plate",
    short: "Plate",
    hint: "Plate mode · pick a journal width in the Inspector or Build Plate, then drop plots or icons into lettered cells.",
  },
  {
    id: "pathway",
    label: "Pathway & Mechanism",
    short: "Pathway",
    hint: "Pathway mode · press M and drag to place a membrane, dock a receptor by its port, then L to connect a target.",
  },
  {
    id: "workflow",
    label: "Workflow & Abstract",
    short: "Workflow",
    hint: "Workflow mode · place a plate or tube from Brushes and connect steps with L.",
  },
];

const PRIVACY_LABELS: Record<PrivacyTier, { label: string; color: string }> = {
  open_local_default: { label: "Open Local Default", color: "var(--accent)" },
  metrics_only_redaction: { label: "Metrics-Only Redaction", color: "var(--review-ink)" },
  airgapped_local_only: { label: "Air-Gapped Local Only", color: "var(--live-ink)" },
};

const SAVE_PILL: Record<SaveState, string> = {
  new: "New",
  opened: "Open",
  disk: "Saved",
  downloaded: "Downloaded",
};

function sc(id: string) {
  return shortcutLabel(COMMANDS.find((c) => c.id === id)?.keys);
}

const NO_DRAG_SELECTOR =
  'button, input, textarea, select, a, [role="button"], [role="combobox"], [role="listbox"], [role="menu"], [role="dialog"], [data-no-drag], .traffic-lights-safe';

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

function handleTitlebarMouseDown(e: React.MouseEvent<HTMLElement>) {
  if (e.button !== 0 || e.detail !== 1) return;
  const target = e.target as HTMLElement | null;
  if (!target || target.closest(NO_DRAG_SELECTOR)) return;
  const tauriWin = (window as unknown as TauriGlobalWindow).__TAURI__?.window?.getCurrentWindow?.();
  void tauriWin?.startDragging?.();
}

function handleTitlebarDoubleClick(e: React.MouseEvent<HTMLElement>) {
  const target = e.target as HTMLElement | null;
  if (!target || target.closest(NO_DRAG_SELECTOR)) return;
  const tauriWin = (window as unknown as TauriGlobalWindow).__TAURI__?.window?.getCurrentWindow?.();
  void tauriWin?.toggleMaximize?.();
}

export function Toolbar({ layout }: { layout: StudioLayout }) {
  const snap = useDoc();
  const mode = useStudio((s) => s.mode);
  const chrome = useStudio((s) => s.chrome);
  const aiOpen = useStudio((s) => s.aiDrawerOpen);
  const proof = useStudio((s) => s.proof);
  const privacyTier = useStudio((s) => s.privacyTier);
  const saveState = useStudio((s) => s.saveState);
  const [menu, setMenu] = useState<null | "more" | "export" | "privacy" | "mode" | "proof">(null);
  const [title, setTitle] = useState<string | null>(null);
  const { showTitle, showUndoRedo, modeMenu } = layout.toolbar;

  const close = () => setMenu(null);
  useEffect(() => {
    if (!menu) return;
    const h = (e: PointerEvent) => !(e.target as HTMLElement).closest(".menu, [data-menu-trigger]") && close();
    const k = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("pointerdown", h);
    window.addEventListener("keydown", k);
    return () => {
      window.removeEventListener("pointerdown", h);
      window.removeEventListener("keydown", k);
    };
  }, [menu]);

  const privacyMeta = PRIVACY_LABELS[privacyTier];
  const dirty = docStore.dirty;
  const statusLabel = dirty ? "Edited" : SAVE_PILL[saveState];

  return (
    <header
      className={`toolbar ${modeMenu ? "compact-modes" : ""}`}
      role="toolbar"
      aria-label="FigSmith toolbar"
      onMouseDown={handleTitlebarMouseDown}
      onDoubleClick={handleTitlebarDoubleClick}
    >
      {/* Left track: Mac Tauri 78 px traffic-light clearance stays untouched; everything after is draggable */}
      <div className="tb-left">
        <div className="traffic-lights-safe" aria-hidden />
        <div className="tb-left-inner" data-tauri-drag-region>
          <div className="mark" data-tauri-drag-region>
            <FigSmithMark size={20} className="mark-dot" />
            {showTitle ? (
              <input
                className="doc-title"
                aria-label="Document title"
                value={title ?? snap.doc.title}
                onChange={(e) => setTitle(e.target.value)}
                onBlur={() => {
                  if (title !== null && title.trim() && title !== snap.doc.title) {
                    A.commit([{ op: "title", title: title.trim() }], "Rename");
                  }
                  setTitle(null);
                }}
                onKeyDown={(e) => {
                  e.stopPropagation();
                  if (e.key === "Enter") (e.target as HTMLInputElement).blur();
                  if (e.key === "Escape") setTitle(null);
                }}
              />
            ) : (
              <span className="brand-name" data-tauri-drag-region>
                FigSmith
              </span>
            )}
            <span
              className={`status-pill ${dirty ? "dirty" : ""}`}
              data-testid="doc-status-pill"
              aria-label={dirty ? "Unsaved changes" : `Document status: ${statusLabel}`}
            >
              {dirty && <span className="dirty-dot" aria-hidden />}
              {statusLabel}
            </span>
          </div>
          <div className="tb-drag-spacer" data-tauri-drag-region />
        </div>
      </div>

      {/* Center track: 228×32 Plate | Pathway | Workflow mode capsule (dead-center on full window) */}
      <div className="tb-center" data-tauri-drag-region>
        {modeMenu ? (
          <div className="tb-menu-anchor">
            <button
              type="button"
              className="btn outline"
              data-menu-trigger
              aria-haspopup="menu"
              aria-label="Studio mode"
              onClick={() => setMenu(menu === "mode" ? null : "mode")}
            >
              {MODES.find((m) => m.id === mode)?.short}
              <ChevronDown size={13} />
            </button>
            {menu === "mode" && (
              <div className="menu glass" role="menu" style={{ left: "50%", right: "auto", transform: "translateX(-50%)" }}>
                {MODES.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={mode === m.id}
                    title={m.hint}
                    onClick={() => {
                      selectStudioMode(m.id);
                      close();
                    }}
                  >
                    {m.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div className="mode-capsule" role="radiogroup" aria-label="Studio mode" data-testid="mode-capsule">
            {MODES.map((m) => (
              <button
                key={m.id}
                type="button"
                role="radio"
                aria-checked={mode === m.id}
                aria-pressed={mode === m.id}
                title={m.hint}
                onClick={() => selectStudioMode(m.id)}
              >
                {m.short}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Right track: generous draggable space + right-aligned 368 px utility cluster */}
      <div className="tb-right" data-tauri-drag-region>
        <div className="tb-drag-spacer" data-tauri-drag-region />
        <div className="tb-utilities">
          {showUndoRedo && (
            <>
              <button
                type="button"
                className="btn icon"
                title={`Undo (${sc("undo")})`}
                aria-label="Undo"
                disabled={!docStore.canUndo}
                onClick={() => docStore.undo()}
              >
                <Undo2 size={16} strokeWidth={1.75} />
              </button>
              <button
                type="button"
                className="btn icon"
                title={`Redo (${sc("redo")})`}
                aria-label="Redo"
                disabled={!docStore.canRedo}
                onClick={() => docStore.redo()}
              >
                <Redo2 size={16} strokeWidth={1.75} />
              </button>
            </>
          )}

          <button
            type="button"
            className="btn tb-cmd-btn"
            title={`Command palette (${sc("palette")})`}
            aria-label={`Command palette (${sc("palette")})`}
            onClick={() => studio.set({ paletteOpen: true })}
          >
            <span>{sc("palette") || "⌘K"}</span>
          </button>

          <button
            id="personal-ai-trigger"
            type="button"
            className="btn icon"
            aria-label="Personal AI"
            aria-pressed={aiOpen}
            title="Personal AI Copilot & MCP Setup"
            onClick={() => studio.set({ aiDrawerOpen: !aiOpen })}
          >
            <Sparkles size={16} strokeWidth={1.75} style={{ color: aiOpen ? "var(--action-ink)" : undefined }} />
          </button>

          <button
            type="button"
            className="btn icon"
            aria-label={chrome === "dark" ? "Switch to light chrome" : "Switch to dark chrome"}
            title="Chrome: Dark Studio / Light (never changes the file)"
            onClick={() => studio.set({ chrome: chrome === "dark" ? "light" : "dark" })}
          >
            {chrome === "dark" ? <Sun size={16} strokeWidth={1.75} /> : <Moon size={16} strokeWidth={1.75} />}
          </button>

          <div className="tb-menu-anchor">
            <button
              type="button"
              className="btn icon"
              data-menu-trigger
              aria-label="Proof view"
              aria-pressed={proof !== "off"}
              title="View → Proof (CVD / CMYK estimate)"
              aria-haspopup="menu"
              onClick={() => setMenu(menu === "proof" ? null : "proof")}
            >
              <Eye size={16} strokeWidth={1.75} />
              {proof !== "off" && <span className="tb-badge-dot" style={{ background: "var(--live-ink)" }} aria-hidden />}
            </button>
            {menu === "proof" && <ProofMenu close={close} />}
          </div>

          <div className="tb-menu-anchor">
            <button
              type="button"
              className="btn icon"
              data-menu-trigger
              title={`Privacy Shield · ${privacyMeta.label}`}
              aria-label={`Privacy Shield: ${privacyMeta.label}`}
              aria-haspopup="dialog"
              onClick={() => setMenu(menu === "privacy" ? null : "privacy")}
            >
              <Shield size={16} strokeWidth={1.75} />
              <span className="tb-badge-dot" style={{ background: privacyMeta.color }} aria-hidden />
            </button>
            {menu === "privacy" && (
              <div className="menu glass" role="dialog" aria-label="Privacy Shield" style={{ width: 308, padding: 12 }}>
                <b>Privacy Shield · {privacyMeta.label}</b>
                <p className="hint" style={{ margin: "6px 0" }}>
                  Zero telemetry, zero probes on launch, zero cloud uploads. Select your monotonic R-18 policy:
                </p>
                {(
                  [
                    ["open_local_default", "Open Local Default", "Approved local host; zero telemetry"],
                    ["metrics_only_redaction", "Metrics-Only Redaction", "Hard-blocks previews with PRIVACY_PIXEL_REDACTED"],
                    ["airgapped_local_only", "Air-Gapped Local Only", "Local Ollama only; blocks non-loopback & cloud CLIs"],
                  ] as [PrivacyTier, string, string][]
                ).map(([id, label, desc]) => (
                  <button
                    key={id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={privacyTier === id}
                    style={{ marginTop: 4 }}
                    onClick={() => {
                      void A.updatePrivacyTier(id);
                      close();
                    }}
                  >
                    <span className="grow">
                      <div style={{ fontWeight: 600, fontSize: 12 }}>{label}</div>
                      <div className="hint" style={{ fontSize: 11 }}>{desc}</div>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="tb-menu-anchor">
            <button
              type="button"
              className="btn icon"
              data-menu-trigger
              aria-label="More"
              title="More commands"
              aria-haspopup="menu"
              onClick={() => setMenu(menu === "more" ? null : "more")}
            >
              <MoreHorizontal size={16} strokeWidth={1.75} />
            </button>
            {menu === "more" && <MoreMenu close={close} includeUndoRedo={!showUndoRedo} />}
          </div>

          <div className="tb-menu-anchor">
            <button
              type="button"
              className="btn primary tb-export-btn"
              data-menu-trigger
              aria-haspopup="menu"
              onClick={() => setMenu(menu === "export" ? null : "export")}
            >
              <Download size={14} strokeWidth={2} />
              <span>Export</span>
            </button>
            {menu === "export" && <ExportMenu close={close} />}
          </div>
        </div>
      </div>
    </header>
  );
}

function Item({ id, close, label }: { id: string; close: () => void; label?: string }) {
  const c = COMMANDS.find((x) => x.id === id);
  if (!c) return null;
  const reason = c.disabled?.() ?? null;
  return (
    <button
      type="button"
      role="menuitem"
      aria-disabled={!!reason}
      title={reason ?? undefined}
      onClick={() => {
        if (reason) return;
        c.run();
        close();
      }}
      style={{ opacity: reason ? 0.5 : 1 }}
    >
      <span className="grow">
        {label ?? c.title}
        {reason && <div className="hint">{reason}</div>}
      </span>
      {c.keys && <span className="kbd">{shortcutLabel(c.keys)}</span>}
    </button>
  );
}

function ExportMenu({ close }: { close: () => void }) {
  const report = useReport();
  const wasm = useWasmStatus();
  return (
    <div className="menu glass" role="menu" aria-label="Export" style={{ minWidth: 280 }}>
      <div className="hint" style={{ padding: "4px 8px" }}>
        Preflight: {report.status} · {report.errors.length} errors, {report.warnings.length} warnings
        {wasm.status === "ready" && " · Rust WASM ready"}
      </div>
      <Item id="export-svg" close={close} />
      <Item id="export-pdf" close={close} />
      <Item id="export-tiff" close={close} />
      <Item id="export-tiff600" close={close} />
      <Item id="export-png" close={close} />
      <Item id="export-png600" close={close} />
      <hr />
      <Item id="save" close={close} label="Save .figsmith (canonical JSON)" />
      <Item id="export-portable" close={close} label="Export .figsmithz (portable ZIP)" />
      <hr />
      <Item id="copy-svg" close={close} />
      <Item id="copy-png" close={close} />
      <Item id="credits" close={close} />
      <Item id="legend" close={close} />
    </div>
  );
}

function ProofMenu({ close }: { close: () => void }) {
  const proof = useStudio((s) => s.proof);
  const items: [Proof, string][] = [
    ["off", "Off"],
    ["protanopia", "Protanopia"],
    ["deuteranopia", "Deuteranopia"],
    ["tritanopia", "Tritanopia"],
    ["grayscale", "Grayscale"],
    ["cmyk", "CMYK Soft-Proof · estimate"],
  ];
  return (
    <div className="menu glass" role="menu" aria-label="Proof">
      {items.map(([id, label]) => (
        <button
          key={id}
          type="button"
          role="menuitemradio"
          aria-checked={proof === id}
          onClick={() => {
            studio.set({ proof: id });
            close();
          }}
        >
          {label}
        </button>
      ))}
      <hr />
      <div className="hint" style={{ padding: "2px 8px 6px" }}>
        Viénot/Brettel in linear sRGB, paper bounds only. Never exported, never in undo.
      </div>
    </div>
  );
}

function MoreMenu({ close, includeUndoRedo }: { close: () => void; includeUndoRedo: boolean }) {
  const [info, setInfo] = useState<EngineInfo | null>(null);
  const wasm = useWasmStatus();
  useEffect(() => {
    void engine.info().then(setInfo);
  }, [wasm.status]);
  return (
    <div className="menu glass" role="menu" aria-label="More">
      {includeUndoRedo && (
        <>
          <Item id="undo" close={close} />
          <Item id="redo" close={close} />
          <hr />
        </>
      )}
      <Item id="open" close={close} />
      <Item id="import-svg" close={close} />
      <Item id="save-as" close={close} />
      <Item id="export-portable" close={close} />
      <Item id="generate-plate" close={close} />
      <Item id="open-library" close={close} />
      <Item id="templates" close={close} />
      <Item id="new-plate" close={close} />
      <hr />
      <Item id="personal-ai" close={close} />
      <Item id="artboard-white" close={close} />
      <Item id="artboard-dark" close={close} />
      <Item id="toggle-grid" close={close} />
      <Item id="zero-only" close={close} />
      <Item id="link-image" close={close} />
      <Item id="refresh" close={close} />
      <hr />
      <Item id="shortcuts" close={close} />
      <div className="hint" style={{ padding: "4px 8px" }}>
        Engine: {wasm.status === "ready" ? `Rust WASM v${wasm.version}` : `TypeScript v${info?.version ?? "…"}`} · schema{" "}
        {info?.schemaVersion ?? "1.0.0"}
        <br />
        Pack:{" "}
        {wasm.status === "ready"
          ? `${wasm.loadedIcons.toLocaleString()} icons (${wasm.cacheTier ?? "memory"}) · ${wasm.hasFonts ? "Arimo + STIX loaded" : "fonts loading"}`
          : wasm.status === "loading"
            ? "hydrating pack-core-hero.fspack…"
            : "fallback catalog"}
        <br />
        Shell: {env.isTauri ? "Tauri desktop" : "Web Studio"} · cache {env.userAgent.includes("Chrome") ? "128" : "96"} MiB cap
      </div>
    </div>
  );
}

export function Notices() {
  const d = useDoc().doc;
  const saveState = useStudio((s) => s.saveState);
  const banner = ccBy3Banner(d);
  const browserDraft = !env.isTauri && !env.canSaveInPlace;
  const persistence = assets.persistence();
  return (
    <div role="region" aria-label="Notices">
      {banner.show && (
        <div className="notice review" role="alert" data-testid="ccby3-banner">
          <AlertTriangle size={15} className="ico" aria-hidden />
          <span className="txt">
            <b>CC-BY-3.0 credit required</b> · {banner.count} asset{banner.count === 1 ? "" : "s"} on canvas (including hidden
            or nested). Review and copy credits.
          </span>
          <button
            type="button"
            className="btn sm outline"
            onClick={() => {
              studio.set({ creditsOpen: true, inspectorOpen: true, aiDrawerOpen: false, selection: [] });
              setTimeout(() => document.getElementById("credits")?.scrollIntoView({ block: "start" }), 30);
            }}
          >
            Review credits
          </button>
          <button type="button" className="btn sm outline" onClick={() => void A.copyCredits("ledger")}>
            Copy credits
          </button>
        </div>
      )}
      {browserDraft && (
        <div className="notice draft" role="status" data-testid="draft-banner">
          <HardDriveDownload size={15} className="ico" aria-hidden />
          <span className="txt">
            <b>Browser Draft — Download <code>.figsmith</code></b> · this browser cannot save in place
            {saveState === "downloaded" ? "; last download is not a confirmed disk save" : ""}. Media cache:{" "}
            {persistence === "memory" ? "volatile memory — closing the tab loses linked images" : "IndexedDB on this device"}.
          </span>
          <button type="button" className="btn sm outline" onClick={() => void A.saveDocument(false)}>
            Download .figsmith
          </button>
        </div>
      )}
    </div>
  );
}

export function StatusBar({ compact = false }: { compact?: boolean }) {
  const p = useViewport((v) => v.pointerMm);
  const zoom = useViewport((v) => v.camera.zoom);
  const snap = useDoc();
  const selection = useStudio((s) => s.selection);
  const target = useStudio((s) => s.target);
  const wasm = useWasmStatus();
  const report = useReport();
  const [detailsOpen, setDetailsOpen] = useState(false);

  const d = snap.doc;
  const linked = Object.values(d.nodes).filter((n) => n.type === "linked_panel");
  const missing = linked.filter((n) => n.type === "linked_panel" && !A.mediaFor(n.sourceId)).length;
  const spec = JOURNAL_SPECS[d.journalPreset];
  void selection;

  useEffect(() => {
    if (!detailsOpen) return;
    const h = (e: PointerEvent) =>
      !(e.target as HTMLElement).closest(".status-details-pop, [data-status-details-trigger]") && setDetailsOpen(false);
    window.addEventListener("pointerdown", h);
    return () => window.removeEventListener("pointerdown", h);
  }, [detailsOpen]);

  return (
    <footer className="status" aria-label="Status">
      {!compact && (
        <span>
          X <b>{p ? p[0].toFixed(1) : "—"}</b> Y <b>{p ? p[1].toFixed(1) : "—"}</b> mm
        </span>
      )}
      <span>
        Sel <b>{selectedSummary()}</b>
      </span>
      <span>
        Zoom <b>{Math.round(zoom * 100)}%</b>
      </span>
      {!compact && (
        <>
          <span>
            Output{" "}
            <b>
              {target.format.toUpperCase()}
              {target.dpi ? ` ${target.dpi} DPI` : ""}
            </b>{" "}
            · {spec.widthMm} mm
          </span>
          <span>
            Links <b>{linked.length ? `${linked.length - missing} cached${missing ? `, ${missing} missing` : ""}` : "none"}</b>
          </span>
          {wasm.status === "ready" && (
            <span data-testid="wasm-status-pill">
              Core pack · <b>{wasm.loadedIcons.toLocaleString()} loaded</b>
            </span>
          )}
        </>
      )}
      {compact && (
        <div style={{ position: "relative" }}>
          <button
            type="button"
            className="btn sm"
            data-status-details-trigger
            style={{ height: 22 }}
            aria-expanded={detailsOpen}
            onClick={() => setDetailsOpen((v) => !v)}
          >
            <Info size={12} /> Details
          </button>
          {detailsOpen && (
            <div
              className="status-details-pop glass"
              role="dialog"
              aria-label="Document details"
              style={{ position: "fixed", left: 12, bottom: 34, padding: 10, borderRadius: 12, zIndex: 60, minWidth: 230 }}
            >
              <div style={{ fontSize: 12, display: "flex", flexDirection: "column", gap: 4 }}>
                <div>
                  Pointer: <b>{p ? `${p[0].toFixed(1)}, ${p[1].toFixed(1)} mm` : "—"}</b>
                </div>
                <div>
                  Output: <b>{target.format.toUpperCase()}{target.dpi ? ` ${target.dpi} DPI` : ""}</b> · {spec.widthMm} mm
                </div>
                <div>
                  Links: <b>{linked.length ? `${linked.length - missing} cached${missing ? `, ${missing} missing` : ""}` : "none"}</b>
                </div>
                {wasm.status === "ready" && (
                  <div data-testid="wasm-status-pill">
                    Core pack · <b>{wasm.loadedIcons.toLocaleString()} loaded</b>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
      <span className="sp" />
      <button
        type="button"
        className="btn sm"
        onClick={() => studio.set({ inspectorOpen: true, aiDrawerOpen: false })}
        title="Reviewer #2 preflight"
        style={{ height: 22 }}
      >
        <span className={report.errors.length ? "sev-error" : report.warnings.length ? "sev-warning" : "sev-info"}>●</span>
        Preflight{" "}
        <b>
          {report.errors.length}E · {report.warnings.length}W
        </b>
      </button>
      {!compact && (
        <span>
          {docStore.dirty ? "Edited" : "No changes"} · rev {snap.rev}
        </span>
      )}
    </footer>
  );
}
