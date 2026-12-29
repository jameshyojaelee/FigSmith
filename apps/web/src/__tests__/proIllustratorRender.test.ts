import { describe, expect, it } from "vitest";
import { creditsInUse } from "../audit/presentation";
import { runReviewer } from "../audit/reviewer";
import { assets } from "../bridge/assets";
import { creditFor } from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import { breakApartSelection } from "../scene/breakApart";
import { buildDisplayList, type LinearGradientPaint, type PathDraw, type PushDraw, type SpriteDraw, type TextDraw } from "../render/displayList";
import { exportArtboardSvg, exportSvg } from "../render/exportFigure";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import {
  emptyDoc,
  insertEdits,
  makeArtboardSpec,
  makeShape,
  makeSymbolInstance,
  makeText,
  makeVectorPath,
} from "../scene/factory";
import {
  apply,
  localBox,
  poseMatrix,
  sampleAtDistance,
  sampleCmdsArcLength,
  samplePathPointAndTangent,
  textLocalBox,
  worldBounds,
  wrapTextLines,
} from "../scene/geometry";
import { PT_TO_MM } from "../scene/registry";
import { applyEdits, DocStore } from "../scene/store";
import type {
  ConnectorNode,
  Credit,
  FigSmithDocV1,
  GroupNode,
  IconNode,
  LinkedPanelNode,
  PatternKind,
  ScaleBarNode,
  SceneNode,
  ShapeNode,
  Source,
  SymbolDef,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import { MAX_EXPANDED_INSTANCES, validateDoc, ValidationError } from "../scene/validate";
import { hitTest } from "../ui/interaction";

function dummySource(key = "img1"): Source {
  const sha = "a".repeat(64);
  return {
    selector: { app: "local", file: "microscopy.png", kind: "image", key },
    render: { preset: "nature-2col", widthMm: 60, heightMm: 40, dpi: 300, format: "png" },
    history: [
      {
        sourceSha256: sha,
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "1.0.0",
        modality: "fluorescence",
        audit: null,
        media: {
          mime: "image/png",
          sha256: sha,
          bytes: 128,
          nativePx: [600, 400],
          umPerPx: 0.2,
          embeddedBarVerified: false,
        },
      },
    ],
  };
}

describe("Pro Illustrator AST Validation & Backwards Compatibility", () => {
  it("keeps legacy v1 documents 100% backwards-compatible byte-for-byte", () => {
    let doc = emptyDoc("legacy-compat");
    const r = makeShape(doc, [10, 10], "rect", 20, 12);
    doc = applyEdits(doc, insertEdits(doc, r), creditFor);
    const t = makeText(doc, [12, 18], "Legacy label");
    doc = applyEdits(doc, insertEdits(doc, t), creditFor);

    const bytes = encodeCanonical(doc);
    const roundTripped = encodeCanonical(validateDoc(parseStrict(bytes)));
    expect(roundTripped).toBe(bytes);
    expect(bytes).not.toContain("blendMode");
    expect(bytes).not.toContain("fillGradient");
    expect(bytes).not.toContain("artboards");
    expect(bytes).not.toContain("symbols");
  });

  it("validates rich paints, blend modes, appearance stack, and rejects out-of-range or unknown fields", () => {
    let doc = emptyDoc("rich-paints-val");
    const rectNode = makeShape(doc, [10, 10], "rect", 30, 20, {
      fill: null,
      fillGradient: {
        kind: "linear",
        angleDeg: 45,
        stops: [
          { offset: 0, color: "slot1" },
          { offset: 0.5, color: "#FFFFFF", opacity: 0.8 },
          { offset: 1, color: "slot2" },
        ],
      },
      extraStrokes: [
        { stroke: "#FFFFFF", strokePt: 3, underFill: true },
        { stroke: "stroke", strokePt: 0.5, dash: [2, 1], opacity: 0.7, underFill: false },
      ],
      blendMode: "multiply",
    });
    doc = applyEdits(doc, insertEdits(doc, rectNode), creditFor);
    expect(() => validateDoc(doc)).not.toThrow();

    // Non-monotonic gradient stops rejected
    const badStopsDoc = {
      ...doc,
      nodes: {
        ...doc.nodes,
        [rectNode.id]: {
          ...rectNode,
          fillGradient: {
            kind: "linear" as const,
            angleDeg: 0,
            stops: [
              { offset: 0.8, color: "slot1" as const },
              { offset: 0.2, color: "slot2" as const },
            ],
          },
        },
      },
    };
    expect(() => validateDoc(badStopsDoc)).toThrow(ValidationError);

    // Unknown field on fillGradient rejected (closed record)
    const unknownGradKeyDoc = {
      ...doc,
      nodes: {
        ...doc.nodes,
        [rectNode.id]: {
          ...rectNode,
          fillGradient: {
            kind: "linear",
            angleDeg: 0,
            stops: [
              { offset: 0, color: "slot1" },
              { offset: 1, color: "slot2" },
            ],
            bogus: true,
          },
        },
      },
    };
    expect(() => validateDoc(unknownGradKeyDoc)).toThrow(ValidationError);

    // Invalid blendMode rejected
    const badBlendDoc = {
      ...doc,
      nodes: { ...doc.nodes, [rectNode.id]: { ...rectNode, blendMode: "color-dodge" } },
    };
    expect(() => validateDoc(badBlendDoc)).toThrow(ValidationError);

    // Out-of-range fillPattern spacingMm (> 20) rejected
    const badPatDoc = {
      ...doc,
      nodes: {
        ...doc.nodes,
        [rectNode.id]: {
          ...rectNode,
          fillPattern: { kind: "hatch45", color: "stroke", spacingMm: 25 },
        },
      },
    };
    expect(() => validateDoc(badPatDoc)).toThrow(ValidationError);

    // Too many extraStrokes (> 8) rejected
    const tooManyStrokes = Array.from({ length: 9 }, () => ({ stroke: "stroke" as const, strokePt: 0.5 }));
    const badStrokesDoc = {
      ...doc,
      nodes: { ...doc.nodes, [rectNode.id]: { ...rectNode, extraStrokes: tooManyStrokes } },
    };
    expect(() => validateDoc(badStrokesDoc)).toThrow(ValidationError);
  });

  it("validates Pose non-uniform scale/shear, compound subpaths, rich typography, clips, panels, artboards, symbols & repeats", () => {
    let doc = emptyDoc("all-pro-features");

    // 1. Compound vector path with shear + scaleX/Y
    const compound: VectorPathNode = {
      ...makeVectorPath(
        doc,
        [10, 10],
        [
          { x: 0, y: 0 },
          { x: 20, y: 0 },
          { x: 20, y: 20 },
          { x: 0, y: 20 },
        ],
        {
          closed: true,
          fill: "slot1",
          stroke: "stroke",
          strokePt: 0.75,
          fillRule: "evenodd",
          subpaths: [
            {
              anchors: [
                { x: 5, y: 5 },
                { x: 15, y: 5 },
                { x: 15, y: 15 },
                { x: 5, y: 15 },
              ],
              closed: true,
            },
          ],
        },
      ),
      scaleX: 1.5,
      scaleY: 0.75,
      skewXDeg: 15,
      skewYDeg: -10,
    };
    doc = applyEdits(doc, insertEdits(doc, compound), creditFor);

    // 2. Rich text referencing compound path
    const richText = makeText(doc, [5, 45], "Curved pathway label", 9, "left", {
      fontFamily: "Georgia",
      boxWidthMm: 40,
      lineHeight: 1.4,
      letterSpacingEm: 0.08,
      pathId: compound.id,
      pathOffset: 0.1,
      haloHex: "#FFFFFF",
      haloPt: 2,
      outlined: true,
    });
    doc = applyEdits(doc, insertEdits(doc, richText), creditFor);

    // 3. Linked panels with cropRect, clipShape, zoomSource
    const srcPanel: LinkedPanelNode = {
      id: "panel-src",
      name: "Source",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [60, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "panel-src",
      widthMm: 50,
      heightMm: 40,
    };
    const insetPanel: LinkedPanelNode = {
      id: "panel-zoom",
      name: "Zoom",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [120, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "panel-src",
      widthMm: 30,
      heightMm: 30,
      cropRect: { x: 0.25, y: 0.25, w: 0.5, h: 0.5 },
      clipShape: "rounded_rect",
      clipRadiusMm: 4,
      zoomSource: {
        panelId: "panel-src",
        rectNorm: { x: 0.25, y: 0.25, w: 0.5, h: 0.5 },
        showCalloutLines: true,
        stroke: "#DC2626",
        strokePt: 0.8,
      },
    };
    doc = {
      ...doc,
      provenance: { ...doc.provenance, "panel-src": dummySource("src") },
      nodes: { ...doc.nodes, [srcPanel.id]: srcPanel, [insetPanel.id]: insetPanel },
      layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, srcPanel.id, insetPanel.id] }],
    };

    // 4. Secondary artboard + live symbol + radial repeat instance
    const symShape: ShapeNode = {
      id: "sym-dot",
      name: "Dot",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "ellipse",
      widthMm: 4,
      heightMm: 4,
      radiusMm: 0,
      fill: "slot3",
      stroke: "stroke",
      strokePt: 0.5,
    };
    const symDef: SymbolDef = {
      id: "bead",
      name: "Bead",
      widthMm: 4,
      heightMm: 4,
      nodes: { "sym-dot": symShape },
      rootIds: ["sym-dot"],
    };
    const symInst = makeSymbolInstance(doc, "bead", [90, 90], {
      repeat: { kind: "radial", count: 8, radiusMm: 12, startAngleDeg: 0, rotateItems: true },
    });
    doc = {
      ...doc,
      artboards: [makeArtboardSpec("ab-2", "Supplement", [200, 0], "nature-1col", 90)],
      symbols: { bead: symDef },
      nodes: { ...doc.nodes, [symInst.id]: symInst },
      layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, symInst.id] }],
    };

    const canonical = encodeCanonical(validateDoc(doc));
    expect(encodeCanonical(validateDoc(parseStrict(canonical)))).toBe(canonical);

    // Invalid Pose skewXDeg (> 80) rejected
    expect(() =>
      validateDoc({ ...doc, nodes: { ...doc.nodes, [compound.id]: { ...compound, skewXDeg: 85 } } }),
    ).toThrow(ValidationError);

    // Invalid Pose scaleX (<= 0) rejected
    expect(() =>
      validateDoc({ ...doc, nodes: { ...doc.nodes, [compound.id]: { ...compound, scaleX: 0 } } }),
    ).toThrow(ValidationError);

    // Invalid NormRect (x + w > 1.0001) rejected
    expect(() =>
      validateDoc({
        ...doc,
        nodes: { ...doc.nodes, [insetPanel.id]: { ...insetPanel, cropRect: { x: 0.7, y: 0, w: 0.5, h: 0.5 } } },
      }),
    ).toThrow(ValidationError);

    // Invalid TextNode lineHeight (> 3.0) rejected
    expect(() =>
      validateDoc({ ...doc, nodes: { ...doc.nodes, [richText.id]: { ...richText, lineHeight: 3.5 } } }),
    ).toThrow(ValidationError);

    // Invalid TextNode dangling pathId rejected
    expect(() =>
      validateDoc({ ...doc, nodes: { ...doc.nodes, [richText.id]: { ...richText, pathId: "missing-path" } } }),
    ).toThrow(ValidationError);

    // Invalid GroupNode grid repeat (> 256 cells) rejected
    expect(() =>
      validateDoc({
        ...doc,
        nodes: {
          ...doc.nodes,
          [symInst.id]: {
            ...symInst,
            repeat: { kind: "grid" as const, rows: 20, cols: 20, gapXMm: 5, gapYMm: 5 },
          },
        },
      }),
    ).toThrow(ValidationError);

    // Invalid recursive symbol cycle rejected
    const cyclicDoc: FigSmithDocV1 = {
      ...doc,
      symbols: {
        symA: {
          id: "symA",
          name: "A",
          widthMm: 10,
          heightMm: 10,
          rootIds: ["gA"],
          nodes: {
            gA: {
              id: "gA",
              name: "gA",
              visible: true,
              locked: false,
              opacity: 1,
              creditIds: [],
              originMm: [0, 0],
              rotationDeg: 0,
              scale: 1,
              type: "group",
              children: [],
              panel: null,
              symbolRef: "symB",
            },
          },
        },
        symB: {
          id: "symB",
          name: "B",
          widthMm: 10,
          heightMm: 10,
          rootIds: ["gB"],
          nodes: {
            gB: {
              id: "gB",
              name: "gB",
              visible: true,
              locked: false,
              opacity: 1,
              creditIds: [],
              originMm: [0, 0],
              rotationDeg: 0,
              scale: 1,
              type: "group",
              children: [],
              panel: null,
              symbolRef: "symA",
            },
          },
        },
        bead: symDef,
      },
    };
    expect(() => validateDoc(cyclicDoc)).toThrow(/cycle/i);

    // Invalid clipChildId (referencing non-child or non-shape) rejected
    const badClipGroup: GroupNode = {
      id: "bad-clip-group",
      name: "BadClip",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
      clipChildId: compound.id,
    };
    expect(() =>
      validateDoc({
        ...doc,
        nodes: { ...doc.nodes, [badClipGroup.id]: badClipGroup },
        layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, badClipGroup.id] }],
      }),
    ).toThrow(ValidationError);
  });
});

describe("Geometry: poseMatrix, wrapTextLines, samplePathPointAndTangent & Compound localBox", () => {
  it("computes exact non-uniform scale and shear in poseMatrix while matching legacy uniform poses", () => {
    const legacy = poseMatrix({ originMm: [10, 20], rotationDeg: 30, scale: 2 });
    const explicitDefault = poseMatrix({
      originMm: [10, 20],
      rotationDeg: 30,
      scale: 2,
      scaleX: 1,
      scaleY: 1,
      skewXDeg: 0,
      skewYDeg: 0,
    });
    for (let i = 0; i < 6; i++) expect(explicitDefault[i]).toBeCloseTo(legacy[i], 10);

    // Pure non-uniform scale
    const stretched = poseMatrix({ originMm: [5, 8], rotationDeg: 0, scale: 2, scaleX: 1.5, scaleY: 0.5 });
    expect(apply(stretched, [10, 10])).toEqual([5 + 30, 8 + 10]);

    // Pure skewX 45 deg: (0, 10) -> (10, 10)
    const sheared = poseMatrix({ originMm: [0, 0], rotationDeg: 0, scale: 1, skewXDeg: 45 });
    const p = apply(sheared, [0, 10]);
    expect(p[0]).toBeCloseTo(10, 6);
    expect(p[1]).toBeCloseTo(10, 6);

    // Rotate 90 deg * Scale(2, 1): (1, 0) -> (0, 2), (0, 1) -> (-1, 0)
    const rotScale = poseMatrix({ originMm: [0, 0], rotationDeg: 90, scale: 1, scaleX: 2, scaleY: 1 });
    const pX = apply(rotScale, [1, 0]);
    const pY = apply(rotScale, [0, 1]);
    expect(pX[0]).toBeCloseTo(0, 6);
    expect(pX[1]).toBeCloseTo(2, 6);
    expect(pY[0]).toBeCloseTo(-1, 6);
    expect(pY[1]).toBeCloseTo(0, 6);
  });

  it("word-wraps area text within boxWidthMm and expands textLocalBox height", () => {
    const doc = emptyDoc("wrap-test");
    const unwrapped: TextNode = makeText(doc, [0, 0], "Mitochondrial oxidative phosphorylation pathway", 10, "left");
    const wrapped: TextNode = { ...unwrapped, boxWidthMm: 28, lineHeight: 1.5 };

    const lines = wrapTextLines(wrapped, 28);
    expect(lines.length).toBeGreaterThanOrEqual(3);
    expect(lines.map((l) => l.map((r) => r.text).join("")).join(" ")).toBe(
      "Mitochondrial oxidative phosphorylation pathway",
    );

    const bSingle = textLocalBox(unwrapped);
    const bWrap = textLocalBox(wrapped);
    expect(bWrap.h).toBeGreaterThan(bSingle.h * 2);
  });

  it("samples midpoint and tangent along VectorPathNode and includes subpaths in localBox", () => {
    let doc = emptyDoc("sample-path");
    const linePath = makeVectorPath(
      doc,
      [10, 20],
      [
        { x: 0, y: 0 },
        { x: 40, y: 0 },
      ],
      {
        closed: false,
        stroke: "stroke",
        strokePt: 1,
        subpaths: [
          {
            anchors: [
              { x: 0, y: 30 },
              { x: 50, y: 30 },
            ],
            closed: false,
          },
        ],
      },
    );
    doc = applyEdits(doc, insertEdits(doc, linePath), creditFor);

    // localBox includes subpath extending to x=50, y=30
    const lb = localBox(doc, linePath);
    expect(lb).toEqual({ x: 0, y: 0, w: 50, h: 30 });

    // Single-contour path sampling
    const simple = makeVectorPath(
      doc,
      [10, 20],
      [
        { x: 0, y: 0 },
        { x: 40, y: 0 },
      ],
      { closed: false, stroke: "stroke", strokePt: 1 },
    );
    doc = applyEdits(doc, insertEdits(doc, simple), creditFor);
    const mid = samplePathPointAndTangent(doc, simple.id, 0.5)!;
    expect(mid).not.toBeNull();
    expect(mid.point[0]).toBeCloseTo(30, 3);
    expect(mid.point[1]).toBeCloseTo(20, 3);
    expect(mid.tangent[0]).toBeCloseTo(1, 3);
    expect(mid.tangent[1]).toBeCloseTo(0, 3);
    expect(mid.angleDeg).toBeCloseTo(0, 3);
    expect(mid.totalLengthMm).toBeCloseTo(40, 3);
  });
});

describe("DisplayList & SVG Export: Pro Illustrator Rendering Parity", () => {
  it("exports linear/radial gradients, all 6 hatch/dot patterns, blend modes, and extraStrokes stacking order", async () => {
    let doc = emptyDoc("paints-export");
    const linShape = makeShape(doc, [10, 10], "rect", 30, 20, {
      fill: null,
      fillGradient: {
        kind: "linear",
        angleDeg: 0,
        stops: [
          { offset: 0, color: "slot1" },
          { offset: 1, color: "slot2", opacity: 0.5 },
        ],
      },
      extraStrokes: [
        { stroke: "#FFFFFF", strokePt: 4, underFill: true },
        { stroke: "#DC2626", strokePt: 0.5, underFill: false },
      ],
      blendMode: "multiply",
    });
    const radShape = makeShape(doc, [50, 10], "ellipse", 24, 24, {
      fill: null,
      fillGradient: {
        kind: "radial",
        cx: 0.4,
        cy: 0.4,
        fx: 0.3,
        fy: 0.3,
        r: 0.5,
        stops: [
          { offset: 0, color: "#FFFFFF" },
          { offset: 1, color: "slot3" },
        ],
      },
    });
    doc = applyEdits(doc, insertEdits(doc, linShape), creditFor);
    doc = applyEdits(doc, insertEdits(doc, radShape), creditFor);

    const patterns: PatternKind[] = ["hatch45", "hatch135", "crosshatch", "dots", "horizontal", "vertical"];
    patterns.forEach((pk, idx) => {
      const pShape = makeShape(doc, [10 + idx * 25, 45], "rect", 20, 15, {
        fill: null,
        fillPattern: { kind: pk, color: "stroke", background: "#F8FAFC", spacingMm: 2, strokePt: 0.6 },
      });
      doc = applyEdits(doc, insertEdits(doc, pShape), creditFor);
    });

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });

    // Verify extraStrokes order around linShape main path: underFill (#FFFFFF) -> main fill -> overFill (#DC2626)
    const linPaths = list.filter((d): d is PathDraw => d.op === "path" && d.id === linShape.id);
    expect(linPaths).toHaveLength(3);
    expect(linPaths[0].stroke).toBe("#FFFFFF");
    expect(linPaths[0].fill).toBeNull();
    expect(linPaths[1].fillPaint?.kind).toBe("linear");
    expect(linPaths[2].stroke).toBe("#DC2626");
    expect(linPaths[2].fill).toBeNull();

    // Verify blendMode emitted on PushDraw
    expect(list.some((d): d is PushDraw => d.op === "push" && d.blendMode === "multiply")).toBe(true);

    const svg = await exportSvg(doc, list);
    expect(svg).toContain("<linearGradient");
    expect(svg).toContain("<radialGradient");
    expect(svg).toContain('style="mix-blend-mode:multiply;isolation:isolate"');
    // 6 distinct pattern defs (one per PatternKind)
    const patternMatches = svg.match(/<pattern\s/g) ?? [];
    expect(patternMatches.length).toBe(6);
    expect(svg).toContain("<circle"); // dots pattern
    expect(svg).toContain("<line"); // horizontal & vertical patterns
  });

  it("exports compound paths with fill-rule='evenodd' and Illustrator clipping masks with <clipPath>", async () => {
    let doc = emptyDoc("compound-clip");
    const donut = makeVectorPath(
      doc,
      [10, 10],
      [
        { x: 0, y: 0 },
        { x: 30, y: 0 },
        { x: 30, y: 30 },
        { x: 0, y: 30 },
      ],
      {
        closed: true,
        fill: "slot1",
        stroke: "stroke",
        strokePt: 0.75,
        fillRule: "evenodd",
        subpaths: [
          {
            anchors: [
              { x: 8, y: 8 },
              { x: 22, y: 8 },
              { x: 22, y: 22 },
              { x: 8, y: 22 },
            ],
            closed: true,
          },
        ],
      },
    );
    doc = applyEdits(doc, insertEdits(doc, donut), creditFor);

    // Clipping mask group: circular mask with stroke, clipping a filled rect
    const maskCircle = makeShape(doc, [0, 0], "ellipse", 25, 25, {
      fill: "#FF0000", // should NOT be painted because it is a clip child
      stroke: "#0F172A", // SHOULD be painted on top of clipped content
      strokePt: 1.0,
    });
    const clippedRect = makeShape(doc, [-5, -5], "rect", 35, 35, {
      fill: "slot2",
      stroke: null,
      strokePt: 0,
    });
    const clipGroup: GroupNode = {
      id: "clip-group-1",
      name: "ClipGroup",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [60, 10],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [maskCircle.id, clippedRect.id],
      panel: null,
      clipChildId: maskCircle.id,
    };
    doc = {
      ...doc,
      nodes: { ...doc.nodes, [maskCircle.id]: maskCircle, [clippedRect.id]: clippedRect, [clipGroup.id]: clipGroup },
      layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, clipGroup.id] }],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });

    // Mask circle should NOT be painted with its fill #FF0000, only its stroke #0F172A
    const maskDraws = list.filter((d): d is PathDraw => d.op === "path" && d.id === maskCircle.id);
    expect(maskDraws).toHaveLength(1);
    expect(maskDraws[0].fill).toBeNull();
    expect(maskDraws[0].stroke).toBe("#0F172A");

    const svg = await exportSvg(doc, list);
    expect(svg).toContain('fill-rule="evenodd"');
    expect(svg).toContain("<clipPath");
    expect(svg).not.toContain('fill="#FF0000"');
  });

  it("exports LinkedPanel cropRect, clipShape, and zoomSource ROI + callout lines", async () => {
    const sha = await assets.put(new Blob([new Uint8Array([137, 80, 78, 71])], { type: "image/png" }));
    const src = dummySource("loupe");
    src.history[0].media.sha256 = sha;

    const srcPanel: LinkedPanelNode = {
      id: "img-main",
      name: "Main Image",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "img-main",
      widthMm: 60,
      heightMm: 40,
    };
    const loupePanel: LinkedPanelNode = {
      id: "img-loupe",
      name: "Zoom Loupe",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [90, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "img-main",
      widthMm: 36,
      heightMm: 36,
      cropRect: { x: 0.25, y: 0.25, w: 0.5, h: 0.5 },
      clipShape: "circle",
      zoomSource: {
        panelId: "img-main",
        rectNorm: { x: 0.25, y: 0.25, w: 0.5, h: 0.5 },
        showCalloutLines: true,
        stroke: "#E11D48",
        strokePt: 0.8,
      },
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("zoom-loupe-test"),
      provenance: { "img-main": src },
      nodes: { "img-main": srcPanel, "img-loupe": loupePanel },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["img-main", "img-loupe"] }],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, {
      recolor: recolorSpec,
      mediaFor: () => ({ sha256: sha }),
    });

    // Loupe emits: circular clip push, cropped sprite, ROI box + inset border + 2 callout lines = 4 stroke paths
    const loupeSprite = list.find((d): d is SpriteDraw => d.op === "sprite" && d.id === "img-loupe");
    expect(loupeSprite?.cropRect).toEqual({ x: 0.25, y: 0.25, w: 0.5, h: 0.5 });
    const loupePaths = list.filter((d): d is PathDraw => d.op === "path" && d.id === "img-loupe");
    expect(loupePaths).toHaveLength(4);
    expect(loupePaths.every((p) => p.stroke === "#E11D48")).toBe(true);

    const svg = await exportSvg(doc, list);
    expect(svg).toContain("<clipPath");
    expect(svg).toContain('stroke="#E11D48"');
    // Cropped image width = 36 / 0.5 = 72, offset x = -0.25 * 72 = -18
    expect(svg).toContain('x="-18" y="-18" width="72" height="72"');
  });

  it("exports rich typography: wrapped area text, halo knockout, non-uniform matrix, and Text-on-Path <textPath>", async () => {
    let doc = emptyDoc("rich-text-export");
    const arcPath = makeVectorPath(
      doc,
      [10, 40],
      [
        { x: 0, y: 0, outX: 20, outY: -20 },
        { x: 60, y: 0, inX: 40, inY: -20 },
      ],
      { closed: false, stroke: "stroke", strokePt: 0.5 },
    );
    doc = applyEdits(doc, insertEdits(doc, arcPath), creditFor);

    const pathText = makeText(doc, [0, 0], "Plasma Membrane Arc", 9, "left", {
      fontFamily: "Georgia",
      pathId: arcPath.id,
      pathOffset: 0.25,
      haloHex: "#FFFFFF",
      haloPt: 2,
      letterSpacingEm: 0.05,
    });
    doc = applyEdits(doc, insertEdits(doc, pathText), creditFor);
    const skewedWrappedText: TextNode = {
      ...makeText(doc, [10, 70], "Long wrapped scientific callout text for figure panel", 8, "left", {
        boxWidthMm: 26,
        lineHeight: 1.45,
        outlined: true,
      }),
      scaleX: 1.25,
      skewXDeg: 12,
    };
    doc = applyEdits(doc, insertEdits(doc, skewedWrappedText), creditFor);

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const textDraws = list.filter((d): d is TextDraw => d.op === "text");
    expect(textDraws).toHaveLength(2);
    expect(textDraws[0].textPath?.offset).toBe(0.25);
    expect(textDraws[1].lines.length).toBeGreaterThanOrEqual(3);
    expect(textDraws[1].matrix).toBeDefined();

    const svg = await exportSvg(doc, list);
    expect(svg).toContain("<textPath");
    expect(svg).toContain('startOffset="25%"');
    expect(svg).toContain('paint-order="stroke fill"');
    // P0-1: absolute numeric letter-spacing on <tspan> (0.05 * 9pt * PT_TO_MM = 0.1588), never "em" on <text>
    expect(svg).not.toContain('letter-spacing="0.05em"');
    expect(svg).toContain('letter-spacing="0.1588"');
    expect(svg).toContain("'Georgia',");
    expect(svg).toContain('transform="matrix(');
    expect(svg).toContain('data-outlined="true"');
    expect(svg).toContain("<!-- figsmith:outlined-text-requires-rust-export -->");
  });

  it("expands Live Symbols and Radial, Grid & Path Parametric Repeats, and exports secondary artboards", async () => {
    let doc = emptyDoc("symbols-repeats-artboards");
    const guidePath = makeVectorPath(
      doc,
      [10, 100],
      [
        { x: 0, y: 0 },
        { x: 80, y: 0 },
      ],
      { closed: false, stroke: "stroke", strokePt: 0.5 },
    );
    doc = applyEdits(doc, insertEdits(doc, guidePath), creditFor);

    const symDot: ShapeNode = {
      id: "dot-1",
      name: "Dot",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 3,
      heightMm: 3,
      radiusMm: 0,
      fill: "slot1",
      stroke: null,
      strokePt: 0,
    };
    const symDef: SymbolDef = {
      id: "unit-cell",
      name: "Unit Cell",
      widthMm: 3,
      heightMm: 3,
      nodes: { "dot-1": symDot },
      rootIds: ["dot-1"],
    };

    const radialGroup: GroupNode = {
      ...makeSymbolInstance(doc, "unit-cell", [40, 40], {
        repeat: { kind: "radial", count: 6, radiusMm: 10, startAngleDeg: 0, rotateItems: true },
      }),
      id: "sym-radial",
      name: "Radial",
    };
    const gridGroup: GroupNode = {
      ...makeSymbolInstance(doc, "unit-cell", [100, 20], {
        repeat: { kind: "grid", rows: 2, cols: 3, gapXMm: 6, gapYMm: 6 },
      }),
      id: "sym-grid",
      name: "Grid",
    };
    const pathGroup: GroupNode = {
      ...makeSymbolInstance(doc, "unit-cell", [0, 0], {
        repeat: { kind: "path", pathId: guidePath.id, count: 5, alignTangent: true },
      }),
      id: "sym-path",
      name: "Path",
    };
    const ab2 = makeArtboardSpec("ab-supp", "Supplemental Panel", [210, 0], "nature-1col", 110);
    ab2.backgroundHex = "#0F172A";

    doc = {
      ...doc,
      artboards: [ab2],
      symbols: { "unit-cell": symDef },
      nodes: {
        ...doc.nodes,
        [radialGroup.id]: radialGroup,
        [gridGroup.id]: gridGroup,
        [pathGroup.id]: pathGroup,
      },
      layers: [
        {
          ...doc.layers[0],
          roots: [...doc.layers[0].roots, radialGroup.id, gridGroup.id, pathGroup.id],
        },
      ],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });

    // Total expanded dot-1 instances = 6 (radial) + 6 (2x3 grid) + 5 (path) = 17!
    const expandedDots = list.filter((d): d is PathDraw => d.op === "path" && d.id === "dot-1");
    expect(expandedDots).toHaveLength(17);

    // Secondary artboard SVG export uses its origin, dimensions, and dark background
    const svgAb2 = await exportArtboardSvg(doc, list, "ab-supp");
    expect(svgAb2).toContain('width="89mm" height="110mm"');
    expect(svgAb2).toContain('viewBox="210 0 89 110"');
    expect(svgAb2).toContain('<rect x="210" y="0" width="89" height="110" fill="#0F172A"/>');
  });
});

function dummyCredit(id: string): Credit {
  const sha = "b".repeat(64);
  return {
    id,
    title: `Icon ${id}`,
    source: "Bioicons",
    source_url: "https://bioicons.com",
    author: "Test Author",
    spdx: "CC-BY-4.0",
    zero_attribution_eligible: false,
    normalization_tier: "HarmonizeFull",
    sha256_raw: sha,
    sha256_norm: sha,
    sha256_verbatim: sha,
    modifications_history: ["Imported"],
    tags: ["test"],
    viewBox: [128, 128],
    ports: [],
    notice: "Test notice",
  };
}

describe("Phase 1B Adversarial Review Regression Suite (P0, P1 & P2)", () => {
  it("P0-1: emits absolute numeric letter-spacing per <tspan> (never em on <text>) for straight and path text", async () => {
    let doc = emptyDoc("p0-1-letter-spacing");
    const straight: TextNode = {
      ...makeText(doc, [10, 20], "CO", 10, "left", { letterSpacingEm: 0.1 }),
      runs: [
        { text: "CO", bold: false, italic: false, baseline: "normal", ink: "#000000" },
        { text: "2", bold: false, italic: false, baseline: "sub", ink: "#000000" },
      ],
    };
    doc = applyEdits(doc, insertEdits(doc, straight), creditFor);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);

    // Normal 10pt -> size = 3.5278 mm -> ls = 0.3528; sub 7.4pt (0.74x + 0.015em optical tracking) -> ls = 0.3002
    expect(svg).not.toMatch(/<text[^>]*letter-spacing=/);
    expect(svg).not.toContain("em\"");
    const normLs = Number((0.1 * 10 * PT_TO_MM).toFixed(4)).toString();
    const subLs = Number(((0.1 + 0.015) * 10 * 0.74 * PT_TO_MM).toFixed(4)).toString();
    expect(svg).toContain(`letter-spacing="${normLs}"`);
    expect(svg).toContain(`letter-spacing="${subLs}"`);
  });

  it("P0-2: creditsInUse walks symbols, validateDoc enforces symbol creditIds, and store preserves symbol credits", () => {
    const c = dummyCredit("sym-icon-credit");
    const symIcon: IconNode = {
      id: "si-1",
      name: "SymIcon",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [c.id],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "icon",
      iconId: c.id,
      widthMm: 10,
      style: "studio",
      overrides: {},
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("p0-2-symbol-credits"),
      attribution: { [c.id]: c },
      symbols: {
        s1: { id: "s1", name: "S1", widthMm: 10, heightMm: 10, nodes: { "si-1": symIcon }, rootIds: ["si-1"] },
      },
    };
    validateDoc(doc);
    expect(creditsInUse(doc).map((x) => x.id)).toEqual([c.id]);

    // Store edit on unrelated node must not strip symbol credits
    const box = makeShape(doc, [5, 5], "rect", 10, 10);
    const updated = applyEdits(doc, insertEdits(doc, box), creditFor);
    expect(updated.attribution[c.id]).toBeDefined();
    expect(() => validateDoc(updated)).not.toThrow();

    // Missing credit from attribution ledger inside symbol must fail validation
    const missingAttrDoc: FigSmithDocV1 = { ...doc, attribution: {} };
    expect(() => validateDoc(missingAttrDoc)).toThrow(ValidationError);
  });

  it("P0-3: enforces MAX_EXPANDED_INSTANCES (1024) in validateDoc and hard-caps buildDisplayList", () => {
    const dot: ShapeNode = {
      id: "d1",
      name: "D1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 1,
      heightMm: 1,
      radiusMm: 0,
      fill: "slot1",
      stroke: null,
      strokePt: 0,
    };
    const inner: GroupNode = {
      id: "inner",
      name: "Inner",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["d1"],
      panel: null,
      repeat: { kind: "grid", rows: 16, cols: 16, gapXMm: 2, gapYMm: 2 },
    };
    const outer: GroupNode = {
      id: "outer",
      name: "Outer",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["inner"],
      panel: null,
      repeat: { kind: "grid", rows: 16, cols: 16, gapXMm: 40, gapYMm: 40 },
    };
    const bombDoc: FigSmithDocV1 = {
      ...emptyDoc("p0-3-dos"),
      nodes: { d1: dot, inner, outer },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["outer"] }],
    };

    // 1 + 256 * (1 + 256 * 1) = 65,793 > 20,000 -> strictly rejected
    expect(() => validateDoc(bombDoc)).toThrow(/20000/);

    // Unvalidated buildDisplayList must hard-cap at MAX_EXPANDED_INSTANCES (20,000 nodes)
    const list = buildDisplayList(bombDoc, { recolor: recolorSpec, mediaFor: () => null });
    const rects = list.filter((d): d is PathDraw => d.op === "path" && d.id === "d1");
    expect(rects.length).toBeLessThanOrEqual(MAX_EXPANDED_INSTANCES);

    // Exactly 1024 (16x16 * 2x2) is allowed
    const okDoc: FigSmithDocV1 = {
      ...bombDoc,
      nodes: {
        ...bombDoc.nodes,
        inner: { ...inner, repeat: { kind: "grid", rows: 2, cols: 2, gapXMm: 2, gapYMm: 2 } },
      },
    };
    expect(() => validateDoc(okDoc)).not.toThrow();
  });

  it("P0-4: rejects prototype-chain keys (constructor, toString, valueOf, __proto__) via Object.hasOwn", () => {
    const base = emptyDoc("p0-4-proto");
    const symGroup: GroupNode = {
      id: "g-proto",
      name: "ProtoGroup",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
      symbolRef: "constructor",
    };
    const protoSymDoc: FigSmithDocV1 = {
      ...base,
      symbols: {},
      nodes: { "g-proto": symGroup },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["g-proto"] }],
    };
    expect(() => validateDoc(protoSymDoc)).toThrow(ValidationError);
    // Unvalidated displayList must also safely ignore symbolRef: "constructor"
    expect(() => buildDisplayList(protoSymDoc, { recolor: recolorSpec, mediaFor: () => null })).not.toThrow();

    // Prototype key in creditIds, text.pathId, and node type
    const badCredit: ShapeNode = { ...makeShape(base, [10, 10], "rect", 10, 10), creditIds: ["toString"] };
    expect(() => validateDoc(applyEdits(base, insertEdits(base, badCredit), creditFor))).toThrow(ValidationError);

    const badPathText = makeText(base, [10, 10], "Hi", 8, "left", { pathId: "valueOf" });
    expect(() => validateDoc(applyEdits(base, insertEdits(base, badPathText), creditFor))).toThrow(ValidationError);

    // Unknown field named "toString" or "constructor" on a node object
    const r = makeShape(base, [10, 10], "rect", 10, 10);
    const badFieldDoc = {
      ...applyEdits(base, insertEdits(base, r), creditFor),
      nodes: { [r.id]: { ...r, toString: "injected" } },
    };
    expect(() => validateDoc(badFieldDoc)).toThrow(ValidationError);
  });

  it("P0-5: preserves legacy flipX/flipY groups without switching onto matrix(...)", async () => {
    const c = dummyCredit("flip-icon");
    const icon: IconNode = {
      id: "ic-1",
      name: "Icon",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [c.id],
      originMm: [5, 5],
      rotationDeg: 0,
      scale: 1,
      type: "icon",
      iconId: c.id,
      widthMm: 12,
      style: "studio",
      overrides: {},
      flipX: true,
    };
    const label: TextNode = {
      id: "tx-1",
      name: "Label",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [2, 18],
      rotationDeg: 0,
      scale: 1,
      type: "text",
      runs: [{ text: "Legacy", bold: false, italic: false, baseline: "normal", ink: "#000000" }],
      fontPt: 8,
      align: "left",
    };
    const flipGroup: GroupNode = {
      id: "g-flip",
      name: "FlipGroup",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [20, 20],
      rotationDeg: 0,
      scale: 1,
      flipX: true,
      type: "group",
      children: ["ic-1", "tx-1"],
      panel: null,
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("p0-5-legacy-flip"),
      attribution: { [c.id]: c },
      nodes: { "ic-1": icon, "tx-1": label, "g-flip": flipGroup },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["g-flip"] }],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const sp = list.find((d): d is SpriteDraw => d.op === "sprite");
    const tx = list.find((d): d is TextDraw => d.op === "text");
    expect(sp?.matrix).toBeUndefined();
    expect(tx?.matrix).toBeUndefined();

    const svg = await exportSvg(doc, list);
    expect(svg).not.toContain("matrix(");
  });

  it("P1-1: resolves text-on-path, connectors, scale bars, and path-repeats through active symbol/repeat/flip/scale scope", () => {
    const src = dummySource("sym-panel");
    const symPath: VectorPathNode = {
      id: "sp",
      name: "SP",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [{ x: 0, y: 0 }, { x: 10, y: 0 }],
      closed: false,
      fill: null,
      stroke: "stroke",
      strokePt: 0.5,
    };
    const symText: TextNode = {
      id: "st",
      name: "ST",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "text",
      runs: [{ text: "Arc", bold: false, italic: false, baseline: "normal", ink: "#000000" }],
      fontPt: 8,
      align: "left",
      pathId: "sp",
    };
    const boxA: ShapeNode = {
      id: "ba",
      name: "A",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 10],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 10,
      heightMm: 10,
      radiusMm: 0,
      fill: "slot1",
      stroke: null,
      strokePt: 0,
    };
    const boxB: ShapeNode = {
      ...boxA,
      id: "bb",
      name: "B",
      originMm: [20, 10],
    };
    const conn: ConnectorNode = {
      id: "sc",
      name: "SC",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      type: "connector",
      from: { nodeId: "ba", port: "E" },
      to: { nodeId: "bb", port: "W" },
      kind: "activation",
      route: "straight",
      stroke: "stroke",
      strokePt: 0.75,
    };
    const symPanel: LinkedPanelNode = {
      id: "slp",
      name: "SLP",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 25],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "slp",
      widthMm: 30,
      heightMm: 20,
    };
    const symScaleBar: ScaleBarNode = {
      id: "ssb",
      name: "SSB",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      type: "scale_bar",
      panelId: "slp",
      lengthUm: 20,
      unit: "µm",
      corner: "bl",
      insetMm: [2, 2],
      ink: "#FFFFFF",
      strokePt: 1,
      fontPt: 7,
    };
    const symDef: SymbolDef = {
      id: "rich-sym",
      name: "RichSym",
      widthMm: 30,
      heightMm: 45,
      nodes: { sp: symPath, st: symText, ba: boxA, bb: boxB, sc: conn, slp: symPanel, ssb: symScaleBar },
      rootIds: ["sp", "st", "ba", "bb", "sc", "slp", "ssb"],
    };
    const inst: GroupNode = {
      id: "inst-1",
      name: "Inst",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [50, 30],
      rotationDeg: 0,
      scale: 2,
      type: "group",
      children: [],
      panel: null,
      symbolRef: "rich-sym",
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("p1-1-scope"),
      provenance: { slp: src },
      symbols: { "rich-sym": symDef },
      nodes: { "inst-1": inst },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["inst-1"] }],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });

    // Text-on-path cmds must be shifted to [50, 30] and scaled by 2x -> (50, 30) to (70, 30)
    const td = list.find((d): d is TextDraw => d.op === "text" && d.id === "st");
    expect(td?.textPath?.cmds[0]).toEqual(["M", 50, 30]);
    expect(td?.textPath?.cmds[1]).toEqual(["L", 70, 30]);

    // Connector shaft must start at boxA.E in world space: 50 + 10*2 = 70, y = 30 + 15*2 = 60
    const connPath = list.find((d): d is PathDraw => d.op === "path" && d.id === "sc");
    expect(connPath?.path[0]).toEqual(["M", 70, 60]);

    // Scale bar must render inside the transformed panel at y = 30 + (25 + 18)*2 = 116
    const sbPath = list.find((d): d is PathDraw => d.op === "path" && d.id === "ssb");
    expect(sbPath).toBeDefined();
    expect(sbPath?.path[0]).toEqual(["M", 54, 116]);
  });

  it("P1-2: validates full symbol contents (dangling connectors, invisible shapes, bad zoomSource/sourceId)", () => {
    const base = emptyDoc("p1-2-sym-val");
    const badShape: ShapeNode = {
      id: "invis",
      name: "Invis",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 10,
      heightMm: 10,
      radiusMm: 0,
      fill: null,
      stroke: null,
      strokePt: 0,
    };
    const badShapeDoc: FigSmithDocV1 = {
      ...base,
      symbols: { s1: { id: "s1", name: "S1", widthMm: 10, heightMm: 10, nodes: { invis: badShape }, rootIds: ["invis"] } },
    };
    expect(() => validateDoc(badShapeDoc)).toThrow(ValidationError);

    const badConn: ConnectorNode = {
      id: "c1",
      name: "C1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      type: "connector",
      from: { nodeId: "missing-a", port: "E" },
      to: { nodeId: "missing-b", port: "W" },
      kind: "activation",
      route: "straight",
      stroke: "stroke",
      strokePt: 0.75,
    };
    const badConnDoc: FigSmithDocV1 = {
      ...base,
      symbols: { s1: { id: "s1", name: "S1", widthMm: 10, heightMm: 10, nodes: { c1: badConn }, rootIds: ["c1"] } },
    };
    expect(() => validateDoc(badConnDoc)).toThrow(ValidationError);
  });

  it("P1-3: deduplicates repeated SVG IDs deterministically and prefixes user fs_ IDs", async () => {
    const innerRect: ShapeNode = {
      id: "r1",
      name: "R1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 4,
      heightMm: 4,
      radiusMm: 0,
      fill: "slot1",
      stroke: null,
      strokePt: 0,
    };
    const subGroup: GroupNode = {
      id: "subg",
      name: "SubG",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["r1"],
      panel: null,
    };
    const symDef: SymbolDef = {
      id: "s-dup",
      name: "SDup",
      widthMm: 4,
      heightMm: 4,
      nodes: { r1: innerRect, subg: subGroup },
      rootIds: ["subg"],
    };
    const repGroup: GroupNode = {
      id: "fs_clip1",
      name: "UserFsGroup",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
      symbolRef: "s-dup",
      repeat: { kind: "grid", rows: 1, cols: 3, gapXMm: 6, gapYMm: 0 },
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("p1-3-svg-ids"),
      symbols: { "s-dup": symDef },
      nodes: { fs_clip1: repGroup },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["fs_clip1"] }],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);

    expect(svg).toContain('id="node_fs_clip1"');
    expect(svg).toContain('id="subg"');
    expect(svg).toContain('id="subg_2"');
    expect(svg).toContain('id="subg_3"');
    // Every id="..." attribute in the SVG must be globally unique
    const ids = [...svg.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("P1-4: strictly validates fontFamily and emits single-quoted CSS font-family", async () => {
    let doc = emptyDoc("p1-4-font-family");
    const good = makeText(doc, [10, 20], "Title", 10, "left", { fontFamily: "Source Sans 3" });
    doc = applyEdits(doc, insertEdits(doc, good), creditFor);
    validateDoc(doc);

    const svg = await exportSvg(doc, buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null }));
    expect(svg).toContain("font-family=\"'Source Sans 3', Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif\"");

    for (const badFamily of ["Arial; color:red", "Font'Quote", 'Font"Double', "Font(1)", "   "]) {
      const badDoc = { ...doc, nodes: { ...doc.nodes, [good.id]: { ...good, fontFamily: badFamily } } };
      expect(() => validateDoc(badDoc)).toThrow(ValidationError);
    }
  });

  it("P1-6: compound path arc length excludes M jumps and never interpolates across disconnected contours", () => {
    const sample = sampleCmdsArcLength([
      ["M", 0, 0],
      ["L", 10, 0],
      ["M", 100, 0],
      ["L", 110, 0],
    ]);
    // Total length is 10 + 10 = 20 (NOT 110!)
    expect(sample.length).toBeCloseTo(20, 6);
    const first = sampleAtDistance(sample, 5);
    expect(first.point[0]).toBeCloseTo(5, 6);
    const second = sampleAtDistance(sample, 15);
    expect(second.point[0]).toBeCloseTo(105, 6);
    // Sampling at the exact contour boundary (10) must never land in the (10, 100) gap
    const boundary = sampleAtDistance(sample, 10);
    expect(boundary.point[0] <= 10.001 || boundary.point[0] >= 99.999).toBe(true);
  });

  it("P1-7: unions repeat bounds, uses clipChildId bounds, derives text-on-path bounds, and makes symbol/repeat groups hittable", () => {
    const dot: ShapeNode = {
      id: "dot",
      name: "Dot",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 4,
      heightMm: 4,
      radiusMm: 0,
      fill: "slot1",
      stroke: null,
      strokePt: 0,
    };
    const symDef: SymbolDef = { id: "s", name: "S", widthMm: 4, heightMm: 4, nodes: { dot }, rootIds: ["dot"] };
    const gridSym: GroupNode = {
      id: "g-grid",
      name: "GridSym",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
      symbolRef: "s",
      repeat: { kind: "grid", rows: 2, cols: 3, gapXMm: 10, gapYMm: 10 },
    };
    const mask: ShapeNode = { ...dot, id: "mask", originMm: [0, 0], widthMm: 10, heightMm: 10 };
    const bigChild: ShapeNode = { ...dot, id: "big", originMm: [-20, -20], widthMm: 100, heightMm: 100 };
    const clipGroup: GroupNode = {
      id: "g-clip",
      name: "ClipG",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [60, 10],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["mask", "big"],
      panel: null,
      clipChildId: "mask",
    };
    const pathGuide: VectorPathNode = {
      id: "pg",
      name: "PG",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 60],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [{ x: 0, y: 0 }, { x: 40, y: 0 }],
      closed: false,
      fill: null,
      stroke: "stroke",
      strokePt: 0.5,
    };
    const pathText: TextNode = {
      id: "pt",
      name: "PT",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "text",
      runs: [{ text: "Along path", bold: false, italic: false, baseline: "normal", ink: "#000000" }],
      fontPt: 8,
      align: "left",
      pathId: "pg",
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("p1-7-bounds-hit"),
      symbols: { s: symDef },
      nodes: { "g-grid": gridSym, mask, big: bigChild, "g-clip": clipGroup, pg: pathGuide, pt: pathText },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["g-grid", "g-clip", "pg", "pt"] }],
    };

    validateDoc(doc);
    // Repeat bounds span [10, 10] to [10 + 20 + 4, 10 + 10 + 4] = w:24, h:14
    const gb = worldBounds(doc, "g-grid")!;
    expect(gb.x).toBeCloseTo(10, 4);
    expect(gb.y).toBeCloseTo(10, 4);
    expect(gb.w).toBeCloseTo(24, 4);
    expect(gb.h).toBeCloseTo(14, 4);

    // Clip group bounds match clipChildId (10x10 at [60, 10]), NOT bigChild (100x100)
    const cb = worldBounds(doc, "g-clip")!;
    expect(cb).toEqual({ x: 60, y: 10, w: 10, h: 10 });

    // Text-on-path bounds derive from pg at [10..50, 60] (NOT origin [0, 0])
    const tb = worldBounds(doc, "pt")!;
    expect(tb.x).toBeLessThanOrEqual(10);
    expect(tb.x + tb.w).toBeGreaterThanOrEqual(50);
    expect(tb.y).toBeLessThan(60);
    expect(tb.y + tb.h).toBeGreaterThan(60);

    // Hit testing hits the 3rd repeat instance of g-grid at (32, 22)
    expect(hitTest(doc, [32, 22], 0.5)).toBe("g-grid");
    // Hit testing hits text-on-path at (30, 60)
    expect(hitTest(doc, [30, 60], 0.5)).toBe("pt");
  });

  it("P1-8: keeps contiguous cross-run tokens (CO + subscript 2) together when word-wrapping", () => {
    const doc = emptyDoc("p1-8-co2-wrap");
    const co2Text: TextNode = {
      ...makeText(doc, [0, 0], "Dissolved CO", 10, "left"),
      runs: [
        { text: "Dissolved CO", bold: false, italic: false, baseline: "normal", ink: "#000000" },
        { text: "2", bold: false, italic: false, baseline: "sub", ink: "#000000" },
        { text: " flux", bold: false, italic: false, baseline: "normal", ink: "#000000" },
      ],
    };
    // Width just wide enough for "Dissolved CO" (12 chars * ~1.905mm = 22.86mm) but NOT "Dissolved CO2" (~24.2mm)
    const lines = wrapTextLines(co2Text, 23.2);
    const renderedLines = lines.map((line) => line.map((r) => r.text).join(""));
    expect(renderedLines[0]).toBe("Dissolved");
    expect(renderedLines[1]).toContain("CO2");
  });

  it("P1-9: emits extraStrokes.dash in exact mm (not scaled by PT_TO_MM)", async () => {
    let doc = emptyDoc("p1-9-extra-dash");
    const r = makeShape(doc, [10, 10], "rect", 20, 15, {
      extraStrokes: [{ stroke: "#DC2626", strokePt: 1, dash: [2, 1], underFill: false }],
    });
    doc = applyEdits(doc, insertEdits(doc, r), creditFor);
    validateDoc(doc);
    const svg = await exportSvg(doc, buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null }));
    expect(svg).toContain('stroke-dasharray="2 1"');
  });

  it("P1-11: preserves local gradient coordinates and emits gradientTransform under non-uniform scale/skew", async () => {
    let doc = emptyDoc("p1-11-grad-tx");
    const skewed: ShapeNode = {
      ...makeShape(doc, [10, 10], "rect", 30, 20, {
        fill: null,
        fillGradient: {
          kind: "linear",
          angleDeg: 0,
          stops: [
            { offset: 0, color: "slot1" },
            { offset: 1, color: "slot2" },
          ],
        },
      }),
      scaleX: 2,
      scaleY: 0.5,
      skewXDeg: 20,
    };
    doc = applyEdits(doc, insertEdits(doc, skewed), creditFor);
    validateDoc(doc);

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const pd = list.find((d): d is PathDraw => d.op === "path" && d.id === skewed.id);
    const fp = pd?.fillPaint as LinearGradientPaint;
    expect(fp.kind).toBe("linear");
    expect(fp.x1).toBeCloseTo(0, 4);
    expect(fp.x2).toBeCloseTo(30, 4);
    expect(fp.gradientTransform).toBeDefined();

    const svg = await exportSvg(doc, list);
    expect(svg).toContain('gradientTransform="matrix(');
  });

  it("P1-12: deleting a referenced node in store.ts cleans up pathId, clipChildId, path-repeat, and zoomSource", () => {
    const src = dummySource("p1-12");
    const guide: VectorPathNode = {
      id: "guide",
      name: "Guide",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [{ x: 0, y: 0 }, { x: 20, y: 0 }],
      closed: false,
      fill: null,
      stroke: "stroke",
      strokePt: 0.5,
    };
    const textOnPath: TextNode = {
      id: "txt",
      name: "Txt",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "text",
      runs: [{ text: "Label", bold: false, italic: false, baseline: "normal", ink: "#000000" }],
      fontPt: 8,
      align: "left",
      pathId: "guide",
      pathOffset: 0.2,
    };
    const pathRepGroup: GroupNode = {
      id: "prep",
      name: "PRep",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
      repeat: { kind: "path", pathId: "guide", count: 4 },
    };
    const mask: ShapeNode = {
      id: "mask",
      name: "Mask",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "shape",
      kind: "rect",
      widthMm: 10,
      heightMm: 10,
      radiusMm: 0,
      fill: "slot1",
      stroke: null,
      strokePt: 0,
    };
    const clipGroup: GroupNode = {
      id: "cgrp",
      name: "CGrp",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["mask"],
      panel: null,
      clipChildId: "mask",
    };
    const panelA: LinkedPanelNode = {
      id: "pa",
      name: "PA",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "pa",
      widthMm: 40,
      heightMm: 30,
    };
    const panelB: LinkedPanelNode = {
      id: "pb",
      name: "PB",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [50, 0],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "pb",
      widthMm: 20,
      heightMm: 20,
      zoomSource: { panelId: "pa", rectNorm: { x: 0.1, y: 0.1, w: 0.3, h: 0.3 } },
    };
    const doc: FigSmithDocV1 = {
      ...emptyDoc("p1-12-delete"),
      provenance: { pa: src, pb: src },
      nodes: { guide, txt: textOnPath, prep: pathRepGroup, mask, cgrp: clipGroup, pa: panelA, pb: panelB },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["guide", "txt", "prep", "cgrp", "pa", "pb"] }],
    };

    const store = new DocStore(doc, creditFor);
    expect(store.commit([{ op: "remove", nodeId: "guide" }], "Delete guide").ok).toBe(true);
    expect((store.doc.nodes.txt as TextNode).pathId).toBeUndefined();
    expect((store.doc.nodes.prep as GroupNode).repeat).toBeUndefined();

    expect(store.commit([{ op: "remove", nodeId: "mask" }], "Delete mask").ok).toBe(true);
    expect((store.doc.nodes.cgrp as GroupNode).clipChildId).toBeUndefined();

    expect(store.commit([{ op: "remove", nodeId: "pa" }], "Delete pa").ok).toBe(true);
    expect((store.doc.nodes.pb as LinkedPanelNode).zoomSource).toBeUndefined();
    expect(() => validateDoc(store.doc)).not.toThrow();
  });

  it("P2 fixes: scaled path-text halo, multiline path-text space join, skew singularity, clip stroke opacity/blend, unknown artboardId, and circular zoom callout", async () => {
    let doc = emptyDoc("p2-fixes");
    const arc = makeVectorPath(doc, [0, 20], [{ x: 0, y: 0 }, { x: 50, y: 0 }], { closed: false, stroke: "stroke", strokePt: 0.5 });
    doc = applyEdits(doc, insertEdits(doc, arc), creditFor);
    const scaledPathText: TextNode = {
      ...makeText(doc, [0, 0], "hello\nworld", 10, "left", { pathId: arc.id, haloHex: "#FFFFFF", haloPt: 2 }),
      scale: 2,
    };
    doc = applyEdits(doc, insertEdits(doc, scaledPathText), creditFor);

    // Clip child with opacity + blendMode
    const clipMask: ShapeNode = {
      ...makeShape(doc, [0, 0], "rect", 15, 15, {
        fill: null,
        stroke: "#000000",
        strokePt: 1,
        blendMode: "multiply",
      }),
      id: "p2-clip-mask",
      opacity: 0.5,
    };
    const innerBox: ShapeNode = {
      ...makeShape(doc, [0, 0], "rect", 20, 20, { fill: "slot1", stroke: null, strokePt: 0 }),
      id: "p2-inner-box",
    };
    const cGrp: GroupNode = {
      id: "p2-clip",
      name: "P2Clip",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [60, 10],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [clipMask.id, innerBox.id],
      panel: null,
      clipChildId: clipMask.id,
    };
    doc = {
      ...doc,
      nodes: { ...doc.nodes, [clipMask.id]: clipMask, [innerBox.id]: innerBox, [cGrp.id]: cGrp },
      layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, cGrp.id] }],
    };

    // Circular zoom callout with flipped source panel
    const src = dummySource("p2-zoom");
    const srcPanel: LinkedPanelNode = {
      id: "z-src",
      name: "ZSrc",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 50],
      rotationDeg: 0,
      scale: 1,
      flipX: true,
      type: "linked_panel",
      sourceId: "z-src",
      widthMm: 40,
      heightMm: 40,
    };
    const circLoupe: LinkedPanelNode = {
      id: "z-circ",
      name: "ZCirc",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [90, 50],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "z-src",
      widthMm: 36,
      heightMm: 36,
      clipShape: "circle",
      zoomSource: {
        panelId: "z-src",
        rectNorm: { x: 0.1, y: 0.25, w: 0.25, h: 0.5 },
        showCalloutLines: true,
        stroke: "#E11D48",
        strokePt: 0.8,
      },
    };
    doc = {
      ...doc,
      provenance: { ...doc.provenance, "z-src": src },
      nodes: { ...doc.nodes, "z-src": srcPanel, "z-circ": circLoupe },
      layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, "z-src", "z-circ"] }],
    };

    validateDoc(doc);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);

    // 1. Path-text halo width scaled by d.scale (= 2): 2pt * PT_TO_MM * 2 = 1.4111
    const expectedHalo = Number((2 * PT_TO_MM * 2).toFixed(4)).toString();
    expect(svg).toContain(`stroke-width="${expectedHalo}"`);

    // 2. Path-text multiline joined with single space (not "helloworld")
    expect(svg).not.toMatch(/>hello<\/tspan><tspan[^>]*>world<\/tspan>/);
    expect(svg).toMatch(/>hello<\/tspan><tspan[^>]*> <\/tspan><tspan[^>]*>world<\/tspan>/);

    // 3. Clip child stroke honors opacity=0.5 and blendMode=multiply
    expect(list.some((d): d is PushDraw => d.op === "push" && d.opacity === 0.5 && d.blendMode === "multiply")).toBe(true);

    // 4. Unknown artboardId throws explicit Error
    await expect(exportArtboardSvg(doc, list, "nonexistent-ab")).rejects.toThrow(/Unknown artboardId/);

    // 5. Skew singularity rejected (45deg x 45deg -> det = 0 <= 0.05)
    const singularDoc = {
      ...doc,
      nodes: { ...doc.nodes, [arc.id]: { ...arc, skewXDeg: 45, skewYDeg: 45 } },
    };
    expect(() => validateDoc(singularDoc)).toThrow(/singular/i);

    // 6. Circular zoom callout: ROI reflects flipX (x in [36, 46]) and callout endpoints lie on circle rim (center=[108, 68], r=18)
    const zPaths = list.filter((d): d is PathDraw => d.op === "path" && d.id === "z-circ" && !d.ui);
    expect(zPaths).toHaveLength(4);
    // Callout lines are zPaths[2] and zPaths[3]
    for (const callout of [zPaths[2], zPaths[3]]) {
      const start = callout.path[0];
      const end = callout.path[1];
      expect(start[0]).toBe("M");
      expect(end[0]).toBe("L");
      // Flipped source ROI right edge is at 10 + (1 - 0.1) * 40 = 46
      expect(start[1]).toBeCloseTo(46, 3);
      // Endpoint lies cleanly on circle rim of radius 18 centered at (108, 68)
      const distToCenter = Math.hypot((end[1] as number) - 108, (end[2] as number) - 68);
      expect(distToCenter).toBeCloseTo(18, 3);
    }
  });

  it("Re-check fixes: node-budget parity (20k), symbol FIG-010/breakApart, parent bounds & symbol provenance", async () => {
    // 1. P0-3: heavy 100-node symbol repeated in a 16x16 grid = 25,601 nodes > 20,000 -> rejected!
    const symNodes: Record<string, SceneNode> = {};
    const symRoots: string[] = [];
    for (let i = 0; i < 100; i++) {
      const id = `sn-${i}`;
      symRoots.push(id);
      symNodes[id] = { ...makeShape(emptyDoc("x"), [i, 0], "rect", 1, 1), id };
    }
    const heavyDoc: FigSmithDocV1 = {
      ...emptyDoc("recheck-budget"),
      symbols: { heavy: { id: "heavy", name: "Heavy", widthMm: 100, heightMm: 2, nodes: symNodes, rootIds: symRoots } },
      nodes: {
        g1: {
          id: "g1", name: "G1", visible: true, locked: false, opacity: 1, creditIds: [],
          originMm: [0, 0], rotationDeg: 0, scale: 1, type: "group", children: [], panel: null,
          symbolRef: "heavy",
          repeat: { kind: "grid", rows: 16, cols: 16, gapXMm: 1, gapYMm: 1 },
        },
      },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["g1"] }],
    };
    expect(() => validateDoc(heavyDoc)).toThrow(/exceeds 20000/);

    // 2. P1 #1: Valid group with BOTH symbolRef (5 shapes) and children (5 shapes) in 8x16=128 grid = 1,280 shapes -> all 1,280 drawn!
    const fiveSymNodes: Record<string, SceneNode> = {};
    const fiveRoots: string[] = [];
    const fiveChildNodes: Record<string, SceneNode> = {};
    const fiveChildIds: string[] = [];
    for (let i = 0; i < 5; i++) {
      fiveRoots.push(`fs-${i}`);
      fiveSymNodes[`fs-${i}`] = { ...makeShape(emptyDoc("x"), [i, 0], "rect", 1, 1), id: `fs-${i}` };
      fiveChildIds.push(`fc-${i}`);
      fiveChildNodes[`fc-${i}`] = { ...makeShape(emptyDoc("x"), [i, 2], "rect", 1, 1), id: `fc-${i}` };
    }
    const comboDoc: FigSmithDocV1 = {
      ...emptyDoc("recheck-combo"),
      symbols: { five: { id: "five", name: "Five", widthMm: 10, heightMm: 2, nodes: fiveSymNodes, rootIds: fiveRoots } },
      nodes: {
        ...fiveChildNodes,
        g1: {
          id: "g1", name: "G1", visible: true, locked: false, opacity: 1, creditIds: [],
          originMm: [0, 0], rotationDeg: 0, scale: 1, type: "group", children: fiveChildIds, panel: null,
          symbolRef: "five",
          repeat: { kind: "grid", rows: 8, cols: 16, gapXMm: 2, gapYMm: 2 },
        },
      },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["g1"] }],
    };
    validateDoc(comboDoc);
    const comboList = buildDisplayList(comboDoc, { recolor: recolorSpec, mediaFor: () => null });
    expect(comboList.filter((d) => d.op === "path")).toHaveLength(1280);

    // 3. P1 #2 & #3: FIG-010 detects CC-BY-3.0 credit inside symbol; breakApart preserves symbol credit & refuses to delete symbol group
    const ccByCredit = {
      id: "ccby3-sym",
      title: "Sym Icon",
      source: "Servier",
      source_url: "https://smart.servier.com",
      author: "Servier",
      spdx: "CC-BY-3.0" as const,
      zero_attribution_eligible: false,
      normalization_tier: "HarmonizeFull" as const,
      sha256_raw: "a".repeat(64),
      sha256_norm: "b".repeat(64),
      sha256_verbatim: "c".repeat(64),
      modifications_history: ["normalized"],
      tags: ["cell"],
      viewBox: [64, 64] as [number, number],
      ports: [],
      notice: "CC BY 3.0 https://creativecommons.org/licenses/by/3.0/",
    };
    const symIcon: SceneNode = {
      id: "si1", name: "Icon", visible: true, locked: false, opacity: 1, creditIds: ["ccby3-sym"],
      originMm: [0, 0], rotationDeg: 0, scale: 1, type: "icon", iconId: "ccby3-sym", widthMm: 10,
      style: "studio", overrides: {},
    };
    const boxInParent = { ...makeShape(emptyDoc("x"), [0, 0], "rect", 4, 4), id: "b-rep" };
    const innerRep: GroupNode = {
      id: "inner-rep", name: "InnerRep", visible: true, locked: false, opacity: 1, creditIds: [],
      originMm: [0, 0], rotationDeg: 0, scale: 1, type: "group", children: ["b-rep"], panel: null,
      repeat: { kind: "grid", rows: 1, cols: 5, gapXMm: 10, gapYMm: 0 },
    };
    const outerWrap: GroupNode = {
      id: "outer-wrap", name: "OuterWrap", visible: true, locked: false, opacity: 1, creditIds: [],
      originMm: [0, 0], rotationDeg: 0, scale: 1, type: "group", children: ["inner-rep"], panel: null,
    };
    const symInst: GroupNode = {
      id: "sym-inst", name: "SymInst", visible: true, locked: false, opacity: 1, creditIds: [],
      originMm: [50, 10], rotationDeg: 0, scale: 1, type: "group", children: [], panel: null,
      symbolRef: "icon-sym",
    };
    const symDoc: FigSmithDocV1 = {
      ...emptyDoc("recheck-sym-audit"),
      attribution: { "ccby3-sym": ccByCredit },
      symbols: {
        "icon-sym": { id: "icon-sym", name: "IconSym", widthMm: 10, heightMm: 10, nodes: { si1: symIcon }, rootIds: ["si1"] },
      },
      nodes: { "b-rep": boxInParent, "inner-rep": innerRep, "outer-wrap": outerWrap, "sym-inst": symInst },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["outer-wrap", "sym-inst"] }],
    };
    validateDoc(symDoc);

    // FIG-010 must be complete (not not_applicable!)
    const rep = runReviewer(symDoc, 0, { format: "svg", dpi: null }, { hasMedia: () => false });
    expect(rep.checks.find((c) => c.rule === "FIG-010")?.status).toBe("complete");

    // P1 #4: Parent group worldBounds includes nested 1x5 repeat (width = 4*10 + 4 = 44 mm, not 4 mm!)
    const outerBox = worldBounds(symDoc, "outer-wrap")!;
    expect(outerBox.w).toBeCloseTo(44, 2);

    // P1 #3: breakApartSelection must NOT delete symbol instance and must preserve symbol credit in ledger
    const ba = await breakApartSelection(symDoc, ["sym-inst"], {});
    expect(ba.nextDoc.nodes["sym-inst"]).toBeDefined();
    expect(ba.nextDoc.attribution["ccby3-sym"]).toBeDefined();
    expect(ba.warnings.some((w) => /symbol instance or repeat/i.test(w))).toBe(true);
    validateDoc(ba.nextDoc);

    // P1 #5: Deleting page panel preserves provenance still referenced by a symbol panel
    const sharedSrc: Source = {
      selector: { app: "local", file: "img.png", kind: "image", key: "k1" },
      render: { preset: "nature-1col", widthMm: 20, heightMm: 20, dpi: 300, format: "png" },
      history: [{
        sourceSha256: "1".repeat(64),
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "1.0.0",
        modality: "brightfield",
        audit: null,
        media: { mime: "image/png", sha256: "2".repeat(64), bytes: 100, nativePx: [100, 100], umPerPx: 1, embeddedBarVerified: true },
      }],
    };
    const pagePanel: LinkedPanelNode = {
      id: "p-shared", name: "PageP", visible: true, locked: false, opacity: 1, creditIds: [],
      originMm: [0, 0], rotationDeg: 0, scale: 1, type: "linked_panel", sourceId: "p-shared", widthMm: 20, heightMm: 20,
    };
    const symPanel: LinkedPanelNode = {
      id: "sp-ref", name: "SymP", visible: true, locked: false, opacity: 1, creditIds: [],
      originMm: [0, 0], rotationDeg: 0, scale: 1, type: "linked_panel", sourceId: "p-shared", widthMm: 20, heightMm: 20,
    };
    const provDoc: FigSmithDocV1 = {
      ...emptyDoc("recheck-prov"),
      provenance: { "p-shared": sharedSrc },
      symbols: { s1: { id: "s1", name: "S1", widthMm: 20, heightMm: 20, nodes: { "sp-ref": symPanel }, rootIds: ["sp-ref"] } },
      nodes: { "p-shared": pagePanel },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["p-shared"] }],
    };
    validateDoc(provDoc);
    const afterRemove = applyEdits(provDoc, [{ op: "remove", nodeId: "p-shared" }], creditFor);
    expect(afterRemove.provenance["p-shared"]).toBeDefined();
    expect(() => validateDoc(afterRemove)).not.toThrow();
  });
});
