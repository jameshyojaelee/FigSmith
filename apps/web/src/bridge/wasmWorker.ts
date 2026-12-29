/// <reference lib="webworker" />
// Dedicated Web Worker hosting the pure-Rust figsmith-wasm WasmSession (SCENE_SCHEMA_V1.md §5).
// Implements Two-Stage Progressive OPFS Pack Streaming (Track C2):
// - Stage 1 (Cold Boot): main thread owns `v4-search-index.json` inverted search index; Worker
//   loads ONLY compact `packs-manifest.json` (~1 KB) without double-fetching or allocating a
//   redundant 76,934-icon full-text index.
// - Stage 2a (Background): hydrates `pack-core-hero.fspack` (56,934 icons) asynchronously into
//   SHA-256 keyed OPFS -> IndexedDB -> memory and mounts it into `WasmSession`.
// - Stage 2b (Lazy On-Demand): hydrates `pack-editorial-v3.fspack` (20,000 V3 CC0 icons, 9.62 MiB)
//   strictly when a V3 icon (`fs_ed_*3_*`) is requested, previewed, placed, or exported.
// Loads all 5 unmodified SIL OFL-1.1 fonts (Arimo 4 weights + STIX Two Math) via FontBundle::from_faces.
import initWasm, {
  WasmSession,
  bio_typeset_json,
  boolean_op_svg_paths,
  canonical_json,
  figsmith_build_info_json,
  figsmith_schema_version,
  figsmith_version,
  project_protein_json,
  render_data_plot_svg_json,
  route_connectors_json,
  spotlight_salience_json,
  validate_doc_json,
} from "../wasm/figsmith_wasm.js";
import type { License, Tier } from "../scene/types";
import {
  CORE_HERO_PACK_ID,
  EDITORIAL_V3_PACK_ID,
  OpfsPackStreamManager,
  opfsFilenameForPack,
  type PackCacheTier,
  type PackHydrationResult,
  type PacksManifestPayload,
  type PackStreamSnapshot,
} from "./opfsPackStream";
import type { FigSmithDocV1, Hit, Report, Target } from "./rpcTypes";

export type WorkerIconCredit = {
  id: string;
  title?: string;
  source?: string;
  author?: string;
  spdx?: License;
  sourceUrl?: string;
  sha256Raw: string;
  sha256Norm: string;
  sha256Verbatim: string;
  ports: { name: string; x: number; y: number }[];
  modificationsHistory: string[];
};

export type WorkerIconSvgsResult = {
  svgs: Record<string, string>;
  packErrors: Record<string, string>;
};

export type WorkerIconCreditsResult = {
  credits: Record<string, WorkerIconCredit>;
  packErrors: Record<string, string>;
};

export type WorkerInitResult = {
  version: string;
  schemaVersion: string;
  buildInfo: string;
  loadedIcons: number;
  loadedPacks: number;
  hasFonts: boolean;
  cacheTier: "opfs" | "indexeddb" | "memory";
  packHash: string | null;
  packHashes: Record<string, string>;
  stage1Ready: boolean;
  totalIcons: number;
  indexedIcons: number;
  mountedPacks: string[];
  packStream: PackStreamSnapshot;
};

export type WorkerPackLoadResult = {
  packId: string;
  sha256: string;
  cacheTier: PackCacheTier;
  fromCache: boolean;
  loadedIcons: number;
  loadedPacks: number;
  mountedPacks: string[];
  packHashes: Record<string, string>;
  packStream: PackStreamSnapshot;
};

export type WorkerPackStreamEvent = {
  event: "pack_stream_update";
  loadedIcons: number;
  loadedPacks: number;
  cacheTier: "opfs" | "indexeddb" | "memory";
  packHash: string | null;
  packHashes: Record<string, string>;
  mountedPacks: string[];
  packStream: PackStreamSnapshot;
};

type ExtraAsset = {
  sha256: string;
  mime: string;
  bytes: Uint8Array;
};

type WorkerRequest =
  | { id: number; op: "init"; baseUrl: string; odrPackBytes?: Uint8Array; manifestPayload?: PacksManifestPayload }
  | { id: number; op: "ensure_pack_loaded"; packId: string }
  | { id: number; op: "get_pack_stream_status" }
  | { id: number; op: "search"; query: string; zeroOnly: boolean; limit: number }
  | { id: number; op: "get_icon_svgs"; ids: string[]; packHints?: Record<string, string> }
  | { id: number; op: "get_icon_credits"; ids: string[]; packHints?: Record<string, string> }
  | { id: number; op: "sync_and_audit"; docJson: string; docId: string; target: Target; extraAssets: ExtraAsset[]; packHints?: Record<string, string> }
  | { id: number; op: "sync_and_export"; docJson: string; docId: string; target: Target; allowWarnings: boolean; extraAssets: ExtraAsset[]; packHints?: Record<string, string> }
  | { id: number; op: "sync_and_export_eps"; docJson: string; docId: string; cmyk: boolean; extraAssets: ExtraAsset[]; packHints?: Record<string, string> }
  | { id: number; op: "sync_and_export_svg"; docJson: string; docId: string; extraAssets: ExtraAsset[]; packHints?: Record<string, string> }
  | { id: number; op: "sync_and_save_portable"; docJson: string; docId: string; extraAssets: ExtraAsset[]; packHints?: Record<string, string> }
  | { id: number; op: "open_portable"; bytes: Uint8Array }
  | { id: number; op: "decode_icon"; docJson: string; docId: string; packHints?: Record<string, string> }
  | { id: number; op: "project_protein"; specJson: string; wMm: number; hMm: number }
  | { id: number; op: "render_data_plot_svg"; nodeJson: string }
  | { id: number; op: "route_connectors"; reqJson: string }
  | { id: number; op: "boolean_op_paths"; pathsJson: string; opStr: string }
  | { id: number; op: "bio_typeset"; text: string; species: string; context: string }
  | { id: number; op: "spotlight_salience"; docJson: string }
  | { id: number; op: "canonical_json"; docJson: string }
  | { id: number; op: "validate_doc"; docJson: string };

type WorkerResponse =
  | { id: number; ok: true; result: unknown; buffer?: ArrayBuffer; reconciledCredits?: Record<string, WorkerIconCredit> }
  | { id: number; ok: false; error: string; code?: string };

const FONT_FILES = [
  "Arimo-Regular.ttf",
  "Arimo-Bold.ttf",
  "Arimo-Italic.ttf",
  "Arimo-BoldItalic.ttf",
  "STIXTwoMath-Regular.ttf",
] as const;

/**
 * Per-pack fallback OPFS/IDB cache filename used only when `packs-manifest.json` (and therefore
 * `expectedSha256`) is unavailable. Always scopes by `packId` so distinct packs like
 * `pack-core-hero` and `pack-editorial-v3` never overwrite each other in OPFS/IDB (R15-MAJOR-6).
 */
export function fallbackPackCacheName(packId: string): string {
  const safe = (packId || CORE_HERO_PACK_ID).replace(/[^a-zA-Z0-9._-]/g, "_");
  return `${safe}-fallback.fspack`;
}

/**
 * FIFO promise-chain mutex ensuring all mutable `WasmSession` operations (`stage_buffer`,
 * `open`, `audit`, `export`, `export_eps_bytes`, `open_portable`, `decode_icon`) execute
 * strictly sequentially without interleaving across async `await` boundaries (R15-MAJOR-6).
 */
export function createSerialQueue(): {
  enqueue<T>(task: () => Promise<T>): Promise<T>;
} {
  let tail: Promise<unknown> = Promise.resolve();
  return {
    enqueue<T>(task: () => Promise<T>): Promise<T> {
      const next = tail.then(task, task);
      // Swallow rejection on the internal chain link so a failed op never poisons later ops.
      tail = next.then(
        () => undefined,
        () => undefined,
      );
      return next;
    },
  };
}

const EDITORIAL_V3_ICON_RE = /^fs_ed_[a-z]+3_/i;
const PLACEHOLDER_SHA256 = "0".repeat(64);
const SHA256_RE = /^[0-9a-f]{64}$/i;
const ZERO_ATTR_LICENSES = new Set<string>(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);
const LICENSE_URLS: Record<string, string> = {
  "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
  "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
  "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
};
const SOURCE_LABELS: Record<string, string> = {
  niaid_bioart: "NIH NIAID BioArt",
  bioicons_servier: "Servier Medical Art",
  figsmith_studio: "FigSmith Studio",
  figsmith_editorial: "FigSmith Editorial",
};

const EMPTY_STREAM_SNAPSHOT: PackStreamSnapshot = {
  stage1Ready: false,
  totalIcons: 0,
  indexedIcons: 0,
  indexBuildMs: 0,
  packs: {},
};

async function probeRemotePackLength(url: string): Promise<number | null> {
  try {
    const resp = await fetch(url, { method: "HEAD", cache: "no-cache" });
    if (!resp.ok) return null;
    const len = Number(resp.headers.get("content-length"));
    return Number.isFinite(len) && len > 0 ? len : null;
  } catch {
    return null;
  }
}

let session: WasmSession | null = null;
let packStream: OpfsPackStreamManager | null = null;
let workerBaseUrl = "./";
const mountedPacks = new Map<string, { sha256: string; cacheTier: PackCacheTier }>();
const mountingInFlight = new Map<string, Promise<WorkerPackLoadResult>>();
let primaryCacheTier: "opfs" | "indexeddb" | "memory" = "memory";
let primaryPackHash: string | null = null;
let rpcSeq = 1;
let lastDocKey = "";
const textEncoder = new TextEncoder();

async function sha256Hex(bytes: Uint8Array): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", bytes as unknown as ArrayBuffer);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function normalizeCacheTier(tier: PackCacheTier): "opfs" | "indexeddb" | "memory" {
  return tier === "opfs" || tier === "indexeddb" ? tier : "memory";
}

function currentPackStreamSnapshot(): PackStreamSnapshot {
  return packStream ? packStream.getSnapshot() : { ...EMPTY_STREAM_SNAPSHOT, packs: {} };
}

function currentPackHashes(): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of mountedPacks.entries()) {
    out[k] = v.sha256;
  }
  return out;
}

function emitPackStreamUpdate(): void {
  const evt: WorkerPackStreamEvent = {
    event: "pack_stream_update",
    loadedIcons: session?.loaded_icon_count() ?? 0,
    loadedPacks: session?.loaded_pack_count() ?? 0,
    cacheTier: primaryCacheTier,
    packHash: primaryPackHash,
    packHashes: currentPackHashes(),
    mountedPacks: [...mountedPacks.keys()],
    packStream: currentPackStreamSnapshot(),
  };
  self.postMessage(evt);
}

function packIdForIconId(iconId: string, packHints?: Record<string, string>): string {
  const hinted = packHints?.[iconId];
  if (hinted) return hinted;
  const indexed = packStream?.getIndex()?.packIdForIcon(iconId);
  if (indexed) return indexed;
  return EDITORIAL_V3_ICON_RE.test(iconId) ? EDITORIAL_V3_PACK_ID : CORE_HERO_PACK_ID;
}

function isPlaceholderDigest(val: unknown): boolean {
  return typeof val !== "string" || val === PLACEHOLDER_SHA256 || !SHA256_RE.test(val);
}

function normalizeRawCredit(fallbackId: string, raw: Record<string, unknown>): WorkerIconCredit | null {
  const shaNormRaw = (raw.sha256Norm ?? raw.sha256_norm) as string | undefined;
  const shaRawRaw = (raw.sha256Raw ?? raw.sha256_raw ?? shaNormRaw) as string | undefined;
  const shaVerbRaw = (raw.sha256Verbatim ?? raw.sha256_verbatim ?? shaNormRaw) as string | undefined;
  if (!shaNormRaw || !SHA256_RE.test(shaNormRaw)) return null;
  const sha256Norm = shaNormRaw.toLowerCase();
  const sha256Raw = shaRawRaw && SHA256_RE.test(shaRawRaw) ? shaRawRaw.toLowerCase() : sha256Norm;
  const sha256Verbatim = shaVerbRaw && SHA256_RE.test(shaVerbRaw) ? shaVerbRaw.toLowerCase() : sha256Norm;

  const rawPorts = Array.isArray(raw.ports)
    ? raw.ports
    : Array.isArray(raw.anchor_ports)
      ? raw.anchor_ports
      : [];
  const ports: { name: string; x: number; y: number }[] = [];
  for (const p of rawPorts) {
    if (
      p &&
      typeof p === "object" &&
      typeof (p as { name?: unknown }).name === "string" &&
      typeof (p as { x?: unknown }).x === "number" &&
      typeof (p as { y?: unknown }).y === "number"
    ) {
      ports.push({
        name: (p as { name: string }).name,
        x: (p as { x: number }).x,
        y: (p as { y: number }).y,
      });
    }
  }

  const rawMods = Array.isArray(raw.modificationsHistory)
    ? raw.modificationsHistory
    : Array.isArray(raw.modifications_history)
      ? raw.modifications_history
      : [];
  const modificationsHistory = rawMods.filter((m): m is string => typeof m === "string" && m.trim().length > 0);

  return {
    id: typeof raw.id === "string" && raw.id ? raw.id : fallbackId,
    title: typeof raw.title === "string" && raw.title ? raw.title : undefined,
    source: typeof raw.source === "string" && raw.source ? raw.source : undefined,
    author: typeof raw.author === "string" && raw.author ? raw.author : undefined,
    spdx: typeof raw.spdx === "string" && raw.spdx ? (raw.spdx as License) : undefined,
    sourceUrl:
      typeof raw.sourceUrl === "string" && raw.sourceUrl
        ? raw.sourceUrl
        : typeof raw.source_url === "string" && raw.source_url
          ? raw.source_url
          : undefined,
    sha256Raw,
    sha256Norm,
    sha256Verbatim,
    ports,
    modificationsHistory,
  };
}

async function queryIconCreditsFromSession(
  sess: WasmSession,
  ids: readonly string[],
  packHints?: Record<string, string>,
): Promise<WorkerIconCreditsResult> {
  const uniqueIds = [...new Set(ids.filter((id) => typeof id === "string" && id.length > 0))];
  if (uniqueIds.length === 0) return { credits: {}, packErrors: {} };

  const neededPacks = new Set<string>();
  for (const id of uniqueIds) {
    const p = packIdForIconId(id, packHints);
    if (!mountedPacks.has(p)) neededPacks.add(p);
  }
  const packErrors: Record<string, string> = {};
  if (neededPacks.size > 0) {
    await Promise.all(
      [...neededPacks].map(async (p) => {
        try {
          await ensurePackMounted(p);
        } catch (err) {
          packErrors[p] = err instanceof Error ? err.message : String(err);
        }
      }),
    );
  }

  const credits: Record<string, WorkerIconCredit> = {};
  const creditsGetter = (
    sess as unknown as { get_icon_credits_json?: (idsJson: string) => string }
  ).get_icon_credits_json;

  if (typeof creditsGetter === "function") {
    try {
      const rawJson = creditsGetter.call(sess, JSON.stringify(uniqueIds));
      const parsed = JSON.parse(rawJson || "{}") as Record<string, Record<string, unknown>>;
      for (const [key, val] of Object.entries(parsed)) {
        if (!val || typeof val !== "object") continue;
        const norm = normalizeRawCredit(key, val);
        if (norm) credits[norm.id] = norm;
      }
    } catch (err) {
      packErrors._credits = err instanceof Error ? err.message : String(err);
    }
  } else {
    packErrors._credits = "WASM session does not expose get_icon_credits_json";
  }

  return { credits, packErrors };
}

async function reconcileDocJsonAttribution(
  sess: WasmSession,
  docJson: string,
  packHints: Record<string, string> | undefined,
  strictPackMount: boolean,
): Promise<{
  docJson: string;
  reconciledCredits: Record<string, WorkerIconCredit>;
  packErrors: Record<string, string>;
}> {
  const needed = requiredPacksForDocJson(docJson, packHints).filter((p) => !mountedPacks.has(p));
  const packErrors: Record<string, string> = {};
  if (needed.length > 0) {
    const mountErrors: string[] = [];
    await Promise.all(
      needed.map(async (p) => {
        try {
          await ensurePackMounted(p);
        } catch (err) {
          const msg = err instanceof Error ? err.message : String(err);
          packErrors[p] = msg;
          mountErrors.push(`${p}: ${msg}`);
        }
      }),
    );
    if (strictPackMount && mountErrors.length > 0) {
      throw new Error(`Failed to mount required icon pack(s): ${mountErrors.join("; ")}`);
    }
  }

  let parsed: {
    attribution?: Record<
      string,
      {
        id: string;
        title?: string;
        source?: string;
        source_url?: string;
        author?: string;
        spdx?: string;
        zero_attribution_eligible?: boolean;
        sha256_raw?: string;
        sha256_norm?: string;
        sha256_verbatim?: string;
        modifications_history?: string[];
        ports?: { name: string; x: number; y: number }[];
        notice?: string;
      }
    >;
  };
  try {
    parsed = JSON.parse(docJson);
  } catch {
    return { docJson, reconciledCredits: {}, packErrors };
  }

  const attribution = parsed?.attribution;
  if (!attribution || typeof attribution !== "object") {
    return { docJson, reconciledCredits: {}, packErrors };
  }

  const staleKeys: { attrKey: string; iconId: string }[] = [];
  for (const [attrKey, credit] of Object.entries(attribution)) {
    if (!credit || typeof credit !== "object") continue;
    const iconId = typeof credit.id === "string" && credit.id ? credit.id : attrKey;
    const needsDigest =
      isPlaceholderDigest(credit.sha256_raw) ||
      isPlaceholderDigest(credit.sha256_norm) ||
      isPlaceholderDigest(credit.sha256_verbatim);
    const needsHistory =
      !Array.isArray(credit.modifications_history) || credit.modifications_history.length === 0;
    if (needsDigest || needsHistory) {
      staleKeys.push({ attrKey, iconId });
    }
  }

  if (staleKeys.length === 0) {
    return { docJson, reconciledCredits: {}, packErrors };
  }

  const { credits, packErrors: creditErrors } = await queryIconCreditsFromSession(
    sess,
    staleKeys.map((s) => s.iconId),
    packHints,
  );
  Object.assign(packErrors, creditErrors);

  let mutated = false;
  for (const { attrKey, iconId } of staleKeys) {
    const target = attribution[attrKey];
    if (!target) continue;
    const live = credits[iconId];
    if (live) {
      target.sha256_raw = live.sha256Raw;
      target.sha256_norm = live.sha256Norm;
      target.sha256_verbatim = live.sha256Verbatim;
      if (live.ports.length > 0) {
        target.ports = live.ports.map((p) => ({ name: p.name, x: p.x, y: p.y }));
      }
      if (live.modificationsHistory.length > 0) {
        target.modifications_history = [...live.modificationsHistory];
      }
      if (live.title) target.title = live.title;
      if (live.source) target.source = SOURCE_LABELS[live.source] ?? live.source;
      if (live.author) target.author = live.author;
      if (live.sourceUrl) target.source_url = live.sourceUrl;
      if (live.spdx) {
        target.spdx = live.spdx;
        target.zero_attribution_eligible = ZERO_ATTR_LICENSES.has(live.spdx);
        const licUrl = LICENSE_URLS[live.spdx];
        if (!target.notice || (live.spdx.startsWith("CC-BY") && !/creativecommons\.org\/licenses\/by\//.test(target.notice))) {
          target.notice = licUrl ? `${live.spdx} (${licUrl})` : live.spdx;
        }
      }
      mutated = true;
    }
    // Never fabricate sha256 digests or modifications_history when pack lookup fails (R15-MAJOR-6):
    // missing provenance stays honestly unverified so FIG-010 flags it explicitly.
  }

  return {
    docJson: mutated ? JSON.stringify(parsed) : docJson,
    reconciledCredits: credits,
    packErrors,
  };
}

function requiredPacksForDocJson(docJson: string, packHints?: Record<string, string>): string[] {
  const needed = new Set<string>();
  try {
    const parsed = JSON.parse(docJson) as {
      nodes?: Record<string, { type?: string; iconId?: string }>;
      attribution?: Record<string, { id?: string }>;
    };
    if (parsed.nodes) {
      for (const node of Object.values(parsed.nodes)) {
        if (node?.type === "icon" && typeof node.iconId === "string" && node.iconId) {
          needed.add(packIdForIconId(node.iconId, packHints));
        }
      }
    }
    if (parsed.attribution) {
      for (const credit of Object.values(parsed.attribution)) {
        if (typeof credit?.id === "string" && credit.id) {
          needed.add(packIdForIconId(credit.id, packHints));
        }
      }
    }
  } catch {
    if (/fs_ed_[a-z]+3_/i.test(docJson)) needed.add(EDITORIAL_V3_PACK_ID);
  }
  return [...needed];
}

function mountPackBytes(packId: string, bytes: Uint8Array, sha256: string, cacheTier: PackCacheTier): void {
  if (!session) return;
  const normSha = sha256.toLowerCase();
  const prev = mountedPacks.get(packId);
  if (prev && prev.sha256 === normSha) return;

  session.load_pack(bytes, normSha || null);
  mountedPacks.set(packId, { sha256: normSha, cacheTier });

  const normalizedTier = normalizeCacheTier(cacheTier);
  if (packId === CORE_HERO_PACK_ID || primaryPackHash === null) {
    primaryCacheTier = normalizedTier;
  }
  // Combine mounted pack hashes so catalog cache keys rotate cleanly whenever an additional pack mounts
  primaryPackHash = [...mountedPacks.entries()]
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([, v]) => v.sha256.slice(0, 16))
    .join("+");
  emitPackStreamUpdate();
}

/** Ruling R-12 fallback when `packs-manifest.json` is absent: SHA-256 keyed OPFS -> IndexedDB -> network fetch. */
async function readOrFetchPack(
  url: string,
  packId = CORE_HERO_PACK_ID,
  expectedSha256?: string | null,
): Promise<{ bytes: Uint8Array; tier: "opfs" | "indexeddb" | "memory" }> {
  const cacheName = expectedSha256 ? opfsFilenameForPack(packId, expectedSha256) : fallbackPackCacheName(packId);
  const remoteLen = await probeRemotePackLength(url);
  // 1. Try OPFS sync access handle (Dedicated Worker only)
  try {
    const root = await navigator.storage?.getDirectory?.();
    if (root) {
      const fh = await root.getFileHandle(cacheName, { create: true });
      const syncHandle = await (
        fh as unknown as {
          createSyncAccessHandle?: () => Promise<{
            getSize(): number;
            read(buf: ArrayBufferView, opts?: { at?: number }): number;
            write(buf: ArrayBufferView, opts?: { at?: number }): number;
            truncate(size: number): void;
            flush(): void;
            close(): void;
          }>;
        }
      ).createSyncAccessHandle?.();
      if (syncHandle) {
        try {
          const size = syncHandle.getSize();
          if (size > 100_000 && (remoteLen === null || size === remoteLen)) {
            const buf = new Uint8Array(size);
            syncHandle.read(buf, { at: 0 });
            return { bytes: buf, tier: "opfs" };
          }
          const resp = await fetch(url);
          if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
          const bytes = new Uint8Array(await resp.arrayBuffer());
          syncHandle.truncate(0);
          syncHandle.write(bytes, { at: 0 });
          syncHandle.flush();
          return { bytes, tier: "opfs" };
        } finally {
          syncHandle.close();
        }
      }
    }
  } catch {
    // Safari Private Browsing or OPFS unavailable -> fall back to IndexedDB
  }

  // 2. Try IndexedDB fallback
  try {
    const db = await new Promise<IDBDatabase | null>((resolve) => {
      const req = indexedDB.open("figsmith-packs", 1);
      req.onupgradeneeded = () => req.result.createObjectStore("packs");
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    });
    if (db) {
      const cached = await new Promise<ArrayBuffer | undefined>((resolve) => {
        try {
          const tx = db.transaction("packs", "readonly");
          const get = tx.objectStore("packs").get(cacheName);
          get.onsuccess = () => resolve(get.result as ArrayBuffer | undefined);
          get.onerror = () => resolve(undefined);
        } catch {
          resolve(undefined);
        }
      });
      if (cached && cached.byteLength > 100_000 && (remoteLen === null || cached.byteLength === remoteLen)) {
        return { bytes: new Uint8Array(cached), tier: "indexeddb" };
      }
      const resp = await fetch(url);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const ab = await resp.arrayBuffer();
      try {
        db.transaction("packs", "readwrite").objectStore("packs").put(ab, cacheName);
      } catch {
        // quota exceeded: still serve fetched bytes
      }
      return { bytes: new Uint8Array(ab), tier: "indexeddb" };
    }
  } catch {
    // IndexedDB unavailable -> memory-only fetch
  }

  // 3. Volatile memory fetch
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`Failed to fetch ${url}: HTTP ${resp.status}`);
  return { bytes: new Uint8Array(await resp.arrayBuffer()), tier: "memory" };
}

async function ensurePackMounted(packId: string): Promise<WorkerPackLoadResult> {
  if (!session) throw new Error("WASM session not initialized");

  const already = mountedPacks.get(packId);
  const manifestEntry = packStream?.getManifestEntry(packId);
  if (already && (!manifestEntry || already.sha256 === manifestEntry.sha256.toLowerCase())) {
    return {
      packId,
      sha256: already.sha256,
      cacheTier: already.cacheTier,
      fromCache: true,
      loadedIcons: session.loaded_icon_count(),
      loadedPacks: session.loaded_pack_count(),
      mountedPacks: [...mountedPacks.keys()],
      packHashes: currentPackHashes(),
      packStream: currentPackStreamSnapshot(),
    };
  }

  const pending = mountingInFlight.get(packId);
  if (pending) return pending;

  const task = (async (): Promise<WorkerPackLoadResult> => {
    if (packStream && manifestEntry) {
      const res = await packStream.ensurePackHydrated(packId);
      mountPackBytes(res.packId, res.bytes, res.sha256, res.cacheTier);
      return {
        packId: res.packId,
        sha256: res.sha256,
        cacheTier: res.cacheTier,
        fromCache: res.fromCache,
        loadedIcons: session!.loaded_icon_count(),
        loadedPacks: session!.loaded_pack_count(),
        mountedPacks: [...mountedPacks.keys()],
        packHashes: currentPackHashes(),
        packStream: currentPackStreamSnapshot(),
      };
    }

    // Stripped deployment fallback when packs-manifest.json was unavailable
    const fallbackFile =
      packId === EDITORIAL_V3_PACK_ID ? "pack-editorial-v3.fspack" : "pack-core-hero.fspack";
    const pack = await readOrFetchPack(`${workerBaseUrl}packs/${fallbackFile}`, packId, null);
    const sha = await sha256Hex(pack.bytes);
    mountPackBytes(packId, pack.bytes, sha, pack.tier);
    return {
      packId,
      sha256: sha,
      cacheTier: pack.tier,
      fromCache: false,
      loadedIcons: session!.loaded_icon_count(),
      loadedPacks: session!.loaded_pack_count(),
      mountedPacks: [...mountedPacks.keys()],
      packHashes: currentPackHashes(),
      packStream: currentPackStreamSnapshot(),
    };
  })().finally(() => {
    mountingInFlight.delete(packId);
  });

  mountingInFlight.set(packId, task);
  return task;
}

function dispatchSession(
  sess: WasmSession,
  docId: string,
  rev: number,
  method: string,
  params: Record<string, unknown>,
  buffers: Uint8Array[] = [],
): { parsed: { ok: boolean; result?: unknown; error?: { code?: string; pointer?: string } }; outBuffers: Uint8Array[] } {
  sess.clear_staged_buffers();
  for (const buf of buffers) {
    sess.stage_buffer(buf);
  }
  const req = JSON.stringify({
    v: 1,
    id: rpcSeq++,
    documentId: docId || "figsmith-doc",
    rev,
    cacheEpoch: 1,
    method,
    params,
  });
  const reply = sess.dispatch(req);
  try {
    const parsed = JSON.parse(reply.json()) as {
      ok: boolean;
      result?: unknown;
      error?: { code?: string; pointer?: string };
    };
    const outBuffers: Uint8Array[] = [];
    const count = reply.buffer_count();
    for (let i = 0; i < count; i++) {
      const b = reply.take_buffer(i);
      if (b) outBuffers.push(b);
    }
    return { parsed, outBuffers };
  } finally {
    reply.free();
  }
}

async function ensureDocSynced(
  sess: WasmSession,
  docId: string,
  docJson: string,
  extraAssets: ExtraAsset[],
): Promise<void> {
  const assetSig = extraAssets.map((a) => `${a.sha256}:${a.bytes.byteLength}`).join(",");
  const fileBytes = textEncoder.encode(docJson);
  const fileSha = await sha256Hex(fileBytes);
  const key = `${docId}:${fileSha}:${assetSig}`;
  if (key === lastDocKey) return;

  const buffers: Uint8Array[] = [fileBytes];
  const assetRefs: { index: number; bytes: number; sha256: string; mime: string }[] = [];

  for (const a of extraAssets) {
    const idx = buffers.length;
    buffers.push(a.bytes);
    assetRefs.push({
      index: idx,
      bytes: a.bytes.byteLength,
      sha256: a.sha256,
      mime: a.mime,
    });
  }

  const { parsed } = dispatchSession(
    sess,
    docId,
    0,
    "open",
    {
      file: {
        index: 0,
        bytes: fileBytes.byteLength,
        sha256: fileSha,
        mime: "application/json",
      },
      assets: assetRefs,
    },
    buffers,
  );
  if (!parsed.ok) {
    throw new Error(`WASM open failed: ${parsed.error?.code ?? "ERROR"} ${parsed.error?.pointer ?? ""}`);
  }
  lastDocKey = key;
}

async function handleInit(
  baseUrl: string,
  odrPackBytes?: Uint8Array,
  manifestPayload?: PacksManifestPayload,
): Promise<WorkerInitResult> {
  const normBase = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  workerBaseUrl = normBase;
  mountedPacks.clear();
  mountingInFlight.clear();
  primaryCacheTier = "memory";
  primaryPackHash = null;

  await initWasm();
  const sess = new WasmSession();
  session = sess;
  lastDocKey = "";

  // 1. Hydrate all 5 unmodified SIL OFL-1.1 fonts (Ruling R-04)
  let stagedFonts = 0;
  for (const file of FONT_FILES) {
    const resp = await fetch(`${normBase}fonts/${file}`);
    if (resp.ok) {
      const bytes = new Uint8Array(await resp.arrayBuffer());
      sess.add_font_face(file, bytes);
      stagedFonts++;
    }
  }
  if (stagedFonts > 0) {
    sess.commit_fonts();
  }

  // 2. Stage 1 Cold Boot (P1-1): Main thread owns the `v4-search-index.json` inverted search index.
  //    Worker loads ONLY compact `packs-manifest.json` (~1 KB) — or reuses `manifestPayload` passed
  //    from main thread — so `v4-search-index.json` is NEVER double-fetched or indexed twice!
  const mgr = new OpfsPackStreamManager({
    baseUrl: normBase,
    onPackHydrated: async (res: PackHydrationResult) => {
      mountPackBytes(res.packId, res.bytes, res.sha256, res.cacheTier);
    },
  });
  mgr.subscribe(() => emitPackStreamUpdate());
  packStream = mgr;

  let stage1Ready = false;
  try {
    if (manifestPayload) {
      mgr.loadManifestPayload(manifestPayload);
    } else {
      await mgr.bootManifestOnly(normBase);
    }
    stage1Ready = true;
  } catch {
    // Continue gracefully in stripped deployments without Stage-1 manifest
  }

  // 3. Stage 2a: Hydrate `pack-core-hero.fspack` asynchronously in the background via SHA-256 keyed OPFS.
  //    On iOS/iPadOS (Open Science Infra host), mount On-Demand Resources (ODR) bytes immediately when provided.
  //    `pack-editorial-v3.fspack` (20,000 V3 CC0 icons, 9.62 MiB) is NEVER fetched at boot — only lazily on demand!
  let loadedFromOdr = false;
  if (odrPackBytes && odrPackBytes.byteLength > 100_000) {
    try {
      const odrSha = await sha256Hex(odrPackBytes);
      mountPackBytes(CORE_HERO_PACK_ID, odrPackBytes, odrSha, "opfs");
      loadedFromOdr = true;
    } catch {
      loadedFromOdr = false;
    }
  }
  if (!loadedFromOdr) {
    void ensurePackMounted(CORE_HERO_PACK_ID).catch(() => {
      // Background hydration failure is surfaced through packStream state without blocking boot
    });
  }

  const snap = currentPackStreamSnapshot();
  return {
    version: figsmith_version(),
    schemaVersion: figsmith_schema_version(),
    buildInfo: figsmith_build_info_json(),
    loadedIcons: sess.loaded_icon_count(),
    loadedPacks: sess.loaded_pack_count(),
    hasFonts: sess.has_fonts(),
    cacheTier: primaryCacheTier,
    packHash: primaryPackHash,
    packHashes: currentPackHashes(),
    stage1Ready,
    totalIcons: snap.totalIcons,
    indexedIcons: snap.indexedIcons,
    mountedPacks: [...mountedPacks.keys()],
    packStream: snap,
  };
}

const workerSerialQueue = createSerialQueue();

async function handleWorkerMessage(event: MessageEvent<WorkerRequest>): Promise<void> {
  const req = event.data;
  const reply = (msg: WorkerResponse, transfer: Transferable[] = []) => {
    self.postMessage(msg, transfer);
  };

  try {
    if (req.op === "init") {
      const res = await handleInit(req.baseUrl, req.odrPackBytes, req.manifestPayload);
      reply({ id: req.id, ok: true, result: res });
      return;
    }

    if (!session) {
      reply({ id: req.id, ok: false, error: "WASM session not initialized", code: "UNAVAILABLE" });
      return;
    }

    switch (req.op) {
      case "ensure_pack_loaded": {
        const res = await ensurePackMounted(req.packId);
        reply({ id: req.id, ok: true, result: res });
        return;
      }

      case "get_pack_stream_status": {
        reply({
          id: req.id,
          ok: true,
          result: {
            ...currentPackStreamSnapshot(),
            mountedPacks: [...mountedPacks.keys()],
          },
        });
        return;
      }

      case "get_icon_svgs": {
        const getter = (
          session as unknown as { get_icon_svgs_json?: (idsJson: string) => string }
        ).get_icon_svgs_json;
        if (typeof getter !== "function" || !req.ids.length) {
          reply({ id: req.id, ok: true, result: { svgs: {}, packErrors: {} } satisfies WorkerIconSvgsResult });
          return;
        }
        // Automatically hydrate `pack-core-hero` (if still streaming in background) and lazily hydrate
        // `pack-editorial-v3` on demand whenever any `fs_ed_*3_*` V3 icon is requested/previewed/placed.
        // Surface per-pack hydration errors in `packErrors` instead of swallowing them so catalog.ts
        // never permanently poisons `FAILED_IDS` on transient network failures (P1-3).
        const neededPacks = new Set<string>();
        for (const id of req.ids) {
          const p = packIdForIconId(id, req.packHints);
          if (!mountedPacks.has(p)) neededPacks.add(p);
        }
        const packErrors: Record<string, string> = {};
        if (neededPacks.size > 0) {
          await Promise.all(
            [...neededPacks].map(async (p) => {
              try {
                await ensurePackMounted(p);
              } catch (err) {
                packErrors[p] = err instanceof Error ? err.message : String(err);
              }
            }),
          );
        }
        const raw = getter.call(session, JSON.stringify(req.ids));
        const svgs = JSON.parse(raw || "{}") as Record<string, string>;
        reply({ id: req.id, ok: true, result: { svgs, packErrors } satisfies WorkerIconSvgsResult });
        return;
      }

      case "get_icon_credits": {
        const res = await queryIconCreditsFromSession(session, req.ids, req.packHints);
        reply({ id: req.id, ok: true, result: res });
        return;
      }

      case "search": {
        // Instant Stage-1 search if index present; otherwise WASM scored cross-pack search
        const idx = packStream?.getIndex();
        if (idx) {
          const res = idx.search(req.query, { zeroOnly: req.zeroOnly, limit: req.limit });
          const items: Hit[] = res.items.map(({ icon }) => ({
            iconId: icon.id,
            title: icon.title,
            spdx: (icon.license as License) || "CC0-1.0",
            viewBox: [128, 128],
            ports: [],
            tier: "PreserveVerbatimSanitized" as Tier,
          }));
          reply({ id: req.id, ok: true, result: items });
          return;
        }
        if (typeof session.search_icons_scored === "function") {
          const raw = session.search_icons_scored(req.query, req.zeroOnly, req.limit);
          const scored = JSON.parse(raw || "[]") as Array<
            Hit & { stage?: number; score?: number }
          >;
          const items: Hit[] = scored.map(({ iconId, title, spdx, viewBox, ports, tier }) => ({
            iconId,
            title,
            spdx,
            viewBox,
            ports,
            tier,
          }));
          reply({ id: req.id, ok: true, result: items });
          return;
        }
        const { parsed } = dispatchSession(session, "catalog", 0, "search", {
          query: req.query,
          zeroOnly: req.zeroOnly,
          limit: req.limit,
        });
        if (!parsed.ok) {
          reply({ id: req.id, ok: false, error: parsed.error?.code ?? "SEARCH_FAILED", code: parsed.error?.code });
          return;
        }
        const items = (parsed.result as { items: Hit[] }).items;
        reply({ id: req.id, ok: true, result: items });
        return;
      }

      case "sync_and_audit": {
        const { docJson: reconciledDocJson, reconciledCredits, packErrors } = await reconcileDocJsonAttribution(
          session,
          req.docJson,
          req.packHints,
          false,
        );
        await ensureDocSynced(session, req.docId, reconciledDocJson, req.extraAssets);
        const { parsed } = dispatchSession(session, req.docId, 0, "audit", { target: req.target });
        if (!parsed.ok) {
          reply({ id: req.id, ok: false, error: parsed.error?.code ?? "AUDIT_FAILED", code: parsed.error?.code });
          return;
        }
        const report = parsed.result as Report;
        if (Object.keys(packErrors).length > 0) {
          const hasIncompleteFig010 = report.checks.some((c) => c.rule === "FIG-010" && c.status === "incomplete");
          if (!hasIncompleteFig010) {
            report.status = "incomplete";
            report.score = null;
            report.checks = report.checks.map((c) =>
              c.rule === "FIG-010" ? { ...c, status: "incomplete", reason: "missing_source" } : c,
            );
            report.warnings = [
              ...report.warnings,
              {
                rule: "FIG-010",
                severity: "warning",
                code: "PACK_HYDRATION_INCOMPLETE",
                nodeIds: [],
                boundsMm: null,
                metrics: [
                  {
                    name: "pack_errors",
                    value: Object.keys(packErrors).length,
                    unit: "count",
                    relation: "gt",
                    limit: 0,
                  },
                ],
                fix: null,
              },
            ];
          }
        }
        reply({ id: req.id, ok: true, result: report, reconciledCredits });
        return;
      }

      case "sync_and_export": {
        const { docJson: reconciledDocJson, reconciledCredits } = await reconcileDocJsonAttribution(
          session,
          req.docJson,
          req.packHints,
          true,
        );
        await ensureDocSynced(session, req.docId, reconciledDocJson, req.extraAssets);
        const { parsed, outBuffers } = dispatchSession(session, req.docId, 0, "export", {
          target: req.target,
          allowWarnings: req.allowWarnings,
        });
        if (!parsed.ok || !outBuffers[0]) {
          reply({
            id: req.id,
            ok: false,
            error: parsed.error?.code ?? "EXPORT_FAILED",
            code: parsed.error?.code,
          });
          return;
        }
        const bytes = outBuffers[0];
        const ab = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
        reply(
          {
            id: req.id,
            ok: true,
            result: (parsed.result as { report: Report }).report,
            buffer: ab,
            reconciledCredits,
          },
          [ab],
        );
        return;
      }

      case "sync_and_export_eps": {
        const { docJson: reconciledDocJson, reconciledCredits } = await reconcileDocJsonAttribution(
          session,
          req.docJson,
          req.packHints,
          true,
        );
        await ensureDocSynced(session, req.docId, reconciledDocJson, req.extraAssets);
        const bytes = session.export_eps_bytes(Boolean(req.cmyk));
        const ab = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
        reply({ id: req.id, ok: true, result: { byteLength: bytes.byteLength }, buffer: ab, reconciledCredits }, [ab]);
        return;
      }

      case "sync_and_export_svg": {
        const { docJson: reconciledDocJson, reconciledCredits } = await reconcileDocJsonAttribution(
          session,
          req.docJson,
          req.packHints,
          true,
        );
        await ensureDocSynced(session, req.docId, reconciledDocJson, req.extraAssets);
        const svg = session.export_svg();
        reply({ id: req.id, ok: true, result: svg, reconciledCredits });
        return;
      }

      case "sync_and_save_portable": {
        const { docJson: reconciledDocJson, reconciledCredits } = await reconcileDocJsonAttribution(
          session,
          req.docJson,
          req.packHints,
          true,
        );
        await ensureDocSynced(session, req.docId, reconciledDocJson, req.extraAssets);
        const { parsed, outBuffers } = dispatchSession(session, req.docId, 0, "save", { portable: true });
        if (!parsed.ok || !outBuffers[0]) {
          reply({
            id: req.id,
            ok: false,
            error: parsed.error?.code ?? "SAVE_PORTABLE_FAILED",
            code: parsed.error?.code,
          });
          return;
        }
        const bytes = outBuffers[0];
        const ab = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
        reply({ id: req.id, ok: true, result: parsed.result, buffer: ab, reconciledCredits }, [ab]);
        return;
      }

      case "open_portable": {
        const sha = await sha256Hex(req.bytes);
        const { parsed } = dispatchSession(
          session,
          `portable-${Date.now().toString(36)}`,
          0,
          "open",
          {
            file: {
              index: 0,
              bytes: req.bytes.byteLength,
              sha256: sha,
              mime: "application/zip",
            },
            assets: [],
          },
          [req.bytes],
        );
        lastDocKey = "";
        if (!parsed.ok) {
          reply({
            id: req.id,
            ok: false,
            error: parsed.error?.code ?? "OPEN_PORTABLE_FAILED",
            code: parsed.error?.code,
          });
          return;
        }
        reply({ id: req.id, ok: true, result: (parsed.result as { document: FigSmithDocV1 }).document });
        return;
      }

      case "decode_icon": {
        const needed = requiredPacksForDocJson(req.docJson, req.packHints).filter((p) => !mountedPacks.has(p));
        const mountErrors: string[] = [];
        if (needed.length > 0) {
          await Promise.all(
            needed.map(async (p) => {
              try {
                await ensurePackMounted(p);
              } catch (err) {
                mountErrors.push(`${p}: ${err instanceof Error ? err.message : String(err)}`);
              }
            }),
          );
        }
        if (mountErrors.length > 0) {
          reply({
            id: req.id,
            ok: false,
            error: `Failed to mount icon pack(s): ${mountErrors.join("; ")}`,
            code: "PACK_MOUNT_FAILED",
          });
          return;
        }
        await ensureDocSynced(session, req.docId, req.docJson, []);
        const frameRes = dispatchSession(session, req.docId, 0, "frame", {
          camera: { world: { x: 0, y: 0, w: 64, h: 64 }, cssPx: [256, 256], dpr: 1 },
          selected: [],
        });
        if (!frameRes.parsed.ok) {
          reply({ id: req.id, ok: false, error: "FRAME_FAILED" });
          return;
        }
        const draws = (frameRes.parsed.result as { draw: { op: string; key?: string }[] }).draw;
        const sprite = draws.find((d) => d.op === "sprite" && d.key);
        if (!sprite?.key) {
          reply({ id: req.id, ok: false, error: "SPRITE_NOT_FOUND" });
          return;
        }
        const dec = dispatchSession(session, req.docId, 0, "decode", { key: sprite.key });
        if (!dec.parsed.ok || !dec.outBuffers[0]) {
          reply({ id: req.id, ok: false, error: "DECODE_FAILED" });
          return;
        }
        const svg = new TextDecoder().decode(dec.outBuffers[0]);
        reply({ id: req.id, ok: true, result: svg });
        return;
      }

      case "project_protein": {
        const raw = project_protein_json(req.specJson, req.wMm, req.hMm);
        reply({ id: req.id, ok: true, result: JSON.parse(raw) });
        return;
      }

      case "render_data_plot_svg": {
        const svg = render_data_plot_svg_json(req.nodeJson);
        reply({ id: req.id, ok: true, result: svg });
        return;
      }

      case "route_connectors": {
        const raw = route_connectors_json(req.reqJson);
        reply({ id: req.id, ok: true, result: JSON.parse(raw) });
        return;
      }

      case "boolean_op_paths": {
        const raw = boolean_op_svg_paths(req.pathsJson, req.opStr);
        reply({ id: req.id, ok: true, result: JSON.parse(raw) });
        return;
      }

      case "bio_typeset": {
        const raw = bio_typeset_json(req.text, req.species, req.context);
        reply({ id: req.id, ok: true, result: JSON.parse(raw) });
        return;
      }

      case "spotlight_salience": {
        const raw = spotlight_salience_json(req.docJson);
        reply({ id: req.id, ok: true, result: JSON.parse(raw) });
        return;
      }

      case "canonical_json": {
        const out = canonical_json(req.docJson);
        reply({ id: req.id, ok: true, result: out });
        return;
      }

      case "validate_doc": {
        const raw = validate_doc_json(req.docJson);
        reply({ id: req.id, ok: true, result: JSON.parse(raw) });
        return;
      }
    }
  } catch (err) {
    reply({ id: req.id, ok: false, error: (err as Error)?.message ?? String(err) });
  }
}

if (typeof self !== "undefined" && typeof (self as unknown as { postMessage?: unknown }).postMessage === "function") {
  self.onmessage = (event: MessageEvent<WorkerRequest>) => {
    void workerSerialQueue.enqueue(() => handleWorkerMessage(event));
  };
}
