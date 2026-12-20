// Toolbar, notices, status strip and menus (§2 Window and density).
import {
  AlertTriangle,
  ChevronDown,
  Command as CmdIcon,
  Download,
  Eye,
  Hand,
  HardDriveDownload,
  Moon,
  MoreHorizontal,
  MousePointer2,
  Redo2,
  Shield,
  Sparkles,
  Spline,
  Sun,
  Type,
  Undo2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { ccBy3Banner } from "../audit/presentation";
import { assets } from "../bridge/assets";
import { engine, useWasmStatus, type EngineInfo } from "../bridge/engine";
import { env, type PrivacyTier } from "../bridge/platform";
import { JOURNAL_SPECS } from "../scene/registry";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio, type Proof } from "../state/studio";
import { useViewport } from "../state/viewport";
import type { StudioMode } from "../templates/templates";
import { COMMANDS, shortcutLabel } from "./commands";
import { selectedSummary, useReport } from "./Inspector";
import type { StudioLayout } from "./layout";

const MODES: { id: StudioMode; label: string; short: string }[] = [
  { id: "plate", label: "Manuscript Plate", short: "Plate" },
  { id: "pathway", label: "Pathway & Mechanism", short: "Pathway" },
  { id: "workflow", label: "Workflow & Abstract", short: "Workflow" },
];

function sc(id: string) {
  return shortcutLabel(COMMANDS.find((c) => c.id === id)?.keys);
}

export function Toolbar({ layout }: { layout: StudioLayout }) {
  const snap = useDoc();
  const mode = useStudio((s) => s.mode);
  const chrome = useStudio((s) => s.chrome);
  const tool = useStudio((s) => s.tool);
  const aiOpen = useStudio((s) => s.aiDrawerOpen);
  const privacyTier = useStudio((s) => s.privacyTier);
  const [menu, setMenu] = useState<null | "more" | "export" | "privacy" | "mode" | "proof">(null);
  const [title, setTitle] = useState<string | null>(null);
  const { showTitle, showLabels, modeMenu } = layout.toolbar;
  const longModes = layout.width - layout.titlebarInset >= 1560;
  const compact = layout.width < 760;
  const close = () => setMenu(null);
  useEffect(() => {
    if (!menu) return;
    const h = (e: PointerEvent) => !(e.target as HTMLElement).closest(".menu, [data-menu-trigger]") && close();
    window.addEventListener("pointerdown", h);
    return () => window.removeEventListener("pointerdown", h);
  }, [menu]);
  const tools: { id: typeof tool; icon: React.ReactNode; label: string; cmd: string }[] = [
    { id: "select", icon: <MousePointer2 size={15} />, label: "Select", cmd: "t-select" },
    { id: "hand", icon: <Hand size={15} />, label: "Hand", cmd: "t-hand" },
    { id: "text", icon: <Type size={15} />, label: "Text", cmd: "t-text" },
    { id: "connector", icon: <Spline size={15} />, label: "Connector", cmd: "t-connector" },
  ];
  const privacyShort =
    privacyTier === "airgapped_local_only"
      ? "Air-Gap"
      : privacyTier === "metrics_only_redaction"
        ? "Metrics"
        : "Local only";

  return (
    <header className="toolbar" data-tauri-drag-region role="toolbar" aria-label="FigSmith toolbar">
      <div className="mark">
        <span className="mark-dot" aria-hidden>F</span>
        {showTitle ? (
          <input
            className="doc-title"
            aria-label="Document title"
            value={title ?? snap.doc.title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={() => {
              if (title !== null && title.trim() && title !== snap.doc.title) A.commit([{ op: "title", title: title.trim() }], "Rename");
              setTitle(null);
            }}
            onKeyDown={(e) => {
              e.stopPropagation();
              if (e.key === "Enter") (e.target as HTMLInputElement).blur();
              if (e.key === "Escape") setTitle(null);
            }}
          />
        ) : (
          <b style={{ whiteSpace: "nowrap" }}>FigSmith</b>
        )}
        {docStore.dirty && <span className="dirty-dot" title="Unsaved changes" aria-label="Unsaved changes" />}
      </div>
      {modeMenu ? (
        <div style={{ position: "relative" }}>
          <button className="btn outline" data-menu-trigger onClick={() => setMenu(menu === "mode" ? null : "mode")} aria-haspopup="menu">
            {MODES.find((m) => m.id === mode)?.short} <ChevronDown size={13} />
          </button>
          {menu === "mode" && (
            <div className="menu" role="menu" style={{ left: 0, right: "auto" }}>
              {MODES.map((m) => (
                <button key={m.id} role="menuitemradio" aria-checked={mode === m.id} onClick={() => { studio.set({ mode: m.id }); close(); }}>
                  {m.label}
                </button>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="seg" role="radiogroup" aria-label="Studio mode">
          {MODES.map((m) => (
            <button
              key={m.id}
              role="radio"
              aria-checked={mode === m.id}
              aria-pressed={mode === m.id}
              title={m.label}
              onClick={() => studio.set({ mode: m.id, leftTab: m.id === "plate" ? "templates" : m.id === "pathway" ? "icons" : "templates" })}
            >
              {longModes ? m.label : m.short}
            </button>
          ))}
        </div>
      )}
      {!compact && (
        <div className="seg" role="group" aria-label="Tools">
          {tools.map((t) => (
            <button key={t.id} aria-pressed={tool === t.id} title={`${t.label} (${sc(t.cmd)})`} aria-label={t.label} onClick={() => studio.set({ tool: t.id })}>
              {t.icon}
            </button>
          ))}
        </div>
      )}
      <div className="drag" data-tauri-drag-region />
      {!compact && (
        <button className="btn icon" title={`Undo (${sc("undo")})`} aria-label="Undo" disabled={!docStore.canUndo} onClick={() => docStore.undo()}>
          <Undo2 size={15} />
        </button>
      )}
      {!compact && (
        <button className="btn icon" title={`Redo (${sc("redo")})`} aria-label="Redo" disabled={!docStore.canRedo} onClick={() => docStore.redo()}>
          <Redo2 size={15} />
        </button>
      )}
      <button className="btn outline" title={`Command palette (${sc("palette")})`} onClick={() => studio.set({ paletteOpen: true })}>
        <CmdIcon size={14} />
        {showLabels && <span>Commands</span>}
        {!compact && <span className="kbd">{sc("palette")}</span>}
      </button>
      <button
        id="personal-ai-trigger"
        className="btn icon"
        aria-label="Personal AI"
        aria-pressed={aiOpen}
        title="Personal AI Copilot & MCP Setup"
        onClick={() => studio.set({ aiDrawerOpen: !aiOpen })}
      >
        <Sparkles size={15} style={{ color: aiOpen ? "var(--action-ink)" : undefined }} />
      </button>
      <button
        className="btn icon"
        aria-label={chrome === "dark" ? "Switch to light chrome" : "Switch to dark chrome"}
        title="Chrome: Dark Studio / Light (never changes the file)"
        onClick={() => studio.set({ chrome: chrome === "dark" ? "light" : "dark" })}
      >
        {chrome === "dark" ? <Sun size={15} /> : <Moon size={15} />}
      </button>
      <div style={{ position: "relative" }}>
        <button className="btn icon" data-menu-trigger aria-label="Proof view" title="View → Proof (CVD / CMYK estimate)" aria-haspopup="menu" onClick={() => setMenu(menu === "proof" ? null : "proof")}>
          <Eye size={15} />
        </button>
        {menu === "proof" && <ProofMenu close={close} />}
      </div>
      <div style={{ position: "relative" }}>
        <button className="btn" data-menu-trigger title="Privacy Shield" onClick={() => setMenu(menu === "privacy" ? null : "privacy")} aria-haspopup="dialog">
          <Shield size={14} style={{ color: "var(--action-ink)" }} />
          {showLabels && <span>{privacyShort}</span>}
        </button>
        {menu === "privacy" && (
          <div className="menu" role="dialog" aria-label="Privacy Shield" style={{ width: 308, padding: 12 }}>
            <b>Privacy Shield · {privacyTier}</b>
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
      <div style={{ position: "relative" }}>
        <button className="btn icon" data-menu-trigger aria-label="More" aria-haspopup="menu" onClick={() => setMenu(menu === "more" ? null : "more")}>
          <MoreHorizontal size={16} />
        </button>
        {menu === "more" && <MoreMenu close={close} />}
      </div>
      <div style={{ position: "relative" }}>
        <button className="btn primary" data-menu-trigger aria-haspopup="menu" onClick={() => setMenu(menu === "export" ? null : "export")}>
          <Download size={14} />Export
        </button>
        {menu === "export" && <ExportMenu close={close} />}
      </div>
    </header>
  );
}

function Item({ id, close, label }: { id: string; close: () => void; label?: string }) {
  const c = COMMANDS.find((x) => x.id === id)!;
  const reason = c.disabled?.() ?? null;
  return (
    <button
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
    <div className="menu" role="menu" aria-label="Export" style={{ minWidth: 276 }}>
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
    <div className="menu" role="menu" aria-label="Proof">
      {items.map(([id, label]) => (
        <button key={id} role="menuitemradio" aria-checked={proof === id} onClick={() => { studio.set({ proof: id }); close(); }}>
          {label}
        </button>
      ))}
      <hr />
      <div className="hint" style={{ padding: "2px 8px 6px" }}>Viénot/Brettel in linear sRGB, paper bounds only. Never exported, never in undo.</div>
    </div>
  );
}

function MoreMenu({ close }: { close: () => void }) {
  const [info, setInfo] = useState<EngineInfo | null>(null);
  const wasm = useWasmStatus();
  useEffect(() => {
    void engine.info().then(setInfo);
  }, [wasm.status]);
  return (
    <div className="menu" role="menu" aria-label="More">
      <Item id="open" close={close} />
      <Item id="import-svg" close={close} />
      <Item id="save-as" close={close} />
      <Item id="export-portable" close={close} />
      <Item id="templates" close={close} />
      <Item id="generate-plate" close={close} />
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
        Engine: {wasm.status === "ready" ? `Rust WASM v${wasm.version}` : `TypeScript v${info?.version ?? "…"}`} · schema {info?.schemaVersion ?? "1.0.0"}
        <br />
        Pack: {wasm.status === "ready" ? `${wasm.loadedIcons} icons (${wasm.cacheTier ?? "memory"}) · ${wasm.hasFonts ? "Arimo + STIX loaded" : "fonts loading"}` : wasm.status === "loading" ? "hydrating pack-core-hero.fspack…" : "fallback catalog"}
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
            <b>CC-BY-3.0 credit required</b> · {banner.count} asset{banner.count === 1 ? "" : "s"} on canvas (including hidden or nested). Review and copy credits.
          </span>
          <button
            className="btn sm outline"
            onClick={() => {
              studio.set({ creditsOpen: true, inspectorOpen: true, selection: [] });
              setTimeout(() => document.getElementById("credits")?.scrollIntoView({ block: "start" }), 30);
            }}
          >
            Review credits
          </button>
          <button className="btn sm outline" onClick={() => void A.copyCredits("ledger")}>Copy credits</button>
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
          <button className="btn sm outline" onClick={() => void A.saveDocument(false)}>Download .figsmith</button>
        </div>
      )}
    </div>
  );
}

export function StatusBar() {
  const p = useViewport((v) => v.pointerMm);
  const zoom = useViewport((v) => v.camera.zoom);
  const snap = useDoc();
  const selection = useStudio((s) => s.selection);
  const target = useStudio((s) => s.target);
  const wasm = useWasmStatus();
  const report = useReport();
  const d = snap.doc;
  const linked = Object.values(d.nodes).filter((n) => n.type === "linked_panel");
  const missing = linked.filter((n) => n.type === "linked_panel" && !A.mediaFor(n.sourceId)).length;
  const spec = JOURNAL_SPECS[d.journalPreset];
  void selection;
  return (
    <footer className="status" aria-label="Status">
      <span>X <b>{p ? p[0].toFixed(1) : "—"}</b> Y <b>{p ? p[1].toFixed(1) : "—"}</b> mm</span>
      <span>Sel <b>{selectedSummary()}</b></span>
      <span>Zoom <b>{Math.round(zoom * 100)}%</b></span>
      <span>Output <b>{target.format.toUpperCase()}{target.dpi ? ` ${target.dpi} DPI` : ""}</b> · {spec.widthMm} mm</span>
      <span>Links <b>{linked.length ? `${linked.length - missing} cached${missing ? `, ${missing} missing` : ""}` : "none"}</b></span>
      {wasm.status === "ready" && (
        <span data-testid="wasm-status-pill">Core pack · <b>{wasm.loadedIcons} loaded</b></span>
      )}
      <span className="sp" />
      <button className="btn sm" onClick={() => studio.set({ inspectorOpen: true })} title="Reviewer #2 preflight" style={{ height: 22 }}>
        <span className={report.errors.length ? "sev-error" : report.warnings.length ? "sev-warning" : "sev-info"}>●</span>
        Preflight <b>{report.errors.length}E · {report.warnings.length}W</b>
      </button>
      <span>{docStore.dirty ? "Edited" : "No changes"} · rev {snap.rev}</span>
    </footer>
  );
}
