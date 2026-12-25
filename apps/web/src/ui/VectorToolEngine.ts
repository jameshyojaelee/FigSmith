// Illustrator-grade interactive vector tool state machine & pointer/keyboard controller.
// Pure, framework-agnostic TypeScript module matching PRO_EXPANSION_CONTRACT.md.
import { nearestPointOnNode, type PathLikeNode } from "../scene/compoundOps";
import { apply, IDENTITY, invert, localFlipMatrix, poseMatrix, type Mat } from "../scene/geometry";
import type { Box, Pose } from "../scene/types";

export type Point2D = [number, number];

export interface PathAnchor {
  x: number; // mm, relative to node originMm (or world mm while actively drawing)
  y: number; // mm, relative to node originMm (or world mm while actively drawing)
  inX?: number; // incoming cubic handle (mm)
  inY?: number;
  outX?: number; // outgoing cubic handle (mm)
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

export type ShapeDrawKind = "polygon" | "star" | "rounded_rect" | "bracket" | "callout";

export type VectorToolId =
  | "pen"
  | "pencil"
  | "direct_select"
  | "eyedropper"
  | "shape_polygon"
  | "shape_star"
  | "shape_rounded_rect"
  | "shape_bracket"
  | "shape_callout"
  | "scissors"
  | "knife"
  | "shape_builder"
  | "free_transform";

export interface PointerModifiers {
  shift?: boolean;
  alt?: boolean;
  meta?: boolean;
  ctrl?: boolean;
  /** Click count from PointerEvent.detail (2 = double-click). */
  detail?: number;
}

export interface CubicSegmentPreview {
  p0: Point2D;
  c1: Point2D;
  c2: Point2D;
  p3: Point2D;
}

export interface HandlePreview {
  anchorIndex: number;
  anchor: Point2D;
  inHandle: Point2D | null;
  outHandle: Point2D | null;
  smooth: boolean;
}

export interface PenPreviewGeometry {
  active: boolean;
  anchors: PathAnchor[];
  segments: CubicSegmentPreview[];
  rubberBand: CubicSegmentPreview | null;
  handles: HandlePreview[];
  hoverCloseFirst: boolean;
  cursorMm: Point2D | null;
}

export interface PencilPreviewGeometry {
  active: boolean;
  points: Point2D[];
  smoothing: number;
}

export interface ShapeDrawPreviewGeometry {
  active: boolean;
  kind: ShapeDrawKind;
  box: { x: number; y: number; w: number; h: number };
  sides: number;
  innerRadiusRatio: number;
  cornerRadiusMm: number;
  anchors: PathAnchor[];
  closed: boolean;
}

/** Where the scissors would cut if clicked now. */
export interface ScissorsHoverPreview {
  nodeId: string;
  point: Point2D;
  /** The cut lands on an existing anchor. */
  atAnchor: boolean;
}

export interface KnifePreviewGeometry {
  active: boolean;
  points: Point2D[];
  /** Alt held: the cut is one straight line. */
  straight: boolean;
}

export interface ShapeBuilderPreviewGeometry {
  active: boolean;
  mode: "merge" | "punch";
  points: Point2D[];
}

export type FreeTransformHandle = "nw" | "n" | "ne" | "e" | "se" | "s" | "sw" | "w";
export type FreeTransformMode = "move" | "scale" | "skew" | "rotate";

/** Path target for Scissors with optional parent world matrix (`IDENTITY` for top-level nodes). */
export type ScissorsCutTarget = PathLikeNode & { parentMatrix?: Mat };

/** Node and local box (scene/geometry.ts `localBox`) for Free Transform. */
export interface FreeTransformTarget extends Pose {
  id: string;
  locked?: boolean;
  localBox: Box;
  /** Parent group/panel world matrix (`IDENTITY` for top-level nodes). */
  parentMatrix?: Mat;
}

/** Validator-safe pose fields to spread onto the node. */
export type PosePatch = Pick<Pose, "originMm" | "rotationDeg"> &
  Required<Pick<Pose, "scaleX" | "scaleY">> &
  Partial<Pick<Pose, "skewXDeg" | "skewYDeg">>;

export interface FreeTransformPreviewGeometry {
  active: boolean;
  nodeId: string;
  mode: FreeTransformMode | null;
  handle: FreeTransformHandle | null;
  handles: Array<{ id: FreeTransformHandle; point: Point2D }>;
  /** Transformed corners: nw, ne, se, sw. */
  outline: [Point2D, Point2D, Point2D, Point2D];
}

export type DirectSelectHit =
  | { kind: "handle"; anchorIndex: number; handle: "in" | "out" }
  | { kind: "anchor"; anchorIndex: number }
  | { kind: "segment"; segmentIndex: number; t: number; pointLocal: Point2D };

export interface EyedropperStylePatch {
  sourceNodeId: string;
  sourceNodeType: string;
  fill?: string | null;
  stroke?: string | null;
  strokePt?: number;
  opacity?: number;
  dash?: number[];
  lineCap?: PathLineCap;
  lineJoin?: PathLineJoin;
  markerStart?: StrokeMarker;
  markerEnd?: StrokeMarker;
  fontPt?: number;
  textColor?: string;
  textBold?: boolean;
  textItalic?: boolean;
}

/** Structural shape matching FigSmith scene nodes + VectorPathNodeSpec for eyedropper sampling. */
export interface SampleableNode {
  id: string;
  type: string;
  opacity?: number;
  fill?: string | null;
  stroke?: string | null;
  strokePt?: number;
  strokeDash?: "solid" | "dashed" | "dotted";
  dash?: number[];
  lineCap?: PathLineCap;
  lineJoin?: PathLineJoin;
  markerStart?: StrokeMarker;
  markerEnd?: StrokeMarker;
  fontPt?: number;
  runs?: ReadonlyArray<{ text: string; bold: boolean; italic: boolean; ink: string }>;
  head?: string;
  tail?: string;
  strands?: readonly [string, string];
  liquid?: string;
  tintHex?: string;
  overrides?: Partial<Record<string, string>>;
}

export interface PaletteThemeLike {
  slots: readonly string[];
  stroke: string;
}

/** Optional injected math hooks so tests & early wiring work independently of scene/vectorMath.ts. */
export interface VectorMathHooks {
  simplifyAndFitBezier?: (points: readonly Point2D[], smoothing: number) => PathAnchor[];
  splitCubicAt?: (
    p0: Point2D,
    c1: Point2D,
    c2: Point2D,
    p3: Point2D,
    t: number,
  ) => {
    left: [Point2D, Point2D, Point2D, Point2D];
    right: [Point2D, Point2D, Point2D, Point2D];
    point: Point2D;
  };
  nearestPointOnCubic?: (
    p0: Point2D,
    c1: Point2D,
    c2: Point2D,
    p3: Point2D,
    target: Point2D,
  ) => { t: number; point: Point2D; dist: number };
  buildShapeAnchors?: (
    kind: ShapeDrawKind,
    box: { x: number; y: number; w: number; h: number },
    opts: { sides: number; innerRadiusRatio: number; cornerRadiusMm: number },
  ) => { anchors: PathAnchor[]; closed: boolean };
}

export interface VectorToolOptions {
  /** Snap radius in mm for closing a Pen path onto its first anchor. */
  closeThresholdMm?: number;
  /** Minimum pointer movement in mm before Pen creates Bezier handles instead of a corner anchor. */
  dragHandleThresholdMm?: number;
  /** Hit tolerance in mm for Direct Select anchors/handles/segments. */
  hitToleranceMm?: number;
  /** Pencil smoothing strength in [0, 1] (0 = raw/tight, 1 = very smooth). */
  pencilSmoothing?: number;
  /** Default stroke/fill style for newly created paths. */
  defaultFill?: string | null;
  defaultStroke?: string | null;
  defaultStrokePt?: number;
  /** Optional ID generator for newly created VectorPathNodeSpec nodes. */
  idGenerator?: () => string;
  /** Optional injected math hooks (e.g., from scene/vectorMath.ts). */
  math?: VectorMathHooks;
}

export type VectorToolAction =
  | { kind: "none" }
  | { kind: "preview" }
  | { kind: "commit_path"; node: VectorPathNodeSpec; meta?: { shapeKind?: ShapeDrawKind; sides?: number; innerRadiusRatio?: number; cornerRadiusMm?: number } }
  | { kind: "update_path"; node: VectorPathNodeSpec; commit: boolean }
  | { kind: "eyedropper_sample"; patch: EyedropperStylePatch }
  /** Run `scissorsSplitAtPoint` on the node. */
  | { kind: "scissors_cut"; nodeId: string; pointMm: Point2D }
  /** Run `knifeSlicePath` on each selected (or crossed) node. */
  | { kind: "knife_cut"; polylineMm: Point2D[] }
  /** Run `shapeBuilderMerge` on the selected nodes. */
  | { kind: "shape_builder_merge"; polylineMm: Point2D[] }
  /** Run `shapeBuilderPunch` on the selected nodes. */
  | { kind: "shape_builder_punch"; pointMm: Point2D }
  /** Spread `patch` onto the node; preview while `commit` is false. */
  | { kind: "free_transform"; nodeId: string; patch: PosePatch; commit: boolean }
  | { kind: "cancel" };

export interface ToolPointerContext {
  /** Hit tolerance in mm (typically 5 / pxPerMm). Falls back to engine option. */
  hitToleranceMm?: number;
  /** Active target node for Direct Selection mode. */
  targetPath?: VectorPathNodeSpec | null;
  /** Node currently under cursor for Eyedropper mode. */
  hoveredNode?: SampleableNode | null;
  /** Optional document theme for resolving slot1..slot6 paints in Eyedropper. */
  theme?: PaletteThemeLike | null;
  /** Paths the scissors may cut (each with optional `parentMatrix`), back to front. */
  cutTargets?: readonly ScissorsCutTarget[];
  /** Node being free-transformed (with optional `parentMatrix`). */
  transformTarget?: FreeTransformTarget | null;
}

// ---------------------------------------------------------------------------
// Numeric & Geometry Primitives
// ---------------------------------------------------------------------------

function round3(n: number): number {
  const v = Math.round(n * 1000) / 1000;
  return Object.is(v, -0) ? 0 : v;
}

function dist(a: Point2D, b: Point2D): number {
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function isFinitePoint(p: Point2D): boolean {
  return Number.isFinite(p[0]) && Number.isFinite(p[1]);
}

/** Constrain vector (from -> to) to the nearest 45-degree increment while keeping length. */
export function constrainAngle45(from: Point2D, to: Point2D): Point2D {
  const dx = to[0] - from[0];
  const dy = to[1] - from[1];
  const r = Math.hypot(dx, dy);
  if (r < 1e-6) return [round3(from[0]), round3(from[1])];
  const angle = Math.atan2(dy, dx);
  const snapped = Math.round(angle / (Math.PI / 4)) * (Math.PI / 4);
  return [round3(from[0] + Math.cos(snapped) * r), round3(from[1] + Math.sin(snapped) * r)];
}

/** Evaluate a cubic Bézier curve at parameter t in [0, 1]. */
export function evalCubic(p0: Point2D, c1: Point2D, c2: Point2D, p3: Point2D, t: number): Point2D {
  const mt = 1 - t;
  const mt2 = mt * mt;
  const t2 = t * t;
  return [
    mt2 * mt * p0[0] + 3 * mt2 * t * c1[0] + 3 * mt * t2 * c2[0] + t2 * t * p3[0],
    mt2 * mt * p0[1] + 3 * mt2 * t * c1[1] + 3 * mt * t2 * c2[1] + t2 * t * p3[1],
  ];
}

/** Exact de Casteljau subdivision of a cubic Bézier segment at t in [0, 1]. */
export function defaultSplitCubicAt(
  p0: Point2D,
  c1: Point2D,
  c2: Point2D,
  p3: Point2D,
  t: number,
): {
  left: [Point2D, Point2D, Point2D, Point2D];
  right: [Point2D, Point2D, Point2D, Point2D];
  point: Point2D;
} {
  const lerp = (a: Point2D, b: Point2D): Point2D => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  const q0 = lerp(p0, c1);
  const q1 = lerp(c1, c2);
  const q2 = lerp(c2, p3);
  const r0 = lerp(q0, q1);
  const r1 = lerp(q1, q2);
  const s = lerp(r0, r1);
  const r = (p: Point2D): Point2D => [round3(p[0]), round3(p[1])];
  return {
    left: [r(p0), r(q0), r(r0), r(s)],
    right: [r(s), r(r1), r(q2), r(p3)],
    point: r(s),
  };
}

/** Sample-and-refine nearest point on a cubic Bézier curve. */
export function defaultNearestPointOnCubic(
  p0: Point2D,
  c1: Point2D,
  c2: Point2D,
  p3: Point2D,
  target: Point2D,
  steps = 32,
): { t: number; point: Point2D; dist: number } {
  let bestT = 0;
  let bestPt = p0;
  let bestD = dist(p0, target);
  for (let i = 1; i <= steps; i++) {
    const t = i / steps;
    const pt = evalCubic(p0, c1, c2, p3, t);
    const d = dist(pt, target);
    if (d < bestD) {
      bestD = d;
      bestT = t;
      bestPt = pt;
    }
  }
  // Golden-section local refinement around bestT
  let lo = Math.max(0, bestT - 1 / steps);
  let hi = Math.min(1, bestT + 1 / steps);
  for (let iter = 0; iter < 12; iter++) {
    const m1 = lo + (hi - lo) / 3;
    const m2 = hi - (hi - lo) / 3;
    const d1 = dist(evalCubic(p0, c1, c2, p3, m1), target);
    const d2 = dist(evalCubic(p0, c1, c2, p3, m2), target);
    if (d1 < d2) hi = m2;
    else lo = m1;
  }
  bestT = (lo + hi) / 2;
  bestPt = evalCubic(p0, c1, c2, p3, bestT);
  bestD = dist(bestPt, target);
  return { t: round3(bestT), point: [round3(bestPt[0]), round3(bestPt[1])], dist: bestD };
}

function pointToSegmentDist(p: Point2D, a: Point2D, b: Point2D): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const l2 = dx * dx + dy * dy;
  if (l2 < 1e-12) return dist(p, a);
  const t = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2, 0, 1);
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
}

/** Ramer-Douglas-Peucker polyline simplification. */
export function simplifyRDP(points: readonly Point2D[], epsilonMm: number): Point2D[] {
  if (points.length <= 2) return points.map((p) => [p[0], p[1]]);
  const first = points[0];
  const last = points[points.length - 1];
  let maxDist = -1;
  let index = 0;
  for (let i = 1; i < points.length - 1; i++) {
    const d = pointToSegmentDist(points[i], first, last);
    if (d > maxDist) {
      maxDist = d;
      index = i;
    }
  }
  if (maxDist > epsilonMm) {
    const left = simplifyRDP(points.slice(0, index + 1), epsilonMm);
    const right = simplifyRDP(points.slice(index), epsilonMm);
    return [...left.slice(0, -1), ...right];
  }
  return [
    [first[0], first[1]],
    [last[0], last[1]],
  ];
}

/** Simplify raw freehand points and fit smooth Catmull-Rom-derived cubic Bézier anchors. */
export function defaultSimplifyAndFitBezier(points: readonly Point2D[], smoothing: number): PathAnchor[] {
  if (points.length === 0) return [];
  if (points.length === 1) return [{ x: round3(points[0][0]), y: round3(points[0][1]), smooth: false }];
  const s = clamp(smoothing, 0, 1);
  // Map smoothing [0..1] -> RDP epsilon [0.25mm .. 3.5mm]
  const epsilon = 0.25 + s * 3.25;
  const simplified = simplifyRDP(points, epsilon);
  if (simplified.length === 2) {
    return simplified.map((p) => ({ x: round3(p[0]), y: round3(p[1]), smooth: false }));
  }

  // Smooth tangent scale derived from smoothing factor (standard Catmull-Rom = 1/6)
  const tension = 0.12 + s * 0.12;
  const anchors: PathAnchor[] = simplified.map((p) => ({
    x: round3(p[0]),
    y: round3(p[1]),
    smooth: false,
  }));

  for (let i = 0; i < anchors.length; i++) {
    const prev = simplified[Math.max(0, i - 1)];
    const cur = simplified[i];
    const next = simplified[Math.min(simplified.length - 1, i + 1)];
    const tx = next[0] - prev[0];
    const ty = next[1] - prev[1];
    const tLen = Math.hypot(tx, ty);
    if (tLen < 1e-6) continue;
    const ux = tx / tLen;
    const uy = ty / tLen;

    if (i > 0) {
      const dPrev = dist(prev, cur);
      const hLen = dPrev * tension;
      anchors[i].inX = round3(cur[0] - ux * hLen);
      anchors[i].inY = round3(cur[1] - uy * hLen);
    }
    if (i < anchors.length - 1) {
      const dNext = dist(cur, next);
      const hLen = dNext * tension;
      anchors[i].outX = round3(cur[0] + ux * hLen);
      anchors[i].outY = round3(cur[1] + uy * hLen);
    }
    if (i > 0 && i < anchors.length - 1) {
      anchors[i].smooth = true;
    }
  }
  return anchors;
}

/** Generate clean vector path anchors for Illustrator-grade parametric shapes. */
export function defaultBuildShapeAnchors(
  kind: ShapeDrawKind,
  box: { x: number; y: number; w: number; h: number },
  opts: { sides: number; innerRadiusRatio: number; cornerRadiusMm: number },
): { anchors: PathAnchor[]; closed: boolean } {
  const { x, y } = box;
  const w = Math.max(0.5, box.w);
  const h = Math.max(0.5, box.h);
  const cx = x + w / 2;
  const cy = y + h / 2;
  const rx = w / 2;
  const ry = h / 2;

  switch (kind) {
    case "polygon": {
      const n = Math.max(3, Math.min(24, Math.round(opts.sides)));
      const anchors: PathAnchor[] = [];
      for (let i = 0; i < n; i++) {
        const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n;
        anchors.push({
          x: round3(cx + Math.cos(angle) * rx),
          y: round3(cy + Math.sin(angle) * ry),
          smooth: false,
        });
      }
      return { anchors, closed: true };
    }
    case "star": {
      const pts = Math.max(3, Math.min(24, Math.round(opts.sides)));
      const ratio = clamp(opts.innerRadiusRatio, 0.15, 0.9);
      const anchors: PathAnchor[] = [];
      for (let i = 0; i < pts * 2; i++) {
        const angle = -Math.PI / 2 + (i * Math.PI) / pts;
        const scale = i % 2 === 0 ? 1 : ratio;
        anchors.push({
          x: round3(cx + Math.cos(angle) * rx * scale),
          y: round3(cy + Math.sin(angle) * ry * scale),
          smooth: false,
        });
      }
      return { anchors, closed: true };
    }
    case "rounded_rect": {
      const r = clamp(opts.cornerRadiusMm, 0, Math.min(w / 2, h / 2));
      if (r < 0.05) {
        return {
          closed: true,
          anchors: [
            { x: round3(x), y: round3(y), smooth: false },
            { x: round3(x + w), y: round3(y), smooth: false },
            { x: round3(x + w), y: round3(y + h), smooth: false },
            { x: round3(x), y: round3(y + h), smooth: false },
          ],
        };
      }
      const k = 0.5522847498 * r;
      return {
        closed: true,
        anchors: [
          { x: round3(x + r), y: round3(y), inX: round3(x + r - k), inY: round3(y), smooth: false },
          { x: round3(x + w - r), y: round3(y), outX: round3(x + w - r + k), outY: round3(y), smooth: false },
          { x: round3(x + w), y: round3(y + r), inX: round3(x + w), inY: round3(y + r - k), smooth: false },
          { x: round3(x + w), y: round3(y + h - r), outX: round3(x + w), outY: round3(y + h - r + k), smooth: false },
          { x: round3(x + w - r), y: round3(y + h), inX: round3(x + w - r + k), inY: round3(y + h), smooth: false },
          { x: round3(x + r), y: round3(y + h), outX: round3(x + r - k), outY: round3(y + h), smooth: false },
          { x: round3(x), y: round3(y + h - r), inX: round3(x), inY: round3(y + h - r + k), smooth: false },
          { x: round3(x), y: round3(y + r), outX: round3(x), outY: round3(y + r - k), smooth: false },
        ],
      };
    }
    case "bracket": {
      // Scientific figure grouping bracket (open U/square bracket facing down if wide, right if tall)
      if (w >= h) {
        const tick = Math.min(h, Math.max(1.5, h));
        return {
          closed: false,
          anchors: [
            { x: round3(x), y: round3(y + tick), smooth: false },
            { x: round3(x), y: round3(y), smooth: false },
            { x: round3(x + w), y: round3(y), smooth: false },
            { x: round3(x + w), y: round3(y + tick), smooth: false },
          ],
        };
      }
      const tick = Math.min(w, Math.max(1.5, w));
      return {
        closed: false,
        anchors: [
          { x: round3(x + tick), y: round3(y), smooth: false },
          { x: round3(x), y: round3(y), smooth: false },
          { x: round3(x), y: round3(y + h), smooth: false },
          { x: round3(x + tick), y: round3(y + h), smooth: false },
        ],
      };
    }
    case "callout": {
      // Speech/annotation callout box with bottom-left pointer tail
      const tailH = clamp(h * 0.22, 1.5, Math.min(6, h * 0.4));
      const bodyH = Math.max(1, h - tailH);
      const tailLeft = x + w * 0.2;
      const tailTipX = x + w * 0.14;
      const tailRight = x + Math.min(w * 0.42, w * 0.2 + Math.max(2, w * 0.18));
      return {
        closed: true,
        anchors: [
          { x: round3(x), y: round3(y), smooth: false },
          { x: round3(x + w), y: round3(y), smooth: false },
          { x: round3(x + w), y: round3(y + bodyH), smooth: false },
          { x: round3(tailRight), y: round3(y + bodyH), smooth: false },
          { x: round3(tailTipX), y: round3(y + h), smooth: false },
          { x: round3(tailLeft), y: round3(y + bodyH), smooth: false },
          { x: round3(x), y: round3(y + bodyH), smooth: false },
        ],
      };
    }
  }
}

/** Build cubic segments list from an anchor array. */
export function anchorsToCubicSegments(anchors: readonly PathAnchor[], closed: boolean): CubicSegmentPreview[] {
  const segs: CubicSegmentPreview[] = [];
  if (anchors.length < 2) return segs;
  const count = closed ? anchors.length : anchors.length - 1;
  for (let i = 0; i < count; i++) {
    const a = anchors[i];
    const b = anchors[(i + 1) % anchors.length];
    segs.push({
      p0: [a.x, a.y],
      c1: [a.outX ?? a.x, a.outY ?? a.y],
      c2: [b.inX ?? b.x, b.inY ?? b.y],
      p3: [b.x, b.y],
    });
  }
  return segs;
}

/** Normalize world-space anchors so node originMm sits at their bounding min (x, y). */
export function normalizeAnchorsToNode(
  worldAnchors: readonly PathAnchor[],
  closed: boolean,
  opts: {
    id: string;
    name: string;
    fill: string | null;
    stroke: string | null;
    strokePt: number;
  },
): VectorPathNodeSpec {
  let minX = Infinity;
  let minY = Infinity;
  for (const a of worldAnchors) {
    if (a.x < minX) minX = a.x;
    if (a.y < minY) minY = a.y;
  }
  if (!Number.isFinite(minX)) minX = 0;
  if (!Number.isFinite(minY)) minY = 0;
  const ox = round3(minX);
  const oy = round3(minY);
  const anchors: PathAnchor[] = worldAnchors.map((a) => {
    const out: PathAnchor = {
      x: round3(a.x - ox),
      y: round3(a.y - oy),
    };
    if (a.inX !== undefined && a.inY !== undefined) {
      out.inX = round3(a.inX - ox);
      out.inY = round3(a.inY - oy);
    }
    if (a.outX !== undefined && a.outY !== undefined) {
      out.outX = round3(a.outX - ox);
      out.outY = round3(a.outY - oy);
    }
    if (a.smooth !== undefined) out.smooth = a.smooth;
    return out;
  });

  return {
    id: opts.id,
    type: "vector_path",
    name: opts.name,
    originMm: [ox, oy],
    rotationDeg: 0,
    scale: 1,
    opacity: 1,
    visible: true,
    locked: false,
    creditIds: [],
    anchors,
    closed,
    fill: opts.fill,
    stroke: opts.stroke,
    strokePt: opts.strokePt,
    lineCap: "round",
    lineJoin: "round",
    markerStart: "none",
    markerEnd: "none",
  };
}

/** Convert world coordinates to node-local coordinates (accounting for origin, rotation, scale, flip). */
export function worldToNodeLocal(node: VectorPathNodeSpec, worldPt: Point2D): Point2D {
  const dx = worldPt[0] - node.originMm[0];
  const dy = worldPt[1] - node.originMm[1];
  const rad = -(node.rotationDeg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const scale = node.scale || 1;
  let lx = (dx * cos - dy * sin) / scale;
  let ly = (dx * sin + dy * cos) / scale;
  if (node.flipX) lx = -lx;
  if (node.flipY) ly = -ly;
  return [round3(lx), round3(ly)];
}

/** Convert node-local coordinates to world coordinates. */
export function nodeLocalToWorld(node: VectorPathNodeSpec, localPt: Point2D): Point2D {
  let lx = localPt[0];
  let ly = localPt[1];
  if (node.flipX) lx = -lx;
  if (node.flipY) ly = -ly;
  const scale = node.scale || 1;
  lx *= scale;
  ly *= scale;
  const rad = (node.rotationDeg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  return [
    round3(node.originMm[0] + lx * cos - ly * sin),
    round3(node.originMm[1] + lx * sin + ly * cos),
  ];
}

// ---------------------------------------------------------------------------
// Eyedropper Sampling & Patch Application
// ---------------------------------------------------------------------------

function resolvePaint(paint: string | null | undefined, theme?: PaletteThemeLike | null): string | null | undefined {
  if (paint === undefined || paint === null) return paint;
  if (paint.startsWith("#")) return paint;
  if (!theme) return paint;
  if (paint === "stroke") return theme.stroke;
  const m = /^slot([1-6])$/.exec(paint);
  if (m) return theme.slots[Number(m[1]) - 1] ?? paint;
  return paint;
}

function strokeDashToArray(dash: "solid" | "dashed" | "dotted" | undefined): number[] | undefined {
  if (dash === "dashed") return [4, 2.5];
  if (dash === "dotted") return [1, 2];
  if (dash === "solid") return [];
  return undefined;
}

/** Sample visual style properties from any scene node or vector_path node. */
export function sampleNodeStyle(node: SampleableNode, theme?: PaletteThemeLike | null): EyedropperStylePatch {
  const patch: EyedropperStylePatch = {
    sourceNodeId: node.id,
    sourceNodeType: node.type,
  };
  if (typeof node.opacity === "number") patch.opacity = node.opacity;

  if (node.type === "vector_path") {
    patch.fill = resolvePaint(node.fill, theme) ?? null;
    patch.stroke = resolvePaint(node.stroke, theme) ?? null;
    if (typeof node.strokePt === "number") patch.strokePt = node.strokePt;
    if (node.dash) patch.dash = [...node.dash];
    if (node.lineCap) patch.lineCap = node.lineCap;
    if (node.lineJoin) patch.lineJoin = node.lineJoin;
    if (node.markerStart) patch.markerStart = node.markerStart;
    if (node.markerEnd) patch.markerEnd = node.markerEnd;
    return patch;
  }

  if (node.type === "shape") {
    patch.fill = resolvePaint(node.fill, theme) ?? null;
    patch.stroke = resolvePaint(node.stroke, theme) ?? null;
    if (typeof node.strokePt === "number") patch.strokePt = node.strokePt;
    const dashArr = node.dash ?? strokeDashToArray(node.strokeDash);
    if (dashArr) patch.dash = [...dashArr];
    return patch;
  }

  if (node.type === "text") {
    if (typeof node.fontPt === "number") patch.fontPt = node.fontPt;
    const firstRun = node.runs?.[0];
    if (firstRun) {
      const ink = resolvePaint(firstRun.ink, theme);
      if (ink) {
        patch.textColor = ink;
        patch.fill = ink;
      }
      patch.textBold = firstRun.bold;
      patch.textItalic = firstRun.italic;
    }
    return patch;
  }

  if (node.type === "connector") {
    patch.stroke = resolvePaint(node.stroke, theme) ?? null;
    if (typeof node.strokePt === "number") patch.strokePt = node.strokePt;
    return patch;
  }

  if (node.type === "parametric_membrane") {
    patch.fill = resolvePaint(node.head, theme) ?? null;
    patch.stroke = resolvePaint(node.tail, theme) ?? null;
    return patch;
  }

  if (node.type === "parametric_dna" && node.strands) {
    patch.stroke = resolvePaint(node.strands[0], theme) ?? null;
    patch.fill = resolvePaint(node.strands[1], theme) ?? null;
    return patch;
  }

  if (node.type === "labware") {
    patch.fill = resolvePaint(node.liquid, theme) ?? null;
    return patch;
  }

  if (node.type === "icon") {
    const primary = node.tintHex ?? node.overrides?.slot1;
    if (primary) patch.fill = resolvePaint(primary, theme) ?? null;
    return patch;
  }

  if ("fill" in node && node.fill !== undefined) patch.fill = resolvePaint(node.fill, theme) ?? null;
  if ("stroke" in node && node.stroke !== undefined) patch.stroke = resolvePaint(node.stroke, theme) ?? null;
  if (typeof node.strokePt === "number") patch.strokePt = node.strokePt;
  return patch;
}

/** Apply an EyedropperStylePatch cleanly to a target node (returning a new immutable copy). */
export function applyStylePatch<T extends SampleableNode>(target: T, patch: EyedropperStylePatch): T {
  const next: Record<string, unknown> = { ...(target as unknown as Record<string, unknown>) };
  if (patch.opacity !== undefined) next.opacity = patch.opacity;

  if (target.type === "text") {
    if (patch.fontPt !== undefined) next.fontPt = patch.fontPt;
    if (Array.isArray(target.runs)) {
      const nextInk = patch.textColor ?? patch.fill ?? patch.stroke;
      next.runs = target.runs.map((r) => ({
        ...r,
        ...(nextInk ? { ink: nextInk } : {}),
        ...(patch.textBold !== undefined ? { bold: patch.textBold } : {}),
        ...(patch.textItalic !== undefined ? { italic: patch.textItalic } : {}),
      }));
    }
    return next as T;
  }

  if (target.type === "vector_path") {
    if (patch.fill !== undefined) next.fill = patch.fill;
    if (patch.stroke !== undefined) next.stroke = patch.stroke;
    if (patch.strokePt !== undefined) next.strokePt = patch.strokePt;
    if (patch.dash !== undefined) next.dash = [...patch.dash];
    if (patch.lineCap !== undefined) next.lineCap = patch.lineCap;
    if (patch.lineJoin !== undefined) next.lineJoin = patch.lineJoin;
    if (patch.markerStart !== undefined) next.markerStart = patch.markerStart;
    if (patch.markerEnd !== undefined) next.markerEnd = patch.markerEnd;
    return next as T;
  }

  if (target.type === "shape") {
    if (patch.fill !== undefined) next.fill = patch.fill;
    if (patch.stroke !== undefined) next.stroke = patch.stroke;
    if (patch.strokePt !== undefined) next.strokePt = patch.strokePt;
    if (patch.dash !== undefined) next.dash = [...patch.dash];
    return next as T;
  }

  if (target.type === "connector") {
    if (patch.stroke !== undefined && patch.stroke !== null) next.stroke = patch.stroke;
    if (patch.strokePt !== undefined) next.strokePt = patch.strokePt;
    return next as T;
  }

  return next as T;
}

// ---------------------------------------------------------------------------
// Direct Selection Helpers (Pure)
// ---------------------------------------------------------------------------

/** Hit-test handles, anchors, and cubic segments of a VectorPathNodeSpec. */
export function hitTestVectorPath(
  node: VectorPathNodeSpec,
  worldPt: Point2D,
  tolMm: number,
  selectedAnchors: ReadonlySet<number>,
  math?: VectorMathHooks,
): DirectSelectHit | null {
  const localPt = worldToNodeLocal(node, worldPt);
  const localTol = tolMm / (node.scale || 1);

  // 1. Check handles of selected anchors first (then all anchors if none selected)
  const checkHandlesFor = (idx: number): DirectSelectHit | null => {
    const a = node.anchors[idx];
    if (!a) return null;
    if (a.outX !== undefined && a.outY !== undefined && dist(localPt, [a.outX, a.outY]) <= localTol) {
      return { kind: "handle", anchorIndex: idx, handle: "out" };
    }
    if (a.inX !== undefined && a.inY !== undefined && dist(localPt, [a.inX, a.inY]) <= localTol) {
      return { kind: "handle", anchorIndex: idx, handle: "in" };
    }
    return null;
  };

  for (const idx of selectedAnchors) {
    const hit = checkHandlesFor(idx);
    if (hit) return hit;
  }
  for (let i = 0; i < node.anchors.length; i++) {
    if (selectedAnchors.has(i)) continue;
    const hit = checkHandlesFor(i);
    if (hit) return hit;
  }

  // 2. Check anchors
  let bestAnchorIdx = -1;
  let bestAnchorDist = localTol;
  for (let i = 0; i < node.anchors.length; i++) {
    const a = node.anchors[i];
    const d = dist(localPt, [a.x, a.y]);
    if (d <= bestAnchorDist) {
      bestAnchorDist = d;
      bestAnchorIdx = i;
    }
  }
  if (bestAnchorIdx >= 0) {
    return { kind: "anchor", anchorIndex: bestAnchorIdx };
  }

  // 3. Check cubic Bézier segments for midpoint/split insertion
  const segs = anchorsToCubicSegments(node.anchors, node.closed);
  const nearestFn = math?.nearestPointOnCubic ?? defaultNearestPointOnCubic;
  let bestSeg: DirectSelectHit | null = null;
  let bestSegDist = localTol;
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i];
    const res = nearestFn(s.p0, s.c1, s.c2, s.p3, localPt);
    if (res.dist <= bestSegDist && res.t > 0.03 && res.t < 0.97) {
      bestSegDist = res.dist;
      bestSeg = { kind: "segment", segmentIndex: i, t: res.t, pointLocal: res.point };
    }
  }
  return bestSeg;
}

/** Toggle an anchor between sharp corner and smooth cubic Bezier handles. */
export function toggleAnchorSmooth(node: VectorPathNodeSpec, anchorIndex: number): VectorPathNodeSpec {
  const anchors = node.anchors.map((a) => ({ ...a }));
  const a = anchors[anchorIndex];
  if (!a) return node;

  const hasHandles = a.inX !== undefined || a.outX !== undefined;
  if (a.smooth || hasHandles) {
    // Convert to sharp corner
    delete a.inX;
    delete a.inY;
    delete a.outX;
    delete a.outY;
    a.smooth = false;
  } else {
    // Convert corner -> smooth using neighboring anchors
    const n = anchors.length;
    const prevIdx = anchorIndex > 0 ? anchorIndex - 1 : node.closed ? n - 1 : -1;
    const nextIdx = anchorIndex < n - 1 ? anchorIndex + 1 : node.closed ? 0 : -1;
    const prev = prevIdx >= 0 ? anchors[prevIdx] : null;
    const next = nextIdx >= 0 ? anchors[nextIdx] : null;

    let ux = 1;
    let uy = 0;
    let dPrev = 3;
    let dNext = 3;

    if (prev && next) {
      const tx = next.x - prev.x;
      const ty = next.y - prev.y;
      const tLen = Math.hypot(tx, ty);
      if (tLen > 1e-6) {
        ux = tx / tLen;
        uy = ty / tLen;
      }
      dPrev = dist([a.x, a.y], [prev.x, prev.y]) / 3;
      dNext = dist([a.x, a.y], [next.x, next.y]) / 3;
    } else if (prev) {
      const tx = a.x - prev.x;
      const ty = a.y - prev.y;
      const tLen = Math.hypot(tx, ty) || 1;
      ux = tx / tLen;
      uy = ty / tLen;
      dPrev = tLen / 3;
      dNext = dPrev;
    } else if (next) {
      const tx = next.x - a.x;
      const ty = next.y - a.y;
      const tLen = Math.hypot(tx, ty) || 1;
      ux = tx / tLen;
      uy = ty / tLen;
      dNext = tLen / 3;
      dPrev = dNext;
    }

    a.inX = round3(a.x - ux * dPrev);
    a.inY = round3(a.y - uy * dPrev);
    a.outX = round3(a.x + ux * dNext);
    a.outY = round3(a.y + uy * dNext);
    a.smooth = true;
  }

  return { ...node, anchors };
}

/** Insert a split anchor into a segment at parameter t using exact de Casteljau subdivision. */
export function insertAnchorOnSegment(
  node: VectorPathNodeSpec,
  segmentIndex: number,
  t = 0.5,
  math?: VectorMathHooks,
): { node: VectorPathNodeSpec; insertedIndex: number } {
  const n = node.anchors.length;
  if (n < 2) return { node, insertedIndex: -1 };
  const segCount = node.closed ? n : n - 1;
  if (segmentIndex < 0 || segmentIndex >= segCount) return { node, insertedIndex: -1 };

  const anchors = node.anchors.map((a) => ({ ...a }));
  const nextIdx = (segmentIndex + 1) % n;
  const a = anchors[segmentIndex];
  const b = anchors[nextIdx];

  const p0: Point2D = [a.x, a.y];
  const c1: Point2D = [a.outX ?? a.x, a.outY ?? a.y];
  const c2: Point2D = [b.inX ?? b.x, b.inY ?? b.y];
  const p3: Point2D = [b.x, b.y];

  const splitFn = math?.splitCubicAt ?? defaultSplitCubicAt;
  const { left, right, point } = splitFn(p0, c1, c2, p3, clamp(t, 0.01, 0.99));

  const hadCurve = a.outX !== undefined || b.inX !== undefined;
  if (hadCurve) {
    a.outX = left[1][0];
    a.outY = left[1][1];
    b.inX = right[2][0];
    b.inY = right[2][1];
  }

  const inserted: PathAnchor = hadCurve
    ? {
        x: point[0],
        y: point[1],
        inX: left[2][0],
        inY: left[2][1],
        outX: right[1][0],
        outY: right[1][1],
        smooth: true,
      }
    : {
        x: point[0],
        y: point[1],
        smooth: false,
      };

  const insertAt = segmentIndex + 1;
  anchors.splice(insertAt, 0, inserted);
  return { node: { ...node, anchors }, insertedIndex: insertAt };
}

/** Delete one or more anchors from a VectorPathNodeSpec while preserving path validity. */
export function deleteAnchorsFromPath(
  node: VectorPathNodeSpec,
  indicesToDelete: ReadonlySet<number>,
): VectorPathNodeSpec {
  if (indicesToDelete.size === 0) return node;
  const remaining = node.anchors.filter((_, idx) => !indicesToDelete.has(idx)).map((a) => ({ ...a }));
  if (remaining.length < 2) {
    // Keep at least 2 anchors so the path stays structurally valid
    return node;
  }
  const closed = node.closed && remaining.length >= 3;
  return { ...node, anchors: remaining, closed };
}

// ---------------------------------------------------------------------------
// Keyboard Shortcuts Helper
// ---------------------------------------------------------------------------

export const VECTOR_TOOL_SHORTCUTS: Readonly<Record<string, VectorToolId>> = {
  p: "pen",
  b: "pencil",
  a: "direct_select",
  i: "eyedropper",
  e: "free_transform",
};

/** Illustrator's ⇧-letter tools. */
export const VECTOR_TOOL_SHIFT_SHORTCUTS: Readonly<Record<string, VectorToolId>> = {
  c: "scissors",
  k: "knife",
  m: "shape_builder",
};

/** Tool for a key press; undefined modifiers behave as a plain, unmodified key. */
export function toolForShortcut(key: string, mods: PointerModifiers = {}): VectorToolId | null {
  if (mods.meta || mods.ctrl || mods.alt) return null;
  const table = mods.shift ? VECTOR_TOOL_SHIFT_SHORTCUTS : VECTOR_TOOL_SHORTCUTS;
  const k = key.toLowerCase();
  return Object.hasOwn(table, k) ? table[k] : null;
}

// ---------------------------------------------------------------------------
// Free Transform Math (Pure)
// ---------------------------------------------------------------------------

/** Handle positions as fractions of the local box. */
const HANDLE_FRACTIONS: ReadonlyArray<readonly [FreeTransformHandle, number, number]> = [
  ["nw", 0, 0], ["n", 0.5, 0], ["ne", 1, 0], ["e", 1, 0.5], ["se", 1, 1], ["s", 0.5, 1], ["sw", 0, 1], ["w", 0, 0.5],
];

const round6 = (v: number) => Math.round(v * 1e6) / 1e6;

function targetToParent(t: FreeTransformTarget, local: Point2D): Point2D {
  return apply(poseMatrix(t), apply(localFlipMatrix(t.localBox, t.flipX, t.flipY), local));
}

function targetToWorld(t: FreeTransformTarget, local: Point2D): Point2D {
  const inParent = targetToParent(t, local);
  return t.parentMatrix ? apply(t.parentMatrix, inParent) : inParent;
}

/** Handle positions of a target in world mm (accounting for `parentMatrix` when set). */
export function freeTransformHandles(t: FreeTransformTarget): Array<{ id: FreeTransformHandle; point: Point2D }> {
  const b = t.localBox;
  return HANDLE_FRACTIONS.map(([id, fx, fy]) => ({ id, point: targetToWorld(t, [b.x + b.w * fx, b.y + b.h * fy]) }));
}

/**
 * Pose after dragging from `start` to `now` (both in the target's parent-local mm frame).
 * - scale: opposite handle stays fixed; `shift` keeps proportions, `alt` scales about the centre
 * - skew: an edge handle slides along its own edge; `alt` skews about the centre
 * - rotate: about the centre; `shift` snaps to 45°
 * - move: `shift` constrains to 45° directions
 * Returns null when the pose would be degenerate or not finite (the caller keeps the last good one).
 */
export function freeTransformPose(
  t: FreeTransformTarget,
  mode: FreeTransformMode,
  handle: FreeTransformHandle | null,
  start: Point2D,
  now: Point2D,
  mods: PointerModifiers = {},
): PosePatch | null {
  if (!isFinitePoint(start) || !isFinitePoint(now)) return null;
  const b = t.localBox;
  const next = {
    originMm: [t.originMm[0], t.originMm[1]] as Point2D,
    rotationDeg: t.rotationDeg,
    scaleX: t.scaleX ?? 1,
    scaleY: t.scaleY ?? 1,
    skewXDeg: t.skewXDeg ?? 0,
    skewYDeg: t.skewYDeg ?? 0,
  };
  /** Local point that must not move. */
  let pivot: Point2D = [b.x + b.w / 2, b.y + b.h / 2];

  if (mode === "move") {
    const to = mods.shift ? constrainAngle45(start, now) : now;
    next.originMm = [next.originMm[0] + to[0] - start[0], next.originMm[1] + to[1] - start[1]];
  } else if (mode === "rotate") {
    const c = targetToParent(t, pivot);
    const a0 = Math.atan2(start[1] - c[1], start[0] - c[0]);
    const a1 = Math.atan2(now[1] - c[1], now[0] - c[0]);
    let deg = t.rotationDeg + ((a1 - a0) * 180) / Math.PI;
    if (mods.shift) deg = Math.round(deg / 45) * 45;
    next.rotationDeg = deg;
  } else {
    const spec = HANDLE_FRACTIONS.find(([id]) => id === handle);
    if (!spec) return null;
    const [, fx, fy] = spec;
    const grab: Point2D = [b.x + b.w * fx, b.y + b.h * fy];
    if (!mods.alt) pivot = [b.x + b.w * (1 - fx), b.y + b.h * (1 - fy)];
    const flip = localFlipMatrix(b, t.flipX, t.flipY);
    const g = apply(flip, grab);
    const p = apply(flip, pivot);
    const arm: Point2D = [g[0] - p[0], g[1] - p[1]];
    const grabParent = targetToParent(t, grab);
    const pivotParent = targetToParent(t, pivot);
    // Where the handle should end up, relative to the pivot (keeps the initial grab offset)
    const goal: Point2D = [grabParent[0] + now[0] - start[0] - pivotParent[0], grabParent[1] + now[1] - start[1] - pivotParent[1]];
    if (mode === "scale") {
      const unscaled = invert(poseMatrix({ ...t, originMm: [0, 0], scaleX: 1, scaleY: 1 }));
      const q = apply(unscaled, goal);
      const movesX = fx !== 0.5 && Math.abs(arm[0]) > 1e-9;
      const movesY = fy !== 0.5 && Math.abs(arm[1]) > 1e-9;
      if (!movesX && !movesY) return null;
      let kx = movesX ? q[0] / arm[0] / next.scaleX : 1;
      let ky = movesY ? q[1] / arm[1] / next.scaleY : 1;
      if (mods.shift) {
        const k = !movesY ? kx : !movesX ? ky : Math.abs(kx - 1) > Math.abs(ky - 1) ? kx : ky;
        kx = k;
        ky = k;
      }
      // Stop at a sliver instead of crossing over into a mirrored pose
      next.scaleX = clamp(next.scaleX * Math.max(kx, 0.01), 0.0001, 1000);
      next.scaleY = clamp(next.scaleY * Math.max(ky, 0.01), 0.0001, 1000);
    } else {
      const unrotated = invert(poseMatrix({ originMm: [0, 0], rotationDeg: t.rotationDeg, scale: 1 }));
      const q = apply(unrotated, goal);
      const deg = (v: number) => clamp((Math.atan(v) * 180) / Math.PI, -80, 80);
      const alongX = fx === 0.5 && Math.abs(arm[1]) > 1e-9;
      const alongY = fy === 0.5 && Math.abs(arm[0]) > 1e-9;
      if (alongX) next.skewXDeg = deg(q[0] / (arm[1] * t.scale * next.scaleY));
      else if (alongY) next.skewYDeg = deg(q[1] / (arm[0] * t.scale * next.scaleX));
      else return null;
    }
  }

  next.scaleX = round6(next.scaleX);
  next.scaleY = round6(next.scaleY);
  next.skewXDeg = round3(next.skewXDeg);
  next.skewYDeg = round3(next.skewYDeg);
  next.rotationDeg = round3(((((next.rotationDeg + 180) % 360) + 360) % 360) - 180);
  if (next.rotationDeg >= 180) next.rotationDeg -= 360;
  const shear = Math.tan((next.skewXDeg * Math.PI) / 180) * Math.tan((next.skewYDeg * Math.PI) / 180);
  if (!(1 - shear > 0.06)) return null; // validate.ts rejects near-singular skews at 0.05

  if (mode !== "move") {
    // Solve for the origin last so the pivot holds despite rounding of the other fields
    const want = targetToParent(t, pivot);
    const got = targetToParent({ ...t, ...next, originMm: [0, 0] }, pivot);
    next.originMm = [want[0] - got[0], want[1] - got[1]];
  }
  const { skewXDeg, skewYDeg, ...patch } = next;
  const originMm: Point2D = [round3(next.originMm[0]), round3(next.originMm[1])];
  if (![...originMm, next.rotationDeg, next.scaleX, next.scaleY, skewXDeg, skewYDeg].every(Number.isFinite)) return null;
  return {
    ...patch,
    originMm,
    ...(skewXDeg !== 0 || t.skewXDeg !== undefined ? { skewXDeg } : {}),
    ...(skewYDeg !== 0 || t.skewYDeg !== undefined ? { skewYDeg } : {}),
  };
}

/** Pick the drag mode under the world pointer: a handle (⌘/Ctrl on an edge skews), inside to move, just outside a corner to rotate. */
export function hitFreeTransform(
  t: FreeTransformTarget,
  pt: Point2D,
  tolMm: number,
  mods: PointerModifiers = {},
): { mode: FreeTransformMode; handle: FreeTransformHandle | null } | null {
  if (!isFinitePoint(pt)) return null;
  const parentMat = t.parentMatrix ?? IDENTITY;
  const det = parentMat[0] * parentMat[3] - parentMat[1] * parentMat[2];
  if (Math.abs(det) < 1e-12) return null;
  const handles = freeTransformHandles(t).map((h) => ({ ...h, d: dist(h.point, pt) })).sort((a, b) => a.d - b.d);
  const near = handles[0];
  if (near.d <= tolMm) {
    const edge = near.id.length === 1;
    return { mode: edge && (mods.meta || mods.ctrl) ? "skew" : "scale", handle: near.id };
  }
  const b = t.localBox;
  const ptParent = t.parentMatrix ? apply(invert(parentMat), pt) : pt;
  const local = apply(localFlipMatrix(b, t.flipX, t.flipY), apply(invert(poseMatrix(t)), ptParent));
  if (local[0] >= b.x && local[0] <= b.x + b.w && local[1] >= b.y && local[1] <= b.y + b.h) return { mode: "move", handle: null };
  const corner = handles.find((h) => h.id.length === 2);
  return corner && corner.d <= tolMm * 4 ? { mode: "rotate", handle: null } : null;
}

// ---------------------------------------------------------------------------
// VectorToolEngine State Machine
// ---------------------------------------------------------------------------

interface PenInternalState {
  anchors: PathAnchor[];
  draggingAnchorIndex: number | null;
  closingDrag: boolean;
  altBroken: boolean;
  cursorMm: Point2D | null;
  hoverCloseFirst: boolean;
}

interface PencilInternalState {
  active: boolean;
  points: Point2D[];
}

interface DirectSelectDragState {
  kind: "anchor" | "handle";
  anchorIndex: number;
  handle?: "in" | "out";
  startLocal: Point2D;
  origNode: VectorPathNodeSpec;
}

interface ShapeDragInternalState {
  active: boolean;
  kind: ShapeDrawKind;
  startMm: Point2D;
  nowMm: Point2D;
  sides: number;
  innerRadiusRatio: number;
  cornerRadiusMm: number;
  constrainAspect: boolean;
  fromCenter: boolean;
}

interface FreehandDragState {
  points: Point2D[];
  straight: boolean;
}

interface FreeTransformDragState {
  target: FreeTransformTarget;
  invParent: Mat;
  mode: FreeTransformMode;
  handle: FreeTransformHandle | null;
  startParentMm: Point2D;
  patch: PosePatch | null;
}

function shapeKindFromTool(tool: VectorToolId): ShapeDrawKind | null {
  switch (tool) {
    case "shape_polygon":
      return "polygon";
    case "shape_star":
      return "star";
    case "shape_rounded_rect":
      return "rounded_rect";
    case "shape_bracket":
      return "bracket";
    case "shape_callout":
      return "callout";
    default:
      return null;
  }
}

export class VectorToolEngine {
  private tool: VectorToolId = "pen";
  private closeThresholdMm: number;
  private dragHandleThresholdMm: number;
  private hitToleranceMm: number;
  private pencilSmoothing: number;
  private defaultFill: string | null;
  private defaultStroke: string | null;
  private defaultStrokePt: number;
  private idCounter = 0;
  private idGenerator: () => string;
  private math: VectorMathHooks;

  private pen: PenInternalState = {
    anchors: [],
    draggingAnchorIndex: null,
    closingDrag: false,
    altBroken: false,
    cursorMm: null,
    hoverCloseFirst: false,
  };

  private pencil: PencilInternalState = {
    active: false,
    points: [],
  };

  private selectedAnchors = new Set<number>();
  private directDrag: DirectSelectDragState | null = null;
  private directTarget: VectorPathNodeSpec | null = null;

  private lastEyedropperSample: EyedropperStylePatch | null = null;
  private hoveredEyedropperSample: EyedropperStylePatch | null = null;

  private shapeSides = 6;
  private starPoints = 5;
  private starInnerRatio = 0.45;
  private roundedCornerMm = 2.5;
  private shapeDrag: ShapeDragInternalState | null = null;

  private scissorsHover: ScissorsHoverPreview | null = null;
  private knife: FreehandDragState | null = null;
  private shapeBuilder: { mode: "merge" | "punch"; points: Point2D[] } | null = null;
  private transformDrag: FreeTransformDragState | null = null;

  constructor(options: VectorToolOptions = {}) {
    this.closeThresholdMm = options.closeThresholdMm ?? 2.2;
    this.dragHandleThresholdMm = options.dragHandleThresholdMm ?? 0.25;
    this.hitToleranceMm = options.hitToleranceMm ?? 1.8;
    this.pencilSmoothing = clamp(options.pencilSmoothing ?? 0.45, 0, 1);
    this.defaultFill = options.defaultFill ?? null;
    this.defaultStroke = options.defaultStroke ?? "#233044";
    this.defaultStrokePt = options.defaultStrokePt ?? 1.25;
    this.idGenerator = options.idGenerator ?? (() => `vpath_${++this.idCounter}`);
    this.math = options.math ?? {};
  }

  getTool(): VectorToolId {
    return this.tool;
  }

  setTool(next: VectorToolId): void {
    if (this.tool === next) return;
    this.resetTransient();
    this.tool = next;
  }

  setPencilSmoothing(strength: number): void {
    this.pencilSmoothing = clamp(strength, 0, 1);
  }

  getPencilSmoothing(): number {
    return this.pencilSmoothing;
  }

  setShapeDefaults(opts: { sides?: number; starPoints?: number; innerRadiusRatio?: number; cornerRadiusMm?: number }): void {
    if (opts.sides !== undefined) this.shapeSides = clamp(Math.round(opts.sides), 3, 24);
    if (opts.starPoints !== undefined) this.starPoints = clamp(Math.round(opts.starPoints), 3, 24);
    if (opts.innerRadiusRatio !== undefined) this.starInnerRatio = clamp(opts.innerRadiusRatio, 0.15, 0.9);
    if (opts.cornerRadiusMm !== undefined) this.roundedCornerMm = clamp(opts.cornerRadiusMm, 0, 20);
  }

  setDirectSelectTarget(node: VectorPathNodeSpec | null): void {
    if (this.directTarget?.id !== node?.id) {
      this.selectedAnchors.clear();
      this.directDrag = null;
    }
    this.directTarget = node;
  }

  getSelectedAnchorIndices(): number[] {
    return [...this.selectedAnchors].sort((a, b) => a - b);
  }

  getLastEyedropperSample(): EyedropperStylePatch | null {
    return this.lastEyedropperSample;
  }

  getHoveredEyedropperSample(): EyedropperStylePatch | null {
    return this.hoveredEyedropperSample;
  }

  resetTransient(): void {
    this.pen = {
      anchors: [],
      draggingAnchorIndex: null,
      closingDrag: false,
      altBroken: false,
      cursorMm: null,
      hoverCloseFirst: false,
    };
    this.pencil = { active: false, points: [] };
    this.directDrag = null;
    this.shapeDrag = null;
    this.hoveredEyedropperSample = null;
    this.scissorsHover = null;
    this.knife = null;
    this.shapeBuilder = null;
    this.transformDrag = null;
  }

  // ----------------- Live Preview Getters -----------------

  getPenPreview(): PenPreviewGeometry {
    const anchors = this.pen.anchors.map((a) => ({ ...a }));
    const segments = anchorsToCubicSegments(anchors, false);
    let rubberBand: CubicSegmentPreview | null = null;
    if (anchors.length >= 1 && this.pen.cursorMm && this.pen.draggingAnchorIndex === null) {
      const last = anchors[anchors.length - 1];
      const target: Point2D = this.pen.hoverCloseFirst ? [anchors[0].x, anchors[0].y] : this.pen.cursorMm;
      const c2: Point2D =
        this.pen.hoverCloseFirst && anchors[0].inX !== undefined && anchors[0].inY !== undefined
          ? [anchors[0].inX, anchors[0].inY]
          : target;
      rubberBand = {
        p0: [last.x, last.y],
        c1: [last.outX ?? last.x, last.outY ?? last.y],
        c2,
        p3: target,
      };
    }
    const handles: HandlePreview[] = anchors.map((a, idx) => ({
      anchorIndex: idx,
      anchor: [a.x, a.y],
      inHandle: a.inX !== undefined && a.inY !== undefined ? [a.inX, a.inY] : null,
      outHandle: a.outX !== undefined && a.outY !== undefined ? [a.outX, a.outY] : null,
      smooth: Boolean(a.smooth),
    }));
    return {
      active: anchors.length > 0,
      anchors,
      segments,
      rubberBand,
      handles,
      hoverCloseFirst: this.pen.hoverCloseFirst,
      cursorMm: this.pen.cursorMm ? [...this.pen.cursorMm] : null,
    };
  }

  getPencilPreview(): PencilPreviewGeometry {
    return {
      active: this.pencil.active,
      points: this.pencil.points.map((p) => [p[0], p[1]]),
      smoothing: this.pencilSmoothing,
    };
  }

  getShapePreview(): ShapeDrawPreviewGeometry | null {
    const s = this.shapeDrag;
    if (!s || !s.active) return null;
    const box = this.computeShapeBox(s);
    const builder = this.math.buildShapeAnchors ?? defaultBuildShapeAnchors;
    const { anchors, closed } = builder(s.kind, box, {
      sides: s.sides,
      innerRadiusRatio: s.innerRadiusRatio,
      cornerRadiusMm: s.cornerRadiusMm,
    });
    return {
      active: true,
      kind: s.kind,
      box,
      sides: s.sides,
      innerRadiusRatio: s.innerRadiusRatio,
      cornerRadiusMm: s.cornerRadiusMm,
      anchors,
      closed,
    };
  }

  getScissorsPreview(): ScissorsHoverPreview | null {
    return this.scissorsHover ? { ...this.scissorsHover } : null;
  }

  getKnifePreview(): KnifePreviewGeometry {
    return {
      active: this.knife !== null,
      points: this.knife?.points.map((p): Point2D => [p[0], p[1]]) ?? [],
      straight: this.knife?.straight ?? false,
    };
  }

  getShapeBuilderPreview(): ShapeBuilderPreviewGeometry {
    return {
      active: this.shapeBuilder !== null,
      mode: this.shapeBuilder?.mode ?? "merge",
      points: this.shapeBuilder?.points.map((p): Point2D => [p[0], p[1]]) ?? [],
    };
  }

  /** Handles and outline to draw; during a drag they follow the pending pose. */
  getFreeTransformPreview(target: FreeTransformTarget | null = null): FreeTransformPreviewGeometry | null {
    const drag = this.transformDrag;
    const base = drag?.target ?? target;
    if (!base) return null;
    const posed: FreeTransformTarget = { ...base, ...drag?.patch };
    const handles = freeTransformHandles(posed);
    const at = (id: FreeTransformHandle) => handles.find((h) => h.id === id)!.point;
    return {
      active: drag !== null,
      nodeId: base.id,
      mode: drag?.mode ?? null,
      handle: drag?.handle ?? null,
      handles,
      outline: [at("nw"), at("ne"), at("se"), at("sw")],
    };
  }

  // ----------------- Pointer & Keyboard Events -----------------

  onPointerDown(ptMm: Point2D, mods: PointerModifiers = {}, ctx: ToolPointerContext = {}): VectorToolAction {
    if (!Number.isFinite(ptMm[0]) || !Number.isFinite(ptMm[1])) return { kind: "none" };
    if (this.tool === "pen") return this.penPointerDown(ptMm, mods);
    if (this.tool === "pencil") return this.pencilPointerDown(ptMm);
    if (this.tool === "direct_select") return this.directSelectPointerDown(ptMm, mods, ctx);
    if (this.tool === "eyedropper") return this.eyedropperPointerDown(ctx);
    if (this.tool === "scissors") return this.scissorsPointerDown(ptMm, ctx);
    if (this.tool === "knife") {
      this.knife = { points: [[round3(ptMm[0]), round3(ptMm[1])]], straight: Boolean(mods.alt) };
      return { kind: "preview" };
    }
    if (this.tool === "shape_builder") {
      this.shapeBuilder = { mode: mods.alt ? "punch" : "merge", points: [[round3(ptMm[0]), round3(ptMm[1])]] };
      return { kind: "preview" };
    }
    if (this.tool === "free_transform") return this.freeTransformPointerDown(ptMm, mods, ctx);

    const shapeKind = shapeKindFromTool(this.tool);
    if (shapeKind) return this.shapePointerDown(shapeKind, ptMm, mods);
    return { kind: "none" };
  }

  onPointerMove(ptMm: Point2D, mods: PointerModifiers = {}, ctx: ToolPointerContext = {}): VectorToolAction {
    if (!Number.isFinite(ptMm[0]) || !Number.isFinite(ptMm[1])) return { kind: "none" };
    if (this.tool === "pen") return this.penPointerMove(ptMm, mods);
    if (this.tool === "pencil") return this.pencilPointerMove(ptMm);
    if (this.tool === "direct_select") return this.directSelectPointerMove(ptMm, mods);
    if (this.tool === "eyedropper") return this.eyedropperPointerMove(ctx);
    if (this.tool === "scissors") return this.scissorsPointerMove(ptMm, ctx);
    if (this.tool === "knife") return this.knifePointerMove(ptMm, mods);
    if (this.tool === "shape_builder") return this.shapeBuilderPointerMove(ptMm);
    if (this.tool === "free_transform") return this.freeTransformPointerMove(ptMm, mods);

    if (this.shapeDrag?.active) return this.shapePointerMove(ptMm, mods);
    return { kind: "none" };
  }

  onPointerUp(ptMm: Point2D, mods: PointerModifiers = {}, ctx: ToolPointerContext = {}): VectorToolAction {
    if (!Number.isFinite(ptMm[0]) || !Number.isFinite(ptMm[1])) return { kind: "none" };
    if (this.tool === "pen") return this.penPointerUp(ptMm, mods);
    if (this.tool === "pencil") return this.pencilPointerUp(ptMm);
    if (this.tool === "direct_select") return this.directSelectPointerUp(ptMm, mods, ctx);
    if (this.tool === "knife") return this.knifePointerUp(ptMm, mods);
    if (this.tool === "shape_builder") return this.shapeBuilderPointerUp(ptMm);
    if (this.tool === "free_transform") return this.freeTransformPointerUp(ptMm, mods);
    if (this.shapeDrag?.active) return this.shapePointerUp(ptMm, mods);
    return { kind: "none" };
  }

  onKeyDown(key: string, mods: PointerModifiers = {}, ctx: ToolPointerContext = {}): VectorToolAction {
    if (key === "Escape") {
      this.scissorsHover = null;
      if (this.shapeDrag?.active || this.pencil.active || this.knife || this.shapeBuilder || this.transformDrag) {
        this.resetTransient();
        return { kind: "cancel" };
      }
    }

    // Live sides/points adjustment during shape drag (Adobe Illustrator parity!)
    if (this.shapeDrag?.active && (this.shapeDrag.kind === "polygon" || this.shapeDrag.kind === "star")) {
      if (key === "ArrowUp") {
        this.shapeDrag.sides = clamp(this.shapeDrag.sides + 1, 3, 24);
        if (this.shapeDrag.kind === "polygon") this.shapeSides = this.shapeDrag.sides;
        else this.starPoints = this.shapeDrag.sides;
        return { kind: "preview" };
      }
      if (key === "ArrowDown") {
        this.shapeDrag.sides = clamp(this.shapeDrag.sides - 1, 3, 24);
        if (this.shapeDrag.kind === "polygon") this.shapeSides = this.shapeDrag.sides;
        else this.starPoints = this.shapeDrag.sides;
        return { kind: "preview" };
      }
    }

    if (this.tool === "pen") {
      if (key === "Alt" && this.pen.draggingAnchorIndex !== null) {
        this.pen.altBroken = true;
        return { kind: "preview" };
      }
      if (key === "Enter" || key === "Escape") {
        if (this.pen.anchors.length >= 2) {
          return this.commitPenPath(false);
        }
        if (this.pen.anchors.length > 0) {
          this.resetTransient();
          return { kind: "cancel" };
        }
        return { kind: "none" };
      }
      if ((key === "Backspace" || key === "Delete") && this.pen.anchors.length > 0) {
        this.pen.anchors.pop();
        this.pen.draggingAnchorIndex = null;
        this.pen.closingDrag = false;
        this.pen.hoverCloseFirst = false;
        return this.pen.anchors.length === 0 ? { kind: "cancel" } : { kind: "preview" };
      }
    }

    if (this.tool === "direct_select") {
      const target = ctx.targetPath ?? this.directTarget;
      if ((key === "Backspace" || key === "Delete") && target && this.selectedAnchors.size > 0) {
        const next = deleteAnchorsFromPath(target, this.selectedAnchors);
        if (next !== target) {
          this.directTarget = next;
          this.selectedAnchors.clear();
          return { kind: "update_path", node: next, commit: true };
        }
      }
      if (key === "Escape") {
        if (this.selectedAnchors.size > 0 || this.directDrag !== null) {
          this.selectedAnchors.clear();
          this.directDrag = null;
          return { kind: "cancel" };
        }
        return { kind: "none" };
      }
    }

    void mods;
    return { kind: "none" };
  }

  // ----------------- Pen Implementation -----------------

  private penPointerDown(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    const anchors = this.pen.anchors;
    this.pen.cursorMm = [round3(ptMm[0]), round3(ptMm[1])];
    this.pen.altBroken = Boolean(mods.alt);

    // Check close-path click on first anchor
    if (anchors.length >= 2 && dist(ptMm, [anchors[0].x, anchors[0].y]) <= this.closeThresholdMm) {
      this.pen.closingDrag = true;
      this.pen.draggingAnchorIndex = 0;
      this.pen.hoverCloseFirst = true;
      return { kind: "preview" };
    }

    let placed: Point2D = [round3(ptMm[0]), round3(ptMm[1])];
    if (mods.shift && anchors.length >= 1) {
      const prev = anchors[anchors.length - 1];
      placed = constrainAngle45([prev.x, prev.y], placed);
    }

    anchors.push({ x: placed[0], y: placed[1], smooth: false });
    this.pen.draggingAnchorIndex = anchors.length - 1;
    this.pen.closingDrag = false;
    this.pen.hoverCloseFirst = false;
    return { kind: "preview" };
  }

  private penPointerMove(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    this.pen.cursorMm = [round3(ptMm[0]), round3(ptMm[1])];

    if (this.pen.draggingAnchorIndex !== null) {
      const a = this.pen.anchors[this.pen.draggingAnchorIndex];
      if (!a) return { kind: "none" };
      if (mods.alt) this.pen.altBroken = true;

      let handlePt: Point2D = [round3(ptMm[0]), round3(ptMm[1])];
      if (mods.shift) {
        handlePt = constrainAngle45([a.x, a.y], handlePt);
      }

      const dx = handlePt[0] - a.x;
      const dy = handlePt[1] - a.y;
      if (Math.hypot(dx, dy) >= this.dragHandleThresholdMm) {
        a.outX = round3(a.x + dx);
        a.outY = round3(a.y + dy);
        if (!this.pen.altBroken) {
          a.inX = round3(a.x - dx);
          a.inY = round3(a.y - dy);
          a.smooth = true;
        } else {
          a.smooth = false;
        }
      }
      return { kind: "preview" };
    }

    if (this.pen.anchors.length >= 2) {
      const first = this.pen.anchors[0];
      this.pen.hoverCloseFirst = dist(ptMm, [first.x, first.y]) <= this.closeThresholdMm;
      return { kind: "preview" };
    }
    if (this.pen.anchors.length === 1) {
      return { kind: "preview" };
    }
    return { kind: "none" };
  }

  private penPointerUp(_ptMm: Point2D, _mods: PointerModifiers): VectorToolAction {
    if (this.pen.draggingAnchorIndex === null) return { kind: "none" };
    const wasClosing = this.pen.closingDrag;
    this.pen.draggingAnchorIndex = null;
    this.pen.closingDrag = false;
    this.pen.altBroken = false;
    if (wasClosing) {
      return this.commitPenPath(true);
    }
    return { kind: "preview" };
  }

  private commitPenPath(closed: boolean): VectorToolAction {
    const anchors = this.pen.anchors;
    if (anchors.length < 2) {
      this.resetTransient();
      return { kind: "cancel" };
    }
    const node = normalizeAnchorsToNode(anchors, closed, {
      id: this.idGenerator(),
      name: closed ? "Vector Shape" : "Vector Path",
      fill: closed ? this.defaultFill : null,
      stroke: this.defaultStroke,
      strokePt: this.defaultStrokePt,
    });
    this.resetTransient();
    return { kind: "commit_path", node };
  }

  // ----------------- Pencil Implementation -----------------

  private pencilPointerDown(ptMm: Point2D): VectorToolAction {
    this.pencil = { active: true, points: [[round3(ptMm[0]), round3(ptMm[1])]] };
    return { kind: "preview" };
  }

  private pencilPointerMove(ptMm: Point2D): VectorToolAction {
    if (!this.pencil.active) return { kind: "none" };
    const last = this.pencil.points[this.pencil.points.length - 1];
    if (!last || dist(last, ptMm) >= 0.25) {
      this.pencil.points.push([round3(ptMm[0]), round3(ptMm[1])]);
    }
    return { kind: "preview" };
  }

  private pencilPointerUp(ptMm: Point2D): VectorToolAction {
    if (!this.pencil.active) return { kind: "none" };
    const pts = this.pencil.points;
    const last = pts[pts.length - 1];
    if (!last || dist(last, ptMm) > 1e-4) {
      pts.push([round3(ptMm[0]), round3(ptMm[1])]);
    }
    this.pencil = { active: false, points: [] };
    if (pts.length < 2) return { kind: "cancel" };

    const fitFn = this.math.simplifyAndFitBezier ?? defaultSimplifyAndFitBezier;
    const anchors = fitFn(pts, this.pencilSmoothing);
    if (anchors.length < 2) return { kind: "cancel" };

    const node = normalizeAnchorsToNode(anchors, false, {
      id: this.idGenerator(),
      name: "Freehand Path",
      fill: null,
      stroke: this.defaultStroke,
      strokePt: this.defaultStrokePt,
    });
    return { kind: "commit_path", node };
  }

  // ----------------- Direct Selection Implementation -----------------

  private directSelectPointerDown(ptMm: Point2D, mods: PointerModifiers, ctx: ToolPointerContext): VectorToolAction {
    const target = ctx.targetPath ?? this.directTarget;
    if (!target || target.locked) return { kind: "none" };
    this.directTarget = target;
    const tol = ctx.hitToleranceMm ?? this.hitToleranceMm;
    const hit = hitTestVectorPath(target, ptMm, tol, this.selectedAnchors, this.math);

    if (!hit) {
      if (!mods.shift) this.selectedAnchors.clear();
      this.directDrag = null;
      return { kind: "preview" };
    }

    const startLocal = worldToNodeLocal(target, ptMm);

    if (hit.kind === "anchor") {
      if (mods.detail === 2) {
        const toggled = toggleAnchorSmooth(target, hit.anchorIndex);
        this.directTarget = toggled;
        this.selectedAnchors = new Set([hit.anchorIndex]);
        this.directDrag = null;
        return { kind: "update_path", node: toggled, commit: true };
      }
      if (mods.shift) {
        if (this.selectedAnchors.has(hit.anchorIndex)) this.selectedAnchors.delete(hit.anchorIndex);
        else this.selectedAnchors.add(hit.anchorIndex);
      } else if (!this.selectedAnchors.has(hit.anchorIndex)) {
        this.selectedAnchors = new Set([hit.anchorIndex]);
      }
      this.directDrag = {
        kind: "anchor",
        anchorIndex: hit.anchorIndex,
        startLocal,
        origNode: target,
      };
      return { kind: "preview" };
    }

    if (hit.kind === "handle") {
      this.selectedAnchors = new Set([hit.anchorIndex]);
      this.directDrag = {
        kind: "handle",
        anchorIndex: hit.anchorIndex,
        handle: hit.handle,
        startLocal,
        origNode: target,
      };
      return { kind: "preview" };
    }

    // Segment click -> insert midpoint/split anchor on the Bézier curve!
    const { node: splitNode, insertedIndex } = insertAnchorOnSegment(target, hit.segmentIndex, hit.t, this.math);
    if (insertedIndex >= 0) {
      this.directTarget = splitNode;
      this.selectedAnchors = new Set([insertedIndex]);
      this.directDrag = null;
      return { kind: "update_path", node: splitNode, commit: true };
    }
    return { kind: "none" };
  }

  private directSelectPointerMove(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    const drag = this.directDrag;
    if (!drag) return { kind: "none" };
    const orig = drag.origNode;
    let curLocal = worldToNodeLocal(orig, ptMm);
    const anchors = orig.anchors.map((a) => ({ ...a }));

    if (drag.kind === "anchor") {
      if (mods.shift) {
        curLocal = constrainAngle45(drag.startLocal, curLocal);
      }
      const dx = curLocal[0] - drag.startLocal[0];
      const dy = curLocal[1] - drag.startLocal[1];
      const movingIndices = this.selectedAnchors.size > 0 ? this.selectedAnchors : new Set([drag.anchorIndex]);
      for (const idx of movingIndices) {
        const a = anchors[idx];
        if (!a) continue;
        a.x = round3(a.x + dx);
        a.y = round3(a.y + dy);
        if (a.inX !== undefined && a.inY !== undefined) {
          a.inX = round3(a.inX + dx);
          a.inY = round3(a.inY + dy);
        }
        if (a.outX !== undefined && a.outY !== undefined) {
          a.outX = round3(a.outX + dx);
          a.outY = round3(a.outY + dy);
        }
      }
      const updated = { ...orig, anchors };
      this.directTarget = updated;
      return { kind: "update_path", node: updated, commit: false };
    }

    // Handle drag
    const a = anchors[drag.anchorIndex];
    if (!a || !drag.handle) return { kind: "none" };
    if (mods.shift) {
      curLocal = constrainAngle45([a.x, a.y], curLocal);
    }
    const hx = round3(curLocal[0]);
    const hy = round3(curLocal[1]);

    if (drag.handle === "out") {
      a.outX = hx;
      a.outY = hy;
      if (mods.alt) {
        a.smooth = false;
      } else if (a.smooth) {
        const vx = hx - a.x;
        const vy = hy - a.y;
        const vLen = Math.hypot(vx, vy);
        if (vLen > 1e-6) {
          const origA = orig.anchors[drag.anchorIndex];
          const oppLen =
            origA.inX !== undefined && origA.inY !== undefined
              ? Math.hypot(origA.inX - origA.x, origA.inY - origA.y)
              : vLen;
          const useLen = oppLen > 1e-6 ? oppLen : vLen;
          a.inX = round3(a.x - (vx / vLen) * useLen);
          a.inY = round3(a.y - (vy / vLen) * useLen);
        }
      }
    } else {
      a.inX = hx;
      a.inY = hy;
      if (mods.alt) {
        a.smooth = false;
      } else if (a.smooth) {
        const vx = hx - a.x;
        const vy = hy - a.y;
        const vLen = Math.hypot(vx, vy);
        if (vLen > 1e-6) {
          const origA = orig.anchors[drag.anchorIndex];
          const oppLen =
            origA.outX !== undefined && origA.outY !== undefined
              ? Math.hypot(origA.outX - origA.x, origA.outY - origA.y)
              : vLen;
          const useLen = oppLen > 1e-6 ? oppLen : vLen;
          a.outX = round3(a.x - (vx / vLen) * useLen);
          a.outY = round3(a.y - (vy / vLen) * useLen);
        }
      }
    }

    const updated = { ...orig, anchors };
    this.directTarget = updated;
    return { kind: "update_path", node: updated, commit: false };
  }

  private directSelectPointerUp(_ptMm: Point2D, _mods: PointerModifiers, _ctx: ToolPointerContext): VectorToolAction {
    if (!this.directDrag) return { kind: "none" };
    const finalNode = this.directTarget;
    const orig = this.directDrag.origNode;
    this.directDrag = null;
    if (finalNode && finalNode !== orig) {
      return { kind: "update_path", node: finalNode, commit: true };
    }
    return { kind: "none" };
  }

  // ----------------- Eyedropper Implementation -----------------

  private eyedropperPointerMove(ctx: ToolPointerContext): VectorToolAction {
    this.hoveredEyedropperSample = ctx.hoveredNode ? sampleNodeStyle(ctx.hoveredNode, ctx.theme) : null;
    return { kind: "preview" };
  }

  private eyedropperPointerDown(ctx: ToolPointerContext): VectorToolAction {
    if (!ctx.hoveredNode) return { kind: "none" };
    const patch = sampleNodeStyle(ctx.hoveredNode, ctx.theme);
    this.lastEyedropperSample = patch;
    this.hoveredEyedropperSample = patch;
    return { kind: "eyedropper_sample", patch };
  }

  // ----------------- Scissors Implementation -----------------

  private scissorsSnap(ptMm: Point2D, ctx: ToolPointerContext): ScissorsHoverPreview | null {
    const targets: readonly ScissorsCutTarget[] =
      ctx.cutTargets ?? (ctx.targetPath ? [ctx.targetPath as unknown as ScissorsCutTarget] : []);
    let bestDist = ctx.hitToleranceMm ?? this.hitToleranceMm;
    let best: ScissorsHoverPreview | null = null;
    for (const node of targets) {
      if (node.locked) continue;
      const parentMat = node.parentMatrix ?? IDENTITY;
      const det = parentMat[0] * parentMat[3] - parentMat[1] * parentMat[2];
      if (Math.abs(det) < 1e-12) continue;
      const invParent = invert(parentMat);
      const localPt = apply(invParent, ptMm);
      const invScale = Math.max(
        Math.hypot(invParent[0], invParent[1]),
        Math.hypot(invParent[2], invParent[3]),
      );
      const localTol = bestDist * invScale;
      const snap = nearestPointOnNode(node, localPt);
      if (!snap || !(snap.distMm <= localTol + 1e-9)) continue;
      const worldSnap = apply(parentMat, snap.point);
      const worldDist = dist(worldSnap, ptMm);
      // Later targets are in front, so they win ties
      if (!(worldDist <= bestDist + 1e-9)) continue;
      bestDist = worldDist;
      best = {
        nodeId: node.id,
        point: [round3(worldSnap[0]), round3(worldSnap[1])],
        atAnchor: snap.anchorIndex !== null,
      };
    }
    return best;
  }

  private scissorsPointerMove(ptMm: Point2D, ctx: ToolPointerContext): VectorToolAction {
    this.scissorsHover = this.scissorsSnap(ptMm, ctx);
    return { kind: "preview" };
  }

  private scissorsPointerDown(ptMm: Point2D, ctx: ToolPointerContext): VectorToolAction {
    const snap = this.scissorsSnap(ptMm, ctx);
    this.scissorsHover = null;
    return snap ? { kind: "scissors_cut", nodeId: snap.nodeId, pointMm: snap.point } : { kind: "none" };
  }

  // ----------------- Knife Implementation -----------------

  private knifePointerMove(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    if (!this.knife) return { kind: "none" };
    const { points } = this.knife;
    const p: Point2D = [round3(ptMm[0]), round3(ptMm[1])];
    if (mods.alt) {
      this.knife = { points: [points[0], mods.shift ? constrainAngle45(points[0], p) : p], straight: true };
    } else {
      this.knife.straight = false;
      if (dist(points[points.length - 1], p) >= 0.25) points.push(p);
    }
    return { kind: "preview" };
  }

  private knifePointerUp(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    if (!this.knife) return { kind: "none" };
    this.knifePointerMove(ptMm, mods);
    const { points, straight } = this.knife;
    this.knife = null;
    const end: Point2D = [round3(ptMm[0]), round3(ptMm[1])];
    if (!straight && dist(points[points.length - 1], end) > 0) points.push(end);
    const polylineMm = simplifyRDP(points, 0.05);
    const length = polylineMm.reduce((s, p, i) => (i ? s + dist(polylineMm[i - 1], p) : 0), 0);
    return !(length >= 0.5) ? { kind: "cancel" } : { kind: "knife_cut", polylineMm };
  }

  // ----------------- Shape Builder Implementation -----------------

  private shapeBuilderPointerMove(ptMm: Point2D): VectorToolAction {
    if (!this.shapeBuilder) return { kind: "none" };
    const { points } = this.shapeBuilder;
    const p: Point2D = [round3(ptMm[0]), round3(ptMm[1])];
    if (dist(points[points.length - 1], p) >= 0.25) points.push(p);
    return { kind: "preview" };
  }

  private shapeBuilderPointerUp(ptMm: Point2D): VectorToolAction {
    if (!this.shapeBuilder) return { kind: "none" };
    this.shapeBuilderPointerMove(ptMm);
    const { mode, points } = this.shapeBuilder;
    this.shapeBuilder = null;
    if (mode === "punch") return { kind: "shape_builder_punch", pointMm: points[0] };
    return { kind: "shape_builder_merge", polylineMm: points };
  }

  // ----------------- Free Transform Implementation -----------------

  private freeTransformPointerDown(ptMm: Point2D, mods: PointerModifiers, ctx: ToolPointerContext): VectorToolAction {
    const target = ctx.transformTarget;
    if (!target || target.locked) return { kind: "none" };
    const parentMat = target.parentMatrix ?? IDENTITY;
    const det = parentMat[0] * parentMat[3] - parentMat[1] * parentMat[2];
    if (Math.abs(det) < 1e-12) return { kind: "none" };
    const hit = hitFreeTransform(target, ptMm, ctx.hitToleranceMm ?? this.hitToleranceMm, mods);
    if (!hit) return { kind: "none" };
    const invParent = invert(parentMat);
    const startParentMm = apply(invParent, ptMm);
    this.transformDrag = { target, invParent, ...hit, startParentMm, patch: null };
    return { kind: "preview" };
  }

  private freeTransformPointerMove(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    const drag = this.transformDrag;
    if (!drag) return { kind: "none" };
    const nowParentMm = apply(drag.invParent, ptMm);
    drag.patch = freeTransformPose(drag.target, drag.mode, drag.handle, drag.startParentMm, nowParentMm, mods) ?? drag.patch;
    return drag.patch
      ? { kind: "free_transform", nodeId: drag.target.id, patch: drag.patch, commit: false }
      : { kind: "preview" };
  }

  private freeTransformPointerUp(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    const drag = this.transformDrag;
    if (!drag) return { kind: "none" };
    const nowParentMm = apply(drag.invParent, ptMm);
    const moved = drag.patch !== null || dist(nowParentMm, drag.startParentMm) > 1e-6;
    if (moved) this.freeTransformPointerMove(ptMm, mods);
    this.transformDrag = null;
    return drag.patch
      ? { kind: "free_transform", nodeId: drag.target.id, patch: drag.patch, commit: true }
      : { kind: "cancel" };
  }

  // ----------------- Shape Drag-Draw Implementation -----------------

  private shapePointerDown(kind: ShapeDrawKind, ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    const p: Point2D = [round3(ptMm[0]), round3(ptMm[1])];
    this.shapeDrag = {
      active: true,
      kind,
      startMm: p,
      nowMm: p,
      sides: kind === "star" ? this.starPoints : this.shapeSides,
      innerRadiusRatio: this.starInnerRatio,
      cornerRadiusMm: this.roundedCornerMm,
      constrainAspect: Boolean(mods.shift),
      fromCenter: Boolean(mods.alt),
    };
    return { kind: "preview" };
  }

  private shapePointerMove(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    if (!this.shapeDrag?.active) return { kind: "none" };
    this.shapeDrag.nowMm = [round3(ptMm[0]), round3(ptMm[1])];
    this.shapeDrag.constrainAspect = Boolean(mods.shift);
    this.shapeDrag.fromCenter = Boolean(mods.alt);
    return { kind: "preview" };
  }

  private shapePointerUp(ptMm: Point2D, mods: PointerModifiers): VectorToolAction {
    if (!this.shapeDrag?.active) return { kind: "none" };
    this.shapeDrag.nowMm = [round3(ptMm[0]), round3(ptMm[1])];
    this.shapeDrag.constrainAspect = Boolean(mods.shift);
    this.shapeDrag.fromCenter = Boolean(mods.alt);

    const s = this.shapeDrag;
    const rawBox = this.computeShapeBox(s);
    // If user clicked without dragging far, give a clean 20x20 mm default shape
    const isClick = rawBox.w < 0.8 && rawBox.h < 0.8;
    const box = isClick
      ? { x: round3(s.startMm[0] - 10), y: round3(s.startMm[1] - 10), w: 20, h: 20 }
      : rawBox;

    const builder = this.math.buildShapeAnchors ?? defaultBuildShapeAnchors;
    const { anchors, closed } = builder(s.kind, box, {
      sides: s.sides,
      innerRadiusRatio: s.innerRadiusRatio,
      cornerRadiusMm: s.cornerRadiusMm,
    });

    const labelMap: Record<ShapeDrawKind, string> = {
      polygon: `Polygon (${s.sides})`,
      star: `Star (${s.sides})`,
      rounded_rect: "Rounded Rect",
      bracket: "Bracket",
      callout: "Callout",
    };

    const node = normalizeAnchorsToNode(anchors, closed, {
      id: this.idGenerator(),
      name: labelMap[s.kind],
      fill: closed ? this.defaultFill : null,
      stroke: this.defaultStroke,
      strokePt: this.defaultStrokePt,
    });

    const meta = {
      shapeKind: s.kind,
      sides: s.sides,
      innerRadiusRatio: s.innerRadiusRatio,
      cornerRadiusMm: s.cornerRadiusMm,
    };
    this.shapeDrag = null;
    return { kind: "commit_path", node, meta };
  }

  private computeShapeBox(s: ShapeDragInternalState): { x: number; y: number; w: number; h: number } {
    let dx = s.nowMm[0] - s.startMm[0];
    let dy = s.nowMm[1] - s.startMm[1];
    if (s.constrainAspect) {
      const m = Math.max(Math.abs(dx), Math.abs(dy));
      dx = (dx < 0 ? -1 : 1) * m;
      dy = (dy < 0 ? -1 : 1) * m;
    }
    if (s.fromCenter) {
      const hw = Math.abs(dx);
      const hh = Math.abs(dy);
      return {
        x: round3(s.startMm[0] - hw),
        y: round3(s.startMm[1] - hh),
        w: round3(hw * 2),
        h: round3(hh * 2),
      };
    }
    const x0 = Math.min(s.startMm[0], s.startMm[0] + dx);
    const y0 = Math.min(s.startMm[1], s.startMm[1] + dy);
    return {
      x: round3(x0),
      y: round3(y0),
      w: round3(Math.abs(dx)),
      h: round3(Math.abs(dy)),
    };
  }
}
