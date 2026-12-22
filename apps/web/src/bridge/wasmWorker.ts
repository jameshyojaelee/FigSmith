/// <reference lib="webworker" />
// Dedicated Web Worker hosting the pure-Rust figsmith-wasm WasmSession (SCENE_SCHEMA_V1.md §5).
// Implements Ruling R-12 Worker-only OPFS -> IndexedDB -> direct fetch caching for pack-core-hero.fspack
// and loads the 5 unmodified SIL OFL-1.1 fonts (Arimo 4 weights + STIX Two Math) via FontBundle::from_faces.
import initWasm, {
  WasmSession,
  figsmith_build_info_json,
  figsmith_schema_version,
  figsmith_version,
} from "../wasm/figsmith_wasm.js";
import type { FigSmithDocV1, Hit, Report, Target } from "./rpcTypes";

export type WorkerInitResult = {
  version: string;
  schemaVersion: string;
  buildInfo: string;
  loadedIcons: number;
  loadedPacks: number;
  hasFonts: boolean;
  cacheTier: "opfs" | "indexeddb" | "memory";
  packHash: string | null;
};

type ExtraAsset = {
  sha256: string;
  mime: string;
  bytes: Uint8Array;
};

type WorkerRequest =
  | { id: number; op: "init"; baseUrl: string; odrPackBytes?: Uint8Array }
  | { id: number; op: "search"; query: string; zeroOnly: boolean; limit: number }
  | { id: number; op: "get_icon_svgs"; ids: string[] }
  | { id: number; op: "sync_and_audit"; docJson: string; docId: string; target: Target; extraAssets: ExtraAsset[] }
  | { id: number; op: "sync_and_export"; docJson: string; docId: string; target: Target; allowWarnings: boolean; extraAssets: ExtraAsset[] }
  | { id: number; op: "sync_and_save_portable"; docJson: string; docId: string; extraAssets: ExtraAsset[] }
  | { id: number; op: "open_portable"; bytes: Uint8Array }
  | { id: number; op: "decode_icon"; docJson: string; docId: string };

type WorkerResponse =
  | { id: number; ok: true; result: unknown; buffer?: ArrayBuffer }
  | { id: number; ok: false; error: string; code?: string };

const FONT_FILES = [
  "Arimo-Regular.ttf",
  "Arimo-Bold.ttf",
  "Arimo-Italic.ttf",
  "Arimo-BoldItalic.ttf",
  "STIXTwoMath-Regular.ttf",
] as const;

const PACK_CACHE_NAME = "pack-core-hero-v6.fspack";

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
let rpcSeq = 1;
let lastDocKey = "";
const textEncoder = new TextEncoder();

async function sha256Hex(bytes: Uint8Array): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", bytes as unknown as ArrayBuffer);
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/** Ruling R-12: Worker-only OPFS (createSyncAccessHandle) -> IndexedDB -> network fetch. */
async function readOrFetchPack(url: string): Promise<{ bytes: Uint8Array; tier: "opfs" | "indexeddb" | "memory" }> {
  const remoteLen = await probeRemotePackLength(url);
  // 1. Try OPFS sync access handle (Dedicated Worker only)
  try {
    const root = await navigator.storage?.getDirectory?.();
    if (root) {
      const fh = await root.getFileHandle(PACK_CACHE_NAME, { create: true });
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
          const get = tx.objectStore("packs").get(PACK_CACHE_NAME);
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
        db.transaction("packs", "readwrite").objectStore("packs").put(ab, PACK_CACHE_NAME);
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

async function handleInit(baseUrl: string, odrPackBytes?: Uint8Array): Promise<WorkerInitResult> {
  const normBase = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  await initWasm();
  const sess = new WasmSession();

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

  // 2. Hydrate pack-core-hero.fspack via pure-Rust ruzstd 0.9.1
  //    On iOS/iPadOS (Open Science Infra host), prefer On-Demand Resources (ODR) bytes
  //    when mounted, falling back transparently to the bundled pack-core-hero.fspack.
  let cacheTier: "opfs" | "indexeddb" | "memory" = "memory";
  let packHash: string | null = null;
  let loadedFromOdr = false;
  if (odrPackBytes && odrPackBytes.byteLength > 100_000) {
    try {
      packHash = (await sha256Hex(odrPackBytes)).slice(0, 16);
      sess.load_pack(odrPackBytes, null);
      cacheTier = "opfs";
      loadedFromOdr = true;
    } catch {
      packHash = null;
      loadedFromOdr = false;
    }
  }
  if (!loadedFromOdr) {
    try {
      const pack = await readOrFetchPack(`${normBase}packs/pack-core-hero.fspack`);
      cacheTier = pack.tier;
      packHash = (await sha256Hex(pack.bytes)).slice(0, 16);
      sess.load_pack(pack.bytes, null);
    } catch {
      // Continue even if pack download is unavailable in a stripped deployment
    }
  }

  session = sess;
  lastDocKey = "";
  return {
    version: figsmith_version(),
    schemaVersion: figsmith_schema_version(),
    buildInfo: figsmith_build_info_json(),
    loadedIcons: sess.loaded_icon_count(),
    loadedPacks: sess.loaded_pack_count(),
    hasFonts: sess.has_fonts(),
    cacheTier,
    packHash,
  };
}

self.onmessage = async (event: MessageEvent<WorkerRequest>) => {
  const req = event.data;
  const reply = (msg: WorkerResponse, transfer: Transferable[] = []) => {
    self.postMessage(msg, transfer);
  };

  try {
    if (req.op === "init") {
      const res = await handleInit(req.baseUrl, req.odrPackBytes);
      reply({ id: req.id, ok: true, result: res });
      return;
    }

    if (!session) {
      reply({ id: req.id, ok: false, error: "WASM session not initialized", code: "UNAVAILABLE" });
      return;
    }

    switch (req.op) {
      case "get_icon_svgs": {
        const getter = (
          session as unknown as { get_icon_svgs_json?: (idsJson: string) => string }
        ).get_icon_svgs_json;
        if (typeof getter !== "function" || !req.ids.length) {
          reply({ id: req.id, ok: true, result: {} });
          return;
        }
        const raw = getter.call(session, JSON.stringify(req.ids));
        const svgs = JSON.parse(raw || "{}") as Record<string, string>;
        reply({ id: req.id, ok: true, result: svgs });
        return;
      }

      case "search": {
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
        await ensureDocSynced(session, req.docId, req.docJson, req.extraAssets);
        const { parsed } = dispatchSession(session, req.docId, 0, "audit", { target: req.target });
        if (!parsed.ok) {
          reply({ id: req.id, ok: false, error: parsed.error?.code ?? "AUDIT_FAILED", code: parsed.error?.code });
          return;
        }
        reply({ id: req.id, ok: true, result: parsed.result as Report });
        return;
      }

      case "sync_and_export": {
        await ensureDocSynced(session, req.docId, req.docJson, req.extraAssets);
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
          { id: req.id, ok: true, result: (parsed.result as { report: Report }).report, buffer: ab },
          [ab],
        );
        return;
      }

      case "sync_and_save_portable": {
        await ensureDocSynced(session, req.docId, req.docJson, req.extraAssets);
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
        reply({ id: req.id, ok: true, result: parsed.result, buffer: ab }, [ab]);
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
    }
  } catch (err) {
    reply({ id: req.id, ok: false, error: (err as Error)?.message ?? String(err) });
  }
};
