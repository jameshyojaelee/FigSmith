import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { scissorsSplitAtPoint } from "../../scene/compoundOps";
import { emptyDoc } from "../../scene/factory";
import { apply, invert, poseMatrix } from "../../scene/geometry";
import type { GroupNode, ShapeNode, VectorPathNode } from "../../scene/types";
import { isNodeEditableInScope } from "../../state/actions";
import {
  RULER_SIZE_PX,
  RulersOverlay,
  chooseRulerInterval,
  computeRulerTicks,
  snapToGuides,
  type GuideLine,
} from "../RulersOverlay";
import {
  DASH_PRESETS,
  EDITORIAL_SWATCHES,
  OKABE_ITO_SWATCHES,
  TransformInspector,
  TransformInspectorView,
  detectDashPreset,
  type AlignOperation,
  type AlignReference,
  type PathfinderOperation,
} from "../TransformInspector";
import {
  VectorToolEngine,
  applyStylePatch,
  evalCubic,
  sampleNodeStyle,
  toolForShortcut,
  type FreeTransformTarget,
  type PathAnchor,
  type SampleableNode,
  type ScissorsCutTarget,
  type VectorPathNodeSpec,
} from "../VectorToolEngine";

// Helper to recursively find a React element by data-testid or Picker triggerTestId in a rendered element tree.
function findByTestId(node: React.ReactNode, testId: string): React.ReactElement<Record<string, unknown>> | null {
  if (!node || typeof node !== "object") return null;
  if (Array.isArray(node)) {
    for (const child of node) {
      const found = findByTestId(child, testId);
      if (found) return found;
    }
    return null;
  }
  if (React.isValidElement(node)) {
    const props = node.props as Record<string, unknown>;
    if (props["data-testid"] === testId || props["triggerTestId"] === testId) {
      return node as React.ReactElement<Record<string, unknown>>;
    }
    if (props.children) {
      return findByTestId(props.children as React.ReactNode, testId);
    }
  }
  return null;
}

describe("VectorToolEngine — Pen Tool (P)", () => {
  it("drops corner anchors, pulls symmetric cubic Bézier handles on drag, and breaks symmetry with Alt", () => {
    const engine = new VectorToolEngine({ defaultStroke: "#233044", defaultFill: "#DE7454" });
    expect(toolForShortcut("p")).toBe("pen");
    engine.setTool("pen");

    // 1. Click corner anchor at (10, 10)
    engine.onPointerDown([10, 10]);
    engine.onPointerUp([10, 10]);
    let preview = engine.getPenPreview();
    expect(preview.active).toBe(true);
    expect(preview.anchors).toHaveLength(1);
    expect(preview.anchors[0]).toMatchObject({ x: 10, y: 10, smooth: false });
    expect(preview.anchors[0].outX).toBeUndefined();

    // 2. Click-drag at (30, 20) -> drag to (38, 26) pulls symmetric handles
    engine.onPointerDown([30, 20]);
    engine.onPointerMove([38, 26]);
    preview = engine.getPenPreview();
    expect(preview.anchors[1]).toMatchObject({
      x: 30,
      y: 20,
      outX: 38,
      outY: 26,
      inX: 22,
      inY: 14,
      smooth: true,
    });

    // 3. Hold Alt while continuing to drag -> breaks symmetry (inHandle freezes at 22,14 while outHandle moves to 36,10)
    engine.onPointerMove([36, 10], { alt: true });
    engine.onPointerUp([36, 10], { alt: true });
    preview = engine.getPenPreview();
    expect(preview.anchors[1]).toMatchObject({
      x: 30,
      y: 20,
      inX: 22,
      inY: 14,
      outX: 36,
      outY: 10,
      smooth: false,
    });

    // 4. Move pointer to (50, 20) -> live rubber-band curve preview uses outgoing handle (36, 10)
    engine.onPointerMove([50, 20]);
    preview = engine.getPenPreview();
    expect(preview.rubberBand).toEqual({
      p0: [30, 20],
      c1: [36, 10],
      c2: [50, 20],
      p3: [50, 20],
    });
    expect(preview.hoverCloseFirst).toBe(false);
  });

  it("detects hover over first anchor to close path and commits normalized closed VectorPathNodeSpec", () => {
    const engine = new VectorToolEngine({ closeThresholdMm: 2.5, defaultFill: "#6794B8" });
    engine.setTool("pen");

    engine.onPointerDown([20, 15]);
    engine.onPointerUp([20, 15]);
    engine.onPointerDown([50, 15]);
    engine.onPointerUp([50, 15]);
    engine.onPointerDown([35, 45]);
    engine.onPointerUp([35, 45]);

    // Hover near first anchor (20, 15)
    engine.onPointerMove([21, 16]);
    const preview = engine.getPenPreview();
    expect(preview.hoverCloseFirst).toBe(true);
    expect(preview.rubberBand?.p3).toEqual([20, 15]);

    // Click first anchor to close
    engine.onPointerDown([21, 16]);
    const action = engine.onPointerUp([21, 16]);
    expect(action.kind).toBe("commit_path");
    if (action.kind === "commit_path") {
      expect(action.node.type).toBe("vector_path");
      expect(action.node.closed).toBe(true);
      expect(action.node.originMm).toEqual([20, 15]);
      expect(action.node.anchors).toHaveLength(3);
      expect(action.node.anchors[0]).toMatchObject({ x: 0, y: 0 });
      expect(action.node.anchors[1]).toMatchObject({ x: 30, y: 0 });
      expect(action.node.anchors[2]).toMatchObject({ x: 15, y: 30 });
      expect(action.node.fill).toBe("#6794B8");
    }
    expect(engine.getPenPreview().active).toBe(false);
  });

  it("commits open path on Enter and Escape", () => {
    const engine = new VectorToolEngine();
    engine.setTool("pen");

    engine.onPointerDown([5, 5]);
    engine.onPointerUp([5, 5]);
    engine.onPointerDown([25, 15]);
    engine.onPointerUp([25, 15]);

    const enterAction = engine.onKeyDown("Enter");
    expect(enterAction.kind).toBe("commit_path");
    if (enterAction.kind === "commit_path") {
      expect(enterAction.node.closed).toBe(false);
      expect(enterAction.node.anchors).toHaveLength(2);
    }

    // Also test Escape commits open path when >= 2 anchors
    engine.onPointerDown([10, 10]);
    engine.onPointerUp([10, 10]);
    engine.onPointerDown([30, 10]);
    engine.onPointerUp([30, 10]);
    const escAction = engine.onKeyDown("Escape");
    expect(escAction.kind).toBe("commit_path");
    if (escAction.kind === "commit_path") {
      expect(escAction.node.closed).toBe(false);
    }
  });
});

describe("VectorToolEngine — Pencil / Freehand Tool (B)", () => {
  it("collects mm points and simplifies + fits smooth Bézier curves on release with configurable smoothing", () => {
    expect(toolForShortcut("b")).toBe("pencil");
    const engine = new VectorToolEngine({ pencilSmoothing: 0.6 });
    engine.setTool("pencil");

    engine.onPointerDown([0, 0]);
    // Trace a noisy sine-like arc with 40 sample points
    for (let i = 1; i <= 40; i++) {
      const x = i * 1.5;
      const y = Math.sin((i / 40) * Math.PI) * 18 + (i % 2 === 0 ? 0.15 : -0.15);
      engine.onPointerMove([x, y]);
    }
    expect(engine.getPencilPreview().points.length).toBeGreaterThan(25);

    const action = engine.onPointerUp([60, 0]);
    expect(action.kind).toBe("commit_path");
    if (action.kind === "commit_path") {
      expect(action.node.closed).toBe(false);
      // Strongly simplified compared to 41 raw points
      expect(action.node.anchors.length).toBeGreaterThanOrEqual(3);
      expect(action.node.anchors.length).toBeLessThan(15);
      // Interior anchors have fitted smooth cubic Bézier handles
      const interior = action.node.anchors.slice(1, -1);
      expect(interior.some((a) => a.smooth && a.inX !== undefined && a.outX !== undefined)).toBe(true);
    }
  });

  it("supports optional injected math.simplifyAndFitBezier hook", () => {
    const customAnchors: PathAnchor[] = [
      { x: 0, y: 0, outX: 5, outY: 0, smooth: false },
      { x: 20, y: 10, inX: 15, inY: 10, smooth: false },
    ];
    const spy = vi.fn((_pts: readonly [number, number][], _smoothing: number) => customAnchors);
    const engine = new VectorToolEngine({ math: { simplifyAndFitBezier: spy }, pencilSmoothing: 0.8 });
    engine.setTool("pencil");
    engine.onPointerDown([0, 0]);
    engine.onPointerMove([10, 5]);
    const res = engine.onPointerUp([20, 10]);
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.calls[0][1]).toBe(0.8);
    expect(res.kind).toBe("commit_path");
  });
});

describe("VectorToolEngine — Direct Selection / Anchor Node Editor (A)", () => {
  const makeSamplePath = (): VectorPathNodeSpec => ({
    id: "vp_1",
    type: "vector_path",
    name: "Curve",
    originMm: [10, 10],
    rotationDeg: 0,
    scale: 1,
    opacity: 1,
    visible: true,
    locked: false,
    creditIds: [],
    closed: false,
    fill: null,
    stroke: "#233044",
    strokePt: 1.5,
    anchors: [
      { x: 0, y: 0, outX: 10, outY: 0, smooth: false },
      { x: 30, y: 0, inX: 20, inY: 0, outX: 40, outY: 0, smooth: true },
      { x: 60, y: 20, inX: 50, inY: 20, smooth: false },
    ],
  });

  it("drags smooth Bézier handle preserving colinear tangent, breaks tangent lock with Alt, and constrains 45° with Shift", () => {
    expect(toolForShortcut("a")).toBe("direct_select");
    const engine = new VectorToolEngine({ hitToleranceMm: 2 });
    engine.setTool("direct_select");
    const path = makeSamplePath();
    engine.setDirectSelectTarget(path);

    // Click anchor 1's out handle at world (50, 10) [local (40, 0)]
    engine.onPointerDown([50, 10], {}, { targetPath: path });
    // Drag handle vertically downward to world (40, 20) [local (30, 10)] with Shift -> 90° down
    const moveRes = engine.onPointerMove([40, 20], { shift: true });
    expect(moveRes.kind).toBe("update_path");
    if (moveRes.kind === "update_path") {
      const a1 = moveRes.node.anchors[1];
      expect(a1.outX).toBeCloseTo(30, 2);
      expect(a1.outY).toBeCloseTo(10, 2);
      // Smooth colinear mirror keeps opposite in handle straight up at (30, -10) with original length 10
      expect(a1.inX).toBeCloseTo(30, 2);
      expect(a1.inY).toBeCloseTo(-10, 2);
      expect(a1.smooth).toBe(true);
    }

    // Now drag with Alt -> breaks tangent lock so inHandle stays at original (20, 0)
    const altRes = engine.onPointerMove([45, 25], { alt: true });
    expect(altRes.kind).toBe("update_path");
    if (altRes.kind === "update_path") {
      const a1 = altRes.node.anchors[1];
      expect(a1.smooth).toBe(false);
      expect(a1.outX).toBeCloseTo(35, 2);
      expect(a1.outY).toBeCloseTo(15, 2);
      expect(a1.inX).toBe(20);
      expect(a1.inY).toBe(0);
    }
    const upRes = engine.onPointerUp([45, 25], { alt: true });
    expect(upRes.kind).toBe("update_path");
    if (upRes.kind === "update_path") {
      expect(upRes.commit).toBe(true);
    }
  });

  it("double-clicks anchor to toggle smooth ↔ corner, deletes anchor on Backspace, and splits segment on click", () => {
    const engine = new VectorToolEngine({ hitToleranceMm: 2 });
    engine.setTool("direct_select");
    let path = makeSamplePath();
    engine.setDirectSelectTarget(path);

    // 1. Double-click smooth anchor 1 at world (40, 10) -> converts to sharp corner
    const toggleToCorner = engine.onPointerDown([40, 10], { detail: 2 }, { targetPath: path });
    expect(toggleToCorner.kind).toBe("update_path");
    if (toggleToCorner.kind === "update_path") {
      path = toggleToCorner.node;
      expect(path.anchors[1].smooth).toBe(false);
      expect(path.anchors[1].inX).toBeUndefined();
      expect(path.anchors[1].outX).toBeUndefined();
    }

    // 2. Double-click again -> restores smooth handles
    const toggleToSmooth = engine.onPointerDown([40, 10], { detail: 2 }, { targetPath: path });
    expect(toggleToSmooth.kind).toBe("update_path");
    if (toggleToSmooth.kind === "update_path") {
      path = toggleToSmooth.node;
      expect(path.anchors[1].smooth).toBe(true);
      expect(path.anchors[1].inX).toBeDefined();
      expect(path.anchors[1].outX).toBeDefined();
    }

    // 3. Click midpoint of segment 0 (between local (0,0) and (30,0)) -> inserts anchor on curve
    const a0 = path.anchors[0];
    const a1 = path.anchors[1];
    const midLocal = evalCubic(
      [a0.x, a0.y],
      [a0.outX ?? a0.x, a0.outY ?? a0.y],
      [a1.inX ?? a1.x, a1.inY ?? a1.y],
      [a1.x, a1.y],
      0.5,
    );
    const splitRes = engine.onPointerDown(
      [path.originMm[0] + midLocal[0], path.originMm[1] + midLocal[1]],
      {},
      { targetPath: path },
    );
    expect(splitRes.kind).toBe("update_path");
    if (splitRes.kind === "update_path") {
      path = splitRes.node;
      expect(path.anchors).toHaveLength(4);
      expect(path.anchors[1].x).toBeCloseTo(midLocal[0], 1);
      expect(path.anchors[1].y).toBeCloseTo(midLocal[1], 1);
      expect(engine.getSelectedAnchorIndices()).toEqual([1]);
    }

    // 4. Press Backspace -> deletes selected anchor (index 1), returning to 3 anchors
    const delRes = engine.onKeyDown("Backspace", {}, { targetPath: path });
    expect(delRes.kind).toBe("update_path");
    if (delRes.kind === "update_path") {
      expect(delRes.node.anchors).toHaveLength(3);
    }
  });
});

describe("VectorToolEngine — Eyedropper (I)", () => {
  it("samples vector_path and text styles and applies clean style patches", () => {
    expect(toolForShortcut("i")).toBe("eyedropper");
    const engine = new VectorToolEngine();
    engine.setTool("eyedropper");

    const sourceVector: SampleableNode = {
      id: "vp_src",
      type: "vector_path",
      fill: "#DE7454",
      stroke: "#233044",
      strokePt: 2.25,
      opacity: 0.85,
      dash: [4, 2.5],
      lineCap: "square",
      lineJoin: "bevel",
      markerStart: "circle",
      markerEnd: "tbar",
    };

    const action = engine.onPointerDown([12, 14], {}, { hoveredNode: sourceVector });
    expect(action.kind).toBe("eyedropper_sample");
    if (action.kind === "eyedropper_sample") {
      expect(action.patch).toMatchObject({
        sourceNodeId: "vp_src",
        fill: "#DE7454",
        stroke: "#233044",
        strokePt: 2.25,
        opacity: 0.85,
        dash: [4, 2.5],
        lineCap: "square",
        lineJoin: "bevel",
        markerStart: "circle",
        markerEnd: "tbar",
      });

      const target: SampleableNode = {
        id: "vp_dst",
        type: "vector_path",
        fill: null,
        stroke: "#000000",
        strokePt: 1,
        opacity: 1,
      };
      const patched = applyStylePatch(target, action.patch);
      expect(patched.fill).toBe("#DE7454");
      expect(patched.stroke).toBe("#233044");
      expect(patched.strokePt).toBe(2.25);
      expect(patched.opacity).toBe(0.85);
      expect(patched.markerEnd).toBe("tbar");
    }

    // Text node sampling with theme slot resolution
    const textNode: SampleableNode = {
      id: "txt_1",
      type: "text",
      fontPt: 11,
      opacity: 0.9,
      runs: [{ text: "p < 0.01", bold: true, italic: true, ink: "slot2" }],
    };
    const textPatch = sampleNodeStyle(textNode, {
      slots: ["#DE7454", "#6794B8", "#52A386", "#D99B43", "#8B7ACC", "#233044"],
      stroke: "#233044",
    });
    expect(textPatch).toMatchObject({
      fontPt: 11,
      textColor: "#6794B8",
      textBold: true,
      textItalic: true,
      opacity: 0.9,
    });
  });
});

describe("VectorToolEngine — Shape Drag-Draw", () => {
  it("supports Shift aspect constrain, Alt draw-from-center, and live Up/Down arrow side adjustment", () => {
    const engine = new VectorToolEngine({ defaultFill: "#52A386" });
    engine.setTool("shape_polygon");

    engine.onPointerDown([50, 50]);
    engine.onPointerMove([70, 60], { shift: true, alt: true });

    let preview = engine.getShapePreview();
    expect(preview).not.toBeNull();
    // dx=20, dy=10 -> Shift constrains both to 20 -> Alt from center (50,50) => box [30,30,40,40]
    expect(preview?.box).toEqual({ x: 30, y: 30, w: 40, h: 40 });
    expect(preview?.sides).toBe(6);
    expect(preview?.anchors).toHaveLength(6);

    // Live Up arrow increments hexagon -> heptagon -> octagon while dragging!
    engine.onKeyDown("ArrowUp");
    engine.onKeyDown("ArrowUp");
    preview = engine.getShapePreview();
    expect(preview?.sides).toBe(8);
    expect(preview?.anchors).toHaveLength(8);

    // Down arrow decrements back to 7
    engine.onKeyDown("ArrowDown");
    const committed = engine.onPointerUp([70, 60], { shift: true, alt: true });
    expect(committed.kind).toBe("commit_path");
    if (committed.kind === "commit_path") {
      expect(committed.node.closed).toBe(true);
      expect(committed.node.anchors).toHaveLength(7);
      expect(committed.meta?.sides).toBe(7);
    }

    // Star, RoundedRect, Bracket, Callout smoke checks
    for (const [tool, expectedClosed] of [
      ["shape_star", true],
      ["shape_rounded_rect", true],
      ["shape_bracket", false],
      ["shape_callout", true],
    ] as const) {
      engine.setTool(tool);
      engine.onPointerDown([10, 10]);
      engine.onPointerMove([40, 30]);
      const res = engine.onPointerUp([40, 30]);
      expect(res.kind).toBe("commit_path");
      if (res.kind === "commit_path") {
        expect(res.node.closed).toBe(expectedClosed);
        expect(res.node.anchors.length).toBeGreaterThanOrEqual(4);
      }
    }
  });
});

describe("RulersOverlay — Adaptive Ticks, Guide Snapping & Rendering", () => {
  it("adapts millimeter tick intervals (1 / 5 / 10 / 25 / 50 mm) across zoom levels", () => {
    expect(chooseRulerInterval(40).majorMm).toBe(1);
    expect(chooseRulerInterval(12).majorMm).toBe(5);
    expect(chooseRulerInterval(5).majorMm).toBe(10);
    expect(chooseRulerInterval(2).majorMm).toBe(25);
    expect(chooseRulerInterval(0.8).majorMm).toBe(50);

    const ticks = computeRulerTicks("x", { cx: 90, cy: 60, zoom: 1 }, 900);
    expect(ticks.length).toBeGreaterThan(10);
    expect(ticks.some((t) => t.kind === "major" && t.label !== undefined)).toBe(true);
  });

  it("snapToGuides snaps to nearest guide within threshold and ignores guides outside threshold", () => {
    const guides: GuideLine[] = [
      { id: "g1", axis: "x", posMm: 25 },
      { id: "g2", axis: "x", posMm: 50 },
      { id: "g3", axis: "y", posMm: 25.4 },
    ];

    const snapped = snapToGuides(25.9, guides, 1.5, "x");
    expect(snapped.guide?.id).toBe("g1");
    expect(snapped.snappedMm).toBe(25);
    expect(snapped.deltaMm).toBeCloseTo(-0.9, 3);

    const missed = snapToGuides(35, guides, 1.5, "x");
    expect(missed.guide).toBeNull();
    expect(missed.snappedMm).toBe(35);
    expect(missed.deltaMm).toBe(0);

    // Axis-agnostic call works when caller passes pre-filtered guides
    const ySnap = snapToGuides(25.1, [guides[2]], 1.0);
    expect(ySnap.guide?.id).toBe("g3");
    expect(ySnap.snappedMm).toBe(25.4);
  });

  it("renders rulers, terracotta cursor markers, and guides with zero neon green/cyan hexes", () => {
    const html = renderToStaticMarkup(
      React.createElement(RulersOverlay, {
        camera: { cx: 90, cy: 60, zoom: 1 },
        cssW: 900,
        cssH: 600,
        artboard: { widthMm: 183, heightMm: 120 },
        pointerMm: [45, 30],
        guides: [
          { id: "gx1", axis: "x", posMm: 50 },
          { id: "gy1", axis: "y", posMm: 40 },
        ],
      }),
    );
    expect(html).toContain('data-testid="rulers-overlay"');
    expect(html).toContain('data-testid="ruler-top"');
    expect(html).toContain('data-testid="ruler-left"');
    expect(html).toContain('data-testid="ruler-cursor-x"');
    expect(html).toContain('data-testid="ruler-cursor-y"');
    expect(html).toContain('data-testid="guide-gx1"');
    expect(html).toContain('data-testid="guide-gy1"');
    expect(RULER_SIZE_PX).toBe(20);
    // Strict brand palette guard: zero forbidden neon green/cyan hexes
    expect(html).not.toMatch(/#34D399|#10B981|#38BDF8/i);
  });
});

describe("TransformInspector — Callbacks & Controls", () => {
  it("detects stroke dash presets accurately", () => {
    expect(detectDashPreset([])).toBe("solid");
    expect(detectDashPreset([4, 2.5])).toBe("dashed");
    expect(detectDashPreset([1, 2])).toBe("dotted");
    expect(detectDashPreset([8, 3])).toBe("long-dash");
    expect(DASH_PRESETS).toHaveLength(4);
  });

  it("renders cleanly with Editorial Terracotta tokens and invokes all Transform, Align, Pathfinder, Stroke & Swatch callbacks", () => {
    const onFlipHorizontal = vi.fn();
    const onFlipVertical = vi.fn();
    const onRotateBy = vi.fn();
    const onAlign = vi.fn<(op: AlignOperation, ref: AlignReference) => void>();
    const onSelectAlignRef = vi.fn<(ref: AlignReference) => void>();
    const onPathfinder = vi.fn<(op: PathfinderOperation) => void>();
    const onConvertToPath = vi.fn();
    const onChangeFill = vi.fn();
    const onChangeStroke = vi.fn();
    const onChangeStrokePt = vi.fn();
    const onChangeDash = vi.fn();
    const onChangeLineCap = vi.fn();
    const onChangeLineJoin = vi.fn();
    const onChangeMarkerStart = vi.fn();
    const onChangeMarkerEnd = vi.fn();
    const onChangeCornerRadius = vi.fn();
    const onActivateEyedropper = vi.fn();

    const baseProps = {
      selectionCount: 3,
      fill: "#DE7454",
      stroke: "#233044",
      strokePt: 1.5,
      dash: [] as number[],
      lineCap: "round" as const,
      lineJoin: "round" as const,
      markerStart: "none" as const,
      markerEnd: "arrow" as const,
      cornerRadiusMm: 3,
      onFlipHorizontal,
      onFlipVertical,
      onRotateBy,
      onAlign,
      onPathfinder,
      onConvertToPath,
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
    };

    // 1. SSR smoke render of stateful TransformInspector + brand palette guard
    const html = renderToStaticMarkup(React.createElement(TransformInspector, baseProps));
    expect(html).toContain('data-testid="transform-inspector"');
    expect(html).toContain("Convert Shape to Editable Bézier Path");
    expect(html).toContain('data-testid="marker-start-select"');
    expect(html).toContain('data-testid="marker-end-select"');
    expect(html).toContain('role="combobox"');
    expect(html).not.toContain("<select");
    expect(html).not.toMatch(/#34D399|#10B981|#38BDF8/i);

    // 2. Direct React element tree interaction for every callback
    const tree = TransformInspectorView({
      ...baseProps,
      alignRef: "artboard",
      onSelectAlignRef,
      swatchTarget: "fill",
      onSelectSwatchTarget: vi.fn(),
    });

    const click = (testId: string) => {
      const el = findByTestId(tree, testId);
      expect(el, `missing element ${testId}`).not.toBeNull();
      const handler = el!.props.onClick as (() => void) | undefined;
      expect(handler, `missing onClick on ${testId}`).toBeTypeOf("function");
      handler!();
    };
    const change = (testId: string, value: string) => {
      const el = findByTestId(tree, testId);
      expect(el, `missing element ${testId}`).not.toBeNull();
      const handler = el!.props.onChange as ((e: { target: { value: string } }) => void) | undefined;
      expect(handler, `missing onChange on ${testId}`).toBeTypeOf("function");
      handler!({ target: { value } });
    };

    const pick = (triggerTestId: string, value: string) => {
      const el = findByTestId(tree, triggerTestId);
      expect(el, `missing picker ${triggerTestId}`).not.toBeNull();
      const options = el!.props.options as Array<{ value: string; label: string }> | undefined;
      expect(options?.some((o) => o.value === "tbar" && o.label === "T-Bar Inhibition")).toBe(true);
      const handler = el!.props.onChange as ((v: string) => void) | undefined;
      expect(handler, `missing Picker onChange on ${triggerTestId}`).toBeTypeOf("function");
      handler!(value);
    };

    // Quick transform
    click("btn-flip-h");
    click("btn-flip-v");
    click("btn-rotate-ccw");
    click("btn-rotate-cw");
    expect(onFlipHorizontal).toHaveBeenCalledTimes(1);
    expect(onFlipVertical).toHaveBeenCalledTimes(1);
    expect(onRotateBy).toHaveBeenNthCalledWith(1, -90);
    expect(onRotateBy).toHaveBeenNthCalledWith(2, 90);

    // Align & Distribute (all 8 + reference toggle)
    click("align-to-selection");
    expect(onSelectAlignRef).toHaveBeenCalledWith("selection");
    const alignOps: AlignOperation[] = ["left", "center-h", "right", "top", "middle-v", "bottom", "dist-h", "dist-v"];
    for (const op of alignOps) click(`align-btn-${op}`);
    expect(onAlign).toHaveBeenCalledTimes(8);
    expect(onAlign).toHaveBeenCalledWith("dist-h", "artboard");

    // Pathfinder (all 4 + convert to path)
    const pfOps: PathfinderOperation[] = ["unite", "subtract", "intersect", "exclude"];
    for (const op of pfOps) click(`pathfinder-${op}`);
    expect(onPathfinder.mock.calls.map((c) => c[0])).toEqual(pfOps);
    click("btn-convert-to-path");
    expect(onConvertToPath).toHaveBeenCalledTimes(1);

    // Stroke dash presets, caps, joins, markers, corner radius
    click("dash-preset-long-dash");
    expect(onChangeDash).toHaveBeenCalledWith([8, 3], "long-dash");
    change("stroke-pt-slider", "3.5");
    expect(onChangeStrokePt).toHaveBeenCalledWith(3.5);
    click("line-cap-square");
    expect(onChangeLineCap).toHaveBeenCalledWith("square");
    click("line-join-bevel");
    expect(onChangeLineJoin).toHaveBeenCalledWith("bevel");
    pick("marker-start-select", "circle");
    expect(onChangeMarkerStart).toHaveBeenCalledWith("circle");
    pick("marker-end-select", "tbar");
    expect(onChangeMarkerEnd).toHaveBeenCalledWith("tbar");
    change("corner-radius-slider", "8.5");
    expect(onChangeCornerRadius).toHaveBeenCalledWith(8.5);

    // Eyedropper & Swatches (Editorial + Okabe-Ito)
    click("btn-eyedropper");
    expect(onActivateEyedropper).toHaveBeenCalledTimes(1);
    click(`swatch-editorial-${EDITORIAL_SWATCHES[0].hex.slice(1)}`);
    expect(onChangeFill).toHaveBeenCalledWith(EDITORIAL_SWATCHES[0].hex);
    click(`swatch-okabe-${OKABE_ITO_SWATCHES[2].hex.slice(1)}`);
    expect(onChangeFill).toHaveBeenCalledWith(OKABE_ITO_SWATCHES[2].hex);
  });
});

describe("VectorToolEngine — Grouped / Paneled Scissors & Free Transform + Shortcuts", () => {
  it("maps Shift+C to scissors and leaves bare C unmapped (reserved for Connector)", () => {
    expect(toolForShortcut("c")).toBeNull();
    expect(toolForShortcut("C")).toBeNull();
    expect(toolForShortcut("c", { shift: true })).toBe("scissors");
    expect(toolForShortcut("C", { shift: true })).toBe("scissors");
    expect(toolForShortcut("k", { shift: true })).toBe("knife");
    expect(toolForShortcut("m", { shift: true })).toBe("shape_builder");
  });

  it("Scissors snaps and emits world mm accurately on a node inside a translated, rotated, and scaled parent group", () => {
    // Parent group translated [30, 40], rotated 90°, scaled 2x:
    // apply(parentMatrix, [x, y]) = [30 - 2*y, 40 + 2*x]
    const parentMatrix = poseMatrix({ originMm: [30, 40], rotationDeg: 90, scale: 2 });
    const groupedPath: VectorPathNode = {
      id: "vp_grouped",
      name: "Grouped Line",
      type: "vector_path",
      originMm: [5, 0],
      rotationDeg: 0,
      scale: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      anchors: [
        { x: 0, y: 0, smooth: false },
        { x: 10, y: 0, smooth: false },
      ],
      closed: false,
      fill: null,
      stroke: "#233044",
      strokePt: 1,
    };
    const cutTarget: ScissorsCutTarget = { ...groupedPath, parentMatrix };

    // In parent-local space the segment is (5,0) -> (15,0) with midpoint (10,0).
    // In world space that maps to (30, 50) -> (30, 70) with midpoint (30, 60).
    const engine = new VectorToolEngine();
    engine.setTool("scissors");
    const ctx = { cutTargets: [cutTarget], hitToleranceMm: 1 };

    // Hover 0.8 mm off the world segment -> within 1 mm world tolerance
    engine.onPointerMove([30.8, 60], {}, ctx);
    const hover = engine.getScissorsPreview();
    expect(hover).toEqual({ nodeId: "vp_grouped", point: [30, 60], atAnchor: false });

    // Hover 1.5 mm off the world segment -> outside 1 mm world tolerance
    engine.onPointerMove([31.5, 60], {}, ctx);
    expect(engine.getScissorsPreview()).toBeNull();

    // Hover near endpoint anchor (30, 70)
    engine.onPointerMove([30.4, 70], {}, ctx);
    expect(engine.getScissorsPreview()).toEqual({ nodeId: "vp_grouped", point: [30, 70], atAnchor: true });

    // Click near midpoint -> emits world mm [30, 60]
    const action = engine.onPointerDown([30.6, 60], {}, ctx);
    expect(action).toEqual({ kind: "scissors_cut", nodeId: "vp_grouped", pointMm: [30, 60] });

    // Converting emitted world point back into parent-local splits the path cleanly into 2 equal halves
    if (action.kind === "scissors_cut") {
      const localCutPt = apply(invert(parentMatrix), action.pointMm);
      expect(localCutPt[0]).toBeCloseTo(10, 3);
      expect(localCutPt[1]).toBeCloseTo(0, 3);
      const pieces = scissorsSplitAtPoint(groupedPath, localCutPt);
      expect(pieces).toHaveLength(2);
    }

    // Also verify scale-down parent (0.5x) accepts 0.8 mm world distance (1.6 mm parent-local)
    const shrunkParent = poseMatrix({ originMm: [10, 10], rotationDeg: 0, scale: 0.5 });
    const shrunkTarget: ScissorsCutTarget = { ...groupedPath, parentMatrix: shrunkParent };
    // World segment: (12.5, 10) -> (17.5, 10), midpoint (15, 10)
    engine.onPointerMove([15, 10.8], {}, { cutTargets: [shrunkTarget], hitToleranceMm: 1 });
    expect(engine.getScissorsPreview()).toEqual({ nodeId: "vp_grouped", point: [15, 10], atAnchor: false });
  });

  it("Free Transform maps pointer & preview handles accurately through a translated, rotated, and scaled parent group", () => {
    // Parent group translated [40, 20], rotated 90°, scaled 2x:
    // apply(parentMatrix, [x, y]) = [40 - 2*y, 20 + 2*x]
    const parentMatrix = poseMatrix({ originMm: [40, 20], rotationDeg: 90, scale: 2 });
    const target: FreeTransformTarget = {
      id: "child_rect",
      originMm: [10, 5],
      rotationDeg: 0,
      scale: 1,
      localBox: { x: 0, y: 0, w: 10, h: 6 },
      parentMatrix,
    };

    const engine = new VectorToolEngine();
    engine.setTool("free_transform");

    // 1. Preview corners & handles are in world mm:
    // parent-local nw=(10,5), ne=(20,5), se=(20,11), sw=(10,11)
    // world: nw=(30,40), ne=(30,60), se=(18,60), sw=(18,40)
    const idlePreview = engine.getFreeTransformPreview(target);
    expect(idlePreview).not.toBeNull();
    expect(idlePreview!.outline[0][0]).toBeCloseTo(30, 3);
    expect(idlePreview!.outline[0][1]).toBeCloseTo(40, 3);
    expect(idlePreview!.outline[2][0]).toBeCloseTo(18, 3);
    expect(idlePreview!.outline[2][1]).toBeCloseTo(60, 3);

    // 2. Grab SE handle in world mm (18, 60) and drag to world (6, 80) (= parent-local (30, 17)):
    // This doubles both width (10->20) and height (6->12) while keeping NW fixed at parent-local (10, 5) / world (30, 40).
    const ctx = { transformTarget: target, hitToleranceMm: 1 };
    const down = engine.onPointerDown([18, 60], {}, ctx);
    expect(down.kind).toBe("preview");

    const move = engine.onPointerMove([6, 80], {}, ctx);
    expect(move.kind).toBe("free_transform");
    if (move.kind === "free_transform") {
      expect(move.commit).toBe(false);
      expect(move.patch.originMm[0]).toBeCloseTo(10, 3);
      expect(move.patch.originMm[1]).toBeCloseTo(5, 3);
      expect(move.patch.scaleX).toBeCloseTo(2, 3);
      expect(move.patch.scaleY).toBeCloseTo(2, 3);
    }

    // Active preview handles track the dragged world corner directly
    const activePreview = engine.getFreeTransformPreview(target);
    expect(activePreview!.active).toBe(true);
    expect(activePreview!.outline[0][0]).toBeCloseTo(30, 3);
    expect(activePreview!.outline[0][1]).toBeCloseTo(40, 3);
    expect(activePreview!.outline[2][0]).toBeCloseTo(6, 3);
    expect(activePreview!.outline[2][1]).toBeCloseTo(80, 3);

    const up = engine.onPointerUp([6, 80], {}, ctx);
    expect(up.kind).toBe("free_transform");
    if (up.kind === "free_transform") {
      expect(up.commit).toBe(true);
      expect(up.patch.scaleX).toBeCloseTo(2, 3);
      expect(up.patch.scaleY).toBeCloseTo(2, 3);
    }

    // 3. Move inside the transformed box: center is parent-local (15, 8) -> world (24, 50).
    // Dragging by world delta (+10, -4) equals parent-local delta (-2, -5).
    engine.onPointerDown([24, 50], {}, ctx);
    const moved = engine.onPointerUp([34, 46], {}, ctx);
    expect(moved.kind).toBe("free_transform");
    if (moved.kind === "free_transform") {
      expect(moved.patch.originMm[0]).toBeCloseTo(8, 3);
      expect(moved.patch.originMm[1]).toBeCloseTo(0, 3);
    }
  });
});

describe("isNodeEditableInScope — Isolation, Locks & Hidden Layers", () => {
  it("enforces node/ancestor/layer locks, visibility, and strict descendant checks in isolation mode", () => {
    const d = emptyDoc("scope-test", "nature-2col", 100, "Scope Test");
    const makeRect = (id: string, extra: Partial<ShapeNode> = {}): ShapeNode => ({
      id,
      name: id,
      type: "shape",
      kind: "rect",
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      widthMm: 10,
      heightMm: 10,
      radiusMm: 0,
      fill: "#DE7454",
      stroke: "#233044",
      strokePt: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      ...extra,
    });
    const makeGroup = (id: string, children: string[], extra: Partial<GroupNode> = {}): GroupNode => ({
      id,
      name: id,
      type: "group",
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      children,
      panel: null,
      ...extra,
    });

    d.nodes["r_open"] = makeRect("r_open");
    d.nodes["r_locked"] = makeRect("r_locked", { locked: true });
    d.nodes["r_hidden"] = makeRect("r_hidden", { visible: false });
    d.nodes["r_in_iso"] = makeRect("r_in_iso");
    d.nodes["r_in_iso_locked"] = makeRect("r_in_iso_locked", { locked: true });
    d.nodes["r_in_sub_locked"] = makeRect("r_in_sub_locked");
    d.nodes["g_sub_locked"] = makeGroup("g_sub_locked", ["r_in_sub_locked"], { locked: true });
    d.nodes["g_iso"] = makeGroup("g_iso", ["r_in_iso", "r_in_iso_locked", "g_sub_locked"]);
    d.nodes["r_on_locked_layer"] = makeRect("r_on_locked_layer");
    d.nodes["r_on_hidden_layer"] = makeRect("r_on_hidden_layer");

    d.layers = [
      { id: "layer-1", name: "Main", visible: true, locked: false, roots: ["r_open", "r_locked", "r_hidden", "g_iso"] },
      { id: "layer-2", name: "Locked", visible: true, locked: true, roots: ["r_on_locked_layer"] },
      { id: "layer-3", name: "Hidden", visible: false, locked: false, roots: ["r_on_hidden_layer"] },
    ];

    // Outside isolation mode
    expect(isNodeEditableInScope(d, "r_open", null)).toBe(true);
    expect(isNodeEditableInScope(d, "r_locked", null)).toBe(false);
    expect(isNodeEditableInScope(d, "r_hidden", null)).toBe(false);
    expect(isNodeEditableInScope(d, "r_in_iso", null)).toBe(true);
    expect(isNodeEditableInScope(d, "r_in_sub_locked", null)).toBe(false);
    expect(isNodeEditableInScope(d, "r_on_locked_layer", null)).toBe(false);
    expect(isNodeEditableInScope(d, "r_on_hidden_layer", null)).toBe(false);
    expect(isNodeEditableInScope(d, "missing", null)).toBe(false);

    // Inside isolation mode on g_iso: ONLY unlocked visible strict descendants of g_iso are editable
    expect(isNodeEditableInScope(d, "g_iso", "g_iso")).toBe(false);
    expect(isNodeEditableInScope(d, "r_open", "g_iso")).toBe(false);
    expect(isNodeEditableInScope(d, "r_in_iso", "g_iso")).toBe(true);
    expect(isNodeEditableInScope(d, "r_in_iso_locked", "g_iso")).toBe(false);
    expect(isNodeEditableInScope(d, "r_in_sub_locked", "g_iso")).toBe(false);
  });
});
