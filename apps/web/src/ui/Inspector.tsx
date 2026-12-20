// Right contextual Inspector (docs/UI_CRAFT_REDESIGN.md §5):
// Hairline-separated sections, custom Picker (zero native <select>), bespoke Journal Preset picker
// with badge pill, anchored Theme Recolor popover with 6 live swatches, Build Plate action,
// SelectionBar inspector fallback row, and circular 40×40 SVG Reviewer #2 score ring.
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronDown,
  ClipboardCopy,
  Info,
  LayoutGrid,
  Wrench,
} from "lucide-react";
import { Fragment, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { drawerRows, gateLabel } from "../audit/presentation";
import { PLATE_GRID, wellLabel } from "../bio/primitives";
import { assets } from "../bridge/assets";
import { engine, useWasmStatus, wasmRuntime } from "../bridge/engine";
import { iconById } from "../catalog/catalog";
import { mm3, roundAway } from "../scene/canonical";
import { hasPose, minScale, parentMap, worldBounds, worldMatrix } from "../scene/geometry";
import { JOURNAL_SPECS, PALETTE_LABEL, PALETTES, PLATE_PRESETS, PRESET_LABEL } from "../scene/registry";
import type { ConnectorKind, Id, LabwareKind, Palette, PlateFormat, Preset, Report, SceneNode, Well } from "../scene/types";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio } from "../state/studio";
import { Credits } from "./Credits";
import { LicensePill } from "./LeftDock";
import { Picker, type PickerOption } from "./Picker";
import { formatJournalBadge } from "./PlateBuilderDialog";
import { SelectionActionsRow } from "./SelectionBar";

function useReportState(): { report: Report; fromRust: boolean } {
  const snap = useDoc();
  const target = useStudio((s) => s.target);
  const wasm = useWasmStatus();
  const syncReport = useMemo(
    () => engine.audit(docStore.doc, snap.rev, target, { hasMedia: (s) => assets.has(s) }),
    [snap.rev, snap.doc, target],
  );
  const [rustAudit, setRustAudit] = useState<{ key: string; report: Report } | null>(null);
  const auditKey = `${snap.doc.documentId}:${snap.rev}:${target.format}:${target.dpi ?? "null"}`;

  useEffect(() => {
    if (wasm.status !== "ready") return;
    let cancelled = false;
    void wasmRuntime
      .audit(docStore.doc, target)
      .then((rep) => {
        if (!cancelled) {
          setRustAudit({ key: auditKey, report: { ...rep, rev: snap.rev } });
        }
      })
      .catch(() => {
        // Keep synchronous TS report on edge cases
      });
    return () => {
      cancelled = true;
    };
  }, [auditKey, wasm.status, snap.doc, snap.rev, target]);

  const fromRust = Boolean(rustAudit && rustAudit.key === auditKey);
  return { report: fromRust ? rustAudit!.report : syncReport, fromRust };
}

export function useReport(): Report {
  return useReportState().report;
}

export function Inspector({ bodyRef }: { bodyRef?: React.RefObject<HTMLDivElement | null> }) {
  const d = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const nodes = selection.map((id) => d.nodes[id]).filter(Boolean) as SceneNode[];
  const n = nodes.length === 1 ? nodes[0] : null;
  return (
    <div className="dock right" style={{ height: "100%" }} aria-label="Inspector">
      <div ref={bodyRef} className="dock-body">
        {nodes.length > 0 && <Transform nodes={nodes} />}
        {nodes.length > 0 && <SelectionActionsRow />}
        {nodes.length === 0 && <DocumentPanel />}
        {n && <Contextual node={n} />}
        {nodes.length > 1 && <MultiPanel ids={selection} />}
        <ReviewerDrawer />
        <Credits />
      </div>
    </div>
  );
}

// ---------- numeric field with units (Enter commits, Escape restores, arrows nudge) ----------
export function NumField({
  label,
  value,
  unit,
  onCommit,
  step = 0.1,
  min,
  max,
  disabled,
  places = 3,
}: {
  label: string;
  value: number | "Mixed";
  unit: string;
  onCommit: (v: number) => void;
  step?: number;
  min?: number;
  max?: number;
  disabled?: boolean;
  places?: number;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = draft ?? (value === "Mixed" ? "Mixed" : String(Number(value.toFixed(places))));
  const commitVal = (raw: string) => {
    setDraft(null);
    const m = /^\s*(-?\d*\.?\d+)\s*(mm|pt|°|deg|%)?\s*$/.exec(raw);
    if (!m) return;
    let v = Number(m[1]);
    if (m[2] === "pt" && unit === "mm") v = (v * 25.4) / 72;
    if (min !== undefined) v = Math.max(min, v);
    if (max !== undefined) v = Math.min(max, v);
    onCommit(roundAway(v, places));
  };
  return (
    <label className="field" title={label}>
      <span className="k">{label}</span>
      <input
        value={shown}
        disabled={disabled}
        inputMode="decimal"
        aria-label={label}
        onFocus={(e) => e.currentTarget.select()}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={(e) => draft !== null && commitVal(e.target.value)}
        onKeyDown={(e) => {
          e.stopPropagation();
          if (e.key === "Enter") commitVal((e.target as HTMLInputElement).value);
          if (e.key === "Escape") setDraft(null);
          if ((e.key === "ArrowUp" || e.key === "ArrowDown") && value !== "Mixed") {
            e.preventDefault();
            const s = e.shiftKey ? step * 10 : e.altKey ? step / 10 : step;
            commitVal(String(value + (e.key === "ArrowUp" ? s : -s)));
          }
        }}
      />
      <span className="u">{unit}</span>
    </label>
  );
}

function Transform({ nodes }: { nodes: SceneNode[] }) {
  const d = docStore.doc;
  const pm = parentMap(d);
  const posed = nodes.filter(hasPose);
  const same = <T,>(f: (n: (typeof posed)[0]) => T): T | "Mixed" =>
    posed.every((n) => f(n) === f(posed[0])) ? f(posed[0]) : "Mixed";
  const set = (label: string, f: (n: (typeof posed)[0], v: number) => SceneNode) => (v: number) =>
    A.commit(
      posed.filter((n) => !n.locked).map((n) => ({ op: "put" as const, node: f(n, v) })),
      label,
    );
  const b = nodes.length === 1 ? worldBounds(d, nodes[0].id, pm) : null;
  const locked = nodes.some((n) => n.locked);
  if (!posed.length) return null;
  return (
    <div className="section">
      <h3>Transform {locked && <span className="pill">locked</span>}</h3>
      <div className="grid2">
        <NumField
          label="X"
          unit="mm"
          value={same((n) => n.originMm[0])}
          onCommit={set("Move X", (n, v) => ({ ...n, originMm: [mm3(v), n.originMm[1]] }))}
          disabled={locked}
        />
        <NumField
          label="Y"
          unit="mm"
          value={same((n) => n.originMm[1])}
          onCommit={set("Move Y", (n, v) => ({ ...n, originMm: [n.originMm[0], mm3(v)] }))}
          disabled={locked}
        />
        <NumField
          label="∠"
          unit="°"
          value={same((n) => n.rotationDeg)}
          onCommit={set("Rotate", (n, v) => ({
            ...n,
            rotationDeg: roundAway(((((v + 180) % 360) + 360) % 360) - 180, 3),
          }))}
          step={1}
          disabled={locked}
        />
        <NumField
          label="Opacity"
          unit="%"
          value={same((n) => Math.round(n.opacity * 100))}
          onCommit={set("Opacity", (n, v) => ({ ...n, opacity: Math.max(0, Math.min(1, v / 100)) }))}
          step={5}
          min={0}
          max={100}
          places={0}
          disabled={locked}
        />
      </div>
      {b && (
        <div className="hint" style={{ marginTop: 6 }}>
          World bounds {b.w.toFixed(2)} × {b.h.toFixed(2)} mm at ({b.x.toFixed(2)}, {b.y.toFixed(2)})
        </div>
      )}
      <div className="row" style={{ marginTop: 8 }}>
        <button
          type="button"
          className="btn sm outline"
          onClick={() => A.commit(nodes.map((n) => ({ op: "put" as const, node: { ...n, locked: !locked } })), locked ? "Unlock" : "Lock")}
        >
          {locked ? "Unlock" : "Lock"}
        </button>
        <button type="button" className="btn sm outline" onClick={A.duplicateSelection}>
          Duplicate
        </button>
        <button type="button" className="btn sm outline" onClick={A.deleteSelection} disabled={locked}>
          Delete
        </button>
      </div>
      <div className="row" style={{ marginTop: 6, gap: 4 }}>
        <button type="button" className="btn sm outline grow" disabled={locked} title="Bring to Front (⌘⇧])" onClick={() => void A.arrangeSelection("front")}>
          Front
        </button>
        <button type="button" className="btn sm outline grow" disabled={locked} title="Bring Forward (⌘])" onClick={() => void A.arrangeSelection("forward")}>
          Fwd
        </button>
        <button type="button" className="btn sm outline grow" disabled={locked} title="Send Backward (⌘[)" onClick={() => void A.arrangeSelection("backward")}>
          Back
        </button>
        <button type="button" className="btn sm outline grow" disabled={locked} title="Send to Back (⌘⇧[)" onClick={() => void A.arrangeSelection("back")}>
          Bottom
        </button>
      </div>
    </div>
  );
}

function MultiPanel({ ids }: { ids: Id[] }) {
  return (
    <div className="section">
      <h3>{ids.length} objects</h3>
      <div className="grid3">
        {(["left", "center-x", "right", "top", "center-y", "bottom"] as const).map((a) => (
          <button key={a} type="button" className="btn sm outline" onClick={() => void A.alignSelection(a)}>
            {a.replace("-x", " ↔").replace("-y", " ↕")}
          </button>
        ))}
      </div>
      <div className="grid2" style={{ marginTop: 8 }}>
        <button type="button" className="btn sm outline" onClick={() => void A.alignSelection("distribute-h")}>
          Distribute ↔
        </button>
        <button type="button" className="btn sm outline" onClick={() => void A.alignSelection("distribute-v")}>
          Distribute ↕
        </button>
      </div>
      <div className="row" style={{ marginTop: 8 }}>
        <button type="button" className="btn sm outline grow" title="Group Selection (⌘G)" onClick={() => void A.groupSelection()}>
          Group
        </button>
      </div>
      <DockAction ids={ids} />
    </div>
  );
}

function DockAction({ ids }: { ids: Id[] }) {
  const d = docStore.doc;
  const mem = ids.map((i) => d.nodes[i]).find((n) => n?.type === "parametric_membrane") as
    | Extract<SceneNode, { type: "parametric_membrane" }>
    | undefined;
  const icon = ids.map((i) => d.nodes[i]).find((n) => n?.type === "icon") as
    | Extract<SceneNode, { type: "icon" }>
    | undefined;
  if (!mem || !icon) return null;
  const hasPort = d.attribution[icon.iconId]?.ports.some((p) => p.name === "membrane_mid");
  const pm = parentMap(d);
  const sameParent = pm.get(mem.id)?.parent === pm.get(icon.id)?.parent;
  const reason = !hasPort
    ? "Icon has no membrane_mid port"
    : !sameParent
      ? "Icon and membrane must share a parent"
      : mem.docks.some((x) => x.iconId === icon.id)
        ? "Already docked"
        : null;
  return (
    <button
      type="button"
      className="btn primary sm"
      style={{ marginTop: 8, width: "100%" }}
      disabled={!!reason}
      title={reason ?? undefined}
      onClick={() => {
        const docks = [...mem.docks, { iconId: icon.id, t: 0.5, gapMm: 3, side: "left" as const }].sort(
          (a, b) => a.t - b.t || (a.iconId < b.iconId ? -1 : 1),
        );
        A.updateNode({ ...mem, docks }, "Dock receptor");
      }}
    >
      Dock receptor on membrane{reason ? ` · ${reason}` : ""}
    </button>
  );
}

// ---------- Document (nothing selected): Journal Specs, Paper, Theme, Output, Build Plate ----------
const INSPECTOR_PRESETS: Preset[] = [
  ...PLATE_PRESETS,
  "cell-graphical-abstract",
  "elsevier-graphical-abstract",
  "poster-48x36",
];

function DocumentPanel() {
  const d = useDoc().doc;
  const target = useStudio((s) => s.target);
  const spec = JOURNAL_SPECS[d.journalPreset];
  const [pending, setPending] = useState<Preset | null>(null);
  const next = pending ? JOURNAL_SPECS[pending] : null;

  const presetOptions = useMemo<PickerOption<Preset>[]>(
    () =>
      INSPECTOR_PRESETS.map((p) => {
        const s = JOURNAL_SPECS[p];
        const compactLabel = PRESET_LABEL[p]
          .replace(" · 2 column ", " · 2 col · ")
          .replace(" · 1 column ", " · 1 col · ")
          .replace(" · 3 column ", " · 3 col · ")
          .replace(/[()]/g, "");
        return {
          value: p,
          label: compactLabel,
          searchText: `${PRESET_LABEL[p]} ${p}`,
          badge: formatJournalBadge(p),
          subtitle: `min ${s.minFontPt} pt · safe ≤ ${s.safeHeightMm} mm`,
        };
      }),
    [],
  );

  return (
    <>
      <div className="section">
        <h3>Journal specs</h3>
        <Picker
          ariaLabel="Journal preset"
          triggerTestId="journal-preset-picker"
          listTestId="journal-preset-listbox"
          value={pending ?? d.journalPreset}
          options={presetOptions}
          onChange={(p) => {
            if (p === d.journalPreset) setPending(null);
            else setPending(p);
          }}
        />
        {next && pending !== d.journalPreset && (
          <div className="inspector-preview-strip" data-testid="preset-preview-panel">
            <div className="hint" style={{ fontWeight: 600 }}>
              Preview before applying
            </div>
            <div style={{ fontSize: 12, marginTop: 4 }}>
              Width {spec.widthMm} → <b>{next.widthMm} mm</b> · max height {next.maxHeightMm} mm
            </div>
            <div style={{ fontSize: 12 }}>
              Labels {formatJournalBadge(d.journalPreset)} → <b>{formatJournalBadge(pending!)}</b> · min {next.minFontPt} pt
            </div>
            <div className="row" style={{ marginTop: 8 }}>
              <button
                type="button"
                className="btn sm primary"
                onClick={() => {
                  if (pending) A.setPreset(pending);
                  setPending(null);
                }}
              >
                Apply
              </button>
              <button type="button" className="btn sm outline" onClick={() => setPending(null)}>
                Cancel
              </button>
            </div>
          </div>
        )}
        <div className="grid2" style={{ marginTop: 8 }}>
          <NumField label="W" unit="mm" value={d.artboard.widthMm} onCommit={() => undefined} disabled />
          <NumField
            label="H"
            unit="mm"
            value={d.artboard.heightMm}
            onCommit={A.setHeight}
            max={spec.maxHeightMm}
            disabled={spec.targetPx !== null || d.journalPreset === "poster-48x36"}
          />
        </div>
        <div className="hint" style={{ marginTop: 6 }}>
          Type ≥ {spec.minFontPt} pt (body {spec.bodyPt}) · badges {formatJournalBadge(d.journalPreset)} · {spec.minDpi}/
          {spec.targetDpi}
          {spec.maxDpi ? `/${spec.maxDpi}` : ""} DPI{spec.targetPx ? ` · exact ${spec.targetPx[0]}×${spec.targetPx[1]} px` : ""} ·
          safe ≤ {spec.safeHeightMm} mm
        </div>

        <h4>Artboard paper</h4>
        <div className="seg" role="group" aria-label="Artboard paper" style={{ width: "100%" }}>
          <button
            type="button"
            style={{ flex: 1, justifyContent: "center" }}
            aria-pressed={d.artboard.backgroundHex === "#FFFFFF"}
            onClick={() => A.setArtboardBackground("#FFFFFF")}
          >
            <span className="swatch" style={{ background: "#FFFFFF" }} />
            Print White
          </button>
          <button
            type="button"
            style={{ flex: 1, justifyContent: "center" }}
            aria-pressed={d.artboard.backgroundHex === "#0F172A"}
            onClick={() => A.setArtboardBackground("#0F172A")}
          >
            <span className="swatch" style={{ background: "#0F172A" }} />
            Dark Slide
          </button>
        </div>
        {d.journalPreset === "plos-pace" && d.artboard.backgroundHex !== "#FFFFFF" && (
          <div className="hint" style={{ color: "var(--review-ink)", marginTop: 6 }}>
            PLOS requires white paper.
          </div>
        )}
      </div>

      <ThemePanel />

      <div className="section">
        <h3>Output target</h3>
        <div className="row" style={{ marginTop: 0, gap: 6 }}>
          <div className="seg grow" role="group" aria-label="Output format">
            {(["svg", "pdf", "png", "tiff"] as const).map((fmt) => (
              <button
                key={fmt}
                type="button"
                style={{ flex: 1, justifyContent: "center" }}
                aria-pressed={target.format === fmt}
                onClick={() =>
                  studio.set({
                    target: {
                      format: fmt,
                      dpi: fmt === "png" || fmt === "tiff" ? (target.dpi ?? 300) : null,
                    },
                  })
                }
              >
                {fmt.toUpperCase()}
              </button>
            ))}
          </div>
          {(target.format === "png" || target.format === "tiff") && (
            <div className="seg" role="group" aria-label="Raster DPI">
              {([300, 600] as const).map((dpi) => (
                <button
                  key={dpi}
                  type="button"
                  aria-pressed={target.dpi === dpi}
                  onClick={() => studio.set({ target: { format: target.format, dpi } })}
                >
                  {dpi}
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="hint" style={{ marginTop: 6 }}>
          Preflight audits this exact target{target.dpi ? ` at ${target.dpi} DPI` : ""}.
        </div>

        <button
          type="button"
          className="btn outline"
          data-testid="inspector-build-plate-btn"
          style={{ width: "100%", marginTop: 10, justifyContent: "center" }}
          onClick={() => studio.set({ plateBuilderOpen: true })}
        >
          <LayoutGrid size={14} strokeWidth={1.75} />
          Build Journal Plate…
        </button>
      </div>
    </>
  );
}

// ---------- Theme Recolor Anchored Frosted Popover (6 live swatches, hover previews, clean reset) ----------
function ThemePanel() {
  const d = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const [open, setOpen] = useState(false);
  const [pos, setPos] = useState<{ left: number; top: number; width: number }>({ left: 12, top: 12, width: 280 });
  const triggerRef = useRef<HTMLButtonElement>(null);
  const popRef = useRef<HTMLDivElement>(null);

  const palettes = Object.keys(PALETTES) as Palette[];
  const order: Palette[] = [
    "editorial",
    "nature-pastel",
    "okabe-ito",
    "monochrome",
    "dark-presentation",
    ...palettes.filter((p) => !["editorial", "nature-pastel", "okabe-ito", "monochrome", "dark-presentation"].includes(p)),
  ];
  const icons = Object.values(d.nodes).filter((n) => n.type === "icon");
  const protectedCount = icons.filter(
    (n) => n.type === "icon" && d.attribution[n.iconId]?.normalization_tier === "PreserveVerbatimSanitized",
  ).length;

  const closePopover = (restoreFocus = false) => {
    A.previewTheme(null);
    setOpen(false);
    if (restoreFocus) requestAnimationFrame(() => triggerRef.current?.focus({ preventScroll: true }));
  };

  useLayoutEffect(() => {
    if (!open || !triggerRef.current) return;
    const update = () => {
      const tr = triggerRef.current;
      if (!tr) return;
      const rect = tr.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const margin = 12;
      const width = Math.min(Math.max(rect.width, 280), vw - margin * 2);
      const popH = popRef.current?.offsetHeight ?? 320;
      const spaceBelow = vh - rect.bottom - margin - 4;
      const openAbove = spaceBelow < popH && rect.top - margin > spaceBelow;
      const left = Math.max(margin, Math.min(rect.right - width, vw - margin - width));
      const top = openAbove ? Math.max(margin, rect.top - 4 - popH) : Math.min(vh - margin - popH, rect.bottom + 4);
      setPos({ left, top, width });
    };
    update();
    const raf = requestAnimationFrame(update);
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: PointerEvent) => {
      const t = e.target as Node | null;
      if (triggerRef.current?.contains(t) || popRef.current?.contains(t)) return;
      closePopover(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        closePopover(true);
      }
    };
    window.addEventListener("pointerdown", onDown, true);
    window.addEventListener("keydown", onKey, true);
    return () => {
      window.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("keydown", onKey, true);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Clear preview on unmount
  useEffect(() => () => A.previewTheme(null), []);

  return (
    <div className="section">
      <h3>Theme recolor</h3>
      <button
        ref={triggerRef}
        type="button"
        className="picker-trigger"
        data-testid="theme-picker-trigger"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Selected theme: ${PALETTE_LABEL[d.theme.paletteId]}`}
        onClick={() => (open ? closePopover(false) : setOpen(true))}
      >
        <span className="picker-trigger-content">
          <span className="picker-swatches" aria-hidden>
            {d.theme.slots.map((c, i) => (
              <span key={i} className="swatch" style={{ background: c }} />
            ))}
          </span>
          <span className="picker-trigger-label">{PALETTE_LABEL[d.theme.paletteId]}</span>
        </span>
        <ChevronDown size={14} className={`picker-chevron ${open ? "open" : ""}`} aria-hidden />
      </button>

      {open &&
        createPortal(
          <div
            ref={popRef}
            className="picker-listbox glass theme-popover"
            role="listbox"
            aria-label="Theme palettes"
            data-picker-open="true"
            data-testid="theme-picker-list"
            style={{ position: "fixed", left: pos.left, top: pos.top, width: pos.width, zIndex: 96 }}
            onMouseLeave={() => A.previewTheme(null)}
          >
            <div className="hint" style={{ padding: "4px 8px 6px" }}>
              Hover to live-preview · click to commit (1 undo step)
            </div>
            {order.map((p) => {
              const selected = d.theme.paletteId === p;
              return (
                <button
                  key={p}
                  type="button"
                  role="option"
                  aria-selected={selected}
                  className={`picker-option ${selected ? "selected" : ""}`}
                  onMouseEnter={() => A.previewTheme(p)}
                  onFocus={() => A.previewTheme(p)}
                  onBlur={() => A.previewTheme(null)}
                  onClick={() => {
                    A.previewTheme(null);
                    A.applyTheme(p);
                    setOpen(false);
                    requestAnimationFrame(() => triggerRef.current?.focus({ preventScroll: true }));
                  }}
                >
                  <span className="picker-option-check" aria-hidden>
                    {selected ? <Check size={14} /> : null}
                  </span>
                  <span className="picker-option-main">
                    <span className="picker-swatches" aria-hidden>
                      {PALETTES[p].slots.map((c, i) => (
                        <span key={i} className="swatch" style={{ background: c }} />
                      ))}
                    </span>
                    <span className="picker-option-label">{PALETTE_LABEL[p]}</span>
                  </span>
                </button>
              );
            })}
            <hr className="popover-hr" />
            <button
              type="button"
              role="option"
              aria-selected={false}
              className="picker-option"
              onMouseEnter={() => A.previewTheme(null)}
              onClick={() => {
                A.previewTheme(null);
                A.setIconStyle("original", selection.length ? "selection" : "all");
                setOpen(false);
              }}
            >
              <span className="picker-option-check" aria-hidden />
              <span className="picker-option-main">
                <span
                  className="swatch"
                  style={{ background: "linear-gradient(135deg,#e11d48,#f59e0b,#10b981,#3b82f6)" }}
                />
                <span className="picker-option-label">
                  Original Artist ({selection.length ? "selection" : "all icons"})
                </span>
              </span>
            </button>
            <div className="hint" style={{ padding: "6px 8px 4px" }}>
              {icons.length} icons · {protectedCount} preserved verbatim
            </div>
          </div>,
          document.body,
        )}
    </div>
  );
}

// ---------- Contextual middle (zero native <select> elements) ----------
const DOCK_SIDE_OPTIONS: PickerOption<"left" | "right">[] = [
  { value: "left", label: "Outside" },
  { value: "right", label: "Inside" },
];
const LABWARE_OPTIONS: PickerOption<LabwareKind>[] = (["tube", "flask", "beaker", "syringe", "dish"] as LabwareKind[]).map(
  (k) => ({ value: k, label: k.charAt(0).toUpperCase() + k.slice(1) }),
);
const ALIGN_OPTIONS: PickerOption<"left" | "center" | "right">[] = [
  { value: "left", label: "Left" },
  { value: "center", label: "Center" },
  { value: "right", label: "Right" },
];
const PLATE_FORMAT_OPTIONS: PickerOption<PlateFormat>[] = (Object.keys(PLATE_GRID) as unknown as PlateFormat[]).map(
  (f) => ({ value: Number(f) as PlateFormat, label: `${f}-well` }),
);
const WELL_STATUS_OPTIONS: PickerOption<Well["status"]>[] = [
  { value: "ok", label: "ok" },
  { value: "missing", label: "missing" },
  { value: "overflow", label: "overflow" },
  { value: "undetermined", label: "undetermined" },
];

function Contextual({ node }: { node: SceneNode }) {
  const d = docStore.doc;
  const put = (n: SceneNode, label = "Edit") => A.updateNode(n, label);
  const preview = (n: SceneNode) => A.previewNode(n);
  const Slider = ({
    label,
    value,
    min,
    max,
    step,
    unit,
    onChange,
  }: {
    label: string;
    value: number;
    min: number;
    max: number;
    step: number;
    unit: string;
    onChange: (v: number, commit: boolean) => void;
  }) => (
    <div style={{ marginTop: 8 }}>
      <div className="row" style={{ marginTop: 0 }}>
        <span className="label grow">{label}</span>
        <span style={{ fontSize: 12 }}>
          {value.toFixed(step < 0.01 ? 3 : step < 1 ? 1 : 0)} {unit}
        </span>
      </div>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        aria-label={label}
        onChange={(e) => onChange(Number(e.target.value), false)}
        onPointerUp={(e) => onChange(Number((e.target as HTMLInputElement).value), true)}
        onKeyUp={(e) => onChange(Number((e.target as HTMLInputElement).value), true)}
      />
    </div>
  );

  switch (node.type) {
    case "icon": {
      const credit = d.attribution[node.iconId];
      const cat = iconById(node.iconId);
      const isProtectedVerbatim = A.isProtectedVerbatimIcon(d, node);
      return (
        <div className="section">
          <h3>Icon</h3>
          <div style={{ fontWeight: 600 }}>{credit?.title}</div>
          <div className="hint">
            {credit?.author} · {credit?.source}
          </div>
          <div className="row" style={{ marginTop: 6, flexWrap: "wrap", gap: 4 }}>
            {credit && <LicensePill spdx={credit.spdx} />}
            <span className="pill">{credit?.normalization_tier}</span>
          </div>
          <div className="grid2" style={{ marginTop: 8 }}>
            <NumField label="W" unit="mm" value={node.widthMm} min={0.5} onCommit={(v) => put({ ...node, widthMm: mm3(v) }, "Resize")} />
            <NumField
              label="H"
              unit="mm"
              value={cat ? (node.widthMm * cat.viewBox[1]) / cat.viewBox[0] : node.widthMm}
              onCommit={(v) => cat && put({ ...node, widthMm: mm3((v * cat.viewBox[0]) / cat.viewBox[1]) }, "Resize")}
            />
          </div>
          <div className="hint" style={{ marginTop: 4 }}>
            Aspect locked · ports {credit?.ports.map((p) => p.name).join(", ")}
          </div>
          <h4>Style</h4>
          <div className="seg" role="group" aria-label="Icon style" style={{ width: "100%" }}>
            <button
              type="button"
              style={{ flex: 1, justifyContent: "center" }}
              aria-pressed={node.style === "studio"}
              onClick={() => put({ ...node, style: "studio" }, "Studio Harmonized")}
              disabled={isProtectedVerbatim}
            >
              Studio Harmonized
            </button>
            <button
              type="button"
              style={{ flex: 1, justifyContent: "center" }}
              aria-pressed={node.style === "original"}
              onClick={() => put({ ...node, style: "original" }, "Original Artist Style")}
            >
              Original Artist
            </button>
          </div>
          {isProtectedVerbatim && (
            <div className="hint" style={{ marginTop: 4 }}>
              Verbatim-preserved asset: colors are protected from recolor.
            </div>
          )}
          {node.style === "studio" && !isProtectedVerbatim && (
            <div className="row" style={{ marginTop: 8 }}>
              <span className="label grow">Primary override</span>
              <input
                type="color"
                aria-label="Primary color override"
                value={(node.overrides.slot1 ?? d.theme.slots[0]).toLowerCase()}
                onChange={(e) => put({ ...node, overrides: { ...node.overrides, slot1: e.target.value.toUpperCase() } }, "Recolor icon")}
              />
              {node.overrides.slot1 && (
                <button
                  type="button"
                  className="btn sm"
                  onClick={() => {
                    const o = { ...node.overrides };
                    delete o.slot1;
                    put({ ...node, overrides: o }, "Reset color");
                  }}
                >
                  Reset
                </button>
              )}
            </div>
          )}
        </div>
      );
    }
    case "parametric_membrane":
      return (
        <div className="section">
          <h3>Lipid bilayer</h3>
          <Slider
            label="Thickness"
            value={node.thicknessMm}
            min={Math.max(0.5, node.headRadiusMm * 2)}
            max={12}
            step={0.1}
            unit="mm"
            onChange={(v, c) => (c ? put : preview)({ ...node, thicknessMm: mm3(v) })}
          />
          <Slider
            label="Head radius"
            value={node.headRadiusMm}
            min={0.1}
            max={Math.min(2, node.thicknessMm / 2, node.spacingMm / 2)}
            step={0.1}
            unit="mm"
            onChange={(v, c) => (c ? put : preview)({ ...node, headRadiusMm: mm3(v) })}
          />
          <Slider
            label="Spacing"
            value={node.spacingMm}
            min={Math.max(0.2, node.headRadiusMm * 2)}
            max={6}
            step={0.1}
            unit="mm"
            onChange={(v, c) => (c ? put : preview)({ ...node, spacingMm: mm3(v) })}
          />
          <Slider
            label="Curvature (sag)"
            value={node.spine.start[1]}
            min={-20}
            max={20}
            step={0.5}
            unit="mm"
            onChange={(v, c) => {
              const seg = node.spine.segments[0];
              const w = seg.end[0];
              const sp = {
                ...node.spine,
                start: [0, mm3(v)] as [number, number],
                segments: [
                  {
                    c1: [mm3(w / 3), mm3(-v / 3)] as [number, number],
                    c2: [mm3((2 * w) / 3), mm3(-v / 3)] as [number, number],
                    end: [w, mm3(v)] as [number, number],
                  },
                  ...node.spine.segments.slice(1),
                ],
              };
              (c ? put : preview)({ ...node, spine: sp });
            }}
          />
          <h4>Docked receptors ({node.docks.length})</h4>
          {node.docks.length === 0 && (
            <div className="hint">Select this membrane and an icon with a membrane_mid port, then “Dock receptor”.</div>
          )}
          {node.docks.map((k, i) => (
            <div key={k.iconId} className="inspector-subrow">
              <div className="row" style={{ marginTop: 0 }}>
                <b className="grow" style={{ fontSize: 12 }}>
                  {d.nodes[k.iconId]?.name}
                </b>
                <div style={{ width: 96 }}>
                  <Picker
                    ariaLabel="Dock side"
                    value={k.side}
                    options={DOCK_SIDE_OPTIONS}
                    onChange={(side) =>
                      put(
                        { ...node, docks: node.docks.map((x, j) => (j === i ? { ...x, side } : x)) },
                        "Dock side",
                      )
                    }
                  />
                </div>
                <button
                  type="button"
                  className="btn sm"
                  onClick={() => put({ ...node, docks: node.docks.filter((_, j) => j !== i) }, "Undock")}
                >
                  Detach
                </button>
              </div>
              <Slider
                label="Position t"
                value={k.t}
                min={0}
                max={1}
                step={0.001}
                unit=""
                onChange={(v, c) =>
                  (c ? put : preview)({
                    ...node,
                    docks: node.docks.map((x, j) => (j === i ? { ...x, t: v } : x)).sort((a, b) => a.t - b.t),
                  })
                }
              />
              <Slider
                label="Gap"
                value={k.gapMm}
                min={0.1}
                max={20}
                step={0.1}
                unit="mm"
                onChange={(v, c) =>
                  (c ? put : preview)({
                    ...node,
                    docks: node.docks.map((x, j) => (j === i ? { ...x, gapMm: mm3(v) } : x)),
                  })
                }
              />
            </div>
          ))}
        </div>
      );
    case "parametric_dna":
      return (
        <div className="section">
          <h3>B-DNA helix</h3>
          <Slider label="Pitch (1 turn)" value={node.pitchMm} min={1} max={40} step={0.1} unit="mm" onChange={(v, c) => (c ? put : preview)({ ...node, pitchMm: mm3(v) })} />
          <Slider label="Amplitude" value={node.amplitudeMm} min={0.1} max={10} step={0.1} unit="mm" onChange={(v, c) => (c ? put : preview)({ ...node, amplitudeMm: mm3(v) })} />
          <Slider
            label="Length"
            value={node.spine.segments[0].end[0]}
            min={5}
            max={200}
            step={0.5}
            unit="mm"
            onChange={(v, c) =>
              (c ? put : preview)({
                ...node,
                spine: { ...node.spine, segments: [{ c1: [mm3(v / 3), 0], c2: [mm3((2 * v) / 3), 0], end: [mm3(v), 0] }] },
              })
            }
          />
          <label className="check" style={{ marginTop: 8 }}>
            <input type="checkbox" checked={node.rungs} onChange={(e) => put({ ...node, rungs: e.target.checked }, "Rungs")} /> Base-pair rungs
          </label>
          <div className="hint" style={{ marginTop: 6 }}>
            Fixed B-form constants: second strand +130° (minor groove), 10.5 bp per turn.
          </div>
        </div>
      );
    case "microplate":
      return <PlatePanel node={node} />;
    case "labware":
      return (
        <div className="section">
          <h3>Labware</h3>
          <Picker
            ariaLabel="Labware kind"
            value={node.kind}
            options={LABWARE_OPTIONS}
            onChange={(kind) => put({ ...node, kind }, "Labware kind")}
          />
          <Slider
            label={node.kind === "syringe" ? "Plunger travel" : "Fill"}
            value={Math.round(node.fraction * 100)}
            min={0}
            max={100}
            step={1}
            unit="%"
            onChange={(v, c) => (c ? put : preview)({ ...node, fraction: v / 100 })}
          />
          <div className="grid2" style={{ marginTop: 8 }}>
            <NumField label="W" unit="mm" value={node.widthMm} min={1} onCommit={(v) => put({ ...node, widthMm: mm3(v) })} />
            <NumField label="H" unit="mm" value={node.heightMm} min={1} onCommit={(v) => put({ ...node, heightMm: mm3(v) })} />
          </div>
        </div>
      );
    case "connector":
      return (
        <div className="section">
          <h3>Connector</h3>
          <div className="hint">
            {d.nodes[node.from.nodeId]?.name}.{node.from.port} → {d.nodes[node.to.nodeId]?.name}.{node.to.port}
          </div>
          <h4>Tip (deliberate choice)</h4>
          <div className="grid2">
            {(["activation", "inhibition", "catalysis", "transport", "binding", "bidirectional"] as ConnectorKind[]).map((k) => (
              <button key={k} type="button" className="btn sm outline" aria-pressed={node.kind === k} onClick={() => put({ ...node, kind: k }, `Tip: ${k}`)}>
                {k}
              </button>
            ))}
          </div>
          <h4>Route</h4>
          <div className="seg" role="group" aria-label="Route" style={{ width: "100%" }}>
            {(["straight", "orthogonal", "curve"] as const).map((r) => (
              <button key={r} type="button" style={{ flex: 1, justifyContent: "center" }} aria-pressed={node.route === r} onClick={() => put({ ...node, route: r }, "Route")}>
                {r}
              </button>
            ))}
          </div>
          <div style={{ marginTop: 8 }}>
            <NumField label="Width" unit="pt" value={node.strokePt} min={0.1} step={0.25} onCommit={(v) => put({ ...node, strokePt: v }, "Stroke")} />
          </div>
        </div>
      );
    case "text": {
      const eff = node.fontPt * minScale(worldMatrix(d, node.id));
      const spec = JOURNAL_SPECS[d.journalPreset];
      return (
        <div className="section">
          <h3>Text</h3>
          <div className="grid2">
            <NumField label="Size" unit="pt" value={node.fontPt} min={1} step={0.5} onCommit={(v) => put({ ...node, fontPt: v }, "Font size")} />
            <Picker
              ariaLabel="Align"
              value={node.align}
              options={ALIGN_OPTIONS}
              onChange={(align) => put({ ...node, align }, "Align")}
            />
          </div>
          <div className="hint" style={{ marginTop: 6, color: eff < spec.minFontPt ? "var(--error-ink)" : undefined }}>
            Effective {eff.toFixed(2)} pt at print · journal floor {spec.minFontPt} pt · Arimo
            {node.runs.some((r) => /[Ͱ-Ͽ←-⋿]/.test(r.text)) ? " + STIX Two Math" : ""}
          </div>
          <button type="button" className="btn sm outline" style={{ marginTop: 8 }} onClick={() => studio.set({ editingText: node.id })}>
            Edit text (double-click)
          </button>
        </div>
      );
    }
    case "shape": {
      const fillHex = node.fill && node.fill.startsWith("#") ? node.fill : d.theme.slots[0];
      const strokeHex = node.stroke && node.stroke.startsWith("#") ? node.stroke : d.theme.stroke;
      return (
        <div className="section">
          <h3>Vector shape ({node.kind})</h3>
          <div className="grid2">
            <NumField label="W" unit="mm" value={node.widthMm} min={node.kind === "line" ? 0 : 0.5} onCommit={(v) => put({ ...node, widthMm: mm3(v) }, "Resize shape")} />
            <NumField label="H" unit="mm" value={node.heightMm} min={node.kind === "line" ? 0 : 0.5} onCommit={(v) => put({ ...node, heightMm: mm3(v) }, "Resize shape")} />
          </div>
          {node.kind === "rect" && (
            <div style={{ marginTop: 8 }}>
              <NumField
                label="Radius"
                unit="mm"
                value={node.radiusMm}
                min={0}
                max={mm3(Math.min(node.widthMm / 2, node.heightMm / 2))}
                step={0.25}
                onCommit={(v) => put({ ...node, radiusMm: mm3(v) }, "Corner radius")}
              />
            </div>
          )}
          {node.kind !== "line" && (
            <div className="row" style={{ marginTop: 8 }}>
              <label className="check grow">
                <input
                  type="checkbox"
                  checked={node.fill !== null}
                  onChange={(e) => put({ ...node, fill: e.target.checked ? fillHex : null }, "Shape fill")}
                />
                <span>Fill</span>
              </label>
              {node.fill !== null && (
                <input
                  type="color"
                  aria-label="Shape fill color"
                  value={fillHex.toLowerCase()}
                  onChange={(e) => put({ ...node, fill: e.target.value.toUpperCase() }, "Shape fill color")}
                />
              )}
            </div>
          )}
          <div className="row" style={{ marginTop: 8 }}>
            <label className="check grow">
              <input
                type="checkbox"
                checked={node.stroke !== null}
                onChange={(e) => put({ ...node, stroke: e.target.checked ? "stroke" : null }, "Shape stroke")}
              />
              <span>Stroke</span>
            </label>
            {node.stroke !== null && (
              <input
                type="color"
                aria-label="Shape stroke color"
                value={strokeHex.toLowerCase()}
                onChange={(e) => put({ ...node, stroke: e.target.value.toUpperCase() }, "Shape stroke color")}
              />
            )}
          </div>
          {node.stroke !== null && (
            <div style={{ marginTop: 8 }}>
              <NumField label="Width" unit="pt" value={node.strokePt} min={0.1} step={0.25} onCommit={(v) => put({ ...node, strokePt: v }, "Stroke width")} />
            </div>
          )}
        </div>
      );
    }
    case "linked_panel":
      return <LinkedPanel node={node} />;
    case "group":
      return node.panel ? (
        <div className="section">
          <h3>Panel {node.panel.letter}</h3>
          <div className="grid2">
            <NumField
              label="W"
              unit="mm"
              value={node.panel.frame.w}
              min={5}
              onCommit={(v) => put({ ...node, panel: { ...node.panel!, frame: { ...node.panel!.frame, w: mm3(v) } } }, "Frame width")}
            />
            <NumField
              label="H"
              unit="mm"
              value={node.panel.frame.h}
              min={5}
              onCommit={(v) => put({ ...node, panel: { ...node.panel!, frame: { ...node.panel!.frame, h: mm3(v) } } }, "Frame height")}
            />
            <label className="field">
              <span className="k">Letter</span>
              <input
                value={node.panel.letter}
                aria-label="Panel letter"
                onChange={(e) => put({ ...node, panel: { ...node.panel!, letter: e.target.value.slice(0, 3) } }, "Letter")}
              />
            </label>
            <NumField
              label="Label"
              unit="pt"
              value={node.panel.labelPt}
              min={4}
              step={0.5}
              onCommit={(v) => put({ ...node, panel: { ...node.panel!, labelPt: v } }, "Label size")}
            />
          </div>
          <div className="hint" style={{ marginTop: 6 }}>
            {node.children.length} children clipped to frame · badge painted last at +{node.panel.offsetMm.join(", ")} mm
          </div>
          <div className="row" style={{ marginTop: 8 }}>
            <button type="button" className="btn sm outline" onClick={() => void A.linkLocalImage(null)}>
              Link PNG into panel…
            </button>
          </div>
        </div>
      ) : (
        <div className="section">
          <h3>Group</h3>
          <div className="hint">{node.children.length} grouped objects · moves &amp; exports as a named SVG group</div>
          <div className="row" style={{ marginTop: 8 }}>
            <button type="button" className="btn sm outline" title="Ungroup Selection (⌘⇧G)" onClick={() => void A.ungroupSelection()}>
              Ungroup
            </button>
          </div>
        </div>
      );
    default:
      return null;
  }
}

function PlatePanel({ node }: { node: Extract<SceneNode, { type: "microplate" }> }) {
  const [coord, setCoord] = useState("A1");
  const idx = (() => {
    const m = /^([A-Pa-p])(\d{1,2})$/.exec(coord.trim());
    if (!m) return -1;
    const [rows, cols] = PLATE_GRID[node.format];
    const r = m[1].toUpperCase().charCodeAt(0) - 65,
      c = Number(m[2]) - 1;
    return r < rows && c < cols ? r * cols + c : -1;
  })();
  const w: Well | undefined = node.wells[idx];
  const setWell = (patch: Partial<Well>) => {
    const wells = node.wells.length
      ? [...node.wells]
      : Array.from({ length: node.format }, () => ({ value: null, status: "missing" as const, fill: null }));
    const cur = wells[idx];
    const nw = { ...cur, ...patch } as Well;
    if (nw.status !== "ok") nw.value = null;
    if (nw.status === "ok" && nw.value === null) nw.value = 0;
    wells[idx] = nw;
    A.updateNode({ ...node, wells }, `Well ${wellLabel(idx, node.format)}`);
  };
  const okCount = node.wells.filter((x) => x.status === "ok").length;
  return (
    <div className="section">
      <h3>Microplate</h3>
      <div className="grid2">
        <Picker
          ariaLabel="Format"
          value={node.format}
          options={PLATE_FORMAT_OPTIONS}
          onChange={(f) =>
            A.updateNode(
              { ...node, format: f, wells: Array.from({ length: f }, () => ({ value: null, status: "missing" as const, fill: null })) },
              "Plate format",
            )
          }
        />
        <NumField label="W" unit="mm" value={node.widthMm} min={5} onCommit={(v) => A.updateNode({ ...node, widthMm: mm3(v) }, "Plate width")} />
      </div>
      <div className="hint" style={{ marginTop: 6 }}>
        {okCount}/{node.format} wells with values · {node.sourceId ? "bound to SigCurve snapshot" : "unbound (manual values)"}
      </div>
      <h4>Well</h4>
      <div className="grid2">
        <label className="field">
          <span className="k">Well</span>
          <input value={coord} onChange={(e) => setCoord(e.target.value)} aria-label="Well coordinate" />
        </label>
        <Picker
          ariaLabel="Well status"
          disabled={idx < 0 || !!node.sourceId}
          value={w?.status ?? "missing"}
          options={WELL_STATUS_OPTIONS}
          onChange={(status) => setWell({ status })}
        />
      </div>
      {idx >= 0 && w?.status === "ok" && !node.sourceId && (
        <div className="grid2" style={{ marginTop: 8 }}>
          <NumField label="Value" unit="" value={w.value ?? 0} step={0.01} places={6} onCommit={(v) => setWell({ value: v })} />
          <input
            type="color"
            aria-label="Well fill"
            value={(w.fill && w.fill.startsWith("#") ? w.fill : docStore.doc.theme.slots[0]).toLowerCase()}
            onChange={(e) => setWell({ fill: e.target.value.toUpperCase() })}
          />
        </div>
      )}
      {idx < 0 && (
        <div className="hint" style={{ color: "var(--review-ink)" }}>
          Enter a coordinate like A1 within {PLATE_GRID[node.format].join("×")}.
        </div>
      )}
    </div>
  );
}

function LinkedPanel({ node }: { node: Extract<SceneNode, { type: "linked_panel" }> }) {
  const d = docStore.doc;
  const src = d.provenance[node.sourceId];
  const ev = src?.history.at(-1);
  const s = minScale(worldMatrix(d, node.id));
  const px = ev?.media.nativePx;
  const dpi = px ? [(px[0] * 25.4) / (node.widthMm * s), (px[1] * 25.4) / (node.heightMm * s)] : null;
  const cached = ev ? assets.has(ev.media.sha256) : false;
  return (
    <div className="section">
      <h3>Linked panel</h3>
      <div className="hint">
        {src?.selector.app} · {src?.selector.kind} · {src?.selector.file}
      </div>
      <div className="row" style={{ marginTop: 6, flexWrap: "wrap", gap: 4 }}>
        <span className={`pill ${cached ? "live" : "err"}`}>{cached ? "Cached" : "Missing"}</span>
        <span className="pill">{ev?.media.mime}</span>
        <span className="pill">audit {ev?.audit === null ? "unavailable" : `${ev?.audit?.length ?? 0} findings`}</span>
      </div>
      <div style={{ fontSize: 12, marginTop: 8, lineHeight: "18px" }}>
        <div>Native {px ? `${px[0]} × ${px[1]} px` : "—"}</div>
        <div>Effective {dpi ? `${dpi[0].toFixed(0)} × ${dpi[1].toFixed(0)} DPI` : "—"} at print</div>
        <div>Calibration {ev?.media.umPerPx ? `${ev.media.umPerPx} µm/px` : "none (bar creation disabled)"}</div>
        <div className="hint" style={{ wordBreak: "break-all" }}>
          sha256 {ev?.media.sha256}
        </div>
      </div>
      <div className="grid2" style={{ marginTop: 8 }}>
        <NumField
          label="W"
          unit="mm"
          value={node.widthMm}
          min={1}
          onCommit={(v) => px && A.updateNode({ ...node, widthMm: mm3(v), heightMm: mm3((v * px[1]) / px[0]) }, "Resize panel")}
        />
        <NumField
          label="H"
          unit="mm"
          value={node.heightMm}
          min={1}
          onCommit={(v) => px && A.updateNode({ ...node, heightMm: mm3(v), widthMm: mm3((v * px[0]) / px[1]) }, "Resize panel")}
        />
      </div>
      <button
        type="button"
        className="btn sm outline"
        style={{ marginTop: 8 }}
        disabled={!ev?.media.umPerPx}
        title={ev?.media.umPerPx ? undefined : "Missing calibration disables bar creation"}
        onClick={() => A.addBrush("scalebar")}
      >
        Add 50 µm scale bar
      </button>
    </div>
  );
}

// ---------- Reviewer #2 with 40×40 Circular SVG Score Ring ----------
function ScoreRing({ report }: { report: Report }) {
  const score = report.score;
  const isPerfectPass = score === 100 && report.status === "pass";
  const dashOffset = score === null ? 100 : Math.max(0, Math.min(100, 100 - score));
  const arcStroke =
    score === null
      ? "transparent"
      : isPerfectPass
        ? "var(--accent)"
        : report.status === "blocked"
          ? "var(--error-ink)"
          : "var(--review-ink)";

  return (
    <svg
      width={40}
      height={40}
      viewBox="0 0 40 40"
      className="score-ring"
      data-testid="reviewer-score-ring"
      role="img"
      aria-label={score === null ? "Score unavailable — some checks incomplete" : `Preflight score ${score} out of 100`}
    >
      <circle cx={20} cy={20} r={17} fill="none" stroke="var(--line)" strokeWidth={3} />
      {score !== null && (
        <circle
          cx={20}
          cy={20}
          r={17}
          fill="none"
          stroke={arcStroke}
          strokeWidth={3}
          strokeLinecap="round"
          pathLength={100}
          strokeDasharray={100}
          strokeDashoffset={dashOffset}
          transform="rotate(-90 20 20)"
        />
      )}
      <text
        x={20}
        y={20}
        dy="0.35em"
        textAnchor="middle"
        fontSize={13}
        fontWeight={600}
        fill={score === null ? "var(--muted)" : "var(--ink)"}
        style={{ fontFamily: "var(--ui)", fontVariantNumeric: "tabular-nums" }}
      >
        {score === null ? "—" : score}
      </text>
    </svg>
  );
}

export function ReviewerDrawer() {
  const { report, fromRust } = useReportState();
  const d = useDoc().doc;
  const rows = drawerRows(d, report);
  const [open, setOpen] = useState(true);
  const icon = (sev: string) =>
    sev === "error" ? (
      <AlertCircle size={14} className="sev-error" aria-label="Error" />
    ) : sev === "warning" ? (
      <AlertTriangle size={14} className="sev-warning" aria-label="Warning" />
    ) : sev === "incomplete" ? (
      <AlertTriangle size={14} className="sev-incomplete" aria-label="Incomplete" />
    ) : (
      <Info size={14} className="sev-info" aria-label="Info" />
    );

  return (
    <div className="section" aria-label="Reviewer #2 live preflight" data-testid="reviewer">
      <h3>
        <button
          type="button"
          onClick={() => setOpen(!open)}
          style={{ display: "flex", alignItems: "center", gap: 6, color: "var(--ink)" }}
          aria-expanded={open}
        >
          Reviewer #2 · Live preflight
        </button>
        <span className="grow" />
        {fromRust && (
          <span className="pill live" title="Shaped with bundled Arimo + STIX Two Math in Rust WASM">
            Rust
          </span>
        )}
      </h3>

      {/* Circular 40×40 score ring + gate status + target/DPI/rev */}
      <div className="gate reviewer-summary" role="status" title="Score describes evaluated checks only">
        <ScoreRing report={report} />
        <div className="grow" style={{ minWidth: 0 }}>
          <div className="reviewer-gate-line">
            {report.status === "pass" ? (
              <CheckCircle2 size={14} style={{ color: "var(--action-ink)", flex: "none" }} />
            ) : report.status === "blocked" ? (
              <AlertCircle size={14} className="sev-error" style={{ flex: "none" }} />
            ) : (
              <AlertTriangle size={14} className="sev-warning" style={{ flex: "none" }} />
            )}
            <span>{gateLabel(report)}</span>
          </div>
          <div className="hint" style={{ fontSize: 11, marginTop: 2 }}>
            {report.target.format.toUpperCase()}
            {report.target.dpi ? ` ${report.target.dpi} DPI` : ""} · rev {report.rev} ·{" "}
            {report.score === null ? "score —" : `score ${report.score}`}
          </div>
        </div>
      </div>

      {open && (
        <div style={{ marginTop: 8 }}>
          {rows.map((r) => (
            <div
              key={r.key}
              className="finding"
              role="button"
              tabIndex={0}
              onClick={() => r.focus && A.focusFinding(r.focus.nodeIds, r.focus.boundsMm)}
              onKeyDown={(e) => e.key === "Enter" && r.focus && A.focusFinding(r.focus.nodeIds, r.focus.boundsMm)}
            >
              {icon(r.severity)}
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 12, fontWeight: 600 }}>
                  {r.rule} · {r.code}
                </div>
                <div className="meta" style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
                  {r.title} · {r.object}
                </div>
                <div className="meta">
                  {r.observed}
                  {r.threshold !== "—" ? ` (limit ${r.threshold})` : ""}
                </div>
              </div>
              {r.fixId ? (
                <button
                  type="button"
                  className="btn sm outline"
                  title={r.fixLabel ?? undefined}
                  onClick={(e) => {
                    e.stopPropagation();
                    const f = [...report.errors, ...report.warnings, ...report.info].find((x) => x.fix?.id === r.fixId);
                    if (f) A.applyFix(report, f);
                  }}
                >
                  <Wrench size={12} /> Fix
                </button>
              ) : (
                <span />
              )}
            </div>
          ))}
          <details style={{ marginTop: 8 }}>
            <summary className="hint" style={{ cursor: "pointer" }}>
              All {report.checks.length} checks (score covers evaluated checks only)
            </summary>
            <div style={{ display: "grid", gridTemplateColumns: "auto 1fr", gap: "2px 8px", fontSize: 12, marginTop: 4 }}>
              {report.checks.map((c) => (
                <Fragment key={c.rule}>
                  <span>{c.rule}</span>
                  <span className={c.status === "incomplete" ? "sev-incomplete" : "hint"}>
                    {c.status}
                    {c.reason ? ` · ${c.reason}` : ""}
                  </span>
                </Fragment>
              ))}
            </div>
          </details>
          <button
            type="button"
            className="btn sm outline"
            style={{ marginTop: 8 }}
            onClick={() => void A.copyCredits("ledger")}
          >
            <ClipboardCopy size={12} /> Copy report credits
          </button>
        </div>
      )}
    </div>
  );
}

export function selectedSummary(): string {
  const d = docStore.doc;
  const ids = studio.get().selection;
  const pm = parentMap(d);
  let b = null as ReturnType<typeof worldBounds>;
  for (const id of ids) {
    const x = worldBounds(d, id, pm);
    if (x)
      b = b
        ? {
            x: Math.min(b.x, x.x),
            y: Math.min(b.y, x.y),
            w: Math.max(b.x + b.w, x.x + x.w) - Math.min(b.x, x.x),
            h: Math.max(b.y + b.h, x.y + x.h) - Math.min(b.y, x.y),
          }
        : x;
  }
  return b ? `${b.w.toFixed(1)} × ${b.h.toFixed(1)} mm` : "—";
}
