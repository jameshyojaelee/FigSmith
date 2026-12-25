// Pro Illustrator Inspector Sections (modular, Editorial Terracotta & Warm Stone).
// Covers:
//  1. CMYK Swatch Readout & Out-of-Gamut Snap (`CmykSwatchBadge`)
//  2. Rich Paint (Solid / Gradient / Pattern), Blend Mode & Appearance Stack (Extra Strokes)
//  3. Rich Typography Controls (System Font Picker, Area Width, Line Height, Tracking, Text Halo, Text on Path, Outlines)
//  4. Vector & Compound Path Quick Actions, Select Same & Global Recolor
//  5. Key-Object Align & Exact-mm Distribute
//  6. Clipping Masks (Cmd+7), Group Isolation, Linked Panel Crop / Clip Shape / Zoom Loupe
//  7. Live Symbols & Parametric Repeats (Radial / Grid / Along Path)
import {
  AlertTriangle,
  AlignCenterHorizontal,
  AlignCenterVertical,
  AlignEndHorizontal,
  AlignEndVertical,
  AlignHorizontalSpaceAround,
  AlignStartHorizontal,
  AlignStartVertical,
  AlignVerticalSpaceAround,
  Bookmark,
  BookmarkCheck,
  Boxes,
  Combine,
  Crop,
  Layers,
  Maximize2,
  Palette,
  Pin,
  PinOff,
  Plus,
  Repeat,
  Scissors,
  Sparkles,
  Trash2,
  Type,
  Unlink,
  ZoomIn,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { rgbToCmyk, simulateCmykSoftProof } from "../color/cmyk";
import { mm3, roundAway } from "../scene/canonical";
import type {
  BlendMode,
  ExtraStroke,
  FigSmithDocV1,
  FillGradient,
  FillPattern,
  GroupNode,
  Hex,
  LinkedPanelNode,
  NormRect,
  Paint,
  PanelClipShape,
  PatternKind,
  RepeatSpec,
  SceneNode,
  ShapeNode,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import * as A from "../state/actions";
import { resolvePaintHex, type KeyObjectAlignMode, type SelectSameCriterion } from "../state/proActions";
import { docStore, useDoc, useStudio } from "../state/studio";
import { GlobalRecolorDialog } from "./GlobalRecolorDialog";
import { Picker, type PickerOption } from "./Picker";
import { parseNumericDraft } from "./TransformInspector";

// ---------------- Shared Compact Inputs ----------------

function ProNumInput({
  label,
  value,
  unit,
  min,
  max,
  step = 0.25,
  places = 2,
  disabled = false,
  testId,
  onCommit,
}: {
  label: string;
  value: number;
  unit?: string;
  min?: number;
  max?: number;
  step?: number;
  places?: number;
  disabled?: boolean;
  testId?: string;
  onCommit: (v: number) => void;
}) {
  // The draft keeps the commit callback of the node it was typed for: a canvas click changes
  // the selection before this field blurs.
  const [draft, setDraft] = useState<{ raw: string; onCommit: (v: number) => void } | null>(null);
  const shown = draft?.raw ?? String(Number(value.toFixed(places)));
  const commit = (raw: string, apply: (v: number) => void) => {
    setDraft(null);
    const n = parseNumericDraft(raw);
    if (n === null) return;
    let clamped = n;
    if (min !== undefined) clamped = Math.max(min, clamped);
    if (max !== undefined) clamped = Math.min(max, clamped);
    apply(roundAway(clamped, Math.max(places, 3)));
  };
  const commitDraft = () => {
    if (draft) commit(draft.raw, draft.onCommit);
  };
  return (
    <label className="field" title={label}>
      <span className="k">{label}</span>
      <input
        value={shown}
        disabled={disabled}
        inputMode="decimal"
        aria-label={label}
        data-testid={testId}
        onFocus={(e) => e.currentTarget.select()}
        onChange={(e) => setDraft({ raw: e.target.value, onCommit })}
        onBlur={commitDraft}
        onKeyDown={(e) => {
          e.stopPropagation();
          if (e.key === "Enter") commitDraft();
          if (e.key === "Escape") setDraft(null);
          if (e.key === "ArrowUp" || e.key === "ArrowDown") {
            e.preventDefault();
            const s = e.shiftKey ? step * 5 : step;
            commit(String(value + (e.key === "ArrowUp" ? s : -s)), onCommit);
          }
        }}
      />
      {unit && <span className="u">{unit}</span>}
    </label>
  );
}

/**
 * Range slider that previews while dragging and commits once on release, so one drag (or one
 * held arrow key) is one undo step. Releasing without a change commits nothing.
 * Give it a `key` of the edited node ID so a pending drag never carries over to another node.
 */
function PreviewRangeSlider({
  ariaLabel,
  testId,
  value,
  min,
  max,
  step,
  disabled = false,
  onPreview,
  onCommit,
}: {
  ariaLabel: string;
  testId: string;
  value: number;
  min: number;
  max: number;
  step: number;
  disabled?: boolean;
  onPreview: (v: number) => void;
  /** Returns false when the edit was rejected. */
  onCommit: (v: number) => boolean;
}) {
  const pending = useRef<number | null>(null);
  const release = () => {
    const v = pending.current;
    if (v === null) return;
    pending.current = null;
    if (!onCommit(v)) A.previewNode(null);
  };
  const cancel = () => {
    if (pending.current === null) return;
    pending.current = null;
    A.previewNode(null);
  };
  // Unmounting mid-drag must not leave a stale preview on the canvas.
  useEffect(() => cancel, []);
  return (
    <input
      type="range"
      aria-label={ariaLabel}
      data-testid={testId}
      min={min}
      max={max}
      step={step}
      value={value}
      disabled={disabled}
      onChange={(e) => {
        pending.current = Number(e.target.value);
        onPreview(pending.current);
      }}
      onPointerUp={release}
      onKeyUp={release}
      onBlur={release}
      onPointerCancel={cancel}
    />
  );
}

// ---------------- 1. CMYK Swatch Readout & Out-of-Gamut Snap ----------------

export function CmykSwatchBadge({
  hex,
  onSnap,
  disabled = false,
  label,
}: {
  hex: Hex | null | undefined;
  onSnap?: (proofHex: Hex) => void;
  disabled?: boolean;
  label?: string;
}) {
  if (!hex || !/^#[0-9A-Fa-f]{6}$/.test(hex)) return null;
  const upper = hex.toUpperCase();
  const cmyk = rgbToCmyk(upper);
  const proof = simulateCmykSoftProof(upper);

  return (
    <div
      data-testid="cmyk-swatch-readout"
      style={{
        marginTop: 6,
        padding: "5px 7px",
        borderRadius: 5,
        background: proof.outOfGamut
          ? "color-mix(in srgb, var(--amber) 11%, var(--lift))"
          : "var(--lift)",
        border: `1px solid ${proof.outOfGamut ? "color-mix(in srgb, var(--amber) 35%, transparent)" : "var(--line)"}`,
        display: "flex",
        flexDirection: "column",
        gap: 4,
      }}
    >
      <div className="row" style={{ gap: 6 }}>
        <span className="mono muted" style={{ fontSize: 10 }}>
          {label ? `${label} · ` : ""}C{Math.round(cmyk.c)}% M{Math.round(cmyk.m)}% Y{Math.round(cmyk.y)}% K{Math.round(cmyk.k)}%
        </span>
        {proof.outOfGamut && (
          <span
            className="tag amber"
            data-testid="cmyk-out-of-gamut-badge"
            style={{ fontSize: 9.5, padding: "0 5px", display: "inline-flex", alignItems: "center", gap: 3 }}
          >
            <AlertTriangle size={10} />
            Out of CMYK gamut
          </span>
        )}
      </div>
      {proof.outOfGamut && onSnap && (
        <div className="row" style={{ gap: 6 }}>
          <span className="row" style={{ gap: 4, justifyContent: "flex-start" }}>
            <span
              style={{
                width: 11,
                height: 11,
                borderRadius: 2,
                background: proof.proofHex,
                border: "1px solid var(--rim)",
              }}
            />
            <small className="mono" style={{ fontSize: 10 }}>
              {proof.proofHex}
            </small>
          </span>
          <button
            type="button"
            className="secondary xs"
            data-testid="cmyk-snap-btn"
            disabled={disabled}
            onClick={() => onSnap(proof.proofHex)}
          >
            Snap to CMYK Proof
          </button>
        </div>
      )}
    </div>
  );
}

// ---------------- 2. Blend Mode, Gradients, Patterns & Appearance Stack ----------------

const BLEND_MODE_OPTIONS: PickerOption<BlendMode>[] = [
  { value: "normal", label: "Normal" },
  { value: "multiply", label: "Multiply" },
  { value: "screen", label: "Screen" },
  { value: "overlay", label: "Overlay" },
  { value: "darken", label: "Darken" },
  { value: "lighten", label: "Lighten" },
];

const PATTERN_KIND_OPTIONS: PickerOption<PatternKind>[] = [
  { value: "hatch45", label: "Hatch 45°" },
  { value: "hatch135", label: "Hatch 135°" },
  { value: "crosshatch", label: "Crosshatch" },
  { value: "dots", label: "Polka Dots" },
  { value: "horizontal", label: "Horizontal Lines" },
  { value: "vertical", label: "Vertical Lines" },
];

function paintToHex(doc: FigSmithDocV1, paint: Paint | null | undefined, fallback: Hex): Hex {
  return resolvePaintHex(doc.theme, paint) ?? fallback;
}

export function BlendModeSection({ nodes }: { nodes: SceneNode[] }) {
  if (nodes.length === 0) return null;
  const locked = nodes.some((n) => n.locked);
  const curMode: BlendMode = nodes[0].blendMode ?? "normal";

  const setBlendMode = (mode: BlendMode) => {
    const edits = nodes
      .filter((n) => !n.locked)
      .map((n) => {
        const next: SceneNode = { ...n };
        if (mode === "normal") delete next.blendMode;
        else next.blendMode = mode;
        return { op: "put" as const, node: next };
      });
    if (edits.length) A.commit(edits, `Blend mode: ${mode}`);
  };

  return (
    <section className="insp-section" data-testid="pro-blend-mode-section">
      <div className="row" style={{ gap: 8 }}>
        <h3 style={{ minWidth: 76 }}>Blend Mode</h3>
        <div className="grow">
          <Picker
            ariaLabel="Blend mode"
            triggerTestId="blend-mode-picker"
            value={curMode}
            options={BLEND_MODE_OPTIONS}
            disabled={locked}
            onChange={setBlendMode}
          />
        </div>
      </div>
    </section>
  );
}

export function RichPaintAndAppearanceSection({
  node,
  doc: docProp,
}: {
  node: ShapeNode | VectorPathNode;
  doc?: FigSmithDocV1;
}) {
  const liveDoc = useDoc().doc;
  const doc = docProp ?? liveDoc;
  const locked = node.locked;

  const canFill = node.type === "vector_path" || (node.kind !== "line" && node.kind !== "bracket");
  const fillMode: "solid" | "gradient" | "pattern" = node.fillGradient
    ? "gradient"
    : node.fillPattern
      ? "pattern"
      : "solid";

  const put = (next: ShapeNode | VectorPathNode, label: string) => A.updateNode(next, label);

  const switchFillMode = (mode: "solid" | "gradient" | "pattern") => {
    if (locked || mode === fillMode) return;
    const baseHex = paintToHex(doc, node.fill, doc.theme.slots[0]);
    const next = { ...node };
    if (mode === "solid") {
      delete next.fillGradient;
      delete next.fillPattern;
      if (next.fill === null) next.fill = baseHex;
      put(next, "Solid fill");
    } else if (mode === "gradient") {
      delete next.fillPattern;
      next.fillGradient = {
        kind: "linear",
        angleDeg: 45,
        stops: [
          { offset: 0, color: baseHex },
          { offset: 1, color: doc.theme.slots[1] ?? "#6794B8" },
        ],
      };
      put(next, "Gradient fill");
    } else {
      delete next.fillGradient;
      next.fillPattern = {
        kind: "hatch45",
        color: baseHex,
        background: "#FFFFFF",
        spacingMm: 2,
        strokePt: 0.75,
      };
      put(next, "Pattern fill");
    }
  };

  const grad = node.fillGradient;
  const pat = node.fillPattern;
  const extraStrokes = node.extraStrokes ?? [];
  const activeFillHex = paintToHex(doc, node.fill, doc.theme.slots[0]);
  const activeStrokeHex = node.stroke ? paintToHex(doc, node.stroke, doc.theme.stroke) : null;

  const withGradient = (nextGrad: FillGradient): ShapeNode | VectorPathNode => {
    const cleanStops = [...nextGrad.stops]
      .sort((a, b) => a.offset - b.offset)
      .map((s) => ({
        offset: roundAway(Math.max(0, Math.min(1, s.offset)), 4),
        color: s.color,
        ...(s.opacity !== undefined ? { opacity: roundAway(Math.max(0, Math.min(1, s.opacity)), 3) } : {}),
      }));
    return { ...node, fillGradient: { ...nextGrad, stops: cleanStops } };
  };
  const updateGradient = (nextGrad: FillGradient, label = "Edit gradient") => put(withGradient(nextGrad), label);

  const updatePattern = (nextPat: FillPattern, label = "Edit pattern") => {
    put(
      {
        ...node,
        fillPattern: {
          ...nextPat,
          spacingMm: mm3(Math.max(0.25, Math.min(20, nextPat.spacingMm))),
          strokePt: roundAway(Math.max(0.1, Math.min(20, nextPat.strokePt ?? 0.75)), 3),
        },
      },
      label,
    );
  };

  const updateExtraStrokes = (nextList: ExtraStroke[], label = "Edit appearance stack") => {
    const next = { ...node };
    if (nextList.length === 0) delete next.extraStrokes;
    else next.extraStrokes = nextList;
    put(next, label);
  };

  const addHaloStroke = () => {
    if (locked || extraStrokes.length >= 8) return;
    const basePt = Math.max(1, node.strokePt || 1);
    const halo: ExtraStroke = {
      stroke: "#FFFFFF",
      strokePt: roundAway(basePt + 2, 2),
      underFill: true,
    };
    updateExtraStrokes([...extraStrokes, halo], "Add knockout halo stroke");
  };

  return (
    <section className="insp-section" data-testid="pro-rich-paint-section">
      <h3>Rich Paint &amp; Appearance</h3>

      {canFill && (
        <>
          <div className="segment" role="group" aria-label="Fill mode" data-testid="fill-mode-segment" style={{ marginTop: 6 }}>
            {(
              [
                ["solid", "Solid"],
                ["gradient", "Gradient"],
                ["pattern", "Pattern"],
              ] as const
            ).map(([m, label]) => (
              <button
                key={m}
                type="button"
                className={fillMode === m ? "active" : ""}
                data-testid={`fill-mode-${m}`}
                disabled={locked}
                onClick={() => switchFillMode(m)}
              >
                {label}
              </button>
            ))}
          </div>

          {fillMode === "solid" && node.fill !== null && (
            <CmykSwatchBadge
              hex={activeFillHex}
              label="Fill"
              disabled={locked}
              onSnap={(proofHex) => put({ ...node, fill: proofHex }, "Snap fill to CMYK gamut")}
            />
          )}

          {fillMode === "gradient" && grad && (
            <div className="stack" style={{ gap: 8, marginTop: 8 }} data-testid="gradient-editor">
              <div className="segment" role="group" aria-label="Gradient kind">
                <button
                  type="button"
                  className={grad.kind === "linear" ? "active" : ""}
                  disabled={locked}
                  onClick={() => updateGradient({ kind: "linear", angleDeg: 45, stops: grad.stops }, "Linear gradient")}
                >
                  Linear
                </button>
                <button
                  type="button"
                  className={grad.kind === "radial" ? "active" : ""}
                  disabled={locked}
                  onClick={() => updateGradient({ kind: "radial", cx: 0.5, cy: 0.5, r: 0.5, stops: grad.stops }, "Radial gradient")}
                >
                  Radial
                </button>
              </div>

              {grad.kind === "linear" && (
                <div className="range-row">
                  <span className="range-label">Angle</span>
                  <PreviewRangeSlider
                    key={node.id}
                    ariaLabel="Gradient angle"
                    testId="gradient-angle-slider"
                    min={-180}
                    max={180}
                    step={5}
                    value={grad.angleDeg}
                    disabled={locked}
                    onPreview={(angleDeg) => A.previewNode(withGradient({ ...grad, angleDeg }))}
                    onCommit={(angleDeg) => updateGradient({ ...grad, angleDeg }, "Gradient angle")}
                  />
                  <output className="mono">{Math.round(grad.angleDeg)}°</output>
                </div>
              )}

              <div className="row">
                <h4>Stops ({grad.stops.length}/4)</h4>
                <button
                  type="button"
                  className="secondary xs"
                  data-testid="gradient-add-stop"
                  disabled={locked || grad.stops.length >= 4}
                  onClick={() => {
                    const last = grad.stops[grad.stops.length - 1];
                    const midOffset = roundAway(Math.min(0.95, Math.max(0.05, 0.5)), 2);
                    updateGradient(
                      { ...grad, stops: [...grad.stops, { offset: midOffset, color: last?.color ?? "#FFFFFF" }] },
                      "Add gradient stop",
                    );
                  }}
                >
                  <Plus size={11} /> Stop
                </button>
              </div>

              {grad.stops.map((stop, idx) => {
                const sHex = paintToHex(doc, stop.color, "#DE7454");
                return (
                  <div key={idx} className="row" style={{ gap: 6 }}>
                    <input
                      type="color"
                      className="hex-color-input"
                      aria-label={`Gradient stop ${idx + 1} color`}
                      data-testid={`gradient-stop-color-${idx}`}
                      value={sHex.toLowerCase()}
                      disabled={locked}
                      onChange={(e) => {
                        const stops = grad.stops.map((s, i) => (i === idx ? { ...s, color: e.target.value.toUpperCase() as Paint } : s));
                        updateGradient({ ...grad, stops }, "Gradient stop color");
                      }}
                    />
                    <div className="grow">
                      <ProNumInput
                        label={`S${idx + 1}`}
                        unit="%"
                        value={Math.round(stop.offset * 100)}
                        min={0}
                        max={100}
                        step={5}
                        places={0}
                        disabled={locked}
                        onCommit={(pct) => {
                          const stops = grad.stops.map((s, i) => (i === idx ? { ...s, offset: roundAway(pct / 100, 3) } : s));
                          updateGradient({ ...grad, stops }, "Gradient stop offset");
                        }}
                      />
                    </div>
                    <button
                      type="button"
                      className="icon xs"
                      aria-label={`Remove stop ${idx + 1}`}
                      disabled={locked || grad.stops.length <= 2}
                      onClick={() => {
                        const stops = grad.stops.filter((_, i) => i !== idx);
                        updateGradient({ ...grad, stops }, "Remove gradient stop");
                      }}
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          {fillMode === "pattern" && pat && (
            <div className="stack" style={{ gap: 8, marginTop: 8 }} data-testid="pattern-editor">
              <Picker
                ariaLabel="Pattern kind"
                triggerTestId="pattern-kind-picker"
                value={pat.kind}
                options={PATTERN_KIND_OPTIONS}
                disabled={locked}
                onChange={(kind) => updatePattern({ ...pat, kind }, "Pattern style")}
              />
              <div className="grid2">
                <ProNumInput
                  label="Space"
                  unit="mm"
                  value={pat.spacingMm}
                  min={0.25}
                  max={20}
                  step={0.25}
                  disabled={locked}
                  testId="pattern-spacing-input"
                  onCommit={(spacingMm) => updatePattern({ ...pat, spacingMm }, "Pattern spacing")}
                />
                <ProNumInput
                  label="Line"
                  unit="pt"
                  value={pat.strokePt ?? 0.75}
                  min={0.1}
                  max={10}
                  step={0.25}
                  disabled={locked}
                  onCommit={(strokePt) => updatePattern({ ...pat, strokePt }, "Pattern weight")}
                />
              </div>
              <div className="row" style={{ gap: 8 }}>
                <span className="muted grow" style={{ fontSize: 11.5 }}>
                  Pattern Ink
                </span>
                <input
                  type="color"
                  className="hex-color-input"
                  aria-label="Pattern color"
                  value={paintToHex(doc, pat.color, "#233044").toLowerCase()}
                  disabled={locked}
                  onChange={(e) => updatePattern({ ...pat, color: e.target.value.toUpperCase() }, "Pattern ink")}
                />
                <span className="muted" style={{ fontSize: 11.5 }}>
                  Bg
                </span>
                <input
                  type="color"
                  className="hex-color-input"
                  aria-label="Pattern background"
                  value={paintToHex(doc, pat.background, "#FFFFFF").toLowerCase()}
                  disabled={locked}
                  onChange={(e) => updatePattern({ ...pat, background: e.target.value.toUpperCase() }, "Pattern background")}
                />
                {pat.background && (
                  <button
                    type="button"
                    className="secondary xs"
                    disabled={locked}
                    onClick={() => updatePattern({ ...pat, background: null }, "Transparent pattern background")}
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {activeStrokeHex && (
        <CmykSwatchBadge
          hex={activeStrokeHex}
          label="Stroke"
          disabled={locked}
          onSnap={(proofHex) => put({ ...node, stroke: proofHex }, "Snap stroke to CMYK gamut")}
        />
      )}

      {/* Appearance Stack (Extra Strokes) */}
      <div style={{ marginTop: 12 }} data-testid="appearance-stack-section">
        <div className="row" style={{ marginBottom: 6 }}>
          <h4>Appearance Stack ({extraStrokes.length})</h4>
          <button
            type="button"
            className="secondary xs"
            data-testid="add-halo-stroke-btn"
            disabled={locked || extraStrokes.length >= 8}
            onClick={addHaloStroke}
          >
            <Plus size={11} /> Add Halo / Outer Stroke
          </button>
        </div>

        {extraStrokes.length === 0 ? (
          <small className="muted">Stack multiple strokes or add a white knockout halo under fills.</small>
        ) : (
          <div className="stack" style={{ gap: 6 }}>
            {extraStrokes.map((es, idx) => {
              const esHex = paintToHex(doc, es.stroke, "#FFFFFF");
              return (
                <div
                  key={idx}
                  data-testid={`extra-stroke-row-${idx}`}
                  className="row"
                  style={{
                    gap: 5,
                    padding: "5px 6px",
                    borderRadius: 5,
                    background: "var(--lift)",
                    border: "1px solid var(--line)",
                  }}
                >
                  <input
                    type="color"
                    className="hex-color-input"
                    aria-label={`Extra stroke ${idx + 1} color`}
                    value={esHex.toLowerCase()}
                    disabled={locked}
                    onChange={(e) => {
                      const list = extraStrokes.map((x, i) => (i === idx ? { ...x, stroke: e.target.value.toUpperCase() as Paint } : x));
                      updateExtraStrokes(list, "Extra stroke color");
                    }}
                  />
                  <div style={{ width: 82 }}>
                    <ProNumInput
                      label="Pt"
                      value={es.strokePt}
                      min={0.1}
                      max={40}
                      step={0.5}
                      places={1}
                      disabled={locked}
                      onCommit={(strokePt) => {
                        const list = extraStrokes.map((x, i) => (i === idx ? { ...x, strokePt } : x));
                        updateExtraStrokes(list, "Extra stroke width");
                      }}
                    />
                  </div>
                  <button
                    type="button"
                    className={`secondary xs ${es.underFill ? "active" : ""}`}
                    title="Paint stroke underneath fill (clean knockout halo)"
                    disabled={locked}
                    onClick={() => {
                      const list = extraStrokes.map((x, i) => (i === idx ? { ...x, underFill: !x.underFill } : x));
                      updateExtraStrokes(list, "Toggle stroke under fill");
                    }}
                  >
                    {es.underFill ? "Under" : "Over"}
                  </button>
                  <button
                    type="button"
                    className="icon xs"
                    aria-label={`Delete extra stroke ${idx + 1}`}
                    disabled={locked}
                    onClick={() => updateExtraStrokes(extraStrokes.filter((_, i) => i !== idx), "Remove extra stroke")}
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}

// ---------------- 3. Rich Typography Controls ----------------

export function RichTypographyProControls({
  node,
  doc: docProp,
}: {
  node: TextNode;
  doc?: FigSmithDocV1;
}) {
  const liveDoc = useDoc().doc;
  const doc = docProp ?? liveDoc;
  const systemFonts = useStudio((s) => s.systemFonts);
  const locked = node.locked;

  useEffect(() => {
    void A.loadSystemFonts();
  }, []);

  const fontOptions = useMemo<PickerOption<string>[]>(() => {
    const pinned = ["Arimo", "STIX Two Math"];
    const rest = systemFonts.filter((f) => !pinned.includes(f));
    return [...pinned, ...rest].map((f) => ({
      value: f,
      label: f,
      badge: pinned.includes(f) ? "Bundled" : undefined,
    }));
  }, [systemFonts]);

  const pathOptions = useMemo<PickerOption<string>[]>(() => {
    const candidates = Object.values(doc.nodes).filter(
      (n) => (n.type === "vector_path" || n.type === "shape") && n.id !== node.id,
    );
    return [
      { value: "", label: "None (Standard Text)" },
      ...candidates.map((n) => ({
        value: n.id,
        label: n.name || n.id,
        badge: n.type === "vector_path" ? "Path" : "Shape",
      })),
    ];
  }, [doc.nodes, node.id]);

  const put = (next: TextNode, label: string) => A.updateNode(next, label);
  const hasHalo = Boolean(node.haloHex);
  const curFont = node.fontFamily ?? "Arimo";
  const primaryInkHex = resolvePaintHex(doc.theme, node.runs[0]?.ink) ?? doc.theme.stroke;

  return (
    <div className="stack" style={{ gap: 8, marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line)" }} data-testid="pro-typography-controls">
      <h4>Pro Typography</h4>

      {/* Font Family Picker */}
      <Picker
        ariaLabel="Font family"
        triggerTestId="font-family-picker"
        value={curFont}
        options={fontOptions}
        disabled={locked}
        onChange={(fontFamily) => {
          const next = { ...node };
          if (fontFamily === "Arimo") delete next.fontFamily;
          else next.fontFamily = fontFamily;
          put(next, `Font: ${fontFamily}`);
        }}
      />

      {/* CMYK Readout on text ink */}
      <CmykSwatchBadge
        hex={primaryInkHex}
        label="Ink"
        disabled={locked}
        onSnap={(proofHex) => put({ ...node, runs: node.runs.map((r) => ({ ...r, ink: proofHex })) }, "Snap text ink to CMYK")}
      />

      {/* Area Width, Line Height, Tracking */}
      <div className="grid2">
        <ProNumInput
          label="Area W"
          unit="mm"
          value={node.boxWidthMm ?? 0}
          min={0}
          max={500}
          step={1}
          places={1}
          disabled={locked}
          testId="text-box-width-input"
          onCommit={(v) => {
            const next = { ...node };
            if (v <= 0) delete next.boxWidthMm;
            else next.boxWidthMm = mm3(v);
            put(next, v <= 0 ? "Point text" : "Text area width");
          }}
        />
        <ProNumInput
          label="Line H"
          value={node.lineHeight ?? 1.2}
          min={0.8}
          max={3.0}
          step={0.05}
          places={2}
          disabled={locked}
          testId="text-line-height-input"
          onCommit={(lineHeight) => put({ ...node, lineHeight }, "Line height")}
        />
      </div>

      <ProNumInput
        label="Tracking"
        unit="em"
        value={node.letterSpacingEm ?? 0}
        min={-0.2}
        max={1.0}
        step={0.02}
        places={2}
        disabled={locked}
        testId="text-tracking-input"
        onCommit={(v) => {
          const next = { ...node };
          if (Math.abs(v) < 1e-4) delete next.letterSpacingEm;
          else next.letterSpacingEm = roundAway(v, 3);
          put(next, "Letter tracking");
        }}
      />

      {/* Text Halo Knockout */}
      <div className="row" style={{ gap: 6 }}>
        <button
          type="button"
          className={`secondary xs grow ${hasHalo ? "active" : ""}`}
          data-testid="text-halo-toggle"
          disabled={locked}
          onClick={() => {
            const next = { ...node };
            if (hasHalo) {
              delete next.haloHex;
              delete next.haloPt;
              put(next, "Disable text halo");
            } else {
              next.haloHex = "#FFFFFF";
              next.haloPt = 1.5;
              put(next, "Enable text halo knockout");
            }
          }}
        >
          {hasHalo ? "Halo Knockout: On" : "Add Halo Knockout"}
        </button>
        {hasHalo && (
          <>
            <input
              type="color"
              className="hex-color-input"
              aria-label="Text halo color"
              value={(node.haloHex ?? "#FFFFFF").toLowerCase()}
              disabled={locked}
              onChange={(e) => put({ ...node, haloHex: e.target.value.toUpperCase() }, "Text halo color")}
            />
            <div style={{ width: 76 }}>
              <ProNumInput
                label="Pt"
                value={node.haloPt ?? 1.5}
                min={0.25}
                max={12}
                step={0.25}
                places={1}
                disabled={locked}
                onCommit={(haloPt) => put({ ...node, haloPt }, "Text halo width")}
              />
            </div>
          </>
        )}
      </div>

      {/* Text on Path */}
      <div className="stack" style={{ gap: 6 }}>
        <span className="muted" style={{ fontSize: 11 }}>
          Text on Path
        </span>
        <Picker
          ariaLabel="Text on path"
          triggerTestId="text-on-path-picker"
          value={node.pathId ?? ""}
          options={pathOptions}
          disabled={locked}
          onChange={(pathId) => {
            const next = { ...node };
            if (!pathId) {
              delete next.pathId;
              delete next.pathOffset;
              put(next, "Detach text from path");
            } else {
              next.pathId = pathId;
              next.pathOffset = node.pathOffset ?? 0;
              put(next, "Attach text to path");
            }
          }}
        />
        {node.pathId && (
          <div className="range-row">
            <span className="range-label">Offset</span>
            <PreviewRangeSlider
              key={node.id}
              ariaLabel="Text on path offset percent"
              testId="text-path-offset-slider"
              min={0}
              max={100}
              step={1}
              value={Math.round((node.pathOffset ?? 0) * 100)}
              disabled={locked}
              onPreview={(pct) => A.previewNode({ ...node, pathOffset: roundAway(pct / 100, 3) })}
              onCommit={(pct) => put({ ...node, pathOffset: roundAway(pct / 100, 3) }, "Text path offset")}
            />
            <output className="mono">{Math.round((node.pathOffset ?? 0) * 100)}%</output>
          </div>
        )}
      </div>

      {/* Create Text Outlines (Cmd+Shift+O) */}
      <button
        type="button"
        className={`secondary sm ${node.outlined ? "active" : ""}`}
        data-testid="text-outline-toggle"
        disabled={locked}
        onClick={() => A.toggleSelectedTextOutlined()}
      >
        <Type size={13} />
        {node.outlined ? "Outlined for Export (Restore Live)" : "Outline Text (⌘⇧O)"}
      </button>
    </div>
  );
}

// ---------------- 4. Vector & Compound Path Quick Actions + Select Same + Global Recolor ----------------

const SELECT_SAME_OPTIONS: PickerOption<SelectSameCriterion>[] = [
  { value: "fill", label: "Same Fill Color" },
  { value: "stroke", label: "Same Stroke Color" },
  { value: "strokePt", label: "Same Stroke Weight" },
  { value: "fontPt", label: "Same Font Size" },
  { value: "fontFamily", label: "Same Font Family" },
  { value: "type", label: "Same Object Type" },
];

export function VectorAndColorToolsSection({
  nodes,
  doc: docProp,
}: {
  nodes: SceneNode[];
  doc?: FigSmithDocV1;
}) {
  const liveDoc = useDoc().doc;
  const doc = docProp ?? liveDoc;
  const [offsetMm, setOffsetMm] = useState(1.5);
  const [sameCriterion, setSameCriterion] = useState<SelectSameCriterion>("fill");
  const [recolorOpen, setRecolorOpen] = useState(false);

  const pathLike = nodes.filter(
    (n): n is ShapeNode | VectorPathNode => !n.locked && (n.type === "shape" || n.type === "vector_path"),
  );
  const canCompound = pathLike.length >= 2;
  const hasCompound = nodes.some((n) => n.type === "vector_path" && !n.locked && Boolean(n.subpaths && n.subpaths.length > 0));
  const hasStroked = pathLike.some((n) => n.stroke !== null && n.strokePt > 0);

  return (
    <section className="insp-section" data-testid="pro-vector-color-section">
      <h3>Vector &amp; Selection Tools</h3>

      {pathLike.length > 0 && (
        <div className="stack" style={{ gap: 6, marginTop: 6, marginBottom: 10 }}>
          <div className="grid2">
            <button
              type="button"
              className="secondary sm"
              data-testid="btn-make-compound"
              disabled={!canCompound}
              title="Combine 2+ paths into a compound path with holes (⌘8)"
              onClick={() => A.makeCompoundPathFromSelection()}
            >
              <Combine size={13} /> Compound (⌘8)
            </button>
            <button
              type="button"
              className="secondary sm"
              data-testid="btn-release-compound"
              disabled={!hasCompound}
              title="Release compound subpaths back into individual paths"
              onClick={() => A.releaseCompoundPathFromSelection()}
            >
              <Scissors size={13} /> Release
            </button>
          </div>

          <div className="row" style={{ gap: 6 }}>
            <div className="grow">
              <ProNumInput
                label="Offset"
                unit="mm"
                value={offsetMm}
                min={-50}
                max={50}
                step={0.5}
                testId="offset-path-input"
                onCommit={setOffsetMm}
              />
            </div>
            <button
              type="button"
              className="secondary sm"
              data-testid="btn-apply-offset"
              onClick={() => A.offsetSelectedPath(offsetMm, "round")}
            >
              Apply
            </button>
          </div>

          <button
            type="button"
            className="secondary sm"
            data-testid="btn-expand-stroke"
            disabled={!hasStroked}
            onClick={() => A.expandSelectedStroke()}
          >
            <Layers size={13} /> Expand Stroke to Filled Path
          </button>
        </div>
      )}

      {/* Select Same & Global Recolor */}
      <div className="stack" style={{ gap: 6 }}>
        <div className="row" style={{ gap: 6 }}>
          <div className="grow">
            <Picker
              ariaLabel="Select same attribute"
              triggerTestId="select-same-picker"
              value={sameCriterion}
              options={SELECT_SAME_OPTIONS}
              onChange={(c) => {
                setSameCriterion(c);
                A.selectSameNodes(c);
              }}
            />
          </div>
          <button
            type="button"
            className="secondary sm"
            data-testid="btn-select-same"
            disabled={nodes.length === 0}
            onClick={() => A.selectSameNodes(sameCriterion)}
          >
            Select
          </button>
        </div>

        <button
          type="button"
          className="secondary sm"
          data-testid="btn-open-global-recolor"
          onClick={() => setRecolorOpen(true)}
        >
          <Palette size={13} /> Global Recolor Artwork…
        </button>
      </div>

      <GlobalRecolorDialog open={recolorOpen} onClose={() => setRecolorOpen(false)} doc={doc} />
    </section>
  );
}

// ---------------- 5. Key-Object Align & Exact-mm Distribute ----------------

export function KeyObjectAlignSection({ nodes }: { nodes: SceneNode[] }) {
  const keyObjectId = useStudio((s) => s.keyObjectId);
  const [gapMm, setGapMm] = useState(4);

  if (nodes.length < 2) return null;

  const keyNode = keyObjectId ? nodes.find((n) => n.id === keyObjectId) : null;
  const pinTarget = nodes[0];

  const keyAlignButtons: ReadonlyArray<{ mode: KeyObjectAlignMode; label: string; Icon: typeof AlignStartVertical }> = [
    { mode: "left", label: "Align Left to Key", Icon: AlignStartVertical },
    { mode: "centerX", label: "Align Center X to Key", Icon: AlignCenterVertical },
    { mode: "right", label: "Align Right to Key", Icon: AlignEndVertical },
    { mode: "top", label: "Align Top to Key", Icon: AlignStartHorizontal },
    { mode: "centerY", label: "Align Center Y to Key", Icon: AlignCenterHorizontal },
    { mode: "bottom", label: "Align Bottom to Key", Icon: AlignEndHorizontal },
  ];

  return (
    <section className="insp-section" data-testid="pro-key-object-section">
      <div className="row" style={{ marginBottom: 6 }}>
        <h3>Key Object &amp; Exact Gap</h3>
        {keyNode ? (
          <button
            type="button"
            className="secondary xs active"
            data-testid="btn-clear-key-object"
            onClick={() => A.setKeyObject(null)}
          >
            <PinOff size={11} /> Clear Key
          </button>
        ) : (
          <button
            type="button"
            className="secondary xs"
            data-testid="btn-pin-key-object"
            onClick={() => A.setKeyObject(pinTarget.id)}
          >
            <Pin size={11} /> Pin as Key
          </button>
        )}
      </div>

      {keyNode ? (
        <small style={{ marginBottom: 8 }}>
          Pinned key: <strong style={{ color: "var(--accent-text)" }}>{keyNode.name}</strong> (click any selected object on canvas to switch).
        </small>
      ) : (
        <small style={{ marginBottom: 8 }}>Click an already-selected object on canvas or press Pin as Key to lock anchor.</small>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(6, minmax(0, 1fr))", gap: 4, marginBottom: 8 }}>
        {keyAlignButtons.map(({ mode, label, Icon }) => (
          <button
            key={mode}
            type="button"
            className="secondary xs"
            data-testid={`key-align-${mode}`}
            title={label}
            aria-label={label}
            onClick={() => A.alignSelectionToKeyObject(mode)}
          >
            <Icon size={13} />
          </button>
        ))}
      </div>

      <div className="row" style={{ gap: 5 }}>
        <div style={{ width: 92 }}>
          <ProNumInput
            label="Gap"
            unit="mm"
            value={gapMm}
            min={-100}
            max={500}
            step={0.5}
            testId="exact-gap-mm-input"
            onCommit={setGapMm}
          />
        </div>
        <button
          type="button"
          className="secondary xs grow"
          data-testid="btn-distribute-gap-x"
          onClick={() => A.distributeSelectionWithExactGap("x", gapMm)}
        >
          <AlignHorizontalSpaceAround size={12} /> Dist X
        </button>
        <button
          type="button"
          className="secondary xs grow"
          data-testid="btn-distribute-gap-y"
          onClick={() => A.distributeSelectionWithExactGap("y", gapMm)}
        >
          <AlignVerticalSpaceAround size={12} /> Dist Y
        </button>
      </div>
    </section>
  );
}

// ---------------- 6. Clipping Mask, Group Isolation, Panel Crop & Zoom Loupe ----------------

export function ClippingAndPanelProSection({ nodes }: { nodes: SceneNode[] }) {
  const single = nodes.length === 1 ? nodes[0] : null;
  const hasMaskTarget = nodes.length >= 2 && nodes.some((n) => !n.locked && (n.type === "shape" || n.type === "vector_path"));
  const clippedGroup = nodes.find((n): n is GroupNode => n.type === "group" && !n.locked && n.clipChildId !== undefined);
  const singleGroup = single?.type === "group" && !single.locked ? single : null;
  const linkedPanel = single?.type === "linked_panel" ? single : null;

  if (!hasMaskTarget && !clippedGroup && !singleGroup && !linkedPanel) return null;

  return (
    <section className="insp-section" data-testid="pro-clipping-panel-section">
      <h3>{linkedPanel ? "Panel Crop & Zoom Loupe" : "Masking & Isolation"}</h3>

      {hasMaskTarget && (
        <button
          type="button"
          className="secondary sm"
          style={{ width: "100%", marginTop: 6 }}
          data-testid="btn-make-clipping-mask"
          onClick={() => A.makeClippingMask()}
        >
          <Crop size={13} /> Make Clipping Mask (⌘7)
        </button>
      )}

      {clippedGroup && (
        <button
          type="button"
          className="secondary sm"
          style={{ width: "100%", marginTop: 6 }}
          data-testid="btn-release-clipping-mask"
          onClick={() => A.releaseClippingMask()}
        >
          <Unlink size={13} /> Release Clipping Mask
        </button>
      )}

      {singleGroup && (
        <button
          type="button"
          className="secondary sm"
          style={{ width: "100%", marginTop: 6 }}
          data-testid="btn-isolate-group"
          onClick={() => A.enterIsolationMode(singleGroup.id)}
        >
          <Maximize2 size={13} /> Isolate Group (Double-Click)
        </button>
      )}

      {linkedPanel && <LinkedPanelProControls node={linkedPanel} />}
    </section>
  );
}

function LinkedPanelProControls({ node }: { node: LinkedPanelNode }) {
  const locked = node.locked;
  const clipShape: PanelClipShape = node.clipShape ?? "rect";
  const crop: NormRect = node.cropRect ?? { x: 0, y: 0, w: 1, h: 1 };

  const put = (next: LinkedPanelNode, label: string) => A.updateNode(next, label);

  const updateCrop = (patch: Partial<NormRect>) => {
    const x = Math.max(0, Math.min(0.95, patch.x ?? crop.x));
    const y = Math.max(0, Math.min(0.95, patch.y ?? crop.y));
    const w = Math.max(0.05, Math.min(1 - x, patch.w ?? crop.w));
    const h = Math.max(0.05, Math.min(1 - y, patch.h ?? crop.h));
    const nextRect: NormRect = {
      x: roundAway(x, 4),
      y: roundAway(y, 4),
      w: roundAway(w, 4),
      h: roundAway(h, 4),
    };
    const isFull = nextRect.x === 0 && nextRect.y === 0 && nextRect.w >= 0.999 && nextRect.h >= 0.999;
    const next: LinkedPanelNode = { ...node };
    if (isFull) delete next.cropRect;
    else next.cropRect = nextRect;
    put(next, "Crop linked panel");
  };

  return (
    <div className="stack" style={{ gap: 8, marginTop: 8 }} data-testid="linked-panel-pro-controls">
      <div>
        <h4 style={{ marginBottom: 5 }}>Clip Shape</h4>
        <div className="segment" role="group" aria-label="Panel clip shape" data-testid="panel-clip-shape-segment">
          {(
            [
              ["rect", "Rect"],
              ["circle", "Circle"],
              ["rounded_rect", "Rounded"],
            ] as const
          ).map(([shape, label]) => (
            <button
              key={shape}
              type="button"
              className={clipShape === shape ? "active" : ""}
              disabled={locked}
              onClick={() => {
                const next = { ...node };
                if (shape === "rect") {
                  delete next.clipShape;
                  delete next.clipRadiusMm;
                } else {
                  next.clipShape = shape;
                  if (shape === "rounded_rect" && !next.clipRadiusMm) next.clipRadiusMm = 3;
                }
                put(next, `Panel clip: ${label}`);
              }}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {clipShape === "rounded_rect" && (
        <ProNumInput
          label="Radius"
          unit="mm"
          value={node.clipRadiusMm ?? 3}
          min={0}
          max={mm3(Math.min(node.widthMm, node.heightMm) / 2)}
          step={0.5}
          disabled={locked}
          onCommit={(clipRadiusMm) => put({ ...node, clipRadiusMm: mm3(clipRadiusMm) }, "Panel corner radius")}
        />
      )}

      <div>
        <div className="row" style={{ marginBottom: 5 }}>
          <h4>Crop (0–1)</h4>
          {node.cropRect && (
            <button
              type="button"
              className="secondary xs"
              disabled={locked}
              onClick={() => {
                const next = { ...node };
                delete next.cropRect;
                put(next, "Reset panel crop");
              }}
            >
              Reset
            </button>
          )}
        </div>
        <div className="grid2">
          <ProNumInput label="X" value={crop.x} min={0} max={0.95} step={0.05} disabled={locked} onCommit={(x) => updateCrop({ x })} />
          <ProNumInput label="Y" value={crop.y} min={0} max={0.95} step={0.05} disabled={locked} onCommit={(y) => updateCrop({ y })} />
          <ProNumInput label="W" value={crop.w} min={0.05} max={1} step={0.05} disabled={locked} onCommit={(w) => updateCrop({ w })} />
          <ProNumInput label="H" value={crop.h} min={0.05} max={1} step={0.05} disabled={locked} onCommit={(h) => updateCrop({ h })} />
        </div>
      </div>

      <button
        type="button"
        className="primary sm"
        data-testid="btn-create-zoom-loupe"
        disabled={locked}
        onClick={() => A.createZoomLoupe(node.id, { x: 0.25, y: 0.25, w: 0.5, h: 0.5 })}
      >
        <ZoomIn size={13} /> Create Zoom Loupe Inset
      </button>

      {node.zoomSource && (
        <small className="mono muted" data-testid="zoom-loupe-badge">
          Zoom inset linked to {node.zoomSource.panelId}
        </small>
      )}
    </div>
  );
}

// ---------------- 7. Live Symbols & Parametric Repeats ----------------

export function SymbolsAndRepeatsSection({
  nodes,
  doc: docProp,
}: {
  nodes: SceneNode[];
  doc?: FigSmithDocV1;
}) {
  const liveDoc = useDoc().doc;
  const doc = docProp ?? liveDoc;

  const single = nodes.length === 1 ? nodes[0] : null;
  const singleGroup = single?.type === "group" ? single : null;
  const activeSymbol = singleGroup?.symbolRef ? doc.symbols?.[singleGroup.symbolRef] : undefined;
  const activeRepeat = singleGroup?.repeat;

  const [repeatKind, setRepeatKind] = useState<"radial" | "grid" | "path">(activeRepeat?.kind ?? "radial");
  const [radialCount, setRadialCount] = useState(activeRepeat?.kind === "radial" ? activeRepeat.count : 8);
  const [radialRadius, setRadialRadius] = useState(activeRepeat?.kind === "radial" ? activeRepeat.radiusMm : 18);
  const [radialRotate, setRadialRotate] = useState(activeRepeat?.kind === "radial" ? Boolean(activeRepeat.rotateItems) : true);
  const [gridRows, setGridRows] = useState(activeRepeat?.kind === "grid" ? activeRepeat.rows : 2);
  const [gridCols, setGridCols] = useState(activeRepeat?.kind === "grid" ? activeRepeat.cols : 3);
  const [gridGapX, setGridGapX] = useState(activeRepeat?.kind === "grid" ? activeRepeat.gapXMm : 4);
  const [gridGapY, setGridGapY] = useState(activeRepeat?.kind === "grid" ? activeRepeat.gapYMm : 4);
  const [pathRepeatId, setPathRepeatId] = useState<string>(activeRepeat?.kind === "path" ? activeRepeat.pathId : "");
  const [pathCount, setPathCount] = useState(activeRepeat?.kind === "path" ? activeRepeat.count : 6);
  const [pathAlignTangent, setPathAlignTangent] = useState(activeRepeat?.kind === "path" ? Boolean(activeRepeat.alignTangent) : true);

  useEffect(() => {
    if (!activeRepeat) return;
    setRepeatKind(activeRepeat.kind);
    if (activeRepeat.kind === "radial") {
      setRadialCount(activeRepeat.count);
      setRadialRadius(activeRepeat.radiusMm);
      setRadialRotate(Boolean(activeRepeat.rotateItems));
    } else if (activeRepeat.kind === "grid") {
      setGridRows(activeRepeat.rows);
      setGridCols(activeRepeat.cols);
      setGridGapX(activeRepeat.gapXMm);
      setGridGapY(activeRepeat.gapYMm);
    } else {
      setPathRepeatId(activeRepeat.pathId);
      setPathCount(activeRepeat.count);
      setPathAlignTangent(Boolean(activeRepeat.alignTangent));
    }
  }, [activeRepeat]);

  const pathOptions = useMemo<PickerOption<string>[]>(() => {
    const selectedSet = new Set(nodes.map((n) => n.id));
    return Object.values(doc.nodes)
      .filter((n) => (n.type === "vector_path" || n.type === "shape") && !selectedSet.has(n.id))
      .map((n) => ({ value: n.id, label: n.name || n.id }));
  }, [doc.nodes, nodes]);

  if (nodes.length === 0) return null;
  const locked = nodes.some((n) => n.locked);

  const buildSpec = (): RepeatSpec | null => {
    if (repeatKind === "radial") {
      return { kind: "radial", count: Math.max(2, Math.min(64, Math.round(radialCount))), radiusMm: mm3(Math.max(0, radialRadius)), rotateItems: radialRotate };
    }
    if (repeatKind === "grid") {
      return { kind: "grid", rows: Math.max(1, Math.min(32, Math.round(gridRows))), cols: Math.max(1, Math.min(32, Math.round(gridCols))), gapXMm: mm3(gridGapX), gapYMm: mm3(gridGapY) };
    }
    const pid = pathRepeatId || pathOptions[0]?.value;
    if (!pid) return null;
    return { kind: "path", pathId: pid, count: Math.max(2, Math.min(64, Math.round(pathCount))), alignTangent: pathAlignTangent };
  };

  const applyRepeat = () => {
    const spec = buildSpec();
    if (spec) A.applyRepeatToSelection(spec);
  };

  return (
    <section className="insp-section" data-testid="pro-symbols-repeats-section">
      <h3>Symbols &amp; Repeats</h3>

      {/* Symbol Controls */}
      <div className="stack" style={{ gap: 6, marginTop: 6, marginBottom: 10 }}>
        {singleGroup?.symbolRef ? (
          <div className="card" style={{ padding: "8px 10px" }} data-testid="symbol-instance-card">
            <div className="row" style={{ marginBottom: 6 }}>
              <span className="row" style={{ gap: 5, justifyContent: "flex-start" }}>
                <BookmarkCheck size={13} style={{ color: "var(--accent-text)" }} />
                <strong style={{ fontSize: 12 }}>{activeSymbol?.name ?? singleGroup.symbolRef}</strong>
              </span>
              <span className="tag accent">Live Symbol</span>
            </div>
            <button
              type="button"
              className="secondary sm"
              style={{ width: "100%" }}
              data-testid="btn-detach-symbol"
              disabled={locked}
              onClick={() => A.detachSelectedSymbol()}
            >
              <Unlink size={13} /> Detach Symbol Instance
            </button>
          </div>
        ) : (
          <button
            type="button"
            className="secondary sm"
            data-testid="btn-create-symbol"
            disabled={locked}
            onClick={() => A.createSymbolFromSelection()}
          >
            <Bookmark size={13} /> Create Live Symbol
          </button>
        )}
      </div>

      {/* Parametric Repeat Controls */}
      <div className="stack" style={{ gap: 7 }} data-testid="repeat-controls">
        <div className="row">
          <h4>Parametric Repeat</h4>
          {activeRepeat && (
            <button
              type="button"
              className="secondary xs"
              data-testid="btn-clear-repeat"
              disabled={locked}
              onClick={() => A.clearRepeatFromSelection()}
            >
              Clear Repeat
            </button>
          )}
        </div>

        <div className="segment" role="group" aria-label="Repeat mode">
          {(
            [
              ["radial", "Radial"],
              ["grid", "Grid"],
              ["path", "Along Path"],
            ] as const
          ).map(([kind, label]) => (
            <button
              key={kind}
              type="button"
              className={repeatKind === kind ? "active" : ""}
              data-testid={`repeat-kind-${kind}`}
              disabled={locked}
              onClick={() => setRepeatKind(kind)}
            >
              {label}
            </button>
          ))}
        </div>

        {repeatKind === "radial" && (
          <div className="stack" style={{ gap: 6 }}>
            <div className="grid2">
              <ProNumInput label="Count" value={radialCount} min={2} max={64} step={1} places={0} disabled={locked} onCommit={setRadialCount} />
              <ProNumInput label="Radius" unit="mm" value={radialRadius} min={0} max={500} step={1} disabled={locked} onCommit={setRadialRadius} />
            </div>
            <button
              type="button"
              className={`secondary xs ${radialRotate ? "active" : ""}`}
              disabled={locked}
              onClick={() => setRadialRotate((v) => !v)}
            >
              Rotate items around ring: {radialRotate ? "On" : "Off"}
            </button>
          </div>
        )}

        {repeatKind === "grid" && (
          <div className="grid2">
            <ProNumInput label="Rows" value={gridRows} min={1} max={32} step={1} places={0} disabled={locked} onCommit={setGridRows} />
            <ProNumInput label="Cols" value={gridCols} min={1} max={32} step={1} places={0} disabled={locked} onCommit={setGridCols} />
            <ProNumInput label="Gap X" unit="mm" value={gridGapX} min={-100} max={500} step={1} disabled={locked} onCommit={setGridGapX} />
            <ProNumInput label="Gap Y" unit="mm" value={gridGapY} min={-100} max={500} step={1} disabled={locked} onCommit={setGridGapY} />
          </div>
        )}

        {repeatKind === "path" && (
          <div className="stack" style={{ gap: 6 }}>
            <Picker
              ariaLabel="Repeat guide path"
              triggerTestId="repeat-path-picker"
              value={pathRepeatId || pathOptions[0]?.value || ""}
              options={pathOptions.length ? pathOptions : [{ value: "", label: "Draw a path first", disabled: true }]}
              disabled={locked || pathOptions.length === 0}
              onChange={setPathRepeatId}
            />
            <div className="row" style={{ gap: 6 }}>
              <div className="grow">
                <ProNumInput label="Count" value={pathCount} min={2} max={64} step={1} places={0} disabled={locked} onCommit={setPathCount} />
              </div>
              <button
                type="button"
                className={`secondary xs ${pathAlignTangent ? "active" : ""}`}
                disabled={locked}
                onClick={() => setPathAlignTangent((v) => !v)}
              >
                Tangent: {pathAlignTangent ? "On" : "Off"}
              </button>
            </div>
          </div>
        )}

        <button
          type="button"
          className="secondary sm"
          data-testid="btn-apply-repeat"
          disabled={locked || (repeatKind === "path" && pathOptions.length === 0)}
          onClick={applyRepeat}
        >
          <Repeat size={13} /> {activeRepeat ? "Update Repeat" : "Apply Repeat"}
        </button>
      </div>
    </section>
  );
}

/** Combined container for Inspector DesignTab wiring (keeps Inspector.tsx clean). */
export function ProInspectorSections({
  nodes,
  doc,
}: {
  nodes: SceneNode[];
  doc?: FigSmithDocV1;
}) {
  const liveDoc = useDoc().doc;
  const d = doc ?? liveDoc;
  if (nodes.length === 0) return null;
  const single = nodes.length === 1 ? nodes[0] : null;
  const paintNode = single && (single.type === "shape" || single.type === "vector_path") ? single : null;

  return (
    <div data-testid="pro-inspector-sections">
      <BlendModeSection nodes={nodes} />
      {paintNode && <RichPaintAndAppearanceSection node={paintNode} doc={d} />}
      <KeyObjectAlignSection nodes={nodes} />
      <VectorAndColorToolsSection nodes={nodes} doc={d} />
      <ClippingAndPanelProSection nodes={nodes} />
      <SymbolsAndRepeatsSection nodes={nodes} doc={d} />
    </div>
  );
}

// Keep unused icon imports cleanly referenced if needed in future expansions
void Boxes;
void Sparkles;
void docStore;
