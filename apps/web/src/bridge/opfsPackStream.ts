// Two-stage progressive pack streaming manager for FigSmith (Track C2):
// - Stage 1 (Cold Boot <1.5 s): Fetches lean `v4-search-index.json` + `packs-manifest.json`
//   and builds an in-memory inverted token index across 76,934+ icons
//   (`pack-core-hero.fspack` 56,934 icons + lazy `pack-editorial-v3.fspack` 20,000 CC0 icons)
//   in <80 ms without blocking startup on a 43 MB download.
// - Stage 2 (Lazy OPFS -> IndexedDB -> Network Streaming): Streams `.fspack` archives into
//   Worker OPFS keyed by exact SHA-256 (automatic cache invalidation when packs update),
//   tracks live per-pack hydration progress, supports on-demand `ensurePackHydrated(packId)`,
//   and degrades cleanly when OPFS / IndexedDB are unavailable (Safari Private / Node tests).

import type { License } from "../scene/types";

export const CORE_HERO_PACK_ID = "pack-core-hero";
export const EDITORIAL_V3_PACK_ID = "pack-editorial-v3";

export const DEFAULT_SEARCH_INDEX_PATH = "packs/v4-search-index.json";
export const DEFAULT_PACKS_MANIFEST_PATH = "packs/packs-manifest.json";

const ZERO_ATTRIBUTION_LICENSES = new Set<string>(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);
const SHA256_HEX_RE = /^[0-9a-f]{64}$/i;
const EDITORIAL_V3_ICON_RE = /^fs_ed_[a-z]+3_/i;
const IDB_DB_NAME = "figsmith-fspack-v4";
const IDB_STORE_NAME = "packs";

// ---------------- Stage 1: Lean Tuple Search Index Schema ----------------

/**
 * Compact tuple row inside `v4-search-index.json`:
 * `[id, title, categoryIdx, packIdx, licenseIdx, tags?, sourceKey?]`
 */
export type V4SearchItemTuple = readonly [
  id: string,
  title: string,
  categoryIdx: number,
  packIdx: number,
  licenseIdx: number,
  tags?: string | readonly string[],
  sourceKey?: string,
];

export type V4SearchIndexPayload = {
  version: number | string;
  totalIcons: number;
  packs: readonly string[];
  categories: readonly string[];
  licenses: readonly string[];
  items: readonly V4SearchItemTuple[];
};

export type PackManifestEntry = {
  id: string;
  file: string;
  url?: string;
  sha256: string;
  bytes: number;
  iconCount: number;
  priority?: "eager" | "lazy" | "ondemand";
  zeroAttributionOnly?: boolean;
};

export type PacksManifestPayload = {
  version: number | string;
  totalIcons: number;
  generatedAt?: string;
  packs: readonly PackManifestEntry[];
};

export type V4IndexedIcon = {
  id: string;
  title: string;
  packId: string;
  category: string;
  license: License | string;
  zeroAttributionEligible: boolean;
  tags: readonly string[];
  sourceKey: string;
  normalizedTitle: string;
};

export type V4SearchOptions = {
  limit?: number;
  packId?: string;
  category?: string;
  zeroOnly?: boolean;
};

export type V4SearchHit = {
  icon: V4IndexedIcon;
  score: number;
};

export type V4SearchResult = {
  items: V4SearchHit[];
  total: number;
  elapsedMs: number;
};

// ---------------- Stage 2: Per-Pack Hydration & Storage Types ----------------

export type PackHydrationStatus = "idle" | "streaming" | "cached" | "error";
export type PackCacheTier = "opfs" | "indexeddb" | "memory" | "none";

export type PackHydrationState = {
  packId: string;
  file: string;
  status: PackHydrationStatus;
  bytesLoaded: number;
  bytesTotal: number;
  progress: number;
  sha256: string | null;
  verifiedSha256: string | null;
  cacheTier: PackCacheTier;
  iconCount: number;
  error: string | null;
  updatedAt: number;
};

export type PackHydrationResult = {
  packId: string;
  bytes: Uint8Array;
  sha256: string;
  cacheTier: PackCacheTier;
  fromCache: boolean;
};

export type Stage1BootResult = {
  version: number | string;
  totalIcons: number;
  indexedIcons: number;
  packs: readonly PackManifestEntry[];
  indexBuildMs: number;
  bootMs: number;
};

export type PackStreamSnapshot = {
  stage1Ready: boolean;
  totalIcons: number;
  indexedIcons: number;
  indexBuildMs: number;
  packs: Record<string, PackHydrationState>;
};

// ---------------- Injectable Storage & Network Adapters ----------------

/** Minimal OPFS sync handle interface (Dedicated Worker `createSyncAccessHandle`). */
export interface OpfsSyncHandleLike {
  getSize(): number;
  read(buffer: ArrayBufferView, options?: { at?: number }): number;
  write(buffer: ArrayBufferView, options?: { at?: number }): number;
  truncate(newSize: number): void;
  flush(): void;
  close(): void;
}

/** Minimal OPFS writable stream interface (main-thread async fallback). */
export interface OpfsWritableLike {
  write(data: Uint8Array | ArrayBuffer): Promise<void>;
  close(): Promise<void>;
}

export interface OpfsFileHandleLike {
  createSyncAccessHandle?: () => Promise<OpfsSyncHandleLike>;
  createWritable?: () => Promise<OpfsWritableLike>;
  getFile?: () => Promise<{ arrayBuffer(): Promise<ArrayBuffer>; size: number }>;
}

export interface OpfsDirectoryLike {
  getFileHandle(name: string, options?: { create?: boolean }): Promise<OpfsFileHandleLike>;
  removeEntry?(name: string): Promise<void>;
  keys?(): AsyncIterable<string>;
}

export interface KeyValueBinaryStore {
  get(key: string): Promise<Uint8Array | null>;
  put(key: string, bytes: Uint8Array): Promise<void>;
  deleteByPrefix?(prefix: string, keepKey: string): Promise<void>;
}

export type FetchLike = (input: string, init?: RequestInit) => Promise<Response>;

export type OpfsPackStreamOptions = {
  baseUrl?: string;
  fetchImpl?: FetchLike;
  /** Override OPFS root directory (defaults to `navigator.storage.getDirectory`). Pass `null` to disable OPFS. */
  getOpfsRoot?: (() => Promise<OpfsDirectoryLike | null>) | null;
  /** Override IndexedDB binary store (defaults to browser `indexedDB`). Pass `null` to disable IndexedDB. */
  idbStore?: KeyValueBinaryStore | null;
  /** Verify downloaded/cached bytes match manifest `sha256` (default: `true`). */
  verifySha256?: boolean;
  /** Optional callback invoked whenever a pack's verified bytes are hydrated (e.g. `WasmSession.load_pack`). */
  onPackHydrated?: (res: PackHydrationResult, entry: PackManifestEntry) => Promise<void> | void;
};

// ---------------- Fast Tokenization & SHA-256 Utilities ----------------

const nowMs = (): number =>
  typeof performance !== "undefined" && typeof performance.now === "function"
    ? performance.now()
    : Date.now();

/**
 * Fast ASCII-first tokenizer: lowercases and splits on whitespace / punctuation / separators.
 * Keeps alphanumerics (e.g. `cd8`, `cas9`, `96`, `well`, `igg`, `mrna`).
 */
export function tokenizeText(raw: string): string[] {
  const len = raw.length;
  if (len === 0) return [];
  const lower = raw.toLowerCase();
  const out: string[] = [];
  let start = -1;
  for (let i = 0; i < len; i++) {
    const c = lower.charCodeAt(i);
    const isAlnum =
      (c >= 97 && c <= 122) || // a-z
      (c >= 48 && c <= 57) || // 0-9
      c > 127; // non-ASCII letters (Greek/micro/etc.)
    if (isAlnum) {
      if (start === -1) start = i;
    } else if (start !== -1) {
      out.push(lower.slice(start, i));
      start = -1;
    }
  }
  if (start !== -1) out.push(lower.slice(start));
  return out;
}

export async function computeSha256Hex(bytes: Uint8Array): Promise<string> {
  if (typeof globalThis.crypto?.subtle?.digest === "function") {
    const buf =
      bytes.byteOffset === 0 && bytes.byteLength === bytes.buffer.byteLength
        ? (bytes.buffer as ArrayBuffer)
        : bytes.slice().buffer;
    const digest = await globalThis.crypto.subtle.digest("SHA-256", buf);
    const view = new Uint8Array(digest);
    let hex = "";
    for (let i = 0; i < view.length; i++) {
      hex += view[i].toString(16).padStart(2, "0");
    }
    return hex;
  }
  throw new Error("WebCrypto subtle.digest(SHA-256) is unavailable in this environment");
}

function safePackKeySegment(packId: string): string {
  return packId.replace(/[^a-zA-Z0-9._-]/g, "_");
}

export function opfsFilenameForPack(packId: string, sha256: string): string {
  return `fspack-${safePackKeySegment(packId)}-${sha256.toLowerCase()}.fspack`;
}

function opfsPrefixForPack(packId: string): string {
  return `fspack-${safePackKeySegment(packId)}-`;
}

function inferSourceKey(iconId: string, packId: string): string {
  if (packId === EDITORIAL_V3_PACK_ID || iconId.startsWith("fs_ed_")) return "figsmith_editorial";
  if (iconId.startsWith("niaid_")) return "niaid_bioart";
  if (iconId.startsWith("bioicons_servier_")) return "bioicons_servier";
  if (iconId.startsWith("fs_studio_") || iconId.startsWith("figsmith_")) return "figsmith_studio";
  return packId;
}

function normalizeBaseUrl(baseUrl: string): string {
  if (!baseUrl) return "./";
  return baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
}

function resolvePackUrl(baseUrl: string, entry: PackManifestEntry): string {
  const raw = entry.url?.trim();
  if (!raw) return `${baseUrl}packs/${entry.file}`;
  if (/^(?:https?:|data:|blob:|\/)/i.test(raw)) return raw;
  return `${baseUrl}${raw.replace(/^\.?\//, "")}`;
}

// ---------------- Stage 1: Instant Client-Side Inverted Token Index ----------------

export class InvertedIconSearchIndex {
  readonly version: number | string;
  readonly totalIcons: number;
  readonly packs: readonly string[];
  readonly categories: readonly string[];
  readonly licenses: readonly string[];
  readonly buildMs: number;

  private readonly records: V4IndexedIcon[];
  private readonly indexById = new Map<string, number>();
  private readonly postings = new Map<string, number[]>();
  /** 2-character prefix buckets -> unique vocabulary tokens for sub-millisecond prefix matching. */
  private readonly prefixBuckets = new Map<string, string[]>();

  private constructor(
    payload: V4SearchIndexPayload,
    records: V4IndexedIcon[],
    indexById: Map<string, number>,
    postings: Map<string, number[]>,
    prefixBuckets: Map<string, string[]>,
    buildMs: number,
  ) {
    this.version = payload.version;
    this.totalIcons = Math.max(payload.totalIcons, records.length);
    this.packs = payload.packs;
    this.categories = payload.categories;
    this.licenses = payload.licenses;
    this.records = records;
    this.indexById = indexById;
    this.postings = postings;
    this.prefixBuckets = prefixBuckets;
    this.buildMs = buildMs;
  }

  /**
   * Parse lean `v4-search-index.json` tuple payload and construct an inverted token index.
   * Designed for 76,934+ icons in <80 ms with zero regex compilation in the inner loop.
   */
  static fromPayload(payload: V4SearchIndexPayload): InvertedIconSearchIndex {
    if (!payload || !Array.isArray(payload.items) || !Array.isArray(payload.packs)) {
      throw new Error("Invalid v4-search-index payload: expected { version, totalIcons, packs, categories, licenses, items }");
    }

    const t0 = nowMs();
    const { packs, categories, licenses, items } = payload;
    const count = items.length;
    const records: V4IndexedIcon[] = new Array(count);
    const indexById = new Map<string, number>();
    const postings = new Map<string, number[]>();

    // Because `recIdx` increases strictly monotonically (0..count-1), checking
    // `list[list.length - 1] === recIdx` deduplicates postings per record in O(1)
    // with zero extra Map allocations.
    const indexStringTokens = (raw: string, recIdx: number) => {
      const len = raw.length;
      if (len === 0) return;
      const lower = raw.toLowerCase();
      let start = -1;
      for (let i = 0; i <= len; i++) {
        const c = i < len ? lower.charCodeAt(i) : 0;
        const isAlnum =
          i < len &&
          ((c >= 97 && c <= 122) || // a-z
            (c >= 48 && c <= 57) || // 0-9
            c > 127);
        if (isAlnum) {
          if (start === -1) start = i;
        } else if (start !== -1) {
          const tok = lower.slice(start, i);
          start = -1;
          const list = postings.get(tok);
          if (list === undefined) {
            postings.set(tok, [recIdx]);
          } else if (list[list.length - 1] !== recIdx) {
            list.push(recIdx);
          }
        }
      }
    };

    for (let i = 0; i < count; i++) {
      const row = items[i];
      const id = row[0];
      const title = row[1];
      const category = categories[row[2]] ?? "all";
      const packId = packs[row[3]] ?? CORE_HERO_PACK_ID;
      const license = licenses[row[4]] ?? "CC0-1.0";
      const rawTags = row[5];
      const tags: string[] =
        typeof rawTags === "string"
          ? rawTags.length > 0
            ? rawTags.split(" ")
            : []
          : Array.isArray(rawTags)
            ? [...rawTags]
            : [];
      const sourceKey = row[6] ?? inferSourceKey(id, packId);
      const normalizedTitle = title.toLowerCase();

      const rec: V4IndexedIcon = {
        id,
        title,
        packId,
        category,
        license,
        zeroAttributionEligible: ZERO_ATTRIBUTION_LICENSES.has(license),
        tags,
        sourceKey,
        normalizedTitle,
      };
      records[i] = rec;
      indexById.set(id, i);

      indexStringTokens(title, i);
      if (category && category !== "all") indexStringTokens(category, i);
      if (typeof rawTags === "string") {
        if (rawTags.length > 0) indexStringTokens(rawTags, i);
      } else {
        for (let j = 0; j < tags.length; j++) indexStringTokens(tags[j], i);
      }
      indexStringTokens(id, i);
    }

    // Build 2-char prefix buckets for instant prefix expansion
    const prefixBuckets = new Map<string, string[]>();
    for (const tok of postings.keys()) {
      const key = tok.length >= 2 ? tok.slice(0, 2) : tok;
      const bucket = prefixBuckets.get(key);
      if (bucket === undefined) {
        prefixBuckets.set(key, [tok]);
      } else {
        bucket.push(tok);
      }
    }

    const buildMs = Math.round((nowMs() - t0) * 100) / 100;
    return new InvertedIconSearchIndex(payload, records, indexById, postings, prefixBuckets, buildMs);
  }

  get size(): number {
    return this.records.length;
  }

  get vocabularySize(): number {
    return this.postings.size;
  }

  getById(iconId: string): V4IndexedIcon | undefined {
    const idx = this.indexById.get(iconId);
    return idx === undefined ? undefined : this.records[idx];
  }

  packIdForIcon(iconId: string): string | undefined {
    return this.getById(iconId)?.packId;
  }

  countByPack(): Record<string, number> {
    const counts: Record<string, number> = {};
    for (let i = 0; i < this.records.length; i++) {
      const p = this.records[i].packId;
      counts[p] = (counts[p] ?? 0) + 1;
    }
    return counts;
  }

  search(query: string, opts: V4SearchOptions = {}): V4SearchResult {
    const t0 = nowMs();
    const limit = opts.limit ?? 60;
    const filterPack = opts.packId && opts.packId !== "all" ? opts.packId : null;
    const filterCat = opts.category && opts.category !== "all" ? opts.category : null;
    const zeroOnly = Boolean(opts.zeroOnly);

    const passesFilters = (rec: V4IndexedIcon): boolean => {
      if (filterPack !== null && rec.packId !== filterPack) return false;
      if (filterCat !== null && rec.category !== filterCat) return false;
      if (zeroOnly && !rec.zeroAttributionEligible) return false;
      return true;
    };

    const trimmed = query.trim();
    const queryTokens = tokenizeText(trimmed);

    // Empty query: fast linear scan up to limit + total count
    if (queryTokens.length === 0) {
      const items: V4SearchHit[] = [];
      let total = 0;
      for (let i = 0; i < this.records.length; i++) {
        const rec = this.records[i];
        if (!passesFilters(rec)) continue;
        total++;
        if (items.length < limit) items.push({ icon: rec, score: 0 });
      }
      return { items, total, elapsedMs: Math.round((nowMs() - t0) * 100) / 100 };
    }

    // Score candidate record indices using AND semantics across query tokens
    let scores: Map<number, number> | null = null;

    for (let qi = 0; qi < queryTokens.length; qi++) {
      const qt = queryTokens[qi];
      const tokenHits = new Map<number, number>();

      const exactList = this.postings.get(qt);
      if (exactList) {
        for (let i = 0; i < exactList.length; i++) {
          tokenHits.set(exactList[i], 12);
        }
      }

      // Prefix matches for tokens >= 2 chars
      if (qt.length >= 2) {
        const bucket = this.prefixBuckets.get(qt.slice(0, 2));
        if (bucket) {
          for (let bi = 0; bi < bucket.length; bi++) {
            const candidateTok = bucket[bi];
            if (candidateTok === qt || !candidateTok.startsWith(qt)) continue;
            const list = this.postings.get(candidateTok);
            if (!list) continue;
            // Shorter suffix extension gets slightly higher score
            const bonus = 5 + Math.min(3, Math.round((qt.length / candidateTok.length) * 3));
            for (let li = 0; li < list.length; li++) {
              const idx = list[li];
              const prev = tokenHits.get(idx);
              if (prev === undefined || bonus > prev) tokenHits.set(idx, bonus);
            }
          }
        }
      }

      if (tokenHits.size === 0) {
        return { items: [], total: 0, elapsedMs: Math.round((nowMs() - t0) * 100) / 100 };
      }

      if (scores === null) {
        scores = tokenHits;
      } else {
        const nextScores = new Map<number, number>();
        // Iterate over the smaller map for speed
        if (scores.size <= tokenHits.size) {
          for (const [idx, s] of scores) {
            const add = tokenHits.get(idx);
            if (add !== undefined) nextScores.set(idx, s + add);
          }
        } else {
          for (const [idx, add] of tokenHits) {
            const s = scores.get(idx);
            if (s !== undefined) nextScores.set(idx, s + add);
          }
        }
        scores = nextScores;
        if (scores.size === 0) {
          return { items: [], total: 0, elapsedMs: Math.round((nowMs() - t0) * 100) / 100 };
        }
      }
    }

    const qLower = trimmed.toLowerCase();
    const matched: V4SearchHit[] = [];

    if (scores) {
      for (const [idx, baseScore] of scores) {
        const rec = this.records[idx];
        if (!passesFilters(rec)) continue;
        let score = baseScore;
        if (rec.id === trimmed) score += 100;
        else if (rec.normalizedTitle === qLower) score += 40;
        else if (rec.normalizedTitle.startsWith(qLower)) score += 18;
        else if (rec.normalizedTitle.includes(qLower)) score += 8;
        matched.push({ icon: rec, score });
      }
    }

    matched.sort((a, b) =>
      b.score !== a.score
        ? b.score - a.score
        : a.icon.id < b.icon.id
          ? -1
          : a.icon.id > b.icon.id
            ? 1
            : 0,
    );

    return {
      items: matched.slice(0, limit),
      total: matched.length,
      elapsedMs: Math.round((nowMs() - t0) * 100) / 100,
    };
  }
}

// ---------------- Default Browser OPFS & IndexedDB Adapters ----------------

async function defaultGetOpfsRoot(): Promise<OpfsDirectoryLike | null> {
  try {
    const storage = (globalThis.navigator as { storage?: { getDirectory?: () => Promise<OpfsDirectoryLike> } } | undefined)
      ?.storage;
    if (typeof storage?.getDirectory !== "function") return null;
    return await storage.getDirectory();
  } catch {
    // Safari Private Browsing / insecure context / Node test env
    return null;
  }
}

function createBrowserIndexedDbStore(): KeyValueBinaryStore | null {
  if (typeof globalThis.indexedDB === "undefined") return null;

  const openDb = (): Promise<IDBDatabase | null> =>
    new Promise((resolve) => {
      try {
        const req = globalThis.indexedDB.open(IDB_DB_NAME, 1);
        req.onupgradeneeded = () => {
          if (!req.result.objectStoreNames.contains(IDB_STORE_NAME)) {
            req.result.createObjectStore(IDB_STORE_NAME);
          }
        };
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => resolve(null);
      } catch {
        resolve(null);
      }
    });

  return {
    async get(key: string): Promise<Uint8Array | null> {
      const db = await openDb();
      if (!db) return null;
      return new Promise((resolve) => {
        try {
          const tx = db.transaction(IDB_STORE_NAME, "readonly");
          const req = tx.objectStore(IDB_STORE_NAME).get(key);
          req.onsuccess = () => {
            const val = req.result;
            if (val instanceof Uint8Array) resolve(val);
            else if (val instanceof ArrayBuffer) resolve(new Uint8Array(val));
            else resolve(null);
          };
          req.onerror = () => resolve(null);
        } catch {
          resolve(null);
        }
      });
    },
    async put(key: string, bytes: Uint8Array): Promise<void> {
      const db = await openDb();
      if (!db) return;
      await new Promise<void>((resolve) => {
        try {
          const tx = db.transaction(IDB_STORE_NAME, "readwrite");
          const ab = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
          tx.objectStore(IDB_STORE_NAME).put(ab, key);
          tx.oncomplete = () => resolve();
          tx.onerror = () => resolve();
        } catch {
          resolve();
        }
      });
    },
    async deleteByPrefix(prefix: string, keepKey: string): Promise<void> {
      const db = await openDb();
      if (!db) return;
      await new Promise<void>((resolve) => {
        try {
          const tx = db.transaction(IDB_STORE_NAME, "readwrite");
          const store = tx.objectStore(IDB_STORE_NAME);
          const req = store.getAllKeys();
          req.onsuccess = () => {
            const keys = req.result;
            for (const k of keys) {
              if (typeof k === "string" && k.startsWith(prefix) && k !== keepKey) {
                store.delete(k);
              }
            }
          };
          tx.oncomplete = () => resolve();
          tx.onerror = () => resolve();
        } catch {
          resolve();
        }
      });
    },
  };
}

// ---------------- Stage 2: OPFS / IDB / Streaming Manager ----------------

export class OpfsPackStreamManager {
  private baseUrl: string;
  private readonly fetchImpl: FetchLike;
  private readonly getOpfsRoot: () => Promise<OpfsDirectoryLike | null>;
  private readonly idbStore: KeyValueBinaryStore | null;
  private readonly verifySha256: boolean;
  private readonly onPackHydrated?: (res: PackHydrationResult, entry: PackManifestEntry) => Promise<void> | void;

  private searchIndex: InvertedIconSearchIndex | null = null;
  private manifestPayload: PacksManifestPayload | null = null;
  private manifestTotalIcons = 0;
  private manifestEntries = new Map<string, PackManifestEntry>();
  private packStates = new Map<string, PackHydrationState>();
  private memoryCache = new Map<string, { sha256: string; bytes: Uint8Array }>();
  private inFlight = new Map<string, Promise<PackHydrationResult>>();
  private listeners = new Set<() => void>();
  private snapshot: PackStreamSnapshot = {
    stage1Ready: false,
    totalIcons: 0,
    indexedIcons: 0,
    indexBuildMs: 0,
    packs: {},
  };

  constructor(options: OpfsPackStreamOptions = {}) {
    this.baseUrl = normalizeBaseUrl(options.baseUrl ?? "./");
    this.fetchImpl = options.fetchImpl ?? ((url, init) => globalThis.fetch(url, init));
    this.getOpfsRoot = options.getOpfsRoot === null ? async () => null : (options.getOpfsRoot ?? defaultGetOpfsRoot);
    this.idbStore = options.idbStore === undefined ? createBrowserIndexedDbStore() : options.idbStore;
    this.verifySha256 = options.verifySha256 ?? true;
    this.onPackHydrated = options.onPackHydrated;
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  getSnapshot = (): PackStreamSnapshot => this.snapshot;

  private emit(): void {
    const packsObj: Record<string, PackHydrationState> = {};
    for (const [k, v] of this.packStates) {
      packsObj[k] = { ...v };
    }
    const stage1Ready = this.searchIndex !== null || this.manifestEntries.size > 0;
    const totalIcons = this.searchIndex
      ? Math.max(this.searchIndex.totalIcons, this.manifestTotalIcons)
      : this.manifestTotalIcons;
    const indexedIcons = this.searchIndex ? this.searchIndex.size : this.manifestTotalIcons;
    this.snapshot = {
      stage1Ready,
      totalIcons,
      indexedIcons,
      indexBuildMs: this.searchIndex?.buildMs ?? 0,
      packs: packsObj,
    };
    for (const fn of this.listeners) {
      try {
        fn();
      } catch {
        // Isolate subscriber errors
      }
    }
  }

  private updatePackState(packId: string, patch: Partial<PackHydrationState>): PackHydrationState {
    const prev = this.packStates.get(packId) ?? {
      packId,
      file: `${packId}.fspack`,
      status: "idle" as PackHydrationStatus,
      bytesLoaded: 0,
      bytesTotal: 0,
      progress: 0,
      sha256: null,
      verifiedSha256: null,
      cacheTier: "none" as PackCacheTier,
      iconCount: 0,
      error: null,
      updatedAt: Date.now(),
    };
    const bytesLoaded = patch.bytesLoaded ?? prev.bytesLoaded;
    const bytesTotal = patch.bytesTotal ?? prev.bytesTotal;
    const progress =
      patch.progress !== undefined
        ? patch.progress
        : bytesTotal > 0
          ? Math.min(1, bytesLoaded / bytesTotal)
          : patch.status === "cached"
            ? 1
            : 0;
    const next: PackHydrationState = {
      ...prev,
      ...patch,
      bytesLoaded,
      bytesTotal,
      progress,
      updatedAt: Date.now(),
    };
    this.packStates.set(packId, next);
    this.emit();
    return next;
  }

  getIndex(): InvertedIconSearchIndex | null {
    return this.searchIndex;
  }

  getManifestPayload(): PacksManifestPayload | null {
    return this.manifestPayload;
  }

  getManifestEntry(packId: string): PackManifestEntry | undefined {
    return this.manifestEntries.get(packId);
  }

  getPackState(packId: string): PackHydrationState | undefined {
    const s = this.packStates.get(packId);
    return s ? { ...s } : undefined;
  }

  listPackStates(): PackHydrationState[] {
    return [...this.packStates.values()].map((s) => ({ ...s }));
  }

  /**
   * Load only `packs-manifest.json` (used by the Dedicated WASM Worker so it never
   * double-fetches `v4-search-index.json` or allocates a redundant inverted search index).
   */
  loadManifestPayload(manifestPayload: PacksManifestPayload): PacksManifestPayload {
    this.manifestPayload = manifestPayload;
    this.manifestTotalIcons = Math.max(
      manifestPayload.totalIcons ?? 0,
      manifestPayload.packs.reduce((acc, p) => acc + (p.iconCount ?? 0), 0),
    );
    this.manifestEntries.clear();
    for (const entry of manifestPayload.packs) {
      this.manifestEntries.set(entry.id, entry);
      const existing = this.packStates.get(entry.id);
      const hashChanged = existing?.verifiedSha256 && existing.verifiedSha256 !== entry.sha256.toLowerCase();
      if (hashChanged) {
        this.memoryCache.delete(entry.id);
      }
      this.packStates.set(entry.id, {
        packId: entry.id,
        file: entry.file,
        status: existing && !hashChanged ? existing.status : "idle",
        bytesLoaded: existing && !hashChanged ? existing.bytesLoaded : 0,
        bytesTotal: entry.bytes,
        progress: existing && !hashChanged ? existing.progress : 0,
        sha256: entry.sha256.toLowerCase(),
        verifiedSha256: existing && !hashChanged ? existing.verifiedSha256 : null,
        cacheTier: existing && !hashChanged ? existing.cacheTier : "none",
        iconCount: entry.iconCount,
        error: null,
        updatedAt: Date.now(),
      });
    }
    this.emit();
    return manifestPayload;
  }

  /**
   * Fetch and load ONLY `packs-manifest.json` (~1 KB) without fetching `v4-search-index.json`.
   */
  async bootManifestOnly(
    baseUrl?: string,
    packsManifestPath = DEFAULT_PACKS_MANIFEST_PATH,
  ): Promise<PacksManifestPayload> {
    if (baseUrl !== undefined) {
      this.baseUrl = normalizeBaseUrl(baseUrl);
    }
    const manifestUrl = `${this.baseUrl}${packsManifestPath}`;
    const manifestResp = await this.fetchImpl(manifestUrl);
    if (!manifestResp.ok) {
      throw new Error(`Failed to fetch Stage 1 packs manifest (${manifestUrl}): HTTP ${manifestResp.status}`);
    }
    const manifestPayload = (await manifestResp.json()) as PacksManifestPayload;
    return this.loadManifestPayload(manifestPayload);
  }

  /**
   * Load Stage 1 directly from pre-parsed payloads (useful for SSR, worker handoff, or unit tests).
   */
  loadStage1Payloads(searchPayload: V4SearchIndexPayload, manifestPayload: PacksManifestPayload): Stage1BootResult {
    const t0 = nowMs();
    const index = InvertedIconSearchIndex.fromPayload(searchPayload);
    this.searchIndex = index;
    this.loadManifestPayload(manifestPayload);

    return {
      version: searchPayload.version,
      totalIcons: Math.max(index.totalIcons, manifestPayload.totalIcons),
      indexedIcons: index.size,
      packs: manifestPayload.packs,
      indexBuildMs: index.buildMs,
      bootMs: Math.round((nowMs() - t0) * 100) / 100,
    };
  }

  /**
   * Stage 1 Cold Boot (<1.5 s): fetches lean `v4-search-index.json` + `packs-manifest.json`
   * in parallel with zero 43 MB `.fspack` download blocking startup.
   */
  async bootStage1(
    baseUrl?: string,
    paths?: { searchIndexPath?: string; packsManifestPath?: string },
  ): Promise<Stage1BootResult> {
    if (baseUrl !== undefined) {
      this.baseUrl = normalizeBaseUrl(baseUrl);
    }
    const t0 = nowMs();
    const searchUrl = `${this.baseUrl}${paths?.searchIndexPath ?? DEFAULT_SEARCH_INDEX_PATH}`;
    const manifestUrl = `${this.baseUrl}${paths?.packsManifestPath ?? DEFAULT_PACKS_MANIFEST_PATH}`;

    const [searchResp, manifestResp] = await Promise.all([
      this.fetchImpl(searchUrl),
      this.fetchImpl(manifestUrl),
    ]);
    if (!searchResp.ok) {
      throw new Error(`Failed to fetch Stage 1 search index (${searchUrl}): HTTP ${searchResp.status}`);
    }
    if (!manifestResp.ok) {
      throw new Error(`Failed to fetch Stage 1 packs manifest (${manifestUrl}): HTTP ${manifestResp.status}`);
    }

    const [searchPayload, manifestPayload] = (await Promise.all([
      searchResp.json(),
      manifestResp.json(),
    ])) as [V4SearchIndexPayload, PacksManifestPayload];

    const res = this.loadStage1Payloads(searchPayload, manifestPayload);
    return {
      ...res,
      bootMs: Math.round((nowMs() - t0) * 100) / 100,
    };
  }

  /** Instant client-side search across all Stage 1 indexed packs (core-hero + editorial-v3). */
  search(query: string, opts?: V4SearchOptions): V4SearchResult {
    if (!this.searchIndex) {
      return { items: [], total: 0, elapsedMs: 0 };
    }
    return this.searchIndex.search(query, opts);
  }

  /**
   * Stage 2: Ensure a `.fspack` archive (`pack-core-hero` or `pack-editorial-v3`) is hydrated.
   * Lookup order:
   * 1. Verified in-memory hit matching exact `sha256`
   * 2. Worker OPFS file keyed by exact `sha256` (automatic cache invalidation when packs update)
   * 3. IndexedDB fallback keyed by `${packId}:${sha256}`
   * 4. Streaming network fetch with live `bytesLoaded / bytesTotal` progress -> verify SHA-256 -> cache
   */
  async ensurePackHydrated(packId: string): Promise<PackHydrationResult> {
    const entry = this.manifestEntries.get(packId);
    if (!entry) {
      const errMsg = `Unknown packId "${packId}" (Stage 1 manifest not loaded or pack absent)`;
      this.updatePackState(packId, { status: "error", error: errMsg });
      throw new Error(errMsg);
    }

    const expectedSha = entry.sha256.toLowerCase();

    // 1. In-memory verified cache hit
    const memHit = this.memoryCache.get(packId);
    if (memHit && memHit.sha256 === expectedSha) {
      this.updatePackState(packId, {
        status: "cached",
        bytesLoaded: memHit.bytes.byteLength,
        bytesTotal: entry.bytes || memHit.bytes.byteLength,
        progress: 1,
        verifiedSha256: expectedSha,
        error: null,
      });
      return {
        packId,
        bytes: memHit.bytes,
        sha256: expectedSha,
        cacheTier: this.packStates.get(packId)?.cacheTier ?? "memory",
        fromCache: true,
      };
    }

    // Deduplicate concurrent hydration calls for the same packId
    const existing = this.inFlight.get(packId);
    if (existing) return existing;

    const promise = this.hydratePackInternal(entry, expectedSha).finally(() => {
      this.inFlight.delete(packId);
    });
    this.inFlight.set(packId, promise);
    return promise;
  }

  /** On-demand helper: resolves an icon's owning pack (e.g. `pack-editorial-v3`) and hydrates it. */
  async ensurePackHydratedForIcon(iconId: string): Promise<PackHydrationResult> {
    const packId =
      this.searchIndex !== null
        ? this.searchIndex.packIdForIcon(iconId)
        : this.manifestEntries.size > 0
          ? EDITORIAL_V3_ICON_RE.test(iconId)
            ? EDITORIAL_V3_PACK_ID
            : CORE_HERO_PACK_ID
          : undefined;
    if (!packId || !this.manifestEntries.has(packId)) {
      throw new Error(`Icon "${iconId}" not found in Stage 1 search index`);
    }
    return this.ensurePackHydrated(packId);
  }

  private async hydratePackInternal(entry: PackManifestEntry, expectedSha: string): Promise<PackHydrationResult> {
    const packId = entry.id;
    const expectedBytes = entry.bytes;
    const shouldVerifyHash = this.verifySha256 && SHA256_HEX_RE.test(expectedSha);

    try {
      // 2. Try OPFS cache keyed by exact sha256
      const opfsRoot = await this.getOpfsRoot();
      if (opfsRoot) {
        const cachedOpfs = await this.readFromOpfs(opfsRoot, packId, expectedSha, expectedBytes, shouldVerifyHash);
        if (cachedOpfs) {
          this.memoryCache.set(packId, { sha256: expectedSha, bytes: cachedOpfs });
          this.updatePackState(packId, {
            status: "cached",
            bytesLoaded: cachedOpfs.byteLength,
            bytesTotal: expectedBytes || cachedOpfs.byteLength,
            progress: 1,
            sha256: expectedSha,
            verifiedSha256: expectedSha,
            cacheTier: "opfs",
            error: null,
          });
          const result: PackHydrationResult = {
            packId,
            bytes: cachedOpfs,
            sha256: expectedSha,
            cacheTier: "opfs",
            fromCache: true,
          };
          if (this.onPackHydrated) await this.onPackHydrated(result, entry);
          return result;
        }
      }

      // 3. Try IndexedDB fallback keyed by `${packId}:${sha256}`
      const idbKey = `${packId}:${expectedSha}`;
      if (this.idbStore) {
        try {
          const cachedIdb = await this.idbStore.get(idbKey);
          if (cachedIdb && cachedIdb.byteLength > 0 && (expectedBytes <= 0 || cachedIdb.byteLength === expectedBytes)) {
            const hashOk = !shouldVerifyHash || (await computeSha256Hex(cachedIdb)) === expectedSha;
            if (hashOk) {
              this.memoryCache.set(packId, { sha256: expectedSha, bytes: cachedIdb });
              this.updatePackState(packId, {
                status: "cached",
                bytesLoaded: cachedIdb.byteLength,
                bytesTotal: expectedBytes || cachedIdb.byteLength,
                progress: 1,
                sha256: expectedSha,
                verifiedSha256: expectedSha,
                cacheTier: "indexeddb",
                error: null,
              });
              const result: PackHydrationResult = {
                packId,
                bytes: cachedIdb,
                sha256: expectedSha,
                cacheTier: "indexeddb",
                fromCache: true,
              };
              if (this.onPackHydrated) await this.onPackHydrated(result, entry);
              return result;
            }
          }
        } catch {
          // IndexedDB read error -> proceed to network stream
        }
      }

      // 4. Stream from network with live byte progress
      const packUrl = resolvePackUrl(this.baseUrl, entry);
      this.updatePackState(packId, {
        status: "streaming",
        bytesLoaded: 0,
        bytesTotal: expectedBytes,
        progress: 0,
        error: null,
      });

      const bytes = await this.streamPackFromNetwork(packId, packUrl, expectedBytes);

      const actualSha = await computeSha256Hex(bytes);
      if (shouldVerifyHash && actualSha !== expectedSha) {
        throw new Error(
          `SHA-256 mismatch for ${packId}: expected ${expectedSha.slice(0, 12)}…, got ${actualSha.slice(0, 12)}…`,
        );
      }

      // Persist to OPFS -> IndexedDB -> memory fallback
      let cacheTier: PackCacheTier = "memory";
      if (opfsRoot) {
        const wroteOpfs = await this.writeToOpfs(opfsRoot, packId, actualSha, bytes);
        if (wroteOpfs) {
          cacheTier = "opfs";
          await this.pruneStaleOpfsEntries(opfsRoot, packId, opfsFilenameForPack(packId, actualSha));
        }
      }
      if (cacheTier === "memory" && this.idbStore) {
        try {
          const finalIdbKey = `${packId}:${actualSha}`;
          await this.idbStore.put(finalIdbKey, bytes);
          await this.idbStore.deleteByPrefix?.(`${packId}:`, finalIdbKey);
          cacheTier = "indexeddb";
        } catch {
          // Quota or private mode -> keep memory tier
        }
      }

      this.memoryCache.set(packId, { sha256: actualSha, bytes });
      this.updatePackState(packId, {
        status: "cached",
        bytesLoaded: bytes.byteLength,
        bytesTotal: bytes.byteLength,
        progress: 1,
        sha256: expectedSha || actualSha,
        verifiedSha256: actualSha,
        cacheTier,
        error: null,
      });

      const result: PackHydrationResult = {
        packId,
        bytes,
        sha256: actualSha,
        cacheTier,
        fromCache: false,
      };
      if (this.onPackHydrated) await this.onPackHydrated(result, entry);
      return result;
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      this.updatePackState(packId, { status: "error", error: msg });
      throw err;
    }
  }

  private async streamPackFromNetwork(packId: string, url: string, expectedBytes: number): Promise<Uint8Array> {
    const resp = await this.fetchImpl(url);
    if (!resp.ok) {
      throw new Error(`Failed to stream pack ${packId} (${url}): HTTP ${resp.status}`);
    }

    const headerLen = Number(resp.headers?.get?.("content-length"));
    const total = Number.isFinite(headerLen) && headerLen > 0 ? headerLen : expectedBytes;

    if (resp.body && typeof resp.body.getReader === "function") {
      const reader = resp.body.getReader();
      const chunks: Uint8Array[] = [];
      let loaded = 0;

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value && value.byteLength > 0) {
          chunks.push(value);
          loaded += value.byteLength;
          this.updatePackState(packId, {
            status: "streaming",
            bytesLoaded: loaded,
            bytesTotal: total > 0 ? Math.max(total, loaded) : loaded,
          });
        }
      }

      const combined = new Uint8Array(loaded);
      let offset = 0;
      for (const chunk of chunks) {
        combined.set(chunk, offset);
        offset += chunk.byteLength;
      }
      return combined;
    }

    const ab = await resp.arrayBuffer();
    const bytes = new Uint8Array(ab);
    this.updatePackState(packId, {
      status: "streaming",
      bytesLoaded: bytes.byteLength,
      bytesTotal: Math.max(total, bytes.byteLength),
    });
    return bytes;
  }

  private async readFromOpfs(
    root: OpfsDirectoryLike,
    packId: string,
    expectedSha: string,
    expectedBytes: number,
    shouldVerifyHash: boolean,
  ): Promise<Uint8Array | null> {
    const filename = opfsFilenameForPack(packId, expectedSha);
    try {
      const handle = await root.getFileHandle(filename, { create: false });
      let bytes: Uint8Array | null = null;

      if (typeof handle.createSyncAccessHandle === "function") {
        const sync = await handle.createSyncAccessHandle();
        try {
          const size = sync.getSize();
          if (size > 0 && (expectedBytes <= 0 || size === expectedBytes)) {
            const buf = new Uint8Array(size);
            sync.read(buf, { at: 0 });
            bytes = buf;
          }
        } finally {
          sync.close();
        }
      } else if (typeof handle.getFile === "function") {
        const file = await handle.getFile();
        if (file.size > 0 && (expectedBytes <= 0 || file.size === expectedBytes)) {
          bytes = new Uint8Array(await file.arrayBuffer());
        }
      }

      if (!bytes || bytes.byteLength === 0) return null;
      if (shouldVerifyHash) {
        const actualSha = await computeSha256Hex(bytes);
        if (actualSha !== expectedSha) return null;
      }
      return bytes;
    } catch {
      // Cache miss (NotFoundError) or OPFS permission error
      return null;
    }
  }

  private async writeToOpfs(
    root: OpfsDirectoryLike,
    packId: string,
    sha256: string,
    bytes: Uint8Array,
  ): Promise<boolean> {
    const filename = opfsFilenameForPack(packId, sha256);
    try {
      const handle = await root.getFileHandle(filename, { create: true });
      if (typeof handle.createSyncAccessHandle === "function") {
        const sync = await handle.createSyncAccessHandle();
        try {
          sync.truncate(0);
          sync.write(bytes, { at: 0 });
          sync.flush();
          return true;
        } finally {
          sync.close();
        }
      }
      if (typeof handle.createWritable === "function") {
        const writable = await handle.createWritable();
        try {
          await writable.write(bytes);
          await writable.close();
          return true;
        } catch {
          return false;
        }
      }
      return false;
    } catch {
      return false;
    }
  }

  private async pruneStaleOpfsEntries(
    root: OpfsDirectoryLike,
    packId: string,
    keepFilename: string,
  ): Promise<void> {
    if (typeof root.keys !== "function" || typeof root.removeEntry !== "function") return;
    const prefix = opfsPrefixForPack(packId);
    try {
      for await (const name of root.keys()) {
        if (name.startsWith(prefix) && name !== keepFilename) {
          try {
            await root.removeEntry(name);
          } catch {
            // Ignore concurrent deletion / locked file
          }
        }
      }
    } catch {
      // Ignore iteration errors on constrained OPFS implementations
    }
  }
}

export const opfsPackStream = new OpfsPackStreamManager();
