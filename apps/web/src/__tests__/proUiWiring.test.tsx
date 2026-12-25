import { isValidElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

/**
 * Minimal client renderer for the node test environment (no DOM library is installed).
 * `renderToStaticMarkup` never runs effects or event handlers, so blur, focus, and drag
 * behavior needs real state, refs, and effects. While a tree is mounted, the hooks below read
 * per-component slots; otherwise they fall through to React.
 */
const harness = vi.hoisted(() => {
  type Slot = { value?: unknown; deps?: readonly unknown[]; cleanup?: (() => void) | void };
  type Fiber = { slots: Slot[]; cursor: number; seen: boolean };
  const changed = (a?: readonly unknown[], b?: readonly unknown[]) =>
    !a || !b || a.length !== b.length || a.some((v, i) => !Object.is(v, b[i]));
  return {
    fiber: null as Fiber | null,
    effects: [] as (() => void)[],
    dirty: false,
    slot(init: () => Slot): Slot {
      const f = this.fiber!;
      return (f.slots[f.cursor++] ??= init());
    },
    useState(init: unknown) {
      const slot = this.slot(() => ({ value: typeof init === "function" ? (init as () => unknown)() : init }));
      const set = (next: unknown) => {
        const value = typeof next === "function" ? (next as (p: unknown) => unknown)(slot.value) : next;
        if (Object.is(value, slot.value)) return;
        slot.value = value;
        this.dirty = true;
      };
      return [slot.value, set];
    },
    useRef(init: unknown) {
      return this.slot(() => ({ value: { current: init } })).value;
    },
    useMemo(fn: () => unknown, deps?: readonly unknown[]) {
      const slot = this.slot(() => ({}));
      if (changed(slot.deps, deps)) Object.assign(slot, { value: fn(), deps });
      return slot.value;
    },
    useEffect(fn: () => (() => void) | void, deps?: readonly unknown[]) {
      const slot = this.slot(() => ({}));
      if (!changed(slot.deps, deps)) return;
      slot.deps = deps;
      this.effects.push(() => {
        slot.cleanup?.();
        slot.cleanup = fn();
      });
    },
  };
});

vi.mock("react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react")>();
  type Any = (...args: never[]) => unknown;
  const route = (fake: Any, real: Any) => (...args: unknown[]) => (harness.fiber ? fake : real)(...(args as never[]));
  return {
    ...actual,
    useState: route(harness.useState.bind(harness), actual.useState),
    useRef: route(harness.useRef.bind(harness), actual.useRef),
    useMemo: route(harness.useMemo.bind(harness), actual.useMemo),
    useEffect: route(harness.useEffect.bind(harness), actual.useEffect),
    useLayoutEffect: route(harness.useEffect.bind(harness), actual.useLayoutEffect),
    useId: route(() => "test-id", actual.useId),
    useSyncExternalStore: <T,>(
      subscribe: (onStoreChange: () => void) => () => void,
      getSnapshot: () => T,
      getServerSnapshot?: () => T,
    ) => (harness.fiber ? getSnapshot() : actual.useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot ?? getSnapshot)),
  };
});

const saveFileMock = vi.hoisted(() => vi.fn());
const downloadBlobMock = vi.hoisted(() => vi.fn());
vi.mock("../bridge/platform", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../bridge/platform")>()),
  saveFile: saveFileMock,
  downloadBlob: downloadBlobMock,
}));

import { emptyDoc, insertEdits, makeShape, makeText, makeVectorPath } from "../scene/factory";
import { applyEdits } from "../scene/store";
import type {
  ArtboardSpec,
  Credit,
  FigSmithDocV1,
  GroupNode,
  LinkedPanelNode,
  Report,
  ShapeNode,
  SymbolDef,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import { docStore, studio } from "../state/studio";
import { CanvasToolDock } from "../ui/CanvasToolDock";
import { ExportHubDialog } from "../ui/ExportHubDialog";
import { GlobalRecolorDialog } from "../ui/GlobalRecolorDialog";
import { LeftDock } from "../ui/LeftDock";
import {
  AltDistancesOverlay,
  IsolationModeBanner,
  KeyObjectOutlineOverlay,
  ProVectorToolOverlay,
  SmartGuidesOverlay,
} from "../ui/Overlays";
import {
  CmykSwatchBadge,
  ProInspectorSections,
  RichTypographyProControls,
} from "../ui/ProInspectorSections";
import { TransformInspector } from "../ui/TransformInspector";

type HostProps = Record<string, unknown> & { children?: ReactNode };
type HostNode = { props: HostProps; focus: ReturnType<typeof vi.fn> };

/** Portals and overlays that no test here opens; expanding them would need context support. */
const SKIPPED_COMPONENTS = new Set(["RichTooltip"]);

/** Mount a tree with working state, refs, effects, and keyed remounts. */
function mount(initial: ReactElement) {
  type Fiber = NonNullable<typeof harness.fiber>;
  const fibers = new Map<string, Fiber>();
  const focusSpies = new Map<string, HostNode["focus"]>();
  let element = initial;
  let hosts: HostNode[] = [];

  const visit = (node: ReactNode, path: string): void => {
    if (Array.isArray(node)) {
      node.forEach((child, i) => visit(child, `${path}/${(isValidElement(child) && child.key) || i}`));
      return;
    }
    if (!isValidElement<HostProps>(node)) return;
    const { type, props } = node;
    if (typeof type === "function") {
      if (SKIPPED_COMPONENTS.has(type.name)) return visit(props.children, `${path}/children`);
      const key = `${path}<${type.name}#${node.key ?? ""}>`;
      const fiber = fibers.get(key) ?? { slots: [], cursor: 0, seen: true };
      fibers.set(key, fiber);
      Object.assign(fiber, { cursor: 0, seen: true });
      const parent = harness.fiber;
      harness.fiber = fiber;
      let out: ReactNode;
      try {
        out = (type as (p: HostProps) => ReactNode)(props);
      } finally {
        harness.fiber = parent;
      }
      return visit(out, key);
    }
    if (typeof type === "string") {
      const focus = focusSpies.get(path) ?? vi.fn();
      focusSpies.set(path, focus);
      hosts.push({ props, focus });
      const ref = props.ref as { current: unknown } | ((el: unknown) => void) | undefined;
      if (typeof ref === "function") ref({ focus });
      else if (ref) ref.current = { focus };
    }
    visit(props.children, `${path}/c`);
  };

  const unmountFiber = (key: string, fiber: Fiber) => {
    fibers.delete(key);
    fiber.slots.forEach((slot) => slot.cleanup?.());
  };
  const flush = () => {
    for (let pass = 0; ; pass++) {
      if (pass > 20) throw new Error("Component did not settle");
      harness.dirty = false;
      hosts = [];
      fibers.forEach((f) => (f.seen = false));
      visit(element, "root");
      [...fibers].filter(([, f]) => !f.seen).forEach(([key, f]) => unmountFiber(key, f));
      harness.effects.splice(0).forEach((run) => run());
      if (!harness.dirty) return;
    }
  };
  flush();

  const get = (testId: string): HostNode => {
    const found = hosts.find((h) => h.props["data-testid"] === testId);
    if (!found) throw new Error(`Missing element ${testId}`);
    return found;
  };
  return {
    get,
    has: (testId: string) => hosts.some((h) => h.props["data-testid"] === testId),
    rerender(next: ReactElement) {
      element = next;
      flush();
    },
    /** Call the current handler, then re-render, as React does for a discrete event. */
    fire(testId: string, handler: string, event: Record<string, unknown> = {}) {
      const fn = get(testId).props[handler] as ((e: unknown) => unknown) | undefined;
      if (!fn) throw new Error(`Missing ${handler} on ${testId}`);
      const el = { value: String(get(testId).props.value ?? ""), select: () => undefined };
      const result = fn({ target: el, currentTarget: el, stopPropagation() {}, preventDefault() {}, ...event });
      flush();
      return result;
    },
    type(testId: string, value: string) {
      this.fire(testId, "onChange", { target: { value } });
    },
    unmount() {
      [...fibers].forEach(([key, f]) => unmountFiber(key, f));
    },
  };
}

function makePassReport(doc: FigSmithDocV1): Report {
  return {
    v: 1,
    documentId: doc.documentId,
    rev: 1,
    preset: doc.journalPreset,
    target: { format: "pdf", dpi: null },
    checks: [],
    errors: [],
    warnings: [],
    info: [],
    score: 100,
    status: "pass",
  };
}

function buildRichProTestDoc(): {
  doc: FigSmithDocV1;
  gradShape: ShapeNode;
  patternShape: ShapeNode;
  compoundPath: VectorPathNode;
  clippedGroup: GroupNode;
  zoomPanel: LinkedPanelNode;
  richText: TextNode;
  symbolInst: GroupNode;
  radialRepeatGroup: GroupNode;
  gridRepeatGroup: GroupNode;
  pathRepeatGroup: GroupNode;
  secondaryAb: ArtboardSpec;
} {
  let doc = emptyDoc("pro-ui-test", "nature-2col", 120);

  // 1. Shape with linear gradient, blend mode, extra knockout halo stroke, non-uniform scale & skew
  const baseGrad = makeShape(doc, [10, 10], "rect", 24, 14);
  const gradShape: ShapeNode = {
    ...baseGrad,
    id: "shape-grad",
    name: "Gradient Box",
    fill: "#00FF00", // vivid out-of-gamut RGB green to trigger CMYK gamut badge
    fillGradient: {
      kind: "linear",
      angleDeg: 45,
      stops: [
        { offset: 0, color: "#00FF00" },
        { offset: 1, color: "#0072B2" },
      ],
    },
    stroke: "#233044",
    strokePt: 1,
    blendMode: "multiply",
    scaleX: 1.25,
    scaleY: 0.9,
    skewXDeg: 12,
    skewYDeg: -5,
    extraStrokes: [{ stroke: "#FFFFFF", strokePt: 3, underFill: true }],
  };
  doc = applyEdits(doc, insertEdits(doc, gradShape, null), () => undefined);

  // 2. Shape with hatch pattern fill & neon magenta out-of-gamut fill
  const basePat = makeShape(doc, [42, 10], "ellipse", 20, 20);
  const patternShape: ShapeNode = {
    ...basePat,
    id: "shape-pattern",
    name: "Pattern Cell",
    fill: "#FF00FF",
    fillPattern: {
      kind: "crosshatch",
      color: "#233044",
      background: "#FFFFFF",
      spacingMm: 2,
      strokePt: 0.75,
    },
  };
  doc = applyEdits(doc, insertEdits(doc, patternShape, null), () => undefined);

  // 3. Compound VectorPathNode with subpaths & evenodd fillRule
  const baseVp = makeVectorPath(
    doc,
    [70, 10],
    [
      { x: 0, y: 0 },
      { x: 20, y: 0 },
      { x: 20, y: 20 },
      { x: 0, y: 20 },
    ],
    { closed: true, fill: "#DE7454", stroke: "#233044", strokePt: 1 },
  );
  const compoundPath: VectorPathNode = {
    ...baseVp,
    id: "compound-donut",
    name: "Donut Compound",
    fillRule: "evenodd",
    subpaths: [
      {
        closed: true,
        anchors: [
          { x: 5, y: 5 },
          { x: 15, y: 5 },
          { x: 15, y: 15 },
          { x: 5, y: 15 },
        ],
      },
    ],
  };
  doc = applyEdits(doc, insertEdits(doc, compoundPath, null), () => undefined);

  // 4. Clipped GroupNode (Cmd+7)
  const maskRect = makeShape(doc, [10, 40], "rect", 22, 16);
  const maskedCircle = makeShape(doc, [14, 42], "ellipse", 18, 18);
  const clippedGroup: GroupNode = {
    id: "clip-grp-1",
    name: "Masked Group",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [0, 0],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [maskedCircle.id, maskRect.id],
    panel: null,
    clipChildId: maskRect.id,
  };
  doc = {
    ...doc,
    nodes: {
      ...doc.nodes,
      [maskRect.id]: maskRect,
      [maskedCircle.id]: maskedCircle,
      [clippedGroup.id]: clippedGroup,
    },
    layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, clippedGroup.id] }],
  };

  // 5. LinkedPanelNode with cropRect, clipShape & zoomSource
  const srcPanelId = "src-panel";
  const zoomPanelId = "zoom-panel";
  const sha = "a".repeat(64);
  const dummyProv = {
    selector: { app: "local" as const, file: "microscopy.png", kind: "image" as const, key: srcPanelId },
    render: { preset: doc.journalPreset, widthMm: 30, heightMm: 20, dpi: 300, format: "png" as const },
    history: [
      {
        sourceSha256: sha,
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "local",
        modality: "fluorescence" as const,
        audit: null,
        media: { mime: "image/png" as const, sha256: sha, bytes: 1024, nativePx: [600, 400] as [number, number], umPerPx: 0.5, embeddedBarVerified: false },
      },
    ],
  };
  const srcPanel: LinkedPanelNode = {
    id: srcPanelId,
    name: "Source Micrograph",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [10, 65],
    rotationDeg: 0,
    scale: 1,
    type: "linked_panel",
    sourceId: srcPanelId,
    widthMm: 30,
    heightMm: 20,
  };
  const zoomPanel: LinkedPanelNode = {
    id: zoomPanelId,
    name: "Zoom Loupe Inset",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [46, 65],
    rotationDeg: 0,
    scale: 1,
    type: "linked_panel",
    sourceId: zoomPanelId,
    widthMm: 18,
    heightMm: 18,
    cropRect: { x: 0.25, y: 0.25, w: 0.5, h: 0.5 },
    clipShape: "circle",
    zoomSource: {
      panelId: srcPanelId,
      rectNorm: { x: 0.25, y: 0.25, w: 0.5, h: 0.5 },
      showCalloutLines: true,
      stroke: "#233044",
      strokePt: 0.75,
    },
  };
  doc = {
    ...doc,
    nodes: { ...doc.nodes, [srcPanelId]: srcPanel, [zoomPanelId]: zoomPanel },
    provenance: { ...doc.provenance, [srcPanelId]: dummyProv, [zoomPanelId]: dummyProv },
    layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, srcPanelId, zoomPanelId] }],
  };

  // 6. Rich TextNode with fontFamily, boxWidthMm, lineHeight, letterSpacingEm, haloHex, pathId, outlined
  const baseTxt = makeText(doc, [80, 50], "Curved Pathway Label");
  const richText: TextNode = {
    ...baseTxt,
    id: "rich-text-1",
    name: "Pathway Heading",
    fontFamily: "STIX Two Math",
    boxWidthMm: 42,
    lineHeight: 1.35,
    letterSpacingEm: 0.04,
    haloHex: "#FFFFFF",
    haloPt: 1.8,
    pathId: compoundPath.id,
    pathOffset: 0.15,
    outlined: true,
  };
  doc = applyEdits(doc, insertEdits(doc, richText, null), () => undefined);

  // 7. Symbol definition & Symbol Instance GroupNode
  const symChild = makeShape(doc, [0, 0], "ellipse", 8, 8);
  const symDef: SymbolDef = {
    id: "sym-vesicle",
    name: "Vesicle Symbol",
    widthMm: 8,
    heightMm: 8,
    nodes: { [symChild.id]: symChild },
    rootIds: [symChild.id],
  };
  const symbolInst: GroupNode = {
    id: "sym-inst-1",
    name: "Vesicle Instance",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [100, 15],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [],
    panel: null,
    symbolRef: symDef.id,
  };

  // 8. Parametric Repeat Groups (Radial, Grid, Path)
  const radialRepeatGroup: GroupNode = {
    id: "repeat-radial-1",
    name: "Capsid Ring",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [115, 35],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [],
    panel: null,
    symbolRef: symDef.id,
    repeat: { kind: "radial", count: 8, radiusMm: 14, rotateItems: true },
  };
  const gridRepeatGroup: GroupNode = {
    id: "repeat-grid-1",
    name: "Array Grid",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [115, 65],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [],
    panel: null,
    symbolRef: symDef.id,
    repeat: { kind: "grid", rows: 3, cols: 4, gapXMm: 2, gapYMm: 2 },
  };
  const pathRepeatGroup: GroupNode = {
    id: "repeat-path-1",
    name: "Beads on Curve",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [115, 90],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [],
    panel: null,
    symbolRef: symDef.id,
    repeat: { kind: "path", pathId: compoundPath.id, count: 6, alignTangent: true },
  };

  // 9. Secondary Artboard
  const secondaryAb: ArtboardSpec = {
    id: "artboard-2",
    name: "Extended Data Fig 1",
    preset: "nature-1col",
    originMm: [203, 0],
    widthMm: 89,
    heightMm: 100,
    bleedMm: 0,
    backgroundHex: "#FFFFFF",
  };

  doc = {
    ...doc,
    symbols: { [symDef.id]: symDef },
    artboards: [secondaryAb],
    nodes: {
      ...doc.nodes,
      [symbolInst.id]: symbolInst,
      [radialRepeatGroup.id]: radialRepeatGroup,
      [gridRepeatGroup.id]: gridRepeatGroup,
      [pathRepeatGroup.id]: pathRepeatGroup,
    },
    layers: [
      {
        ...doc.layers[0],
        roots: [
          ...doc.layers[0].roots,
          symbolInst.id,
          radialRepeatGroup.id,
          gridRepeatGroup.id,
          pathRepeatGroup.id,
        ],
      },
    ],
  };

  return {
    doc,
    gradShape,
    patternShape,
    compoundPath,
    clippedGroup,
    zoomPanel,
    richText,
    symbolInst,
    radialRepeatGroup,
    gridRepeatGroup,
    pathRepeatGroup,
    secondaryAb,
  };
}

describe("Pro Illustrator Studio UI Wiring", () => {
  it("CanvasToolDock renders Scissors, Knife, Shape Builder, and Free Transform tools", () => {
    studio.set({ tool: "scissors" });
    const html = renderToStaticMarkup(<CanvasToolDock />);
    expect(html).toContain('data-testid="tool-scissors"');
    expect(html).toContain('data-testid="tool-knife"');
    expect(html).toContain('data-testid="tool-shape-builder"');
    expect(html).toContain('data-testid="tool-free-transform"');
    expect(html).not.toContain("<select");
  });

  it("TransformInspector renders non-uniform Scale X/Y and Skew X/Y inputs with zero native <select>", () => {
    const html = renderToStaticMarkup(
      <TransformInspector
        selectionCount={1}
        scaleX={1.25}
        scaleY={0.8}
        skewXDeg={15}
        skewYDeg={-10}
        onChangeScaleX={() => undefined}
        onChangeScaleY={() => undefined}
        onChangeSkewX={() => undefined}
        onChangeSkewY={() => undefined}
        onChangeMarkerStart={() => undefined}
        onChangeMarkerEnd={() => undefined}
      />,
    );
    expect(html).toContain('data-testid="non-uniform-scale-skew"');
    expect(html).toContain('data-testid="input-scale-x"');
    expect(html).toContain('data-testid="input-scale-y"');
    expect(html).toContain('data-testid="input-skew-x"');
    expect(html).toContain('data-testid="input-skew-y"');
    expect(html).not.toContain("<select");
  });

  it("ProInspectorSections renders cleanly across gradients, patterns, compound paths, masks, zoom loupe, symbols, repeats, and key-object multi-select", () => {
    const fixture = buildRichProTestDoc();
    docStore.replace(fixture.doc);

    // Gradient + Extra Halo Stroke + Blend Mode
    const gradHtml = renderToStaticMarkup(<ProInspectorSections nodes={[fixture.gradShape]} doc={fixture.doc} />);
    expect(gradHtml).toContain('data-testid="pro-blend-mode-section"');
    expect(gradHtml).toContain('data-testid="gradient-editor"');
    expect(gradHtml).toContain('data-testid="add-halo-stroke-btn"');
    expect(gradHtml).toContain('data-testid="extra-stroke-row-0"');
    expect(gradHtml).not.toContain("<select");

    // Pattern fill
    const patHtml = renderToStaticMarkup(<ProInspectorSections nodes={[fixture.patternShape]} doc={fixture.doc} />);
    expect(patHtml).toContain('data-testid="pattern-editor"');
    expect(patHtml).toContain('data-testid="pattern-kind-picker"');
    expect(patHtml).toContain('data-testid="pattern-spacing-input"');

    // Compound path
    const compHtml = renderToStaticMarkup(<ProInspectorSections nodes={[fixture.compoundPath]} doc={fixture.doc} />);
    expect(compHtml).toContain('data-testid="btn-make-compound"');
    expect(compHtml).toContain('data-testid="btn-release-compound"');
    expect(compHtml).toContain('data-testid="btn-apply-offset"');
    expect(compHtml).toContain('data-testid="btn-expand-stroke"');

    // Clipped group + Isolate Group
    const clipHtml = renderToStaticMarkup(<ProInspectorSections nodes={[fixture.clippedGroup]} doc={fixture.doc} />);
    expect(clipHtml).toContain('data-testid="btn-release-clipping-mask"');
    expect(clipHtml).toContain('data-testid="btn-isolate-group"');

    // Linked Panel with Crop, Clip Shape, and Zoom Loupe Inset
    const panelHtml = renderToStaticMarkup(<ProInspectorSections nodes={[fixture.zoomPanel]} doc={fixture.doc} />);
    expect(panelHtml).toContain('data-testid="panel-clip-shape-segment"');
    expect(panelHtml).toContain('data-testid="btn-create-zoom-loupe"');
    expect(panelHtml).toContain('data-testid="zoom-loupe-badge"');

    // Symbol Instance
    const symHtml = renderToStaticMarkup(<ProInspectorSections nodes={[fixture.symbolInst]} doc={fixture.doc} />);
    expect(symHtml).toContain('data-testid="symbol-instance-card"');
    expect(symHtml).toContain('data-testid="btn-detach-symbol"');
    expect(symHtml).toContain("Vesicle Symbol");

    // Parametric Repeats (radial, grid, path)
    for (const grp of [fixture.radialRepeatGroup, fixture.gridRepeatGroup, fixture.pathRepeatGroup]) {
      const repHtml = renderToStaticMarkup(<ProInspectorSections nodes={[grp]} doc={fixture.doc} />);
      expect(repHtml).toContain('data-testid="repeat-controls"');
      expect(repHtml).toContain('data-testid="btn-clear-repeat"');
    }

    // Multi-selection Key-Object Align + Exact-mm Distribute + Make Clipping Mask
    studio.set({ selection: [fixture.gradShape.id, fixture.patternShape.id], keyObjectId: fixture.gradShape.id });
    const multiHtml = renderToStaticMarkup(
      <ProInspectorSections nodes={[fixture.gradShape, fixture.patternShape]} doc={fixture.doc} />,
    );
    expect(multiHtml).toContain('data-testid="pro-key-object-section"');
    expect(multiHtml).toContain('data-testid="btn-clear-key-object"');
    expect(multiHtml).toContain('data-testid="exact-gap-mm-input"');
    expect(multiHtml).toContain('data-testid="btn-distribute-gap-x"');
    expect(multiHtml).toContain('data-testid="btn-distribute-gap-y"');
    expect(multiHtml).toContain('data-testid="btn-make-clipping-mask"');
  });

  it("RichTypographyProControls and CmykSwatchBadge render font family, area width, halo, text-on-path, outlines, and CMYK gamut warnings", () => {
    const fixture = buildRichProTestDoc();
    docStore.replace(fixture.doc);

    const txtHtml = renderToStaticMarkup(<RichTypographyProControls node={fixture.richText} doc={fixture.doc} />);
    expect(txtHtml).toContain('data-testid="font-family-picker"');
    expect(txtHtml).toContain('data-testid="text-box-width-input"');
    expect(txtHtml).toContain('data-testid="text-line-height-input"');
    expect(txtHtml).toContain('data-testid="text-tracking-input"');
    expect(txtHtml).toContain('data-testid="text-halo-toggle"');
    expect(txtHtml).toContain('data-testid="text-on-path-picker"');
    expect(txtHtml).toContain('data-testid="text-path-offset-slider"');
    expect(txtHtml).toContain('data-testid="text-outline-toggle"');
    expect(txtHtml).not.toContain("<select");

    const ougHtml = renderToStaticMarkup(<CmykSwatchBadge hex="#00FF00" onSnap={() => undefined} />);
    expect(ougHtml).toContain('data-testid="cmyk-out-of-gamut-badge"');
    expect(ougHtml).toContain('data-testid="cmyk-snap-btn"');
    expect(ougHtml).toContain("Out of CMYK gamut");

    const safeHtml = renderToStaticMarkup(<CmykSwatchBadge hex="#233044" onSnap={() => undefined} />);
    expect(safeHtml).toContain('data-testid="cmyk-swatch-readout"');
    expect(safeHtml).not.toContain('data-testid="cmyk-out-of-gamut-badge"');
  });

  it("GlobalRecolorDialog lists document colors, CMYK readout, harmonize & CMYK snap actions", () => {
    const fixture = buildRichProTestDoc();
    const html = renderToStaticMarkup(<GlobalRecolorDialog open={true} onClose={() => undefined} doc={fixture.doc} />);
    expect(html).toContain('data-testid="global-recolor-dialog"');
    expect(html).toContain('data-testid="recolor-harmonize-btn"');
    expect(html).toContain('data-testid="recolor-snap-cmyk-btn"');
    expect(html).toContain('data-testid="recolor-swatch-list"');
    expect(html).toContain("#00FF00");
  });

  it("LeftDock renders collapsible Symbols and Artboards sections with secondary artboards and symbols", () => {
    const fixture = buildRichProTestDoc();
    docStore.replace(fixture.doc);

    const html = renderToStaticMarkup(<LeftDock />);
    expect(html).toContain('data-testid="left-symbols-section"');
    expect(html).toContain('data-testid="symbol-item-sym-vesicle"');
    expect(html).toContain('data-testid="place-symbol-sym-vesicle"');
    expect(html).toContain('data-testid="left-artboards-section"');
    expect(html).toContain('data-testid="artboard-item-primary"');
    expect(html).toContain('data-testid="artboard-item-artboard-2"');
    expect(html).toContain('data-testid="delete-artboard-artboard-2"');
    expect(html).toContain('data-testid="add-artboard-preset-picker"');
    expect(html).not.toContain("<select");
  });

  it("ExportHubDialog renders CMYK Press Gamut Check banner (both clean & out-of-gamut) and multi-artboard selector", () => {
    const fixture = buildRichProTestDoc();
    const ougHtml = renderToStaticMarkup(
      <ExportHubDialog
        open={true}
        onClose={() => undefined}
        doc={fixture.doc}
        report={makePassReport(fixture.doc)}
        isDesktop={false}
        detectedApps={[]}
        onExport={async () => ({ status: "done" })}
        onCopyIllustrator={() => undefined}
        onOpenExternal={async () => ({ status: "done" })}
        onOpenMotionExport={() => undefined}
        onOpenReviewer={() => undefined}
      />,
    );
    expect(ougHtml).toContain('data-testid="export-hub-cmyk-banner"');
    expect(ougHtml).toContain("out-of-gamut color");
    expect(ougHtml).toContain('data-testid="export-hub-cmyk-harmonize-btn"');
    expect(ougHtml).toContain('data-testid="export-hub-cmyk-proof-toggle"');
    expect(ougHtml).toContain('data-testid="export-hub-artboard-selector"');
    expect(ougHtml).toContain('data-testid="export-artboard-picker"');
    expect(ougHtml).not.toContain("<select");

    // Clean in-gamut single-artboard doc
    const cleanDoc = emptyDoc("clean-cmyk", "nature-2col", 100);
    const cleanHtml = renderToStaticMarkup(
      <ExportHubDialog
        open={true}
        onClose={() => undefined}
        doc={cleanDoc}
        report={makePassReport(cleanDoc)}
        isDesktop={false}
        detectedApps={[]}
        onExport={async () => ({ status: "done" })}
        onCopyIllustrator={() => undefined}
        onOpenExternal={async () => ({ status: "done" })}
        onOpenMotionExport={() => undefined}
        onOpenReviewer={() => undefined}
      />,
    );
    expect(cleanHtml).toContain("All colors in CMYK gamut");
    expect(cleanHtml).not.toContain('data-testid="export-hub-artboard-selector"');
  });

  it("Pro Canvas Overlays render smart guides, equal-spacing gaps, Alt-hover distances, key object, isolation banner, and vector tool previews", () => {
    const toScreen = (p: [number, number]): [number, number] => [p[0] * 4, p[1] * 4];
    const svgHtml = renderToStaticMarkup(
      <svg>
        <SmartGuidesOverlay
          guides={[{ axis: "x", posMm: 20, fromMm: 0, toMm: 80, kind: "edge" }]}
          equalSpacingGuides={[
            {
              axis: "x",
              gapMm: 4,
              spans: [
                { fromMm: 10, toMm: 14, crossMm: 20 },
                { fromMm: 24, toMm: 28, crossMm: 20 },
              ],
            },
          ]}
          toScreen={toScreen}
        />
        <AltDistancesOverlay
          distances={[
            {
              axis: "x",
              fromMm: [10, 20],
              toMm: [22.5, 20],
              distanceMm: 12.5,
              label: "12.5 mm",
              targetKind: "node",
              targetId: "n2",
            },
          ]}
          toScreen={toScreen}
        />
        <KeyObjectOutlineOverlay
          pts={[
            [10, 10],
            [30, 10],
            [30, 25],
            [10, 25],
          ]}
          toScreen={toScreen}
        />
        <ProVectorToolOverlay
          scissors={{ nodeId: "p1", point: [15, 15], atAnchor: true }}
          knife={{ active: true, points: [[0, 0], [40, 40]], straight: true }}
          shapeBuilder={{ active: true, mode: "merge", points: [[10, 10], [25, 25]] }}
          freeTransform={{
            active: true,
            nodeId: "n1",
            mode: "skew",
            handle: "n",
            handles: [
              { id: "nw", point: [10, 10] },
              { id: "n", point: [20, 10] },
              { id: "ne", point: [30, 10] },
            ],
            outline: [
              [10, 10],
              [30, 10],
              [30, 25],
              [10, 25],
            ],
          }}
          toScreen={toScreen}
        />
      </svg>,
    );
    expect(svgHtml).toContain('data-testid="smart-guides-overlay"');
    expect(svgHtml).toContain("4 mm");
    expect(svgHtml).toContain('data-testid="alt-distances-overlay"');
    expect(svgHtml).toContain("12.5 mm");
    expect(svgHtml).toContain('data-testid="key-object-outline"');
    expect(svgHtml).toContain("KEY");
    expect(svgHtml).toContain('data-testid="scissors-preview"');
    expect(svgHtml).toContain('data-testid="knife-preview"');
    expect(svgHtml).toContain('data-testid="shape-builder-preview"');
    expect(svgHtml).toContain('data-testid="free-transform-preview"');

    const bannerHtml = renderToStaticMarkup(<IsolationModeBanner groupName="Pathway Cluster" onExit={() => undefined} />);
    expect(bannerHtml).toContain('data-testid="isolation-mode-banner"');
    expect(bannerHtml).toContain("Pathway Cluster");
    expect(bannerHtml).toContain("Exit Isolation (Esc)");
  });
});

describe("Numeric inputs commit only what the user typed", () => {
  const FIELDS = ["input-scale-x", "input-scale-y", "input-skew-x", "input-skew-y"] as const;

  function mountTransform() {
    const spy = () => vi.fn<(v: number) => void>();
    const spies = { "input-scale-x": spy(), "input-scale-y": spy(), "input-skew-x": spy(), "input-skew-y": spy() };
    const ui = mount(
      <TransformInspector
        selectionCount={2}
        scaleX={1.25}
        scaleY={0.8}
        skewXDeg={15}
        skewYDeg={-10}
        onChangeScaleX={spies["input-scale-x"]}
        onChangeScaleY={spies["input-scale-y"]}
        onChangeSkewX={spies["input-skew-x"]}
        onChangeSkewY={spies["input-skew-y"]}
      />,
    );
    return { ui, spies };
  }

  it("Tab, blur, and Enter across untouched scale and skew fields never commit", () => {
    const { ui, spies } = mountTransform();
    for (const f of FIELDS) {
      ui.fire(f, "onBlur");
      ui.fire(f, "onKeyDown", { key: "Enter" });
      expect(spies[f]).not.toHaveBeenCalled();
    }
  });

  it.each(["", "   "])("clearing a scale or skew field to %j restores the value instead of committing 0", (raw) => {
    const { ui, spies } = mountTransform();
    for (const f of FIELDS) {
      const before = ui.get(f).props.value;
      ui.type(f, raw);
      expect(ui.get(f).props.value).toBe(raw);
      ui.fire(f, "onBlur");
      expect(spies[f]).not.toHaveBeenCalled();
      expect(ui.get(f).props.value).toBe(before);
    }
  });

  it("commits a typed value once, even when Enter is followed by blur", () => {
    const { ui, spies } = mountTransform();
    for (const f of FIELDS) {
      ui.type(f, "2");
      ui.fire(f, "onKeyDown", { key: "Enter" });
      ui.fire(f, "onBlur");
      expect(spies[f].mock.calls).toEqual([[2]]);
    }
  });

  it("commits to the selection the value was typed for when a canvas click changes it before blur", () => {
    const { ui, spies } = mountTransform();
    const nextSelection = vi.fn();
    ui.type("input-scale-x", "3");
    ui.rerender(<TransformInspector selectionCount={1} scaleX={1} onChangeScaleX={nextSelection} />);
    ui.fire("input-scale-x", "onBlur");
    expect(spies["input-scale-x"]).toHaveBeenCalledWith(3);
    expect(nextSelection).not.toHaveBeenCalled();
  });

  it("ProNumInput ignores blank drafts and Enter on an untouched field", () => {
    const { doc, richText } = buildRichProTestDoc();
    docStore.replace(doc);
    const ui = mount(<RichTypographyProControls node={richText} doc={doc} />);
    const field = "text-box-width-input";
    ui.fire(field, "onKeyDown", { key: "Enter" });
    for (const raw of ["", "  "]) {
      ui.type(field, raw);
      ui.fire(field, "onBlur");
      expect(ui.get(field).props.value).toBe("42");
    }
    expect(docStore.canUndo).toBe(false);
    ui.type(field, "50");
    ui.fire(field, "onBlur");
    expect((docStore.node(richText.id) as TextNode).boxWidthMm).toBe(50);
  });
});

describe("Pro sliders preview while dragging and commit once", () => {
  const undoDepth = () => docStore.exportSnapshot().undoStack.length;
  const viewNode = <T,>(id: string) => docStore.view.nodes[id] as T;

  const cases = [
    {
      name: "gradient angle",
      slider: "gradient-angle-slider",
      drag: Array.from({ length: 27 }, (_, i) => 50 + i * 5), // 50..180
      read: () => {
        const g = viewNode<ShapeNode>("shape-grad").fillGradient;
        return g?.kind === "linear" ? g.angleDeg : null;
      },
      start: 45,
      end: 180,
      startRaw: 45,
      element: () => <ProInspectorSections nodes={[viewNode<ShapeNode>("shape-grad")]} doc={docStore.doc} />,
    },
    {
      name: "text-on-path offset",
      slider: "text-path-offset-slider",
      drag: Array.from({ length: 50 }, (_, i) => 16 + i), // 16..65 %
      read: () => viewNode<TextNode>("rich-text-1").pathOffset,
      start: 0.15,
      end: 0.65,
      startRaw: 15,
      element: () => <RichTypographyProControls node={viewNode<TextNode>("rich-text-1")} doc={docStore.doc} />,
    },
  ];

  it.each(cases)("$name: one drag is one undo step", ({ slider, drag, read, start, end, element }) => {
    docStore.replace(buildRichProTestDoc().doc);
    const ui = mount(element());
    for (const v of drag) {
      ui.type(slider, String(v));
      ui.rerender(element());
    }
    expect(read()).toBe(end); // the canvas follows the drag
    expect(undoDepth()).toBe(0);

    ui.fire(slider, "onPointerUp");
    ui.fire(slider, "onKeyUp");
    ui.fire(slider, "onBlur");
    expect(undoDepth()).toBe(1);
    expect(docStore.getSnapshot().preview).toBe(false);
    expect(read()).toBe(end);
    docStore.undo();
    expect(read()).toBe(start);
  });

  it.each(cases)("$name: releasing without a change, or back at the start, adds no undo step", ({ slider, drag, startRaw, element }) => {
    docStore.replace(buildRichProTestDoc().doc);
    const ui = mount(element());
    ui.fire(slider, "onKeyUp");
    ui.fire(slider, "onPointerUp");
    ui.fire(slider, "onBlur");
    for (const v of [drag[0], startRaw]) {
      ui.type(slider, String(v));
      ui.rerender(element());
    }
    ui.fire(slider, "onPointerUp");
    expect(undoDepth()).toBe(0);
    expect(docStore.getSnapshot().preview).toBe(false);
  });

  it.each(cases)("$name: a cancelled or unmounted drag leaves no preview behind", ({ slider, drag, read, start, element }) => {
    docStore.replace(buildRichProTestDoc().doc);
    const ui = mount(element());
    ui.type(slider, String(drag[0]));
    expect(docStore.getSnapshot().preview).toBe(true);
    ui.fire(slider, "onPointerCancel");
    expect(docStore.getSnapshot().preview).toBe(false);
    ui.type(slider, String(drag[1]));
    ui.unmount();
    expect(docStore.getSnapshot().preview).toBe(false);
    expect(read()).toBe(start);
    expect(undoDepth()).toBe(0);
  });
});

const CC_BY_CREDIT: Credit = {
  id: "cc-by-asset",
  title: "Test Receptor",
  source: "Bioicons",
  source_url: "https://bioicons.com",
  author: "Test Author",
  spdx: "CC-BY-4.0",
  zero_attribution_eligible: false,
  normalization_tier: "HarmonizeFull",
  sha256_raw: "a".repeat(64),
  sha256_norm: "b".repeat(64),
  sha256_verbatim: "c".repeat(64),
  modifications_history: ["Imported"],
  tags: ["test"],
  viewBox: [128, 128],
  ports: [],
  notice: "CC BY 4.0",
};

describe("Pro dialogs: focus, reset, and artboard scope", () => {
  const opener = { focus: vi.fn() };

  beforeEach(() => {
    vi.stubGlobal("document", { activeElement: opener });
    vi.stubGlobal("window", { addEventListener: vi.fn(), removeEventListener: vi.fn(), setTimeout });
    vi.stubGlobal("requestAnimationFrame", vi.fn());
    opener.focus.mockClear();
    saveFileMock.mockReset();
    downloadBlobMock.mockReset();
  });
  afterEach(() => vi.unstubAllGlobals());

  it("GlobalRecolorDialog keeps pending swatches and focus across parent re-renders, and resets on reopen", () => {
    const { doc } = buildRichProTestDoc();
    const element = (open = true) => <GlobalRecolorDialog open={open} onClose={() => undefined} doc={doc} />;
    const ui = mount(element(false));
    ui.rerender(element());
    const close = ui.get("global-recolor-close");
    expect(close.focus).toHaveBeenCalledTimes(1);

    ui.type("recolor-picker-00FF00", "#112233");
    ui.rerender(element()); // new onClose identity
    expect(ui.get("recolor-picker-00FF00").props.value).toBe("#112233");
    expect(ui.get("recolor-apply-btn").props.disabled).toBe(false);
    expect(close.focus).toHaveBeenCalledTimes(1);
    expect(opener.focus).not.toHaveBeenCalled();

    ui.rerender(element(false));
    expect(opener.focus).toHaveBeenCalledTimes(1);
    ui.rerender(element());
    expect(ui.get("recolor-picker-00FF00").props.value).toBe("#00ff00");
    expect(ui.get("recolor-apply-btn").props.disabled).toBe(true);
  });

  const PRIMARY_ONLY = ["export-btn-pdf", "export-btn-eps", "export-btn-png", "export-btn-tiff"];

  function mountHub(doc: FigSmithDocV1) {
    const onExport = vi.fn(async () => ({ status: "done" as const }));
    const element = (d: FigSmithDocV1) => (
      <ExportHubDialog
        open={true}
        onClose={() => undefined}
        doc={d}
        report={makePassReport(d)}
        isDesktop={false}
        detectedApps={[]}
        onExport={onExport}
        onCopyIllustrator={() => undefined}
        onOpenExternal={async () => ({ status: "done" })}
        onOpenMotionExport={() => undefined}
        onOpenReviewer={() => undefined}
      />
    );
    const ui = mount(element(doc));
    /** Pick an artboard through the Picker's typeahead (first letter of its label). */
    const pick = (key: string) => ui.fire("export-artboard-picker", "onKeyDown", { key });
    return { ui, pick, onExport, element };
  }
  const secondarySelected = (ui: ReturnType<typeof mount>) => ui.has("export-btn-selected-artboard-svg");

  it("ExportHubDialog scopes the artboard selector to SVG and turns off primary-only formats", () => {
    const { doc } = buildRichProTestDoc();
    const { ui, pick } = mountHub(doc);
    expect(ui.get("export-artboard-scope-badge").props.children).toBe("Applies to Clean SVG export");
    expect(renderToStaticMarkup(<div {...ui.get("export-hub-artboard-selector").props} />)).toContain("SVG Artboard:");
    expect(secondarySelected(ui)).toBe(false);
    for (const id of PRIMARY_ONLY) expect(ui.get(id).props.disabled).toBe(false);

    pick("E"); // "Extended Data Fig 1"
    expect(secondarySelected(ui)).toBe(true);
    for (const id of PRIMARY_ONLY) {
      expect(ui.get(id).props.disabled).toBe(true);
      expect(ui.get(id).props.title).toContain("primary artboard only");
    }
    expect(ui.get("export-btn-svg").props.disabled).toBe(false);
  });

  it("ExportHubDialog returns to the primary artboard when the document changes or the artboard is deleted", async () => {
    const { doc } = buildRichProTestDoc();

    // Another document that reuses the same artboard ID, then back again.
    const first = mountHub(doc);
    first.pick("E");
    first.ui.rerender(first.element({ ...doc, documentId: "other-doc" }));
    expect(secondarySelected(first.ui)).toBe(false);
    first.ui.rerender(first.element(doc));
    expect(secondarySelected(first.ui)).toBe(false);
    first.ui.fire("export-btn-svg", "onClick");
    await vi.waitFor(() => expect(first.onExport).toHaveBeenCalledWith({ format: "svg" }));
    expect(saveFileMock).not.toHaveBeenCalled();

    // Deleted, then restored by undo: the old choice does not come back.
    const second = mountHub(doc);
    second.pick("E");
    second.ui.rerender(second.element({ ...doc, artboards: [{ ...doc.artboards![0], id: "artboard-3", name: "Other" }] }));
    expect(secondarySelected(second.ui)).toBe(false);
    second.ui.rerender(second.element(doc));
    expect(secondarySelected(second.ui)).toBe(false);
  });

  it.each([
    { via: "browser download", saved: { kind: "download", name: "fig.svg" }, sidecar: "fig.svg.ATTRIBUTION.md" },
    { via: "browser file picker", saved: { kind: "disk", name: "mine.svg", handle: {} }, sidecar: "mine.svg.ATTRIBUTION.md" },
    { via: "native save", saved: { kind: "disk", name: "fig.svg", handle: null }, sidecar: null },
    { via: "cancelled save", saved: { kind: "cancelled" }, sidecar: null },
  ])("secondary artboard SVG keeps its attribution through a $via", async ({ saved, sidecar }) => {
    const { doc: base } = buildRichProTestDoc();
    const placed = base.nodes["shape-grad"];
    const doc: FigSmithDocV1 = {
      ...base,
      attribution: { [CC_BY_CREDIT.id]: CC_BY_CREDIT },
      nodes: { ...base.nodes, [placed.id]: { ...placed, creditIds: [CC_BY_CREDIT.id] } },
    };
    docStore.replace(doc);
    saveFileMock.mockResolvedValue(saved);

    const { ui, pick, onExport } = mountHub(doc);
    pick("E");
    ui.fire("export-btn-svg", "onClick");
    await vi.waitFor(() => expect(saveFileMock).toHaveBeenCalledTimes(1));
    await new Promise((r) => setTimeout(r, 0));

    const [blob, name, kind, , opts] = saveFileMock.mock.calls[0];
    expect(onExport).not.toHaveBeenCalled();
    expect([name, kind]).toEqual(["figure-1-extended-data-fig-1.svg", "svg"]);
    expect(await (blob as Blob).text()).toContain('width="89mm" height="100mm" viewBox="203 0 89 100"');
    expect(opts.attributionMarkdown).toContain(CC_BY_CREDIT.title);
    expect(downloadBlobMock.mock.calls.map((c) => c[1])).toEqual(sidecar ? [sidecar] : []);
  });
});
