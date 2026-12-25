// Illustrator-style Transform, Align & Distribute, Pathfinder, Stroke/Markers & Swatches panel.
// Styled strictly with FigSmith Editorial Terracotta & Warm Stone CSS variables.
import {
  AlignCenterHorizontal,
  AlignCenterVertical,
  AlignEndHorizontal,
  AlignEndVertical,
  AlignHorizontalSpaceAround,
  AlignStartHorizontal,
  AlignStartVertical,
  AlignVerticalSpaceAround,
  FlipHorizontal2,
  FlipVertical2,
  Layers,
  PackageCheck,
  PenTool,
  Pipette,
  RotateCcw,
  RotateCw,
  Scissors,
  Shapes,
} from "lucide-react";
import { useState } from "react";
import { Picker, type PickerOption } from "./Picker";
import { RichTooltip } from "./RichTooltip";
import type { PathLineCap, PathLineJoin, StrokeMarker } from "./VectorToolEngine";

export type AlignOperation =
  | "left"
  | "center-h"
  | "right"
  | "top"
  | "middle-v"
  | "bottom"
  | "dist-h"
  | "dist-v";

export type AlignReference = "selection" | "artboard";

export type PathfinderOperation = "unite" | "subtract" | "intersect" | "exclude";

export type DashPresetId = "solid" | "dashed" | "dotted" | "long-dash";

export interface DashPreset {
  id: DashPresetId;
  label: string;
  dash: number[];
}

export const DASH_PRESETS: readonly DashPreset[] = [
  { id: "solid", label: "Solid", dash: [] },
  { id: "dashed", label: "Dashed", dash: [4, 2.5] },
  { id: "dotted", label: "Dotted", dash: [1, 2] },
  { id: "long-dash", label: "Long Dash", dash: [8, 3] },
];

export const STROKE_MARKER_OPTIONS: ReadonlyArray<{ id: StrokeMarker; label: string; shortLabel: string }> = [
  { id: "none", label: "None", shortLabel: "None" },
  { id: "arrow", label: "Arrow", shortLabel: "Arrow" },
  { id: "tbar", label: "T-Bar Inhibition", shortLabel: "T-Bar" },
  { id: "circle", label: "Circle", shortLabel: "Circle" },
  { id: "diamond", label: "Diamond", shortLabel: "Diamond" },
];

export const EDITORIAL_SWATCHES: ReadonlyArray<{ hex: string; name: string }> = [
  { hex: "#DE7454", name: "Editorial Terracotta" },
  { hex: "#6794B8", name: "Steel Blue" },
  { hex: "#52A386", name: "Sage Moss" },
  { hex: "#D99B43", name: "Warm Ochre" },
  { hex: "#8B7ACC", name: "Muted Iris" },
  { hex: "#233044", name: "Editorial Ink" },
];

export const OKABE_ITO_SWATCHES: ReadonlyArray<{ hex: string; name: string }> = [
  { hex: "#0072B2", name: "Okabe-Ito Blue" },
  { hex: "#E69F00", name: "Okabe-Ito Orange" },
  { hex: "#009E73", name: "Okabe-Ito Bluish Green" },
  { hex: "#CC79A7", name: "Okabe-Ito Reddish Purple" },
  { hex: "#56B4E9", name: "Okabe-Ito Sky Blue" },
  { hex: "#D55E00", name: "Okabe-Ito Vermillion" },
];

export interface TransformInspectorProps {
  selectionCount: number;
  disabled?: boolean;
  canFlip?: boolean;
  canConvertToPath?: boolean;
  canPathfinder?: boolean;
  flipX?: boolean;
  flipY?: boolean;
  alignTo?: AlignReference;
  onAlignToChange?: (ref: AlignReference) => void;
  onFlipHorizontal?: () => void;
  onFlipVertical?: () => void;
  onRotateBy?: (deltaDeg: -90 | 90) => void;
  onAlign?: (op: AlignOperation, reference: AlignReference) => void;
  onPathfinder?: (op: PathfinderOperation) => void;
  onConvertToPath?: () => void;

  // Non-Uniform Scale & Shear (bounded to validate.ts limits with singularity guard)
  scaleX?: number;
  scaleY?: number;
  skewXDeg?: number;
  skewYDeg?: number;
  onChangeScaleX?: (v: number) => void;
  onChangeScaleY?: (v: number) => void;
  onChangeSkewX?: (deg: number) => void;
  onChangeSkewY?: (deg: number) => void;

  // Object / Expand & Embed
  showExpandEmbed?: boolean;
  canBreakApart?: boolean;
  breakApartKind?: "icon" | "primitive" | "compound_path" | "shape" | "group" | "linked_panel" | "mixed" | "none";
  breakApartLabel?: string;
  breakApartDisabledReason?: string | null;
  canFlattenBreakApart?: boolean;
  onBreakApart?: () => void;
  onBreakApartFlatten?: () => void;
  canEmbedPanel?: boolean;
  canEmbedVectors?: boolean;
  isAlreadyEmbedded?: boolean;
  onEmbedRaster?: () => void;
  onEmbedVectors?: () => void;

  // Stroke & style
  fill?: string | null;
  stroke?: string | null;
  strokePt?: number;
  dash?: readonly number[];
  lineCap?: PathLineCap;
  lineJoin?: PathLineJoin;
  markerStart?: StrokeMarker;
  markerEnd?: StrokeMarker;
  cornerRadiusMm?: number;
  maxCornerRadiusMm?: number;
  eyedropperActive?: boolean;
  onChangeFill?: (fill: string | null) => void;
  onChangeStroke?: (stroke: string | null) => void;
  onChangeStrokePt?: (pt: number) => void;
  onChangeDash?: (dash: number[], preset: DashPresetId) => void;
  onChangeLineCap?: (cap: PathLineCap) => void;
  onChangeLineJoin?: (join: PathLineJoin) => void;
  onChangeMarkerStart?: (marker: StrokeMarker) => void;
  onChangeMarkerEnd?: (marker: StrokeMarker) => void;
  onChangeCornerRadius?: (radiusMm: number) => void;
  onActivateEyedropper?: () => void;
}

export function detectDashPreset(dash?: readonly number[]): DashPresetId {
  if (!dash || dash.length === 0) return "solid";
  const first = dash[0] ?? 0;
  if (first <= 1.5) return "dotted";
  if (first >= 6.5) return "long-dash";
  return "dashed";
}

function PathfinderGlyph({ op }: { op: PathfinderOperation }) {
  switch (op) {
    case "unite":
      return (
        <svg width={16} height={16} viewBox="0 0 16 16" aria-hidden="true">
          <path
            d="M2.5 2.5h7v4h4v7h-7v-4h-4z"
            fill="var(--accent-soft)"
            stroke="currentColor"
            strokeWidth={1.3}
            strokeLinejoin="round"
          />
        </svg>
      );
    case "subtract":
      return (
        <svg width={16} height={16} viewBox="0 0 16 16" aria-hidden="true">
          <path
            d="M2.5 2.5h7v4h-3v3h-4z"
            fill="var(--accent-soft)"
            stroke="currentColor"
            strokeWidth={1.3}
            strokeLinejoin="round"
          />
          <rect
            x={6.5}
            y={6.5}
            width={7}
            height={7}
            fill="none"
            stroke="var(--muted)"
            strokeWidth={1.1}
            strokeDasharray="2 1.5"
          />
        </svg>
      );
    case "intersect":
      return (
        <svg width={16} height={16} viewBox="0 0 16 16" aria-hidden="true">
          <rect x={2.5} y={2.5} width={7} height={7} fill="none" stroke="var(--muted)" strokeWidth={1.1} />
          <rect x={6.5} y={6.5} width={7} height={7} fill="none" stroke="var(--muted)" strokeWidth={1.1} />
          <rect x={6.5} y={6.5} width={3} height={3} fill="var(--accent)" stroke="currentColor" strokeWidth={1} />
        </svg>
      );
    case "exclude":
      return (
        <svg width={16} height={16} viewBox="0 0 16 16" aria-hidden="true">
          <path
            d="M2.5 2.5h7v4h-3v3h-4z M9.5 6.5h4v7h-7v-4h3z"
            fill="var(--accent-soft)"
            stroke="currentColor"
            strokeWidth={1.25}
            strokeLinejoin="round"
          />
        </svg>
      );
  }
}

function DashGlyph({ dash }: { dash: readonly number[] }) {
  return (
    <svg width={24} height={6} viewBox="0 0 24 6" aria-hidden="true">
      <line
        x1={1}
        y1={3}
        x2={23}
        y2={3}
        stroke="currentColor"
        strokeWidth={1.6}
        strokeLinecap="round"
        strokeDasharray={dash.length ? dash.join(" ") : undefined}
      />
    </svg>
  );
}

const sectionStyle: React.CSSProperties = {
  background: "var(--panel)",
  borderBottom: "1px solid var(--rim)",
  padding: "12px 14px",
  color: "var(--text)",
};

const subHeadStyle: React.CSSProperties = {
  fontSize: 10,
  fontWeight: 600,
  letterSpacing: "1.1px",
  textTransform: "uppercase",
  color: "var(--muted)",
  margin: "0 0 6px 0",
};

const btnBase: React.CSSProperties = {
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: 5,
  padding: "5px 7px",
  borderRadius: 5,
  border: "1px solid var(--rim)",
  background: "var(--lift)",
  color: "var(--text)",
  fontSize: 11.5,
  fontWeight: 500,
  cursor: "pointer",
};

const btnActive: React.CSSProperties = {
  ...btnBase,
  border: "1px solid var(--accent)",
  background: "var(--accent-soft)",
  color: "var(--text)",
};

/** Parse a typed numeric draft. Blank or non-numeric text is null, never 0 (`Number("") === 0`). */
export function parseNumericDraft(raw: string): number | null {
  const trimmed = raw.trim();
  if (trimmed === "") return null;
  const n = Number(trimmed);
  return Number.isFinite(n) ? n : null;
}

/**
 * Scale / skew field that commits only what the user typed. Focus, Tab, blur, and Enter on an
 * untouched field do nothing, so the first node's value never overwrites a mixed selection.
 */
function TransformNumInput({
  label,
  title,
  ariaLabel,
  testId,
  value,
  places,
  step,
  min,
  max,
  unit,
  disabled,
  onCommit,
}: {
  label: string;
  title: string;
  ariaLabel: string;
  testId: string;
  value: number;
  places: number;
  step: number;
  min: number;
  max: number;
  unit: string;
  disabled: boolean;
  onCommit: (v: number) => void;
}) {
  // A canvas click changes the selection before this field blurs, so the draft keeps the
  // commit callback of the selection it was typed for.
  const [draft, setDraft] = useState<{ raw: string; onCommit: (v: number) => void } | null>(null);
  const commitDraft = () => {
    if (!draft) return;
    setDraft(null);
    const n = parseNumericDraft(draft.raw);
    if (n !== null) draft.onCommit(n);
  };
  return (
    <label className="field" title={title}>
      <span className="k">{label}</span>
      <input
        type="number"
        data-testid={testId}
        aria-label={ariaLabel}
        step={step}
        min={min}
        max={max}
        value={draft?.raw ?? String(Number(value.toFixed(places)))}
        disabled={disabled}
        onChange={(e) => setDraft({ raw: e.target.value, onCommit })}
        onBlur={commitDraft}
        onKeyDown={(e) => {
          e.stopPropagation();
          if (e.key === "Enter") commitDraft();
          if (e.key === "Escape") setDraft(null);
        }}
      />
      <span className="u">{unit}</span>
    </label>
  );
}

export interface TransformInspectorViewProps extends TransformInspectorProps {
  alignRef: AlignReference;
  onSelectAlignRef: (ref: AlignReference) => void;
  swatchTarget: "fill" | "stroke";
  onSelectSwatchTarget: (target: "fill" | "stroke") => void;
}

export function TransformInspector(props: TransformInspectorProps) {
  const [localAlignTo, setLocalAlignTo] = useState<AlignReference>("selection");
  const [swatchTarget, setSwatchTarget] = useState<"fill" | "stroke">("fill");

  const alignRef = props.alignTo ?? localAlignTo;
  const onSelectAlignRef = (next: AlignReference) => {
    setLocalAlignTo(next);
    props.onAlignToChange?.(next);
  };

  return (
    <TransformInspectorView
      {...props}
      alignRef={alignRef}
      onSelectAlignRef={onSelectAlignRef}
      swatchTarget={swatchTarget}
      onSelectSwatchTarget={setSwatchTarget}
    />
  );
}

export function TransformInspectorView({
  selectionCount,
  disabled = false,
  canFlip = true,
  canConvertToPath = true,
  canPathfinder,
  flipX = false,
  flipY = false,
  alignRef,
  onSelectAlignRef,
  swatchTarget,
  onSelectSwatchTarget,
  onFlipHorizontal,
  onFlipVertical,
  onRotateBy,
  onAlign,
  onPathfinder,
  onConvertToPath,
  scaleX = 1,
  scaleY = 1,
  skewXDeg = 0,
  skewYDeg = 0,
  onChangeScaleX,
  onChangeScaleY,
  onChangeSkewX,
  onChangeSkewY,
  showExpandEmbed = false,
  canBreakApart = false,
  breakApartKind = "none",
  breakApartLabel,
  breakApartDisabledReason = null,
  canFlattenBreakApart = false,
  onBreakApart,
  onBreakApartFlatten,
  canEmbedPanel = false,
  canEmbedVectors = false,
  isAlreadyEmbedded = false,
  onEmbedRaster,
  onEmbedVectors,
  fill = null,
  stroke = "#233044",
  strokePt = 1.25,
  dash,
  lineCap = "round",
  lineJoin = "round",
  markerStart = "none",
  markerEnd = "none",
  cornerRadiusMm = 0,
  maxCornerRadiusMm = 20,
  eyedropperActive = false,
  onChangeFill,
  onChangeStroke,
  onChangeStrokePt,
  onChangeDash,
  onChangeLineCap,
  onChangeLineJoin,
  onChangeMarkerStart,
  onChangeMarkerEnd,
  onChangeCornerRadius,
  onActivateEyedropper,
}: TransformInspectorViewProps) {
  const setAlignRef = onSelectAlignRef;
  const setSwatchTarget = onSelectSwatchTarget;

  const hasSelection = selectionCount > 0 && !disabled;
  const canEditDash = hasSelection && Boolean(onChangeDash);
  const canEditStrokePt = hasSelection && Boolean(onChangeStrokePt);
  const canEditLineCap = hasSelection && Boolean(onChangeLineCap);
  const canEditLineJoin = hasSelection && Boolean(onChangeLineJoin);
  const canEditMarkerStart = hasSelection && Boolean(onChangeMarkerStart);
  const canEditMarkerEnd = hasSelection && Boolean(onChangeMarkerEnd);
  const canEditCornerRadius = hasSelection && Boolean(onChangeCornerRadius);
  const canEditScaleSkew = hasSelection && Boolean(onChangeScaleX || onChangeScaleY || onChangeSkewX || onChangeSkewY);
  const canEditActiveSwatch = hasSelection && Boolean(swatchTarget === "fill" ? onChangeFill : onChangeStroke);

  const markerPickerOptions: PickerOption<StrokeMarker>[] = STROKE_MARKER_OPTIONS.map((m) => ({
    value: m.id,
    label: m.label,
  }));

  const isValidSkewPair = (sxDeg: number, syDeg: number): boolean => {
    if (!Number.isFinite(sxDeg) || !Number.isFinite(syDeg)) return false;
    if (sxDeg < -80 || sxDeg > 80 || syDeg < -80 || syDeg > 80) return false;
    const prod = Math.tan((sxDeg * Math.PI) / 180) * Math.tan((syDeg * Math.PI) / 180);
    return 1 - prod > 0.055;
  };

  const commitScale = (n: number, cb?: (v: number) => void) => {
    cb?.(Math.max(0.01, Math.min(1000, Math.round(n * 1000) / 1000)));
  };

  const commitSkew = (axis: "x" | "y", n: number) => {
    const clamped = Math.max(-80, Math.min(80, Math.round(n * 100) / 100));
    if (axis === "x") {
      if (!isValidSkewPair(clamped, skewYDeg)) return;
      onChangeSkewX?.(clamped);
    } else {
      if (!isValidSkewPair(skewXDeg, clamped)) return;
      onChangeSkewY?.(clamped);
    }
  };
  const pathfinderEnabled = !disabled && (canPathfinder ?? selectionCount >= 2);
  const distributeEnabled = !disabled && (alignRef === "artboard" ? selectionCount >= 1 : selectionCount >= 3);
  const alignEnabled = !disabled && (alignRef === "artboard" ? selectionCount >= 1 : selectionCount >= 2);
  const activeDashPreset = detectDashPreset(dash);
  const activeSwatchHex = swatchTarget === "fill" ? fill : stroke;

  const applySwatch = (hex: string | null) => {
    if (swatchTarget === "fill") onChangeFill?.(hex);
    else onChangeStroke?.(hex);
  };

  const alignButtons: ReadonlyArray<{
    op: AlignOperation;
    tipId: string;
    label: string;
    Icon: typeof AlignStartVertical;
    isDistribute?: boolean;
  }> = [
    { op: "left", tipId: "align-left", label: "Align Left", Icon: AlignStartVertical },
    { op: "center-h", tipId: "align-center-x", label: "Align Horizontal Center", Icon: AlignCenterVertical },
    { op: "right", tipId: "align-right", label: "Align Right", Icon: AlignEndVertical },
    { op: "dist-h", tipId: "distribute-h", label: "Distribute Horizontally", Icon: AlignHorizontalSpaceAround, isDistribute: true },
    { op: "top", tipId: "align-top", label: "Align Top", Icon: AlignStartHorizontal },
    { op: "middle-v", tipId: "align-center-y", label: "Align Vertical Middle", Icon: AlignCenterHorizontal },
    { op: "bottom", tipId: "align-bottom", label: "Align Bottom", Icon: AlignEndHorizontal },
    { op: "dist-v", tipId: "distribute-v", label: "Distribute Vertically", Icon: AlignVerticalSpaceAround, isDistribute: true },
  ];

  const pathfinderButtons: ReadonlyArray<{ op: PathfinderOperation; tipId: string; label: string; tip: string }> = [
    { op: "unite", tipId: "pathfinder-unite", label: "Unite", tip: "Pathfinder Unite: merge selected shapes into one outline" },
    { op: "subtract", tipId: "pathfinder-subtract", label: "Subtract", tip: "Pathfinder Subtract: cut front shape from back shape" },
    { op: "intersect", tipId: "pathfinder-intersect", label: "Intersect", tip: "Pathfinder Intersect: keep only overlapping region" },
    { op: "exclude", tipId: "pathfinder-exclude", label: "Exclude", tip: "Pathfinder Exclude: punch out overlapping region" },
  ];

  return (
    <div data-testid="transform-inspector" style={{ background: "var(--panel)", color: "var(--text)" }}>
      {/* 1. Quick Transform: Flip H / Flip V / Rotate -90 / +90 */}
      <section style={sectionStyle} data-testid="transform-quick-actions">
        <h4 style={subHeadStyle}>Quick Transform</h4>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 6 }}>
          <RichTooltip id="flip-h" placement="top">
            <button
              type="button"
              disabled={!hasSelection || !canFlip}
              data-testid="btn-flip-h"
              aria-label="Flip Horizontal"
              style={flipX ? btnActive : btnBase}
              onClick={() => onFlipHorizontal?.()}
            >
              <FlipHorizontal2 size={14} />
            </button>
          </RichTooltip>
          <RichTooltip id="flip-v" placement="top">
            <button
              type="button"
              disabled={!hasSelection || !canFlip}
              data-testid="btn-flip-v"
              aria-label="Flip Vertical"
              style={flipY ? btnActive : btnBase}
              onClick={() => onFlipVertical?.()}
            >
              <FlipVertical2 size={14} />
            </button>
          </RichTooltip>
          <button
            type="button"
            disabled={!hasSelection}
            data-testid="btn-rotate-ccw"
            title="Rotate −90° (Counter-Clockwise)"
            aria-label="Rotate -90 degrees"
            style={btnBase}
            onClick={() => onRotateBy?.(-90)}
          >
            <RotateCcw size={14} />
            <span style={{ fontSize: 10.5 }}>−90°</span>
          </button>
          <button
            type="button"
            disabled={!hasSelection}
            data-testid="btn-rotate-cw"
            title="Rotate +90° (Clockwise)"
            aria-label="Rotate +90 degrees"
            style={btnBase}
            onClick={() => onRotateBy?.(90)}
          >
            <RotateCw size={14} />
            <span style={{ fontSize: 10.5 }}>+90°</span>
          </button>
        </div>

        {/* Non-Uniform Scale & Shear (validate.ts bounds + singularity guard) */}
        {canEditScaleSkew && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 6, marginTop: 8 }} data-testid="non-uniform-scale-skew">
            <TransformNumInput
              label="Scale X"
              title="Horizontal Scale Factor (0.01 – 1000)"
              ariaLabel="Scale X"
              testId="input-scale-x"
              value={scaleX}
              places={3}
              step={0.05}
              min={0.01}
              max={1000}
              unit="×"
              disabled={!hasSelection || !onChangeScaleX}
              onCommit={(n) => commitScale(n, onChangeScaleX)}
            />
            <TransformNumInput
              label="Scale Y"
              title="Vertical Scale Factor (0.01 – 1000)"
              ariaLabel="Scale Y"
              testId="input-scale-y"
              value={scaleY}
              places={3}
              step={0.05}
              min={0.01}
              max={1000}
              unit="×"
              disabled={!hasSelection || !onChangeScaleY}
              onCommit={(n) => commitScale(n, onChangeScaleY)}
            />
            <TransformNumInput
              label="Skew X"
              title="Horizontal Shear / Skew (−80° to 80°)"
              ariaLabel="Skew X degrees"
              testId="input-skew-x"
              value={skewXDeg}
              places={2}
              step={1}
              min={-80}
              max={80}
              unit="°"
              disabled={!hasSelection || !onChangeSkewX}
              onCommit={(n) => commitSkew("x", n)}
            />
            <TransformNumInput
              label="Skew Y"
              title="Vertical Shear / Skew (−80° to 80°)"
              ariaLabel="Skew Y degrees"
              testId="input-skew-y"
              value={skewYDeg}
              places={2}
              step={1}
              min={-80}
              max={80}
              unit="°"
              disabled={!hasSelection || !onChangeSkewY}
              onCommit={(n) => commitSkew("y", n)}
            />
          </div>
        )}
      </section>

      {/* 2. Align & Distribute (8-button compact grid + Selection/Artboard toggle) */}
      <section style={sectionStyle} data-testid="transform-align-section">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
          <h4 style={{ ...subHeadStyle, margin: 0 }}>Align &amp; Distribute</h4>
          <div role="group" aria-label="Align reference" style={{ display: "inline-flex", gap: 4 }}>
            <button
              type="button"
              data-testid="align-to-selection"
              aria-pressed={alignRef === "selection"}
              title="Align relative to selection bounds"
              style={{
                ...(alignRef === "selection" ? btnActive : btnBase),
                padding: "2px 7px",
                fontSize: 10.5,
              }}
              onClick={() => setAlignRef("selection")}
            >
              Selection
            </button>
            <button
              type="button"
              data-testid="align-to-artboard"
              aria-pressed={alignRef === "artboard"}
              title="Align relative to artboard bounds"
              style={{
                ...(alignRef === "artboard" ? btnActive : btnBase),
                padding: "2px 7px",
                fontSize: 10.5,
              }}
              onClick={() => setAlignRef("artboard")}
            >
              Artboard
            </button>
          </div>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 5 }}>
          {alignButtons.map(({ op, tipId, label, Icon, isDistribute }) => (
            <RichTooltip key={op} id={tipId} placement="top">
              <button
                type="button"
                data-testid={`align-btn-${op}`}
                disabled={isDistribute ? !distributeEnabled : !alignEnabled}
                aria-label={label}
                style={btnBase}
                onClick={() => onAlign?.(op, alignRef)}
              >
                <Icon size={14} />
              </button>
            </RichTooltip>
          ))}
        </div>
      </section>

      {/* 3. Object / Expand & Embed (icons, bio primitives, groups, compound paths, linked panels) */}
      {showExpandEmbed && (
        <section style={sectionStyle} data-testid="transform-expand-embed-section">
          <h4 style={subHeadStyle}>Object · Expand &amp; Embed</h4>
          <div style={{ display: "flex", gap: 6 }}>
            <RichTooltip
              id="break-apart"
              placement="top"
              disabledReason={!canBreakApart ? (breakApartDisabledReason ?? undefined) : undefined}
            >
              <button
                type="button"
                data-testid="btn-break-apart"
                disabled={!canBreakApart || disabled}
                aria-label={breakApartLabel ?? "Break Apart / Expand"}
                style={{ ...btnBase, flex: 1, justifyContent: "space-between", padding: "6px 8px" }}
                onClick={() => onBreakApart?.()}
              >
                <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                  <Scissors size={13} />
                  <span>{breakApartKind === "compound_path" ? "Release Compound Path" : "Break Apart / Expand"}</span>
                </span>
                <kbd
                  style={{
                    fontSize: 10,
                    fontFamily: "var(--mono)",
                    color: "var(--muted)",
                    background: "var(--panel)",
                    border: "1px solid var(--rim)",
                    borderRadius: 4,
                    padding: "1px 4px",
                  }}
                >
                  ⌘⇧B
                </kbd>
              </button>
            </RichTooltip>
            {canFlattenBreakApart && onBreakApartFlatten && (
              <RichTooltip id="break-apart" placement="top" disabledReason={!canBreakApart ? (breakApartDisabledReason ?? undefined) : undefined}>
                <button
                  type="button"
                  data-testid="btn-break-apart-flatten"
                  disabled={!canBreakApart || disabled}
                  aria-label="Break Apart and Flatten directly to sibling paths"
                  title="Expand & ungroup directly into sibling paths"
                  style={{ ...btnBase, padding: "6px 8px" }}
                  onClick={() => onBreakApartFlatten()}
                >
                  <Layers size={13} />
                  <span>Flatten</span>
                </button>
              </RichTooltip>
            )}
          </div>

          {canEmbedPanel && (
            <div style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 8 }}>
              <RichTooltip id="embed-panel" placement="top">
                <button
                  type="button"
                  data-testid="btn-embed-image"
                  disabled={disabled}
                  style={{ ...btnBase, width: "100%" }}
                  onClick={() => onEmbedRaster?.()}
                >
                  <PackageCheck size={13} />
                  <span>{isAlreadyEmbedded ? "Re-Embed Image (.figsmith)" : "Embed Image"}</span>
                </button>
              </RichTooltip>
              {canEmbedVectors && (
                <RichTooltip id="embed-vectors" placement="top">
                  <button
                    type="button"
                    data-testid="btn-embed-vectors"
                    disabled={disabled}
                    style={{ ...btnActive, width: "100%" }}
                    onClick={() => onEmbedVectors?.()}
                  >
                    <Shapes size={13} />
                    <span>Embed as Editable Vectors</span>
                  </button>
                </RichTooltip>
              )}
            </div>
          )}
        </section>
      )}

      {/* 4. Pathfinder (4-button visual row) + Convert Shape to Editable Bézier Path */}
      <section style={sectionStyle} data-testid="transform-pathfinder-section">
        <h4 style={subHeadStyle}>Pathfinder</h4>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 5 }}>
          {pathfinderButtons.map(({ op, tipId, label }) => (
            <RichTooltip key={op} id={tipId} placement="top" disabledReason={!pathfinderEnabled ? "Select 2+ shapes or paths" : undefined}>
              <button
                type="button"
                data-testid={`pathfinder-${op}`}
                disabled={!pathfinderEnabled}
                aria-label={label}
                style={{ ...btnBase, flexDirection: "column", gap: 3, padding: "6px 4px", width: "100%" }}
                onClick={() => onPathfinder?.(op)}
              >
                <PathfinderGlyph op={op} />
                <span style={{ fontSize: 10, color: "var(--muted)" }}>{label}</span>
              </button>
            </RichTooltip>
          ))}
        </div>
        <button
          type="button"
          data-testid="btn-convert-to-path"
          disabled={!hasSelection || !canConvertToPath}
          title="Convert selected shape into an editable cubic Bézier vector path"
          style={{ ...btnBase, width: "100%", marginTop: 8 }}
          onClick={() => onConvertToPath?.()}
        >
          <PenTool size={13} />
          <span>Convert Shape to Editable Bézier Path</span>
        </button>
      </section>

      {/* 4. Stroke & Style Controls */}
      <section style={sectionStyle} data-testid="transform-stroke-section">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
          <h4 style={{ ...subHeadStyle, margin: 0 }}>Stroke &amp; Style</h4>
          <span style={{ fontSize: 10.5, color: "var(--muted)", fontFamily: "var(--mono)" }}>
            {strokePt.toFixed(2)} pt
          </span>
        </div>

        {/* Stroke Dash Presets */}
        <div
          role="group"
          aria-label="Stroke dash presets"
          style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 4 }}
        >
          {DASH_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              data-testid={`dash-preset-${preset.id}`}
              aria-pressed={activeDashPreset === preset.id}
              disabled={!canEditDash}
              title={`Stroke: ${preset.label}`}
              style={{
                ...(activeDashPreset === preset.id ? btnActive : btnBase),
                flexDirection: "column",
                gap: 3,
                padding: "5px 4px",
              }}
              onClick={() => onChangeDash?.([...preset.dash], preset.id)}
            >
              <DashGlyph dash={preset.dash} />
              <span style={{ fontSize: 9.5, color: "var(--muted)" }}>{preset.label}</span>
            </button>
          ))}
        </div>

        {/* Stroke Weight Slider */}
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8 }}>
          <span style={{ fontSize: 11, color: "var(--muted)", minWidth: 44 }}>Weight</span>
          <input
            type="range"
            aria-label="Stroke width pt"
            data-testid="stroke-pt-slider"
            min={0.25}
            max={8}
            step={0.25}
            value={strokePt}
            disabled={!canEditStrokePt}
            style={{ flex: 1, accentColor: "var(--accent)" }}
            onChange={(e) => onChangeStrokePt?.(Number(e.target.value))}
          />
          <span style={{ fontSize: 11, fontFamily: "var(--mono)", color: "var(--text)", minWidth: 38, textAlign: "right" }}>
            {strokePt.toFixed(2)}pt
          </span>
        </div>

        {/* Line Cap & Line Join */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 8 }}>
          <div>
            <span style={{ ...subHeadStyle, display: "block", marginBottom: 4 }}>Cap</span>
            <div role="group" aria-label="Line cap" style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 3 }}>
              {(["butt", "round", "square"] as const).map((cap) => (
                <button
                  key={cap}
                  type="button"
                  data-testid={`line-cap-${cap}`}
                  aria-pressed={lineCap === cap}
                  disabled={!canEditLineCap}
                  title={`Line cap: ${cap}`}
                  style={{ ...(lineCap === cap ? btnActive : btnBase), padding: "4px 2px", fontSize: 10 }}
                  onClick={() => onChangeLineCap?.(cap)}
                >
                  {cap[0].toUpperCase() + cap.slice(1)}
                </button>
              ))}
            </div>
          </div>
          <div>
            <span style={{ ...subHeadStyle, display: "block", marginBottom: 4 }}>Join</span>
            <div role="group" aria-label="Line join" style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 3 }}>
              {(["miter", "round", "bevel"] as const).map((join) => (
                <button
                  key={join}
                  type="button"
                  data-testid={`line-join-${join}`}
                  aria-pressed={lineJoin === join}
                  disabled={!canEditLineJoin}
                  title={`Line join: ${join}`}
                  style={{ ...(lineJoin === join ? btnActive : btnBase), padding: "4px 2px", fontSize: 10 }}
                  onClick={() => onChangeLineJoin?.(join)}
                >
                  {join[0].toUpperCase() + join.slice(1)}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Start & End Markers (accessible Picker, zero native <select>) */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginTop: 8 }}>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <span style={subHeadStyle}>Start Marker</span>
            <Picker
              ariaLabel="Start marker"
              triggerTestId="marker-start-select"
              value={markerStart}
              options={markerPickerOptions}
              disabled={!canEditMarkerStart}
              onChange={(m) => onChangeMarkerStart?.(m)}
            />
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <span style={subHeadStyle}>End Marker</span>
            <Picker
              ariaLabel="End marker"
              triggerTestId="marker-end-select"
              value={markerEnd}
              options={markerPickerOptions}
              disabled={!canEditMarkerEnd}
              onChange={(m) => onChangeMarkerEnd?.(m)}
            />
          </div>
        </div>

        {/* Corner Radius Slider (0-20 mm) */}
        <div style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 10 }}>
          <span style={{ fontSize: 11, color: "var(--muted)", minWidth: 44 }}>Corner</span>
          <input
            type="range"
            aria-label="Corner radius mm"
            data-testid="corner-radius-slider"
            min={0}
            max={maxCornerRadiusMm}
            step={0.25}
            value={cornerRadiusMm}
            disabled={!canEditCornerRadius}
            style={{ flex: 1, accentColor: "var(--accent)" }}
            onChange={(e) => onChangeCornerRadius?.(Number(e.target.value))}
          />
          <span
            data-testid="corner-radius-readout"
            style={{ fontSize: 11, fontFamily: "var(--mono)", color: "var(--text)", minWidth: 44, textAlign: "right" }}
          >
            {cornerRadiusMm.toFixed(1)}mm
          </span>
        </div>
      </section>

      {/* 5. Eyedropper + Editorial & Okabe-Ito Swatch Palette */}
      <section style={{ ...sectionStyle, borderBottom: "none" }} data-testid="transform-swatches-section">
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 8 }}>
          <h4 style={{ ...subHeadStyle, margin: 0 }}>Swatches</h4>
          <div style={{ display: "inline-flex", gap: 4 }}>
            <button
              type="button"
              data-testid="swatch-target-fill"
              aria-pressed={swatchTarget === "fill"}
              style={{ ...(swatchTarget === "fill" ? btnActive : btnBase), padding: "2px 7px", fontSize: 10.5 }}
              onClick={() => setSwatchTarget("fill")}
            >
              Fill
            </button>
            <button
              type="button"
              data-testid="swatch-target-stroke"
              aria-pressed={swatchTarget === "stroke"}
              style={{ ...(swatchTarget === "stroke" ? btnActive : btnBase), padding: "2px 7px", fontSize: 10.5 }}
              onClick={() => setSwatchTarget("stroke")}
            >
              Stroke
            </button>
            <button
              type="button"
              data-testid="btn-eyedropper"
              aria-pressed={eyedropperActive}
              title="Eyedropper (I) — sample fill, stroke, opacity & typography"
              aria-label="Eyedropper"
              style={{ ...(eyedropperActive ? btnActive : btnBase), padding: "3px 6px" }}
              onClick={() => onActivateEyedropper?.()}
            >
              <Pipette size={13} />
            </button>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
          <span style={{ fontSize: 10.5, color: "var(--muted)" }}>Editorial</span>
          <button
            type="button"
            data-testid="swatch-none"
            disabled={!canEditActiveSwatch}
            title={`Clear ${swatchTarget}`}
            style={{ ...(activeSwatchHex === null ? btnActive : btnBase), padding: "1px 6px", fontSize: 10 }}
            onClick={() => applySwatch(null)}
          >
            None
          </button>
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 6, marginBottom: 10 }}>
          {EDITORIAL_SWATCHES.map((sw) => {
            const isActive = activeSwatchHex?.toUpperCase() === sw.hex.toUpperCase();
            return (
              <button
                key={sw.hex}
                type="button"
                data-testid={`swatch-editorial-${sw.hex.slice(1)}`}
                disabled={!canEditActiveSwatch}
                title={`${sw.name} (${sw.hex})`}
                aria-label={`${sw.name} ${sw.hex}`}
                style={{
                  height: 22,
                  borderRadius: 4,
                  background: sw.hex,
                  border: isActive ? "2px solid var(--accent)" : "1px solid var(--rim)",
                  cursor: canEditActiveSwatch ? "pointer" : "default",
                  padding: 0,
                }}
                onClick={() => applySwatch(sw.hex)}
              />
            );
          })}
        </div>

        <div style={{ fontSize: 10.5, color: "var(--muted)", marginBottom: 6 }}>Okabe-Ito (CVD-Safe)</div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: 6 }}>
          {OKABE_ITO_SWATCHES.map((sw) => {
            const isActive = activeSwatchHex?.toUpperCase() === sw.hex.toUpperCase();
            return (
              <button
                key={sw.hex}
                type="button"
                data-testid={`swatch-okabe-${sw.hex.slice(1)}`}
                disabled={!canEditActiveSwatch}
                title={`${sw.name} (${sw.hex})`}
                aria-label={`${sw.name} ${sw.hex}`}
                style={{
                  height: 22,
                  borderRadius: 4,
                  background: sw.hex,
                  border: isActive ? "2px solid var(--accent)" : "1px solid var(--rim)",
                  cursor: canEditActiveSwatch ? "pointer" : "default",
                  padding: 0,
                }}
                onClick={() => applySwatch(sw.hex)}
              />
            );
          })}
        </div>
      </section>
    </div>
  );
}
