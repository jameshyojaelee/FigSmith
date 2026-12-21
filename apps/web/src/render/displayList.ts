// Scene → ordered world-mm display list (TypeScript engine; mirrors §5 `frame`).
// Rich paints (linear/radial gradients, focal points, alpha, hatch patterns, clips,
// soft drop shadows, flips, subtle chroma tint, all 9 SBGN connectors + badges) are
// transformed once into world mm and lowered 1:1 by CanvasRenderer.ts and exportFigure.ts.
import {
  arrowHead,
  barHead,
  circle,
  DEFAULT_DROP_SHADOW,
  diamondHead,
  dnaRenderOps,
  ellipse,
  labwarePaths,
  membraneRenderOps,
  necessaryBarHead,
  openTriangleHead,
  plateRenderOps,
  polyline,
  rect,
  type LocalOp,
  type LocalPath,
  type RichPaint,
  type ShadowSpec,
} from "../bio/primitives";
import { hexToOklab, oklabToHex } from "../color/color";
import type { EvaluatedFrame, NodeMotionState } from "../motion/types";
import {
  apply,
  connectorEnds,
  hasPose,
  IDENTITY,
  intersects,
  localBox,
  localFlipMatrix,
  measureText,
  minScale,
  mul,
  parentMap,
  poseMatrix,
  textLines,
  transformBox,
  worldBounds,
  worldMatrix,
  type Mat,
  type ParentMap,
} from "../scene/geometry";
import { PT_TO_MM } from "../scene/registry";
import type { Box, Cmd, ConnectorNode, FigSmithDocV1, Hex, Id, Paint, PathAnchor, Point, SceneNode, StrokeMarker, Theme, Well } from "../scene/types";
import { buildBracketPath, buildCalloutPath, buildPolygonPath, buildStarPath } from "../scene/vectorMath";

export type { RichPaint, ShadowSpec } from "../bio/primitives";

export type PathDraw = {
  op: "path";
  id: Id;
  path: Cmd[];
  fill: Hex | null;
  fillPaint?: RichPaint | null;
  fillOpacity?: number;
  stroke: Hex | null;
  strokePt: number;
  strokeOpacity?: number;
  strokeCap?: "round" | "butt" | "square";
  strokeJoin?: "miter" | "round" | "bevel";
  dash?: number[];
  dashOffset?: number;
  shadow?: ShadowSpec | null;
  ui?: boolean;
};

export type SpriteDraw = {
  op: "sprite";
  id: Id;
  key: string;
  iconId: Id;
  box: { x: number; y: number; w: number; h: number };
  rotationDeg: number;
  flipX?: boolean;
  flipY?: boolean;
  recolor: RecolorSpec | null;
  tintHex?: Hex | null;
  tintAmount?: number;
  shadow?: ShadowSpec | null;
  media?: string;
};

export type TextRunDraw = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: Hex; math: boolean };
export type TextDraw = { op: "text"; id: Id; at: Point; rotationDeg: number; scale: number; fontPt: number; align: "left" | "center" | "right"; lines: TextRunDraw[][] };
export type PushDraw = {
  op: "push";
  opacity: number;
  clip: Point[] | null;
  clipCmds?: Cmd[] | null;
  clipRect?: Box | null;
  shadow?: ShadowSpec | null;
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

/**
 * Optional 0–25% chroma-only Oklab tint for original shaded artwork (§3).
 * Preserves original lightness, alpha, and gradient stop structure while gently shifting chroma.
 */
export function tintSvg(svg: string, tintHex: Hex, amount: number): string {
  const amt = Math.max(0, Math.min(0.25, amount));
  if (amt <= 1e-4) return svg;
  const [, at, bt] = hexToOklab(tintHex.toUpperCase());
  const blendHex = (raw: string): string => {
    let h = raw.toUpperCase();
    if (h.length === 4) h = `#${h[1]}${h[1]}${h[2]}${h[2]}${h[3]}${h[3]}`;
    if (h.length !== 7) return raw;
    const [L0, a0, b0] = hexToOklab(h);
    // Keep pure white highlights and dark ink outlines crisp
    if (L0 > 0.96 || L0 < 0.22) return raw;
    return oklabToHex([L0, a0 * (1 - amt) + at * amt, b0 * (1 - amt) + bt * amt]);
  };
  return svg.replace(/(fill|stop-color|stroke)\s*=\s*"(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)"/g, (_, attr: string, hex: string) => `${attr}="${blendHex(hex)}"`);
}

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

function txPaint(m: Mat, p: RichPaint | null | undefined, scale: number): RichPaint | null | undefined {
  if (!p) return p;
  if (p.kind === "linear") {
    const a = apply(m, [p.x1, p.y1]);
    const b = apply(m, [p.x2, p.y2]);
    return { ...p, x1: a[0], y1: a[1], x2: b[0], y2: b[1] };
  }
  if (p.kind === "radial") {
    const c = apply(m, [p.cx, p.cy]);
    const f = apply(m, [p.fx ?? p.cx, p.fy ?? p.cy]);
    return { ...p, cx: c[0], cy: c[1], r: p.r * scale, fx: f[0], fy: f[1] };
  }
  return { ...p, spacingMm: p.spacingMm * scale, strokePt: p.strokePt * scale };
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
  renderStyle?: "studio" | "editorial";
  motion?: EvaluatedFrame | null;
};

// WeakMap cache of static procedural LocalOp[] keyed on SceneNode (immutable per edit) so:
// - unrelated docStore.preview() / drag edits hit cache 100%
// - in-place doc.nodes[id] replacement misses immediately (zero stale geometry).
const proceduralOpsCache = new WeakMap<SceneNode, Map<string, LocalOp[]>>();

function getCachedProceduralOps(node: SceneNode, key: string, build: () => LocalOp[]): LocalOp[] {
  let map = proceduralOpsCache.get(node);
  if (!map) {
    map = new Map();
    proceduralOpsCache.set(node, map);
  }
  let ops = map.get(key);
  if (!ops) {
    ops = build();
    map.set(key, ops);
  }
  return ops;
}

function centerPivotAnimMatrix(lb: Box, nm: NodeMotionState): Mat {
  if (nm.scale === 1 && nm.rotationDeg === 0) return IDENTITY;
  const cx = lb.x + lb.w / 2;
  const cy = lb.y + lb.h / 2;
  const r = (nm.rotationDeg * Math.PI) / 180;
  const c = Math.cos(r) * nm.scale;
  const s = Math.sin(r) * nm.scale;
  return [c, s, -s, c, cx - (c * cx - s * cy), cy - (s * cx + c * cy)];
}

function worldTranslateMatrix(tx: number, ty: number): Mat {
  return tx === 0 && ty === 0 ? IDENTITY : [1, 0, 0, 1, tx, ty];
}

function animatedWorldMatrix(
  doc: FigSmithDocV1,
  id: Id,
  pm: ParentMap,
  motion: EvaluatedFrame | null,
): Mat {
  if (!motion) return worldMatrix(doc, id, pm);
  const chain: SceneNode[] = [];
  let cur: Id | null = id;
  while (cur) {
    const n: SceneNode | undefined = doc.nodes[cur];
    if (!n) break;
    chain.unshift(n);
    cur = pm.get(cur)?.parent ?? null;
  }
  let m: Mat = IDENTITY;
  for (const n of chain) {
    if (!hasPose(n)) continue;
    const base = mul(m, poseMatrix(n));
    const nm = motion.nodes.get(n.id);
    if (nm && (nm.translateMm[0] !== 0 || nm.translateMm[1] !== 0 || nm.scale !== 1 || nm.rotationDeg !== 0)) {
      const lb = localBox(doc, n);
      m = mul(
        worldTranslateMatrix(nm.translateMm[0], nm.translateMm[1]),
        mul(base, centerPivotAnimMatrix(lb, nm)),
      );
    } else {
      m = base;
    }
  }
  return m;
}

const PORT_ALIAS_ANIM: Record<string, string> = {
  N: "north", north: "N",
  E: "east", east: "E",
  S: "south", south: "S",
  W: "west", west: "W",
};

function animatedPortPoint(
  doc: FigSmithDocV1,
  id: Id,
  port: Id,
  pm: ParentMap,
  motion: EvaluatedFrame,
): Point | null {
  const n = doc.nodes[id];
  if (!n || !hasPose(n)) return null;
  const b = localBox(doc, n);
  const m = mul(animatedWorldMatrix(doc, id, pm, motion), localFlipMatrix(b, n.flipX, n.flipY));
  let ports: { name: Id; point: Point }[];
  if (n.type === "icon") {
    const c = doc.attribution[n.iconId];
    const vb = c?.viewBox ?? [128, 128];
    const k = n.widthMm / vb[0];
    const pList = c?.ports?.length
      ? c.ports
      : [
          { name: "N", x: vb[0] / 2, y: 0 },
          { name: "E", x: vb[0], y: vb[1] / 2 },
          { name: "S", x: vb[0] / 2, y: vb[1] },
          { name: "W", x: 0, y: vb[1] / 2 },
        ];
    ports = pList.map((p) => ({ name: p.name, point: apply(m, [p.x * k, p.y * k]) }));
  } else {
    ports = [
      { name: "N", point: apply(m, [b.x + b.w / 2, b.y]) },
      { name: "E", point: apply(m, [b.x + b.w, b.y + b.h / 2]) },
      { name: "S", point: apply(m, [b.x + b.w / 2, b.y + b.h]) },
      { name: "W", point: apply(m, [b.x, b.y + b.h / 2]) },
    ];
  }
  const exact = ports.find((p) => p.name === port);
  if (exact) return exact.point;
  const alt = PORT_ALIAS_ANIM[port];
  return alt ? ports.find((p) => p.name === alt)?.point ?? null : null;
}

export function buildDisplayList(doc: FigSmithDocV1, opts: DisplayOptions): LocalDraw[] {
  const motion = opts.motion ?? null;
  const effectiveRenderStyle = motion?.renderStyleOverride ?? opts.renderStyle;
  const flatEditorial = effectiveRenderStyle === "editorial";
  const out: LocalDraw[] = [];
  const pm = parentMap(doc);
  const theme = doc.theme;
  const themeSig = `${theme.paletteId}:${theme.stroke}:${theme.slots.join(",")}`;
  const paint = (p: Paint) => resolvePaint(theme, p);

  const emitPath = (id: Id, m: Mat, p: LocalPath, scalePt: number) => {
    out.push({
      op: "path",
      id,
      path: txPath(m, p.path),
      fill: p.fill,
      fillPaint: txPaint(m, p.fillPaint, scalePt),
      fillOpacity: p.fillOpacity,
      stroke: p.stroke,
      strokePt: p.strokePt * scalePt,
      strokeOpacity: p.strokeOpacity,
      strokeCap: p.strokeCap,
      dash: p.dash?.map((d) => d * scalePt),
      shadow: p.shadow,
    });
  };

  const emitPaths = (id: Id, m: Mat, paths: LocalPath[], scalePt: number) => {
    for (const p of paths) emitPath(id, m, p, scalePt);
  };

  const emitOps = (id: Id, m: Mat, ops: LocalOp[], scalePt: number) => {
    for (const op of ops) {
      if (op.kind === "path") {
        emitPath(id, m, op.path, scalePt);
      } else if (op.kind === "clip") {
        out.push({ op: "push", opacity: 1, clip: null, clipCmds: txPath(m, op.clipCmds) });
        for (const p of op.paths) emitPath(id, m, p, scalePt);
        out.push({ op: "pop" });
      } else if (op.kind === "text") {
        const t = op.text;
        out.push({
          op: "text",
          id,
          at: apply(m, t.at),
          rotationDeg: rotationOf(m),
          scale: scalePt,
          fontPt: t.fontPt,
          align: t.align ?? "left",
          lines: [[{ text: t.text, bold: Boolean(t.bold), italic: Boolean(t.italic), baseline: "normal", ink: t.ink, math: MATH_RE.test(t.text) }]],
        });
      }
    }
  };

  const drawNode = (id: Id, parent: Mat, inheritedVisible: boolean) => {
    const n = doc.nodes[id];
    if (!n) return;
    const visible = inheritedVisible && n.visible;
    if (!visible) return;
    const nm = motion?.nodes.get(id) ?? null;
    if (nm && !nm.visible) return;

    const lb = hasPose(n) ? localBox(doc, n) : null;
    let poseM = hasPose(n) ? mul(parent, poseMatrix(n)) : parent;
    if (nm && hasPose(n) && lb) {
      if (nm.scale !== 1 || nm.rotationDeg !== 0) {
        poseM = mul(poseM, centerPivotAnimMatrix(lb, nm));
      }
      if (nm.translateMm[0] !== 0 || nm.translateMm[1] !== 0) {
        poseM = mul(worldTranslateMatrix(nm.translateMm[0], nm.translateMm[1]), poseM);
      }
    }
    const flipM = hasPose(n) && lb && (n.flipX || n.flipY) ? localFlipMatrix(lb, n.flipX, n.flipY) : IDENTITY;
    const m = hasPose(n) && n.type !== "icon" && n.type !== "text" && n.type !== "group" ? mul(poseM, flipM) : poseM;
    const s = scaleOf(poseM);
    const nodeShadow = hasPose(n) && n.shadow ? DEFAULT_DROP_SHADOW : null;
    const effOpacity = n.opacity * (nm ? nm.opacity : 1);
    const hasClipBox = Boolean(hasPose(n) && lb && (lb.w > 0 || lb.h > 0));
    const activeClipRect = nm?.clipRect && nm.clipRect.progress < 0.999 && hasClipBox ? nm.clipRect : null;
    const needsRevealClip = !activeClipRect && Boolean(nm && nm.revealProgress < 0.999 && hasPose(n) && lb && lb.w > 0 && lb.h > 0);
    const needsPush = effOpacity < 1 || (nodeShadow !== null && n.type !== "icon" && n.type !== "shape");
    const nodeFlatEditorial = nm?.styleOverride ? nm.styleOverride === "editorial" : flatEditorial;

    if (needsPush) out.push({ op: "push", opacity: effOpacity, clip: null, shadow: n.type !== "icon" && n.type !== "shape" ? nodeShadow : null });
    if (activeClipRect && lb) {
      const wb = transformBox(poseM, lb);
      const p = Math.max(0, Math.min(1, activeClipRect.progress));
      const pad = 1.5;
      let clipBox: Box;
      switch (activeClipRect.direction) {
        case "right_to_left":
          clipBox = { x: wb.x + wb.w * (1 - p), y: wb.y - pad, w: wb.w * p, h: wb.h + 2 * pad };
          break;
        case "bottom_to_top":
          clipBox = { x: wb.x - pad, y: wb.y + wb.h * (1 - p), w: wb.w + 2 * pad, h: wb.h * p };
          break;
        case "top_to_bottom":
          clipBox = { x: wb.x - pad, y: wb.y, w: wb.w + 2 * pad, h: wb.h * p };
          break;
        case "left_to_right":
        default:
          clipBox = { x: wb.x, y: wb.y - pad, w: wb.w * p, h: wb.h + 2 * pad };
          break;
      }
      out.push({ op: "push", opacity: 1, clip: null, clipRect: clipBox });
    } else if (needsRevealClip && lb && nm) {
      const rw = lb.w * nm.revealProgress;
      const clipPoly: Point[] = [
        apply(poseM, [lb.x, lb.y]),
        apply(poseM, [lb.x + rw, lb.y]),
        apply(poseM, [lb.x + rw, lb.y + lb.h]),
        apply(poseM, [lb.x, lb.y + lb.h]),
      ];
      out.push({ op: "push", opacity: 1, clip: clipPoly });
    }

    switch (n.type) {
      case "icon": {
        const credit = doc.attribution[n.iconId];
        const vb = credit?.viewBox ?? [128, 128];
        const h = (n.widthMm * vb[1]) / vb[0];
        const tl = apply(poseM, [0, 0]);
        const isProtectedVerbatim = credit?.normalization_tier === "PreserveVerbatimSanitized" && credit?.source !== "Imported Vector SVG";
        const iconStyleOverride = nm?.styleOverride ?? motion?.renderStyleOverride ?? null;
        const useStudioRecolor =
          iconStyleOverride === "studio"
            ? !isProtectedVerbatim
            : iconStyleOverride === "editorial"
              ? false
              : n.style === "studio" && !isProtectedVerbatim;
        const recolor = useStudioRecolor ? opts.recolor(theme, n.overrides) : null;
        const tintAmt = !isProtectedVerbatim && !recolor && n.tintHex && n.tintAmount && n.tintAmount > 0 ? Math.min(0.25, n.tintAmount) : 0;
        const tintHex = tintAmt > 0 && n.tintHex ? n.tintHex : null;
        const key = `${n.iconId}:${credit?.sha256_norm ?? "none"}|${recolor ? Object.values(recolor).join("") : "orig"}${tintHex ? `|t:${tintHex}:${tintAmt.toFixed(3)}` : ""}`;
        out.push({
          op: "sprite",
          id,
          key,
          iconId: n.iconId,
          box: { x: tl[0], y: tl[1], w: n.widthMm * s, h: h * s },
          rotationDeg: rotationOf(poseM),
          flipX: n.flipX || undefined,
          flipY: n.flipY || undefined,
          recolor,
          tintHex,
          tintAmount: tintAmt || undefined,
          shadow: nodeShadow,
        });
        break;
      }
      case "parametric_membrane": {
        const ops = getCachedProceduralOps(
          n,
          `mem:${nodeFlatEditorial ? 1 : 0}:${themeSig}`,
          () => membraneRenderOps(n, paint(n.head), paint(n.tail), nodeFlatEditorial),
        );
        const emitted =
          nm && nm.drawProgress < 0.999 ? ops.slice(0, Math.max(1, Math.ceil(ops.length * nm.drawProgress))) : ops;
        emitOps(id, m, emitted, s);
        break;
      }
      case "parametric_dna": {
        const ops = getCachedProceduralOps(
          n,
          `dna:${nodeFlatEditorial ? 1 : 0}:${themeSig}`,
          () => dnaRenderOps(n.spine, n.pitchMm, n.amplitudeMm, n.rungs, paint(n.strands[0]), paint(n.strands[1]), nodeFlatEditorial),
        );
        const emitted =
          nm && nm.drawProgress < 0.999 ? ops.slice(0, Math.max(1, Math.ceil(ops.length * nm.drawProgress))) : ops;
        emitOps(id, m, emitted, s);
        break;
      }
      case "microplate": {
        const fill = (w: Well) => (w.fill ? paint(w.fill) : theme.slots[0]);
        const ops = getCachedProceduralOps(
          n,
          `plate:${nodeFlatEditorial ? 1 : 0}:${themeSig}`,
          () =>
            plateRenderOps(n.format, n.widthMm, n.wells.length ? n.wells : [], fill, theme.stroke, {
              colorEncoding: n.colorEncoding,
              colorRamp: n.colorRamp,
              showColorbar: n.showColorbar,
              units: n.units,
              flatEditorial: nodeFlatEditorial,
            }),
        );
        emitOps(id, m, ops, s);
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
        const cornerR = n.cornerRadiusMm ?? n.radiusMm;
        const path =
          n.kind === "rect"
            ? rect(0, 0, n.widthMm, n.heightMm, cornerR)
            : n.kind === "ellipse"
              ? ellipse(n.widthMm / 2, n.heightMm / 2, n.widthMm / 2, n.heightMm / 2)
              : n.kind === "line"
                ? polyline([[0, 0], [n.widthMm, n.heightMm]])
                : n.kind === "polygon"
                  ? anchorsToCmds(buildPolygonPath(n.sides ?? 6, n.widthMm, n.heightMm), true)
                  : n.kind === "star"
                    ? anchorsToCmds(buildStarPath(n.sides ?? 5, n.innerRadiusRatio ?? 0.45, n.widthMm, n.heightMm), true)
                    : n.kind === "callout"
                      ? anchorsToCmds(buildCalloutPath(n.widthMm, n.heightMm, cornerR > 0 ? cornerR : 2.5), true)
                      : anchorsToCmds(buildBracketPath("curly", n.widthMm, n.heightMm), false);
        const dash =
          n.dash && n.dash.length > 0
            ? n.dash.map((v) => v * s)
            : n.strokeDash === "dashed"
              ? [Math.max(3, n.strokePt * 4.5) * s, Math.max(2, n.strokePt * 2.8) * s]
              : n.strokeDash === "dotted"
                ? [Math.max(0.4, n.strokePt * 0.7) * s, Math.max(2, n.strokePt * 2.8) * s]
                : undefined;
        out.push({
          op: "path",
          id,
          path: txPath(m, path),
          fill: n.fill && n.kind !== "line" && n.kind !== "bracket" ? paint(n.fill) : null,
          stroke: n.stroke && n.strokePt > 0 ? paint(n.stroke) : null,
          strokePt: n.strokePt * s,
          dash,
          shadow: nodeShadow,
        });
        break;
      }
      case "vector_path": {
        if (n.anchors.length === 0) break;
        const localCmds = anchorsToCmds(n.anchors, n.closed);
        const worldCmds = txPath(m, localCmds);
        const strokeHex = n.stroke && n.strokePt > 0 ? paint(n.stroke) : null;
        const fillHex = n.fill ? paint(n.fill) : null;
        const effStrokePt = n.strokePt * s;
        out.push({
          op: "path",
          id,
          path: worldCmds,
          fill: fillHex,
          stroke: strokeHex,
          strokePt: effStrokePt,
          strokeCap: n.lineCap ?? "round",
          strokeJoin: n.lineJoin ?? "round",
          dash: n.dash && n.dash.length > 0 ? n.dash.map((v) => v * s) : undefined,
          shadow: nodeShadow,
        });
        if (!n.closed && strokeHex && n.anchors.length >= 2) {
          const markerScale = Math.max(1.2, effStrokePt * PT_TO_MM * 3.2);
          if (n.markerStart && n.markerStart !== "none") {
            const a0 = n.anchors[0];
            const a1 = n.anchors[1];
            const tip = apply(m, [a0.x, a0.y]);
            const fromLocal: Point =
              a0.outX !== undefined && a0.outY !== undefined && Math.hypot(a0.outX - a0.x, a0.outY - a0.y) > 1e-4
                ? [a0.outX, a0.outY]
                : a1.inX !== undefined && a1.inY !== undefined && Math.hypot(a1.inX - a0.x, a1.inY - a0.y) > 1e-4
                  ? [a1.inX, a1.inY]
                  : [a1.x, a1.y];
            const from = apply(m, fromLocal);
            emitStrokeMarker(out, id, n.markerStart, from, tip, markerScale, strokeHex, effStrokePt);
          }
          if (n.markerEnd && n.markerEnd !== "none") {
            const last = n.anchors[n.anchors.length - 1];
            const prev = n.anchors[n.anchors.length - 2];
            const tip = apply(m, [last.x, last.y]);
            const fromLocal: Point =
              last.inX !== undefined && last.inY !== undefined && Math.hypot(last.inX - last.x, last.inY - last.y) > 1e-4
                ? [last.inX, last.inY]
                : prev.outX !== undefined && prev.outY !== undefined && Math.hypot(prev.outX - last.x, prev.outY - last.y) > 1e-4
                  ? [prev.outX, prev.outY]
                  : [prev.x, prev.y];
            const from = apply(m, fromLocal);
            emitStrokeMarker(out, id, n.markerEnd, from, tip, markerScale, strokeHex, effStrokePt);
          }
        }
        break;
      }
      case "text": {
        const lines = textLines(n).map((line) =>
          line.map((r) => ({ text: r.text, bold: r.bold, italic: r.italic, baseline: r.baseline, ink: paint(r.ink as Paint), math: MATH_RE.test(r.text) })),
        );
        out.push({ op: "text", id, at: apply(poseM, [0, 0]), rotationDeg: rotationOf(poseM), scale: s, fontPt: n.fontPt, align: n.align, lines });
        break;
      }
      case "linked_panel": {
        const media = opts.mediaFor(n.sourceId);
        const tl = apply(poseM, [0, 0]);
        if (media) {
          out.push({
            op: "sprite",
            id,
            key: `media|${media.sha256}`,
            iconId: "",
            media: media.sha256,
            box: { x: tl[0], y: tl[1], w: n.widthMm * s, h: n.heightMm * s },
            rotationDeg: rotationOf(poseM),
            flipX: n.flipX || undefined,
            flipY: n.flipY || undefined,
            recolor: null,
            shadow: nodeShadow,
          });
        } else {
          // Missing media: overlay-only placeholder (never exported, FIG-011 reports it).
          const hatch: Cmd[] = [];
          for (let x = -n.heightMm; x < n.widthMm; x += 3) hatch.push(["M", Math.max(0, x), Math.max(0, -x)], ["L", Math.min(n.widthMm, x + n.heightMm), Math.min(n.heightMm, n.widthMm - x)]);
          out.push({ op: "path", id, path: txPath(poseM, rect(0, 0, n.widthMm, n.heightMm)), fill: "#F1F5F9", stroke: "#94A3B8", strokePt: 0.5, ui: true });
          out.push({ op: "path", id, path: txPath(poseM, hatch), fill: null, stroke: "#CBD5E1", strokePt: 0.4, ui: true });
        }
        break;
      }
      case "group": {
        const gm = mul(poseM, flipM);
        if (n.panel) {
          const f = n.panel.frame;
          out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: `Panel ${n.panel.letter}`, isLayer: true });
          out.push({ op: "push", opacity: 1, clip: [[f.x, f.y], [f.x + f.w, f.y], [f.x + f.w, f.y + f.h], [f.x, f.y + f.h]].map((p) => apply(poseM, p as Point)) });
          n.children.forEach((c) => drawNode(c, gm, visible));
          out.push({ op: "pop" });
          const at = apply(poseM, [f.x + n.panel.offsetMm[0], f.y + n.panel.offsetMm[1]]);
          const labelDim = nm ? nm.labelDimFactor : 1;
          if (labelDim < 0.999) out.push({ op: "push", opacity: labelDim, clip: null });
          out.push({ op: "text", id, at, rotationDeg: rotationOf(poseM), scale: s, fontPt: n.panel.labelPt, align: "left", lines: [[{ text: n.panel.letter, bold: true, italic: false, baseline: "normal", ink: theme.stroke === "#E2E8F0" ? "#E2E8F0" : "#000000", math: false }]] });
          if (labelDim < 0.999) out.push({ op: "pop" });
          out.push({ op: "pop" });
        } else {
          out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: n.name });
          n.children.forEach((c) => drawNode(c, gm, visible));
          out.push({ op: "pop" });
        }
        break;
      }
      case "connector":
        drawConnector(doc, n, pm, paint, out, motion, nm);
        break;
      case "scale_bar": {
        const panel = doc.nodes[n.panelId];
        const src = panel?.type === "linked_panel" ? doc.provenance[panel.sourceId] : undefined;
        const media = src?.history[src.history.length - 1]?.media;
        if (!panel || panel.type !== "linked_panel" || !media?.umPerPx || !media.nativePx) break;
        const pmx = animatedWorldMatrix(doc, panel.id, pm, motion);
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
    if (activeClipRect || needsRevealClip) out.push({ op: "pop" });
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

const OUTWARD: Record<string, Point> = {
  N: [0, -1], north: [0, -1],
  S: [0, 1], south: [0, 1],
  E: [1, 0], east: [1, 0],
  W: [-1, 0], west: [-1, 0],
};

const TEXT_STANDOFF_MM = 0.8;

function norm(p: Point): Point {
  const l = Math.hypot(p[0], p[1]) || 1;
  return [p[0] / l, p[1] / l];
}

function toward(p: Point, q: Point, d: number): Point {
  const [ux, uy] = norm([q[0] - p[0], q[1] - p[1]]);
  return [p[0] + ux * d, p[1] + uy * d];
}

function evalPathPoint(cmds: Cmd[], frac: number): { p: Point; tangent: Point } {
  // Sample path into polyline segments and find point at `frac` of total arc length
  const pts: Point[] = [];
  let cur: Point = [0, 0];
  for (const c of cmds) {
    if (c[0] === "M") {
      cur = [c[1], c[2]];
      pts.push(cur);
    } else if (c[0] === "L") {
      cur = [c[1], c[2]];
      pts.push(cur);
    } else if (c[0] === "C") {
      const p0 = cur, c1: Point = [c[1], c[2]], c2: Point = [c[3], c[4]], p3: Point = [c[5], c[6]];
      for (let i = 1; i <= 32; i++) {
        const t = i / 32, u = 1 - t;
        pts.push([
          u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
          u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
        ]);
      }
      cur = p3;
    }
  }
  if (pts.length < 2) return { p: pts[0] ?? [0, 0], tangent: [1, 0] };
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const total = cum[cum.length - 1] || 1;
  const target = Math.max(0, Math.min(total, frac * total));
  let lo = 0, hi = cum.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (cum[mid] < target) lo = mid;
    else hi = mid;
  }
  const seg = cum[hi] - cum[lo] || 1;
  const f = (target - cum[lo]) / seg;
  const a = pts[lo], b = pts[hi];
  return { p: [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f], tangent: norm([b[0] - a[0], b[1] - a[1]]) };
}

/**
 * Generalized De Casteljau / arc-length path slicer returning sub-path over fraction [f0, f1].
 * Supports single cubic segments with exact De Casteljau subdivision and arbitrary polylines.
 */
export function slicePathByFraction(
  cmds: Cmd[],
  f0Raw: number,
  f1Raw: number,
): { cmds: Cmd[]; startPoint: Point; endPoint: Point; beforeEndPoint: Point; totalLenMm: number } {
  const safe0 = Number.isFinite(f0Raw) ? f0Raw : 0;
  const safe1 = Number.isFinite(f1Raw) ? f1Raw : 0;
  const f0 = Math.max(0, Math.min(1, safe0));
  const f1 = Math.max(f0, Math.min(1, safe1));
  const lerpPt = (a: Point, b: Point, t: number): Point => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  const splitCubic = (a: Point, b: Point, c: Point, d: Point, t: number) => {
    const ab = lerpPt(a, b, t), bc = lerpPt(b, c, t), cd = lerpPt(c, d, t);
    const abc = lerpPt(ab, bc, t), bcd = lerpPt(bc, cd, t);
    const abcd = lerpPt(abc, bcd, t);
    return { left: [a, ab, abc, abcd] as const, right: [abcd, bcd, cd, d] as const };
  };

  // Single cubic segment: exact De Casteljau subdivision by arc-length fraction
  if (cmds.length === 2 && cmds[0][0] === "M" && cmds[1][0] === "C") {
    const p0: Point = [cmds[0][1], cmds[0][2]];
    const c1: Point = [cmds[1][1], cmds[1][2]];
    const c2: Point = [cmds[1][3], cmds[1][4]];
    const p3: Point = [cmds[1][5], cmds[1][6]];
    const steps = 48;
    const cum: number[] = [0];
    let prev = p0;
    for (let i = 1; i <= steps; i++) {
      const t = i / steps, u = 1 - t;
      const q: Point = [
        u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
        u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
      ];
      cum.push(cum[i - 1] + Math.hypot(q[0] - prev[0], q[1] - prev[1]));
      prev = q;
    }
    const totalLenMm = cum[steps];
    if (totalLenMm <= 1e-6 || f1 - f0 <= 1e-6) {
      return { cmds: [], startPoint: p0, endPoint: p0, beforeEndPoint: p0, totalLenMm };
    }
    if (f0 <= 1e-6 && f1 >= 1 - 1e-6) {
      return { cmds, startPoint: p0, endPoint: p3, beforeEndPoint: c2, totalLenMm };
    }
    const tAt = (dist: number): number => {
      let lo = 0, hi = steps;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] < dist) lo = mid;
        else hi = mid;
      }
      const span = cum[hi] - cum[lo] || 1;
      return (lo + (dist - cum[lo]) / span) / steps;
    };
    const t0 = f0 <= 0 ? 0 : tAt(f0 * totalLenMm);
    const t1 = f1 >= 1 ? 1 : tAt(f1 * totalLenMm);
    if (t1 <= t0 + 1e-9) {
      return { cmds: [], startPoint: p0, endPoint: p0, beforeEndPoint: p0, totalLenMm };
    }
    let [q0, q1, q2, q3] = [p0, c1, c2, p3];
    if (t1 < 1) {
      const s = splitCubic(q0, q1, q2, q3, t1);
      [q0, q1, q2, q3] = [s.left[0], s.left[1], s.left[2], s.left[3]];
    }
    if (t0 > 0) {
      const s = splitCubic(q0, q1, q2, q3, t0 / t1);
      [q0, q1, q2, q3] = [s.right[0], s.right[1], s.right[2], s.right[3]];
    }
    return {
      cmds: [["M", q0[0], q0[1]], ["C", q1[0], q1[1], q2[0], q2[1], q3[0], q3[1]]],
      startPoint: q0,
      endPoint: q3,
      beforeEndPoint: Math.hypot(q3[0] - q2[0], q3[1] - q2[1]) > 1e-4 ? q2 : q0,
      totalLenMm,
    };
  }

  // Polyline / general multi-command fallback
  const pts: Point[] = [];
  let cur: Point = [0, 0];
  for (const c of cmds) {
    if (c[0] === "M" || c[0] === "L") {
      cur = [c[1], c[2]];
      pts.push(cur);
    } else if (c[0] === "C") {
      const p0 = cur, c1: Point = [c[1], c[2]], c2: Point = [c[3], c[4]], p3: Point = [c[5], c[6]];
      for (let i = 1; i <= 24; i++) {
        const t = i / 24, u = 1 - t;
        pts.push([
          u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
          u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
        ]);
      }
      cur = p3;
    }
  }
  if (pts.length < 2) {
    const p = pts[0] ?? ([0, 0] as Point);
    return { cmds: [], startPoint: p, endPoint: p, beforeEndPoint: p, totalLenMm: 0 };
  }
  const cum: number[] = [0];
  for (let i = 1; i < pts.length; i++) {
    cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  }
  const totalLenMm = cum[cum.length - 1];
  if (totalLenMm <= 1e-6 || f1 - f0 <= 1e-6) {
    return { cmds: [], startPoint: pts[0], endPoint: pts[0], beforeEndPoint: pts[0], totalLenMm };
  }
  const d0 = f0 * totalLenMm;
  const d1 = f1 * totalLenMm;
  const sliced: Point[] = [];
  const sampleAt = (d: number): Point => {
    let lo = 0, hi = cum.length - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (cum[mid] < d) lo = mid;
      else hi = mid;
    }
    const span = cum[hi] - cum[lo] || 1;
    return lerpPt(pts[lo], pts[hi], (d - cum[lo]) / span);
  };
  sliced.push(sampleAt(d0));
  for (let i = 1; i < pts.length - 1; i++) {
    if (cum[i] > d0 + 1e-6 && cum[i] < d1 - 1e-6) sliced.push(pts[i]);
  }
  sliced.push(sampleAt(d1));
  return {
    cmds: polyline(sliced),
    startPoint: sliced[0],
    endPoint: sliced[sliced.length - 1],
    beforeEndPoint: sliced[sliced.length - 2] ?? sliced[0],
    totalLenMm,
  };
}

function scaleAround(anchor: Point, scale: number): Mat {
  return [scale, 0, 0, scale, anchor[0] * (1 - scale), anchor[1] * (1 - scale)];
}

/** Exact De Casteljau trim of a single cubic or polyline shaft so caps never protrude past arrowheads/hollow tips. */
function trimPathEnds(cmds: Cmd[], trimStartMm: number, trimEndMm: number): Cmd[] {
  if (trimStartMm <= 0 && trimEndMm <= 0) return cmds;
  // Single cubic segment: use exact De Casteljau subdivision
  if (cmds.length === 2 && cmds[0][0] === "M" && cmds[1][0] === "C") {
    const p0: Point = [cmds[0][1], cmds[0][2]];
    const c1: Point = [cmds[1][1], cmds[1][2]];
    const c2: Point = [cmds[1][3], cmds[1][4]];
    const p3: Point = [cmds[1][5], cmds[1][6]];
    const steps = 40;
    const cum: number[] = [0];
    let prev = p0;
    for (let i = 1; i <= steps; i++) {
      const t = i / steps, u = 1 - t;
      const q: Point = [
        u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
        u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
      ];
      cum.push(cum[i - 1] + Math.hypot(q[0] - prev[0], q[1] - prev[1]));
      prev = q;
    }
    const L = cum[steps];
    if (L <= trimStartMm + trimEndMm + 0.2) return cmds;
    const tAt = (dist: number): number => {
      let lo = 0, hi = steps;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] < dist) lo = mid;
        else hi = mid;
      }
      const span = cum[hi] - cum[lo] || 1;
      return (lo + (dist - cum[lo]) / span) / steps;
    };
    const lerp = (a: Point, b: Point, t: number): Point => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    const splitCubic = (a: Point, b: Point, c: Point, d: Point, t: number) => {
      const ab = lerp(a, b, t), bc = lerp(b, c, t), cd = lerp(c, d, t);
      const abc = lerp(ab, bc, t), bcd = lerp(bc, cd, t);
      const abcd = lerp(abc, bcd, t);
      return { left: [a, ab, abc, abcd] as const, right: [abcd, bcd, cd, d] as const };
    };
    const t0 = trimStartMm > 0 ? tAt(trimStartMm) : 0;
    const t1 = trimEndMm > 0 ? tAt(L - trimEndMm) : 1;
    let [q0, q1, q2, q3] = [p0, c1, c2, p3];
    if (t1 < 1) {
      const s = splitCubic(q0, q1, q2, q3, t1);
      [q0, q1, q2, q3] = [s.left[0], s.left[1], s.left[2], s.left[3]];
    }
    if (t0 > 0 && t1 > t0) {
      const s = splitCubic(q0, q1, q2, q3, t0 / t1);
      [q0, q1, q2, q3] = [s.right[0], s.right[1], s.right[2], s.right[3]];
    }
    return [["M", q0[0], q0[1]], ["C", q1[0], q1[1], q2[0], q2[1], q3[0], q3[1]]];
  }
  // Polyline segments
  const pts: Point[] = [];
  for (const c of cmds) if (c[0] === "M" || c[0] === "L") pts.push([c[1], c[2]]);
  if (pts.length < 2) return cmds;
  const out = pts.map((p) => [...p] as Point);
  if (trimEndMm > 0) {
    const a = out[out.length - 2], b = out[out.length - 1];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len > trimEndMm + 0.15) out[out.length - 1] = toward(b, a, trimEndMm);
  }
  if (trimStartMm > 0) {
    const a = out[0], b = out[1];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len > trimStartMm + 0.15) out[0] = toward(a, b, trimStartMm);
  }
  return polyline(out);
}

/**
 * Compute quadratic-to-cubic signaling curve:
 *   Q = (A+B)/2 + 2·bendMm·unitNormal  →  C1 = A + 2/3(Q-A), C2 = B + 2/3(Q-B)
 * Auto (`bendMm === undefined` on `"curve"`): graceful 12% chord arc toward free space,
 * or port-tangent cubic when endpoints have orthogonal docked ports.
 */
function route(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  a: Point,
  b: Point,
): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const chord = Math.hypot(dx, dy) || 1;
  const unitNormal: Point = [-dy / chord, dx / chord];

  const quadToCubic = (bendMm: number) => {
    const qx = (a[0] + b[0]) * 0.5 + 2 * bendMm * unitNormal[0];
    const qy = (a[1] + b[1]) * 0.5 + 2 * bendMm * unitNormal[1];
    const c1: Point = [a[0] + (2 / 3) * (qx - a[0]), a[1] + (2 / 3) * (qy - a[1])];
    const c2: Point = [b[0] + (2 / 3) * (qx - b[0]), b[1] + (2 / 3) * (qy - b[1])];
    return {
      a,
      b,
      path: [["M", a[0], a[1]], ["C", c1[0], c1[1], c2[0], c2[1], b[0], b[1]]] as Cmd[],
      tangentFrom: c1,
      tangentTo: c2,
    };
  };

  if (c.route === "straight") {
    if (c.bendMm && Math.abs(c.bendMm) > 1e-4) return quadToCubic(c.bendMm);
    return { a, b, path: polyline([a, b]), tangentFrom: b, tangentTo: a };
  }
  if (c.route === "orthogonal") {
    // Axis-aligned endpoints (vertical or horizontal) collapse to a direct segment so zero-length
    // corners never rotate arrowheads 90° or break shaft trimming.
    if (Math.abs(a[0] - b[0]) < 1e-4 || Math.abs(a[1] - b[1]) < 1e-4) {
      return { a, b, path: polyline([a, b]), tangentFrom: b, tangentTo: a };
    }
    const mx = (a[0] + b[0]) / 2;
    return { a, b, path: polyline([a, [mx, a[1]], [mx, b[1]], b]), tangentFrom: [mx, a[1]], tangentTo: [mx, b[1]] };
  }

  // Curve route with explicit signed bendMm
  if (c.bendMm !== undefined) {
    if (Math.abs(c.bendMm) <= 1e-4) return { a, b, path: polyline([a, b]), tangentFrom: b, tangentTo: a };
    return quadToCubic(c.bendMm);
  }

  // Auto curve: preserve port tangents when docked orthogonal ports differ in axis (e.g. S -> W)
  const dirA = OUTWARD[c.from.port];
  const dirB = OUTWARD[c.to.port];
  if (dirA && dirB && Math.abs(dirA[0] * dirB[0] + dirA[1] * dirB[1]) < 0.25) {
    const d = chord / 3;
    const c1: Point = [a[0] + dirA[0] * d, a[1] + dirA[1] * d];
    const c2: Point = [b[0] + dirB[0] * d, b[1] + dirB[1] * d];
    return { a, b, path: [["M", a[0], a[1]], ["C", c1[0], c1[1], c2[0], c2[1], b[0], b[1]]], tangentFrom: c1, tangentTo: c2 };
  }

  // Auto default: graceful 12% chord bend toward free space (away from artboard center)
  const midX = (a[0] + b[0]) * 0.5;
  const midY = (a[1] + b[1]) * 0.5;
  const cx = doc.artboard.widthMm * 0.5;
  const cy = doc.artboard.heightMm * 0.5;
  const awayDot = (midX - cx) * unitNormal[0] + (midY - cy) * unitNormal[1];
  const sign = awayDot >= 0 ? 1 : -1;
  const autoBend = sign * Math.min(chord * 0.12, 10);
  return quadToCubic(autoBend);
}

export function connectorPath(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  pm: ParentMap = parentMap(doc),
): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } | null {
  const ends = connectorEnds(doc, c, pm);
  if (!ends) return null;
  const raw = route(doc, c, ends[0], ends[1]);
  // 0.8 mm label stand-off so arrowheads and inhibition bars never collide with glyphs
  const a = doc.nodes[c.from.nodeId]?.type === "text" ? toward(raw.a, raw.tangentFrom, TEXT_STANDOFF_MM) : raw.a;
  const b = doc.nodes[c.to.nodeId]?.type === "text" ? toward(raw.b, raw.tangentTo, TEXT_STANDOFF_MM) : raw.b;
  return a === raw.a && b === raw.b ? raw : route(doc, c, a, b);
}

function connectorPathAnimated(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  pm: ParentMap,
  motion: EvaluatedFrame | null,
): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } | null {
  if (!motion) return connectorPath(doc, c, pm);
  const pa = animatedPortPoint(doc, c.from.nodeId, c.from.port, pm, motion);
  const pb = animatedPortPoint(doc, c.to.nodeId, c.to.port, pm, motion);
  if (!pa || !pb) return null;
  const raw = route(doc, c, pa, pb);
  const a = doc.nodes[c.from.nodeId]?.type === "text" ? toward(raw.a, raw.tangentFrom, TEXT_STANDOFF_MM) : raw.a;
  const b = doc.nodes[c.to.nodeId]?.type === "text" ? toward(raw.b, raw.tangentTo, TEXT_STANDOFF_MM) : raw.b;
  return a === raw.a && b === raw.b ? raw : route(doc, c, a, b);
}

function drawConnector(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  pm: ParentMap,
  paint: (p: Paint) => Hex,
  out: LocalDraw[],
  motion: EvaluatedFrame | null = null,
  nm: NodeMotionState | null = null,
) {
  const geo = connectorPathAnimated(doc, c, pm, motion);
  if (!geo) return;
  const ink = paint(c.stroke);
  // Publication 2.2 × 1.5 mm tip scale (scales gently when strokePt > 0.85)
  const tipLen = Math.max(2.1, Math.min(3.2, 2.2 * Math.max(1, c.strokePt / 0.75)));
  const tipWid = tipLen * (1.5 / 2.2);
  const { a, b } = geo;
  const beforeB = lastBefore(geo.path, b);
  const afterA = firstAfter(geo.path, a);

  let trimStart = 0;
  let trimEnd = 0;
  switch (c.kind) {
    case "activation":
    case "transport":
      trimEnd = tipLen * 0.68;
      break;
    case "bidirectional":
      trimStart = tipLen * 0.68;
      trimEnd = tipLen * 0.68;
      break;
    case "inhibition":
      trimEnd = Math.max(0.25, c.strokePt * PT_TO_MM * 0.9);
      break;
    case "catalysis":
      trimEnd = tipLen * 0.78;
      break;
    case "binding":
    case "modulation":
      trimEnd = tipLen * 0.96;
      break;
    case "stimulation":
    case "necessary_stimulation":
      trimEnd = tipLen * 0.98;
      break;
  }

  const shaft = trimPathEnds(geo.path, trimStart, trimEnd);
  const transportDash =
    c.kind === "transport"
      ? [Math.max(2.8, c.strokePt * 4.2), Math.max(2.0, c.strokePt * 3.0)]
      : undefined;
  const transportDashOffset =
    motion && c.kind === "transport" ? -(motion.tSec * 12) : undefined;

  const drawProgress = nm ? nm.drawProgress : 1;
  const tipScale = nm ? nm.tipScale : 1;

  if (nm && drawProgress < 0.999) {
    const drawn = slicePathByFraction(shaft, 0, drawProgress);
    if (nm.drawMode === "dashed-to-solid" && drawProgress < 0.98 && nm.dashMorph < 0.99) {
      const guide = slicePathByFraction(shaft, drawProgress, Math.min(1, drawProgress + 0.24));
      if (guide.cmds.length > 0) {
        out.push({
          op: "path",
          id: c.id,
          path: guide.cmds,
          fill: null,
          stroke: ink,
          strokePt: c.strokePt,
          strokeOpacity: 0.35 * (1 - nm.dashMorph),
          dash: [2.4, 1.8],
        });
      }
    }
    if (drawn.cmds.length > 0) {
      const morphDash =
        transportDash ??
        (nm.drawMode === "dashed-to-solid" && nm.dashMorph < 0.99
          ? [3.0 + 18 * nm.dashMorph, Math.max(0.05, 2.2 * (1 - nm.dashMorph))]
          : undefined);
      out.push({
        op: "path",
        id: c.id,
        path: drawn.cmds,
        fill: null,
        stroke: ink,
        strokePt: c.strokePt,
        dash: morphDash,
        dashOffset: transportDashOffset,
      });
      // Subtle glowing signal bead at the advancing tip
      if (drawProgress > 0.04 && drawProgress < 0.96) {
        const beadR = Math.max(1.15, c.strokePt * PT_TO_MM * 2.8);
        const [bx, by] = drawn.endPoint;
        out.push({
          op: "path",
          id: c.id,
          path: circle(bx, by, beadR),
          fill: null,
          fillPaint: {
            kind: "radial",
            cx: bx,
            cy: by,
            r: beadR,
            stops: [
              { offset: 0, color: "#DE7454", opacity: 0.95 },
              { offset: 0.45, color: "#38BDF8", opacity: 0.55 },
              { offset: 1, color: "#38BDF8", opacity: 0 },
            ],
          },
          stroke: null,
          strokePt: 0,
        });
      }
    }
  } else {
    out.push({
      op: "path",
      id: c.id,
      path: shaft,
      fill: null,
      stroke: ink,
      strokePt: c.strokePt,
      dash: transportDash,
      dashOffset: transportDashOffset,
    });
  }

  const txTipB = (cmds: Cmd[]): Cmd[] =>
    Math.abs(tipScale - 1) > 1e-4 ? txPath(scaleAround(b, tipScale), cmds) : cmds;
  const txTipA = (cmds: Cmd[]): Cmd[] =>
    Math.abs(tipScale - 1) > 1e-4 ? txPath(scaleAround(a, tipScale), cmds) : cmds;

  if (tipScale > 0.02) {
    switch (c.kind) {
      case "activation":
      case "transport":
        out.push({ op: "path", id: c.id, path: txTipB(arrowHead(b, beforeB, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        break;
      case "inhibition":
        out.push({ op: "path", id: c.id, path: txTipB(barHead(b, beforeB, tipLen)), fill: null, stroke: ink, strokePt: Math.max(c.strokePt * 1.45, 0.95) });
        break;
      case "catalysis": {
        const r = tipLen * 0.39;
        const center = toward(b, beforeB, r);
        out.push({ op: "path", id: c.id, path: txTipB(circle(center[0], center[1], r)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
      }
      case "binding":
        out.push({ op: "path", id: c.id, path: txTipB(diamondHead(b, beforeB, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        break;
      case "bidirectional":
        out.push({ op: "path", id: c.id, path: txTipB(arrowHead(b, beforeB, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        out.push({ op: "path", id: c.id, path: txTipA(arrowHead(a, afterA, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        break;
      case "stimulation":
        out.push({ op: "path", id: c.id, path: txTipB(openTriangleHead(b, beforeB, tipLen, tipWid)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
      case "modulation":
        out.push({ op: "path", id: c.id, path: txTipB(diamondHead(b, beforeB, tipLen, tipWid)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
      case "necessary_stimulation":
        out.push({ op: "path", id: c.id, path: txTipB(necessaryBarHead(b, beforeB, tipLen, tipWid * 1.25, 0.65)), fill: null, stroke: ink, strokePt: Math.max(c.strokePt * 1.25, 0.75) });
        out.push({ op: "path", id: c.id, path: txTipB(openTriangleHead(b, beforeB, tipLen, tipWid)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
    }
  }

  // Midpoint badge pill (+P, -P, Ub, Ac, etc.) with 1 mm horizontal padding & 0.5 mm white halo
  if (c.badge && c.badge.trim().length > 0 && drawProgress >= 0.5) {
    const label = c.badge.trim();
    const badgePt = 6.0;
    const textW = measureText(label, badgePt, true, false);
    const pw = Math.max(4.4, textW + 2.0); // 1 mm horizontal padding each side
    const ph = 3.5;
    const halo = 0.5;

    // Slide slightly along curve if midpoint collides with an existing text node
    const textBoxes: Box[] = [];
    for (const node of Object.values(doc.nodes)) {
      if (node.type === "text" && node.visible) {
        const tb = worldBounds(doc, node.id, pm);
        if (tb) textBoxes.push(tb);
      }
    }
    const candidates = [0.5, 0.4, 0.6, 0.34, 0.66];
    let bestPt = evalPathPoint(geo.path, 0.5).p;
    for (const frac of candidates) {
      const pt = evalPathPoint(geo.path, frac).p;
      const box: Box = { x: pt[0] - pw / 2 - halo, y: pt[1] - ph / 2 - halo, w: pw + 2 * halo, h: ph + 2 * halo };
      if (!textBoxes.some((tb) => intersects(box, tb))) {
        bestPt = pt;
        break;
      }
    }

    const isPhospho = /^[+-]P$/i.test(label);
    const pillFill = isPhospho ? "#FEF2F2" : "#F1F5F9";
    const pillStroke = isPhospho ? "#B91C1C" : ink;
    const pillInk = isPhospho ? "#991B1B" : "#1E293B";

    // 0.5 mm white halo behind pill
    out.push({
      op: "path",
      id: c.id,
      path: rect(bestPt[0] - pw / 2 - halo, bestPt[1] - ph / 2 - halo, pw + 2 * halo, ph + 2 * halo, (ph + 2 * halo) / 2),
      fill: doc.artboard.backgroundHex,
      stroke: null,
      strokePt: 0,
    });
    // Crisp pill capsule
    out.push({
      op: "path",
      id: c.id,
      path: rect(bestPt[0] - pw / 2, bestPt[1] - ph / 2, pw, ph, ph / 2),
      fill: pillFill,
      stroke: pillStroke,
      strokePt: 0.55,
    });
    // Centered badge text
    out.push({
      op: "text",
      id: c.id,
      at: [bestPt[0], bestPt[1] + badgePt * PT_TO_MM * 0.34],
      rotationDeg: 0,
      scale: 1,
      fontPt: badgePt,
      align: "center",
      lines: [[{ text: label, bold: true, italic: false, baseline: "normal", ink: pillInk, math: MATH_RE.test(label) }]],
    });
  }
}

function lastBefore(path: Cmd[], b: Point): Point {
  for (let i = path.length - 1; i >= 0; i--) {
    const cmd = path[i];
    if (cmd[0] === "Z") continue;
    if (cmd[0] === "C") {
      const c2: Point = [cmd[3], cmd[4]];
      if (Math.hypot(b[0] - c2[0], b[1] - c2[1]) > 1e-4) return c2;
      const c1: Point = [cmd[1], cmd[2]];
      if (Math.hypot(b[0] - c1[0], b[1] - c1[1]) > 1e-4) return c1;
    } else {
      const p: Point = [cmd[1], cmd[2]];
      if (Math.hypot(b[0] - p[0], b[1] - p[1]) > 1e-4) return p;
    }
  }
  return [b[0] - 1, b[1]];
}

function firstAfter(path: Cmd[], a: Point): Point {
  for (let i = 1; i < path.length; i++) {
    const cmd = path[i];
    if (cmd[0] === "Z") continue;
    if (cmd[0] === "C") {
      const c1: Point = [cmd[1], cmd[2]];
      if (Math.hypot(c1[0] - a[0], c1[1] - a[1]) > 1e-4) return c1;
      const c2: Point = [cmd[3], cmd[4]];
      if (Math.hypot(c2[0] - a[0], c2[1] - a[1]) > 1e-4) return c2;
      const p3: Point = [cmd[5], cmd[6]];
      if (Math.hypot(p3[0] - a[0], p3[1] - a[1]) > 1e-4) return p3;
    } else {
      const p: Point = [cmd[1], cmd[2]];
      if (Math.hypot(p[0] - a[0], p[1] - a[1]) > 1e-4) return p;
    }
  }
  return [a[0] + 1, a[1]];
}

function anchorsToCmds(anchors: readonly PathAnchor[], closed: boolean): Cmd[] {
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

function emitStrokeMarker(
  out: LocalDraw[],
  id: Id,
  marker: StrokeMarker,
  from: Point,
  tip: Point,
  sizeMm: number,
  color: Hex,
  strokePt: number,
): void {
  if (marker === "none") return;
  const dx = tip[0] - from[0];
  const dy = tip[1] - from[1];
  const len = Math.hypot(dx, dy);
  const safeFrom: Point = len > 1e-4 ? from : [tip[0] - 1, tip[1]];
  if (marker === "arrow") {
    out.push({
      op: "path",
      id,
      path: arrowHead(safeFrom, tip, sizeMm * 1.4, sizeMm * 0.9),
      fill: color,
      stroke: null,
      strokePt: 0,
    });
  } else if (marker === "tbar") {
    out.push({
      op: "path",
      id,
      path: barHead(safeFrom, tip, sizeMm * 1.15),
      fill: null,
      stroke: color,
      strokePt: Math.max(strokePt, 0.75),
      strokeCap: "round",
    });
  } else if (marker === "circle") {
    out.push({
      op: "path",
      id,
      path: circle(tip[0], tip[1], sizeMm * 0.45),
      fill: color,
      stroke: null,
      strokePt: 0,
    });
  } else if (marker === "diamond") {
    out.push({
      op: "path",
      id,
      path: diamondHead(safeFrom, tip, sizeMm * 1.3, sizeMm * 0.8),
      fill: color,
      stroke: null,
      strokePt: 0,
    });
  }
}

/** Effective print pt of a text node (nominal × accumulated minimum singular scale). */
export function effectivePt(doc: FigSmithDocV1, id: Id, nominal: number, pm?: ParentMap): number {
  return nominal * minScale(worldMatrix(doc, id, pm));
}
export type { SceneNode };
