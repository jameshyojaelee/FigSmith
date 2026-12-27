// Hit testing, drag math and magnetic guides for the overlay layer.
import { mm3 } from "../scene/canonical";
import {
  apply,
  connectorEnds,
  connectorPath,
  corners,
  groupBaseLocalBox,
  hasPose,
  invert,
  localBox,
  nodePorts,
  paintOrder,
  parentMap,
  parentWorld,
  repeatInstanceWorldMatrices,
  sampleCmdsArcLength,
  worldBounds,
  worldMatrix,
  type ParentMap,
} from "../scene/geometry";
import type { Box, FigSmithDocV1, Id, Point, SceneNode } from "../scene/types";

/** Frontmost hit (children before parents). Locked/hidden layers are skipped. */
export function hitTest(doc: FigSmithDocV1, p: Point, tolMm: number): Id | null {
  const pm = parentMap(doc);
  const hiddenLayer = new Set(doc.layers.filter((l) => !l.visible || l.locked).map((l) => l.id));
  const order = paintOrder(doc).reverse();
  for (const id of order) {
    const n = doc.nodes[id];
    if (!n || !n.visible || hiddenLayer.has(pm.get(id)?.layer ?? "")) continue;
    if (!ancestorsVisible(doc, id, pm)) continue;
    if (n.type === "connector") {
      const hitTol = tolMm + n.strokePt * 0.35;
      const geo = connectorPath(doc, n, pm);
      if (geo) {
        const pts = sampleCmdsArcLength(geo.path, 16).pts;
        for (let i = 0; i < pts.length - 1; i++) {
          if (distToSeg(p, pts[i], pts[i + 1]) <= hitTol) return id;
        }
        continue;
      }
      const e = connectorEnds(doc, n, pm);
      if (e && distToSeg(p, e[0], e[1]) <= hitTol) return id;
      continue;
    }
    if (n.type === "scale_bar") continue;
    if (n.type === "group" && !n.panel && !n.symbolRef && !n.repeat) continue; // plain groups select via children
    let hit = false;
    if (n.type === "group" && n.repeat) {
      const base = groupBaseLocalBox(doc, n);
      const mats = repeatInstanceWorldMatrices(doc, n, pm);
      for (const im of mats) {
        const inv = invert(im);
        const q = apply(inv, p);
        const t = tolMm * Math.hypot(inv[0], inv[1]);
        if (q[0] >= base.x - t && q[0] <= base.x + base.w + t && q[1] >= base.y - t && q[1] <= base.y + base.h + t) {
          hit = true;
          break;
        }
      }
    } else if (n.type === "text" && n.pathId) {
      const wb = worldBounds(doc, id, pm);
      if (wb && p[0] >= wb.x - tolMm && p[0] <= wb.x + wb.w + tolMm && p[1] >= wb.y - tolMm && p[1] <= wb.y + wb.h + tolMm) {
        hit = true;
      }
    } else {
      const inv = invert(worldMatrix(doc, id, pm));
      const q = apply(inv, p);
      const b = localBox(doc, n);
      const t = tolMm * Math.hypot(inv[0], inv[1]);
      if (q[0] >= b.x - t && q[0] <= b.x + b.w + t && q[1] >= b.y - t && q[1] <= b.y + b.h + t) {
        hit = true;
      }
    }
    if (hit) {
      // Bubble up to the outermost unlocked non-panel GroupNode (Illustrator group selection ergonomics)
      let top = id;
      let cur = pm.get(id)?.parent ?? null;
      while (cur) {
        const g = doc.nodes[cur];
        if (g?.type === "group" && g.panel === null && !g.locked) top = cur;
        cur = pm.get(cur)?.parent ?? null;
      }
      return top;
    }
  }
  return null;
}
function ancestorsVisible(doc: FigSmithDocV1, id: Id, pm: ParentMap): boolean {
  let cur = pm.get(id)?.parent ?? null;
  while (cur) {
    if (!doc.nodes[cur]?.visible) return false;
    cur = pm.get(cur)?.parent ?? null;
  }
  return true;
}
export function distToSeg(p: Point, a: Point, b: Point): number {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const l2 = dx * dx + dy * dy || 1;
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
}

/** World polygon of a node's (possibly rotated) local box. */
export function worldOutline(doc: FigSmithDocV1, id: Id, pm?: ParentMap): Point[] | null {
  const n = doc.nodes[id];
  if (!n) return null;
  if (!hasPose(n) || (n.type === "group" && n.repeat) || (n.type === "text" && n.pathId)) {
    const b = worldBounds(doc, id, pm);
    return b ? corners(b) : null;
  }
  const m = worldMatrix(doc, id, pm);
  return corners(localBox(doc, n)).map((c) => apply(m, c));
}

/** Move a posed node by a world-space delta (converted into its parent frame). */
export function movedNode(doc: FigSmithDocV1, n: SceneNode, dWorld: Point, pm: ParentMap): SceneNode {
  if (!hasPose(n)) return n;
  const inv = invert(parentWorld(doc, n.id, pm));
  const d: Point = [inv[0] * dWorld[0] + inv[2] * dWorld[1], inv[1] * dWorld[0] + inv[3] * dWorld[1]];
  return { ...n, originMm: [mm3(n.originMm[0] + d[0]), mm3(n.originMm[1] + d[1])] } as SceneNode;
}

export type Guide = { axis: "x" | "y"; at: number; from: number; to: number };

/** Magnetic edges/centers within `snapMm` (4 CSS px at current zoom). */
export function snap(doc: FigSmithDocV1, moving: Box, exclude: Set<Id>, snapMm: number, pm: ParentMap): { dx: number; dy: number; guides: Guide[] } {
  const xs: { v: number; b: Box }[] = [], ys: { v: number; b: Box }[] = [];
  const page: Box = { x: 0, y: 0, w: doc.artboard.widthMm, h: doc.artboard.heightMm };
  const consider = (b: Box) => {
    xs.push({ v: b.x, b }, { v: b.x + b.w / 2, b }, { v: b.x + b.w, b });
    ys.push({ v: b.y, b }, { v: b.y + b.h / 2, b }, { v: b.y + b.h, b });
  };
  consider(page);
  for (const id of Object.keys(doc.nodes)) {
    if (exclude.has(id)) continue;
    const n = doc.nodes[id];
    if (!n.visible || n.type === "connector" || n.type === "scale_bar") continue;
    const b = worldBounds(doc, id, pm);
    if (b) consider(b);
  }
  const mx = [moving.x, moving.x + moving.w / 2, moving.x + moving.w];
  const my = [moving.y, moving.y + moving.h / 2, moving.y + moving.h];
  let bestX: { d: number; at: number; b: Box } | null = null, bestY: { d: number; at: number; b: Box } | null = null;
  for (const c of xs) for (const v of mx) {
    const d = c.v - v;
    if (Math.abs(d) <= snapMm && (!bestX || Math.abs(d) < Math.abs(bestX.d))) bestX = { d, at: c.v, b: c.b };
  }
  for (const c of ys) for (const v of my) {
    const d = c.v - v;
    if (Math.abs(d) <= snapMm && (!bestY || Math.abs(d) < Math.abs(bestY.d))) bestY = { d, at: c.v, b: c.b };
  }
  const guides: Guide[] = [];
  if (bestX) guides.push({ axis: "x", at: bestX.at, from: Math.min(moving.y, bestX.b.y), to: Math.max(moving.y + moving.h, bestX.b.y + bestX.b.h) });
  if (bestY) guides.push({ axis: "y", at: bestY.at, from: Math.min(moving.x, bestY.b.x), to: Math.max(moving.x + moving.w, bestY.b.x + bestY.b.w) });
  return { dx: bestX?.d ?? 0, dy: bestY?.d ?? 0, guides };
}

/** Nearest port to a world point on a node. */
export function nearestPort(doc: FigSmithDocV1, id: Id, p: Point): { name: Id; point: Point } | null {
  let best: { name: Id; point: Point } | null = null, bd = Infinity;
  for (const port of nodePorts(doc, id)) {
    const d = Math.hypot(port.point[0] - p[0], port.point[1] - p[1]);
    if (d < bd) {
      bd = d;
      best = port;
    }
  }
  return best;
}

/** Deepest panel frame containing a world point. */
export function panelAt(doc: FigSmithDocV1, p: Point): Id | null {
  for (const n of Object.values(doc.nodes)) {
    if (n.type !== "group" || !n.panel || n.locked) continue;
    const b = worldBounds(doc, n.id);
    if (b && p[0] >= b.x && p[0] <= b.x + b.w && p[1] >= b.y && p[1] <= b.y + b.h) return n.id;
  }
  return null;
}
export function toLocal(doc: FigSmithDocV1, parentId: Id | null, p: Point): Point {
  if (!parentId) return [mm3(p[0]), mm3(p[1])];
  const q = apply(invert(worldMatrix(doc, parentId)), p);
  return [mm3(q[0]), mm3(q[1])];
}
