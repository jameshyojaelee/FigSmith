import { describe, expect, it, vi } from "vitest";
import {
  MAX_PDF_BYTES, MAX_PDF_NODES, PdfImportError, boundsOfPoints, decodeAscii85, decodeAsciiHex, importVectorPdf, inflateZlib,
  type PdfSceneNode, type PdfVectorImportOptions,
} from "../interop/pdfVectorImport";
import {
  VectorOpError,
  expandStroke,
  knifeSlicePath,
  makeCompoundPath,
  nearestPointOnNode,
  offsetPath,
  releaseCompoundPath,
  scissorsSplitAtPoint,
  shapeBuilderMerge,
  shapeBuilderPunch,
} from "../scene/compoundOps";
import { emptyDoc, insertEdits, makeShape, makeVectorPath } from "../scene/factory";
import { apply, localBox, localFlipMatrix, poseMatrix, worldBounds } from "../scene/geometry";
import { applyEdits } from "../scene/store";
import type { Box, FigSmithDocV1, PathAnchor, Point, SceneNode, ShapeNode, VectorPathNode } from "../scene/types";
import { validateDoc } from "../scene/validate";
import {
  VectorToolEngine,
  freeTransformHandles,
  freeTransformPose,
  hitFreeTransform,
  toolForShortcut,
  type FreeTransformTarget,
  type PointerModifiers,
  type Point2D,
  type VectorToolAction,
  type VectorToolId,
} from "../ui/VectorToolEngine";
import { buildEllipsePath, combineRegions, dashPath, flattenPath, polygonSignedArea, windingNumber } from "../scene/vectorMath";

// The app's tsconfig has no Node types; Node's zlib is the reference encoder for the inflate tests.
type Deflate = (data: Uint8Array, opts?: { level?: number; strategy?: number }) => Uint8Array<ArrayBuffer>;
const { deflateSync, deflateRawSync } = await vi.importActual<{ deflateSync: Deflate; deflateRawSync: Deflate }>("node:zlib");

const DOC = emptyDoc("test-doc");
const PT = 25.4 / 72;

function docWith(nodes: readonly SceneNode[]): FigSmithDocV1 {
  return nodes.reduce((d, n) => applyEdits(d, insertEdits(d, n), () => undefined), DOC);
}
function expectValid(...nodes: SceneNode[]) {
  expect(() => validateDoc(JSON.parse(JSON.stringify(docWith(nodes))))).not.toThrow();
}
function boundsOf(n: SceneNode): Box {
  return worldBounds(docWith([n]), n.id)!;
}
function toWorld(n: VectorPathNode, p: Point): Point {
  const m = poseMatrix(n);
  return apply(m, apply(localFlipMatrix(localBox(DOC, n), n.flipX, n.flipY), p));
}
/** World rings of a vector path, independent of the code under test's own baking. */
function worldRings(n: VectorPathNode): Point[][] {
  return [{ anchors: n.anchors, closed: n.closed }, ...(n.subpaths ?? [])].map((c) =>
    flattenPath(c.anchors, c.closed, 0.001).points.map((p) => toWorld(n, p)));
}
/** Painted area under even-odd, with holes subtracted. */
function area(n: VectorPathNode): number {
  return combineRegions([{ rings: worldRings(n), fillRule: n.fillRule ?? "nonzero" }], ([a]) => a)
    .reduce((s, r) => s + polygonSignedArea(r), 0);
}
function contains(n: VectorPathNode, p: Point): boolean {
  const w = windingNumber(p, worldRings(n));
  return n.fillRule === "evenodd" ? w % 2 !== 0 : w !== 0;
}
function rect(id: string, x: number, y: number, w: number, h: number, extra: Partial<ShapeNode> = {}): ShapeNode {
  return { ...makeShape(DOC, [x, y], "rect", w, h), id, name: id, fill: "#336699", stroke: null, strokePt: 0, radiusMm: 0, cornerRadiusMm: 0, ...extra };
}
function path(id: string, origin: Point, anchors: PathAnchor[], extra: Partial<VectorPathNode> = {}): VectorPathNode {
  return { ...makeVectorPath(DOC, origin, anchors), id, name: id, stroke: "#112233", strokePt: 1, ...extra };
}
const L = (...pts: Point[]): PathAnchor[] => pts.map(([x, y]) => ({ x, y }));

describe("compound paths", () => {
  it("round-trips make -> release with holes and world geometry intact", () => {
    const outer = rect("outer", 10, 20, 30, 20, { creditIds: [] });
    const hole: ShapeNode = { ...rect("hole", 20, 25, 10, 8), kind: "ellipse", fill: "#FF0000" };
    const cp = makeCompoundPath([outer, hole], "cp");
    expect(cp.fillRule).toBe("evenodd");
    expect(cp.originMm).toEqual([10, 20]);
    expect(cp.subpaths).toHaveLength(1);
    expect(cp.fill).toBe("#336699");
    expect(contains(cp, [25, 29])).toBe(false);
    expect(contains(cp, [12, 22])).toBe(true);
    expect(area(cp)).toBeCloseTo(600 - Math.PI * 5 * 4, 0);
    expectValid(cp);

    const [a, b] = releaseCompoundPath(cp, (i) => `r${i}`);
    expect([a.id, b.id]).toEqual(["r0", "r1"]);
    expect(boundsOf(a)).toMatchObject({ x: 10, y: 20, w: 30, h: 20 });
    expect(boundsOf(b).x).toBeCloseTo(20, 3);
    expect(boundsOf(b).h).toBeCloseTo(8, 3);
    expect(b.fill).toBe("#336699");
    expect(b.anchors[0].outX ?? b.anchors[0].inX).toBeDefined(); // still curves
    expectValid(a, b);
  });

  it("keeps world geometry under rotation, non-uniform scale, skew and flips", () => {
    const posed = path("p", [30, 40], L([0, 0], [12, 0], [12, 5], [3, 9]), {
      closed: true, fill: "slot1", rotationDeg: 35, scale: 1.5, scaleX: 2, scaleY: 0.5, skewXDeg: 20, flipX: true, flipY: true,
      subpaths: [{ anchors: L([4, 2], [6, 2], [6, 4]), closed: true }], fillRule: "evenodd",
    });
    const cp = makeCompoundPath([posed], "cp");
    const before = worldRings(posed).flat();
    const after = worldRings(cp).flat();
    expect(after).toHaveLength(before.length);
    after.forEach((p, i) => {
      expect(p[0]).toBeCloseTo(before[i][0], 2);
      expect(p[1]).toBeCloseTo(before[i][1], 2);
    });
    // Renderer stroke scale is sqrt|det|: 1.5 * sqrt(2 * 0.5)
    expect(cp.strokePt).toBeCloseTo(1.5, 3);
    const released = releaseCompoundPath(posed, (i) => `r${i}`).flatMap((n) => worldRings(n).flat());
    released.forEach((p, i) => expect(Math.hypot(p[0] - before[i][0], p[1] - before[i][1])).toBeLessThan(0.002));
  });

  it("rejects more contours than one path can hold", () => {
    const many = Array.from({ length: 66 }, (_, i) => rect(`r${i}`, i * 3, 0, 2, 2));
    expect(() => makeCompoundPath(many, "cp")).toThrow(VectorOpError);
    expect(makeCompoundPath(many.slice(0, 65), "cp").subpaths).toHaveLength(64);
  });
});

describe("offsetPath", () => {
  const r = rect("r", 10, 10, 20, 10);

  it("grows by the exact area of each join style", () => {
    const miter = offsetPath(r, 2, "miter")!;
    const round = offsetPath(r, 2, "round")!;
    const bevel = offsetPath(r, 2, "bevel")!;
    for (const n of [miter, round, bevel]) {
      expect(boundsOf(n)).toMatchObject({ x: 8, y: 8, w: 24, h: 14 });
      expectValid(n);
    }
    expect(area(miter)).toBeCloseTo(24 * 14, 2);
    expect(area(round)).toBeCloseTo(200 + 2 * 2 * 30 + Math.PI * 4, 1);
    expect(area(bevel)).toBeCloseTo(24 * 14 - 4 * 2, 2);
    expect(miter.anchors).toHaveLength(4);
    expect(bevel.anchors).toHaveLength(8);
  });

  it("falls back to a bevel past the miter limit", () => {
    const spike = path("s", [0, 0], L([0, 0], [40, 2], [0, 4]), { closed: true, fill: "slot1" });
    expect(boundsOf(offsetPath(spike, 1, "miter", 40)!).w).toBeGreaterThan(55);
    expect(boundsOf(offsetPath(spike, 1, "miter", 4)!).w).toBeLessThan(43);
  });

  it("shrinks inward, regardless of winding, and vanishes when consumed", () => {
    const inner = offsetPath(r, -2)!;
    expect(boundsOf(inner)).toMatchObject({ x: 12, y: 12, w: 16, h: 6 });
    const ccw = path("c", [10, 10], L([0, 0], [0, 10], [20, 10], [20, 0]), { closed: true, fill: "slot1" });
    expect(boundsOf(offsetPath(ccw, -2)!)).toMatchObject({ x: 12, y: 12, w: 16, h: 6 });
    expect(offsetPath(r, -5)).toBeNull();
    expect(offsetPath(r, -50)).toBeNull();
  });

  it("measures the offset in page mm under scale, and moves holes the other way", () => {
    expect(boundsOf(offsetPath({ ...r, scale: 2 }, 1)!)).toMatchObject({ x: 9, y: 9, w: 42, h: 22 });
    const ring = makeCompoundPath([rect("a", 0, 0, 30, 30), rect("b", 10, 10, 10, 10)], "ring");
    expect(area(offsetPath(ring, 1)!)).toBeCloseTo(32 * 32 - 8 * 8, 2);
    expect(area(offsetPath(ring, -1)!)).toBeCloseTo(28 * 28 - 12 * 12, 2);
  });

  it("offsets a circle to a circle", () => {
    const c: ShapeNode = { ...rect("c", 0, 0, 20, 20), kind: "ellipse" };
    expect(area(offsetPath(c, 3)!)).toBeCloseTo(Math.PI * 13 * 13, -0.5);
    expect(Math.abs(area(offsetPath(c, 3)!) / (Math.PI * 169) - 1)).toBeLessThan(0.002);
    expect(Math.abs(area(offsetPath(c, -3)!) / (Math.PI * 49) - 1)).toBeLessThan(0.002);
  });
});

describe("expandStroke", () => {
  const w = 10 * PT; // 10 pt stroke in mm

  it("outlines an open path per cap style", () => {
    const line = path("l", [5, 5], L([0, 0], [20, 0]), { strokePt: 10 });
    const butt = expandStroke({ ...line, lineCap: "butt" })!;
    const square = expandStroke({ ...line, lineCap: "square" })!;
    const round = expandStroke(line)!; // unset caps render round
    expect(butt).toMatchObject({ fill: "#112233", stroke: null, closed: true });
    expect(area(butt)).toBeCloseTo(20 * w, 1);
    expect(area(square)).toBeCloseTo((20 + w) * w, 1);
    expect(Math.abs(area(round) - (20 * w + (Math.PI * w * w) / 4))).toBeLessThan(0.05);
    expect(round.subpaths).toBeUndefined();
    expectValid(butt, { ...square, id: "sq" }, { ...round, id: "rd" });
  });

  it("outlines a closed path as outer + inner contours under even-odd", () => {
    const box = path("b", [10, 10], L([0, 0], [20, 0], [20, 10], [0, 10]), { closed: true, fill: "slot2", strokePt: 10, lineJoin: "miter" });
    const o = expandStroke(box)!;
    expect(o.fillRule).toBe("evenodd");
    expect(o.subpaths).toHaveLength(1);
    expect(o.fill).toBe("#112233");
    expect(contains(o, [20, 15])).toBe(false);
    expect(contains(o, [10, 15])).toBe(true);
    expect(area(o)).toBeCloseTo((20 + w) * (10 + w) - (20 - w) * (10 - w), 1);
    expectValid(o);
  });

  it("splits dashes, scales with the pose, and refuses more dashes than a path can hold", () => {
    const line = path("l", [0, 0], L([0, 0], [20, 0]), { strokePt: 2, lineCap: "butt", dash: [10, 10] });
    const o = expandStroke(line)!;
    const dash = 10 * PT;
    const count = 1 + (o.subpaths?.length ?? 0);
    expect(count).toBe(Math.ceil(20 / (2 * dash)));
    const scaled = expandStroke({ ...line, scale: 2 })!;
    expect(1 + (scaled.subpaths?.length ?? 0)).toBe(count);
    expect(boundsOf(scaled).h).toBeCloseTo(4 * PT, 2);
    expect(() => expandStroke({ ...line, dash: [0.3, 0.3] })).toThrow(VectorOpError);
    expect(expandStroke({ ...line, stroke: null, fill: "slot1" })).toBeNull();
  });

  it("handles self-crossing strokes without cancelling the overlap", () => {
    const x = path("x", [0, 0], L([0, 0], [20, 20], [20, 0], [0, 20]), { strokePt: 10 });
    expect(contains(expandStroke(x)!, [10, 10])).toBe(true);
  });
});

describe("scissors", () => {
  const curve: PathAnchor[] = [
    { x: 0, y: 10, outX: 0, outY: 0 },
    { x: 20, y: 10, inX: 20, inY: 0, outX: 20, outY: 20 },
    { x: 40, y: 10, inX: 40, inY: 20 },
  ];

  it("splits an open curve into two pieces that trace the original exactly", () => {
    const p = path("p", [5, 5], curve, { markerStart: "circle", markerEnd: "arrow" });
    const parts = scissorsSplitAtPoint(p, [12, 7]);
    expect(parts.map((n) => n.id)).toEqual(["p", "p-cut1"]);
    const [a, b] = parts;
    expect(a.anchors).toHaveLength(2);
    expect(b.anchors).toHaveLength(3);
    expect([a.markerStart, a.markerEnd, b.markerStart, b.markerEnd]).toEqual(["circle", undefined, undefined, "arrow"]);
    const seam = toWorld(a, [a.anchors[1].x, a.anchors[1].y]);
    const start = toWorld(b, [b.anchors[0].x, b.anchors[0].y]);
    expect(Math.hypot(seam[0] - start[0], seam[1] - start[1])).toBeLessThan(0.002);
    for (const q of [...worldRings(a)[0], ...worldRings(b)[0]]) expect(nearestPointOnNode(p, q)!.distMm).toBeLessThan(0.004);
    expectValid(a, b);
  });

  it("opens a closed path at the cut", () => {
    const p = path("p", [0, 0], buildEllipsePath(20, 20), { closed: true, fill: "slot1" });
    const parts = scissorsSplitAtPoint(p, [17.5, 2.5]);
    expect(parts).toHaveLength(1);
    const [o] = parts;
    expect(o.closed).toBe(false);
    expect(o.anchors).toHaveLength(6);
    expect(o.anchors[0].x).toBeCloseTo(o.anchors[5].x, 6);
    expect(o.anchors[0].inX).toBeUndefined();
    expect(o.anchors[5].outX).toBeUndefined();
    expect(boundsOf(o).w).toBeCloseTo(20, 2);
    expectValid(o);
  });

  it("cuts at an existing anchor without a sliver, and ignores the ends of an open path", () => {
    const p = path("p", [0, 0], L([0, 0], [10, 0], [10, 10]));
    expect(scissorsSplitAtPoint(p, [10.01, 0]).map((n) => n.anchors.length)).toEqual([2, 2]);
    expect(scissorsSplitAtPoint(p, [-3, 0])).toEqual([]);
  });

  it("cuts where the user sees the path when it is flipped and rotated", () => {
    const p = path("p", [30, 30], L([0, 0], [10, 0], [10, 6]), { flipX: true, rotationDeg: 90, scale: 2 });
    const at = toWorld(p, [4, 0]);
    const [a, b] = scissorsSplitAtPoint(p, at);
    const end = a.anchors[a.anchors.length - 1];
    expect(Math.hypot(toWorld(a, [end.x, end.y])[0] - at[0], toWorld(a, [end.x, end.y])[1] - at[1])).toBeLessThan(0.002);
    expect(b.anchors).toHaveLength(3);
  });
});

describe("knife", () => {
  it("cuts a rectangle corner to corner into two triangles", () => {
    const parts = knifeSlicePath(rect("r", 10, 10, 20, 10), [[10, 10], [30, 20]]);
    expect(parts).toHaveLength(2);
    for (const p of parts) {
      expect(p.closed).toBe(true);
      expect(p.anchors).toHaveLength(3);
      expect(area(p)).toBeCloseTo(100, 2);
    }
    expect(parts.map((p) => p.id)).toEqual(["r", "r-slice1"]);
    expectValid(...parts);
  });

  it("follows a bent cut and keeps the curves of the outline", () => {
    const c: ShapeNode = { ...rect("c", 0, 0, 20, 20), kind: "ellipse" };
    const parts = knifeSlicePath(c, [[-5, 10], [10, 6], [25, 10]]);
    expect(parts).toHaveLength(2);
    const total = parts.reduce((s, p) => s + Math.abs(area(p)), 0);
    expect(Math.abs(total / (Math.PI * 100) - 1)).toBeLessThan(0.001);
    for (const p of parts) {
      expect(p.anchors.some((a) => a.outX !== undefined)).toBe(true);
      expect(p.anchors.length).toBeLessThan(8);
    }
    expectValid(...parts);
  });

  it("opens a hole it passes through and leaves a missed hole in its piece", () => {
    const donut = makeCompoundPath([rect("a", 0, 0, 30, 30), rect("b", 10, 10, 10, 10)], "d");
    const through = knifeSlicePath(donut, [[15, -5], [15, 35]]);
    expect(through).toHaveLength(2);
    for (const p of through) {
      expect(p.subpaths).toBeUndefined();
      expect(Math.abs(area(p))).toBeCloseTo(400, 2);
    }
    const beside = knifeSlicePath(donut, [[5, -5], [5, 35]]);
    expect(beside.map((p) => Math.round(area(p))).sort((a, b) => a - b)).toEqual([150, 650]);
    expect(beside.filter((p) => p.subpaths?.length === 1)).toHaveLength(1);
    expectValid(...beside);
  });

  it("makes one piece per lobe on a concave path", () => {
    const u = path("u", [0, 0], L([0, 0], [6, 0], [6, 10], [12, 10], [12, 0], [18, 0], [18, 20], [0, 20]), { closed: true, fill: "slot1" });
    expect(knifeSlicePath(u, [[-1, 5], [19, 5]]).map((p) => Math.round(Math.abs(area(p)))).sort((a, b) => a - b)).toEqual([30, 30, 240]);
  });

  it("returns nothing when the cut stops inside, misses, or only grazes an edge", () => {
    const r = rect("r", 0, 0, 20, 10);
    expect(knifeSlicePath(r, [[-5, 5], [10, 5]])).toEqual([]);
    expect(knifeSlicePath(r, [[-5, 50], [30, 50]])).toEqual([]);
    expect(knifeSlicePath(r, [[-5, 0], [30, 0]])).toEqual([]);
    expect(knifeSlicePath(r, [[5, 5]])).toEqual([]);
  });
});

describe("shape builder", () => {
  const a = rect("a", 0, 0, 20, 20, { fill: "#AA0000" });
  const b = rect("b", 10, 0, 20, 20, { fill: "#00AA00" });
  const c = rect("c", 20, 5, 20, 10, { fill: "#0000AA" });

  it("fuses every face under the drag", () => {
    const res = shapeBuilderMerge([a, b, c], [[2, 2], [25, 2], [25, 18], [38, 10]])!;
    expect(res.removedIds).toEqual(["a", "b", "c"]);
    expect(res.updated).toEqual([]);
    expect(area(res.merged!)).toBeCloseTo(600 + 100, 2);
    expect(res.merged!.fill).toBe("#AA0000");
    expectValid(res.merged!);
  });

  it("leaves faces the drag missed on their own nodes", () => {
    const res = shapeBuilderMerge([a, b], [[2, 10], [15, 10]])!; // left face + overlap
    expect(area(res.merged!)).toBeCloseTo(400, 2);
    expect(res.removedIds).toEqual(["a"]);
    expect(res.updated.map((n) => n.id)).toEqual(["b"]);
    expect(boundsOf(res.updated[0])).toMatchObject({ x: 20, w: 10 });
    expect(res.updated[0].fill).toBe("#00AA00");
  });

  it("does not step over a thin face", () => {
    const sliver = rect("s", 15, -5, 0.01, 30);
    const res = shapeBuilderMerge([rect("z", 0, 0, 14, 20), sliver], [[1, 10], [60, 10]])!;
    expect(res.removedIds).toContain("s");
  });

  it("punches the clicked overlap out of both shapes", () => {
    const res = shapeBuilderPunch([a, b], [15, 10])!;
    expect(res.merged).toBeNull();
    expect(res.updated.map((n) => Math.round(area(n)))).toEqual([200, 200]);
    expectValid(...res.updated);
    expect(shapeBuilderPunch([a, b], [100, 100])).toBeNull();
    expect(shapeBuilderMerge([a, b], [[100, 100]])).toBeNull();
  });

  it("punches a face with a hole without filling the hole, and leaves a hole behind", () => {
    const big = rect("big", 0, 0, 30, 30);
    const small = rect("small", 10, 10, 10, 10);
    const ring = shapeBuilderPunch([big, small], [2, 2])!;
    expect(ring.updated.map((n) => [n.id, area(n)])).toEqual([["big", 100]]);
    const inner = shapeBuilderPunch([big, small], [15, 15])!;
    expect(inner.removedIds).toEqual(["small"]);
    expect(area(inner.updated[0])).toBeCloseTo(800, 2);
    expect(contains(inner.updated[0], [15, 15])).toBe(false);
  });
});


describe("VectorToolEngine pro tools", () => {
  const drag = (e: VectorToolEngine, pts: Point2D[], mods: PointerModifiers = {}, ctx = {}): VectorToolAction => {
    e.onPointerDown(pts[0], mods, ctx);
    for (const p of pts.slice(1)) e.onPointerMove(p, mods, ctx);
    return e.onPointerUp(pts[pts.length - 1], mods, ctx);
  };

  it("maps shortcuts without stealing modified or plain keys", () => {
    expect(toolForShortcut("c", { shift: true })).toBe("scissors");
    expect(toolForShortcut("c")).toBeNull();
    expect(toolForShortcut("e")).toBe("free_transform");
    expect(toolForShortcut("M", { shift: true })).toBe("shape_builder");
    expect(toolForShortcut("m")).toBeNull();
    expect(toolForShortcut("c", { meta: true })).toBeNull();
    expect(toolForShortcut("constructor")).toBeNull();
  });

  it("scissors: snaps on hover, cuts on click, ignores clicks away from the path", () => {
    const e = new VectorToolEngine();
    e.setTool("scissors");
    const p = path("p", [10, 10], L([0, 0], [20, 0]), { rotationDeg: 90 });
    const ctx = { cutTargets: [p], hitToleranceMm: 1 };
    e.onPointerMove([10.5, 15], {}, ctx);
    expect(e.getScissorsPreview()).toEqual({ nodeId: "p", point: [10, 15], atAnchor: false });
    e.onPointerMove([10.5, 30], {}, ctx);
    expect(e.getScissorsPreview()?.atAnchor).toBe(true);
    e.onPointerMove([14, 15], {}, ctx);
    expect(e.getScissorsPreview()).toBeNull();
    const cut = e.onPointerDown([10.5, 15], {}, ctx);
    expect(cut).toEqual({ kind: "scissors_cut", nodeId: "p", pointMm: [10, 15] });
    expect(scissorsSplitAtPoint(p, [10, 15])).toHaveLength(2);
    expect(e.onPointerDown([14, 15], {}, ctx)).toEqual({ kind: "none" });
  });

  it("knife: records a stroke, straightens with Alt, cancels a click and on Escape", () => {
    const e = new VectorToolEngine();
    e.setTool("knife");
    e.onPointerDown([0, 0]);
    e.onPointerMove([5, 1]);
    expect(e.getKnifePreview()).toEqual({ active: true, points: [[0, 0], [5, 1]], straight: false });
    expect(e.onPointerUp([10, 0])).toEqual({ kind: "knife_cut", polylineMm: [[0, 0], [5, 1], [10, 0]] });
    expect(e.getKnifePreview().active).toBe(false);
    expect(drag(e, [[0, 0], [5, 4], [10, 1]], { alt: true, shift: true })).toMatchObject({ kind: "knife_cut", polylineMm: [[0, 0], [10.05, 0]] });
    expect(drag(e, [[3, 3], [3.1, 3]])).toEqual({ kind: "cancel" });
    e.onPointerDown([0, 0]);
    expect(e.onKeyDown("Escape")).toEqual({ kind: "cancel" });
    expect(e.onPointerUp([9, 9])).toEqual({ kind: "none" });
  });

  it("shape builder: drag merges, Alt-click punches", () => {
    const e = new VectorToolEngine();
    e.setTool("shape_builder");
    expect(drag(e, [[1, 1], [6, 1]])).toEqual({ kind: "shape_builder_merge", polylineMm: [[1, 1], [6, 1]] });
    e.onPointerDown([4, 4], { alt: true });
    expect(e.getShapeBuilderPreview()).toEqual({ active: true, mode: "punch", points: [[4, 4]] });
    expect(e.onPointerUp([4, 4], { alt: true })).toEqual({ kind: "shape_builder_punch", pointMm: [4, 4] });
  });

  const target = (extra: Partial<FreeTransformTarget> = {}): FreeTransformTarget => ({
    id: "r", originMm: [10, 10], rotationDeg: 0, scale: 1, localBox: { x: 0, y: 0, w: 20, h: 10 }, ...extra,
  });
  const at = (t: FreeTransformTarget, id: string) => freeTransformHandles(t).find((h) => h.id === id)!.point;
  const run = (t: FreeTransformTarget, from: Point2D, to: Point2D, mods: PointerModifiers = {}) => {
    const e = new VectorToolEngine();
    e.setTool("free_transform");
    const a = drag(e, [from, to], mods, { transformTarget: t, hitToleranceMm: 1 });
    if (a.kind !== "free_transform") throw new Error(a.kind);
    expect(a.commit).toBe(true);
    const node = { ...rect("r", 0, 0, t.localBox.w, t.localBox.h), ...a.patch, scale: t.scale, flipX: t.flipX, flipY: t.flipY };
    if (!node.flipX) delete node.flipX;
    if (!node.flipY) delete node.flipY;
    expectValid(node);
    return { ...t, ...a.patch };
  };

  it("free transform: handles track the pointer and the opposite side stays put, in any pose", () => {
    const poses: Partial<FreeTransformTarget>[] = [
      {}, { rotationDeg: 30 }, { rotationDeg: -120, scale: 2, scaleX: 0.5, skewXDeg: 25 }, { flipX: true, rotationDeg: 45, skewYDeg: -15 }, { flipY: true, scaleY: 3 },
    ];
    for (const pose of poses) {
      const t = target(pose);
      const from = at(t, "se");
      const c = at(t, "nw");
      const to: Point2D = [c[0] + (from[0] - c[0]) * 1.4 + 0.3, c[1] + (from[1] - c[1]) * 1.4 - 0.2];
      const after = run(t, from, to);
      expect(Math.hypot(at(after, "se")[0] - to[0], at(after, "se")[1] - to[1])).toBeLessThan(0.01);
      expect(Math.hypot(at(after, "nw")[0] - c[0], at(after, "nw")[1] - c[1])).toBeLessThan(0.002);
    }
  });

  it("free transform: edge scale, uniform, centred, skew, rotate and move", () => {
    const t = target();
    expect(run(t, [30, 15], [40, 99])).toMatchObject({ scaleX: 1.5, scaleY: 1, originMm: [10, 10] });
    expect(run(t, [30, 20], [50, 21], { shift: true })).toMatchObject({ scaleX: 2, scaleY: 2 });
    expect(run(t, [30, 15], [35, 15], { alt: true })).toMatchObject({ scaleX: 1.5, originMm: [5, 10] });
    const skewed = run(t, [20, 20], [30, 25], { meta: true });
    expect(skewed).toMatchObject({ skewXDeg: 45, scaleX: 1, scaleY: 1, originMm: [10, 10] });
    expect(at(skewed, "s")[0]).toBeCloseTo(30, 3);
    expect(run(t, [32, 22], [18, 27], { shift: true }).rotationDeg).toBe(90);
    expect(run(t, [15, 15], [16, 18])).toMatchObject({ originMm: [11, 13], scaleX: 1 });
    // Dragging past the opposite edge stops at a sliver instead of producing an invalid scale
    expect(run(t, [30, 15], [-50, 15]).scaleX).toBeCloseTo(0.01, 6);
  });

  it("free transform: previews during the drag and does nothing on a plain click or a locked node", () => {
    const e = new VectorToolEngine();
    e.setTool("free_transform");
    const ctx = { transformTarget: target(), hitToleranceMm: 1 };
    e.onPointerDown([30, 15], {}, ctx);
    expect(e.onPointerMove([40, 15])).toMatchObject({ kind: "free_transform", commit: false });
    expect(e.getFreeTransformPreview()).toMatchObject({ active: true, mode: "scale", handle: "e", outline: [[10, 10], [40, 10], [40, 20], [10, 20]] });
    expect(e.onKeyDown("Escape")).toEqual({ kind: "cancel" });
    expect(e.getFreeTransformPreview()).toBeNull();
    expect(drag(e, [[30, 15]], {}, ctx)).toEqual({ kind: "cancel" });
    expect(e.onPointerDown([30, 15], {}, { transformTarget: target({ locked: true }) })).toEqual({ kind: "none" });
  });
});

// ---- PDF fixtures ----

const bytes = (s: string) => Uint8Array.from(s, (c) => c.charCodeAt(0));
const concat = (parts: readonly Uint8Array[]) => {
  const out = new Uint8Array(parts.reduce((s, p) => s + p.length, 0));
  let at = 0;
  for (const p of parts) {
    out.set(p, at);
    at += p.length;
  }
  return out;
};
type Obj = string | { dict: string; data: string | Uint8Array; flate?: boolean };
/** Serialise numbered objects (1-based) without an xref table, which the importer must not need. */
function pdf(objs: readonly Obj[], trailer = "/Root 1 0 R"): Uint8Array {
  const parts: Uint8Array[] = [bytes("%PDF-1.5\n")];
  objs.forEach((o, i) => {
    parts.push(bytes(`${i + 1} 0 obj\n`));
    if (typeof o === "string") parts.push(bytes(o));
    else {
      const raw = typeof o.data === "string" ? bytes(o.data) : o.data;
      const body = o.flate ? new Uint8Array(deflateSync(raw)) : raw;
      parts.push(bytes(`<< ${o.dict} /Length ${body.length} ${o.flate ? "/Filter /FlateDecode" : ""} >>\nstream\n`), body, bytes("\nendstream"));
    }
    parts.push(bytes("\nendobj\n"));
  });
  parts.push(bytes(`trailer << ${trailer} >>\n%%EOF`));
  return concat(parts);
}
/** One 72 x 144 pt page (25.4 x 50.8 mm). Extra objects start at number 5. */
function page(content: string | Uint8Array, opts: { flate?: boolean; resources?: string; pageDict?: string; extra?: Obj[] } = {}): Uint8Array {
  return pdf([
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 72 144] >>",
    `<< /Type /Page /Parent 2 0 R /Contents 4 0 R /Resources << ${opts.resources ?? ""} >> ${opts.pageDict ?? ""} >>`,
    { dict: "", data: content, flate: opts.flate },
    ...(opts.extra ?? []),
  ]);
}
/** Import and require every node to pass the document validator. */
function load(file: Uint8Array, options?: PdfVectorImportOptions) {
  const r = importVectorPdf(file, options);
  expectValid(...r.nodes);
  expect(r.stats.pathCount + r.stats.textCount).toBe(r.nodes.length);
  return r;
}
const HELV = "/Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >> >>";
const asPath = (n: PdfSceneNode) => {
  if (n.type !== "vector_path") throw new Error(n.type);
  return n;
};
const textOf = (n: PdfSceneNode) => (n.type === "text" ? n.runs.map((r) => r.text).join("") : null);

describe("inflateZlib", () => {
  const same = (a: Uint8Array, b: Uint8Array) => a.length === b.length && a.every((v, i) => v === b[i]);

  it("matches zlib across stored, fixed and dynamic blocks", () => {
    const noise = Uint8Array.from({ length: 70_000 }, (_, i) => (Math.imul(i, 2654435761) >>> 13) & 255);
    const prose = bytes(Array.from({ length: 9000 }, (_, i) => `${i % 97} ${(i * 7) % 1013} l\n`).join(""));
    for (const data of [new Uint8Array(0), bytes("a"), bytes("abc".repeat(5000)), noise, prose]) {
      for (const level of [0, 1, 6, 9]) {
        expect(same(inflateZlib(new Uint8Array(deflateSync(data, { level }))), data)).toBe(true);
      }
      const fixedCodes = 4;
      expect(same(inflateZlib(new Uint8Array(deflateSync(data, { strategy: fixedCodes }))), data)).toBe(true);
    }
  });

  it("stops at the output limit and rejects damaged input", () => {
    const bomb = new Uint8Array(deflateSync(new Uint8Array(5_000_000)));
    expect(bomb.length).toBeLessThan(10_000);
    expect(() => inflateZlib(bomb, 1_000_000)).toThrow(PdfImportError);
    const good = new Uint8Array(deflateSync(bytes("hello world ".repeat(400))));
    expect(() => inflateZlib(good.subarray(0, good.length >> 1))).toThrow(PdfImportError);
    expect(() => inflateZlib(new Uint8Array(deflateRawSync(bytes("x"))))).toThrow(PdfImportError);
    expect(() => inflateZlib(new Uint8Array(0))).toThrow(PdfImportError);
  });
});

describe("importVectorPdf", () => {
  const MULTI = `
    q 0.5 0 0 0.5 10 20 cm 1 0 0 rg 0 0 40 20 re f Q
    0 0 1 RG 2 w 1 J 1 j [4 2] 0 d 10 100 m 30 100 l 40 110 50 120 60 100 c S [] 0 d
    0 1 1 0 k 0 G 0 j 0.5 w 10 60 m 30 60 l 20 80 l h B
    BT /F1 12 Tf 1 0 0 1 10 130 Tm (Hi \\(x\\)) Tj ET
    0.2 g BT /F1 1 Tf 0 8 -8 0 60 20 Tm [(Ax) -20 (is)] TJ ET`;

  it.each([["uncompressed", false], ["FlateDecode", true]])("reads paths, colours, transforms and text (%s)", (_name, flate) => {
    const r = load(page(MULTI, { flate, resources: HELV }));
    expect([r.widthMm, r.heightMm]).toEqual([25.4, 50.8]);
    expect(r.stats).toEqual({ pathCount: 3, textCount: 2, pageCount: 1, warnings: [] });
    const [box, curve, tri, hi, axis] = r.nodes;

    // User (0..40, 0..20) * 0.5 + (10, 20) pt; the top edge is at 144 - 30 = 114 pt from the page top
    expect(box).toMatchObject({ type: "shape", kind: "rect", fill: "#FF0000", stroke: null });
    expect((box as ShapeNode).widthMm).toBeCloseTo(20 * PT, 2);
    expect((box as ShapeNode).heightMm).toBeCloseTo(10 * PT, 2);
    expect((box as ShapeNode).originMm[0]).toBeCloseTo(10 * PT, 3);
    expect((box as ShapeNode).originMm[1]).toBeCloseTo(114 * PT, 3);

    const c = asPath(curve);
    expect(c).toMatchObject({ fill: null, stroke: "#0000FF", strokePt: 2, lineCap: "round", lineJoin: "round", dash: [4, 2], closed: false });
    expect(c.anchors).toHaveLength(3);
    expect(toWorld(c, [c.anchors[2].inX!, c.anchors[2].inY!])[0]).toBeCloseTo(50 * PT, 2);
    expect(toWorld(c, [c.anchors[2].inX!, c.anchors[2].inY!])[1]).toBeCloseTo(24 * PT, 2);

    expect(tri).toMatchObject({ fill: "#FF0000", stroke: "#000000", strokePt: 0.5, closed: true, lineJoin: "miter" });
    expect(asPath(tri).anchors).toHaveLength(3);

    expect(textOf(hi)).toBe("Hi (x)");
    expect(hi).toMatchObject({ fontPt: 12, rotationDeg: 0, align: "left", originMm: [3.528, 4.939] });
    expect(hi.type === "text" && hi.runs[0]).toMatchObject({ bold: true, ink: "#FF0000" });
    expect(textOf(axis)).toBe("Axis");
    expect(axis).toMatchObject({ fontPt: 8, rotationDeg: -90 });
  });

  it("handles v, y, f*, B*, b, s, gray and repeated subpaths as one node", () => {
    const r = load(page(`
      0.5 g 0 0 30 30 re 10 10 10 10 re f*
      10 50 m 20 60 30 50 v 40 40 50 50 y s
      0 0 m 5 0 l 5 5 l b
      40 0 20 20 re 45 5 10 10 re B*`));
    const [ring, curve, tri, ring2] = r.nodes.map(asPath);
    expect(ring).toMatchObject({ fillRule: "evenodd", fill: "#808080" });
    expect(area(ring)).toBeCloseTo((900 - 100) * PT * PT, 1);
    // v: first control is the current point; y: second control is the end point
    expect([curve.anchors[0].outX, curve.anchors[0].outY]).toEqual([curve.anchors[0].x, curve.anchors[0].y]);
    expect([curve.anchors[2].inX, curve.anchors[2].inY]).toEqual([curve.anchors[2].x, curve.anchors[2].y]);
    expect(curve.closed).toBe(true);
    expect(tri.closed).toBe(true);
    expect(ring2.subpaths).toHaveLength(1);
  });

  it("reads R's pdf(): inherited MediaBox, ICC colour via cs/scn, 1 Tf sizing, indirect alpha", () => {
    const r = load(page(`
      q 10 10 40 40 re W n /sRGB cs 0.2 0.4 0.6 scn /sRGB CS 1 0 0 SCN /G1 gs 1 w 1 j 0 0 30 30 re B
      0 20 m 72 20 l S Q
      BT /F1 1 Tf 9 0 0 9 5 5 Tm (\\2555) Tj ET`, {
      flate: true,
      resources: "/ColorSpace << /sRGB [/ICCBased 5 0 R] >> /ExtGState << /G1 6 0 R >> /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding << /BaseEncoding /WinAnsiEncoding /Differences [173 /minus] >> >> >>",
      extra: [{ dict: "/N 3", data: "profile" }, "<< /ca 0.4 /CA 1 >>"],
    }));
    const [fill, outline, line, label] = r.nodes;
    // Different alphas for fill and stroke need two nodes; both respect the clip rectangle
    expect(fill).toMatchObject({ kind: "rect", fill: "#336699", opacity: 0.4, stroke: null });
    expect((fill as ShapeNode).widthMm).toBeCloseTo(20 * PT, 2);
    expect(outline).toMatchObject({ stroke: "#FF0000", fill: null, opacity: 1 });
    expect(boundsOf(line).x).toBeCloseTo(10 * PT, 2);
    expect(boundsOf(line).w).toBeCloseTo(40 * PT, 1);
    expect(textOf(label)).toBe("−5");
    expect(label).toMatchObject({ fontPt: 9 });
  });

  it("reads matplotlib: marker forms, indirect lengths, hatches, Type 0 text", () => {
    const cmap = "1 begincodespacerange <0000> <FFFF> endcodespacerange 1 beginbfrange <0041> <0043> <0391> endbfrange 1 beginbfchar <0044> <00B5> endbfchar";
    const marker = "0 0 4 4 re f";
    const file = pdf([
      "<< /Type /Catalog /Pages 2 0 R >>",
      "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
      "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 72 72] /Contents 4 0 R /Resources << /XObject << /M0 5 0 R >> /Font << /F0 6 0 R >> /Pattern << /H1 9 0 R >> >> >>",
      { dict: "", data: "0 1 0 rg q 1 0 0 1 10 10 cm /M0 Do 1 0 0 1 20 0 cm /M0 Do Q BT /F0 10 Tf 5 50 Td <00410042> Tj 12 0 Td [<0043> -300 <0044>] TJ ET /Pattern cs /H1 scn 40 40 20 20 re f" },
      { dict: "/Type /XObject /Subtype /Form /BBox [0 0 8 8] /Matrix [2 0 0 2 0 0]", data: marker, flate: true },
      "<< /Type /Font /Subtype /Type0 /BaseFont /ABCDEF+DejaVuSans-Oblique /Encoding /Identity-H /DescendantFonts [7 0 R] /ToUnicode 8 0 R >>",
      "<< /Type /Font /Subtype /CIDFontType2 /W [65 [600 600] 67 68 600] /DW 0 >>",
      { dict: "", data: cmap },
      { dict: "/Type /Pattern /PatternType 1 /PaintType 1 /TilingType 1 /BBox [0 0 72 72] /XStep 72 /YStep 72", data: "0 0 0 RG 1 1 0 rg 0 0 72 72 re f 0.4 w -36 36 m 36 108 l -30 30 m 42 102 l -24 24 m 48 96 l B" },
    ]);
    const r = load(file);
    const [m1, m2, text, hatch] = r.nodes;
    expect(m1).toMatchObject({ kind: "rect", fill: "#00FF00", widthMm: +(8 * PT).toFixed(3) });
    expect((m2 as ShapeNode).originMm[0] - (m1 as ShapeNode).originMm[0]).toBeCloseTo(20 * PT, 2);
    expect(textOf(text)).toBe("ΑΒΓ µ");
    expect(text).toMatchObject({ fontFamily: "DejaVu Sans", runs: [{ italic: true, bold: false }] });
    expect(hatch).toMatchObject({ fill: "#FFFF00", fillPattern: { kind: "hatch45", color: "#000000", background: "#FFFF00", strokePt: 0.4, spacingMm: +(12 * PT).toFixed(3) } });
  });

  it("reads object streams with PNG predictors", () => {
    const objects = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /MediaBox [0 0 72 72] >>", "<< /Type /Page /Parent 2 0 R /Contents 11 0 R >>"];
    const offsets = objects.map((_, i) => objects.slice(0, i).reduce((s, o) => s + o.length + 1, 0));
    const head = offsets.map((o, i) => `${i + 1} ${o}`).join(" ") + " ";
    const plain = bytes(head + objects.join(" "));
    const row = 16;
    const rows = Math.ceil(plain.length / row);
    const padded = concat([plain, new Uint8Array(rows * row - plain.length).fill(32)]);
    const predicted = concat(Array.from({ length: rows }, (_, r) =>
      Uint8Array.from({ length: row + 1 }, (_x, i) => (i === 0 ? 2 : padded[r * row + i - 1] - (r ? padded[(r - 1) * row + i - 1] : 0)))));
    const file = concat([
      bytes("%PDF-1.5\n"),
      ...[
        [10, `/Type /ObjStm /N 3 /First ${head.length} /DecodeParms << /Predictor 12 /Columns ${row} >>`, predicted] as const,
        [11, "", bytes("0 0 10 10 re f")] as const,
      ].flatMap(([n, dict, data]) => {
        const z = new Uint8Array(deflateSync(data));
        return [bytes(`${n} 0 obj << ${dict} /Filter /FlateDecode /Length ${z.length} >> stream\r\n`), z, bytes("\nendstream endobj\n")];
      }),
    ]);
    expect(load(file).stats).toMatchObject({ pathCount: 1, pageCount: 1 });
  });

  it("applies page rotation, box offsets and page selection", () => {
    const upright = load(page("100 200 10 20 re f", { pageDict: "/MediaBox [100 200 172 344]" }));
    expect(upright.nodes[0]).toMatchObject({ originMm: [0, +(124 * PT).toFixed(3)] });
    const turned = load(page("0 0 10 20 re f", { pageDict: "/Rotate 90" }));
    expect([turned.widthMm, turned.heightMm]).toEqual([50.8, 25.4]);
    // The bottom-left corner of the sheet turns to the top left
    expect(turned.nodes[0]).toMatchObject({ originMm: [0, 0], widthMm: +(20 * PT).toFixed(3), heightMm: +(10 * PT).toFixed(3) });

    const two = pdf([
      "<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R 4 0 R] /MediaBox [0 0 72 72] >>",
      "<< /Type /Page /Contents 5 0 R >>", "<< /Type /Page /Contents [5 0 R 6 0 R] >>",
      { dict: "", data: "0 0 5 5 re f" }, { dict: "", data: "9 9 5 5 re f" },
    ]);
    expect(load(two).stats).toMatchObject({ pageCount: 2, pathCount: 1 });
    expect(load(two, { pageIndex: 1, idPrefix: "../fig 1" }).nodes.map((n) => n.id)).toEqual(["fig-1-path-1", "fig-1-path-2"]);
    expect(() => importVectorPdf(two, { pageIndex: 2 })).toThrow(/Page 3 does not exist/);
  });

  it("hides what a viewer hides: clips, invisible text, switched-off layers", () => {
    const r = load(page(`
      q 0 0 10 10 re W n 40 40 5 5 re f Q
      BT /F1 10 Tf 3 Tr 5 5 Td (ocr) Tj ET
      /OC /L1 BDC 0 0 5 5 re f EMC
      q 30 30 m 50 30 l 40 50 l h W n 0 0 72 144 re f Q`, {
      resources: `${HELV} /Properties << /L1 5 0 R >>`, extra: ["<< /Type /OCG /Name (hidden) >>"],
    }));
    expect(r.nodes.length).toBe(2); // the layer has no OFF entry here, so it shows
    expect(asPath(r.nodes[1]).anchors).toHaveLength(3); // a box behind a triangular mask becomes the triangle
    const off = pdf([
      "<< /Type /Catalog /Pages 2 0 R /OCProperties << /D << /OFF [5 0 R] >> >> >>", "<< /Type /Pages /Kids [3 0 R] /MediaBox [0 0 72 72] >>",
      "<< /Type /Page /Contents 4 0 R /Resources << /Properties << /L1 5 0 R >> >> >>",
      { dict: "", data: "/OC /L1 BDC 0 0 5 5 re f EMC 9 9 5 5 re f" }, "<< /Type /OCG >>",
    ]);
    expect(load(off).stats.pathCount).toBe(1);
  });

  it("keeps large paths inside schema limits without losing contours", () => {
    const dots = Array.from({ length: 200 }, (_, i) => `${(i % 20) * 3} ${Math.floor(i / 20) * 3} 1 1 re`).join(" ");
    const many = load(page(`${dots} f`));
    expect(many.nodes.length).toBe(4);
    expect(many.nodes.reduce((s, n) => s + 1 + (asPath(n).subpaths?.length ?? 0), 0)).toBe(200);
    const wave = Array.from({ length: 9000 }, (_, i) => `${(i * 0.008).toFixed(3)} ${40 + 20 * Math.sin(i / 50)} ${i ? "l" : "m"}`).join(" ");
    const long = load(page(`${wave} S`));
    expect(long.nodes).toHaveLength(1);
    expect(boundsOf(long.nodes[0]).w).toBeCloseTo(8999 * 0.008 * PT, 1);
  });

  it("says when a hatch or a very complex shape is only approximated", () => {
    const tile = (lines: string) => ({ dict: "/PatternType 1 /PaintType 1 /BBox [0 0 12 12] /XStep 12 /YStep 12", data: `0 0 0 RG 1 1 0 rg 0 0 12 12 re f 0.4 w ${lines} S` });
    const hatched = (lines: string) => load(page("/Pattern cs /P scn 5 5 20 20 re f", { resources: "/Pattern << /P 5 0 R >>", extra: [tile(lines)] }));
    const grid = hatched("0 3 m 12 3 l 0 9 m 12 9 l 3 0 m 3 12 l 9 0 m 9 12 l");
    const cross = hatched("0 0 m 12 12 l 6 0 m 18 12 l 0 12 m 12 0 l 6 12 m 18 0 l");
    for (const r of [grid, cross]) expect(r.nodes[0]).toMatchObject({ fillPattern: { kind: "crosshatch" } });
    expect(grid.stats.warnings.join()).toMatch(/square-grid hatch/);
    expect(cross.stats.warnings).toEqual([]);

    const holes = Array.from({ length: 80 }, (_, i) => `${2 + (i % 10) * 6} ${2 + Math.floor(i / 10) * 6} 2 2 re `).join("");
    expect(load(page(`0 0 70 70 re ${holes} f*`)).stats.warnings.join()).toMatch(/split into pieces/);
    expect(load(page(`${holes} f*`)).stats.warnings).toEqual([]); // separate squares lose nothing
  });

  it("reports what it drops", () => {
    const r = load(page("BI /W 1 /H 1 ID \x00EI\x01 EI 0 0 5 5 re f /Im Do /S1 sh", {
      resources: "/XObject << /Im 5 0 R >>", extra: [{ dict: "/Subtype /Image", data: "" }],
    }));
    expect(r.stats.pathCount).toBe(1);
    expect(r.stats.warnings.join(" ")).toMatch(/2 embedded images.*1 gradient fill was skipped/);
  });

  it("rejects files it cannot read and survives hostile ones", () => {
    expect(() => importVectorPdf(bytes("hello"))).toThrow(/not a PDF/);
    expect(() => importVectorPdf(bytes("%PDF-1.4 nothing"))).toThrow(/No pages/);
    expect(() => importVectorPdf({ length: MAX_PDF_BYTES + 1, subarray: () => new Uint8Array(0) } as never)).toThrow();
    expect(() => importVectorPdf(pdf(["<< /Type /Catalog >>"], "/Root 1 0 R /Encrypt 2 0 R"))).toThrow(/encrypted/);

    // Self-referencing forms, reference loops, absurd nesting, non-finite and huge numbers
    const loop = load(page("/A Do 1e999 0 0 1 0 0 cm 99999999999 0 m 5 5 l S", {
      resources: "/XObject << /A 5 0 R >>",
      extra: [{ dict: "/Subtype /Form /Resources << /XObject << /A 5 0 R >> >>", data: "/A Do 0 0 1 1 re f /A Do" }, "6 0 R"],
    }));
    expect(loop.stats.pathCount).toBeGreaterThanOrEqual(1);
    expect(load(page(`${"[".repeat(5000)} 0 0 5 5 re f`)).nodes.length).toBeLessThanOrEqual(1);
    const capped = importVectorPdf(page("0 0 1 1 re f ".repeat(MAX_PDF_NODES + 50), { flate: true }));
    expect(capped.nodes).toHaveLength(MAX_PDF_NODES);
    expect(capped.stats.warnings[0]).toMatch(/stopped at 10000 objects/);
    const bomb = importVectorPdf(page(new Uint8Array(26 * 1024 * 1024).fill(32), { flate: true }));
    expect(bomb.nodes).toHaveLength(0);
    expect(bomb.stats.warnings.join()).toMatch(/exceeds 25 MB/);
  }, 20_000);

  it("bounds repeated work, so small crafted files cannot freeze the app", () => {
    // One megabyte form drawn 100,000 times
    const form = { dict: "/Subtype /Form", data: new Uint8Array(1 << 20).fill(32), flate: true };
    const reused = load(page("0 0 5 5 re f " + "/A Do ".repeat(100_000), { flate: true, resources: "/XObject << /A 5 0 R >>", extra: [form] }));
    expect(reused.nodes).toHaveLength(1); // what came before the limit is kept
    expect(reused.stats.warnings.join()).toMatch(/too complex/);
    // Unterminated trailers that each read to the end of the file
    expect(() => importVectorPdf(bytes("%PDF-1.4\n" + "trailer (".repeat(200_000)))).toThrow(/too complex/);
    // Nested clips, and a jagged outline that defeats simplification
    const clips = load(page("9 9 m 60 9 l 30 60 l h W n ".repeat(20_000) + "0 0 50 50 re f", { flate: true }));
    expect(clips.stats.warnings.join()).toMatch(/too many clipping paths/);
    const jagged = load(page("0 0 m " + "1 2 l 5 9 l ".repeat(200_000) + "f", { flate: true }));
    expect(asPath(jagged.nodes[0]).anchors.length).toBeLessThanOrEqual(4096);
  }, 20_000);

  it("uses the whole width table of a font", () => {
    // Codes 32 to 125 are 500 wide, except "z" (code 122) at 2000
    const widths = Array.from({ length: 94 }, (_, i) => (i === 90 ? 2000 : 500)).join(" ");
    const resources = `/Font << /F1 << /Type /Font /Subtype /TrueType /BaseFont /Custom /FirstChar 32 /Widths [${widths}] >> >>`;
    // "b" starts exactly where the 2-em "z" ends
    const r = load(page("BT /F1 10 Tf 5 50 Td (z) Tj 20 0 Td (b) Tj ET", { resources }));
    expect(r.nodes.map(textOf)).toEqual(["zb"]);
  });
});

// ---- Regressions from the Phase 2A adversarial review ----

describe("review regressions: PDF import", () => {
  /** 1e200 in plain digits: the PDF number syntax has no exponents. Its square overflows. */
  const H = `1${"0".repeat(200)}`;
  const zeros = (n: number) => new Uint8Array(n);
  const pages = (contents: readonly Obj[]) => pdf([
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 /MediaBox [0 0 72 144] >>",
    `<< /Type /Page /Parent 2 0 R /Contents [${contents.map((_, i) => `${i + 4} 0 R`).join(" ")}] >>`,
    ...contents,
  ]);

  it("P0-1: ASCII85 stops at its limit while decoding, not afterwards", () => {
    let read = 0;
    const endless = (function* () {
      for (; read < 1_000_000; read++) yield 0x7a; // "z" is four zero bytes
    })();
    expect(() => decodeAscii85(endless as unknown as Uint8Array, 1000)).toThrow(PdfImportError);
    expect(read).toBeLessThanOrEqual(251);
    expect(() => decodeAscii85(bytes("87cURD]i,"), 6)).toThrow(PdfImportError); // full groups count too
    expect(() => decodeAscii85(bytes("87cURDZ"), 4)).toThrow(PdfImportError); // and the final partial one
  });

  it("P0-1: ASCII85 still decodes correctly up to exactly its limit", () => {
    const text = (b: Uint8Array) => String.fromCharCode(...b);
    expect(text(decodeAscii85(bytes("87cURDZ~>"), 5))).toBe("Hello");
    expect([...decodeAscii85(bytes("z z~>"), 8)]).toEqual([0, 0, 0, 0, 0, 0, 0, 0]);
    expect(decodeAscii85(zeros(0), 10)).toHaveLength(0);
    const big = decodeAscii85(bytes("z".repeat(5000)), 20_000); // grows past its first buffer
    expect(big).toHaveLength(20_000);
  });

  it("P0-1: every stage of a filter chain is charged to the file's budget", () => {
    // Each stream inflates to 20 MB that a second pass reduces to a few bytes
    const nested = (content: string): Obj => {
      const inner = concat([new Uint8Array(deflateSync(bytes(content))), zeros(20 * 1024 * 1024)]);
      return { dict: "/Filter [/FlateDecode /FlateDecode]", data: new Uint8Array(deflateSync(inner)) };
    };
    const r = load(pages(Array.from({ length: 8 }, (_, i) => nested(`${i * 6} 0 5 5 re f`))));
    expect(r.stats.pathCount).toBeGreaterThanOrEqual(1);
    expect(r.stats.pathCount).toBeLessThanOrEqual(5); // 100 MB in total
    expect(r.stats.warnings.join()).toMatch(/could not be read/);
    expect(load(pages([nested("0 0 5 5 re f")])).stats).toMatchObject({ pathCount: 1, warnings: [] });
  }, 20_000);

  it("P0-2: an overflowing cm cannot hide NaN anchors behind finite bounds", () => {
    const r = load(page(`${H} ${H} -${H} -${H} 0 0 cm 0 0 m ${H} ${H} l S`));
    expect(r.nodes).toHaveLength(0);
    expect(r.stats.warnings.join()).toMatch(/outside the supported coordinate range/);
    // Curve handles are checked as well as anchors
    expect(load(page(`${H} ${H} -${H} -${H} 0 0 cm 0 0 m ${H} ${H} 0 0 0 0 c S`)).nodes).toHaveLength(0);
  });

  it("P0-2: a transform that overflows is ignored, so later artwork survives", () => {
    for (const ops of [`${H} 0 0 ${H} 0 0 cm ${H} 0 0 ${H} 0 0 cm`, `${H} 0 0 ${H} 0 0 cm 1 0 0 1 ${H} ${H} cm`]) {
      const r = load(page(`q ${ops} 0 0 m 0 0 l S Q 0 0 5 5 re f`));
      expect(r.nodes[r.nodes.length - 1]).toMatchObject({ kind: "rect", fill: "#000000" });
      expect(r.stats.warnings.join()).toMatch(/transform/);
    }
    const form = load(page(`${H} 0 0 ${H} 0 0 cm /A Do`, {
      resources: "/XObject << /A 5 0 R >>", extra: [{ dict: `/Subtype /Form /Matrix [${H} 0 0 ${H} 0 0]`, data: "0 0 m 0 0 l S" }],
    }));
    expect(form.nodes).toHaveLength(0);
  });

  it("P0-2: a line scale of NaN never reaches stroke widths or dashes", () => {
    load(page(`${H} ${H} ${H} ${H} 0 0 cm [3 2] 0 d 0 0 m 0 0 l S`));
    load(page(`${H} ${H} ${H} ${H} 0 0 cm 0 0 m 0 0 l S`));
    const wide = load(page(`${H} w [${H}] 0 d 0 0 m 9 9 l S`)); // large but finite: clamped
    expect(wide.nodes[0]).toMatchObject({ strokePt: 10_000, dash: [1000] });
  });

  it("P0-2: text with an overflowing matrix is dropped instead of getting a NaN rotation", () => {
    const text = (ops: string) => load(page(`BT /F1 1 Tf ${ops} (Hi) Tj ET 0 0 5 5 re f`, { resources: HELV })).nodes;
    expect(text(`${H} Tz ${H} 0 0 1 10 10 Tm`).map((n) => n.type)).toEqual(["shape"]);
    expect(text(`${H} 0 0 1 10 10 Tm ${H} Tc`).every((n) => n.type !== "text" || Number.isFinite(n.rotationDeg))).toBe(true);
    expect(text("9 0 0 9 10 10 Tm").map((n) => n.type)).toEqual(["text", "shape"]);
  });

  it("P0-2: clips with non-finite geometry cannot put NaN into the shapes they cut", () => {
    const B = `17${"0".repeat(307)}`;
    for (const clip of [`${B} 0 m 0 ${B} l 5 5 l h W n`, `0 0 ${B} ${B} re 1 1 2 2 re W n`, `0 0 m ${B} 0 ${B} ${B} 0 5 c h W n`]) {
      load(page(`10 0 0 10 0 0 cm ${clip} 0 0 m 4 0 l 2 5 l f`));
    }
    const form = { dict: `/Subtype /Form /BBox [-${B} -${B} ${B} ${B}]`, data: "-1 -1 m 4 0 l 2 5 l f" };
    const r = load(page(`10 10 -10 10 0 0 cm /A Do`, { resources: "/XObject << /A 5 0 R >>", extra: [form] }));
    expect(r.nodes).toHaveLength(1);
  });

  it("P0-2: huge finite handles do not overflow while a curve is being clipped", () => {
    const B = `17${"0".repeat(307)}`;
    load(page(`-5 0 m ${B} ${B} -${B} ${B} 40 0 c f`));
    load(page(`-5 0 m ${B} ${B} -${B} ${B} 40 0 c S`));
  });

  it("P1-4: measures point lists longer than any engine's argument limit", () => {
    const pts = Array.from({ length: 500_000 }, (_, i): Point => [i, 1 - 2 * i]);
    expect(boundsOfPoints(pts)).toEqual({ x0: 0, y0: -999_997, x1: 499_999, y1: 1 });
    expect(boundsOfPoints([[NaN, 1], [2, 3]]).x0).toBeNaN(); // bad input stays visible to the caller
  });

  it("P1-5: caps the dot size of a hatch at the schema's limit", () => {
    const dotted = (dot: string, matrix = "") => load(page("/Pattern cs /P scn 5 5 20 20 re f", {
      resources: "/Pattern << /P 5 0 R >>",
      extra: [{ dict: `/PatternType 1 /PaintType 1 /BBox [0 0 12 12] /XStep 12 /YStep 12 ${matrix}`, data: `1 1 0 rg 0 0 12 12 re f 0 0 0 rg ${dot}` }],
    })).nodes[0];
    expect(dotted("0 0 m 0 0 0 0 99999 0 c f")).toMatchObject({ fillPattern: { kind: "dots", strokePt: 10_000 } });
    expect(dotted("5 5 m 5 5 5 5 7 7 c f")).toMatchObject({ fillPattern: { kind: "dots" } });
    dotted(`0 0 m 0 0 0 0 ${H} 0 c f`, `/Matrix [${H} ${H} ${H} ${H} 0 0]`);
    dotted("0 3 m 12 3 l 0 9 m 12 9 l S", `/Matrix [${H} ${H} ${H} ${H} 0 0]`);
  });

  it("P1-5: skips paths wider than the schema's coordinate range even when clipping gives up", () => {
    // The first outline uses up the clipping budget, so the triangle reaches the emitter whole
    const greedy = `-5 0 m ${"1 2 l 5 9 l ".repeat(100_001)} f`;
    const r = load(page(`${greedy} -220000 5 m 220000 5 l 0 60 l f`, { flate: true }));
    expect(r.nodes).toHaveLength(1);
    expect(r.stats.warnings.join()).toMatch(/outside the supported coordinate range/);
  }, 20_000);

  it("P1-6: draws no fill where the clip and the box do not meet", () => {
    // The stroke's half width reaches into the clip, the box itself does not
    expect(load(page("0 0 10 10 re W n 4 w 11 0 10 10 re B")).nodes).toHaveLength(0);
    expect(load(page("0 0 10 10 re W n 4 w 0 11 10 10 re B")).nodes).toHaveLength(0);
    // Two disjoint clips leave nothing, whatever is painted through them
    for (const shape of ["0 0 40 10 re", "0 0 m 40 0 l 20 40 l h"]) {
      expect(load(page(`0 0 10 10 re W n 20 0 10 10 re W n ${shape} f`)).nodes).toHaveLength(0);
    }
    expect(load(page("0 0 10 10 re W n 5 0 10 10 re f")).nodes).toHaveLength(1);
  });

  it("P1-7: reads hex-encoded streams past 64 KB and enforces the limit by throwing", () => {
    const content = Array.from({ length: 6000 }, (_, i) => `${i % 70} ${i % 140} 1 1 re f`).join("\n");
    expect(content.length).toBeGreaterThan(65_536);
    const hex = [...content].map((c) => c.charCodeAt(0).toString(16).padStart(2, "0")).join("");
    expect(load(pages([{ dict: "/Filter /ASCIIHexDecode", data: `${hex}>` }])).stats).toMatchObject({ pathCount: 6000, warnings: [] });

    expect([...decodeAsciiHex(bytes("48 65\n6C6c 7>ff"), 5)]).toEqual([0x48, 0x65, 0x6c, 0x6c, 0x70]);
    expect(() => decodeAsciiHex(bytes("4865 6C"), 2)).toThrow(PdfImportError);
    expect(() => decodeAsciiHex(bytes("4865 7"), 2)).toThrow(PdfImportError); // odd final digit
  }, 20_000);

  it("P2-12: finds a stream's end when its declared length is negative or fractional", () => {
    const head = "%PDF-1.5\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj 2 0 obj << /Type /Pages /Kids [3 0 R] /MediaBox [0 0 72 72] >> endobj " +
      "3 0 obj << /Type /Page /Contents 4 0 R >> endobj ";
    // -30 points back at the "endstream" inside the dictionary
    const file = (length: string) => `${head}4 0 obj << /Length ${length} /X (endstream) /Y 12345 >> stream\n0 0 5 5 re f\nendstream endobj trailer << /Root 1 0 R >>`;
    const back = (s: string) => s.indexOf("endstream") - (s.indexOf("stream\n0 0") + 7);
    expect(back(file("-30"))).toBe(-30);
    for (const length of ["-30", "3.5", "0.0001"]) expect(load(bytes(file(length))).stats.pathCount).toBe(1);
  });

  it("P2-12: reuses pattern tiles across many ink colours", () => {
    const inks = Array.from({ length: 3000 }, (_, i) => `/CP cs ${(i / 3000).toFixed(5)} 0 0 /P scn ${i % 60} ${i % 130} 5 5 re f`).join(" ");
    const r = load(page(inks, {
      flate: true, resources: "/ColorSpace << /CP [/Pattern /DeviceRGB] >> /Pattern << /P 5 0 R >>",
      extra: [{ dict: "/PatternType 1 /PaintType 2 /BBox [0 0 4 4] /XStep 4 /YStep 4", data: "constructor __proto__ 0 2 m 4 2 l 0 4 m 4 4 l S" }],
    }));
    expect(r.nodes).toHaveLength(3000);
    expect(r.nodes[2999]).toMatchObject({ fillPattern: { kind: "horizontal", color: "#FF0000" } });
  }, 20_000);
});

describe("review regressions: vector tools", () => {
  const BAD: Point2D[] = [[NaN, 5], [5, NaN], [Infinity, 5], [5, -Infinity]];
  const TOOLS: VectorToolId[] = [
    "pen", "pencil", "direct_select", "eyedropper", "shape_polygon", "shape_star", "shape_rounded_rect", "shape_bracket", "shape_callout",
    "scissors", "knife", "shape_builder", "free_transform",
  ];
  const line = path("p", [0, 0], L([0, 0], [20, 0]));
  const target: FreeTransformTarget = { id: "r", originMm: [10, 10], rotationDeg: 0, scale: 1, localBox: { x: 0, y: 0, w: 20, h: 10 } };
  const ctx = { cutTargets: [line], targetPath: line, transformTarget: target, hitToleranceMm: 1 };
  const previews = (e: VectorToolEngine) => JSON.stringify([
    e.getPenPreview(), e.getPencilPreview(), e.getShapePreview(), e.getScissorsPreview(), e.getKnifePreview(), e.getShapeBuilderPreview(), e.getFreeTransformPreview(),
  ]);

  it.each(TOOLS)("P0-3: %s ignores non-finite pointer positions", (tool) => {
    for (const bad of BAD) {
      const idle = new VectorToolEngine();
      idle.setTool(tool);
      const before = previews(idle);
      expect(idle.onPointerDown(bad, {}, ctx)).toEqual({ kind: "none" });
      expect(idle.onPointerMove(bad, {}, ctx)).toEqual({ kind: "none" });
      expect(idle.onPointerUp(bad, {}, ctx)).toEqual({ kind: "none" });
      expect(previews(idle)).toBe(before);

      // Mid-drag, the bad event is dropped and the drag still finishes normally
      const run = (withBad: boolean) => {
        const e = new VectorToolEngine({ idGenerator: () => "n" });
        e.setTool(tool);
        const start: Point2D = tool === "free_transform" ? [30, 15] : [0, 0];
        e.onPointerDown(start, {}, ctx);
        e.onPointerMove([start[0] + 6, start[1] + 4], {}, ctx);
        if (withBad) {
          expect(e.onPointerMove(bad, {}, ctx)).toEqual({ kind: "none" });
          expect(e.onPointerUp(bad, {}, ctx)).toEqual({ kind: "none" });
        }
        return e.onPointerUp([start[0] + 9, start[1] + 9], {}, ctx);
      };
      expect(run(true)).toEqual(run(false));
    }
  });

  it("P0-3: exported helpers reject non-finite input", () => {
    for (const bad of BAD) {
      for (const mode of ["scale", "skew", "rotate", "move"] as const) {
        expect(freeTransformPose(target, mode, "e", [30, 15], bad)).toBeNull();
        expect(freeTransformPose(target, mode, "e", bad, [30, 15])).toBeNull();
      }
      expect(freeTransformPose({ ...target, originMm: bad }, "move", null, [0, 0], [1, 1])).toBeNull();
      expect(hitFreeTransform(target, bad, Infinity)).toBeNull();
      expect(nearestPointOnNode(line, bad)).toBeNull();
      expect(scissorsSplitAtPoint(line, bad)).toEqual([]);
    }
    // Finite input whose result overflows
    expect(freeTransformPose(target, "move", null, [-1.7e308, 0], [1.7e308, 0])).toBeNull();
  });

  it.each(TOOLS.filter((t) => !["pen", "direct_select", "eyedropper", "scissors"].includes(t)))("P1-8: Escape cancels an active %s drag", (tool) => {
    const e = new VectorToolEngine();
    e.setTool(tool);
    const idle = previews(e);
    e.onPointerDown([30, 15], {}, ctx);
    e.onPointerMove([36, 19], {}, ctx);
    expect(previews(e)).not.toBe(idle);
    expect(e.onKeyDown("Escape")).toEqual({ kind: "cancel" });
    expect(previews(e)).toBe(idle);
    expect(e.onPointerUp([40, 30], {}, ctx)).toEqual({ kind: "none" }); // nothing is committed on release
    expect(e.onKeyDown("Escape")).toEqual({ kind: "none" }); // left for the app when no drag is active
  });

  it("P1-8: Escape clears the scissors hover without swallowing the key", () => {
    const e = new VectorToolEngine();
    e.setTool("scissors");
    e.onPointerMove([10, 0.5], {}, ctx);
    expect(e.getScissorsPreview()).not.toBeNull();
    expect(e.onKeyDown("Escape")).toEqual({ kind: "none" });
    expect(e.getScissorsPreview()).toBeNull();
  });
});

describe("review regressions: path operations", () => {
  it("P1-9: keeps scaled stroke widths and dashes inside the schema's limits", () => {
    const n = path("n", [0, 0], L([0, 0], [1, 0], [1, 1]), {
      closed: true, scale: 100, strokePt: 9000, dash: [900, 0.5], extraStrokes: [{ stroke: "#FF0000", strokePt: 5000, dash: [500] }],
    });
    expectValid(n);
    const cp = makeCompoundPath([n], "cp");
    expect(cp).toMatchObject({ strokePt: 10_000, dash: [1000, 50], extraStrokes: [{ strokePt: 10_000, dash: [1000] }] });
    expectValid(cp, ...releaseCompoundPath(n, (i) => `r${i}`), ...scissorsSplitAtPoint(n, [50, 0]).map((p) => ({ ...p, id: "s" })));
  });

  it("P2-10: honours bevel and round joins on polygons with shallow corners", () => {
    const sides = 13; // 27.7 degree corners
    const ring = L(...Array.from({ length: sides }, (_, i): Point => {
      const a = (2 * Math.PI * i) / sides;
      return [20 + 20 * Math.cos(a), 20 + 20 * Math.sin(a)];
    }));
    const poly = path("g", [0, 0], ring, { closed: true, fill: "slot1", stroke: null, strokePt: 0 });
    const d = 5;
    const turn = (2 * Math.PI) / sides;
    const side = 40 * Math.sin(Math.PI / sides);
    const strip = area(poly) + sides * side * d;
    const [miter, round, bevel] = (["miter", "round", "bevel"] as const).map((j) => offsetPath(poly, d, j)!);
    expect(area(miter)).toBeCloseTo(strip + sides * d * d * Math.tan(turn / 2), 1);
    expect(area(round)).toBeCloseTo(strip + Math.PI * d * d, 0);
    expect(area(bevel)).toBeCloseTo(strip + (sides * d * d * Math.sin(turn)) / 2, 1);
    expect(miter.anchors).toHaveLength(sides);
    expect(bevel.anchors).toHaveLength(2 * sides);
  });

  it("P2-11: dashPath handles empty paths and wraps across the start of closed ones", () => {
    expect(dashPath({ points: [], isAnchor: [] }, true, [1, 1])).toEqual([]);
    expect(dashPath({ points: [], isAnchor: [] }, false, [])).toEqual([]);
    const square = flattenPath(L([0, 0], [10, 0], [10, 10], [0, 10]), true);
    for (const full of [[40, 1], [500, 1]]) {
      expect(dashPath(square, true, full)).toEqual([{ ...square, closed: true }]);
    }
    // On 0-15, off 15-20, on 20-35, off 35-38 ... the last dash (38-40) runs into the first
    const wrapped = dashPath(square, true, [15, 5, 15, 3]);
    expect(wrapped.map((p) => p.closed)).toEqual([false, false]);
    expect(wrapped.map((p) => p.points)).toEqual([
      [[0, 2], [0, 0], [10, 0], [10, 5]],
      [[10, 10], [0, 10], [0, 5]],
    ]);
    expect(wrapped[0].isAnchor).toEqual([false, true, true, false]);
    // Ends in a gap: nothing to join. Open paths never wrap.
    expect(dashPath(square, true, [15, 5])).toHaveLength(2);
    expect(dashPath(square, false, [100, 1])).toEqual([{ points: square.points, isAnchor: [false, true, true, true], closed: false }]);
  });

  it("P2-11: outlining a closed path under one long dash matches its solid outline", () => {
    const tri = path("t", [0, 0], L([0, 0], [20, 4], [0, 8]), { closed: true, strokePt: 6, lineCap: "square", lineJoin: "bevel" });
    const solid = expandStroke(tri)!;
    const dashed = expandStroke({ ...tri, dash: [1000, 10] })!;
    expect(area(dashed)).toBeCloseTo(area(solid), 6);
    expect(boundsOf(dashed)).toEqual(boundsOf(solid));
    expect(dashed.subpaths).toHaveLength(1);
    // Paint on both sides of the start is one dash with a proper corner, so one contour fewer
    const box = path("b", [0, 0], L([0, 0], [20, 0], [20, 10], [0, 10]), { closed: true, strokePt: 2, lineCap: "butt", lineJoin: "miter", dash: [20 / PT, 5 / PT] });
    const o = expandStroke(box)!;
    expect(1 + (o.subpaths?.length ?? 0)).toBe(2);
    expect(contains(o, [-0.9 * PT, -0.9 * PT])).toBe(true);
    expectValid({ ...dashed, id: "d" }, { ...o, id: "o" });
  });
});
