// Pro Illustrator document-edit builders: Select Same, Global Recolor & Palette Harmonize,
// Key-Object Align & Exact-mm Distribute, Clipping Masks (Cmd+7), Zoom Loupe Insets,
// Live Symbols, Parametric Repeats, and Multi-Artboard helpers.
// Pure functions returning Edit[] or selection IDs — zero React/DOM dependency.

import { hexToOklab } from "../color/color";
import { mm3, roundAway } from "../scene/canonical";
import { insertEdits } from "../scene/factory";
import {
  hasPose,
  IDENTITY,
  invert,
  localBox,
  mul,
  paintOrder,
  parentMap,
  parentWorld,
  poseMatrix,
  transformBox,
  union,
  worldBounds,
  worldMatrix,
  type Mat,
  type ParentMap,
} from "../scene/geometry";
import { artboardFor, PALETTES } from "../scene/registry";
import type {
  ArtboardSpec,
  Box,
  Edit,
  ExtraStroke,
  FigSmithDocV1,
  FillGradient,
  FillPattern,
  GroupNode,
  Hex,
  Id,
  LinkedPanelNode,
  Mm,
  NormRect,
  OverrideKey,
  Paint,
  Palette,
  PanelClipShape,
  Point,
  PosedNode,
  Preset,
  RepeatSpec,
  SceneNode,
  SymbolDef,
  Theme,
} from "../scene/types";

export type SelectSameCriterion = "fill" | "stroke" | "strokePt" | "fontPt" | "fontFamily" | "type";
export type KeyObjectAlignMode = "left" | "centerX" | "right" | "top" | "centerY" | "bottom";

export type DocumentColorEntry = {
  hex: Hex;
  count: number;
  nodeIds: Id[];
};

const HEX_RE = /^#[0-9A-Fa-f]{6}$/;
const SLOT_RE = /^slot([1-6])$/;
const CTRL_RE = /[\x00-\x1F\x7F-\x9F]/g;

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

function normalizeHex(hex: string): Hex | null {
  return HEX_RE.test(hex) ? hex.toUpperCase() : null;
}

/** Resolve any FigSmith Paint (`slot1..6`, `"stroke"`, or `#RRGGBB`) to uppercase `#RRGGBB`. */
export function resolvePaintHex(theme: Theme, paint: Paint | null | undefined): Hex | null {
  if (paint === null || paint === undefined) return null;
  if (paint === "stroke") return theme.stroke.toUpperCase();
  const m = SLOT_RE.exec(paint);
  if (m) return theme.slots[Number(m[1]) - 1].toUpperCase();
  return normalizeHex(paint);
}

function normalizeDeg(d: number): number {
  let r = ((((d + 180) % 360) + 360) % 360) - 180;
  r = roundAway(r, 3);
  if (r >= 180) r = -180;
  return Object.is(r, -0) ? 0 : r;
}

function cleanNum(v: number, places: number): number {
  const r = roundAway(v, places);
  return Object.is(r, -0) ? 0 : r;
}

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function cleanLabel(s: string, fallback: string): string {
  const cleaned = [...s.replace(CTRL_RE, "").trim()].slice(0, 120).join("");
  return cleaned.length > 0 ? cleaned : fallback;
}

export type DecomposedPose = {
  originMm: Point;
  rotationDeg: number;
  scale: number;
  scaleX?: number;
  scaleY?: number;
  skewXDeg?: number;
  skewYDeg?: number;
};

/**
 * Decompose an arbitrary 2x2 affine transform matrix into FigSmith `Pose` fields
 * matching `poseMatrix`: `Translate(originMm) * Rotate(rotationDeg) * Skew(skewX, skewY) * Scale(sx, sy)`.
 * Uses exact QR decomposition (skewYDeg = 0), falling back to Polar decomposition when
 * extreme shear exceeds schema's `[-80, 80]` degree skew limit.
 */
export function decomposePoseMatrix(m: Mat): DecomposedPose {
  const [a, b, c, d, e, f] = m;
  const originMm: Point = [mm3(e), mm3(f)];
  const det = a * d - b * c;

  let sx = Math.hypot(a, b);
  let rotRad = sx > 1e-12 ? Math.atan2(b, a) : 0;
  let sy = sx > 1e-12 ? det / sx : Math.hypot(c, d);
  let skewXDeg = 0;
  let skewYDeg = 0;

  if (sx <= 1e-9 || sy <= 1e-9) {
    sx = Math.max(0.000001, sx);
    sy = Math.max(0.000001, Math.abs(sy) || 1);
  } else {
    const tx = (a * c + b * d) / det;
    skewXDeg = (Math.atan(tx) * 180) / Math.PI;
    if (Math.abs(skewXDeg) > 80) {
      // Polar decomposition fallback: M = R(rotRad) * P where P is symmetric positive-definite
      rotRad = Math.atan2(b - c, a + d);
      const cos = Math.cos(rotRad);
      const sin = Math.sin(rotRad);
      const p11 = a * cos + b * sin;
      const p12 = c * cos + d * sin;
      const p22 = -c * sin + d * cos;
      if (p11 > 1e-9 && p22 > 1e-9) {
        sx = p11;
        sy = p22;
        const txP = p12 / p22;
        const tyP = p12 / p11;
        skewXDeg = Math.max(-80, Math.min(80, (Math.atan(txP) * 180) / Math.PI));
        skewYDeg = Math.max(-80, Math.min(80, (Math.atan(tyP) * 180) / Math.PI));
      } else {
        skewXDeg = Math.max(-80, Math.min(80, skewXDeg));
      }
    }
  }

  const rotationDeg = normalizeDeg((rotRad * 180) / Math.PI);
  let cleanSkewX = cleanNum(skewXDeg, 3);
  let cleanSkewY = cleanNum(skewYDeg, 3);
  if (Math.abs(cleanSkewX) < 0.001) cleanSkewX = 0;
  if (Math.abs(cleanSkewY) < 0.001) cleanSkewY = 0;

  // Enforce schema determinant guard: 1 - tan(skewX) * tan(skewY) > 0.05
  if (cleanSkewX !== 0 && cleanSkewY !== 0) {
    const tProd = Math.tan((cleanSkewX * Math.PI) / 180) * Math.tan((cleanSkewY * Math.PI) / 180);
    if (1 - tProd <= 0.055) {
      const k = Math.sqrt(0.94 / Math.abs(tProd));
      cleanSkewX = cleanNum(
        (Math.atan(Math.tan((cleanSkewX * Math.PI) / 180) * k) * 180) / Math.PI,
        3,
      );
      cleanSkewY = cleanNum(
        (Math.atan(Math.tan((cleanSkewY * Math.PI) / 180) * k) * 180) / Math.PI,
        3,
      );
    }
  }

  const out: DecomposedPose = { originMm, rotationDeg, scale: 1 };
  const isUniform = Math.abs(sx - sy) <= 1e-5 * Math.max(1, sx, sy);
  if (isUniform) {
    out.scale = cleanNum(Math.max(0.000001, Math.min(10000, (sx + sy) / 2)), 6);
  } else if (sx <= 1000 && sy <= 1000 && sx >= 0.000001 && sy >= 0.000001) {
    out.scale = 1;
    const csx = cleanNum(sx, 6);
    const csy = cleanNum(sy, 6);
    if (csx !== 1) out.scaleX = csx;
    if (csy !== 1) out.scaleY = csy;
  } else {
    const base = Math.max(0.000001, Math.min(10000, Math.sqrt(sx * sy)));
    out.scale = cleanNum(base, 6);
    const csx = cleanNum(Math.max(0.000001, Math.min(1000, sx / out.scale)), 6);
    const csy = cleanNum(Math.max(0.000001, Math.min(1000, sy / out.scale)), 6);
    if (csx !== 1) out.scaleX = csx;
    if (csy !== 1) out.scaleY = csy;
  }

  if (cleanSkewX !== 0) out.skewXDeg = cleanSkewX;
  if (cleanSkewY !== 0) out.skewYDeg = cleanSkewY;
  return out;
}

function applyDecomposedPose<T extends PosedNode>(node: T, m: Mat): T {
  const pose = decomposePoseMatrix(m);
  const next: T = {
    ...node,
    originMm: pose.originMm,
    rotationDeg: pose.rotationDeg,
    scale: pose.scale,
  };
  if (pose.scaleX !== undefined) next.scaleX = pose.scaleX;
  else delete next.scaleX;
  if (pose.scaleY !== undefined) next.scaleY = pose.scaleY;
  else delete next.scaleY;
  if (pose.skewXDeg !== undefined) next.skewXDeg = pose.skewXDeg;
  else delete next.skewXDeg;
  if (pose.skewYDeg !== undefined) next.skewYDeg = pose.skewYDeg;
  else delete next.skewYDeg;
  return next;
}

function isAncestorOf(pm: ParentMap, maybeAncestor: Id, nodeId: Id): boolean {
  let cur = pm.get(nodeId)?.parent ?? null;
  while (cur !== null) {
    if (cur === maybeAncestor) return true;
    cur = pm.get(cur)?.parent ?? null;
  }
  return false;
}

function isEffectivelyLocked(
  doc: FigSmithDocV1,
  id: Id,
  pm: ParentMap,
  lockedLayers: Set<Id>,
): boolean {
  const n = ownGet(doc.nodes, id);
  if (!n || n.locked) return true;
  const meta = pm.get(id);
  if (meta && lockedLayers.has(meta.layer)) return true;
  let cur = meta?.parent ?? null;
  while (cur !== null) {
    const parent = ownGet(doc.nodes, cur);
    if (!parent || parent.locked) return true;
    cur = pm.get(cur)?.parent ?? null;
  }
  return false;
}

function nodeReferenceTargets(n: SceneNode): Id[] {
  switch (n.type) {
    case "connector":
      return [n.from.nodeId, n.to.nodeId];
    case "scale_bar":
      return [n.panelId];
    case "text":
      return n.pathId !== undefined ? [n.pathId] : [];
    case "linked_panel":
      return n.zoomSource ? [n.zoomSource.panelId] : [];
    case "group":
      return n.repeat?.kind === "path" ? [n.repeat.pathId] : [];
    case "parametric_membrane":
      return n.docks.map((d) => d.iconId);
    default:
      return [];
  }
}

const STUDIO_ICON_SLOTS: readonly OverrideKey[] = ["slot1", "slot2", "slot3", "stroke"];

function worldDeltaToLocal(doc: FigSmithDocV1, nodeId: Id, dxWorld: number, dyWorld: number, pm: ParentMap): Point {
  const inv = invert(parentWorld(doc, nodeId, pm));
  return [inv[0] * dxWorld + inv[2] * dyWorld, inv[1] * dxWorld + inv[3] * dyWorld];
}

function expandScopeIds(doc: FigSmithDocV1, scopeNodeIds?: Id[]): Id[] {
  const order = paintOrder(doc);
  if (scopeNodeIds === undefined) return order;
  const included = new Set<Id>();
  const addTree = (id: Id) => {
    if (included.has(id)) return;
    const n = ownGet(doc.nodes, id);
    if (!n) return;
    included.add(id);
    if (n.type === "group") {
      for (const c of n.children) addTree(c);
    }
  };
  for (const id of scopeNodeIds) addTree(id);
  return order.filter((id) => included.has(id));
}

function collectSubtreeIds(doc: FigSmithDocV1, rootIds: Id[]): Id[] {
  const out: Id[] = [];
  const seen = new Set<Id>();
  const walk = (id: Id) => {
    if (seen.has(id)) return;
    const n = ownGet(doc.nodes, id);
    if (!n) return;
    seen.add(id);
    out.push(id);
    if (n.type === "group") {
      for (const c of n.children) walk(c);
    }
  };
  for (const rid of rootIds) walk(rid);
  return out;
}

/** Deduplicate and drop any node whose ancestor is also in the list; preserve paint order. */
function topLevelSelectedInPaintOrder(doc: FigSmithDocV1, nodeIds: Id[], pm: ParentMap): Id[] {
  const rawSet = new Set(nodeIds.filter((id) => ownGet(doc.nodes, id) !== undefined));
  const topSet = new Set<Id>();
  for (const id of rawSet) {
    let cur = pm.get(id)?.parent ?? null;
    let hasSelectedAncestor = false;
    while (cur !== null) {
      if (rawSet.has(cur)) {
        hasSelectedAncestor = true;
        break;
      }
      cur = pm.get(cur)?.parent ?? null;
    }
    if (!hasSelectedAncestor) topSet.add(id);
  }
  return paintOrder(doc).filter((id) => topSet.has(id));
}

// ============================================================================
// 1. SELECT SAME
// ============================================================================

function nodeFillCriterion(doc: FigSmithDocV1, n: SceneNode): Hex | null | undefined {
  switch (n.type) {
    case "shape":
    case "vector_path":
      return resolvePaintHex(doc.theme, n.fill);
    case "labware":
      return resolvePaintHex(doc.theme, n.liquid);
    case "parametric_membrane":
      return resolvePaintHex(doc.theme, n.head);
    case "text":
      return n.runs.length > 0 ? resolvePaintHex(doc.theme, n.runs[0].ink) : undefined;
    case "icon":
      if (n.overrides.slot1) return n.overrides.slot1.toUpperCase();
      return n.style === "studio" ? doc.theme.slots[0].toUpperCase() : undefined;
    case "data_plot":
      return n.series.length > 0 ? normalizeHex(n.series[0].color) : undefined;
    default:
      return undefined;
  }
}

function nodeStrokeCriterion(doc: FigSmithDocV1, n: SceneNode): Hex | null | undefined {
  switch (n.type) {
    case "shape":
    case "vector_path":
      return resolvePaintHex(doc.theme, n.stroke);
    case "connector":
      return resolvePaintHex(doc.theme, n.stroke);
    case "scale_bar":
      return resolvePaintHex(doc.theme, n.ink);
    case "parametric_dna":
      return resolvePaintHex(doc.theme, n.strands[0]);
    case "parametric_membrane":
      return resolvePaintHex(doc.theme, n.tail);
    case "icon":
      if (n.overrides.stroke) return n.overrides.stroke.toUpperCase();
      return n.style === "studio" ? doc.theme.stroke.toUpperCase() : undefined;
    case "data_plot":
      return n.referenceLines?.[0]?.color
        ? normalizeHex(n.referenceLines[0].color)
        : doc.theme.stroke.toUpperCase();
    default:
      return undefined;
  }
}

function nodeStrokePtCriterion(n: SceneNode): number | undefined {
  switch (n.type) {
    case "shape":
    case "vector_path":
    case "connector":
    case "scale_bar":
      return n.strokePt;
    default:
      return undefined;
  }
}

function nodeFontPtCriterion(n: SceneNode): number | undefined {
  switch (n.type) {
    case "text":
    case "scale_bar":
      return n.fontPt;
    case "data_plot":
      return n.fontSizePt ?? 7;
    default:
      return undefined;
  }
}

function nodeFontFamilyCriterion(n: SceneNode): string | undefined {
  if (n.type !== "text") return undefined;
  return (n.fontFamily ?? "Arimo").trim().toLowerCase();
}

/**
 * Select all visible, unlocked nodes matching the seed node on `criterion`.
 * Resolves theme slots (`slot1..slot6`, `stroke`) to effective uppercase hex so
 * slot-colored and hex-colored nodes match intuitively.
 */
export function selectSame(doc: FigSmithDocV1, seedNodeId: Id, criterion: SelectSameCriterion): Id[] {
  const seed = ownGet(doc.nodes, seedNodeId);
  if (!seed) return [];

  const pm = parentMap(doc);
  const blockedLayers = new Set(doc.layers.filter((l) => !l.visible || l.locked).map((l) => l.id));

  const isEligible = (id: Id, n: SceneNode): boolean => {
    if (id === seedNodeId) return true;
    if (!n.visible || n.locked) return false;
    const meta = pm.get(id);
    if (meta && blockedLayers.has(meta.layer)) return false;
    let cur = meta?.parent ?? null;
    while (cur !== null) {
      const parent = ownGet(doc.nodes, cur);
      if (!parent || !parent.visible || parent.locked) return false;
      cur = pm.get(cur)?.parent ?? null;
    }
    return true;
  };

  const order = paintOrder(doc);

  switch (criterion) {
    case "type":
      return order.filter((id) => {
        const n = ownGet(doc.nodes, id);
        return n !== undefined && isEligible(id, n) && n.type === seed.type;
      });

    case "fill": {
      const target = nodeFillCriterion(doc, seed);
      if (target === undefined) return [seedNodeId];
      return order.filter((id) => {
        const n = ownGet(doc.nodes, id);
        return n !== undefined && isEligible(id, n) && nodeFillCriterion(doc, n) === target;
      });
    }

    case "stroke": {
      const target = nodeStrokeCriterion(doc, seed);
      if (target === undefined) return [seedNodeId];
      return order.filter((id) => {
        const n = ownGet(doc.nodes, id);
        return n !== undefined && isEligible(id, n) && nodeStrokeCriterion(doc, n) === target;
      });
    }

    case "strokePt": {
      const target = nodeStrokePtCriterion(seed);
      if (target === undefined) return [seedNodeId];
      return order.filter((id) => {
        const n = ownGet(doc.nodes, id);
        if (!n || !isEligible(id, n)) return false;
        const v = nodeStrokePtCriterion(n);
        return v !== undefined && Math.abs(v - target) <= 1e-3;
      });
    }

    case "fontPt": {
      const target = nodeFontPtCriterion(seed);
      if (target === undefined) return [seedNodeId];
      return order.filter((id) => {
        const n = ownGet(doc.nodes, id);
        if (!n || !isEligible(id, n)) return false;
        const v = nodeFontPtCriterion(n);
        return v !== undefined && Math.abs(v - target) <= 1e-3;
      });
    }

    case "fontFamily": {
      const target = nodeFontFamilyCriterion(seed);
      if (target === undefined) return [seedNodeId];
      return order.filter((id) => {
        const n = ownGet(doc.nodes, id);
        return n !== undefined && isEligible(id, n) && nodeFontFamilyCriterion(n) === target;
      });
    }
  }
}

// ============================================================================
// 2. GLOBAL RECOLOR ARTWORK & PALETTE HARMONIZATION
// ============================================================================

/**
 * Extract all distinct effective uppercase `#RRGGBB` colors across fills, strokes,
 * gradient stops, pattern colors, extraStrokes, text run inks, icon overrides & studio
 * theme slots, biological primitives, and `doc.symbols[*].nodes`.
 */
export function extractDocumentColors(doc: FigSmithDocV1, scopeNodeIds?: Id[]): DocumentColorEntry[] {
  const counts = new Map<Hex, { count: number; nodeIds: Set<Id> }>();
  const recordHex = (hex: Hex | null, nodeId: Id) => {
    if (!hex) return;
    let entry = counts.get(hex);
    if (!entry) {
      entry = { count: 0, nodeIds: new Set<Id>() };
      counts.set(hex, entry);
    }
    entry.count++;
    entry.nodeIds.add(nodeId);
  };
  const recordPaint = (p: Paint | null | undefined, nodeId: Id) => {
    recordHex(resolvePaintHex(doc.theme, p), nodeId);
  };
  const recordGradient = (g: FillGradient | undefined, nodeId: Id) => {
    if (!g) return;
    for (const s of g.stops) recordPaint(s.color, nodeId);
  };
  const recordPattern = (pat: FillPattern | undefined, nodeId: Id) => {
    if (!pat) return;
    recordPaint(pat.color, nodeId);
    if (pat.background !== undefined && pat.background !== null) {
      recordPaint(pat.background, nodeId);
    }
  };
  const recordExtraStrokes = (list: ExtraStroke[] | undefined, nodeId: Id) => {
    if (!list) return;
    for (const es of list) recordPaint(es.stroke, nodeId);
  };

  const scanNode = (n: SceneNode) => {
    const id = n.id;
    switch (n.type) {
      case "shape":
      case "vector_path":
        recordPaint(n.fill, id);
        recordPaint(n.stroke, id);
        recordGradient(n.fillGradient, id);
        recordPattern(n.fillPattern, id);
        recordExtraStrokes(n.extraStrokes, id);
        break;
      case "connector":
        recordPaint(n.stroke, id);
        break;
      case "text":
        for (const r of n.runs) recordPaint(r.ink, id);
        if (n.haloHex) recordHex(normalizeHex(n.haloHex), id);
        break;
      case "icon": {
        const recordedKeys = new Set<OverrideKey>();
        for (const [k, val] of Object.entries(n.overrides) as [OverrideKey, Hex | undefined][]) {
          if (!val) continue;
          recordedKeys.add(k);
          recordHex(normalizeHex(val), id);
        }
        if (n.style === "studio") {
          for (const k of STUDIO_ICON_SLOTS) {
            if (!recordedKeys.has(k)) {
              recordPaint(k, id);
            }
          }
        }
        if (n.tintHex) recordHex(normalizeHex(n.tintHex), id);
        break;
      }
      case "parametric_membrane":
        recordPaint(n.head, id);
        recordPaint(n.tail, id);
        break;
      case "parametric_dna":
        recordPaint(n.strands[0], id);
        recordPaint(n.strands[1], id);
        break;
      case "labware":
        recordPaint(n.liquid, id);
        break;
      case "microplate":
        for (const w of n.wells) recordPaint(w.fill, id);
        if (n.colorRamp) {
          recordHex(normalizeHex(n.colorRamp.low), id);
          recordHex(normalizeHex(n.colorRamp.high), id);
        }
        break;
      case "scale_bar":
        recordPaint(n.ink, id);
        break;
      case "linked_panel":
        if (n.zoomSource?.stroke) recordPaint(n.zoomSource.stroke, id);
        break;
      case "data_plot":
        for (const s of n.series) recordHex(normalizeHex(s.color), id);
        if (n.referenceLines) {
          for (const rl of n.referenceLines) {
            if (rl.color) recordHex(normalizeHex(rl.color), id);
          }
        }
        break;
      case "parametric_protein":
      case "group":
        break;
    }
  };

  const scannedSymbols = new Set<Id>();
  const scanSymbol = (symId: Id) => {
    if (scannedSymbols.has(symId)) return;
    const sym = ownGet(doc.symbols, symId);
    if (!sym) return;
    scannedSymbols.add(symId);
    const seen = new Set<Id>();
    const walkSym = (nid: Id) => {
      if (seen.has(nid)) return;
      const sn = ownGet(sym.nodes, nid);
      if (!sn) return;
      seen.add(nid);
      scanNode(sn);
      if (sn.type === "group") {
        if (sn.symbolRef) scanSymbol(sn.symbolRef);
        for (const c of sn.children) walkSym(c);
      }
    };
    for (const rid of sym.rootIds) walkSym(rid);
    for (const nid of Object.keys(sym.nodes)) walkSym(nid);
  };

  const ids = expandScopeIds(doc, scopeNodeIds);
  for (const id of ids) {
    const n = ownGet(doc.nodes, id);
    if (!n) continue;
    scanNode(n);
    if (scopeNodeIds !== undefined && n.type === "group" && n.symbolRef) {
      scanSymbol(n.symbolRef);
    }
  }

  // Full-document color extraction & CMYK audit scan every SymbolDef in doc.symbols
  if (scopeNodeIds === undefined && doc.symbols) {
    for (const symId of Object.keys(doc.symbols)) {
      scanSymbol(symId);
    }
  }

  return [...counts.entries()]
    .map(([hex, info]) => ({ hex, count: info.count, nodeIds: [...info.nodeIds] }))
    .sort((a, b) => b.count - a.count || (a.hex < b.hex ? -1 : a.hex > b.hex ? 1 : 0));
}

function recolorSingleNode(theme: Theme, n: SceneNode, normMap: Map<Hex, Hex>): SceneNode | null {
  const remapPaint = (p: Paint): { paint: Paint; changed: boolean } => {
    const eff = resolvePaintHex(theme, p);
    if (!eff) return { paint: p, changed: false };
    const mapped = normMap.get(eff);
    if (!mapped || mapped === eff) return { paint: p, changed: false };
    return { paint: mapped, changed: true };
  };

  const remapNullablePaint = (p: Paint | null): { paint: Paint | null; changed: boolean } => {
    if (p === null) return { paint: null, changed: false };
    return remapPaint(p);
  };

  const remapHex = (h: Hex): { hex: Hex; changed: boolean } => {
    const up = normalizeHex(h);
    if (!up) return { hex: h, changed: false };
    const mapped = normMap.get(up);
    if (!mapped || mapped === up) return { hex: h, changed: false };
    return { hex: mapped, changed: true };
  };

  const remapGradient = (g: FillGradient): { gradient: FillGradient; changed: boolean } => {
    let changed = false;
    const stops = g.stops.map((s) => {
      const r = remapPaint(s.color);
      if (r.changed) {
        changed = true;
        return { ...s, color: r.paint };
      }
      return s;
    });
    return changed ? { gradient: { ...g, stops }, changed: true } : { gradient: g, changed: false };
  };

  const remapPattern = (pat: FillPattern): { pattern: FillPattern; changed: boolean } => {
    let changed = false;
    const c = remapPaint(pat.color);
    if (c.changed) changed = true;
    let bg = pat.background;
    if (bg !== undefined && bg !== null) {
      const rb = remapPaint(bg);
      if (rb.changed) {
        bg = rb.paint;
        changed = true;
      }
    }
    if (!changed) return { pattern: pat, changed: false };
    const next: FillPattern = { ...pat, color: c.paint };
    if (pat.background !== undefined) next.background = bg;
    return { pattern: next, changed: true };
  };

  const remapExtraStrokes = (list: ExtraStroke[]): { list: ExtraStroke[]; changed: boolean } => {
    let changed = false;
    const next = list.map((es) => {
      const r = remapPaint(es.stroke);
      if (r.changed) {
        changed = true;
        return { ...es, stroke: r.paint };
      }
      return es;
    });
    return changed ? { list: next, changed: true } : { list, changed: false };
  };

  switch (n.type) {
    case "shape":
    case "vector_path": {
      let changed = false;
      const fillRes = remapNullablePaint(n.fill);
      if (fillRes.changed) changed = true;
      const strokeRes = remapNullablePaint(n.stroke);
      if (strokeRes.changed) changed = true;
      const gradRes = n.fillGradient ? remapGradient(n.fillGradient) : null;
      if (gradRes?.changed) changed = true;
      const patRes = n.fillPattern ? remapPattern(n.fillPattern) : null;
      if (patRes?.changed) changed = true;
      const esRes = n.extraStrokes ? remapExtraStrokes(n.extraStrokes) : null;
      if (esRes?.changed) changed = true;

      if (changed) {
        const next = { ...n, fill: fillRes.paint, stroke: strokeRes.paint };
        if (gradRes) next.fillGradient = gradRes.gradient;
        if (patRes) next.fillPattern = patRes.pattern;
        if (esRes) next.extraStrokes = esRes.list;
        return next;
      }
      return null;
    }

    case "connector": {
      const s = remapPaint(n.stroke);
      return s.changed ? { ...n, stroke: s.paint } : null;
    }

    case "text": {
      let changed = false;
      const runs = n.runs.map((r) => {
        const res = remapPaint(r.ink);
        if (res.changed) {
          changed = true;
          return { ...r, ink: res.paint };
        }
        return r;
      });
      const haloRes = n.haloHex ? remapHex(n.haloHex) : null;
      if (haloRes?.changed) changed = true;
      if (changed) {
        const next = { ...n, runs };
        if (haloRes) next.haloHex = haloRes.hex;
        return next;
      }
      return null;
    }

    case "icon": {
      let changed = false;
      const nextOverrides: Partial<Record<OverrideKey, Hex>> = { ...n.overrides };
      for (const [k, v] of Object.entries(n.overrides) as [OverrideKey, Hex | undefined][]) {
        if (!v) continue;
        const r = remapHex(v);
        if (r.changed) {
          nextOverrides[k] = r.hex;
          changed = true;
        }
      }
      if (n.style === "studio") {
        for (const k of STUDIO_ICON_SLOTS) {
          if (n.overrides[k] !== undefined) continue;
          const eff = resolvePaintHex(theme, k);
          if (!eff) continue;
          const mapped = normMap.get(eff);
          if (mapped && mapped !== eff) {
            nextOverrides[k] = mapped;
            changed = true;
          }
        }
      }
      const tintRes = n.tintHex ? remapHex(n.tintHex) : null;
      if (tintRes?.changed) changed = true;
      if (changed) {
        const next = { ...n, overrides: nextOverrides };
        if (tintRes) next.tintHex = tintRes.hex;
        return next;
      }
      return null;
    }

    case "parametric_membrane": {
      const h = remapPaint(n.head);
      const t = remapPaint(n.tail);
      return h.changed || t.changed ? { ...n, head: h.paint, tail: t.paint } : null;
    }

    case "parametric_dna": {
      const s0 = remapPaint(n.strands[0]);
      const s1 = remapPaint(n.strands[1]);
      return s0.changed || s1.changed ? { ...n, strands: [s0.paint, s1.paint] } : null;
    }

    case "labware": {
      const liq = remapPaint(n.liquid);
      return liq.changed ? { ...n, liquid: liq.paint } : null;
    }

    case "microplate": {
      let changed = false;
      const wells = n.wells.map((w) => {
        const r = remapNullablePaint(w.fill);
        if (r.changed) {
          changed = true;
          return { ...w, fill: r.paint };
        }
        return w;
      });
      let colorRamp = n.colorRamp;
      if (colorRamp) {
        const lo = remapHex(colorRamp.low);
        const hi = remapHex(colorRamp.high);
        if (lo.changed || hi.changed) {
          changed = true;
          colorRamp = { ...colorRamp, low: lo.hex, high: hi.hex };
        }
      }
      if (changed) {
        const next = { ...n, wells };
        if (colorRamp) next.colorRamp = colorRamp;
        return next;
      }
      return null;
    }

    case "scale_bar": {
      const ink = remapPaint(n.ink);
      return ink.changed ? { ...n, ink: ink.paint } : null;
    }

    case "linked_panel": {
      if (n.zoomSource?.stroke) {
        const s = remapPaint(n.zoomSource.stroke);
        if (s.changed) {
          return { ...n, zoomSource: { ...n.zoomSource, stroke: s.paint } };
        }
      }
      return null;
    }

    case "data_plot": {
      let changed = false;
      const series = n.series.map((s) => {
        const r = remapHex(s.color);
        if (r.changed) {
          changed = true;
          return { ...s, color: r.hex };
        }
        return s;
      });
      let referenceLines = n.referenceLines;
      if (referenceLines) {
        referenceLines = referenceLines.map((rl) => {
          if (!rl.color) return rl;
          const r = remapHex(rl.color);
          if (r.changed) {
            changed = true;
            return { ...rl, color: r.hex };
          }
          return rl;
        });
      }
      if (changed) {
        const next = { ...n, series };
        if (referenceLines) next.referenceLines = referenceLines;
        return next;
      }
      return null;
    }

    case "parametric_protein":
    case "group":
      return null;
  }
}

/**
 * Atomically remap matching effective colors across `doc.nodes` AND `doc.symbols`,
 * skipping locked nodes, nodes with locked ancestors, and nodes in locked layers.
 */
export function buildGlobalRecolorWithSymbols(
  doc: FigSmithDocV1,
  colorMap: Record<Hex, Hex>,
  scopeNodeIds?: Id[],
): { edits: Edit[]; symbols: Record<Id, SymbolDef> } {
  const existingSymbols: Record<Id, SymbolDef> = doc.symbols ? { ...doc.symbols } : {};
  const normMap = new Map<Hex, Hex>();
  for (const [k, v] of Object.entries(colorMap)) {
    const from = normalizeHex(k);
    const to = normalizeHex(v);
    if (from && to && from !== to) normMap.set(from, to);
  }
  if (normMap.size === 0) return { edits: [], symbols: existingSymbols };

  const pm = parentMap(doc);
  const lockedLayers = new Set(doc.layers.filter((l) => l.locked).map((l) => l.id));
  const edits: Edit[] = [];
  const ids = expandScopeIds(doc, scopeNodeIds);
  const scopedSymbolIds = new Set<Id>();

  for (const id of ids) {
    if (isEffectivelyLocked(doc, id, pm, lockedLayers)) continue;
    const n = ownGet(doc.nodes, id);
    if (!n) continue;
    if (scopeNodeIds !== undefined && n.type === "group" && n.symbolRef) {
      scopedSymbolIds.add(n.symbolRef);
    }
    const updated = recolorSingleNode(doc.theme, n, normMap);
    if (updated) edits.push({ op: "put", node: updated });
  }

  const nextSymbols: Record<Id, SymbolDef> = { ...existingSymbols };
  if (doc.symbols) {
    const targetSymbolIds = new Set<Id>();
    const enqueueSym = (symId: Id) => {
      if (targetSymbolIds.has(symId)) return;
      const sym = ownGet(doc.symbols, symId);
      if (!sym) return;
      targetSymbolIds.add(symId);
      for (const sn of Object.values(sym.nodes)) {
        if (sn.type === "group" && sn.symbolRef) enqueueSym(sn.symbolRef);
      }
    };
    if (scopeNodeIds === undefined) {
      for (const symId of Object.keys(doc.symbols)) enqueueSym(symId);
    } else {
      for (const symId of scopedSymbolIds) enqueueSym(symId);
    }

    for (const symId of targetSymbolIds) {
      const sym = ownGet(doc.symbols, symId);
      if (!sym) continue;
      // Build local parent map inside symbol to respect locked ancestor groups
      const symParent = new Map<Id, Id | null>();
      const walkSym = (nid: Id, parent: Id | null) => {
        if (symParent.has(nid)) return;
        symParent.set(nid, parent);
        const sn = ownGet(sym.nodes, nid);
        if (sn?.type === "group") {
          for (const c of sn.children) walkSym(c, nid);
        }
      };
      for (const rid of sym.rootIds) walkSym(rid, null);

      const isSymNodeLocked = (nid: Id): boolean => {
        let cur: Id | null = nid;
        while (cur !== null) {
          const sn = ownGet(sym.nodes, cur);
          if (!sn || sn.locked) return true;
          cur = symParent.get(cur) ?? null;
        }
        return false;
      };

      let symChanged = false;
      const nextSymNodes: Record<Id, SceneNode> = { ...sym.nodes };
      for (const [nid, sn] of Object.entries(sym.nodes)) {
        if (isSymNodeLocked(nid)) continue;
        const updated = recolorSingleNode(doc.theme, sn, normMap);
        if (updated) {
          nextSymNodes[nid] = updated;
          symChanged = true;
        }
      }
      if (symChanged) {
        nextSymbols[symId] = { ...sym, nodes: nextSymNodes };
      }
    }
  }

  return { edits, symbols: nextSymbols };
}

/**
 * Remap every matching effective color across shapes, paths, connectors, text runs,
 * gradients, patterns, extraStrokes, icon overrides/studio slots, and primitives in
 * one atomic edit batch (skipping locked nodes, locked ancestors, and locked layers).
 */
export function buildGlobalRecolorEdits(
  doc: FigSmithDocV1,
  colorMap: Record<Hex, Hex>,
  scopeNodeIds?: Id[],
): Edit[] {
  return buildGlobalRecolorWithSymbols(doc, colorMap, scopeNodeIds).edits;
}

/**
 * Map arbitrary imported ggplot2 / Prism / matplotlib hex colors onto the target
 * journal / Okabe-Ito palette slots while preserving near-white paper backgrounds
 * and near-black / charcoal text & axes.
 */
export function buildPaletteHarmonizeMap(colors: Hex[], targetPalette: Palette): Record<Hex, Hex> {
  const slots = PALETTES[targetPalette].slots.map((s) => s.toUpperCase());
  const out: Record<Hex, Hex> = {};

  const unique: Hex[] = [];
  const seen = new Set<Hex>();
  for (const raw of colors) {
    const h = normalizeHex(raw);
    if (h && !seen.has(h)) {
      seen.add(h);
      unique.push(h);
    }
  }

  const chromatic: { hex: Hex; lab: [number, number, number] }[] = [];
  for (const hex of unique) {
    const lab = hexToOklab(hex);
    const [L, a, b] = lab;
    const C = Math.hypot(a, b);
    // Preserve near-white backgrounds, near-black / charcoal text & axes, and pure light/mid neutral grays
    const isNearWhite = L >= 0.92 && C <= 0.035;
    const isNearBlackCharcoal = L <= 0.3 && C <= 0.04;
    const isNeutralGray = targetPalette !== "monochrome" && C <= 0.018;
    if (isNearWhite || isNearBlackCharcoal || isNeutralGray) {
      out[hex] = hex;
    } else {
      chromatic.push({ hex, lab });
    }
  }

  if (chromatic.length === 0) return out;

  const slotLabs = slots.map((hex) => ({ hex, lab: hexToOklab(hex) }));

  const colorDist = (c1: [number, number, number], c2: [number, number, number]): number => {
    if (targetPalette === "monochrome") {
      return Math.abs(c1[0] - c2[0]);
    }
    const dL = (c1[0] - c2[0]) * 0.65;
    const da = c1[1] - c2[1];
    const db = c1[2] - c2[2];
    return Math.hypot(dL, da, db);
  };

  // Greedy best-pair unique assignment so distinct data series map to distinct palette slots
  const remainingInput = new Set(chromatic.map((_, i) => i));
  const remainingSlots = new Set(slotLabs.map((_, j) => j));

  while (remainingInput.size > 0 && remainingSlots.size > 0) {
    let bestI = -1;
    let bestJ = -1;
    let bestD = Infinity;
    for (const i of remainingInput) {
      for (const j of remainingSlots) {
        const d = colorDist(chromatic[i].lab, slotLabs[j].lab);
        if (d < bestD) {
          bestD = d;
          bestI = i;
          bestJ = j;
        }
      }
    }
    if (bestI < 0 || bestJ < 0) break;
    out[chromatic[bestI].hex] = slotLabs[bestJ].hex;
    remainingInput.delete(bestI);
    remainingSlots.delete(bestJ);
  }

  // If more than 6 chromatic colors exist, map leftovers to nearest palette slot
  for (const i of remainingInput) {
    let bestJ = 0;
    let bestD = Infinity;
    for (let j = 0; j < slotLabs.length; j++) {
      const d = colorDist(chromatic[i].lab, slotLabs[j].lab);
      if (d < bestD) {
        bestD = d;
        bestJ = j;
      }
    }
    out[chromatic[i].hex] = slotLabs[bestJ].hex;
  }

  return out;
}

// ============================================================================
// 3. KEY-OBJECT ALIGNMENT & EXACT-MM GAP DISTRIBUTE
// ============================================================================

function filterHierarchyForKeyObject(
  doc: FigSmithDocV1,
  nodeIds: Id[],
  keyObjectId: Id | null,
  pm: ParentMap,
): Id[] {
  let candidates = [...new Set(nodeIds)].filter((id) => ownGet(doc.nodes, id) !== undefined);
  if (keyObjectId !== null && ownGet(doc.nodes, keyObjectId) !== undefined) {
    candidates = candidates.filter(
      (id) =>
        id === keyObjectId ||
        (!isAncestorOf(pm, id, keyObjectId) && !isAncestorOf(pm, keyObjectId, id)),
    );
  }
  return topLevelSelectedInPaintOrder(doc, candidates, pm);
}

/**
 * Align all selected posed unlocked nodes to `keyObjectId`, keeping `keyObjectId`
 * completely stationary (0 delta; no edit emitted for `keyObjectId` or its ancestors/descendants).
 */
export function buildKeyObjectAlignEdits(
  doc: FigSmithDocV1,
  nodeIds: Id[],
  keyObjectId: Id,
  mode: KeyObjectAlignMode,
): Edit[] {
  const pm = parentMap(doc);
  const keyBounds = worldBounds(doc, keyObjectId, pm);
  if (!keyBounds) return [];

  const filteredIds = filterHierarchyForKeyObject(doc, nodeIds, keyObjectId, pm);
  const edits: Edit[] = [];

  for (const id of filteredIds) {
    if (id === keyObjectId) continue;
    const n = ownGet(doc.nodes, id);
    if (!n || !hasPose(n) || n.locked) continue;
    const b = worldBounds(doc, id, pm);
    if (!b) continue;

    let dxWorld = 0;
    let dyWorld = 0;
    switch (mode) {
      case "left":
        dxWorld = keyBounds.x - b.x;
        break;
      case "centerX":
        dxWorld = keyBounds.x + keyBounds.w / 2 - (b.x + b.w / 2);
        break;
      case "right":
        dxWorld = keyBounds.x + keyBounds.w - (b.x + b.w);
        break;
      case "top":
        dyWorld = keyBounds.y - b.y;
        break;
      case "centerY":
        dyWorld = keyBounds.y + keyBounds.h / 2 - (b.y + b.h / 2);
        break;
      case "bottom":
        dyWorld = keyBounds.y + keyBounds.h - (b.y + b.h);
        break;
    }

    const [dxLocal, dyLocal] = worldDeltaToLocal(doc, id, dxWorld, dyWorld, pm);
    const nextOrigin: Point = [mm3(n.originMm[0] + dxLocal), mm3(n.originMm[1] + dyLocal)];
    if (nextOrigin[0] !== n.originMm[0] || nextOrigin[1] !== n.originMm[1]) {
      edits.push({ op: "put", node: { ...n, originMm: nextOrigin } as SceneNode });
    }
  }

  return edits;
}

/**
 * Distribute nodes with exact `gapMm` spacing along `axis`, anchored stationary on
 * `keyObjectId` (or the leftmost / topmost node if `keyObjectId` is null).
 */
export function buildExactGapDistributeEdits(
  doc: FigSmithDocV1,
  nodeIds: Id[],
  keyObjectId: Id | null,
  axis: "x" | "y",
  gapMm: number,
): Edit[] {
  if (!Number.isFinite(gapMm)) return [];
  const pm = parentMap(doc);
  const rawIds =
    keyObjectId && ownGet(doc.nodes, keyObjectId) !== undefined && !nodeIds.includes(keyObjectId)
      ? [...nodeIds, keyObjectId]
      : nodeIds;
  const filteredIds = filterHierarchyForKeyObject(doc, rawIds, keyObjectId, pm);

  type Item = { id: Id; node: PosedNode; box: Box };
  const items: Item[] = [];
  for (const id of filteredIds) {
    const n = ownGet(doc.nodes, id);
    if (!n || !hasPose(n)) continue;
    if (n.locked && id !== keyObjectId) continue;
    const b = worldBounds(doc, id, pm);
    if (!b) continue;
    items.push({ id, node: n, box: b });
  }
  if (items.length < 2) return [];

  const isX = axis === "x";
  items.sort((a, b) => {
    const da = isX ? a.box.x : a.box.y;
    const db = isX ? b.box.x : b.box.y;
    if (da !== db) return da - db;
    const ca = isX ? a.box.x + a.box.w / 2 : a.box.y + a.box.h / 2;
    const cb = isX ? b.box.x + b.box.w / 2 : b.box.y + b.box.h / 2;
    if (ca !== cb) return ca - cb;
    return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
  });

  let anchorIdx = keyObjectId ? items.findIndex((it) => it.id === keyObjectId) : 0;
  if (anchorIdx < 0) anchorIdx = 0;

  const targetStart = new Array<number>(items.length);
  const targetEnd = new Array<number>(items.length);

  targetStart[anchorIdx] = isX ? items[anchorIdx].box.x : items[anchorIdx].box.y;
  targetEnd[anchorIdx] = targetStart[anchorIdx] + (isX ? items[anchorIdx].box.w : items[anchorIdx].box.h);

  for (let i = anchorIdx + 1; i < items.length; i++) {
    const size = isX ? items[i].box.w : items[i].box.h;
    targetStart[i] = targetEnd[i - 1] + gapMm;
    targetEnd[i] = targetStart[i] + size;
  }

  for (let i = anchorIdx - 1; i >= 0; i--) {
    const size = isX ? items[i].box.w : items[i].box.h;
    targetEnd[i] = targetStart[i + 1] - gapMm;
    targetStart[i] = targetEnd[i] - size;
  }

  const edits: Edit[] = [];
  for (let i = 0; i < items.length; i++) {
    if (i === anchorIdx) continue;
    const it = items[i];
    if (it.node.locked) continue;
    const curStart = isX ? it.box.x : it.box.y;
    const delta = targetStart[i] - curStart;
    const [dxLocal, dyLocal] = worldDeltaToLocal(doc, it.id, isX ? delta : 0, isX ? 0 : delta, pm);
    const nextOrigin: Point = [mm3(it.node.originMm[0] + dxLocal), mm3(it.node.originMm[1] + dyLocal)];
    if (nextOrigin[0] !== it.node.originMm[0] || nextOrigin[1] !== it.node.originMm[1]) {
      edits.push({ op: "put", node: { ...it.node, originMm: nextOrigin } as SceneNode });
    }
  }

  return edits;
}

// ============================================================================
// 4. GROUP WRAPPING HELPER (USED BY CLIPPING MASKS & PARAMETRIC REPEATS)
// ============================================================================

function buildWrapIntoGroupEdits(
  doc: FigSmithDocV1,
  orderedIds: Id[],
  targetAnchorId: Id,
  groupId: Id,
  extra: Partial<Pick<GroupNode, "name" | "clipChildId" | "repeat">>,
): Edit[] {
  if (orderedIds.length === 0 || ownGet(doc.nodes, groupId) !== undefined) return [];
  const pm = parentMap(doc);
  const anchorMeta = pm.get(targetAnchorId);
  if (!anchorMeta) return [];

  const targetParentId = anchorMeta.parent;
  const targetLayerId = anchorMeta.layer;
  const targetParentWorld: Mat = targetParentId ? worldMatrix(doc, targetParentId, pm) : IDENTITY;
  const targetParentInv = invert(targetParentWorld);

  // Express each posed child's affine transform in targetParent coordinates
  const childLocalPoses = new Map<Id, { origin: Point; relMat?: Mat; changedParent: boolean }>();
  for (const id of orderedIds) {
    const n = ownGet(doc.nodes, id);
    if (!n || !hasPose(n)) continue;
    const meta = pm.get(id);
    if (meta?.parent === targetParentId) {
      childLocalPoses.set(id, {
        origin: [n.originMm[0], n.originMm[1]],
        changedParent: false,
      });
    } else {
      const wm = worldMatrix(doc, id, pm);
      const rel = mul(targetParentInv, wm);
      childLocalPoses.set(id, {
        origin: [mm3(rel[4]), mm3(rel[5])],
        relMat: rel,
        changedParent: true,
      });
    }
  }

  const origins = [...childLocalPoses.values()].map((p) => p.origin);
  const gx = origins.length > 0 ? mm3(Math.min(...origins.map((o) => o[0]))) : 0;
  const gy = origins.length > 0 ? mm3(Math.min(...origins.map((o) => o[1]))) : 0;

  const group: GroupNode = {
    id: groupId,
    name: cleanLabel(extra.name ?? groupId, groupId),
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [gx, gy],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: orderedIds,
    panel: null,
  };
  if (extra.clipChildId !== undefined) group.clipChildId = extra.clipChildId;
  if (extra.repeat !== undefined) group.repeat = extra.repeat;

  const edits: Edit[] = [];

  for (const id of orderedIds) {
    const n = ownGet(doc.nodes, id);
    if (!n || !hasPose(n)) continue;
    const p = childLocalPoses.get(id)!;
    if (p.changedParent && p.relMat) {
      const shifted: Mat = [
        p.relMat[0],
        p.relMat[1],
        p.relMat[2],
        p.relMat[3],
        p.relMat[4] - gx,
        p.relMat[5] - gy,
      ];
      edits.push({ op: "put", node: applyDecomposedPose(n, shifted) });
    } else {
      edits.push({
        op: "put",
        node: {
          ...n,
          originMm: [mm3(p.origin[0] - gx), mm3(p.origin[1] - gy)],
        } as SceneNode,
      });
    }
  }

  edits.push({ op: "put", node: group });

  // Remove selected IDs from all old parents/layers and splice `groupId` into target parent/layer
  const selSet = new Set(orderedIds);
  const touchedParentGroups = new Map<Id, Id[]>();
  let layersChanged = false;
  const nextLayers = doc.layers.map((l) => ({ ...l, roots: [...l.roots] }));

  for (const id of orderedIds) {
    const meta = pm.get(id);
    if (!meta) continue;
    if (meta.parent !== null) {
      if (!touchedParentGroups.has(meta.parent)) {
        const pg = ownGet(doc.nodes, meta.parent);
        if (pg?.type === "group") touchedParentGroups.set(meta.parent, [...pg.children]);
      }
    }
  }

  if (targetParentId !== null) {
    const pg = ownGet(doc.nodes, targetParentId) as GroupNode;
    const origList = touchedParentGroups.get(targetParentId) ?? [...pg.children];
    const insertIdx = origList.findIndex((cid) => selSet.has(cid));
    const filtered = origList.filter((cid) => !selSet.has(cid));
    filtered.splice(insertIdx >= 0 ? insertIdx : filtered.length, 0, groupId);
    touchedParentGroups.set(targetParentId, filtered);
  }

  // Strip moved nodes from any other parent groups
  for (const [pid, list] of touchedParentGroups) {
    if (pid === targetParentId) continue;
    touchedParentGroups.set(pid, list.filter((cid) => !selSet.has(cid)));
  }

  // Update layers: strip moved roots everywhere, and insert `groupId` in target layer if targetParentId === null
  for (const l of nextLayers) {
    const hasSel = l.roots.some((rid) => selSet.has(rid));
    if (targetParentId === null && l.id === targetLayerId) {
      const insertIdx = l.roots.findIndex((rid) => selSet.has(rid));
      const filtered = l.roots.filter((rid) => !selSet.has(rid));
      filtered.splice(insertIdx >= 0 ? insertIdx : filtered.length, 0, groupId);
      l.roots = filtered;
      layersChanged = true;
    } else if (hasSel) {
      l.roots = l.roots.filter((rid) => !selSet.has(rid));
      layersChanged = true;
    }
  }

  for (const [pid, nextChildren] of touchedParentGroups) {
    const pg = ownGet(doc.nodes, pid);
    if (pg?.type === "group") {
      const nextPg: GroupNode = { ...pg, children: nextChildren };
      if (nextPg.clipChildId !== undefined && selSet.has(nextPg.clipChildId)) {
        delete nextPg.clipChildId;
      }
      edits.push({ op: "put", node: nextPg });
    }
  }
  if (layersChanged) {
    edits.push({ op: "layers", layers: nextLayers });
  }

  return edits;
}

// ============================================================================
// 5. CLIPPING MASKS (Cmd+7)
// ============================================================================

/**
 * Create a clipping mask group using the topmost `ShapeNode` or `VectorPathNode`
 * in `nodeIds` as `clipChildId`, wrapping all selected nodes while preserving
 * world coordinates.
 */
export function buildMakeClippingMaskEdits(doc: FigSmithDocV1, nodeIds: Id[], groupId: Id): Edit[] {
  if (ownGet(doc.nodes, groupId) !== undefined) return [];
  const pm = parentMap(doc);
  const eligible = topLevelSelectedInPaintOrder(doc, nodeIds, pm).filter((id) => {
    const n = ownGet(doc.nodes, id);
    return n !== undefined && !n.locked && !(n.type === "group" && n.panel !== null);
  });
  if (eligible.length < 2) return [];

  // Paint order is back-to-front, so the last ShapeNode or VectorPathNode is topmost
  let clipId: Id | null = null;
  for (let i = eligible.length - 1; i >= 0; i--) {
    const n = ownGet(doc.nodes, eligible[i]);
    if (n && (n.type === "shape" || n.type === "vector_path")) {
      clipId = n.id;
      break;
    }
  }
  if (!clipId) return [];

  return buildWrapIntoGroupEdits(doc, eligible, clipId, groupId, {
    name: groupId,
    clipChildId: clipId,
  });
}

/**
 * Release a clipping mask: if the group carries any non-default state (panel, repeat,
 * symbolRef, flip, non-uniform scale, skew, opacity < 1, blendMode, hidden, or shadow),
 * only clear `clipChildId` so zero group state is lost. Plain uniform/identity mask
 * groups are dissolved cleanly while preserving exact child world transforms.
 */
export function buildReleaseClippingMaskEdits(doc: FigSmithDocV1, groupId: Id): Edit[] {
  const g = ownGet(doc.nodes, groupId);
  if (!g || g.type !== "group" || g.locked || g.clipChildId === undefined) return [];

  const hasNonDefaultGroupState =
    g.panel !== null ||
    g.repeat !== undefined ||
    g.symbolRef !== undefined ||
    Boolean(g.flipX) ||
    Boolean(g.flipY) ||
    (g.scaleX !== undefined && g.scaleX !== 1) ||
    (g.scaleY !== undefined && g.scaleY !== 1) ||
    Boolean(g.skewXDeg) ||
    Boolean(g.skewYDeg) ||
    g.opacity < 1 ||
    (g.blendMode !== undefined && g.blendMode !== "normal") ||
    g.visible === false ||
    Boolean(g.shadow);

  if (hasNonDefaultGroupState) {
    const next = { ...g };
    delete next.clipChildId;
    return [{ op: "put", node: next }];
  }

  const pm = parentMap(doc);
  const meta = pm.get(groupId);
  if (!meta) return [];

  const gm = poseMatrix(g);
  const edits: Edit[] = [{ op: "remove", nodeId: groupId }];

  for (const cid of g.children) {
    const child = ownGet(doc.nodes, cid);
    if (!child) continue;
    if (hasPose(child)) {
      const composed = mul(gm, poseMatrix(child));
      edits.push({ op: "put", node: applyDecomposedPose(child, composed) });
    }
  }

  if (meta.parent !== null) {
    const pg = ownGet(doc.nodes, meta.parent);
    if (pg?.type === "group") {
      const nextChildren = [...pg.children];
      const idx = nextChildren.indexOf(groupId);
      if (idx >= 0) nextChildren.splice(idx, 1, ...g.children);
      else nextChildren.push(...g.children);
      edits.push({ op: "put", node: { ...pg, children: nextChildren } });
    }
  } else {
    const nextLayers = doc.layers.map((l) => {
      if (l.id !== meta.layer) return l;
      const nextRoots = [...l.roots];
      const idx = nextRoots.indexOf(groupId);
      if (idx >= 0) nextRoots.splice(idx, 1, ...g.children);
      else nextRoots.push(...g.children);
      return { ...l, roots: nextRoots };
    });
    edits.push({ op: "layers", layers: nextLayers });
  }

  return edits;
}

// ============================================================================
// 6. ZOOM LOUPE / INSET GENERATOR
// ============================================================================

/**
 * Create a new `LinkedPanelNode` zoom inset referencing `sourcePanelId`'s provenance
 * with composed `cropRect`, optional `clipShape`, `zoomSource` callout metadata,
 * inherited `flipX`/`flipY`, and aspect-matched height.
 */
export function buildZoomLoupeEdits(
  doc: FigSmithDocV1,
  sourcePanelId: Id,
  rectNorm: NormRect,
  insetOriginMm: Point,
  insetWidthMm: Mm,
  insetId: Id,
  clipShape?: PanelClipShape,
): Edit[] {
  const src = ownGet(doc.nodes, sourcePanelId);
  if (!src || src.type !== "linked_panel") return [];
  if (ownGet(doc.nodes, insetId) !== undefined) return [];
  if (
    !Number.isFinite(insetWidthMm) ||
    insetWidthMm <= 0 ||
    !Number.isFinite(insetOriginMm[0]) ||
    !Number.isFinite(insetOriginMm[1]) ||
    !Number.isFinite(rectNorm.x) ||
    !Number.isFinite(rectNorm.y) ||
    !Number.isFinite(rectNorm.w) ||
    !Number.isFinite(rectNorm.h) ||
    rectNorm.w <= 0 ||
    rectNorm.h <= 0
  ) {
    return [];
  }
  if (!Object.hasOwn(doc.provenance, src.sourceId)) return [];

  // Clamp [x0, x1] and [y0, y1] BEFORE computing widths so out-of-bounds inputs stay clean
  const x0 = clamp01(rectNorm.x);
  const x1 = clamp01(rectNorm.x + rectNorm.w);
  const y0 = clamp01(rectNorm.y);
  const y1 = clamp01(rectNorm.y + rectNorm.h);
  if (x1 - x0 <= 1e-6 || y1 - y0 <= 1e-6) return [];

  const rx = cleanNum(x0, 6);
  const ry = cleanNum(y0, 6);
  const rw = cleanNum(Math.min(1 - rx, Math.max(0.000001, x1 - x0)), 6);
  const rh = cleanNum(Math.min(1 - ry, Math.max(0.000001, y1 - y0)), 6);
  if (rw <= 0 || rh <= 0 || rx + rw > 1.0001 || ry + rh > 1.0001) return [];
  const cleanRect: NormRect = { x: rx, y: ry, w: rw, h: rh };

  // Compose inset cropRect against sourcePanel's existing cropRect
  const sc = src.cropRect ?? { x: 0, y: 0, w: 1, h: 1 };
  const cx0 = clamp01(sc.x + rx * sc.w);
  const cx1 = clamp01(sc.x + (rx + rw) * sc.w);
  const cy0 = clamp01(sc.y + ry * sc.h);
  const cy1 = clamp01(sc.y + (ry + rh) * sc.h);
  if (cx1 - cx0 <= 1e-6 || cy1 - cy0 <= 1e-6) return [];

  const composedX = cleanNum(cx0, 6);
  const composedY = cleanNum(cy0, 6);
  const composedW = cleanNum(Math.min(1 - composedX, Math.max(0.000001, cx1 - cx0)), 6);
  const composedH = cleanNum(Math.min(1 - composedY, Math.max(0.000001, cy1 - cy0)), 6);
  if (composedW <= 0 || composedH <= 0 || composedX + composedW > 1.0001 || composedY + composedH > 1.0001) {
    return [];
  }
  const composedCrop: NormRect = { x: composedX, y: composedY, w: composedW, h: composedH };

  const cropW = src.widthMm * rw;
  const cropH = src.heightMm * rh;
  const aspect = cropW > 0 ? cropH / cropW : 1;
  const widthMm = mm3(Math.max(0.5, insetWidthMm));
  const heightMm = mm3(Math.max(0.5, widthMm * aspect));

  const srcProv = ownGet(doc.provenance, src.sourceId);
  const inset: LinkedPanelNode = {
    id: insetId,
    name: cleanLabel(`${src.name} zoom`, insetId),
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [mm3(insetOriginMm[0]), mm3(insetOriginMm[1])],
    rotationDeg: 0,
    scale: 1,
    type: "linked_panel",
    sourceId: srcProv ? insetId : src.sourceId,
    widthMm,
    heightMm,
    cropRect: composedCrop,
    zoomSource: {
      panelId: sourcePanelId,
      rectNorm: cleanRect,
      showCalloutLines: true,
      stroke: "stroke",
      strokePt: 0.75,
    },
  };
  if (src.flipX) inset.flipX = true;
  if (src.flipY) inset.flipY = true;
  if (clipShape !== undefined) {
    inset.clipShape = clipShape;
  }

  const pm = parentMap(doc);
  const srcLayer = pm.get(sourcePanelId)?.layer;
  const edits = insertEdits(doc, inset, null, srcLayer);
  if (srcProv) {
    // Bind cloned provenance under `insetId` so `sourceId === panel.id` satisfies Rust v1 schema.
    return edits.map((e) =>
      e.op === "put" && e.node.id === insetId
        ? { op: "bind", node: inset, source: structuredClone(srcProv) }
        : e,
    );
  }
  return edits;
}

// ============================================================================
// 7. LIVE SYMBOLS
// ============================================================================

/**
 * Extract selected nodes into a `SymbolDef` (normalized to `[0, 0]` in target-parent
 * coordinates) and build edits replacing the selection with a `GroupNode` referencing
 * `symbolRef: symbolId`. Refuses `symbolId` collisions and cross-boundary references.
 */
export function buildCreateSymbolEdits(
  doc: FigSmithDocV1,
  nodeIds: Id[],
  symbolId: Id,
  symbolName: string,
  instanceGroupId: Id,
): { symbols: Record<Id, SymbolDef>; edits: Edit[] } {
  if (doc.symbols && Object.hasOwn(doc.symbols, symbolId)) {
    return { symbols: doc.symbols, edits: [] };
  }
  const existingSymbols: Record<Id, SymbolDef> = doc.symbols ? { ...doc.symbols } : {};
  if (ownGet(doc.nodes, instanceGroupId) !== undefined) {
    return { symbols: existingSymbols, edits: [] };
  }

  const pm = parentMap(doc);
  const topRoots = topLevelSelectedInPaintOrder(doc, nodeIds, pm).filter((id) => {
    const n = ownGet(doc.nodes, id);
    return n !== undefined && !n.locked && !(n.type === "group" && n.panel !== null);
  });
  if (topRoots.length === 0) {
    return { symbols: existingSymbols, edits: [] };
  }

  const allMovedIds = collectSubtreeIds(doc, topRoots);
  const movedSet = new Set(allMovedIds);

  // Filter out connectors/scale_bars whose targets are not also in movedSet
  const validRoots = topRoots.filter((id) => {
    const n = ownGet(doc.nodes, id);
    if (!n) return false;
    if (n.type === "connector") return movedSet.has(n.from.nodeId) && movedSet.has(n.to.nodeId);
    if (n.type === "scale_bar") return movedSet.has(n.panelId);
    return true;
  });
  if (validRoots.length === 0) {
    return { symbols: existingSymbols, edits: [] };
  }

  const validMovedIds = collectSubtreeIds(doc, validRoots);
  const validMovedSet = new Set(validMovedIds);

  // Reject cross-boundary references: moved node -> outside validMovedSet
  for (const id of validMovedIds) {
    const n = ownGet(doc.nodes, id);
    if (!n) continue;
    for (const refId of nodeReferenceTargets(n)) {
      if (!validMovedSet.has(refId)) {
        return { symbols: doc.symbols ?? {}, edits: [] };
      }
    }
  }
  // Reject cross-boundary references: external node -> inside validMovedSet
  for (const [id, n] of Object.entries(doc.nodes)) {
    if (validMovedSet.has(id)) continue;
    for (const refId of nodeReferenceTargets(n)) {
      if (validMovedSet.has(refId)) {
        return { symbols: doc.symbols ?? {}, edits: [] };
      }
    }
  }
  // Reject if an existing symbol references any moved doc node via doc-fallback
  if (doc.symbols) {
    for (const sym of Object.values(doc.symbols)) {
      for (const sn of Object.values(sym.nodes)) {
        for (const refId of nodeReferenceTargets(sn)) {
          if (!Object.hasOwn(sym.nodes, refId) && validMovedSet.has(refId)) {
            return { symbols: doc.symbols, edits: [] };
          }
        }
      }
    }
  }

  const firstMeta = pm.get(validRoots[0])!;
  const targetParentId = firstMeta.parent;
  const targetLayerId = firstMeta.layer;
  const targetParentWorld: Mat = targetParentId ? worldMatrix(doc, targetParentId, pm) : IDENTITY;
  const targetParentInv = invert(targetParentWorld);

  // Compute combined bounding box of all selected roots in target-parent coordinates
  let combined: Box | null = null;
  for (const id of validRoots) {
    const orig = ownGet(doc.nodes, id);
    if (!orig) continue;
    let pb: Box | null = null;
    if (hasPose(orig) && !(orig.type === "group" && orig.repeat)) {
      const rel =
        pm.get(id)?.parent === targetParentId
          ? poseMatrix(orig)
          : mul(targetParentInv, worldMatrix(doc, id, pm));
      pb = transformBox(rel, localBox(doc, orig));
    } else {
      const wb = worldBounds(doc, id, pm);
      if (wb) pb = transformBox(targetParentInv, wb);
    }
    if (pb) combined = combined ? union(combined, pb) : pb;
  }
  const anchorX = combined ? mm3(combined.x) : 0;
  const anchorY = combined ? mm3(combined.y) : 0;
  const symWidthMm = mm3(Math.max(0.5, combined?.w ?? 10));
  const symHeightMm = mm3(Math.max(0.5, combined?.h ?? 10));

  const symNodes: Record<Id, SceneNode> = {};
  const validRootSet = new Set(validRoots);

  for (const id of validMovedIds) {
    const orig = ownGet(doc.nodes, id);
    if (!orig) continue;
    if (validRootSet.has(id) && hasPose(orig)) {
      const meta = pm.get(id);
      if (meta?.parent === targetParentId) {
        symNodes[id] = {
          ...orig,
          originMm: [mm3(orig.originMm[0] - anchorX), mm3(orig.originMm[1] - anchorY)],
        };
      } else {
        const rel = mul(targetParentInv, worldMatrix(doc, id, pm));
        const shifted: Mat = [rel[0], rel[1], rel[2], rel[3], rel[4] - anchorX, rel[5] - anchorY];
        symNodes[id] = applyDecomposedPose(orig, shifted);
      }
    } else {
      symNodes[id] = { ...orig };
    }
  }

  const cleanName = cleanLabel(symbolName, symbolId);
  const symDef: SymbolDef = {
    id: symbolId,
    name: cleanName,
    widthMm: symWidthMm,
    heightMm: symHeightMm,
    nodes: symNodes,
    rootIds: validRoots,
  };

  // Anchor is already in target-parent coordinates so parent transforms are never double-applied
  const instanceOriginMm: Point = [anchorX, anchorY];

  const instanceGroup: GroupNode = {
    id: instanceGroupId,
    name: cleanName,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: instanceOriginMm,
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [],
    panel: null,
    symbolRef: symbolId,
  };

  const edits: Edit[] = [];

  // Remove moved nodes first (store.applyEdits cleans up layers/parents)
  for (const id of validMovedIds) {
    edits.push({ op: "remove", nodeId: id });
  }

  edits.push({ op: "put", node: instanceGroup });

  const touchedParentIds = new Set<Id>();
  for (const id of validRoots) {
    const p = pm.get(id)?.parent ?? null;
    if (p !== null) touchedParentIds.add(p);
  }
  if (targetParentId !== null) touchedParentIds.add(targetParentId);

  for (const pid of touchedParentIds) {
    const pg = ownGet(doc.nodes, pid);
    if (!pg || pg.type !== "group") continue;
    const filtered = pg.children.filter((cid) => !validMovedSet.has(cid));
    if (pid === targetParentId) {
      const insertIdx = pg.children.findIndex((cid) => validRootSet.has(cid));
      const clampedIdx = insertIdx >= 0 ? Math.min(insertIdx, filtered.length) : filtered.length;
      filtered.splice(clampedIdx, 0, instanceGroupId);
    }
    const nextPg: GroupNode = { ...pg, children: filtered };
    if (nextPg.clipChildId !== undefined && validMovedSet.has(nextPg.clipChildId)) {
      delete nextPg.clipChildId;
    }
    edits.push({ op: "put", node: nextPg });
  }

  if (targetParentId === null) {
    const nextLayers = doc.layers.map((l) => {
      if (l.id !== targetLayerId) {
        return l.roots.some((rid) => validMovedSet.has(rid))
          ? { ...l, roots: l.roots.filter((rid) => !validMovedSet.has(rid)) }
          : l;
      }
      const insertIdx = l.roots.findIndex((rid) => validRootSet.has(rid));
      const filtered = l.roots.filter((rid) => !validMovedSet.has(rid));
      const clampedIdx = insertIdx >= 0 ? Math.min(insertIdx, filtered.length) : filtered.length;
      filtered.splice(clampedIdx, 0, instanceGroupId);
      return { ...l, roots: filtered };
    });
    edits.push({ op: "layers", layers: nextLayers });
  }

  return {
    symbols: { ...existingSymbols, [symbolId]: symDef },
    edits,
  };
}

/** Instantiate an existing symbol at `originMm` as a new `GroupNode` with `symbolRef`. */
export function buildInstantiateSymbolEdits(
  doc: FigSmithDocV1,
  symbolId: Id,
  originMm: Point,
  instanceGroupId: Id,
): Edit[] {
  const sym = ownGet(doc.symbols, symbolId);
  if (!sym || ownGet(doc.nodes, instanceGroupId) !== undefined) return [];

  const node: GroupNode = {
    id: instanceGroupId,
    name: cleanLabel(sym.name, instanceGroupId),
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [mm3(originMm[0]), mm3(originMm[1])],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: [],
    panel: null,
    symbolRef: symbolId,
  };

  return insertEdits(doc, node, null);
}

/**
 * Detach a `symbolRef` instance into independent editable nodes inside the group
 * (clearing `symbolRef` while preserving exact z-order, clipping isolation, transform,
 * opacity, blendMode, and repeat parity with `displayList.ts`).
 */
export function buildDetachSymbolEdits(
  doc: FigSmithDocV1,
  instanceGroupId: Id,
  idGen: (base: string) => Id,
): Edit[] {
  const g = ownGet(doc.nodes, instanceGroupId);
  if (!g || g.type !== "group" || g.locked || !g.symbolRef) return [];
  const sym = ownGet(doc.symbols, g.symbolRef);
  if (!sym) return [];

  const usedIds = new Set<Id>(Object.keys(doc.nodes));
  const idMap = new Map<Id, Id>();

  const allocId = (base: string): Id => {
    let candidate = idGen(base);
    let suffix = 1;
    while (!candidate || usedIds.has(candidate)) {
      candidate = `${base}-detach-${suffix++}`;
    }
    usedIds.add(candidate);
    return candidate;
  };

  // Allocate IDs in deterministic traversal order
  const symOrder: Id[] = [];
  const visited = new Set<Id>();
  const walkSym = (id: Id) => {
    if (visited.has(id)) return;
    const n = ownGet(sym.nodes, id);
    if (!n) return;
    visited.add(id);
    symOrder.push(id);
    if (n.type === "group") {
      for (const c of n.children) walkSym(c);
    }
  };
  for (const rid of sym.rootIds) walkSym(rid);
  for (const id of Object.keys(sym.nodes)) walkSym(id);
  for (const id of symOrder) idMap.set(id, allocId(id));

  const edits: Edit[] = [];

  for (const origId of symOrder) {
    const orig = ownGet(sym.nodes, origId);
    if (!orig) continue;
    const newId = idMap.get(origId)!;
    const clone = { ...orig, id: newId } as SceneNode;

    if (clone.type === "group") {
      clone.children = clone.children.map((c) => idMap.get(c) ?? c);
      if (clone.clipChildId !== undefined && idMap.has(clone.clipChildId)) {
        clone.clipChildId = idMap.get(clone.clipChildId)!;
      }
      if (clone.repeat?.kind === "path" && idMap.has(clone.repeat.pathId)) {
        clone.repeat = { ...clone.repeat, pathId: idMap.get(clone.repeat.pathId)! };
      }
    } else if (clone.type === "connector") {
      clone.from = { ...clone.from, nodeId: idMap.get(clone.from.nodeId) ?? clone.from.nodeId };
      clone.to = { ...clone.to, nodeId: idMap.get(clone.to.nodeId) ?? clone.to.nodeId };
    } else if (clone.type === "scale_bar") {
      clone.panelId = idMap.get(clone.panelId) ?? clone.panelId;
    } else if (clone.type === "parametric_membrane") {
      clone.docks = clone.docks.map((d) => ({ ...d, iconId: idMap.get(d.iconId) ?? d.iconId }));
    } else if (clone.type === "text" && clone.pathId !== undefined && idMap.has(clone.pathId)) {
      clone.pathId = idMap.get(clone.pathId)!;
    } else if (clone.type === "linked_panel" && clone.zoomSource && idMap.has(clone.zoomSource.panelId)) {
      clone.zoomSource = { ...clone.zoomSource, panelId: idMap.get(clone.zoomSource.panelId)! };
    }

    edits.push({ op: "put", node: clone });
  }

  const clonedRootIds = sym.rootIds.map((rid) => idMap.get(rid)).filter((id): id is Id => id !== undefined);

  if (g.clipChildId !== undefined) {
    // Wrap original clipped children into a nested mask group placed AFTER detached symbol roots
    // so detached symbol content stays unclipped and behind g.children (exact displayList.ts parity).
    const nestedClipGroupId = allocId("clip");
    const nestedClipGroup: GroupNode = {
      id: nestedClipGroupId,
      name: cleanLabel(`${g.name} clip`, nestedClipGroupId),
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [...g.children],
      panel: null,
      clipChildId: g.clipChildId,
    };
    edits.push({ op: "put", node: nestedClipGroup });

    const nextGroup: GroupNode = { ...g, children: [...clonedRootIds, nestedClipGroupId] };
    delete nextGroup.symbolRef;
    delete nextGroup.clipChildId;
    edits.push({ op: "put", node: nextGroup });
  } else {
    const nextGroup: GroupNode = { ...g, children: [...clonedRootIds, ...g.children] };
    delete nextGroup.symbolRef;
    edits.push({ op: "put", node: nextGroup });
  }

  return edits;
}

// ============================================================================
// 8. PARAMETRIC REPEATS
// ============================================================================

function sanitizeRepeat(repeat: RepeatSpec): RepeatSpec {
  if (repeat.kind === "radial") {
    const rawCount = Number.isFinite(repeat.count) ? Math.round(repeat.count) : 2;
    const rawRadius = Number.isFinite(repeat.radiusMm) ? repeat.radiusMm : 0;
    const out: Extract<RepeatSpec, { kind: "radial" }> = {
      kind: "radial",
      count: Math.max(2, Math.min(64, rawCount)),
      radiusMm: mm3(Math.max(0, Math.min(100000, rawRadius))),
    };
    if (repeat.startAngleDeg !== undefined && Number.isFinite(repeat.startAngleDeg)) {
      out.startAngleDeg = cleanNum(Math.max(-180, Math.min(360, repeat.startAngleDeg)), 3);
    }
    if (repeat.rotateItems !== undefined) out.rotateItems = repeat.rotateItems;
    return out;
  }
  if (repeat.kind === "grid") {
    const rawRows = Number.isFinite(repeat.rows) ? Math.round(repeat.rows) : 1;
    const rows = Math.max(1, Math.min(32, rawRows));
    const maxCols = Math.min(32, Math.floor(256 / rows));
    const rawCols = Number.isFinite(repeat.cols) ? Math.round(repeat.cols) : 1;
    const cols = Math.max(1, Math.min(maxCols, rawCols));
    const rawGapX = Number.isFinite(repeat.gapXMm) ? repeat.gapXMm : 0;
    const rawGapY = Number.isFinite(repeat.gapYMm) ? repeat.gapYMm : 0;
    return {
      kind: "grid",
      rows,
      cols,
      gapXMm: mm3(Math.max(-1000, Math.min(1000, rawGapX))),
      gapYMm: mm3(Math.max(-1000, Math.min(1000, rawGapY))),
    };
  }
  const rawCount = Number.isFinite(repeat.count) ? Math.round(repeat.count) : 2;
  const out: Extract<RepeatSpec, { kind: "path" }> = {
    kind: "path",
    pathId: repeat.pathId,
    count: Math.max(2, Math.min(64, rawCount)),
  };
  if (repeat.alignTangent !== undefined) out.alignTangent = repeat.alignTangent;
  return out;
}

/**
 * Wrap selection into a new `GroupNode` with `repeat`, or update `repeat` directly
 * when a single existing `GroupNode` is selected. For path repeats, excludes the guide
 * path and any ancestor group containing the guide path.
 */
export function buildApplyRepeatEdits(
  doc: FigSmithDocV1,
  nodeIds: Id[],
  repeat: RepeatSpec,
  groupId: Id,
): Edit[] {
  if (repeat.kind === "path") {
    const pathNode = ownGet(doc.nodes, repeat.pathId);
    if (!pathNode || (pathNode.type !== "vector_path" && pathNode.type !== "shape")) return [];
  }
  const cleanRepeat = sanitizeRepeat(repeat);
  const pm = parentMap(doc);
  let eligible = topLevelSelectedInPaintOrder(doc, nodeIds, pm).filter((id) => {
    const n = ownGet(doc.nodes, id);
    return n !== undefined && !n.locked;
  });
  if (cleanRepeat.kind === "path") {
    eligible = eligible.filter(
      (id) => id !== cleanRepeat.pathId && !isAncestorOf(pm, id, cleanRepeat.pathId),
    );
  }
  if (eligible.length === 0) return [];

  // Updating an existing GroupNode directly
  if (eligible.length === 1) {
    const single = ownGet(doc.nodes, eligible[0]);
    if (single?.type === "group") {
      return [{ op: "put", node: { ...single, repeat: cleanRepeat } }];
    }
  }

  const wrappable = eligible.filter((id) => {
    const n = ownGet(doc.nodes, id);
    return n !== undefined && !(n.type === "group" && n.panel !== null);
  });
  if (wrappable.length === 0 || ownGet(doc.nodes, groupId) !== undefined) return [];

  return buildWrapIntoGroupEdits(doc, wrappable, wrappable[0], groupId, {
    name: groupId,
    repeat: cleanRepeat,
  });
}

// ============================================================================
// 9. MULTI-ARTBOARD HELPERS
// ============================================================================

/** Return all artboards: primary artboard at `[0, 0]` followed by secondary `doc.artboards ?? []`. */
export function computeAllArtboards(doc: FigSmithDocV1): ArtboardSpec[] {
  const primary: ArtboardSpec = {
    id: "primary",
    name: cleanLabel(doc.title || "Artboard 1", "Artboard 1"),
    preset: doc.journalPreset,
    originMm: [0, 0],
    widthMm: doc.artboard.widthMm,
    heightMm: doc.artboard.heightMm,
    bleedMm: doc.artboard.bleedMm,
    backgroundHex: doc.artboard.backgroundHex,
    ...(doc.artboard.guides ? { guides: doc.artboard.guides } : {}),
  };
  return [primary, ...(doc.artboards ?? [])];
}

/**
 * Create a new secondary `ArtboardSpec` placed cleanly to the right of all existing
 * artboards with a `20 mm` gutter.
 */
export function addArtboardSpec(doc: FigSmithDocV1, preset: Preset, name?: string): ArtboardSpec {
  const existing = computeAllArtboards(doc);
  const usedIds = new Set(existing.map((ab) => ab.id));
  let idx = existing.length + 1;
  while (usedIds.has(`artboard-${idx}`)) idx++;
  const id = `artboard-${idx}`;

  const maxRight = Math.max(...existing.map((ab) => ab.originMm[0] + ab.widthMm));
  const ab = artboardFor(preset);
  const defaultName = `Artboard ${existing.length + 1}`;

  return {
    id,
    name: cleanLabel(name ?? defaultName, defaultName),
    preset,
    originMm: [mm3(maxRight + 20), 0],
    widthMm: ab.widthMm,
    heightMm: ab.heightMm,
    bleedMm: ab.bleedMm,
    backgroundHex: ab.backgroundHex,
  };
}
