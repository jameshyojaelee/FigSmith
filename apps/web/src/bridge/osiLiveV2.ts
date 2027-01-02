/**
 * Live Bidirectional `Pixelogy <-> FigSmith` Recipe-Linked Figure Panels Loop (`osi-live-v2`).
 *
 * Wire-compatible with Pixelogy's canonical `osi-live-v2` contract:
 * - Strict loopback-only URL validation (`127.0.0.1`, `::1`, `localhost`) + air-gapped transport policy
 * - RFC 8785 (JCS) canonical JSON + HMAC-SHA256 envelope signing & constant-time verification
 * - Bounded replay-nonce guard recorded strictly after cryptographic authentication
 * - `FigSmithLinkedPanelV2` recipe-hash binding (`.pixelogy-study`, `sourceSha256`, `quantDagSha256`,
 *   `recipeSha256`, `displayLutSpec`, `scaleBarSpec`, `verifiedReceiptJson`, optional `imagePayload`)
 * - Live `FigSmithPanelRefreshEventV2` propagation (LUT range, Okabe-Ito palette switch,
 *   biological replicate update, scale bar update) enforcing `Display != Quantification` and
 *   updating bound FigSmith panel media, scale bar, and provenance without re-cropping.
 *
 * Zero external runtime dependencies: works identically in Node.js (Vitest), Browser Web Studio,
 * and Tauri v2 Desktop / iOS WebViews.
 */

import type {
  Evidence,
  FigSmithDocV1,
  LinkedPanelNode,
  Modality,
  Privacy,
  ScaleBarNode,
  Source,
} from "../scene/types";

// ===========================================================================
// Protocol Constants, Peer Allowlist, Port Map & Typed Errors
// ===========================================================================

export const OSI_LIVE_V2_PROTOCOL = "osi-live-v2" as const;

/**
 * Strictly bounded Open Science Infra peer allowlist for `osi-live-v2`.
 * Only these 6 OSI applications are permitted to exchange live envelopes.
 */
export const OSI_LIVE_V2_APPS = [
  "pixelogy",
  "flowcyto",
  "pstash",
  "figsmith",
  "sigcurve",
  "openscienceinfra-ios",
] as const;

export type OsiLiveAppId = (typeof OSI_LIVE_V2_APPS)[number];

const OSI_LIVE_V2_APP_SET = new Set<string>(OSI_LIVE_V2_APPS);

export function isOsiLiveAppId(value: unknown): value is OsiLiveAppId {
  return typeof value === "string" && OSI_LIVE_V2_APP_SET.has(value);
}

/**
 * Canonical local loopback port assignments across the Open Science Infra suite.
 * Matches FigSmith's `:47861` multiplexed bridge and Pixelogy's `:47851` bridge.
 */
export const OSI_LIVE_V2_PORTS: Readonly<Record<OsiLiveAppId, number>> = {
  pstash: 47821,
  flowcyto: 47831,
  sigcurve: 47841,
  pixelogy: 47851,
  figsmith: 47861,
  "openscienceinfra-ios": 47881,
};

export const OKABE_ITO_PALETTE = [
  { name: "Orange", hex: "#E69F00" },
  { name: "Sky Blue", hex: "#56B4E9" },
  { name: "Bluish Green", hex: "#009E73" },
  { name: "Yellow", hex: "#F0E442" },
  { name: "Blue", hex: "#0072B2" },
  { name: "Vermillion", hex: "#D55E00" },
  { name: "Reddish Purple", hex: "#CC79A7" },
  { name: "Black", hex: "#000000" },
] as const;

const OKABE_ITO_HEX_SET = new Set<string>([
  ...OKABE_ITO_PALETTE.map((c) => c.hex.toUpperCase()),
  "#FFFFFF",
]);

export const MIN_OSI_HMAC_SECRET_BYTES = 16;
export const DEFAULT_OSI_MAX_AGE_MS = 5 * 60 * 1000;
export const DEFAULT_OSI_MAX_FUTURE_SKEW_MS = 30 * 1000;
export const DEFAULT_OSI_REPLAY_CACHE_MAX = 10_000;
export const MAX_OSI_IMAGE_DECODED_BYTES = 32 * 1024 * 1024;

export type OsiLiveErrorCode =
  | "OSI_NON_LOOPBACK_HOST"
  | "OSI_INVALID_ENVELOPE"
  | "OSI_INVALID_SIGNATURE"
  | "OSI_REPLAY_DETECTED"
  | "OSI_EXPIRED_ENVELOPE"
  | "OSI_FUTURE_TIMESTAMP"
  | "OSI_WEAK_SECRET"
  | "OSI_APP_MISMATCH"
  | "OSI_IMAGE_MISMATCH"
  | "OSI_RECEIPT_MISMATCH"
  | "OSI_PSEUDOREPLICATION_BLOCKED"
  | "OSI_PAIRING_EXPIRED"
  | "OSI_PAIRING_MISMATCH"
  | "OSI_THUMBNAIL_DIGEST_MISMATCH";

export class OsiLiveError extends Error {
  readonly code: OsiLiveErrorCode;
  readonly details?: Record<string, unknown>;

  constructor(code: OsiLiveErrorCode, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "OsiLiveError";
    this.code = code;
    this.details = details;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

const SHA256_HEX_RE = /^[0-9a-f]{64}$/;
const HEX_COLOR_RE = /^#[0-9A-Fa-f]{6}$/;
const NONCE_RE = /^[A-Za-z0-9_-]{16,128}$/;
const STUDY_PATH_RE =
  /^(?!\/)(?!\\)(?!.*(?:^|[\\/])\.\.(?:[\\/]|$))[^\x00-\x1f\x7f]+\.pixelogy-study$/;
const ISO_OFFSET_DATETIME_RE =
  /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/;

const PRIVACY_TIERS = new Set<Privacy>([
  "open_local_default",
  "metrics_only_redaction",
  "airgapped_local_only",
]);

const textEncoder = new TextEncoder();

// ===========================================================================
// 1. Pure-TypeScript NIST FIPS 180-4 SHA-256 & RFC 8785 Canonical JSON
// ===========================================================================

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

const SHA256_H_INIT = new Uint32Array([
  0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
  0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
]);

function rotr32(x: number, n: number): number {
  return (x >>> n) | (x << (32 - n));
}

export function sha256Bytes(input: string | Uint8Array): Uint8Array {
  const data = typeof input === "string" ? textEncoder.encode(input) : input;
  const bitLenHi = Math.floor((data.length * 8) / 0x100000000);
  const bitLenLo = (data.length * 8) >>> 0;

  const paddedLen = Math.ceil((data.length + 9) / 64) * 64;
  const buf = new Uint8Array(paddedLen);
  buf.set(data);
  buf[data.length] = 0x80;

  const view = new DataView(buf.buffer);
  view.setUint32(paddedLen - 8, bitLenHi, false);
  view.setUint32(paddedLen - 4, bitLenLo, false);

  const H = new Uint32Array(SHA256_H_INIT);
  const W = new Uint32Array(64);

  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i += 1) {
      W[i] = view.getUint32(offset + i * 4, false);
    }
    for (let i = 16; i < 64; i += 1) {
      const w15 = W[i - 15];
      const w2 = W[i - 2];
      const s0 = rotr32(w15, 7) ^ rotr32(w15, 18) ^ (w15 >>> 3);
      const s1 = rotr32(w2, 17) ^ rotr32(w2, 19) ^ (w2 >>> 10);
      W[i] = (W[i - 16] + s0 + W[i - 7] + s1) >>> 0;
    }

    let a = H[0];
    let b = H[1];
    let c = H[2];
    let d = H[3];
    let e = H[4];
    let f = H[5];
    let g = H[6];
    let h = H[7];

    for (let i = 0; i < 64; i += 1) {
      const S1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
      const ch = (e & f) ^ (~e & g);
      const temp1 = (h + S1 + ch + SHA256_K[i] + W[i]) >>> 0;
      const S0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const temp2 = (S0 + maj) >>> 0;

      h = g;
      g = f;
      f = e;
      e = (d + temp1) >>> 0;
      d = c;
      c = b;
      b = a;
      a = (temp1 + temp2) >>> 0;
    }

    H[0] = (H[0] + a) >>> 0;
    H[1] = (H[1] + b) >>> 0;
    H[2] = (H[2] + c) >>> 0;
    H[3] = (H[3] + d) >>> 0;
    H[4] = (H[4] + e) >>> 0;
    H[5] = (H[5] + f) >>> 0;
    H[6] = (H[6] + g) >>> 0;
    H[7] = (H[7] + h) >>> 0;
  }

  const out = new Uint8Array(32);
  const outView = new DataView(out.buffer);
  for (let i = 0; i < 8; i += 1) {
    outView.setUint32(i * 4, H[i], false);
  }
  return out;
}

export function sha256Hex(input: string | Uint8Array): string {
  return bytesToHex(sha256Bytes(input));
}

function hasLoneUtf16Surrogate(str: string): boolean {
  for (let i = 0; i < str.length; i += 1) {
    const code = str.charCodeAt(i);
    if (code >= 0xd800 && code <= 0xdbff) {
      const next = i + 1 < str.length ? str.charCodeAt(i + 1) : 0;
      if (next < 0xdc00 || next > 0xdfff) return true;
      i += 1;
    } else if (code >= 0xdc00 && code <= 0xdfff) {
      return true;
    }
  }
  return false;
}

/**
 * Deterministic RFC 8785 (JCS) canonical JSON stringification with UTF-16 code-unit
 * sorted object keys, `-0 -> 0`, and strict rejection of non-finite numbers, lone
 * UTF-16 surrogates, undefined array elements, functions, symbols, and BigInts.
 */
export function canonicalJson(value: unknown): string {
  if (value === null) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") {
    if (!Number.isFinite(value)) {
      throw new OsiLiveError("OSI_INVALID_ENVELOPE", "RFC 8785 canonicalJson forbids NaN and Infinity.");
    }
    return Object.is(value, -0) ? "0" : JSON.stringify(value);
  }
  if (typeof value === "string") {
    if (hasLoneUtf16Surrogate(value)) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        "RFC 8785 canonicalJson forbids unpaired UTF-16 surrogates.",
      );
    }
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    const items = new Array<string>(value.length);
    for (let i = 0; i < value.length; i += 1) {
      if (value[i] === undefined) {
        throw new OsiLiveError(
          "OSI_INVALID_ENVELOPE",
          `RFC 8785 canonicalJson forbids undefined array element at index ${i}.`,
        );
      }
      items[i] = canonicalJson(value[i]);
    }
    return `[${items.join(",")}]`;
  }
  if (typeof value === "object") {
    const obj = value as Record<string, unknown>;
    const keys = Object.keys(obj).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    const parts: string[] = [];
    for (const key of keys) {
      if (hasLoneUtf16Surrogate(key)) {
        throw new OsiLiveError(
          "OSI_INVALID_ENVELOPE",
          "RFC 8785 canonicalJson forbids unpaired UTF-16 surrogates in object keys.",
        );
      }
      const v = obj[key];
      if (v === undefined) continue;
      parts.push(`${JSON.stringify(key)}:${canonicalJson(v)}`);
    }
    return `{${parts.join(",")}}`;
  }
  throw new OsiLiveError(
    "OSI_INVALID_ENVELOPE",
    `RFC 8785 canonicalJson cannot serialize value of type "${typeof value}".`,
  );
}

// ===========================================================================
// 2. Strict Loopback-Only URL Validator & Air-Gapped Transport Policy
// ===========================================================================

export type LoopbackProtocol = "ws:" | "wss:" | "http:" | "https:";

export interface LoopbackUrlValidationOptions {
  allowedProtocols?: ReadonlyArray<LoopbackProtocol>;
  requirePort?: boolean;
}

export interface ValidatedLoopbackOsiUrl {
  url: URL;
  protocol: LoopbackProtocol;
  host: "127.0.0.1" | "::1" | "localhost";
  port: number | null;
}

const DEFAULT_LOOPBACK_PROTOCOLS: ReadonlyArray<LoopbackProtocol> = [
  "ws:",
  "wss:",
  "http:",
  "https:",
];

const STRICT_RAW_LOOPBACK_HOST_RE = /^(?:127\.0\.0\.1|localhost|\[::1\])$/i;

/**
 * Strictly validates that a URL targets ONLY a local loopback endpoint
 * (`127.0.0.1`, `::1`, or `localhost`), rejecting all external hosts, LAN IPs,
 * IPv4-mapped IPv6 bypasses, octal/decimal/shortened IPv4 encodings, trailing dots,
 * embedded credentials (`user@host`), port `:0`, and non-HTTP/WS schemes.
 */
export function parseLoopbackOsiUrl(
  rawUrl: string,
  options?: LoopbackUrlValidationOptions,
): ValidatedLoopbackOsiUrl | null {
  if (typeof rawUrl !== "string" || rawUrl.length === 0 || rawUrl.length > 2048) {
    return null;
  }
  if (/[\s\x00-\x1f\x7f]/.test(rawUrl)) {
    return null;
  }

  const allowedProtocols = options?.allowedProtocols ?? DEFAULT_LOOPBACK_PROTOCOLS;

  const schemeMatch = rawUrl.match(/^([a-zA-Z][a-zA-Z0-9+.-]*:)\/\//);
  if (!schemeMatch) {
    return null;
  }
  const rawScheme = schemeMatch[1].toLowerCase() as LoopbackProtocol;
  if (!allowedProtocols.includes(rawScheme)) {
    return null;
  }

  const afterScheme = rawUrl.slice(schemeMatch[0].length);
  const authority = afterScheme.split(/[/?#]/)[0] ?? "";
  if (authority.length === 0 || authority.includes("@") || authority.includes("\\")) {
    return null;
  }

  let rawHostPart = authority;
  let rawPortPart: string | null = null;
  if (authority.startsWith("[")) {
    const closeBracket = authority.indexOf("]");
    if (closeBracket < 0) return null;
    rawHostPart = authority.slice(0, closeBracket + 1);
    const rest = authority.slice(closeBracket + 1);
    if (rest.length > 0) {
      if (!rest.startsWith(":")) return null;
      rawPortPart = rest.slice(1);
    }
  } else {
    const firstColon = authority.indexOf(":");
    if (firstColon >= 0) {
      if (authority.indexOf(":", firstColon + 1) >= 0) return null;
      rawHostPart = authority.slice(0, firstColon);
      rawPortPart = authority.slice(firstColon + 1);
    }
  }

  if (!STRICT_RAW_LOOPBACK_HOST_RE.test(rawHostPart)) {
    return null;
  }

  let validatedPort: number | null = null;
  if (rawPortPart !== null) {
    if (!/^\d{1,5}$/.test(rawPortPart)) {
      return null;
    }
    const portNum = Number(rawPortPart);
    if (!Number.isInteger(portNum) || portNum < 1 || portNum > 65535) {
      return null;
    }
    validatedPort = portNum;
  } else if (options?.requirePort) {
    return null;
  }

  let parsed: URL;
  try {
    parsed = new URL(rawUrl);
  } catch {
    return null;
  }

  if (!allowedProtocols.includes(parsed.protocol as LoopbackProtocol)) {
    return null;
  }
  if (parsed.username !== "" || parsed.password !== "") {
    return null;
  }

  const parsedHost = parsed.hostname.toLowerCase();
  let normalizedHost: "127.0.0.1" | "::1" | "localhost";
  if (parsedHost === "127.0.0.1") {
    normalizedHost = "127.0.0.1";
  } else if (parsedHost === "localhost") {
    normalizedHost = "localhost";
  } else if (parsedHost === "::1" || parsedHost === "[::1]") {
    normalizedHost = "::1";
  } else {
    return null;
  }

  return {
    url: parsed,
    protocol: parsed.protocol as LoopbackProtocol,
    host: normalizedHost,
    port: validatedPort,
  };
}

export function isLoopbackOsiUrl(
  rawUrl: string,
  options?: LoopbackUrlValidationOptions,
): boolean {
  return parseLoopbackOsiUrl(rawUrl, options) !== null;
}

export function assertLoopbackOsiUrl(
  rawUrl: string,
  options?: LoopbackUrlValidationOptions,
): ValidatedLoopbackOsiUrl {
  const validated = parseLoopbackOsiUrl(rawUrl, options);
  if (!validated) {
    throw new OsiLiveError(
      "OSI_NON_LOOPBACK_HOST",
      `Rejected non-loopback or malformed OSI endpoint URL "${rawUrl}". Only strict loopback hosts (127.0.0.1, ::1, localhost) are permitted.`,
      { url: rawUrl },
    );
  }
  return validated;
}

export interface OsiAirGappedTransportDecision {
  allowed: true;
  privacyTier: Privacy;
  airGappedCompatible: true;
  externalHostsPermitted: false;
  host: "127.0.0.1" | "::1" | "localhost";
  port: number | null;
  protocol: LoopbackProtocol;
}

/**
 * Enforces the hard Air-Gapped IPC security invariant:
 * - Loopback-only IPC is ALWAYS permitted in `airgapped_local_only` (and all other tiers).
 * - External/non-loopback hosts are NEVER permitted in ANY privacy tier.
 */
export function assertOsiAirGappedTransportAllowed(
  rawUrl: string,
  privacyTier: Privacy = "airgapped_local_only",
  options?: LoopbackUrlValidationOptions,
): OsiAirGappedTransportDecision {
  if (!PRIVACY_TIERS.has(privacyTier)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", `Unknown privacy tier "${String(privacyTier)}".`);
  }
  const validated = assertLoopbackOsiUrl(rawUrl, options);
  return {
    allowed: true,
    privacyTier,
    airGappedCompatible: true,
    externalHostsPermitted: false,
    host: validated.host,
    port: validated.port,
    protocol: validated.protocol,
  };
}

// ===========================================================================
// 3. Cryptographic Helpers (HMAC-SHA256 + Constant-Time Compare + Nonces)
// ===========================================================================

function toSecretBytes(secret: string | Uint8Array): Uint8Array {
  const bytes = typeof secret === "string" ? textEncoder.encode(secret) : secret;
  if (bytes.byteLength < MIN_OSI_HMAC_SECRET_BYTES) {
    throw new OsiLiveError(
      "OSI_WEAK_SECRET",
      `OSI HMAC secret must be at least ${MIN_OSI_HMAC_SECRET_BYTES} bytes; received ${bytes.byteLength} bytes.`,
    );
  }
  return bytes;
}

function bytesToHex(bytes: Uint8Array): string {
  let out = "";
  for (let i = 0; i < bytes.byteLength; i += 1) {
    out += bytes[i].toString(16).padStart(2, "0");
  }
  return out;
}

function hexToBytes(hex: string): Uint8Array | null {
  if (hex.length % 2 !== 0 || !/^[0-9a-f]+$/i.test(hex)) {
    return null;
  }
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i += 1) {
    out[i] = Number.parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

function bytesToBase64Url(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.byteLength; i += 1) {
    bin += String.fromCharCode(bytes[i]);
  }
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function strictBase64ToBytes(b64: string): Uint8Array {
  const cleaned = b64.replace(/\s+/g, "");
  if (cleaned.length === 0 || cleaned.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(cleaned)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "Invalid base64 payload encoding.");
  }
  const bin = atob(cleaned);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

export function generateOsiNonce(byteLength = 24): string {
  const len = Math.max(12, Math.min(64, Math.floor(byteLength)));
  const bytes = new Uint8Array(len);
  if (typeof globalThis.crypto?.getRandomValues === "function") {
    globalThis.crypto.getRandomValues(bytes);
    return bytesToBase64Url(bytes);
  }
  const fallback = sha256Bytes(`osi-live-v2-nonce:${Date.now()}:${Math.random()}`);
  return bytesToBase64Url(fallback.subarray(0, len));
}

/**
 * Constant-time byte-buffer equality check (zero early exits on byte mismatch).
 */
export function constantTimeEqualBytes(a: Uint8Array, b: Uint8Array): boolean {
  if (a.byteLength !== b.byteLength) {
    return false;
  }
  let diff = 0;
  for (let i = 0; i < a.byteLength; i += 1) {
    diff |= a[i] ^ b[i];
  }
  return diff === 0;
}

/** Pure-TypeScript RFC 2104 HMAC-SHA256 fallback when Web Crypto subtle is unavailable. */
export function hmacSha256BytesSync(secretBytes: Uint8Array, messageBytes: Uint8Array): Uint8Array {
  const blockSize = 64;
  const keyBlock = new Uint8Array(blockSize);
  if (secretBytes.byteLength > blockSize) {
    keyBlock.set(sha256Bytes(secretBytes));
  } else {
    keyBlock.set(secretBytes);
  }

  const inner = new Uint8Array(blockSize + messageBytes.byteLength);
  const outer = new Uint8Array(blockSize + 32);
  for (let i = 0; i < blockSize; i += 1) {
    inner[i] = keyBlock[i] ^ 0x36;
    outer[i] = keyBlock[i] ^ 0x5c;
  }
  inner.set(messageBytes, blockSize);
  outer.set(sha256Bytes(inner), blockSize);
  return sha256Bytes(outer);
}

async function computeHmacSha256Bytes(
  secretBytes: Uint8Array,
  messageBytes: Uint8Array,
): Promise<Uint8Array> {
  if (typeof globalThis.crypto?.subtle?.importKey === "function") {
    const keyCopy = new Uint8Array(secretBytes.byteLength);
    keyCopy.set(secretBytes);
    const msgCopy = new Uint8Array(messageBytes.byteLength);
    msgCopy.set(messageBytes);
    const key = await globalThis.crypto.subtle.importKey(
      "raw",
      keyCopy,
      { name: "HMAC", hash: "SHA-256" },
      false,
      ["sign"],
    );
    const sigBuf = await globalThis.crypto.subtle.sign("HMAC", key, msgCopy);
    return new Uint8Array(sigBuf);
  }
  return hmacSha256BytesSync(secretBytes, messageBytes);
}

// ===========================================================================
// 4. Typed Schemas & Validators: Pixelogy <-> FigSmith Live Panel Loop
// ===========================================================================

export interface FigSmithChannelLutV2 {
  channelIndex: number;
  name: string;
  colorHex: string;
  minVal: number;
  maxVal: number;
  gamma: number;
  visible: boolean;
}

export interface FigSmithChannelLutV2Input {
  channelIndex: number;
  name: string;
  colorHex: string;
  minVal: number;
  maxVal: number;
  gamma?: number;
  visible?: boolean;
}

export interface FigSmithDisplayLutSpecV2 {
  paletteId: string;
  okabeItoCompliant: boolean;
  channels: FigSmithChannelLutV2[];
}

export interface FigSmithDisplayLutSpecV2Input {
  paletteId: string;
  okabeItoCompliant?: boolean;
  channels: FigSmithChannelLutV2Input[];
}

export type FigSmithScaleBarUnitV2 = "nm" | "um" | "mm";
export type FigSmithScaleBarCalibrationStatusV2 = "measured" | "bound" | "refused";
export type FigSmithScaleBarPositionV2 =
  | "bottom_right"
  | "bottom_left"
  | "top_right"
  | "top_left"
  | "external_below";

export interface FigSmithScaleBarSpecV2 {
  physicalLength: number;
  unit: FigSmithScaleBarUnitV2;
  umPerPx: number | null;
  calibrationStatus: FigSmithScaleBarCalibrationStatusV2;
  position: FigSmithScaleBarPositionV2;
  colorHex: string;
  showLabel: boolean;
}

export interface FigSmithScaleBarSpecV2Input {
  physicalLength: number;
  unit: FigSmithScaleBarUnitV2;
  umPerPx: number | null;
  calibrationStatus: FigSmithScaleBarCalibrationStatusV2;
  position?: FigSmithScaleBarPositionV2;
  colorHex?: string;
  showLabel?: boolean;
}

export type FigSmithPanelImageMimeV2 = "image/png" | "image/svg+xml" | "image/webp";

export interface FigSmithPanelImagePayloadV2 {
  mimeType: FigSmithPanelImageMimeV2;
  widthPx: number;
  heightPx: number;
  sha256: string;
  dataBase64: string;
}

export interface FigSmithLinkedPanelV2 {
  kind: "figsmith.linked_panel.v2";
  figureId: string;
  panelId: string;
  panelLabel: string;
  studyPath: string;
  sourceSha256: string;
  quantDagSha256: string;
  recipeSha256: string;
  displayLutSpec: FigSmithDisplayLutSpecV2;
  scaleBarSpec: FigSmithScaleBarSpecV2;
  verifiedReceiptJson: string;
  revision: number;
  boundAtIso: string;
  replicateCount?: number;
  imagePayload?: FigSmithPanelImagePayloadV2;
}

export type FigSmithRefreshTriggerV2 =
  | "lut_updated"
  | "okabe_ito_palette_updated"
  | "replicates_updated"
  | "scale_bar_updated"
  | "recipe_updated";

export interface FigSmithPanelRefreshEventV2 {
  kind: "figsmith.panel_refresh.v2";
  figureId: string;
  panelId: string;
  revision: number;
  trigger: FigSmithRefreshTriggerV2;
  previousRecipeSha256: string;
  updatedRecipeSha256: string;
  quantDagSha256: string;
  quantDagUnchanged: boolean;
  displayLutSpec?: FigSmithDisplayLutSpecV2;
  scaleBarSpec?: FigSmithScaleBarSpecV2;
  replicateCount?: number;
  verifiedReceiptJson: string;
  updatedAtIso: string;
  imagePayload?: FigSmithPanelImagePayloadV2;
}

export type FigSmithOsiLivePayloadV2 = FigSmithLinkedPanelV2 | FigSmithPanelRefreshEventV2;

export interface OsiSignedEnvelopeV2<
  TPayload extends FigSmithOsiLivePayloadV2 = FigSmithOsiLivePayloadV2,
> {
  protocol: typeof OSI_LIVE_V2_PROTOCOL;
  envelopeId: string;
  sourceApp: OsiLiveAppId;
  targetApp: OsiLiveAppId;
  messageType: TPayload["kind"];
  sentAtIso: string;
  nonce: string;
  seq?: number;
  payload: TPayload;
  hmacAlg: "HMAC-SHA256";
  hmacSha256: string;
}

const VALID_SCALE_UNITS = new Set<FigSmithScaleBarUnitV2>(["nm", "um", "mm"]);
const VALID_CALIB_STATUS = new Set<FigSmithScaleBarCalibrationStatusV2>([
  "measured",
  "bound",
  "refused",
]);
const VALID_SCALE_POSITIONS = new Set<FigSmithScaleBarPositionV2>([
  "bottom_right",
  "bottom_left",
  "top_right",
  "top_left",
  "external_below",
]);
const VALID_REFRESH_TRIGGERS = new Set<FigSmithRefreshTriggerV2>([
  "lut_updated",
  "okabe_ito_palette_updated",
  "replicates_updated",
  "scale_bar_updated",
  "recipe_updated",
]);
const VALID_IMAGE_MIMES = new Set<FigSmithPanelImageMimeV2>([
  "image/png",
  "image/svg+xml",
  "image/webp",
]);

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function assertNonEmptyString(value: unknown, field: string): string {
  if (typeof value !== "string" || value.length === 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", `Field "${field}" must be a non-empty string.`);
  }
  return value;
}

function assertSha256Hex(value: unknown, field: string): string {
  if (typeof value !== "string" || !SHA256_HEX_RE.test(value)) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `Field "${field}" must be a 64-char lowercase hex SHA-256 digest.`,
    );
  }
  return value;
}

function assertIsoDatetime(value: unknown, field: string): string {
  if (typeof value !== "string" || !ISO_OFFSET_DATETIME_RE.test(value) || !Number.isFinite(Date.parse(value))) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `Field "${field}" must be a valid RFC 3339 ISO-8601 datetime with timezone offset.`,
    );
  }
  return value;
}

export function isOkabeItoCompliantLut(channels: ReadonlyArray<FigSmithChannelLutV2Input>): boolean {
  return channels.every((ch) => ch.visible === false || OKABE_ITO_HEX_SET.has(ch.colorHex.toUpperCase()));
}

export function validateFigSmithDisplayLutSpecV2(raw: unknown): FigSmithDisplayLutSpecV2 {
  if (!isPlainObject(raw)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "displayLutSpec must be an object.");
  }
  const paletteId = assertNonEmptyString(raw["paletteId"], "displayLutSpec.paletteId");
  if (!Array.isArray(raw["channels"]) || raw["channels"].length === 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "displayLutSpec.channels must be a non-empty array.");
  }
  const channels: FigSmithChannelLutV2[] = raw["channels"].map((entry, idx) => {
    if (!isPlainObject(entry)) {
      throw new OsiLiveError("OSI_INVALID_ENVELOPE", `displayLutSpec.channels[${idx}] must be an object.`);
    }
    const channelIndex = entry["channelIndex"];
    if (typeof channelIndex !== "number" || !Number.isInteger(channelIndex) || channelIndex < 0) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `displayLutSpec.channels[${idx}].channelIndex must be a non-negative integer.`,
      );
    }
    const name = assertNonEmptyString(entry["name"], `displayLutSpec.channels[${idx}].name`);
    const colorHex = entry["colorHex"];
    if (typeof colorHex !== "string" || !HEX_COLOR_RE.test(colorHex)) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `displayLutSpec.channels[${idx}].colorHex must be a #RRGGBB hex color.`,
      );
    }
    const minVal = entry["minVal"];
    const maxVal = entry["maxVal"];
    if (typeof minVal !== "number" || !Number.isFinite(minVal)) {
      throw new OsiLiveError("OSI_INVALID_ENVELOPE", `displayLutSpec.channels[${idx}].minVal must be finite.`);
    }
    if (typeof maxVal !== "number" || !Number.isFinite(maxVal)) {
      throw new OsiLiveError("OSI_INVALID_ENVELOPE", `displayLutSpec.channels[${idx}].maxVal must be finite.`);
    }
    const gammaRaw = entry["gamma"] ?? 1;
    if (typeof gammaRaw !== "number" || !Number.isFinite(gammaRaw) || gammaRaw <= 0) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `displayLutSpec.channels[${idx}].gamma must be a positive finite number.`,
      );
    }
    const visibleRaw = entry["visible"] ?? true;
    if (typeof visibleRaw !== "boolean") {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `displayLutSpec.channels[${idx}].visible must be a boolean.`,
      );
    }
    return {
      channelIndex,
      name,
      colorHex,
      minVal,
      maxVal,
      gamma: gammaRaw,
      visible: visibleRaw,
    };
  });

  const computedOkabeIto = isOkabeItoCompliantLut(channels);
  const declaredOkabeIto = raw["okabeItoCompliant"];
  if (declaredOkabeIto !== undefined && typeof declaredOkabeIto !== "boolean") {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "displayLutSpec.okabeItoCompliant must be a boolean.");
  }
  if (declaredOkabeIto === true && !computedOkabeIto) {
    throw new OsiLiveError(
      "OSI_RECEIPT_MISMATCH",
      "displayLutSpec declares okabeItoCompliant=true, but one or more visible channels use non-Okabe-Ito colors.",
    );
  }
  return {
    paletteId,
    okabeItoCompliant: declaredOkabeIto ?? computedOkabeIto,
    channels,
  };
}

export function validateFigSmithScaleBarSpecV2(raw: unknown): FigSmithScaleBarSpecV2 {
  if (!isPlainObject(raw)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "scaleBarSpec must be an object.");
  }
  const physicalLength = raw["physicalLength"];
  if (typeof physicalLength !== "number" || !Number.isFinite(physicalLength) || physicalLength <= 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "scaleBarSpec.physicalLength must be positive and finite.");
  }
  const unit = raw["unit"];
  if (typeof unit !== "string" || !VALID_SCALE_UNITS.has(unit as FigSmithScaleBarUnitV2)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", 'scaleBarSpec.unit must be "nm", "um", or "mm".');
  }
  const calibrationStatus = raw["calibrationStatus"];
  if (
    typeof calibrationStatus !== "string" ||
    !VALID_CALIB_STATUS.has(calibrationStatus as FigSmithScaleBarCalibrationStatusV2)
  ) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      'scaleBarSpec.calibrationStatus must be "measured", "bound", or "refused".',
    );
  }
  const umPerPx = raw["umPerPx"];
  if (calibrationStatus === "refused") {
    if (umPerPx !== null) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        'scaleBarSpec.umPerPx must be null when calibrationStatus is "refused".',
      );
    }
  } else if (typeof umPerPx !== "number" || !Number.isFinite(umPerPx) || umPerPx <= 0) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      "scaleBarSpec.umPerPx must be positive when calibrationStatus is calibrated.",
    );
  }

  const position = (raw["position"] ?? "bottom_right") as FigSmithScaleBarPositionV2;
  if (typeof position !== "string" || !VALID_SCALE_POSITIONS.has(position)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", `Invalid scaleBarSpec.position "${String(position)}".`);
  }
  const colorHex = raw["colorHex"] ?? "#FFFFFF";
  if (typeof colorHex !== "string" || !HEX_COLOR_RE.test(colorHex)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "scaleBarSpec.colorHex must be a #RRGGBB hex color.");
  }
  const showLabel = raw["showLabel"] ?? true;
  if (typeof showLabel !== "boolean") {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "scaleBarSpec.showLabel must be a boolean.");
  }

  return {
    physicalLength,
    unit: unit as FigSmithScaleBarUnitV2,
    umPerPx: umPerPx as number | null,
    calibrationStatus: calibrationStatus as FigSmithScaleBarCalibrationStatusV2,
    position,
    colorHex,
    showLabel,
  };
}

export function validateFigSmithPanelImagePayloadV2(
  raw: unknown,
): { payload: FigSmithPanelImagePayloadV2; decodedBytes: Uint8Array } {
  if (!isPlainObject(raw)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "imagePayload must be an object.");
  }
  const mimeType = raw["mimeType"];
  if (typeof mimeType !== "string" || !VALID_IMAGE_MIMES.has(mimeType as FigSmithPanelImageMimeV2)) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      'imagePayload.mimeType must be "image/png", "image/svg+xml", or "image/webp".',
    );
  }
  const widthPx = raw["widthPx"];
  const heightPx = raw["heightPx"];
  if (typeof widthPx !== "number" || !Number.isInteger(widthPx) || widthPx <= 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "imagePayload.widthPx must be a positive integer.");
  }
  if (typeof heightPx !== "number" || !Number.isInteger(heightPx) || heightPx <= 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "imagePayload.heightPx must be a positive integer.");
  }
  const sha256 = assertSha256Hex(raw["sha256"], "imagePayload.sha256");
  const dataBase64 = assertNonEmptyString(raw["dataBase64"], "imagePayload.dataBase64");

  const decodedBytes = strictBase64ToBytes(dataBase64);
  if (decodedBytes.byteLength > MAX_OSI_IMAGE_DECODED_BYTES) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `imagePayload exceeds ${MAX_OSI_IMAGE_DECODED_BYTES} byte decoded cap.`,
    );
  }
  const computedSha = sha256Hex(decodedBytes);
  if (computedSha !== sha256) {
    throw new OsiLiveError(
      "OSI_IMAGE_MISMATCH",
      `Panel imagePayload SHA-256 mismatch: expected ${sha256}, computed ${computedSha}.`,
      { expectedSha256: sha256, computedSha256: computedSha },
    );
  }

  return {
    payload: {
      mimeType: mimeType as FigSmithPanelImageMimeV2,
      widthPx,
      heightPx,
      sha256,
      dataBase64,
    },
    decodedBytes,
  };
}

/**
 * Verifies that `verifiedReceiptJson` is valid JSON whose embedded `sourceSha256`,
 * `quantDagSha256`, and optional `recipeSha256` match the panel hashes.
 */
export function verifyFigSmithReceiptIntegrity(params: {
  verifiedReceiptJson: string;
  expectedSourceSha256: string;
  expectedQuantDagSha256: string;
  expectedRecipeSha256?: string;
}): { parsedReceipt: Record<string, unknown>; receiptSha256: string } {
  let parsed: unknown;
  try {
    parsed = JSON.parse(params.verifiedReceiptJson);
  } catch {
    throw new OsiLiveError("OSI_RECEIPT_MISMATCH", "FigSmith verifiedReceiptJson is not valid JSON.");
  }
  if (!isPlainObject(parsed)) {
    throw new OsiLiveError(
      "OSI_RECEIPT_MISMATCH",
      "FigSmith verifiedReceiptJson must deserialize to a JSON object.",
    );
  }
  if (parsed["sourceSha256"] !== params.expectedSourceSha256) {
    throw new OsiLiveError(
      "OSI_RECEIPT_MISMATCH",
      `Receipt sourceSha256 (${String(parsed["sourceSha256"])}) does not match panel sourceSha256 (${params.expectedSourceSha256}).`,
    );
  }
  if (parsed["quantDagSha256"] !== params.expectedQuantDagSha256) {
    throw new OsiLiveError(
      "OSI_RECEIPT_MISMATCH",
      `Receipt quantDagSha256 (${String(parsed["quantDagSha256"])}) does not match panel quantDagSha256 (${params.expectedQuantDagSha256}).`,
    );
  }
  if (
    params.expectedRecipeSha256 !== undefined &&
    parsed["recipeSha256"] !== undefined &&
    parsed["recipeSha256"] !== params.expectedRecipeSha256
  ) {
    throw new OsiLiveError(
      "OSI_RECEIPT_MISMATCH",
      `Receipt recipeSha256 (${String(parsed["recipeSha256"])}) does not match panel recipeSha256 (${params.expectedRecipeSha256}).`,
    );
  }
  return {
    parsedReceipt: parsed,
    receiptSha256: sha256Hex(canonicalJson(parsed)),
  };
}

export function validateFigSmithLinkedPanelV2(raw: unknown): FigSmithLinkedPanelV2 {
  if (!isPlainObject(raw) || raw["kind"] !== "figsmith.linked_panel.v2") {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", 'Expected payload with kind "figsmith.linked_panel.v2".');
  }
  const figureId = assertNonEmptyString(raw["figureId"], "figureId");
  const panelId = assertNonEmptyString(raw["panelId"], "panelId");
  const panelLabel = assertNonEmptyString(raw["panelLabel"], "panelLabel");
  const studyPath = raw["studyPath"];
  if (typeof studyPath !== "string" || !STUDY_PATH_RE.test(studyPath)) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      "studyPath must be a safe relative .pixelogy-study path without traversal.",
    );
  }
  const sourceSha256 = assertSha256Hex(raw["sourceSha256"], "sourceSha256");
  const quantDagSha256 = assertSha256Hex(raw["quantDagSha256"], "quantDagSha256");
  const recipeSha256 = assertSha256Hex(raw["recipeSha256"], "recipeSha256");
  const displayLutSpec = validateFigSmithDisplayLutSpecV2(raw["displayLutSpec"]);
  const scaleBarSpec = validateFigSmithScaleBarSpecV2(raw["scaleBarSpec"]);
  const verifiedReceiptJson = raw["verifiedReceiptJson"];
  if (typeof verifiedReceiptJson !== "string" || verifiedReceiptJson.length < 2) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "verifiedReceiptJson must be a JSON string.");
  }
  const revisionRaw = raw["revision"] ?? 1;
  if (typeof revisionRaw !== "number" || !Number.isInteger(revisionRaw) || revisionRaw < 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "revision must be a non-negative integer.");
  }
  const boundAtIso = assertIsoDatetime(raw["boundAtIso"], "boundAtIso");

  let replicateCount: number | undefined;
  if (raw["replicateCount"] !== undefined) {
    const rc = raw["replicateCount"];
    if (typeof rc !== "number" || !Number.isInteger(rc) || rc <= 0) {
      throw new OsiLiveError("OSI_INVALID_ENVELOPE", "replicateCount must be a positive integer.");
    }
    replicateCount = rc;
  }

  let imagePayload: FigSmithPanelImagePayloadV2 | undefined;
  if (raw["imagePayload"] !== undefined) {
    imagePayload = validateFigSmithPanelImagePayloadV2(raw["imagePayload"]).payload;
  }

  verifyFigSmithReceiptIntegrity({
    verifiedReceiptJson,
    expectedSourceSha256: sourceSha256,
    expectedQuantDagSha256: quantDagSha256,
    expectedRecipeSha256: recipeSha256,
  });

  return {
    kind: "figsmith.linked_panel.v2",
    figureId,
    panelId,
    panelLabel,
    studyPath,
    sourceSha256,
    quantDagSha256,
    recipeSha256,
    displayLutSpec,
    scaleBarSpec,
    verifiedReceiptJson,
    revision: revisionRaw,
    boundAtIso,
    ...(replicateCount !== undefined ? { replicateCount } : {}),
    ...(imagePayload !== undefined ? { imagePayload } : {}),
  };
}

export function validateFigSmithPanelRefreshEventV2(raw: unknown): FigSmithPanelRefreshEventV2 {
  if (!isPlainObject(raw) || raw["kind"] !== "figsmith.panel_refresh.v2") {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", 'Expected payload with kind "figsmith.panel_refresh.v2".');
  }
  const figureId = assertNonEmptyString(raw["figureId"], "figureId");
  const panelId = assertNonEmptyString(raw["panelId"], "panelId");
  const revision = raw["revision"];
  if (typeof revision !== "number" || !Number.isInteger(revision) || revision <= 0) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "revision must be a positive integer.");
  }
  const trigger = raw["trigger"];
  if (typeof trigger !== "string" || !VALID_REFRESH_TRIGGERS.has(trigger as FigSmithRefreshTriggerV2)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", `Unsupported refresh trigger "${String(trigger)}".`);
  }
  const previousRecipeSha256 = assertSha256Hex(raw["previousRecipeSha256"], "previousRecipeSha256");
  const updatedRecipeSha256 = assertSha256Hex(raw["updatedRecipeSha256"], "updatedRecipeSha256");
  const quantDagSha256 = assertSha256Hex(raw["quantDagSha256"], "quantDagSha256");
  const quantDagUnchanged = raw["quantDagUnchanged"];
  if (typeof quantDagUnchanged !== "boolean") {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "quantDagUnchanged must be a boolean.");
  }

  let displayLutSpec: FigSmithDisplayLutSpecV2 | undefined;
  if (raw["displayLutSpec"] !== undefined) {
    displayLutSpec = validateFigSmithDisplayLutSpecV2(raw["displayLutSpec"]);
  }
  if (
    trigger === "okabe_ito_palette_updated" &&
    displayLutSpec !== undefined &&
    !displayLutSpec.okabeItoCompliant
  ) {
    throw new OsiLiveError(
      "OSI_RECEIPT_MISMATCH",
      'Refresh trigger "okabe_ito_palette_updated" requires an Okabe-Ito compliant displayLutSpec.',
    );
  }

  let scaleBarSpec: FigSmithScaleBarSpecV2 | undefined;
  if (raw["scaleBarSpec"] !== undefined) {
    scaleBarSpec = validateFigSmithScaleBarSpecV2(raw["scaleBarSpec"]);
  }

  let replicateCount: number | undefined;
  if (raw["replicateCount"] !== undefined) {
    const rc = raw["replicateCount"];
    if (typeof rc !== "number" || !Number.isInteger(rc) || rc <= 0) {
      throw new OsiLiveError("OSI_INVALID_ENVELOPE", "replicateCount must be a positive integer.");
    }
    replicateCount = rc;
  }

  const verifiedReceiptJson = raw["verifiedReceiptJson"];
  if (typeof verifiedReceiptJson !== "string" || verifiedReceiptJson.length < 2) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "verifiedReceiptJson must be a JSON string.");
  }
  const updatedAtIso = assertIsoDatetime(raw["updatedAtIso"], "updatedAtIso");

  let imagePayload: FigSmithPanelImagePayloadV2 | undefined;
  if (raw["imagePayload"] !== undefined) {
    imagePayload = validateFigSmithPanelImagePayloadV2(raw["imagePayload"]).payload;
  }

  return {
    kind: "figsmith.panel_refresh.v2",
    figureId,
    panelId,
    revision,
    trigger: trigger as FigSmithRefreshTriggerV2,
    previousRecipeSha256,
    updatedRecipeSha256,
    quantDagSha256,
    quantDagUnchanged,
    ...(displayLutSpec !== undefined ? { displayLutSpec } : {}),
    ...(scaleBarSpec !== undefined ? { scaleBarSpec } : {}),
    ...(replicateCount !== undefined ? { replicateCount } : {}),
    verifiedReceiptJson,
    updatedAtIso,
    ...(imagePayload !== undefined ? { imagePayload } : {}),
  };
}

export function validateFigSmithOsiLivePayloadV2(raw: unknown): FigSmithOsiLivePayloadV2 {
  if (!isPlainObject(raw)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "osi-live-v2 payload must be an object.");
  }
  switch (raw["kind"]) {
    case "figsmith.linked_panel.v2":
      return validateFigSmithLinkedPanelV2(raw);
    case "figsmith.panel_refresh.v2":
      return validateFigSmithPanelRefreshEventV2(raw);
    default:
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `Unsupported FigSmith osi-live-v2 payload kind "${String(raw["kind"])}".`,
      );
  }
}

export function createFigSmithLinkedPanelV2(input: {
  figureId: string;
  panelId: string;
  panelLabel: string;
  studyPath: string;
  sourceSha256: string;
  quantDagSha256: string;
  recipeSha256: string;
  displayLutSpec: FigSmithDisplayLutSpecV2Input;
  scaleBarSpec: FigSmithScaleBarSpecV2Input;
  verifiedReceiptJson: string;
  revision?: number;
  boundAtIso?: string;
  replicateCount?: number;
  imagePayload?: FigSmithPanelImagePayloadV2;
}): FigSmithLinkedPanelV2 {
  return validateFigSmithLinkedPanelV2({
    kind: "figsmith.linked_panel.v2",
    figureId: input.figureId,
    panelId: input.panelId,
    panelLabel: input.panelLabel,
    studyPath: input.studyPath,
    sourceSha256: input.sourceSha256,
    quantDagSha256: input.quantDagSha256,
    recipeSha256: input.recipeSha256,
    displayLutSpec: {
      ...input.displayLutSpec,
      okabeItoCompliant:
        input.displayLutSpec.okabeItoCompliant ?? isOkabeItoCompliantLut(input.displayLutSpec.channels),
    },
    scaleBarSpec: input.scaleBarSpec,
    verifiedReceiptJson: input.verifiedReceiptJson,
    revision: input.revision ?? 1,
    boundAtIso: input.boundAtIso ?? new Date().toISOString(),
    ...(input.replicateCount !== undefined ? { replicateCount: input.replicateCount } : {}),
    ...(input.imagePayload !== undefined ? { imagePayload: input.imagePayload } : {}),
  });
}

// ===========================================================================
// 5. Replay Guard, Envelope Signing & Constant-Time HMAC-SHA256 Verification
// ===========================================================================

export class OsiReplayGuard {
  private readonly seen = new Map<string, number>();
  private readonly maxAgeMs: number;
  private readonly maxEntries: number;

  constructor(options?: { maxAgeMs?: number; maxEntries?: number }) {
    this.maxAgeMs = options?.maxAgeMs ?? DEFAULT_OSI_MAX_AGE_MS;
    this.maxEntries = options?.maxEntries ?? DEFAULT_OSI_REPLAY_CACHE_MAX;
  }

  get size(): number {
    return this.seen.size;
  }

  prune(nowMs = Date.now()): number {
    let removed = 0;
    for (const [key, expiresAt] of this.seen.entries()) {
      if (expiresAt <= nowMs) {
        this.seen.delete(key);
        removed += 1;
      }
    }
    return removed;
  }

  hasSeen(sourceApp: OsiLiveAppId, nonce: string, nowMs = Date.now()): boolean {
    const key = `${sourceApp}:${nonce}`;
    const expiresAt = this.seen.get(key);
    if (expiresAt === undefined) return false;
    if (expiresAt <= nowMs) {
      this.seen.delete(key);
      return false;
    }
    return true;
  }

  record(sourceApp: OsiLiveAppId, nonce: string, nowMs = Date.now()): void {
    this.prune(nowMs);
    const key = `${sourceApp}:${nonce}`;
    const existing = this.seen.get(key);
    if (existing !== undefined && existing > nowMs) {
      throw new OsiLiveError(
        "OSI_REPLAY_DETECTED",
        `Replayed OSI nonce detected for sourceApp="${sourceApp}".`,
        { sourceApp, nonce },
      );
    }
    while (this.seen.size >= this.maxEntries) {
      const oldestKey = this.seen.keys().next().value;
      if (oldestKey === undefined) break;
      this.seen.delete(oldestKey);
    }
    this.seen.set(key, nowMs + this.maxAgeMs);
  }

  clear(): void {
    this.seen.clear();
  }
}

export interface SignOsiEnvelopeInput<TPayload extends FigSmithOsiLivePayloadV2> {
  sourceApp: OsiLiveAppId;
  targetApp: OsiLiveAppId;
  payload: TPayload;
  envelopeId?: string;
  sentAtIso?: string;
  nonce?: string;
  seq?: number;
}

function buildEnvelopeSigningInput(unsigned: {
  protocol: typeof OSI_LIVE_V2_PROTOCOL;
  envelopeId: string;
  sourceApp: OsiLiveAppId;
  targetApp: OsiLiveAppId;
  messageType: string;
  sentAtIso: string;
  nonce: string;
  seq?: number;
  payload: unknown;
}): Uint8Array {
  const canonical = canonicalJson(unsigned);
  return textEncoder.encode(`${OSI_LIVE_V2_PROTOCOL}\n${canonical}`);
}

/**
 * Signs a typed `osi-live-v2` payload with HMAC-SHA256 over its RFC 8785 canonical JSON
 * representation, matching Pixelogy's wire format bit-for-bit.
 */
export async function signOsiEnvelope<TPayload extends FigSmithOsiLivePayloadV2>(
  input: SignOsiEnvelopeInput<TPayload>,
  secret: string | Uint8Array,
): Promise<OsiSignedEnvelopeV2<TPayload>> {
  const secretBytes = toSecretBytes(secret);
  if (!isOsiLiveAppId(input.sourceApp) || !isOsiLiveAppId(input.targetApp)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "sourceApp and targetApp must be allowlisted OSI apps.");
  }
  if (input.sourceApp === input.targetApp) {
    throw new OsiLiveError(
      "OSI_APP_MISMATCH",
      `sourceApp and targetApp must differ; both were "${input.sourceApp}".`,
    );
  }

  const parsedPayload = validateFigSmithOsiLivePayloadV2(input.payload) as TPayload;
  const nonce = input.nonce ?? generateOsiNonce(24);
  if (!NONCE_RE.test(nonce)) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      "OSI nonce must be 16..128 URL-safe base64/alphanumeric characters.",
    );
  }
  const sentAtIso = assertIsoDatetime(input.sentAtIso ?? new Date().toISOString(), "sentAtIso");
  const envelopeId = assertNonEmptyString(
    input.envelopeId ?? `osi_${Date.now().toString(36)}_${generateOsiNonce(12)}`,
    "envelopeId",
  );
  if (envelopeId.length > 128) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "envelopeId must be <= 128 chars.");
  }
  if (input.seq !== undefined && (!Number.isInteger(input.seq) || input.seq < 0)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "seq must be a non-negative integer.");
  }

  const unsigned = {
    protocol: OSI_LIVE_V2_PROTOCOL,
    envelopeId,
    sourceApp: input.sourceApp,
    targetApp: input.targetApp,
    messageType: parsedPayload.kind,
    sentAtIso,
    nonce,
    ...(input.seq !== undefined ? { seq: input.seq } : {}),
    payload: parsedPayload,
  };

  const signingBytes = buildEnvelopeSigningInput(unsigned);
  const macBytes = await computeHmacSha256Bytes(secretBytes, signingBytes);
  const hmacSha256 = bytesToHex(macBytes);

  return {
    ...unsigned,
    messageType: parsedPayload.kind,
    payload: parsedPayload,
    hmacAlg: "HMAC-SHA256",
    hmacSha256,
  };
}

export interface VerifyOsiEnvelopeOptions {
  replayGuard?: OsiReplayGuard;
  nowMs?: number;
  maxAgeMs?: number;
  maxFutureSkewMs?: number;
  expectedSourceApp?: OsiLiveAppId;
  expectedTargetApp?: OsiLiveAppId;
  originUrl?: string;
  privacyTier?: Privacy;
}

export interface VerifiedOsiEnvelopeResult<
  TPayload extends FigSmithOsiLivePayloadV2 = FigSmithOsiLivePayloadV2,
> {
  valid: true;
  envelope: OsiSignedEnvelopeV2<TPayload>;
  verifiedAtMs: number;
}

/**
 * Verifies an inbound `osi-live-v2` signed envelope using constant-time HMAC-SHA256
 * comparison, clock-skew / TTL bounds, strict loopback origin enforcement, and replay-nonce
 * rejection. Nonces are recorded ONLY after cryptographic authentication succeeds.
 */
export async function verifyOsiEnvelope<
  TPayload extends FigSmithOsiLivePayloadV2 = FigSmithOsiLivePayloadV2,
>(
  rawEnvelope: unknown,
  secret: string | Uint8Array,
  options?: VerifyOsiEnvelopeOptions,
): Promise<VerifiedOsiEnvelopeResult<TPayload>> {
  const secretBytes = toSecretBytes(secret);

  if (options?.originUrl !== undefined) {
    assertOsiAirGappedTransportAllowed(
      options.originUrl,
      options.privacyTier ?? "airgapped_local_only",
    );
  }

  if (!isPlainObject(rawEnvelope)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "osi-live-v2 envelope must be an object.");
  }
  if (rawEnvelope["protocol"] !== OSI_LIVE_V2_PROTOCOL) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `Expected protocol "${OSI_LIVE_V2_PROTOCOL}", received "${String(rawEnvelope["protocol"])}".`,
    );
  }
  if (rawEnvelope["hmacAlg"] !== "HMAC-SHA256") {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `Expected hmacAlg "HMAC-SHA256", received "${String(rawEnvelope["hmacAlg"])}".`,
    );
  }
  const envelopeId = assertNonEmptyString(rawEnvelope["envelopeId"], "envelopeId");
  if (envelopeId.length > 128) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "envelopeId must be <= 128 chars.");
  }
  const sourceApp = rawEnvelope["sourceApp"];
  const targetApp = rawEnvelope["targetApp"];
  if (!isOsiLiveAppId(sourceApp) || !isOsiLiveAppId(targetApp)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "sourceApp and targetApp must be allowlisted OSI apps.");
  }
  if (sourceApp === targetApp) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      "sourceApp and targetApp must differ to prevent reflection attacks.",
    );
  }
  const messageType = assertNonEmptyString(rawEnvelope["messageType"], "messageType");
  const sentAtIso = assertIsoDatetime(rawEnvelope["sentAtIso"], "sentAtIso");
  const nonce = rawEnvelope["nonce"];
  if (typeof nonce !== "string" || !NONCE_RE.test(nonce)) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      "OSI nonce must be 16..128 URL-safe base64/alphanumeric characters.",
    );
  }
  const seqRaw = rawEnvelope["seq"];
  if (seqRaw !== undefined && (typeof seqRaw !== "number" || !Number.isInteger(seqRaw) || seqRaw < 0)) {
    throw new OsiLiveError("OSI_INVALID_ENVELOPE", "seq must be a non-negative integer.");
  }
  const hmacSha256 = assertSha256Hex(rawEnvelope["hmacSha256"], "hmacSha256");
  const rawPayload = rawEnvelope["payload"];
  if (!isPlainObject(rawPayload) || rawPayload["kind"] !== messageType) {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `messageType "${messageType}" does not match payload.kind "${isPlainObject(rawPayload) ? String(rawPayload["kind"]) : "invalid"}".`,
    );
  }

  if (options?.expectedSourceApp && sourceApp !== options.expectedSourceApp) {
    throw new OsiLiveError(
      "OSI_APP_MISMATCH",
      `Expected sourceApp="${options.expectedSourceApp}", received "${sourceApp}".`,
    );
  }
  if (options?.expectedTargetApp && targetApp !== options.expectedTargetApp) {
    throw new OsiLiveError(
      "OSI_APP_MISMATCH",
      `Expected targetApp="${options.expectedTargetApp}", received "${targetApp}".`,
    );
  }

  const nowMs = options?.nowMs ?? Date.now();
  const maxAgeMs = options?.maxAgeMs ?? DEFAULT_OSI_MAX_AGE_MS;
  const maxFutureSkewMs = options?.maxFutureSkewMs ?? DEFAULT_OSI_MAX_FUTURE_SKEW_MS;
  const sentAtMs = Date.parse(sentAtIso);
  if (nowMs - sentAtMs > maxAgeMs) {
    throw new OsiLiveError(
      "OSI_EXPIRED_ENVELOPE",
      `OSI envelope expired (${Math.round((nowMs - sentAtMs) / 1000)}s old; limit ${Math.round(maxAgeMs / 1000)}s).`,
    );
  }
  if (sentAtMs - nowMs > maxFutureSkewMs) {
    throw new OsiLiveError(
      "OSI_FUTURE_TIMESTAMP",
      `OSI envelope timestamp is ${Math.round((sentAtMs - nowMs) / 1000)}s in the future (limit ${Math.round(maxFutureSkewMs / 1000)}s).`,
    );
  }

  // Verify HMAC over the exact wire unsigned fields before mutating/normalizing payload defaults.
  const unsigned = {
    protocol: OSI_LIVE_V2_PROTOCOL,
    envelopeId,
    sourceApp,
    targetApp,
    messageType,
    sentAtIso,
    nonce,
    ...(seqRaw !== undefined ? { seq: seqRaw } : {}),
    payload: rawPayload,
  };
  const signingBytes = buildEnvelopeSigningInput(unsigned);
  const expectedMacBytes = await computeHmacSha256Bytes(secretBytes, signingBytes);
  const providedMacBytes = hexToBytes(hmacSha256);

  if (!providedMacBytes || !constantTimeEqualBytes(expectedMacBytes, providedMacBytes)) {
    throw new OsiLiveError(
      "OSI_INVALID_SIGNATURE",
      "HMAC-SHA256 verification failed: envelope payload or metadata was tampered or signed with the wrong secret.",
    );
  }

  // Validate full semantic payload schema (Okabe-Ito, scale bar calibration, receipt & image SHA-256).
  const validatedPayload = validateFigSmithOsiLivePayloadV2(rawPayload) as TPayload;

  // Record nonce strictly after authentication & validation succeed so invalid envelopes cannot poison cache.
  if (options?.replayGuard) {
    options.replayGuard.record(sourceApp, nonce, nowMs);
  }

  return {
    valid: true,
    envelope: {
      protocol: OSI_LIVE_V2_PROTOCOL,
      envelopeId,
      sourceApp,
      targetApp,
      messageType: validatedPayload.kind,
      sentAtIso,
      nonce,
      ...(seqRaw !== undefined ? { seq: seqRaw } : {}),
      payload: validatedPayload,
      hmacAlg: "HMAC-SHA256",
      hmacSha256,
    },
    verifiedAtMs: nowMs,
  };
}

// ===========================================================================
// 6. Live Recipe-Linked Panel Registry & Auto-Update Propagation
// ===========================================================================

export interface FigSmithPanelUpdateNotification {
  action: "bound" | "refreshed";
  figureId: string;
  panelId: string;
  panel: FigSmithLinkedPanelV2;
  refreshEvent?: FigSmithPanelRefreshEventV2;
  receiptSha256: string;
  imageUpdated: boolean;
  scaleBarUpdated: boolean;
  lutUpdated: boolean;
}

export type FigSmithPanelUpdateListener = (notification: FigSmithPanelUpdateNotification) => void;

/**
 * Stateful registry managing live `Pixelogy <-> FigSmith` recipe-linked panels.
 *
 * Enforces:
 * - Safe `.pixelogy-study` relative path & verified receipt integrity (`sourceSha256`, `quantDagSha256`, `recipeSha256`)
 * - Okabe-Ito colorblind-safe palette compliance verification
 * - Display != Quantification invariant (`lut_updated` / `okabe_ito_palette_updated` must not mutate `quantDagSha256`)
 * - Monotonic revisions & recipe hash-chain continuity (`previousRecipeSha256`)
 * - Live propagation of image payload, scale bar, LUT spec, replicate count, and verified receipt
 */
export class FigSmithPanelLinkRegistry {
  private readonly panels = new Map<string, FigSmithLinkedPanelV2>();
  private readonly listeners = new Set<FigSmithPanelUpdateListener>();

  private keyOf(figureId: string, panelId: string): string {
    return `${figureId}::${panelId}`;
  }

  subscribe(listener: FigSmithPanelUpdateListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  private notify(notification: FigSmithPanelUpdateNotification): void {
    for (const listener of this.listeners) {
      listener(notification);
    }
  }

  bindPanel(panel: FigSmithLinkedPanelV2): FigSmithLinkedPanelV2 {
    const parsed = validateFigSmithLinkedPanelV2(panel);
    const { receiptSha256 } = verifyFigSmithReceiptIntegrity({
      verifiedReceiptJson: parsed.verifiedReceiptJson,
      expectedSourceSha256: parsed.sourceSha256,
      expectedQuantDagSha256: parsed.quantDagSha256,
      expectedRecipeSha256: parsed.recipeSha256,
    });
    this.panels.set(this.keyOf(parsed.figureId, parsed.panelId), parsed);
    this.notify({
      action: "bound",
      figureId: parsed.figureId,
      panelId: parsed.panelId,
      panel: parsed,
      receiptSha256,
      imageUpdated: parsed.imagePayload !== undefined,
      scaleBarUpdated: true,
      lutUpdated: true,
    });
    return parsed;
  }

  getPanel(figureId: string, panelId: string): FigSmithLinkedPanelV2 | undefined {
    return this.panels.get(this.keyOf(figureId, panelId));
  }

  listPanels(figureId?: string): FigSmithLinkedPanelV2[] {
    const all = Array.from(this.panels.values());
    return figureId ? all.filter((p) => p.figureId === figureId) : all;
  }

  unbindPanel(figureId: string, panelId: string): boolean {
    return this.panels.delete(this.keyOf(figureId, panelId));
  }

  /**
   * Emits a refresh event for an already-bound panel (useful for bidirectional testing and
   * local simulation of Pixelogy -> FigSmith updates).
   */
  emitRefreshEvent(params: {
    figureId: string;
    panelId: string;
    trigger: FigSmithRefreshTriggerV2;
    updatedRecipeSha256: string;
    quantDagSha256?: string;
    displayLutSpec?: FigSmithDisplayLutSpecV2Input;
    scaleBarSpec?: FigSmithScaleBarSpecV2Input;
    replicateCount?: number;
    verifiedReceiptJson: string;
    updatedAtIso?: string;
    imagePayload?: FigSmithPanelImagePayloadV2;
  }): { event: FigSmithPanelRefreshEventV2; updatedPanel: FigSmithLinkedPanelV2 } {
    const existing = this.panels.get(this.keyOf(params.figureId, params.panelId));
    if (!existing) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `Cannot refresh unbound FigSmith panel "${params.figureId}::${params.panelId}".`,
      );
    }

    const nextQuantDagSha = params.quantDagSha256 ?? existing.quantDagSha256;
    const quantDagUnchanged = nextQuantDagSha === existing.quantDagSha256;

    const nextLut = params.displayLutSpec
      ? validateFigSmithDisplayLutSpecV2({
          ...params.displayLutSpec,
          okabeItoCompliant:
            params.displayLutSpec.okabeItoCompliant ??
            isOkabeItoCompliantLut(params.displayLutSpec.channels),
        })
      : undefined;

    const nextScaleBar = params.scaleBarSpec
      ? validateFigSmithScaleBarSpecV2(params.scaleBarSpec)
      : undefined;

    const event = validateFigSmithPanelRefreshEventV2({
      kind: "figsmith.panel_refresh.v2",
      figureId: existing.figureId,
      panelId: existing.panelId,
      revision: existing.revision + 1,
      trigger: params.trigger,
      previousRecipeSha256: existing.recipeSha256,
      updatedRecipeSha256: params.updatedRecipeSha256,
      quantDagSha256: nextQuantDagSha,
      quantDagUnchanged,
      ...(nextLut ? { displayLutSpec: nextLut } : {}),
      ...(nextScaleBar ? { scaleBarSpec: nextScaleBar } : {}),
      ...(params.replicateCount !== undefined ? { replicateCount: params.replicateCount } : {}),
      verifiedReceiptJson: params.verifiedReceiptJson,
      updatedAtIso: params.updatedAtIso ?? new Date().toISOString(),
      ...(params.imagePayload ? { imagePayload: params.imagePayload } : {}),
    });

    const { updatedPanel } = this.applyRefreshEvent(event);
    return { event, updatedPanel };
  }

  /**
   * Applies an inbound `FigSmithPanelRefreshEventV2` received from Pixelogy to the bound
   * FigSmith panel, updating its image payload, scale bar, display LUT, replicate count,
   * and verified receipt atomically without manual re-cropping.
   */
  applyRefreshEvent(rawEvent: FigSmithPanelRefreshEventV2): {
    updatedPanel: FigSmithLinkedPanelV2;
    receiptSha256: string;
    imageUpdated: boolean;
    scaleBarUpdated: boolean;
    lutUpdated: boolean;
  } {
    const event = validateFigSmithPanelRefreshEventV2(rawEvent);
    const existing = this.panels.get(this.keyOf(event.figureId, event.panelId));
    if (!existing) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `Cannot apply refresh event to unbound FigSmith panel "${event.figureId}::${event.panelId}".`,
      );
    }

    if (event.revision <= existing.revision) {
      throw new OsiLiveError(
        "OSI_INVALID_ENVELOPE",
        `Stale refresh revision ${event.revision}; panel "${event.figureId}::${event.panelId}" is at revision ${existing.revision}.`,
      );
    }

    if (event.previousRecipeSha256 !== existing.recipeSha256) {
      throw new OsiLiveError(
        "OSI_RECEIPT_MISMATCH",
        `Recipe hash-chain mismatch: event.previousRecipeSha256 (${event.previousRecipeSha256}) does not match current recipeSha256 (${existing.recipeSha256}).`,
      );
    }

    const actualQuantDagUnchanged = event.quantDagSha256 === existing.quantDagSha256;
    if (event.quantDagUnchanged !== actualQuantDagUnchanged) {
      throw new OsiLiveError(
        "OSI_RECEIPT_MISMATCH",
        `Refresh event declared quantDagUnchanged=${event.quantDagUnchanged}, but quantDagSha256 ${actualQuantDagUnchanged ? "did not change" : "changed"}.`,
      );
    }

    const isDisplayOnlyTrigger =
      event.trigger === "lut_updated" || event.trigger === "okabe_ito_palette_updated";
    if (isDisplayOnlyTrigger && !actualQuantDagUnchanged) {
      throw new OsiLiveError(
        "OSI_RECEIPT_MISMATCH",
        `Display != Quantification violation: "${event.trigger}" must not alter quantDagSha256.`,
      );
    }

    const { receiptSha256 } = verifyFigSmithReceiptIntegrity({
      verifiedReceiptJson: event.verifiedReceiptJson,
      expectedSourceSha256: existing.sourceSha256,
      expectedQuantDagSha256: event.quantDagSha256,
      expectedRecipeSha256: event.updatedRecipeSha256,
    });

    const imageUpdated = event.imagePayload !== undefined;
    const scaleBarUpdated = event.scaleBarSpec !== undefined;
    const lutUpdated = event.displayLutSpec !== undefined;

    const updatedPanel: FigSmithLinkedPanelV2 = {
      ...existing,
      recipeSha256: event.updatedRecipeSha256,
      quantDagSha256: event.quantDagSha256,
      displayLutSpec: event.displayLutSpec ?? existing.displayLutSpec,
      scaleBarSpec: event.scaleBarSpec ?? existing.scaleBarSpec,
      verifiedReceiptJson: event.verifiedReceiptJson,
      revision: event.revision,
      ...(event.replicateCount !== undefined
        ? { replicateCount: event.replicateCount }
        : existing.replicateCount !== undefined
          ? { replicateCount: existing.replicateCount }
          : {}),
      ...(event.imagePayload !== undefined
        ? { imagePayload: event.imagePayload }
        : existing.imagePayload !== undefined
          ? { imagePayload: existing.imagePayload }
          : {}),
    };

    this.panels.set(this.keyOf(existing.figureId, existing.panelId), updatedPanel);
    this.notify({
      action: "refreshed",
      figureId: updatedPanel.figureId,
      panelId: updatedPanel.panelId,
      panel: updatedPanel,
      refreshEvent: event,
      receiptSha256,
      imageUpdated,
      scaleBarUpdated,
      lutUpdated,
    });

    return {
      updatedPanel,
      receiptSha256,
      imageUpdated,
      scaleBarUpdated,
      lutUpdated,
    };
  }

  /**
   * End-to-end verified inbound dispatcher: verifies HMAC-SHA256, loopback origin, TTL,
   * replay nonce, and dispatches `figsmith.linked_panel.v2` or `figsmith.panel_refresh.v2`.
   */
  async handleSignedEnvelope(
    rawEnvelope: unknown,
    secret: string | Uint8Array,
    options?: VerifyOsiEnvelopeOptions,
  ): Promise<{
    envelope: OsiSignedEnvelopeV2;
    action: "bound" | "refreshed";
    panel: FigSmithLinkedPanelV2;
    receiptSha256: string;
    imageUpdated: boolean;
    scaleBarUpdated: boolean;
    lutUpdated: boolean;
  }> {
    const verified = await verifyOsiEnvelope(rawEnvelope, secret, {
      expectedTargetApp: "figsmith",
      ...options,
    });
    const payload = verified.envelope.payload;
    if (payload.kind === "figsmith.linked_panel.v2") {
      const bound = this.bindPanel(payload);
      const { receiptSha256 } = verifyFigSmithReceiptIntegrity({
        verifiedReceiptJson: bound.verifiedReceiptJson,
        expectedSourceSha256: bound.sourceSha256,
        expectedQuantDagSha256: bound.quantDagSha256,
        expectedRecipeSha256: bound.recipeSha256,
      });
      return {
        envelope: verified.envelope,
        action: "bound",
        panel: bound,
        receiptSha256,
        imageUpdated: bound.imagePayload !== undefined,
        scaleBarUpdated: true,
        lutUpdated: true,
      };
    }

    const applied = this.applyRefreshEvent(payload);
    return {
      envelope: verified.envelope,
      action: "refreshed",
      panel: applied.updatedPanel,
      receiptSha256: applied.receiptSha256,
      imageUpdated: applied.imageUpdated,
      scaleBarUpdated: applied.scaleBarUpdated,
      lutUpdated: applied.lutUpdated,
    };
  }
}

// ===========================================================================
// 7. FigSmith Scene Document Propagation (Preserves Crop & Framing Geometry)
// ===========================================================================

function mapScaleBarUnit(unit: FigSmithScaleBarUnitV2): ScaleBarNode["unit"] {
  if (unit === "um") return "µm";
  return unit;
}

function mapScaleBarCorner(position: FigSmithScaleBarPositionV2): ScaleBarNode["corner"] {
  switch (position) {
    case "top_left":
      return "tl";
    case "top_right":
      return "tr";
    case "bottom_left":
      return "bl";
    case "bottom_right":
    case "external_below":
    default:
      return "br";
  }
}

function mapImageMimeToDocMedia(mime: FigSmithPanelImageMimeV2): "image/png" | "image/svg+xml" {
  return mime === "image/svg+xml" ? "image/svg+xml" : "image/png";
}

export interface AppliedLinkedPanelDocUpdate {
  doc: FigSmithDocV1;
  nodeId: string;
  sourceId: string;
  updatedScaleBarIds: string[];
  preservedGeometry: {
    originMm: [number, number];
    widthMm: number;
    heightMm: number;
    rotationDeg: number;
    scale: number;
  };
  receiptSha256: string;
  imageSha256: string | null;
}

/**
 * Propagates a verified `FigSmithLinkedPanelV2` (post-bind or post-refresh) directly into
 * a `FigSmithDocV1`, updating provenance history, media digest/dimensions, calibration, and
 * bound `ScaleBarNode`(s) while preserving the `LinkedPanelNode`'s exact crop/framing geometry
 * (`originMm`, `widthMm`, `heightMm`, `rotationDeg`, `scale`).
 */
export function applyLinkedPanelUpdateToDoc(
  doc: FigSmithDocV1,
  panel: FigSmithLinkedPanelV2,
  options?: {
    targetNodeId?: string;
    modality?: Modality;
  },
): AppliedLinkedPanelDocUpdate {
  const validated = validateFigSmithLinkedPanelV2(panel);
  const { receiptSha256 } = verifyFigSmithReceiptIntegrity({
    verifiedReceiptJson: validated.verifiedReceiptJson,
    expectedSourceSha256: validated.sourceSha256,
    expectedQuantDagSha256: validated.quantDagSha256,
    expectedRecipeSha256: validated.recipeSha256,
  });

  const nodeId = options?.targetNodeId ?? validated.panelId;
  const existingNode = doc.nodes[nodeId];
  if (!existingNode || existingNode.type !== "linked_panel") {
    throw new OsiLiveError(
      "OSI_INVALID_ENVELOPE",
      `Target linked_panel node "${nodeId}" was not found in FigSmith document "${doc.documentId}".`,
    );
  }
  const linkedNode: LinkedPanelNode = existingNode;
  const sourceId = linkedNode.sourceId;
  const existingSource = doc.provenance[sourceId];
  const prevEvidence = existingSource?.history[existingSource.history.length - 1];

  let decodedBytes: Uint8Array | null = null;
  if (validated.imagePayload) {
    decodedBytes = validateFigSmithPanelImagePayloadV2(validated.imagePayload).decodedBytes;
  }

  const nextEvidence: Evidence = {
    sourceSha256: validated.sourceSha256,
    rawInputSha256s: [validated.quantDagSha256, receiptSha256],
    reproScriptSha256: validated.recipeSha256,
    appVersion: `pixelogy:${OSI_LIVE_V2_PROTOCOL}:rev${validated.revision}`,
    modality: options?.modality ?? prevEvidence?.modality ?? "fluorescence",
    audit: prevEvidence?.audit ?? null,
    media: {
      mime: validated.imagePayload
        ? mapImageMimeToDocMedia(validated.imagePayload.mimeType)
        : prevEvidence?.media.mime ?? "image/png",
      sha256: validated.imagePayload?.sha256 ?? prevEvidence?.media.sha256 ?? validated.recipeSha256,
      bytes: decodedBytes?.byteLength ?? prevEvidence?.media.bytes ?? 0,
      nativePx: validated.imagePayload
        ? [validated.imagePayload.widthPx, validated.imagePayload.heightPx]
        : prevEvidence?.media.nativePx ?? null,
      umPerPx: validated.scaleBarSpec.umPerPx,
      embeddedBarVerified: validated.scaleBarSpec.calibrationStatus !== "refused",
    },
  };

  const nextSource: Source = existingSource
    ? {
        ...existingSource,
        selector: {
          ...existingSource.selector,
          app: "pixelogy",
          file: validated.studyPath,
          kind: "panel",
          key: validated.panelId,
        },
        history: [...existingSource.history, nextEvidence],
      }
    : {
        selector: {
          app: "pixelogy",
          file: validated.studyPath,
          kind: "panel",
          key: validated.panelId,
        },
        render: {
          preset: doc.journalPreset,
          widthMm: linkedNode.widthMm,
          heightMm: linkedNode.heightMm,
          dpi: 300,
          format: nextEvidence.media.mime === "image/svg+xml" ? "svg" : "png",
        },
        history: [nextEvidence],
      };

  // Update bound scale bars without mutating the linked panel's crop/framing geometry.
  const nextNodes: FigSmithDocV1["nodes"] = { ...doc.nodes };
  const updatedScaleBarIds: string[] = [];
  for (const [id, node] of Object.entries(doc.nodes)) {
    if (node.type === "scale_bar" && node.panelId === nodeId) {
      const updatedBar: ScaleBarNode = {
        ...node,
        lengthUm: validated.scaleBarSpec.physicalLength,
        unit: mapScaleBarUnit(validated.scaleBarSpec.unit),
        corner: mapScaleBarCorner(validated.scaleBarSpec.position),
        ink: validated.scaleBarSpec.colorHex,
        visible: validated.scaleBarSpec.calibrationStatus !== "refused",
      };
      nextNodes[id] = updatedBar;
      updatedScaleBarIds.push(id);
    }
  }

  const nextDoc: FigSmithDocV1 = {
    ...doc,
    nodes: nextNodes,
    provenance: {
      ...doc.provenance,
      [sourceId]: nextSource,
    },
  };

  return {
    doc: nextDoc,
    nodeId,
    sourceId,
    updatedScaleBarIds,
    preservedGeometry: {
      originMm: [...linkedNode.originMm] as [number, number],
      widthMm: linkedNode.widthMm,
      heightMm: linkedNode.heightMm,
      rotationDeg: linkedNode.rotationDeg,
      scale: linkedNode.scale,
    },
    receiptSha256,
    imageSha256: validated.imagePayload?.sha256 ?? null,
  };
}
