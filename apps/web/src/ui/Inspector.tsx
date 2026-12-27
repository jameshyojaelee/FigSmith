// Design-first 320 px Right Inspector (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §3).
// Sticky 3-tab bar: Design | Canvas | Layers.
// Zero Reviewer #2, Credits, or promotional bloat here (those live in ReviewerSheet).
import {
  AlignCenter,
  AlignCenterHorizontal,
  AlignCenterVertical,
  AlignEndHorizontal,
  AlignEndVertical,
  AlignHorizontalSpaceAround,
  AlignLeft,
  AlignRight,
  AlignStartHorizontal,
  AlignStartVertical,
  AlignVerticalSpaceAround,
  ArrowDown,
  ArrowDownToLine,
  ArrowUp,
  ArrowUpToLine,
  Atom,
  BarChart3,
  Bold,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Dna,
  Eye,
  EyeOff,
  FlipHorizontal2,
  FlipVertical2,
  Folder,
  Grid3x3,
  Group,
  Image,
  Italic,
  LayoutGrid,
  Link2,
  Lock,
  MoveUpRight,
  RotateCcw,
  Shapes,
  Type,
  Ungroup,
  Unlink2,
  Unlock,
  Waves,
} from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import {
  arrowHead,
  barHead,
  circle,
  diamondHead,
  necessaryBarHead,
  openTriangleHead,
  PLATE_GRID,
  polyline,
  wellLabel,
  type LocalPath,
} from "../bio/primitives";
import { assets } from "../bridge/assets";
import { iconById, iconSvgUrl } from "../catalog/catalog";
import { hexToOklab, oklabToHex } from "../color/color";
import { canEmbedSelection, describeBreakApart, isEmbeddedLinkedPanel } from "../scene/breakApart";
import { OKABE_ITO_DATA_PALETTE, parseDataPlotCsvTsv } from "../render/displayList";
import { mm3, roundAway } from "../scene/canonical";
import { hasPose, localBox, minScale, parentMap, worldBounds, worldMatrix } from "../scene/geometry";
import { JOURNAL_SPECS, PALETTE_LABEL, PALETTES, PRESET_LABEL } from "../scene/registry";
import type {
  ConnectorKind,
  ConnectorNode,
  DataBoundPlotNode,
  DataPlotKind,
  Hex,
  IconNode,
  Id,
  LabwareKind,
  MicroplateNode,
  Paint,
  Palette,
  ParametricDnaNode,
  ParametricMembraneNode,
  PlateFormat,
  Preset,
  SceneNode,
  ShapeNode,
  StrokeDash,
  TextNode,
  VectorPathNode,
  Well,
} from "../scene/types";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio, type InspectorTab, type Proof } from "../state/studio";
import { PathPreview } from "./PathPreview";
import { Picker, type PickerOption } from "./Picker";
import { formatJournalBadge } from "./PlateBuilderDialog";
import { ProInspectorSections, RichTypographyProControls } from "./ProInspectorSections";
import { LicenseTag } from "./ReviewerSheet";
import { TransformInspector, type AlignReference } from "./TransformInspector";

export { useReport, useReportState } from "./ReviewerSheet";

// ---------------- Shared Controls ----------------
function ToggleSwitch({
  label,
  checked,
  onChange,
  disabled = false,
  testId,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
  testId?: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      data-testid={testId}
      className="toggle-switch"
      onClick={() => onChange(!checked)}
    >
      <span>{label}</span>
      <span className="switch-track">
        <i />
      </span>
    </button>
  );
}

export function NumField({
  label,
  value,
  unit,
  onCommit,
  step = 0.1,
  min,
  max,
  disabled,
  places = 2,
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
    onCommit(roundAway(v, Math.max(places, 3)));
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
      {unit && <span className="u">{unit}</span>}
    </label>
  );
}

function RangeRow({
  label,
  value,
  min,
  max,
  step,
  unit,
  onChange,
  disabled = false,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  onChange: (v: number, commit: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="range-row">
      <span className="range-label">{label}</span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        aria-label={label}
        onChange={(e) => onChange(Number(e.target.value), false)}
        onPointerUp={(e) => onChange(Number((e.target as HTMLInputElement).value), true)}
        onKeyUp={(e) => onChange(Number((e.target as HTMLInputElement).value), true)}
      />
      <output className="mono">
        {value.toFixed(step < 0.01 ? 3 : step < 1 ? 1 : 0)}
        {unit}
      </output>
    </div>
  );
}

// ---------------- Main 320 px Inspector Shell ----------------
export function Inspector({ bodyRef }: { bodyRef?: React.RefObject<HTMLDivElement | null> }) {
  const tab = useStudio((s) => s.inspectorTab);
  const d = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const nodes = selection.map((id) => d.nodes[id]).filter(Boolean) as SceneNode[];

  const tabs: { id: InspectorTab; label: string }[] = [
    { id: "design", label: "Design" },
    { id: "canvas", label: "Canvas" },
    { id: "layers", label: "Layers" },
  ];

  return (
    <aside className="dock right inspector" aria-label="Inspector" data-testid="inspector">
      <div className="tabs sticky-tabs" role="tablist" aria-label="Inspector tabs">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            className={tab === t.id ? "active" : ""}
            data-testid={`inspector-tab-${t.id}`}
            onClick={() => studio.set({ inspectorTab: t.id })}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div ref={bodyRef} className="dock-body scroll">
        {tab === "design" && <DesignTab nodes={nodes} />}
        {tab === "canvas" && <CanvasTab />}
        {tab === "layers" && <LayersTab />}
      </div>
    </aside>
  );
}

// =========================================================================================
// TAB 1: DESIGN (Contextual to selection)
// =========================================================================================
function DesignTab({ nodes }: { nodes: SceneNode[] }) {
  const tool = useStudio((s) => s.tool);
  const [alignTo, setAlignTo] = useState<AlignReference>("selection");

  if (nodes.length === 0) {
    return (
      <section className="insp-section">
        <h3>Selection</h3>
        <small>Select any object, connector, membrane, or label on the artboard to edit its design properties.</small>
        <button
          type="button"
          className="secondary"
          style={{ width: "100%", marginTop: 10 }}
          onClick={() => studio.set({ inspectorTab: "canvas" })}
        >
          Open Canvas settings
        </button>
      </section>
    );
  }

  const single = nodes.length === 1 ? nodes[0] : null;
  const hasPosed = nodes.some(hasPose);
  const posed = nodes.filter(hasPose);
  const locked = nodes.some((n) => n.locked);
  const canFlip = posed.length > 0 && posed.every((n) => n.type !== "text");
  const canConvertToPath = nodes.some((n) => n.type === "shape" && !n.locked);
  const canPathfinder =
    nodes.filter((n) => !n.locked && (n.type === "shape" || n.type === "vector_path")).length >= 2;
  const nodeIds = nodes.map((n) => n.id);
  const breakCap = describeBreakApart(docStore.doc, nodeIds);
  const embedCap = canEmbedSelection(docStore.doc, nodeIds);
  const showExpandEmbed =
    breakCap.canBreakApart ||
    embedCap.canEmbed ||
    nodes.some(
      (n) =>
        n.type === "icon" ||
        n.type === "parametric_membrane" ||
        n.type === "parametric_dna" ||
        n.type === "microplate" ||
        n.type === "labware" ||
        n.type === "data_plot" ||
        (n.type === "group" && n.panel === null) ||
        n.type === "linked_panel",
    );
  const canFlattenBreakApart =
    breakCap.canBreakApart &&
    (breakCap.kind === "icon" ||
      breakCap.kind === "primitive" ||
      breakCap.kind === "group" ||
      breakCap.kind === "linked_panel" ||
      breakCap.kind === "mixed");
  const isAlreadyEmbedded =
    embedCap.linkedPanelIds.length > 0 &&
    embedCap.alreadyEmbeddedIds.length === embedCap.linkedPanelIds.length;
  const styleNode = single && (single.type === "vector_path" || single.type === "shape") ? single : null;
  const vpNode = single?.type === "vector_path" ? single : null;
  const shapeNode = single?.type === "shape" ? single : null;

  const updateStyleNodes = (mutator: (n: ShapeNode | VectorPathNode) => ShapeNode | VectorPathNode, label: string) => {
    const edits = nodes
      .filter((n): n is ShapeNode | VectorPathNode => !n.locked && (n.type === "shape" || n.type === "vector_path"))
      .map((n) => ({ op: "put" as const, node: mutator(n) }));
    if (edits.length) A.commit(edits, label);
  };

  const updatePosedNodes = (mutator: (n: (typeof posed)[0]) => SceneNode, label: string) => {
    const edits = posed.filter((n) => !n.locked).map((n) => ({ op: "put" as const, node: mutator(n) }));
    if (edits.length) A.commit(edits, label);
  };
  const firstPosed = posed[0];

  return (
    <>
      {hasPosed && <TransformSection nodes={nodes} />}
      {single && <ContextualDesign node={single} />}
      <ProInspectorSections nodes={nodes} doc={docStore.doc} />
      {hasPosed && (
        <section className="insp-section" data-testid="design-transform-inspector">
          <TransformInspector
            selectionCount={nodes.length}
            disabled={locked}
            canFlip={canFlip}
            canConvertToPath={canConvertToPath}
            canPathfinder={canPathfinder}
            flipX={posed.some((n) => Boolean(n.flipX))}
            flipY={posed.some((n) => Boolean(n.flipY))}
            scaleX={firstPosed?.scaleX ?? 1}
            scaleY={firstPosed?.scaleY ?? 1}
            skewXDeg={firstPosed?.skewXDeg ?? 0}
            skewYDeg={firstPosed?.skewYDeg ?? 0}
            onChangeScaleX={(v) =>
              updatePosedNodes((n) => {
                const next = { ...n };
                if (Math.abs(v - 1) < 1e-4) delete next.scaleX;
                else next.scaleX = roundAway(v, 4);
                return next;
              }, "Scale X")
            }
            onChangeScaleY={(v) =>
              updatePosedNodes((n) => {
                const next = { ...n };
                if (Math.abs(v - 1) < 1e-4) delete next.scaleY;
                else next.scaleY = roundAway(v, 4);
                return next;
              }, "Scale Y")
            }
            onChangeSkewX={(deg) =>
              updatePosedNodes((n) => {
                const sy = n.skewYDeg ?? 0;
                const prod = Math.tan((deg * Math.PI) / 180) * Math.tan((sy * Math.PI) / 180);
                if (!(1 - prod > 0.055)) return n;
                const next = { ...n };
                if (Math.abs(deg) < 1e-4) delete next.skewXDeg;
                else next.skewXDeg = roundAway(deg, 3);
                return next;
              }, "Skew X")
            }
            onChangeSkewY={(deg) =>
              updatePosedNodes((n) => {
                const sx = n.skewXDeg ?? 0;
                const prod = Math.tan((sx * Math.PI) / 180) * Math.tan((deg * Math.PI) / 180);
                if (!(1 - prod > 0.055)) return n;
                const next = { ...n };
                if (Math.abs(deg) < 1e-4) delete next.skewYDeg;
                else next.skewYDeg = roundAway(deg, 3);
                return next;
              }, "Skew Y")
            }
            alignTo={alignTo}
            onAlignToChange={setAlignTo}
            onFlipHorizontal={() => void A.flipSelection("x")}
            onFlipVertical={() => void A.flipSelection("y")}
            onRotateBy={(deg) => void A.rotateSelectionBy(deg)}
            onAlign={(op, ref) => {
              const map = {
                left: "left",
                "center-h": "center-x",
                right: "right",
                top: "top",
                "middle-v": "center-y",
                bottom: "bottom",
                "dist-h": "distribute-h",
                "dist-v": "distribute-v",
              } as const;
              void A.alignSelectionTo(map[op], ref);
            }}
            onPathfinder={(op) => void A.applyPathfinder(op)}
            onConvertToPath={() => void A.convertSelectionToPath()}
            showExpandEmbed={showExpandEmbed}
            canBreakApart={breakCap.canBreakApart}
            breakApartKind={breakCap.kind}
            breakApartLabel={breakCap.label}
            breakApartDisabledReason={breakCap.disabledReason}
            canFlattenBreakApart={canFlattenBreakApart}
            onBreakApart={() => void A.breakApartSelectionAction()}
            onBreakApartFlatten={() => void A.breakApartSelectionAction({ flatten: true })}
            canEmbedPanel={embedCap.canEmbed}
            canEmbedVectors={embedCap.canEmbedVectors}
            isAlreadyEmbedded={isAlreadyEmbedded}
            onEmbedRaster={() => void A.embedSelectionAction("raster")}
            onEmbedVectors={() => void A.embedSelectionAction("vectors")}
            fill={styleNode?.fill ?? null}
            stroke={styleNode?.stroke ?? null}
            strokePt={styleNode?.strokePt}
            dash={styleNode?.dash}
            lineCap={vpNode?.lineCap}
            lineJoin={vpNode?.lineJoin}
            markerStart={vpNode?.markerStart}
            markerEnd={vpNode?.markerEnd}
            cornerRadiusMm={shapeNode ? (shapeNode.cornerRadiusMm ?? shapeNode.radiusMm) : undefined}
            maxCornerRadiusMm={shapeNode ? Math.min(shapeNode.widthMm, shapeNode.heightMm) / 2 : undefined}
            eyedropperActive={tool === "eyedropper"}
            onActivateEyedropper={() => studio.set({ tool: tool === "eyedropper" ? "select" : "eyedropper" })}
            onChangeFill={
              styleNode
                ? (hex) =>
                    updateStyleNodes(
                      (n) => ({ ...n, fill: hex ? (hex.toUpperCase() as Paint) : null }),
                      "Fill color",
                    )
                : undefined
            }
            onChangeStroke={
              styleNode
                ? (hex) =>
                    updateStyleNodes(
                      (n) => ({ ...n, stroke: hex ? (hex.toUpperCase() as Paint) : null }),
                      "Stroke color",
                    )
                : undefined
            }
            onChangeStrokePt={
              styleNode
                ? (pt) => updateStyleNodes((n) => ({ ...n, strokePt: mm3(Math.max(0, pt)) }), "Stroke width")
                : undefined
            }
            onChangeDash={
              styleNode
                ? (dash, preset) =>
                    updateStyleNodes(
                      (n) =>
                        n.type === "shape"
                          ? {
                              ...n,
                              dash: dash.length ? dash : undefined,
                              strokeDash: preset === "solid" ? "solid" : preset === "dotted" ? "dotted" : "dashed",
                            }
                          : { ...n, dash: dash.length ? dash : undefined },
                      "Stroke dash",
                    )
                : undefined
            }
            onChangeLineCap={
              vpNode
                ? (lineCap) => A.updateNode({ ...vpNode, lineCap }, "Stroke cap")
                : undefined
            }
            onChangeLineJoin={
              vpNode
                ? (lineJoin) => A.updateNode({ ...vpNode, lineJoin }, "Stroke join")
                : undefined
            }
            onChangeMarkerStart={
              vpNode
                ? (markerStart) => A.updateNode({ ...vpNode, markerStart }, "Start marker")
                : undefined
            }
            onChangeMarkerEnd={
              vpNode
                ? (markerEnd) => A.updateNode({ ...vpNode, markerEnd }, "End marker")
                : undefined
            }
            onChangeCornerRadius={
              shapeNode && (shapeNode.kind === "rect" || shapeNode.kind === "callout")
                ? (r) =>
                    A.updateNode(
                      { ...shapeNode, radiusMm: mm3(r), cornerRadiusMm: mm3(r) },
                      "Corner radius",
                    )
                : undefined
            }
          />
        </section>
      )}
      {hasPosed && <ArrangeSection nodes={nodes} />}
    </>
  );
}

function TransformSection({ nodes }: { nodes: SceneNode[] }) {
  const d = docStore.doc;
  const posed = nodes.filter(hasPose);
  const [aspectLocked, setAspectLocked] = useState(true);
  if (!posed.length) return null;

  const single = posed.length === 1 ? posed[0] : null;
  const locked = nodes.some((n) => n.locked);
  const hidden = nodes.every((n) => !n.visible);
  const isIconOnly = posed.every((n) => n.type === "icon");
  const isLinkedPanel = single?.type === "linked_panel";
  const forceAspectLock = isIconOnly || isLinkedPanel;
  const effectiveAspectLock = forceAspectLock || aspectLocked;

  const same = <T,>(f: (n: (typeof posed)[0]) => T): T | "Mixed" =>
    posed.every((n) => f(n) === f(posed[0])) ? f(posed[0]) : "Mixed";

  const dimsOf = (n: (typeof posed)[0]): [number, number] => {
    const b = localBox(d, n);
    return [b.w, b.h];
  };
  const sameW = posed.every((n) => Math.abs(dimsOf(n)[0] - dimsOf(posed[0])[0]) < 1e-3) ? dimsOf(posed[0])[0] : "Mixed";
  const sameH = posed.every((n) => Math.abs(dimsOf(n)[1] - dimsOf(posed[0])[1]) < 1e-3) ? dimsOf(posed[0])[1] : "Mixed";

  const canResize = single !== null && ["icon", "shape", "labware", "microplate", "linked_panel", "parametric_protein", "data_plot", "group"].includes(single.type) && !(single.type === "group" && !single.panel);
  const canFlip = posed.every((n) => n.type !== "text");

  const set = (label: string, f: (n: (typeof posed)[0], v: number) => SceneNode) => (v: number) =>
    A.commit(
      posed.filter((n) => !n.locked).map((n) => ({ op: "put" as const, node: f(n, v) })),
      label,
    );

  const resizeSingle = (axis: "w" | "h", nextVal: number) => {
    if (!single || single.locked) return;
    const [curW, curH] = dimsOf(single);
    const ratio = curW > 0 ? curH / curW : 1;
    const targetW = axis === "w" ? nextVal : effectiveAspectLock ? nextVal / (ratio || 1) : curW;
    const targetH = axis === "h" ? nextVal : effectiveAspectLock ? nextVal * ratio : curH;
    switch (single.type) {
      case "icon": {
        const cat = iconById(single.iconId);
        const w = axis === "w" ? nextVal : cat ? (nextVal * cat.viewBox[0]) / cat.viewBox[1] : nextVal;
        A.updateNode({ ...single, widthMm: mm3(Math.max(1, w)) }, "Resize");
        return;
      }
      case "microplate":
        A.updateNode({ ...single, widthMm: mm3(Math.max(5, targetW)) }, "Resize plate");
        return;
      case "shape":
        A.updateNode(
          {
            ...single,
            widthMm: mm3(Math.max(single.kind === "line" ? 0 : 0.5, targetW)),
            heightMm: mm3(Math.max(single.kind === "line" ? 0 : 0.5, targetH)),
          },
          "Resize shape",
        );
        return;
      case "labware":
        A.updateNode({ ...single, widthMm: mm3(Math.max(1, targetW)), heightMm: mm3(Math.max(1, targetH)) }, "Resize labware");
        return;
      case "linked_panel":
        A.updateNode({ ...single, widthMm: mm3(Math.max(1, targetW)), heightMm: mm3(Math.max(1, targetH)) }, "Resize panel");
        return;
      case "parametric_protein":
        A.updateNode(
          { ...single, widthMm: mm3(Math.max(10, targetW)), heightMm: mm3(Math.max(10, targetH)) },
          "Resize protein",
        );
        return;
      case "data_plot":
        A.updateNode(
          { ...single, widthMm: mm3(Math.max(15, targetW)), heightMm: mm3(Math.max(12, targetH)) },
          "Resize data plot",
        );
        return;
      case "group":
        if (single.panel) {
          A.updateNode(
            { ...single, panel: { ...single.panel, frame: { ...single.panel.frame, w: mm3(Math.max(5, targetW)), h: mm3(Math.max(5, targetH)) } } },
            "Resize frame",
          );
        }
        return;
    }
  };

  const toggleFlip = (axis: "flipX" | "flipY") => {
    if (!canFlip || locked) return;
    const allOn = posed.every((n) => Boolean(n[axis]));
    A.commit(
      posed.filter((n) => !n.locked).map((n) => ({ op: "put" as const, node: { ...n, [axis]: !allOn } })),
      axis === "flipX" ? "Flip horizontal" : "Flip vertical",
    );
  };

  const toggleShadow = (on: boolean) => {
    A.commit(
      posed.filter((n) => !n.locked).map((n) => ({ op: "put" as const, node: { ...n, shadow: on } })),
      on ? "Enable drop shadow" : "Disable drop shadow",
    );
  };
  const allShadow = posed.every((n) => Boolean(n.shadow));
  const anyFlipX = posed.some((n) => Boolean(n.flipX));
  const anyFlipY = posed.some((n) => Boolean(n.flipY));

  return (
    <section className="insp-section" data-testid="design-transform">
      <div className="row" style={{ marginBottom: 8 }}>
        <h3>Transform</h3>
        <div className="row" style={{ gap: 3 }}>
          <button
            type="button"
            className={`icon sm ${hidden ? "active" : ""}`}
            title={hidden ? "Show selection" : "Hide selection"}
            aria-label={hidden ? "Show" : "Hide"}
            onClick={() =>
              A.commit(
                nodes.map((n) => ({ op: "put" as const, node: { ...n, visible: hidden } })),
                hidden ? "Show" : "Hide",
              )
            }
          >
            {hidden ? <EyeOff size={14} /> : <Eye size={14} />}
          </button>
          <button
            type="button"
            className={`icon sm ${locked ? "active" : ""}`}
            title={locked ? "Unlock selection" : "Lock selection"}
            aria-label={locked ? "Unlock" : "Lock"}
            onClick={() =>
              A.commit(
                nodes.map((n) => ({ op: "put" as const, node: { ...n, locked: !locked } })),
                locked ? "Unlock" : "Lock",
              )
            }
          >
            {locked ? <Lock size={14} /> : <Unlock size={14} />}
          </button>
        </div>
      </div>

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
      </div>

      <div className="wh-row">
        <NumField
          label="W"
          unit="mm"
          value={sameW}
          min={0.5}
          disabled={locked || !canResize}
          onCommit={(v) => resizeSingle("w", v)}
        />
        <button
          type="button"
          className={`icon sm ${effectiveAspectLock ? "active" : ""}`}
          disabled={forceAspectLock || !canResize}
          title={
            forceAspectLock
              ? "Proportions are locked for medical illustrations & linked panels"
              : effectiveAspectLock
                ? "Aspect ratio locked"
                : "Aspect ratio unlocked"
          }
          aria-label="Lock aspect ratio"
          onClick={() => setAspectLocked((v) => !v)}
        >
          {effectiveAspectLock ? <Link2 size={13} /> : <Unlink2 size={13} />}
        </button>
        <NumField
          label="H"
          unit="mm"
          value={sameH}
          min={0.5}
          disabled={locked || !canResize}
          onCommit={(v) => resizeSingle("h", v)}
        />
      </div>

      <div className="grid2" style={{ marginTop: 8 }}>
        <NumField
          label="Rot"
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
          label="Opac"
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

      <div className="row" style={{ marginTop: 8, gap: 6 }}>
        <button
          type="button"
          className={`secondary sm grow ${anyFlipX ? "active" : ""}`}
          disabled={locked || !canFlip}
          title={!canFlip ? "Flip is disabled for live text labels" : "Flip horizontal"}
          data-testid="design-flip-h"
          onClick={() => toggleFlip("flipX")}
        >
          <FlipHorizontal2 size={13} /> Flip H
        </button>
        <button
          type="button"
          className={`secondary sm grow ${anyFlipY ? "active" : ""}`}
          disabled={locked || !canFlip}
          title={!canFlip ? "Flip is disabled for live text labels" : "Flip vertical"}
          data-testid="design-flip-v"
          onClick={() => toggleFlip("flipY")}
        >
          <FlipVertical2 size={13} /> Flip V
        </button>
      </div>

      {posed.some((n) => n.type !== "text") && (
        <div style={{ marginTop: 8 }}>
          <ToggleSwitch
            label="Soft drop shadow"
            checked={allShadow}
            disabled={locked}
            testId="design-shadow-toggle"
            onChange={toggleShadow}
          />
        </div>
      )}
    </section>
  );
}

// ---------------- Contextual Node Panels ----------------
const DOCK_SIDE_OPTIONS: PickerOption<"left" | "right">[] = [
  { value: "left", label: "Outside" },
  { value: "right", label: "Inside" },
];
const LABWARE_OPTIONS: PickerOption<LabwareKind>[] = (["tube", "flask", "beaker", "syringe", "dish"] as LabwareKind[]).map(
  (k) => ({ value: k, label: k.charAt(0).toUpperCase() + k.slice(1) }),
);
const PLATE_FORMAT_OPTIONS: PickerOption<PlateFormat>[] = (Object.keys(PLATE_GRID) as unknown as PlateFormat[]).map(
  (f) => ({ value: Number(f) as PlateFormat, label: `${f}-well (${PLATE_GRID[Number(f) as PlateFormat].join("×")})` }),
);
const WELL_STATUS_OPTIONS: PickerOption<Well["status"]>[] = [
  { value: "ok", label: "ok" },
  { value: "missing", label: "missing" },
  { value: "overflow", label: "overflow" },
  { value: "undetermined", label: "undetermined" },
];
const DATA_PLOT_KIND_OPTIONS: PickerOption<DataPlotKind>[] = [
  { value: "scatter", label: "Scatter (+ OLS Trend)" },
  { value: "volcano", label: "Volcano Plot" },
  { value: "dot_plot", label: "Dot Plot (Bubble)" },
  { value: "violin_box", label: "Violin + Box Plot" },
  { value: "kaplan_meier", label: "Kaplan–Meier Survival" },
  { value: "dose_response", label: "Dose–Response Curve" },
  { value: "bar_points", label: "Bar + Individual Points" },
];

const SCIENTIFIC_SYMBOLS_ROW1 = ["α", "β", "γ", "δ", "Δ", "µ", "±", "≥", "≤"] as const;
const SCIENTIFIC_SYMBOLS_ROW2 = ["→", "⇌", "⊣", "°C", "CO₂", "IC₅₀"] as const;

const SBGN_KINDS: { id: ConnectorKind; label: string }[] = [
  { id: "activation", label: "Activation" },
  { id: "inhibition", label: "Inhibition" },
  { id: "catalysis", label: "Catalysis" },
  { id: "transport", label: "Transport" },
  { id: "binding", label: "Binding" },
  { id: "bidirectional", label: "Bidirectional" },
  { id: "stimulation", label: "Stimulation" },
  { id: "modulation", label: "Modulation" },
  { id: "necessary_stimulation", label: "Nec. stim." },
];

const CONNECTOR_BADGES = ["", "+P", "-P", "Ub", "Ac"] as const;

const MEMBRANE_SWATCHES: { hex: Hex; name: string }[] = [
  { hex: "#4B93B2", name: "Ocean bilayer" },
  { hex: "#5B8CD6", name: "Cobalt" },
  { hex: "#5EB386", name: "Sage" },
  { hex: "#D97706", name: "Amber" },
  { hex: "#8B7ACC", name: "Violet" },
  { hex: "#64748B", name: "Slate" },
];

const PLATE_COLORMAPS: { id: string; label: string; low: Hex; high: Hex }[] = [
  { id: "cobalt", label: "Cobalt Blue", low: "#EFF6FF", high: "#1D4ED8" },
  { id: "teal", label: "Deep Teal", low: "#F0FDFA", high: "#0F766E" },
  { id: "amber", label: "Warm Amber", low: "#FFFBEB", high: "#B45309" },
  { id: "plum", label: "Plum Magenta", low: "#FAF5FF", high: "#7E22CE" },
  { id: "slate", label: "Monochrome Slate", low: "#F8FAFC", high: "#1E293B" },
];

function sbgnPreviewPaths(k: ConnectorKind, stroke: string): LocalPath[] {
  const a: [number, number] = [4, 10];
  const b: [number, number] = [44, 10];
  const line: LocalPath = {
    path: polyline([a, b]),
    fill: null,
    stroke,
    strokePt: 2.2,
    dash: k === "transport" ? [3, 2] : undefined,
  };
  switch (k) {
    case "inhibition":
      return [line, { path: barHead(b, a, 7), fill: null, stroke, strokePt: 3 }];
    case "catalysis":
      return [line, { path: circle(41.5, 10, 2.8), fill: "#FFFFFF", stroke, strokePt: 2 }];
    case "binding":
      return [line, { path: diamondHead(b, a, 7.5, 5), fill: stroke, stroke: null, strokePt: 0 }];
    case "bidirectional":
      return [
        line,
        { path: arrowHead(b, a, 6.5, 4.5), fill: stroke, stroke: null, strokePt: 0 },
        { path: arrowHead(a, b, 6.5, 4.5), fill: stroke, stroke: null, strokePt: 0 },
      ];
    case "stimulation":
      return [line, { path: openTriangleHead(b, a, 6.8, 5), fill: "#FFFFFF", stroke, strokePt: 2 }];
    case "modulation":
      return [line, { path: diamondHead(b, a, 7.5, 5), fill: "#FFFFFF", stroke, strokePt: 2 }];
    case "necessary_stimulation":
      return [
        line,
        { path: necessaryBarHead(b, a, 6.8, 6.5, 0.7), fill: null, stroke, strokePt: 2.4 },
        { path: openTriangleHead(b, a, 6.8, 5), fill: "#FFFFFF", stroke, strokePt: 2 },
      ];
    default:
      return [line, { path: arrowHead(b, a, 6.8, 4.8), fill: stroke, stroke: null, strokePt: 0 }];
  }
}

function ContextualDesign({ node }: { node: SceneNode }) {
  switch (node.type) {
    case "icon":
      return <IconDesign node={node} />;
    case "shape":
      return <ShapeDesign node={node} />;
    case "vector_path":
      return <VectorPathDesign node={node} />;
    case "text":
      return <TypographyDesign node={node} />;
    case "connector":
      return <ConnectorDesign node={node} />;
    case "parametric_membrane":
      return <MembraneDesign node={node} />;
    case "parametric_dna":
      return <DnaDesign node={node} />;
    case "microplate":
      return <MicroplateDesign node={node} />;
    case "labware":
      return <LabwareDesign node={node} />;
    case "linked_panel":
      return <LinkedPanelDesign node={node} />;
    case "data_plot":
      return <DataPlotDesign node={node} />;
    case "group":
      return <GroupDesign node={node} />;
    default:
      return null;
  }
}

function IconDesign({ node }: { node: IconNode }) {
  const d = docStore.doc;
  const credit = d.attribution[node.iconId];
  const isProtectedVerbatim = A.isProtectedVerbatimIcon(d, node);
  const tintPct = Math.round((node.tintAmount ?? 0) * 100);
  const tintHex = node.tintHex ?? d.theme.slots[0];

  const put = (next: IconNode, label = "Edit illustration") => A.updateNode(next, label);
  const preview = (next: IconNode) => A.previewNode(next);

  return (
    <section className="insp-section" data-testid="design-illustration">
      <h3>Illustration</h3>
      <div className="row" style={{ marginBottom: 4 }}>
        <strong className="truncate grow" style={{ fontSize: 12.5 }}>
          {credit?.title ?? node.name}
        </strong>
        {credit && <LicenseTag spdx={credit.spdx} />}
      </div>
      <small>
        {credit?.author ?? "—"} · {credit?.source ?? "—"}
      </small>

      <h4 style={{ marginTop: 12, marginBottom: 6 }}>Artwork style</h4>
      <div className="segment" role="group" aria-label="Illustration style">
        <button
          type="button"
          className={node.style === "original" ? "active" : ""}
          onClick={() => put({ ...node, style: "original" }, "Original Shaded Artwork")}
        >
          Original Shaded
        </button>
        <button
          type="button"
          className={node.style === "studio" ? "active" : ""}
          disabled={isProtectedVerbatim}
          title={isProtectedVerbatim ? "Protected artwork cannot be recolored" : undefined}
          onClick={() => put({ ...node, style: "studio" }, "Studio Harmonized")}
        >
          Harmonized
        </button>
      </div>

      {!isProtectedVerbatim && node.style === "original" && (
        <div style={{ marginTop: 12 }}>
          <div className="row" style={{ marginBottom: 6 }}>
            <h4>Soft tint (0–20%)</h4>
            <button
              type="button"
              className="secondary xs"
              disabled={tintPct === 0 && Object.keys(node.overrides).length === 0}
              onClick={() => {
                const { tintHex: _h, tintAmount: _a, ...rest } = node;
                void _h;
                void _a;
                put({ ...rest, style: "original", overrides: {} }, "Reset artwork tint");
              }}
            >
              <RotateCcw size={11} /> Reset
            </button>
          </div>
          <div className="swatch-strip">
            {d.theme.slots.map((hex) => (
              <button
                key={hex}
                type="button"
                className={`swatch-btn ${tintHex.toUpperCase() === hex.toUpperCase() && tintPct > 0 ? "active" : ""}`}
                style={{ background: hex }}
                aria-label={`Tint ${hex}`}
                onClick={() =>
                  put({ ...node, tintHex: hex, tintAmount: node.tintAmount && node.tintAmount > 0 ? node.tintAmount : 0.12 }, "Tint artwork")
                }
              />
            ))}
            <input
              type="color"
              className="hex-color-input"
              aria-label="Custom tint color"
              value={tintHex.toLowerCase()}
              onChange={(e) =>
                put(
                  { ...node, tintHex: e.target.value.toUpperCase(), tintAmount: node.tintAmount && node.tintAmount > 0 ? node.tintAmount : 0.12 },
                  "Tint color",
                )
              }
            />
          </div>
          <RangeRow
            label="Tint"
            value={tintPct}
            min={0}
            max={20}
            step={1}
            unit="%"
            onChange={(v, commit) => {
              const next: IconNode =
                v <= 0
                  ? { ...node, tintAmount: undefined, tintHex: undefined }
                  : { ...node, tintHex, tintAmount: roundAway(v / 100, 3) };
              if (commit) put(next, "Adjust tint");
              else preview(next);
            }}
          />
        </div>
      )}

      {!isProtectedVerbatim && node.style === "studio" && (
        <div className="row" style={{ marginTop: 10 }}>
          <span className="muted grow">Primary slot</span>
          <input
            type="color"
            className="hex-color-input"
            aria-label="Primary color override"
            value={(node.overrides.slot1 ?? d.theme.slots[0]).toLowerCase()}
            onChange={(e) => put({ ...node, overrides: { ...node.overrides, slot1: e.target.value.toUpperCase() } }, "Recolor icon")}
          />
          <button
            type="button"
            className="secondary xs"
            onClick={() => put({ ...node, style: "original", overrides: {}, tintAmount: undefined, tintHex: undefined }, "Reset to original")}
          >
            Reset
          </button>
        </div>
      )}
    </section>
  );
}

function ShapeDesign({ node }: { node: ShapeNode }) {
  const d = docStore.doc;
  const fillHex = node.fill && node.fill.startsWith("#") ? node.fill : d.theme.slots[0];
  const strokeHex = node.stroke && node.stroke.startsWith("#") ? node.stroke : d.theme.stroke;
  const put = (next: ShapeNode, label = "Edit appearance") => A.updateNode(next, label);
  const dash: StrokeDash = node.strokeDash ?? "solid";

  return (
    <section className="insp-section" data-testid="design-appearance">
      <h3>Appearance</h3>

      {node.kind !== "line" && (
        <>
          <div className="row" style={{ marginBottom: 6 }}>
            <h4>Fill</h4>
            <button
              type="button"
              className={`secondary xs ${node.fill === null ? "active" : ""}`}
              onClick={() => put({ ...node, fill: null }, "No fill")}
            >
              None
            </button>
          </div>
          <div className="swatch-strip">
            {d.theme.slots.map((hex) => (
              <button
                key={hex}
                type="button"
                className={`swatch-btn ${node.fill?.toUpperCase() === hex.toUpperCase() ? "active" : ""}`}
                style={{ background: hex }}
                aria-label={`Fill ${hex}`}
                onClick={() => put({ ...node, fill: hex }, "Shape fill")}
              />
            ))}
            <input
              type="color"
              className="hex-color-input"
              aria-label="Shape fill color"
              value={fillHex.toLowerCase()}
              onChange={(e) => put({ ...node, fill: e.target.value.toUpperCase() }, "Shape fill")}
            />
          </div>
        </>
      )}

      <div className="row" style={{ marginTop: 12, marginBottom: 6 }}>
        <h4>Stroke</h4>
        <button
          type="button"
          className={`secondary xs ${node.stroke === null ? "active" : ""}`}
          onClick={() => put({ ...node, stroke: null }, "No stroke")}
        >
          None
        </button>
      </div>
      <div className="swatch-strip">
        {["#233044", "#1E5B8A", "#B91C1C", "#0F766E", "#6D28D9", "#64748B"].map((hex) => (
          <button
            key={hex}
            type="button"
            className={`swatch-btn ${strokeHex.toUpperCase() === hex.toUpperCase() && node.stroke !== null ? "active" : ""}`}
            style={{ background: hex }}
            aria-label={`Stroke ${hex}`}
            onClick={() => put({ ...node, stroke: hex, strokePt: Math.max(0.5, node.strokePt) }, "Shape stroke")}
          />
        ))}
        <input
          type="color"
          className="hex-color-input"
          aria-label="Shape stroke color"
          value={strokeHex.toLowerCase()}
          onChange={(e) => put({ ...node, stroke: e.target.value.toUpperCase(), strokePt: Math.max(0.5, node.strokePt) }, "Shape stroke")}
        />
      </div>

      {node.stroke !== null && (
        <>
          <div className="grid2" style={{ marginTop: 8 }}>
            <NumField
              label="Width"
              unit="pt"
              value={node.strokePt}
              min={0.1}
              step={0.25}
              onCommit={(v) => put({ ...node, strokePt: v }, "Stroke width")}
            />
            {node.kind === "rect" ? (
              <NumField
                label="Radius"
                unit="mm"
                value={node.radiusMm}
                min={0}
                max={mm3(Math.min(node.widthMm / 2, node.heightMm / 2))}
                step={0.25}
                onCommit={(v) => put({ ...node, radiusMm: mm3(v) }, "Corner radius")}
              />
            ) : (
              <div />
            )}
          </div>
          <div className="segment" style={{ marginTop: 8 }} role="group" aria-label="Stroke dash">
            {(["solid", "dashed", "dotted"] as StrokeDash[]).map((s) => (
              <button
                key={s}
                type="button"
                className={dash === s ? "active" : ""}
                data-testid={`stroke-dash-${s}`}
                onClick={() => put({ ...node, strokeDash: s === "solid" ? undefined : s }, `Stroke ${s}`)}
              >
                {s[0].toUpperCase() + s.slice(1)}
              </button>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function VectorPathDesign({ node }: { node: VectorPathNode }) {
  const tool = useStudio((s) => s.tool);
  return (
    <section className="insp-section" data-testid="design-vector-path">
      <h3>Vector Path</h3>
      <div className="row" style={{ marginBottom: 8 }}>
        <small className="mono grow">
          {node.anchors.length} anchor{node.anchors.length === 1 ? "" : "s"} · {node.closed ? "Closed" : "Open"}
        </small>
        <button
          type="button"
          className={`secondary xs ${tool === "direct-select" ? "active" : ""}`}
          onClick={() => studio.set({ tool: tool === "direct-select" ? "select" : "direct-select" })}
        >
          {tool === "direct-select" ? "Done editing" : "Edit anchors (A)"}
        </button>
      </div>
      <div className="row" style={{ gap: 6 }}>
        <button
          type="button"
          className={`secondary xs grow ${node.closed ? "active" : ""}`}
          onClick={() => A.updateNode({ ...node, closed: !node.closed }, node.closed ? "Open path" : "Close path")}
        >
          {node.closed ? "Open path" : "Close path"}
        </button>
      </div>
    </section>
  );
}

function TypographyDesign({ node }: { node: TextNode }) {
  const d = docStore.doc;
  const eff = node.fontPt * minScale(worldMatrix(d, node.id));
  const spec = JOURNAL_SPECS[d.journalPreset];
  const allBold = node.runs.length > 0 && node.runs.every((r) => r.bold);
  const allItalic = node.runs.length > 0 && node.runs.every((r) => r.italic);
  const primaryInk = node.runs[0]?.ink;
  const inkHex = primaryInk && primaryInk.startsWith("#") ? primaryInk : d.theme.stroke;
  const usesMath = node.runs.some((r) => /[Ͱ-Ͽ←-⋿±×÷∞≤≥µ]/.test(r.text));

  const put = (next: TextNode, label = "Edit text") => A.updateNode(next, label);

  const toggleBold = () => put({ ...node, runs: node.runs.map((r) => ({ ...r, bold: !allBold })) }, allBold ? "Unbold" : "Bold");
  const toggleItalic = () => put({ ...node, runs: node.runs.map((r) => ({ ...r, italic: !allItalic })) }, allItalic ? "Unitalic" : "Italic");
  const setInk = (ink: Paint) => put({ ...node, runs: node.runs.map((r) => ({ ...r, ink })) }, "Text color");

  const handleSymbolClick = (sym: string) => {
    // If inline TextEditor is active, insert cleanly at caret and keep focus!
    const activeEditor = document.querySelector<HTMLElement>(".text-editor");
    if (activeEditor && studio.get().editingText === node.id) {
      activeEditor.focus();
      if (sym === "CO₂") {
        document.execCommand("insertHTML", false, "CO<sub>2</sub>");
      } else if (sym === "IC₅₀") {
        document.execCommand("insertHTML", false, "IC<sub>50</sub>");
      } else {
        document.execCommand("insertText", false, sym);
      }
      return;
    }
    A.insertScientificSymbol(node.id, sym);
  };

  return (
    <section className="insp-section" data-testid="design-typography">
      <div className="row" style={{ marginBottom: 8 }}>
        <h3>Typography</h3>
        <span className="tag mono">{usesMath ? "Arimo + STIX" : "Arimo"}</span>
      </div>

      <div className="grid2">
        <NumField
          label="Size"
          unit="pt"
          value={node.fontPt}
          min={1}
          step={0.5}
          onCommit={(v) => put({ ...node, fontPt: v }, "Font size")}
        />
        <div className="row" style={{ gap: 4 }}>
          <button
            type="button"
            className={`secondary sm grow ${allBold ? "active" : ""}`}
            aria-pressed={allBold}
            aria-label="Bold"
            title="Bold"
            onClick={toggleBold}
          >
            <Bold size={13} />
          </button>
          <button
            type="button"
            className={`secondary sm grow ${allItalic ? "active" : ""}`}
            aria-pressed={allItalic}
            aria-label="Italic"
            title="Italic"
            onClick={toggleItalic}
          >
            <Italic size={13} />
          </button>
        </div>
      </div>

      <div className="segment" style={{ marginTop: 8 }} role="group" aria-label="Text alignment">
        {(
          [
            ["left", AlignLeft, "Align left"],
            ["center", AlignCenter, "Align center"],
            ["right", AlignRight, "Align right"],
          ] as const
        ).map(([align, Icon, label]) => (
          <button
            key={align}
            type="button"
            className={node.align === align ? "active" : ""}
            aria-label={label}
            title={label}
            onClick={() => put({ ...node, align }, "Align text")}
          >
            <Icon size={14} />
          </button>
        ))}
      </div>

      <h4 style={{ marginTop: 12, marginBottom: 6 }}>Ink</h4>
      <div className="swatch-strip">
        {["#233044", "#000000", "#475569", "#1E5B8A", "#991B1B", "#4C1D95"].map((hex) => (
          <button
            key={hex}
            type="button"
            className={`swatch-btn ${inkHex.toUpperCase() === hex.toUpperCase() ? "active" : ""}`}
            style={{ background: hex }}
            aria-label={`Ink ${hex}`}
            onClick={() => setInk(hex)}
          />
        ))}
        <input
          type="color"
          className="hex-color-input"
          aria-label="Text ink color"
          value={inkHex.toLowerCase()}
          onChange={(e) => setInk(e.target.value.toUpperCase())}
        />
      </div>

      {/* 2-row 1-click Scientific Symbol Strip (§3) */}
      <h4 style={{ marginTop: 12, marginBottom: 6 }}>Scientific symbols</h4>
      <div className="symbol-strip" data-testid="scientific-symbol-strip">
        <div className="symbol-row">
          {SCIENTIFIC_SYMBOLS_ROW1.map((sym) => (
            <button
              key={sym}
              type="button"
              className="symbol-btn"
              title={`Insert ${sym}`}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => handleSymbolClick(sym)}
            >
              {sym}
            </button>
          ))}
        </div>
        <div className="symbol-row">
          {SCIENTIFIC_SYMBOLS_ROW2.map((sym) => (
            <button
              key={sym}
              type="button"
              className="symbol-btn wide"
              title={`Insert ${sym}`}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => handleSymbolClick(sym)}
            >
              {sym}
            </button>
          ))}
        </div>
      </div>

      <small style={{ marginTop: 8, color: eff < spec.minFontPt ? "var(--red)" : undefined }}>
        Print {eff.toFixed(1)} pt · floor {spec.minFontPt} pt ({d.journalPreset})
      </small>
      <button
        type="button"
        className="secondary sm"
        style={{ width: "100%", marginTop: 8 }}
        onClick={() => studio.set({ editingText: node.id })}
      >
        Edit text inline (double-click)
      </button>

      <RichTypographyProControls node={node} doc={d} />
    </section>
  );
}

function ConnectorDesign({ node }: { node: ConnectorNode }) {
  const d = docStore.doc;
  const strokeHex = node.stroke.startsWith("#") ? node.stroke : d.theme.stroke;
  const put = (next: ConnectorNode, label = "Edit connector") => A.updateNode(next, label);
  const preview = (next: ConnectorNode) => A.previewNode(next);

  const bendVal = node.bendMm ?? 0;
  const isAutoBend = node.bendMm === undefined;
  const curBadge = node.badge ?? "";

  return (
    <section className="insp-section" data-testid="design-connector">
      <h3>Connector</h3>
      <small className="mono" style={{ marginBottom: 10 }}>
        {d.nodes[node.from.nodeId]?.name}.{node.from.port} → {d.nodes[node.to.nodeId]?.name}.{node.to.port}
      </small>

      <h4 style={{ marginBottom: 6 }}>Route</h4>
      <div className="segment" role="group" aria-label="Connector route">
        {(
          [
            ["straight", "Straight"],
            ["curve", "Curved"],
            ["orthogonal", "Elbow"],
          ] as const
        ).map(([r, label]) => (
          <button
            key={r}
            type="button"
            className={node.route === r ? "active" : ""}
            data-testid={`connector-route-${r}`}
            onClick={() => put({ ...node, route: r }, `Route: ${label}`)}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="row" style={{ marginTop: 10 }}>
        <h4>Curve bend</h4>
        <button
          type="button"
          className={`secondary xs ${isAutoBend ? "active" : ""}`}
          data-testid="connector-bend-auto"
          onClick={() => {
            const { bendMm: _b, ...rest } = node;
            void _b;
            put({ ...rest, route: "curve" }, "Auto bend");
          }}
        >
          Auto
        </button>
      </div>
      <RangeRow
        label="Bend"
        value={bendVal}
        min={-25}
        max={25}
        step={0.5}
        unit="mm"
        onChange={(v, commit) => {
          const next: ConnectorNode = { ...node, route: "curve", bendMm: mm3(v) };
          if (commit) put(next, "Bend connector");
          else preview(next);
        }}
      />

      <h4 style={{ marginTop: 12, marginBottom: 6 }}>SBGN arrowhead (9)</h4>
      <div className="sbgn-grid" data-testid="sbgn-grid">
        {SBGN_KINDS.map((k) => {
          const hollowFill = node.kind === k.id ? "var(--panel)" : "var(--lift)";
          const paths = sbgnPreviewPaths(k.id, "currentColor").map((p) => ({
            ...p,
            fill: p.fill && p.fill.toUpperCase() === "#FFFFFF" ? hollowFill : p.fill,
          }));
          return (
            <button
              key={k.id}
              type="button"
              className={`sbgn-tile ${node.kind === k.id ? "active" : ""}`}
              aria-pressed={node.kind === k.id}
              data-testid={`sbgn-${k.id}`}
              onClick={() => put({ ...node, kind: k.id }, `Arrow: ${k.label}`)}
            >
              <PathPreview paths={paths} viewBox={[0, 3, 48, 14]} width={44} height={14} />
              <span>{k.label}</span>
            </button>
          );
        })}
      </div>

      <h4 style={{ marginTop: 12, marginBottom: 6 }}>Midpoint badge</h4>
      <div className="segment" role="group" aria-label="Connector badge" data-testid="connector-badges">
        {CONNECTOR_BADGES.map((b) => (
          <button
            key={b || "none"}
            type="button"
            className={curBadge === b ? "active" : ""}
            onClick={() => {
              if (!b) {
                const { badge: _x, ...rest } = node;
                void _x;
                put(rest, "Clear badge");
              } else {
                put({ ...node, badge: b }, `Badge: ${b}`);
              }
            }}
          >
            {b || "None"}
          </button>
        ))}
      </div>

      <div className="row" style={{ marginTop: 10, gap: 8 }}>
        <div className="grow">
          <NumField
            label="Width"
            unit="pt"
            value={node.strokePt}
            min={0.2}
            step={0.1}
            onCommit={(v) => put({ ...node, strokePt: v }, "Connector width")}
          />
        </div>
        <input
          type="color"
          className="hex-color-input"
          aria-label="Connector stroke color"
          value={strokeHex.toLowerCase()}
          onChange={(e) => put({ ...node, stroke: e.target.value.toUpperCase() }, "Connector color")}
        />
      </div>
    </section>
  );
}

function MembraneDesign({ node }: { node: ParametricMembraneNode }) {
  const d = docStore.doc;
  const put = (next: ParametricMembraneNode, label = "Edit membrane") => A.updateNode(next, label);
  const preview = (next: ParametricMembraneNode) => A.previewNode(next);

  const curHeadHex = node.head.startsWith("#") ? node.head : d.theme.slots[0];

  return (
    <section className="insp-section" data-testid="design-membrane">
      <h3>Lipid bilayer</h3>
      <RangeRow
        label="Curvature"
        value={node.spine.start[1]}
        min={-20}
        max={20}
        step={0.5}
        unit="mm"
        onChange={(v, commit) => {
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
          (commit ? put : preview)({ ...node, spine: sp });
        }}
      />
      <RangeRow
        label="Head scale"
        value={node.headRadiusMm}
        min={0.2}
        max={Math.min(2, node.thicknessMm / 2, node.spacingMm / 2)}
        step={0.05}
        unit="mm"
        onChange={(v, commit) => (commit ? put : preview)({ ...node, headRadiusMm: mm3(v) })}
      />
      <RangeRow
        label="Thickness"
        value={node.thicknessMm}
        min={Math.max(1.5, node.headRadiusMm * 2.5)}
        max={12}
        step={0.2}
        unit="mm"
        onChange={(v, commit) => (commit ? put : preview)({ ...node, thicknessMm: mm3(v) })}
      />
      <RangeRow
        label="Spacing"
        value={node.spacingMm}
        min={Math.max(0.4, node.headRadiusMm * 2)}
        max={5}
        step={0.1}
        unit="mm"
        onChange={(v, commit) => (commit ? put : preview)({ ...node, spacingMm: mm3(v) })}
      />

      <h4 style={{ marginTop: 10, marginBottom: 6 }}>Head shading palette</h4>
      <div className="swatch-strip">
        {MEMBRANE_SWATCHES.map((s) => (
          <button
            key={s.hex}
            type="button"
            className={`swatch-btn ${curHeadHex.toUpperCase() === s.hex.toUpperCase() ? "active" : ""}`}
            style={{ background: s.hex }}
            title={s.name}
            aria-label={s.name}
            onClick={() => put({ ...node, head: s.hex }, "Membrane shading")}
          />
        ))}
        <input
          type="color"
          className="hex-color-input"
          aria-label="Custom bilayer head color"
          value={curHeadHex.toLowerCase()}
          onChange={(e) => put({ ...node, head: e.target.value.toUpperCase() }, "Membrane shading")}
        />
      </div>

      <h4 style={{ marginTop: 12, marginBottom: 6 }}>Docked receptors ({node.docks.length})</h4>
      {node.docks.length === 0 ? (
        <small>Select this bilayer and an icon with a membrane_mid port to dock.</small>
      ) : (
        node.docks.map((k, i) => (
          <div key={k.iconId} className="inspector-subrow">
            <div className="row">
              <strong className="truncate grow" style={{ fontSize: 12 }}>
                {d.nodes[k.iconId]?.name}
              </strong>
              <div style={{ width: 90 }}>
                <Picker
                  ariaLabel="Dock side"
                  value={k.side}
                  options={DOCK_SIDE_OPTIONS}
                  onChange={(side) =>
                    put({ ...node, docks: node.docks.map((x, j) => (j === i ? { ...x, side } : x)) }, "Dock side")
                  }
                />
              </div>
              <button
                type="button"
                className="secondary xs"
                onClick={() => put({ ...node, docks: node.docks.filter((_, j) => j !== i) }, "Detach receptor")}
              >
                Detach
              </button>
            </div>
            <RangeRow
              label="Position"
              value={k.t}
              min={0}
              max={1}
              step={0.01}
              unit=""
              onChange={(v, commit) =>
                (commit ? put : preview)({
                  ...node,
                  docks: node.docks.map((x, j) => (j === i ? { ...x, t: v } : x)).sort((a, b) => a.t - b.t),
                })
              }
            />
          </div>
        ))
      )}
    </section>
  );
}

function DnaDesign({ node }: { node: ParametricDnaNode }) {
  const put = (next: ParametricDnaNode, label = "Edit B-DNA") => A.updateNode(next, label);
  const preview = (next: ParametricDnaNode) => A.previewNode(next);
  const length = Math.max(5, node.spine.segments[0]?.end[0] ?? 40);
  const turns = roundAway(length / Math.max(1, node.pitchMm), 2);

  return (
    <section className="insp-section" data-testid="design-dna">
      <h3>B-DNA double helix</h3>
      <RangeRow
        label="Pitch"
        value={node.pitchMm}
        min={4}
        max={40}
        step={0.5}
        unit="mm"
        onChange={(v, commit) => (commit ? put : preview)({ ...node, pitchMm: mm3(v) })}
      />
      <RangeRow
        label="Amplitude"
        value={node.amplitudeMm}
        min={0.5}
        max={8}
        step={0.1}
        unit="mm"
        onChange={(v, commit) => (commit ? put : preview)({ ...node, amplitudeMm: mm3(v) })}
      />
      <div className="grid2" style={{ marginTop: 8 }}>
        <NumField
          label="Turns"
          unit=""
          value={turns}
          min={0.5}
          max={20}
          step={0.25}
          onCommit={(nextTurns) => {
            const nextPitch = mm3(Math.max(2, Math.min(40, length / Math.max(0.25, nextTurns))));
            put({ ...node, pitchMm: nextPitch }, "B-DNA turns");
          }}
        />
        <NumField
          label="Len"
          unit="mm"
          value={length}
          min={5}
          max={200}
          step={1}
          onCommit={(v) =>
            put(
              {
                ...node,
                spine: { ...node.spine, segments: [{ c1: [mm3(v / 3), 0], c2: [mm3((2 * v) / 3), 0], end: [mm3(v), 0] }] },
              },
              "B-DNA length",
            )
          }
        />
      </div>
      <div style={{ marginTop: 8 }}>
        <ToggleSwitch label="Base-pair rungs" checked={node.rungs} onChange={(rungs) => put({ ...node, rungs }, "B-DNA rungs")} />
      </div>
      <small style={{ marginTop: 6 }}>B-form geometry: +130° minor groove · 10.5 bp/turn</small>
    </section>
  );
}

function MicroplateDesign({ node }: { node: MicroplateNode }) {
  const [coord, setCoord] = useState("A1");
  const okCount = node.wells.filter((x) => x.status === "ok").length;

  const idx = (() => {
    const m = /^([A-Pa-p])(\d{1,2})$/.exec(coord.trim());
    if (!m) return -1;
    const [rows, cols] = PLATE_GRID[node.format];
    const r = m[1].toUpperCase().charCodeAt(0) - 65;
    const c = Number(m[2]) - 1;
    return r < rows && c < cols ? r * cols + c : -1;
  })();
  const w: Well | undefined = node.wells[idx];

  const recolorWellsWithRamp = (low: Hex, high: Hex, minV: number, maxV: number): Well[] => {
    const lo = hexToOklab(low);
    const hi = hexToOklab(high);
    const span = maxV - minV || 1;
    return node.wells.map((well) => {
      if (well.status !== "ok" || well.value === null) return well;
      const t = Math.max(0, Math.min(1, (well.value - minV) / span));
      return {
        ...well,
        fill: oklabToHex([lo[0] + (hi[0] - lo[0]) * t, lo[1] + (hi[1] - lo[1]) * t, lo[2] + (hi[2] - lo[2]) * t]),
      };
    });
  };

  const handleFormatChange = (nextFormat: PlateFormat) => {
    if (nextFormat === node.format) return;
    A.updateNode(
      {
        ...node,
        format: nextFormat,
        wells: Array.from({ length: nextFormat }, () => ({ value: null, status: "missing" as const, fill: null })),
      },
      `Change plate to ${nextFormat}-well`,
    );
  };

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

  const ramp = node.colorRamp ?? { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 100 };

  return (
    <section className="insp-section" data-testid="design-plate">
      <h3>Microplate</h3>
      <div className="stack" style={{ gap: 8 }}>
        <Picker
          ariaLabel="Plate format"
          value={node.format}
          options={PLATE_FORMAT_OPTIONS}
          onChange={handleFormatChange}
        />

        <div className="grid2">
          <NumField
            label="Min"
            unit=""
            value={ramp.min ?? 0}
            onCommit={(min) =>
              A.updateNode(
                {
                  ...node,
                  colorEncoding: "continuous",
                  colorRamp: { ...ramp, min },
                  wells: recolorWellsWithRamp(ramp.low, ramp.high, min, ramp.max ?? 100),
                },
                "Plate scale min",
              )
            }
          />
          <NumField
            label="Max"
            unit=""
            value={ramp.max ?? 100}
            onCommit={(max) =>
              A.updateNode(
                {
                  ...node,
                  colorEncoding: "continuous",
                  colorRamp: { ...ramp, max },
                  wells: recolorWellsWithRamp(ramp.low, ramp.high, ramp.min ?? 0, max),
                },
                "Plate scale max",
              )
            }
          />
        </div>

        <label className="field">
          <span className="k">Units</span>
          <input
            value={node.units ?? ""}
            placeholder="e.g. Viab. (%)"
            aria-label="Colorbar units"
            onChange={(e) => A.updateNode({ ...node, units: e.target.value }, "Plate units")}
          />
        </label>

        <ToggleSwitch
          label="Show colorbar"
          checked={Boolean(node.showColorbar)}
          testId="plate-colorbar-toggle"
          onChange={(showColorbar) => A.updateNode({ ...node, showColorbar }, showColorbar ? "Show colorbar" : "Hide colorbar")}
        />

        <div>
          <h4 style={{ marginBottom: 6 }}>Colormap</h4>
          <div className="swatch-strip">
            {PLATE_COLORMAPS.map((cm) => (
              <button
                key={cm.id}
                type="button"
                className={`swatch-btn ${ramp.high.toUpperCase() === cm.high.toUpperCase() ? "active" : ""}`}
                style={{ background: `linear-gradient(135deg, ${cm.low}, ${cm.high})` }}
                title={cm.label}
                aria-label={cm.label}
                onClick={() =>
                  A.updateNode(
                    {
                      ...node,
                      colorEncoding: "continuous",
                      colorRamp: { ...ramp, low: cm.low, high: cm.high },
                      wells: recolorWellsWithRamp(cm.low, cm.high, ramp.min ?? 0, ramp.max ?? 100),
                    },
                    `Colormap: ${cm.label}`,
                  )
                }
              />
            ))}
          </div>
        </div>

        <small className="mono">
          {okCount}/{node.format} populated · {node.sourceId ? "bound snapshot" : "editable"}
        </small>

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
      </div>
    </section>
  );
}

function LabwareDesign({ node }: { node: Extract<SceneNode, { type: "labware" }> }) {
  const put = (next: Extract<SceneNode, { type: "labware" }>, label = "Edit labware") => A.updateNode(next, label);
  const preview = (next: Extract<SceneNode, { type: "labware" }>) => A.previewNode(next);
  return (
    <section className="insp-section">
      <h3>Labware</h3>
      <Picker ariaLabel="Labware kind" value={node.kind} options={LABWARE_OPTIONS} onChange={(kind) => put({ ...node, kind }, "Labware kind")} />
      <RangeRow
        label={node.kind === "syringe" ? "Plunger" : "Fill"}
        value={Math.round(node.fraction * 100)}
        min={0}
        max={100}
        step={1}
        unit="%"
        onChange={(v, commit) => (commit ? put : preview)({ ...node, fraction: v / 100 })}
      />
    </section>
  );
}

function LinkedPanelDesign({ node }: { node: Extract<SceneNode, { type: "linked_panel" }> }) {
  const d = docStore.doc;
  const src = d.provenance[node.sourceId];
  const ev = src?.history.at(-1);
  const s = minScale(worldMatrix(d, node.id));
  const px = ev?.media.nativePx;
  const dpi = px ? [(px[0] * 25.4) / (node.widthMm * s), (px[1] * 25.4) / (node.heightMm * s)] : null;
  const cached = ev ? assets.has(ev.media.sha256) : false;
  const embedded = isEmbeddedLinkedPanel(d, node);
  return (
    <section className="insp-section">
      <h3>Linked panel</h3>
      <small>
        {src?.selector.app} · {src?.selector.kind} · {src?.selector.file}
      </small>
      <div className="row" style={{ marginTop: 6, flexWrap: "wrap", justifyContent: "flex-start" }}>
        <span className={`tag ${cached ? "green" : "danger"}`}>{cached ? "Cached" : "Missing"}</span>
        {embedded && <span className="tag">Embedded</span>}
        <span className="tag mono">{dpi ? `${dpi[0].toFixed(0)} DPI` : "—"}</span>
      </div>
      <button
        type="button"
        className="secondary sm"
        style={{ width: "100%", marginTop: 10 }}
        disabled={!ev?.media.umPerPx}
        title={ev?.media.umPerPx ? undefined : "Missing calibration disables bar creation"}
        onClick={() => A.addBrush("scalebar")}
      >
        Add 50 µm scale bar
      </button>
    </section>
  );
}

function DataPlotDesign({ node }: { node: DataBoundPlotNode }) {
  const [rawDelimited, setRawDelimited] = useState("");
  const [parseFeedback, setParseFeedback] = useState<string | null>(null);
  const put = (next: DataBoundPlotNode, label = "Edit data plot") => A.updateNode(next, label);
  const totalPoints = node.series.reduce((acc, s) => acc + s.points.length, 0);

  const applyOkabeIto = () => {
    if (node.series.length === 0) return;
    const series = node.series.map((s, idx) => ({
      ...s,
      color: OKABE_ITO_DATA_PALETTE[idx % OKABE_ITO_DATA_PALETTE.length],
    }));
    put({ ...node, series }, "Apply Okabe-Ito Palette");
  };

  const applyDelimitedData = () => {
    const parsed = parseDataPlotCsvTsv(rawDelimited);
    if (parsed.series.length === 0 || parsed.rowCount === 0) {
      setParseFeedback("No valid numeric x,y rows found.");
      return;
    }
    const next: DataBoundPlotNode = {
      ...node,
      series: parsed.series,
      sourceFile: parsed.format === "tsv" ? "pasted-data.tsv" : "pasted-data.csv",
      sourceSha256: parsed.sha256,
    };
    if (!next.xLabel && parsed.xLabel) next.xLabel = parsed.xLabel;
    if (!next.yLabel && parsed.yLabel) next.yLabel = parsed.yLabel;
    put(next, "Apply CSV / TSV Data");
    setParseFeedback(`Loaded ${parsed.rowCount} rows across ${parsed.series.length} series (SHA-256 ${parsed.sha256.slice(0, 8)})`);
  };

  return (
    <section className="insp-section" data-testid="design-data-plot">
      <div className="row" style={{ marginBottom: 8 }}>
        <h3>Data Plot</h3>
        <span className="tag mono">
          {node.series.length}s · {totalPoints} pts
        </span>
      </div>

      <div className="stack" style={{ gap: 8 }}>
        <Picker
          ariaLabel="Plot type"
          triggerTestId="data-plot-kind-picker"
          value={node.plotKind}
          options={DATA_PLOT_KIND_OPTIONS}
          onChange={(plotKind) => put({ ...node, plotKind }, `Plot type: ${plotKind}`)}
        />

        <label className="field">
          <span className="k">Title</span>
          <input
            value={node.title ?? ""}
            placeholder="Plot title"
            aria-label="Plot title"
            data-testid="data-plot-title-input"
            onChange={(e) => {
              const val = e.target.value;
              if (val.length === 0) {
                const { title: _t, ...rest } = node;
                void _t;
                put(rest, "Clear plot title");
              } else {
                put({ ...node, title: val.slice(0, 240) }, "Plot title");
              }
            }}
          />
        </label>

        <div className="grid2">
          <label className="field">
            <span className="k">X</span>
            <input
              value={node.xLabel ?? ""}
              placeholder="X axis label"
              aria-label="X axis label"
              data-testid="data-plot-xlabel-input"
              onChange={(e) => {
                const val = e.target.value;
                if (val.length === 0) {
                  const { xLabel: _x, ...rest } = node;
                  void _x;
                  put(rest, "Clear X label");
                } else {
                  put({ ...node, xLabel: val.slice(0, 120) }, "X axis label");
                }
              }}
            />
          </label>
          <label className="field">
            <span className="k">Y</span>
            <input
              value={node.yLabel ?? ""}
              placeholder="Y axis label"
              aria-label="Y axis label"
              data-testid="data-plot-ylabel-input"
              onChange={(e) => {
                const val = e.target.value;
                if (val.length === 0) {
                  const { yLabel: _y, ...rest } = node;
                  void _y;
                  put(rest, "Clear Y label");
                } else {
                  put({ ...node, yLabel: val.slice(0, 120) }, "Y axis label");
                }
              }}
            />
          </label>
        </div>

        <ToggleSwitch
          label="Show individual points"
          checked={node.showIndividuals !== false}
          testId="data-plot-individuals-toggle"
          onChange={(showIndividuals) => put({ ...node, showIndividuals }, "Toggle individual points")}
        />
        <ToggleSwitch
          label="Show trend line"
          checked={Boolean(node.showTrend)}
          testId="data-plot-trend-toggle"
          onChange={(showTrend) => put({ ...node, showTrend }, "Toggle trend line")}
        />
        <ToggleSwitch
          label="Show legend"
          checked={node.showLegend !== false}
          testId="data-plot-legend-toggle"
          onChange={(showLegend) => put({ ...node, showLegend }, "Toggle legend")}
        />

        <button
          type="button"
          className="secondary sm"
          data-testid="data-plot-okabe-ito-btn"
          style={{ width: "100%" }}
          onClick={applyOkabeIto}
        >
          Apply Okabe-Ito Palette
        </button>

        <div style={{ marginTop: 4 }}>
          <h4 style={{ marginBottom: 4 }}>Paste CSV / TSV Data</h4>
          <textarea
            rows={4}
            value={rawDelimited}
            aria-label="Paste CSV or TSV data"
            data-testid="data-plot-csv-input"
            placeholder={"x,y,group,label\n1.4,4.2,Treated,TP53\n-1.8,3.9,Control,MYC"}
            style={{
              width: "100%",
              resize: "vertical",
              fontFamily: "var(--mono)",
              fontSize: 11,
              padding: "6px 8px",
              borderRadius: 6,
              border: "1px solid var(--line)",
              background: "var(--lift)",
              color: "var(--text)",
              boxSizing: "border-box",
            }}
            onChange={(e) => setRawDelimited(e.target.value)}
            onKeyDown={(e) => e.stopPropagation()}
          />
          <button
            type="button"
            className="primary sm"
            data-testid="data-plot-csv-apply"
            style={{ width: "100%", marginTop: 6 }}
            disabled={rawDelimited.trim().length === 0}
            onClick={applyDelimitedData}
          >
            Apply CSV / TSV Data
          </button>
          {parseFeedback && (
            <small className="mono" style={{ marginTop: 4, display: "block" }}>
              {parseFeedback}
            </small>
          )}
        </div>

        {(node.sourceFile || node.sourceSha256) && (
          <small className="mono muted" data-testid="data-plot-provenance">
            {node.sourceFile ? `${node.sourceFile}` : "data"}
            {node.sourceSha256 ? ` · sha256:${node.sourceSha256.slice(0, 10)}` : ""}
          </small>
        )}
      </div>
    </section>
  );
}

function GroupDesign({ node }: { node: Extract<SceneNode, { type: "group" }> }) {
  const put = (next: Extract<SceneNode, { type: "group" }>, label = "Edit panel") => A.updateNode(next, label);
  if (!node.panel) {
    return (
      <section className="insp-section">
        <h3>Group</h3>
        <small>{node.children.length} objects · exports as a named SVG group</small>
      </section>
    );
  }
  return (
    <section className="insp-section">
      <h3>Panel {node.panel.letter}</h3>
      <div className="grid2">
        <label className="field">
          <span className="k">Letter</span>
          <input
            value={node.panel.letter}
            aria-label="Panel letter"
            onChange={(e) => put({ ...node, panel: { ...node.panel!, letter: e.target.value.slice(0, 3) } }, "Panel letter")}
          />
        </label>
        <NumField
          label="Label"
          unit="pt"
          value={node.panel.labelPt}
          min={4}
          step={0.5}
          onCommit={(v) => put({ ...node, panel: { ...node.panel!, labelPt: v } }, "Panel label size")}
        />
      </div>
      <small style={{ marginTop: 6 }}>{node.children.length} clipped children</small>
      <button type="button" className="secondary sm" style={{ width: "100%", marginTop: 8 }} onClick={() => void A.linkLocalImage(null)}>
        Link PNG into panel…
      </button>
    </section>
  );
}

// ---------------- Arrange Section (8 Align/Distribute + Group/Ungroup + Z-Order) ----------------
function ArrangeSection({ nodes }: { nodes: SceneNode[] }) {
  const locked = nodes.some((n) => n.locked);
  const canDistribute = nodes.filter((n) => hasPose(n) && !n.locked).length >= 3;
  const hasGroup = nodes.some((n) => n.type === "group" && n.panel === null && !n.locked);
  const canGroup = nodes.filter((n) => !n.locked && !(n.type === "group" && n.panel !== null)).length >= 2;

  return (
    <section className="insp-section" data-testid="design-arrange">
      <h3>Arrange</h3>
      <div className="arrange-grid">
        {(
          [
            ["left", AlignStartVertical, "Align left"],
            ["center-x", AlignCenterVertical, "Align center horizontally"],
            ["right", AlignEndVertical, "Align right"],
            ["top", AlignStartHorizontal, "Align top"],
            ["center-y", AlignCenterHorizontal, "Align middle vertically"],
            ["bottom", AlignEndHorizontal, "Align bottom"],
            ["distribute-h", AlignHorizontalSpaceAround, "Distribute horizontally (≥3)"],
            ["distribute-v", AlignVerticalSpaceAround, "Distribute vertically (≥3)"],
          ] as const
        ).map(([act, Icon, title]) => {
          const isDist = act.startsWith("distribute");
          return (
            <button
              key={act}
              type="button"
              className="secondary icon-cell"
              disabled={locked || (isDist && !canDistribute)}
              title={title}
              aria-label={title}
              onClick={() => void A.alignSelection(act)}
            >
              <Icon size={14} />
            </button>
          );
        })}
      </div>

      <div className="grid2" style={{ marginTop: 8 }}>
        <button
          type="button"
          className="secondary sm"
          disabled={!canGroup}
          title="Group Selection (⌘G)"
          onClick={() => void A.groupSelection()}
        >
          <Group size={13} /> Group
        </button>
        <button
          type="button"
          className="secondary sm"
          disabled={!hasGroup}
          title="Ungroup Selection (⌘⇧G)"
          onClick={() => void A.ungroupSelection()}
        >
          <Ungroup size={13} /> Ungroup
        </button>
      </div>

      <div className="arrange-z-row" style={{ marginTop: 8 }}>
        <button type="button" className="secondary xs grow" disabled={locked} title="Send to Back (⌘⇧[)" onClick={() => void A.arrangeSelection("back")}>
          <ArrowDownToLine size={12} /> Back
        </button>
        <button type="button" className="secondary xs grow" disabled={locked} title="Send Backward (⌘[)" onClick={() => void A.arrangeSelection("backward")}>
          <ArrowDown size={12} /> Bwd
        </button>
        <button type="button" className="secondary xs grow" disabled={locked} title="Bring Forward (⌘])" onClick={() => void A.arrangeSelection("forward")}>
          <ArrowUp size={12} /> Fwd
        </button>
        <button type="button" className="secondary xs grow" disabled={locked} title="Bring to Front (⌘⇧])" onClick={() => void A.arrangeSelection("front")}>
          <ArrowUpToLine size={12} /> Front
        </button>
      </div>
    </section>
  );
}

// =========================================================================================
// TAB 2: CANVAS (All 16 Journal Presets, Build Plate, Paper, Color Harmony, Grid/Snap, CVD)
// =========================================================================================
const ALL_16_PRESETS: Preset[] = [
  "nature-2col",
  "nature-1col",
  "science-3col",
  "science-2col",
  "science-1col",
  "science-compact-1col",
  "cell-2col",
  "cell-1col",
  "cell-graphical-abstract",
  "elsevier-graphical-abstract",
  "pnas",
  "elife",
  "plos-pace",
  "nih-r01",
  "biorxiv",
  "poster-48x36",
];

function CanvasTab() {
  const d = useDoc().doc;
  const target = useStudio((s) => s.target);
  const showGrid = useStudio((s) => s.showGrid);
  const snapEnabled = useStudio((s) => s.snapEnabled);
  const proof = useStudio((s) => s.proof);
  const renderStyle = useStudio((s) => s.renderStyle);
  const spec = JOURNAL_SPECS[d.journalPreset];
  const [pending, setPending] = useState<Preset | null>(null);
  const next = pending ? JOURNAL_SPECS[pending] : null;

  const presetOptions = useMemo<PickerOption<Preset>[]>(
    () =>
      ALL_16_PRESETS.map((p) => {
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
          subtitle: `${s.widthMm} mm · min ${s.minFontPt} pt · safe ≤ ${s.safeHeightMm} mm`,
        };
      }),
    [],
  );

  return (
    <>
      <section className="insp-section" data-testid="canvas-journal-section">
        <h3>Journal preset</h3>
        <Picker
          ariaLabel="Journal preset"
          triggerTestId="journal-preset-picker"
          listTestId="journal-preset-listbox"
          value={pending ?? d.journalPreset}
          options={presetOptions}
          onChange={(p) => setPending(p === d.journalPreset ? null : p)}
        />
        {next && pending !== d.journalPreset && (
          <div className="inspector-preview-strip" data-testid="preset-preview-panel">
            <small style={{ fontWeight: 600, color: "var(--text)" }}>Preview reflow</small>
            <small className="mono" style={{ marginTop: 3 }}>
              {spec.widthMm} → {next.widthMm} mm · {formatJournalBadge(d.journalPreset)} → {formatJournalBadge(pending!)}
            </small>
            <div className="row" style={{ marginTop: 8, gap: 6 }}>
              <button
                type="button"
                className="primary sm grow"
                onClick={() => {
                  if (pending) A.setPreset(pending);
                  setPending(null);
                }}
              >
                Apply
              </button>
              <button type="button" className="secondary sm" onClick={() => setPending(null)}>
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
        <small className="mono" style={{ marginTop: 6 }}>
          Type ≥ {spec.minFontPt} pt · {formatJournalBadge(d.journalPreset)} · {spec.targetDpi} DPI
        </small>

        <button
          type="button"
          className="secondary"
          data-testid="inspector-build-plate-btn"
          style={{ width: "100%", marginTop: 10 }}
          onClick={() => studio.set({ plateBuilderOpen: true })}
        >
          <LayoutGrid size={14} />
          Build Journal Plate…
        </button>
      </section>

      <section className="insp-section">
        <h3>Artboard paper</h3>
        <div className="segment" role="group" aria-label="Artboard paper">
          <button
            type="button"
            className={d.artboard.backgroundHex === "#FFFFFF" ? "active" : ""}
            onClick={() => A.setArtboardBackground("#FFFFFF")}
          >
            <span className="swatch-mini" style={{ background: "#FFFFFF" }} />
            Print White
          </button>
          <button
            type="button"
            className={d.artboard.backgroundHex === "#0F172A" ? "active" : ""}
            onClick={() => A.setArtboardBackground("#0F172A")}
          >
            <span className="swatch-mini" style={{ background: "#161513" }} />
            Dark Slide
          </button>
        </div>
        {d.journalPreset === "plos-pace" && d.artboard.backgroundHex !== "#FFFFFF" && (
          <small className="amber" style={{ marginTop: 6 }}>
            PLOS PACE requires Print White paper.
          </small>
        )}

        <h4 style={{ marginTop: 10, marginBottom: 6 }}>Primitive style</h4>
        <div className="segment" role="group" aria-label="Primitive rendering style" data-testid="canvas-render-style">
          <button
            type="button"
            className={renderStyle === "editorial" ? "active" : ""}
            onClick={() => studio.set({ renderStyle: "editorial" })}
          >
            Editorial Flat
          </button>
          <button
            type="button"
            className={renderStyle === "studio" ? "active" : ""}
            onClick={() => studio.set({ renderStyle: "studio" })}
          >
            Studio 3D
          </button>
        </div>
      </section>

      <ColorHarmonySection />

      <section className="insp-section">
        <h3>Guides &amp; Proof</h3>
        <ToggleSwitch label="1 mm artboard grid" checked={showGrid} testId="canvas-grid-toggle" onChange={(v) => studio.set({ showGrid: v })} />
        <ToggleSwitch label="Snap to objects & edges" checked={snapEnabled} testId="canvas-snap-toggle" onChange={(v) => studio.set({ snapEnabled: v })} />

        <h4 style={{ marginTop: 10, marginBottom: 6 }}>CVD &amp; CMYK soft-proof (view only)</h4>
        <div className="segment" role="group" aria-label="CVD soft proof" data-testid="canvas-cvd-proof">
          {(
            [
              ["off", "Off"],
              ["protanopia", "Protan"],
              ["deuteranopia", "Deutan"],
              ["grayscale", "Gray"],
              ["cmyk", "CMYK"],
            ] as [Proof, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              className={proof === id ? "active" : ""}
              data-testid={`proof-btn-${id}`}
              onClick={() => studio.set({ proof: id })}
            >
              {label}
            </button>
          ))}
        </div>
      </section>

      <section className="insp-section">
        <h3>Output target</h3>
        <div className="segment" role="group" aria-label="Output format">
          {(["svg", "pdf", "png", "tiff"] as const).map((fmt) => (
            <button
              key={fmt}
              type="button"
              className={target.format === fmt ? "active" : ""}
              onClick={() =>
                studio.set({
                  target: { format: fmt, dpi: fmt === "png" || fmt === "tiff" ? (target.dpi ?? 300) : null },
                })
              }
            >
              {fmt.toUpperCase()}
            </button>
          ))}
        </div>
        {(target.format === "png" || target.format === "tiff") && (
          <div className="segment" style={{ marginTop: 8 }} role="group" aria-label="Raster DPI">
            {([300, 600] as const).map((dpi) => (
              <button
                key={dpi}
                type="button"
                className={target.dpi === dpi ? "active" : ""}
                onClick={() => studio.set({ target: { format: target.format, dpi } })}
              >
                {dpi} DPI
              </button>
            ))}
          </div>
        )}
        <small style={{ marginTop: 6 }}>
          Reviewer #2 audits this exact target{target.dpi ? ` at ${target.dpi} DPI` : ""}.
        </small>
      </section>
    </>
  );
}

function ColorHarmonySection() {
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
      const popH = popRef.current?.offsetHeight ?? 300;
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

  useEffect(() => () => A.previewTheme(null), []);

  return (
    <section className="insp-section">
      <h3>Color harmony</h3>
      <button
        ref={triggerRef}
        type="button"
        className="picker-trigger"
        data-testid="theme-picker-trigger"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Color harmony: ${PALETTE_LABEL[d.theme.paletteId]}`}
        onClick={() => (open ? closePopover(false) : setOpen(true))}
      >
        <span className="picker-trigger-content">
          <span className="picker-swatches" aria-hidden="true">
            {d.theme.slots.map((c, i) => (
              <span key={i} className="swatch-mini" style={{ background: c }} />
            ))}
          </span>
          <span className="picker-trigger-label">{PALETTE_LABEL[d.theme.paletteId]}</span>
        </span>
        <ChevronDown size={14} className={`picker-chevron ${open ? "open" : ""}`} aria-hidden="true" />
      </button>

      {open &&
        createPortal(
          <div
            ref={popRef}
            className="picker-listbox"
            role="listbox"
            aria-label="Color harmonies"
            data-picker-open="true"
            data-testid="theme-picker-list"
            style={{ position: "fixed", left: pos.left, top: pos.top, width: pos.width, zIndex: 96 }}
            onMouseLeave={() => A.previewTheme(null)}
          >
            <small style={{ padding: "4px 8px 6px" }}>Hover to preview · click to apply</small>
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
                  <span className="picker-option-check" aria-hidden="true">
                    {selected ? <Check size={14} /> : null}
                  </span>
                  <span className="picker-option-main">
                    <span className="picker-swatches" aria-hidden="true">
                      {PALETTES[p].slots.map((c, i) => (
                        <span key={i} className="swatch-mini" style={{ background: c }} />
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
              <span className="picker-option-check" aria-hidden="true" />
              <span className="picker-option-main">
                <span className="picker-option-label">Restore Original Shaded Artwork</span>
              </span>
            </button>
          </div>,
          document.body,
        )}
    </section>
  );
}

// =========================================================================================
// TAB 3: LAYERS (Frontmost-first, 32 px rows, 16 px nesting, disclosure, rename, dup, reorder)
// =========================================================================================
function LayerThumb({ node }: { node: SceneNode }) {
  if (node.type === "icon") {
    const url = iconSvgUrl(node.iconId);
    if (url) return <img src={url} alt="" className="layer-thumb-img" draggable={false} />;
    return <Image size={13} className="muted" />;
  }
  switch (node.type) {
    case "parametric_membrane":
      return <Waves size={13} className="muted" />;
    case "parametric_dna":
      return <Dna size={13} className="muted" />;
    case "parametric_protein":
      return <Atom size={13} className="muted" />;
    case "microplate":
      return <Grid3x3 size={13} className="muted" />;
    case "data_plot":
      return <BarChart3 size={13} className="muted" />;
    case "connector":
      return <MoveUpRight size={13} className="muted" />;
    case "text":
      return <Type size={13} className="muted" />;
    case "group":
      return node.panel ? <LayoutGrid size={13} className="muted" /> : <Folder size={13} className="muted" />;
    default:
      return <Shapes size={13} className="muted" />;
  }
}

function LayersTab() {
  const d = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const [collapsed, setCollapsed] = useState<Set<Id>>(() => new Set());
  const [renamingId, setRenamingId] = useState<Id | null>(null);
  const [renameVal, setRenameVal] = useState("");
  const [dragId, setDragId] = useState<Id | null>(null);

  const toggleCollapse = (id: Id) => {
    setCollapsed((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const commitRename = (n: SceneNode) => {
    const trimmed = renameVal.trim();
    setRenamingId(null);
    if (trimmed && trimmed !== n.name) {
      A.commit([{ op: "put", node: { ...n, name: trimmed } }], "Rename layer");
    }
  };

  const renderNodeRow = (id: Id, depth: number, idxInVisual: number, siblingCount: number): React.ReactNode => {
    const n = d.nodes[id];
    if (!n) return null;
    const isSel = selection.includes(id);
    const isGroup = n.type === "group";
    const isCollapsed = isGroup && collapsed.has(id);
    const displayLabel = n.type === "group" && n.panel ? `Panel ${n.panel.letter}` : n.name;

    return (
      <div key={id}>
        <div
          className={`layer-row ${isSel ? "active" : ""} ${!n.visible ? "is-hidden" : ""}`}
          style={{ paddingLeft: 10 + depth * 16 }}
          draggable
          data-testid={`layer-row-${id}`}
          onDragStart={(e) => {
            setDragId(id);
            e.dataTransfer.effectAllowed = "move";
          }}
          onDragOver={(e) => {
            if (dragId && dragId !== id) e.preventDefault();
          }}
          onDrop={(e) => {
            e.preventDefault();
            if (dragId && dragId !== id) A.reorderNodeWithinParent(dragId, id);
            setDragId(null);
          }}
          onDragEnd={() => setDragId(null)}
        >
          {isGroup ? (
            <button
              type="button"
              className="icon xs"
              aria-label={isCollapsed ? "Expand group" : "Collapse group"}
              onClick={() => toggleCollapse(id)}
            >
              {isCollapsed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
            </button>
          ) : (
            <span className="layer-disclosure-spacer" aria-hidden="true" />
          )}

          <span className="layer-thumb" aria-hidden="true">
            <LayerThumb node={n} />
          </span>

          {renamingId === id ? (
            <input
              autoFocus
              className="layer-rename-input grow"
              value={renameVal}
              aria-label="Rename layer"
              onChange={(e) => setRenameVal(e.target.value)}
              onBlur={() => commitRename(n)}
              onKeyDown={(e) => {
                e.stopPropagation();
                if (e.key === "Enter") commitRename(n);
                if (e.key === "Escape") setRenamingId(null);
              }}
            />
          ) : (
            <button
              type="button"
              className="layer-name-btn grow"
              title={`${displayLabel} (${n.type}) — double-click to rename`}
              onClick={(e) => {
                const next = e.shiftKey
                  ? selection.includes(id)
                    ? selection.filter((x) => x !== id)
                    : [...selection, id]
                  : [id];
                studio.set({ selection: next, inspectorTab: "layers" });
              }}
              onDoubleClick={() => {
                setRenamingId(id);
                setRenameVal(n.name);
              }}
            >
              <span className="truncate">{displayLabel}</span>
            </button>
          )}

          <div className="layer-actions">
            {isSel && (
              <>
                <button
                  type="button"
                  className="icon xs"
                  disabled={idxInVisual === 0}
                  title="Bring forward"
                  aria-label="Bring forward"
                  onClick={() => A.moveNodeVisualOrder(id, -1)}
                >
                  <ArrowUp size={12} />
                </button>
                <button
                  type="button"
                  className="icon xs"
                  disabled={idxInVisual >= siblingCount - 1}
                  title="Send backward"
                  aria-label="Send backward"
                  onClick={() => A.moveNodeVisualOrder(id, 1)}
                >
                  <ArrowDown size={12} />
                </button>
                <button
                  type="button"
                  className="icon xs"
                  title="Duplicate"
                  aria-label="Duplicate layer"
                  onClick={() => A.duplicateNodeById(id)}
                >
                  <Copy size={12} />
                </button>
              </>
            )}
            <button
              type="button"
              className="icon xs"
              aria-label={n.visible ? "Hide" : "Show"}
              title={n.visible ? "Hide" : "Show"}
              onClick={() => A.commit([{ op: "put", node: { ...n, visible: !n.visible } }], n.visible ? "Hide" : "Show")}
            >
              {n.visible ? <Eye size={13} /> : <EyeOff size={13} />}
            </button>
            <button
              type="button"
              className="icon xs"
              aria-label={n.locked ? "Unlock" : "Lock"}
              title={n.locked ? "Unlock" : "Lock"}
              onClick={() => A.commit([{ op: "put", node: { ...n, locked: !n.locked } }], n.locked ? "Unlock" : "Lock")}
            >
              {n.locked ? <Lock size={13} /> : <Unlock size={13} />}
            </button>
          </div>
        </div>
        {isGroup &&
          !isCollapsed &&
          [...n.children].reverse().map((cid, ci, arr) => renderNodeRow(cid, depth + 1, ci, arr.length))}
      </div>
    );
  };

  return (
    <div data-testid="layers-tree">
      {[...d.layers].reverse().map((l) => {
        const frontFirst = [...l.roots].reverse();
        return (
          <div key={l.id} className="layer-group">
            <div className="layer-group-head">
              <h4>{l.name}</h4>
              <span className="mono muted" style={{ fontSize: 10 }}>
                {l.roots.length} · front → back
              </span>
            </div>
            {frontFirst.map((rid, ri) => renderNodeRow(rid, 0, ri, frontFirst.length))}
          </div>
        );
      })}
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
    if (x) {
      b = b
        ? {
            x: Math.min(b.x, x.x),
            y: Math.min(b.y, x.y),
            w: Math.max(b.x + b.w, x.x + x.w) - Math.min(b.x, x.x),
            h: Math.max(b.y + b.h, x.y + x.h) - Math.min(b.y, x.y),
          }
        : x;
    }
  }
  return b ? `${b.w.toFixed(1)} × ${b.h.toFixed(1)} mm` : "—";
}
