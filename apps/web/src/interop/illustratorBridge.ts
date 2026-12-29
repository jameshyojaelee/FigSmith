// Bidirectional Adobe Illustrator / Inkscape / Affinity / Artcraft <-> FigSmith interop bridge.
//
// 1. FigSmith -> Illustrator:
//    - Emits exact 72-dpi PostScript-pt SVGs (`width="{W}mm" height="{H}mm" viewBox="0 0 {W*72/25.4} {H*72/25.4}"`)
//      matching `crates/figsmith-export/src/illustrator.rs` to < 0.001 mm so Adobe Illustrator
//      opens/pastes figures at 100.00% exact physical millimeter scale.
//    - Preserves named `<g id="Layer_..." data-name="...">` layers, optional Inkscape layer attrs,
//      live editable `<text font-family="Arimo, Arial, Helvetica, sans-serif">`, and
//      `<metadata id="figsmith-roundtrip" data-format="figsmith.v1">` JSON.
//    - Copies both `image/svg+xml` and `text/plain` to the clipboard with graceful fallbacks.
//
// 2. Illustrator -> FigSmith:
//    - Pure-TypeScript XML + CSS cascade parser (runs identically in browser, Web Worker, and Node).
//    - Expands Adobe Illustrator `.st0`/`.st1` `<style>` class rules onto elements so SVGs never
//      turn solid black on import.
//    - Auto-detects Illustrator 72 DPI vs Inkscape/Figma 96 DPI vs explicit physical `mm`/`pt`/`in`.
//    - Converts `<g>`, `<path>`, `<rect>`, `<circle>`, `<ellipse>`, `<line>`, `<polyline>`,
//      `<polygon>`, and `<text>` into native editable FigSmith nodes (`vector_path`, `shape`,
//      `text`, `group`) in exact `mm` coordinates, recovering `<metadata id="figsmith-roundtrip">`.
//
// 3. Modern Adobe `.ai` Binary Extractor:
//    - Inspects `%PDF-` header, extracts `/MediaBox` physical mm dimensions, decompresses
//      uncompressed & `/FlateDecode` vector streams (`m/l/c/v/y/re/h/f/S/B/rg/RG/g/G/k/K/w/cm/q/Q`),
//      and returns actionable diagnostics for legacy non-PDF PostScript `.ai` files.

import type {
  Credit,
  FigSmithDocV1,
  FillGradient,
  GradientStop,
  GroupNode,
  Id,
  Layer,
  Paint,
  Preset,
  Run,
  ShapeNode,
  StrokeDash,
  TextNode,
  Theme,
} from "../scene/types";

// ============================================================================
// Constants & Physical Unit Conversions (exact mirror of Rust illustrator.rs)
// ============================================================================

export const ILLUSTRATOR_DPI = 72;
export const INKSCAPE_CSS_DPI = 96;
export const MM_PER_INCH = 25.4;
export const MM_TO_PT = ILLUSTRATOR_DPI / MM_PER_INCH;
export const PT_TO_MM = MM_PER_INCH / ILLUSTRATOR_DPI;
export const ILLUSTRATOR_FONT_STACK = "Arimo, Arial, Helvetica, sans-serif";
export const ROUNDTRIP_METADATA_ID = "figsmith-roundtrip";
export const ROUNDTRIP_DATA_FORMAT = "figsmith.v1";

// Security & DoS guardrails
export const MAX_AI_INPUT_BYTES = 64 * 1024 * 1024; // 64 MiB raw .ai input cap
export const MAX_FLATE_STREAM_BYTES = 32 * 1024 * 1024; // 32 MiB per FlateDecode stream
export const MAX_TOTAL_DECOMPRESSED_BYTES = 64 * 1024 * 1024; // 64 MiB total across all streams
export const MAX_PDF_TOKENS = 1_000_000;
export const MAX_XML_DEPTH = 64;
const MAX_CSS_VAR_EXPANDED_BYTES = 8 * 1024 * 1024;
const MAX_CSS_TOKEN_VALUE_LEN = 4096;
const MAX_CSS_TOKEN_COUNT = 2048;
const MAX_ARTBOARD_MM = 50_000;

/** Convert millimetres to exact Adobe Illustrator 72-dpi PostScript points. */
export function mmToIllustratorPt(mm: number): number {
  return mm * MM_TO_PT;
}

/** Convert Adobe Illustrator 72-dpi PostScript points to exact millimetres. */
export function illustratorPtToMm(pt: number): number {
  return pt * PT_TO_MM;
}

// ============================================================================
// Shared Vector Path AST (PRO_EXPANSION_CONTRACT.md §2) & Interop Types
// ============================================================================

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
  fillGradient?: FillGradient;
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

export interface ImportedBrushNode extends ShapeNode {
  cornerRadiusMm?: number;
  dash?: number[];
  sides?: number;
  innerRadiusRatio?: number;
}

export type ImportedSceneNode = VectorPathNodeSpec | ImportedBrushNode | TextNode | GroupNode;

export interface IllustratorSvgBuildOptions {
  widthMm?: number;
  heightMm?: number;
  title?: string;
  journalPreset?: Preset | string;
  preserveEditableText?: boolean;
  includeInkscapeLayerAttrs?: boolean;
  embedRoundtripMetadata?: boolean;
  extraRoundtripData?: Record<string, unknown>;
}

export interface FigSmithRoundtripMetadata {
  format: "figsmith.v1";
  schemaVersion: string;
  documentId: string;
  title: string;
  journalPreset: string;
  artboard: {
    widthMm: number;
    heightMm: number;
    backgroundHex?: string;
  };
  attribution: Record<string, Credit>;
  theme?: Theme;
  extra?: Record<string, unknown>;
}

export interface CopyForIllustratorResult {
  ok: boolean;
  svg: string;
  method: "clipboard-item-dual" | "clipboard-item-svg" | "clipboard-text" | "execCommand" | "unavailable";
  formatsWritten: string[];
  error?: string;
}

export interface TargetArtboardMm {
  widthMm: number;
  heightMm: number;
  /** Default "preserve" keeps exact physical mm dimensions; "fit" uniformly scales inside targetArtboardMm. */
  fitMode?: "preserve" | "fit";
}

export type DetectedSourceApp = "illustrator" | "inkscape" | "figma" | "affinity" | "figsmith" | "unknown";

export interface ParsedIllustratorSvgResult {
  nodes: Record<Id, ImportedSceneNode>;
  rootIds: Id[];
  layers: Layer[];
  sourceDimensionsMm: { widthMm: number; heightMm: number };
  detectedDpi: 72 | 96 | null;
  detectedSourceApp: DetectedSourceApp;
  roundtripMetadata: FigSmithRoundtripMetadata | null;
  warnings: string[];
  droppedElements?: number;
}

export interface AdobeAiExtractionResult {
  ok: boolean;
  format: "pdf-compatible-ai" | "legacy-postscript-ai" | "pdf-without-content" | "unknown";
  isPdfCompatible: boolean;
  pdfVersion: string | null;
  mediaBoxPt: [number, number, number, number] | null;
  mediaBoxMm: { widthMm: number; heightMm: number } | null;
  nodes: VectorPathNodeSpec[];
  streamsParsed: number;
  flateStreamsDecompressed: number;
  warnings: string[];
  error?: string;
}

// ============================================================================
// Formatting, Escaping, Color & Matrix Helpers
// ============================================================================

function fmtNum(v: number, decimals = 4): string {
  if (!Number.isFinite(v)) return "0";
  const s = v.toFixed(decimals);
  if (!s.includes(".")) return s;
  const trimmed = s.replace(/\.?0+$/, "");
  return trimmed === "-0" || trimmed === "" ? "0" : trimmed;
}

function roundMm(v: number): number {
  if (!Number.isFinite(v)) return 0;
  const r = Math.round(v * 1000) / 1000;
  return Object.is(r, -0) ? 0 : r;
}

function xmlEscape(s: string): string {
  return s
    .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/g, "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function xmlUnescape(s: string): string {
  return s.replace(/&(#x[0-9a-fA-F]+|#[0-9]+|amp|lt|gt|quot|apos);/g, (_m, ent: string) => {
    switch (ent) {
      case "amp":
        return "&";
      case "lt":
        return "<";
      case "gt":
        return ">";
      case "quot":
        return '"';
      case "apos":
        return "'";
      default:
        if (ent.startsWith("#x") || ent.startsWith("#X")) {
          const cp = parseInt(ent.slice(2), 16);
          return Number.isFinite(cp) ? String.fromCodePoint(cp) : "";
        }
        if (ent.startsWith("#")) {
          const cp = parseInt(ent.slice(1), 10);
          return Number.isFinite(cp) ? String.fromCodePoint(cp) : "";
        }
        return `&${ent};`;
    }
  });
}

const DEFAULT_CSS_TOKENS: Record<string, string> = {
  well: "#F8F6F1",
  panel: "#FFFFFF",
  lift: "#EFECE5",
  text: "#1A1917",
  sub: "#4B4843",
  muted: "#706B63",
  accent: "#C85A3A",
  "secondary-accent": "#3E6B8E",
  green: "#2D7A5F",
  ink: "#1A1917",
  stroke: "#1A1917",
};

const NAMED_COLORS: Record<string, string> = {
  black: "#000000",
  white: "#FFFFFF",
  red: "#FF0000",
  green: "#008000",
  blue: "#0000FF",
  yellow: "#FFFF00",
  cyan: "#00FFFF",
  magenta: "#FF00FF",
  gray: "#808080",
  grey: "#808080",
  silver: "#C0C0C0",
  maroon: "#800000",
  olive: "#808000",
  lime: "#00FF00",
  aqua: "#00FFFF",
  teal: "#008080",
  navy: "#000080",
  fuchsia: "#FF00FF",
  purple: "#800080",
  orange: "#FFA500",
  pink: "#FFC0CB",
  brown: "#A52A2A",
  crimson: "#DC143C",
  coral: "#FF7F50",
  gold: "#FFD700",
  indigo: "#4B0082",
  ivory: "#FFFFF0",
  khaki: "#F0E68C",
  lavender: "#E6E6FA",
  salmon: "#FA8072",
  sienna: "#A0522D",
  skyblue: "#87CEEB",
  slateblue: "#6A5ACD",
  slategray: "#708090",
  slategrey: "#708090",
  steelblue: "#4682B4",
  tan: "#D2B48C",
  tomato: "#FF6347",
  turquoise: "#40E0D0",
  violet: "#EE82EE",
  wheat: "#F5DEB3",
  darkgray: "#A9A9A9",
  darkgrey: "#A9A9A9",
  lightgray: "#D3D3D3",
  lightgrey: "#D3D3D3",
  darkblue: "#00008B",
  darkgreen: "#006400",
  darkred: "#8B0000",
  lightblue: "#ADD8E6",
  lightgreen: "#90EE90",
};

function clampByte(n: number): number {
  return Math.max(0, Math.min(255, Math.round(n)));
}

function rgbToHex(r: number, g: number, b: number): string {
  const hex = (v: number) => clampByte(v).toString(16).padStart(2, "0").toUpperCase();
  return `#${hex(r)}${hex(g)}${hex(b)}`;
}

function normalizeColor(raw: string | undefined | null, currentColor = "#1A1917"): string | null {
  if (!raw) return null;
  const s = raw.trim();
  if (!s) return null;
  const lower = s.toLowerCase();
  if (lower === "none" || lower === "transparent") return null;
  if (lower === "currentcolor") return currentColor;
  if (lower.startsWith("url(")) {
    // Preserve paint server reference as null fallback or let callers inspect; for solid fields return fallback color
    return "#94A3B8";
  }
  if (s.startsWith("#")) {
    const hex = s.slice(1);
    if (/^[0-9a-fA-F]{3}$/.test(hex)) {
      return `#${hex[0]}${hex[0]}${hex[1]}${hex[1]}${hex[2]}${hex[2]}`.toUpperCase();
    }
    if (/^[0-9a-fA-F]{4}$/.test(hex)) {
      return `#${hex[0]}${hex[0]}${hex[1]}${hex[1]}${hex[2]}${hex[2]}`.toUpperCase();
    }
    if (/^[0-9a-fA-F]{6}$/.test(hex)) {
      return `#${hex}`.toUpperCase();
    }
    if (/^[0-9a-fA-F]{8}$/.test(hex)) {
      return `#${hex.slice(0, 6)}`.toUpperCase();
    }
  }
  const rgbMatch = /^rgba?\(\s*([0-9.]+%?)(?:\s*,\s*|\s+)([0-9.]+%?)(?:\s*,\s*|\s+)([0-9.]+%?)(?:\s*[,/]\s*([0-9.]+%?))?\s*\)$/i.exec(s);
  if (rgbMatch) {
    const parseCh = (ch: string) => (ch.endsWith("%") ? (parseFloat(ch) / 100) * 255 : parseFloat(ch));
    const alpha = rgbMatch[4] !== undefined ? (rgbMatch[4].endsWith("%") ? parseFloat(rgbMatch[4]) / 100 : parseFloat(rgbMatch[4])) : 1;
    if (alpha <= 0) return null;
    return rgbToHex(parseCh(rgbMatch[1]), parseCh(rgbMatch[2]), parseCh(rgbMatch[3]));
  }
  if (lower in NAMED_COLORS) {
    return NAMED_COLORS[lower];
  }
  return s;
}

// 2D affine matrix [a, b, c, d, e, f]:
// x' = a*x + c*y + e
// y' = b*x + d*y + f
type Mat2D = [number, number, number, number, number, number];
const IDENTITY: Mat2D = [1, 0, 0, 1, 0, 0];

function mulMat(m1: Mat2D, m2: Mat2D): Mat2D {
  return [
    m1[0] * m2[0] + m1[2] * m2[1],
    m1[1] * m2[0] + m1[3] * m2[1],
    m1[0] * m2[2] + m1[2] * m2[3],
    m1[1] * m2[2] + m1[3] * m2[3],
    m1[0] * m2[4] + m1[2] * m2[5] + m1[4],
    m1[1] * m2[4] + m1[3] * m2[5] + m1[5],
  ];
}

function applyMat(m: Mat2D, x: number, y: number): [number, number] {
  return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];
}

function matScaleApprox(m: Mat2D): number {
  const sx = Math.hypot(m[0], m[1]);
  const sy = Math.hypot(m[2], m[3]);
  return (sx + sy) / 2;
}

function isAxisAligned(m: Mat2D): boolean {
  return Math.abs(m[1]) < 1e-6 && Math.abs(m[2]) < 1e-6 && m[0] > 0 && m[3] > 0;
}

function parseTransformAttr(raw: string | undefined): Mat2D {
  if (!raw || !raw.trim()) return IDENTITY;
  let cur: Mat2D = IDENTITY;
  const re = /([a-zA-Z]+)\s*\(([^)]*)\)/g;
  let match: RegExpExecArray | null;
  while ((match = re.exec(raw)) !== null) {
    const fn = match[1].toLowerCase();
    const nums = (match[2].match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/g) ?? []).map(Number);
    let next: Mat2D = IDENTITY;
    switch (fn) {
      case "matrix":
        if (nums.length >= 6) next = [nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]];
        break;
      case "translate":
        if (nums.length >= 1) next = [1, 0, 0, 1, nums[0], nums[1] ?? 0];
        break;
      case "scale":
        if (nums.length >= 1) next = [nums[0], 0, 0, nums[1] ?? nums[0], 0, 0];
        break;
      case "rotate":
        if (nums.length >= 1) {
          const rad = (nums[0] * Math.PI) / 180;
          const cos = Math.cos(rad);
          const sin = Math.sin(rad);
          if (nums.length >= 3) {
            const cx = nums[1];
            const cy = nums[2];
            next = mulMat(mulMat([1, 0, 0, 1, cx, cy], [cos, sin, -sin, cos, 0, 0]), [1, 0, 0, 1, -cx, -cy]);
          } else {
            next = [cos, sin, -sin, cos, 0, 0];
          }
        }
        break;
      case "skewx":
        if (nums.length >= 1) next = [1, 0, Math.tan((nums[0] * Math.PI) / 180), 1, 0, 0];
        break;
      case "skewy":
        if (nums.length >= 1) next = [1, Math.tan((nums[0] * Math.PI) / 180), 0, 1, 0, 0];
        break;
    }
    cur = mulMat(cur, next);
  }
  return cur;
}

// ============================================================================
// Pure-TypeScript Lightweight XML / SVG AST Parser (Browser + Worker + Node)
// ============================================================================

interface XmlElement {
  kind: "element";
  tag: string; // local tag name (lowercased for SVG matching)
  rawTag: string; // original case (e.g. linearGradient, clipPath)
  attrs: Record<string, string>;
  children: XmlChild[];
}

interface XmlText {
  kind: "text";
  text: string;
}

type XmlChild = XmlElement | XmlText;

const BLOCKED_TAGS = new Set([
  "script",
  "foreignobject",
  "animate",
  "set",
  "animatetransform",
  "animatemotion",
  "animatecolor",
  "handler",
  "iframe",
  "object",
  "embed",
  "applet",
]);

function escapeRegExp(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function isEventHandlerAttr(key: string): boolean {
  const lk = key.toLowerCase();
  const local = lk.includes(":") ? lk.slice(lk.lastIndexOf(":") + 1) : lk;
  return /^on[a-z]/i.test(lk) || /^on[a-z]/i.test(local);
}

function isUrlAttr(key: string): boolean {
  const lk = key.toLowerCase();
  const local = lk.includes(":") ? lk.slice(lk.lastIndexOf(":") + 1) : lk;
  return local === "href" || local === "src" || local === "action" || local === "formaction";
}

function isSafeSvgUrl(rawVal: string): boolean {
  const compact = rawVal.replace(/[\x00-\x20]+/g, "").trim();
  if (!compact) return false;
  if (compact.startsWith("#")) {
    return !/[<>]/.test(rawVal);
  }
  return /^data:image\/(?:png|jpeg)(?:;charset=[^;,]+)?;base64,[A-Za-z0-9+/=]+$/i.test(compact);
}

function hasUnsafeCssUrl(val: string): boolean {
  const compact = val.replace(/[\x00-\x20]+/g, "").toLowerCase();
  if (compact.includes("javascript:") || compact.includes("vbscript:") || compact.includes("data:text/html")) {
    return true;
  }
  const urlRe = /url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)/gi;
  let m: RegExpExecArray | null;
  while ((m = urlRe.exec(val)) !== null) {
    const target = (m[1] ?? m[2] ?? m[3] ?? "").trim();
    if (!target.startsWith("#")) return true;
  }
  return false;
}

function skipBlockedTagSubtree(src: string, startPos: number, localTag: string): number {
  const len = src.length;
  const tagRe = new RegExp(`<(\\/?)(?:[A-Za-z_][\\w.-]*:)?${escapeRegExp(localTag)}(?=[\\s/>])`, "gi");
  tagRe.lastIndex = startPos;
  let depth = 1;
  let m: RegExpExecArray | null;
  while ((m = tagRe.exec(src)) !== null) {
    const isClose = m[1] === "/";
    // Scan to closing '>' respecting quotes
    let cursor = tagRe.lastIndex;
    let inQuote: string | null = null;
    while (cursor < len) {
      const ch = src[cursor];
      if (inQuote) {
        if (ch === inQuote) inQuote = null;
      } else {
        if (ch === '"' || ch === "'") inQuote = ch;
        else if (ch === ">") break;
      }
      cursor++;
    }
    if (cursor >= len) return len;
    if (isClose) {
      depth--;
      if (depth === 0) return cursor + 1;
    } else {
      const tagInner = src.slice(m.index + 1, cursor).trim();
      if (!tagInner.endsWith("/")) {
        depth++;
      }
    }
    tagRe.lastIndex = cursor + 1;
  }
  return len;
}

function parseXmlDocument(raw: string): { root: XmlElement; comments: string[] } {
  const comments: string[] = [];
  let src = raw.replace(/^\uFEFF/, "");

  // Collect comments before stripping so generator metadata (e.g. Adobe Illustrator) is detectable
  src = src.replace(/<!--([\s\S]*?)-->/g, (_m, body: string) => {
    comments.push(body);
    return "";
  });

  // Strip XML declarations, processing instructions, and DOCTYPE/ENTITY declarations
  src = src.replace(/<\?[\s\S]*?\?>/g, "");
  src = src.replace(/<!DOCTYPE\b[^>]*\[[\s\S]*?\]\s*>/gi, "");
  src = src.replace(/<!DOCTYPE\b[^>]*>/gi, "");
  src = src.replace(/<!ENTITY\b[^>]*>/gi, "");

  const stack: XmlElement[] = [];
  let ignoredDepth = 0;
  let root: XmlElement | null = null;
  let pos = 0;
  const len = src.length;

  const appendText = (text: string) => {
    if (!text || ignoredDepth > 0 || stack.length === 0) return;
    stack[stack.length - 1].children.push({ kind: "text", text });
  };

  while (pos < len) {
    const lt = src.indexOf("<", pos);
    if (lt < 0) {
      appendText(xmlUnescape(src.slice(pos)));
      break;
    }
    if (lt > pos) {
      appendText(xmlUnescape(src.slice(pos, lt)));
    }

    // CDATA section (common inside Adobe Illustrator <style><![CDATA[...]]></style>)
    if (src.startsWith("<![CDATA[", lt)) {
      const end = src.indexOf("]]>", lt + 9);
      if (end < 0) {
        appendText(src.slice(lt + 9));
        break;
      }
      appendText(src.slice(lt + 9, end));
      pos = end + 3;
      continue;
    }

    // Closing tag
    if (src[lt + 1] === "/") {
      const gt = src.indexOf(">", lt + 2);
      if (gt < 0) break;
      if (ignoredDepth > 0) {
        ignoredDepth--;
        pos = gt + 1;
        continue;
      }
      const closeName = src.slice(lt + 2, gt).trim().toLowerCase();
      const localClose = closeName.includes(":") ? closeName.split(":").pop()! : closeName;
      for (let i = stack.length - 1; i >= 0; i--) {
        if (stack[i].tag === localClose) {
          stack.length = i;
          break;
        }
      }
      pos = gt + 1;
      continue;
    }

    // Opening tag (handle quotes containing '>')
    let cursor = lt + 1;
    let inQuote: string | null = null;
    while (cursor < len) {
      const ch = src[cursor];
      if (inQuote) {
        if (ch === inQuote) inQuote = null;
      } else {
        if (ch === '"' || ch === "'") inQuote = ch;
        else if (ch === ">") break;
      }
      cursor++;
    }
    if (cursor >= len) break;

    let inner = src.slice(lt + 1, cursor).trim();
    const selfClosing = inner.endsWith("/");
    if (selfClosing) inner = inner.slice(0, -1).trim();

    if (ignoredDepth > 0) {
      if (!selfClosing) ignoredDepth++;
      pos = cursor + 1;
      continue;
    }

    const nameMatch = /^([A-Za-z_][\w:.-]*)/.exec(inner);
    if (!nameMatch) {
      pos = cursor + 1;
      continue;
    }
    const rawTag = nameMatch[1];
    const localTag = (rawTag.includes(":") ? rawTag.split(":").pop()! : rawTag).toLowerCase();
    const attrStr = inner.slice(rawTag.length);

    // Skip dangerous tags and their subtrees completely (with escaped regex & nested-tag depth tracking)
    if (BLOCKED_TAGS.has(localTag)) {
      pos = selfClosing ? cursor + 1 : skipBlockedTagSubtree(src, cursor + 1, localTag);
      continue;
    }

    // Enforce XML recursion depth cap (depth > 64 skipped safely without stack overflow)
    if (stack.length > MAX_XML_DEPTH) {
      if (!selfClosing) ignoredDepth = 1;
      pos = cursor + 1;
      continue;
    }

    const attrs: Record<string, string> = {};
    const attrRe = /([A-Za-z_:][\w:.-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/g;
    let am: RegExpExecArray | null;
    while ((am = attrRe.exec(attrStr)) !== null) {
      const key = am[1];
      if (isEventHandlerAttr(key)) continue; // strip inline JS event handlers case-insensitively
      const val = xmlUnescape(am[2] ?? am[3] ?? am[4] ?? "");
      if (isUrlAttr(key) && !isSafeSvgUrl(val)) continue; // allow only #fragment or data:image/(png|jpeg)
      attrs[key] = val;
    }

    const el: XmlElement = {
      kind: "element",
      tag: localTag,
      rawTag,
      attrs,
      children: [],
    };

    if (stack.length > 0) {
      stack[stack.length - 1].children.push(el);
    } else if (!root && localTag === "svg") {
      root = el;
    }

    if (!selfClosing) {
      stack.push(el);
    }
    pos = cursor + 1;
  }

  if (!root) {
    throw new Error("Invalid SVG document: missing <svg> root element.");
  }
  return { root, comments };
}

function elementTextContent(el: XmlElement, depth = 0): string {
  if (depth > MAX_XML_DEPTH) return "";
  let out = "";
  for (const child of el.children) {
    if (child.kind === "text") out += child.text;
    else out += elementTextContent(child, depth + 1);
  }
  return out;
}

// ============================================================================
// CSS Custom-Property Resolution & Stylesheet Expansion (.st0/.st1/etc.)
// ============================================================================

interface CssRule {
  selector: string;
  declarations: Array<[string, string]>;
}

function collectDeclaredCssTokensFromText(raw: string, tokens: Record<string, string>, countRef: { count: number }): void {
  const re = /(?:^|[{;"'])\s*--([A-Za-z0-9_-]+)\s*:\s*([^;}"']+)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(raw)) !== null) {
    if (countRef.count >= MAX_CSS_TOKEN_COUNT) break;
    const name = m[1].trim();
    const val = m[2].trim();
    if (!name || !val) continue;
    // Reject HTML/XML delimiters or oversized token values to prevent XML injection / DoS
    if (val.length > MAX_CSS_TOKEN_VALUE_LEN || /[<>]/.test(val)) continue;
    if (!(name in tokens)) countRef.count++;
    tokens[name] = val;
  }
}

function collectDeclaredCssTokensFromRoot(root: XmlElement): Record<string, string> {
  const tokens: Record<string, string> = { ...DEFAULT_CSS_TOKENS };
  const countRef = { count: 0 };
  const visit = (el: XmlElement, depth: number) => {
    if (depth > MAX_XML_DEPTH || countRef.count >= MAX_CSS_TOKEN_COUNT) return;
    if (el.tag === "style") {
      const css = elementTextContent(el, depth).replace(/\/\*[\s\S]*?\*\//g, "");
      collectDeclaredCssTokensFromText(css, tokens, countRef);
      return;
    }
    if (el.attrs.style) {
      collectDeclaredCssTokensFromText(el.attrs.style, tokens, countRef);
    }
    for (const c of el.children) {
      if (c.kind === "element") visit(c, depth + 1);
    }
  };
  visit(root, 0);
  return tokens;
}

function flattenCssVars(raw: string, tokens: Record<string, string>): string {
  const maxExpandedLen = Math.min(MAX_CSS_VAR_EXPANDED_BYTES, Math.max(raw.length * 4, 65_536));
  let s = raw;
  for (let pass = 0; pass < 16; pass++) {
    if (!s.includes("var(")) break;
    let out = "";
    let rest = s;
    let changed = false;
    let budgetExceeded = false;
    while (true) {
      const pos = rest.indexOf("var(");
      if (pos < 0) {
        if (out.length + rest.length > maxExpandedLen) {
          out += rest.slice(0, Math.max(0, maxExpandedLen - out.length));
          budgetExceeded = true;
        } else {
          out += rest;
        }
        break;
      }
      if (out.length + pos > maxExpandedLen) {
        out += rest.slice(0, Math.max(0, maxExpandedLen - out.length));
        budgetExceeded = true;
        break;
      }
      out += rest.slice(0, pos);
      const after = rest.slice(pos + 4);
      let depth = 1;
      let end = -1;
      for (let i = 0; i < after.length; i++) {
        if (after[i] === "(") depth++;
        else if (after[i] === ")") {
          depth--;
          if (depth === 0) {
            end = i;
            break;
          }
        }
      }
      if (end < 0) {
        const tail = "var(" + after;
        out += tail.slice(0, Math.max(0, maxExpandedLen - out.length));
        if (out.length >= maxExpandedLen) budgetExceeded = true;
        break;
      }
      const inner = after.slice(0, end);
      const comma = inner.indexOf(",");
      const name = (comma >= 0 ? inner.slice(0, comma) : inner).trim().replace(/^--/, "");
      const fallback = comma >= 0 ? inner.slice(comma + 1).trim() : undefined;
      let replacement: string;
      if (name in tokens) {
        replacement = tokens[name];
        changed = true;
      } else if (fallback !== undefined) {
        replacement = /[<>]/.test(fallback) ? "#1A1917" : fallback;
        changed = true;
      } else {
        replacement = "#1A1917";
        changed = true;
      }
      if (/[<>]/.test(replacement)) {
        replacement = "#1A1917";
      }
      if (out.length + replacement.length > maxExpandedLen) {
        out += replacement.slice(0, Math.max(0, maxExpandedLen - out.length));
        budgetExceeded = true;
        break;
      }
      out += replacement;
      rest = after.slice(end + 1);
    }
    s = out;
    if (budgetExceeded || !changed) break;
  }
  return s;
}

function parseStyleDeclarations(body: string): Array<[string, string]> {
  const decls: Array<[string, string]> = [];
  for (const part of body.split(";")) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    const colon = trimmed.indexOf(":");
    if (colon < 0) continue;
    const prop = trimmed.slice(0, colon).trim().toLowerCase();
    const val = trimmed
      .slice(colon + 1)
      .replace(/!important\s*$/i, "")
      .trim();
    if (prop && !prop.startsWith("--") && val) {
      decls.push([prop, val]);
    }
  }
  return decls;
}

function collectStyleRules(root: XmlElement): CssRule[] {
  const rules: CssRule[] = [];
  const visit = (el: XmlElement, depth: number) => {
    if (depth > MAX_XML_DEPTH) return;
    if (el.tag === "style") {
      const css = elementTextContent(el, depth).replace(/\/\*[\s\S]*?\*\//g, "");
      // Linear indexOf('{') / indexOf('}') scan (zero ReDoS backtracking)
      let pos = 0;
      const len = css.length;
      while (pos < len) {
        const open = css.indexOf("{", pos);
        if (open < 0) break;
        const close = css.indexOf("}", open + 1);
        if (close < 0) break;
        let rawSel = css.slice(pos, open);
        const body = css.slice(open + 1, close);
        pos = close + 1;
        // Skip @-rule blocks; if a preceding statement like `@charset "...";` ended with `;`, take only the selector after `;`
        const lastSemi = rawSel.lastIndexOf(";");
        if (lastSemi >= 0) rawSel = rawSel.slice(lastSemi + 1);
        if (rawSel.includes("@")) continue;
        const decls = parseStyleDeclarations(body);
        if (decls.length === 0) continue;
        for (const sel of rawSel.split(",")) {
          const clean = sel.trim();
          if (clean) rules.push({ selector: clean, declarations: decls });
        }
      }
      return;
    }
    for (const c of el.children) {
      if (c.kind === "element") visit(c, depth + 1);
    }
  };
  visit(root, 0);
  return rules;
}

function matchCssSelector(selector: string, tag: string, id: string | undefined, classes: string[]): number | null {
  const s = selector.trim();
  if (!s) return null;
  if (s === "*") return 0;
  if (s.startsWith("#")) {
    return id === s.slice(1) ? 100 : null;
  }
  if (s.startsWith(".")) {
    const req = s.slice(1).split(".").filter(Boolean);
    if (req.length > 0 && req.every((c) => classes.includes(c))) {
      return 10 * req.length;
    }
    return null;
  }
  const dotIdx = s.indexOf(".");
  if (dotIdx > 0) {
    const reqTag = s.slice(0, dotIdx).toLowerCase();
    const reqClasses = s.slice(dotIdx + 1).split(".").filter(Boolean);
    if (reqTag === tag && reqClasses.length > 0 && reqClasses.every((c) => classes.includes(c))) {
      return 1 + 10 * reqClasses.length;
    }
    return null;
  }
  if (s.toLowerCase() === tag) return 1;
  return null;
}

const UNSUPPORTED_ILLUSTRATOR_PROPS = new Set([
  "vector-effect",
  "paint-order",
  "mix-blend-mode",
  "isolation",
  "cursor",
  "pointer-events",
  "user-select",
  "enable-background",
  "shape-rendering",
  "text-rendering",
]);

const SVG_PRESENTATION_PROPS = new Set([
  "fill",
  "fill-opacity",
  "fill-rule",
  "stroke",
  "stroke-width",
  "stroke-opacity",
  "stroke-linecap",
  "stroke-linejoin",
  "stroke-miterlimit",
  "stroke-dasharray",
  "stroke-dashoffset",
  "opacity",
  "display",
  "visibility",
  "font-family",
  "font-size",
  "font-weight",
  "font-style",
  "text-anchor",
  "dominant-baseline",
  "letter-spacing",
  "word-spacing",
  "text-decoration",
  "stop-color",
  "stop-opacity",
  "clip-path",
  "clip-rule",
  "mask",
  "filter",
  "marker-start",
  "marker-mid",
  "marker-end",
  "color",
]);

const INHERITABLE_SVG_PROPS = new Set([
  "fill",
  "fill-opacity",
  "fill-rule",
  "stroke",
  "stroke-width",
  "stroke-opacity",
  "stroke-linecap",
  "stroke-linejoin",
  "stroke-dasharray",
  "font-family",
  "font-size",
  "font-weight",
  "font-style",
  "text-anchor",
  "visibility",
  "color",
]);

function resolveElementStyles(
  el: XmlElement,
  rules: CssRule[],
  inherited: Record<string, string>,
  tokens: Record<string, string>,
): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(inherited)) {
    if (INHERITABLE_SVG_PROPS.has(k)) out[k] = v;
  }

  // 1. Presentation attributes on element
  for (const [k, v] of Object.entries(el.attrs)) {
    const lk = k.toLowerCase();
    if (SVG_PRESENTATION_PROPS.has(lk)) {
      out[lk] = flattenCssVars(v, tokens).trim();
    }
  }

  // 2. CSS <style> rules sorted by specificity then source order
  const id = el.attrs.id;
  const classes = (el.attrs.class ?? "").split(/\s+/).filter(Boolean);
  const matched: Array<{ spec: number; order: number; rule: CssRule }> = [];
  for (let i = 0; i < rules.length; i++) {
    const spec = matchCssSelector(rules[i].selector, el.tag, id, classes);
    if (spec !== null) matched.push({ spec, order: i, rule: rules[i] });
  }
  matched.sort((a, b) => (a.spec !== b.spec ? a.spec - b.spec : a.order - b.order));
  for (const m of matched) {
    for (const [prop, val] of m.rule.declarations) {
      if (SVG_PRESENTATION_PROPS.has(prop)) {
        out[prop] = flattenCssVars(val, tokens).trim();
      }
    }
  }

  // 3. Inline style="" (highest precedence)
  if (el.attrs.style) {
    for (const [prop, val] of parseStyleDeclarations(flattenCssVars(el.attrs.style, tokens))) {
      if (SVG_PRESENTATION_PROPS.has(prop)) {
        out[prop] = val;
      }
    }
  }

  return out;
}

// ============================================================================
// PART 1: FigSmith -> Adobe Illustrator (72-dpi SVG + Clipboard Bridge)
// ============================================================================

function parseSvgLengthToUserUnits(raw: string | undefined): number | null {
  if (!raw) return null;
  const m = /^\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc|px)?\s*$/i.exec(raw);
  if (!m) return null;
  const val = Number(m[1]);
  if (!Number.isFinite(val) || val <= 0) return null;
  const unit = (m[2] ?? "px").toLowerCase();
  switch (unit) {
    case "mm":
      return (val * INKSCAPE_CSS_DPI) / MM_PER_INCH;
    case "cm":
      return (val * 10 * INKSCAPE_CSS_DPI) / MM_PER_INCH;
    case "in":
      return val * INKSCAPE_CSS_DPI;
    case "pt":
      return (val * INKSCAPE_CSS_DPI) / ILLUSTRATOR_DPI;
    case "pc":
      return val * 16;
    default:
      return val;
  }
}

function parseSvgLengthToMm(raw: string | undefined, assumedDpi: number): { mm: number; explicitUnit: boolean } | null {
  if (!raw) return null;
  const m = /^\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc|px)?\s*$/i.exec(raw);
  if (!m) return null;
  const val = Number(m[1]);
  if (!Number.isFinite(val) || val <= 0) return null;
  const unit = (m[2] ?? "").toLowerCase();
  switch (unit) {
    case "mm":
      return { mm: val, explicitUnit: true };
    case "cm":
      return { mm: val * 10, explicitUnit: true };
    case "in":
      return { mm: val * MM_PER_INCH, explicitUnit: true };
    case "pt":
      return { mm: val * PT_TO_MM, explicitUnit: true };
    case "pc":
      return { mm: (val * MM_PER_INCH) / 6, explicitUnit: true };
    case "px":
    case "":
      return { mm: (val * MM_PER_INCH) / assumedDpi, explicitUnit: false };
    default:
      return null;
  }
}

function normalizeIllustratorFontFamily(raw: string | undefined): string {
  if (raw && /stix/i.test(raw)) {
    return "Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif";
  }
  return ILLUSTRATOR_FONT_STACK;
}

function sanitizeLayerId(rawName: string, used: Set<string>): string {
  const stripped = rawName.replace(/^Layer_/i, "");
  const slug = stripped
    .replace(/[^A-Za-z0-9_-]+/g, "_")
    .replace(/^_+|_+$/g, "");
  const base = slug ? `Layer_${slug}` : "Layer_1";
  if (!used.has(base)) {
    used.add(base);
    return base;
  }
  let idx = 2;
  while (used.has(`${base}_${idx}`)) idx++;
  const unique = `${base}_${idx}`;
  used.add(unique);
  return unique;
}

function serializeIllustratorElement(
  el: XmlElement,
  rules: CssRule[],
  tokens: Record<string, string>,
  preserveEditableText: boolean,
  inText: boolean,
  depth = 0,
): string {
  if (depth > MAX_XML_DEPTH) return "";
  if (el.tag === "style" || BLOCKED_TAGS.has(el.tag)) return "";

  const attrs: Record<string, string> = {};
  for (const [k, v] of Object.entries(el.attrs)) {
    const lk = k.toLowerCase();
    if (lk === "class" || lk === "style" || UNSUPPORTED_ILLUSTRATOR_PROPS.has(lk)) continue;
    if (isEventHandlerAttr(k)) continue;
    const flat = flattenCssVars(v, tokens).trim();
    if (isUrlAttr(k) && !isSafeSvgUrl(flat)) continue;
    if (hasUnsafeCssUrl(flat)) continue;
    attrs[k] = flat.toLowerCase() === "currentcolor" ? "#1A1917" : flat;
  }

  // Inline matching <style> class rules + inline style=""
  const id = el.attrs.id;
  const classes = (el.attrs.class ?? "").split(/\s+/).filter(Boolean);
  const matched: Array<{ spec: number; order: number; rule: CssRule }> = [];
  for (let i = 0; i < rules.length; i++) {
    const spec = matchCssSelector(rules[i].selector, el.tag, id, classes);
    if (spec !== null) matched.push({ spec, order: i, rule: rules[i] });
  }
  matched.sort((a, b) => (a.spec !== b.spec ? a.spec - b.spec : a.order - b.order));
  for (const m of matched) {
    for (const [prop, val] of m.rule.declarations) {
      if (UNSUPPORTED_ILLUSTRATOR_PROPS.has(prop) || !SVG_PRESENTATION_PROPS.has(prop)) continue;
      const flat = flattenCssVars(val, tokens).trim();
      if (hasUnsafeCssUrl(flat)) continue;
      attrs[prop] = flat.toLowerCase() === "currentcolor" ? "#1A1917" : flat;
    }
  }
  if (el.attrs.style) {
    for (const [prop, val] of parseStyleDeclarations(flattenCssVars(el.attrs.style, tokens))) {
      if (UNSUPPORTED_ILLUSTRATOR_PROPS.has(prop) || !SVG_PRESENTATION_PROPS.has(prop)) continue;
      if (hasUnsafeCssUrl(val)) continue;
      attrs[prop] = val.toLowerCase() === "currentcolor" ? "#1A1917" : val;
    }
  }

  if (preserveEditableText && el.tag === "text") {
    attrs["font-family"] = normalizeIllustratorFontFamily(attrs["font-family"]);
    if (!attrs["xml:space"]) attrs["xml:space"] = "preserve";
  }

  const attrStr = Object.entries(attrs)
    .map(([k, v]) => ` ${k}="${xmlEscape(v)}"`)
    .join("");

  const isTextEl = inText || el.tag === "text" || el.tag === "tspan";
  const renderedChildren = el.children
    .map((child) => {
      if (child.kind === "text") {
        if (isTextEl) return xmlEscape(child.text);
        const trimmed = child.text.trim();
        return trimmed ? xmlEscape(trimmed) : "";
      }
      return serializeIllustratorElement(child, rules, tokens, preserveEditableText, isTextEl, depth + 1);
    })
    .join("");

  if (!renderedChildren) {
    return `<${el.rawTag}${attrStr}/>${inText ? "" : "\n"}`;
  }
  return `<${el.rawTag}${attrStr}>${renderedChildren}</${el.rawTag}>${inText ? "" : "\n"}`;
}

/**
 * Build an exact 72-dpi PostScript-pt Adobe Illustrator SVG from a FigSmith document and raw SVG.
 * Matches `crates/figsmith-export/src/illustrator.rs` to < 0.001 mm.
 */
export function buildIllustratorSvg(
  doc: Pick<FigSmithDocV1, "title" | "journalPreset" | "artboard"> & Partial<FigSmithDocV1>,
  rawSvg: string,
  opts: IllustratorSvgBuildOptions = {},
): string {
  const widthMm = opts.widthMm ?? doc.artboard.widthMm;
  const heightMm = opts.heightMm ?? doc.artboard.heightMm;
  if (
    !Number.isFinite(widthMm) ||
    !Number.isFinite(heightMm) ||
    widthMm <= 0 ||
    heightMm <= 0 ||
    widthMm > MAX_ARTBOARD_MM ||
    heightMm > MAX_ARTBOARD_MM
  ) {
    throw new Error(`Invalid artboard dimensions: ${widthMm} x ${heightMm} mm`);
  }
  if (!rawSvg || !rawSvg.trim()) {
    throw new Error("Empty SVG input.");
  }

  // Parse XML FIRST so CSS custom properties can never inject raw XML markup
  const { root } = parseXmlDocument(rawSvg);
  const tokens = collectDeclaredCssTokensFromRoot(root);
  const styleRules = collectStyleRules(root);

  const title = opts.title ?? doc.title ?? "FigSmith Figure";
  const journalPreset = opts.journalPreset ?? doc.journalPreset;
  const preserveEditableText = opts.preserveEditableText ?? true;
  const includeInkscapeLayerAttrs = opts.includeInkscapeLayerAttrs ?? true;
  const embedRoundtripMetadata = opts.embedRoundtripMetadata ?? true;

  // Source coordinate box
  let minX = 0;
  let minY = 0;
  let srcW = widthMm;
  let srcH = heightMm;
  if (root.attrs.viewBox) {
    const nums = root.attrs.viewBox
      .trim()
      .split(/[\s,]+/)
      .map(Number);
    if (nums.length === 4 && nums.every(Number.isFinite) && nums[2] > 0 && nums[3] > 0) {
      [minX, minY, srcW, srcH] = nums;
    }
  } else {
    const pw = parseSvgLengthToUserUnits(root.attrs.width);
    const ph = parseSvgLengthToUserUnits(root.attrs.height);
    if (pw && ph) {
      srcW = pw;
      srcH = ph;
    }
  }

  const vbWPt = mmToIllustratorPt(widthMm);
  const vbHPt = mmToIllustratorPt(heightMm);
  const sx = vbWPt / srcW;
  const sy = vbHPt / srcH;

  const scalePart =
    Math.abs(sx - sy) < 1e-9 ? `scale(${fmtNum(sx, 6)})` : `scale(${fmtNum(sx, 6)} ${fmtNum(sy, 6)})`;
  const artboardTransform =
    Math.abs(minX) < 1e-9 && Math.abs(minY) < 1e-9
      ? scalePart
      : `${scalePart} translate(${fmtNum(-minX, 6)} ${fmtNum(-minY, 6)})`;

  let out = '<?xml version="1.0" encoding="UTF-8"?>\n';
  out += '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"';
  if (includeInkscapeLayerAttrs) {
    out += ' xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"';
  }
  out += ` version="1.1" id="FigSmith_Document" width="${fmtNum(widthMm, 4)}mm" height="${fmtNum(heightMm, 4)}mm" viewBox="0 0 ${fmtNum(vbWPt, 4)} ${fmtNum(vbHPt, 4)}" xml:space="preserve">\n`;

  if (title) {
    out += `<title>${xmlEscape(title)}</title>\n`;
  }
  if (journalPreset) {
    out += `<desc>FigSmith Illustrator-exact 72-dpi SVG (preset: ${xmlEscape(journalPreset)})</desc>\n`;
  }

  if (embedRoundtripMetadata) {
    const roundtrip: FigSmithRoundtripMetadata = {
      format: ROUNDTRIP_DATA_FORMAT,
      schemaVersion: doc.schemaVersion ?? "figsmith-v1.0.0",
      documentId: doc.documentId ?? "figsmith-doc",
      title,
      journalPreset: String(journalPreset ?? "nature-2col"),
      artboard: {
        widthMm: roundMm(widthMm),
        heightMm: roundMm(heightMm),
        backgroundHex: doc.artboard.backgroundHex,
      },
      attribution: doc.attribution ?? {},
      ...(doc.theme ? { theme: doc.theme } : {}),
      ...(opts.extraRoundtripData ? { extra: opts.extraRoundtripData } : {}),
    };
    const presetAttr = journalPreset ? ` data-journal-preset="${xmlEscape(journalPreset)}"` : "";
    out += `<metadata id="${ROUNDTRIP_METADATA_ID}" data-format="${ROUNDTRIP_DATA_FORMAT}"${presetAttr}>${xmlEscape(JSON.stringify(roundtrip))}</metadata>\n`;
  }

  // Hoist <defs> (excluding <style>)
  let defsOut = "";
  for (const child of root.children) {
    if (child.kind === "element" && child.tag === "defs") {
      for (const defChild of child.children) {
        if (defChild.kind === "element" && defChild.tag !== "style") {
          defsOut += serializeIllustratorElement(defChild, styleRules, tokens, preserveEditableText, false);
        }
      }
    }
  }
  if (defsOut) {
    out += `<defs>\n${defsOut}</defs>\n`;
  }

  out += `<g id="FigSmith_Artboard" transform="${artboardTransform}">\n`;

  const drawable = root.children.filter(
    (c): c is XmlElement =>
      c.kind === "element" &&
      !["defs", "style", "title", "desc", "metadata"].includes(c.tag) &&
      !BLOCKED_TAGS.has(c.tag),
  );
  const hasTopLevelGroup = drawable.some((el) => el.tag === "g");
  const usedLayerIds = new Set<string>();
  let layerIndex = 0;

  if (hasTopLevelGroup) {
    for (const child of drawable) {
      if (child.tag === "g") {
        layerIndex++;
        const rawLabel =
          child.attrs["data-name"] ??
          child.attrs["inkscape:label"] ??
          child.attrs.id ??
          `Layer ${layerIndex}`;
        const label = rawLabel.replace(/^Layer_/i, "").replace(/_/g, " ").trim() || `Layer ${layerIndex}`;
        const layerId = sanitizeLayerId(label, usedLayerIds);
        const cloned: XmlElement = {
          ...child,
          attrs: {
            ...child.attrs,
            id: layerId,
            "data-name": label,
            ...(includeInkscapeLayerAttrs
              ? { "inkscape:groupmode": "layer", "inkscape:label": label }
              : {}),
          },
        };
        if (!includeInkscapeLayerAttrs) {
          delete cloned.attrs["inkscape:groupmode"];
          delete cloned.attrs["inkscape:label"];
        }
        out += serializeIllustratorElement(cloned, styleRules, tokens, preserveEditableText, false);
      } else {
        out += serializeIllustratorElement(child, styleRules, tokens, preserveEditableText, false);
      }
    }
  } else if (drawable.length > 0) {
    const inkAttrs = includeInkscapeLayerAttrs ? ' inkscape:groupmode="layer" inkscape:label="Layer 1"' : "";
    out += `<g id="Layer_1" data-name="Layer 1"${inkAttrs}>\n`;
    for (const child of drawable) {
      out += serializeIllustratorElement(child, styleRules, tokens, preserveEditableText, false);
    }
    out += "</g>\n";
  }

  out += "</g>\n</svg>\n";
  return out;
}

/**
 * Copy a FigSmith figure to the OS clipboard as BOTH `image/svg+xml` and `text/plain`
 * in exact 72-dpi Illustrator coordinates, with graceful fallbacks across browsers.
 */
export async function copyForIllustrator(
  doc: Pick<FigSmithDocV1, "title" | "journalPreset" | "artboard"> & Partial<FigSmithDocV1>,
  rawSvg: string,
  opts: IllustratorSvgBuildOptions = {},
): Promise<CopyForIllustratorResult> {
  const svg = buildIllustratorSvg(doc, rawSvg, opts);
  const nav = typeof navigator !== "undefined" ? navigator : undefined;
  const clip = nav?.clipboard;

  // 1. Best path: dual ClipboardItem (`image/svg+xml` + `text/plain`) so ⌘V in Illustrator pastes live vectors
  if (clip && typeof clip.write === "function" && typeof ClipboardItem !== "undefined") {
    try {
      const svgBlob = new Blob([svg], { type: "image/svg+xml" });
      const textBlob = new Blob([svg], { type: "text/plain" });
      await clip.write([
        new ClipboardItem({
          "image/svg+xml": svgBlob,
          "text/plain": textBlob,
        }),
      ]);
      return {
        ok: true,
        svg,
        method: "clipboard-item-dual",
        formatsWritten: ["image/svg+xml", "text/plain"],
      };
    } catch {
      // Some browsers allow image/svg+xml alone or reject image/svg+xml in ClipboardItem
      try {
        const svgBlob = new Blob([svg], { type: "image/svg+xml" });
        await clip.write([new ClipboardItem({ "image/svg+xml": svgBlob })]);
        return {
          ok: true,
          svg,
          method: "clipboard-item-svg",
          formatsWritten: ["image/svg+xml"],
        };
      } catch {
        // Fall through to writeText
      }
    }
  }

  // 2. Fallback: navigator.clipboard.writeText
  if (clip && typeof clip.writeText === "function") {
    try {
      await clip.writeText(svg);
      return {
        ok: true,
        svg,
        method: "clipboard-text",
        formatsWritten: ["text/plain"],
      };
    } catch (err) {
      return {
        ok: false,
        svg,
        method: "unavailable",
        formatsWritten: [],
        error: err instanceof Error ? err.message : String(err),
      };
    }
  }

  // 3. Legacy DOM fallback: execCommand("copy")
  if (typeof document !== "undefined" && typeof document.createElement === "function") {
    try {
      const ta = document.createElement("textarea");
      ta.value = svg;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      const copied = typeof document.execCommand === "function" && document.execCommand("copy");
      document.body.removeChild(ta);
      if (copied) {
        return {
          ok: true,
          svg,
          method: "execCommand",
          formatsWritten: ["text/plain"],
        };
      }
    } catch {
      // fall through
    }
  }

  return {
    ok: false,
    svg,
    method: "unavailable",
    formatsWritten: [],
    error: "Clipboard API is unavailable in this environment.",
  };
}

// ============================================================================
// PART 2: SVG Path `d` Parser -> Exact Cubic PathAnchor[]
// ============================================================================

interface RawSubpath {
  anchors: PathAnchor[];
  closed: boolean;
}

function arcToCubicSegments(
  x1: number,
  y1: number,
  rxIn: number,
  ryIn: number,
  phiDeg: number,
  largeArc: number,
  sweep: number,
  x2: number,
  y2: number,
): Array<[number, number, number, number, number, number]> {
  if (Math.hypot(x2 - x1, y2 - y1) < 1e-9) return [];
  let rx = Math.abs(rxIn);
  let ry = Math.abs(ryIn);
  if (rx < 1e-9 || ry < 1e-9) {
    return [[x1, y1, x2, y2, x2, y2]];
  }
  const phi = (phiDeg * Math.PI) / 180;
  const cosPhi = Math.cos(phi);
  const sinPhi = Math.sin(phi);

  const dx2 = (x1 - x2) / 2;
  const dy2 = (y1 - y2) / 2;
  const x1p = cosPhi * dx2 + sinPhi * dy2;
  const y1p = -sinPhi * dx2 + cosPhi * dy2;

  const rx2 = rx * rx;
  const ry2 = ry * ry;
  const x1p2 = x1p * x1p;
  const y1p2 = y1p * y1p;

  const lambda = x1p2 / rx2 + y1p2 / ry2;
  if (lambda > 1) {
    const s = Math.sqrt(lambda);
    rx *= s;
    ry *= s;
  }

  const rx2s = rx * rx;
  const ry2s = ry * ry;
  const num = Math.max(0, rx2s * ry2s - rx2s * y1p2 - ry2s * x1p2);
  const den = rx2s * y1p2 + ry2s * x1p2;
  const factor = den > 1e-12 ? Math.sqrt(num / den) * (largeArc === sweep ? -1 : 1) : 0;

  const cxp = (factor * rx * y1p) / ry;
  const cyp = (-factor * ry * x1p) / rx;

  const cx = cosPhi * cxp - sinPhi * cyp + (x1 + x2) / 2;
  const cy = sinPhi * cxp + cosPhi * cyp + (y1 + y2) / 2;

  const angleVec = (ux: number, uy: number, vx: number, vy: number) => {
    const dot = ux * vx + uy * vy;
    const mag = Math.hypot(ux, uy) * Math.hypot(vx, vy);
    const cosA = Math.max(-1, Math.min(1, dot / (mag || 1)));
    const sign = ux * vy - uy * vx < 0 ? -1 : 1;
    return sign * Math.acos(cosA);
  };

  const theta1 = angleVec(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry);
  let dTheta = angleVec((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry);
  if (!sweep && dTheta > 0) dTheta -= 2 * Math.PI;
  if (sweep && dTheta < 0) dTheta += 2 * Math.PI;

  const segments = Math.max(1, Math.ceil(Math.abs(dTheta) / (Math.PI / 2)));
  const delta = dTheta / segments;
  const alpha = (4 / 3) * Math.tan(delta / 4);

  const mapPt = (px: number, py: number): [number, number] => [
    cosPhi * rx * px - sinPhi * ry * py + cx,
    sinPhi * rx * px + cosPhi * ry * py + cy,
  ];

  const out: Array<[number, number, number, number, number, number]> = [];
  for (let i = 0; i < segments; i++) {
    const t1 = theta1 + i * delta;
    const t2 = t1 + delta;
    const cos1 = Math.cos(t1);
    const sin1 = Math.sin(t1);
    const cos2 = Math.cos(t2);
    const sin2 = Math.sin(t2);

    const [c1x, c1y] = mapPt(cos1 - alpha * sin1, sin1 + alpha * cos1);
    const [c2x, c2y] = mapPt(cos2 + alpha * sin2, sin2 - alpha * cos2);
    const [ex, ey] = mapPt(cos2, sin2);
    out.push([c1x, c1y, c2x, c2y, ex, ey]);
  }
  return out;
}

function parseSvgPathData(d: string): RawSubpath[] {
  const subpaths: RawSubpath[] = [];
  let cur: RawSubpath | null = null;
  let cx = 0;
  let cy = 0;
  let startX = 0;
  let startY = 0;
  let prevCmd = "";
  let prevC2x = 0;
  let prevC2y = 0;
  let prevQx = 0;
  let prevQy = 0;

  let i = 0;
  const n = d.length;

  const skipSep = () => {
    while (i < n && (d[i] === " " || d[i] === "\t" || d[i] === "\n" || d[i] === "\r" || d[i] === ",")) i++;
  };

  const numRe = /[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/y;

  const readNum = (): number | null => {
    skipSep();
    if (i >= n) return null;
    numRe.lastIndex = i;
    const m = numRe.exec(d);
    if (!m) return null;
    i = numRe.lastIndex;
    return Number(m[0]);
  };

  const readFlag = (): number | null => {
    skipSep();
    if (i >= n) return null;
    if (d[i] === "0" || d[i] === "1") {
      const v = d[i] === "1" ? 1 : 0;
      i++;
      return v;
    }
    return null;
  };

  const pushCubic = (c1x: number, c1y: number, c2x: number, c2y: number, ex: number, ey: number, smoothPrev = false) => {
    if (!cur) {
      cur = { anchors: [{ x: cx, y: cy }], closed: false };
      subpaths.push(cur);
    }
    const prev = cur.anchors[cur.anchors.length - 1];
    prev.outX = c1x;
    prev.outY = c1y;
    if (smoothPrev) prev.smooth = true;
    cur.anchors.push({ x: ex, y: ey, inX: c2x, inY: c2y });
    cx = ex;
    cy = ey;
  };

  const pushLine = (ex: number, ey: number) => {
    if (!cur) {
      cur = { anchors: [{ x: cx, y: cy }], closed: false };
      subpaths.push(cur);
    }
    cur.anchors.push({ x: ex, y: ey });
    cx = ex;
    cy = ey;
  };

  let cmd = "";
  while (i < n) {
    skipSep();
    if (i >= n) break;
    const ch = d[i];
    if (/[MmLlHhVvCcSsQqTtAaZz]/.test(ch)) {
      cmd = ch;
      i++;
    } else if (!cmd) {
      break;
    }

    switch (cmd) {
      case "M":
      case "m": {
        const x = readNum();
        const y = readNum();
        if (x === null || y === null) return subpaths;
        const absX = cmd === "m" ? cx + x : x;
        const absY = cmd === "m" ? cy + y : y;
        cur = { anchors: [{ x: absX, y: absY }], closed: false };
        subpaths.push(cur);
        cx = absX;
        cy = absY;
        startX = absX;
        startY = absY;
        prevCmd = cmd;
        // Subsequent implicit coordinate pairs after M/m are treated as L/l per SVG spec
        cmd = cmd === "m" ? "l" : "L";
        break;
      }
      case "L":
      case "l": {
        const x = readNum();
        const y = readNum();
        if (x === null || y === null) return subpaths;
        pushLine(cmd === "l" ? cx + x : x, cmd === "l" ? cy + y : y);
        prevCmd = cmd;
        break;
      }
      case "H":
      case "h": {
        const x = readNum();
        if (x === null) return subpaths;
        pushLine(cmd === "h" ? cx + x : x, cy);
        prevCmd = cmd;
        break;
      }
      case "V":
      case "v": {
        const y = readNum();
        if (y === null) return subpaths;
        pushLine(cx, cmd === "v" ? cy + y : y);
        prevCmd = cmd;
        break;
      }
      case "C":
      case "c": {
        const x1 = readNum();
        const y1 = readNum();
        const x2 = readNum();
        const y2 = readNum();
        const ex = readNum();
        const ey = readNum();
        if (x1 === null || y1 === null || x2 === null || y2 === null || ex === null || ey === null) return subpaths;
        const rel = cmd === "c";
        const ax1 = rel ? cx + x1 : x1;
        const ay1 = rel ? cy + y1 : y1;
        const ax2 = rel ? cx + x2 : x2;
        const ay2 = rel ? cy + y2 : y2;
        const aex = rel ? cx + ex : ex;
        const aey = rel ? cy + ey : ey;
        pushCubic(ax1, ay1, ax2, ay2, aex, aey);
        prevC2x = ax2;
        prevC2y = ay2;
        prevCmd = cmd;
        break;
      }
      case "S":
      case "s": {
        const x2 = readNum();
        const y2 = readNum();
        const ex = readNum();
        const ey = readNum();
        if (x2 === null || y2 === null || ex === null || ey === null) return subpaths;
        const rel = cmd === "s";
        const isPrevCubic = /[CcSs]/.test(prevCmd);
        const ax1 = isPrevCubic ? 2 * cx - prevC2x : cx;
        const ay1 = isPrevCubic ? 2 * cy - prevC2y : cy;
        const ax2 = rel ? cx + x2 : x2;
        const ay2 = rel ? cy + y2 : y2;
        const aex = rel ? cx + ex : ex;
        const aey = rel ? cy + ey : ey;
        pushCubic(ax1, ay1, ax2, ay2, aex, aey, isPrevCubic);
        prevC2x = ax2;
        prevC2y = ay2;
        prevCmd = cmd;
        break;
      }
      case "Q":
      case "q": {
        const qx = readNum();
        const qy = readNum();
        const ex = readNum();
        const ey = readNum();
        if (qx === null || qy === null || ex === null || ey === null) return subpaths;
        const rel = cmd === "q";
        const aqx = rel ? cx + qx : qx;
        const aqy = rel ? cy + qy : qy;
        const aex = rel ? cx + ex : ex;
        const aey = rel ? cy + ey : ey;
        const c1x = cx + (2 / 3) * (aqx - cx);
        const c1y = cy + (2 / 3) * (aqy - cy);
        const c2x = aex + (2 / 3) * (aqx - aex);
        const c2y = aey + (2 / 3) * (aqy - aey);
        pushCubic(c1x, c1y, c2x, c2y, aex, aey);
        prevQx = aqx;
        prevQy = aqy;
        prevCmd = cmd;
        break;
      }
      case "T":
      case "t": {
        const ex = readNum();
        const ey = readNum();
        if (ex === null || ey === null) return subpaths;
        const rel = cmd === "t";
        const isPrevQuad = /[QqTt]/.test(prevCmd);
        const aqx = isPrevQuad ? 2 * cx - prevQx : cx;
        const aqy = isPrevQuad ? 2 * cy - prevQy : cy;
        const aex = rel ? cx + ex : ex;
        const aey = rel ? cy + ey : ey;
        const c1x = cx + (2 / 3) * (aqx - cx);
        const c1y = cy + (2 / 3) * (aqy - cy);
        const c2x = aex + (2 / 3) * (aqx - aex);
        const c2y = aey + (2 / 3) * (aqy - aey);
        pushCubic(c1x, c1y, c2x, c2y, aex, aey, isPrevQuad);
        prevQx = aqx;
        prevQy = aqy;
        prevCmd = cmd;
        break;
      }
      case "A":
      case "a": {
        const rx = readNum();
        const ry = readNum();
        const rot = readNum();
        const largeArc = readFlag();
        const sweep = readFlag();
        const ex = readNum();
        const ey = readNum();
        if (rx === null || ry === null || rot === null || largeArc === null || sweep === null || ex === null || ey === null) {
          return subpaths;
        }
        const rel = cmd === "a";
        const aex = rel ? cx + ex : ex;
        const aey = rel ? cy + ey : ey;
        for (const [c1x, c1y, c2x, c2y, sx, sy] of arcToCubicSegments(cx, cy, rx, ry, rot, largeArc, sweep, aex, aey)) {
          pushCubic(c1x, c1y, c2x, c2y, sx, sy);
        }
        prevCmd = cmd;
        break;
      }
      case "Z":
      case "z": {
        if (cur) {
          cur.closed = true;
          if (cur.anchors.length > 1) {
            const first = cur.anchors[0];
            const last = cur.anchors[cur.anchors.length - 1];
            if (Math.hypot(last.x - first.x, last.y - first.y) < 1e-4) {
              if (last.inX !== undefined && last.inY !== undefined) {
                first.inX = last.inX;
                first.inY = last.inY;
              }
              cur.anchors.pop();
            }
          }
        }
        cx = startX;
        cy = startY;
        prevCmd = cmd;
        cmd = "";
        break;
      }
      default:
        return subpaths;
    }
  }
  return subpaths;
}

function finalizeSubpathToVectorNode(
  id: string,
  name: string,
  subpath: RawSubpath,
  ctmMm: Mat2D,
  style: {
    fill: string | null;
    fillGradient?: FillGradient;
    stroke: string | null;
    strokePt: number;
    opacity: number;
    dash?: number[];
    lineCap?: PathLineCap;
    lineJoin?: PathLineJoin;
  },
): VectorPathNodeSpec | null {
  if (subpath.anchors.length === 0) return null;
  const transformed: PathAnchor[] = subpath.anchors.map((a) => {
    const [x, y] = applyMat(ctmMm, a.x, a.y);
    const out: PathAnchor = { x, y };
    if (a.inX !== undefined && a.inY !== undefined) {
      const [ix, iy] = applyMat(ctmMm, a.inX, a.inY);
      out.inX = ix;
      out.inY = iy;
    }
    if (a.outX !== undefined && a.outY !== undefined) {
      const [ox, oy] = applyMat(ctmMm, a.outX, a.outY);
      out.outX = ox;
      out.outY = oy;
    }
    if (a.smooth) out.smooth = true;
    return out;
  });

  let minX = Infinity;
  let minY = Infinity;
  for (const a of transformed) {
    if (a.x < minX) minX = a.x;
    if (a.y < minY) minY = a.y;
    if (a.inX !== undefined && a.inX < minX) minX = a.inX;
    if (a.inY !== undefined && a.inY < minY) minY = a.inY;
    if (a.outX !== undefined && a.outX < minX) minX = a.outX;
    if (a.outY !== undefined && a.outY < minY) minY = a.outY;
  }
  const ox = roundMm(minX);
  const oy = roundMm(minY);

  const relAnchors: PathAnchor[] = transformed.map((a) => {
    const res: PathAnchor = {
      x: roundMm(a.x - ox),
      y: roundMm(a.y - oy),
    };
    if (a.inX !== undefined && a.inY !== undefined) {
      res.inX = roundMm(a.inX - ox);
      res.inY = roundMm(a.inY - oy);
    }
    if (a.outX !== undefined && a.outY !== undefined) {
      res.outX = roundMm(a.outX - ox);
      res.outY = roundMm(a.outY - oy);
    }
    if (a.smooth) res.smooth = true;
    return res;
  });

  const node: VectorPathNodeSpec = {
    id,
    type: "vector_path",
    name,
    originMm: [ox, oy],
    rotationDeg: 0,
    scale: 1,
    opacity: roundMm(Math.max(0, Math.min(1, style.opacity))),
    visible: true,
    locked: false,
    creditIds: [],
    anchors: relAnchors,
    closed: subpath.closed,
    fill: style.fill,
    stroke: style.stroke,
    strokePt: roundMm(Math.max(0, style.strokePt)),
  };
  if (style.fillGradient) node.fillGradient = style.fillGradient;
  if (style.dash && style.dash.length > 0) node.dash = style.dash;
  if (style.lineCap) node.lineCap = style.lineCap;
  if (style.lineJoin) node.lineJoin = style.lineJoin;
  return node;
}

// ============================================================================
// PART 3: Illustrator / Inkscape / Figma SVG -> Editable FigSmith Nodes
// ============================================================================

/** Extract embedded `<metadata id="figsmith-roundtrip" data-format="figsmith.v1">` JSON if present. */
export function extractRoundtripMetadata(svgText: string): FigSmithRoundtripMetadata | null {
  try {
    const { root } = parseXmlDocument(svgText);
    const findMeta = (el: XmlElement, depth = 0): XmlElement | null => {
      if (depth > MAX_XML_DEPTH) return null;
      if (el.tag === "metadata" && el.attrs.id === ROUNDTRIP_METADATA_ID) return el;
      for (const c of el.children) {
        if (c.kind === "element") {
          const hit = findMeta(c, depth + 1);
          if (hit) return hit;
        }
      }
      return null;
    };
    const meta = findMeta(root);
    if (!meta) return null;
    const rawJson = elementTextContent(meta).trim();
    if (!rawJson) return null;
    const parsed = JSON.parse(rawJson) as FigSmithRoundtripMetadata;
    if (parsed && typeof parsed === "object" && parsed.format === ROUNDTRIP_DATA_FORMAT) {
      return parsed;
    }
    return null;
  } catch {
    return null;
  }
}

function detectSourceAppAndDpi(
  svgText: string,
  root: XmlElement,
  comments: string[],
  roundtrip: FigSmithRoundtripMetadata | null,
): { app: DetectedSourceApp; defaultDpi: 72 | 96 } {
  const joinedComments = comments.join("\n");
  if (roundtrip || root.attrs.id === "FigSmith_Document" || /xmlns:figsmith/i.test(svgText)) {
    return { app: "figsmith", defaultDpi: ILLUSTRATOR_DPI };
  }
  if (
    /Adobe Illustrator/i.test(joinedComments) ||
    /ns\.adobe\.com\/AdobeIllustrator/i.test(svgText) ||
    /ns\.adobe\.com\/Extensibility/i.test(svgText) ||
    ("enable-background" in root.attrs && /style=/i.test(svgText)) ||
    /\.st0\s*\{/.test(svgText)
  ) {
    return { app: "illustrator", defaultDpi: ILLUSTRATOR_DPI };
  }
  if (
    "xmlns:inkscape" in root.attrs ||
    "inkscape:version" in root.attrs ||
    "xmlns:sodipodi" in root.attrs ||
    /Inkscape/i.test(joinedComments)
  ) {
    return { app: "inkscape", defaultDpi: INKSCAPE_CSS_DPI };
  }
  if (/Affinity/i.test(joinedComments) || /xmlns:serif/i.test(svgText)) {
    return { app: "affinity", defaultDpi: INKSCAPE_CSS_DPI };
  }
  if (/Figma/i.test(joinedComments)) {
    return { app: "figma", defaultDpi: INKSCAPE_CSS_DPI };
  }
  return { app: "unknown", defaultDpi: INKSCAPE_CSS_DPI };
}

function parseDashArray(raw: string | undefined, scaleToMm: number): { dashMm?: number[]; strokeDash?: StrokeDash } {
  if (!raw || raw.trim().toLowerCase() === "none") return {};
  const vals = raw
    .trim()
    .split(/[\s,]+/)
    .map(Number)
    .filter((v) => Number.isFinite(v) && v > 0);
  if (vals.length === 0) return {};
  const dashPt = vals.map((v) => roundMm((v * scaleToMm) / PT_TO_MM));
  const strokeDash: StrokeDash = vals[0] <= 1.5 ? "dotted" : "dashed";
  return { dashMm: dashPt, strokeDash };
}

function parseStrokeLineCap(raw: string | undefined): PathLineCap | undefined {
  const v = raw?.trim().toLowerCase();
  if (v === "butt" || v === "round" || v === "square") return v;
  return undefined;
}

function parseStrokeLineJoin(raw: string | undefined): PathLineJoin | undefined {
  const v = raw?.trim().toLowerCase();
  if (v === "miter" || v === "round" || v === "bevel") return v;
  return undefined;
}

function parseFontLengthUserUnits(raw: string | undefined, fallbackUserUnits = 12): number {
  if (!raw) return fallbackUserUnits;
  const m = /^\s*([0-9]+(?:\.[0-9]+)?)\s*(px|pt|mm|cm|in|em)?\s*$/i.exec(raw);
  if (!m) return fallbackUserUnits;
  const v = Number(m[1]);
  if (!Number.isFinite(v) || v <= 0) return fallbackUserUnits;
  const unit = (m[2] ?? "").toLowerCase();
  switch (unit) {
    case "pt":
      return v * (96 / 72);
    case "mm":
      return v * (96 / 25.4);
    case "cm":
      return v * (960 / 25.4);
    case "in":
      return v * 96;
    case "em":
      return v * fallbackUserUnits;
    default:
      return v;
  }
}

/**
 * Parse an SVG exported or pasted from Adobe Illustrator, Inkscape, Figma, Affinity,
 * Artcraft, or FigSmith into native editable FigSmith scene nodes (`vector_path`, `shape`,
 * `text`, `group`) in exact physical millimetres.
 */
export function parseIllustratorSvgToNodes(
  svgText: string,
  targetArtboardMm?: TargetArtboardMm,
): ParsedIllustratorSvgResult {
  if (!svgText || !svgText.trim()) {
    throw new Error("Empty SVG payload.");
  }

  const warnings: string[] = [];
  const { root, comments } = parseXmlDocument(svgText);
  const tokens = collectDeclaredCssTokensFromRoot(root);
  const styleRules = collectStyleRules(root);
  const roundtripMetadata = extractRoundtripMetadata(svgText);
  const { app: detectedSourceApp, defaultDpi } = detectSourceAppAndDpi(svgText, root, comments, roundtripMetadata);

  // Determine physical dimensions in mm and user-unit -> mm mapping
  let vbX = 0;
  let vbY = 0;
  let vbW = 0;
  let vbH = 0;
  let hasViewBox = false;
  if (root.attrs.viewBox) {
    const nums = root.attrs.viewBox
      .trim()
      .split(/[\s,]+/)
      .map(Number);
    if (nums.length === 4 && nums.every(Number.isFinite) && nums[2] > 0 && nums[3] > 0) {
      [vbX, vbY, vbW, vbH] = nums;
      hasViewBox = true;
    }
  }

  const parsedW = parseSvgLengthToMm(root.attrs.width, defaultDpi);
  const parsedH = parseSvgLengthToMm(root.attrs.height, defaultDpi);

  let widthMm: number;
  let heightMm: number;
  let detectedDpi: 72 | 96 | null;

  if (parsedW && parsedH && parsedW.explicitUnit && parsedH.explicitUnit) {
    widthMm = parsedW.mm;
    heightMm = parsedH.mm;
    detectedDpi = null;
  } else if (parsedW && parsedH) {
    widthMm = parsedW.mm;
    heightMm = parsedH.mm;
    detectedDpi = defaultDpi;
  } else if (hasViewBox) {
    widthMm = (vbW * MM_PER_INCH) / defaultDpi;
    heightMm = (vbH * MM_PER_INCH) / defaultDpi;
    detectedDpi = defaultDpi;
  } else {
    widthMm = targetArtboardMm?.widthMm ?? 100;
    heightMm = targetArtboardMm?.heightMm ?? 100;
    detectedDpi = defaultDpi;
    warnings.push("SVG lacked explicit dimensions and viewBox; defaulted to artboard size.");
  }

  if (!hasViewBox) {
    vbW = (widthMm * defaultDpi) / MM_PER_INCH;
    vbH = (heightMm * defaultDpi) / MM_PER_INCH;
  }

  let scaleX = widthMm / vbW;
  let scaleY = heightMm / vbH;

  if (targetArtboardMm && targetArtboardMm.fitMode === "fit") {
    const fitScale = Math.min(targetArtboardMm.widthMm / widthMm, targetArtboardMm.heightMm / heightMm);
    if (Number.isFinite(fitScale) && fitScale > 0) {
      scaleX *= fitScale;
      scaleY *= fitScale;
      widthMm *= fitScale;
      heightMm *= fitScale;
    }
  }

  const rootMat: Mat2D = [scaleX, 0, 0, scaleY, -vbX * scaleX, -vbY * scaleY];
  const rootScaleApprox = (Math.abs(scaleX) + Math.abs(scaleY)) / 2;

  const nodes: Record<Id, ImportedSceneNode> = {};
  const rootIds: Id[] = [];
  const layers: Layer[] = [];
  let seq = 0;
  let droppedElements = 0;
  let useExpansionCount = 0;
  const MAX_USE_DEPTH = 16;
  const MAX_USE_EXPANSIONS = 50_000;

  const nextId = (prefix: string): Id => {
    seq += 1;
    return `imp-${prefix}-${seq}`;
  };

  // Index <defs> and all element IDs (including <clipPath> and <linearGradient>/<radialGradient>)
  const elementsById = new Map<string, XmlElement>();
  const clipPathsById = new Map<string, XmlElement>();
  const gradientsById = new Map<string, XmlElement>();
  const indexTree = (el: XmlElement, d = 0): void => {
    if (d > MAX_XML_DEPTH || BLOCKED_TAGS.has(el.tag)) return;
    const eid = el.attrs.id?.trim();
    if (eid) {
      if (!elementsById.has(eid)) elementsById.set(eid, el);
      if (el.tag === "clippath") clipPathsById.set(eid, el);
      if (el.tag === "lineargradient" || el.tag === "radialgradient") gradientsById.set(eid, el);
    }
    for (const child of el.children) {
      if (child.kind === "element") indexTree(child, d + 1);
    }
  };
  indexTree(root);

  const extractUrlFragmentId = (raw: string | undefined): string | null => {
    if (!raw) return null;
    const m = /^url\(\s*['"]?#([^)'"]+)['"]?\s*\)$/i.exec(raw.trim());
    return m ? m[1].trim() : null;
  };

  const parseGradientCoord = (raw: string | undefined, fallback: number): number => {
    if (!raw) return fallback;
    const s = raw.trim();
    if (s.endsWith("%")) {
      const v = parseFloat(s.slice(0, -1));
      return Number.isFinite(v) ? v / 100 : fallback;
    }
    const v = parseFloat(s);
    return Number.isFinite(v) ? v : fallback;
  };

  const resolveGradientById = (gradId: string): FillGradient | null => {
    const visited = new Set<string>();
    const chain: XmlElement[] = [];
    let curId: string | null = gradId;
    while (curId && chain.length < 8 && !visited.has(curId)) {
      visited.add(curId);
      const g = gradientsById.get(curId);
      if (!g) break;
      chain.push(g);
      const hrefRaw = g.attrs.href ?? g.attrs["xlink:href"];
      curId = hrefRaw && hrefRaw.trim().startsWith("#") ? hrefRaw.trim().slice(1) : null;
    }
    if (chain.length === 0) return null;
    const primary = chain[0];

    const stopOwner = chain.find((g) => g.children.some((c) => c.kind === "element" && c.tag === "stop")) ?? primary;
    const parsedStops: GradientStop[] = [];
    for (const child of stopOwner.children) {
      if (child.kind !== "element" || child.tag !== "stop") continue;
      const stopStyles = resolveElementStyles(child, styleRules, {}, tokens);
      const rawOff = child.attrs.offset ?? "0";
      const offNum = rawOff.trim().endsWith("%")
        ? parseFloat(rawOff.trim().slice(0, -1)) / 100
        : parseFloat(rawOff);
      const offset = roundMm(Math.max(0, Math.min(1, Number.isFinite(offNum) ? offNum : 0)));
      const stopColor = normalizeColor(stopStyles["stop-color"] ?? child.attrs["stop-color"] ?? "#000000") ?? "#000000";
      const opRaw = stopStyles["stop-opacity"] ?? child.attrs["stop-opacity"];
      const opVal = opRaw !== undefined ? parseFloat(opRaw) : 1;
      const stop: GradientStop = { offset, color: stopColor as Paint };
      if (Number.isFinite(opVal) && opVal < 0.999) {
        stop.opacity = roundMm(Math.max(0, Math.min(1, opVal)));
      }
      parsedStops.push(stop);
    }
    if (parsedStops.length === 0) return null;
    parsedStops.sort((a, b) => a.offset - b.offset);
    if (parsedStops.length === 1) {
      const only = parsedStops[0];
      parsedStops.push({ ...only, offset: only.offset < 1 ? 1 : 0 });
      parsedStops.sort((a, b) => a.offset - b.offset);
    }
    const stops = parsedStops.slice(0, 16);

    const getAttr = (name: string): string | undefined => {
      for (const g of chain) {
        if (g.attrs[name] !== undefined) return g.attrs[name];
      }
      return undefined;
    };

    if (primary.tag === "radialgradient") {
      const cx = roundMm(Math.max(0, Math.min(1, parseGradientCoord(getAttr("cx"), 0.5))));
      const cy = roundMm(Math.max(0, Math.min(1, parseGradientCoord(getAttr("cy"), 0.5))));
      const r = roundMm(Math.max(0.01, Math.min(1, parseGradientCoord(getAttr("r"), 0.5))));
      const out: FillGradient = { kind: "radial", cx, cy, r, stops };
      if (getAttr("fx") !== undefined) out.fx = roundMm(Math.max(0, Math.min(1, parseGradientCoord(getAttr("fx"), cx))));
      if (getAttr("fy") !== undefined) out.fy = roundMm(Math.max(0, Math.min(1, parseGradientCoord(getAttr("fy"), cy))));
      return out;
    }

    const x1 = parseGradientCoord(getAttr("x1"), 0);
    const y1 = parseGradientCoord(getAttr("y1"), 0);
    const x2 = parseGradientCoord(getAttr("x2"), 1);
    const y2 = parseGradientCoord(getAttr("y2"), 0);
    const angleDeg = roundMm((Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI);
    return {
      kind: "linear",
      angleDeg: Math.max(-180, Math.min(360, angleDeg)),
      stops,
    };
  };

  const resolvePaintAndStroke = (resolved: Record<string, string>, ctm: Mat2D, defaultFillIfUnspecified: string | null) => {
    const currentColor = normalizeColor(resolved.color) ?? "#1A1917";
    const fillRaw = resolved.fill;
    let fillGradient: FillGradient | undefined;
    let fill: string | null;
    if (fillRaw !== undefined) {
      const urlId = extractUrlFragmentId(fillRaw);
      if (urlId) {
        const grad = resolveGradientById(urlId);
        if (grad) {
          fillGradient = grad;
          fill = String(grad.stops[0]?.color ?? "#94A3B8");
        } else {
          warnings.push(`Unresolved paint server reference "${fillRaw}" fell back to #94A3B8.`);
          fill = "#94A3B8";
        }
      } else {
        fill = normalizeColor(fillRaw, currentColor);
      }
    } else {
      fill = defaultFillIfUnspecified;
    }
    const stroke = resolved.stroke !== undefined ? normalizeColor(resolved.stroke, currentColor) : null;

    const scaleMm = matScaleApprox(ctm);
    let strokePt = 0;
    if (stroke) {
      const swRaw = resolved["stroke-width"];
      const parsedSw = parseSvgLengthToMm(swRaw, defaultDpi);
      if (parsedSw && parsedSw.explicitUnit) {
        const localScaleFactor = rootScaleApprox > 1e-9 ? scaleMm / rootScaleApprox : 1;
        strokePt = (parsedSw.mm * localScaleFactor) / PT_TO_MM;
      } else {
        const swUser = swRaw !== undefined ? parseFloat(swRaw) : 1;
        const swMm = (Number.isFinite(swUser) ? swUser : 1) * scaleMm;
        strokePt = swMm / PT_TO_MM;
      }
    }

    const elemOpacity = resolved.opacity !== undefined ? parseFloat(resolved.opacity) : 1;
    const fillOpacity = resolved["fill-opacity"] !== undefined ? parseFloat(resolved["fill-opacity"]) : 1;
    const opacity = (Number.isFinite(elemOpacity) ? elemOpacity : 1) * (Number.isFinite(fillOpacity) && fill ? fillOpacity : 1);
    const { dashMm, strokeDash } = parseDashArray(resolved["stroke-dasharray"], scaleMm);

    return {
      fill,
      fillGradient,
      stroke,
      strokePt: roundMm(strokePt),
      opacity: Math.max(0, Math.min(1, opacity)),
      dash: dashMm,
      strokeDash,
      lineCap: parseStrokeLineCap(resolved["stroke-linecap"]),
      lineJoin: parseStrokeLineJoin(resolved["stroke-linejoin"]),
    };
  };

  const buildClipChildForElement = (
    clipAttr: string | undefined,
    ctm: Mat2D,
    depth: number,
    activeUseIds: ReadonlySet<string>,
  ): Id | null => {
    const clipId = extractUrlFragmentId(clipAttr);
    if (!clipId) return null;
    const clipEl = clipPathsById.get(clipId);
    if (!clipEl) {
      warnings.push(`Missing <clipPath id="${clipId}"> reference.`);
      return null;
    }
    const clipCtm = mulMat(ctm, parseTransformAttr(clipEl.attrs.transform));
    for (const child of clipEl.children) {
      if (child.kind !== "element") continue;
      if (["rect", "circle", "ellipse", "path", "polygon"].includes(child.tag)) {
        // Clip children are never painted directly; provide a valid placeholder fill so validateDoc accepts the clip shape.
        const ids = convertElement(child, clipCtm, { fill: "#000000", stroke: "none" }, 1, depth + 1, activeUseIds);
        if (ids.length > 0) {
          const cid = ids[0];
          const cn = nodes[cid];
          if (cn && (cn.type === "shape" || cn.type === "vector_path")) {
            return cid;
          }
        }
      }
    }
    warnings.push(`Unsupported or empty <clipPath id="${clipId}"> content.`);
    return null;
  };

  const convertElement = (
    el: XmlElement,
    parentCtm: Mat2D,
    inheritedStyles: Record<string, string>,
    parentOpacity: number,
    depth = 0,
    activeUseIds: ReadonlySet<string> = new Set<string>(),
    nameOverride?: string,
  ): Id[] => {
    if (depth > MAX_XML_DEPTH || BLOCKED_TAGS.has(el.tag)) {
      return [];
    }
    if (["defs", "style", "title", "desc", "metadata", "clippath", "mask", "filter", "lineargradient", "radialgradient", "pattern", "marker", "symbol"].includes(el.tag)) {
      return [];
    }

    const resolved = resolveElementStyles(el, styleRules, inheritedStyles, tokens);
    if (resolved.display === "none" || resolved.visibility === "hidden") return [];

    const localTf = parseTransformAttr(el.attrs.transform);
    const ctm = mulMat(parentCtm, localTf);
    const localOp = resolved.opacity !== undefined && Number.isFinite(parseFloat(resolved.opacity)) ? parseFloat(resolved.opacity) : 1;
    const accOpacity = Math.max(0, Math.min(1, parentOpacity * localOp));

    // Expand <use href="#id"> / <use xlink:href="#id"> (standard matplotlib/Prism scatter markers)
    if (el.tag === "use") {
      const rawHref = (el.attrs.href ?? el.attrs["xlink:href"] ?? "").trim();
      const refId = rawHref.startsWith("#") ? rawHref.slice(1).trim() : "";
      if (!refId || activeUseIds.has(refId) || activeUseIds.size >= MAX_USE_DEPTH || useExpansionCount >= MAX_USE_EXPANSIONS) {
        droppedElements += 1;
        warnings.push(
          activeUseIds.has(refId)
            ? `Cyclic <use href="#${refId}"> reference skipped.`
            : `Unresolved or bounded <use href="${rawHref}"> element skipped.`,
        );
        return [];
      }
      const target = elementsById.get(refId);
      if (!target || BLOCKED_TAGS.has(target.tag)) {
        droppedElements += 1;
        warnings.push(`Missing <use href="#${refId}"> target element.`);
        return [];
      }
      useExpansionCount += 1;
      const ux = parseFloat(el.attrs.x ?? "0") || 0;
      const uy = parseFloat(el.attrs.y ?? "0") || 0;
      const useCtm = ux !== 0 || uy !== 0 ? mulMat(ctm, [1, 0, 0, 1, ux, uy]) : ctm;
      const nextActive = new Set(activeUseIds);
      nextActive.add(refId);
      const useName = nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? target.attrs["data-name"] ?? target.attrs.id;

      const useInherited: Record<string, string> = {};
      for (const [k, v] of Object.entries(resolved)) {
        if (k !== "opacity" && k !== "display" && k !== "visibility") useInherited[k] = v;
      }

      if (target.tag === "symbol") {
        let symCtm = useCtm;
        if (target.attrs.viewBox && el.attrs.width && el.attrs.height) {
          const vb = target.attrs.viewBox.trim().split(/[\s,]+/).map(Number);
          const uw = parseFloat(el.attrs.width);
          const uh = parseFloat(el.attrs.height);
          if (vb.length === 4 && vb.every(Number.isFinite) && vb[2] > 0 && vb[3] > 0 && uw > 0 && uh > 0) {
            const sx = uw / vb[2];
            const sy = uh / vb[3];
            symCtm = mulMat(useCtm, [sx, 0, 0, sy, -vb[0] * sx, -vb[1] * sy]);
          }
        }
        const childIds: Id[] = [];
        for (const child of target.children) {
          if (child.kind === "element") {
            childIds.push(...convertElement(child, symCtm, useInherited, 1, depth + 1, nextActive));
          }
        }
        if (childIds.length === 0) return [];
        const grpId = nextId("group");
        nodes[grpId] = {
          id: grpId,
          type: "group",
          name: useName || grpId,
          visible: true,
          locked: false,
          opacity: roundMm(accOpacity),
          creditIds: [],
          originMm: [0, 0],
          rotationDeg: 0,
          scale: 1,
          children: childIds,
          panel: null,
        };
        return [grpId];
      }

      const expandedIds = convertElement(target, useCtm, useInherited, accOpacity, depth + 1, nextActive, useName);
      const useClip = el.attrs["clip-path"] ?? resolved["clip-path"];
      if (useClip && expandedIds.length > 0) {
        const clipChildId = buildClipChildForElement(useClip, ctm, depth, nextActive);
        if (clipChildId) {
          const grpId = nextId("group");
          nodes[grpId] = {
            id: grpId,
            type: "group",
            name: useName || grpId,
            visible: true,
            locked: false,
            opacity: 1,
            creditIds: [],
            originMm: [0, 0],
            rotationDeg: 0,
            scale: 1,
            children: [...expandedIds, clipChildId],
            clipChildId,
            panel: null,
          };
          return [grpId];
        }
      }
      return expandedIds;
    }

    // Unwrap synthetic FigSmith_Artboard wrapper cleanly on round-trip
    if (el.tag === "g" && el.attrs.id === "FigSmith_Artboard") {
      const ids: Id[] = [];
      for (const child of el.children) {
        if (child.kind === "element") {
          ids.push(...convertElement(child, ctm, resolved, accOpacity, depth + 1, activeUseIds));
        }
      }
      return ids;
    }

    if (el.tag === "g" || el.tag === "svg" || el.tag === "a") {
      // Pass parentOpacity = 1 to children so group.opacity does NOT compound with child.opacity (opacity^2 bug)
      const childIds: Id[] = [];
      for (const child of el.children) {
        if (child.kind === "element") {
          childIds.push(...convertElement(child, ctm, resolved, 1, depth + 1, activeUseIds));
        }
      }
      if (childIds.length === 0) return [];
      const clipChildId = buildClipChildForElement(el.attrs["clip-path"] ?? resolved["clip-path"], ctm, depth, activeUseIds);
      if (clipChildId) {
        childIds.push(clipChildId);
      }
      const grpId = nextId("group");
      const rawName = nameOverride ?? el.attrs["data-name"] ?? el.attrs["inkscape:label"] ?? el.attrs.id ?? grpId;
      const cleanName = rawName.replace(/^Layer_/i, "").replace(/_/g, " ").trim() || grpId;
      const groupNode: GroupNode = {
        id: grpId,
        type: "group",
        name: cleanName,
        visible: true,
        locked: false,
        opacity: roundMm(accOpacity),
        creditIds: [],
        originMm: [0, 0],
        rotationDeg: 0,
        scale: 1,
        children: childIds,
        panel: null,
      };
      if (clipChildId) {
        groupNode.clipChildId = clipChildId;
      }
      nodes[grpId] = groupNode;
      return [grpId];
    }

    if (el.tag === "image") {
      droppedElements += 1;
      warnings.push(`Embedded raster <image> element "${el.attrs.id ?? "unnamed"}" was skipped during vector SVG import.`);
      return [];
    }

    if (el.tag === "path") {
      const d = el.attrs.d ?? "";
      if (!d.trim()) return [];
      const subpaths = parseSvgPathData(d);
      const style = resolvePaintAndStroke(resolved, ctm, "#000000");
      style.opacity = Math.max(0, Math.min(1, parentOpacity * style.opacity));
      const baseName = nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? "Path";

      const createdIds: Id[] = [];
      for (let idx = 0; idx < subpaths.length; idx++) {
        const pid = nextId("path");
        const node = finalizeSubpathToVectorNode(
          pid,
          subpaths.length > 1 ? `${baseName} ${idx + 1}` : baseName,
          subpaths[idx],
          ctm,
          style,
        );
        if (node) {
          nodes[pid] = node;
          createdIds.push(pid);
        }
      }
      if (createdIds.length <= 1) return createdIds;
      const gid = nextId("group");
      nodes[gid] = {
        id: gid,
        type: "group",
        name: baseName,
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [],
        originMm: [0, 0],
        rotationDeg: 0,
        scale: 1,
        children: createdIds,
        panel: null,
      };
      return [gid];
    }

    if (el.tag === "rect") {
      const x = parseFloat(el.attrs.x ?? "0") || 0;
      const y = parseFloat(el.attrs.y ?? "0") || 0;
      const w = parseFloat(el.attrs.width ?? "0") || 0;
      const h = parseFloat(el.attrs.height ?? "0") || 0;
      if (w <= 0 || h <= 0) return [];
      const rx = parseFloat(el.attrs.rx ?? el.attrs.ry ?? "0") || 0;
      const style = resolvePaintAndStroke(resolved, ctm, "#000000");
      style.opacity = Math.max(0, Math.min(1, parentOpacity * style.opacity));
      const name = nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? "Rectangle";

      if (isAxisAligned(ctm)) {
        const [ox, oy] = applyMat(ctm, x, y);
        const wMm = roundMm(w * ctm[0]);
        const hMm = roundMm(h * ctm[3]);
        const rMm = roundMm(rx * matScaleApprox(ctm));
        const sid = nextId("rect");
        const shape: ImportedBrushNode = {
          id: sid,
          type: "shape",
          kind: "rect",
          name,
          visible: true,
          locked: false,
          opacity: roundMm(style.opacity),
          creditIds: [],
          originMm: [roundMm(ox), roundMm(oy)],
          rotationDeg: 0,
          scale: 1,
          widthMm: wMm,
          heightMm: hMm,
          radiusMm: rMm,
          fill: style.fill,
          stroke: style.stroke,
          strokePt: style.strokePt,
        };
        if (style.fillGradient) shape.fillGradient = style.fillGradient;
        if (rMm > 0) shape.cornerRadiusMm = rMm;
        if (style.strokeDash) shape.strokeDash = style.strokeDash;
        if (style.dash) shape.dash = style.dash;
        nodes[sid] = shape;
        return [sid];
      }

      // Rotated/skewed rect -> lossless vector_path
      const sub: RawSubpath = {
        anchors: [
          { x, y },
          { x: x + w, y },
          { x: x + w, y: y + h },
          { x, y: y + h },
        ],
        closed: true,
      };
      const pid = nextId("path");
      const node = finalizeSubpathToVectorNode(pid, name, sub, ctm, style);
      if (!node) return [];
      nodes[pid] = node;
      return [pid];
    }

    if (el.tag === "circle" || el.tag === "ellipse") {
      const cx = parseFloat(el.attrs.cx ?? "0") || 0;
      const cy = parseFloat(el.attrs.cy ?? "0") || 0;
      const rx = el.tag === "circle" ? parseFloat(el.attrs.r ?? "0") || 0 : parseFloat(el.attrs.rx ?? "0") || 0;
      const ry = el.tag === "circle" ? rx : parseFloat(el.attrs.ry ?? "0") || 0;
      if (rx <= 0 || ry <= 0) return [];
      const style = resolvePaintAndStroke(resolved, ctm, "#000000");
      style.opacity = Math.max(0, Math.min(1, parentOpacity * style.opacity));
      const name = nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? (el.tag === "circle" ? "Circle" : "Ellipse");

      if (isAxisAligned(ctm)) {
        const [ox, oy] = applyMat(ctm, cx - rx, cy - ry);
        const sid = nextId("ellipse");
        const shape: ImportedBrushNode = {
          id: sid,
          type: "shape",
          kind: "ellipse",
          name,
          visible: true,
          locked: false,
          opacity: roundMm(style.opacity),
          creditIds: [],
          originMm: [roundMm(ox), roundMm(oy)],
          rotationDeg: 0,
          scale: 1,
          widthMm: roundMm(2 * rx * ctm[0]),
          heightMm: roundMm(2 * ry * ctm[3]),
          radiusMm: 0,
          fill: style.fill,
          stroke: style.stroke,
          strokePt: style.strokePt,
        };
        if (style.fillGradient) shape.fillGradient = style.fillGradient;
        if (style.strokeDash) shape.strokeDash = style.strokeDash;
        if (style.dash) shape.dash = style.dash;
        nodes[sid] = shape;
        return [sid];
      }

      // Kappa 4-anchor cubic circle/ellipse for skewed/rotated transforms
      const k = 0.5522847498;
      const sub: RawSubpath = {
        anchors: [
          { x: cx + rx, y: cy, inX: cx + rx, inY: cy - k * ry, outX: cx + rx, outY: cy + k * ry, smooth: true },
          { x: cx, y: cy + ry, inX: cx + k * rx, inY: cy + ry, outX: cx - k * rx, outY: cy + ry, smooth: true },
          { x: cx - rx, y: cy, inX: cx - rx, inY: cy + k * ry, outX: cx - rx, outY: cy - k * ry, smooth: true },
          { x: cx, y: cy - ry, inX: cx - k * rx, inY: cy - ry, outX: cx + k * rx, outY: cy - ry, smooth: true },
        ],
        closed: true,
      };
      const pid = nextId("path");
      const node = finalizeSubpathToVectorNode(pid, name, sub, ctm, style);
      if (!node) return [];
      nodes[pid] = node;
      return [pid];
    }

    if (el.tag === "line") {
      const x1 = parseFloat(el.attrs.x1 ?? "0") || 0;
      const y1 = parseFloat(el.attrs.y1 ?? "0") || 0;
      const x2 = parseFloat(el.attrs.x2 ?? "0") || 0;
      const y2 = parseFloat(el.attrs.y2 ?? "0") || 0;
      const style = resolvePaintAndStroke(resolved, ctm, null);
      style.opacity = Math.max(0, Math.min(1, parentOpacity * style.opacity));
      const [ax1, ay1] = applyMat(ctm, x1, y1);
      const [ax2, ay2] = applyMat(ctm, x2, y2);
      const sid = nextId("line");
      const shape: ImportedBrushNode = {
        id: sid,
        type: "shape",
        kind: "line",
        name: nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? "Line",
        visible: true,
        locked: false,
        opacity: roundMm(style.opacity),
        creditIds: [],
        originMm: [roundMm(ax1), roundMm(ay1)],
        rotationDeg: 0,
        scale: 1,
        widthMm: roundMm(ax2 - ax1),
        heightMm: roundMm(ay2 - ay1),
        radiusMm: 0,
        fill: null,
        stroke: style.stroke ?? "#000000",
        strokePt: style.strokePt > 0 ? style.strokePt : 0.75,
      };
      if (style.strokeDash) shape.strokeDash = style.strokeDash;
      if (style.dash) shape.dash = style.dash;
      nodes[sid] = shape;
      return [sid];
    }

    if (el.tag === "polyline" || el.tag === "polygon") {
      const nums = (el.attrs.points ?? "").match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/g)?.map(Number) ?? [];
      if (nums.length < 4) return [];
      const anchors: PathAnchor[] = [];
      for (let i = 0; i + 1 < nums.length; i += 2) {
        anchors.push({ x: nums[i], y: nums[i + 1] });
      }
      const closed = el.tag === "polygon";
      const style = resolvePaintAndStroke(resolved, ctm, closed ? "#000000" : null);
      style.opacity = Math.max(0, Math.min(1, parentOpacity * style.opacity));
      const pid = nextId("path");
      const node = finalizeSubpathToVectorNode(
        pid,
        nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? (closed ? "Polygon" : "Polyline"),
        { anchors, closed },
        ctm,
        style,
      );
      if (!node) return [];
      nodes[pid] = node;
      return [pid];
    }

    if (el.tag === "text") {
      const tx = parseFloat(el.attrs.x ?? "0") || 0;
      const ty = parseFloat(el.attrs.y ?? "0") || 0;
      const [ox, oy] = applyMat(ctm, tx, ty);
      const scaleMm = matScaleApprox(ctm);

      // Determine base font size from <text> or its first <tspan>
      let baseFontSizeStr = resolved["font-size"];
      if (!baseFontSizeStr) {
        const firstTspan = el.children.find((c): c is XmlElement => c.kind === "element" && c.tag === "tspan");
        if (firstTspan) {
          const tsStyle = resolveElementStyles(firstTspan, styleRules, resolved, tokens);
          baseFontSizeStr = tsStyle["font-size"];
        }
      }
      const baseFontUser = parseFontLengthUserUnits(baseFontSizeStr, 12);
      const fontPt = roundMm((baseFontUser * scaleMm) / PT_TO_MM);

      const anchorAttr = (resolved["text-anchor"] ?? "start").toLowerCase();
      const align: TextNode["align"] =
        anchorAttr === "middle" ? "center" : anchorAttr === "end" ? "right" : "left";

      const runs: Run[] = [];
      const collectRuns = (node: XmlElement, curStyles: Record<string, string>, tDepth = 0) => {
        if (tDepth > MAX_XML_DEPTH) return;
        for (const child of node.children) {
          if (child.kind === "text") {
            const text = child.text;
            if (!text) continue;
            const fw = (curStyles["font-weight"] ?? "").toLowerCase();
            const bold = fw === "bold" || fw === "bolder" || parseInt(fw, 10) >= 600;
            const italic = (curStyles["font-style"] ?? "").toLowerCase() === "italic";
            const dy = parseFloat(node.attrs.dy ?? "0") || 0;
            const baseline: Run["baseline"] = dy < -0.1 ? "super" : dy > 0.1 ? "sub" : "normal";
            const ink = normalizeColor(curStyles.fill) ?? "#000000";
            runs.push({ text, bold, italic, baseline, ink });
          } else if (child.tag === "tspan") {
            const tsResolved = resolveElementStyles(child, styleRules, curStyles, tokens);
            collectRuns(child, tsResolved, tDepth + 1);
          }
        }
      };
      collectRuns(el, resolved);

      const trimmedText = runs.map((r) => r.text).join("").trim();
      if (!trimmedText) return [];

      const rotRad = Math.atan2(ctm[1], ctm[0]);
      const rotationDeg = roundMm((rotRad * 180) / Math.PI);
      const tid = nextId("text");
      const textNode: TextNode = {
        id: tid,
        type: "text",
        name: nameOverride ?? el.attrs["data-name"] ?? el.attrs.id ?? trimmedText.slice(0, 32),
        visible: true,
        locked: false,
        opacity: roundMm(accOpacity),
        creditIds: [],
        originMm: [roundMm(ox), roundMm(oy)],
        rotationDeg: Math.abs(rotationDeg) < 0.01 ? 0 : rotationDeg,
        scale: 1,
        runs,
        fontPt: fontPt > 0 ? fontPt : 8,
        align,
      };
      nodes[tid] = textNode;
      return [tid];
    }

    return [];
  };

  // Walk root children (unwrapping FigSmith_Artboard if present)
  const rootStyles = resolveElementStyles(root, styleRules, {}, tokens);
  for (const child of root.children) {
    if (child.kind === "element") {
      rootIds.push(...convertElement(child, rootMat, rootStyles, 1));
    }
  }

  // Construct clean Layer list from top-level groups (or a single default layer for flat SVGs)
  const topGroups = rootIds.filter((id) => nodes[id]?.type === "group");
  if (topGroups.length > 0 && topGroups.length === rootIds.length) {
    for (let idx = 0; idx < topGroups.length; idx++) {
      const grp = nodes[topGroups[idx]] as GroupNode;
      layers.push({
        id: `layer-${idx + 1}`,
        name: grp.name,
        visible: grp.visible,
        locked: grp.locked,
        roots: [grp.id],
      });
    }
  } else {
    layers.push({
      id: "layer-1",
      name: roundtripMetadata?.title ? `${roundtripMetadata.title}` : "Imported Layer",
      visible: true,
      locked: false,
      roots: [...rootIds],
    });
  }

  return {
    nodes,
    rootIds,
    layers,
    sourceDimensionsMm: {
      widthMm: roundMm(widthMm),
      heightMm: roundMm(heightMm),
    },
    detectedDpi,
    detectedSourceApp,
    roundtripMetadata,
    warnings,
    droppedElements,
  };
}

// ============================================================================
// PART 4: Modern PDF-Compatible Adobe `.ai` Binary Vector Stream Extractor
// ============================================================================

function bytesToLatin1(bytes: Uint8Array, start = 0, end = bytes.length): string {
  let out = "";
  const chunk = 0x8000;
  for (let i = start; i < end; i += chunk) {
    out += String.fromCharCode(...bytes.subarray(i, Math.min(end, i + chunk)));
  }
  return out;
}

function findBytesIndex(haystack: Uint8Array, needle: Uint8Array, fromIndex = 0): number {
  const limit = haystack.length - needle.length;
  outer: for (let i = Math.max(0, fromIndex); i <= limit; i++) {
    for (let j = 0; j < needle.length; j++) {
      if (haystack[i + j] !== needle[j]) continue outer;
    }
    return i;
  }
  return -1;
}

class FlateBudgetExceededError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "FlateBudgetExceededError";
  }
}

async function decompressFlate(data: Uint8Array, maxBytes = MAX_FLATE_STREAM_BYTES): Promise<Uint8Array> {
  if (typeof DecompressionStream === "undefined") {
    throw new Error("DecompressionStream API unavailable for FlateDecode decompression.");
  }
  const budget = Math.max(0, Math.min(maxBytes, MAX_FLATE_STREAM_BYTES));
  const tryFormat = async (fmt: "deflate" | "deflate-raw"): Promise<Uint8Array> => {
    const ds = new DecompressionStream(fmt);
    const writer = ds.writable.getWriter();
    const copy = new Uint8Array(data.byteLength);
    copy.set(data);
    // Attach rejection handler so aborting mid-stream never leaks an unhandled rejection
    const writePromise = writer.write(copy).then(() => writer.close()).catch(() => {});
    const reader = ds.readable.getReader();
    const chunks: Uint8Array[] = [];
    let total = 0;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        if (value) {
          if (total + value.byteLength > budget) {
            await reader.cancel().catch(() => {});
            await writer.abort().catch(() => {});
            await writePromise;
            throw new FlateBudgetExceededError(
              `FlateDecode stream exceeded maximum decompressed size budget (${budget} bytes).`,
            );
          }
          chunks.push(value);
          total += value.byteLength;
        }
      }
    } catch (err) {
      await reader.cancel().catch(() => {});
      await writer.abort().catch(() => {});
      await writePromise;
      throw err;
    }
    await writePromise;
    const merged = new Uint8Array(total);
    let offset = 0;
    for (const c of chunks) {
      merged.set(c, offset);
      offset += c.byteLength;
    }
    return merged;
  };

  try {
    return await tryFormat("deflate");
  } catch (err) {
    if (err instanceof FlateBudgetExceededError) throw err;
    return await tryFormat("deflate-raw");
  }
}

interface PdfGraphicsState {
  ctm: Mat2D;
  fill: string;
  stroke: string;
  lineWidthPt: number;
  lineCap: PathLineCap;
  lineJoin: PathLineJoin;
  dash?: number[];
}

function cmykToHex(c: number, m: number, y: number, k: number): string {
  const r = 255 * (1 - c) * (1 - k);
  const g = 255 * (1 - m) * (1 - k);
  const b = 255 * (1 - y) * (1 - k);
  return rgbToHex(r, g, b);
}

function tokenizePdfContentStream(text: string): string[] {
  const tokens: string[] = [];
  let i = 0;
  const n = text.length;

  while (i < n && tokens.length < MAX_PDF_TOKENS) {
    const ch = text[i];
    // Whitespace
    if (ch === " " || ch === "\t" || ch === "\r" || ch === "\n" || ch === "\f" || ch === "\0") {
      i++;
      continue;
    }
    // PDF comment
    if (ch === "%") {
      while (i < n && text[i] !== "\n" && text[i] !== "\r") i++;
      continue;
    }
    // Literal string (...)
    if (ch === "(") {
      let depth = 1;
      const start = i++;
      while (i < n && depth > 0) {
        if (text[i] === "\\") i += 2;
        else if (text[i] === "(") {
          depth++;
          i++;
        } else if (text[i] === ")") {
          depth--;
          i++;
        } else i++;
      }
      tokens.push(text.slice(start, i));
      continue;
    }
    // Dictionary << ... >> or Hex string <...>
    if (ch === "<") {
      if (text[i + 1] === "<") {
        tokens.push("<<");
        i += 2;
      } else {
        const end = text.indexOf(">", i + 1);
        if (end < 0) break;
        tokens.push(text.slice(i, end + 1));
        i = end + 1;
      }
      continue;
    }
    if (ch === ">") {
      if (text[i + 1] === ">") {
        tokens.push(">>");
        i += 2;
      } else {
        // Consume stray single '>' delimiter so tokenizer never stalls
        i++;
      }
      continue;
    }
    // Explicitly consume stray delimiter chars ')', '{', '}' so tokenizer never stalls
    if (ch === ")" || ch === "{" || ch === "}") {
      i++;
      continue;
    }
    if (ch === "[" || ch === "]") {
      tokens.push(ch);
      i++;
      continue;
    }
    // Name /Foo
    if (ch === "/") {
      const start = i++;
      while (i < n && !/[\s()<>[\]{}/%]/.test(text[i])) i++;
      tokens.push(text.slice(start, i));
      continue;
    }
    // Number or operator keyword
    const start = i;
    while (i < n && !/[\s()<>[\]{}/%]/.test(text[i])) i++;
    if (i === start) {
      i++;
      continue;
    }
    tokens.push(text.slice(start, i));
  }
  return tokens;
}

function parsePdfVectorOperators(
  streamText: string,
  mediaBox: [number, number, number, number],
  idStart: number,
): VectorPathNodeSpec[] {
  const [mbX0, , , mbY1] = mediaBox;
  // Convert PDF points (y-up, origin at bottom-left) to FigSmith mm (y-down, origin at top-left)
  const pdfPtToFigSmithMm: Mat2D = [PT_TO_MM, 0, 0, -PT_TO_MM, -mbX0 * PT_TO_MM, mbY1 * PT_TO_MM];

  const tokens = tokenizePdfContentStream(streamText);
  const stack: PdfGraphicsState[] = [];
  let state: PdfGraphicsState = {
    ctm: IDENTITY,
    fill: "#000000",
    stroke: "#000000",
    lineWidthPt: 1,
    lineCap: "butt",
    lineJoin: "miter",
  };

  const operands: Array<number | string | number[]> = [];
  let subpaths: RawSubpath[] = [];
  let curSub: RawSubpath | null = null;
  let cx = 0;
  let cy = 0;
  let startX = 0;
  let startY = 0;
  const outNodes: VectorPathNodeSpec[] = [];
  let seq = idStart;

  const popNums = (count: number): number[] | null => {
    if (operands.length < count) return null;
    const slice = operands.slice(operands.length - count);
    if (!slice.every((v) => typeof v === "number" && Number.isFinite(v))) return null;
    operands.length -= count;
    return slice as number[];
  };

  const emitPaintedPaths = (doFill: boolean, doStroke: boolean, closeFirst: boolean) => {
    if (closeFirst && curSub) {
      curSub.closed = true;
    }
    const combinedMat = mulMat(pdfPtToFigSmithMm, state.ctm);
    const ctmScale = matScaleApprox(state.ctm);
    for (const sp of subpaths) {
      if (sp.anchors.length < 2) continue;
      seq += 1;
      const node = finalizeSubpathToVectorNode(`ai-path-${seq}`, `AI Path ${seq}`, sp, combinedMat, {
        fill: doFill ? state.fill : null,
        stroke: doStroke ? state.stroke : null,
        strokePt: doStroke ? state.lineWidthPt * ctmScale : 0,
        opacity: 1,
        dash: doStroke ? state.dash : undefined,
        lineCap: state.lineCap,
        lineJoin: state.lineJoin,
      });
      if (node) outNodes.push(node);
    }
    subpaths = [];
    curSub = null;
  };

  let inArray = false;
  let arrayBuf: number[] = [];

  for (const tok of tokens) {
    if (tok === "[") {
      inArray = true;
      arrayBuf = [];
      continue;
    }
    if (tok === "]") {
      inArray = false;
      operands.push(arrayBuf);
      continue;
    }
    if (inArray) {
      const num = Number(tok);
      if (Number.isFinite(num)) arrayBuf.push(num);
      continue;
    }
    if (/^[-+]?(?:\d+\.?\d*|\.\d+)$/.test(tok)) {
      operands.push(Number(tok));
      continue;
    }
    if (tok.startsWith("/") || tok.startsWith("(") || tok.startsWith("<")) {
      operands.push(tok);
      continue;
    }

    // Operator execution
    switch (tok) {
      case "q":
        stack.push({
          ...state,
          ctm: [...state.ctm] as Mat2D,
          dash: state.dash ? [...state.dash] : undefined,
        });
        operands.length = 0;
        break;
      case "Q":
        if (stack.length > 0) state = stack.pop()!;
        operands.length = 0;
        break;
      case "cm": {
        const nums = popNums(6);
        if (nums) state.ctm = mulMat(state.ctm, [nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]]);
        operands.length = 0;
        break;
      }
      case "w": {
        const nums = popNums(1);
        if (nums && nums[0] >= 0) state.lineWidthPt = nums[0];
        operands.length = 0;
        break;
      }
      case "J": {
        const nums = popNums(1);
        if (nums) state.lineCap = nums[0] === 1 ? "round" : nums[0] === 2 ? "square" : "butt";
        operands.length = 0;
        break;
      }
      case "j": {
        const nums = popNums(1);
        if (nums) state.lineJoin = nums[0] === 1 ? "round" : nums[0] === 2 ? "bevel" : "miter";
        operands.length = 0;
        break;
      }
      case "d": {
        if (operands.length >= 2) {
          const arr = operands[operands.length - 2];
          if (Array.isArray(arr) && arr.length > 0) {
            state.dash = arr.filter((v) => v > 0);
          } else {
            state.dash = undefined;
          }
        }
        operands.length = 0;
        break;
      }
      case "rg": {
        const nums = popNums(3);
        if (nums) state.fill = rgbToHex(nums[0] * 255, nums[1] * 255, nums[2] * 255);
        operands.length = 0;
        break;
      }
      case "RG": {
        const nums = popNums(3);
        if (nums) state.stroke = rgbToHex(nums[0] * 255, nums[1] * 255, nums[2] * 255);
        operands.length = 0;
        break;
      }
      case "g": {
        const nums = popNums(1);
        if (nums) {
          const g = nums[0] * 255;
          state.fill = rgbToHex(g, g, g);
        }
        operands.length = 0;
        break;
      }
      case "G": {
        const nums = popNums(1);
        if (nums) {
          const g = nums[0] * 255;
          state.stroke = rgbToHex(g, g, g);
        }
        operands.length = 0;
        break;
      }
      case "k": {
        const nums = popNums(4);
        if (nums) state.fill = cmykToHex(nums[0], nums[1], nums[2], nums[3]);
        operands.length = 0;
        break;
      }
      case "K": {
        const nums = popNums(4);
        if (nums) state.stroke = cmykToHex(nums[0], nums[1], nums[2], nums[3]);
        operands.length = 0;
        break;
      }
      case "m": {
        const nums = popNums(2);
        if (nums) {
          curSub = { anchors: [{ x: nums[0], y: nums[1] }], closed: false };
          subpaths.push(curSub);
          cx = startX = nums[0];
          cy = startY = nums[1];
        }
        operands.length = 0;
        break;
      }
      case "l": {
        const nums = popNums(2);
        if (nums) {
          if (!curSub) {
            curSub = { anchors: [{ x: cx, y: cy }], closed: false };
            subpaths.push(curSub);
          }
          curSub.anchors.push({ x: nums[0], y: nums[1] });
          cx = nums[0];
          cy = nums[1];
        }
        operands.length = 0;
        break;
      }
      case "c": {
        const nums = popNums(6);
        if (nums) {
          if (!curSub) {
            curSub = { anchors: [{ x: cx, y: cy }], closed: false };
            subpaths.push(curSub);
          }
          const prev = curSub.anchors[curSub.anchors.length - 1];
          prev.outX = nums[0];
          prev.outY = nums[1];
          curSub.anchors.push({ x: nums[4], y: nums[5], inX: nums[2], inY: nums[3] });
          cx = nums[4];
          cy = nums[5];
        }
        operands.length = 0;
        break;
      }
      case "v": {
        const nums = popNums(4);
        if (nums) {
          if (!curSub) {
            curSub = { anchors: [{ x: cx, y: cy }], closed: false };
            subpaths.push(curSub);
          }
          const prev = curSub.anchors[curSub.anchors.length - 1];
          prev.outX = cx;
          prev.outY = cy;
          curSub.anchors.push({ x: nums[2], y: nums[3], inX: nums[0], inY: nums[1] });
          cx = nums[2];
          cy = nums[3];
        }
        operands.length = 0;
        break;
      }
      case "y": {
        const nums = popNums(4);
        if (nums) {
          if (!curSub) {
            curSub = { anchors: [{ x: cx, y: cy }], closed: false };
            subpaths.push(curSub);
          }
          const prev = curSub.anchors[curSub.anchors.length - 1];
          prev.outX = nums[0];
          prev.outY = nums[1];
          curSub.anchors.push({ x: nums[2], y: nums[3], inX: nums[2], inY: nums[3] });
          cx = nums[2];
          cy = nums[3];
        }
        operands.length = 0;
        break;
      }
      case "re": {
        const nums = popNums(4);
        if (nums) {
          const [x, y, w, h] = nums;
          curSub = {
            anchors: [
              { x, y },
              { x: x + w, y },
              { x: x + w, y: y + h },
              { x, y: y + h },
            ],
            closed: true,
          };
          subpaths.push(curSub);
          cx = startX = x;
          cy = startY = y;
        }
        operands.length = 0;
        break;
      }
      case "h": {
        if (curSub) {
          curSub.closed = true;
          if (curSub.anchors.length > 1) {
            const first = curSub.anchors[0];
            const last = curSub.anchors[curSub.anchors.length - 1];
            if (Math.hypot(last.x - first.x, last.y - first.y) < 1e-4) {
              if (last.inX !== undefined && last.inY !== undefined) {
                first.inX = last.inX;
                first.inY = last.inY;
              }
              curSub.anchors.pop();
            }
          }
        }
        cx = startX;
        cy = startY;
        operands.length = 0;
        break;
      }
      case "S":
        emitPaintedPaths(false, true, false);
        operands.length = 0;
        break;
      case "s":
        emitPaintedPaths(false, true, true);
        operands.length = 0;
        break;
      case "f":
      case "F":
      case "f*":
        emitPaintedPaths(true, false, false);
        operands.length = 0;
        break;
      case "B":
      case "B*":
        emitPaintedPaths(true, true, false);
        operands.length = 0;
        break;
      case "b":
      case "b*":
        emitPaintedPaths(true, true, true);
        operands.length = 0;
        break;
      case "n":
        subpaths = [];
        curSub = null;
        operands.length = 0;
        break;
      default:
        // Non-path operators (text BT/ET/Tj, clipping W, color space cs/CS, XObject Do, etc.)
        operands.length = 0;
        break;
    }
  }

  return outNodes;
}

const STREAM_KW = new Uint8Array([0x73, 0x74, 0x72, 0x65, 0x61, 0x6d]); // "stream"
const ENDSTREAM_KW = new Uint8Array([0x65, 0x6e, 0x64, 0x73, 0x74, 0x72, 0x65, 0x61, 0x6d]); // "endstream"

/**
 * Inspect and extract editable vector paths from a modern PDF-compatible Adobe Illustrator `.ai`
 * binary file (uncompressed or `/FlateDecode` streams). Detects legacy non-PDF PostScript `.ai`
 * files and returns a clear actionable diagnostic message instead of throwing.
 */
export async function extractAdobeAiVectorStream(bytes: Uint8Array): Promise<AdobeAiExtractionResult> {
  if (!bytes || bytes.byteLength < 8) {
    return {
      ok: false,
      format: "unknown",
      isPdfCompatible: false,
      pdfVersion: null,
      mediaBoxPt: null,
      mediaBoxMm: null,
      nodes: [],
      streamsParsed: 0,
      flateStreamsDecompressed: 0,
      warnings: [],
      error: "File is empty or too short to be a valid Adobe Illustrator (.ai) document.",
    };
  }

  if (bytes.byteLength > MAX_AI_INPUT_BYTES) {
    return {
      ok: false,
      format: "unknown",
      isPdfCompatible: false,
      pdfVersion: null,
      mediaBoxPt: null,
      mediaBoxMm: null,
      nodes: [],
      streamsParsed: 0,
      flateStreamsDecompressed: 0,
      warnings: [],
      error: `Adobe Illustrator (.ai) file exceeds maximum allowed size (${Math.round(MAX_AI_INPUT_BYTES / (1024 * 1024))} MiB).`,
    };
  }

  const headText = bytesToLatin1(bytes, 0, Math.min(bytes.byteLength, 2048));
  const pdfMatch = /%PDF-(\d+\.\d+)/.exec(headText);

  if (!pdfMatch) {
    const isLegacyPs = /%!PS-Adobe/i.test(headText) || /Adobe Illustrator/i.test(headText);
    return {
      ok: false,
      format: isLegacyPs ? "legacy-postscript-ai" : "unknown",
      isPdfCompatible: false,
      pdfVersion: null,
      mediaBoxPt: null,
      mediaBoxMm: null,
      nodes: [],
      streamsParsed: 0,
      flateStreamsDecompressed: 0,
      warnings: [],
      error: isLegacyPs
        ? "Legacy non-PDF Adobe Illustrator (.ai) file detected (%!PS-Adobe). Open in Adobe Illustrator and re-save with 'Create PDF Compatible File' enabled, or export as SVG (File → Export → Export As → SVG)."
        : "Unrecognized binary format (missing %PDF- header). Export your figure as a PDF-compatible .ai file or SVG.",
    };
  }

  const pdfVersion = pdfMatch[1];
  const warnings: string[] = [];

  // Decode ONLY header + trailer slices (first & last 256 KiB) for /MediaBox instead of full-buffer Latin-1 stringification
  const SLICE_BYTES = 256 * 1024;
  const mediaBoxRe =
    /\/(?:MediaBox|CropBox|ArtBox)\s*\[\s*([-+]?[0-9.]+)\s+([-+]?[0-9.]+)\s+([-+]?[0-9.]+)\s+([-+]?[0-9.]+)\s*\]/;
  const headSlice = bytesToLatin1(bytes, 0, Math.min(bytes.byteLength, SLICE_BYTES));
  let boxMatch = mediaBoxRe.exec(headSlice);
  if (!boxMatch && bytes.byteLength > SLICE_BYTES) {
    const tailStart = Math.max(SLICE_BYTES, bytes.byteLength - SLICE_BYTES);
    const tailSlice = bytesToLatin1(bytes, tailStart, bytes.byteLength);
    boxMatch = mediaBoxRe.exec(tailSlice);
  }
  const mediaBoxPt: [number, number, number, number] = boxMatch
    ? [Number(boxMatch[1]), Number(boxMatch[2]), Number(boxMatch[3]), Number(boxMatch[4])]
    : [0, 0, mmToIllustratorPt(183), mmToIllustratorPt(120)];

  if (!boxMatch) {
    warnings.push("No /MediaBox found in .ai PDF container; defaulted to 183 x 120 mm.");
  }

  const widthPt = Math.abs(mediaBoxPt[2] - mediaBoxPt[0]);
  const heightPt = Math.abs(mediaBoxPt[3] - mediaBoxPt[1]);
  const mediaBoxMm = {
    widthMm: roundMm(illustratorPtToMm(widthPt)),
    heightMm: roundMm(illustratorPtToMm(heightPt)),
  };

  // Iterate over all `stream ... endstream` payloads
  const nodes: VectorPathNodeSpec[] = [];
  let streamsParsed = 0;
  let flateStreamsDecompressed = 0;
  let totalDecompressedBytes = 0;
  let searchPos = 0;
  let sawNoPdfStub = false;

  while (searchPos < bytes.byteLength) {
    const sIdx = findBytesIndex(bytes, STREAM_KW, searchPos);
    if (sIdx < 0) break;

    // Ensure "stream" is not part of "endstream" or another identifier
    if (sIdx > 0 && /[A-Za-z0-9_]/.test(String.fromCharCode(bytes[sIdx - 1]))) {
      searchPos = sIdx + STREAM_KW.length;
      continue;
    }

    // Stream data begins immediately after \r\n or \n following "stream"
    let dataStart = sIdx + STREAM_KW.length;
    if (bytes[dataStart] === 0x0d && bytes[dataStart + 1] === 0x0a) dataStart += 2;
    else if (bytes[dataStart] === 0x0a || bytes[dataStart] === 0x0d) dataStart += 1;
    else {
      searchPos = dataStart;
      continue;
    }

    // Inspect the preceding object dictionary (up to 1024 bytes back)
    const dictStart = Math.max(0, sIdx - 1024);
    const dictSlice = bytesToLatin1(bytes, dictStart, sIdx);
    const lastDictOpen = dictSlice.lastIndexOf("<<");
    const dictText = lastDictOpen >= 0 ? dictSlice.slice(lastDictOpen) : dictSlice;

    // Determine end of stream using immediate /Length or scanning for `endstream`
    const lengthMatch = /\/Length\s+(\d+)\b(?!\s+\d+\s+R)/.exec(dictText);
    let dataEnd = -1;
    if (lengthMatch) {
      const declaredLen = Number(lengthMatch[1]);
      if (declaredLen >= 0 && dataStart + declaredLen <= bytes.byteLength) {
        dataEnd = dataStart + declaredLen;
      }
    }
    if (dataEnd < 0) {
      const eIdx = findBytesIndex(bytes, ENDSTREAM_KW, dataStart);
      if (eIdx < 0) break;
      dataEnd = eIdx;
      while (dataEnd > dataStart && (bytes[dataEnd - 1] === 0x0a || bytes[dataEnd - 1] === 0x0d)) {
        dataEnd--;
      }
    }

    const nextEndstream = findBytesIndex(bytes, ENDSTREAM_KW, dataEnd);
    searchPos = nextEndstream >= 0 ? nextEndstream + ENDSTREAM_KW.length : dataEnd + 1;

    // Skip non-vector streams (raster images, XMP XML, embedded fonts, ICC profiles, private AI blobs)
    if (
      /\/Subtype\s*\/(?:Image|XML|Type1C|CIDFontType0C|OpenType)\b/.test(dictText) ||
      /\/(?:FontFile|FontFile2|FontFile3|Length1|AIMetaData|AIPrivateData)\b/.test(dictText) ||
      (/\/N\s+[134]\b/.test(dictText) && !/\/Subtype\s*\/Form\b/.test(dictText))
    ) {
      continue;
    }

    const rawSlice = bytes.subarray(dataStart, dataEnd);
    const isFlate = /\/Filter\s*(?:\[\s*)?\/FlateDecode\b/.test(dictText);
    let decodedText: string;

    const remainingBudget = MAX_TOTAL_DECOMPRESSED_BYTES - totalDecompressedBytes;
    if (remainingBudget <= 0) {
      warnings.push("Reached maximum total decompressed byte budget; skipped remaining streams.");
      break;
    }

    if (isFlate) {
      try {
        const streamCap = Math.min(MAX_FLATE_STREAM_BYTES, remainingBudget);
        const inflated = await decompressFlate(rawSlice, streamCap);
        totalDecompressedBytes += inflated.byteLength;
        flateStreamsDecompressed += 1;
        decodedText = bytesToLatin1(inflated);
      } catch (err) {
        warnings.push(`Skipped undecodable FlateDecode stream: ${err instanceof Error ? err.message : String(err)}`);
        continue;
      }
    } else if (/\/Filter\b/.test(dictText)) {
      warnings.push("Skipped stream with unsupported PDF filter.");
      continue;
    } else {
      if (rawSlice.byteLength > Math.min(MAX_FLATE_STREAM_BYTES, remainingBudget)) {
        warnings.push("Skipped oversized raw PDF stream exceeding safety byte budget.");
        continue;
      }
      totalDecompressedBytes += rawSlice.byteLength;
      decodedText = bytesToLatin1(rawSlice);
    }

    if (/saved without PDF Content/i.test(decodedText)) {
      sawNoPdfStub = true;
    }

    streamsParsed += 1;
    const parsed = parsePdfVectorOperators(decodedText, mediaBoxPt, nodes.length);
    nodes.push(...parsed);
  }

  if (sawNoPdfStub && nodes.length === 0) {
    return {
      ok: false,
      format: "pdf-without-content",
      isPdfCompatible: false,
      pdfVersion,
      mediaBoxPt,
      mediaBoxMm,
      nodes: [],
      streamsParsed,
      flateStreamsDecompressed,
      warnings,
      error:
        "This Adobe Illustrator (.ai) file was saved without PDF Content. Re-save in Illustrator with 'Create PDF Compatible File' checked, or export as SVG.",
    };
  }

  return {
    ok: true,
    format: "pdf-compatible-ai",
    isPdfCompatible: true,
    pdfVersion,
    mediaBoxPt,
    mediaBoxMm,
    nodes,
    streamsParsed,
    flateStreamsDecompressed,
    warnings,
  };
}
