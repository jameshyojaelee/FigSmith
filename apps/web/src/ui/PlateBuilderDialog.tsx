// Visual 640 px PlateBuilderDialog (docs/UI_CRAFT_REDESIGN.md §5).
// 8 real SVG schematic diagrams computed directly from plateGenerator.ts geometry,
// journal chips + All presets Picker, live labeled preview miniature, and 1-click undoable Generate.
import { LayoutGrid, Sparkles, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { panelLetter } from "../audit/reviewer";
import { JOURNAL_SPECS, PALETTE_LABEL, PALETTES, PRESET_LABEL } from "../scene/registry";
import type { Palette, Preset } from "../scene/types";
import * as A from "../state/actions";
import { studio, useStudio } from "../state/studio";
import {
  computeLayoutBoxes,
  defaultSlotsForLayout,
  PANEL_SLOT_LABELS,
  PLATE_LAYOUTS,
  type PanelSlotKind,
  type PlateLayoutId,
} from "../templates/plateGenerator";
import { Picker, type PickerOption } from "./Picker";

const QUICK_JOURNALS: { id: Preset; label: string; width: string }[] = [
  { id: "nature-2col", label: "Nature", width: "183 mm" },
  { id: "science-2col", label: "Science", width: "121 mm" },
  { id: "cell-2col", label: "Cell", width: "174 mm" },
];

const SHORT_LAYOUT_NAMES: Record<PlateLayoutId, string> = {
  "grid-2x2": "2×2",
  "grid-2x3": "2×3",
  "strip-1x3": "1×3",
  "stack-2x1": "2×1",
  "hero-top-2": "Hero Top + 2",
  "hero-left-2": "Hero Left + 2",
  "hero-left-3": "Hero Left + 3",
  "ga-3stage": "3-Stage GA",
};

const SHORT_SLOT_NAMES: Record<PanelSlotKind, string> = {
  drop: "Drop frame",
  membrane: "Membrane",
  plate96: "96-well",
  dna: "B-DNA",
  workflow: "Workflow",
  pathway: "Pathway",
  microscopy: "Microscopy",
};

export function formatJournalBadge(preset: Preset): string {
  const s = JOURNAL_SPECS[preset];
  return `${s.labelCase === "upper" ? "A,B,C" : "a,b,c"} ${s.labelPt} pt`;
}

/** 84×52 SVG miniature schematic driven directly by `computeLayoutBoxes` from plateGenerator.ts. */
function LayoutDiagramSvg({ layoutId, selected }: { layoutId: PlateLayoutId; selected: boolean }) {
  const boxes = useMemo(() => computeLayoutBoxes(layoutId, 84, 52, 4, 3), [layoutId]);
  const isGa = layoutId === "ga-3stage";
  return (
    <svg
      width={84}
      height={52}
      viewBox="0 0 84 52"
      className="plate-diagram-svg"
      aria-hidden
      data-testid={`plate-diagram-${layoutId}`}
    >
      <rect
        x={0.5}
        y={0.5}
        width={83}
        height={51}
        rx={5}
        fill={selected ? "rgb(52 211 153 / 8%)" : "var(--panel)"}
        stroke={selected ? "var(--action-ink)" : "var(--line)"}
        strokeWidth={1}
      />
      {boxes.map((b, i) => (
        <g key={i}>
          <rect
            x={b.x}
            y={b.y}
            width={b.w}
            height={b.h}
            rx={2.5}
            fill={selected ? "rgb(52 211 153 / 22%)" : "var(--lift)"}
            stroke={selected ? "var(--action-ink)" : "var(--boundary)"}
            strokeWidth={selected ? 1.15 : 0.85}
          />
          {isGa && (
            <text
              x={b.x + b.w / 2}
              y={b.y + b.h / 2 + 3.5}
              textAnchor="middle"
              fontSize={10}
              fontWeight={700}
              fill={selected ? "var(--action-ink)" : "var(--muted)"}
            >
              {i + 1}
            </text>
          )}
        </g>
      ))}
      {isGa &&
        boxes.slice(0, -1).map((b, i) => {
          const next = boxes[i + 1];
          const mx = (b.x + b.w + next.x) / 2;
          const my = b.y + b.h / 2;
          return (
            <path
              key={`arr-${i}`}
              d={`M${mx - 1.5} ${my - 2.2} L${mx + 1.5} ${my} L${mx - 1.5} ${my + 2.2}`}
              fill="none"
              stroke={selected ? "var(--action-ink)" : "var(--muted)"}
              strokeWidth={1.1}
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          );
        })}
    </svg>
  );
}

export function PlateBuilderDialog() {
  const open = useStudio((s) => s.plateBuilderOpen);
  const [preset, setPreset] = useState<Preset>("cell-2col");
  const [layout, setLayout] = useState<PlateLayoutId>("hero-left-2");
  const [hoveredLayout, setHoveredLayout] = useState<PlateLayoutId | null>(null);
  const [populated, setPopulated] = useState(true);
  const [palette, setPalette] = useState<Palette>("editorial");
  const [slots, setSlots] = useState<PanelSlotKind[]>(() => defaultSlotsForLayout("hero-left-2", true));

  const openerRef = useRef<HTMLElement | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    openerRef.current = document.activeElement as HTMLElement | null;
    setHoveredLayout(null);
    requestAnimationFrame(() => {
      dialogRef.current?.querySelector<HTMLElement>("[data-initial-focus]")?.focus({ preventScroll: true });
    });
  }, [open]);

  const closeDialog = (restoreFocus = true) => {
    studio.set({ plateBuilderOpen: false });
    if (restoreFocus) {
      requestAnimationFrame(() => openerRef.current?.focus?.({ preventScroll: true }));
    }
  };

  // Focus trap & Escape handling
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (document.querySelector('[data-picker-open="true"]')) return;
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        closeDialog(true);
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = [
          ...dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]), input:not([disabled]), summary, [tabindex]:not([tabindex="-1"])',
          ),
        ];
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const presetOptions = useMemo<PickerOption<Preset>[]>(
    () =>
      (Object.keys(JOURNAL_SPECS) as Preset[]).map((p) => {
        const s = JOURNAL_SPECS[p];
        return {
          value: p,
          label: PRESET_LABEL[p],
          badge: formatJournalBadge(p),
          subtitle: `min ${s.minFontPt} pt · safe ≤ ${s.safeHeightMm} mm · ${s.targetPx ? `${s.targetPx[0]}×${s.targetPx[1]} px` : `${s.widthMm} mm`}`,
        };
      }),
    [],
  );

  const paletteOptions = useMemo<PickerOption<Palette>[]>(
    () =>
      (Object.keys(PALETTE_LABEL) as Palette[]).map((p) => ({
        value: p,
        label: PALETTE_LABEL[p],
        swatches: PALETTES[p].slots,
      })),
    [],
  );

  const slotOptions = useMemo<PickerOption<PanelSlotKind>[]>(
    () =>
      (Object.keys(PANEL_SLOT_LABELS) as PanelSlotKind[]).map((k) => ({
        value: k,
        label: PANEL_SLOT_LABELS[k],
      })),
    [],
  );

  if (!open) return null;

  const activeLayout = hoveredLayout ?? layout;
  const spec = JOURNAL_SPECS[preset];
  const layoutSpec = PLATE_LAYOUTS.find((l) => l.id === activeLayout) ?? PLATE_LAYOUTS[0];
  const fixed = spec.targetPx !== null || preset === "poster-48x36";
  const resultH = fixed
    ? spec.maxHeightMm
    : Math.max(40, Math.min(spec.safeHeightMm, Math.round(spec.widthMm * layoutSpec.aspect)));
  const darkPaper = palette === "dark-presentation" && preset !== "plos-pace";
  const paperHex = darkPaper ? "#0F172A" : "#FFFFFF";
  const paperInk = darkPaper ? "#F8FAFC" : "#0F172A";
  const previewSlots =
    activeLayout === layout ? slots : defaultSlotsForLayout(activeLayout, populated);

  // Preview miniature geometry preserving true W:H aspect
  const prevW = 240;
  const prevH = Math.max(82, Math.min(148, Math.round((prevW * resultH) / Math.max(1, spec.widthMm))));
  const previewBoxes = computeLayoutBoxes(activeLayout, prevW, prevH, 8, 6).sort((a, b) =>
    Math.abs(a.y - b.y) > 3.5 ? a.y - b.y : a.x - b.x,
  );
  const pal = PALETTES[palette];

  const onSelectLayout = (nextLayout: PlateLayoutId) => {
    setLayout(nextLayout);
    setSlots(defaultSlotsForLayout(nextLayout, populated));
  };

  const onChangePopulated = (nextPop: boolean) => {
    setPopulated(nextPop);
    setSlots(defaultSlotsForLayout(layout, nextPop));
  };

  const onGenerate = () => {
    const ok = A.generateAndApplyPlate({ preset, layout, populated, slots, palette });
    if (ok) closeDialog(false);
  };

  return (
    <>
      <div className="scrim" onClick={() => closeDialog(true)} />
      <div
        ref={dialogRef}
        className="modal plate-builder-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Build journal figure plate"
        data-modal-open="true"
        data-testid="plate-builder-dialog"
      >
        <div className="modal-header">
          <div className="row" style={{ gap: 8, marginTop: 0 }}>
            <LayoutGrid size={17} style={{ color: "var(--action-ink)" }} aria-hidden />
            <div>
              <h2 className="modal-title">Build Journal Figure Plate</h2>
              <div className="hint" style={{ fontSize: 11 }}>
                Exact journal millimeter width, badge case/pt &amp; font floor — passes Reviewer #2 in 1 click.
              </div>
            </div>
          </div>
          <button type="button" className="btn icon" aria-label="Close plate builder" onClick={() => closeDialog(true)}>
            <X size={16} />
          </button>
        </div>

        <div className="modal-body">
          {/* Journal selection: quick chips + All 16 presets Picker */}
          <div className="pb-group">
            <div className="pb-label-row">
              <span className="pb-label">Journal preset</span>
              <span className="hint" data-testid="pg-spec-summary">
                {spec.widthMm} × {resultH} mm · badges <b>{formatJournalBadge(preset)}</b> · min {spec.minFontPt} pt
              </span>
            </div>
            <div className="pb-journal-bar">
              <div className="pb-chips" role="group" aria-label="Popular journals">
                {QUICK_JOURNALS.map((j) => (
                  <button
                    key={j.id}
                    type="button"
                    data-initial-focus={j.id === "nature-2col" ? "" : undefined}
                    className={`pb-chip ${preset === j.id ? "active" : ""}`}
                    aria-pressed={preset === j.id}
                    onClick={() => setPreset(j.id)}
                  >
                    <span>{j.label}</span>
                    <span className="pb-chip-sub">{j.width}</span>
                  </button>
                ))}
              </div>
              <div className="grow" style={{ minWidth: 210 }}>
                <Picker
                  id="pb-all-presets"
                  ariaLabel="Generator journal preset"
                  triggerTestId="pb-preset-picker"
                  value={preset}
                  options={presetOptions}
                  onChange={setPreset}
                />
              </div>
            </div>
          </div>

          {/* 8 Visual SVG Schematic Layout Diagrams (4 × 2 grid) */}
          <div className="pb-group">
            <div className="pb-label-row">
              <span className="pb-label">Multi-panel layout</span>
              <span className="hint">{layoutSpec.blurb}</span>
            </div>
            <div className="pb-layout-grid" role="radiogroup" aria-label="Multi-panel layout">
              {PLATE_LAYOUTS.map((l) => {
                const isSelected = layout === l.id;
                return (
                  <button
                    key={l.id}
                    type="button"
                    role="radio"
                    aria-checked={isSelected}
                    data-testid={`pb-layout-${l.id}`}
                    className={`pb-layout-tile ${isSelected ? "selected" : ""}`}
                    onMouseEnter={() => setHoveredLayout(l.id)}
                    onMouseLeave={() => setHoveredLayout(null)}
                    onFocus={() => setHoveredLayout(l.id)}
                    onBlur={() => setHoveredLayout(null)}
                    onClick={() => onSelectLayout(l.id)}
                  >
                    <LayoutDiagramSvg layoutId={l.id} selected={isSelected} />
                    <span className="pb-layout-name">{SHORT_LAYOUT_NAMES[l.id]}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Live Labeled Miniature Preview + Options */}
          <div className="pb-split">
            <div className="pb-preview-box">
              <div className="pb-label-row" style={{ marginBottom: 6 }}>
                <span className="pb-label">Live preview</span>
                <span className="hint">
                  {darkPaper ? "Dark Slide" : "Print White"} · {spec.widthMm} × {resultH} mm
                </span>
              </div>
              <div className="pb-miniature-stage">
                <svg
                  width={prevW}
                  height={prevH}
                  viewBox={`0 0 ${prevW} ${prevH}`}
                  className="pb-miniature-svg"
                  data-testid="pb-preview-miniature"
                  aria-label={`Preview: ${PRESET_LABEL[preset]}, ${SHORT_LAYOUT_NAMES[activeLayout]}`}
                >
                  <rect x={0} y={0} width={prevW} height={prevH} rx={3} fill={paperHex} stroke="var(--line)" strokeWidth={1} />
                  {previewBoxes.map((b, i) => {
                    const letter = panelLetter(i, spec.labelCase);
                    const slotKind = previewSlots[i] ?? "drop";
                    const accent = pal.slots[i % pal.slots.length];
                    return (
                      <g key={i}>
                        <rect
                          x={b.x}
                          y={b.y}
                          width={b.w}
                          height={b.h}
                          rx={2}
                          fill={populated ? `${accent}22` : "none"}
                          stroke={populated ? accent : "#94A3B8"}
                          strokeWidth={1}
                          strokeDasharray={populated ? undefined : "3 2"}
                        />
                        <text x={b.x + 4} y={b.y + 11} fontSize={9.5} fontWeight={700} fill={paperInk}>
                          {letter}
                        </text>
                        {b.w > 34 && b.h > 22 && (
                          <text
                            x={b.x + b.w / 2}
                            y={b.y + b.h / 2 + 4}
                            textAnchor="middle"
                            fontSize={8}
                            fill={darkPaper ? "#CBD5E1" : "#475569"}
                          >
                            {populated ? SHORT_SLOT_NAMES[slotKind] : "Drop"}
                          </text>
                        )}
                      </g>
                    );
                  })}
                </svg>
              </div>
            </div>

            <div className="pb-options-col">
              <div>
                <span className="pb-label" style={{ display: "block", marginBottom: 4 }}>
                  Color theme
                </span>
                <Picker
                  id="pb-palette"
                  ariaLabel="Generator color theme"
                  triggerTestId="pb-palette-picker"
                  value={palette}
                  options={paletteOptions}
                  onChange={setPalette}
                />
              </div>

              <div style={{ marginTop: 12 }}>
                <span className="pb-label" style={{ display: "block", marginBottom: 4 }}>
                  Panel content
                </span>
                <div className="seg" role="radiogroup" aria-label="Panel content mode" style={{ width: "100%" }}>
                  <button
                    type="button"
                    role="radio"
                    aria-checked={populated}
                    aria-pressed={populated}
                    style={{ flex: 1, justifyContent: "center" }}
                    onClick={() => onChangePopulated(true)}
                  >
                    Populated Starters
                  </button>
                  <button
                    type="button"
                    role="radio"
                    aria-checked={!populated}
                    aria-pressed={!populated}
                    style={{ flex: 1, justifyContent: "center" }}
                    onClick={() => onChangePopulated(false)}
                  >
                    Clean Drop Frames
                  </button>
                </div>
              </div>

              {populated && (
                <details style={{ marginTop: 12 }}>
                  <summary className="hint" style={{ cursor: "pointer", fontWeight: 500 }}>
                    Customize {slots.length} panel slots
                  </summary>
                  <div className="pb-slot-list">
                    {slots.map((slot, idx) => (
                      <div className="row" key={idx} style={{ marginTop: 0, gap: 6 }}>
                        <span className="pill" style={{ minWidth: 24, textAlign: "center", fontWeight: 600 }}>
                          {panelLetter(idx, spec.labelCase)}
                        </span>
                        <div className="grow">
                          <Picker
                            ariaLabel={`Panel ${idx + 1} slot`}
                            value={slot}
                            options={slotOptions}
                            onChange={(next) =>
                              setSlots((prev) => prev.map((v, i) => (i === idx ? next : v)))
                            }
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </details>
              )}
            </div>
          </div>
        </div>

        <div className="modal-footer">
          <span className="hint grow">Replaces current figure · Undo available</span>
          <button type="button" className="btn outline" onClick={() => closeDialog(true)}>
            Cancel
          </button>
          <button
            type="button"
            className="btn primary"
            data-testid="pg-generate-btn"
            onClick={onGenerate}
          >
            <Sparkles size={14} />
            Generate Plate
          </button>
        </div>
      </div>
    </>
  );
}
