// Compound paths, offset, outline stroke, shape builder, scissors and knife.
//
// Pure and deterministic. Every point argument (drag, click, cut) is in the frame that holds the
// nodes: world mm for root nodes, the parent group's local mm for grouped ones. Results have their
// rotation, scale, skew and flips baked into the anchors, so they sit exactly where the inputs did.
import { mm3 } from "./canonical";
import { apply, localFlipMatrix, poseMatrix, shapeOrPathLocalCmds, type Mat } from "./geometry";
import { PT_TO_MM } from "./registry";
import type {
  Box, Cmd, FillGradient, FillRule, Id, PathAnchor, PathLineCap, PathLineJoin, Point, ShapeNode, VectorPathNode,
} from "./types";
import {
  combineRegions,
  dashPath,
  evalCubic,
  flattenPath,
  intersectSegmentCubic,
  nearestPointOnCubic,
  pathBoundsMm,
  pointInRegion,
  polygonSignedArea,
  simplifyPolylineDP,
  splitCubicAt,
  strokePieces,
  windingNumber,
  type FlattenedPath,
  type PolygonRegion,
} from "./vectorMath";

export type PathLikeNode = VectorPathNode | ShapeNode;

/** Schema ceilings from scene/validate.ts. */
const MAX_SUBPATHS = 64;
const MAX_ANCHORS = 4096;
const MAX_STROKE_PT = 10_000;
const MAX_DASH_PT = 1000;
/** Curve-to-polygon tolerance for operations that produce polygons (well under print resolution). */
const FLATNESS_MM = 0.005;
/** The canvas and PDF default. */
const DEFAULT_MITER_LIMIT = 10;

/** The request is well formed but its result cannot be represented; the message is user-facing. */
export class VectorOpError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "VectorOpError";
  }
}

/** `base` plus a suffix, kept inside the 128-character id limit. */
function derivedId(base: Id, suffix: string): Id {
  return `${base.slice(0, 128 - suffix.length - 1)}-${suffix}`;
}

// ---- Baking nodes into their parent frame ----

type Contour = { anchors: PathAnchor[]; closed: boolean };

type Baked = {
  contours: Contour[];
  /** Multiplier the renderer applies to stroke widths and dashes under this pose. */
  strokeScale: number;
  matrix: Mat;
};

function anchorBounds(contours: readonly Contour[]): Box {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const c of contours) {
    if (c.anchors.length === 0) continue;
    const b = pathBoundsMm(c.anchors, c.closed);
    x0 = Math.min(x0, b.x);
    y0 = Math.min(y0, b.y);
    x1 = Math.max(x1, b.x + b.w);
    y1 = Math.max(y1, b.y + b.h);
  }
  return Number.isFinite(x0) ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : { x: 0, y: 0, w: 0, h: 0 };
}

function mapAnchor(a: PathAnchor, fn: (p: Point) => Point): PathAnchor {
  const p = fn([a.x, a.y]);
  const out: PathAnchor = { x: p[0], y: p[1] };
  if (a.inX !== undefined && a.inY !== undefined) [out.inX, out.inY] = fn([a.inX, a.inY]);
  if (a.outX !== undefined && a.outY !== undefined) [out.outX, out.outY] = fn([a.outX, a.outY]);
  if (a.smooth !== undefined) out.smooth = a.smooth;
  return out;
}

/** Path commands to anchor contours, folding an explicit return to the start into the closed segment. */
function cmdsToContours(cmds: readonly Cmd[]): Contour[] {
  const out: Contour[] = [];
  let cur: Contour | null = null;
  for (const c of cmds) {
    if (c[0] === "M") {
      cur = { anchors: [{ x: c[1], y: c[2] }], closed: false };
      out.push(cur);
    } else if (!cur) {
      continue;
    } else if (c[0] === "L") {
      cur.anchors.push({ x: c[1], y: c[2] });
    } else if (c[0] === "C") {
      const prev = cur.anchors[cur.anchors.length - 1];
      prev.outX = c[1];
      prev.outY = c[2];
      cur.anchors.push({ x: c[5], y: c[6], inX: c[3], inY: c[4] });
    } else {
      cur.closed = true;
      foldClosingAnchor(cur);
    }
  }
  return out;
}

function foldClosingAnchor(c: Contour): void {
  if (c.anchors.length < 2) return;
  const first = c.anchors[0];
  const last = c.anchors[c.anchors.length - 1];
  if (Math.hypot(first.x - last.x, first.y - last.y) > 1e-6) return;
  if (last.inX !== undefined && last.inY !== undefined) {
    first.inX = last.inX;
    first.inY = last.inY;
  }
  c.anchors.pop();
}

function localContours(n: PathLikeNode): Contour[] {
  if (n.type === "shape") return cmdsToContours(shapeOrPathLocalCmds(n));
  return [{ anchors: n.anchors, closed: n.closed }, ...(n.subpaths ?? [])];
}

function bake(n: PathLikeNode): Baked {
  const local = localContours(n);
  // Flips pivot on the same local box the renderer uses (scene/geometry.ts localBox).
  const box = n.type === "shape" ? { x: 0, y: 0, w: n.widthMm, h: n.heightMm } : anchorBounds(local);
  const pose = poseMatrix(n);
  const flip = localFlipMatrix(box, n.flipX, n.flipY);
  const toParent = (p: Point): Point => apply(pose, apply(flip, p));
  const o = toParent([0, 0]);
  const ex = toParent([1, 0]);
  const ey = toParent([0, 1]);
  return {
    contours: local
      .filter((c) => c.anchors.length > 0)
      .map((c) => ({ anchors: c.anchors.map((a) => mapAnchor(a, toParent)), closed: c.closed })),
    strokeScale: Math.sqrt(Math.abs(pose[0] * pose[3] - pose[1] * pose[2])),
    matrix: [ex[0] - o[0], ex[1] - o[1], ey[0] - o[0], ey[1] - o[1], o[0], o[1]],
  };
}

// ---- Style carried onto results ----

type Style = Pick<VectorPathNode, "opacity" | "creditIds" | "fill" | "stroke" | "strokePt" | "name"> &
  Partial<Pick<VectorPathNode,
    | "blendMode" | "shadow" | "fillGradient" | "fillPattern" | "extraStrokes" | "dash" | "lineCap" | "lineJoin" | "markerStart" | "markerEnd" | "fillRule"
  >>;

const canFill = (n: PathLikeNode) => n.type === "vector_path" || (n.kind !== "line" && n.kind !== "bracket");
const hasFill = (n: PathLikeNode) =>
  canFill(n) && (n.fill !== null || n.fillGradient !== undefined || n.fillPattern !== undefined);

/** Dash lengths in pt before pose scaling, mirroring the shape presets in render/displayList.ts. */
function dashPt(n: PathLikeNode): number[] | undefined {
  if (n.dash && n.dash.length > 0) return n.dash;
  if (n.type !== "shape") return undefined;
  if (n.strokeDash === "dashed") return [Math.max(3, n.strokePt * 4.5), Math.max(2, n.strokePt * 2.8)];
  if (n.strokeDash === "dotted") return [Math.max(0.4, n.strokePt * 0.7), Math.max(2, n.strokePt * 2.8)];
  return undefined;
}

const scaledDash = (dash: readonly number[], k: number) => dash.map((v) => mm3(Math.min(MAX_DASH_PT, Math.max(0.001, v * k))));
const scaledPt = (pt: number, k: number) => (pt > 0 ? mm3(Math.min(MAX_STROKE_PT, Math.max(0.001, pt * k))) : 0);

/** Gradients are box-relative; re-aim a linear one so it still points along the transformed axis. */
function bakeGradient(g: FillGradient, m: Mat): FillGradient {
  if (g.kind !== "linear") return g;
  const r = (g.angleDeg * Math.PI) / 180;
  const x = m[0] * Math.cos(r) + m[2] * Math.sin(r);
  const y = m[1] * Math.cos(r) + m[3] * Math.sin(r);
  return { ...g, angleDeg: mm3((Math.atan2(y, x) * 180) / Math.PI) };
}

function styleOf(n: PathLikeNode, baked: Baked): Style {
  const k = baked.strokeScale;
  const s: Style = {
    name: n.name,
    opacity: n.opacity,
    creditIds: [...n.creditIds],
    fill: canFill(n) ? n.fill : null,
    stroke: n.stroke,
    strokePt: scaledPt(n.strokePt, k),
  };
  if (n.blendMode) s.blendMode = n.blendMode;
  if (n.shadow) s.shadow = true;
  if (canFill(n)) {
    if (n.fillGradient) s.fillGradient = bakeGradient(n.fillGradient, baked.matrix);
    if (n.fillPattern) s.fillPattern = n.fillPattern;
  }
  if (n.extraStrokes) {
    s.extraStrokes = n.extraStrokes.map((e) => ({
      ...e,
      strokePt: scaledPt(e.strokePt, k),
      ...(e.dash ? { dash: scaledDash(e.dash, k) } : {}),
    }));
  }
  const dash = dashPt(n);
  if (dash) s.dash = scaledDash(dash, k);
  if (n.type === "vector_path") {
    if (n.lineCap) s.lineCap = n.lineCap;
    if (n.lineJoin) s.lineJoin = n.lineJoin;
    if (n.markerStart) s.markerStart = n.markerStart;
    if (n.markerEnd) s.markerEnd = n.markerEnd;
    if (n.fillRule) s.fillRule = n.fillRule;
  }
  return s;
}

const mergedCredits = (nodes: readonly PathLikeNode[]) => [...new Set(nodes.flatMap((n) => n.creditIds))].sort();

/** Build an upright node from parent-frame contours; the first contour becomes `anchors`. */
function buildNode(id: Id, contours: readonly Contour[], style: Style, rule?: FillRule): VectorPathNode {
  if (contours.length - 1 > MAX_SUBPATHS) {
    throw new VectorOpError(`Result has ${contours.length} contours; one path can hold ${MAX_SUBPATHS + 1}.`);
  }
  for (const c of contours) {
    if (c.anchors.length > MAX_ANCHORS) throw new VectorOpError(`Result exceeds ${MAX_ANCHORS} anchors in one contour.`);
  }
  const b = anchorBounds(contours);
  const ox = mm3(b.x);
  const oy = mm3(b.y);
  // Relative to the rounded origin, so rounding never compounds.
  const local = contours.map((c) => ({
    anchors: c.anchors.map((a) => mapAnchor(a, (p) => [mm3(p[0] - ox), mm3(p[1] - oy)])),
    closed: c.closed,
  }));
  const { name, opacity, creditIds, fill, stroke, strokePt, markerStart, markerEnd, fillRule, ...rest } = style;
  const node: VectorPathNode = {
    id, name, visible: true, locked: false, opacity, creditIds,
    originMm: [ox, oy], rotationDeg: 0, scale: 1,
    type: "vector_path",
    anchors: local[0].anchors, closed: local[0].closed,
    fill, stroke, strokePt,
    ...rest,
  };
  if (!node.closed) {
    if (markerStart) node.markerStart = markerStart;
    if (markerEnd) node.markerEnd = markerEnd;
  }
  if (local.length > 1) node.subpaths = local.slice(1);
  const finalRule = rule ?? fillRule;
  if (finalRule) node.fillRule = finalRule;
  return node;
}

// ---- Regions ----

const ringOf = (c: Contour): Point[] => flattenPath(c.anchors, true, FLATNESS_MM).points;

/** Filled area of a node. Open contours close implicitly when filled, as the renderer does. */
function regionOf(n: PathLikeNode, baked: Baked): PolygonRegion {
  const rings = baked.contours
    .filter((c) => c.closed || hasFill(n))
    .map(ringOf)
    .filter((r) => canFill(n) && r.length >= 3);
  return { rings, fillRule: (n.type === "vector_path" && n.fillRule) || "nonzero" };
}

/** Polygon rings to closed contours, thinning only rings beyond the schema's anchor limit. */
function ringsToContours(rings: readonly Point[][]): Contour[] {
  return rings.map((ring) => {
    let pts = ring;
    for (let eps = FLATNESS_MM / 2; pts.length > MAX_ANCHORS && eps < 0.05; eps *= 2) {
      const half = Math.floor(ring.length / 2);
      pts = [
        ...simplifyPolylineDP(ring.slice(0, half + 1), eps).slice(0, -1),
        ...simplifyPolylineDP([...ring.slice(half), ring[0]], eps).slice(0, -1),
      ];
    }
    return { anchors: pts.map(([x, y]) => ({ x, y, smooth: false })), closed: true };
  });
}

function strokeRegion(paths: readonly { path: FlattenedPath; closed: boolean }[], halfWidthMm: number, cap: PathLineCap, join: PathLineJoin, miterLimit: number): PolygonRegion {
  const rings = paths.flatMap((p) =>
    strokePieces(p.path, p.closed, { halfWidthMm, cap, join, miterLimit, flatnessMm: FLATNESS_MM }));
  return { rings, fillRule: "nonzero" };
}

/** Combine, translating the "too many edges" guard into a user-facing error. */
function combine(regions: readonly PolygonRegion[], keep: (inside: readonly boolean[]) => boolean): Point[][] {
  try {
    return combineRegions(regions, keep);
  } catch (e) {
    throw new VectorOpError(e instanceof Error ? e.message : "Path is too complex for this operation.");
  }
}

// ---- Compound paths ----

/**
 * Combine shapes and paths into one compound path (⌘8). Overlaps become holes under the default
 * even-odd rule. Style comes from the first (backmost) node.
 */
export function makeCompoundPath(nodes: readonly PathLikeNode[], id: Id, fillRule: FillRule = "evenodd"): VectorPathNode {
  if (nodes.length === 0) throw new VectorOpError("Select at least one shape or path.");
  const baked = nodes.map(bake);
  const contours = baked.flatMap((b) => b.contours).filter((c) => c.anchors.length >= 2);
  if (contours.length === 0) throw new VectorOpError("Selected paths have no drawable contour.");
  const style = styleOf(nodes[0], baked[0]);
  return buildNode(id, contours, { ...style, name: "Compound Path", creditIds: mergedCredits(nodes) }, fillRule);
}

/** Split a compound path into one node per contour, each keeping its position and the shared style. */
export function releaseCompoundPath(node: VectorPathNode, nextId: (i: number) => string): VectorPathNode[] {
  const baked = bake(node);
  const style = styleOf(node, baked);
  return baked.contours.map((c, i) => buildNode(nextId(i), [c], { ...style, name: `${node.name} ${i + 1}` }));
}

// ---- Offset path ----

/**
 * Parallel offset in mm: positive grows, negative shrinks (holes do the opposite).
 * Returns null when an inward offset consumes the shape. Open paths have no inside, so a positive
 * offset returns their closed outline and a negative one returns null.
 */
export function offsetPath(
  node: PathLikeNode,
  offsetMm: number,
  join: PathLineJoin = "miter",
  miterLimit = 4,
  id: Id = derivedId(node.id, "offset"),
): VectorPathNode | null {
  if (!Number.isFinite(offsetMm)) throw new VectorOpError("Offset must be a finite number.");
  const baked = bake(node);
  const style = { ...styleOf(node, baked), name: `${node.name} offset` };
  if (Math.abs(offsetMm) < 0.0005) return buildNode(id, baked.contours, style);

  const area = regionOf(node, baked);
  // Offset the filled boundary itself, so overlapping contours do not each grow their own halo.
  const outline = combine([area], ([a]) => a);
  // Every vertex counts as a corner, or shallow ones (a 13-gon's) would be mitered whatever `join` says.
  // Tight curve tips and tiny dots can also turn past the corner threshold; they then follow `join` too.
  const edges = outline.map((points) => ({ path: { points, isAnchor: points.map(() => true) }, closed: true }));
  for (const c of baked.contours) {
    if (!c.closed && !hasFill(node) && offsetMm > 0) edges.push({ path: flattenPath(c.anchors, false, FLATNESS_MM), closed: false });
  }
  if (edges.length === 0) return null;
  const band = strokeRegion(edges, Math.abs(offsetMm), join === "round" ? "round" : "butt", join, miterLimit);
  const rings = combine([area, band], offsetMm > 0 ? ([a, b]) => a || b : ([a, b]) => a && !b);
  if (rings.length === 0) return null;
  return buildNode(id, ringsToContours(rings), style, "evenodd");
}

// ---- Outline stroke ----

/**
 * Convert a stroke (width, caps, joins, dashes) into a filled outline painted with the stroke colour.
 * Returns null without a visible stroke. Only the main stroke is outlined: the caller keeps the
 * original with `stroke: null` if its fill should survive, and markers are not converted.
 */
export function expandStroke(node: PathLikeNode, id: Id = derivedId(node.id, "outline")): VectorPathNode | null {
  if (node.stroke === null || node.strokePt <= 0) return null;
  const baked = bake(node);
  const halfWidthMm = (node.strokePt * baked.strokeScale * PT_TO_MM) / 2;
  // The renderer draws unset caps and joins, and every shape, as round.
  const cap = (node.type === "vector_path" && node.lineCap) || "round";
  const join = (node.type === "vector_path" && node.lineJoin) || "round";
  const dash = dashPt(node)?.map((v) => v * baked.strokeScale * PT_TO_MM);
  const flatness = Math.min(FLATNESS_MM, halfWidthMm / 8);

  const paths = baked.contours.flatMap((c) => {
    const path = flattenPath(c.anchors, c.closed, Math.max(1e-4, flatness));
    if (!dash) return [{ path, closed: c.closed }];
    try {
      return dashPath(path, c.closed, dash).map((p) => ({ path: p, closed: p.closed }));
    } catch (e) {
      throw new VectorOpError(e instanceof Error ? e.message : "Dash pattern is too fine.");
    }
  });
  const rings = combine([strokeRegion(paths, halfWidthMm, cap, join, DEFAULT_MITER_LIMIT)], ([a]) => a);
  if (rings.length === 0) return null;
  if (dash && rings.length - 1 > MAX_SUBPATHS) {
    throw new VectorOpError(`Outlining this dashed stroke needs ${rings.length} contours; one path can hold ${MAX_SUBPATHS + 1}. Use a longer dash or split the path first.`);
  }
  const style: Style = {
    name: `${node.name} outline`, opacity: node.opacity, creditIds: [...node.creditIds],
    fill: node.stroke, stroke: null, strokePt: 0,
  };
  if (node.blendMode) style.blendMode = node.blendMode;
  if (node.shadow) style.shadow = true;
  return buildNode(id, ringsToContours(rings), style, "evenodd");
}

// ---- Shape builder ----

export type ShapeBuilderResult = {
  /** The new shape; null for a punch. */
  merged: VectorPathNode | null;
  /** Input nodes that lost area. They keep their ids: write them back in place. */
  updated: VectorPathNode[];
  /** Input nodes with no area left. */
  removedIds: Id[];
};

type Face = { rings: Point[][]; members: number[] };

/** Connected face of the arrangement containing `p`, or null outside every region. */
function faceAt(regions: readonly PolygonRegion[], p: Point): Face | null {
  const sig = regions.map((r) => pointInRegion(p, r));
  if (!sig.includes(true)) return null;
  const rings = combine(regions, (inside) => inside.every((v, i) => v === sig[i]));
  // Rings come largest first, so the last outer around p is the tightest; add the holes it owns.
  const outers = rings.filter((r) => polygonSignedArea(r) > 0);
  const outer = outers.findLastIndex((r) => windingNumber(p, [r]) !== 0);
  if (outer < 0) return null;
  const holes = rings.filter((r) => polygonSignedArea(r) < 0 && ownerOf(r, outers) === outer);
  return { rings: [outers[outer], ...holes], members: sig.flatMap((v, i) => (v ? [i] : [])) };
}

/** Index of the smallest positive ring holding `inner`, judged from its outline (its centre may hold islands). */
function ownerOf(inner: readonly Point[], outers: readonly (readonly Point[])[]): number {
  const p: Point = [(inner[0][0] + inner[1][0]) / 2, (inner[0][1] + inner[1][1]) / 2];
  let owner = -1;
  outers.forEach((r, i) => {
    if (windingNumber(p, [r]) === 0) return;
    if (owner < 0 || polygonSignedArea(r) < polygonSignedArea(outers[owner])) owner = i;
  });
  return owner;
}

/** Remove `cut` from each listed node, sorting them into updated and emptied. */
function subtractFrom(nodes: readonly PathLikeNode[], baked: readonly Baked[], regions: readonly PolygonRegion[], members: Iterable<number>, cut: PolygonRegion) {
  const updated: VectorPathNode[] = [];
  const removedIds: Id[] = [];
  for (const i of members) {
    const rest = combine([regions[i], cut], ([a, c]) => a && !c);
    if (rest.length === 0) removedIds.push(nodes[i].id);
    else updated.push(buildNode(nodes[i].id, ringsToContours(rest), styleOf(nodes[i], baked[i]), "evenodd"));
  }
  return { updated, removedIds };
}

/**
 * Shape Builder drag (⇧M): fuse every face the stroke passes through into one shape, styled like the
 * first shape touched. Faces the stroke misses stay with their original nodes. A single-point drag
 * extracts that face. Returns null when nothing is touched.
 */
export function shapeBuilderMerge(
  nodes: readonly PathLikeNode[],
  dragPolylineMm: readonly Point[],
  id?: Id,
): ShapeBuilderResult | null {
  if (nodes.length === 0 || dragPolylineMm.length === 0) return null;
  const baked = nodes.map(bake);
  const regions = nodes.map((n, i) => regionOf(n, baked[i]));

  // Sample just inside each span between boundary crossings, so thin faces are never stepped over.
  const samples: Point[] = [dragPolylineMm[0]];
  for (let i = 1; i < dragPolylineMm.length; i++) {
    const a = dragPolylineMm[i - 1];
    const b = dragPolylineMm[i];
    const cuts = [0, 1];
    for (const region of regions) {
      for (const ring of region.rings) {
        for (let k = 0; k < ring.length; k++) {
          const p = ring[k];
          const q = ring[(k + 1) % ring.length];
          for (const hit of intersectSegmentCubic(a, b, p, p, q, q)) cuts.push(hit.s);
        }
      }
    }
    cuts.sort((x, y) => x - y);
    for (let k = 1; k < cuts.length; k++) {
      if (cuts[k] - cuts[k - 1] < 1e-9) continue;
      const s = (cuts[k] + cuts[k - 1]) / 2;
      samples.push([a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s]);
    }
  }

  const faces: Face[] = [];
  const members = new Set<number>();
  for (const p of samples) {
    if (faces.some((f) => windingNumber(p, f.rings) !== 0)) continue;
    const face = faceAt(regions, p);
    if (!face) continue;
    faces.push(face);
    for (const m of face.members) members.add(m);
  }
  if (faces.length === 0) return null;

  const mergedRings = combine(faces.map((f) => ({ rings: f.rings, fillRule: "nonzero" as const })), (inside) => inside.includes(true));
  if (mergedRings.length === 0) return null;
  // Topmost shape under the first touched face
  const lead = faces[0].members[faces[0].members.length - 1];
  const ordered = [...members].sort((a, b) => a - b);
  const merged = buildNode(
    id ?? derivedId(nodes[lead].id, "merged"),
    ringsToContours(mergedRings),
    { ...styleOf(nodes[lead], baked[lead]), name: "Merged Shape", creditIds: mergedCredits(ordered.map((i) => nodes[i])) },
    "evenodd",
  );
  return { merged, ...subtractFrom(nodes, baked, regions, ordered, { rings: mergedRings, fillRule: "nonzero" }) };
}

/** Shape Builder ⌥-click: delete the clicked face from every shape covering it. Null if nothing is there. */
export function shapeBuilderPunch(nodes: readonly PathLikeNode[], clickPointMm: Point): ShapeBuilderResult | null {
  const baked = nodes.map(bake);
  const regions = nodes.map((n, i) => regionOf(n, baked[i]));
  const face = faceAt(regions, clickPointMm);
  if (!face) return null;
  return { merged: null, ...subtractFrom(nodes, baked, regions, face.members, { rings: face.rings, fillRule: "nonzero" }) };
}

// ---- Scissors ----

export type PathSnap = {
  contourIndex: number;
  segmentIndex: number;
  t: number;
  point: Point;
  distMm: number;
  /** Set when the snap lands on an existing anchor. */
  anchorIndex: number | null;
};

/** Below this distance a cut lands on the anchor instead of leaving a sliver segment. */
const ANCHOR_SNAP_MM = 0.02;

function nearestOnContours(contours: readonly Contour[], p: Point): PathSnap | null {
  if (!Number.isFinite(p[0]) || !Number.isFinite(p[1])) return null;
  let best: PathSnap | null = null;
  contours.forEach((c, contourIndex) => {
    const segs = segmentCount(c);
    for (let i = 0; i < segs; i++) {
      const s = segmentAt(c, i);
      const r = nearestPointOnCubic(s[0], s[1], s[2], s[3], p);
      if (!best || r.dist < best.distMm) {
        best = { contourIndex, segmentIndex: i, t: r.t, point: r.point, distMm: r.dist, anchorIndex: null };
      }
    }
  });
  const hit = best as PathSnap | null;
  if (!hit) return null;
  const c = contours[hit.contourIndex];
  const ends = [hit.segmentIndex, (hit.segmentIndex + 1) % c.anchors.length];
  for (const [k, idx] of ends.entries()) {
    const a = c.anchors[idx];
    if (Math.hypot(a.x - hit.point[0], a.y - hit.point[1]) <= ANCHOR_SNAP_MM) {
      return { ...hit, t: k, point: [a.x, a.y], anchorIndex: idx };
    }
  }
  return hit;
}

/** Nearest point on a node's outline, for scissors hover feedback. */
export function nearestPointOnNode(node: PathLikeNode, ptMm: Point): PathSnap | null {
  return nearestOnContours(bake(node).contours, ptMm);
}

const segmentCount = (c: Contour) => (c.closed && c.anchors.length >= 2 ? c.anchors.length : c.anchors.length - 1);

function segmentAt(c: Contour, i: number): [Point, Point, Point, Point] {
  const a = c.anchors[i];
  const b = c.anchors[(i + 1) % c.anchors.length];
  return [[a.x, a.y], [a.outX ?? a.x, a.outY ?? a.y], [b.inX ?? b.x, b.inY ?? b.y], [b.x, b.y]];
}

/** Contour with an anchor guaranteed at (segment, t), and that anchor's index. Exact de Casteljau split. */
function withAnchorAt(c: Contour, snap: PathSnap): { contour: Contour; index: number } {
  if (snap.anchorIndex !== null) return { contour: c, index: snap.anchorIndex };
  const anchors = c.anchors.map((a) => ({ ...a }));
  const i = snap.segmentIndex;
  const next = anchors[(i + 1) % anchors.length];
  const [p0, c1, c2, p3] = segmentAt(c, i);
  const straight = p0[0] === c1[0] && p0[1] === c1[1] && p3[0] === c2[0] && p3[1] === c2[1];
  const { left, right, point } = splitCubicAt(p0, c1, c2, p3, snap.t);
  if (straight) {
    anchors.splice(i + 1, 0, { x: snap.point[0], y: snap.point[1], smooth: false });
  } else {
    [anchors[i].outX, anchors[i].outY] = left[1];
    [next.inX, next.inY] = right[2];
    anchors.splice(i + 1, 0, {
      x: point[0], y: point[1], inX: left[2][0], inY: left[2][1], outX: right[1][0], outY: right[1][1], smooth: true,
    });
  }
  return { contour: { anchors, closed: c.closed }, index: i + 1 };
}

function withoutHandle(a: PathAnchor, side: "in" | "out"): PathAnchor {
  const out: PathAnchor = { ...a, smooth: false };
  if (side === "in") {
    delete out.inX;
    delete out.inY;
  } else {
    delete out.outX;
    delete out.outY;
  }
  return out;
}

/**
 * Scissors (C): cut the path where it passes closest to `ptMm`. A closed contour opens there; an open
 * path becomes two nodes. The first result keeps the original id. An empty array means there was
 * nothing to cut (the click landed on the end of an open path).
 */
export function scissorsSplitAtPoint(
  node: PathLikeNode,
  ptMm: Point,
  nextId: (i: number) => string = (i) => derivedId(node.id, `cut${i + 1}`),
): VectorPathNode[] {
  const baked = bake(node);
  const snap = nearestOnContours(baked.contours, ptMm);
  if (!snap) return [];
  const style = styleOf(node, baked);
  const { contour, index } = withAnchorAt(baked.contours[snap.contourIndex], snap);
  const { anchors } = contour;
  const replaceWith = (c: Contour) => baked.contours.map((x, i) => (i === snap.contourIndex ? c : x));

  if (contour.closed) {
    const ring = [...anchors.slice(index), ...anchors.slice(0, index)];
    const opened = [withoutHandle(ring[0], "in"), ...ring.slice(1), withoutHandle(ring[0], "out")];
    return [buildNode(node.id, replaceWith({ anchors: opened, closed: false }), style)];
  }
  if (index === 0 || index === anchors.length - 1) return [];
  const head = { anchors: [...anchors.slice(0, index), withoutHandle(anchors[index], "out")], closed: false };
  const tail = { anchors: [withoutHandle(anchors[index], "in"), ...anchors.slice(index + 1)], closed: false };
  // Each end marker stays with the end it was drawn on; the cut itself gets none.
  const markersHere = snap.contourIndex === 0;
  return [
    buildNode(node.id, replaceWith(head), markersHere ? { ...style, markerEnd: undefined } : style),
    buildNode(nextId(0), [tail], { ...style, name: `${node.name} 2`, markerStart: undefined, markerEnd: markersHere ? style.markerEnd : undefined }),
  ];
}

// ---- Knife ----

/** Drop the loops from a self-crossing polyline so cuts never cross each other. */
function withoutLoops(line: readonly Point[]): Point[] {
  const out: Point[] = [];
  const push = (p: Point) => {
    const prev = out[out.length - 1];
    if (!prev || Math.hypot(p[0] - prev[0], p[1] - prev[1]) >= 1e-6) out.push([p[0], p[1]]);
  };
  for (const p of line) {
    for (let i = 0; i + 2 < out.length; i++) {
      const [hit] = intersectSegmentCubic(out[out.length - 1], p, out[i], out[i], out[i + 1], out[i + 1]);
      if (!hit) continue;
      out.length = i + 1;
      push(hit.point);
      break;
    }
    push(p);
  }
  return out;
}

/** Lengthen both ends slightly so a cut drawn corner to corner still crosses the outline. */
function overshoot(line: readonly Point[], byMm: number): Point[] {
  const out = line.map((p): Point => [p[0], p[1]]);
  const push = (end: number, from: number) => {
    const a = line[from], b = line[end];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    out[end] = [b[0] + ((b[0] - a[0]) / len) * byMm, b[1] + ((b[1] - a[1]) / len) * byMm];
  };
  push(0, 1);
  push(line.length - 1, line.length - 2);
  return out;
}

/**
 * Contours oriented with the filled side on their left (positive area for outer boundaries, negative
 * for holes). Curves are kept; paths that cross themselves are first resolved to simple polygons.
 */
function orientedBoundary(contours: readonly Contour[], fillRule: FillRule): Contour[] {
  const rings = contours.map(ringOf);
  const region: PolygonRegion = { rings, fillRule };
  const resolved = combine([region], ([a]) => a);
  const total = (rs: readonly Point[][]) => rs.reduce((s, r) => s + Math.abs(polygonSignedArea(r)), 0);
  const simple = resolved.length === rings.length && Math.abs(total(resolved) - total(rings)) <= 1e-3 * Math.max(1, total(rings));
  if (!simple) return ringsToContours(resolved);
  return contours.map((c, i) => {
    // Winding just inside this contour: its own turn plus every other contour around it.
    const positive = polygonSignedArea(rings[i]) > 0;
    const w = (positive ? 1 : -1) + windingNumber(rings[i][0], rings.filter((_, k) => k !== i));
    const filledInside = fillRule === "evenodd" ? w % 2 !== 0 : w !== 0;
    return positive === filledInside ? c : reversed(c);
  });
}

function reversed(c: Contour): Contour {
  return {
    closed: c.closed,
    anchors: [...c.anchors].reverse().map((a) => {
      const out: PathAnchor = { x: a.x, y: a.y };
      if (a.outX !== undefined) [out.inX, out.inY] = [a.outX, a.outY];
      if (a.inX !== undefined) [out.outX, out.outY] = [a.inX, a.inY];
      if (a.smooth !== undefined) out.smooth = a.smooth;
      return out;
    }),
  };
}

type CutEdge = { from: number; to: number; anchors: PathAnchor[]; angle: number; used: boolean };

/**
 * Knife: slice a closed path along a line or polyline into closed pieces, keeping curves intact and
 * holes with the piece that contains them. The first piece keeps the original id. An empty array
 * means the cut never passed all the way through the filled area.
 */
export function knifeSlicePath(
  node: PathLikeNode,
  cutPolylineMm: readonly Point[],
  nextId: (i: number) => string = (i) => derivedId(node.id, `slice${i + 1}`),
): VectorPathNode[] {
  if (!canFill(node)) return [];
  const baked = bake(node);
  const rule: FillRule = (node.type === "vector_path" && node.fillRule) || "nonzero";
  const line0 = withoutLoops(cutPolylineMm);
  const closed = baked.contours.filter((c) => c.closed && c.anchors.length >= 2 && ringOf(c).length >= 3);
  if (line0.length < 2 || closed.length === 0) return [];
  const line = overshoot(line0, 0.01);
  const boundary = orientedBoundary(closed, rule);
  const rings = boundary.map(ringOf);
  const region: PolygonRegion = { rings, fillRule: "nonzero" };

  // Every crossing: `along` orders it on the cut, (contour, u = segment + t) places it on the outline
  type Crossing = { along: number; contour: number; u: number; point: Point };
  const crossings: Crossing[] = [];
  boundary.forEach((c, contour) => {
    const n = c.anchors.length;
    for (let i = 0; i < n; i++) {
      const seg = segmentAt(c, i);
      for (let k = 0; k + 1 < line.length; k++) {
        for (const hit of intersectSegmentCubic(line[k], line[k + 1], ...seg)) {
          let u = i + hit.t;
          let point = hit.point;
          // Land on the anchor when the cut passes through one
          const near = Math.round(u);
          const a = c.anchors[near % n];
          if (Math.hypot(a.x - point[0], a.y - point[1]) <= ANCHOR_SNAP_MM) {
            u = near % n;
            point = [a.x, a.y];
          }
          const along = k + hit.s;
          if (!crossings.some((x) => x.contour === contour && Math.abs(x.along - along) < 0.5 && Math.hypot(x.point[0] - point[0], x.point[1] - point[1]) < 1e-4)) {
            crossings.push({ along, contour, u, point });
          }
        }
      }
    }
  });
  crossings.sort((a, b) => a.along - b.along);

  const lineAt = (s: number): Point => {
    const k = Math.min(line.length - 2, Math.floor(s));
    const f = s - k;
    return [line[k][0] + (line[k + 1][0] - line[k][0]) * f, line[k][1] + (line[k + 1][1] - line[k][1]) * f];
  };
  const onOutline = (p: Point) => (nearestOnContours(boundary, p)?.distMm ?? Infinity) < 1e-3;

  // Chords: stretches of the cut between consecutive crossings that run through filled area
  const edges: CutEdge[] = [];
  const vertexOf = new Map<Crossing, number>();
  const vertices: Crossing[] = [];
  const vertex = (x: Crossing): number => {
    let id = vertexOf.get(x);
    if (id === undefined) {
      id = vertices.findIndex((v) => v.contour === x.contour && v.u === x.u);
      if (id < 0) id = vertices.push(x) - 1;
      vertexOf.set(x, id);
    }
    return id;
  };
  const heading = (a: Point, b: Point) => Math.atan2(b[1] - a[1], b[0] - a[0]);
  for (let i = 0; i + 1 < crossings.length; i++) {
    const a = crossings[i];
    const b = crossings[i + 1];
    const via: Point[] = [];
    for (let k = Math.floor(a.along) + 1; k < b.along; k++) via.push(line[k]);
    const stops = [a.along, ...via.map((_, k) => Math.floor(a.along) + 1 + k), b.along];
    // Probe the longest straight stretch; touching the outline without entering is not a cut
    let probe: Point = a.point;
    let longest = -1;
    for (let k = 0; k + 1 < stops.length; k++) {
      const p = lineAt(stops[k]), q = lineAt(stops[k + 1]);
      const len = Math.hypot(q[0] - p[0], q[1] - p[1]);
      if (len > longest) {
        longest = len;
        probe = [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2];
      }
    }
    if (!pointInRegion(probe, region) || onOutline(probe)) continue;
    const from = vertex(a);
    const to = vertex(b);
    if (from === to) continue;
    const pts = [a.point, ...via, b.point];
    const corner = (p: Point): PathAnchor => ({ x: p[0], y: p[1], smooth: false });
    edges.push({ from, to, anchors: pts.map(corner), angle: heading(pts[0], pts[1]), used: false });
    const back = [...pts].reverse();
    edges.push({ from: to, to: from, anchors: back.map(corner), angle: heading(back[0], back[1]), used: false });
  }
  if (edges.length === 0) return [];

  // Outline arcs between the cut vertices, with exact curve subdivision
  const untouched: number[] = [];
  boundary.forEach((c, ci) => {
    const here = vertices.map((v, id) => ({ id, u: v.u, contour: v.contour })).filter((v) => v.contour === ci).sort((a, b) => a.u - b.u);
    if (here.length === 0) {
      untouched.push(ci);
      return;
    }
    here.forEach((v, k) => {
      const w = here[(k + 1) % here.length];
      const anchors = contourArc(c, v.u, w.u);
      const first: Contour = { anchors: anchors.slice(0, 2), closed: false };
      const [p0, c1, c2, p3] = segmentAt(first, 0);
      edges.push({ from: v.id, to: w.id, anchors, angle: heading(p0, evalCubic(p0, c1, c2, p3, 1e-3)), used: false });
    });
  });

  // Walk faces keeping the interior on the left
  const pieces: Contour[] = [];
  const loops: Contour[] = untouched.map((ci) => boundary[ci]);
  for (const start of edges) {
    if (start.used) continue;
    const anchors: PathAnchor[] = [];
    let cur = start;
    for (;;) {
      cur.used = true;
      joinAnchors(anchors, cur.anchors);
      const tail: Contour = { anchors: cur.anchors.slice(-2), closed: false };
      const [p0, c1, c2, p3] = segmentAt(tail, 0);
      const back = heading(p3, evalCubic(p0, c1, c2, p3, 1 - 1e-3));
      let next: CutEdge | null = null;
      let bestTurn = Infinity;
      for (const e of edges) {
        if (e.from !== cur.to || (e.used && e !== start)) continue;
        let turn = back - e.angle;
        while (turn <= 1e-6) turn += 2 * Math.PI;
        while (turn > 2 * Math.PI + 1e-6) turn -= 2 * Math.PI;
        if (turn < bestTurn) {
          bestTurn = turn;
          next = e;
        }
      }
      if (!next || next === start) break;
      cur = next;
    }
    const loop: Contour = { anchors, closed: true };
    foldClosingAnchor(loop);
    loops.push(loop);
  }
  const holes: { contour: Contour; ring: Point[] }[] = [];
  const outerRings: Point[][] = [];
  for (const loop of loops) {
    const ring = ringOf(loop);
    const area = polygonSignedArea(ring);
    if (area > 1e-5) {
      pieces.push(loop);
      outerRings.push(ring);
    } else if (area < -1e-5) {
      holes.push({ contour: loop, ring });
    }
  }
  if (pieces.length < 2) return [];

  const owned: Contour[][] = pieces.map((p) => [p]);
  for (const h of holes) {
    const owner = ownerOf(h.ring, outerRings);
    if (owner >= 0) owned[owner].push(h.contour);
  }
  const style = styleOf(node, baked);
  return owned.map((contours, i) =>
    buildNode(i === 0 ? node.id : nextId(i - 1), contours, i === 0 ? style : { ...style, name: `${node.name} ${i + 1}` }, contours.length > 1 ? "evenodd" : undefined));
}

/** Anchors of the closed contour from position `u0` forward to `u1` (wrapping; a full lap if equal). */
function contourArc(c: Contour, u0: number, u1: number): PathAnchor[] {
  const n = c.anchors.length;
  const end = u1 > u0 ? u1 : u1 + n;
  const out: PathAnchor[] = [];
  for (let i = Math.floor(u0); i < end; i++) {
    const t0 = Math.max(0, u0 - i);
    const t1 = Math.min(1, end - i);
    let seg = segmentAt(c, i % n);
    const curved = seg[0][0] !== seg[1][0] || seg[0][1] !== seg[1][1] || seg[3][0] !== seg[2][0] || seg[3][1] !== seg[2][1];
    if (!curved) {
      const at = (t: number): Point => [seg[0][0] + (seg[3][0] - seg[0][0]) * t, seg[0][1] + (seg[3][1] - seg[0][1]) * t];
      const [a, b] = [at(t0), at(t1)];
      joinAnchors(out, [{ x: a[0], y: a[1], smooth: false }, { x: b[0], y: b[1], smooth: false }]);
      continue;
    }
    if (t1 < 1) seg = splitCubicAt(...seg, t1).left;
    if (t0 > 0) seg = splitCubicAt(...seg, t0 / t1).right;
    const [p0, c1, c2, p3] = seg;
    joinAnchors(out, [
      { x: p0[0], y: p0[1], outX: c1[0], outY: c1[1], smooth: false },
      { x: p3[0], y: p3[1], inX: c2[0], inY: c2[1], smooth: false },
    ]);
  }
  // Interior anchors are the originals: restore their smooth flag
  let k = 1;
  for (let i = Math.floor(u0) + 1; i < end && k < out.length - 1; i++, k++) {
    if (c.anchors[i % n].smooth) out[k].smooth = true;
  }
  return out;
}

/** Append `next`, whose first anchor coincides with the last of `acc`, merging the shared anchor's handles. */
function joinAnchors(acc: PathAnchor[], next: readonly PathAnchor[]): void {
  const last = acc[acc.length - 1];
  if (last) {
    const first = next[0];
    if (first.outX !== undefined && first.outY !== undefined) {
      last.outX = first.outX;
      last.outY = first.outY;
    }
  } else {
    acc.push({ ...next[0] });
  }
  for (let i = 1; i < next.length; i++) acc.push({ ...next[i] });
}
