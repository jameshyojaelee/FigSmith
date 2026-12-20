// Scene → ordered world-mm display list (TypeScript engine; mirrors §5 `frame`).
// Text is emitted as positioned runs because glyph outlines come from the Rust
// core (harfrust + Arimo/STIX) once figsmith-wasm exposes `frame`.
import { arrowHead, barHead, circle, dnaPaths, ellipse, labwarePaths, membranePaths, platePaths, polyline, rect, type LocalPath } from "../bio/primitives";
import { apply, connectorEnds, hasPose, minScale, parentMap, poseMatrix, worldMatrix, mul, IDENTITY, textLines, type Mat, type ParentMap } from "../scene/geometry";
import type { Cmd, ConnectorNode, FigSmithDocV1, Hex, Id, Paint, Point, SceneNode, Theme, Well } from "../scene/types";
import { PT_TO_MM } from "../scene/registry";

export type PathDraw = { op: "path"; id: Id; path: Cmd[]; fill: Hex | null; stroke: Hex | null; strokePt: number; dash?: number[]; ui?: boolean };
export type SpriteDraw = { op: "sprite"; id: Id; key: string; iconId: Id; box: { x: number; y: number; w: number; h: number }; rotationDeg: number; recolor: RecolorSpec | null; media?: string };
export type TextRunDraw = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: Hex; math: boolean };
export type TextDraw = { op: "text"; id: Id; at: Point; rotationDeg: number; scale: number; fontPt: number; align: "left" | "center" | "right"; lines: TextRunDraw[][] };
export type PushDraw = {
  op: "push";
  opacity: number;
  clip: Point[] | null;
  groupId?: string;
  groupName?: string;
  isLayer?: boolean;
};
export type PopDraw = { op: "pop" };
export type LocalDraw = PathDraw | SpriteDraw | TextDraw | PushDraw | PopDraw;

/** How studio-harmonized icons map data-bio-token fills onto theme slots. */
export type RecolorSpec = { primary: Hex; secondary: Hex; accent: Hex; highlight: Hex; slot: Hex; neutral: Hex; stroke: Hex };

export function resolvePaint(theme: Theme, p: Paint): Hex {
  if (p.startsWith("#")) return p;
  if (p === "stroke") return theme.stroke;
  const i = Number(p.slice(4)) - 1;
  return theme.slots[i] ?? theme.stroke;
}

const MATH_RE = /[Ͱ-Ͽ←-⇿∀-⋿±×÷∞≤≥µ]/;

function txPath(m: Mat, cmds: Cmd[]): Cmd[] {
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
function rotationOf(m: Mat): number {
  return (Math.atan2(m[1], m[0]) * 180) / Math.PI;
}
function scaleOf(m: Mat): number {
  return Math.hypot(m[0], m[1]);
}

export type Recolorer = (theme: Theme, overrides: Partial<Record<string, Hex>>) => RecolorSpec;

export type DisplayOptions = {
  recolor: Recolorer;
  mediaFor: (sourceId: Id) => { sha256: string } | null;
};

export function buildDisplayList(doc: FigSmithDocV1, opts: DisplayOptions): LocalDraw[] {
  const out: LocalDraw[] = [];
  const pm = parentMap(doc);
  const theme = doc.theme;
  const paint = (p: Paint) => resolvePaint(theme, p);

  const emitPaths = (id: Id, m: Mat, paths: LocalPath[], scalePt: number) => {
    for (const p of paths) out.push({ op: "path", id, path: txPath(m, p.path), fill: p.fill, stroke: p.stroke, strokePt: p.strokePt * scalePt, dash: p.dash?.map((d) => d * scalePt) });
  };

  const drawNode = (id: Id, parent: Mat, inheritedVisible: boolean) => {
    const n = doc.nodes[id];
    if (!n) return;
    const visible = inheritedVisible && n.visible;
    if (!visible) return;
    const m = hasPose(n) ? mul(parent, poseMatrix(n)) : parent;
    const s = scaleOf(m);
    const needsPush = n.opacity < 1;
    if (needsPush) out.push({ op: "push", opacity: n.opacity, clip: null });
    switch (n.type) {
      case "icon": {
        const credit = doc.attribution[n.iconId];
        const vb = credit?.viewBox ?? [128, 128];
        const h = (n.widthMm * vb[1]) / vb[0];
        const tl = apply(m, [0, 0]);
        const isProtectedVerbatim = credit?.normalization_tier === "PreserveVerbatimSanitized" && credit?.source !== "Imported Vector SVG";
        const recolor = n.style === "studio" && !isProtectedVerbatim ? opts.recolor(theme, n.overrides) : null;
        const key = `${credit?.sha256_norm ?? n.iconId}|${recolor ? Object.values(recolor).join("") : "orig"}`;
        out.push({ op: "sprite", id, key, iconId: n.iconId, box: { x: tl[0], y: tl[1], w: n.widthMm * s, h: h * s }, rotationDeg: rotationOf(m), recolor });
        break;
      }
      case "parametric_membrane":
        emitPaths(id, m, membranePaths(n, paint(n.head), paint(n.tail)), s);
        break;
      case "parametric_dna":
        emitPaths(id, m, dnaPaths(n.spine, n.pitchMm, n.amplitudeMm, n.rungs, paint(n.strands[0]), paint(n.strands[1])), s);
        break;
      case "microplate": {
        const fill = (w: Well) => (w.fill ? paint(w.fill) : theme.slots[0]);
        emitPaths(id, m, platePaths(n.format, n.widthMm, n.wells.length ? n.wells : [], fill, theme.stroke), s);
        break;
      }
      case "labware": {
        const lw = labwarePaths(n.kind, n.widthMm, n.heightMm, n.fraction, paint(n.liquid), theme.stroke);
        out.push({ op: "push", opacity: 1, clip: lw.clip.clip.map((p) => apply(m, p)) });
        emitPaths(id, m, lw.clip.paths, s);
        out.push({ op: "pop" });
        emitPaths(id, m, lw.paths, s);
        break;
      }
      case "shape": {
        const path = n.kind === "rect" ? rect(0, 0, n.widthMm, n.heightMm, n.radiusMm) : n.kind === "ellipse" ? ellipse(n.widthMm / 2, n.heightMm / 2, n.widthMm / 2, n.heightMm / 2) : polyline([[0, 0], [n.widthMm, n.heightMm]]);
        out.push({ op: "path", id, path: txPath(m, path), fill: n.fill && n.kind !== "line" ? paint(n.fill) : null, stroke: n.stroke ? paint(n.stroke) : null, strokePt: n.strokePt * s });
        break;
      }
      case "text": {
        const lines = textLines(n).map((line) => line.map((r) => ({ text: r.text, bold: r.bold, italic: r.italic, baseline: r.baseline, ink: paint(r.ink as Paint), math: MATH_RE.test(r.text) })));
        out.push({ op: "text", id, at: apply(m, [0, 0]), rotationDeg: rotationOf(m), scale: s, fontPt: n.fontPt, align: n.align, lines });
        break;
      }
      case "linked_panel": {
        const media = opts.mediaFor(n.sourceId);
        const tl = apply(m, [0, 0]);
        if (media) {
          out.push({ op: "sprite", id, key: `media|${media.sha256}`, iconId: "", media: media.sha256, box: { x: tl[0], y: tl[1], w: n.widthMm * s, h: n.heightMm * s }, rotationDeg: rotationOf(m), recolor: null });
        } else {
          // Missing media: overlay-only placeholder (never exported, FIG-011 reports it).
          const hatch: Cmd[] = [];
          for (let x = -n.heightMm; x < n.widthMm; x += 3) hatch.push(["M", Math.max(0, x), Math.max(0, -x)], ["L", Math.min(n.widthMm, x + n.heightMm), Math.min(n.heightMm, n.widthMm - x)]);
          out.push({ op: "path", id, path: txPath(m, rect(0, 0, n.widthMm, n.heightMm)), fill: "#F1F5F9", stroke: "#94A3B8", strokePt: 0.5, ui: true });
          out.push({ op: "path", id, path: txPath(m, hatch), fill: null, stroke: "#CBD5E1", strokePt: 0.4, ui: true });
        }
        break;
      }
      case "group": {
        if (n.panel) {
          const f = n.panel.frame;
          out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: `Panel ${n.panel.letter}`, isLayer: true });
          out.push({ op: "push", opacity: 1, clip: [[f.x, f.y], [f.x + f.w, f.y], [f.x + f.w, f.y + f.h], [f.x, f.y + f.h]].map((p) => apply(m, p as Point)) });
          n.children.forEach((c) => drawNode(c, m, visible));
          out.push({ op: "pop" });
          const at = apply(m, [f.x + n.panel.offsetMm[0], f.y + n.panel.offsetMm[1]]);
          out.push({ op: "text", id, at, rotationDeg: rotationOf(m), scale: s, fontPt: n.panel.labelPt, align: "left", lines: [[{ text: n.panel.letter, bold: true, italic: false, baseline: "normal", ink: theme.stroke === "#E2E8F0" ? "#E2E8F0" : "#000000", math: false }]] });
          out.push({ op: "pop" });
        } else {
          out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: n.name });
          n.children.forEach((c) => drawNode(c, m, visible));
          out.push({ op: "pop" });
        }
        break;
      }
      case "connector":
        drawConnector(doc, n, pm, paint, out);
        break;
      case "scale_bar": {
        const panel = doc.nodes[n.panelId];
        const src = panel?.type === "linked_panel" ? doc.provenance[panel.sourceId] : undefined;
        const media = src?.history[src.history.length - 1]?.media;
        if (!panel || panel.type !== "linked_panel" || !media?.umPerPx || !media.nativePx) break;
        const pmx = worldMatrix(doc, panel.id, pm);
        const wLocal = (n.lengthUm / media.umPerPx) * (panel.widthMm / media.nativePx[0]);
        const ink = paint(n.ink);
        const [ix, iy] = n.insetMm;
        const x0 = n.corner.endsWith("l") ? ix : panel.widthMm - ix - wLocal;
        const y0 = n.corner.startsWith("t") ? iy + n.fontPt * PT_TO_MM * 1.4 : panel.heightMm - iy;
        out.push({ op: "path", id, path: txPath(pmx, polyline([[x0, y0], [x0 + wLocal, y0]])), fill: null, stroke: ink, strokePt: n.strokePt * scaleOf(pmx) });
        const label = formatLength(n.lengthUm, n.unit);
        out.push({ op: "text", id, at: apply(pmx, [x0 + wLocal / 2, y0 - n.strokePt * PT_TO_MM - 0.6]), rotationDeg: rotationOf(pmx), scale: scaleOf(pmx), fontPt: n.fontPt, align: "center", lines: [[{ text: label, bold: true, italic: false, baseline: "normal", ink, math: false }]] });
        break;
      }
    }
    if (needsPush) out.push({ op: "pop" });
  };

  for (const layer of doc.layers) {
    if (!layer.visible) continue;
    out.push({ op: "push", opacity: 1, clip: null, groupId: `layer-${layer.id}`, groupName: layer.name, isLayer: true });
    for (const r of layer.roots) drawNode(r, IDENTITY, true);
    out.push({ op: "pop" });
  }
  return out;
}

export function formatLength(lengthUm: number, unit: "nm" | "µm" | "mm"): string {
  const v = unit === "nm" ? lengthUm * 1000 : unit === "mm" ? lengthUm / 1000 : lengthUm;
  return `${Number(v.toFixed(3))} ${unit}`;
}

const OUTWARD: Record<string, Point> = { N: [0, -1], S: [0, 1], E: [1, 0], W: [-1, 0] };

export function connectorPath(doc: FigSmithDocV1, c: ConnectorNode, pm: ParentMap = parentMap(doc)): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } | null {
  const ends = connectorEnds(doc, c, pm);
  if (!ends) return null;
  const raw = route(c, ends[0], ends[1]);
  // Stand-off: connectors stop short of text labels so arrowheads and inhibition bars never touch glyphs.
  const a = doc.nodes[c.from.nodeId]?.type === "text" ? toward(raw.a, raw.tangentFrom, TEXT_STANDOFF_MM) : raw.a;
  const b = doc.nodes[c.to.nodeId]?.type === "text" ? toward(raw.b, raw.tangentTo, TEXT_STANDOFF_MM) : raw.b;
  return a === raw.a && b === raw.b ? raw : route(c, a, b);
}
const TEXT_STANDOFF_MM = 0.8;
function toward(p: Point, q: Point, d: number): Point {
  const [ux, uy] = norm([q[0] - p[0], q[1] - p[1]]);
  return [p[0] + ux * d, p[1] + uy * d];
}
function route(c: ConnectorNode, a: Point, b: Point): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } {
  if (c.route === "straight") return { a, b, path: polyline([a, b]), tangentFrom: b, tangentTo: a };
  if (c.route === "orthogonal") {
    const mx = (a[0] + b[0]) / 2;
    return { a, b, path: polyline([a, [mx, a[1]], [mx, b[1]], b]), tangentFrom: [mx, a[1]], tangentTo: [mx, b[1]] };
  }
  const d = Math.hypot(b[0] - a[0], b[1] - a[1]) / 3;
  const dirA = OUTWARD[c.from.port] ?? norm([b[0] - a[0], b[1] - a[1]]);
  const dirB = OUTWARD[c.to.port] ?? norm([a[0] - b[0], a[1] - b[1]]);
  const c1: Point = [a[0] + dirA[0] * d, a[1] + dirA[1] * d];
  const c2: Point = [b[0] + dirB[0] * d, b[1] + dirB[1] * d];
  return { a, b, path: [["M", a[0], a[1]], ["C", c1[0], c1[1], c2[0], c2[1], b[0], b[1]]], tangentFrom: c1, tangentTo: c2 };
}
function norm(p: Point): Point {
  const l = Math.hypot(p[0], p[1]) || 1;
  return [p[0] / l, p[1] / l];
}

function drawConnector(doc: FigSmithDocV1, c: ConnectorNode, pm: ParentMap, paint: (p: Paint) => Hex, out: LocalDraw[]) {
  const geo = connectorPath(doc, c, pm);
  if (!geo) return;
  const ink = paint(c.stroke);
  const head = Math.max(1.4, c.strokePt * PT_TO_MM * 5);
  out.push({ op: "path", id: c.id, path: geo.path, fill: null, stroke: ink, strokePt: c.strokePt, dash: c.kind === "transport" ? [c.strokePt * 4, c.strokePt * 3] : undefined });
  const { a, b } = geo;
  switch (c.kind) {
    case "activation":
    case "transport":
      out.push({ op: "path", id: c.id, path: arrowHead(b, lastBefore(geo.path, b), head), fill: ink, stroke: null, strokePt: 0 });
      break;
    case "inhibition":
      out.push({ op: "path", id: c.id, path: barHead(b, lastBefore(geo.path, b), head), fill: null, stroke: ink, strokePt: c.strokePt * 1.6 });
      break;
    case "catalysis":
      out.push({ op: "path", id: c.id, path: circle(b[0], b[1], head * 0.4), fill: "#FFFFFF", stroke: ink, strokePt: c.strokePt });
      break;
    case "bidirectional":
      out.push({ op: "path", id: c.id, path: arrowHead(b, lastBefore(geo.path, b), head), fill: ink, stroke: null, strokePt: 0 });
      out.push({ op: "path", id: c.id, path: arrowHead(a, firstAfter(geo.path, a), head), fill: ink, stroke: null, strokePt: 0 });
      break;
    case "binding":
      break;
  }
}
function lastBefore(path: Cmd[], b: Point): Point {
  const last = path[path.length - 1];
  if (last[0] === "C") return [last[3], last[4]];
  const prev = path[path.length - 2];
  if (prev && prev[0] !== "Z") {
    const p: Point = prev[0] === "C" ? [prev[5], prev[6]] : [prev[1], prev[2]];
    if (p[0] !== b[0] || p[1] !== b[1]) return p;
  }
  return [b[0] - 1, b[1]];
}
function firstAfter(path: Cmd[], a: Point): Point {
  const n = path[1];
  if (!n || n[0] === "Z") return [a[0] + 1, a[1]];
  return n[0] === "C" ? [n[1], n[2]] : [n[1], n[2]];
}

/** Effective print pt of a text node (nominal × accumulated minimum singular scale). */
export function effectivePt(doc: FigSmithDocV1, id: Id, nominal: number, pm?: ParentMap): number {
  return nominal * minScale(worldMatrix(doc, id, pm));
}
export type { SceneNode };
