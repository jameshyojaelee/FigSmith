// World transforms, bounds and ports (§3). Coordinates in mm, y down, clockwise degrees.
import type { Box, Cmd, ConnectorNode, Credit, FigSmithDocV1, GroupNode, Id, PathAnchor, Point, PosedNode, SceneNode, ShapeNode, Spine, TextNode, VectorPathNode } from "./types";
import { buildBracketPath, buildCalloutPath, buildPolygonPath, buildStarPath, pathBoundsMm } from "./vectorMath";

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

export type Mat = [number, number, number, number, number, number]; // a b c d e f
export const IDENTITY: Mat = [1, 0, 0, 1, 0, 0];

export function mul(m: Mat, n: Mat): Mat {
  return [
    m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1],
    m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
    m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5],
  ];
}
export function apply(m: Mat, p: Point): Point {
  return [m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]];
}
export function invert(m: Mat): Mat {
  const det = m[0] * m[3] - m[1] * m[2];
  if (det === 0) return IDENTITY;
  const a = m[3] / det, b = -m[1] / det, c = -m[2] / det, d = m[0] / det;
  return [a, b, c, d, -(a * m[4] + c * m[5]), -(b * m[4] + d * m[5])];
}
export function poseMatrix(n: {
  originMm: Point;
  rotationDeg: number;
  scale: number;
  scaleX?: number;
  scaleY?: number;
  skewXDeg?: number;
  skewYDeg?: number;
}): Mat {
  const r = (n.rotationDeg * Math.PI) / 180;
  if (n.scaleX === undefined && n.scaleY === undefined && !n.skewXDeg && !n.skewYDeg) {
    const c = Math.cos(r) * n.scale, s = Math.sin(r) * n.scale;
    return [c, s, -s, c, n.originMm[0], n.originMm[1]];
  }
  const cos = Math.cos(r);
  const sin = Math.sin(r);
  const sx = n.scale * (n.scaleX ?? 1);
  const sy = n.scale * (n.scaleY ?? 1);
  const tx = n.skewXDeg ? Math.tan((n.skewXDeg * Math.PI) / 180) : 0;
  const ty = n.skewYDeg ? Math.tan((n.skewYDeg * Math.PI) / 180) : 0;
  // Translate(originMm) * Rotate(rotationDeg) * Skew(skewXDeg, skewYDeg) * Scale(sx, sy)
  return [
    (cos - sin * ty) * sx,
    (sin + cos * ty) * sx,
    (cos * tx - sin) * sy,
    (sin * tx + cos) * sy,
    n.originMm[0],
    n.originMm[1],
  ];
}
/** Minimum singular scale of the linear part (for effective pt). */
export function minScale(m: Mat): number {
  const a = m[0], b = m[1], c = m[2], d = m[3];
  const s1 = a * a + b * b + c * c + d * d;
  const det = Math.abs(a * d - b * c);
  const disc = Math.sqrt(Math.max(0, s1 * s1 - 4 * det * det));
  return Math.sqrt(Math.max(0, (s1 - disc) / 2));
}

export function hasPose(n: SceneNode): n is PosedNode {
  return n.type !== "connector" && n.type !== "scale_bar";
}

export type ParentMap = Map<Id, { parent: Id | null; layer: Id }>;
export function parentMap(doc: FigSmithDocV1): ParentMap {
  const map: ParentMap = new Map();
  const walk = (id: Id, parent: Id | null, layer: Id) => {
    map.set(id, { parent, layer });
    const n = ownGet(doc.nodes, id);
    if (n?.type === "group") n.children.forEach((c) => walk(c, id, layer));
  };
  doc.layers.forEach((l) => l.roots.forEach((r) => walk(r, null, l.id)));
  return map;
}

/** Paint traversal order: layers back to front, depth first. */
export function paintOrder(doc: FigSmithDocV1): Id[] {
  const out: Id[] = [];
  const walk = (id: Id) => {
    out.push(id);
    const n = ownGet(doc.nodes, id);
    if (n?.type === "group") n.children.forEach(walk);
  };
  doc.layers.forEach((l) => l.roots.forEach(walk));
  return out;
}

export function worldMatrix(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Mat {
  const chain: SceneNode[] = [];
  let cur: Id | null = id;
  while (cur) {
    const n: SceneNode | undefined = ownGet(doc.nodes, cur);
    if (!n) break;
    chain.unshift(n);
    cur = pm.get(cur)?.parent ?? null;
  }
  let m: Mat = IDENTITY;
  for (const n of chain) if (hasPose(n)) m = mul(m, poseMatrix(n));
  return m;
}
export function parentWorld(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Mat {
  const p = pm.get(id)?.parent;
  return p ? worldMatrix(doc, p, pm) : IDENTITY;
}

// ---- Spines ----
export function cubic(p0: Point, c1: Point, c2: Point, p3: Point, t: number): Point {
  const u = 1 - t;
  return [
    u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
    u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
  ];
}
export type SpineSample = { pts: Point[]; cum: number[]; length: number };
export function sampleSpine(sp: Spine, perSeg = 48): SpineSample {
  const pts: Point[] = [sp.start];
  let prev = sp.start;
  for (const seg of sp.segments) {
    for (let i = 1; i <= perSeg; i++) pts.push(cubic(prev, seg.c1, seg.c2, seg.end, i / perSeg));
    prev = seg.end;
  }
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  return { pts, cum, length: cum[cum.length - 1] };
}
/** Point and unit tangent at arc length s. Normal "left" = [-dy, dx]. */
export function atLength(s: SpineSample, d: number): { p: Point; t: Point } {
  const L = s.length;
  d = Math.max(0, Math.min(L, d));
  let lo = 0, hi = s.cum.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (s.cum[mid] < d) lo = mid;
    else hi = mid;
  }
  const seg = s.cum[hi] - s.cum[lo] || 1;
  const f = (d - s.cum[lo]) / seg;
  const a = s.pts[lo], b = s.pts[hi];
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const len = Math.hypot(dx, dy) || 1;
  return { p: [a[0] + dx * f, a[1] + dy * f], t: [dx / len, dy / len] };
}

// ---- Bounds ----
export const PLATE_ASPECT = 85.48 / 127.76;

export function iconHeight(widthMm: number, credit: Pick<Credit, "viewBox"> | undefined): number {
  const vb = credit?.viewBox ?? [128, 128];
  return (widthMm * vb[1]) / vb[0];
}

export type TextMeasurer = (text: string, fontPt: number, bold: boolean, italic: boolean) => number; // width mm
export const approxMeasure: TextMeasurer = (text, fontPt, bold) => text.length * fontPt * 0.3528 * (bold ? 0.58 : 0.54);
let measurer: TextMeasurer = approxMeasure;
export function setTextMeasurer(m: TextMeasurer) {
  measurer = m;
}
export function measureText(text: string, fontPt: number, bold: boolean, italic: boolean): number {
  return measurer(text, fontPt, bold, italic);
}

/** Lines of a text node (explicit LF breaks), each a list of runs. */
export type TextLineRun = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: string };

export function textLines(n: TextNode): TextLineRun[][] {
  const lines: TextLineRun[][] = [[]];
  for (const r of n.runs) {
    const parts = r.text.split("\n");
    parts.forEach((part, i) => {
      if (i > 0) lines.push([]);
      if (part) lines[lines.length - 1].push({ ...r, text: part });
    });
  }
  return lines;
}

function measureRunWidthMm(
  text: string,
  fontPt: number,
  bold: boolean,
  italic: boolean,
  baseline: "normal" | "sub" | "super",
  letterSpacingEm = 0,
): number {
  const pt = baseline === "normal" ? fontPt : fontPt * 0.7;
  const base = measureText(text, pt, bold, italic);
  if (!letterSpacingEm || text.length === 0) return base;
  return base + letterSpacingEm * (pt * (25.4 / 72)) * text.length;
}

/** Word-wrap lines of a text node to fit within `boxWidthMm` (preserving explicit LF breaks, run styles, and keeping cross-run words intact). */
export function wrapTextLines(n: TextNode, boxWidthMm: number | undefined = n.boxWidthMm): TextLineRun[][] {
  const rawLines = textLines(n);
  if (!boxWidthMm || boxWidthMm <= 0) return rawLines;
  const ls = n.letterSpacingEm ?? 0;
  const out: TextLineRun[][] = [];

  const pushMerged = (line: TextLineRun[], run: TextLineRun) => {
    const prev = line[line.length - 1];
    if (prev && prev.bold === run.bold && prev.italic === run.italic && prev.baseline === run.baseline && prev.ink === run.ink) {
      prev.text += run.text;
    } else {
      line.push({ ...run });
    }
  };

  type WrapAtom = { isSpace: boolean; runs: TextLineRun[]; widthMm: number };

  for (const rawLine of rawLines) {
    if (rawLine.length === 0) {
      out.push([]);
      continue;
    }
    const atoms: WrapAtom[] = [];
    for (const r of rawLine) {
      const tokens = r.text.split(/(\s+)/).filter((t) => t.length > 0);
      for (const tok of tokens) {
        const isSpace = /^\s+$/.test(tok);
        const tokW = measureRunWidthMm(tok, n.fontPt, r.bold, r.italic, r.baseline, ls);
        const seg: TextLineRun = { ...r, text: tok };
        const prev = atoms[atoms.length - 1];
        if (prev && prev.isSpace === isSpace) {
          pushMerged(prev.runs, seg);
          prev.widthMm += tokW;
        } else {
          atoms.push({ isSpace, runs: [seg], widthMm: tokW });
        }
      }
    }

    let curLine: TextLineRun[] = [];
    let curW = 0;

    for (const atom of atoms) {
      if (curLine.length > 0 && !atom.isSpace && curW + atom.widthMm > boxWidthMm + 1e-6) {
        // Trim trailing whitespace from finished line
        while (curLine.length > 0 && /^\s+$/.test(curLine[curLine.length - 1].text)) {
          curLine.pop();
        }
        if (curLine.length > 0) {
          curLine[curLine.length - 1].text = curLine[curLine.length - 1].text.replace(/\s+$/, "");
        }
        out.push(curLine);
        curLine = [];
        curW = 0;
      }
      if (curLine.length === 0 && atom.isSpace) continue;
      for (const seg of atom.runs) pushMerged(curLine, seg);
      curW += atom.widthMm;
    }
    out.push(curLine);
  }
  return out;
}

export function textLocalBox(n: TextNode): Box {
  const em = n.fontPt * (25.4 / 72);
  const ls = n.letterSpacingEm ?? 0;
  const lh = n.lineHeight ?? 1.2;
  const lines = n.boxWidthMm ? wrapTextLines(n, n.boxWidthMm) : textLines(n);
  let w = 0;
  for (const line of lines) {
    let lw = 0;
    for (const r of line) lw += measureRunWidthMm(r.text, n.fontPt, r.bold, r.italic, r.baseline, ls);
    w = Math.max(w, lw);
  }
  if (n.boxWidthMm) w = Math.max(w, n.boxWidthMm);
  const h = em * lh * (lines.length - 1) + em * 1.0;
  const x = n.align === "left" ? 0 : n.align === "center" ? -w / 2 : -w;
  // Origin is the first baseline at the alignment anchor.
  return { x, y: -em * 0.8, w, h };
}

// ---- Path sampling (for Text-on-Path & Path Repeats) ----
const CIRCLE_K = 0.5522847498;

export function anchorsToPathCmds(anchors: readonly PathAnchor[], closed: boolean): Cmd[] {
  if (anchors.length === 0) return [];
  const cmds: Cmd[] = [["M", anchors[0].x, anchors[0].y]];
  const segCount = closed ? anchors.length : anchors.length - 1;
  for (let i = 0; i < segCount; i++) {
    const a = anchors[i];
    const b = anchors[(i + 1) % anchors.length];
    const hasOut = a.outX !== undefined && a.outY !== undefined && (Math.abs(a.outX - a.x) > 1e-6 || Math.abs(a.outY - a.y) > 1e-6);
    const hasIn = b.inX !== undefined && b.inY !== undefined && (Math.abs(b.inX - b.x) > 1e-6 || Math.abs(b.inY - b.y) > 1e-6);
    if (hasOut || hasIn) {
      cmds.push(["C", a.outX ?? a.x, a.outY ?? a.y, b.inX ?? b.x, b.inY ?? b.y, b.x, b.y]);
    } else {
      cmds.push(["L", b.x, b.y]);
    }
  }
  if (closed) cmds.push(["Z"]);
  return cmds;
}

export function shapeOrPathLocalCmds(n: ShapeNode | VectorPathNode): Cmd[] {
  if (n.type === "vector_path") {
    const cmds = anchorsToPathCmds(n.anchors, n.closed);
    if (n.subpaths) {
      for (const sp of n.subpaths) {
        if (sp.anchors.length > 0) cmds.push(...anchorsToPathCmds(sp.anchors, sp.closed));
      }
    }
    return cmds;
  }
  const w = n.widthMm;
  const h = n.heightMm;
  const cornerR = n.cornerRadiusMm ?? n.radiusMm;
  switch (n.kind) {
    case "rect": {
      const r = Math.min(cornerR, w / 2, h / 2);
      if (r <= 0) return [["M", 0, 0], ["L", w, 0], ["L", w, h], ["L", 0, h], ["Z"]];
      const k = CIRCLE_K * r;
      return [
        ["M", r, 0], ["L", w - r, 0], ["C", w - r + k, 0, w, r - k, w, r],
        ["L", w, h - r], ["C", w, h - r + k, w - r + k, h, w - r, h],
        ["L", r, h], ["C", r - k, h, 0, h - r + k, 0, h - r],
        ["L", 0, r], ["C", 0, r - k, r - k, 0, r, 0], ["Z"],
      ];
    }
    case "ellipse": {
      const cx = w / 2, cy = h / 2, rx = w / 2, ry = h / 2;
      const kx = CIRCLE_K * rx, ky = CIRCLE_K * ry;
      return [
        ["M", cx + rx, cy],
        ["C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry],
        ["C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy],
        ["C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry],
        ["C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy],
        ["Z"],
      ];
    }
    case "line":
      return [["M", 0, 0], ["L", w, h]];
    case "polygon":
      return anchorsToPathCmds(buildPolygonPath(n.sides ?? 6, w, h), true);
    case "star":
      return anchorsToPathCmds(buildStarPath(n.sides ?? 5, n.innerRadiusRatio ?? 0.45, w, h), true);
    case "callout":
      return anchorsToPathCmds(buildCalloutPath(w, h, cornerR > 0 ? cornerR : 2.5), true);
    case "bracket":
      return anchorsToPathCmds(buildBracketPath("curly", w, h), false);
  }
}

export type PathArcSample = { pts: Point[]; cum: number[]; isJump?: boolean[]; length: number };

export function sampleCmdsArcLength(cmds: readonly Cmd[], perCubic = 32): PathArcSample {
  const pts: Point[] = [];
  const isJump: boolean[] = [];
  let cur: Point = [0, 0];
  let subStart: Point = [0, 0];
  for (const c of cmds) {
    if (c[0] === "M") {
      cur = [c[1], c[2]];
      subStart = cur;
      isJump.push(pts.length > 0);
      pts.push(cur);
    } else if (c[0] === "L") {
      cur = [c[1], c[2]];
      isJump.push(false);
      pts.push(cur);
    } else if (c[0] === "C") {
      const p0 = cur, c1: Point = [c[1], c[2]], c2: Point = [c[3], c[4]], p3: Point = [c[5], c[6]];
      for (let i = 1; i <= perCubic; i++) {
        isJump.push(false);
        pts.push(cubic(p0, c1, c2, p3, i / perCubic));
      }
      cur = p3;
    } else if (c[0] === "Z") {
      if (Math.hypot(subStart[0] - cur[0], subStart[1] - cur[1]) > 1e-6) {
        isJump.push(false);
        pts.push(subStart);
        cur = subStart;
      }
    }
  }
  const cum: number[] = [];
  if (pts.length > 0) cum.push(0);
  for (let i = 1; i < pts.length; i++) {
    const segLen = isJump[i] ? 0 : Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    cum.push(cum[i - 1] + segLen);
  }
  return { pts, cum, isJump, length: cum[cum.length - 1] ?? 0 };
}

export function sampleAtDistance(sample: PathArcSample, distMm: number): { point: Point; tangent: Point; angleDeg: number } {
  if (sample.pts.length === 0) return { point: [0, 0], tangent: [1, 0], angleDeg: 0 };
  if (sample.pts.length === 1 || sample.length <= 1e-9) return { point: sample.pts[0], tangent: [1, 0], angleDeg: 0 };
  const d = Math.max(0, Math.min(sample.length, distMm));
  let lo = 0, hi = sample.cum.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (sample.cum[mid] < d) lo = mid;
    else hi = mid;
  }
  // Never interpolate across M (moveto) jumps or zero-length segments
  if (sample.isJump?.[hi] || sample.cum[hi] - sample.cum[lo] <= 1e-12) {
    let idx = hi;
    while (idx < sample.pts.length - 1 && (sample.isJump?.[idx + 1] || sample.cum[idx + 1] - sample.cum[idx] <= 1e-12)) {
      idx++;
    }
    if (idx < sample.pts.length - 1 && !sample.isJump?.[idx + 1] && sample.cum[idx + 1] - sample.cum[idx] > 1e-12) {
      lo = idx;
      hi = idx + 1;
    } else {
      idx = lo;
      while (idx > 0 && (sample.isJump?.[idx] || sample.cum[idx] - sample.cum[idx - 1] <= 1e-12)) {
        idx--;
      }
      if (idx > 0 && !sample.isJump?.[idx] && sample.cum[idx] - sample.cum[idx - 1] > 1e-12) {
        lo = idx - 1;
        hi = idx;
      }
    }
  }
  const seg = sample.cum[hi] - sample.cum[lo] || 1;
  const f = Math.max(0, Math.min(1, (d - sample.cum[lo]) / seg));
  const a = sample.pts[lo], b = sample.pts[hi];
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const len = Math.hypot(dx, dy) || 1;
  const tx = dx / len, ty = dy / len;
  return {
    point: [a[0] + dx * f, a[1] + dy * f],
    tangent: [tx, ty],
    angleDeg: (Math.atan2(ty, tx) * 180) / Math.PI,
  };
}

export function transformCmds(m: Mat, cmds: readonly Cmd[]): Cmd[] {
  return cmds.map((c) => {
    if (c[0] === "Z") return c;
    if (c[0] === "C") {
      const a = apply(m, [c[1], c[2]]), b = apply(m, [c[3], c[4]]), d = apply(m, [c[5], c[6]]);
      return ["C", a[0], a[1], b[0], b[1], d[0], d[1]];
    }
    const p = apply(m, [c[1], c[2]]);
    return [c[0], p[0], p[1]];
  });
}

/** Sample world-mm point and unit tangent along a VectorPathNode or ShapeNode at normalized t in [0, 1]. */
export function samplePathPointAndTangent(
  doc: FigSmithDocV1,
  pathId: Id,
  t: number,
  pm: ParentMap = parentMap(doc),
): { point: Point; tangent: Point; angleDeg: number; totalLengthMm: number } | null {
  const n = ownGet(doc.nodes, pathId);
  if (!n || (n.type !== "vector_path" && n.type !== "shape")) return null;
  const lb = localBox(doc, n);
  const m = mul(worldMatrix(doc, pathId, pm), localFlipMatrix(lb, n.flipX, n.flipY));
  const worldCmds = transformCmds(m, shapeOrPathLocalCmds(n));
  const sample = sampleCmdsArcLength(worldCmds);
  const clamped = Math.max(0, Math.min(1, t));
  const res = sampleAtDistance(sample, clamped * sample.length);
  return { ...res, totalLengthMm: sample.length };
}

/** Single-instance local bounding box of a GroupNode (honoring panel, clipChildId, symbolRef, and children). */
export function groupBaseLocalBox(doc: FigSmithDocV1, n: GroupNode): Box {
  if (n.panel) return { ...n.panel.frame };
  if (n.clipChildId) {
    const clipChild = ownGet(doc.nodes, n.clipChildId);
    if (clipChild && hasPose(clipChild)) {
      return transformBox(poseMatrix(clipChild), localBox(doc, clipChild));
    }
  }
  let acc: Box | null = null;
  const sym = n.symbolRef ? ownGet(doc.symbols, n.symbolRef) : undefined;
  if (sym) {
    acc = { x: 0, y: 0, w: sym.widthMm, h: sym.heightMm };
  }
  for (const c of n.children) {
    const child = ownGet(doc.nodes, c);
    if (!child) continue;
    const b = hasPose(child) ? transformBox(poseMatrix(child), localBox(doc, child)) : null;
    if (b) acc = acc ? union(acc, b) : b;
  }
  return acc ?? { x: 0, y: 0, w: 0, h: 0 };
}

/** World-space instance matrices for a GroupNode with `repeat` (used by worldBounds and hitTest). */
export function repeatInstanceWorldMatrices(
  doc: FigSmithDocV1,
  n: GroupNode,
  pm: ParentMap = parentMap(doc),
): Mat[] {
  const base = groupBaseLocalBox(doc, n);
  const wm = worldMatrix(doc, n.id, pm);
  const gm = mul(wm, localFlipMatrix(base, n.flipX, n.flipY));
  if (!n.repeat) return [gm];
  const mats: Mat[] = [];
  if (n.repeat.kind === "radial") {
    const count = n.repeat.count;
    const radius = n.repeat.radiusMm;
    const startDeg = n.repeat.startAngleDeg ?? 0;
    const rotateItems = n.repeat.rotateItems ?? true;
    for (let i = 0; i < count; i++) {
      const angleDeg = startDeg + (360 * i) / count;
      const rad = (angleDeg * Math.PI) / 180;
      const itemM = poseMatrix({ originMm: [Math.cos(rad) * radius, Math.sin(rad) * radius], rotationDeg: rotateItems ? angleDeg : 0, scale: 1 });
      mats.push(mul(gm, itemM));
    }
  } else if (n.repeat.kind === "grid") {
    const { rows, cols, gapXMm, gapYMm } = n.repeat;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        mats.push(mul(gm, [1, 0, 0, 1, c * gapXMm, r * gapYMm]));
      }
    }
  } else if (n.repeat.kind === "path") {
    const pathNode = ownGet(doc.nodes, n.repeat.pathId);
    if (!pathNode || (pathNode.type !== "vector_path" && pathNode.type !== "shape")) return [gm];
    const plb = localBox(doc, pathNode);
    const pmMat = mul(worldMatrix(doc, pathNode.id, pm), localFlipMatrix(plb, pathNode.flipX, pathNode.flipY));
    const worldCmds = transformCmds(pmMat, shapeOrPathLocalCmds(pathNode));
    const closed = pathNode.type === "vector_path" ? pathNode.closed : pathNode.kind !== "line" && pathNode.kind !== "bracket";
    const sample = sampleCmdsArcLength(worldCmds);
    const count = n.repeat.count;
    const alignTangent = n.repeat.alignTangent ?? true;
    const pWorld = parentWorld(doc, n.id, pm);
    const pScale = Math.hypot(pWorld[0], pWorld[1]);
    const flipM = localFlipMatrix(base, n.flipX, n.flipY);
    for (let i = 0; i < count; i++) {
      const t = closed ? i / count : count > 1 ? i / (count - 1) : 0.5;
      const pt = sampleAtDistance(sample, t * sample.length);
      if (alignTangent) {
        const instM = mul(
          poseMatrix({
            originMm: pt.point,
            rotationDeg: pt.angleDeg,
            scale: n.scale * pScale,
            scaleX: n.scaleX,
            scaleY: n.scaleY,
            skewXDeg: n.skewXDeg,
            skewYDeg: n.skewYDeg,
          }),
          flipM,
        );
        mats.push(instM);
      } else {
        mats.push([gm[0], gm[1], gm[2], gm[3], pt.point[0], pt.point[1]]);
      }
    }
  }
  return mats.length > 0 ? mats : [gm];
}

/** Local (pre-pose) bounding box of a posed node. */
export function localBox(doc: FigSmithDocV1, n: PosedNode): Box {
  switch (n.type) {
    case "icon":
      return { x: 0, y: 0, w: n.widthMm, h: iconHeight(n.widthMm, ownGet(doc.attribution, n.iconId)) };
    case "microplate":
      return { x: 0, y: 0, w: n.widthMm, h: n.widthMm * PLATE_ASPECT };
    case "labware":
    case "shape":
    case "linked_panel":
      return { x: 0, y: 0, w: n.widthMm, h: n.heightMm };
    case "vector_path": {
      let acc: Box = pathBoundsMm(n.anchors, n.closed);
      if (n.subpaths && n.subpaths.length > 0) {
        for (const sp of n.subpaths) {
          if (sp.anchors.length === 0) continue;
          const sb = pathBoundsMm(sp.anchors, sp.closed);
          acc = n.anchors.length === 0 && acc.w === 0 && acc.h === 0 ? sb : union(acc, sb);
        }
      }
      return { x: acc.x, y: acc.y, w: acc.w, h: acc.h };
    }
    case "text":
      return textLocalBox(n);
    case "parametric_membrane":
    case "parametric_dna": {
      const pad = n.type === "parametric_membrane" ? n.thicknessMm / 2 : n.amplitudeMm;
      const s = sampleSpine(n.spine, 16);
      const b = boundsOf(s.pts);
      return { x: b.x - pad, y: b.y - pad, w: b.w + 2 * pad, h: b.h + 2 * pad };
    }
    case "group":
      return groupBaseLocalBox(doc, n);
  }
}

export function boundsOf(pts: Point[]): Box {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) {
    if (x < x0) x0 = x;
    if (y < y0) y0 = y;
    if (x > x1) x1 = x;
    if (y > y1) y1 = y;
  }
  if (!Number.isFinite(x0)) return { x: 0, y: 0, w: 0, h: 0 };
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}
export function corners(b: Box): Point[] {
  return [[b.x, b.y], [b.x + b.w, b.y], [b.x + b.w, b.y + b.h], [b.x, b.y + b.h]];
}
export function transformBox(m: Mat, b: Box): Box {
  return boundsOf(corners(b).map((p) => apply(m, p)));
}
export function union(a: Box, b: Box): Box {
  const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y);
  return { x, y, w: Math.max(a.x + a.w, b.x + b.w) - x, h: Math.max(a.y + a.h, b.y + b.h) - y };
}
export function intersects(a: Box, b: Box): boolean {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}
export function interArea(a: Box, b: Box): number {
  const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
  const h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
  return w > 0 && h > 0 ? w * h : 0;
}

const PORT_ALIAS: Record<string, string> = {
  N: "north", north: "N",
  E: "east", east: "E",
  S: "south", south: "S",
  W: "west", west: "W",
};

/** Local flip matrix around the center of a local bounding box (keeps bounds invariant). */
export function localFlipMatrix(b: Box, flipX?: boolean, flipY?: boolean): Mat {
  if (!flipX && !flipY) return IDENTITY;
  const sx = flipX ? -1 : 1;
  const sy = flipY ? -1 : 1;
  const tx = flipX ? 2 * b.x + b.w : 0;
  const ty = flipY ? 2 * b.y + b.h : 0;
  return [sx, 0, 0, sy, tx, ty];
}

/** Standard + manifest ports of a node in world mm. */
export function nodePorts(doc: FigSmithDocV1, id: Id, pm?: ParentMap): { name: Id; point: Point }[] {
  const n = ownGet(doc.nodes, id);
  if (!n || !hasPose(n)) return [];
  const b = localBox(doc, n);
  const m = mul(worldMatrix(doc, id, pm), localFlipMatrix(b, n.flipX, n.flipY));
  if (n.type === "icon") {
    const c = ownGet(doc.attribution, n.iconId);
    const vb = c?.viewBox ?? [128, 128];
    const k = n.widthMm / vb[0];
    const ports = c?.ports?.length ? c.ports : [
      { name: "N", x: vb[0] / 2, y: 0 }, { name: "E", x: vb[0], y: vb[1] / 2 },
      { name: "S", x: vb[0] / 2, y: vb[1] }, { name: "W", x: 0, y: vb[1] / 2 },
    ];
    return ports.map((p) => ({ name: p.name, point: apply(m, [p.x * k, p.y * k]) }));
  }
  return [
    { name: "N", point: apply(m, [b.x + b.w / 2, b.y]) },
    { name: "E", point: apply(m, [b.x + b.w, b.y + b.h / 2]) },
    { name: "S", point: apply(m, [b.x + b.w / 2, b.y + b.h]) },
    { name: "W", point: apply(m, [b.x, b.y + b.h / 2]) },
  ];
}
export function portPoint(doc: FigSmithDocV1, id: Id, port: Id, pm?: ParentMap): Point | null {
  const ports = nodePorts(doc, id, pm);
  const exact = ports.find((p) => p.name === port);
  if (exact) return exact.point;
  const alt = ownGet(PORT_ALIAS, port);
  return alt ? ports.find((p) => p.name === alt)?.point ?? null : null;
}

export function connectorEnds(doc: FigSmithDocV1, c: ConnectorNode, pm?: ParentMap): [Point, Point] | null {
  const a = portPoint(doc, c.from.nodeId, c.from.port, pm);
  const b = portPoint(doc, c.to.nodeId, c.to.port, pm);
  return a && b ? [a, b] : null;
}

/** World AABB of any node. */
export function worldBounds(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Box | null {
  const n = ownGet(doc.nodes, id);
  if (!n) return null;
  if (n.type === "connector") {
    const e = connectorEnds(doc, n, pm);
    return e ? boundsOf(e) : null;
  }
  if (n.type === "scale_bar") {
    const pb = worldBounds(doc, n.panelId, pm);
    return pb ? { x: pb.x, y: pb.y + pb.h - 6, w: Math.min(20, pb.w), h: 6 } : null;
  }
  if (n.type === "text" && n.pathId) {
    const pathNode = ownGet(doc.nodes, n.pathId);
    if (pathNode && (pathNode.type === "vector_path" || pathNode.type === "shape")) {
      const plb = localBox(doc, pathNode);
      const pmMat = mul(worldMatrix(doc, pathNode.id, pm), localFlipMatrix(plb, pathNode.flipX, pathNode.flipY));
      const worldCmds = transformCmds(pmMat, shapeOrPathLocalCmds(pathNode));
      const sample = sampleCmdsArcLength(worldCmds, 16);
      const pb = boundsOf(sample.pts);
      const em = n.fontPt * (25.4 / 72) * Math.max(0.01, minScale(worldMatrix(doc, id, pm)));
      return { x: pb.x - em, y: pb.y - em, w: pb.w + 2 * em, h: pb.h + 2 * em };
    }
  }
  if (n.type === "group") {
    if (n.panel) {
      return transformBox(worldMatrix(doc, id, pm), n.panel.frame);
    }
    if (n.clipChildId) {
      const clipBox = worldBounds(doc, n.clipChildId, pm);
      if (clipBox) return clipBox;
    }
    if (n.repeat) {
      const base = groupBaseLocalBox(doc, n);
      const mats = repeatInstanceWorldMatrices(doc, n, pm);
      let acc: Box | null = null;
      for (const im of mats) {
        const b = transformBox(im, base);
        acc = acc ? union(acc, b) : b;
      }
      return acc ?? transformBox(worldMatrix(doc, id, pm), base);
    }
    let acc: Box | null = null;
    const sym = n.symbolRef ? ownGet(doc.symbols, n.symbolRef) : undefined;
    if (sym) {
      acc = transformBox(worldMatrix(doc, id, pm), { x: 0, y: 0, w: sym.widthMm, h: sym.heightMm });
    }
    for (const c of n.children) {
      const cb = worldBounds(doc, c, pm);
      if (cb) acc = acc ? union(acc, cb) : cb;
    }
    return acc ?? transformBox(worldMatrix(doc, id, pm), groupBaseLocalBox(doc, n));
  }
  return transformBox(worldMatrix(doc, id, pm), localBox(doc, n));
}
