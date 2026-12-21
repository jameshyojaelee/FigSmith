// World transforms, bounds and ports (§3). Coordinates in mm, y down, clockwise degrees.
import type { Box, ConnectorNode, Credit, FigSmithDocV1, Id, Point, PosedNode, SceneNode, Spine } from "./types";
import { pathBoundsMm } from "./vectorMath";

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
export function poseMatrix(n: { originMm: Point; rotationDeg: number; scale: number }): Mat {
  const r = (n.rotationDeg * Math.PI) / 180;
  const c = Math.cos(r) * n.scale, s = Math.sin(r) * n.scale;
  return [c, s, -s, c, n.originMm[0], n.originMm[1]];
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
    const n = doc.nodes[id];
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
    const n = doc.nodes[id];
    if (n?.type === "group") n.children.forEach(walk);
  };
  doc.layers.forEach((l) => l.roots.forEach(walk));
  return out;
}

export function worldMatrix(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Mat {
  const chain: SceneNode[] = [];
  let cur: Id | null = id;
  while (cur) {
    const n: SceneNode | undefined = doc.nodes[cur];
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
export function textLines(n: Extract<SceneNode, { type: "text" }>) {
  const lines: { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: string }[][] = [[]];
  for (const r of n.runs) {
    const parts = r.text.split("\n");
    parts.forEach((part, i) => {
      if (i > 0) lines.push([]);
      if (part) lines[lines.length - 1].push({ ...r, text: part });
    });
  }
  return lines;
}
export function textLocalBox(n: Extract<SceneNode, { type: "text" }>): Box {
  const em = n.fontPt * (25.4 / 72);
  const lines = textLines(n);
  let w = 0;
  for (const line of lines) {
    let lw = 0;
    for (const r of line) lw += measureText(r.text, r.baseline === "normal" ? n.fontPt : n.fontPt * 0.7, r.bold, r.italic);
    w = Math.max(w, lw);
  }
  const h = em * 1.2 * (lines.length - 1) + em * 1.0;
  const x = n.align === "left" ? 0 : n.align === "center" ? -w / 2 : -w;
  // Origin is the first baseline at the alignment anchor.
  return { x, y: -em * 0.8, w, h };
}

/** Local (pre-pose) bounding box of a posed node. */
export function localBox(doc: FigSmithDocV1, n: PosedNode): Box {
  switch (n.type) {
    case "icon":
      return { x: 0, y: 0, w: n.widthMm, h: iconHeight(n.widthMm, doc.attribution[n.iconId]) };
    case "microplate":
      return { x: 0, y: 0, w: n.widthMm, h: n.widthMm * PLATE_ASPECT };
    case "labware":
    case "shape":
    case "linked_panel":
      return { x: 0, y: 0, w: n.widthMm, h: n.heightMm };
    case "vector_path": {
      const b = pathBoundsMm(n.anchors, n.closed);
      return { x: b.x, y: b.y, w: b.w, h: b.h };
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
    case "group": {
      if (n.panel) return { ...n.panel.frame };
      let acc: Box | null = null;
      for (const c of n.children) {
        const child = doc.nodes[c];
        if (!child) continue;
        const b = hasPose(child) ? transformBox(poseMatrix(child), localBox(doc, child)) : null;
        if (b) acc = acc ? union(acc, b) : b;
      }
      return acc ?? { x: 0, y: 0, w: 0, h: 0 };
    }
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
  const n = doc.nodes[id];
  if (!n || !hasPose(n)) return [];
  const b = localBox(doc, n);
  const m = mul(worldMatrix(doc, id, pm), localFlipMatrix(b, n.flipX, n.flipY));
  if (n.type === "icon") {
    const c = doc.attribution[n.iconId];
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
  const alt = PORT_ALIAS[port];
  return alt ? ports.find((p) => p.name === alt)?.point ?? null : null;
}

export function connectorEnds(doc: FigSmithDocV1, c: ConnectorNode, pm?: ParentMap): [Point, Point] | null {
  const a = portPoint(doc, c.from.nodeId, c.from.port, pm);
  const b = portPoint(doc, c.to.nodeId, c.to.port, pm);
  return a && b ? [a, b] : null;
}

/** World AABB of any node. */
export function worldBounds(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Box | null {
  const n = doc.nodes[id];
  if (!n) return null;
  if (n.type === "connector") {
    const e = connectorEnds(doc, n, pm);
    return e ? boundsOf(e) : null;
  }
  if (n.type === "scale_bar") {
    const pb = worldBounds(doc, n.panelId, pm);
    return pb ? { x: pb.x, y: pb.y + pb.h - 6, w: Math.min(20, pb.w), h: 6 } : null;
  }
  return transformBox(worldMatrix(doc, id, pm), localBox(doc, n));
}
