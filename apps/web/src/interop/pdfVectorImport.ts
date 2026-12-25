// Vector PDF -> editable scene nodes, for plots from R, matplotlib, Prism, FlowJo and Illustrator.
//
// Pure TypeScript, synchronous, no dependencies: the same code runs in the browser and in Node.
// Input is untrusted. Sizes, nesting, operator counts and output nodes are bounded, every emitted
// number is finite and rounded to the schema's precision, and nothing in the file is executed.
import { mm3 } from "../scene/canonical";
import type { BlendMode, FillPattern, Hex, PathAnchor, PathLineCap, PathLineJoin, Point, ShapeNode, TextNode, VectorPathNode } from "../scene/types";
import {
  combineRegions, flattenPath, intersectSegmentCubic, pathBoundsMm, polygonSignedArea, simplifyPolylineDP, splitCubicAt, type PolygonRegion, type Vec2,
} from "../scene/vectorMath";

export const MAX_PDF_BYTES = 50 * 1024 * 1024;
/** Decompressed size limit for one stream. */
export const MAX_PDF_STREAM_BYTES = 25 * 1024 * 1024;
/** Decompressed size limit for the whole file. */
const MAX_PDF_TOTAL_STREAM_BYTES = 100 * 1024 * 1024;
/** Scene node limit per import. */
export const MAX_PDF_NODES = 10_000;
const MAX_OBJECTS = 300_000;
const MAX_OPERATORS = 3_000_000;
const MAX_NESTING = 64;
const MAX_FORM_DEPTH = 12;
const MAX_GSTATE_DEPTH = 512;
const MAX_OPERANDS = 512;
/** Total anchors that may go through polygon clipping per page. */
const MAX_CLIP_WORK = 200_000;
const MAX_CMAP_ENTRIES = 70_000;
/** Bytes parsed in total, counting repeats: forms, tiles and objects can be read many times over. */
const MAX_PARSED_BYTES = 300 * 1024 * 1024;
/** Backstop for files built to be slow; ordinary figures take well under two seconds. */
const MAX_IMPORT_MS = 20_000;
/** What an unreadable stream uses of the decompression budget. */
const FAILED_STREAM_COST = 5 * 1024 * 1024;
const MAX_STRING_BYTES = 65_536;
const MAX_MASKS = 32;
// Schema limits (scene/validate.ts)
const MAX_ANCHORS = 4096;
const MAX_CONTOURS = 65;
const MAX_COORD_MM = 100_000;
const MAX_STROKE_PT = 10_000;
const MAX_DASH_PT = 1000;
/** Curve handles may lie off the page, but past this the curve arithmetic itself could overflow. */
const MAX_REACH_MM = 1e12;
/** Tile readings kept per pattern, one for each ink and placement. */
const MAX_TILE_LOOKS = 4096;

const PT_TO_MM = 25.4 / 72;
/** PDF's "thinnest visible line" (width 0) as a printable hairline. */
const HAIRLINE_PT = 0.25;

export class PdfImportError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PdfImportError";
  }
}

export type PdfSceneNode = VectorPathNode | ShapeNode | TextNode;

export type PdfVectorImportOptions = {
  /** Zero-based page to import. */
  pageIndex?: number;
  /** Prefix for generated node ids. */
  idPrefix?: string;
};

export type PdfVectorImportResult = {
  /** Back to front, in page mm with the origin at the top left. */
  nodes: PdfSceneNode[];
  widthMm: number;
  heightMm: number;
  stats: {
    /** Path and shape nodes. */
    pathCount: number;
    textCount: number;
    pageCount: number;
    /** What the import dropped or approximated. */
    warnings: string[];
  };
};

// ---- Inflate (RFC 1950 / 1951) ----

type Huffman = { fast: Uint16Array; count: Uint16Array; symbol: Uint16Array };
const FAST_BITS = 9;

function buildHuffman(lengths: Uint8Array, from: number, to: number): Huffman {
  const count = new Uint16Array(16);
  for (let i = from; i < to; i++) count[lengths[i]]++;
  count[0] = 0;
  let left = 1;
  const next = new Uint16Array(16);
  const offs = new Uint16Array(16);
  for (let len = 1, code = 0; len <= 15; len++) {
    left = left * 2 - count[len];
    if (left < 0) throw new PdfImportError("Corrupt compressed data (over-subscribed Huffman code).");
    next[len] = code;
    code = (code + count[len]) << 1;
    if (len < 15) offs[len + 1] = offs[len] + count[len];
  }
  const symbol = new Uint16Array(to - from);
  const fast = new Uint16Array(1 << FAST_BITS);
  for (let sym = 0; sym < to - from; sym++) {
    const len = lengths[from + sym];
    if (len === 0) continue;
    symbol[offs[len]++] = sym;
    let code = next[len]++;
    if (len > FAST_BITS) continue;
    let rev = 0;
    for (let k = 0; k < len; k++, code >>= 1) rev = (rev << 1) | (code & 1);
    for (let j = rev; j < fast.length; j += 1 << len) fast[j] = (len << 9) | sym;
  }
  return { fast, count, symbol };
}

const LEN_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195, 227, 258];
const LEN_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0];
const DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073, 4097, 6145, 8193, 12289, 16385, 24577];
const DIST_EXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13];
const CODE_ORDER = [16, 17, 18, 0, 8, 7, 9, 6, 10, 5, 11, 4, 12, 3, 13, 2, 14, 1, 15];

let fixedCodes: [Huffman, Huffman] | null = null;
function fixedHuffman(): [Huffman, Huffman] {
  if (!fixedCodes) {
    const l = new Uint8Array(288).fill(8, 0, 144).fill(9, 144, 256).fill(7, 256, 280).fill(8, 280);
    fixedCodes = [buildHuffman(l, 0, 288), buildHuffman(new Uint8Array(30).fill(5), 0, 30)];
  }
  return fixedCodes;
}

/** Decompress a zlib stream, refusing to produce more than `maxOut` bytes. Trailing bytes are ignored. */
export function inflateZlib(src: Uint8Array, maxOut = MAX_PDF_STREAM_BYTES): Uint8Array {
  if (src.length < 2 || (src[0] & 15) !== 8 || ((src[0] << 8) | src[1]) % 31 !== 0 || src[1] & 32) {
    throw new PdfImportError("Compressed data has no valid zlib header.");
  }
  let out = new Uint8Array(Math.min(maxOut, Math.max(1024, src.length * 4)));
  let outPos = 0;
  let pos = 2;
  let hold = 0;
  let bits = 0;

  const refill = () => {
    while (bits <= 24) {
      hold |= (pos < src.length ? src[pos] : 0) << bits;
      pos++;
      bits += 8;
    }
    if (pos > src.length + 8) throw new PdfImportError("Compressed data ends early.");
  };
  const take = (n: number): number => {
    if (bits < n) refill();
    const v = hold & ((1 << n) - 1);
    hold >>>= n;
    bits -= n;
    return v;
  };
  const decode = (h: Huffman): number => {
    if (bits < 15) refill();
    const e = h.fast[hold & ((1 << FAST_BITS) - 1)];
    if (e) {
      hold >>>= e >> 9;
      bits -= e >> 9;
      return e & 511;
    }
    let code = 0;
    let first = 0;
    let index = 0;
    for (let len = 1; len <= 15; len++) {
      code |= (hold >>> (len - 1)) & 1;
      const c = h.count[len];
      if (code - c < first) {
        hold >>>= len;
        bits -= len;
        return h.symbol[index + (code - first)];
      }
      index += c;
      first = (first + c) << 1;
      code <<= 1;
    }
    throw new PdfImportError("Corrupt compressed data (invalid code).");
  };
  const reserve = (n: number) => {
    const need = outPos + n;
    if (need > maxOut) throw new PdfImportError(`Decompressed stream exceeds ${Math.round(maxOut / (1024 * 1024))} MB.`);
    if (need <= out.length) return;
    const grown = new Uint8Array(Math.min(maxOut, Math.max(need, out.length * 2)));
    grown.set(out.subarray(0, outPos));
    out = grown;
  };

  for (let last = 0; !last; ) {
    last = take(1);
    const type = take(2);
    if (type === 0) {
      take(bits & 7);
      // Return whole unread bytes to the input
      pos -= bits >> 3;
      hold = 0;
      bits = 0;
      const len = src[pos] | (src[pos + 1] << 8);
      if (pos + 4 + len > src.length || (len ^ 0xffff) !== (src[pos + 2] | (src[pos + 3] << 8))) {
        throw new PdfImportError("Corrupt compressed data (bad stored block).");
      }
      reserve(len);
      out.set(src.subarray(pos + 4, pos + 4 + len), outPos);
      outPos += len;
      pos += 4 + len;
      continue;
    }
    if (type === 3) throw new PdfImportError("Corrupt compressed data (bad block type).");
    let lit: Huffman;
    let dst: Huffman;
    if (type === 1) {
      [lit, dst] = fixedHuffman();
    } else {
      const nlen = take(5) + 257;
      const ndist = take(5) + 1;
      const ncode = take(4) + 4;
      const lengths = new Uint8Array(320);
      for (let i = 0; i < ncode; i++) lengths[CODE_ORDER[i]] = take(3);
      const lencode = buildHuffman(lengths, 0, 19);
      lengths.fill(0);
      for (let i = 0; i < nlen + ndist; ) {
        const sym = decode(lencode);
        if (sym < 16) {
          lengths[i++] = sym;
          continue;
        }
        if (sym === 16 && i === 0) throw new PdfImportError("Corrupt compressed data (bad code lengths).");
        const prev = sym === 16 ? lengths[i - 1] : 0;
        const rep = sym === 16 ? 3 + take(2) : sym === 17 ? 3 + take(3) : 11 + take(7);
        if (i + rep > nlen + ndist) throw new PdfImportError("Corrupt compressed data (bad code lengths).");
        lengths.fill(prev, i, i + rep);
        i += rep;
      }
      lit = buildHuffman(lengths, 0, nlen);
      dst = buildHuffman(lengths, nlen, nlen + ndist);
    }
    for (;;) {
      const sym = decode(lit);
      if (sym < 256) {
        if (outPos === out.length) reserve(1);
        out[outPos++] = sym;
        continue;
      }
      if (sym === 256) break;
      const li = sym - 257;
      if (li >= 29) throw new PdfImportError("Corrupt compressed data (bad length).");
      const len = LEN_BASE[li] + take(LEN_EXTRA[li]);
      const di = decode(dst);
      if (di >= 30) throw new PdfImportError("Corrupt compressed data (bad distance).");
      const distance = DIST_BASE[di] + take(DIST_EXTRA[di]);
      if (distance > outPos) throw new PdfImportError("Corrupt compressed data (distance too far back).");
      reserve(len);
      for (let k = 0; k < len; k++, outPos++) out[outPos] = out[outPos - distance];
    }
  }
  if (pos - (bits >> 3) > src.length) throw new PdfImportError("Compressed data ends early.");
  return out.subarray(0, outPos);
}

// ---- PDF values and lexer ----

class Name {
  constructor(readonly name: string) {}
}
class Ref {
  constructor(readonly num: number) {}
}
class Operator {
  constructor(readonly op: string) {}
}
class PdfStream {
  constructor(readonly dict: Dict, readonly raw: Uint8Array) {}
}
type Dict = Map<string, Value>;
type Value = number | boolean | null | Name | Ref | Operator | Uint8Array | PdfStream | Value[] | Dict;

// 1 = whitespace, 2 = delimiter
const CHAR_CLASS = new Uint8Array(256);
for (const c of [0, 9, 10, 12, 13, 32]) CHAR_CLASS[c] = 1;
for (const c of "()<>[]{}/%") CHAR_CLASS[c.charCodeAt(0)] = 2;

const hexDigit = (c: number): number =>
  c >= 48 && c <= 57 ? c - 48 : c >= 65 && c <= 70 ? c - 55 : c >= 97 && c <= 102 ? c - 87 : -1;
const latin1 = (b: Uint8Array): string => {
  let s = "";
  for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192));
  return s;
};

const EOF = Symbol("eof");
const CLOSE_ARRAY = new Operator("]");
const CLOSE_DICT = new Operator(">>");

class Lexer {
  constructor(readonly b: Uint8Array, public pos = 0) {}

  skipSpace(): void {
    const { b } = this;
    while (this.pos < b.length) {
      const c = b[this.pos];
      if (CHAR_CLASS[c] === 1) this.pos++;
      else if (c === 37) while (this.pos < b.length && b[this.pos] !== 10 && b[this.pos] !== 13) this.pos++;
      else return;
    }
  }

  /** Next value. With `refs`, `12 0 R` reads as a reference; bare words read as operators. */
  read(refs: boolean, depth = 0): Value | typeof EOF {
    if (depth > MAX_NESTING) throw new PdfImportError("PDF objects are nested too deeply.");
    this.skipSpace();
    const { b } = this;
    if (this.pos >= b.length) return EOF;
    const c = b[this.pos];
    if ((c >= 48 && c <= 57) || c === 43 || c === 45 || c === 46) return this.number(refs);
    if (c === 47) return this.name();
    if (c === 40) return this.literalString();
    if (c === 91) {
      this.pos++;
      const arr: Value[] = [];
      for (;;) {
        const v = this.read(refs, depth + 1);
        if (v === EOF || v === CLOSE_ARRAY) return arr;
        if (!(v instanceof Operator)) arr.push(v);
      }
    }
    if (c === 60) {
      if (b[this.pos + 1] !== 60) return this.hexString();
      this.pos += 2;
      const dict: Dict = new Map();
      for (;;) {
        const k = this.read(refs, depth + 1);
        if (k === EOF || k === CLOSE_DICT) return dict;
        if (!(k instanceof Name)) continue;
        const v = this.read(refs, depth + 1);
        if (v === EOF || v === CLOSE_DICT) return dict;
        if (!(v instanceof Operator)) dict.set(k.name, v);
      }
    }
    if (c === 93) {
      this.pos++;
      return CLOSE_ARRAY;
    }
    if (c === 62 && b[this.pos + 1] === 62) {
      this.pos += 2;
      return CLOSE_DICT;
    }
    if (CHAR_CLASS[c] === 2) {
      this.pos++;
      return new Operator(String.fromCharCode(c));
    }
    const start = this.pos;
    while (this.pos < b.length && CHAR_CLASS[b[this.pos]] === 0) this.pos++;
    const word = latin1(b.subarray(start, Math.min(this.pos, start + 32)));
    if (word === "true") return true;
    if (word === "false") return false;
    if (word === "null") return null;
    return new Operator(word);
  }

  private number(refs: boolean): Value {
    const { b } = this;
    let neg = false;
    while (b[this.pos] === 43 || b[this.pos] === 45) {
      if (b[this.pos] === 45) neg = true;
      this.pos++;
    }
    let v = 0;
    let frac = 0;
    let isInt = true;
    for (; this.pos < b.length; this.pos++) {
      const c = b[this.pos];
      if (c >= 48 && c <= 57) {
        if (isInt) v = v * 10 + (c - 48);
        else {
          v += (c - 48) * frac;
          frac /= 10;
        }
      } else if (c === 46 && isInt) {
        isInt = false;
        frac = 0.1;
      } else if (c !== 45) {
        break; // "12-3" is read as 12, as other readers do
      } else {
        while (this.pos < b.length && CHAR_CLASS[b[this.pos]] === 0) this.pos++;
        break;
      }
    }
    if (!Number.isFinite(v)) v = 0;
    if (refs && isInt && !neg) {
      const m = this.refTail();
      if (m) return new Ref(v);
    }
    return neg ? -v : v;
  }

  private refTail(): boolean {
    const { b } = this;
    let p = this.pos;
    const from = p;
    while (CHAR_CLASS[b[p]] === 1) p++;
    if (p === from) return false;
    const gen = p;
    while (b[p] >= 48 && b[p] <= 57) p++;
    if (p === gen) return false;
    const gap = p;
    while (CHAR_CLASS[b[p]] === 1) p++;
    if (p === gap || b[p] !== 82 || (p + 1 < b.length && CHAR_CLASS[b[p + 1]] === 0)) return false;
    this.pos = p + 1;
    return true;
  }

  private name(): Name {
    const { b } = this;
    let s = "";
    for (this.pos++; this.pos < b.length && CHAR_CLASS[b[this.pos]] === 0; this.pos++) {
      let c = b[this.pos];
      if (c === 35) {
        const hi = hexDigit(b[this.pos + 1]);
        const lo = hexDigit(b[this.pos + 2]);
        if (hi >= 0 && lo >= 0) {
          c = hi * 16 + lo;
          this.pos += 2;
        }
      }
      if (s.length < 256) s += String.fromCharCode(c);
    }
    return new Name(s);
  }

  private literalString(): Uint8Array {
    const { b } = this;
    const out: number[] = [];
    let depth = 1;
    for (this.pos++; this.pos < b.length; this.pos++) {
      let c = b[this.pos];
      if (c === 41 && --depth === 0) {
        this.pos++;
        break;
      }
      if (c === 40) depth++;
      if (c === 92) {
        c = b[++this.pos];
        const simple = "nrtbf".indexOf(String.fromCharCode(c));
        if (simple >= 0) c = [10, 13, 9, 8, 12][simple];
        else if (c >= 48 && c <= 55) {
          let v = c - 48;
          for (let k = 0; k < 2 && b[this.pos + 1] >= 48 && b[this.pos + 1] <= 55; k++) v = v * 8 + (b[++this.pos] - 48);
          c = v & 255;
        } else if (c === 13) {
          if (b[this.pos + 1] === 10) this.pos++;
          continue;
        } else if (c === 10) continue;
      }
      if (c !== undefined && out.length < MAX_STRING_BYTES) out.push(c);
    }
    return Uint8Array.from(out);
  }

  hexString(): Uint8Array {
    const { b } = this;
    const out: number[] = [];
    let hi = -1;
    for (this.pos++; this.pos < b.length; this.pos++) {
      if (b[this.pos] === 62) {
        this.pos++;
        break;
      }
      const d = hexDigit(b[this.pos]);
      if (d < 0) continue;
      if (hi < 0) hi = d;
      else {
        if (out.length < MAX_STRING_BYTES) out.push(hi * 16 + d);
        hi = -1;
      }
    }
    if (hi >= 0) out.push(hi * 16);
    return Uint8Array.from(out);
  }
}

function matchesAt(b: Uint8Array, pos: number, word: string): boolean {
  for (let i = 0; i < word.length; i++) if (b[pos + i] !== word.charCodeAt(i)) return false;
  return true;
}

// ---- Document structure ----

type Page = { dict: Dict; resources: Value | undefined; mediaBox: Value | undefined; rotate: Value | undefined };

class PdfDocument {
  private objects = new Map<number, { at: number; value: Value }>();
  private trailers: Dict[] = [];
  private decoded = new Map<PdfStream, Uint8Array>();
  private decodedTotal = 0;
  private parsedBytes = 0;
  private readonly startedAt = performance.now();
  private unicodeMaps = new Map<PdfStream, Map<number, string>>();
  readonly warnings = new Set<string>();

  constructor(private readonly b: Uint8Array) {
    this.scan();
    if (this.trailers.some((t) => t.has("Encrypt"))) {
      throw new PdfImportError("This PDF is encrypted. Re-export it without a password or permissions restrictions.");
    }
    this.expandObjectStreams();
  }

  /** Account for `bytes` about to be (or just) parsed, and stop files built to take forever. */
  spend(bytes: number): void {
    this.parsedBytes += bytes;
    if (this.parsedBytes > MAX_PARSED_BYTES || performance.now() - this.startedAt > MAX_IMPORT_MS) {
      throw new PdfImportError("Import stopped: this PDF is too complex to process.");
    }
  }

  /**
   * Index objects by scanning the file rather than trusting its cross-reference table, which is often
   * damaged by mail gateways and editors. Stream bodies are skipped, and later revisions win.
   */
  private scan(): void {
    const { b } = this;
    let noEndstream = false;
    for (let i = 0; i < b.length; i++) {
      if (b[i] === 116 && matchesAt(b, i, "trailer")) {
        const lx = new Lexer(b, i + 7);
        const v = this.tryRead(lx);
        if (v instanceof Map) this.trailers.push(v);
        i += 6;
        continue;
      }
      if (b[i] !== 111 || !matchesAt(b, i, "obj") || CHAR_CLASS[b[i + 3] ?? 32] === 0) continue;
      const num = this.objectNumberBefore(i);
      if (num < 0) continue;
      const lx = new Lexer(b, i + 3);
      let value = this.tryRead(lx);
      if (value instanceof Map) {
        const dict = value;
        const save = lx.pos;
        lx.skipSpace();
        if (matchesAt(b, lx.pos, "stream")) {
          let start = lx.pos + 6;
          if (b[start] === 13) start++;
          if (b[start] === 10) start++;
          const declared = dict.get("Length");
          let end = -1;
          if (typeof declared === "number" && Number.isInteger(declared) && declared >= 0 && start + declared <= b.length) {
            let p = start + declared;
            while (CHAR_CLASS[b[p]] === 1) p++;
            if (matchesAt(b, p, "endstream")) end = start + declared;
          }
          if (end < 0 && !noEndstream) {
            for (let p = start; p < b.length; p++) {
              if (b[p] === 101 && matchesAt(b, p, "endstream")) {
                end = p;
                break;
              }
            }
            noEndstream = end < 0;
          }
          if (end < 0) end = b.length;
          value = new PdfStream(dict, b.subarray(start, end));
          if (nameOf(dict.get("Type")) === "XRef") this.trailers.push(dict);
          lx.pos = end;
        } else {
          lx.pos = save;
        }
      }
      if (this.objects.size >= MAX_OBJECTS && !this.objects.has(num)) {
        throw new PdfImportError(`PDF has more than ${MAX_OBJECTS} objects.`);
      }
      this.objects.set(num, { at: i, value });
      i = Math.max(i, lx.pos - 1);
    }
  }

  private objectNumberBefore(i: number): number {
    const { b } = this;
    let p = i - 1;
    const digits = (): number => {
      const end = p;
      while (p >= 0 && b[p] >= 48 && b[p] <= 57 && end - p < 10) p--;
      if (p === end) return -1;
      return Number(latin1(b.subarray(p + 1, end + 1)));
    };
    const gap = () => {
      const s = p;
      while (p >= 0 && CHAR_CLASS[b[p]] === 1 && s - p < 16) p--;
      return s !== p;
    };
    if (!gap() || digits() < 0 || !gap()) return -1;
    return digits();
  }

  private tryRead(lx: Lexer): Value {
    const from = lx.pos;
    let v: Value | typeof EOF = null;
    try {
      v = lx.read(true);
    } catch {
      // Nested too deeply: treat as missing
    }
    this.spend(Math.max(0, lx.pos - from));
    return v === EOF || v instanceof Operator ? null : v;
  }

  private expandObjectStreams(): void {
    for (const [, { at, value }] of [...this.objects]) {
      if (!(value instanceof PdfStream) || nameOf(value.dict.get("Type")) !== "ObjStm") continue;
      const data = this.streamData(value);
      const count = Math.min(this.num(value.dict.get("N")) ?? 0, MAX_OBJECTS);
      const first = this.num(value.dict.get("First")) ?? 0;
      const head = new Lexer(data);
      for (let k = 0; k < count; k++) {
        const num = head.read(false);
        const off = head.read(false);
        if (typeof num !== "number" || typeof off !== "number") break;
        const existing = this.objects.get(num);
        if (existing && existing.at > at) continue;
        if (this.objects.size >= MAX_OBJECTS) throw new PdfImportError(`PDF has more than ${MAX_OBJECTS} objects.`);
        this.objects.set(num, { at, value: this.tryRead(new Lexer(data, first + off)) });
      }
    }
  }

  get(v: Value | undefined): Value | undefined {
    for (let hops = 0; v instanceof Ref; hops++) {
      if (hops > 16) return undefined;
      v = this.objects.get(v.num)?.value;
    }
    return v;
  }
  num(v: Value | undefined): number | undefined {
    const r = this.get(v);
    return typeof r === "number" && Number.isFinite(r) ? r : undefined;
  }
  dict(v: Value | undefined): Dict | undefined {
    const r = this.get(v);
    return r instanceof Map ? r : r instanceof PdfStream ? r.dict : undefined;
  }
  array(v: Value | undefined): Value[] | undefined {
    const r = this.get(v);
    return Array.isArray(r) ? r : undefined;
  }
  name(v: Value | undefined): string | undefined {
    return nameOf(this.get(v));
  }
  /** Numbers of an array. Only font widths run long; the rest are matrices, boxes and ranges. */
  nums(v: Value | undefined, limit = 64): number[] | undefined {
    return this.array(v)?.slice(0, limit).map((x) => this.num(x) ?? 0);
  }
  unicodeMap(s: PdfStream): Map<number, string> {
    let map = this.unicodeMaps.get(s);
    if (!map) {
      const data = this.streamData(s);
      this.spend(data.length);
      map = parseToUnicode(data);
      this.unicodeMaps.set(s, map);
    }
    return map;
  }

  /** Decoded stream bytes; an undecodable stream yields no bytes and a warning. */
  streamData(s: PdfStream): Uint8Array {
    const cached = this.decoded.get(s);
    if (cached) return cached;
    let data = s.raw;
    try {
      const f = this.get(s.dict.get("Filter"));
      const filters = (Array.isArray(f) ? f : f ? [f] : []).map((x) => this.name(x));
      const p = this.get(s.dict.get("DecodeParms"));
      const parms = Array.isArray(p) ? p : [p];
      filters.forEach((name, i) => {
        const budget = Math.min(MAX_PDF_STREAM_BYTES, MAX_PDF_TOTAL_STREAM_BYTES - this.decodedTotal);
        if (budget <= 0 || i >= 8) throw new PdfImportError("too much compressed data");
        const flate = name === "FlateDecode" || name === "Fl";
        if (flate) data = inflateZlib(data, budget);
        else if (name === "ASCIIHexDecode" || name === "AHx") data = decodeAsciiHex(data, budget);
        else if (name === "ASCII85Decode" || name === "A85") data = decodeAscii85(data, budget);
        else throw new PdfImportError(`unsupported filter ${name ?? "?"}`);
        // Every stage counts: a chain can blow up in the middle and still end small
        this.decodedTotal += data.length;
        if (flate) data = this.unpredict(data, this.dict(parms[i]));
      });
      if (filters.length === 0) this.decodedTotal += data.length;
      if (data.length > MAX_PDF_STREAM_BYTES) throw new PdfImportError(`Stream exceeds ${MAX_PDF_STREAM_BYTES / (1024 * 1024)} MB.`);
    } catch (e) {
      this.warnings.add(`A content stream could not be read: ${e instanceof Error ? e.message : "unknown error"}`);
      data = new Uint8Array(0);
      this.decodedTotal += FAILED_STREAM_COST;
    }
    this.decoded.set(s, data);
    return data;
  }

  /** Undo PNG row predictors. */
  private unpredict(data: Uint8Array, parms: Dict | undefined): Uint8Array {
    const predictor = this.num(parms?.get("Predictor")) ?? 1;
    if (predictor < 2) return data;
    if (predictor < 10) throw new PdfImportError("unsupported TIFF predictor");
    const colors = this.num(parms?.get("Colors")) ?? 1;
    const bpc = this.num(parms?.get("BitsPerComponent")) ?? 8;
    const columns = this.num(parms?.get("Columns")) ?? 1;
    const bpp = Math.max(1, Math.ceil((colors * bpc) / 8));
    const row = Math.ceil((colors * bpc * columns) / 8);
    if (!(row >= 1 && row <= data.length)) throw new PdfImportError("bad predictor parameters");
    const rows = Math.floor(data.length / (row + 1));
    const out = new Uint8Array(rows * row);
    for (let r = 0; r < rows; r++) {
      const type = data[r * (row + 1)];
      const src = r * (row + 1) + 1;
      const dst = r * row;
      for (let i = 0; i < row; i++) {
        const left = i >= bpp ? out[dst + i - bpp] : 0;
        const up = r > 0 ? out[dst + i - row] : 0;
        const diag = r > 0 && i >= bpp ? out[dst + i - row - bpp] : 0;
        let add = 0;
        if (type === 1) add = left;
        else if (type === 2) add = up;
        else if (type === 3) add = (left + up) >> 1;
        else if (type === 4) {
          const p = left + up - diag;
          const [pa, pb, pc] = [Math.abs(p - left), Math.abs(p - up), Math.abs(p - diag)];
          add = pa <= pb && pa <= pc ? left : pb <= pc ? up : diag;
        }
        out[dst + i] = data[src + i] + add;
      }
    }
    return out;
  }

  catalog(): Dict | undefined {
    for (const t of [...this.trailers].reverse()) {
      const root = this.dict(t.get("Root"));
      if (root) return root;
    }
    for (const { value } of this.objects.values()) {
      if (value instanceof Map && nameOf(value.get("Type")) === "Catalog") return value;
    }
    return undefined;
  }

  pages(): Page[] {
    const out: Page[] = [];
    const seen = new Set<Dict>();
    const visit = (v: Value | undefined, inherited: Omit<Page, "dict">, depth: number) => {
      const d = this.dict(v);
      if (!d || seen.has(d) || depth > MAX_NESTING) return;
      seen.add(d);
      const here = {
        resources: d.get("Resources") ?? inherited.resources,
        mediaBox: d.get("MediaBox") ?? inherited.mediaBox,
        rotate: d.get("Rotate") ?? inherited.rotate,
      };
      const kids = this.array(d.get("Kids"));
      if (kids) for (const k of kids) visit(k, here, depth + 1);
      else out.push({ dict: d, ...here });
    };
    const none = { resources: undefined, mediaBox: undefined, rotate: undefined };
    visit(this.catalog()?.get("Pages"), none, 0);
    if (out.length === 0) {
      for (const { value } of this.objects.values()) {
        if (value instanceof Map && nameOf(value.get("Type")) === "Page") visit(value, none, 0);
      }
    }
    return out;
  }

  /** Optional-content groups (layers) that are switched off by default. */
  hiddenLayers(): Set<Dict> {
    const config = this.dict(this.dict(this.catalog()?.get("OCProperties"))?.get("D"));
    return new Set((this.array(config?.get("OFF")) ?? []).map((r) => this.dict(r)).filter((d) => d !== undefined));
  }
}

const nameOf = (v: Value | undefined): string | undefined => (v instanceof Name ? v.name : undefined);

/** Growing output buffer that refuses to pass `max`, checked before every write. */
class ByteSink {
  private buf: Uint8Array;
  private size = 0;
  constructor(private readonly max: number) {
    this.buf = new Uint8Array(Math.min(max, 4096));
  }
  push(v: number): void {
    if (this.size >= this.max) throw new PdfImportError(`Decoded stream exceeds its limit of ${this.max} bytes.`);
    if (this.size === this.buf.length) {
      const grown = new Uint8Array(Math.min(this.max, this.buf.length * 2));
      grown.set(this.buf);
      this.buf = grown;
    }
    this.buf[this.size++] = v;
  }
  bytes(): Uint8Array {
    return this.buf.subarray(0, this.size);
  }
}

/** Decode an ASCIIHex stream, refusing to produce more than `maxOut` bytes. */
export function decodeAsciiHex(b: Uint8Array, maxOut: number): Uint8Array {
  const out = new ByteSink(maxOut);
  let hi = -1;
  for (const c of b) {
    if (c === 62) break; // ">"
    const d = hexDigit(c);
    if (d < 0) continue;
    if (hi < 0) hi = d;
    else {
      out.push(hi * 16 + d);
      hi = -1;
    }
  }
  if (hi >= 0) out.push(hi * 16);
  return out.bytes();
}

/** Decode an ASCII85 stream, refusing to produce more than `maxOut` bytes. */
export function decodeAscii85(b: Uint8Array, maxOut: number): Uint8Array {
  const out = new ByteSink(maxOut);
  let value = 0;
  let digits = 0;
  const emit = (count: number) => {
    for (let k = 0; k < count; k++) out.push(Math.floor(value / 256 ** (3 - k)) & 255);
    value = digits = 0;
  };
  for (const c of b) {
    if (c === 126) break; // "~>"
    if (c === 122 && digits === 0) emit(4); // "z": four zero bytes
    else if (c >= 33 && c <= 117) {
      value = value * 85 + (c - 33);
      if (++digits === 5) emit(4);
    }
  }
  if (digits > 1) {
    const count = digits - 1;
    for (; digits < 5; digits++) value = value * 85 + 84;
    emit(count);
  }
  return out.bytes();
}

// ---- Colour ----

type Rgb = [number, number, number];
type ColorSpace = { n: number; initial: number[]; toRgb: (c: readonly number[]) => Rgb; pattern?: boolean };

const clamp01 = (v: number) => (v > 0 ? Math.min(1, v) : 0);
const hexOf = (rgb: Rgb): Hex =>
  `#${rgb.map((v) => Math.round(clamp01(v) * 255).toString(16).padStart(2, "0")).join("").toUpperCase()}`;

const GRAY: ColorSpace = { n: 1, initial: [0], toRgb: ([g]) => [g, g, g] };
const RGB: ColorSpace = { n: 3, initial: [0, 0, 0], toRgb: ([r, g, b]) => [r, g, b] };
const CMYK: ColorSpace = {
  n: 4,
  initial: [0, 0, 0, 1],
  toRgb: ([c, m, y, k]) => [(1 - clamp01(c)) * (1 - clamp01(k)), (1 - clamp01(m)) * (1 - clamp01(k)), (1 - clamp01(y)) * (1 - clamp01(k))],
};
const PATTERN: ColorSpace = { n: 0, initial: [], toRgb: () => [0.5, 0.5, 0.5], pattern: true };

function labToRgb(L: number, a: number, b: number): Rgb {
  const fy = (L + 16) / 116;
  const g = (t: number) => (t > 6 / 29 ? t * t * t : (108 / 841) * (t - 4 / 29));
  const X = 0.9642 * g(fy + a / 500), Y = g(fy), Z = 0.8249 * g(fy - b / 200);
  // D50 XYZ to linear sRGB (Bradford adapted)
  const lin: Rgb = [
    3.1338561 * X - 1.6168667 * Y - 0.4906146 * Z,
    -0.9787684 * X + 1.9161415 * Y + 0.033454 * Z,
    0.0719453 * X - 0.2289914 * Y + 1.4052427 * Z,
  ];
  return lin.map((v) => (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055)) as Rgb;
}

/** Evaluate a one-input PDF function (sampled, exponential or stitching); null if unsupported. */
function evalFunction(doc: PdfDocument, fn: Value | undefined, x: number, depth = 0): number[] | null {
  const d = doc.dict(fn);
  if (!d || depth > 8) return null;
  const domain = doc.nums(d.get("Domain")) ?? [0, 1];
  x = Math.max(domain[0], Math.min(domain[1], x));
  const type = doc.num(d.get("FunctionType"));
  if (type === 2) {
    const c0 = doc.nums(d.get("C0")) ?? [0];
    const c1 = doc.nums(d.get("C1")) ?? [1];
    const p = x ** (doc.num(d.get("N")) ?? 1);
    return c0.map((v, i) => v + p * ((c1[i] ?? 0) - v));
  }
  if (type === 3) {
    const fns = doc.array(d.get("Functions")) ?? [];
    const bounds = doc.nums(d.get("Bounds")) ?? [];
    const encode = doc.nums(d.get("Encode")) ?? [];
    let k = 0;
    while (k < bounds.length && x >= bounds[k]) k++;
    const lo = k === 0 ? domain[0] : bounds[k - 1];
    const hi = k < bounds.length ? bounds[k] : domain[1];
    const e0 = encode[2 * k] ?? 0;
    const e1 = encode[2 * k + 1] ?? 1;
    return evalFunction(doc, fns[k], hi > lo ? e0 + ((x - lo) / (hi - lo)) * (e1 - e0) : e0, depth + 1);
  }
  const stream = doc.get(fn);
  if (type === 0 && stream instanceof PdfStream && domain.length === 2 && doc.num(d.get("BitsPerSample")) === 8) {
    const size = doc.nums(d.get("Size"))?.[0] ?? 0;
    const range = doc.nums(d.get("Range")) ?? [];
    const n = range.length / 2;
    const data = doc.streamData(stream);
    if (size < 1 || n < 1 || n > 32 || data.length < size * n) return null;
    const pos = domain[1] > domain[0] ? ((x - domain[0]) / (domain[1] - domain[0])) * (size - 1) : 0;
    const i = Math.min(size - 1, Math.floor(pos));
    const j = Math.min(size - 1, i + 1);
    return Array.from({ length: n }, (_, k) => {
      const v = (data[i * n + k] + (data[j * n + k] - data[i * n + k]) * (pos - i)) / 255;
      return range[2 * k] + v * (range[2 * k + 1] - range[2 * k]);
    });
  }
  return null;
}

function resolveColorSpace(doc: PdfDocument, v: Value | undefined, resources: Dict | undefined, depth = 0): ColorSpace {
  const r = doc.get(v);
  if (depth > 8) return GRAY;
  if (r instanceof Name) {
    switch (r.name) {
      case "DeviceGray": case "CalGray": case "G": return GRAY;
      case "DeviceRGB": case "CalRGB": case "RGB": return RGB;
      case "DeviceCMYK": case "CMYK": return CMYK;
      case "Pattern": return PATTERN;
    }
    const named = doc.dict(resources?.get("ColorSpace"))?.get(r.name);
    return named === undefined ? GRAY : resolveColorSpace(doc, named, resources, depth + 1);
  }
  if (!Array.isArray(r)) return GRAY;
  const kind = doc.name(r[0]);
  if (kind === "ICCBased") {
    const n = doc.num(doc.dict(r[1])?.get("N"));
    return n === 4 ? CMYK : n === 1 ? GRAY : RGB;
  }
  if (kind === "Lab") return { n: 3, initial: [0, 0, 0], toRgb: ([l, a, b]) => labToRgb(l, a, b) };
  if (kind === "Separation" || kind === "DeviceN") {
    const n = kind === "DeviceN" ? Math.min(32, doc.array(r[1])?.length ?? 1) : 1;
    const base = resolveColorSpace(doc, r[2], resources, depth + 1);
    const isNone = kind === "Separation" && doc.name(r[1]) === "None";
    return {
      n,
      initial: new Array(n).fill(1),
      toRgb: (c) => {
        if (isNone) return [1, 1, 1];
        const alt = n === 1 ? evalFunction(doc, r[3], c[0]) : null;
        if (alt && alt.length >= base.n) return base.toRgb(alt);
        doc.warnings.add("Some spot colours use an unsupported tint function and were imported as gray.");
        const g = 1 - clamp01(Math.max(...c));
        return [g, g, g];
      },
    };
  }
  if (kind === "Pattern") return PATTERN;
  if (kind !== undefined) return resolveColorSpace(doc, r[0], resources, depth + 1);
  return GRAY;
}

/** The middle colour of a gradient; null when its function is unsupported. */
function shadingColor(doc: PdfDocument, shading: Dict): Rgb | null {
  const domain = doc.nums(shading.get("Domain")) ?? [0, 1];
  const mid = ((domain[0] ?? 0) + (domain[1] ?? 1)) / 2;
  const fn = doc.get(shading.get("Function"));
  const parts = (Array.isArray(fn) ? fn : [fn]).map((f) => evalFunction(doc, f, mid));
  if (parts.some((c) => c === null)) return null;
  const space = resolveColorSpace(doc, shading.get("ColorSpace"), undefined);
  const comps = parts.flatMap((c) => c ?? []);
  return !space.pattern && comps.length >= space.n ? space.toRgb(comps) : null;
}

const DIRECT_COLORS = new Map<string, ColorSpace>([["g", GRAY], ["G", GRAY], ["rg", RGB], ["RG", RGB], ["k", CMYK], ["K", CMYK]]);

type TileLook = { background: Rgb | null; ink: Rgb; hatch: Pick<FillPattern, "kind" | "spacingMm" | "strokePt"> | null; /** Upright grid, which the schema only has as a diagonal one. */ grid?: boolean };

/**
 * Read a repeating tile as background + hatch, the way plotting libraries write them: fill the cell,
 * then draw parallel lines or dots. `hatch` is null for any other artwork.
 */
function readTile(doc: PdfDocument, tile: PdfStream, toPage: Mat, ink: Rgb): TileLook {
  const data = doc.streamData(tile);
  doc.spend(data.length);
  const lx = new Lexer(data);
  const resources = doc.dict(tile.dict.get("Resources"));
  let fill = ink;
  let stroke = ink;
  let space = GRAY;
  let strokeSpace = GRAY;
  let lineWidth = 1;
  let background: Rgb | null = null;
  let mark: Rgb | null = null;
  let isCell = false;
  let lines: [Point, Point][] = [];
  const dots: Rect[] = [];
  let pts: Point[] = [];
  let curved = false;
  let artwork = false;
  let args: Value[] = [];
  const endSubpath = () => {
    if (curved) dots.push(boundsOfPoints(pts));
    else if (pts.length === 2) lines.push([pts[0], pts[1]]);
    else if (pts.length > 2) artwork = true;
    pts = [];
    curved = false;
  };
  for (let v = lx.read(false), count = 0; v !== EOF && count < 100_000; v = lx.read(false), count++) {
    if (!(v instanceof Operator)) {
      args.push(v);
      continue;
    }
    const c = args.filter((x): x is number => typeof x === "number");
    const direct = DIRECT_COLORS.get(v.op);
    if (direct && c.length >= direct.n) {
      if (v.op === v.op.toLowerCase()) fill = direct.toRgb(c);
      else stroke = direct.toRgb(c);
    }
    switch (v.op) {
      case "cs": space = resolveColorSpace(doc, args[0], resources); break;
      case "CS": strokeSpace = resolveColorSpace(doc, args[0], resources); break;
      case "sc": case "scn": if (!space.pattern && c.length >= space.n) fill = space.toRgb(c); break;
      case "SC": case "SCN": if (!strokeSpace.pattern && c.length >= strokeSpace.n) stroke = strokeSpace.toRgb(c); break;
      case "w": lineWidth = c[0] ?? 1; break;
      case "m": endSubpath(); pts.push(at(toPage, c[0] ?? 0, c[1] ?? 0)); break;
      case "l": pts.push(at(toPage, c[0] ?? 0, c[1] ?? 0)); break;
      case "c": pts.push(at(toPage, c[4] ?? 0, c[5] ?? 0)); curved = true; break;
      case "re": isCell = true; break;
      case "cm": case "Do": case "BT": case "BI": case "sh": artwork = true; break;
      case "f": case "F": case "f*": case "B": case "B*": case "b": case "b*": case "S": case "s": {
        endSubpath();
        const strokes = !/^f/i.test(v.op);
        if (isCell && !mark && lines.length + dots.length === 0) background ??= fill;
        else mark ??= strokes ? stroke : fill;
        isCell = false;
        break;
      }
    }
    args = [];
  }
  const look: TileLook = { background, ink: mark ?? background ?? ink, hatch: null };
  if (artwork || !mark || (lines.length > 0 && dots.length > 0)) return look;

  const widthPt = lineWidth * scaleOf(toPage) / PT_TO_MM;
  if (!Number.isFinite(widthPt)) return look;
  const strokePt = mm3(Math.min(20, Math.max(0.05, widthPt)));
  if (dots.length > 0) {
    const step = doc.nums(tile.dict.get("BBox")) ?? [];
    const cell = Math.abs((step[2] - step[0]) * (step[3] - step[1]) * (toPage[0] * toPage[3] - toPage[1] * toPage[2]));
    const spacingMm = mm3(Math.sqrt(cell / dots.length));
    const r = Math.max(...dots.slice(0, 64).map((d) => (d.x1 - d.x0) / 2)) + (strokePt * PT_TO_MM) / 2;
    // The renderer draws dots with a radius of 0.75 stroke widths
    if (spacingMm > 0 && spacingMm <= 20 && Number.isFinite(r)) {
      look.hatch = { kind: "dots", spacingMm, strokePt: mm3(Math.min(MAX_STROKE_PT, Math.max(0.05, r / 0.75 / PT_TO_MM))) };
    }
    return look;
  }
  const directions = [
    { kind: "horizontal", deg: 0 }, { kind: "hatch135", deg: 45 }, { kind: "vertical", deg: 90 }, { kind: "hatch45", deg: 135 },
  ] as const;
  lines = lines.filter(([a, b]) => Math.hypot(b[0] - a[0], b[1] - a[1]) > 1e-6);
  const found = directions.flatMap(({ kind, deg }) => {
    // Where each line meets the x axis (the y axis for horizontals): the renderer's spacing measure
    const crossings = lines.flatMap(([a, b]) => {
      const angle = (((Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI) + 360) % 180;
      const off = Math.min(Math.abs(angle - deg), 180 - Math.abs(angle - deg));
      if (off > 10) return [];
      return [kind === "horizontal" ? a[1] : a[0] - ((b[0] - a[0]) / (b[1] - a[1])) * a[1]];
    }).sort((x, y) => x - y);
    const gaps = crossings.slice(1).map((x, i) => x - crossings[i]).filter((g) => g > 1e-3).sort((x, y) => x - y);
    return gaps.length > 0 ? [{ kind, spacing: gaps[gaps.length >> 1] }] : [];
  });
  if (found.length === 0) return look;
  const spacingMm = mm3(Math.min(20, found[0].spacing));
  if (spacingMm > 0) look.hatch = { kind: found.length > 1 ? "crosshatch" : found[0].kind, spacingMm, strokePt };
  look.grid = found.length > 1 && found.some((f) => f.kind === "horizontal" || f.kind === "vertical");
  return look;
}

// ---- Fonts ----

type Font = {
  twoByte: boolean;
  /** Unicode for a character code, or null when the font does not say. */
  text: (code: number) => string | null;
  /** Advance in em. */
  width: (code: number) => number;
  /** Type 3 glyph space relative to the usual 1/1000 em. */
  emScale: number;
  family: string | undefined;
  bold: boolean;
  italic: boolean;
  dingbats: boolean;
};

const HELVETICA_WIDTHS = [
  278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278, 556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
  1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
  333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
];

/** Adobe Symbol encoding, from 0x20 and from 0xA0. */
const SYMBOL_LOW = " !∀#∃%&∋()∗+,−./0123456789:;<=>?≅ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖ[∴]⊥_\u203eαβχδεφγηιϕκλμνοπθρστυϖωξψζ{|}∼";
const SYMBOL_HIGH = "€ϒ′≤⁄∞ƒ♣♦♥♠↔←↑→↓°±″≥×∝∂•÷≠≡≈…⏐⎯↵ℵℑℜ℘⊗⊕∅∩∪⊃⊇⊄⊂⊆∈∉∠∇®©™∏√⋅¬∧∨⇔⇐⇑⇒⇓◊〈®©™∑";
const DINGBATS: Record<string, string> = { l: "●", m: "❍", n: "■", s: "▲", t: "▼", u: "◆", "4": "✔", "8": "✘", H: "★" };

/** Glyph names that are neither a single character nor `uniXXXX`. */
const GLYPH_NAMES = new Map<string, string>(
  (
    "space  |exclam !|quotedbl \"|numbersign #|dollar $|percent %|ampersand &|quotesingle '|quoteright ’|quoteleft ‘|parenleft (|parenright )|asterisk *|plus +|comma ,|hyphen -|minus −|period .|slash /|" +
    "zero 0|one 1|two 2|three 3|four 4|five 5|six 6|seven 7|eight 8|nine 9|colon :|semicolon ;|less <|equal =|greater >|question ?|at @|bracketleft [|backslash \\|bracketright ]|asciicircum ^|underscore _|grave `|" +
    "braceleft {|bar ||braceright }|asciitilde ~|exclamdown ¡|cent ¢|sterling £|currency ¤|yen ¥|brokenbar ¦|section §|dieresis ¨|copyright ©|ordfeminine ª|guillemotleft «|logicalnot ¬|registered ®|macron ¯|" +
    "degree °|plusminus ±|twosuperior ²|threesuperior ³|acute ´|mu µ|mu1 µ|paragraph ¶|periodcentered ·|cedilla ¸|onesuperior ¹|ordmasculine º|guillemotright »|onequarter ¼|onehalf ½|threequarters ¾|questiondown ¿|" +
    "multiply ×|divide ÷|germandbls ß|AE Æ|ae æ|Oslash Ø|oslash ø|OE Œ|oe œ|Eth Ð|eth ð|Thorn Þ|thorn þ|dotlessi ı|Lslash Ł|lslash ł|circumflex ˆ|tilde ˜|breve ˘|dotaccent ˙|ring ˚|hungarumlaut ˝|ogonek ˛|caron ˇ|" +
    "endash –|emdash —|quotedblleft “|quotedblright ”|quotesinglbase ‚|quotedblbase „|dagger †|daggerdbl ‡|bullet •|ellipsis …|perthousand ‰|guilsinglleft ‹|guilsinglright ›|fraction ⁄|Euro €|trademark ™|florin ƒ|fi fi|fl fl|" +
    "Alpha Α|Beta Β|Gamma Γ|Delta Δ|Epsilon Ε|Zeta Ζ|Eta Η|Theta Θ|Iota Ι|Kappa Κ|Lambda Λ|Mu Μ|Nu Ν|Xi Ξ|Omicron Ο|Pi Π|Rho Ρ|Sigma Σ|Tau Τ|Upsilon Υ|Phi Φ|Chi Χ|Psi Ψ|Omega Ω|" +
    "alpha α|beta β|gamma γ|delta δ|epsilon ε|zeta ζ|eta η|theta θ|iota ι|kappa κ|lambda λ|nu ν|xi ξ|omicron ο|pi π|rho ρ|sigma σ|sigma1 ς|tau τ|upsilon υ|phi φ|phi1 ϕ|chi χ|psi ψ|omega ω|" +
    "infinity ∞|partialdiff ∂|summation ∑|product ∏|radical √|integral ∫|approxequal ≈|notequal ≠|lessequal ≤|greaterequal ≥|lozenge ◊|arrowleft ←|arrowup ↑|arrowright →|arrowdown ↓|element ∈|proportional ∝|similar ∼|minute ′|second ″|nbspace \u00a0"
  ).split(/\|(?=[A-Za-z])/).map((e) => {
    const i = e.indexOf(" ");
    return [e.slice(0, i), e.slice(i + 1)];
  }),
);
const ACCENTS: Record<string, string> = {
  grave: "\u0300", acute: "\u0301", circumflex: "\u0302", tilde: "\u0303", dieresis: "\u0308", ring: "\u030a", cedilla: "\u0327", caron: "\u030c",
};

function glyphText(name: string): string | null {
  const known = GLYPH_NAMES.get(name);
  if (known) return known;
  if (name.length === 1) return name;
  const uni = /^(?:uni([0-9A-F]{4})|u([0-9A-F]{4,6}))$/.exec(name);
  if (uni) {
    const cp = parseInt(uni[1] ?? uni[2], 16);
    return cp <= 0x10ffff ? String.fromCodePoint(cp) : null;
  }
  const accented = /^([A-Za-z])(grave|acute|circumflex|tilde|dieresis|ring|cedilla|caron)$/.exec(name);
  if (accented) return (accented[1] + ACCENTS[accented[2]]).normalize("NFC");
  const dot = name.indexOf(".");
  return dot > 0 ? glyphText(name.slice(0, dot)) : null;
}

const byteTables = new Map<string, string[]>();
function byteTable(label: "windows-1252" | "macintosh"): string[] {
  let t = byteTables.get(label);
  if (!t) {
    const td = new TextDecoder(label);
    t = Array.from({ length: 256 }, (_, i) => td.decode(Uint8Array.of(i)));
    byteTables.set(label, t);
  }
  return t;
}

const utf16be = (b: Uint8Array): string => {
  let s = "";
  for (let i = 0; i + 1 < b.length && s.length < 64; i += 2) s += String.fromCharCode((b[i] << 8) | b[i + 1]);
  return b.length === 1 ? String.fromCharCode(b[0]) : s;
};
const codeOf = (b: Uint8Array): number => b.reduce((s, v) => s * 256 + v, 0);

function parseToUnicode(data: Uint8Array): Map<number, string> {
  const map = new Map<number, string>();
  const lx = new Lexer(data);
  let args: Value[] = [];
  let steps = 0; // overlapping ranges can rewrite the same codes without growing the map
  for (let v = lx.read(false); v !== EOF; v = lx.read(false)) {
    if (!(v instanceof Operator)) {
      args.push(v);
      if (args.length > MAX_CMAP_ENTRIES) break;
      continue;
    }
    if (v.op === "endbfchar") {
      for (let i = 0; i + 1 < args.length; i += 2) {
        const [src, dst] = [args[i], args[i + 1]];
        if (src instanceof Uint8Array && dst instanceof Uint8Array) map.set(codeOf(src), utf16be(dst));
      }
    } else if (v.op === "endbfrange") {
      for (let i = 0; i + 2 < args.length; i += 3) {
        const [lo, hi, dst] = [args[i], args[i + 1], args[i + 2]];
        if (!(lo instanceof Uint8Array) || !(hi instanceof Uint8Array)) continue;
        const a = codeOf(lo);
        const n = Math.min(codeOf(hi) - a, 0xffff);
        for (let k = 0; k <= n && steps < 2 * MAX_CMAP_ENTRIES; k++, steps++) {
          if (Array.isArray(dst)) {
            const item = dst[k];
            if (item instanceof Uint8Array) map.set(a + k, utf16be(item));
          } else if (dst instanceof Uint8Array) {
            const base = utf16be(dst);
            const last = base.charCodeAt(base.length - 1) + k;
            map.set(a + k, base.slice(0, -1) + String.fromCharCode(last));
          }
        }
      }
    }
    args = [];
  }
  return map;
}

const FAMILY_NAMES: Record<string, string | undefined> = {
  // The studio's default face is metric-compatible with these
  Helvetica: undefined, Arial: undefined, ArialMT: undefined, Symbol: undefined, ZapfDingbats: undefined,
  TimesNewRoman: "Times New Roman", TimesNewRomanPS: "Times New Roman", TimesNewRomanPSMT: "Times New Roman", CourierNew: "Courier New", CourierNewPSMT: "Courier New",
  HelveticaNeue: "Helvetica Neue", DejaVuSans: "DejaVu Sans", DejaVuSansMono: "DejaVu Sans Mono", DejaVuSerif: "DejaVu Serif", MyriadPro: "Myriad Pro", MinionPro: "Minion Pro",
};

function loadFont(doc: PdfDocument, dict: Dict | undefined): Font {
  const subtype = doc.name(dict?.get("Subtype"));
  const rawName = (doc.name(dict?.get("BaseFont")) ?? doc.name(dict?.get("Name")) ?? "Helvetica").replace(/^[A-Z]{6}\+/, "");
  const descendant = doc.dict(doc.array(dict?.get("DescendantFonts"))?.[0]);
  const descriptor = doc.dict((descendant ?? dict)?.get("FontDescriptor"));
  const flags = doc.num(descriptor?.get("Flags")) ?? 0;
  const stem = rawName.split(/[-,]/)[0];
  let family: string | undefined;
  if (Object.hasOwn(FAMILY_NAMES, stem)) family = FAMILY_NAMES[stem];
  else if (subtype !== "Type3" && /^[A-Za-z0-9][A-Za-z0-9 _.+]{0,63}$/.test(stem)) family = stem;
  const isSymbol = /^Symbol/.test(rawName);
  const dingbats = /^ZapfDingbats/.test(rawName);

  const cmapStream = doc.get(dict?.get("ToUnicode"));
  const toUnicode = cmapStream instanceof PdfStream ? doc.unicodeMap(cmapStream) : null;

  const base: Omit<Font, "text" | "width"> = {
    twoByte: subtype === "Type0",
    emScale: 1,
    family,
    bold: /Bold|Black|Heavy|Semibold|Demi/i.test(rawName) || (flags & (1 << 18)) !== 0,
    italic: /Italic|Oblique/i.test(rawName) || (flags & 64) !== 0,
    dingbats,
  };

  if (subtype === "Type0") {
    const widths = new Map<number, number>();
    const w = doc.array(descendant?.get("W")) ?? [];
    for (let i = 0; i + 1 < w.length; ) {
      const first = doc.num(w[i]) ?? 0;
      const second = doc.get(w[i + 1]);
      if (Array.isArray(second)) {
        second.forEach((x, k) => widths.set(first + k, doc.num(x) ?? 0));
        i += 2;
      } else {
        const last = Math.min(typeof second === "number" ? second : first, first + 0xffff);
        const width = doc.num(w[i + 2]) ?? 0;
        for (let c = first; c <= last && widths.size < MAX_CMAP_ENTRIES; c++) widths.set(c, width);
        i += 3;
      }
    }
    const dw = doc.num(descendant?.get("DW")) ?? 1000;
    return { ...base, text: (c) => toUnicode?.get(c) ?? null, width: (c) => (widths.get(c) ?? dw) / 1000 };
  }

  const enc = doc.get(dict?.get("Encoding"));
  const encDict = enc instanceof Map ? enc : undefined;
  const baseName = nameOf(enc) ?? doc.name(encDict?.get("BaseEncoding"));
  const table = byteTable(baseName === "MacRomanEncoding" ? "macintosh" : "windows-1252");
  const differences = new Map<number, string>();
  let code = 0;
  for (const d of doc.array(encDict?.get("Differences")) ?? []) {
    const v = doc.get(d);
    if (typeof v === "number") code = v;
    else if (v instanceof Name) differences.set(code++, v.name);
  }
  const text = (c: number): string | null => {
    const mapped = toUnicode?.get(c);
    if (mapped) return mapped;
    const glyph = differences.get(c);
    if (glyph !== undefined) return glyphText(glyph);
    if (isSymbol && !baseName) return (c >= 0xa0 ? SYMBOL_HIGH[c - 0xa0] : SYMBOL_LOW[c - 0x20]) ?? null;
    if (dingbats) return DINGBATS[String.fromCharCode(c)] ?? null;
    // Without an encoding, Adobe's standard one applies: curly quotes on the ASCII quote keys
    if (!baseName && subtype === "Type1" && c === 0x27) return "’";
    if (!baseName && subtype === "Type1" && c === 0x60) return "‘";
    return table[c] ?? null;
  };

  const widths = doc.nums(dict?.get("Widths"), 65_536);
  const firstChar = doc.num(dict?.get("FirstChar")) ?? 0;
  const missing = doc.num(descriptor?.get("MissingWidth"));
  const glyphUnit = subtype === "Type3" ? Math.abs(doc.nums(dict?.get("FontMatrix"))?.[0] ?? 0.001) : 0.001;
  const mono = /Courier|Mono/.test(rawName);
  return {
    ...base,
    emScale: glyphUnit * 1000,
    text,
    width: (c) => {
      const w = widths?.[c - firstChar] ?? (widths ? missing : undefined);
      if (w !== undefined) return w * glyphUnit;
      if (mono) return 0.6;
      return (HELVETICA_WIDTHS[c - 32] ?? 556) / 1000;
    },
  };
}

// ---- Page interpreter ----

type Mat = [number, number, number, number, number, number];
type Rect = { x0: number; y0: number; x1: number; y1: number };
type Contour = { anchors: PathAnchor[]; closed: boolean };

/** `inner` applied first, then `outer`. */
const mul = (outer: Mat, inner: Mat): Mat => [
  outer[0] * inner[0] + outer[2] * inner[1], outer[1] * inner[0] + outer[3] * inner[1],
  outer[0] * inner[2] + outer[2] * inner[3], outer[1] * inner[2] + outer[3] * inner[3],
  outer[0] * inner[4] + outer[2] * inner[5] + outer[4], outer[1] * inner[4] + outer[3] * inner[5] + outer[5],
];
const isFiniteMat = (m: Mat): boolean => m.every(Number.isFinite);
/** Mean length scale of a matrix; not finite when its entries are too large to multiply. */
const scaleOf = (m: Mat): number => Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2]));
const at = (m: Mat, x: number, y: number): Point => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];

type Mask = { contours: Contour[]; rule: "nonzero" | "evenodd" };

type GState = {
  /** User space to page mm (y down). */
  ctm: Mat;
  fill: Hex;
  stroke: Hex;
  fillSpace: ColorSpace;
  strokeSpace: ColorSpace;
  /** Hatch over `fill`. */
  hatch: FillPattern | null;
  /** Non-repeating pattern that holds a whole drawing. */
  fillDrawing: PdfStream | null;
  fillAlpha: number;
  strokeAlpha: number;
  /** Product of enclosing transparency-group alphas. */
  groupAlpha: number;
  blend: BlendMode;
  lineWidth: number;
  cap: PathLineCap;
  join: PathLineJoin;
  dash: number[];
  clip: Rect | null;
  /** Non-rectangular masks in force, on top of `clip` (their shared bounding box). */
  masks: readonly Mask[];
  font: Font | null;
  fontSize: number;
  charSpace: number;
  wordSpace: number;
  hScale: number;
  leading: number;
  rise: number;
  renderMode: number;
};

type TextRun = {
  text: string;
  start: Point;
  end: Point;
  /** Unit baseline direction. */
  dir: Point;
  sizeMm: number;
  stretch: number;
  font: Font;
  ink: Hex;
  opacity: number;
  blend: BlendMode;
};

const CAPS: PathLineCap[] = ["butt", "round", "square"];
const JOINS: PathLineJoin[] = ["miter", "round", "bevel"];
const BLENDS: Record<string, BlendMode> = {
  Normal: "normal", Compatible: "normal", Multiply: "multiply", Screen: "screen", Overlay: "overlay", Darken: "darken", Lighten: "lighten",
};

const KAPPA = 0.5522847498;

class LimitReached extends Error {}

class PageInterpreter {
  readonly nodes: PdfSceneNode[] = [];
  pathCount = 0;
  textCount = 0;
  private gs: GState;
  private operators = 0;
  private fonts = new Map<Dict | undefined, Font>();
  private tiles = new Map<PdfStream, Map<string, TileLook>>();
  private activeForms = new Set<PdfStream>();
  /** Work left for clipping fills; past it they are kept whole. */
  private clipBudget = MAX_CLIP_WORK;
  private hiddenLayers: Set<Dict>;
  /** Space that pattern matrices are relative to: the page's, or the enclosing form's. */
  private patternBase: Mat;
  /** One entry per open marked-content block: whether it hides its content. */
  private marked: boolean[] = [];
  private hiddenDepth = 0;
  private counts = { images: 0, shadings: 0, patterns: 0, masks: 0, undecodable: 0, roughClips: 0, outOfRange: 0, blends: 0, grids: 0, splits: 0 };

  constructor(private readonly doc: PdfDocument, base: Mat, page: Rect, private readonly idPrefix: string) {
    this.hiddenLayers = doc.hiddenLayers();
    this.patternBase = base;
    this.gs = {
      ctm: base, fill: "#000000", stroke: "#000000", fillSpace: GRAY, strokeSpace: GRAY, hatch: null, fillDrawing: null, fillAlpha: 1, strokeAlpha: 1, groupAlpha: 1,
      blend: "normal", lineWidth: 1, cap: "butt", join: "miter", dash: [], clip: page, masks: [],
      font: null, fontSize: 0, charSpace: 0, wordSpace: 0, hScale: 1, leading: 0, rise: 0, renderMode: 0,
    };
  }

  reportWarnings(): void {
    const c = this.counts;
    const add = (n: number, one: string, many: string) => {
      if (n > 0) this.doc.warnings.add(n === 1 ? one : many.replace("%", String(n)));
    };
    add(c.images, "1 embedded image was skipped; place it as a separate file.", "% embedded images were skipped; place them as separate files.");
    add(c.shadings, "1 gradient fill was skipped.", "% gradient fills were skipped.");
    add(c.patterns, "1 pattern or gradient fill was imported as one solid colour.", "% pattern or gradient fills were imported as solid colours.");
    add(c.grids, "1 square-grid hatch was imported as a diagonal crosshatch.", "% square-grid hatches were imported as diagonal crosshatches.");
    add(c.splits, "1 very complex filled shape was split into pieces; check that its holes are still open.", "% very complex filled shapes were split into pieces; check that their holes are still open.");
    add(c.masks, "1 soft mask was ignored.", "% soft masks were ignored.");
    add(c.blends, "1 unsupported blend mode was imported as normal.", "% unsupported blend modes were imported as normal.");
    add(c.undecodable, "1 character has no Unicode mapping in the PDF and was skipped.", "% characters have no Unicode mapping in the PDF and were skipped.");
    add(c.roughClips, "1 outline was clipped to the bounding box of its mask.", "% outlines were clipped to the bounding boxes of their masks.");
    add(c.outOfRange, "1 object lies outside the supported coordinate range and was skipped.", "% objects lie outside the supported coordinate range and were skipped.");
  }

  run(content: Uint8Array, resources: Dict | undefined): void {
    try {
      this.interpret(content, resources);
    } catch (e) {
      // Keep what was read before a limit or a malformed object
      if (!(e instanceof LimitReached || e instanceof PdfImportError)) throw e;
      this.doc.warnings.add(e.message);
    }
  }

  private interpret(content: Uint8Array, resources: Dict | undefined): void {
    const { doc } = this;
    doc.spend(content.length);
    const lx = new Lexer(content);
    const stack: GState[] = [];
    let args: Value[] = [];
    let path: Contour[] = [];
    let cur: Point | null = null; // user space
    let start: Point = [0, 0];
    let pendingClip: "nonzero" | "evenodd" | null = null;
    let tm: Mat = [1, 0, 0, 1, 0, 0];
    let tlm: Mat = tm;
    let run: TextRun[] = [];

    const n = (i: number): number => {
      const v = args[i];
      return typeof v === "number" ? v : 0;
    };
    const resource = (kind: string, key: Value | undefined): Value | undefined =>
      key instanceof Name ? doc.dict(resources?.get(kind))?.get(key.name) : undefined;
    const lineTo = (x: number, y: number, c?: [Point, Point]) => {
      if (!cur) return;
      let sub = path[path.length - 1];
      if (!sub || sub.closed) {
        // Drawing on after a close starts a new subpath at the closed one's start
        const p = at(this.gs.ctm, start[0], start[1]);
        sub = { anchors: [{ x: p[0], y: p[1] }], closed: false };
        path.push(sub);
      }
      const p = at(this.gs.ctm, x, y);
      const next: PathAnchor = { x: p[0], y: p[1] };
      if (c) {
        const prev = sub.anchors[sub.anchors.length - 1];
        [prev.outX, prev.outY] = at(this.gs.ctm, c[0][0], c[0][1]);
        [next.inX, next.inY] = at(this.gs.ctm, c[1][0], c[1][1]);
      }
      sub.anchors.push(next);
      cur = [x, y];
    };
    const moveTo = (x: number, y: number) => {
      const p = at(this.gs.ctm, x, y);
      const last = path[path.length - 1];
      if (last && last.anchors.length === 1 && !last.closed) path.pop();
      path.push({ anchors: [{ x: p[0], y: p[1] }], closed: false });
      cur = start = [x, y];
    };
    const close = () => {
      const sub = path[path.length - 1];
      if (!sub || sub.closed) return;
      sub.closed = true;
      cur = start;
    };
    const paint = (fill: boolean, stroke: boolean, rule: "nonzero" | "evenodd") => {
      this.emitPath(path, fill, stroke, rule);
      endPath();
    };
    const endPath = () => {
      if (pendingClip) this.applyClip(path, pendingClip);
      pendingClip = null;
      path = [];
      cur = null;
    };
    const setColor = (which: "fill" | "stroke", space: ColorSpace, comps: readonly number[]) => {
      const { gs } = this;
      const c = space.initial.map((d, i) => (Number.isFinite(comps[i]) ? comps[i] : d));
      if (which === "fill") gs.hatch = gs.fillDrawing = null;
      if (space.pattern) {
        this.setPattern(which, resource("Pattern", args[args.length - 1]), comps);
        return;
      }
      const hex = hexOf(space.toRgb(c));
      if (which === "fill") [gs.fill, gs.fillSpace] = [hex, space];
      else [gs.stroke, gs.strokeSpace] = [hex, space];
    };
    const numbers = () => args.filter((v): v is number => typeof v === "number");
    const nextLine = (tx: number, ty: number) => {
      tlm = mul(tlm, [1, 0, 0, 1, tx, ty]);
      tm = tlm;
    };
    const advance = (tx: number) => {
      tm = mul(tm, [1, 0, 0, 1, tx, 0]);
    };
    const flushText = () => {
      this.emitText(run);
      run = [];
    };
    const show = (v: Value | undefined, sameOperator = false) => {
      if (!(v instanceof Uint8Array)) return;
      const { gs } = this;
      const font = gs.font;
      if (!font) return;
      const step = font.twoByte ? 2 : 1;
      const glyphMatrix = (): Mat => mul(gs.ctm, mul(tm, [gs.fontSize * gs.hScale, 0, 0, gs.fontSize, 0, gs.rise]));
      const first = glyphMatrix();
      let text = "";
      let end = first;
      for (let i = 0; i + step <= v.length; i += step) {
        const code = step === 2 ? (v[i] << 8) | v[i + 1] : v[i];
        const u = font.text(code);
        if (font.dingbats && code === 0x6c) {
          // R's points: the ZapfDingbats disc, centred at (0.396, 0.347) em with radius 0.361 em
          this.emitDisc(glyphMatrix(), 0.396, 0.347, 0.361);
        } else if (u === null) {
          if (font.width(code) > 0 && code !== 0) this.counts.undecodable++;
        } else {
          text += u;
        }
        const w = font.width(code);
        // Trailing character spacing is not part of the run's visible extent
        end = mul(gs.ctm, mul(tm, [1, 0, 0, 1, w * gs.fontSize * gs.hScale, gs.rise]));
        advance((w * gs.fontSize + gs.charSpace + (step === 1 && code === 32 ? gs.wordSpace : 0)) * gs.hScale);
      }
      const piece = this.textRun(text, first, [end[4], end[5]], font);
      if (!piece) return;
      const prev = run[run.length - 1];
      const join = prev && joinRuns(prev, piece, sameOperator);
      if (join === null || join === undefined) flushText();
      else if (join) piece.text = join + piece.text;
      run.push(piece);
    };

    for (let v = lx.read(false); v !== EOF; v = lx.read(false)) {
      if (!(v instanceof Operator)) {
        if (args.length < MAX_OPERANDS) args.push(v);
        continue;
      }
      if (++this.operators > MAX_OPERATORS) throw new LimitReached(`Import stopped after ${MAX_OPERATORS} drawing operators.`);
      doc.spend(0);
      const { gs } = this;
      switch (v.op) {
        // Graphics state
        case "q":
          if (stack.length >= MAX_GSTATE_DEPTH) throw new LimitReached("Import stopped: graphics states are nested too deeply.");
          stack.push({ ...gs });
          break;
        case "Q": {
          const saved = stack.pop();
          if (saved) this.gs = saved;
          break;
        }
        case "cm": {
          const ctm = mul(gs.ctm, [n(0), n(1), n(2), n(3), n(4), n(5)]);
          if (isFiniteMat(ctm)) gs.ctm = ctm;
          else doc.warnings.add("A transform outside the supported range was ignored.");
          break;
        }
        case "w": gs.lineWidth = Math.abs(n(0)); break;
        case "J": gs.cap = CAPS[n(0)] ?? "butt"; break;
        case "j": gs.join = JOINS[n(0)] ?? "miter"; break;
        case "d": {
          const dash = (Array.isArray(args[0]) ? args[0] : []).map((x) => (typeof x === "number" ? Math.abs(x) : 0)).slice(0, 32);
          gs.dash = dash.some((x) => x > 0) ? dash : [];
          break;
        }
        case "gs": this.applyExtGState(doc.dict(resource("ExtGState", args[0]))); break;

        // Colour
        case "g": setColor("fill", GRAY, numbers()); break;
        case "G": setColor("stroke", GRAY, numbers()); break;
        case "rg": setColor("fill", RGB, numbers()); break;
        case "RG": setColor("stroke", RGB, numbers()); break;
        case "k": setColor("fill", CMYK, numbers()); break;
        case "K": setColor("stroke", CMYK, numbers()); break;
        case "cs": case "CS": {
          const space = resolveColorSpace(doc, args[0], resources);
          if (space.pattern) gs[v.op === "cs" ? "fillSpace" : "strokeSpace"] = space; // scn names the pattern
          else setColor(v.op === "cs" ? "fill" : "stroke", space, space.initial);
          break;
        }
        case "sc": case "scn": setColor("fill", gs.fillSpace, numbers()); break;
        case "SC": case "SCN": setColor("stroke", gs.strokeSpace, numbers()); break;

        // Paths
        case "m": moveTo(n(0), n(1)); break;
        case "l": lineTo(n(0), n(1)); break;
        case "c": lineTo(n(4), n(5), [[n(0), n(1)], [n(2), n(3)]]); break;
        case "v": if (cur) lineTo(n(2), n(3), [cur, [n(0), n(1)]]); break;
        case "y": lineTo(n(2), n(3), [[n(0), n(1)], [n(2), n(3)]]); break;
        case "h": close(); break;
        case "re": {
          const [x, y, w, h] = [n(0), n(1), n(2), n(3)];
          moveTo(x, y);
          lineTo(x + w, y);
          lineTo(x + w, y + h);
          lineTo(x, y + h);
          close();
          break;
        }
        case "S": paint(false, true, "nonzero"); break;
        case "s": close(); paint(false, true, "nonzero"); break;
        case "f": case "F": paint(true, false, "nonzero"); break;
        case "f*": paint(true, false, "evenodd"); break;
        case "B": paint(true, true, "nonzero"); break;
        case "B*": paint(true, true, "evenodd"); break;
        case "b": close(); paint(true, true, "nonzero"); break;
        case "b*": close(); paint(true, true, "evenodd"); break;
        case "n": endPath(); break;
        case "W": pendingClip = "nonzero"; break;
        case "W*": pendingClip = "evenodd"; break;

        // Text
        case "BT": tm = tlm = [1, 0, 0, 1, 0, 0]; break;
        case "ET": flushText(); break;
        case "Tf": {
          const fontDict = doc.dict(resource("Font", args[0]));
          let font = this.fonts.get(fontDict);
          if (!font) {
            font = loadFont(doc, fontDict);
            this.fonts.set(fontDict, font);
          }
          gs.font = font;
          gs.fontSize = n(1);
          break;
        }
        case "Tm": {
          const m: Mat = [n(0), n(1), n(2), n(3), n(4), n(5)];
          if (isFiniteMat(m)) tm = tlm = m;
          break;
        }
        case "Td": nextLine(n(0), n(1)); break;
        case "TD": gs.leading = -n(1); nextLine(n(0), n(1)); break;
        case "T*": nextLine(0, -gs.leading); break;
        case "TL": gs.leading = n(0); break;
        case "Tc": gs.charSpace = n(0); break;
        case "Tw": gs.wordSpace = n(0); break;
        case "Tz": gs.hScale = n(0) / 100; break;
        case "Ts": gs.rise = n(0); break;
        case "Tr": gs.renderMode = n(0); break;
        case "Tj": show(args[0]); break;
        case "'": nextLine(0, -gs.leading); show(args[0]); break;
        case "\"":
          gs.wordSpace = n(0);
          gs.charSpace = n(1);
          nextLine(0, -gs.leading);
          show(args[2]);
          break;
        case "TJ": {
          let shown = false;
          for (const item of Array.isArray(args[0]) ? args[0] : []) {
            if (typeof item === "number") advance((-item / 1000) * gs.fontSize * gs.hScale);
            else {
              show(item, shown);
              shown = true;
            }
          }
          break;
        }

        // Objects and marked content
        case "Do": this.drawXObject(doc.get(resource("XObject", args[0])), resources); break;
        case "sh": this.counts.shadings++; break;
        case "BI": this.skipInlineImage(lx); break;
        case "BMC": this.marked.push(false); break;
        case "BDC": {
          const props = args[1] instanceof Name ? doc.dict(resource("Properties", args[1])) : undefined;
          const hides = nameOf(args[0]) === "OC" && props !== undefined && this.hiddenLayers.has(props);
          this.marked.push(hides);
          if (hides) this.hiddenDepth++;
          break;
        }
        case "EMC": if (this.marked.pop()) this.hiddenDepth--; break;
      }
      args = [];
    }
    flushText();
    // Unbalanced q operators must not leak out of a form
    if (stack.length > 0) this.gs = stack[0];
  }

  private skipInlineImage(lx: Lexer): void {
    this.counts.images++;
    for (let v = lx.read(false); v !== EOF; v = lx.read(false)) if (v instanceof Operator && v.op === "ID") break;
    const { b } = lx;
    for (let p = lx.pos + 1; p + 1 < b.length; p++) {
      if (b[p] === 69 && b[p + 1] === 73 && CHAR_CLASS[b[p - 1]] === 1 && CHAR_CLASS[b[p + 2] ?? 32] === 1) {
        lx.pos = p + 2;
        return;
      }
    }
    lx.pos = b.length;
  }

  private applyExtGState(d: Dict | undefined): void {
    if (!d) return;
    const { doc, gs } = this;
    gs.fillAlpha = clamp01(doc.num(d.get("ca")) ?? gs.fillAlpha);
    gs.strokeAlpha = clamp01(doc.num(d.get("CA")) ?? gs.strokeAlpha);
    gs.lineWidth = Math.abs(doc.num(d.get("LW")) ?? gs.lineWidth);
    gs.cap = CAPS[doc.num(d.get("LC")) ?? -1] ?? gs.cap;
    gs.join = JOINS[doc.num(d.get("LJ")) ?? -1] ?? gs.join;
    const bm = doc.get(d.get("BM"));
    if (bm !== undefined) {
      const name = Array.isArray(bm) ? bm.slice(0, 16).map((x) => doc.name(x) ?? "").find((x) => Object.hasOwn(BLENDS, x)) : nameOf(bm);
      const known = name !== undefined && Object.hasOwn(BLENDS, name);
      if (!known) this.counts.blends++;
      gs.blend = known ? BLENDS[name] : "normal";
    }
    if (doc.dict(d.get("SMask"))) this.counts.masks++;
  }

  private setPattern(which: "fill" | "stroke", pattern: Value | undefined, comps: readonly number[]): void {
    const { doc, gs } = this;
    const d = doc.dict(pattern);
    const tile = doc.get(pattern);
    const shading = doc.dict(d?.get("Shading"));
    let color: Rgb | null = null;
    if (shading) {
      color = shadingColor(doc, shading);
    } else if (d && tile instanceof PdfStream) {
      const m = doc.nums(d.get("Matrix"));
      const toPage = m?.length === 6 ? mul(this.patternBase, m as Mat) : this.patternBase;
      // Uncoloured tiles take their ink from the operands
      const ink = comps.length === 4 ? CMYK.toRgb(comps) : comps.length === 3 ? RGB.toRgb(comps) : GRAY.toRgb([comps[0] ?? 0]);
      const box = doc.nums(d.get("BBox")) ?? [0, 0, 0, 0];
      const once = Math.abs(doc.num(d.get("XStep")) ?? 0) > 1.5 * Math.abs(box[2] - box[0]) && Math.abs(doc.num(d.get("YStep")) ?? 0) > 1.5 * Math.abs(box[3] - box[1]);
      if (which === "fill" && once) {
        gs.fillDrawing = tile;
        return;
      }
      const key = `${toPage.join()}|${ink.join()}`;
      let looks = this.tiles.get(tile);
      if (!looks) this.tiles.set(tile, (looks = new Map()));
      let look = looks.get(key);
      if (!look) {
        look = readTile(doc, tile, toPage, ink);
        if (looks.size < MAX_TILE_LOOKS) looks.set(key, look);
      }
      color = look.background ?? look.ink;
      if (which === "fill" && look.hatch) {
        if (look.grid) this.counts.grids++;
        gs.hatch = { ...look.hatch, color: hexOf(look.ink), background: look.background ? hexOf(look.background) : null };
        gs.fill = hexOf(color);
        return;
      }
    }
    this.counts.patterns++;
    gs[which] = hexOf(color ?? [0.5, 0.5, 0.5]);
  }

  private drawXObject(x: Value | undefined, resources: Dict | undefined): void {
    if (!(x instanceof PdfStream)) return;
    if (this.doc.name(x.dict.get("Subtype")) === "Form") this.drawForm(x, resources);
    else if (this.hiddenDepth === 0) this.counts.images++;
  }

  private drawForm(x: PdfStream, resources: Dict | undefined): void {
    const { doc } = this;
    const layer = doc.dict(x.dict.get("OC"));
    if ((layer && this.hiddenLayers.has(layer)) || this.activeForms.size >= MAX_FORM_DEPTH || this.activeForms.has(x)) return;
    const saved = this.gs;
    const savedBase = this.patternBase;
    const m = doc.nums(x.dict.get("Matrix"));
    const ctm = m?.length === 6 ? mul(saved.ctm, m as Mat) : saved.ctm;
    if (!isFiniteMat(ctm)) {
      this.counts.outOfRange++;
      return;
    }
    const gs = { ...saved, ctm };
    this.gs = gs;
    this.patternBase = gs.ctm;
    if (x.dict.has("Group") && gs.fillAlpha < 1) {
      // The group is composited as a whole; its content starts opaque
      gs.groupAlpha *= gs.fillAlpha;
      gs.fillAlpha = gs.strokeAlpha = 1;
    }
    const box = doc.nums(x.dict.get("BBox"));
    if (box?.length === 4) {
      const corners = [[0, 1], [2, 1], [2, 3], [0, 3]].map(([i, j]) => at(gs.ctm, box[i], box[j]));
      this.clipTo(boundsOfPoints(corners));
    }
    const markedDepth = this.marked.length;
    this.activeForms.add(x);
    try {
      this.interpret(doc.streamData(x), doc.dict(x.dict.get("Resources")) ?? resources);
    } finally {
      this.activeForms.delete(x);
      while (this.marked.length > markedDepth) if (this.marked.pop()) this.hiddenDepth--;
      this.gs = saved;
      this.patternBase = savedBase;
    }
  }

  // ---- Clipping ----

  private clipTo(r: Rect): void {
    if (![r.x0, r.y0, r.x1, r.y1].every(Number.isFinite)) return; // too large to hide anything measurable
    const c = this.gs.clip;
    this.gs.clip = c
      ? { x0: Math.max(c.x0, r.x0), y0: Math.max(c.y0, r.y0), x1: Math.min(c.x1, r.x1), y1: Math.min(c.y1, r.y1) }
      : r;
  }

  private applyClip(path: readonly Contour[], rule: "nonzero" | "evenodd"): void {
    if (!path.every(inReach)) {
      this.doc.warnings.add("A clipping path outside the supported range was ignored.");
      return;
    }
    const contours = path.filter((c) => c.anchors.length > 1).map((c) => tidyContour({ ...c, closed: true }));
    if (contours.length === 0) {
      this.clipTo({ x0: 0, y0: 0, x1: -1, y1: -1 }); // an empty clip hides everything
      return;
    }
    if (contours.length > 1 || !asRect(contours[0])) {
      if (this.gs.masks.length < MAX_MASKS) this.gs.masks = [...this.gs.masks, { contours, rule }];
      else this.doc.warnings.add("This page nests too many clipping paths; the innermost were reduced to their bounding boxes.");
    }
    this.clipTo(contourBounds(contours));
  }

  // ---- Emission ----

  private push(node: PdfSceneNode): void {
    if (this.nodes.length >= MAX_PDF_NODES) throw new LimitReached(`Import stopped at ${MAX_PDF_NODES} objects; the rest of the page was skipped.`);
    this.nodes.push(node);
    if (node.type === "text") this.textCount++;
    else this.pathCount++;
  }

  private base(kind: "path" | "text", label: string, opacity: number, blend: BlendMode) {
    const i = (kind === "text" ? this.textCount : this.pathCount) + 1;
    return {
      id: `${this.idPrefix}-${kind}-${i}`, name: label || `PDF ${kind} ${i}`, visible: true, locked: false,
      opacity: Math.round(opacity * 1000) / 1000, creditIds: [] as string[], rotationDeg: 0, scale: 1,
      ...(blend !== "normal" ? { blendMode: blend } : {}),
    };
  }

  private emitDisc(m: Mat, cx: number, cy: number, r: number): void {
    const k = KAPPA * r;
    const quad = (dx: number, dy: number): PathAnchor => {
      const [x, y] = at(m, cx + dx * r, cy + dy * r);
      const [inX, inY] = at(m, cx + dx * r + dy * k, cy + dy * r - dx * k);
      const [outX, outY] = at(m, cx + dx * r - dy * k, cy + dy * r + dx * k);
      return { x, y, inX, inY, outX, outY, smooth: true };
    };
    const mode = this.gs.renderMode;
    this.emitPath(
      [{ anchors: [quad(1, 0), quad(0, 1), quad(-1, 0), quad(0, -1)], closed: true }],
      mode === 0 || mode === 2, mode === 1 || mode === 2, "nonzero",
    );
  }

  private emitPath(path: readonly Contour[], wantFill: boolean, wantStroke: boolean, rule: "nonzero" | "evenodd"): void {
    const { gs } = this;
    if (this.hiddenDepth > 0) return;
    const fillAlpha = wantFill ? gs.fillAlpha * gs.groupAlpha : 0;
    const strokeAlpha = wantStroke ? gs.strokeAlpha * gs.groupAlpha : 0;
    if (fillAlpha < 0.0005 && strokeAlpha < 0.0005) return;
    const drawn = path.filter((c) => c.anchors.length > 1);
    if (drawn.length === 0) return;
    const lineScale = scaleOf(gs.ctm) / PT_TO_MM;
    // Check every coordinate first: bounds are found by comparison, which skips over NaN
    const contours = drawn.every(inReach) && Number.isFinite(lineScale) ? drawn.map(tidyContour) : [];
    const b = contourBounds(contours);
    if (
      !(Math.max(Math.abs(b.x0), Math.abs(b.y0), Math.abs(b.x1), Math.abs(b.y1)) < MAX_COORD_MM) ||
      !(b.x1 - b.x0 < MAX_COORD_MM && b.y1 - b.y0 < MAX_COORD_MM) // anchors are stored relative to the corner
    ) {
      this.counts.outOfRange++;
      return;
    }

    const strokePt = gs.lineWidth > 0 ? mm3(Math.min(MAX_STROKE_PT, Math.max(0.05, gs.lineWidth * lineScale))) : HAIRLINE_PT;
    const stroke = { color: gs.stroke, pt: strokePt, dash: gs.dash.map((v) => mm3(Math.min(MAX_DASH_PT, Math.max(0.001, v * lineScale)))) };

    const clip = gs.clip;
    const half = strokeAlpha > 0 ? (strokePt * PT_TO_MM) / 2 : 0;
    if (clip && (b.x0 - half >= clip.x1 || b.x1 + half <= clip.x0 || b.y0 - half >= clip.y1 || b.y1 + half <= clip.y0)) return;
    const TOL = 0.01;
    const spills = clip !== null && (b.x0 < clip.x0 - TOL || b.y0 < clip.y0 - TOL || b.x1 > clip.x1 + TOL || b.y1 > clip.y1 + TOL);

    if (gs.fillDrawing && fillAlpha >= 0.0005) {
      const saved = this.gs;
      this.gs = { ...saved, ctm: this.patternBase, fillDrawing: null, hatch: null };
      this.applyClip(contours, rule);
      this.drawForm(gs.fillDrawing, undefined);
      this.gs = { ...saved, fillDrawing: null };
      if (strokeAlpha >= 0.0005) this.emitPath(path, false, true, rule);
      this.gs = saved;
      return;
    }

    const drawFill = fillAlpha >= 0.0005;
    const drawStroke = strokeAlpha >= 0.0005;
    if (drawStroke && gs.masks.length > 0) this.counts.roughClips++;
    if (!spills && gs.masks.length === 0 && drawFill && drawStroke && Math.abs(fillAlpha - strokeAlpha) < 0.0005) {
      this.emitContours(contours, gs.fill, stroke, fillAlpha, rule);
      return;
    }
    if (drawFill) {
      if (b.x1 - b.x0 < 0.0005 || b.y1 - b.y0 < 0.0005) {
        // Some exporters draw rules as zero-width filled boxes, which PDF paints as a hairline
        if (!drawStroke) this.emitContours([{ anchors: [{ x: b.x0, y: b.y0 }, { x: b.x1, y: b.y1 }], closed: false }], null, { color: gs.fill, pt: HAIRLINE_PT, dash: [] }, fillAlpha, rule);
      } else {
        const filled = contours.map((c) => (c.closed ? c : tidyContour({ ...c, closed: true })));
        let visible: Mask = { contours: filled, rule };
        if (clip && (spills || gs.masks.length > 0)) {
          this.clipBudget -= [visible, ...gs.masks].reduce((sum, m) => sum + m.contours.reduce((k, c) => k + c.anchors.length, 0), 0);
          if (this.clipBudget > 0) visible = clipFill(filled, clip, rule, gs.masks);
          else this.doc.warnings.add("This page clips too many shapes to process; some may extend past their clipping area.");
        }
        this.emitContours(visible.contours, gs.fill, null, fillAlpha, visible.rule);
      }
    }
    if (drawStroke) this.emitContours(spills && clip ? contours.flatMap((c) => clipOutline(c, clip)) : contours, null, stroke, strokeAlpha, rule);
  }

  private emitContours(
    contours: readonly Contour[],
    fill: Hex | null,
    stroke: { color: Hex; pt: number; dash: number[] } | null,
    opacity: number,
    rule: "nonzero" | "evenodd",
  ): void {
    const { gs } = this;
    if (contours.length === 0) return;
    const paint = {
      fill, stroke: stroke?.color ?? null, strokePt: stroke?.pt ?? 0,
      ...(fill !== null && gs.hatch ? { fillPattern: gs.hatch } : {}),
    };

    if (contours.length === 1) {
      const c = contours[0];
      // Shapes always render with round joins and caps, so keep a path where that would show
      const plain = !stroke || (gs.join === "round" && (gs.cap === "round" || stroke.dash.length === 0));
      const thin = stroke !== null && stroke.pt <= 1 && stroke.dash.length === 0;
      const r = plain || thin ? asRect(c) : null;
      const e = r || (stroke && stroke.dash.length > 0 && gs.cap !== "round") ? null : asEllipse(c);
      const box = r ?? e;
      if (box) {
        const x0 = mm3(box.x0), y0 = mm3(box.y0);
        const widthMm = mm3(box.x1 - x0), heightMm = mm3(box.y1 - y0);
        if (widthMm > 0 && heightMm > 0 && widthMm <= MAX_COORD_MM && heightMm <= MAX_COORD_MM) {
          this.push({
            ...this.base("path", "", opacity, gs.blend),
            originMm: [x0, y0], type: "shape", kind: r ? "rect" : "ellipse", widthMm, heightMm, radiusMm: 0, ...paint,
            ...(stroke && stroke.dash.length > 0 ? { dash: stroke.dash } : {}),
          });
          return;
        }
      }
    }

    for (const group of groupContours(contours.flatMap((c) => limitAnchors(c, fill !== null)), fill !== null, () => this.counts.splits++)) {
      const b = contourBounds(group);
      const ox = mm3(b.x0);
      const oy = mm3(b.y0);
      const local = group.map((c) => ({ closed: c.closed, anchors: c.anchors.map((a) => localAnchor(a, ox, oy)) }));
      this.push({
        ...this.base("path", "", opacity, gs.blend),
        originMm: [ox, oy], type: "vector_path", anchors: local[0].anchors, closed: local[0].closed, ...paint,
        lineCap: gs.cap, lineJoin: gs.join,
        ...(stroke && stroke.dash.length > 0 ? { dash: stroke.dash } : {}),
        ...(local.length > 1 ? { subpaths: local.slice(1) } : {}),
        ...(fill !== null && (local.length > 1 || rule === "evenodd") ? { fillRule: rule } : {}),
      });
    }
  }

  private textRun(raw: string, m: Mat, end: Point, font: Font): TextRun | null {
    const { gs } = this;
    // Modes 3 and 7 paint nothing (OCR layers, clipping); modes 1 and 5 only stroke
    if (this.hiddenDepth > 0 || gs.renderMode === 3 || gs.renderMode === 7) return null;
    const text = raw.replace(/[\x00-\x1f\x7f-\x9f\ufffd]|[\ud800-\udbff](?![\udc00-\udfff])|(?<![\ud800-\udbff])[\udc00-\udfff]/g, "");
    if (text.length === 0) return null;
    const strokeOnly = gs.renderMode === 1 || gs.renderMode === 5;
    const opacity = (strokeOnly ? gs.strokeAlpha : gs.fillAlpha) * gs.groupAlpha;
    const along = Math.hypot(m[0], m[1]);
    const sizeMm = Math.hypot(m[2], m[3]) * font.emScale;
    const start: Point = [m[4], m[5]];
    if (along === 0 || sizeMm <= 1e-4 || sizeMm >= 3000 || opacity < 0.0005) return null;
    // Also rejects a direction that would come out as NaN
    if (!(Number.isFinite(along) && along > 0 && Number.isFinite(sizeMm) && end.every(Number.isFinite) && Math.max(Math.abs(start[0]), Math.abs(start[1])) < MAX_COORD_MM)) {
      this.counts.outOfRange++;
      return null;
    }
    const c = gs.clip;
    if (c) {
      const [x0, x1] = [Math.min(start[0], end[0]) - sizeMm, Math.max(start[0], end[0]) + sizeMm];
      const [y0, y1] = [Math.min(start[1], end[1]) - sizeMm, Math.max(start[1], end[1]) + sizeMm];
      if (x0 > c.x1 || x1 < c.x0 || y0 > c.y1 || y1 < c.y0) return null;
    }
    return {
      text, start, end, dir: [m[0] / along, m[1] / along], sizeMm, stretch: (along * font.emScale) / sizeMm, font,
      ink: strokeOnly ? gs.stroke : gs.fill, opacity, blend: gs.blend,
    };
  }

  private emitText(runs: readonly TextRun[]): void {
    if (!runs.some((r) => r.text.trim())) return;
    const lead = runs[0];
    const styled: TextNode["runs"] = [];
    for (const r of runs) {
      const last = styled[styled.length - 1];
      if (last && last.bold === r.font.bold && last.italic === r.font.italic && last.ink === r.ink) last.text += r.text;
      else if (styled.length < 256) styled.push({ text: r.text, bold: r.font.bold, italic: r.font.italic, baseline: "normal", ink: r.ink });
    }
    let deg = mm3((Math.atan2(lead.dir[1], lead.dir[0]) * 180) / Math.PI);
    if (deg >= 180) deg -= 360;
    const label = runs.map((r) => r.text).join("").trim();
    this.push({
      ...this.base("text", [...label].slice(0, 40).join(""), lead.opacity, lead.blend),
      originMm: [mm3(lead.start[0]), mm3(lead.start[1])],
      rotationDeg: deg,
      ...(Math.abs(lead.stretch - 1) > 0.02 ? { scaleX: mm3(Math.min(1000, Math.max(0.001, lead.stretch))) } : {}),
      type: "text",
      runs: styled,
      fontPt: Math.max(0.001, mm3(lead.sizeMm / PT_TO_MM)),
      align: "left",
      ...(lead.font.family ? { fontFamily: lead.font.family } : {}),
    });
  }
}

/**
 * How `next` continues `prev` on one line: the spacing to insert, or null when it is separate text.
 * PDF writers split words at kerning pairs and often encode spaces as gaps.
 */
function joinRuns(prev: TextRun, next: TextRun, sameOperator: boolean): string | null {
  const em = prev.sizeMm;
  const dx = next.start[0] - prev.end[0];
  const dy = next.start[1] - prev.end[1];
  const gap = (dx * prev.dir[0] + dy * prev.dir[1]) / em;
  const shift = Math.abs(dy * prev.dir[0] - dx * prev.dir[1]) / em;
  const sameStyle = Math.abs(next.sizeMm - em) < em * 0.01 && Math.abs(next.stretch - prev.stretch) < 0.02 && next.font.family === prev.font.family &&
    next.opacity === prev.opacity && next.blend === prev.blend && next.dir[0] * prev.dir[0] + next.dir[1] * prev.dir[1] > 0.9999;
  if (!sameStyle || shift > 0.05 || gap < -0.5 || gap > (sameOperator ? 2 : 0.8)) return null;
  return gap > 0.13 && !/\s$/.test(prev.text) && !/^\s/.test(next.text) ? " " : "";
}

// ---- Contour helpers (page mm) ----

/** Any NaN coordinate makes the matching bounds NaN. */
export function boundsOfPoints(pts: readonly Point[]): Rect {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) {
    x0 = Math.min(x0, x);
    y0 = Math.min(y0, y);
    x1 = Math.max(x1, x);
    y1 = Math.max(y1, y);
  }
  return { x0, y0, x1, y1 };
}

/** Whether every anchor and handle is a number the curve arithmetic can carry (false for NaN). */
function inReach(c: Contour): boolean {
  return c.anchors.every((a) => [a.x, a.y, a.inX ?? 0, a.inY ?? 0, a.outX ?? 0, a.outY ?? 0].every((v) => Math.abs(v) < MAX_REACH_MM));
}

function contourBounds(contours: readonly Contour[]): Rect {
  const r = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (const c of contours) {
    const b = pathBoundsMm(c.anchors, c.closed);
    r.x0 = Math.min(r.x0, b.x);
    r.y0 = Math.min(r.y0, b.y);
    r.x1 = Math.max(r.x1, b.x + b.w);
    r.y1 = Math.max(r.y1, b.y + b.h);
  }
  return r;
}

/** Fold an explicit line or curve back to the start into the closing segment. */
function tidyContour(c: Contour): Contour {
  if (!c.closed || c.anchors.length < 3) return c;
  const first = c.anchors[0];
  const last = c.anchors[c.anchors.length - 1];
  if (Math.hypot(first.x - last.x, first.y - last.y) > 1e-3) return c;
  const anchors = c.anchors.slice(0, -1);
  if (last.inX !== undefined && last.inY !== undefined) anchors[0] = { ...first, inX: last.inX, inY: last.inY };
  return { anchors, closed: true };
}

function localAnchor(a: PathAnchor, ox: number, oy: number): PathAnchor {
  const out: PathAnchor = { x: mm3(a.x - ox), y: mm3(a.y - oy) };
  if (a.inX !== undefined && a.inY !== undefined) {
    out.inX = clampCoord(a.inX - ox);
    out.inY = clampCoord(a.inY - oy);
  }
  if (a.outX !== undefined && a.outY !== undefined) {
    out.outX = clampCoord(a.outX - ox);
    out.outY = clampCoord(a.outY - oy);
  }
  if (a.smooth !== undefined) out.smooth = a.smooth;
  return out;
}
const clampCoord = (v: number) => mm3(Math.max(-MAX_COORD_MM, Math.min(MAX_COORD_MM, v)));

const isStraight = (c: Contour) => c.anchors.every((a) => a.inX === undefined && a.outX === undefined);

function asRect(c: Contour): Rect | null {
  if (!c.closed || c.anchors.length !== 4 || !isStraight(c)) return null;
  const p = c.anchors;
  const eq = (a: number, b: number) => Math.abs(a - b) < 5e-4;
  const upright = eq(p[0].x, p[1].x) && eq(p[1].y, p[2].y) && eq(p[2].x, p[3].x) && eq(p[3].y, p[0].y);
  const flat = eq(p[0].y, p[1].y) && eq(p[1].x, p[2].x) && eq(p[2].y, p[3].y) && eq(p[3].x, p[0].x);
  return upright || flat ? boundsOfPoints(p.map((a): Point => [a.x, a.y])) : null;
}

/** Recognise the standard four-curve ellipse so it imports as a resizable shape. */
function asEllipse(c: Contour): Rect | null {
  if (!c.closed || c.anchors.length !== 4) return null;
  const b = contourBounds([c]);
  const cx = (b.x0 + b.x1) / 2, cy = (b.y0 + b.y1) / 2, rx = (b.x1 - b.x0) / 2, ry = (b.y1 - b.y0) / 2;
  if (rx < 1e-3 || ry < 1e-3) return null;
  let axes = 0;
  for (const a of c.anchors) {
    if (a.inX === undefined || a.inY === undefined || a.outX === undefined || a.outY === undefined) return null;
    const u = (a.x - cx) / rx, v = (a.y - cy) / ry;
    const onX = Math.abs(Math.abs(u) - 1) < 0.02 && Math.abs(v) < 0.02;
    const onY = Math.abs(Math.abs(v) - 1) < 0.02 && Math.abs(u) < 0.02;
    if (!onX && !onY) return null;
    axes |= onX ? (u > 0 ? 1 : 2) : v > 0 ? 4 : 8;
    // Handles run along the tangent, one kappa long
    for (const [hx, hy] of [[a.inX, a.inY], [a.outX, a.outY]]) {
      const du = (hx - a.x) / rx, dv = (hy - a.y) / ry;
      const [tangent, normal] = onX ? [dv, du] : [du, dv];
      if (Math.abs(normal) > 0.03 || Math.abs(Math.abs(tangent) - KAPPA) > 0.03) return null;
    }
  }
  return axes === 15 ? b : null;
}

function rectRing(r: Rect): Vec2[] {
  return [[r.x0, r.y0], [r.x1, r.y0], [r.x1, r.y1], [r.x0, r.y1]];
}

/** Filled area inside the clip rectangle and masks. Partly hidden curves become fine polygons. */
function clipFill(contours: Contour[], clip: Rect, rule: Mask["rule"], masks: readonly Mask[]): Mask {
  const whole: Mask = { contours, rule };
  // Clips that do not overlap intersect to an inside-out rectangle, which must not be filled
  if (!(clip.x0 < clip.x1 && clip.y0 < clip.y1)) return { contours: [], rule };
  const box = contours.length === 1 ? asRect(contours[0]) : null;
  if (box && masks.length === 0) {
    const r = { x0: Math.max(box.x0, clip.x0), y0: Math.max(box.y0, clip.y0), x1: Math.min(box.x1, clip.x1), y1: Math.min(box.y1, clip.y1) };
    if (!(r.x0 < r.x1 && r.y0 < r.y1)) return { contours: [], rule };
    return { contours: [{ anchors: rectRing(r).map(([x, y]) => ({ x, y })), closed: true }], rule };
  }
  if (box && masks.length === 1) {
    // The usual way to paint a gradient into a shape: a big box behind a mask. Keep the mask's curves.
    const m = contourBounds(masks[0].contours);
    const inside = (a: Rect, b: Rect) => a.x0 >= b.x0 - 0.01 && a.y0 >= b.y0 - 0.01 && a.x1 <= b.x1 + 0.01 && a.y1 <= b.y1 + 0.01;
    if (inside(m, box) && inside(m, clip)) return masks[0];
  }
  const region = (m: Mask): PolygonRegion => ({ rings: m.contours.map((c) => flattenPath(c.anchors, true, 0.01).points), fillRule: m.rule });
  const area = (rings: readonly Vec2[][]) => rings.reduce((sum, r) => sum + polygonSignedArea(r), 0);
  try {
    const own = region(whole);
    const kept = combineRegions([own, { rings: [rectRing(clip)], fillRule: "nonzero" }, ...masks.map(region)], (inside) => inside.every(Boolean));
    const full = area(combineRegions([own], ([a]) => a));
    if (Math.abs(area(kept) - full) <= 1e-3 * full) return whole; // nothing hidden: keep the original curves
    return { contours: kept.map((ring) => ({ anchors: ring.map(([x, y]) => ({ x, y })), closed: true })), rule: "evenodd" };
  } catch {
    return whole; // too complex to clip
  }
}

/** Parts of an outline inside the clip rectangle, split exactly at its edges. */
function clipOutline(c: Contour, clip: Rect): Contour[] {
  const r = { x0: clip.x0 - 0.002, y0: clip.y0 - 0.002, x1: clip.x1 + 0.002, y1: clip.y1 + 0.002 };
  const corners = rectRing(r);
  const n = c.anchors.length;
  const out: Contour[] = [];
  let cur: Contour | null = null;
  let whole = true;
  for (let i = 0; i < (c.closed ? n : n - 1); i++) {
    const a = c.anchors[i];
    const b = c.anchors[(i + 1) % n];
    const curved = a.outX !== undefined || b.inX !== undefined;
    const seg: [Vec2, Vec2, Vec2, Vec2] = [[a.x, a.y], [a.outX ?? a.x, a.outY ?? a.y], [b.inX ?? b.x, b.inY ?? b.y], [b.x, b.y]];
    const cuts = [0, 1];
    for (let k = 0; k < 4; k++) for (const hit of intersectSegmentCubic(corners[k], corners[(k + 1) % 4], ...seg)) cuts.push(hit.t);
    cuts.sort((x, y) => x - y);
    for (let k = 0; k + 1 < cuts.length; k++) {
      const [t0, t1] = [cuts[k], cuts[k + 1]];
      if (t1 - t0 < 1e-9) continue;
      const lerp = (t: number): Vec2 => [seg[0][0] + (seg[3][0] - seg[0][0]) * t, seg[0][1] + (seg[3][1] - seg[0][1]) * t];
      let part = seg;
      if (curved) {
        if (t1 < 1) part = splitCubicAt(...part, t1).left;
        if (t0 > 0) part = splitCubicAt(...part, t0 / t1).right;
      }
      const mid = curved ? splitCubicAt(...part, 0.5).point : lerp((t0 + t1) / 2);
      if (mid[0] < r.x0 || mid[0] > r.x1 || mid[1] < r.y0 || mid[1] > r.y1) {
        cur = null;
        whole = false;
        continue;
      }
      const from = curved ? part[0] : lerp(t0);
      const to = curved ? part[3] : lerp(t1);
      if (!cur) {
        cur = { anchors: [{ x: from[0], y: from[1] }], closed: false };
        out.push(cur);
      }
      const next: PathAnchor = { x: to[0], y: to[1] };
      if (curved) {
        const prev = cur.anchors[cur.anchors.length - 1];
        [prev.outX, prev.outY] = part[1];
        [next.inX, next.inY] = part[2];
      }
      cur.anchors.push(next);
    }
  }
  return whole ? [c] : out;
}

/** Bring one contour under the schema's anchor limit: split outlines, thin filled polygons. */
function limitAnchors(c: Contour, filled: boolean): Contour[] {
  if (c.anchors.length <= MAX_ANCHORS) return [c];
  if (!filled) {
    const all = c.closed ? [...c.anchors, c.anchors[0]] : c.anchors;
    const out: Contour[] = [];
    for (let i = 0; i < all.length - 1; i += MAX_ANCHORS - 1) out.push({ anchors: all.slice(i, i + MAX_ANCHORS), closed: false });
    return out;
  }
  let pts = flattenPath(c.anchors, c.closed, 0.01).points;
  for (let eps = 0.002; pts.length > MAX_ANCHORS; eps *= 2) {
    // Short pieces, because simplification is quadratic in the piece length for jagged outlines
    const ring = [...pts, pts[0]];
    const thin: Vec2[] = [];
    for (let i = 0; i < pts.length; i += 64) for (const p of simplifyPolylineDP(ring.slice(i, i + 65), eps).slice(0, -1)) thin.push(p);
    pts = thin;
  }
  return pts.length < 2 ? [] : [{ anchors: pts.map(([x, y]) => ({ x, y })), closed: c.closed }];
}

/** Pack contours into nodes of at most 65, keeping overlapping filled contours (holes) together. */
function groupContours(contours: readonly Contour[], filled: boolean, onSplit: () => void): Contour[][] {
  if (contours.length <= MAX_CONTOURS) return contours.length ? [[...contours]] : [];
  let clusters: Contour[][] = contours.map((c) => [c]);
  if (filled && contours.length <= 4000) {
    const boxes = contours.map((c) => contourBounds([c]));
    const parent = contours.map((_, i) => i);
    const root = (i: number): number => {
      while (parent[i] !== i) i = parent[i] = parent[parent[i]];
      return i;
    };
    const order = boxes.map((_, i) => i).sort((a, b) => boxes[a].x0 - boxes[b].x0);
    for (let i = 0; i < order.length; i++) {
      const a = boxes[order[i]];
      for (let j = i + 1; j < order.length && boxes[order[j]].x0 < a.x1; j++) {
        const b = boxes[order[j]];
        if (b.y0 < a.y1 && b.y1 > a.y0) parent[root(order[j])] = root(order[i]);
      }
    }
    const byRoot = new Map<number, Contour[]>();
    contours.forEach((c, i) => {
      const r = root(i);
      const g = byRoot.get(r);
      if (g) g.push(c);
      else byRoot.set(r, [c]);
    });
    clusters = [...byRoot.values()];
  }
  if (filled && (contours.length > 4000 || clusters.some((c) => c.length > MAX_CONTOURS))) onSplit();
  const out: Contour[][] = [];
  let cur: Contour[] = [];
  for (const cluster of clusters) {
    if (cur.length + cluster.length > MAX_CONTOURS && cur.length > 0) {
      out.push(cur);
      cur = [];
    }
    for (let i = 0; i < cluster.length; i += MAX_CONTOURS) {
      const part = cluster.slice(i, i + MAX_CONTOURS);
      if (cur.length + part.length > MAX_CONTOURS) {
        out.push(cur);
        cur = [];
      }
      cur.push(...part);
    }
  }
  if (cur.length) out.push(cur);
  return out;
}

// ---- Entry point ----

/**
 * Import one page of a vector PDF as editable, schema-valid nodes.
 * Throws {@link PdfImportError} when the file cannot be read at all; anything dropped or approximated
 * along the way is listed in `stats.warnings`.
 */
export function importVectorPdf(input: Uint8Array | ArrayBuffer, options: PdfVectorImportOptions = {}): PdfVectorImportResult {
  const bytes = input instanceof Uint8Array ? input : new Uint8Array(input);
  if (bytes.length > MAX_PDF_BYTES) throw new PdfImportError(`PDF exceeds ${MAX_PDF_BYTES / (1024 * 1024)} MB.`);
  if (!latin1(bytes.subarray(0, 1024)).includes("%PDF-")) throw new PdfImportError("This file is not a PDF.");
  const doc = new PdfDocument(bytes);
  const pages = doc.pages();
  if (pages.length === 0) throw new PdfImportError("No pages found in this PDF.");
  const pageIndex = options.pageIndex ?? 0;
  const page = pages[pageIndex];
  if (!page) throw new PdfImportError(`Page ${pageIndex + 1} does not exist; the PDF has ${pages.length}.`);

  const raw = doc.nums(page.mediaBox);
  let box: Rect = { x0: 0, y0: 0, x1: 612, y1: 792 };
  if (raw?.length === 4) box = boundsOfPoints([[raw[0], raw[1]], [raw[2], raw[3]]]);
  else doc.warnings.add("The page has no size; US Letter was assumed.");
  const k = PT_TO_MM * Math.max(0.01, doc.num(page.dict.get("UserUnit")) ?? 1);
  const quarter = ((Math.round((doc.num(page.rotate) ?? 0) / 90) % 4) + 4) % 4;
  // PDF space (y up) to page mm (y down), turned clockwise by /Rotate
  const base = ([
    [k, 0, 0, -k, -box.x0 * k, box.y1 * k],
    [0, k, k, 0, -box.y0 * k, -box.x0 * k],
    [-k, 0, 0, k, box.x1 * k, -box.y0 * k],
    [0, -k, -k, 0, box.y1 * k, box.x1 * k],
  ] as Mat[])[quarter];
  const across = (box.x1 - box.x0) * k;
  const down = (box.y1 - box.y0) * k;
  const [widthMm, heightMm] = quarter % 2 === 0 ? [mm3(across), mm3(down)] : [mm3(down), mm3(across)];
  if (!(widthMm > 0 && heightMm > 0 && Math.max(widthMm, heightMm) < MAX_COORD_MM)) throw new PdfImportError("The page has an invalid size.");

  // Page content may be split mid-operator across streams, so join before parsing
  const contents = doc.get(page.dict.get("Contents"));
  const parts = (Array.isArray(contents) ? contents : [contents]).map((c) => doc.get(c)).filter((c) => c instanceof PdfStream).map((s) => doc.streamData(s));
  const size = parts.reduce((s, p) => s + p.length + 1, 0);
  if (size > MAX_PDF_TOTAL_STREAM_BYTES) throw new PdfImportError("Page content is too large.");
  const content = new Uint8Array(size).fill(10);
  let pos = 0;
  for (const p of parts) {
    content.set(p, pos);
    pos += p.length + 1;
  }

  const idPrefix = (options.idPrefix ?? "pdf").replace(/[^A-Za-z0-9_.:-]/g, "-").replace(/^[^A-Za-z0-9]+/, "").slice(0, 100) || "pdf";
  const interpreter = new PageInterpreter(doc, base, { x0: 0, y0: 0, x1: widthMm, y1: heightMm }, idPrefix);
  interpreter.run(content, doc.dict(page.resources));
  interpreter.reportWarnings();
  if (interpreter.nodes.length === 0) doc.warnings.add("No editable vector content was found on this page.");
  return {
    nodes: interpreter.nodes,
    widthMm,
    heightMm,
    stats: { pathCount: interpreter.pathCount, textCount: interpreter.textCount, pageCount: pages.length, warnings: [...doc.warnings] },
  };
}
