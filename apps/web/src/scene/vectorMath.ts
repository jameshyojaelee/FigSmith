/**
 * Pure TypeScript Vector Geometry, Freehand Curve Fitting, SVG Path Codec &
 * Pathfinder Boolean Operations Engine for FigSmith Pro Vector AST (`vector_path`).
 *
 * Coordinate system: physical millimeters (mm), +X right, +Y down, clockwise degrees.
 * Zero DOM / browser dependencies — runs identically in Web, Worker, Node & Vitest.
 */

// -----------------------------------------------------------------------------
// Contract Types (1:1 mirror of crates/figsmith-core/src/schema.rs)
// -----------------------------------------------------------------------------

export interface PathAnchor {
  x: number; // mm, relative to node originMm
  y: number; // mm, relative to node originMm
  inX?: number; // incoming cubic handle (mm, relative to originMm)
  inY?: number;
  outX?: number; // outgoing cubic handle (mm, relative to originMm)
  outY?: number;
  smooth?: boolean;
}

export type StrokeMarker = "none" | "arrow" | "tbar" | "circle" | "diamond";
export type PathLineCap = "butt" | "round" | "square";
export type PathLineJoin = "miter" | "round" | "bevel";

export interface VectorPathNodeSpec {
  id: string;
  type: "vector_path";
  name: string;
  originMm: [number, number];
  rotationDeg: number;
  scale: number;
  opacity: number;
  visible: boolean;
  locked: boolean;
  creditIds: string[];
  anchors: PathAnchor[];
  closed: boolean;
  fill: string | null;
  stroke: string | null;
  strokePt: number;
  dash?: number[];
  lineCap?: PathLineCap;
  lineJoin?: PathLineJoin;
  markerStart?: StrokeMarker;
  markerEnd?: StrokeMarker;
  flipX?: boolean;
  flipY?: boolean;
}

export type Vec2 = [number, number];

export interface PathBoundsMm {
  x: number;
  y: number;
  w: number;
  h: number;
}

export type BracketKind = "square" | "curly" | "round" | "angled";
export type BooleanOp = "unite" | "subtract" | "intersect" | "exclude";

export interface PathHitResult {
  hit: boolean;
  kind: "fill" | "stroke" | "none";
  segmentIndex: number;
  t: number;
  distanceMm: number;
  point: Vec2;
}

export interface AnchorHandleHit {
  kind: "anchor" | "inHandle" | "outHandle";
  anchorIndex: number;
  distanceMm: number;
  point: Vec2;
}

export interface SplitCubicResult {
  left: [Vec2, Vec2, Vec2, Vec2];
  right: [Vec2, Vec2, Vec2, Vec2];
  point: Vec2;
}

export interface ParsedSvgPath {
  anchors: PathAnchor[];
  closed: boolean;
}

export interface FitSmoothCubicOptions {
  epsilonMm?: number;
  closed?: boolean;
  tension?: number;
}

export interface BooleanPathOptions {
  flatnessMm?: number;
}

// -----------------------------------------------------------------------------
// Numeric & Cubic Helpers
// -----------------------------------------------------------------------------

/** Standard cubic Bézier circle/quarter-arc approximation constant: 4 * (sqrt(2) - 1) / 3. */
const KAPPA = (4 * (Math.SQRT2 - 1)) / 3;

/** Canonical mm rounding (3 decimal places, normalizing -0 to 0). */
export function roundMm(v: number): number {
  const r = Math.round(v * 1000) / 1000;
  return Object.is(r, -0) || r === 0 ? 0 : r;
}

function dist(a: Vec2, b: Vec2): number {
  return Math.hypot(b[0] - a[0], b[1] - a[1]);
}

function distSq(a: Vec2, b: Vec2): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  return dx * dx + dy * dy;
}

function segmentControls(a: PathAnchor, b: PathAnchor): [Vec2, Vec2, Vec2, Vec2] {
  const p0: Vec2 = [a.x, a.y];
  const c1: Vec2 = [a.outX ?? a.x, a.outY ?? a.y];
  const c2: Vec2 = [b.inX ?? b.x, b.inY ?? b.y];
  const p3: Vec2 = [b.x, b.y];
  return [p0, c1, c2, p3];
}

function isSegmentStraight(p0: Vec2, c1: Vec2, c2: Vec2, p3: Vec2, eps = 1e-7): boolean {
  return distSq(p0, c1) <= eps * eps && distSq(p3, c2) <= eps * eps;
}

/** Evaluate a cubic Bézier curve at parameter `t` in `[0, 1]`. */
export function evalCubic(p0: Vec2, c1: Vec2, c2: Vec2, p3: Vec2, t: number): Vec2 {
  const u = 1 - t;
  const u2 = u * u;
  const t2 = t * t;
  const a = u2 * u;
  const b = 3 * u2 * t;
  const c = 3 * u * t2;
  const d = t2 * t;
  return [
    a * p0[0] + b * c1[0] + c * c2[0] + d * p3[0],
    a * p0[1] + b * c1[1] + c * c2[1] + d * p3[1],
  ];
}

/** Evaluate the first derivative (tangent vector) of a cubic Bézier at `t`. */
export function evalCubicTangent(p0: Vec2, c1: Vec2, c2: Vec2, p3: Vec2, t: number): Vec2 {
  const u = 1 - t;
  const a = 3 * u * u;
  const b = 6 * u * t;
  const c = 3 * t * t;
  return [
    a * (c1[0] - p0[0]) + b * (c2[0] - c1[0]) + c * (p3[0] - c2[0]),
    a * (c1[1] - p0[1]) + b * (c2[1] - c1[1]) + c * (p3[1] - c2[1]),
  ];
}

/** Exact de Casteljau subdivision of a cubic Bézier at parameter `t`. */
export function splitCubicAt(
  p0: Vec2,
  c1: Vec2,
  c2: Vec2,
  p3: Vec2,
  t: number,
): SplitCubicResult {
  const lerp = (a: Vec2, b: Vec2): Vec2 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  const p01 = lerp(p0, c1);
  const p12 = lerp(c1, c2);
  const p23 = lerp(c2, p3);
  const p012 = lerp(p01, p12);
  const p123 = lerp(p12, p23);
  const mid = lerp(p012, p123);
  return {
    left: [p0, p01, p012, mid],
    right: [mid, p123, p23, p3],
    point: mid,
  };
}

/** Sample points along a vector path (curved segments sampled with `stepsPerSegment` steps). */
export function samplePathPoints(
  anchors: readonly PathAnchor[],
  closed: boolean,
  stepsPerSegment = 24,
): Vec2[] {
  const n = anchors.length;
  if (n === 0) return [];
  if (n === 1) return [[anchors[0].x, anchors[0].y]];
  const steps = Math.max(2, Math.floor(stepsPerSegment));
  const segCount = closed ? n : n - 1;
  const pts: Vec2[] = [[anchors[0].x, anchors[0].y]];

  for (let i = 0; i < segCount; i++) {
    const a = anchors[i];
    const b = anchors[(i + 1) % n];
    const [p0, c1, c2, p3] = segmentControls(a, b);
    if (isSegmentStraight(p0, c1, c2, p3)) {
      pts.push(p3);
    } else {
      for (let s = 1; s <= steps; s++) {
        pts.push(evalCubic(p0, c1, c2, p3, s / steps));
      }
    }
  }
  return pts;
}

/** Adaptive flatness subdivision of a single cubic Bézier segment (appends excluding start). */
function flattenCubicAdaptive(
  p0: Vec2,
  c1: Vec2,
  c2: Vec2,
  p3: Vec2,
  flatnessMm: number,
  out: Vec2[],
  depth = 0,
): void {
  if (depth >= 12 || isSegmentStraight(p0, c1, c2, p3, flatnessMm * 0.25)) {
    out.push(p3);
    return;
  }
  // Distance from control points c1, c2 to chord p0->p3 (Wang / Hain flatness criterion)
  const dx = p3[0] - p0[0];
  const dy = p3[1] - p0[1];
  const lenSq = dx * dx + dy * dy;
  let d1: number;
  let d2: number;
  if (lenSq < 1e-12) {
    d1 = dist(p0, c1);
    d2 = dist(p0, c2);
  } else {
    const invLen = 1 / Math.sqrt(lenSq);
    d1 = Math.abs((c1[0] - p0[0]) * dy - (c1[1] - p0[1]) * dx) * invLen;
    d2 = Math.abs((c2[0] - p0[0]) * dy - (c2[1] - p0[1]) * dx) * invLen;
  }
  if (Math.max(d1, d2) <= flatnessMm) {
    out.push(p3);
    return;
  }
  const { left, right } = splitCubicAt(p0, c1, c2, p3, 0.5);
  flattenCubicAdaptive(left[0], left[1], left[2], left[3], flatnessMm, out, depth + 1);
  flattenCubicAdaptive(right[0], right[1], right[2], right[3], flatnessMm, out, depth + 1);
}

/** Exact analytical tight bounding box (mm) of a cubic Bézier path (solving B'(t) = 0 per axis). */
export function pathBoundsMm(anchors: readonly PathAnchor[], closed: boolean): PathBoundsMm {
  const n = anchors.length;
  if (n === 0) return { x: 0, y: 0, w: 0, h: 0 };

  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;

  const include = (x: number, y: number) => {
    if (x < minX) minX = x;
    if (y < minY) minY = y;
    if (x > maxX) maxX = x;
    if (y > maxY) maxY = y;
  };

  for (const a of anchors) include(a.x, a.y);

  const segCount = closed && n >= 2 ? n : Math.max(0, n - 1);
  for (let i = 0; i < segCount; i++) {
    const [p0, c1, c2, p3] = segmentControls(anchors[i], anchors[(i + 1) % n]);
    if (isSegmentStraight(p0, c1, c2, p3)) continue;

    for (let axis = 0; axis < 2; axis++) {
      const qa = -p0[axis] + 3 * c1[axis] - 3 * c2[axis] + p3[axis];
      const qb = 2 * (p0[axis] - 2 * c1[axis] + c2[axis]);
      const qc = c1[axis] - p0[axis];
      const roots: number[] = [];
      if (Math.abs(qa) < 1e-12) {
        if (Math.abs(qb) > 1e-12) roots.push(-qc / qb);
      } else {
        const disc = qb * qb - 4 * qa * qc;
        if (disc >= 0) {
          const s = Math.sqrt(disc);
          roots.push((-qb - s) / (2 * qa), (-qb + s) / (2 * qa));
        }
      }
      for (const t of roots) {
        if (t > 0 && t < 1) {
          const pt = evalCubic(p0, c1, c2, p3, t);
          include(pt[0], pt[1]);
        }
      }
    }
  }

  return {
    x: minX,
    y: minY,
    w: Math.max(0, maxX - minX),
    h: Math.max(0, maxY - minY),
  };
}

/** Find the nearest point on a single cubic Bézier segment to `target` (coarse + golden-section refinement). */
export function nearestPointOnCubic(
  p0: Vec2,
  c1: Vec2,
  c2: Vec2,
  p3: Vec2,
  target: Vec2,
): { t: number; point: Vec2; dist: number } {
  if (isSegmentStraight(p0, c1, c2, p3)) {
    const dx = p3[0] - p0[0];
    const dy = p3[1] - p0[1];
    const lenSq = dx * dx + dy * dy;
    const t =
      lenSq < 1e-12
        ? 0
        : Math.max(0, Math.min(1, ((target[0] - p0[0]) * dx + (target[1] - p0[1]) * dy) / lenSq));
    const point: Vec2 = [p0[0] + dx * t, p0[1] + dy * t];
    return { t, point, dist: dist(point, target) };
  }

  const samples = 32;
  let bestT = 0;
  let bestD2 = Infinity;
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    const p = evalCubic(p0, c1, c2, p3, t);
    const d2 = distSq(p, target);
    if (d2 < bestD2) {
      bestD2 = d2;
      bestT = t;
    }
  }

  // Golden-section search in [bestT - 1/samples, bestT + 1/samples]
  let lo = Math.max(0, bestT - 1 / samples);
  let hi = Math.min(1, bestT + 1 / samples);
  const invPhi = (Math.sqrt(5) - 1) / 2;
  let m1 = hi - invPhi * (hi - lo);
  let m2 = lo + invPhi * (hi - lo);
  let f1 = distSq(evalCubic(p0, c1, c2, p3, m1), target);
  let f2 = distSq(evalCubic(p0, c1, c2, p3, m2), target);
  for (let iter = 0; iter < 24; iter++) {
    if (f1 < f2) {
      hi = m2;
      m2 = m1;
      f2 = f1;
      m1 = hi - invPhi * (hi - lo);
      f1 = distSq(evalCubic(p0, c1, c2, p3, m1), target);
    } else {
      lo = m1;
      m1 = m2;
      f1 = f2;
      m2 = lo + invPhi * (hi - lo);
      f2 = distSq(evalCubic(p0, c1, c2, p3, m2), target);
    }
  }
  const finalT = (lo + hi) * 0.5;
  const finalPt = evalCubic(p0, c1, c2, p3, finalT);
  const finalD2 = distSq(finalPt, target);
  if (finalD2 <= bestD2) {
    return { t: finalT, point: finalPt, dist: Math.sqrt(finalD2) };
  }
  const pt = evalCubic(p0, c1, c2, p3, bestT);
  return { t: bestT, point: pt, dist: Math.sqrt(bestD2) };
}

/** Point-in-polygon ray-casting test (non-zero / even-odd parity for simple rings). */
function pointInPolygon(pt: Vec2, ring: readonly Vec2[]): boolean {
  const n = ring.length;
  if (n < 3) return false;
  let inside = false;
  const [px, py] = pt;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    const crosses = yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi;
    if (crosses) inside = !inside;
  }
  return inside;
}

/** Hit-test a vector path's stroke and (if closed) interior fill. */
export function hitTestPath(
  anchors: readonly PathAnchor[],
  closed: boolean,
  point: Vec2,
  toleranceMm = 1.5,
  checkFill = true,
): PathHitResult {
  const n = anchors.length;
  if (n === 0) {
    return { hit: false, kind: "none", segmentIndex: -1, t: 0, distanceMm: Infinity, point: [0, 0] };
  }
  if (n === 1) {
    const p: Vec2 = [anchors[0].x, anchors[0].y];
    const d = dist(p, point);
    return {
      hit: d <= toleranceMm,
      kind: d <= toleranceMm ? "stroke" : "none",
      segmentIndex: 0,
      t: 0,
      distanceMm: d,
      point: p,
    };
  }

  const segCount = closed ? n : n - 1;
  let bestDist = Infinity;
  let bestSeg = -1;
  let bestT = 0;
  let bestPt: Vec2 = [anchors[0].x, anchors[0].y];

  for (let i = 0; i < segCount; i++) {
    const [p0, c1, c2, p3] = segmentControls(anchors[i], anchors[(i + 1) % n]);
    const res = nearestPointOnCubic(p0, c1, c2, p3, point);
    if (res.dist < bestDist) {
      bestDist = res.dist;
      bestSeg = i;
      bestT = res.t;
      bestPt = res.point;
    }
  }

  if (bestDist <= toleranceMm) {
    return {
      hit: true,
      kind: "stroke",
      segmentIndex: bestSeg,
      t: bestT,
      distanceMm: bestDist,
      point: bestPt,
    };
  }

  if (closed && checkFill) {
    const poly = flattenClosedRing(anchors, 0.1);
    if (pointInPolygon(point, poly)) {
      return {
        hit: true,
        kind: "fill",
        segmentIndex: bestSeg,
        t: bestT,
        distanceMm: bestDist,
        point: bestPt,
      };
    }
  }

  return {
    hit: false,
    kind: "none",
    segmentIndex: bestSeg,
    t: bestT,
    distanceMm: bestDist,
    point: bestPt,
  };
}

/** Hit-test anchor points and their Bézier control handles within `toleranceMm`. */
export function hitTestAnchorsAndHandles(
  anchors: readonly PathAnchor[],
  point: Vec2,
  toleranceMm = 2.0,
  activeAnchorIndices?: readonly number[],
): AnchorHandleHit | null {
  const activeSet = activeAnchorIndices ? new Set(activeAnchorIndices) : null;
  let best: AnchorHandleHit | null = null;

  const consider = (
    kind: AnchorHandleHit["kind"],
    anchorIndex: number,
    candidate: Vec2,
    priorityBonus = 0,
  ) => {
    const d = dist(candidate, point);
    if (d > toleranceMm) return;
    if (!best || d - priorityBonus < best.distanceMm) {
      best = { kind, anchorIndex, distanceMm: d, point: candidate };
    }
  };

  for (let i = 0; i < anchors.length; i++) {
    const a = anchors[i];
    const ap: Vec2 = [a.x, a.y];
    const checkHandles = !activeSet || activeSet.has(i);
    if (checkHandles) {
      if (a.inX !== undefined && a.inY !== undefined) {
        const hp: Vec2 = [a.inX, a.inY];
        if (distSq(ap, hp) > 1e-8) {
          consider("inHandle", i, hp, 0.05);
        }
      }
      if (a.outX !== undefined && a.outY !== undefined) {
        const hp: Vec2 = [a.outX, a.outY];
        if (distSq(ap, hp) > 1e-8) {
          consider("outHandle", i, hp, 0.05);
        }
      }
    }
    consider("anchor", i, ap, 0);
  }
  return best;
}

/** Insert a new anchor on `segmentIndex` at parameter `t`, preserving the exact curve shape. */
export function insertAnchorOnPath(
  anchors: readonly PathAnchor[],
  closed: boolean,
  segmentIndex: number,
  t: number,
): PathAnchor[] {
  const n = anchors.length;
  const segCount = closed ? n : n - 1;
  if (n < 2 || segmentIndex < 0 || segmentIndex >= segCount) {
    return anchors.map((a) => ({ ...a }));
  }
  const clampedT = Math.max(1e-4, Math.min(1 - 1e-4, t));
  const nextIndex = (segmentIndex + 1) % n;
  const a = anchors[segmentIndex];
  const b = anchors[nextIndex];
  const [p0, c1, c2, p3] = segmentControls(a, b);
  const straight = isSegmentStraight(p0, c1, c2, p3);
  const split = splitCubicAt(p0, c1, c2, p3, clampedT);

  const out = anchors.map((pt) => ({ ...pt }));
  const newAnchor: PathAnchor = straight
    ? { x: split.point[0], y: split.point[1], smooth: false }
    : {
        x: split.point[0],
        y: split.point[1],
        inX: split.left[2][0],
        inY: split.left[2][1],
        outX: split.right[1][0],
        outY: split.right[1][1],
        smooth: true,
      };

  if (!straight) {
    out[segmentIndex] = {
      ...out[segmentIndex],
      outX: split.left[1][0],
      outY: split.left[1][1],
    };
    out[nextIndex] = {
      ...out[nextIndex],
      inX: split.right[2][0],
      inY: split.right[2][1],
    };
  }

  out.splice(segmentIndex + 1, 0, newAnchor);
  return out;
}

/** Toggle an anchor between smooth (collinear cubic handles) and sharp corner (no handles). */
export function toggleAnchorSmooth(
  anchors: readonly PathAnchor[],
  index: number,
  closed = false,
): PathAnchor[] {
  const n = anchors.length;
  if (index < 0 || index >= n) return anchors.map((a) => ({ ...a }));
  const out = anchors.map((a) => ({ ...a }));
  const cur = out[index];
  const hasHandles =
    (cur.inX !== undefined && cur.inY !== undefined) ||
    (cur.outX !== undefined && cur.outY !== undefined);

  if (cur.smooth || hasHandles) {
    // Convert to sharp corner
    out[index] = { x: cur.x, y: cur.y, smooth: false };
    return out;
  }

  // Convert corner to smooth with Catmull-Rom-style tangent handles
  const prevIdx = index > 0 ? index - 1 : closed ? n - 1 : -1;
  const nextIdx = index < n - 1 ? index + 1 : closed ? 0 : -1;

  if (prevIdx === -1 && nextIdx === -1) {
    out[index] = { ...cur, smooth: true };
    return out;
  }

  const prev = prevIdx >= 0 ? out[prevIdx] : null;
  const next = nextIdx >= 0 ? out[nextIdx] : null;

  let tx = 0;
  let ty = 0;
  if (prev && next) {
    tx = next.x - prev.x;
    ty = next.y - prev.y;
  } else if (next) {
    tx = next.x - cur.x;
    ty = next.y - cur.y;
  } else if (prev) {
    tx = cur.x - prev.x;
    ty = cur.y - prev.y;
  }
  const tLen = Math.hypot(tx, ty);
  if (tLen < 1e-9) {
    out[index] = { ...cur, smooth: true };
    return out;
  }
  const ux = tx / tLen;
  const uy = ty / tLen;

  const updated: PathAnchor = { x: cur.x, y: cur.y, smooth: true };
  if (prev) {
    const dPrev = Math.hypot(cur.x - prev.x, cur.y - prev.y) / 3;
    updated.inX = cur.x - ux * dPrev;
    updated.inY = cur.y - uy * dPrev;
  }
  if (next) {
    const dNext = Math.hypot(next.x - cur.x, next.y - cur.y) / 3;
    updated.outX = cur.x + ux * dNext;
    updated.outY = cur.y + uy * dNext;
  }
  out[index] = updated;
  return out;
}

// -----------------------------------------------------------------------------
// Anchor Transform Helpers (Pure & Immutable)
// -----------------------------------------------------------------------------

function defaultPivot(anchors: readonly PathAnchor[]): Vec2 {
  const b = pathBoundsMm(anchors, true);
  return [b.x + b.w * 0.5, b.y + b.h * 0.5];
}

function mapAnchorPoints(
  anchors: readonly PathAnchor[],
  fn: (x: number, y: number) => Vec2,
): PathAnchor[] {
  return anchors.map((a) => {
    const [x, y] = fn(a.x, a.y);
    const next: PathAnchor = { x, y };
    if (a.inX !== undefined && a.inY !== undefined) {
      const [ix, iy] = fn(a.inX, a.inY);
      next.inX = ix;
      next.inY = iy;
    }
    if (a.outX !== undefined && a.outY !== undefined) {
      const [ox, oy] = fn(a.outX, a.outY);
      next.outX = ox;
      next.outY = oy;
    }
    if (a.smooth !== undefined) next.smooth = a.smooth;
    return next;
  });
}

export function translateAnchors(
  anchors: readonly PathAnchor[],
  dx: number,
  dy: number,
): PathAnchor[] {
  return mapAnchorPoints(anchors, (x, y) => [x + dx, y + dy]);
}

export function scaleAnchors(
  anchors: readonly PathAnchor[],
  sx: number,
  sy: number,
  pivot?: Vec2,
): PathAnchor[] {
  const [px, py] = pivot ?? defaultPivot(anchors);
  return mapAnchorPoints(anchors, (x, y) => [px + (x - px) * sx, py + (y - py) * sy]);
}

export function flipAnchors(
  anchors: readonly PathAnchor[],
  flipX: boolean,
  flipY: boolean,
  pivot?: Vec2,
): PathAnchor[] {
  return scaleAnchors(anchors, flipX ? -1 : 1, flipY ? -1 : 1, pivot);
}

export function rotateAnchors(
  anchors: readonly PathAnchor[],
  angleDeg: number,
  pivot?: Vec2,
): PathAnchor[] {
  const [px, py] = pivot ?? defaultPivot(anchors);
  const rad = (angleDeg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  return mapAnchorPoints(anchors, (x, y) => {
    const rx = x - px;
    const ry = y - py;
    return [px + rx * cos - ry * sin, py + rx * sin + ry * cos];
  });
}

// -----------------------------------------------------------------------------
// Freehand Pencil Smoothing (Douglas-Peucker + Catmull-Rom to Cubic Bézier)
// -----------------------------------------------------------------------------

function perpDistToSegment(p: Vec2, a: Vec2, b: Vec2): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const lenSq = dx * dx + dy * dy;
  if (lenSq < 1e-12) return dist(p, a);
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / lenSq));
  return Math.hypot(p[0] - (a[0] + dx * t), p[1] - (a[1] + dy * t));
}

/** Ramer-Douglas-Peucker polyline simplification (epsilon in mm). */
export function simplifyPolylineDP(points: readonly Vec2[], epsilonMm = 0.4): Vec2[] {
  const n = points.length;
  if (n <= 2 || epsilonMm <= 0) return points.map((p) => [p[0], p[1]]);

  const keep = new Uint8Array(n);
  keep[0] = 1;
  keep[n - 1] = 1;

  const stack: Array<[number, number]> = [[0, n - 1]];
  while (stack.length > 0) {
    const [start, end] = stack.pop()!;
    let maxDist = -1;
    let maxIdx = -1;
    const a = points[start];
    const b = points[end];
    for (let i = start + 1; i < end; i++) {
      const d = perpDistToSegment(points[i], a, b);
      if (d > maxDist) {
        maxDist = d;
        maxIdx = i;
      }
    }
    if (maxDist > epsilonMm && maxIdx !== -1) {
      keep[maxIdx] = 1;
      stack.push([start, maxIdx], [maxIdx, end]);
    }
  }

  const out: Vec2[] = [];
  for (let i = 0; i < n; i++) {
    if (keep[i]) out.push([points[i][0], points[i][1]]);
  }
  return out;
}

/**
 * Simplify a freehand polyline via Douglas-Peucker and fit a C1-smooth
 * Catmull-Rom-to-cubic Bézier path (`PathAnchor[]`).
 */
export function fitSmoothCubicPath(
  points: readonly Vec2[],
  options: FitSmoothCubicOptions = {},
): PathAnchor[] {
  const { epsilonMm = 0.4, closed = false, tension = 0.5 } = options;
  if (points.length === 0) return [];

  // Deduplicate near-identical consecutive samples first
  const deduped: Vec2[] = [[points[0][0], points[0][1]]];
  for (let i = 1; i < points.length; i++) {
    if (dist(points[i], deduped[deduped.length - 1]) > 1e-6) {
      deduped.push([points[i][0], points[i][1]]);
    }
  }
  if (closed && deduped.length > 2 && dist(deduped[0], deduped[deduped.length - 1]) < 1e-6) {
    deduped.pop();
  }
  if (deduped.length === 1) {
    return [{ x: roundMm(deduped[0][0]), y: roundMm(deduped[0][1]), smooth: false }];
  }

  const pts =
    closed && deduped.length >= 3
      ? simplifyClosedRing(deduped, epsilonMm)
      : simplifyPolylineDP(deduped, epsilonMm);

  const n = pts.length;
  if (n < 2) {
    return pts.map(([x, y]) => ({ x: roundMm(x), y: roundMm(y), smooth: false }));
  }
  if (n === 2) {
    return [
      { x: roundMm(pts[0][0]), y: roundMm(pts[0][1]), smooth: false },
      { x: roundMm(pts[1][0]), y: roundMm(pts[1][1]), smooth: false },
    ];
  }

  const anchors: PathAnchor[] = pts.map(([x, y]) => ({
    x: roundMm(x),
    y: roundMm(y),
    smooth: true,
  }));

  // Compute chord-scaled tangents at each anchor (prevents overshoot/loops on uneven chords)
  const factor = Math.max(0, Math.min(1, tension)) * (2 / 3);
  for (let i = 0; i < n; i++) {
    const prevIdx = i > 0 ? i - 1 : closed ? n - 1 : -1;
    const nextIdx = i < n - 1 ? i + 1 : closed ? 0 : -1;
    const cur = pts[i];
    const prev = prevIdx >= 0 ? pts[prevIdx] : null;
    const next = nextIdx >= 0 ? pts[nextIdx] : null;

    let tx = 0;
    let ty = 0;
    if (prev && next) {
      tx = next[0] - prev[0];
      ty = next[1] - prev[1];
    } else if (next) {
      // Natural endpoint tangent: blend toward first interior tangent
      const next2 = n > 2 ? pts[2] : next;
      const tNextX = next2[0] - cur[0];
      const tNextY = next2[1] - cur[1];
      tx = 2 * (next[0] - cur[0]) - 0.5 * tNextX;
      ty = 2 * (next[1] - cur[1]) - 0.5 * tNextY;
    } else if (prev) {
      const prev2 = n > 2 ? pts[n - 3] : prev;
      const tPrevX = cur[0] - prev2[0];
      const tPrevY = cur[1] - prev2[1];
      tx = 2 * (cur[0] - prev[0]) - 0.5 * tPrevX;
      ty = 2 * (cur[1] - prev[1]) - 0.5 * tPrevY;
    }

    const tLen = Math.hypot(tx, ty);
    if (tLen < 1e-9) continue;
    const ux = tx / tLen;
    const uy = ty / tLen;

    if (prev) {
      const hIn = dist(cur, prev) * factor * 0.5;
      anchors[i].inX = roundMm(cur[0] - ux * hIn);
      anchors[i].inY = roundMm(cur[1] - uy * hIn);
    }
    if (next) {
      const hOut = dist(cur, next) * factor * 0.5;
      anchors[i].outX = roundMm(cur[0] + ux * hOut);
      anchors[i].outY = roundMm(cur[1] + uy * hOut);
    }
  }

  return anchors;
}

function simplifyClosedRing(pts: readonly Vec2[], epsilonMm: number): Vec2[] {
  if (pts.length <= 3 || epsilonMm <= 0) return pts.map((p) => [p[0], p[1]]);
  // Split at the two farthest vertices so DP doesn't bias the seam
  let splitIdx = 1;
  let maxD = -1;
  for (let i = 1; i < pts.length; i++) {
    const d = distSq(pts[0], pts[i]);
    if (d > maxD) {
      maxD = d;
      splitIdx = i;
    }
  }
  const half1 = simplifyPolylineDP(pts.slice(0, splitIdx + 1), epsilonMm);
  const half2 = simplifyPolylineDP([...pts.slice(splitIdx), pts[0]], epsilonMm);
  const merged = [...half1.slice(0, -1), ...half2.slice(0, -1)];
  return merged.length >= 3 ? merged : pts.slice(0, 3).map((p) => [p[0], p[1]]);
}

// -----------------------------------------------------------------------------
// Procedural Vector Shape Builders (returning PathAnchor[] in [0, w] x [0, h])
// -----------------------------------------------------------------------------

export function buildRectPath(widthMm: number, heightMm: number): PathAnchor[] {
  const w = Math.max(0, widthMm);
  const h = Math.max(0, heightMm);
  return [
    { x: 0, y: 0, smooth: false },
    { x: roundMm(w), y: 0, smooth: false },
    { x: roundMm(w), y: roundMm(h), smooth: false },
    { x: 0, y: roundMm(h), smooth: false },
  ];
}

export function buildRoundedRectPath(
  widthMm: number,
  heightMm: number,
  radiusMm: number,
): PathAnchor[] {
  const w = Math.max(0, widthMm);
  const h = Math.max(0, heightMm);
  const r = Math.max(0, Math.min(radiusMm, Math.min(w, h) / 2));
  if (r <= 1e-6) return buildRectPath(w, h);
  if (Math.abs(r - w / 2) <= 1e-6 && Math.abs(r - h / 2) <= 1e-6) {
    return buildEllipsePath(w, h);
  }
  const k = r * KAPPA;
  return [
    // Top edge: left-top arc end -> right-top arc start
    { x: roundMm(r), y: 0, inX: roundMm(r - k), inY: 0, smooth: false },
    { x: roundMm(w - r), y: 0, outX: roundMm(w - r + k), outY: 0, smooth: false },
    // Right edge
    { x: roundMm(w), y: roundMm(r), inX: roundMm(w), inY: roundMm(r - k), smooth: false },
    { x: roundMm(w), y: roundMm(h - r), outX: roundMm(w), outY: roundMm(h - r + k), smooth: false },
    // Bottom edge
    { x: roundMm(w - r), y: roundMm(h), inX: roundMm(w - r + k), inY: roundMm(h), smooth: false },
    { x: roundMm(r), y: roundMm(h), outX: roundMm(r - k), outY: roundMm(h), smooth: false },
    // Left edge
    { x: 0, y: roundMm(h - r), inX: 0, inY: roundMm(h - r + k), smooth: false },
    { x: 0, y: roundMm(r), outX: 0, outY: roundMm(r - k), smooth: false },
  ];
}

export function buildEllipsePath(widthMm: number, heightMm: number): PathAnchor[] {
  const w = Math.max(0, widthMm);
  const h = Math.max(0, heightMm);
  const rx = w / 2;
  const ry = h / 2;
  const kx = rx * KAPPA;
  const ky = ry * KAPPA;
  return [
    { x: roundMm(rx), y: 0, inX: roundMm(rx - kx), inY: 0, outX: roundMm(rx + kx), outY: 0, smooth: true },
    { x: roundMm(w), y: roundMm(ry), inX: roundMm(w), inY: roundMm(ry - ky), outX: roundMm(w), outY: roundMm(ry + ky), smooth: true },
    { x: roundMm(rx), y: roundMm(h), inX: roundMm(rx + kx), inY: roundMm(h), outX: roundMm(rx - kx), outY: roundMm(h), smooth: true },
    { x: 0, y: roundMm(ry), inX: 0, inY: roundMm(ry + ky), outX: 0, outY: roundMm(ry - ky), smooth: true },
  ];
}

export function buildPolygonPath(sides: number, widthMm = 20, heightMm = 20): PathAnchor[] {
  const n = Math.max(3, Math.min(64, Math.round(sides)));
  const cx = widthMm / 2;
  const cy = heightMm / 2;
  const rx = widthMm / 2;
  const ry = heightMm / 2;
  const anchors: PathAnchor[] = [];
  for (let i = 0; i < n; i++) {
    const theta = -Math.PI / 2 + (i * 2 * Math.PI) / n;
    anchors.push({
      x: roundMm(cx + rx * Math.cos(theta)),
      y: roundMm(cy + ry * Math.sin(theta)),
      smooth: false,
    });
  }
  return anchors;
}

export function buildStarPath(
  points: number,
  innerRatio = 0.45,
  widthMm = 20,
  heightMm = 20,
): PathAnchor[] {
  const n = Math.max(3, Math.min(64, Math.round(points)));
  const ratio = Math.max(0.05, Math.min(0.95, innerRatio));
  const cx = widthMm / 2;
  const cy = heightMm / 2;
  const rx = widthMm / 2;
  const ry = heightMm / 2;
  const anchors: PathAnchor[] = [];
  const total = n * 2;
  for (let i = 0; i < total; i++) {
    const theta = -Math.PI / 2 + (i * Math.PI) / n;
    const scale = i % 2 === 0 ? 1 : ratio;
    anchors.push({
      x: roundMm(cx + rx * scale * Math.cos(theta)),
      y: roundMm(cy + ry * scale * Math.sin(theta)),
      smooth: false,
    });
  }
  return anchors;
}

/**
 * Scientific annotation bracket spanning `[0, widthMm] x [0, heightMm]` (open path, ticks downward).
 * Ideal for significance bars (`*`, `**`, `ns`) and pathway grouping braces.
 */
export function buildBracketPath(
  kind: BracketKind = "curly",
  widthMm = 20,
  heightMm = 6,
): PathAnchor[] {
  const w = Math.max(1e-3, widthMm);
  const h = Math.max(1e-3, heightMm);
  const midX = w / 2;
  const midY = h / 2;

  switch (kind) {
    case "square":
      return [
        { x: 0, y: roundMm(h), smooth: false },
        { x: 0, y: 0, smooth: false },
        { x: roundMm(w), y: 0, smooth: false },
        { x: roundMm(w), y: roundMm(h), smooth: false },
      ];
    case "angled": {
      const leg = Math.min(w * 0.15, h);
      return [
        { x: 0, y: roundMm(h), smooth: false },
        { x: roundMm(leg), y: 0, smooth: false },
        { x: roundMm(w - leg), y: 0, smooth: false },
        { x: roundMm(w), y: roundMm(h), smooth: false },
      ];
    }
    case "round": {
      const r = Math.min(w * 0.25, h);
      const k = r * KAPPA;
      return [
        { x: 0, y: roundMm(h), outX: 0, outY: roundMm(h - k), smooth: false },
        { x: roundMm(r), y: 0, inX: roundMm(r - k), inY: 0, smooth: false },
        { x: roundMm(w - r), y: 0, outX: roundMm(w - r + k), outY: 0, smooth: false },
        { x: roundMm(w), y: roundMm(h), inX: roundMm(w), inY: roundMm(h - k), smooth: false },
      ];
    }
    case "curly":
    default: {
      const shoulder = Math.min(w * 0.18, h * 0.8);
      return [
        {
          x: 0,
          y: roundMm(h),
          outX: 0,
          outY: roundMm(midY),
          smooth: false,
        },
        {
          x: roundMm(shoulder),
          y: roundMm(midY),
          inX: 0,
          inY: roundMm(midY),
          outX: roundMm(midX - shoulder),
          outY: roundMm(midY),
          smooth: true,
        },
        {
          x: roundMm(midX),
          y: 0,
          inX: roundMm(midX),
          inY: roundMm(midY),
          outX: roundMm(midX),
          outY: roundMm(midY),
          smooth: false,
        },
        {
          x: roundMm(w - shoulder),
          y: roundMm(midY),
          inX: roundMm(midX + shoulder),
          inY: roundMm(midY),
          outX: roundMm(w),
          outY: roundMm(midY),
          smooth: true,
        },
        {
          x: roundMm(w),
          y: roundMm(h),
          inX: roundMm(w),
          inY: roundMm(midY),
          smooth: false,
        },
      ];
    }
  }
}

/** Closed block arrow pointing +X, spanning `[0, widthMm] x [0, heightMm]`. */
export function buildArrowPath(
  widthMm = 24,
  heightMm = 10,
  headLengthMm?: number,
  shaftHeightRatio = 0.42,
): PathAnchor[] {
  const w = Math.max(1e-3, widthMm);
  const h = Math.max(1e-3, heightMm);
  const headLen = Math.max(w * 0.12, Math.min(w * 0.85, headLengthMm ?? Math.min(w * 0.35, h)));
  const shaftRatio = Math.max(0.1, Math.min(0.95, shaftHeightRatio));
  const shaftInset = (h * (1 - shaftRatio)) / 2;
  const neckX = w - headLen;

  return [
    { x: 0, y: roundMm(shaftInset), smooth: false },
    { x: roundMm(neckX), y: roundMm(shaftInset), smooth: false },
    { x: roundMm(neckX), y: 0, smooth: false },
    { x: roundMm(w), y: roundMm(h / 2), smooth: false },
    { x: roundMm(neckX), y: roundMm(h), smooth: false },
    { x: roundMm(neckX), y: roundMm(h - shaftInset), smooth: false },
    { x: 0, y: roundMm(h - shaftInset), smooth: false },
  ];
}

/** Closed annotation callout bubble with rounded box and bottom-left pointer tail. */
export function buildCalloutPath(
  widthMm = 30,
  heightMm = 18,
  radiusMm = 2.5,
  tailWidthMm = 4,
  tailHeightMm = 5,
): PathAnchor[] {
  const w = Math.max(4, widthMm);
  const h = Math.max(4, heightMm);
  const tailH = Math.max(1, Math.min(h * 0.45, tailHeightMm));
  const boxH = h - tailH;
  const r = Math.max(0, Math.min(radiusMm, Math.min(w, boxH) / 2));
  const k = r * KAPPA;
  const tailX0 = Math.max(r + 1, Math.min(w * 0.22, w - r - 2));
  const tailW = Math.max(1, Math.min(tailWidthMm, w - r - tailX0 - 1));
  const tailTipX = Math.max(r * 0.5, tailX0 - tailW * 0.25);

  const anchors: PathAnchor[] = [];
  if (r > 1e-6) {
    anchors.push(
      { x: roundMm(r), y: 0, inX: roundMm(r - k), inY: 0, smooth: false },
      { x: roundMm(w - r), y: 0, outX: roundMm(w - r + k), outY: 0, smooth: false },
      { x: roundMm(w), y: roundMm(r), inX: roundMm(w), inY: roundMm(r - k), smooth: false },
      { x: roundMm(w), y: roundMm(boxH - r), outX: roundMm(w), outY: roundMm(boxH - r + k), smooth: false },
      { x: roundMm(w - r), y: roundMm(boxH), inX: roundMm(w - r + k), inY: roundMm(boxH), smooth: false },
      // Tail
      { x: roundMm(tailX0 + tailW), y: roundMm(boxH), smooth: false },
      { x: roundMm(tailTipX), y: roundMm(h), smooth: false },
      { x: roundMm(tailX0), y: roundMm(boxH), smooth: false },
      // Bottom-left corner
      { x: roundMm(r), y: roundMm(boxH), outX: roundMm(r - k), outY: roundMm(boxH), smooth: false },
      { x: 0, y: roundMm(boxH - r), inX: 0, inY: roundMm(boxH - r + k), smooth: false },
      { x: 0, y: roundMm(r), outX: 0, outY: roundMm(r - k), smooth: false },
    );
  } else {
    anchors.push(
      { x: 0, y: 0, smooth: false },
      { x: roundMm(w), y: 0, smooth: false },
      { x: roundMm(w), y: roundMm(boxH), smooth: false },
      { x: roundMm(tailX0 + tailW), y: roundMm(boxH), smooth: false },
      { x: roundMm(tailTipX), y: roundMm(h), smooth: false },
      { x: roundMm(tailX0), y: roundMm(boxH), smooth: false },
      { x: 0, y: roundMm(boxH), smooth: false },
    );
  }
  return anchors;
}

// -----------------------------------------------------------------------------
// Full SVG Path `d` Parser (M/m, L/l, H/h, V/v, C/c, S/s, Q/q, T/t, A/a, Z/z)
// & Clean Serializer
// -----------------------------------------------------------------------------

interface SvgReader {
  src: string;
  idx: number;
}

function skipWsAndCommas(r: SvgReader): void {
  while (r.idx < r.src.length) {
    const ch = r.src.charCodeAt(r.idx);
    if (ch === 32 || ch === 9 || ch === 10 || ch === 13 || ch === 44) {
      r.idx++;
    } else {
      break;
    }
  }
}

function peekCommand(r: SvgReader): string | null {
  skipWsAndCommas(r);
  if (r.idx >= r.src.length) return null;
  const ch = r.src[r.idx];
  return /[A-Za-z]/.test(ch) ? ch : null;
}

function readNumber(r: SvgReader): number | null {
  skipWsAndCommas(r);
  if (r.idx >= r.src.length) return null;
  const slice = r.src.slice(r.idx);
  const m = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/.exec(slice);
  if (!m) return null;
  r.idx += m[0].length;
  const val = Number(m[0]);
  return Number.isFinite(val) ? val : null;
}

/** SVG spec arc flag grammar allows adjacent `0`/`1` digits with no whitespace, e.g. `a5 5 0 015 5`. */
function readArcFlag(r: SvgReader): number | null {
  skipWsAndCommas(r);
  if (r.idx >= r.src.length) return null;
  const ch = r.src[r.idx];
  if (ch === "0" || ch === "1") {
    r.idx++;
    return ch === "1" ? 1 : 0;
  }
  return null;
}

/**
 * Convert an SVG elliptical arc `(x1, y1) -> (x2, y2)` into 1..4 cubic Bézier segments
 * following W3C SVG 1.1 Implementation Notes F.6.5 & F.6.6.
 */
function arcToCubicSegments(
  x1: number,
  y1: number,
  rxIn: number,
  ryIn: number,
  phiDeg: number,
  largeArcFlag: number,
  sweepFlag: number,
  x2: number,
  y2: number,
): Array<[Vec2, Vec2, Vec2]> {
  if (Math.abs(x1 - x2) < 1e-9 && Math.abs(y1 - y2) < 1e-9) return [];
  let rx = Math.abs(rxIn);
  let ry = Math.abs(ryIn);
  if (rx < 1e-9 || ry < 1e-9) {
    return [[[x1, y1], [x2, y2], [x2, y2]]];
  }

  const phi = (phiDeg * Math.PI) / 180;
  const cosPhi = Math.cos(phi);
  const sinPhi = Math.sin(phi);

  const dx2 = (x1 - x2) / 2;
  const dy2 = (y1 - y2) / 2;
  const x1p = cosPhi * dx2 + sinPhi * dy2;
  const y1p = -sinPhi * dx2 + cosPhi * dy2;

  // F.6.6.2-3: Ensure radii are large enough
  const lambda = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry);
  if (lambda > 1) {
    const s = Math.sqrt(lambda);
    rx *= s;
    ry *= s;
  }

  const rx2 = rx * rx;
  const ry2 = ry * ry;
  const x1p2 = x1p * x1p;
  const y1p2 = y1p * y1p;
  const num = Math.max(0, rx2 * ry2 - rx2 * y1p2 - ry2 * x1p2);
  const den = rx2 * y1p2 + ry2 * x1p2;
  const coef = (largeArcFlag === sweepFlag ? -1 : 1) * (den > 1e-18 ? Math.sqrt(num / den) : 0);

  const cxp = coef * ((rx * y1p) / ry);
  const cyp = coef * (-(ry * x1p) / rx);

  const cx = cosPhi * cxp - sinPhi * cyp + (x1 + x2) / 2;
  const cy = sinPhi * cxp + cosPhi * cyp + (y1 + y2) / 2;

  const vecAngle = (ux: number, uy: number, vx: number, vy: number): number => {
    const dot = ux * vx + uy * vy;
    const len = Math.hypot(ux, uy) * Math.hypot(vx, vy);
    const ratio = len > 1e-18 ? Math.max(-1, Math.min(1, dot / len)) : 1;
    const sign = ux * vy - uy * vx < 0 ? -1 : 1;
    return sign * Math.acos(ratio);
  };

  const ux = (x1p - cxp) / rx;
  const uy = (y1p - cyp) / ry;
  const vx = (-x1p - cxp) / rx;
  const vy = (-y1p - cyp) / ry;

  const theta1 = vecAngle(1, 0, ux, uy);
  let dTheta = vecAngle(ux, uy, vx, vy);
  if (sweepFlag === 0 && dTheta > 0) dTheta -= 2 * Math.PI;
  if (sweepFlag === 1 && dTheta < 0) dTheta += 2 * Math.PI;

  const segs = Math.max(1, Math.ceil(Math.abs(dTheta) / (Math.PI / 2)));
  const delta = dTheta / segs;
  const alpha = (4 / 3) * Math.tan(delta / 4);

  const mapPt = (px: number, py: number): Vec2 => [
    cx + cosPhi * rx * px - sinPhi * ry * py,
    cy + sinPhi * rx * px + cosPhi * ry * py,
  ];

  const out: Array<[Vec2, Vec2, Vec2]> = [];
  for (let i = 0; i < segs; i++) {
    const t1 = theta1 + i * delta;
    const t2 = t1 + delta;
    const cos1 = Math.cos(t1);
    const sin1 = Math.sin(t1);
    const cos2 = Math.cos(t2);
    const sin2 = Math.sin(t2);

    const c1 = mapPt(cos1 - alpha * sin1, sin1 + alpha * cos1);
    const c2 = mapPt(cos2 + alpha * sin2, sin2 - alpha * cos2);
    const end: Vec2 = i === segs - 1 ? [x2, y2] : mapPt(cos2, sin2);
    out.push([c1, c2, end]);
  }
  return out;
}

/** Parse ALL subpaths from an SVG `d` string into `ParsedSvgPath[]`. */
export function parseSvgSubpathsD(d: string): ParsedSvgPath[] {
  const r: SvgReader = { src: d, idx: 0 };
  const subpaths: ParsedSvgPath[] = [];
  let current: PathAnchor[] = [];
  let curX = 0;
  let curY = 0;
  let startX = 0;
  let startY = 0;
  let lastCmd = "";
  let lastCubicC2: Vec2 | null = null;
  let lastQuadC: Vec2 | null = null;

  const flushSubpath = (closed: boolean) => {
    if (current.length === 0) return;
    if (closed && current.length >= 2) {
      const first = current[0];
      const last = current[current.length - 1];
      if (Math.hypot(last.x - first.x, last.y - first.y) < 1e-6) {
        if (last.inX !== undefined && last.inY !== undefined) {
          first.inX = last.inX;
          first.inY = last.inY;
        }
        current.pop();
      }
    }
    if (current.length > 0) {
      subpaths.push({ anchors: current, closed });
    }
    current = [];
  };

  const pushLine = (x: number, y: number) => {
    if (current.length === 0) {
      current.push({ x: curX, y: curY, smooth: false });
    }
    current.push({ x, y, smooth: false });
    curX = x;
    curY = y;
    lastCubicC2 = null;
    lastQuadC = null;
  };

  const pushCubic = (c1x: number, c1y: number, c2x: number, c2y: number, x: number, y: number) => {
    if (current.length === 0) {
      current.push({ x: curX, y: curY, smooth: false });
    }
    const prev = current[current.length - 1];
    prev.outX = c1x;
    prev.outY = c1y;
    // Detect collinearity for smooth flag on prev
    if (prev.inX !== undefined && prev.inY !== undefined) {
      const v1x = prev.x - prev.inX;
      const v1y = prev.y - prev.inY;
      const v2x = c1x - prev.x;
      const v2y = c1y - prev.y;
      const l1 = Math.hypot(v1x, v1y);
      const l2 = Math.hypot(v2x, v2y);
      if (l1 > 1e-6 && l2 > 1e-6) {
        const cross = Math.abs(v1x * v2y - v1y * v2x) / (l1 * l2);
        const dot = (v1x * v2x + v1y * v2y) / (l1 * l2);
        prev.smooth = cross < 0.02 && dot > 0.98;
      }
    }
    current.push({ x, y, inX: c2x, inY: c2y, smooth: false });
    curX = x;
    curY = y;
    lastCubicC2 = [c2x, c2y];
    lastQuadC = null;
  };

  let cmd = "";
  while (true) {
    const nextCmd = peekCommand(r);
    if (nextCmd !== null) {
      cmd = nextCmd;
      r.idx++;
    } else {
      skipWsAndCommas(r);
      if (r.idx >= r.src.length || !cmd) break;
      // Implicit repeat rules: after M -> L, after m -> l
      if (cmd === "M") cmd = "L";
      else if (cmd === "m") cmd = "l";
      else if (cmd === "Z" || cmd === "z") break;
    }

    switch (cmd) {
      case "M":
      case "m": {
        const x = readNumber(r);
        const y = readNumber(r);
        if (x === null || y === null) {
          r.idx = r.src.length;
          break;
        }
        flushSubpath(false);
        const nx = cmd === "m" ? curX + x : x;
        const ny = cmd === "m" ? curY + y : y;
        curX = nx;
        curY = ny;
        startX = nx;
        startY = ny;
        current = [{ x: nx, y: ny, smooth: false }];
        lastCubicC2 = null;
        lastQuadC = null;
        lastCmd = cmd;
        break;
      }
      case "L":
      case "l": {
        const x = readNumber(r);
        const y = readNumber(r);
        if (x === null || y === null) {
          r.idx = r.src.length;
          break;
        }
        pushLine(cmd === "l" ? curX + x : x, cmd === "l" ? curY + y : y);
        lastCmd = cmd;
        break;
      }
      case "H":
      case "h": {
        const x = readNumber(r);
        if (x === null) {
          r.idx = r.src.length;
          break;
        }
        pushLine(cmd === "h" ? curX + x : x, curY);
        lastCmd = cmd;
        break;
      }
      case "V":
      case "v": {
        const y = readNumber(r);
        if (y === null) {
          r.idx = r.src.length;
          break;
        }
        pushLine(curX, cmd === "v" ? curY + y : y);
        lastCmd = cmd;
        break;
      }
      case "C":
      case "c": {
        const x1 = readNumber(r);
        const y1 = readNumber(r);
        const x2 = readNumber(r);
        const y2 = readNumber(r);
        const x = readNumber(r);
        const y = readNumber(r);
        if (x1 === null || y1 === null || x2 === null || y2 === null || x === null || y === null) {
          r.idx = r.src.length;
          break;
        }
        const rel = cmd === "c";
        pushCubic(
          rel ? curX + x1 : x1,
          rel ? curY + y1 : y1,
          rel ? curX + x2 : x2,
          rel ? curY + y2 : y2,
          rel ? curX + x : x,
          rel ? curY + y : y,
        );
        lastCmd = cmd;
        break;
      }
      case "S":
      case "s": {
        const x2 = readNumber(r);
        const y2 = readNumber(r);
        const x = readNumber(r);
        const y = readNumber(r);
        if (x2 === null || y2 === null || x === null || y === null) {
          r.idx = r.src.length;
          break;
        }
        const rel = cmd === "s";
        const prevWasCubic = lastCmd === "C" || lastCmd === "c" || lastCmd === "S" || lastCmd === "s";
        const c1x = prevWasCubic && lastCubicC2 ? 2 * curX - lastCubicC2[0] : curX;
        const c1y = prevWasCubic && lastCubicC2 ? 2 * curY - lastCubicC2[1] : curY;
        pushCubic(
          c1x,
          c1y,
          rel ? curX + x2 : x2,
          rel ? curY + y2 : y2,
          rel ? curX + x : x,
          rel ? curY + y : y,
        );
        lastCmd = cmd;
        break;
      }
      case "Q":
      case "q": {
        const qx = readNumber(r);
        const qy = readNumber(r);
        const x = readNumber(r);
        const y = readNumber(r);
        if (qx === null || qy === null || x === null || y === null) {
          r.idx = r.src.length;
          break;
        }
        const rel = cmd === "q";
        const absQx = rel ? curX + qx : qx;
        const absQy = rel ? curY + qy : qy;
        const absX = rel ? curX + x : x;
        const absY = rel ? curY + y : y;
        // Exact quadratic-to-cubic degree elevation
        const c1x = curX + (2 / 3) * (absQx - curX);
        const c1y = curY + (2 / 3) * (absQy - curY);
        const c2x = absX + (2 / 3) * (absQx - absX);
        const c2y = absY + (2 / 3) * (absQy - absY);
        pushCubic(c1x, c1y, c2x, c2y, absX, absY);
        lastQuadC = [absQx, absQy];
        lastCubicC2 = null;
        lastCmd = cmd;
        break;
      }
      case "T":
      case "t": {
        const x = readNumber(r);
        const y = readNumber(r);
        if (x === null || y === null) {
          r.idx = r.src.length;
          break;
        }
        const rel = cmd === "t";
        const prevWasQuad = lastCmd === "Q" || lastCmd === "q" || lastCmd === "T" || lastCmd === "t";
        const absQx: number = prevWasQuad && lastQuadC ? 2 * curX - lastQuadC[0] : curX;
        const absQy: number = prevWasQuad && lastQuadC ? 2 * curY - lastQuadC[1] : curY;
        const absX = rel ? curX + x : x;
        const absY = rel ? curY + y : y;
        const c1x = curX + (2 / 3) * (absQx - curX);
        const c1y = curY + (2 / 3) * (absQy - curY);
        const c2x = absX + (2 / 3) * (absQx - absX);
        const c2y = absY + (2 / 3) * (absQy - absY);
        pushCubic(c1x, c1y, c2x, c2y, absX, absY);
        lastQuadC = [absQx, absQy];
        lastCubicC2 = null;
        lastCmd = cmd;
        break;
      }
      case "A":
      case "a": {
        const rx = readNumber(r);
        const ry = readNumber(r);
        const rot = readNumber(r);
        const largeArc = readArcFlag(r);
        const sweep = readArcFlag(r);
        const x = readNumber(r);
        const y = readNumber(r);
        if (
          rx === null ||
          ry === null ||
          rot === null ||
          largeArc === null ||
          sweep === null ||
          x === null ||
          y === null
        ) {
          r.idx = r.src.length;
          break;
        }
        const rel = cmd === "a";
        const absX = rel ? curX + x : x;
        const absY = rel ? curY + y : y;
        const cubics = arcToCubicSegments(curX, curY, rx, ry, rot, largeArc, sweep, absX, absY);
        for (const [c1, c2, end] of cubics) {
          pushCubic(c1[0], c1[1], c2[0], c2[1], end[0], end[1]);
        }
        lastCubicC2 = null;
        lastQuadC = null;
        lastCmd = cmd;
        break;
      }
      case "Z":
      case "z": {
        flushSubpath(true);
        curX = startX;
        curY = startY;
        lastCubicC2 = null;
        lastQuadC = null;
        lastCmd = cmd;
        break;
      }
      default:
        // Unknown command: abort gracefully
        r.idx = r.src.length;
        break;
    }
  }

  flushSubpath(false);
  return subpaths;
}

/** Parse an SVG `d` string into a single `ParsedSvgPath` (`anchors` + `closed`). */
export function parseSvgPathD(d: string): ParsedSvgPath {
  const subs = parseSvgSubpathsD(d);
  return subs[0] ?? { anchors: [], closed: false };
}

function fmtNum(v: number, precision: number): string {
  const m = Math.pow(10, precision);
  let r = Math.round(v * m) / m;
  if (Object.is(r, -0) || r === 0) r = 0;
  return Number.isInteger(r) ? String(r) : r.toFixed(precision).replace(/\.?0+$/, "");
}

/** Serialize `PathAnchor[]` + `closed` into a clean, Illustrator-ready SVG `d` path string. */
export function anchorsToSvgPathD(
  anchors: readonly PathAnchor[],
  closed: boolean,
  precision = 3,
): string {
  const n = anchors.length;
  if (n === 0) return "";
  const f = (v: number) => fmtNum(v, precision);
  const parts: string[] = [`M ${f(anchors[0].x)} ${f(anchors[0].y)}`];

  const emitSegment = (a: PathAnchor, b: PathAnchor) => {
    const [p0, c1, c2, p3] = segmentControls(a, b);
    if (isSegmentStraight(p0, c1, c2, p3, 1e-6)) {
      parts.push(`L ${f(p3[0])} ${f(p3[1])}`);
    } else {
      parts.push(
        `C ${f(c1[0])} ${f(c1[1])} ${f(c2[0])} ${f(c2[1])} ${f(p3[0])} ${f(p3[1])}`,
      );
    }
  };

  for (let i = 0; i < n - 1; i++) {
    emitSegment(anchors[i], anchors[i + 1]);
  }

  if (closed && n >= 2) {
    const last = anchors[n - 1];
    const first = anchors[0];
    const [p0, c1, c2, p3] = segmentControls(last, first);
    if (!isSegmentStraight(p0, c1, c2, p3, 1e-6)) {
      parts.push(
        `C ${f(c1[0])} ${f(c1[1])} ${f(c2[0])} ${f(c2[1])} ${f(p3[0])} ${f(p3[1])}`,
      );
    }
    parts.push("Z");
  }

  return parts.join(" ");
}

// -----------------------------------------------------------------------------
// Pathfinder Boolean Operations (Exact Planar Arrangement Face Extraction)
// -----------------------------------------------------------------------------

/** Signed area of a simple polygon ring (mm²). Positive = CCW in math coords, CW in Y-down screen coords. */
export function polygonSignedArea(ring: readonly Vec2[]): number {
  const n = ring.length;
  if (n < 3) return 0;
  let sum = 0;
  for (let i = 0; i < n; i++) {
    const [x0, y0] = ring[i];
    const [x1, y1] = ring[(i + 1) % n];
    sum += x0 * y1 - x1 * y0;
  }
  return sum * 0.5;
}

/** Adaptively flatten a closed cubic Bézier path into a simple polygon vertex ring (no duplicate end vertex). */
function flattenClosedRing(anchors: readonly PathAnchor[], flatnessMm: number): Vec2[] {
  const n = anchors.length;
  if (n < 2) return [];
  const raw: Vec2[] = [[anchors[0].x, anchors[0].y]];
  for (let i = 0; i < n; i++) {
    const [p0, c1, c2, p3] = segmentControls(anchors[i], anchors[(i + 1) % n]);
    flattenCubicAdaptive(p0, c1, c2, p3, flatnessMm, raw);
  }
  // Remove closing duplicate & near-duplicate consecutive vertices
  const ring: Vec2[] = [];
  for (const p of raw) {
    if (ring.length === 0 || dist(p, ring[ring.length - 1]) > 1e-6) {
      ring.push(p);
    }
  }
  while (ring.length > 1 && dist(ring[0], ring[ring.length - 1]) <= 1e-6) {
    ring.pop();
  }
  return ring;
}

interface Seg2 {
  a: Vec2;
  b: Vec2;
}

function ringToSegments(ring: readonly Vec2[]): Seg2[] {
  const segs: Seg2[] = [];
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i];
    const b = ring[(i + 1) % ring.length];
    if (distSq(a, b) > 1e-14) segs.push({ a, b });
  }
  return segs;
}

function pointToSegmentDist(p: Vec2, a: Vec2, b: Vec2): number {
  return perpDistToSegment(p, a, b);
}

/**
 * Compute all split parameters `t in (0, 1)` on segment `s1` caused by segment `s2`
 * (proper crossings, T-junctions, and collinear overlap endpoints).
 */
function segmentSplitParams(s1: Seg2, s2: Seg2, eps = 1e-8): number[] {
  const rx = s1.b[0] - s1.a[0];
  const ry = s1.b[1] - s1.a[1];
  const sx = s2.b[0] - s2.a[0];
  const sy = s2.b[1] - s2.a[1];
  const rLenSq = rx * rx + ry * ry;
  if (rLenSq < 1e-16) return [];

  const qpx = s2.a[0] - s1.a[0];
  const qpy = s2.a[1] - s1.a[1];
  const rxs = rx * sy - ry * sx;
  const qpxr = qpx * ry - qpy * rx;
  const rLen = Math.sqrt(rLenSq);
  const sLen = Math.hypot(sx, sy);

  const out: number[] = [];

  if (Math.abs(rxs) <= eps * rLen * sLen) {
    // Parallel; check if collinear
    if (Math.abs(qpxr) <= eps * rLen) {
      const t0 = ((s2.a[0] - s1.a[0]) * rx + (s2.a[1] - s1.a[1]) * ry) / rLenSq;
      const t1 = ((s2.b[0] - s1.a[0]) * rx + (s2.b[1] - s1.a[1]) * ry) / rLenSq;
      if (t0 > eps && t0 < 1 - eps) out.push(t0);
      if (t1 > eps && t1 < 1 - eps) out.push(t1);
    }
    return out;
  }

  const t = (qpx * sy - qpy * sx) / rxs;
  const u = qpxr / rxs;
  if (t > eps && t < 1 - eps && u >= -eps && u <= 1 + eps) {
    out.push(t);
  }
  return out;
}

function quantKey(p: Vec2): string {
  const qx = Math.round(p[0] * 1e5);
  const qy = Math.round(p[1] * 1e5);
  return `${qx === 0 ? 0 : qx},${qy === 0 ? 0 : qy}`;
}

function evalBoolOp(inA: boolean, inB: boolean, op: BooleanOp): boolean {
  switch (op) {
    case "unite":
      return inA || inB;
    case "intersect":
      return inA && inB;
    case "subtract":
      return inA && !inB;
    case "exclude":
      return inA !== inB;
  }
}

function isNearAnySegment(p: Vec2, segs: readonly Seg2[], eps: number): boolean {
  for (const s of segs) {
    if (pointToSegmentDist(p, s.a, s.b) < eps) return true;
  }
  return false;
}

function cleanupCollinear(ring: readonly Vec2[]): Vec2[] {
  let pts = ring.slice();
  let changed = true;
  while (changed && pts.length >= 3) {
    changed = false;
    const next: Vec2[] = [];
    const n = pts.length;
    for (let i = 0; i < n; i++) {
      const prev = pts[(i - 1 + n) % n];
      const cur = pts[i];
      const nxt = pts[(i + 1) % n];
      const v1x = cur[0] - prev[0];
      const v1y = cur[1] - prev[1];
      const v2x = nxt[0] - cur[0];
      const v2y = nxt[1] - cur[1];
      const l1 = Math.hypot(v1x, v1y);
      const l2 = Math.hypot(v2x, v2y);
      if (l1 < 1e-6 || l2 < 1e-6) {
        changed = true;
        continue;
      }
      const cross = Math.abs(v1x * v2y - v1y * v2x) / (l1 * l2);
      const dot = (v1x * v2x + v1y * v2y) / (l1 * l2);
      if (cross < 1e-5 && dot > 0) {
        changed = true;
        continue;
      }
      next.push(cur);
    }
    pts = next;
  }
  return pts;
}

/**
 * Robust Pathfinder Boolean Operation returning ALL resulting closed contours (`PathAnchor[][]`),
 * sorted by descending enclosed area (mm²).
 */
export function booleanPathsMulti(
  a: readonly PathAnchor[],
  b: readonly PathAnchor[],
  op: BooleanOp,
  options: BooleanPathOptions = {},
): PathAnchor[][] {
  const flatnessMm = options.flatnessMm ?? 0.015;
  const ringA = flattenClosedRing(a, flatnessMm);
  const ringB = flattenClosedRing(b, flatnessMm);

  const areaA = Math.abs(polygonSignedArea(ringA));
  const areaB = Math.abs(polygonSignedArea(ringB));
  if (areaA < 1e-7 && areaB < 1e-7) return [];
  if (areaA < 1e-7) {
    if (op === "unite" || op === "exclude") {
      return [ringToAnchors(ringB)];
    }
    return [];
  }
  if (areaB < 1e-7) {
    if (op === "unite" || op === "subtract" || op === "exclude") {
      return [ringToAnchors(ringA)];
    }
    return [];
  }

  // Ensure consistent orientation (positive signed area)
  const polyA = polygonSignedArea(ringA) < 0 ? [...ringA].reverse() : ringA;
  const polyB = polygonSignedArea(ringB) < 0 ? [...ringB].reverse() : ringB;

  const segsA = ringToSegments(polyA);
  const segsB = ringToSegments(polyB);
  const allSegs = [...segsA, ...segsB];

  // Step 1: Split every segment at all intersections / overlap endpoints with all other segments
  const atomicEdges: Array<{ a: Vec2; b: Vec2 }> = [];
  const seenUndirected = new Set<string>();

  for (let i = 0; i < allSegs.length; i++) {
    const s = allSegs[i];
    const params: number[] = [0, 1];
    for (let j = 0; j < allSegs.length; j++) {
      if (i === j) continue;
      const splits = segmentSplitParams(s, allSegs[j]);
      for (const t of splits) params.push(t);
    }
    params.sort((x, y) => x - y);

    // Deduplicate sorted params
    const uniq: number[] = [params[0]];
    for (let k = 1; k < params.length; k++) {
      if (params[k] - uniq[uniq.length - 1] > 1e-7) {
        uniq.push(params[k]);
      }
    }

    for (let k = 0; k < uniq.length - 1; k++) {
      const t0 = uniq[k];
      const t1 = uniq[k + 1];
      const p0: Vec2 = [
        s.a[0] + (s.b[0] - s.a[0]) * t0,
        s.a[1] + (s.b[1] - s.a[1]) * t0,
      ];
      const p1: Vec2 = [
        s.a[0] + (s.b[0] - s.a[0]) * t1,
        s.a[1] + (s.b[1] - s.a[1]) * t1,
      ];
      if (dist(p0, p1) < 1e-6) continue;
      const k0 = quantKey(p0);
      const k1 = quantKey(p1);
      if (k0 === k1) continue;
      const uKey = k0 < k1 ? `${k0}|${k1}` : `${k1}|${k0}`;
      if (seenUndirected.has(uKey)) continue;
      seenUndirected.add(uKey);
      atomicEdges.push({ a: p0, b: p1 });
    }
  }

  // Step 2: Classify left/right sides of every atomic edge against the boolean predicate
  interface HalfEdge {
    from: Vec2;
    to: Vec2;
    fromKey: string;
    toKey: string;
    angle: number;
    used: boolean;
  }

  const boundaryEdges: HalfEdge[] = [];
  for (const e of atomicEdges) {
    const dx = e.b[0] - e.a[0];
    const dy = e.b[1] - e.a[1];
    const len = Math.hypot(dx, dy);
    if (len < 1e-7) continue;
    // Left normal in standard coords (or +90 deg rotation): (-dy/len, dx/len)
    // Wait: for a CCW polygon in (x, y) where signedArea = 0.5 * sum(x0*y1 - x1*y0) > 0,
    // interior lies to the LEFT of directed edge a->b, i.e. along (-dy/len, +dx/len).
    const nx = -dy / len;
    const ny = dx / len;
    const mx = (e.a[0] + e.b[0]) * 0.5;
    const my = (e.a[1] + e.b[1]) * 0.5;

    let eps = Math.max(1e-7, Math.min(1e-4, len * 0.02));
    for (let attempt = 0; attempt < 5; attempt++) {
      const lp: Vec2 = [mx + nx * eps, my + ny * eps];
      const rp: Vec2 = [mx - nx * eps, my - ny * eps];
      if (!isNearAnySegment(lp, allSegs, eps * 0.25) && !isNearAnySegment(rp, allSegs, eps * 0.25)) {
        break;
      }
      eps *= 0.25;
    }

    const leftPt: Vec2 = [mx + nx * eps, my + ny * eps];
    const rightPt: Vec2 = [mx - nx * eps, my - ny * eps];

    const resL = evalBoolOp(pointInPolygon(leftPt, polyA), pointInPolygon(leftPt, polyB), op);
    const resR = evalBoolOp(pointInPolygon(rightPt, polyA), pointInPolygon(rightPt, polyB), op);

    if (resL === resR) continue;
    const from = resL ? e.a : e.b;
    const to = resL ? e.b : e.a;
    boundaryEdges.push({
      from,
      to,
      fromKey: quantKey(from),
      toKey: quantKey(to),
      angle: Math.atan2(to[1] - from[1], to[0] - from[0]),
      used: false,
    });
  }

  // Step 3: Walk closed loops from directed boundary half-edges
  const outgoing = new Map<string, HalfEdge[]>();
  for (const he of boundaryEdges) {
    const list = outgoing.get(he.fromKey);
    if (list) list.push(he);
    else outgoing.set(he.fromKey, [he]);
  }

  const rings: Vec2[][] = [];
  for (const startEdge of boundaryEdges) {
    if (startEdge.used) continue;
    const loop: Vec2[] = [];
    let cur: HalfEdge | null = startEdge;
    let guard = 0;
    const maxSteps = boundaryEdges.length + 4;

    while (cur && !cur.used && guard++ < maxSteps) {
      cur.used = true;
      loop.push(cur.from);
      if (cur.toKey === startEdge.fromKey) {
        break;
      }
      const candidates: HalfEdge[] = (outgoing.get(cur.toKey) ?? []).filter((e) => !e.used);
      if (candidates.length === 0) {
        cur = null;
        break;
      }
      if (candidates.length === 1) {
        cur = candidates[0];
      } else {
        // Interior lies to the LEFT of every boundary half-edge; hugging the left interior
        // at a pinch vertex means choosing the smallest clockwise angle from `backAngle`.
        const backAngle = Math.atan2(cur.from[1] - cur.to[1], cur.from[0] - cur.to[0]);
        let bestCand = candidates[0];
        let bestTurn = Infinity;
        for (const cand of candidates) {
          let turn = backAngle - cand.angle;
          while (turn <= 0) turn += 2 * Math.PI;
          while (turn > 2 * Math.PI) turn -= 2 * Math.PI;
          if (turn < bestTurn) {
            bestTurn = turn;
            bestCand = cand;
          }
        }
        cur = bestCand;
      }
    }

    const cleaned = cleanupCollinear(loop);
    if (cleaned.length >= 3 && Math.abs(polygonSignedArea(cleaned)) > 1e-5) {
      rings.push(cleaned);
    }
  }

  rings.sort((r1, r2) => Math.abs(polygonSignedArea(r2)) - Math.abs(polygonSignedArea(r1)));
  return rings.map(ringToAnchors);
}

function ringToAnchors(ring: readonly Vec2[]): PathAnchor[] {
  return ring.map(([x, y]) => ({
    x: roundMm(x),
    y: roundMm(y),
    smooth: false,
  }));
}

/**
 * Pathfinder Boolean Operation (`"unite" | "subtract" | "intersect" | "exclude"`) on two
 * closed vector paths, returning the primary resulting closed path (`PathAnchor[]`).
 * Use {@link booleanPathsMulti} when you need every disjoint contour (e.g., XOR / split shapes).
 */
export function booleanPaths(
  a: readonly PathAnchor[],
  b: readonly PathAnchor[],
  op: BooleanOp,
  options: BooleanPathOptions = {},
): PathAnchor[] {
  const contours = booleanPathsMulti(a, b, op, options);
  return contours[0] ?? [];
}
