// Universal Scientific Data & Figure Importer (Browser Web Studio & Desktop).
// Pure TypeScript, zero runtime dependencies:
// - File-type router (magic bytes + extension + content heuristics)
// - Pure-TS TIFF decoder (Uncompressed, PackBits, LZW + Horizontal Predictor; 8/16-bit Grayscale/RGB/RGBA/Palette; DPI tags) -> PNG data URL
// - EPS PostScript vector importer -> editable FigSmith vector_path nodes
// - Scientific tabular data (CSV / TSV / JSON) parser -> 4 publication-grade editable vector plots
// - PDF metadata & page geometry inspector

import { crc32 } from "../motion/zipStore";
import type { GroupNode, Hex, Paint, Point, Run, SceneNode, ShapeNode, TextNode } from "../scene/types";
import {
  importVectorPdf,
  type PdfSceneNode,
  type PdfVectorImportOptions,
} from "./pdfVectorImport";

export const PT_TO_MM = 25.4 / 72;
export const MM_TO_PT = 72 / 25.4;

// Security & DoS guardrails
export const MAX_TIFF_SIDE = 16_384;
export const MAX_TIFF_PIXELS = 64_000_000; // <= 256 MiB RGBA
const MAX_TIFF_TAG_COUNT = 65_536;
const MAX_TIFF_STRIP_ARRAY_COUNT = 1_048_576;
const MAX_TIFF_PAGES = 1024;
export const MAX_EPS_INPUT_BYTES = 32 * 1024 * 1024;
export const MAX_EPS_GSTACK_DEPTH = 128;
export const MAX_EPS_NODES = 50_000;
export const MAX_TABULAR_INPUT_BYTES = 20 * 1024 * 1024;
export const MAX_TABULAR_ROWS = 50_000;
export const MAX_TABULAR_COLS = 500;
const MAX_PLOT_POINTS = 5_000;
const MAX_HEATMAP_CELLS = 4_000;

const DANGEROUS_TABULAR_KEYS = new Set([
  "__proto__",
  "constructor",
  "prototype",
  "toString",
  "valueOf",
  "__defineGetter__",
  "__defineSetter__",
  "__lookupGetter__",
  "__lookupSetter__",
]);

// ---- VectorPath AST (matches PRO_EXPANSION_CONTRACT.md §2) ----

export interface PathAnchor {
  x: number;
  y: number;
  inX?: number;
  inY?: number;
  outX?: number;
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

export type ImportedSceneNode = SceneNode | VectorPathNodeSpec;

// ---- Shared Helpers ----

const utf8Decoder = new TextDecoder("utf-8", { fatal: false });
const utf8Encoder = new TextEncoder();

function toBytes(input?: Uint8Array | ArrayBuffer | string): Uint8Array | null {
  if (input === undefined || input === null) return null;
  if (input instanceof Uint8Array) return input;
  if (input instanceof ArrayBuffer) return new Uint8Array(input);
  return utf8Encoder.encode(input);
}

function round3(v: number): number {
  if (!Number.isFinite(v)) return 0;
  const r = Math.round(v * 1000) / 1000;
  return Object.is(r, -0) ? 0 : r;
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function rgbToHex(r: number, g: number, b: number): Hex {
  const c = (x: number) => clamp(Math.round(x * 255), 0, 255).toString(16).padStart(2, "0").toUpperCase();
  return `#${c(r)}${c(g)}${c(b)}`;
}

function cmykToHex(c: number, m: number, y: number, k: number): Hex {
  const cc = clamp(c, 0, 1);
  const mm = clamp(m, 0, 1);
  const yy = clamp(y, 0, 1);
  const kk = clamp(k, 0, 1);
  const r = (1 - cc) * (1 - kk);
  const g = (1 - mm) * (1 - kk);
  const b = (1 - yy) * (1 - kk);
  return rgbToHex(r, g, b);
}

const BASE64_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

function bytesToBase64(bytes: Uint8Array): string {
  let out = "";
  const len = bytes.length;
  for (let i = 0; i < len; i += 3) {
    const a = bytes[i];
    const b = i + 1 < len ? bytes[i + 1] : 0;
    const c = i + 2 < len ? bytes[i + 2] : 0;
    const triplet = (a << 16) | (b << 8) | c;
    out += BASE64_CHARS[(triplet >>> 18) & 0x3f];
    out += BASE64_CHARS[(triplet >>> 12) & 0x3f];
    out += i + 1 < len ? BASE64_CHARS[(triplet >>> 6) & 0x3f] : "=";
    out += i + 2 < len ? BASE64_CHARS[triplet & 0x3f] : "=";
  }
  return out;
}

// ---- 1. File-Type Router ----

export type ImportKind =
  | "figsmith"
  | "figsmithz"
  | "svg"
  | "ai"
  | "pdf"
  | "eps"
  | "png"
  | "jpeg"
  | "webp"
  | "tiff"
  | "csv"
  | "tsv"
  | "json"
  | "unknown";

export type ImportCategory = "project" | "vector" | "raster" | "document" | "tabular" | "unknown";

export interface ImportDetectionResult {
  kind: ImportKind;
  category: ImportCategory;
  mime: string;
  extension: string;
  confidence: "magic" | "extension" | "heuristic" | "none";
}

const KIND_META: Record<ImportKind, { category: ImportCategory; mime: string }> = {
  figsmith: { category: "project", mime: "application/vnd.figsmith+json" },
  figsmithz: { category: "project", mime: "application/vnd.figsmith+zip" },
  svg: { category: "vector", mime: "image/svg+xml" },
  ai: { category: "vector", mime: "application/postscript" },
  pdf: { category: "document", mime: "application/pdf" },
  eps: { category: "vector", mime: "application/postscript" },
  png: { category: "raster", mime: "image/png" },
  jpeg: { category: "raster", mime: "image/jpeg" },
  webp: { category: "raster", mime: "image/webp" },
  tiff: { category: "raster", mime: "image/tiff" },
  csv: { category: "tabular", mime: "text/csv" },
  tsv: { category: "tabular", mime: "text/tab-separated-values" },
  json: { category: "tabular", mime: "application/json" },
  unknown: { category: "unknown", mime: "application/octet-stream" },
};

const EXT_MAP: Record<string, ImportKind> = {
  figsmith: "figsmith",
  figsmithz: "figsmithz",
  svg: "svg",
  ai: "ai",
  pdf: "pdf",
  eps: "eps",
  epsf: "eps",
  epsi: "eps",
  png: "png",
  jpg: "jpeg",
  jpeg: "jpeg",
  webp: "webp",
  tif: "tiff",
  tiff: "tiff",
  csv: "csv",
  tsv: "tsv",
  tab: "tsv",
  json: "json",
};

function makeDetection(kind: ImportKind, extension: string, confidence: ImportDetectionResult["confidence"]): ImportDetectionResult {
  const meta = KIND_META[kind];
  return { kind, category: meta.category, mime: meta.mime, extension, confidence };
}

function extractExtension(fileName: string): string {
  const base = fileName.split(/[\\/]/).pop() ?? "";
  const idx = base.lastIndexOf(".");
  if (idx <= 0 || idx === base.length - 1) return "";
  return base.slice(idx + 1).toLowerCase();
}

function startsWithBytes(buf: Uint8Array, sig: number[], offset = 0): boolean {
  if (buf.length < offset + sig.length) return false;
  for (let i = 0; i < sig.length; i++) {
    if (buf[offset + i] !== sig[i]) return false;
  }
  return true;
}

/** Detect scientific figure or tabular data format from file name and/or leading bytes. */
export function detectImportKind(fileName: string, bytes?: Uint8Array | ArrayBuffer | string): ImportDetectionResult {
  const ext = extractExtension(fileName);
  const buf = toBytes(bytes);

  if (buf && buf.length >= 2) {
    // PNG: 89 50 4E 47 0D 0A 1A 0A
    if (startsWithBytes(buf, [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])) {
      return makeDetection("png", ext, "magic");
    }
    // JPEG: FF D8 FF
    if (startsWithBytes(buf, [0xff, 0xd8, 0xff])) {
      return makeDetection("jpeg", ext, "magic");
    }
    // WebP: RIFF....WEBP
    if (buf.length >= 12 && startsWithBytes(buf, [0x52, 0x49, 0x46, 0x46]) && startsWithBytes(buf, [0x57, 0x45, 0x42, 0x50], 8)) {
      return makeDetection("webp", ext, "magic");
    }
    // TIFF: II*\0 (LE), MM\0* (BE), or BigTIFF II+\0 / MM\0+
    if (
      startsWithBytes(buf, [0x49, 0x49, 0x2a, 0x00]) ||
      startsWithBytes(buf, [0x4d, 0x4d, 0x00, 0x2a]) ||
      startsWithBytes(buf, [0x49, 0x49, 0x2b, 0x00]) ||
      startsWithBytes(buf, [0x4d, 0x4d, 0x00, 0x2b])
    ) {
      return makeDetection("tiff", ext, "magic");
    }
    // DOS EPS binary wrapper: C5 D0 D3 C6
    if (startsWithBytes(buf, [0xc5, 0xd0, 0xd3, 0xc6])) {
      return makeDetection(ext === "ai" ? "ai" : "eps", ext, "magic");
    }
    // ZIP container: PK\x03\x04
    if (startsWithBytes(buf, [0x50, 0x4b, 0x03, 0x04])) {
      if (ext === "figsmithz" || ext === "figsmith") {
        return makeDetection("figsmithz", ext, "magic");
      }
    }

    // Text-headed binary/vector/data formats
    const head = utf8Decoder.decode(buf.subarray(0, Math.min(buf.length, 4096)));
    const trimmed = head.replace(/^\uFEFF/, "").trimStart();

    if (trimmed.startsWith("%PDF-")) {
      if (ext === "ai") return makeDetection("ai", ext, "magic");
      return makeDetection("pdf", ext, "magic");
    }
    if (trimmed.startsWith("%!PS-Adobe") || trimmed.startsWith("%!PS")) {
      if (ext === "ai" || trimmed.includes("Adobe Illustrator")) {
        return makeDetection(ext === "eps" ? "eps" : "ai", ext, "magic");
      }
      return makeDetection("eps", ext, "magic");
    }
    if (trimmed.startsWith("<svg") || (trimmed.startsWith("<?xml") && /<svg[\s>]/i.test(trimmed))) {
      return makeDetection("svg", ext, "magic");
    }
    if (trimmed.startsWith("{") || trimmed.startsWith("[")) {
      if (ext === "figsmith" || (trimmed.includes('"schemaVersion"') && trimmed.includes("figsmith-v1"))) {
        return makeDetection("figsmith", ext, "magic");
      }
      if (ext === "json" || trimmed.startsWith("[") || trimmed.includes(":")) {
        return makeDetection("json", ext, "heuristic");
      }
    }
  }

  if (ext && ext in EXT_MAP) {
    return makeDetection(EXT_MAP[ext], ext, "extension");
  }

  // Last-resort text heuristic for extensionless CSV/TSV
  if (buf && buf.length > 0) {
    const sample = utf8Decoder.decode(buf.subarray(0, Math.min(buf.length, 2048)));
    const firstLine = sample.split(/\r?\n/)[0] ?? "";
    if (firstLine.includes("\t")) return makeDetection("tsv", ext, "heuristic");
    if (firstLine.includes(",")) return makeDetection("csv", ext, "heuristic");
  }

  return makeDetection("unknown", ext, "none");
}

// ---- 2. Pure-TS TIFF Decoder + Pure-TS PNG Encoder ----

export interface DecodedTiff {
  width: number;
  height: number;
  rgba: Uint8ClampedArray;
  bitsPerSample: number;
  samplesPerPixel: number;
  photometric: number;
  compression: number;
  xDpi: number | null;
  yDpi: number | null;
  physicalWidthMm: number | null;
  physicalHeightMm: number | null;
  pageCount: number;
}

export interface DecodedTiffPng extends DecodedTiff {
  pngBytes: Uint8Array;
  dataUrl: string;
}

export interface DecodeTiffOptions {
  /** If true and image is 16-bit, auto-scale using observed min/max (useful for 12-bit microscopy cameras). Default false (exact >> 8). */
  normalize16Bit?: boolean;
}

const TIFF_TYPE_SIZES: Record<number, number> = {
  1: 1, // BYTE
  2: 1, // ASCII
  3: 2, // SHORT
  4: 4, // LONG
  5: 8, // RATIONAL
  6: 1, // SBYTE
  7: 1, // UNDEFINED
  8: 2, // SSHORT
  9: 4, // SLONG
  10: 8, // SRATIONAL
  11: 4, // FLOAT
  12: 8, // DOUBLE
};

function readTiffValues(
  view: DataView,
  bytes: Uint8Array,
  little: boolean,
  type: number,
  count: number,
  valueOffsetPos: number,
  maxCount = MAX_TIFF_TAG_COUNT,
): number[] {
  if (count > maxCount) {
    throw new Error(`Invalid TIFF tag value count ${count} (exceeds safety cap ${maxCount})`);
  }
  const unitSize = TIFF_TYPE_SIZES[type] ?? 1;
  const totalBytes = unitSize * count;
  if (!Number.isFinite(totalBytes) || totalBytes > bytes.length) return [];
  const dataOffset = totalBytes <= 4 ? valueOffsetPos : view.getUint32(valueOffsetPos, little);
  if (dataOffset < 0 || dataOffset > bytes.length - totalBytes) return [];
  const out: number[] = [];
  for (let i = 0; i < count; i++) {
    const pos = dataOffset + i * unitSize;
    switch (type) {
      case 1:
      case 2:
      case 7:
        out.push(view.getUint8(pos));
        break;
      case 3:
        out.push(view.getUint16(pos, little));
        break;
      case 4:
        out.push(view.getUint32(pos, little));
        break;
      case 5: {
        const num = view.getUint32(pos, little);
        const den = view.getUint32(pos + 4, little);
        out.push(den === 0 ? 0 : num / den);
        break;
      }
      case 6:
        out.push(view.getInt8(pos));
        break;
      case 8:
        out.push(view.getInt16(pos, little));
        break;
      case 9:
        out.push(view.getInt32(pos, little));
        break;
      case 10: {
        const num = view.getInt32(pos, little);
        const den = view.getInt32(pos + 4, little);
        out.push(den === 0 ? 0 : num / den);
        break;
      }
      case 11:
        out.push(view.getFloat32(pos, little));
        break;
      case 12:
        out.push(view.getFloat64(pos, little));
        break;
      default:
        out.push(0);
    }
  }
  return out;
}

/** Decode TIFF PackBits (compression tag 32773). */
function decodePackBits(src: Uint8Array, expectedBytes: number): Uint8Array {
  const out = new Uint8Array(expectedBytes);
  let si = 0;
  let di = 0;
  while (si < src.length && di < expectedBytes) {
    const raw = src[si++];
    const n = raw > 127 ? raw - 256 : raw; // signed int8
    if (n >= 0) {
      const count = n + 1;
      for (let i = 0; i < count && si < src.length && di < expectedBytes; i++) {
        out[di++] = src[si++];
      }
    } else if (n >= -127) {
      const count = 1 - n;
      const val = si < src.length ? src[si++] : 0;
      for (let i = 0; i < count && di < expectedBytes; i++) {
        out[di++] = val;
      }
    }
    // n === -128 is a no-op
  }
  return out;
}

/** Decode TIFF 6.0 MSB-first LZW (compression tag 5, early-change by 1). */
function decodeTiffLzw(src: Uint8Array, expectedBytes: number): Uint8Array {
  const CLEAR_CODE = 256;
  const EOI_CODE = 257;
  const MAX_DICT = 4096;

  const prefix = new Int32Array(MAX_DICT);
  const suffix = new Uint8Array(MAX_DICT);
  const stack = new Uint8Array(MAX_DICT);

  let bitPos = 0;
  const totalBits = src.length * 8;

  const readCode = (width: number): number => {
    if (bitPos + width > totalBits) return EOI_CODE;
    let acc = 0;
    let remaining = width;
    while (remaining > 0) {
      const byteIdx = bitPos >>> 3;
      const bitOffset = bitPos & 7;
      const avail = 8 - bitOffset;
      const take = remaining < avail ? remaining : avail;
      const mask = (1 << take) - 1;
      const shift = avail - take;
      acc = (acc << take) | ((src[byteIdx] >>> shift) & mask);
      bitPos += take;
      remaining -= take;
    }
    return acc;
  };

  const out = new Uint8Array(expectedBytes);
  let di = 0;
  let codeSize = 9;
  let nextCode = 258;
  let oldCode = -1;
  let firstChar = 0;

  const resetTable = () => {
    prefix.fill(-1);
    for (let i = 0; i < 256; i++) {
      suffix[i] = i;
    }
    codeSize = 9;
    nextCode = 258;
    oldCode = -1;
  };

  resetTable();

  while (di < expectedBytes) {
    const code = readCode(codeSize);
    if (code === EOI_CODE) break;
    if (code === CLEAR_CODE) {
      resetTable();
      let first = readCode(codeSize);
      while (first === CLEAR_CODE) {
        first = readCode(codeSize);
      }
      if (first === EOI_CODE) break;
      if (first >= 256) {
        throw new Error(`Corrupt TIFF LZW stream: invalid code ${first} after CLEAR_CODE`);
      }
      if (di < expectedBytes) {
        out[di++] = first;
      }
      oldCode = first;
      firstChar = first & 0xff;
      continue;
    }

    if (code > nextCode) {
      throw new Error(`Corrupt TIFF LZW stream: out-of-range code ${code} > ${nextCode}`);
    }

    let inCode = code;
    let sp = 0;
    if (code === nextCode) {
      if (oldCode < 0) {
        throw new Error("Corrupt TIFF LZW stream: KwKwK code before first literal");
      }
      stack[sp++] = firstChar;
      inCode = oldCode;
    }

    while (inCode >= 256) {
      if (sp >= MAX_DICT - 1) {
        throw new Error("Corrupt TIFF LZW stream: dictionary stack overflow");
      }
      stack[sp++] = suffix[inCode];
      inCode = prefix[inCode];
      if (inCode < 0) {
        throw new Error("Corrupt TIFF LZW stream: broken dictionary chain");
      }
    }
    firstChar = inCode & 0xff;
    stack[sp++] = firstChar;

    while (sp > 0 && di < expectedBytes) {
      out[di++] = stack[--sp];
    }

    if (oldCode >= 0 && nextCode < MAX_DICT) {
      prefix[nextCode] = oldCode;
      suffix[nextCode] = firstChar;
      nextCode++;
      // TIFF LZW early-change rule: bump bit width one entry early
      if (nextCode === 511) codeSize = 10;
      else if (nextCode === 1023) codeSize = 11;
      else if (nextCode === 2047) codeSize = 12;
    }
    oldCode = code;
  }

  return out;
}

function undoHorizontalPredictor(
  stripBytes: Uint8Array,
  width: number,
  rows: number,
  samplesPerPixel: number,
  bitsPerSample: number,
  little: boolean,
): void {
  if (bitsPerSample === 8) {
    const rowStride = width * samplesPerPixel;
    for (let r = 0; r < rows; r++) {
      const base = r * rowStride;
      for (let i = samplesPerPixel; i < rowStride; i++) {
        stripBytes[base + i] = (stripBytes[base + i] + stripBytes[base + i - samplesPerPixel]) & 0xff;
      }
    }
  } else if (bitsPerSample === 16) {
    const view = new DataView(stripBytes.buffer, stripBytes.byteOffset, stripBytes.byteLength);
    const rowSamples = width * samplesPerPixel;
    for (let r = 0; r < rows; r++) {
      const rowByteOffset = r * rowSamples * 2;
      for (let i = samplesPerPixel; i < rowSamples; i++) {
        const curOff = rowByteOffset + i * 2;
        const prevOff = rowByteOffset + (i - samplesPerPixel) * 2;
        const sum = (view.getUint16(curOff, little) + view.getUint16(prevOff, little)) & 0xffff;
        view.setUint16(curOff, sum, little);
      }
    }
  }
}

/** Decode an uncompressed, PackBits, or LZW 8/16-bit Grayscale/RGB/RGBA/Palette TIFF into RGBA pixels + physical DPI metadata. */
export function decodeTiff(input: Uint8Array | ArrayBuffer, opts: DecodeTiffOptions = {}): DecodedTiff {
  const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
  if (bytes.length < 8) {
    throw new Error("Invalid TIFF: file too short");
  }

  let little: boolean;
  if (bytes[0] === 0x49 && bytes[1] === 0x49) little = true;
  else if (bytes[0] === 0x4d && bytes[1] === 0x4d) little = false;
  else throw new Error("Invalid TIFF: missing II/MM byte-order marker");

  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const magic = view.getUint16(2, little);
  if (magic !== 42) {
    throw new Error(`Unsupported TIFF magic ${magic} (only classic TIFF 42 is supported)`);
  }

  const firstIfdOffset = view.getUint32(4, little);
  if (firstIfdOffset === 0 || firstIfdOffset + 2 > bytes.length) {
    throw new Error("Invalid TIFF: missing first IFD");
  }

  // Count pages by walking IFD chain (guarded against cycles & excessive depth)
  let pageCount = 0;
  let curIfd = firstIfdOffset;
  const visited = new Set<number>();
  while (curIfd > 0 && curIfd + 2 <= bytes.length && !visited.has(curIfd) && pageCount < MAX_TIFF_PAGES) {
    visited.add(curIfd);
    pageCount++;
    const numEntries = view.getUint16(curIfd, little);
    const nextPtrPos = curIfd + 2 + numEntries * 12;
    if (nextPtrPos + 4 > bytes.length) break;
    curIfd = view.getUint32(nextPtrPos, little);
  }

  // Parse IFD0 tags
  const entryCount = view.getUint16(firstIfdOffset, little);
  const tags = new Map<number, number[]>();
  for (let i = 0; i < entryCount; i++) {
    const off = firstIfdOffset + 2 + i * 12;
    if (off + 12 > bytes.length) break;
    const tag = view.getUint16(off, little);
    const type = view.getUint16(off + 2, little);
    const count = view.getUint32(off + 4, little);
    const maxCount = tag === 273 || tag === 279 ? MAX_TIFF_STRIP_ARRAY_COUNT : MAX_TIFF_TAG_COUNT;
    tags.set(tag, readTiffValues(view, bytes, little, type, count, off + 8, maxCount));
  }

  const width = tags.get(256)?.[0] ?? 0;
  const height = tags.get(257)?.[0] ?? 0;
  if (width <= 0 || height <= 0 || width > MAX_TIFF_SIDE || height > MAX_TIFF_SIDE) {
    throw new Error(`Invalid TIFF dimensions: ${width}x${height} (max allowed ${MAX_TIFF_SIDE}x${MAX_TIFF_SIDE})`);
  }
  const totalPixels = width * height;
  if (!Number.isSafeInteger(totalPixels) || totalPixels > MAX_TIFF_PIXELS) {
    throw new Error(`TIFF image pixel count (${totalPixels}) exceeds maximum allowed (${MAX_TIFF_PIXELS})`);
  }

  const bpsList = tags.get(258) ?? [8];
  const bitsPerSample = bpsList[0] ?? 8;
  if (bitsPerSample !== 8 && bitsPerSample !== 16) {
    throw new Error(`Unsupported TIFF BitsPerSample: ${bitsPerSample} (expected 8 or 16)`);
  }

  const compression = tags.get(259)?.[0] ?? 1;
  const photometric = tags.get(262)?.[0] ?? 1;
  const stripOffsets = tags.get(273) ?? [];
  const samplesPerPixel = tags.get(277)?.[0] ?? (photometric === 2 ? 3 : 1);
  if (!Number.isInteger(samplesPerPixel) || samplesPerPixel < 1 || samplesPerPixel > 4) {
    throw new Error(`Unsupported TIFF SamplesPerPixel: ${samplesPerPixel} (expected 1..4)`);
  }
  const rowsPerStrip = tags.get(278)?.[0] ?? height;
  if (!Number.isFinite(rowsPerStrip) || rowsPerStrip < 1) {
    throw new Error(`Invalid TIFF RowsPerStrip: ${rowsPerStrip} (must be >= 1)`);
  }
  const stripByteCounts = tags.get(279) ?? [];
  const planarConfig = tags.get(284)?.[0] ?? 1;
  const predictor = tags.get(317)?.[0] ?? 1;
  const colorMap = tags.get(320);

  // Resolution / DPI metadata
  const xResRaw = tags.get(282)?.[0] ?? null;
  const yResRaw = tags.get(283)?.[0] ?? null;
  const resUnit = tags.get(296)?.[0] ?? 2; // TIFF default is 2 (inch)
  let xDpi: number | null = null;
  let yDpi: number | null = null;
  if (xResRaw && xResRaw > 0) {
    xDpi = resUnit === 3 ? round3(xResRaw * 2.54) : resUnit === 2 ? round3(xResRaw) : null;
  }
  if (yResRaw && yResRaw > 0) {
    yDpi = resUnit === 3 ? round3(yResRaw * 2.54) : resUnit === 2 ? round3(yResRaw) : null;
  }
  const physicalWidthMm = xDpi && xDpi > 0 ? round3((width / xDpi) * 25.4) : null;
  const physicalHeightMm = yDpi && yDpi > 0 ? round3((height / yDpi) * 25.4) : null;

  if (stripOffsets.length === 0) {
    throw new Error("Invalid TIFF: missing StripOffsets (tag 273)");
  }

  const bytesPerSample = bitsPerSample / 8;
  const maxRawBytes = MAX_TIFF_PIXELS * 8;
  if (totalPixels * samplesPerPixel * bytesPerSample > maxRawBytes) {
    throw new Error("TIFF decoded buffer exceeds maximum safety memory budget.");
  }
  const stripsPerPlane = Math.ceil(height / rowsPerStrip);
  const rawSamples = bitsPerSample === 16 ? new Uint16Array(totalPixels * samplesPerPixel) : new Uint8Array(totalPixels * samplesPerPixel);

  const decompressStrip = (offset: number, byteCount: number, expectedBytes: number): Uint8Array => {
    if (!Number.isFinite(expectedBytes) || expectedBytes < 0 || expectedBytes > maxRawBytes) {
      throw new Error(`Invalid TIFF strip expected byte size: ${expectedBytes}`);
    }
    const safeOff = Math.max(0, Math.min(bytes.length, offset));
    const safeCount = Math.max(0, byteCount);
    const end = Math.min(bytes.length, safeOff + safeCount);
    const slice = bytes.subarray(safeOff, end);
    if (compression === 1) {
      const out = new Uint8Array(expectedBytes);
      out.set(slice.subarray(0, Math.min(slice.length, expectedBytes)));
      return out;
    }
    if (compression === 32773) {
      return decodePackBits(slice, expectedBytes);
    }
    if (compression === 5) {
      return decodeTiffLzw(slice, expectedBytes);
    }
    throw new Error(`Unsupported TIFF compression scheme: ${compression} (supported: 1 Uncompressed, 5 LZW, 32773 PackBits)`);
  };

  if (planarConfig === 2 && samplesPerPixel > 1) {
    // Planar: separate strips per channel
    for (let ch = 0; ch < samplesPerPixel; ch++) {
      for (let s = 0; s < stripsPerPlane; s++) {
        const stripIdx = ch * stripsPerPlane + s;
        if (stripIdx >= stripOffsets.length) break;
        const rowStart = s * rowsPerStrip;
        const rowsInStrip = Math.min(rowsPerStrip, height - rowStart);
        const expectedBytes = width * rowsInStrip * bytesPerSample;
        const bc = stripByteCounts[stripIdx] ?? (bytes.length - stripOffsets[stripIdx]);
        const stripData = decompressStrip(stripOffsets[stripIdx], bc, expectedBytes);
        if (predictor === 2) {
          undoHorizontalPredictor(stripData, width, rowsInStrip, 1, bitsPerSample, little);
        }
        const stripView = new DataView(stripData.buffer, stripData.byteOffset, stripData.byteLength);
        for (let r = 0; r < rowsInStrip; r++) {
          for (let x = 0; x < width; x++) {
            const pIdx = (rowStart + r) * width + x;
            const srcIdx = r * width + x;
            rawSamples[pIdx * samplesPerPixel + ch] =
              bitsPerSample === 16 ? stripView.getUint16(srcIdx * 2, little) : stripData[srcIdx];
          }
        }
      }
    }
  } else {
    // Chunky / interleaved (PlanarConfiguration === 1)
    for (let s = 0; s < stripsPerPlane && s < stripOffsets.length; s++) {
      const rowStart = s * rowsPerStrip;
      const rowsInStrip = Math.min(rowsPerStrip, height - rowStart);
      const expectedBytes = width * rowsInStrip * samplesPerPixel * bytesPerSample;
      const bc = stripByteCounts[s] ?? (bytes.length - stripOffsets[s]);
      const stripData = decompressStrip(stripOffsets[s], bc, expectedBytes);
      if (predictor === 2) {
        undoHorizontalPredictor(stripData, width, rowsInStrip, samplesPerPixel, bitsPerSample, little);
      }
      const dstBase = rowStart * width * samplesPerPixel;
      if (bitsPerSample === 16) {
        const stripView = new DataView(stripData.buffer, stripData.byteOffset, stripData.byteLength);
        const sampleCount = width * rowsInStrip * samplesPerPixel;
        for (let i = 0; i < sampleCount; i++) {
          rawSamples[dstBase + i] = stripView.getUint16(i * 2, little);
        }
      } else {
        rawSamples.set(stripData.subarray(0, width * rowsInStrip * samplesPerPixel), dstBase);
      }
    }
  }

  // Optional 16-bit auto-normalization for 12-bit/14-bit microscopy cameras
  let scaleMin = 0;
  let scaleSpan = 65535;
  if (bitsPerSample === 16 && opts.normalize16Bit) {
    let lo = 65535;
    let hi = 0;
    for (let i = 0; i < rawSamples.length; i++) {
      const v = rawSamples[i];
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    if (hi > lo) {
      scaleMin = lo;
      scaleSpan = hi - lo;
    }
  }

  const toByte = (v: number): number => {
    if (bitsPerSample === 8) return v & 0xff;
    if (opts.normalize16Bit) return clamp(Math.round(((v - scaleMin) / scaleSpan) * 255), 0, 255);
    return (v >>> 8) & 0xff;
  };

  const rgba = new Uint8ClampedArray(totalPixels * 4);
  for (let p = 0; p < totalPixels; p++) {
    const si = p * samplesPerPixel;
    const di = p * 4;
    if (photometric === 3 && colorMap && colorMap.length >= 768) {
      // Palette color (16-bit R, G, B tables)
      const nEntries = Math.floor(colorMap.length / 3);
      const idx = clamp(rawSamples[si], 0, nEntries - 1);
      rgba[di] = (colorMap[idx] >>> 8) & 0xff;
      rgba[di + 1] = (colorMap[nEntries + idx] >>> 8) & 0xff;
      rgba[di + 2] = (colorMap[2 * nEntries + idx] >>> 8) & 0xff;
      rgba[di + 3] = 255;
    } else if (photometric === 2 || samplesPerPixel >= 3) {
      // RGB / RGBA
      rgba[di] = toByte(rawSamples[si]);
      rgba[di + 1] = toByte(rawSamples[si + 1]);
      rgba[di + 2] = toByte(rawSamples[si + 2]);
      rgba[di + 3] = samplesPerPixel >= 4 ? toByte(rawSamples[si + 3]) : 255;
    } else {
      // Grayscale (0 = WhiteIsZero, 1 = BlackIsZero)
      let g = toByte(rawSamples[si]);
      if (photometric === 0) g = 255 - g;
      rgba[di] = g;
      rgba[di + 1] = g;
      rgba[di + 2] = g;
      rgba[di + 3] = samplesPerPixel >= 2 ? toByte(rawSamples[si + 1]) : 255;
    }
  }

  return {
    width,
    height,
    rgba,
    bitsPerSample,
    samplesPerPixel,
    photometric,
    compression,
    xDpi,
    yDpi,
    physicalWidthMm,
    physicalHeightMm,
    pageCount,
  };
}

// ---- Minimal Pure-TS PNG Encoder (Zero-Dependency, Works in Browser & Node) ----

function adler32(data: Uint8Array): number {
  let a = 1;
  let b = 0;
  const MOD = 65521;
  for (let i = 0; i < data.length; i++) {
    a = (a + data[i]) % MOD;
    b = (b + a) % MOD;
  }
  return ((b << 16) | a) >>> 0;
}

function pngChunk(type: string, data: Uint8Array): Uint8Array {
  const out = new Uint8Array(12 + data.length);
  const view = new DataView(out.buffer);
  view.setUint32(0, data.length, false);
  out[4] = type.charCodeAt(0);
  out[5] = type.charCodeAt(1);
  out[6] = type.charCodeAt(2);
  out[7] = type.charCodeAt(3);
  out.set(data, 8);
  view.setUint32(8 + data.length, crc32(out.subarray(4, 8 + data.length)), false);
  return out;
}

/** Encode RGBA pixel buffer into a spec-compliant PNG (with optional pHYs DPI chunk). */
export function encodeRgbaToPng(rgba: Uint8ClampedArray | Uint8Array, width: number, height: number, dpi?: number | null): Uint8Array {
  // Build raw PNG scanlines (filter byte 0 + RGBA pixels per row)
  const rowBytes = width * 4;
  const raw = new Uint8Array(height * (1 + rowBytes));
  for (let y = 0; y < height; y++) {
    const rowOff = y * (1 + rowBytes);
    raw[rowOff] = 0; // Filter type 0 (None)
    raw.set(rgba.subarray(y * rowBytes, (y + 1) * rowBytes), rowOff + 1);
  }

  // Wrap raw scanlines in a valid zlib stream using uncompressed DEFLATE blocks (max 65535 B per block)
  const MAX_BLOCK = 65535;
  const numBlocks = Math.max(1, Math.ceil(raw.length / MAX_BLOCK));
  const zlib = new Uint8Array(2 + numBlocks * 5 + raw.length + 4);
  zlib[0] = 0x78; // CMF: deflate, 32K window
  zlib[1] = 0x01; // FLG: no dict, check bits valid (0x7801 % 31 === 0)
  let zPos = 2;
  let rPos = 0;
  for (let b = 0; b < numBlocks; b++) {
    const isFinal = b === numBlocks - 1 ? 1 : 0;
    const blockLen = Math.min(MAX_BLOCK, raw.length - rPos);
    const nlen = (~blockLen) & 0xffff;
    zlib[zPos++] = isFinal; // BFINAL | BTYPE=00 (stored)
    zlib[zPos++] = blockLen & 0xff;
    zlib[zPos++] = (blockLen >>> 8) & 0xff;
    zlib[zPos++] = nlen & 0xff;
    zlib[zPos++] = (nlen >>> 8) & 0xff;
    zlib.set(raw.subarray(rPos, rPos + blockLen), zPos);
    zPos += blockLen;
    rPos += blockLen;
  }
  const adler = adler32(raw);
  const zView = new DataView(zlib.buffer);
  zView.setUint32(zPos, adler, false);

  // IHDR
  const ihdrData = new Uint8Array(13);
  const ihdrView = new DataView(ihdrData.buffer);
  ihdrView.setUint32(0, width, false);
  ihdrView.setUint32(4, height, false);
  ihdrData[8] = 8; // bit depth
  ihdrData[9] = 6; // color type: RGBA
  ihdrData[10] = 0; // compression
  ihdrData[11] = 0; // filter
  ihdrData[12] = 0; // interlace
  const ihdr = pngChunk("IHDR", ihdrData);

  // Optional pHYs chunk
  const chunks: Uint8Array[] = [new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), ihdr];
  if (dpi && dpi > 0 && Number.isFinite(dpi)) {
    const ppm = Math.round(dpi / 0.0254);
    const physData = new Uint8Array(9);
    const pView = new DataView(physData.buffer);
    pView.setUint32(0, ppm, false);
    pView.setUint32(4, ppm, false);
    physData[8] = 1; // meters
    chunks.push(pngChunk("pHYs", physData));
  }
  chunks.push(pngChunk("IDAT", zlib));
  chunks.push(pngChunk("IEND", new Uint8Array(0)));

  const totalLen = chunks.reduce((s, c) => s + c.length, 0);
  const png = new Uint8Array(totalLen);
  let off = 0;
  for (const c of chunks) {
    png.set(c, off);
    off += c.length;
  }
  return png;
}

/** Decode a TIFF file directly in-browser (or Node) into RGBA pixels, DPI metadata, PNG bytes, and a PNG data URL. */
export function decodeTiffToPngDataUrl(bytes: Uint8Array | ArrayBuffer, opts: DecodeTiffOptions = {}): DecodedTiffPng {
  const decoded = decodeTiff(bytes, opts);
  const dpi = decoded.xDpi ?? decoded.yDpi ?? null;
  const pngBytes = encodeRgbaToPng(decoded.rgba, decoded.width, decoded.height, dpi);
  const dataUrl = `data:image/png;base64,${bytesToBase64(pngBytes)}`;
  return { ...decoded, pngBytes, dataUrl };
}

// ---- 3. EPS Vector Importer ----

export interface EpsImportResult {
  widthMm: number;
  heightMm: number;
  bboxPt: [number, number, number, number];
  nodes: VectorPathNodeSpec[];
  warnings: string[];
}

type Mat2D = [number, number, number, number, number, number];

interface EpsGState {
  ctm: Mat2D;
  fillHex: Hex;
  strokeHex: Hex;
  lineWidthPt: number;
  dash: number[];
  lineCap: PathLineCap;
  lineJoin: PathLineJoin;
  subpaths: EpsSubpath[];
}

interface EpsAnchorAbs {
  x: number;
  y: number;
  inX?: number;
  inY?: number;
  outX?: number;
  outY?: number;
  smooth?: boolean;
}

interface EpsSubpath {
  anchors: EpsAnchorAbs[];
  closed: boolean;
}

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

function cloneSubpaths(subs: EpsSubpath[]): EpsSubpath[] {
  return subs.map((s) => ({
    closed: s.closed,
    anchors: s.anchors.map((a) => ({ ...a })),
  }));
}

function cloneGState(g: EpsGState): EpsGState {
  return {
    ctm: [...g.ctm] as Mat2D,
    fillHex: g.fillHex,
    strokeHex: g.strokeHex,
    lineWidthPt: g.lineWidthPt,
    dash: [...g.dash],
    lineCap: g.lineCap,
    lineJoin: g.lineJoin,
    subpaths: cloneSubpaths(g.subpaths),
  };
}

function tokenizePostScript(epsText: string): string[] {
  const tokens: string[] = [];
  let i = 0;
  const len = epsText.length;
  while (i < len) {
    const ch = epsText[i];
    if (ch === " " || ch === "\t" || ch === "\r" || ch === "\n" || ch === "\f") {
      i++;
      continue;
    }
    if (ch === "%") {
      while (i < len && epsText[i] !== "\n" && epsText[i] !== "\r") i++;
      continue;
    }
    if (ch === "(") {
      let depth = 1;
      let s = "(";
      i++;
      while (i < len && depth > 0) {
        const c = epsText[i++];
        s += c;
        if (c === "\\" && i < len) {
          s += epsText[i++];
        } else if (c === "(") {
          depth++;
        } else if (c === ")") {
          depth--;
        }
      }
      tokens.push(s);
      continue;
    }
    if (ch === "[" || ch === "]" || ch === "{" || ch === "}") {
      tokens.push(ch);
      i++;
      continue;
    }
    let tok = "";
    while (i < len) {
      const c = epsText[i];
      if (c === " " || c === "\t" || c === "\r" || c === "\n" || c === "\f" || c === "%" || c === "[" || c === "]" || c === "{" || c === "}" || c === "(") {
        break;
      }
      tok += c;
      i++;
    }
    if (tok) tokens.push(tok);
  }
  return tokens;
}

function approxArcAnchors(
  cx: number,
  cy: number,
  r: number,
  startDeg: number,
  endDeg: number,
  clockwise: boolean,
): EpsAnchorAbs[] {
  if (
    !Number.isFinite(cx) ||
    !Number.isFinite(cy) ||
    !Number.isFinite(r) ||
    !Number.isFinite(startDeg) ||
    !Number.isFinite(endDeg)
  ) {
    return [];
  }
  // Normalize angles modulo 360 in O(1) (zero while loops) so sweep is strictly in [0, 360] (<= 4 cubic segments)
  const normStartDeg = ((startDeg % 360) + 360) % 360;
  const normEndDeg = ((endDeg % 360) + 360) % 360;
  let sweepDeg: number;
  if (!clockwise) {
    if (endDeg >= startDeg + 360) {
      sweepDeg = 360;
    } else {
      sweepDeg = normEndDeg - normStartDeg;
      if (sweepDeg < 0) sweepDeg += 360;
    }
  } else {
    if (endDeg <= startDeg - 360) {
      sweepDeg = -360;
    } else {
      sweepDeg = normEndDeg - normStartDeg;
      if (sweepDeg > 0) sweepDeg -= 360;
    }
  }

  const startRad = (normStartDeg * Math.PI) / 180;
  const totalSweep = (sweepDeg * Math.PI) / 180;
  const segments = Math.min(4, Math.max(1, Math.ceil(Math.abs(totalSweep) / (Math.PI / 2))));
  const segSweep = totalSweep / segments;
  const k = (4 / 3) * Math.tan(segSweep / 4);

  const pts: EpsAnchorAbs[] = [];
  for (let i = 0; i <= segments; i++) {
    const a = startRad + i * segSweep;
    const x = cx + r * Math.cos(a);
    const y = cy + r * Math.sin(a);
    const dx = -r * Math.sin(a);
    const dy = r * Math.cos(a);
    const anchor: EpsAnchorAbs = { x, y, smooth: true };
    if (i > 0) {
      anchor.inX = x - k * dx;
      anchor.inY = y - k * dy;
    }
    if (i < segments) {
      anchor.outX = x + k * dx;
      anchor.outY = y + k * dy;
    }
    pts.push(anchor);
  }
  return pts;
}

/** Parse PostScript / EPS vector artwork into editable FigSmith `vector_path` nodes. */
export function parseEpsToNodes(epsText: string, opts: { idPrefix?: string } = {}): EpsImportResult {
  if (epsText.length > MAX_EPS_INPUT_BYTES) {
    throw new Error(`EPS input exceeds maximum allowed size (${Math.round(MAX_EPS_INPUT_BYTES / (1024 * 1024))} MiB).`);
  }
  const warnings: string[] = [];
  const idPrefix = opts.idPrefix ?? "eps-path";
  let warnedGstackCap = false;
  let warnedNodeCap = false;

  // Extract HiResBoundingBox (preferred) or BoundingBox
  const hiResMatch = /%%HiResBoundingBox:\s*([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)/.exec(epsText);
  const stdMatch = /%%BoundingBox:\s*([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)/.exec(epsText);
  const bbMatch = hiResMatch ?? stdMatch;

  let llx = 0;
  let lly = 0;
  let urx = 283.4646; // 100mm default
  let ury = 283.4646;
  if (bbMatch) {
    llx = Number(bbMatch[1]);
    lly = Number(bbMatch[2]);
    urx = Number(bbMatch[3]);
    ury = Number(bbMatch[4]);
  } else {
    warnings.push("Missing %%BoundingBox header; defaulting to 100×100 mm.");
  }

  const widthPt = Math.max(1, urx - llx);
  const heightPt = Math.max(1, ury - lly);
  const widthMm = round3(widthPt * PT_TO_MM);
  const heightMm = round3(heightPt * PT_TO_MM);

  const ptToMm = (xPt: number, yPt: number): [number, number] => [
    (xPt - llx) * PT_TO_MM,
    (ury - yPt) * PT_TO_MM,
  ];

  const tokens = tokenizePostScript(epsText);
  const stack: Array<number | number[] | string> = [];
  const gstack: EpsGState[] = [];
  let gs: EpsGState = {
    ctm: [1, 0, 0, 1, 0, 0],
    fillHex: "#000000",
    strokeHex: "#000000",
    lineWidthPt: 1,
    dash: [],
    lineCap: "butt",
    lineJoin: "miter",
    subpaths: [],
  };

  const popNum = (): number => {
    const v = stack.pop();
    return typeof v === "number" && Number.isFinite(v) ? v : 0;
  };

  const nodes: VectorPathNodeSpec[] = [];
  let nodeCounter = 0;

  const currentSubpath = (): EpsSubpath | null =>
    gs.subpaths.length > 0 ? gs.subpaths[gs.subpaths.length - 1] : null;

  const currentPt = (): [number, number] => {
    const sub = currentSubpath();
    if (!sub || sub.anchors.length === 0) return [0, 0];
    const last = sub.anchors[sub.anchors.length - 1];
    return [last.x, last.y];
  };

  const addMoveTo = (x: number, y: number) => {
    const [tx, ty] = applyMat(gs.ctm, x, y);
    gs.subpaths.push({ anchors: [{ x: tx, y: ty }], closed: false });
  };

  const addLineTo = (x: number, y: number) => {
    const [tx, ty] = applyMat(gs.ctm, x, y);
    let sub = currentSubpath();
    if (!sub) {
      sub = { anchors: [{ x: tx, y: ty }], closed: false };
      gs.subpaths.push(sub);
      return;
    }
    sub.anchors.push({ x: tx, y: ty });
  };

  const addCurveTo = (x1: number, y1: number, x2: number, y2: number, x3: number, y3: number) => {
    const [c1x, c1y] = applyMat(gs.ctm, x1, y1);
    const [c2x, c2y] = applyMat(gs.ctm, x2, y2);
    const [ex, ey] = applyMat(gs.ctm, x3, y3);
    let sub = currentSubpath();
    if (!sub) {
      sub = { anchors: [{ x: c1x, y: c1y }], closed: false };
      gs.subpaths.push(sub);
    }
    const prev = sub.anchors[sub.anchors.length - 1];
    if (prev) {
      prev.outX = c1x;
      prev.outY = c1y;
    }
    sub.anchors.push({ x: ex, y: ey, inX: c2x, inY: c2y });
  };

  const emitPaint = (doFill: boolean, doStroke: boolean) => {
    for (const sub of gs.subpaths) {
      if (sub.anchors.length < 2) continue;

      // Convert every anchor & handle from PostScript pt to FigSmith mm
      const mmAnchors = sub.anchors.map((a) => {
        const [mx, my] = ptToMm(a.x, a.y);
        const out: PathAnchor = { x: mx, y: my };
        if (a.inX !== undefined && a.inY !== undefined) {
          const [ix, iy] = ptToMm(a.inX, a.inY);
          out.inX = ix;
          out.inY = iy;
        }
        if (a.outX !== undefined && a.outY !== undefined) {
          const [ox, oy] = ptToMm(a.outX, a.outY);
          out.outX = ox;
          out.outY = oy;
        }
        if (a.smooth) out.smooth = true;
        return out;
      });

      // Remove duplicate closing anchor when closed & last equals first
      let closed = sub.closed;
      if (closed && mmAnchors.length > 2) {
        const first = mmAnchors[0];
        const last = mmAnchors[mmAnchors.length - 1];
        if (Math.hypot(first.x - last.x, first.y - last.y) < 1e-3) {
          if (last.inX !== undefined && last.inY !== undefined) {
            first.inX = last.inX;
            first.inY = last.inY;
          }
          mmAnchors.pop();
        }
      }

      // Compute node originMm from bounding box top-left
      let minX = Infinity;
      let minY = Infinity;
      for (const a of mmAnchors) {
        if (a.x < minX) minX = a.x;
        if (a.y < minY) minY = a.y;
        if (a.inX !== undefined && a.inX < minX) minX = a.inX;
        if (a.inY !== undefined && a.inY < minY) minY = a.inY;
        if (a.outX !== undefined && a.outX < minX) minX = a.outX;
        if (a.outY !== undefined && a.outY < minY) minY = a.outY;
      }
      if (!Number.isFinite(minX)) minX = 0;
      if (!Number.isFinite(minY)) minY = 0;

      const relAnchors: PathAnchor[] = mmAnchors.map((a) => {
        const r: PathAnchor = { x: round3(a.x - minX), y: round3(a.y - minY) };
        if (a.inX !== undefined && a.inY !== undefined) {
          r.inX = round3(a.inX - minX);
          r.inY = round3(a.inY - minY);
        }
        if (a.outX !== undefined && a.outY !== undefined) {
          r.outX = round3(a.outX - minX);
          r.outY = round3(a.outY - minY);
        }
        if (a.smooth) r.smooth = true;
        return r;
      });

      const origin: [number, number] = [round3(minX), round3(minY)];

      // Merge standard PostScript `gsave fill grestore stroke` pairs into one node!
      const prevNode = nodes[nodes.length - 1];
      if (
        !doFill &&
        doStroke &&
        prevNode &&
        prevNode.fill !== null &&
        prevNode.stroke === null &&
        prevNode.closed === closed &&
        prevNode.originMm[0] === origin[0] &&
        prevNode.originMm[1] === origin[1] &&
        prevNode.anchors.length === relAnchors.length &&
        prevNode.anchors.every((pa, idx) => Math.abs(pa.x - relAnchors[idx].x) < 1e-2 && Math.abs(pa.y - relAnchors[idx].y) < 1e-2)
      ) {
        prevNode.stroke = gs.strokeHex;
        prevNode.strokePt = round3(Math.max(0.1, gs.lineWidthPt));
        prevNode.lineCap = gs.lineCap;
        prevNode.lineJoin = gs.lineJoin;
        if (gs.dash.length > 0) prevNode.dash = gs.dash.map((d) => round3(d));
        continue;
      }

      if (nodes.length >= MAX_EPS_NODES) {
        if (!warnedNodeCap) {
          warnings.push(`EPS node cap (${MAX_EPS_NODES}) reached; remaining paths omitted.`);
          warnedNodeCap = true;
        }
        break;
      }

      nodeCounter++;
      const id = `${idPrefix}-${nodeCounter}`;
      const node: VectorPathNodeSpec = {
        id,
        type: "vector_path",
        name: `EPS Path ${nodeCounter}`,
        originMm: origin,
        rotationDeg: 0,
        scale: 1,
        opacity: 1,
        visible: true,
        locked: false,
        creditIds: [],
        anchors: relAnchors,
        closed,
        fill: doFill ? gs.fillHex : null,
        stroke: doStroke ? gs.strokeHex : null,
        strokePt: doStroke ? round3(Math.max(0.1, gs.lineWidthPt)) : 0,
        lineCap: gs.lineCap,
        lineJoin: gs.lineJoin,
      };
      if (doStroke && gs.dash.length > 0) {
        node.dash = gs.dash.map((d) => round3(d));
      }
      nodes.push(node);
    }
    gs.subpaths = [];
  };

  let inArray = false;
  let arrayBuf: number[] = [];

  for (let i = 0; i < tokens.length; i++) {
    if (nodes.length >= MAX_EPS_NODES) break;
    const tok = tokens[i];
    if (tok === "[") {
      inArray = true;
      arrayBuf = [];
      continue;
    }
    if (tok === "]") {
      inArray = false;
      stack.push(arrayBuf);
      arrayBuf = [];
      continue;
    }

    // Numeric literal
    if (/^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/.test(tok)) {
      const num = Number(tok);
      if (inArray) arrayBuf.push(num);
      else stack.push(num);
      continue;
    }

    // String or PostScript name literal
    if (tok.startsWith("(") || tok.startsWith("/")) {
      if (!inArray) stack.push(tok);
      continue;
    }

    switch (tok) {
      case "gsave":
      case "q":
        if (gstack.length >= MAX_EPS_GSTACK_DEPTH) {
          if (!warnedGstackCap) {
            warnings.push(`EPS graphics state stack cap (${MAX_EPS_GSTACK_DEPTH}) reached; ignoring deeper gsave.`);
            warnedGstackCap = true;
          }
        } else {
          gstack.push(cloneGState(gs));
        }
        break;
      case "grestore":
      case "Q": {
        const popped = gstack.pop();
        if (popped) gs = popped;
        break;
      }
      case "newpath":
        gs.subpaths = [];
        break;
      case "moveto":
      case "m": {
        const y = popNum();
        const x = popNum();
        addMoveTo(x, y);
        break;
      }
      case "rmoveto": {
        const dy = popNum();
        const dx = popNum();
        const [cx, cy] = currentPt();
        // Reverse-map is unnecessary when CTM is identity; apply in user space offset
        addMoveTo(cx + dx, cy + dy);
        break;
      }
      case "lineto":
      case "l": {
        const y = popNum();
        const x = popNum();
        addLineTo(x, y);
        break;
      }
      case "rlineto": {
        const dy = popNum();
        const dx = popNum();
        const [cx, cy] = currentPt();
        addLineTo(cx + dx, cy + dy);
        break;
      }
      case "curveto":
      case "c": {
        const y3 = popNum();
        const x3 = popNum();
        const y2 = popNum();
        const x2 = popNum();
        const y1 = popNum();
        const x1 = popNum();
        addCurveTo(x1, y1, x2, y2, x3, y3);
        break;
      }
      case "rcurveto": {
        const dy3 = popNum();
        const dx3 = popNum();
        const dy2 = popNum();
        const dx2 = popNum();
        const dy1 = popNum();
        const dx1 = popNum();
        const [cx, cy] = currentPt();
        addCurveTo(cx + dx1, cy + dy1, cx + dx2, cy + dy2, cx + dx3, cy + dy3);
        break;
      }
      case "arc":
      case "arcn": {
        const a2 = popNum();
        const a1 = popNum();
        const r = popNum();
        const cy = popNum();
        const cx = popNum();
        const pts = approxArcAnchors(cx, cy, r, a1, a2, tok === "arcn");
        const mapped = pts.map((p) => {
          const [tx, ty] = applyMat(gs.ctm, p.x, p.y);
          const out: EpsAnchorAbs = { x: tx, y: ty, smooth: p.smooth };
          if (p.inX !== undefined && p.inY !== undefined) {
            [out.inX, out.inY] = applyMat(gs.ctm, p.inX, p.inY);
          }
          if (p.outX !== undefined && p.outY !== undefined) {
            [out.outX, out.outY] = applyMat(gs.ctm, p.outX, p.outY);
          }
          return out;
        });
        if (mapped.length > 0) {
          let sub = currentSubpath();
          if (!sub) {
            sub = { anchors: mapped, closed: false };
            gs.subpaths.push(sub);
          } else {
            sub.anchors.push(...mapped);
          }
        }
        break;
      }
      case "closepath":
      case "h": {
        const sub = currentSubpath();
        if (sub) sub.closed = true;
        break;
      }
      case "rectfill":
      case "rectstroke": {
        const h = popNum();
        const w = popNum();
        const y = popNum();
        const x = popNum();
        gs.subpaths = [];
        addMoveTo(x, y);
        addLineTo(x + w, y);
        addLineTo(x + w, y + h);
        addLineTo(x, y + h);
        const sub = currentSubpath();
        if (sub) sub.closed = true;
        emitPaint(tok === "rectfill", tok === "rectstroke");
        break;
      }
      case "setrgbcolor": {
        const b = popNum();
        const g = popNum();
        const r = popNum();
        const hex = rgbToHex(r, g, b);
        gs.fillHex = hex;
        gs.strokeHex = hex;
        break;
      }
      case "rg": {
        const b = popNum();
        const g = popNum();
        const r = popNum();
        gs.fillHex = rgbToHex(r, g, b);
        break;
      }
      case "RG": {
        const b = popNum();
        const g = popNum();
        const r = popNum();
        gs.strokeHex = rgbToHex(r, g, b);
        break;
      }
      case "setcmykcolor": {
        const k = popNum();
        const y = popNum();
        const m = popNum();
        const c = popNum();
        const hex = cmykToHex(c, m, y, k);
        gs.fillHex = hex;
        gs.strokeHex = hex;
        break;
      }
      case "k": {
        const k = popNum();
        const y = popNum();
        const m = popNum();
        const c = popNum();
        gs.fillHex = cmykToHex(c, m, y, k);
        break;
      }
      case "K": {
        const k = popNum();
        const y = popNum();
        const m = popNum();
        const c = popNum();
        gs.strokeHex = cmykToHex(c, m, y, k);
        break;
      }
      case "setgray": {
        const g = popNum();
        const hex = rgbToHex(g, g, g);
        gs.fillHex = hex;
        gs.strokeHex = hex;
        break;
      }
      case "setlinewidth":
      case "w": {
        gs.lineWidthPt = Math.max(0.05, popNum());
        break;
      }
      case "setlinecap": {
        const cap = Math.round(popNum());
        gs.lineCap = cap === 1 ? "round" : cap === 2 ? "square" : "butt";
        break;
      }
      case "setlinejoin": {
        const join = Math.round(popNum());
        gs.lineJoin = join === 1 ? "round" : join === 2 ? "bevel" : "miter";
        break;
      }
      case "setdash": {
        popNum(); // offset
        const arr = stack.pop();
        gs.dash = Array.isArray(arr) ? arr.filter((n) => Number.isFinite(n) && n > 0) : [];
        break;
      }
      case "translate": {
        const ty = popNum();
        const tx = popNum();
        gs.ctm = mulMat(gs.ctm, [1, 0, 0, 1, tx, ty]);
        break;
      }
      case "scale": {
        const sy = popNum();
        const sx = popNum();
        gs.ctm = mulMat(gs.ctm, [sx, 0, 0, sy, 0, 0]);
        break;
      }
      case "rotate": {
        const deg = popNum();
        const rad = (deg * Math.PI) / 180;
        const c = Math.cos(rad);
        const s = Math.sin(rad);
        gs.ctm = mulMat(gs.ctm, [c, s, -s, c, 0, 0]);
        break;
      }
      case "concat": {
        const arr = stack.pop();
        if (Array.isArray(arr) && arr.length === 6) {
          gs.ctm = mulMat(gs.ctm, arr as Mat2D);
        }
        break;
      }
      case "fill":
      case "eofill":
      case "f":
        emitPaint(true, false);
        break;
      case "stroke":
      case "S":
        emitPaint(false, true);
        break;
      case "B":
        emitPaint(true, true);
        break;
      case "s": {
        const sub = currentSubpath();
        if (sub) sub.closed = true;
        emitPaint(false, true);
        break;
      }
      default:
        break;
    }
  }

  return {
    widthMm,
    heightMm,
    bboxPt: [llx, lly, urx, ury],
    nodes,
    warnings,
  };
}

// ---- 4. Scientific Tabular Data Parser (CSV / TSV / JSON) ----

export interface TabularColumn {
  name: string;
  kind: "numeric" | "categorical";
  values: Array<string | number | null>;
  numericValues: Array<number | null>;
  missingCount: number;
  min: number | null;
  max: number | null;
}

export interface TabularData {
  format: "csv" | "tsv" | "json";
  headers: string[];
  rows: Array<Record<string, string | number | null>>;
  columns: TabularColumn[];
  rowCount: number;
  colCount: number;
}

const MISSING_TOKENS = new Set(["", "na", "n/a", "nan", "null", "none", "nd", "n.d.", "-", "."]);

function parseScalarCell(raw: unknown): { value: string | number | null; numeric: number | null; isMissing: boolean } {
  if (raw === null || raw === undefined) return { value: null, numeric: null, isMissing: true };
  if (typeof raw === "number") {
    return Number.isFinite(raw) ? { value: raw, numeric: raw, isMissing: false } : { value: null, numeric: null, isMissing: true };
  }
  const s = String(raw).trim();
  if (MISSING_TOKENS.has(s.toLowerCase())) {
    return { value: null, numeric: null, isMissing: true };
  }
  // Support scientific notation (+1.2e-5, -3E4, .5)
  if (/^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?$/.test(s)) {
    const n = Number(s);
    if (Number.isFinite(n)) return { value: n, numeric: n, isMissing: false };
  }
  return { value: s, numeric: null, isMissing: false };
}

function parseDelimitedMatrix(text: string, delimiter: string): string[][] {
  const cleaned = text.replace(/^\uFEFF/, "");
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < cleaned.length; i++) {
    const ch = cleaned[i];
    if (inQuotes) {
      if (ch === '"') {
        if (i + 1 < cleaned.length && cleaned[i + 1] === '"') {
          field += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        field += ch;
      }
      continue;
    }

    if (ch === '"' && field.length === 0) {
      inQuotes = true;
    } else if (ch === delimiter) {
      if (row.length < MAX_TABULAR_COLS) row.push(field);
      field = "";
    } else if (ch === "\r" || ch === "\n") {
      if (ch === "\r" && i + 1 < cleaned.length && cleaned[i + 1] === "\n") i++;
      if (row.length < MAX_TABULAR_COLS) row.push(field);
      field = "";
      if (row.some((c) => c.trim().length > 0)) {
        rows.push(row);
        if (rows.length >= MAX_TABULAR_ROWS + 1) break;
      }
      row = [];
    } else {
      field += ch;
    }
  }
  if ((field.length > 0 || row.length > 0) && rows.length < MAX_TABULAR_ROWS + 1) {
    if (row.length < MAX_TABULAR_COLS) row.push(field);
    if (row.some((c) => c.trim().length > 0)) {
      rows.push(row);
    }
  }
  return rows;
}

function detectDelimiter(text: string): { delimiter: string; format: "csv" | "tsv" } {
  const firstLines = text.replace(/^\uFEFF/, "").split(/\r?\n/).filter((l) => l.trim().length > 0).slice(0, 5);
  let tabs = 0;
  let commas = 0;
  for (const line of firstLines) {
    let q = false;
    for (let i = 0; i < line.length; i++) {
      if (line[i] === '"') q = !q;
      else if (!q) {
        if (line[i] === "\t") tabs++;
        else if (line[i] === ",") commas++;
      }
    }
  }
  if (tabs > commas && tabs > 0) return { delimiter: "\t", format: "tsv" };
  return { delimiter: ",", format: "csv" };
}

function sanitizeTabularHeader(raw: unknown, idx: number): string {
  const trimmed = String(raw ?? "").trim();
  if (trimmed.length === 0) return `col_${idx + 1}`;
  if (DANGEROUS_TABULAR_KEYS.has(trimmed)) return `col_${trimmed}`;
  return trimmed;
}

function finalizeTabular(format: "csv" | "tsv" | "json", headers: string[], rawRows: Array<Array<unknown>>): TabularData {
  const cappedHeaders = headers.slice(0, MAX_TABULAR_COLS);
  const cappedRows = rawRows.slice(0, MAX_TABULAR_ROWS);
  const cleanHeaders = cappedHeaders.map((h, idx) => sanitizeTabularHeader(h, idx));

  const colCount = cleanHeaders.length;
  const rowCount = cappedRows.length;
  const columns: TabularColumn[] = cleanHeaders.map((name) => ({
    name,
    kind: "categorical",
    values: [],
    numericValues: [],
    missingCount: 0,
    min: null,
    max: null,
  }));

  const rows: Array<Record<string, string | number | null>> = [];
  const nonMissingCounts = new Array<number>(colCount).fill(0);
  const numericCounts = new Array<number>(colCount).fill(0);

  for (let r = 0; r < rowCount; r++) {
    // Null-prototype record prevents prototype pollution even for exotic keys
    const rec = Object.create(null) as Record<string, string | number | null>;
    const src = cappedRows[r] ?? [];
    for (let c = 0; c < colCount; c++) {
      const parsed = parseScalarCell(src[c]);
      const col = columns[c];
      col.values.push(parsed.value);
      col.numericValues.push(parsed.numeric);
      rec[col.name] = parsed.value;
      if (parsed.isMissing) {
        col.missingCount++;
      } else {
        nonMissingCounts[c]++;
        if (parsed.numeric !== null) {
          numericCounts[c]++;
          col.min = col.min === null ? parsed.numeric : Math.min(col.min, parsed.numeric);
          col.max = col.max === null ? parsed.numeric : Math.max(col.max, parsed.numeric);
        }
      }
    }
    rows.push(rec);
  }

  for (let c = 0; c < colCount; c++) {
    if (numericCounts[c] > 0 && numericCounts[c] / Math.max(1, nonMissingCounts[c]) >= 0.7) {
      columns[c].kind = "numeric";
    }
  }

  return { format, headers: cleanHeaders, rows, columns, rowCount, colCount };
}

/** Parse CSV, TSV, or JSON scientific tabular datasets (handling quotes, scientific notation, and missing values). */
export function parseTabularData(
  text: string,
  opts: { delimiter?: string; format?: "csv" | "tsv" | "json" | "auto" } = {},
): TabularData {
  if (text.length > MAX_TABULAR_INPUT_BYTES) {
    throw new Error(`Tabular input exceeds maximum allowed size (${Math.round(MAX_TABULAR_INPUT_BYTES / (1024 * 1024))} MiB).`);
  }
  const trimmed = text.replace(/^\uFEFF/, "").trim();
  if (!trimmed) {
    return { format: opts.format === "tsv" || opts.format === "json" ? opts.format : "csv", headers: [], rows: [], columns: [], rowCount: 0, colCount: 0 };
  }

  const shouldTryJson = opts.format === "json" || (opts.format !== "csv" && opts.format !== "tsv" && (trimmed.startsWith("[") || trimmed.startsWith("{")));
  if (shouldTryJson) {
    try {
      const parsed = JSON.parse(trimmed) as unknown;
      if (Array.isArray(parsed)) {
        if (parsed.length === 0) return finalizeTabular("json", [], []);
        if (Array.isArray(parsed[0])) {
          const [hdr, ...rest] = parsed as Array<Array<unknown>>;
          return finalizeTabular("json", hdr.slice(0, MAX_TABULAR_COLS).map(String), rest.slice(0, MAX_TABULAR_ROWS));
        }
        const cappedParsed = parsed.slice(0, MAX_TABULAR_ROWS);
        const keySet = new Set<string>();
        for (const item of cappedParsed) {
          if (item && typeof item === "object" && !Array.isArray(item)) {
            for (const k of Object.keys(item as Record<string, unknown>)) {
              if (keySet.size < MAX_TABULAR_COLS) keySet.add(k);
            }
          }
        }
        const headers = Array.from(keySet);
        const rawRows = cappedParsed.map((item) => {
          const rec = (item && typeof item === "object" ? item : {}) as Record<string, unknown>;
          return headers.map((h) => (Object.prototype.hasOwnProperty.call(rec, h) ? rec[h] : undefined));
        });
        return finalizeTabular("json", headers, rawRows);
      }
      if (parsed && typeof parsed === "object") {
        const obj = parsed as Record<string, unknown>;
        const hdrs = (obj.headers ?? obj.columns) as string[] | undefined;
        const data = (obj.rows ?? obj.data) as Array<unknown> | undefined;
        if (Array.isArray(hdrs) && Array.isArray(data)) {
          const cappedHdrs = hdrs.slice(0, MAX_TABULAR_COLS);
          const rawRows = data.slice(0, MAX_TABULAR_ROWS).map((row) =>
            Array.isArray(row)
              ? row.slice(0, MAX_TABULAR_COLS)
              : cappedHdrs.map((h) => {
                  const r = row as Record<string, unknown>;
                  return r && Object.prototype.hasOwnProperty.call(r, h) ? r[h] : undefined;
                }),
          );
          return finalizeTabular("json", cappedHdrs, rawRows);
        }
      }
    } catch {
      if (opts.format === "json") throw new Error("Invalid JSON tabular dataset");
    }
  }

  const detected = opts.delimiter
    ? { delimiter: opts.delimiter, format: (opts.format === "tsv" || opts.delimiter === "\t" ? "tsv" : "csv") as "csv" | "tsv" }
    : opts.format === "tsv"
      ? { delimiter: "\t", format: "tsv" as const }
      : opts.format === "csv"
        ? { delimiter: ",", format: "csv" as const }
        : detectDelimiter(text);

  // Trim leading whitespace except tabs, which can be empty TSV header cells.
  const source = detected.delimiter === "\t" ? text.replace(/^[^\S\t]+/, "") : trimmed;
  const matrix = parseDelimitedMatrix(source, detected.delimiter);
  if (matrix.length === 0) {
    return { format: detected.format, headers: [], rows: [], columns: [], rowCount: 0, colCount: 0 };
  }
  const [headerRow, ...dataRows] = matrix;
  return finalizeTabular(detected.format, headerRow, dataRows);
}

// ---- 5. Publication-Grade Native Editable Vector Plots ----

export type PlotChartType = "bar_sd" | "scatter_volcano" | "line_dose" | "heatmap";
export type HeatmapPalette = "viridis" | "cividis" | "terracotta-slate";

export interface PlotBuildOptions {
  title?: string;
  badgeText?: "Data" | "Synthetic" | string;
  idPrefix?: string;
  xLabel?: string;
  yLabel?: string;
  heatmapPalette?: HeatmapPalette;
  fcThreshold?: number;
  fdrThreshold?: number;
}

export interface EditablePlotResult {
  chartType: PlotChartType;
  group: GroupNode;
  nodes: ImportedSceneNode[];
  summary: string;
  warnings: string[];
}

// Okabe-Ito CVD-safe palette (matches scene/registry.ts "okabe-ito")
const OKABE_ITO: Hex[] = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"];
const INK_DARK: Hex = "#1A1917";
const INK_MUTED: Hex = "#64748B";
const GRID_LIGHT: Hex = "#E2E8F0";

// Multi-stop CVD-safe continuous colormaps
const COLORMAPS: Record<HeatmapPalette, Array<[number, number, number]>> = {
  viridis: [
    [68, 1, 84],
    [59, 82, 139],
    [33, 145, 140],
    [94, 201, 98],
    [253, 231, 37],
  ],
  cividis: [
    [0, 32, 77],
    [65, 77, 107],
    [124, 123, 120],
    [188, 175, 111],
    [255, 234, 70],
  ],
  "terracotta-slate": [
    [62, 107, 142],
    [138, 169, 194],
    [248, 246, 241],
    [222, 145, 116],
    [200, 90, 58],
  ],
};

function sampleColormap(palette: HeatmapPalette, tRaw: number): Hex {
  const stops = COLORMAPS[palette];
  const t = clamp(Number.isFinite(tRaw) ? tRaw : 0.5, 0, 1);
  const scaled = t * (stops.length - 1);
  const idx = Math.min(stops.length - 2, Math.floor(scaled));
  const f = scaled - idx;
  const a = stops[idx];
  const b = stops[idx + 1];
  const r = (a[0] + (b[0] - a[0]) * f) / 255;
  const g = (a[1] + (b[1] - a[1]) * f) / 255;
  const bl = (a[2] + (b[2] - a[2]) * f) / 255;
  return rgbToHex(r, g, bl);
}

function niceTicks(minVal: number, maxVal: number, maxTicks = 5): { min: number; max: number; ticks: number[] } {
  let lo = Number.isFinite(minVal) ? minVal : 0;
  let hi = Number.isFinite(maxVal) ? maxVal : 1;
  if (lo > hi) [lo, hi] = [hi, lo];
  if (Math.abs(hi - lo) < 1e-12) {
    const pad = Math.abs(lo) > 1e-6 ? Math.abs(lo) * 0.2 : 1;
    lo -= pad;
    hi += pad;
  }
  const range = hi - lo;
  const roughStep = range / Math.max(2, maxTicks - 1);
  const exp = Math.floor(Math.log10(roughStep));
  const frac = roughStep / Math.pow(10, exp);
  const niceFrac = frac <= 1.5 ? 1 : frac <= 3 ? 2 : frac <= 7 ? 5 : 10;
  const step = niceFrac * Math.pow(10, exp);
  const niceMin = Math.floor(lo / step) * step;
  const niceMax = Math.ceil(hi / step) * step;
  const ticks: number[] = [];
  for (let v = niceMin; v <= niceMax + step * 0.5 && ticks.length < 16; v += step) {
    const clean = Math.abs(v) < step * 1e-9 ? 0 : Number(v.toPrecision(6));
    ticks.push(clean);
  }
  return { min: niceMin, max: niceMax, ticks };
}

function formatTick(v: number): string {
  if (!Number.isFinite(v)) return "0";
  if (Math.abs(v) >= 10000 || (Math.abs(v) > 0 && Math.abs(v) < 0.001)) {
    return v.toExponential(1);
  }
  return Number(v.toFixed(2)).toString();
}

function meanAndSd(vals: number[]): { mean: number; sd: number } {
  if (vals.length === 0) return { mean: 0, sd: 0 };
  const mean = vals.reduce((s, x) => s + x, 0) / vals.length;
  if (vals.length < 2) return { mean, sd: 0 };
  const variance = vals.reduce((s, x) => s + (x - mean) ** 2, 0) / (vals.length - 1);
  return { mean, sd: Math.sqrt(Math.max(0, variance)) };
}

function seededJitter(seed: number): number {
  const x = Math.sin(seed * 12.9898 + 78.233) * 43758.5453;
  return (x - Math.floor(x)) * 2 - 1; // [-1, 1]
}

class PlotNodeBuilder {
  private counter = 0;
  readonly children: ImportedSceneNode[] = [];
  readonly prefix: string;

  constructor(prefix: string) {
    this.prefix = prefix;
  }

  nextId(tag: string): string {
    this.counter++;
    return `${this.prefix}-${tag}-${this.counter}`;
  }

  rect(
    name: string,
    x: number,
    y: number,
    w: number,
    h: number,
    fill: Paint | null,
    stroke: Paint | null,
    strokePt = 0.5,
    radiusMm = 0,
    opacity = 1,
  ): ShapeNode {
    const node: ShapeNode = {
      id: this.nextId("rect"),
      type: "shape",
      name,
      originMm: [round3(x), round3(y)],
      rotationDeg: 0,
      scale: 1,
      opacity: clamp(opacity, 0, 1),
      visible: true,
      locked: false,
      creditIds: [],
      kind: "rect",
      widthMm: round3(Math.max(0.05, w)),
      heightMm: round3(Math.max(0.05, h)),
      radiusMm: round3(Math.max(0, radiusMm)),
      fill,
      stroke,
      strokePt: stroke ? round3(strokePt) : 0,
    };
    this.children.push(node);
    return node;
  }

  ellipse(
    name: string,
    cx: number,
    cy: number,
    rMm: number,
    fill: Paint | null,
    stroke: Paint | null,
    strokePt = 0.35,
    opacity = 1,
  ): ShapeNode {
    const r = Math.max(0.2, rMm);
    const node: ShapeNode = {
      id: this.nextId("dot"),
      type: "shape",
      name,
      originMm: [round3(cx - r), round3(cy - r)],
      rotationDeg: 0,
      scale: 1,
      opacity: clamp(opacity, 0, 1),
      visible: true,
      locked: false,
      creditIds: [],
      kind: "ellipse",
      widthMm: round3(r * 2),
      heightMm: round3(r * 2),
      radiusMm: 0,
      fill,
      stroke,
      strokePt: stroke ? round3(strokePt) : 0,
    };
    this.children.push(node);
    return node;
  }

  line(
    name: string,
    x1: number,
    y1: number,
    x2: number,
    y2: number,
    stroke: Paint,
    strokePt = 0.6,
    dash?: number[],
  ): VectorPathNodeSpec {
    const minX = Math.min(x1, x2);
    const minY = Math.min(y1, y2);
    const node: VectorPathNodeSpec = {
      id: this.nextId("line"),
      type: "vector_path",
      name,
      originMm: [round3(minX), round3(minY)],
      rotationDeg: 0,
      scale: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      anchors: [
        { x: round3(x1 - minX), y: round3(y1 - minY) },
        { x: round3(x2 - minX), y: round3(y2 - minY) },
      ],
      closed: false,
      fill: null,
      stroke,
      strokePt: round3(strokePt),
      lineCap: "round",
      lineJoin: "round",
      ...(dash && dash.length > 0 ? { dash } : {}),
    };
    this.children.push(node);
    return node;
  }

  polyline(
    name: string,
    pts: Array<[number, number]>,
    stroke: Paint,
    strokePt = 1.0,
    dash?: number[],
  ): VectorPathNodeSpec | null {
    if (pts.length < 2) return null;
    let minX = Infinity;
    let minY = Infinity;
    for (const [x, y] of pts) {
      if (x < minX) minX = x;
      if (y < minY) minY = y;
    }
    const node: VectorPathNodeSpec = {
      id: this.nextId("curve"),
      type: "vector_path",
      name,
      originMm: [round3(minX), round3(minY)],
      rotationDeg: 0,
      scale: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      anchors: pts.map(([x, y]) => ({ x: round3(x - minX), y: round3(y - minY) })),
      closed: false,
      fill: null,
      stroke,
      strokePt: round3(strokePt),
      lineCap: "round",
      lineJoin: "round",
      ...(dash && dash.length > 0 ? { dash } : {}),
    };
    this.children.push(node);
    return node;
  }

  text(
    name: string,
    x: number,
    y: number,
    content: string,
    fontPt = 6.5,
    align: TextNode["align"] = "left",
    opts: { bold?: boolean; italic?: boolean; ink?: Paint; rotationDeg?: number } = {},
  ): TextNode {
    const runs: Run[] = [
      {
        text: content,
        bold: Boolean(opts.bold),
        italic: Boolean(opts.italic),
        baseline: "normal",
        ink: opts.ink ?? INK_DARK,
      },
    ];
    const node: TextNode = {
      id: this.nextId("txt"),
      type: "text",
      name,
      originMm: [round3(x), round3(y)],
      rotationDeg: round3(opts.rotationDeg ?? 0),
      scale: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      runs,
      fontPt: round3(fontPt),
      align,
    };
    this.children.push(node);
    return node;
  }
}

/** Generate publication-grade native editable FigSmith scene nodes from parsed tabular data. */
export function buildEditablePlotNodes(
  table: TabularData,
  chartType: PlotChartType,
  originMm: Point,
  sizeMm: [number, number],
  opts: PlotBuildOptions = {},
): EditablePlotResult {
  const warnings: string[] = [];
  const ox = Number.isFinite(originMm[0]) ? originMm[0] : 0;
  const oy = Number.isFinite(originMm[1]) ? originMm[1] : 0;
  const widthMm = Math.max(24, Number.isFinite(sizeMm[0]) ? sizeMm[0] : 80);
  const heightMm = Math.max(20, Number.isFinite(sizeMm[1]) ? sizeMm[1] : 55);

  const prefix = opts.idPrefix ?? `plot-${chartType}`;
  const b = new PlotNodeBuilder(prefix);

  // Clean panel background frame
  b.rect("Plot Frame", 0, 0, widthMm, heightMm, "#FFFFFF", "#E2E8F0", 0.35, 1.0);

  // Header title + Data/Synthetic badge
  const titleText = opts.title ?? (
    chartType === "bar_sd"
      ? "Grouped Bar (Mean ± SD)"
      : chartType === "scatter_volcano"
        ? "Volcano / Scatter Plot"
        : chartType === "line_dose"
          ? "Dose–Response Curve"
          : "Expression Heatmap"
  );
  b.text("Plot Title", 3, 4.8, titleText, 7.5, "left", { bold: true, ink: INK_DARK });

  const badge = opts.badgeText ?? "Data";
  const badgeW = Math.max(10, badge.length * 1.45 + 3);
  b.rect("Provenance Badge BG", widthMm - badgeW - 2.5, 1.8, badgeW, 4.2, "#EFECE5", "#C8C2B8", 0.3, 1.0);
  b.text("Provenance Badge", widthMm - badgeW / 2 - 2.5, 4.6, badge, 5.5, "center", { bold: true, ink: "#4B4843" });

  // Plot area margins (relative to group origin)
  const marginLeft = chartType === "heatmap" ? Math.min(20, widthMm * 0.24) : 13;
  const marginRight = chartType === "heatmap" ? 13 : 5;
  const marginTop = 9.5;
  const marginBottom = 11.5;
  const plotX = marginLeft;
  const plotY = marginTop;
  const plotW = Math.max(10, widthMm - marginLeft - marginRight);
  const plotH = Math.max(10, heightMm - marginTop - marginBottom);

  const numCols = table.columns.filter((c) => c.kind === "numeric");
  const catCols = table.columns.filter((c) => c.kind === "categorical");

  let summary = "";

  if (chartType === "bar_sd") {
    // Determine categories, groups, and replicate values
    type BarEntry = { category: string; group: string; values: number[] };
    const entries: BarEntry[] = [];
    const categoryOrder: string[] = [];
    const groupOrder: string[] = [];
    let yAxisTitle = opts.yLabel ?? "Value";
    let xAxisTitle = opts.xLabel ?? "Condition";

    if (catCols.length >= 1 && numCols.length === 1) {
      // Tidy long-form: catCols[0] = category, optional catCols[1] = group, numCols[0] = value
      const catCol = catCols[0];
      const grpCol = catCols.length >= 2 ? catCols[1] : null;
      const valCol = numCols[0];
      xAxisTitle = opts.xLabel ?? catCol.name;
      yAxisTitle = opts.yLabel ?? valCol.name;
      const bucket = new Map<string, BarEntry>();
      for (let r = 0; r < table.rowCount; r++) {
        const v = valCol.numericValues[r];
        if (v === null) continue;
        const cat = String(catCol.values[r] ?? "Unknown");
        const grp = grpCol ? String(grpCol.values[r] ?? "Series 1") : "Series 1";
        if (!categoryOrder.includes(cat)) categoryOrder.push(cat);
        if (!groupOrder.includes(grp)) groupOrder.push(grp);
        const key = `${cat}\0${grp}`;
        let e = bucket.get(key);
        if (!e) {
          e = { category: cat, group: grp, values: [] };
          bucket.set(key, e);
          entries.push(e);
        }
        e.values.push(v);
      }
    } else if (numCols.length >= 1) {
      // Wide-form: each numeric column is a category (or if a categorical col exists, categories × numeric series)
      if (catCols.length >= 1 && table.rowCount <= 12) {
        const catCol = catCols[0];
        xAxisTitle = opts.xLabel ?? catCol.name;
        for (const nc of numCols) groupOrder.push(nc.name);
        const bucket = new Map<string, BarEntry>();
        for (let r = 0; r < table.rowCount; r++) {
          const cat = String(catCol.values[r] ?? `Row ${r + 1}`);
          if (!categoryOrder.includes(cat)) categoryOrder.push(cat);
          for (const nc of numCols) {
            const v = nc.numericValues[r];
            if (v === null) continue;
            const key = `${cat}\0${nc.name}`;
            let e = bucket.get(key);
            if (!e) {
              e = { category: cat, group: nc.name, values: [] };
              bucket.set(key, e);
              entries.push(e);
            }
            e.values.push(v);
          }
        }
      } else {
        groupOrder.push("Series 1");
        for (const nc of numCols) {
          const vals = nc.numericValues.filter((v): v is number => v !== null);
          if (vals.length === 0) continue;
          categoryOrder.push(nc.name);
          entries.push({ category: nc.name, group: "Series 1", values: vals });
        }
      }
    }

    if (entries.length === 0) {
      warnings.push("No numeric data found for bar_sd chart.");
    } else {
      let yMin = 0;
      let yMax = 0;
      for (const e of entries) {
        const { mean, sd } = meanAndSd(e.values);
        if (mean - sd < yMin) yMin = mean - sd;
        if (mean + sd > yMax) yMax = mean + sd;
        for (let vi = 0; vi < e.values.length; vi++) {
          const v = e.values[vi];
          if (v < yMin) yMin = v;
          if (v > yMax) yMax = v;
        }
      }
      const yScale = niceTicks(yMin, yMax * 1.08, 5);
      const mapY = (v: number) => plotY + plotH - ((v - yScale.min) / (yScale.max - yScale.min)) * plotH;
      const zeroY = clamp(mapY(0), plotY, plotY + plotH);

      // Axes + Y ticks + subtle gridlines
      b.line("Y Axis", plotX, plotY, plotX, plotY + plotH, INK_DARK, 0.7);
      b.line("X Axis", plotX, zeroY, plotX + plotW, zeroY, INK_DARK, 0.7);
      for (const t of yScale.ticks) {
        const ty = mapY(t);
        if (ty < plotY - 0.1 || ty > plotY + plotH + 0.1) continue;
        b.line(`Grid Y ${t}`, plotX, ty, plotX + plotW, ty, GRID_LIGHT, 0.25);
        b.line(`Tick Y ${t}`, plotX - 1.2, ty, plotX, ty, INK_DARK, 0.5);
        b.text(`Tick Y Label ${t}`, plotX - 1.8, ty + 0.8, formatTick(t), 5.5, "right", { ink: INK_MUTED });
      }

      const nCat = Math.max(1, categoryOrder.length);
      const nGrp = Math.max(1, groupOrder.length);
      const slotW = plotW / nCat;
      const clusterW = slotW * 0.74;
      const barW = Math.max(1.2, clusterW / nGrp - 0.6);

      for (let ci = 0; ci < categoryOrder.length; ci++) {
        const cat = categoryOrder[ci];
        const slotCenter = plotX + (ci + 0.5) * slotW;
        b.text(`X Label ${cat}`, slotCenter, plotY + plotH + 4.2, cat.slice(0, 14), 5.8, "center", { ink: INK_DARK });

        for (let gi = 0; gi < groupOrder.length; gi++) {
          const grp = groupOrder[gi];
          const entry = entries.find((e) => e.category === cat && e.group === grp);
          if (!entry || entry.values.length === 0) continue;

          const { mean, sd } = meanAndSd(entry.values);
          const color = OKABE_ITO[(nGrp > 1 ? gi : ci) % OKABE_ITO.length];
          const bx = slotCenter - clusterW / 2 + gi * (clusterW / nGrp) + 0.3;
          const topY = mapY(mean);
          const rectY = Math.min(topY, zeroY);
          const rectH = Math.max(0.25, Math.abs(zeroY - topY));

          b.rect(`Bar ${cat} ${grp}`, bx, rectY, barW, rectH, color, INK_DARK, 0.4, 0.3, 0.85);

          // SD error bar
          const cx = bx + barW / 2;
          if (sd > 0) {
            const errTop = clamp(mapY(mean + sd), plotY, plotY + plotH);
            const errBot = clamp(mapY(mean - sd), plotY, plotY + plotH);
            const cap = Math.min(1.6, barW * 0.32);
            b.line(`SD Stem ${cat} ${grp}`, cx, errTop, cx, errBot, INK_DARK, 0.55);
            b.line(`SD Cap Top ${cat} ${grp}`, cx - cap, errTop, cx + cap, errTop, INK_DARK, 0.55);
            b.line(`SD Cap Bot ${cat} ${grp}`, cx - cap, errBot, cx + cap, errBot, INK_DARK, 0.55);
          }

          // Overlaid individual data points with deterministic jitter (bounded for huge tables)
          const jitterAmp = Math.min(barW * 0.28, 1.5);
          const ptR = Math.min(0.85, Math.max(0.45, barW * 0.14));
          const maxDotsPerBar = Math.max(10, Math.floor(MAX_PLOT_POINTS / Math.max(1, entries.length)));
          const dotStep = entry.values.length > maxDotsPerBar ? Math.ceil(entry.values.length / maxDotsPerBar) : 1;
          if (dotStep > 1 && !warnings.some((w) => w.includes("downsampled"))) {
            warnings.push(`Downsampled overlaid bar_sd data points to <= ${MAX_PLOT_POINTS} nodes for smooth canvas rendering.`);
          }
          for (let pi = 0; pi < entry.values.length; pi += dotStep) {
            const px = cx + seededJitter(ci * 97 + gi * 31 + pi * 13) * jitterAmp;
            const py = clamp(mapY(entry.values[pi]), plotY, plotY + plotH);
            b.ellipse(`Point ${cat} ${grp} #${pi + 1}`, px, py, ptR, "#FFFFFF", INK_DARK, 0.4, 0.95);
          }
        }
      }

      // Legend if grouped
      if (nGrp > 1) {
        let lx = plotX + 2;
        const ly = plotY - 2.6;
        for (let gi = 0; gi < groupOrder.length; gi++) {
          const col = OKABE_ITO[gi % OKABE_ITO.length];
          b.rect(`Legend Swatch ${groupOrder[gi]}`, lx, ly - 1.4, 2.2, 1.8, col, INK_DARK, 0.25, 0.2);
          b.text(`Legend Label ${groupOrder[gi]}`, lx + 3.0, ly, groupOrder[gi].slice(0, 12), 5.2, "left", { ink: INK_DARK });
          lx += Math.max(12, groupOrder[gi].length * 1.3 + 5);
        }
      }

      // Axis titles
      b.text("X Axis Title", plotX + plotW / 2, heightMm - 2.2, xAxisTitle, 6.2, "center", { bold: true, ink: INK_DARK });
      b.text("Y Axis Title", 3.6, plotY + plotH / 2, yAxisTitle, 6.2, "center", { bold: true, ink: INK_DARK, rotationDeg: -90 });
      summary = `bar_sd: ${categoryOrder.length} categories × ${groupOrder.length} groups (${entries.reduce((s, e) => s + e.values.length, 0)} observations)`;
    }
  } else if (chartType === "scatter_volcano") {
    // Auto-detect Volcano plot columns (log2FC + FDR/padj/pvalue)
    const fcCol = numCols.find((c) => /log2?fc|fold.?change|\blfc\b/i.test(c.name)) ?? null;
    const pCol = numCols.find((c) => /fdr|padj|adj.?p|qval|pval|p.?value|neg.?log10/i.test(c.name)) ?? null;
    const isVolcano = Boolean(fcCol && pCol && fcCol !== pCol);
    const xCol = isVolcano ? fcCol! : numCols[0];
    const yCol = isVolcano ? pCol! : numCols[1] ?? numCols[0];
    const labelCol = catCols[0] ?? null;

    if (!xCol || !yCol) {
      warnings.push("Need at least one numeric column for scatter_volcano plot.");
    } else {
      const alreadyNegLog = isVolcano && /neg.?log10|-log10/i.test(yCol.name);
      const fcCut = opts.fcThreshold ?? 1.0;
      const fdrCut = opts.fdrThreshold ?? 0.05;
      const yThresh = -Math.log10(Math.max(1e-12, fdrCut));

      interface PtRec {
        x: number;
        y: number;
        label: string;
        group: string;
        color: Hex;
        significant: boolean;
      }
      const pts: PtRec[] = [];
      const groupSet: string[] = [];

      for (let r = 0; r < table.rowCount; r++) {
        const xv = xCol.numericValues[r];
        const yRaw = yCol.numericValues[r];
        if (xv === null || yRaw === null) continue;
        const yv = isVolcano && !alreadyNegLog ? -Math.log10(Math.max(1e-300, yRaw)) : yRaw;
        if (!Number.isFinite(xv) || !Number.isFinite(yv)) continue;
        const label = labelCol ? String(labelCol.values[r] ?? "") : "";
        let group = "All";
        let color: Hex = OKABE_ITO[0];
        let significant = false;

        if (isVolcano) {
          if (yv >= yThresh && xv >= fcCut) {
            group = "Enriched";
            color = "#D55E00";
            significant = true;
          } else if (yv >= yThresh && xv <= -fcCut) {
            group = "Depleted";
            color = "#0072B2";
            significant = true;
          } else {
            group = "NS";
            color = "#94A3B8";
          }
        } else if (labelCol && label) {
          group = label;
          if (!groupSet.includes(group)) groupSet.push(group);
          color = OKABE_ITO[groupSet.indexOf(group) % OKABE_ITO.length];
        }
        pts.push({ x: xv, y: yv, label, group, color, significant });
      }

      if (pts.length === 0) {
        warnings.push("No finite XY pairs found for scatter_volcano plot.");
      } else {
        let minX = Infinity;
        let maxX = -Infinity;
        let minY = Infinity;
        let maxY = -Infinity;
        for (let i = 0; i < pts.length; i++) {
          const p = pts[i];
          if (p.x < minX) minX = p.x;
          if (p.x > maxX) maxX = p.x;
          if (p.y < minY) minY = p.y;
          if (p.y > maxY) maxY = p.y;
        }
        if (isVolcano) {
          const sym = Math.max(Math.abs(minX), Math.abs(maxX), fcCut * 1.25);
          minX = -sym;
          maxX = sym;
          minY = Math.min(0, minY);
          maxY = Math.max(maxY * 1.08, yThresh * 1.2);
        }
        const xScale = niceTicks(minX, maxX, 5);
        const yScale = niceTicks(minY, maxY, 5);
        const mapX = (v: number) => plotX + ((v - xScale.min) / (xScale.max - xScale.min)) * plotW;
        const mapY = (v: number) => plotY + plotH - ((v - yScale.min) / (yScale.max - yScale.min)) * plotH;

        // Axes & ticks
        b.line("Y Axis", plotX, plotY, plotX, plotY + plotH, INK_DARK, 0.7);
        b.line("X Axis", plotX, plotY + plotH, plotX + plotW, plotY + plotH, INK_DARK, 0.7);
        for (const t of xScale.ticks) {
          const tx = mapX(t);
          if (tx < plotX - 0.1 || tx > plotX + plotW + 0.1) continue;
          b.line(`Tick X ${t}`, tx, plotY + plotH, tx, plotY + plotH + 1.2, INK_DARK, 0.5);
          b.text(`Tick X Label ${t}`, tx, plotY + plotH + 4.0, formatTick(t), 5.5, "center", { ink: INK_MUTED });
        }
        for (const t of yScale.ticks) {
          const ty = mapY(t);
          if (ty < plotY - 0.1 || ty > plotY + plotH + 0.1) continue;
          b.line(`Grid Y ${t}`, plotX, ty, plotX + plotW, ty, GRID_LIGHT, 0.25);
          b.line(`Tick Y ${t}`, plotX - 1.2, ty, plotX, ty, INK_DARK, 0.5);
          b.text(`Tick Y Label ${t}`, plotX - 1.8, ty + 0.8, formatTick(t), 5.5, "right", { ink: INK_MUTED });
        }

        // Significance threshold guides in Volcano mode
        if (isVolcano) {
          const threshY = mapY(yThresh);
          if (threshY >= plotY && threshY <= plotY + plotH) {
            b.line("FDR Threshold", plotX, threshY, plotX + plotW, threshY, "#64748B", 0.5, [2.5, 1.8]);
          }
          for (const sign of [-1, 1]) {
            const threshX = mapX(sign * fcCut);
            if (threshX >= plotX && threshX <= plotX + plotW) {
              b.line(`FC Threshold ${sign > 0 ? "+" : "-"}${fcCut}`, threshX, plotY, threshX, plotY + plotH, "#64748B", 0.5, [2.5, 1.8]);
            }
          }
        }

        // Points (cap & deterministically downsample for giant datasets)
        let drawPts = pts;
        if (pts.length > MAX_PLOT_POINTS) {
          const sigPts = pts.filter((p) => p.significant).slice(0, Math.floor(MAX_PLOT_POINTS / 2));
          const restPts = pts.filter((p) => !p.significant);
          const remBudget = Math.max(1, MAX_PLOT_POINTS - sigPts.length);
          const stride = Math.max(1, Math.ceil(restPts.length / remBudget));
          drawPts = [...sigPts];
          for (let i = 0; i < restPts.length && drawPts.length < MAX_PLOT_POINTS; i += stride) {
            drawPts.push(restPts[i]);
          }
          warnings.push(`Downsampled ${pts.length} scatter points to ${drawPts.length} nodes (cap ${MAX_PLOT_POINTS}).`);
        }
        const ptR = drawPts.length > 80 ? 0.65 : 1.05;
        for (let i = 0; i < drawPts.length; i++) {
          const p = drawPts[i];
          const px = clamp(mapX(p.x), plotX, plotX + plotW);
          const py = clamp(mapY(p.y), plotY, plotY + plotH);
          b.ellipse(
            p.label ? `Hit ${p.label}` : `Point ${i + 1}`,
            px,
            py,
            p.significant ? ptR * 1.15 : ptR,
            p.color,
            p.significant ? INK_DARK : null,
            0.3,
            p.significant ? 0.92 : 0.72,
          );
        }

        // Callout labels for top 6 volcano hits
        if (isVolcano && labelCol) {
          const topHits = pts
            .filter((p) => p.significant && p.label.length > 0)
            .sort((a, bPt) => bPt.y * Math.abs(bPt.x) - a.y * Math.abs(a.x))
            .slice(0, 6);
          for (const h of topHits) {
            const px = clamp(mapX(h.x), plotX + 2, plotX + plotW - 2);
            const py = clamp(mapY(h.y) - 1.6, plotY + 2, plotY + plotH - 1);
            b.text(`Hit Label ${h.label}`, px, py, h.label.slice(0, 12), 5.0, h.x >= 0 ? "left" : "right", { bold: true, ink: INK_DARK });
          }
        }

        const xTitle = opts.xLabel ?? (isVolcano ? xCol.name : xCol.name);
        const yTitle = opts.yLabel ?? (isVolcano && !alreadyNegLog ? `-log10(${yCol.name})` : yCol.name);
        b.text("X Axis Title", plotX + plotW / 2, heightMm - 2.2, xTitle, 6.2, "center", { bold: true, ink: INK_DARK });
        b.text("Y Axis Title", 3.6, plotY + plotH / 2, yTitle, 6.2, "center", { bold: true, ink: INK_DARK, rotationDeg: -90 });
        const sigCount = pts.filter((p) => p.significant).length;
        summary = isVolcano
          ? `scatter_volcano (volcano mode): ${pts.length} features, ${sigCount} significant hits`
          : `scatter_volcano (XY scatter): ${pts.length} points`;
      }
    }
  } else if (chartType === "line_dose") {
    const xCol = numCols.find((c) => /dose|conc|time|\bx\b/i.test(c.name)) ?? numCols[0];
    const otherNumCols = numCols.filter((c) => c !== xCol);
    const grpCol = catCols[0] ?? null;

    type SeriesPt = { x: number; mean: number; sd: number; n: number };
    const seriesList: Array<{ name: string; points: SeriesPt[] }> = [];

    if (xCol && otherNumCols.length >= 1) {
      if (otherNumCols.length === 1 && grpCol) {
        // Tidy long-form: xCol, otherNumCols[0] = y, grpCol = series
        const yCol = otherNumCols[0];
        const bySeries = new Map<string, Map<number, number[]>>();
        for (let r = 0; r < table.rowCount; r++) {
          const xv = xCol.numericValues[r];
          const yv = yCol.numericValues[r];
          if (xv === null || yv === null) continue;
          const sName = String(grpCol.values[r] ?? "Series 1");
          let byX = bySeries.get(sName);
          if (!byX) {
            byX = new Map<number, number[]>();
            bySeries.set(sName, byX);
          }
          const arr = byX.get(xv) ?? [];
          arr.push(yv);
          byX.set(xv, arr);
        }
        for (const [sName, byX] of bySeries) {
          const pts: SeriesPt[] = Array.from(byX.entries())
            .sort((a, bPair) => a[0] - bPair[0])
            .map(([x, ys]) => {
              const { mean, sd } = meanAndSd(ys);
              return { x, mean, sd, n: ys.length };
            });
          if (pts.length > 0) seriesList.push({ name: sName, points: pts });
        }
      } else {
        // Wide-form: xCol + multiple numeric response columns
        for (const yCol of otherNumCols) {
          const byX = new Map<number, number[]>();
          for (let r = 0; r < table.rowCount; r++) {
            const xv = xCol.numericValues[r];
            const yv = yCol.numericValues[r];
            if (xv === null || yv === null) continue;
            const arr = byX.get(xv) ?? [];
            arr.push(yv);
            byX.set(xv, arr);
          }
          const pts: SeriesPt[] = Array.from(byX.entries())
            .sort((a, bPair) => a[0] - bPair[0])
            .map(([x, ys]) => {
              const { mean, sd } = meanAndSd(ys);
              return { x, mean, sd, n: ys.length };
            });
          if (pts.length > 0) seriesList.push({ name: yCol.name, points: pts });
        }
      }
    }

    if (seriesList.length === 0) {
      warnings.push("Need at least two numeric columns (x and response) for line_dose chart.");
    } else {
      const allPts = seriesList.flatMap((s) => s.points);
      let xMin = Infinity;
      let xMax = -Infinity;
      let yMin = Infinity;
      let yMax = -Infinity;
      for (let i = 0; i < allPts.length; i++) {
        const p = allPts[i];
        if (p.x < xMin) xMin = p.x;
        if (p.x > xMax) xMax = p.x;
        if (p.mean - p.sd < yMin) yMin = p.mean - p.sd;
        if (p.mean + p.sd > yMax) yMax = p.mean + p.sd;
      }
      const xScale = niceTicks(xMin, xMax, 5);
      const yScale = niceTicks(yMin, yMax, 5);
      const mapX = (v: number) => plotX + ((v - xScale.min) / (xScale.max - xScale.min)) * plotW;
      const mapY = (v: number) => plotY + plotH - ((v - yScale.min) / (yScale.max - yScale.min)) * plotH;

      b.line("Y Axis", plotX, plotY, plotX, plotY + plotH, INK_DARK, 0.7);
      b.line("X Axis", plotX, plotY + plotH, plotX + plotW, plotY + plotH, INK_DARK, 0.7);
      for (const t of xScale.ticks) {
        const tx = mapX(t);
        if (tx < plotX - 0.1 || tx > plotX + plotW + 0.1) continue;
        b.line(`Tick X ${t}`, tx, plotY + plotH, tx, plotY + plotH + 1.2, INK_DARK, 0.5);
        b.text(`Tick X Label ${t}`, tx, plotY + plotH + 4.0, formatTick(t), 5.5, "center", { ink: INK_MUTED });
      }
      for (const t of yScale.ticks) {
        const ty = mapY(t);
        if (ty < plotY - 0.1 || ty > plotY + plotH + 0.1) continue;
        b.line(`Grid Y ${t}`, plotX, ty, plotX + plotW, ty, GRID_LIGHT, 0.25);
        b.line(`Tick Y ${t}`, plotX - 1.2, ty, plotX, ty, INK_DARK, 0.5);
        b.text(`Tick Y Label ${t}`, plotX - 1.8, ty + 0.8, formatTick(t), 5.5, "right", { ink: INK_MUTED });
      }

      for (let si = 0; si < seriesList.length; si++) {
        const ser = seriesList[si];
        const color = OKABE_ITO[si % OKABE_ITO.length];
        const coords: Array<[number, number]> = ser.points.map((p) => [
          clamp(mapX(p.x), plotX, plotX + plotW),
          clamp(mapY(p.mean), plotY, plotY + plotH),
        ]);
        b.polyline(`Curve ${ser.name}`, coords, color, 1.15);

        for (let pi = 0; pi < ser.points.length; pi++) {
          const p = ser.points[pi];
          const [px, py] = coords[pi];
          if (p.sd > 0) {
            const top = clamp(mapY(p.mean + p.sd), plotY, plotY + plotH);
            const bot = clamp(mapY(p.mean - p.sd), plotY, plotY + plotH);
            b.line(`Err ${ser.name} #${pi + 1}`, px, top, px, bot, color, 0.5);
            b.line(`Err Top ${ser.name} #${pi + 1}`, px - 0.9, top, px + 0.9, top, color, 0.5);
            b.line(`Err Bot ${ser.name} #${pi + 1}`, px - 0.9, bot, px + 0.9, bot, color, 0.5);
          }
          b.ellipse(`Marker ${ser.name} #${pi + 1}`, px, py, 1.05, color, "#FFFFFF", 0.35);
        }
      }

      // Legend
      let lx = plotX + 2;
      const ly = plotY - 2.6;
      for (let si = 0; si < seriesList.length; si++) {
        const color = OKABE_ITO[si % OKABE_ITO.length];
        b.line(`Legend Line ${seriesList[si].name}`, lx, ly - 0.6, lx + 3.2, ly - 0.6, color, 1.2);
        b.ellipse(`Legend Dot ${seriesList[si].name}`, lx + 1.6, ly - 0.6, 0.65, color, "#FFFFFF", 0.25);
        b.text(`Legend Label ${seriesList[si].name}`, lx + 4.2, ly, seriesList[si].name.slice(0, 12), 5.2, "left", { ink: INK_DARK });
        lx += Math.max(14, seriesList[si].name.length * 1.3 + 7);
      }

      b.text("X Axis Title", plotX + plotW / 2, heightMm - 2.2, opts.xLabel ?? xCol!.name, 6.2, "center", { bold: true, ink: INK_DARK });
      b.text(
        "Y Axis Title",
        3.6,
        plotY + plotH / 2,
        opts.yLabel ?? (seriesList.length === 1 ? seriesList[0].name : "Response"),
        6.2,
        "center",
        { bold: true, ink: INK_DARK, rotationDeg: -90 },
      );
      summary = `line_dose: ${seriesList.length} curves, ${allPts.length} dose points`;
    }
  } else {
    // heatmap
    const palette: HeatmapPalette = opts.heatmapPalette ?? "viridis";
    const rowLabelCol = catCols[0] ?? null;
    const matrixCols = numCols;

    if (matrixCols.length === 0 || table.rowCount === 0) {
      warnings.push("No numeric matrix columns found for heatmap.");
    } else {
      const totalRows = table.rowCount;
      const totalCols = matrixCols.length;
      const nCols = Math.min(totalCols, MAX_HEATMAP_CELLS);
      const maxRowsForCols = Math.max(1, Math.floor(MAX_HEATMAP_CELLS / Math.max(1, nCols)));
      const nRows = Math.min(totalRows, maxRowsForCols);
      if (nRows < totalRows || nCols < totalCols) {
        warnings.push(`Heatmap truncated from ${totalRows}×${totalCols} to ${nRows}×${nCols} cells (safety cap ${MAX_HEATMAP_CELLS} cells).`);
      }
      let minV = Infinity;
      let maxV = -Infinity;
      for (let c = 0; c < nCols; c++) {
        const vals = matrixCols[c].numericValues;
        for (let r = 0; r < nRows; r++) {
          const v = vals[r];
          if (v !== null && Number.isFinite(v)) {
            if (v < minV) minV = v;
            if (v > maxV) maxV = v;
          }
        }
      }
      if (!Number.isFinite(minV) || !Number.isFinite(maxV)) {
        minV = 0;
        maxV = 1;
      }
      const span = Math.abs(maxV - minV) < 1e-12 ? 1 : maxV - minV;
      const cellW = plotW / nCols;
      const cellH = plotH / nRows;

      for (let r = 0; r < nRows; r++) {
        const rLabel = rowLabelCol ? String(rowLabelCol.values[r] ?? `R${r + 1}`) : `R${r + 1}`;
        b.text(`Row Label ${rLabel}`, plotX - 1.5, plotY + (r + 0.5) * cellH + 0.9, rLabel.slice(0, 12), 5.2, "right", { ink: INK_DARK });
        for (let c = 0; c < nCols; c++) {
          const v = matrixCols[c].numericValues[r];
          const fill = v === null ? "#E2E8F0" : sampleColormap(palette, (v - minV) / span);
          b.rect(
            `Cell ${rLabel}×${matrixCols[c].name}`,
            plotX + c * cellW,
            plotY + r * cellH,
            cellW,
            cellH,
            fill,
            "#FFFFFF",
            0.2,
            0,
          );
        }
      }

      for (let c = 0; c < nCols; c++) {
        const cLabel = matrixCols[c].name;
        b.text(`Col Label ${cLabel}`, plotX + (c + 0.5) * cellW, plotY + plotH + 4.2, cLabel.slice(0, 10), 5.2, "center", { ink: INK_DARK });
      }

      // Colorbar legend on right margin
      const cbX = plotX + plotW + 2.5;
      const cbW = 3.0;
      const steps = 16;
      const segH = plotH / steps;
      for (let s = 0; s < steps; s++) {
        const t = 1 - s / (steps - 1);
        b.rect(`Colorbar ${s}`, cbX, plotY + s * segH, cbW, segH + 0.05, sampleColormap(palette, t), null, 0);
      }
      b.rect("Colorbar Frame", cbX, plotY, cbW, plotH, null, INK_DARK, 0.35);
      b.text("Colorbar Max", cbX + cbW + 1.0, plotY + 1.4, formatTick(maxV), 4.8, "left", { ink: INK_MUTED });
      b.text("Colorbar Mid", cbX + cbW + 1.0, plotY + plotH / 2 + 0.7, formatTick((minV + maxV) / 2), 4.8, "left", { ink: INK_MUTED });
      b.text("Colorbar Min", cbX + cbW + 1.0, plotY + plotH, formatTick(minV), 4.8, "left", { ink: INK_MUTED });
      summary = `heatmap (${palette}): ${nRows}×${nCols} matrix [${formatTick(minV)}, ${formatTick(maxV)}]`;
    }
  }

  const group: GroupNode = {
    id: `${prefix}-group`,
    type: "group",
    name: titleText,
    originMm: [round3(ox), round3(oy)],
    rotationDeg: 0,
    scale: 1,
    opacity: 1,
    visible: true,
    locked: false,
    creditIds: [],
    children: b.children.map((n) => n.id),
    panel: null,
  };

  return {
    chartType,
    group,
    nodes: [group, ...b.children],
    summary,
    warnings,
  };
}

// ---- 6. PDF Metadata & Page Geometry Inspector ----

export interface PdfPageInfo {
  pageIndex: number;
  mediaBoxPt: [number, number, number, number];
  widthMm: number;
  heightMm: number;
}

export interface PdfMetadataReport {
  valid: boolean;
  pdfVersion: string | null;
  pageCount: number;
  widthMm: number;
  heightMm: number;
  pages: PdfPageInfo[];
  hasVectorStreams: boolean;
  hasTextStreams: boolean;
  hasEmbeddedFonts: boolean;
  hasXObjects: boolean;
  isIllustratorHybrid: boolean;
  importRecommendation: "native-vector" | "browser-raster-fallback";
  fallbackHint: string | null;
}

export interface PdfVectorImportEnvelope {
  ok: boolean;
  nodes: PdfSceneNode[];
  widthMm: number;
  heightMm: number;
  pageCount: number;
  pathCount: number;
  textCount: number;
  warnings: string[];
  usedFallback: boolean;
  error: string | null;
}

/**
 * Route vector PDFs through the pure-TS `importVectorPdf` interpreter, returning a
 * clean fallback envelope when 0 vector nodes are extracted or the PDF cannot be decoded.
 */
export function parsePdfToNodes(
  input: Uint8Array | ArrayBuffer | string,
  options: PdfVectorImportOptions = {},
): PdfVectorImportEnvelope {
  const bytes = toBytes(input) ?? new Uint8Array(0);
  try {
    const res = importVectorPdf(bytes, options);
    if (res.nodes.length > 0) {
      return {
        ok: true,
        nodes: res.nodes,
        widthMm: res.widthMm,
        heightMm: res.heightMm,
        pageCount: res.stats.pageCount,
        pathCount: res.stats.pathCount,
        textCount: res.stats.textCount,
        warnings: res.stats.warnings,
        usedFallback: false,
        error: null,
      };
    }
    return {
      ok: false,
      nodes: [],
      widthMm: res.widthMm,
      heightMm: res.heightMm,
      pageCount: res.stats.pageCount,
      pathCount: 0,
      textCount: 0,
      warnings: res.stats.warnings,
      usedFallback: true,
      error: null,
    };
  } catch (e) {
    return {
      ok: false,
      nodes: [],
      widthMm: 0,
      heightMm: 0,
      pageCount: 0,
      pathCount: 0,
      textCount: 0,
      warnings: [],
      usedFallback: true,
      error: e instanceof Error ? e.message : String(e),
    };
  }
}

/** Inspect PDF physical MediaBox dimensions (mm), page count, and stream/font complexity. */
export function inspectPdfMetadata(input: Uint8Array | ArrayBuffer | string): PdfMetadataReport {
  const bytes = toBytes(input) ?? new Uint8Array(0);
  // Decode Latin-1 1:1 so binary stream offsets don't corrupt ASCII PDF dictionary tokens
  let text = "";
  const limit = Math.min(bytes.length, 4 * 1024 * 1024);
  for (let i = 0; i < limit; i++) {
    text += String.fromCharCode(bytes[i]);
  }

  const verMatch = /%PDF-(\d+\.\d+)/.exec(text.slice(0, 1024));
  if (!verMatch) {
    return {
      valid: false,
      pdfVersion: null,
      pageCount: 0,
      widthMm: 0,
      heightMm: 0,
      pages: [],
      hasVectorStreams: false,
      hasTextStreams: false,
      hasEmbeddedFonts: false,
      hasXObjects: false,
      isIllustratorHybrid: false,
      importRecommendation: "browser-raster-fallback",
      fallbackHint: "File does not start with a valid %PDF- header.",
    };
  }

  const pdfVersion = verMatch[1];

  // Collect MediaBox arrays
  const mediaBoxRe = /\/MediaBox\s*\[\s*([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s*\]/g;
  const boxes: Array<[number, number, number, number]> = [];
  let m: RegExpExecArray | null;
  while ((m = mediaBoxRe.exec(text)) !== null) {
    boxes.push([Number(m[1]), Number(m[2]), Number(m[3]), Number(m[4])]);
  }

  // Count individual /Type /Page objects (not /Pages)
  const pageMatches = text.match(/\/Type\s*\/Page\b(?!s)/g);
  const pagesTreeCountMatch = /\/Type\s*\/Pages\b[\s\S]{0,400}?\/Count\s+(\d+)/.exec(text);
  const declaredCount = pagesTreeCountMatch ? Number(pagesTreeCountMatch[1]) : 0;
  const pageCount = Math.max(pageMatches ? pageMatches.length : 0, declaredCount, boxes.length > 0 ? 1 : 0);

  const defaultBox: [number, number, number, number] = boxes[0] ?? [0, 0, 612, 792]; // US Letter fallback
  const pages: PdfPageInfo[] = [];
  for (let i = 0; i < Math.max(1, pageCount); i++) {
    const box = boxes[i] ?? defaultBox;
    const wMm = round3(Math.abs(box[2] - box[0]) * PT_TO_MM);
    const hMm = round3(Math.abs(box[3] - box[1]) * PT_TO_MM);
    pages.push({ pageIndex: i + 1, mediaBoxPt: box, widthMm: wMm, heightMm: hMm });
  }

  const hasTextStreams = /\bBT\b[\s\S]{0,4000}?\bET\b/.test(text) || /\/Font\b/.test(text);
  const hasVectorStreams =
    /\d+\s+\d+\s+m\s+[\s\S]{0,500}?\b[lScfB]\b/.test(text) || /\/FlateDecode\b/.test(text);
  const hasEmbeddedFonts = /\/FontFile[23]?\b|\/CIDFontType[02]\b|\/Type0\b/.test(text);
  const hasXObjects = /\/XObject\b|\/Subtype\s*\/Image\b|\/Subtype\s*\/Form\b|\/Shading\b/.test(text);
  const isIllustratorHybrid = /Adobe Illustrator|AIPrivateData|%AI\d+/.test(text);

  // Probe the native vector PDF importer so vector PDFs (including compressed / CID-font plots)
  // route cleanly to editable vectors while raster-only / unreadable PDFs keep raster fallback.
  const vecProbe = parsePdfToNodes(bytes);
  const needsFallback = hasEmbeddedFonts || hasXObjects || /\/FlateDecode\b/.test(text);
  const canImportNativeVector = vecProbe.ok || !needsFallback;

  const fallbackReasons: string[] = [];
  if (hasEmbeddedFonts) fallbackReasons.push("embedded CID/Type0 fonts");
  if (hasXObjects) fallbackReasons.push("raster/form XObjects");
  if (/\/FlateDecode\b/.test(text)) fallbackReasons.push("compressed PDF streams");

  const fallbackHint = canImportNativeVector
    ? vecProbe.warnings[0] ?? null
    : `Detected ${fallbackReasons.join(", ")}. Render via OS/browser PDF engine or desktop vector rasterizer for 100% typographic fidelity.`;

  return {
    valid: true,
    pdfVersion,
    pageCount: vecProbe.ok && vecProbe.pageCount > 0 ? vecProbe.pageCount : pageCount,
    widthMm: vecProbe.ok && vecProbe.widthMm > 0 ? vecProbe.widthMm : (pages[0]?.widthMm ?? 0),
    heightMm: vecProbe.ok && vecProbe.heightMm > 0 ? vecProbe.heightMm : (pages[0]?.heightMm ?? 0),
    pages,
    hasVectorStreams: hasVectorStreams || vecProbe.pathCount > 0,
    hasTextStreams: hasTextStreams || vecProbe.textCount > 0,
    hasEmbeddedFonts,
    hasXObjects,
    isIllustratorHybrid,
    importRecommendation: canImportNativeVector ? "native-vector" : "browser-raster-fallback",
    fallbackHint,
  };
}
