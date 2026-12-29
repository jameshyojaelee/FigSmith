// Canonical `.figsmith` JSON codec (docs/SCENE_SCHEMA_V1.md §1).
//
// NOTE: the schema says "only Rust writes files". In the Web Studio the canonical
// writer below is a TypeScript stand-in behind the persistence bridge until
// figsmith-wasm exposes `save`; it reproduces the §9 byte fixture exactly.

const utf8 = new TextEncoder();

/** Compare two strings by unsigned UTF-8 bytes (not JS UTF-16 code units). */
export function compareUtf8(a: string, b: string): number {
  if (a === b) return 0;
  const ab = utf8.encode(a);
  const bb = utf8.encode(b);
  const n = Math.min(ab.length, bb.length);
  for (let i = 0; i < n; i++) {
    if (ab[i] !== bb[i]) return ab[i] - bb[i];
  }
  return ab.length - bb.length;
}

export class CanonicalError extends Error {
  constructor(message: string, readonly pointer: string) {
    super(message);
  }
}

function assertScalarString(s: string, pointer: string): void {
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c >= 0xd800 && c <= 0xdbff) {
      const d = s.charCodeAt(i + 1);
      if (!(d >= 0xdc00 && d <= 0xdfff)) throw new CanonicalError("lone surrogate", pointer);
      i++;
    } else if (c >= 0xdc00 && c <= 0xdfff) {
      throw new CanonicalError("lone surrogate", pointer);
    }
  }
}

export function encodeString(s: string, pointer = ""): string {
  assertScalarString(s, pointer);
  let out = '"';
  for (const ch of s) {
    const c = ch.codePointAt(0)!;
    if (ch === '"') out += '\\"';
    else if (ch === "\\") out += "\\\\";
    else if (c === 0x08) out += "\\b";
    else if (c === 0x09) out += "\\t";
    else if (c === 0x0a) out += "\\n";
    else if (c === 0x0c) out += "\\f";
    else if (c === 0x0d) out += "\\r";
    else if (c < 0x20) out += "\\u" + c.toString(16).padStart(4, "0");
    else out += ch;
  }
  return out + '"';
}

/** Shortest fixed decimal, no exponent, no negative zero. */
export function encodeNumber(n: number, pointer = ""): string {
  if (!Number.isFinite(n)) throw new CanonicalError("non-finite number", pointer);
  if (Object.is(n, -0) || n === 0) return "0";
  let s = String(n);
  if (/e/i.test(s)) {
    // Expand exponent form: shortest round-trip digits, then place the decimal point.
    const neg = n < 0;
    const [mant, expStr] = Math.abs(n).toExponential().split("e");
    const exp = Number(expStr);
    const digits = mant.replace(".", "");
    if (exp >= 0) {
      s = digits.length - 1 <= exp ? digits + "0".repeat(exp - (digits.length - 1)) : digits.slice(0, exp + 1) + "." + digits.slice(exp + 1);
    } else {
      s = "0." + "0".repeat(-exp - 1) + digits;
    }
    s = (neg ? "-" : "") + s;
  }
  return s;
}

/** Round once to `places` fractional digits, ties away from zero (edit boundary rule). */
export function roundAway(x: number, places: number): number {
  const f = 10 ** places;
  const scaled = Math.abs(x) * f;
  // Guard binary representation error (e.g. 1.0005 * 1000 = 1000.4999999).
  const r = Math.floor(scaled + 0.5 + 1e-9);
  const v = (Math.sign(x) * r) / f;
  return Object.is(v, -0) ? 0 : v;
}
export const mm3 = (x: number) => roundAway(x, 3);

export function fractionDigits(n: number): number {
  const s = encodeNumber(n);
  const i = s.indexOf(".");
  return i < 0 ? 0 : s.length - i - 1;
}

/** Encode any JSON value canonically. Top-level documents get one final LF. */
export function encodeCanonical(value: unknown): string {
  return encodeValue(value, 0, "") + "\n";
}

const OMIT_WHEN_FALSE = new Set(["flipX", "flipY", "shadow"]);
const MAX_JSON_DEPTH = 256;

function encodeValue(v: unknown, depth: number, pointer: string): string {
  if (v === null) return "null";
  if (typeof v === "boolean") return v ? "true" : "false";
  if (typeof v === "number") return encodeNumber(v, pointer);
  if (typeof v === "string") return encodeString(v, pointer);
  const pad = "  ".repeat(depth + 1);
  const end = "  ".repeat(depth);
  if (Array.isArray(v)) {
    if (v.length === 0) return "[]";
    return "[\n" + v.map((x, i) => pad + encodeValue(x, depth + 1, `${pointer}/${i}`)).join(",\n") + "\n" + end + "]";
  }
  if (typeof v === "object") {
    const rec = v as Record<string, unknown>;
    const isPosedNode = Object.hasOwn(rec, "originMm") && typeof rec.type === "string";
    const isArtboardObj =
      (Object.hasOwn(rec, "widthMm") && Object.hasOwn(rec, "heightMm") && Object.hasOwn(rec, "bleedMm")) &&
      (rec.unit === "mm" || Object.hasOwn(rec, "preset"));
    const keys = Object.keys(rec).filter((k) => {
      const val = rec[k];
      if (val === undefined) return false;
      if (isPosedNode && val === false && OMIT_WHEN_FALSE.has(k)) return false;
      if (isArtboardObj && k === "guides" && Array.isArray(val) && val.length === 0) return false;
      return true;
    });
    if (keys.length === 0) return "{}";
    keys.sort(compareUtf8);
    return (
      "{\n" +
      keys
        .map((k) => pad + encodeString(k, pointer) + ": " + encodeValue(rec[k], depth + 1, `${pointer}/${escapePointer(k)}`))
        .join(",\n") +
      "\n" + end + "}"
    );
  }
  throw new CanonicalError(`unsupported value type ${typeof v}`, pointer);
}

export function escapePointer(k: string): string {
  return k.replace(/~/g, "~0").replace(/\//g, "~1");
}

/**
 * Strict JSON parser: rejects duplicate object keys, BOM, trailing garbage and
 * non-JSON tokens. `JSON.parse` silently keeps the last duplicate, so it cannot
 * be used for admission (§1).
 */
export function parseStrict(text: string): unknown {
  let i = 0;
  const err = (msg: string, ptr = ""): never => {
    throw new CanonicalError(`${msg} at offset ${i}`, ptr);
  };
  if (text.charCodeAt(0) === 0xfeff) err("byte order mark");
  const ws = () => {
    while (i < text.length && (text[i] === " " || text[i] === "\n" || text[i] === "\r" || text[i] === "\t")) i++;
  };
  const numRe = /-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
  const value = (ptr: string, depth: number): unknown => {
    if (depth > MAX_JSON_DEPTH) err(`JSON nesting depth exceeds ${MAX_JSON_DEPTH}`, ptr);
    ws();
    const c = text[i];
    if (c === "{") {
      i++;
      const obj: Record<string, unknown> = Object.create(null);
      const seen = new Set<string>();
      ws();
      if (text[i] === "}") {
        i++;
        return { ...obj };
      }
      for (;;) {
        ws();
        if (text[i] !== '"') err("expected key", ptr);
        const k = str();
        if (seen.has(k)) err(`duplicate key "${k}"`, `${ptr}/${escapePointer(k)}`);
        seen.add(k);
        ws();
        if (text[i] !== ":") err("expected ':'", ptr);
        i++;
        obj[k] = value(`${ptr}/${escapePointer(k)}`, depth + 1);
        ws();
        if (text[i] === ",") {
          i++;
          continue;
        }
        if (text[i] === "}") {
          i++;
          return { ...obj };
        }
        err("expected ',' or '}'", ptr);
      }
    }
    if (c === "[") {
      i++;
      const arr: unknown[] = [];
      ws();
      if (text[i] === "]") {
        i++;
        return arr;
      }
      for (;;) {
        arr.push(value(`${ptr}/${arr.length}`, depth + 1));
        ws();
        if (text[i] === ",") {
          i++;
          continue;
        }
        if (text[i] === "]") {
          i++;
          return arr;
        }
        err("expected ',' or ']'", ptr);
      }
    }
    if (c === '"') return str();
    if (text.startsWith("true", i)) {
      i += 4;
      return true;
    }
    if (text.startsWith("false", i)) {
      i += 5;
      return false;
    }
    if (text.startsWith("null", i)) {
      i += 4;
      return null;
    }
    numRe.lastIndex = i;
    const m = numRe.exec(text);
    if (!m) return err("unexpected token", ptr);
    i += m[0].length;
    const n = Number(m[0]);
    if (!Number.isFinite(n)) err("non-finite number", ptr);
    return n;
  };
  const str = (): string => {
    i++; // opening quote
    let out = "";
    for (;;) {
      if (i >= text.length) err("unterminated string");
      const ch = text[i];
      if (ch === '"') {
        i++;
        assertScalarString(out, "");
        return out;
      }
      if (ch === "\\") {
        const e = text[i + 1];
        const map: Record<string, string> = { '"': '"', "\\": "\\", "/": "/", b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" };
        if (e in map) {
          out += map[e];
          i += 2;
        } else if (e === "u") {
          const hex = text.slice(i + 2, i + 6);
          if (!/^[0-9a-fA-F]{4}$/.test(hex)) err("bad unicode escape");
          out += String.fromCharCode(parseInt(hex, 16));
          i += 6;
        } else err("bad escape");
        continue;
      }
      if (ch.charCodeAt(0) < 0x20) err("control character in string");
      out += ch;
      i++;
    }
  };
  const v = value("", 0);
  ws();
  if (i !== text.length) err("trailing characters");
  return v;
}
