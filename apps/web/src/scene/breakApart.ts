/**
 * Adobe Illustrator-class Break Apart / Expand, Release Compound Path, and
 * Embed (Linked Panel / Linked SVG -> Editable Vectors) scene transform engine.
 *
 * Pure functional transforms on `FigSmithDocV1` (zero DOM dependencies, immutable
 * input doc, atomic 1-step Undo/Redo compatible with `DocStore` & `validateDoc`).
 */
import {
  dnaRenderOps,
  labwarePaths,
  membraneRenderOps,
  plateRenderOps,
  wellLabel,
  type LocalOp,
  type LocalPath,
} from "../bio/primitives";
import { recolorSpec, recolorSvg } from "../color/recolor";
import { parseIllustratorSvgToNodes, type ImportedSceneNode } from "../interop/illustratorBridge";
import { buildDataPlotOps, resolvePaint, tintSvg } from "../render/displayList";
import { mm3, roundAway } from "./canonical";
import { uniqueId } from "./factory";
import {
  apply as applyMat,
  hasPose,
  iconHeight,
  localBox,
  localFlipMatrix,
  mul,
  parentMap,
  poseMatrix,
  type Mat,
} from "./geometry";
import { PT_TO_MM } from "./registry";
import type {
  Cmd,
  Credit,
  Evidence,
  FigSmithDocV1,
  GroupNode,
  Hash,
  IconNode,
  Id,
  LabwareNode,
  LinkedPanelNode,
  MicroplateNode,
  Paint,
  ParametricDnaNode,
  ParametricMembraneNode,
  PathAnchor,
  Point,
  PosedNode,
  Run,
  SceneNode,
  ShapeNode,
  Source,
  TextNode,
  Theme,
  VectorPathNode,
  Well,
} from "./types";
import {
  booleanPaths,
  buildBracketPath,
  buildCalloutPath,
  buildEllipsePath,
  buildPolygonPath,
  buildRectPath,
  buildRoundedRectPath,
  buildStarPath,
  pathBoundsMm,
  type Vec2,
} from "./vectorMath";

// ============================================================================
// Public Types
// ============================================================================

export type BreakApartKind =
  | "icon"
  | "primitive"
  | "compound_path"
  | "shape"
  | "group"
  | "linked_panel"
  | "mixed"
  | "none";

export interface BreakApartCapability {
  canBreakApart: boolean;
  kind: BreakApartKind;
  label: string;
  shortLabel: string;
  description: string;
  disabledReason: string | null;
  eligibleIds: Id[];
  blockedIds: Array<{ id: Id; reason: string }>;
}

export type EmbedMode = "raster" | "vectors" | "auto";

export interface EmbedCapability {
  canEmbed: boolean;
  canEmbedRaster: boolean;
  canEmbedVectors: boolean;
  linkedPanelIds: Id[];
  alreadyEmbeddedIds: Id[];
  blockedIds: Array<{ id: Id; reason: string }>;
  label: string;
  disabledReason: string | null;
}

export interface LinkedSourceResolution {
  kind: "svg" | "raster";
  svgText?: string;
  dataUrl?: string;
  mime?: "image/svg+xml" | "image/png";
  nativePx?: [number, number] | null;
  bytes?: number;
  sha256?: string;
}

export interface BreakApartResolvers {
  resolveIconSvg?: (iconId: string) => Promise<string | null> | string | null;
  renderPrimitiveSvg?: (node: SceneNode) => string | null;
  resolveLinkedSource?: (
    node: LinkedPanelNode,
  ) => Promise<LinkedSourceResolution | null> | LinkedSourceResolution | null;
  /** Optional hook to persist embedded raster bytes into local asset cache (e.g., `assets.put`). */
  storeEmbeddedBlob?: (sha256: string, dataUrl: string, mime: string) => Promise<void> | void;
}

export interface BreakApartOptions {
  /**
   * `false` (default): wraps decomposed icon/primitive pieces cleanly in a selectable `GroupNode`
   * (Adobe Illustrator Expand behavior).
   * `true`: flattens directly into sibling nodes (Expand + Ungroup / Break Apart Completely).
   */
  flatten?: boolean;
  /** Alias for `flatten`. */
  ungroupToRoot?: boolean;
  /** Render style for biological primitives ("studio" | "editorial"). Defaults to "studio". */
  renderStyle?: "studio" | "editorial";
}

export interface EmbedOptions {
  /**
   * `"raster"`: bakes self-contained image data into document provenance (clears external app/file dependency).
   * `"vectors"`: decomposes SVG linked panel into editable native FigSmith vector/shape/text nodes.
   * `"auto"` (default): uses `"vectors"` if resolved source is SVG, otherwise `"raster"`.
   */
  mode?: EmbedMode;
  /** For vector embed: whether to flatten into sibling nodes instead of wrapping in a `GroupNode` (default: `false`). */
  flatten?: boolean;
}

export interface EmbeddedMediaRecord {
  sha256: Hash;
  mime: "image/png" | "image/svg+xml";
  dataUrl?: string;
  bytes: number;
}

export interface BreakApartResult {
  nextDoc: FigSmithDocV1;
  createdIds: Id[];
  removedIds: Id[];
  summary: string;
  warnings: string[];
  embeddedMedia?: Record<Id, EmbeddedMediaRecord>;
}

export interface CompoundSubpath {
  anchors: PathAnchor[];
  closed: boolean;
}

// ============================================================================
// Pure Numeric, Paint, Credit & SHA-256 Utilities
// ============================================================================

const HASH_RE = /^[0-9a-f]{64}$/;
const SLOT_RE = /^slot[1-6]$/;
const HEX6_RE = /^#[0-9A-Fa-f]{6}$/;
const HEX3_RE = /^#[0-9A-Fa-f]{3}$/;

function safeNum(v: number, fallback = 0): number {
  return Number.isFinite(v) ? v : fallback;
}

function safeMm3(v: number, fallback = 0): number {
  const n = safeNum(v, fallback);
  const clamped = Math.max(-100000, Math.min(100000, n));
  return mm3(clamped);
}

function safeMmPos(v: number, minVal = 0.001): number {
  return Math.max(minVal, safeMm3(v, minVal));
}

function safeMmNonNeg(v: number): number {
  return Math.max(0, safeMm3(v, 0));
}

function normalizeDeg(deg: number): number {
  const n = safeNum(deg, 0);
  let r = ((((n + 180) % 360) + 360) % 360) - 180;
  r = roundAway(r, 3);
  if (r >= 180) r -= 360;
  if (r < -180) r += 360;
  if (r > 179.999) r = -180;
  return Object.is(r, -0) ? 0 : r;
}

function safeScale(s: number): number {
  const n = Math.max(0.000001, Math.min(10000, Math.abs(safeNum(s, 1))));
  const r = roundAway(n, 6);
  return r > 0 ? r : 1;
}

function safeOpacity(o: number): number {
  const n = Math.max(0, Math.min(1, safeNum(o, 1)));
  return roundAway(n, 6);
}

function safeStrokePt(pt: number): number {
  const n = Math.max(0, Math.min(10000, safeNum(pt, 0)));
  return mm3(n);
}

function safeFontPt(pt: number): number {
  const n = Math.max(0.5, Math.min(10000, safeNum(pt, 8)));
  return mm3(n);
}

function normalizePaint(raw: string | null | undefined): Paint | null {
  if (!raw) return null;
  const s = raw.trim();
  if (!s) return null;
  if (s === "stroke" || SLOT_RE.test(s)) return s as Paint;
  if (HEX6_RE.test(s)) return s.toUpperCase();
  if (HEX3_RE.test(s)) {
    return `#${s[1]}${s[1]}${s[2]}${s[2]}${s[3]}${s[3]}`.toUpperCase();
  }
  return null;
}

function normalizeDash(dash: number[] | undefined): number[] | undefined {
  if (!dash || dash.length === 0) return undefined;
  const clean = dash
    .map((v) => mm3(Math.max(0.001, Math.min(1000, safeNum(v, 1)))))
    .filter((v) => v >= 0.001)
    .slice(0, 32);
  return clean.length > 0 ? clean : undefined;
}

function sanitizeName(raw: string, fallback: string): string {
  const cleaned = raw.replace(/[\x00-\x1F\x7F-\x9F]/g, "").trim();
  return (cleaned || fallback).slice(0, 120);
}

function mergeCredits(doc: FigSmithDocV1, ...lists: ReadonlyArray<readonly Id[] | undefined>): Id[] {
  const set = new Set<Id>();
  for (const list of lists) {
    if (!list) continue;
    for (const cid of list) {
      if (cid && cid in doc.attribution) set.add(cid);
    }
  }
  return [...set].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
}

function cleanAnchor(a: PathAnchor): PathAnchor {
  const out: PathAnchor = { x: safeMm3(a.x), y: safeMm3(a.y) };
  if (a.inX !== undefined && a.inY !== undefined && Number.isFinite(a.inX) && Number.isFinite(a.inY)) {
    out.inX = safeMm3(a.inX);
    out.inY = safeMm3(a.inY);
  }
  if (a.outX !== undefined && a.outY !== undefined && Number.isFinite(a.outX) && Number.isFinite(a.outY)) {
    out.outX = safeMm3(a.outX);
    out.outY = safeMm3(a.outY);
  }
  if (a.smooth !== undefined) out.smooth = Boolean(a.smooth);
  return out;
}

function matAvgScale(m: Mat): number {
  const sx = Math.hypot(m[0], m[1]);
  const sy = Math.hypot(m[2], m[3]);
  const avg = (sx + sy) * 0.5;
  return Number.isFinite(avg) && avg > 1e-9 ? avg : 1;
}

function matDet(m: Mat): number {
  return m[0] * m[3] - m[1] * m[2];
}

function isPurePositiveAxisAligned(m: Mat): boolean {
  return Math.abs(m[1]) < 1e-6 && Math.abs(m[2]) < 1e-6 && m[0] > 1e-6 && m[3] > 1e-6;
}

function isUniformSimilarityNoFlip(m: Mat): boolean {
  const det = matDet(m);
  if (det <= 1e-9) return false;
  const sx = Math.hypot(m[0], m[1]);
  const sy = Math.hypot(m[2], m[3]);
  const dot = m[0] * m[2] + m[1] * m[3];
  return Math.abs(sx - sy) <= 1e-4 * Math.max(1, sx) && Math.abs(dot) <= 1e-4 * sx * sy;
}

/** Pure-TS FIPS 180-4 SHA-256 returning lowercase 64-hex string (works in Node/Vitest/Browser/Worker). */
const SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function sha256HexSync(data: Uint8Array): Hash {
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;

  const bitLen = data.length * 8;
  const paddedLen = Math.ceil((data.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(data);
  padded[data.length] = 0x80;
  const dv = new DataView(padded.buffer);
  dv.setUint32(paddedLen - 8, Math.floor(bitLen / 0x100000000), false);
  dv.setUint32(paddedLen - 4, bitLen >>> 0, false);

  const w = new Uint32Array(64);
  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(offset + i * 4, false);
    for (let i = 16; i < 64; i++) {
      const s0 = ((w[i - 15] >>> 7) | (w[i - 15] << 25)) ^ ((w[i - 15] >>> 18) | (w[i - 15] << 14)) ^ (w[i - 15] >>> 3);
      const s1 = ((w[i - 2] >>> 17) | (w[i - 2] << 15)) ^ ((w[i - 2] >>> 19) | (w[i - 2] << 13)) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
    for (let i = 0; i < 64; i++) {
      const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      const ch = (e & f) ^ (~e & g);
      const t1 = (h + S1 + ch + SHA256_K[i] + w[i]) >>> 0;
      const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const t2 = (S0 + maj) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0;
      d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    h0 = (h0 + a) >>> 0; h1 = (h1 + b) >>> 0; h2 = (h2 + c) >>> 0; h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0; h5 = (h5 + f) >>> 0; h6 = (h6 + g) >>> 0; h7 = (h7 + h) >>> 0;
  }

  return [h0, h1, h2, h3, h4, h5, h6, h7]
    .map((v) => v.toString(16).padStart(8, "0"))
    .join("");
}

const BASE64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

function decodeBase64Bytes(b64: string): Uint8Array {
  if (typeof atob === "function") {
    const bin = atob(b64);
    const out = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  const clean = b64.replace(/[^A-Za-z0-9+/=]/g, "");
  const out: number[] = [];
  for (let i = 0; i < clean.length; i += 4) {
    const c0 = BASE64_CHARS.indexOf(clean[i]);
    const c1 = BASE64_CHARS.indexOf(clean[i + 1]);
    const c2 = clean[i + 2] === "=" ? -1 : BASE64_CHARS.indexOf(clean[i + 2]);
    const c3 = clean[i + 3] === "=" ? -1 : BASE64_CHARS.indexOf(clean[i + 3]);
    if (c0 < 0 || c1 < 0) break;
    out.push((c0 << 2) | (c1 >> 4));
    if (c2 >= 0) out.push(((c1 & 15) << 4) | (c2 >> 2));
    if (c3 >= 0) out.push(((c2 & 3) << 6) | c3);
  }
  return new Uint8Array(out);
}

function encodeBase64Bytes(bytes: Uint8Array): string {
  if (typeof btoa === "function") {
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    return btoa(bin);
  }
  let out = "";
  for (let i = 0; i < bytes.length; i += 3) {
    const b0 = bytes[i];
    const b1 = i + 1 < bytes.length ? bytes[i + 1] : 0;
    const b2 = i + 2 < bytes.length ? bytes[i + 2] : 0;
    out += BASE64_CHARS[b0 >> 2];
    out += BASE64_CHARS[((b0 & 3) << 4) | (b1 >> 4)];
    out += i + 1 < bytes.length ? BASE64_CHARS[((b1 & 15) << 2) | (b2 >> 6)] : "=";
    out += i + 2 < bytes.length ? BASE64_CHARS[b2 & 63] : "=";
  }
  return out;
}

function decodeDataUrlBytes(dataUrl: string): { bytes: Uint8Array; mime: string } {
  const comma = dataUrl.indexOf(",");
  if (comma < 0) {
    return { bytes: new TextEncoder().encode(dataUrl), mime: "image/png" };
  }
  const header = dataUrl.slice(0, comma);
  const payload = dataUrl.slice(comma + 1);
  const mimeMatch = /^data:([^;,]+)/i.exec(header);
  const mime = mimeMatch ? mimeMatch[1].toLowerCase() : "image/png";
  if (/;base64/i.test(header)) {
    try {
      return { bytes: decodeBase64Bytes(payload), mime };
    } catch {
      return { bytes: new TextEncoder().encode(payload), mime };
    }
  }
  try {
    return { bytes: new TextEncoder().encode(decodeURIComponent(payload)), mime };
  } catch {
    return { bytes: new TextEncoder().encode(payload), mime };
  }
}

// ============================================================================
// License Protection & Embedded Status Helpers
// ============================================================================

/** Matches `actions.ts`'s `isProtectedVerbatimIcon`: blocks verbatim-restricted third-party icons. */
export function isProtectedVerbatimIcon(doc: FigSmithDocV1, node: IconNode): boolean {
  const credit = doc.attribution[node.iconId];
  return credit?.normalization_tier === "PreserveVerbatimSanitized" && credit?.source !== "Imported Vector SVG";
}

/** True when a `linked_panel` has already been baked into self-contained embedded provenance. */
export function isEmbeddedLinkedPanel(doc: FigSmithDocV1, node: LinkedPanelNode): boolean {
  const src = doc.provenance[node.sourceId];
  if (!src) return false;
  if (src.selector.app !== "local") return false;
  const latest = src.history[src.history.length - 1];
  return src.selector.file.startsWith("embedded:") || Boolean(latest?.appVersion.startsWith("embedded"));
}

function isLayerLocked(doc: FigSmithDocV1, nodeId: Id, pm = parentMap(doc)): boolean {
  const meta = pm.get(nodeId);
  if (!meta) return false;
  const layer = doc.layers.find((l) => l.id === meta.layer);
  return Boolean(layer?.locked);
}

// ============================================================================
// Compound Vector Path Detection, Combining & Release
// ============================================================================

function ptDist(ax: number, ay: number, bx: number, by: number): number {
  return Math.hypot(bx - ax, by - ay);
}

function hasHandles(a: PathAnchor): boolean {
  const hasIn = a.inX !== undefined && a.inY !== undefined && ptDist(a.x, a.y, a.inX, a.inY) > 1e-5;
  const hasOut = a.outX !== undefined && a.outY !== undefined && ptDist(a.x, a.y, a.outX, a.outY) > 1e-5;
  return hasIn || hasOut;
}

/**
 * Combine multiple independent subpaths into a single schema-valid compound `VectorPathNode`
 * anchor array (closing each loop explicitly back onto its start anchor).
 * Round-trips losslessly through `extractCompoundSubpaths`.
 */
export function combineSubpathsToCompoundAnchors(
  subpaths: readonly CompoundSubpath[],
): { anchors: PathAnchor[]; closed: boolean } {
  const out: PathAnchor[] = [];
  let anyClosed = false;
  for (const sp of subpaths) {
    if (sp.anchors.length < 2) continue;
    if (sp.closed) anyClosed = true;
    const first = cleanAnchor(sp.anchors[0]);
    const copy = sp.anchors.map(cleanAnchor);
    // Keep incoming handle of first anchor on the closing duplicate so loop extraction restores it
    const firstInX = first.inX;
    const firstInY = first.inY;
    delete copy[0].inX;
    delete copy[0].inY;
    out.push(...copy);
    if (sp.closed) {
      const closeAnchor: PathAnchor = { x: first.x, y: first.y, smooth: false };
      if (firstInX !== undefined && firstInY !== undefined) {
        closeAnchor.inX = firstInX;
        closeAnchor.inY = firstInY;
      }
      out.push(closeAnchor);
    }
  }
  return { anchors: out, closed: anyClosed };
}

/** Split a single closed ring along exact reverse zero-width bridge edges `(u->v)` / `(v->u)`. */
function splitBridgeCycles(anchors: readonly PathAnchor[]): PathAnchor[][] {
  const n = anchors.length;
  if (n < 6) return [anchors.map(cleanAnchor)];
  const EPS = 1e-4;
  for (let i = 0; i < n; i++) {
    const a0 = anchors[i];
    const a1 = anchors[(i + 1) % n];
    if (hasHandles(a0) || hasHandles(a1)) continue;
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      const b0 = anchors[j];
      const b1 = anchors[(j + 1) % n];
      if (hasHandles(b0) || hasHandles(b1)) continue;
      if (ptDist(a0.x, a0.y, b1.x, b1.y) < EPS && ptDist(a1.x, a1.y, b0.x, b0.y) < EPS) {
        const cycle1 = anchors.slice(i + 1, j + 1);
        const cycle2 = [...anchors.slice(j + 1), ...anchors.slice(0, i + 1)];
        if (cycle1.length >= 3 && cycle2.length >= 3) {
          return [...splitBridgeCycles(cycle1), ...splitBridgeCycles(cycle2)];
        }
      }
    }
  }
  return [anchors.map(cleanAnchor)];
}

/** Segment proper crossing test for detecting figure-8 / self-intersecting multi-loop polygons. */
function properSegmentIntersection(a: Vec2, b: Vec2, c: Vec2, d: Vec2): { pt: Vec2; t: number; u: number } | null {
  const rx = b[0] - a[0], ry = b[1] - a[1];
  const sx = d[0] - c[0], sy = d[1] - c[1];
  const denom = rx * sy - ry * sx;
  if (Math.abs(denom) < 1e-9) return null;
  const qpx = c[0] - a[0], qpy = c[1] - a[1];
  const t = (qpx * sy - qpy * sx) / denom;
  const u = (qpx * ry - qpy * rx) / denom;
  if (t > 1e-4 && t < 1 - 1e-4 && u > 1e-4 && u < 1 - 1e-4) {
    return { pt: [a[0] + rx * t, a[1] + ry * t], t, u };
  }
  return null;
}

function splitSelfIntersectingLoop(anchors: readonly PathAnchor[]): PathAnchor[][] {
  const n = anchors.length;
  if (n < 4) return [anchors.map(cleanAnchor)];
  for (let i = 0; i < n; i++) {
    const a0 = anchors[i];
    const a1 = anchors[(i + 1) % n];
    if (hasHandles(a0) || hasHandles(a1)) continue;
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      const b0 = anchors[j];
      const b1 = anchors[(j + 1) % n];
      if (hasHandles(b0) || hasHandles(b1)) continue;
      const hit = properSegmentIntersection([a0.x, a0.y], [a1.x, a1.y], [b0.x, b0.y], [b1.x, b1.y]);
      if (hit) {
        const cross: PathAnchor = { x: safeMm3(hit.pt[0]), y: safeMm3(hit.pt[1]), smooth: false };
        const loop1 = [cross, ...anchors.slice(i + 1, j + 1).map(cleanAnchor)];
        const loop2 = [cross, ...anchors.slice(j + 1).map(cleanAnchor), ...anchors.slice(0, i + 1).map(cleanAnchor)];
        if (loop1.length >= 3 && loop2.length >= 3) {
          return [...splitSelfIntersectingLoop(loop1), ...splitSelfIntersectingLoop(loop2)];
        }
      }
    }
  }
  return [anchors.map(cleanAnchor)];
}

/**
 * Extract independent subpaths from a `VectorPathNode`'s `anchors`.
 * Detects:
 *  1. Multi-loop anchor arrays where a loop explicitly closes back to its start anchor,
 *  2. Zero-width bridge-connected outer + hole compound contours,
 *  3. Self-intersecting multi-face closed contours (e.g. figure-8 / bowtie).
 */
export function extractCompoundSubpaths(
  anchors: readonly PathAnchor[],
  closed: boolean,
): CompoundSubpath[] {
  const n = anchors.length;
  if (n === 0) return [];
  const EPS = 1e-4;

  // Pass 1: explicit loop closures (start anchor revisited after >= 2 steps)
  const loops: CompoundSubpath[] = [];
  let startIdx = 0;
  let i = 1;
  while (i < n) {
    const s = anchors[startIdx];
    const cur = anchors[i];
    if (i - startIdx >= 2 && ptDist(s.x, s.y, cur.x, cur.y) < EPS) {
      const sub = anchors.slice(startIdx, i).map(cleanAnchor);
      if (cur.inX !== undefined && cur.inY !== undefined) {
        sub[0].inX = safeMm3(cur.inX);
        sub[0].inY = safeMm3(cur.inY);
      }
      loops.push({ anchors: sub, closed: true });
      startIdx = i + 1;
      i = startIdx + 1;
      continue;
    }
    i++;
  }
  if (startIdx < n) {
    const rem = anchors.slice(startIdx).map(cleanAnchor);
    if (rem.length >= 2 || loops.length === 0) {
      loops.push({ anchors: rem, closed });
    }
  }
  if (loops.length >= 2) return loops;

  // Pass 2: bridge-connected hole contours on a single closed ring
  if (closed && n >= 6) {
    const bridged = splitBridgeCycles(anchors);
    if (bridged.length >= 2) {
      return bridged.map((sub) => ({ anchors: sub, closed: true }));
    }
  }

  // Pass 3: self-intersecting multi-face closed ring
  if (closed && n >= 4) {
    const split = splitSelfIntersectingLoop(anchors);
    if (split.length >= 2) {
      return split.map((sub) => ({ anchors: sub, closed: true }));
    }
  }

  return [{ anchors: anchors.map(cleanAnchor), closed }];
}

// ============================================================================
// Capability Inspection: canBreakApart / describeBreakApart / canEmbedSelection
// ============================================================================

function classifySingleNode(
  doc: FigSmithDocV1,
  nodeId: Id,
  pm: ReturnType<typeof parentMap>,
): { eligible: boolean; kind: BreakApartKind; label: string; shortLabel: string; description: string; reason: string | null } {
  const node = doc.nodes[nodeId];
  if (!node) {
    return {
      eligible: false,
      kind: "none",
      label: "Break Apart",
      shortLabel: "Break Apart",
      description: "Object not found.",
      reason: "Selected object no longer exists.",
    };
  }
  if (node.locked || isLayerLocked(doc, nodeId, pm)) {
    return {
      eligible: false,
      kind: "none",
      label: "Break Apart",
      shortLabel: "Break Apart",
      description: "Unlock this object or layer before breaking it apart.",
      reason: `“${node.name}” is locked. Unlock it first to break apart.`,
    };
  }

  switch (node.type) {
    case "icon":
      if (isProtectedVerbatimIcon(doc, node)) {
        return {
          eligible: false,
          kind: "icon",
          label: "Break Apart Icon into Editable Vectors",
          shortLabel: "Break Apart Icon",
          description: "Protected verbatim-license artwork cannot be decomposed.",
          reason: `“${node.name}” is protected under verbatim license rules and cannot be broken apart.`,
        };
      }
      return {
        eligible: true,
        kind: "icon",
        label: "Break Apart Icon into Editable Vectors",
        shortLabel: "Break Apart Icon",
        description: "Decomposes this icon into directly editable vector paths & shapes while preserving exact position and attribution.",
        reason: null,
      };
    case "parametric_membrane":
    case "parametric_dna":
    case "microplate":
    case "labware":
      return {
        eligible: true,
        kind: "primitive",
        label: "Expand Biological Primitive into Editable Paths",
        shortLabel: "Expand Primitive",
        description: "Converts parametric biological geometry into individual movable, recolorable shapes and vector paths.",
        reason: null,
      };
    case "data_plot":
      return {
        eligible: true,
        kind: "primitive",
        label: "Expand Data Plot into Editable Vectors",
        shortLabel: "Expand Plot",
        description: "Decomposes this empirical data plot into editable axes, series paths, markers, and labels.",
        reason: null,
      };
    case "vector_path": {
      const subs = extractCompoundSubpaths(node.anchors, node.closed);
      if (subs.length > 1) {
        return {
          eligible: true,
          kind: "compound_path",
          label: "Release Compound Path",
          shortLabel: "Release Compound",
          description: `Splits this compound path into ${subs.length} independent editable vector paths.`,
          reason: null,
        };
      }
      return {
        eligible: false,
        kind: "none",
        label: "Release Compound Path",
        shortLabel: "Release Compound",
        description: "Splits multi-subpath compound paths into independent paths.",
        reason: "Path has only one contour — already directly editable with the Direct Select tool.",
      };
    }
    case "shape":
      return {
        eligible: true,
        kind: "shape",
        label: "Convert Shape to Editable Path",
        shortLabel: "Convert to Path",
        description: "Converts this geometric shape into an editable cubic Bézier vector path.",
        reason: null,
      };
    case "group":
      if (node.panel !== null) {
        return {
          eligible: false,
          kind: "group",
          label: "Break Apart Group",
          shortLabel: "Ungroup",
          description: "Panel frames organize figure layout and cannot be broken apart.",
          reason: `Panel ${node.panel.letter} is a figure panel frame and cannot be broken apart.`,
        };
      }
      return {
        eligible: true,
        kind: "group",
        label: "Break Apart Group",
        shortLabel: "Ungroup",
        description: `Flattens this group into ${node.children.length} directly editable child object${node.children.length === 1 ? "" : "s"} preserving world transforms.`,
        reason: null,
      };
    case "linked_panel":
      return {
        eligible: true,
        kind: "linked_panel",
        label: "Embed & Break Apart",
        shortLabel: "Embed & Expand",
        description: "Decomposes linked SVG panels into editable vectors, or embeds linked raster images self-contained into the document.",
        reason: null,
      };
    case "text":
      return {
        eligible: false,
        kind: "none",
        label: "Break Apart",
        shortLabel: "Break Apart",
        description: "Text objects are already directly editable.",
        reason: "Text objects are already directly editable.",
      };
    case "connector":
      return {
        eligible: false,
        kind: "none",
        label: "Break Apart",
        shortLabel: "Break Apart",
        description: "Smart connectors track docked ports automatically.",
        reason: "Smart connectors cannot be broken apart.",
      };
    case "parametric_protein":
      return {
        eligible: false,
        kind: "none",
        label: "Break Apart",
        shortLabel: "Break Apart",
        description: "3D parametric protein structures are projected dynamically from PDB/mmCIF coordinates.",
        reason: "3D parametric protein structures cannot be broken apart; adjust view/style in the 3D trackball overlay.",
      };
    case "scale_bar":
      return {
        eligible: false,
        kind: "none",
        label: "Break Apart",
        shortLabel: "Break Apart",
        description: "Calibrated scale bars stay bound to their image panel.",
        reason: "Calibrated scale bars cannot be broken apart.",
      };
  }
}

/** Inspect whether the current selection supports Break Apart / Expand / Release Compound Path. */
export function describeBreakApart(doc: FigSmithDocV1, nodeIds: readonly Id[]): BreakApartCapability {
  const unique = [...new Set(nodeIds)];
  if (unique.length === 0) {
    return {
      canBreakApart: false,
      kind: "none",
      label: "Break Apart / Expand",
      shortLabel: "Break Apart",
      description: "Select an icon, biological primitive, compound path, shape, group, or linked panel.",
      disabledReason: "No objects selected.",
      eligibleIds: [],
      blockedIds: [],
    };
  }

  const pm = parentMap(doc);
  const eligibleIds: Id[] = [];
  const blockedIds: Array<{ id: Id; reason: string }> = [];
  const kinds = new Set<BreakApartKind>();
  let singleMeta: ReturnType<typeof classifySingleNode> | null = null;

  for (const id of unique) {
    const info = classifySingleNode(doc, id, pm);
    if (!singleMeta) singleMeta = info;
    if (info.eligible) {
      eligibleIds.push(id);
      kinds.add(info.kind);
    } else {
      blockedIds.push({ id, reason: info.reason ?? "Cannot break apart this object." });
    }
  }

  if (eligibleIds.length === 0) {
    const first = singleMeta!;
    return {
      canBreakApart: false,
      kind: first.kind,
      label: first.label,
      shortLabel: first.shortLabel,
      description: first.description,
      disabledReason: blockedIds[0]?.reason ?? "Selected objects cannot be broken apart.",
      eligibleIds: [],
      blockedIds,
    };
  }

  if (kinds.size === 1) {
    const firstEligible = classifySingleNode(doc, eligibleIds[0], pm);
    return {
      canBreakApart: true,
      kind: firstEligible.kind,
      label: firstEligible.label,
      shortLabel: firstEligible.shortLabel,
      description: firstEligible.description,
      disabledReason: null,
      eligibleIds,
      blockedIds,
    };
  }

  return {
    canBreakApart: true,
    kind: "mixed",
    label: `Break Apart ${eligibleIds.length} Selected Objects`,
    shortLabel: "Break Apart All",
    description: "Expands selected icons, primitives, shapes, compound paths, groups, and linked panels into directly editable nodes.",
    disabledReason: null,
    eligibleIds,
    blockedIds,
  };
}

/** Boolean shorthand for `describeBreakApart(doc, nodeIds).canBreakApart`. */
export function canBreakApart(doc: FigSmithDocV1, nodeIds: readonly Id[]): boolean {
  return describeBreakApart(doc, nodeIds).canBreakApart;
}

/** Inspect whether the current selection contains `linked_panel` nodes eligible for Embed. */
export function canEmbedSelection(doc: FigSmithDocV1, nodeIds: readonly Id[]): EmbedCapability {
  const unique = [...new Set(nodeIds)];
  if (unique.length === 0) {
    return {
      canEmbed: false,
      canEmbedRaster: false,
      canEmbedVectors: false,
      linkedPanelIds: [],
      alreadyEmbeddedIds: [],
      blockedIds: [],
      label: "Embed Linked Panel",
      disabledReason: "Select a linked panel to embed.",
    };
  }

  const pm = parentMap(doc);
  const linkedPanelIds: Id[] = [];
  const alreadyEmbeddedIds: Id[] = [];
  const blockedIds: Array<{ id: Id; reason: string }> = [];
  let anySvg = false;

  for (const id of unique) {
    const node = doc.nodes[id];
    if (!node) continue;
    if (node.type !== "linked_panel") continue;
    if (node.locked || isLayerLocked(doc, id, pm)) {
      blockedIds.push({ id, reason: `“${node.name}” is locked.` });
      continue;
    }
    linkedPanelIds.push(id);
    if (isEmbeddedLinkedPanel(doc, node)) {
      alreadyEmbeddedIds.push(id);
    }
    const src = doc.provenance[node.sourceId];
    const latestMime = src?.history[src.history.length - 1]?.media.mime;
    if (latestMime === "image/svg+xml" || src?.render.format === "svg") {
      anySvg = true;
    }
  }

  if (linkedPanelIds.length === 0) {
    return {
      canEmbed: false,
      canEmbedRaster: false,
      canEmbedVectors: false,
      linkedPanelIds: [],
      alreadyEmbeddedIds: [],
      blockedIds,
      label: "Embed Linked Panel",
      disabledReason:
        blockedIds.length > 0
          ? blockedIds[0].reason
          : "No linked panels in selection.",
    };
  }

  const allAlreadyEmbedded = alreadyEmbeddedIds.length === linkedPanelIds.length;
  const label = anySvg
    ? "Embed Linked Panel (Image or Editable Vectors)"
    : allAlreadyEmbedded
      ? "Re-Embed Linked Image"
      : "Embed Linked Image into Document";

  return {
    canEmbed: true,
    canEmbedRaster: true,
    canEmbedVectors: anySvg,
    linkedPanelIds,
    alreadyEmbeddedIds,
    blockedIds,
    label,
    disabledReason: null,
  };
}

// ============================================================================
// Pure Primitive SVG Lowering Helpers (1:1 parity with bio/primitives.ts)
// ============================================================================

const escXml = (s: string) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const fmtSvgNum = (v: number) => Number(safeNum(v, 0).toFixed(4)).toString();

function cmdsToSvgD(cmds: Cmd[]): string {
  return cmds
    .map((c) => (c[0] === "Z" ? "Z" : `${c[0]}${c.slice(1).map((v) => fmtSvgNum(v as number)).join(" ")}`))
    .join(" ");
}

function renderLocalOpsToSvg(
  ops: LocalOp[],
  bounds: { x: number; y: number; w: number; h: number },
  title: string,
): string {
  const bx = safeMm3(bounds.x);
  const by = safeMm3(bounds.y);
  const bw = Math.max(0.1, safeMm3(bounds.w));
  const bh = Math.max(0.1, safeMm3(bounds.h));
  const parts: string[] = [];

  const emitLocalPath = (p: LocalPath) => {
    const fillVal = p.fill ?? "none";
    const fillOp = p.fillOpacity !== undefined && p.fillOpacity < 1 ? ` fill-opacity="${fmtSvgNum(p.fillOpacity)}"` : "";
    const hasStroke = Boolean(p.stroke && p.strokePt > 0);
    const strokeAttrs = hasStroke
      ? ` stroke="${escXml(p.stroke!)}" stroke-width="${fmtSvgNum(p.strokePt * PT_TO_MM)}" stroke-linecap="${p.strokeCap ?? "round"}" stroke-linejoin="round"${p.strokeOpacity !== undefined && p.strokeOpacity < 1 ? ` stroke-opacity="${fmtSvgNum(p.strokeOpacity)}"` : ""}`
      : "";
    const dashAttr = hasStroke && p.dash?.length ? ` stroke-dasharray="${p.dash.map((d) => fmtSvgNum(d * PT_TO_MM)).join(" ")}"` : "";
    const roleAttr = p.role ? ` data-name="${escXml(p.role)}"` : "";
    parts.push(`<path${roleAttr} d="${cmdsToSvgD(p.path)}" fill="${escXml(fillVal)}"${fillOp}${strokeAttrs}${dashAttr}/>`);
  };

  for (const op of ops) {
    if (op.kind === "path") {
      emitLocalPath(op.path);
    } else if (op.kind === "clip") {
      for (const p of op.paths) emitLocalPath(p);
    } else if (op.kind === "text") {
      const t = op.text;
      const anchor = t.align === "center" ? "middle" : t.align === "right" ? "end" : "start";
      const em = t.fontPt * PT_TO_MM;
      parts.push(
        `<text x="${fmtSvgNum(t.at[0])}" y="${fmtSvgNum(t.at[1])}" font-size="${fmtSvgNum(em)}"${t.bold ? ' font-weight="700"' : ""}${t.italic ? ' font-style="italic"' : ""} text-anchor="${anchor}" fill="${escXml(t.ink)}">${escXml(t.text)}</text>`,
      );
    }
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${fmtSvgNum(bw)}mm" height="${fmtSvgNum(bh)}mm" viewBox="${fmtSvgNum(bx)} ${fmtSvgNum(by)} ${fmtSvgNum(bw)} ${fmtSvgNum(bh)}"><title>${escXml(title)}</title>${parts.join("")}</svg>`;
}

/** Lower a `ParametricMembraneNode` into a standalone physical-mm SVG string matching `bio/primitives.ts`. */
export function lowerMembraneToSvg(
  node: ParametricMembraneNode,
  theme: Theme,
  opts: { flatEditorial?: boolean } = {},
): string {
  const ops = membraneRenderOps(
    node,
    resolvePaint(theme, node.head),
    resolvePaint(theme, node.tail),
    Boolean(opts.flatEditorial),
  );
  const dummyDoc = { nodes: { [node.id]: node }, attribution: {} } as unknown as FigSmithDocV1;
  return renderLocalOpsToSvg(ops, localBox(dummyDoc, node), node.name);
}

/** Lower a `ParametricDnaNode` into a standalone physical-mm SVG string matching `bio/primitives.ts`. */
export function lowerDnaToSvg(
  node: ParametricDnaNode,
  theme: Theme,
  opts: { flatEditorial?: boolean } = {},
): string {
  const ops = dnaRenderOps(
    node.spine,
    node.pitchMm,
    node.amplitudeMm,
    node.rungs,
    resolvePaint(theme, node.strands[0]),
    resolvePaint(theme, node.strands[1]),
    Boolean(opts.flatEditorial),
  ).filter((op) => op.kind !== "clip");
  const dummyDoc = { nodes: { [node.id]: node }, attribution: {} } as unknown as FigSmithDocV1;
  return renderLocalOpsToSvg(ops, localBox(dummyDoc, node), node.name);
}

/** Lower a `MicroplateNode` into a standalone physical-mm SVG string matching `bio/primitives.ts`. */
export function lowerPlateToSvg(
  node: MicroplateNode,
  theme: Theme,
  opts: { flatEditorial?: boolean } = {},
): string {
  const fill = (w: Well) => (w.fill ? resolvePaint(theme, w.fill) : theme.slots[0]);
  const ops = plateRenderOps(node.format, node.widthMm, node.wells, fill, theme.stroke, {
    colorEncoding: node.colorEncoding,
    colorRamp: node.colorRamp,
    showColorbar: node.showColorbar,
    units: node.units,
    flatEditorial: Boolean(opts.flatEditorial),
  });
  const dummyDoc = { nodes: { [node.id]: node }, attribution: {} } as unknown as FigSmithDocV1;
  return renderLocalOpsToSvg(ops, localBox(dummyDoc, node), node.name);
}

/** Lower a `LabwareNode` into a standalone physical-mm SVG string matching `bio/primitives.ts`. */
export function lowerLabwareToSvg(node: LabwareNode, theme: Theme): string {
  const lw = labwarePaths(node.kind, node.widthMm, node.heightMm, node.fraction, resolvePaint(theme, node.liquid), theme.stroke);
  const ops: LocalOp[] = [
    ...lw.clip.paths.map((p): LocalOp => ({ kind: "path", path: p })),
    ...lw.paths.map((p): LocalOp => ({ kind: "path", path: p })),
  ];
  return renderLocalOpsToSvg(ops, { x: 0, y: 0, w: node.widthMm, h: node.heightMm }, node.name);
}

// ============================================================================
// Geometry Conversion Helpers (Cmd[] -> VectorPathNode / ShapeNode / Transform)
// ============================================================================

function cmdsToAnchors(cmds: Cmd[]): { anchors: PathAnchor[]; closed: boolean } {
  const anchors: PathAnchor[] = [];
  let closed = false;
  for (const c of cmds) {
    if (c[0] === "M") {
      anchors.push({ x: c[1], y: c[2], smooth: false });
    } else if (c[0] === "L") {
      if (anchors.length === 0 || ptDist(anchors[anchors.length - 1].x, anchors[anchors.length - 1].y, c[1], c[2]) > 1e-6) {
        anchors.push({ x: c[1], y: c[2], smooth: false });
      }
    } else if (c[0] === "C") {
      if (anchors.length === 0) anchors.push({ x: c[1], y: c[2], smooth: false });
      const prev = anchors[anchors.length - 1];
      prev.outX = c[1];
      prev.outY = c[2];
      anchors.push({ x: c[5], y: c[6], inX: c[3], inY: c[4], smooth: false });
    } else if (c[0] === "Z") {
      closed = true;
    }
  }
  if (closed && anchors.length >= 2) {
    const first = anchors[0];
    const last = anchors[anchors.length - 1];
    if (ptDist(first.x, first.y, last.x, last.y) < 1e-5) {
      if (last.inX !== undefined && last.inY !== undefined) {
        first.inX = last.inX;
        first.inY = last.inY;
      }
      anchors.pop();
    }
  }
  return { anchors, closed };
}

/** Detect if a `Cmd[]` is a circle generated by `bio/primitives.ts`'s `circle(cx, cy, r)`. */
function detectCircleCmds(cmds: Cmd[]): { cx: number; cy: number; r: number } | null {
  if (cmds.length !== 6 || cmds[0][0] !== "M" || cmds[5][0] !== "Z") return null;
  if (cmds[1][0] !== "C" || cmds[2][0] !== "C" || cmds[3][0] !== "C" || cmds[4][0] !== "C") return null;
  const p0x = cmds[0][1], p0y = cmds[0][2];
  const p1x = cmds[1][5], p1y = cmds[1][6];
  const p2x = cmds[2][5];
  const p3y = cmds[3][6];
  const cx = (p0x + p2x) * 0.5;
  const cy = (p1y + p3y) * 0.5;
  const rx = Math.abs(p0x - p2x) * 0.5;
  const ry = Math.abs(p1y - p3y) * 0.5;
  if (rx > 1e-4 && Math.abs(rx - ry) < 1e-3 && Math.abs(p0y - cy) < 1e-3 && Math.abs(p1x - cx) < 1e-3) {
    return { cx, cy, r: (rx + ry) * 0.5 };
  }
  return null;
}

/** Convert a `ShapeNode` into its exact local `PathAnchor[]` + `closed` flag. */
export function shapeToPathGeometry(shape: ShapeNode): { anchors: PathAnchor[]; closed: boolean } {
  const w = shape.widthMm;
  const h = shape.heightMm;
  const r = shape.cornerRadiusMm ?? shape.radiusMm;
  switch (shape.kind) {
    case "rect":
      return { anchors: r > 1e-4 ? buildRoundedRectPath(w, h, r) : buildRectPath(w, h), closed: true };
    case "ellipse":
      return { anchors: buildEllipsePath(w, h), closed: true };
    case "line":
      return {
        anchors: [
          { x: 0, y: 0, smooth: false },
          { x: safeMm3(w), y: safeMm3(h), smooth: false },
        ],
        closed: false,
      };
    case "polygon":
      return { anchors: buildPolygonPath(shape.sides ?? 6, w, h), closed: true };
    case "star":
      return { anchors: buildStarPath(shape.sides ?? 5, shape.innerRadiusRatio ?? 0.45, w, h), closed: true };
    case "callout":
      return { anchors: buildCalloutPath(w, h, r > 0 ? r : 2.5), closed: true };
    case "bracket":
      return { anchors: buildBracketPath("curly", w, h), closed: false };
  }
}

function shapeDashToArray(shape: ShapeNode): number[] | undefined {
  if (shape.dash && shape.dash.length > 0) return normalizeDash(shape.dash);
  if (shape.strokeDash === "dashed") {
    return normalizeDash([Math.max(3, shape.strokePt * 4.5), Math.max(2, shape.strokePt * 2.8)]);
  }
  if (shape.strokeDash === "dotted") {
    return normalizeDash([Math.max(0.4, shape.strokePt * 0.7), Math.max(2, shape.strokePt * 2.8)]);
  }
  return undefined;
}

/** Transform raw anchors by affine matrix `m` and normalize to `[minX, minY]` local origin. */
function transformAndNormalizeAnchors(
  anchors: readonly PathAnchor[],
  m: Mat,
): { originMm: Point; anchors: PathAnchor[] } | null {
  if (anchors.length === 0) return null;
  const mapped: PathAnchor[] = anchors.slice(0, 4096).map((a) => {
    const [x, y] = applyMat(m, [a.x, a.y]);
    const out: PathAnchor = { x, y };
    if (a.inX !== undefined && a.inY !== undefined) {
      const [ix, iy] = applyMat(m, [a.inX, a.inY]);
      out.inX = ix;
      out.inY = iy;
    }
    if (a.outX !== undefined && a.outY !== undefined) {
      const [ox, oy] = applyMat(m, [a.outX, a.outY]);
      out.outX = ox;
      out.outY = oy;
    }
    if (a.smooth !== undefined) out.smooth = a.smooth;
    return out;
  });

  const b = pathBoundsMm(mapped, true);
  let minX = b.x;
  let minY = b.y;
  for (const a of mapped) {
    if (a.x < minX) minX = a.x;
    if (a.y < minY) minY = a.y;
  }
  const ox = safeMm3(minX);
  const oy = safeMm3(minY);
  const rel = mapped.map((a) => {
    const out: PathAnchor = { x: safeMm3(a.x - ox), y: safeMm3(a.y - oy) };
    if (a.inX !== undefined && a.inY !== undefined) {
      out.inX = safeMm3(a.inX - ox);
      out.inY = safeMm3(a.inY - oy);
    }
    if (a.outX !== undefined && a.outY !== undefined) {
      out.outX = safeMm3(a.outX - ox);
      out.outY = safeMm3(a.outY - oy);
    }
    if (a.smooth !== undefined) out.smooth = a.smooth;
    return out;
  });
  return { originMm: [ox, oy], anchors: rel };
}

function makeTransformedLeafNode(
  raw: ImportedSceneNode,
  m: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
): SceneNode | null {
  const scaleAvg = matAvgScale(m);
  const opacity = safeOpacity(raw.opacity * inheritedOpacity);

  if (raw.type === "vector_path") {
    const localToWorld = mul(m, poseMatrix(raw));
    const norm = transformAndNormalizeAnchors(raw.anchors, localToWorld);
    if (!norm || norm.anchors.length === 0) return null;
    const fill = normalizePaint(raw.fill);
    let stroke = normalizePaint(raw.stroke);
    let strokePt = safeStrokePt(raw.strokePt * scaleAvg);
    if (fill === null && (stroke === null || strokePt <= 0)) {
      return null;
    }
    if (stroke === null) strokePt = 0;
    const id = allocId("path");
    const node: VectorPathNode = {
      id,
      name: sanitizeName(raw.name || id, id),
      visible: raw.visible ?? true,
      locked: false,
      opacity,
      creditIds: [...creditIds],
      originMm: norm.originMm,
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: norm.anchors,
      closed: Boolean(raw.closed),
      fill,
      stroke,
      strokePt,
    };
    const dash = normalizeDash(raw.dash?.map((d) => d * scaleAvg));
    if (dash) node.dash = dash;
    if (raw.lineCap) node.lineCap = raw.lineCap;
    if (raw.lineJoin) node.lineJoin = raw.lineJoin;
    if (raw.markerStart && raw.markerStart !== "none") node.markerStart = raw.markerStart;
    if (raw.markerEnd && raw.markerEnd !== "none") node.markerEnd = raw.markerEnd;
    return node;
  }

  if (raw.type === "shape") {
    const shape = raw as ShapeNode;
    const localToWorld = mul(m, poseMatrix(shape));
    const fill = shape.kind === "line" || shape.kind === "bracket" ? null : normalizePaint(shape.fill);
    const stroke = normalizePaint(shape.stroke);
    const strokePt = stroke ? safeStrokePt(shape.strokePt * scaleAvg) : 0;
    if (fill === null && (stroke === null || strokePt <= 0)) return null;

    // Keep clean native ShapeNode when transform is pure positive axis-aligned or uniform similarity (no flip/shear)
    if (isPurePositiveAxisAligned(localToWorld) || isUniformSimilarityNoFlip(localToWorld)) {
      const sx = Math.hypot(localToWorld[0], localToWorld[1]);
      const sy = Math.hypot(localToWorld[2], localToWorld[3]);
      const rot = normalizeDeg((Math.atan2(localToWorld[1], localToWorld[0]) * 180) / Math.PI);
      const w = shape.kind === "line" ? safeMm3(shape.widthMm * sx) : safeMmPos(shape.widthMm * sx, 0.05);
      const h = shape.kind === "line" ? safeMm3(shape.heightMm * sy) : safeMmPos(shape.heightMm * sy, 0.05);
      if (shape.kind === "line" && w === 0 && h === 0) return null;
      const rawR = shape.kind === "rect" || shape.kind === "callout"
        ? safeMmNonNeg((shape.cornerRadiusMm ?? shape.radiusMm) * ((sx + sy) * 0.5))
        : 0;
      const r = shape.kind === "rect" || shape.kind === "callout"
        ? safeMmNonNeg(Math.min(rawR, Math.min(w, h) / 2))
        : 0;
      const id = allocId(shape.kind);
      const out: ShapeNode = {
        id,
        name: sanitizeName(shape.name || id, id),
        visible: shape.visible ?? true,
        locked: false,
        opacity,
        creditIds: [...creditIds],
        originMm: [safeMm3(localToWorld[4]), safeMm3(localToWorld[5])],
        rotationDeg: rot,
        scale: 1,
        type: "shape",
        kind: shape.kind,
        widthMm: w,
        heightMm: h,
        radiusMm: r,
        fill,
        stroke,
        strokePt,
      };
      if (r > 0 && shape.cornerRadiusMm !== undefined) out.cornerRadiusMm = r;
      if (shape.strokeDash) out.strokeDash = shape.strokeDash;
      const dash = normalizeDash(shape.dash?.map((d) => d * scaleAvg));
      if (dash) out.dash = dash;
      if (shape.sides !== undefined) out.sides = shape.sides;
      if (shape.innerRadiusRatio !== undefined) out.innerRadiusRatio = shape.innerRadiusRatio;
      return out;
    }

    // Flipped or sheared shape -> lossless cubic Bézier vector_path
    const geom = shapeToPathGeometry(shape);
    const norm = transformAndNormalizeAnchors(geom.anchors, localToWorld);
    if (!norm) return null;
    const id = allocId("path");
    const out: VectorPathNode = {
      id,
      name: sanitizeName(shape.name || id, id),
      visible: shape.visible ?? true,
      locked: false,
      opacity,
      creditIds: [...creditIds],
      originMm: norm.originMm,
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: norm.anchors,
      closed: geom.closed,
      fill,
      stroke,
      strokePt,
    };
    const dash = normalizeDash(shapeDashToArray(shape)?.map((d) => d * scaleAvg));
    if (dash) out.dash = dash;
    return out;
  }

  if (raw.type === "text") {
    const runs: Run[] = raw.runs
      .filter((r) => r.text.length > 0)
      .map((r) => ({
        text: r.text,
        bold: Boolean(r.bold),
        italic: Boolean(r.italic),
        baseline: r.baseline ?? "normal",
        ink: normalizePaint(r.ink) ?? "#000000",
      }));
    if (runs.length === 0) return null;
    const localToWorld = mul(m, poseMatrix(raw));
    const rot = normalizeDeg((Math.atan2(localToWorld[1], localToWorld[0]) * 180) / Math.PI);
    const id = allocId("text");
    const out: TextNode = {
      id,
      name: sanitizeName(raw.name || runs[0].text.slice(0, 32), id),
      visible: raw.visible ?? true,
      locked: false,
      opacity,
      creditIds: [...creditIds],
      originMm: [safeMm3(localToWorld[4]), safeMm3(localToWorld[5])],
      rotationDeg: rot,
      scale: 1,
      type: "text",
      runs,
      fontPt: safeFontPt(raw.fontPt * scaleAvg),
      align: raw.align ?? "left",
    };
    return out;
  }

  return null;
}

/**
 * Decompose an SVG string via `parseIllustratorSvgToNodes`, mapping its viewBox
 * coordinates pixel-for-pixel into target local bounds `[0, targetW] x [0, targetH]`,
 * then transforming by `localToParent` (either identity + flip for wrapped mode, or
 * full `poseMatrix * flip` for flattened mode).
 */
function decomposeSvgIntoLeafNodes(
  svgText: string,
  targetW: number,
  targetH: number,
  localToParent: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
): { nodes: SceneNode[]; warnings: string[] } {
  const parsed = parseIllustratorSvgToNodes(svgText);
  const srcW = parsed.sourceDimensionsMm.widthMm > 1e-6 ? parsed.sourceDimensionsMm.widthMm : targetW;
  const srcH = parsed.sourceDimensionsMm.heightMm > 1e-6 ? parsed.sourceDimensionsMm.heightMm : targetH;
  const sx = targetW / srcW;
  const sy = targetH / srcH;
  const svgToParent = mul(localToParent, [sx, 0, 0, sy, 0, 0]);

  const out: SceneNode[] = [];
  const walk = (id: Id, accMat: Mat, accOpacity: number) => {
    const n = parsed.nodes[id];
    if (!n) return;
    if (n.type === "group") {
      const gm = mul(accMat, poseMatrix(n));
      const gop = accOpacity * n.opacity;
      for (const cid of n.children) walk(cid, gm, gop);
      return;
    }
    const leaf = makeTransformedLeafNode(n, accMat, accOpacity, creditIds, allocId);
    if (leaf) out.push(leaf);
  };

  for (const rid of parsed.rootIds) {
    walk(rid, svgToParent, inheritedOpacity);
  }
  return { nodes: out, warnings: [...parsed.warnings] };
}

// ============================================================================
// Direct Editable Builders for Biological Primitives
// ============================================================================

function buildNodesFromLocalOps(
  ops: LocalOp[],
  localToParent: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
  opts: {
    prefix: string;
    includeClipPaths?: boolean;
    skipRoles?: Set<string>;
    nameForPath?: (p: LocalPath, index: number) => string;
    strokeFallbackForRole?: (role: string | undefined) => { stroke: Paint; strokePt: number } | null;
  },
): SceneNode[] {
  const out: SceneNode[] = [];
  const scaleAvg = matAvgScale(localToParent);
  let idx = 0;

  const emitPath = (p: LocalPath) => {
    if (p.role && opts.skipRoles?.has(p.role)) return;
    const fill = normalizePaint(p.fill);
    let stroke = normalizePaint(p.stroke);
    let strokePt = stroke ? safeStrokePt(p.strokePt * scaleAvg) : 0;
    if (!stroke && opts.strokeFallbackForRole) {
      const fb = opts.strokeFallbackForRole(p.role);
      if (fb) {
        stroke = fb.stroke;
        strokePt = safeStrokePt(fb.strokePt * scaleAvg);
      }
    }
    if (fill === null && (stroke === null || strokePt <= 0)) return;

    const effOp = safeOpacity(
      inheritedOpacity * (fill !== null ? (p.fillOpacity ?? 1) : (p.strokeOpacity ?? 1)),
    );
    idx += 1;
    const label = opts.nameForPath ? opts.nameForPath(p, idx) : `${opts.prefix} ${idx}`;

    // Convert circular paths (phospholipid heads, microplate wells) into clean editable ellipses when transform preserves circles
    const circ = detectCircleCmds(p.path);
    if (circ && (isPurePositiveAxisAligned(localToParent) || isUniformSimilarityNoFlip(localToParent))) {
      const [cx, cy] = applyMat(localToParent, [circ.cx, circ.cy]);
      const sx = Math.hypot(localToParent[0], localToParent[1]);
      const sy = Math.hypot(localToParent[2], localToParent[3]);
      const rx = circ.r * sx;
      const ry = circ.r * sy;
      const w = safeMmPos(rx * 2, 0.05);
      const h = safeMmPos(ry * 2, 0.05);
      const id = allocId("ellipse");
      const shape: ShapeNode = {
        id,
        name: sanitizeName(label, id),
        visible: true,
        locked: false,
        opacity: effOp,
        creditIds: [...creditIds],
        originMm: [safeMm3(cx - w * 0.5), safeMm3(cy - h * 0.5)],
        rotationDeg: 0,
        scale: 1,
        type: "shape",
        kind: "ellipse",
        widthMm: w,
        heightMm: h,
        radiusMm: 0,
        fill,
        stroke,
        strokePt,
      };
      const dash = normalizeDash(p.dash?.map((d) => d * scaleAvg));
      if (dash) shape.dash = dash;
      out.push(shape);
      return;
    }

    const { anchors, closed } = cmdsToAnchors(p.path);
    const norm = transformAndNormalizeAnchors(anchors, localToParent);
    if (!norm || norm.anchors.length < 2) return;
    const id = allocId("path");
    const node: VectorPathNode = {
      id,
      name: sanitizeName(label, id),
      visible: true,
      locked: false,
      opacity: effOp,
      creditIds: [...creditIds],
      originMm: norm.originMm,
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: norm.anchors,
      closed,
      fill,
      stroke,
      strokePt,
    };
    const dash = normalizeDash(p.dash?.map((d) => d * scaleAvg));
    if (dash) node.dash = dash;
    if (p.strokeCap) node.lineCap = p.strokeCap;
    out.push(node);
  };

  for (const op of ops) {
    if (op.kind === "path") {
      emitPath(op.path);
    } else if (op.kind === "clip" && opts.includeClipPaths) {
      for (const p of op.paths) emitPath(p);
    } else if (op.kind === "text") {
      const t = op.text;
      if (!t.text) continue;
      const [ox, oy] = applyMat(localToParent, t.at);
      const rot = normalizeDeg(
        (Math.atan2(localToParent[1], localToParent[0]) * 180) / Math.PI + (t.rotationDeg ?? 0),
      );
      const id = allocId("text");
      const textNode: TextNode = {
        id,
        name: sanitizeName(`${opts.prefix} ${t.text}`, id),
        visible: true,
        locked: false,
        opacity: safeOpacity(inheritedOpacity),
        creditIds: [...creditIds],
        originMm: [safeMm3(ox), safeMm3(oy)],
        rotationDeg: rot,
        scale: 1,
        type: "text",
        runs: [
          {
            text: t.text,
            bold: Boolean(t.bold),
            italic: Boolean(t.italic),
            baseline: "normal",
            ink: normalizePaint(t.ink) ?? "#334155",
          },
        ],
        fontPt: safeFontPt(t.fontPt * scaleAvg),
        align: t.align ?? "left",
      };
      out.push(textNode);
    }
  }
  return out;
}

function expandMembraneToNodes(
  node: ParametricMembraneNode,
  theme: Theme,
  localToParent: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
  flatEditorial: boolean,
): SceneNode[] {
  const ops = membraneRenderOps(
    node,
    resolvePaint(theme, node.head),
    resolvePaint(theme, node.tail),
    flatEditorial,
  );
  let headIdx = 0;
  let tailIdx = 0;
  return buildNodesFromLocalOps(ops, localToParent, inheritedOpacity, creditIds, allocId, {
    prefix: "Membrane",
    includeClipPaths: true,
    nameForPath: (p) => {
      if (p.role === "core") return "Hydrophobic Core";
      if (p.role === "head") return `Phospholipid Head ${++headIdx}`;
      if (p.role === "tail") return `Acyl Tail ${++tailIdx}`;
      return `Membrane Path`;
    },
  });
}

function expandDnaToNodes(
  node: ParametricDnaNode,
  theme: Theme,
  localToParent: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
  flatEditorial: boolean,
): SceneNode[] {
  const ops = dnaRenderOps(
    node.spine,
    node.pitchMm,
    node.amplitudeMm,
    node.rungs,
    resolvePaint(theme, node.strands[0]),
    resolvePaint(theme, node.strands[1]),
    flatEditorial,
  );
  let strandIdx = 0;
  let rungIdx = 0;
  return buildNodesFromLocalOps(ops, localToParent, inheritedOpacity, creditIds, allocId, {
    prefix: "DNA",
    includeClipPaths: false, // omit clipped crossing shadow overlays so individual strands/rungs stay crisp
    nameForPath: (p) => {
      if (p.role?.startsWith("rung_body")) return `Base Pair ${++rungIdx}`;
      if (p.role?.startsWith("rung_edge")) return `Base Pair Outline ${rungIdx + 1}`;
      if (p.role?.startsWith("front")) return `DNA Front Strand ${++strandIdx}`;
      if (p.role?.startsWith("rear")) return `DNA Rear Strand ${++strandIdx}`;
      return `DNA Segment ${++strandIdx}`;
    },
  });
}

function expandPlateToNodes(
  node: MicroplateNode,
  theme: Theme,
  localToParent: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
  flatEditorial: boolean,
): SceneNode[] {
  const fill = (w: Well) => (w.fill ? resolvePaint(theme, w.fill) : theme.slots[0]);
  const ops = plateRenderOps(node.format, node.widthMm, node.wells, fill, theme.stroke, {
    colorEncoding: node.colorEncoding,
    colorRamp: node.colorRamp,
    showColorbar: node.showColorbar,
    units: node.units,
    flatEditorial,
  });
  let wellIdx = 0;
  return buildNodesFromLocalOps(ops, localToParent, inheritedOpacity, creditIds, allocId, {
    prefix: "Plate",
    includeClipPaths: true,
    // Skip redundant radial meniscus overlay and inset bezel so each well is ONE clean editable circle
    skipRoles: new Set(["well_meniscus", "well_socket"]),
    strokeFallbackForRole: (role) =>
      role === "well_fill" ? { stroke: "#64748B", strokePt: 0.25 } : null,
    nameForPath: (p) => {
      if (p.role === "body") return "Plate Frame";
      if (p.role === "skirt") return "Plate Skirt";
      if (p.role === "well_fill" || p.role === "well_missing" || p.role === "well_overflow" || p.role === "well_undetermined_bg") {
        const lbl = wellIdx < node.format ? wellLabel(wellIdx, node.format) : String(wellIdx + 1);
        wellIdx += 1;
        return `Well ${lbl}`;
      }
      if (p.role === "well_undetermined_ring") {
        const lbl = wellIdx > 0 && wellIdx - 1 < node.format ? wellLabel(wellIdx - 1, node.format) : String(wellIdx);
        return `Well ${lbl} Ring`;
      }
      if (p.role === "colorbar") return "Colorbar";
      if (p.role === "colorbar_tick") return "Colorbar Tick";
      return `Plate Element`;
    },
  });
}

function expandLabwareToNodes(
  node: LabwareNode,
  theme: Theme,
  localToParent: Mat,
  inheritedOpacity: number,
  creditIds: Id[],
  allocId: (prefix: string) => Id,
): SceneNode[] {
  const lw = labwarePaths(node.kind, node.widthMm, node.heightMm, node.fraction, resolvePaint(theme, node.liquid), theme.stroke);
  const silAnchors: PathAnchor[] = lw.clip.clip.map(([x, y]) => ({ x, y, smooth: false }));
  const ops: LocalOp[] = [];
  for (const lp of lw.clip.paths) {
    const liqGeom = cmdsToAnchors(lp.path);
    const clipped = booleanPaths(silAnchors, liqGeom.anchors, "intersect");
    if (clipped.length >= 3) {
      const cmds: Cmd[] = clipped.map((a, i) => [i === 0 ? "M" : "L", a.x, a.y] as Cmd);
      cmds.push(["Z"]);
      ops.push({ kind: "path", path: { ...lp, path: cmds } });
    }
  }
  for (const p of lw.paths) ops.push({ kind: "path", path: p });
  return buildNodesFromLocalOps(ops, localToParent, inheritedOpacity, creditIds, allocId, {
    prefix: `Labware`,
    nameForPath: (p) => {
      if (p.role === "liquid") return "Labware Liquid";
      if (p.role === "outline") return "Labware Body";
      if (p.role === "cap") return "Labware Cap";
      if (p.role === "lid") return "Labware Lid";
      if (p.role === "plunger") return "Syringe Plunger";
      if (p.role === "needle") return "Syringe Needle";
      return "Labware Part";
    },
  });
}

// ============================================================================
// Document Mutation Helpers (Immutable Clone + Z-Order Replacement)
// ============================================================================

function cloneDoc(doc: FigSmithDocV1): FigSmithDocV1 {
  const cloned: FigSmithDocV1 = {
    ...doc,
    layers: doc.layers.map((l) => ({ ...l, roots: [...l.roots] })),
    nodes: { ...doc.nodes },
    attribution: { ...doc.attribution },
    provenance: { ...doc.provenance },
  };
  if (doc.motion) {
    cloned.motion = {
      ...doc.motion,
      beats: doc.motion.beats.map((b) => ({
        ...b,
        spotlight: b.spotlight ? { ...b.spotlight, nodeIds: [...b.spotlight.nodeIds] } : null,
      })),
      tracks: doc.motion.tracks.map((t) => ({ ...t, actions: [...t.actions] })),
    };
  } else {
    delete cloned.motion;
  }
  if (doc.motionHooks) {
    cloned.motionHooks = { ...doc.motionHooks };
  } else {
    delete cloned.motionHooks;
  }
  return cloned;
}

function replaceInParent(
  doc: FigSmithDocV1,
  oldId: Id,
  replacementIds: Id[],
  parentId: Id | null,
  layerId: Id,
): void {
  if (parentId) {
    const pg = doc.nodes[parentId];
    if (pg?.type === "group") {
      const next = [...pg.children];
      const idx = next.indexOf(oldId);
      if (idx >= 0) next.splice(idx, 1, ...replacementIds);
      else next.push(...replacementIds);
      doc.nodes[parentId] = { ...pg, children: next };
    }
  } else {
    doc.layers = doc.layers.map((l) => {
      if (l.id !== layerId) return l;
      const next = [...l.roots];
      const idx = next.indexOf(oldId);
      if (idx >= 0) next.splice(idx, 1, ...replacementIds);
      else next.push(...replacementIds);
      return { ...l, roots: next };
    });
  }
}

function removeFromParent(doc: FigSmithDocV1, nodeId: Id): void {
  doc.layers = doc.layers.map((l) =>
    l.roots.includes(nodeId) ? { ...l, roots: l.roots.filter((r) => r !== nodeId) } : l,
  );
  for (const n of Object.values(doc.nodes)) {
    if (n.type === "group" && n.children.includes(nodeId)) {
      doc.nodes[n.id] = { ...n, children: n.children.filter((c) => c !== nodeId) };
    }
  }
}

function pruneMotionForRemoved(doc: FigSmithDocV1, removedId: Id): void {
  if (doc.motionHooks && Object.hasOwn(doc.motionHooks, removedId)) {
    const nextHooks = { ...doc.motionHooks };
    delete nextHooks[removedId];
    if (Object.keys(nextHooks).length === 0) {
      delete doc.motionHooks;
    } else {
      doc.motionHooks = nextHooks;
    }
  }
  if (!doc.motion) return;
  doc.motion.tracks = doc.motion.tracks.filter((tr) => tr.nodeId !== removedId);
  doc.motion.beats = doc.motion.beats.map((b) => {
    if (!b.spotlight || !b.spotlight.nodeIds.includes(removedId)) return b;
    const rest = b.spotlight.nodeIds.filter((id) => id !== removedId);
    return { ...b, spotlight: rest.length ? { ...b.spotlight, nodeIds: rest } : null };
  });
}

function handleDependentNodesOnReplace(
  doc: FigSmithDocV1,
  oldId: Id,
  wrapperId: Id | null,
  removedIds: Id[],
  warnings: string[],
): void {
  // Update or remove connectors targeting `oldId`
  for (const n of Object.values(doc.nodes)) {
    if (n.type === "connector" && (n.from.nodeId === oldId || n.to.nodeId === oldId)) {
      if (wrapperId) {
        const nextFrom = n.from.nodeId === oldId ? { ...n.from, nodeId: wrapperId } : n.from;
        const nextTo = n.to.nodeId === oldId ? { ...n.to, nodeId: wrapperId } : n.to;
        if (nextFrom.nodeId === nextTo.nodeId && nextFrom.port === nextTo.port) {
          delete doc.nodes[n.id];
          removeFromParent(doc, n.id);
          pruneMotionForRemoved(doc, n.id);
          removedIds.push(n.id);
        } else {
          doc.nodes[n.id] = { ...n, from: nextFrom, to: nextTo };
        }
      } else {
        delete doc.nodes[n.id];
        removeFromParent(doc, n.id);
        pruneMotionForRemoved(doc, n.id);
        removedIds.push(n.id);
        warnings.push(`Detached connector “${n.name}” that pointed to broken-apart object “${oldId}”.`);
      }
    }
    if (n.type === "scale_bar" && n.panelId === oldId) {
      delete doc.nodes[n.id];
      removeFromParent(doc, n.id);
      pruneMotionForRemoved(doc, n.id);
      removedIds.push(n.id);
      warnings.push(`Removed scale bar “${n.name}” because its linked panel was decomposed into vectors.`);
    }
    if (n.type === "parametric_membrane" && n.docks.some((d) => d.iconId === oldId)) {
      doc.nodes[n.id] = { ...n, docks: n.docks.filter((d) => d.iconId !== oldId) };
    }
  }
  pruneMotionForRemoved(doc, oldId);
}

function finalizeAttributionLedger(doc: FigSmithDocV1): void {
  const referenced = new Set<Id>();
  for (const n of Object.values(doc.nodes)) {
    for (const c of n.creditIds) referenced.add(c);
  }
  if (doc.symbols) {
    for (const sym of Object.values(doc.symbols)) {
      for (const n of Object.values(sym.nodes)) {
        for (const c of n.creditIds) referenced.add(c);
      }
    }
  }
  const ledger: Record<Id, Credit> = {};
  for (const cid of [...referenced].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0))) {
    if (doc.attribution[cid]) ledger[cid] = doc.attribution[cid];
  }
  doc.attribution = ledger;
}

// ============================================================================
// Core Operation 1: Embed Linked Panels (`embedLinkedPanels`)
// ============================================================================

async function embedSingleLinkedPanelRaster(
  work: FigSmithDocV1,
  node: LinkedPanelNode,
  resolved: LinkedSourceResolution | null,
  resolvers: BreakApartResolvers,
  warnings: string[],
  embeddedMedia: Record<Id, EmbeddedMediaRecord>,
): Promise<boolean> {
  const prevSrc: Source | undefined = work.provenance[node.sourceId];
  const prevEv: Evidence | undefined = prevSrc?.history[prevSrc.history.length - 1];

  let dataUrl = resolved?.dataUrl;
  let mime: "image/png" | "image/svg+xml" =
    resolved?.mime ??
    (resolved?.kind === "svg" ? "image/svg+xml" : prevEv?.media.mime === "image/svg+xml" ? "image/svg+xml" : "image/png");
  let bytesArr: Uint8Array | null = null;

  if (dataUrl) {
    const decoded = decodeDataUrlBytes(dataUrl);
    bytesArr = decoded.bytes;
    if (decoded.mime === "image/svg+xml") mime = "image/svg+xml";
    else if (decoded.mime === "image/png") mime = "image/png";
  } else if (resolved?.svgText) {
    bytesArr = new TextEncoder().encode(resolved.svgText);
    mime = "image/svg+xml";
    const b64 = encodeBase64Bytes(bytesArr);
    dataUrl = `data:image/svg+xml;base64,${b64}`;
  } else if (!prevEv) {
    warnings.push(`Could not embed “${node.name}”: no image data or cached snapshot available.`);
    return false;
  }

  const sha256: Hash =
    resolved?.sha256 && HASH_RE.test(resolved.sha256)
      ? resolved.sha256
      : bytesArr
        ? sha256HexSync(bytesArr)
        : prevEv!.media.sha256;
  const byteLen = resolved?.bytes ?? bytesArr?.byteLength ?? prevEv?.media.bytes ?? 0;

  if (dataUrl && resolvers.storeEmbeddedBlob) {
    await resolvers.storeEmbeddedBlob(sha256, dataUrl, mime);
  }

  const prevApp = prevSrc?.selector.app ?? "local";
  const prevFile = prevSrc?.selector.file ?? `${node.name}.${mime === "image/svg+xml" ? "svg" : "png"}`;
  const cleanOrigFile = prevFile.replace(/^embedded:/, "");
  const provenanceNote = `embedded (from ${prevApp} · ${cleanOrigFile})`;

  const rawInputs = new Set<Hash>(prevEv?.rawInputSha256s ?? []);
  if (prevEv?.sourceSha256 && prevEv.sourceSha256 !== sha256) rawInputs.add(prevEv.sourceSha256);

  const nextEvidence: Evidence = {
    sourceSha256: sha256,
    rawInputSha256s: [...rawInputs],
    reproScriptSha256: prevEv?.reproScriptSha256 ?? null,
    appVersion: provenanceNote,
    modality: prevEv?.modality ?? "other",
    audit: prevEv?.audit ?? null,
    media: {
      mime,
      sha256,
      bytes: Math.max(0, Math.round(byteLen)),
      nativePx: resolved?.nativePx !== undefined ? resolved.nativePx : (prevEv?.media.nativePx ?? null),
      umPerPx: prevEv?.media.umPerPx ?? null,
      embeddedBarVerified: prevEv?.media.embeddedBarVerified ?? false,
    },
  };

  work.provenance[node.sourceId] = {
    selector: {
      app: "local",
      file: `embedded:${cleanOrigFile}`,
      kind: prevSrc?.selector.kind ?? "image",
      key: prevSrc?.selector.key ?? node.id,
    },
    render: prevSrc?.render ?? {
      preset: work.journalPreset,
      widthMm: node.widthMm,
      heightMm: node.heightMm,
      dpi: 300,
      format: mime === "image/svg+xml" ? "svg" : "png",
    },
    history: [...(prevSrc?.history ?? []), nextEvidence],
  };

  embeddedMedia[node.id] = {
    sha256,
    mime,
    dataUrl,
    bytes: Math.max(0, Math.round(byteLen)),
  };

  return true;
}

/**
 * Illustrator-style **Embed** operation for `linked_panel` nodes:
 * - `mode: "raster"` bakes resolved image data directly into self-contained document provenance
 *   (clears external `pstash`/`flowcyto`/`sigcurve`/`pixelogy` dependency and records provenance history).
 * - `mode: "vectors"` decomposes SVG linked panels via `parseIllustratorSvgToNodes` into real editable
 *   native FigSmith vector paths, shapes, and text nodes mapped pixel-for-pixel into the panel's bounds.
 * - `mode: "auto"` (default) decomposes SVG panels to vectors when SVG text is resolved, otherwise embeds raster.
 */
export async function embedLinkedPanels(
  doc: FigSmithDocV1,
  nodeIds: readonly Id[],
  resolvers: BreakApartResolvers = {},
  options: EmbedOptions = {},
): Promise<BreakApartResult> {
  const mode: EmbedMode = options.mode ?? "auto";
  const flatten = Boolean(options.flatten);
  const work = cloneDoc(doc);
  const pm = parentMap(work);
  const createdIds: Id[] = [];
  const removedIds: Id[] = [];
  const warnings: string[] = [];
  const embeddedMedia: Record<Id, EmbeddedMediaRecord> = {};

  const allocId = (prefix: string): Id => {
    const id = uniqueId(work, prefix);
    // Reserve ID immediately so subsequent allocations in the same pass never collide
    work.nodes[id] = null as unknown as SceneNode;
    return id;
  };

  const uniqueIds = [...new Set(nodeIds)];
  let embeddedRasterCount = 0;
  let embeddedVectorCount = 0;

  for (const id of uniqueIds) {
    const node = work.nodes[id];
    if (!node || node.type !== "linked_panel") continue;
    if (node.locked || isLayerLocked(work, id, pm)) {
      warnings.push(`Skipped locked linked panel “${node.name}”.`);
      continue;
    }
    const meta = pm.get(id);
    if (!meta) continue;

    const resolved = resolvers.resolveLinkedSource ? await resolvers.resolveLinkedSource(node) : null;
    const shouldVectorize =
      mode === "vectors" || (mode === "auto" && resolved?.kind === "svg" && Boolean(resolved.svgText));

    if (shouldVectorize) {
      if (!resolved?.svgText) {
        warnings.push(`Cannot embed “${node.name}” as editable vectors: no SVG source was resolved.`);
        continue;
      }
      const credits = mergeCredits(work, node.creditIds);
      const lb = { x: 0, y: 0, w: node.widthMm, h: node.heightMm };
      const flipM = localFlipMatrix(lb, node.flipX, node.flipY);
      const localToParent = flatten ? mul(poseMatrix(node), flipM) : flipM;
      const { nodes: leafNodes, warnings: parseWarnings } = decomposeSvgIntoLeafNodes(
        resolved.svgText,
        node.widthMm,
        node.heightMm,
        localToParent,
        flatten ? node.opacity : 1,
        credits,
        allocId,
      );
      warnings.push(...parseWarnings);
      if (leafNodes.length === 0) {
        warnings.push(`SVG for “${node.name}” contained no drawable vector elements.`);
        continue;
      }

      for (const ln of leafNodes) work.nodes[ln.id] = ln;

      let replacementIds: Id[];
      let wrapperId: Id | null = null;
      if (flatten) {
        replacementIds = leafNodes.map((n) => n.id);
      } else {
        const gid = allocId("group");
        const wrapper: GroupNode = {
          id: gid,
          name: sanitizeName(`${node.name} (Embedded Vectors)`, gid),
          visible: node.visible,
          locked: false,
          opacity: safeOpacity(node.opacity),
          creditIds: credits,
          originMm: [safeMm3(node.originMm[0]), safeMm3(node.originMm[1])],
          rotationDeg: normalizeDeg(node.rotationDeg),
          scale: safeScale(node.scale),
          ...(node.shadow ? { shadow: true } : {}),
          type: "group",
          children: leafNodes.map((n) => n.id),
          panel: null,
        };
        work.nodes[gid] = wrapper;
        replacementIds = [gid];
        wrapperId = gid;
      }

      replaceInParent(work, node.id, replacementIds, meta.parent, meta.layer);
      delete work.nodes[node.id];
      delete work.provenance[node.sourceId];
      if (node.sourceId !== node.id) delete work.provenance[node.id];
      removedIds.push(node.id);
      handleDependentNodesOnReplace(work, node.id, wrapperId, removedIds, warnings);
      createdIds.push(...replacementIds);
      embeddedVectorCount += 1;
    } else {
      const ok = await embedSingleLinkedPanelRaster(work, node, resolved, resolvers, warnings, embeddedMedia);
      if (ok) {
        createdIds.push(node.id);
        embeddedRasterCount += 1;
      }
    }
  }

  // Clean up any null reservation slots if a branch exited early
  for (const [k, v] of Object.entries(work.nodes)) {
    if (!v) delete work.nodes[k];
  }
  finalizeAttributionLedger(work);

  const summaryParts: string[] = [];
  if (embeddedVectorCount > 0) {
    summaryParts.push(`Embedded ${embeddedVectorCount} linked SVG panel${embeddedVectorCount === 1 ? "" : "s"} as editable vectors`);
  }
  if (embeddedRasterCount > 0) {
    summaryParts.push(`Embedded ${embeddedRasterCount} linked image panel${embeddedRasterCount === 1 ? "" : "s"} into document`);
  }
  const summary = summaryParts.length > 0 ? summaryParts.join("; ") : "No linked panels embedded.";

  return {
    nextDoc: embeddedVectorCount + embeddedRasterCount > 0 ? work : doc,
    createdIds,
    removedIds,
    summary,
    warnings,
    embeddedMedia: Object.keys(embeddedMedia).length > 0 ? embeddedMedia : undefined,
  };
}

// ============================================================================
// Core Operation 2: Break Apart / Expand Selection (`breakApartSelection`)
// ============================================================================

function ungroupNodeInWork(
  work: FigSmithDocV1,
  group: GroupNode,
  meta: { parent: Id | null; layer: Id },
  createdIds: Id[],
  removedIds: Id[],
  warnings: string[],
): boolean {
  if (group.symbolRef || group.repeat) {
    warnings.push(
      `Skipped ungrouping “${group.name}” because it has an active symbol instance or repeat; detach the symbol or clear the repeat first.`,
    );
    return false;
  }
  const gb = localBox(work, group);
  const flipM = localFlipMatrix(gb, group.flipX, group.flipY);
  const gm = mul(poseMatrix(group), flipM);
  const gScale = group.scale;
  const gRot = group.rotationDeg;
  const hasFlip = Boolean(group.flipX || group.flipY);
  const parityFlip = Boolean(group.flipX) !== Boolean(group.flipY);

  const released: Id[] = [];
  for (const cid of group.children) {
    const child = work.nodes[cid];
    if (!child) continue;
    released.push(cid);
    const mergedCredits = mergeCredits(work, child.creditIds, group.creditIds);

    if (hasPose(child)) {
      const cb = localBox(work, child);
      let nextOrigin: Point;
      let nextRot: number;
      let nextFlipX = Boolean(child.flipX);
      let nextFlipY = Boolean(child.flipY);

      if (!hasFlip) {
        nextOrigin = applyMat(gm, child.originMm);
        nextRot = normalizeDeg(child.rotationDeg + gRot);
      } else {
        // Map child's local bounding-box center through the group's flipped world matrix so world bounds match exactly
        const childLocalToGroup = mul(poseMatrix(child), localFlipMatrix(cb, child.flipX, child.flipY));
        const combined = mul(gm, childLocalToGroup);
        const childCenterLocal: Point = [cb.x + cb.w * 0.5, cb.y + cb.h * 0.5];
        const worldCenter = applyMat(combined, childCenterLocal);
        nextFlipX = Boolean(child.flipX) !== Boolean(group.flipX);
        nextFlipY = Boolean(child.flipY) !== Boolean(group.flipY);
        nextRot = normalizeDeg((parityFlip ? -child.rotationDeg : child.rotationDeg) + gRot);
        const nextScaleVal = safeScale(child.scale * gScale);
        // Solve originMm such that poseMatrix({originMm, nextRot, nextScale}) * localFlipMatrix(cb, nextFlipX, nextFlipY) maps childCenterLocal to worldCenter
        const probe = mul(
          poseMatrix({ originMm: [0, 0], rotationDeg: nextRot, scale: nextScaleVal }),
          localFlipMatrix(cb, nextFlipX, nextFlipY),
        );
        const probeCenter = applyMat(probe, childCenterLocal);
        nextOrigin = [worldCenter[0] - probeCenter[0], worldCenter[1] - probeCenter[1]];
      }

      const updated: PosedNode = {
        ...child,
        originMm: [safeMm3(nextOrigin[0]), safeMm3(nextOrigin[1])],
        rotationDeg: nextRot,
        scale: safeScale(child.scale * gScale),
        opacity: safeOpacity(child.opacity * group.opacity),
        creditIds: mergedCredits,
      };
      if (nextFlipX) updated.flipX = true;
      else delete updated.flipX;
      if (nextFlipY) updated.flipY = true;
      else delete updated.flipY;
      work.nodes[cid] = updated;
    } else {
      work.nodes[cid] = {
        ...child,
        opacity: safeOpacity(child.opacity * group.opacity),
        creditIds: mergedCredits,
      };
    }
  }

  replaceInParent(work, group.id, released, meta.parent, meta.layer);
  delete work.nodes[group.id];
  removedIds.push(group.id);
  handleDependentNodesOnReplace(work, group.id, null, removedIds, warnings);
  createdIds.push(...released);
  return true;
}

/**
 * Pure functional Illustrator-class **Break Apart / Expand / Release Compound Path** transform.
 *
 * Returns `{ nextDoc, createdIds, removedIds, summary, warnings, embeddedMedia }`, ready to commit
 * atomically via `docStore.commitReplace(result.nextDoc, result.summary)` for 1-step Undo/Redo.
 */
export async function breakApartSelection(
  doc: FigSmithDocV1,
  nodeIds: readonly Id[],
  resolvers: BreakApartResolvers = {},
  options: BreakApartOptions = {},
): Promise<BreakApartResult> {
  const flatten = Boolean(options.flatten ?? options.ungroupToRoot ?? false);
  const flatEditorial = options.renderStyle === "editorial";

  const uniqueInput = [...new Set(nodeIds)];
  if (uniqueInput.length === 0) {
    return { nextDoc: doc, createdIds: [], removedIds: [], summary: "Nothing selected to break apart.", warnings: [] };
  }

  const work = cloneDoc(doc);
  const pm = parentMap(work);

  // Skip descendants whose ancestor group is also being broken apart in the same pass
  const selectedSet = new Set(uniqueInput);
  const topLevelTargets = uniqueInput.filter((id) => {
    let cur = pm.get(id)?.parent ?? null;
    while (cur) {
      if (selectedSet.has(cur) && work.nodes[cur]?.type === "group" && (work.nodes[cur] as GroupNode).panel === null) {
        return false;
      }
      cur = pm.get(cur)?.parent ?? null;
    }
    return true;
  });

  const createdIds: Id[] = [];
  const removedIds: Id[] = [];
  const warnings: string[] = [];
  const embeddedMedia: Record<Id, EmbeddedMediaRecord> = {};
  let transformedCount = 0;

  const allocId = (prefix: string): Id => {
    const id = uniqueId(work, prefix);
    work.nodes[id] = null as unknown as SceneNode;
    return id;
  };

  for (const id of topLevelTargets) {
    const node = work.nodes[id];
    if (!node) continue;
    const meta = pm.get(id);
    if (!meta) continue;

    if (node.locked || isLayerLocked(work, id, pm)) {
      warnings.push(`Skipped locked object “${node.name}”.`);
      continue;
    }

    switch (node.type) {
      case "icon": {
        if (isProtectedVerbatimIcon(work, node)) {
          warnings.push(`Skipped “${node.name}”: protected under verbatim license rules.`);
          continue;
        }
        const rawSvg = resolvers.resolveIconSvg ? await resolvers.resolveIconSvg(node.iconId) : null;
        if (!rawSvg) {
          warnings.push(`Could not resolve SVG source for icon “${node.name}” (${node.iconId}).`);
          continue;
        }
        let svgText = rawSvg;
        if (node.style === "studio") {
          svgText = recolorSvg(svgText, recolorSpec(work.theme, node.overrides));
        } else if (node.tintHex && node.tintAmount && node.tintAmount > 0) {
          svgText = tintSvg(svgText, node.tintHex, node.tintAmount);
        }

        const credit = work.attribution[node.iconId];
        const targetW = node.widthMm;
        const targetH = iconHeight(node.widthMm, credit);
        const credits = mergeCredits(work, node.creditIds, [node.iconId]);
        const lb = { x: 0, y: 0, w: targetW, h: targetH };
        const flipM = localFlipMatrix(lb, node.flipX, node.flipY);
        const localToParent = flatten ? mul(poseMatrix(node), flipM) : flipM;

        const { nodes: leafNodes, warnings: parseWarnings } = decomposeSvgIntoLeafNodes(
          svgText,
          targetW,
          targetH,
          localToParent,
          flatten ? node.opacity : 1,
          credits,
          allocId,
        );
        warnings.push(...parseWarnings);
        if (leafNodes.length === 0) {
          warnings.push(`Icon “${node.name}” SVG produced no editable vector elements.`);
          continue;
        }

        for (const ln of leafNodes) work.nodes[ln.id] = ln;
        let replacementIds: Id[];
        let wrapperId: Id | null = null;
        if (flatten) {
          replacementIds = leafNodes.map((n) => n.id);
        } else {
          const gid = allocId("group");
          const wrapper: GroupNode = {
            id: gid,
            name: sanitizeName(`${node.name} (Expanded)`, gid),
            visible: node.visible,
            locked: false,
            opacity: safeOpacity(node.opacity),
            creditIds: credits,
            originMm: [safeMm3(node.originMm[0]), safeMm3(node.originMm[1])],
            rotationDeg: normalizeDeg(node.rotationDeg),
            scale: safeScale(node.scale),
            ...(node.shadow ? { shadow: true } : {}),
            type: "group",
            children: leafNodes.map((n) => n.id),
            panel: null,
          };
          work.nodes[gid] = wrapper;
          replacementIds = [gid];
          wrapperId = gid;
        }

        replaceInParent(work, node.id, replacementIds, meta.parent, meta.layer);
        delete work.nodes[node.id];
        removedIds.push(node.id);
        handleDependentNodesOnReplace(work, node.id, wrapperId, removedIds, warnings);
        createdIds.push(...replacementIds);
        transformedCount += 1;
        break;
      }

      case "parametric_membrane":
      case "parametric_dna":
      case "microplate":
      case "labware":
      case "data_plot": {
        const credits = mergeCredits(work, node.creditIds);
        const lb = localBox(work, node);
        const flipM = localFlipMatrix(lb, node.flipX, node.flipY);
        const localToParent = flatten ? mul(poseMatrix(node), flipM) : flipM;
        const customSvg = resolvers.renderPrimitiveSvg?.(node) ?? null;

        let leafNodes: SceneNode[];
        if (customSvg) {
          const offsetMat = mul(localToParent, [1, 0, 0, 1, lb.x, lb.y]);
          const res = decomposeSvgIntoLeafNodes(
            customSvg,
            Math.max(0.1, lb.w),
            Math.max(0.1, lb.h),
            offsetMat,
            flatten ? node.opacity : 1,
            credits,
            allocId,
          );
          leafNodes = res.nodes;
          warnings.push(...res.warnings);
        } else if (node.type === "parametric_membrane") {
          leafNodes = expandMembraneToNodes(
            node,
            work.theme,
            localToParent,
            flatten ? node.opacity : 1,
            credits,
            allocId,
            flatEditorial,
          );
        } else if (node.type === "parametric_dna") {
          leafNodes = expandDnaToNodes(
            node,
            work.theme,
            localToParent,
            flatten ? node.opacity : 1,
            credits,
            allocId,
            flatEditorial,
          );
        } else if (node.type === "microplate") {
          leafNodes = expandPlateToNodes(
            node,
            work.theme,
            localToParent,
            flatten ? node.opacity : 1,
            credits,
            allocId,
            flatEditorial,
          );
        } else if (node.type === "data_plot") {
          const plotOps = buildDataPlotOps(node, work.theme);
          leafNodes = buildNodesFromLocalOps(
            plotOps,
            localToParent,
            flatten ? node.opacity : 1,
            credits,
            allocId,
            {
              prefix: node.title || "Plot",
              includeClipPaths: true,
              nameForPath: (p, i) => (p.role ? `${p.role.replace(/_/g, " ")} ${i}` : `Plot Element ${i}`),
            },
          );
        } else {
          leafNodes = expandLabwareToNodes(
            node,
            work.theme,
            localToParent,
            flatten ? node.opacity : 1,
            credits,
            allocId,
          );
        }

        if (leafNodes.length === 0) {
          warnings.push(`Primitive “${node.name}” produced no editable paths.`);
          continue;
        }
        for (const ln of leafNodes) work.nodes[ln.id] = ln;

        let replacementIds: Id[];
        let wrapperId: Id | null = null;
        if (flatten) {
          replacementIds = leafNodes.map((n) => n.id);
        } else {
          const gid = allocId("group");
          const wrapper: GroupNode = {
            id: gid,
            name: sanitizeName(`${node.name} (Expanded)`, gid),
            visible: node.visible,
            locked: false,
            opacity: safeOpacity(node.opacity),
            creditIds: credits,
            originMm: [safeMm3(node.originMm[0]), safeMm3(node.originMm[1])],
            rotationDeg: normalizeDeg(node.rotationDeg),
            scale: safeScale(node.scale),
            ...(node.shadow ? { shadow: true } : {}),
            type: "group",
            children: leafNodes.map((n) => n.id),
            panel: null,
          };
          work.nodes[gid] = wrapper;
          replacementIds = [gid];
          wrapperId = gid;
        }

        replaceInParent(work, node.id, replacementIds, meta.parent, meta.layer);
        delete work.nodes[node.id];
        if (node.type === "microplate" && node.sourceId) {
          delete work.provenance[node.sourceId];
          if (node.sourceId !== node.id) delete work.provenance[node.id];
        }
        removedIds.push(node.id);
        handleDependentNodesOnReplace(work, node.id, wrapperId, removedIds, warnings);
        createdIds.push(...replacementIds);
        transformedCount += 1;
        break;
      }

      case "vector_path": {
        const subpaths = extractCompoundSubpaths(node.anchors, node.closed);
        if (subpaths.length <= 1) {
          warnings.push(`“${node.name}” has only one subpath (not a compound path).`);
          continue;
        }
        const credits = mergeCredits(work, node.creditIds);
        const lb = localBox(work, node);
        const m = mul(poseMatrix(node), localFlipMatrix(lb, node.flipX, node.flipY));
        const scaleAvg = matAvgScale(m);
        const newIds: Id[] = [];

        for (let si = 0; si < subpaths.length; si++) {
          const sp = subpaths[si];
          const norm = transformAndNormalizeAnchors(sp.anchors, m);
          if (!norm || norm.anchors.length === 0) continue;
          const pid = allocId("path");
          const piece: VectorPathNode = {
            id: pid,
            name: sanitizeName(`${node.name} ${si + 1}`, pid),
            visible: node.visible,
            locked: false,
            opacity: safeOpacity(node.opacity),
            creditIds: credits,
            originMm: norm.originMm,
            rotationDeg: 0,
            scale: 1,
            ...(node.shadow ? { shadow: true } : {}),
            type: "vector_path",
            anchors: norm.anchors,
            closed: sp.closed,
            fill: node.fill,
            stroke: node.stroke,
            strokePt: safeStrokePt(node.strokePt * scaleAvg),
          };
          const dash = normalizeDash(node.dash?.map((d) => d * scaleAvg));
          if (dash) piece.dash = dash;
          if (node.lineCap) piece.lineCap = node.lineCap;
          if (node.lineJoin) piece.lineJoin = node.lineJoin;
          if (node.markerStart) piece.markerStart = node.markerStart;
          if (node.markerEnd) piece.markerEnd = node.markerEnd;
          work.nodes[pid] = piece;
          newIds.push(pid);
        }

        if (newIds.length === 0) continue;
        replaceInParent(work, node.id, newIds, meta.parent, meta.layer);
        delete work.nodes[node.id];
        removedIds.push(node.id);
        handleDependentNodesOnReplace(work, node.id, null, removedIds, warnings);
        createdIds.push(...newIds);
        transformedCount += 1;
        break;
      }

      case "shape": {
        const geom = shapeToPathGeometry(node);
        const credits = mergeCredits(work, node.creditIds);
        const fill = node.kind === "line" || node.kind === "bracket" ? null : node.fill;
        const pid = allocId("path");
        const pathNode: VectorPathNode = {
          id: pid,
          name: sanitizeName(`${node.name} (Path)`, pid),
          visible: node.visible,
          locked: false,
          opacity: safeOpacity(node.opacity),
          creditIds: credits,
          originMm: [safeMm3(node.originMm[0]), safeMm3(node.originMm[1])],
          rotationDeg: normalizeDeg(node.rotationDeg),
          scale: safeScale(node.scale),
          ...(node.flipX ? { flipX: true } : {}),
          ...(node.flipY ? { flipY: true } : {}),
          ...(node.shadow ? { shadow: true } : {}),
          type: "vector_path",
          anchors: geom.anchors.map(cleanAnchor),
          closed: geom.closed,
          fill,
          stroke: node.stroke,
          strokePt: safeStrokePt(node.strokePt),
        };
        const dash = shapeDashToArray(node);
        if (dash) pathNode.dash = dash;
        work.nodes[pid] = pathNode;

        replaceInParent(work, node.id, [pid], meta.parent, meta.layer);
        delete work.nodes[node.id];
        removedIds.push(node.id);
        handleDependentNodesOnReplace(work, node.id, pid, removedIds, warnings);
        createdIds.push(pid);
        transformedCount += 1;
        break;
      }

      case "group": {
        if (node.panel !== null) {
          warnings.push(`Skipped panel frame “${node.panel.letter}”: panel frames cannot be broken apart.`);
          continue;
        }
        if (ungroupNodeInWork(work, node, meta, createdIds, removedIds, warnings)) {
          transformedCount += 1;
        }
        break;
      }

      case "linked_panel": {
        const resolved = resolvers.resolveLinkedSource ? await resolvers.resolveLinkedSource(node) : null;
        if (resolved?.kind === "svg" && resolved.svgText) {
          const credits = mergeCredits(work, node.creditIds);
          const lb = { x: 0, y: 0, w: node.widthMm, h: node.heightMm };
          const flipM = localFlipMatrix(lb, node.flipX, node.flipY);
          const localToParent = flatten ? mul(poseMatrix(node), flipM) : flipM;
          const { nodes: leafNodes, warnings: parseWarnings } = decomposeSvgIntoLeafNodes(
            resolved.svgText,
            node.widthMm,
            node.heightMm,
            localToParent,
            flatten ? node.opacity : 1,
            credits,
            allocId,
          );
          warnings.push(...parseWarnings);
          if (leafNodes.length === 0) {
            warnings.push(`Linked SVG “${node.name}” contained no drawable vector elements.`);
            continue;
          }
          for (const ln of leafNodes) work.nodes[ln.id] = ln;
          let replacementIds: Id[];
          let wrapperId: Id | null = null;
          if (flatten) {
            replacementIds = leafNodes.map((n) => n.id);
          } else {
            const gid = allocId("group");
            const wrapper: GroupNode = {
              id: gid,
              name: sanitizeName(`${node.name} (Embedded Vectors)`, gid),
              visible: node.visible,
              locked: false,
              opacity: safeOpacity(node.opacity),
              creditIds: credits,
              originMm: [safeMm3(node.originMm[0]), safeMm3(node.originMm[1])],
              rotationDeg: normalizeDeg(node.rotationDeg),
              scale: safeScale(node.scale),
              ...(node.shadow ? { shadow: true } : {}),
              type: "group",
              children: leafNodes.map((n) => n.id),
              panel: null,
            };
            work.nodes[gid] = wrapper;
            replacementIds = [gid];
            wrapperId = gid;
          }
          replaceInParent(work, node.id, replacementIds, meta.parent, meta.layer);
          delete work.nodes[node.id];
          delete work.provenance[node.sourceId];
          if (node.sourceId !== node.id) delete work.provenance[node.id];
          removedIds.push(node.id);
          handleDependentNodesOnReplace(work, node.id, wrapperId, removedIds, warnings);
          createdIds.push(...replacementIds);
          transformedCount += 1;
        } else {
          const ok = await embedSingleLinkedPanelRaster(work, node, resolved, resolvers, warnings, embeddedMedia);
          if (ok) {
            createdIds.push(node.id);
            transformedCount += 1;
          }
        }
        break;
      }

      case "parametric_protein":
        warnings.push(`“${node.name}” (parametric_protein) cannot be broken apart.`);
        break;

      default:
        warnings.push(`“${node.name}” (${node.type}) cannot be broken apart.`);
        break;
    }
  }

  for (const [k, v] of Object.entries(work.nodes)) {
    if (!v) delete work.nodes[k];
  }
  finalizeAttributionLedger(work);

  const summary =
    transformedCount === 0
      ? "No objects were broken apart."
      : transformedCount === 1
        ? `Broke apart 1 object into ${createdIds.length} editable node${createdIds.length === 1 ? "" : "s"}`
        : `Broke apart ${transformedCount} objects into ${createdIds.length} editable nodes`;

  return {
    nextDoc: transformedCount > 0 ? work : doc,
    createdIds,
    removedIds,
    summary,
    warnings,
    embeddedMedia: Object.keys(embeddedMedia).length > 0 ? embeddedMedia : undefined,
  };
}
