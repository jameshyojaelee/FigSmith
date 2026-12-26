// Unified engine bridge: Dedicated Web Worker hosting pure-Rust figsmith-wasm
// (all 13 §5 WorkerOps + 2,020-icon ruzstd .fspack + krilla Type-42 PDF + PLOS LZW TIFF
// + Arimo/STIX-shaped FIG-001..015) with graceful fallback to TypeScriptEngine in
// Node/Vitest or environments where WASM Workers are unavailable.
import { useSyncExternalStore } from "react";
import { runReviewer, type AuditContext } from "../audit/reviewer";
import { ensureIconSvg, inlineIconSvg, onPackReady, registerPackSvgFetcher, searchIcons, toHit } from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import type { EvaluatedFrame } from "../motion/types";
import { buildDisplayList, type LocalDraw } from "../render/displayList";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import { validateDoc } from "../scene/validate";
import { assets } from "./assets";
import { base64ToBytes, isOsiMobileHost, osiPlatform } from "./osiHost";
import { sha256Hex } from "./platform";
import type { FigSmithDocV1, Hit, Id, RequestV1, Report, Stamp, Target } from "./rpcTypes";
import type { WorkerInitResult } from "./wasmWorker";

export type EngineInfo = {
  engine: "typescript" | "wasm";
  version: string;
  schemaVersion: string;
  wasm: {
    present: boolean;
    version: string | null;
    buildInfo: string | null;
    rpc: boolean;
    loadedIcons: number;
    loadedPacks: number;
    hasFonts: boolean;
    cacheTier: "opfs" | "indexeddb" | "memory" | null;
    packHash: string | null;
  };
};

export type WasmRuntimeState = {
  status: "idle" | "loading" | "ready" | "fallback";
  version: string | null;
  schemaVersion: string | null;
  buildInfo: string | null;
  loadedIcons: number;
  loadedPacks: number;
  hasFonts: boolean;
  cacheTier: "opfs" | "indexeddb" | "memory" | null;
  packHash: string | null;
  error: string | null;
};

export interface FigSmithEngine {
  readonly kind: "typescript" | "wasm-worker";
  info(): Promise<EngineInfo>;
  frame(
    doc: FigSmithDocV1,
    mediaFor: (sourceId: Id) => { sha256: string } | null,
    renderStyle?: "studio" | "editorial",
    motion?: EvaluatedFrame | null,
  ): LocalDraw[];
  search(query: string, zeroOnly: boolean, limit: number): Hit[];
  audit(doc: FigSmithDocV1, rev: number, target: Target, ctx: AuditContext): Report;
  save(doc: FigSmithDocV1): string;
  open(text: string): FigSmithDocV1;
}

type ExtraAssetPayload = { sha256: string; mime: string; bytes: Uint8Array };

class WasmWorkerClient {
  private worker: Worker | null = null;
  private reqId = 1;
  private pending = new Map<
    number,
    { resolve: (v: { result: unknown; buffer?: ArrayBuffer }) => void; reject: (e: Error) => void }
  >();
  private initPromise: Promise<WasmRuntimeState> | null = null;
  private listeners = new Set<() => void>();
  private state: WasmRuntimeState = {
    status: "idle",
    version: null,
    schemaVersion: null,
    buildInfo: null,
    loadedIcons: 0,
    loadedPacks: 0,
    hasFonts: false,
    cacheTier: null,
    packHash: null,
    error: null,
  };

  getState = (): WasmRuntimeState => this.state;

  subscribe = (fn: () => void): (() => void) => {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  };

  private setState(patch: Partial<WasmRuntimeState>) {
    this.state = { ...this.state, ...patch };
    this.listeners.forEach((l) => l());
  }

  isReady(): boolean {
    return this.state.status === "ready" && this.worker !== null;
  }

  init(): Promise<WasmRuntimeState> {
    if (this.initPromise) return this.initPromise;
    if (typeof window === "undefined" || typeof Worker === "undefined") {
      this.setState({ status: "fallback", error: "Dedicated Web Worker unavailable in this environment" });
      this.initPromise = Promise.resolve(this.state);
      return this.initPromise;
    }

    this.setState({ status: "loading", error: null });
    this.initPromise = (async () => {
      try {
        const w = new Worker(new URL("./wasmWorker.ts", import.meta.url), { type: "module" });
        w.onmessage = (ev: MessageEvent<{ id: number; ok: boolean; result?: unknown; buffer?: ArrayBuffer; error?: string; code?: string }>) => {
          const msg = ev.data;
          const slot = this.pending.get(msg.id);
          if (!slot) return;
          this.pending.delete(msg.id);
          if (msg.ok) {
            slot.resolve({ result: msg.result, buffer: msg.buffer });
          } else {
            const err = new Error(msg.error || "WASM worker error") as Error & { code?: string };
            err.code = msg.code;
            slot.reject(err);
          }
        };
        w.onerror = (ev) => {
          this.setState({ status: "fallback", error: ev.message || "WASM worker error" });
        };
        this.worker = w;

        const baseUrl = new URL(import.meta.env.BASE_URL ?? "./", window.location.href).href;
        // On Open Science Infra iOS/iPadOS, lazily load the full 57,020-icon pack from
        // Apple On-Demand Resources (ODR) if mounted; fall back cleanly to bundled packs.
        let odrPackBytes: Uint8Array | undefined;
        if (isOsiMobileHost()) {
          try {
            const odr = await osiPlatform.ensureOdrPack("figsmith-icons-full");
            if (odr?.ready && odr.mountPath) {
              const cleanMount = odr.mountPath.replace(/\/+$/, "");
              const candidates = cleanMount.endsWith(".fspack")
                ? [cleanMount]
                : [`${cleanMount}/pack-core-hero.fspack`, cleanMount];
              for (const candidate of candidates) {
                try {
                  const read = await osiPlatform.vaultReadBytes(candidate);
                  if (read?.bytesBase64) {
                    const bytes = base64ToBytes(read.bytesBase64);
                    if (bytes.byteLength > 100_000) {
                      odrPackBytes = bytes;
                      break;
                    }
                  }
                } catch {
                  // Try next candidate or fall back to bundled pack
                }
              }
            }
          } catch {
            // ODR unavailable in simulator/dev build -> graceful fallback to bundled pack
          }
        }
        const { result } = odrPackBytes
          ? await this.call<WorkerInitResult>(
              { op: "init", baseUrl, odrPackBytes },
              [odrPackBytes.buffer],
            )
          : await this.call<WorkerInitResult>({ op: "init", baseUrl });
        this.setState({
          status: "ready",
          version: result.version,
          schemaVersion: result.schemaVersion,
          buildInfo: result.buildInfo,
          loadedIcons: result.loadedIcons,
          loadedPacks: result.loadedPacks,
          hasFonts: result.hasFonts,
          cacheTier: result.cacheTier,
          packHash: result.packHash,
          error: null,
        });
        onPackReady(result.packHash);
        return this.state;
      } catch (err) {
        this.worker?.terminate();
        this.worker = null;
        this.setState({
          status: "fallback",
          error: (err as Error)?.message ?? String(err),
        });
        onPackReady(null);
        return this.state;
      }
    })();
    return this.initPromise;
  }

  private call<T>(payload: Record<string, unknown>, transfer: Transferable[] = []): Promise<{ result: T; buffer?: ArrayBuffer }> {
    if (!this.worker) return Promise.reject(new Error("WASM worker unavailable"));
    const id = this.reqId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, {
        resolve: resolve as (v: { result: unknown; buffer?: ArrayBuffer }) => void,
        reject,
      });
      this.worker!.postMessage({ ...payload, id }, transfer);
    });
  }

  /** Collect local linked media blobs and any non-pack icon SVGs referenced by `doc`. */
  private async collectExtraAssets(doc: FigSmithDocV1): Promise<ExtraAssetPayload[]> {
    const out: ExtraAssetPayload[] = [];
    const seen = new Set<string>();

    // Linked PNG/SVG media stored in browser asset cache
    for (const src of Object.values(doc.provenance)) {
      for (const h of src.history) {
        const sha = h.media.sha256;
        if (seen.has(sha)) continue;
        const blob = assets.get(sha);
        if (blob) {
          seen.add(sha);
          out.push({ sha256: sha, mime: h.media.mime, bytes: new Uint8Array(await blob.arrayBuffer()) });
        }
      }
    }

    // Icon SVGs: provide any icon SVG whose bytes match credit.sha256_norm (covers non-pack local icons too)
    for (const credit of Object.values(doc.attribution)) {
      if (seen.has(credit.sha256_norm)) continue;
      const svg = inlineIconSvg(credit.id) ?? (await ensureIconSvg(credit.id));
      if (svg) {
        const bytes = new TextEncoder().encode(svg);
        const actualSha = await sha256Hex(bytes);
        if (actualSha === credit.sha256_norm) {
          seen.add(actualSha);
          out.push({ sha256: actualSha, mime: "image/svg+xml", bytes });
        }
      }
    }

    return out;
  }

  async getIconSvgs(ids: string[]): Promise<Record<string, string>> {
    if (!ids.length) return {};
    await this.init();
    if (!this.isReady()) return {};
    try {
      const { result } = await this.call<Record<string, string>>({ op: "get_icon_svgs", ids });
      return result ?? {};
    } catch {
      return {};
    }
  }

  async search(query: string, zeroOnly: boolean, limit: number): Promise<Hit[]> {
    await this.init();
    if (!this.isReady()) {
      return searchIcons(query, { zeroOnly, limit }).map((s) => toHit(s.icon));
    }
    const { result } = await this.call<Hit[]>({ op: "search", query, zeroOnly, limit });
    return result;
  }

  async audit(doc: FigSmithDocV1, target: Target): Promise<Report> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM audit unavailable");
    const extraAssets = await this.collectExtraAssets(doc);
    const { result } = await this.call<Report>({
      op: "sync_and_audit",
      docJson: encodeCanonical(doc),
      docId: doc.documentId,
      target,
      extraAssets,
    });
    return result;
  }

  async exportFigure(
    doc: FigSmithDocV1,
    target: Target,
    allowWarnings = true,
  ): Promise<{ bytes: Uint8Array; report: Report }> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM export unavailable");
    const extraAssets = await this.collectExtraAssets(doc);
    const { result, buffer } = await this.call<Report>({
      op: "sync_and_export",
      docJson: encodeCanonical(doc),
      docId: doc.documentId,
      target,
      allowWarnings,
      extraAssets,
    });
    if (!buffer) throw new Error("WASM export returned empty buffer");
    return { bytes: new Uint8Array(buffer), report: result };
  }

  async savePortable(doc: FigSmithDocV1): Promise<Uint8Array> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM portable save unavailable");
    const docJson = encodeCanonical(doc);
    const extraAssets = await this.collectExtraAssets(doc);
    const { buffer } = await this.call<unknown>({
      op: "sync_and_save_portable",
      docJson,
      docId: doc.documentId,
      extraAssets,
    });
    if (!buffer) throw new Error("WASM portable save returned empty buffer");
    return new Uint8Array(buffer);
  }

  async openPortable(bytes: Uint8Array): Promise<FigSmithDocV1> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM portable open unavailable");
    const copy = new Uint8Array(bytes);
    const { result } = await this.call<FigSmithDocV1>(
      { op: "open_portable", bytes: copy },
      [copy.buffer],
    );
    return result;
  }

  async decodeIconSvg(doc: FigSmithDocV1): Promise<string | null> {
    await this.init();
    if (!this.isReady()) return null;
    try {
      const { result } = await this.call<string>({
        op: "decode_icon",
        docJson: encodeCanonical(doc),
        docId: doc.documentId,
      });
      return result;
    } catch {
      return null;
    }
  }
}

export const wasmRuntime = new WasmWorkerClient();

export function useWasmStatus(): WasmRuntimeState {
  return useSyncExternalStore(wasmRuntime.subscribe, wasmRuntime.getState);
}

export async function probeWasm(): Promise<EngineInfo["wasm"]> {
  const st = await wasmRuntime.init();
  return {
    present: st.status === "ready",
    version: st.version,
    buildInfo: st.buildInfo,
    rpc: st.status === "ready",
    loadedIcons: st.loadedIcons,
    loadedPacks: st.loadedPacks,
    hasFonts: st.hasFonts,
    cacheTier: st.cacheTier,
    packHash: st.packHash,
  };
}

export class TypeScriptEngine implements FigSmithEngine {
  readonly kind = "typescript" as const;
  async info(): Promise<EngineInfo> {
    const wasm = await probeWasm();
    return {
      engine: wasm.rpc ? "wasm" : "typescript",
      version: wasm.version ?? "0.3.2",
      schemaVersion: "1.0.0",
      wasm,
    };
  }
  frame(
    doc: FigSmithDocV1,
    mediaFor: (sourceId: Id) => { sha256: string } | null,
    renderStyle?: "studio" | "editorial",
    motion?: EvaluatedFrame | null,
  ): LocalDraw[] {
    return buildDisplayList(doc, { recolor: recolorSpec, mediaFor, renderStyle, motion });
  }
  search(query: string, zeroOnly: boolean, limit: number): Hit[] {
    return searchIcons(query, { zeroOnly, limit }).map((s) => toHit(s.icon));
  }
  audit(doc: FigSmithDocV1, rev: number, target: Target, ctx: AuditContext): Report {
    return runReviewer(doc, rev, target, ctx);
  }
  save(doc: FigSmithDocV1): string {
    return encodeCanonical(doc);
  }
  open(text: string): FigSmithDocV1 {
    if (text.charCodeAt(0) !== 0x7b) {
      throw new Error("Not a plain .figsmith scene (expected '{' as the first byte).");
    }
    return validateDoc(parseStrict(text));
  }
}

export class WasmEngine extends TypeScriptEngine {
  override readonly kind = "wasm-worker" as unknown as "typescript";
}

/** Build a §5 request envelope (used by the desktop/worker transport). */
export function request<M extends RequestV1["method"]>(
  method: M,
  params: Extract<RequestV1, { method: M }>["params"],
  stamp: Omit<Stamp, "v">,
): Extract<RequestV1, { method: M }> {
  return { v: 1, ...stamp, method, params } as Extract<RequestV1, { method: M }>;
}

export const engine: FigSmithEngine = new TypeScriptEngine();

registerPackSvgFetcher(
  (ids) => wasmRuntime.getIconSvgs(ids),
  () => {
    const st = wasmRuntime.getState();
    return { status: st.status, packHash: st.packHash };
  },
);

// Start hydrating fonts + pack-core-hero.fspack in the background on browser boot.
if (typeof window !== "undefined" && typeof Worker !== "undefined") {
  void wasmRuntime.init();
}
