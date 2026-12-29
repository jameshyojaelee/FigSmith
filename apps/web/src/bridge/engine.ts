// Unified engine bridge: Dedicated Web Worker hosting pure-Rust figsmith-wasm
// (all 13 §5 WorkerOps + Two-Stage OPFS streaming for 76,934 icons across
// `pack-core-hero.fspack` + lazy `pack-editorial-v3.fspack` + krilla Type-42 PDF
// + PLOS LZW TIFF + Arimo/STIX-shaped FIG-001..015) with graceful fallback to
// TypeScriptEngine in Node/Vitest or environments where WASM Workers are unavailable.
import { useSyncExternalStore } from "react";
import { runReviewer, type AuditContext } from "../audit/reviewer";
import {
  applyIconCredits,
  ensureIconSvg,
  getV4SearchIndex,
  hydrateV4SearchIndex,
  inlineIconSvg,
  onPackReady,
  packIdForIcon,
  reconcileDocumentAttribution,
  registerPackCreditFetcher,
  registerPackSvgFetcher,
  searchIcons,
  toHit,
  type HydratedIconCredit,
} from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import type { EvaluatedFrame } from "../motion/types";
import { buildDisplayList, type LocalDraw } from "../render/displayList";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import {
  bioTypesetRuns,
  DEFAULT_PROTEIN_SIZE_MM,
  setProteinProjectionCache,
} from "../scene/geometry";
import type {
  DataBoundPlotNode,
  ParametricProteinNode,
  ProjectedProteinPath,
  ProjectedResiduePort,
  Run,
  SpeciesMode,
} from "../scene/types";
import { validateDoc } from "../scene/validate";
import { assets } from "./assets";
import {
  CORE_HERO_PACK_ID,
  EDITORIAL_V3_PACK_ID,
  opfsPackStream,
  type PackCacheTier,
  type PackHydrationState,
  type PackStreamSnapshot,
} from "./opfsPackStream";
import { base64ToBytes, isOsiMobileHost, osiPlatform } from "./osiHost";
import { sha256Hex } from "./platform";
import type { FigSmithDocV1, Hit, Id, RequestV1, Report, Stamp, Target } from "./rpcTypes";
import type {
  WorkerIconCredit,
  WorkerIconCreditsResult,
  WorkerIconSvgsResult,
  WorkerInitResult,
  WorkerPackLoadResult,
  WorkerPackStreamEvent,
} from "./wasmWorker";

export { CORE_HERO_PACK_ID, EDITORIAL_V3_PACK_ID, reconcileDocumentAttribution };

export type PackStreamStatus = PackStreamSnapshot & {
  mountedPacks: string[];
};

export type PackLoadResult = {
  packId: string;
  sha256: string;
  cacheTier: PackCacheTier;
  fromCache: boolean;
  loadedIcons: number;
  loadedPacks: number;
  mountedPacks: string[];
  packStream: PackStreamSnapshot;
};

const EMPTY_PACK_STREAM_SNAPSHOT: PackStreamSnapshot = {
  stage1Ready: false,
  totalIcons: 0,
  indexedIcons: 0,
  indexBuildMs: 0,
  packs: {},
};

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
    stage1Ready?: boolean;
    totalIcons?: number;
    mountedPacks?: string[];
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
  packHashes: Record<string, string>;
  stage1Ready: boolean;
  totalIcons: number;
  indexedIcons: number;
  mountedPacks: string[];
  packStream: PackStreamSnapshot;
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
    {
      resolve: (v: {
        result: unknown;
        buffer?: ArrayBuffer;
        reconciledCredits?: Record<string, WorkerIconCredit>;
      }) => void;
      reject: (e: Error) => void;
    }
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
    packHashes: {},
    stage1Ready: false,
    totalIcons: 0,
    indexedIcons: 0,
    mountedPacks: [],
    packStream: { ...EMPTY_PACK_STREAM_SNAPSHOT, packs: {} },
    error: null,
  };
  private packStatusSnapshot: PackStreamStatus = {
    ...EMPTY_PACK_STREAM_SNAPSHOT,
    packs: {},
    mountedPacks: [],
  };

  constructor() {
    opfsPackStream.subscribe(() => {
      if (this.worker) return;
      this.refreshPackStatusSnapshot();
      this.listeners.forEach((l) => l());
    });
  }

  getState = (): WasmRuntimeState => this.state;

  getPackStreamStatus = (): PackStreamStatus => {
    if (this.worker || this.state.stage1Ready || this.state.mountedPacks.length > 0) {
      return this.packStatusSnapshot;
    }
    const localSnap = opfsPackStream.getSnapshot();
    if (
      localSnap.stage1Ready !== this.packStatusSnapshot.stage1Ready ||
      localSnap.totalIcons !== this.packStatusSnapshot.totalIcons ||
      localSnap.indexedIcons !== this.packStatusSnapshot.indexedIcons ||
      localSnap.packs !== this.packStatusSnapshot.packs
    ) {
      this.packStatusSnapshot = {
        ...localSnap,
        mountedPacks: Object.values(localSnap.packs)
          .filter((p: PackHydrationState) => p.status === "cached")
          .map((p: PackHydrationState) => p.packId),
      };
    }
    return this.packStatusSnapshot;
  };

  subscribe = (fn: () => void): (() => void) => {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  };

  private refreshPackStatusSnapshot() {
    if (this.worker || this.state.stage1Ready || this.state.mountedPacks.length > 0) {
      this.packStatusSnapshot = {
        ...this.state.packStream,
        mountedPacks: [...this.state.mountedPacks],
      };
    } else {
      const localSnap = opfsPackStream.getSnapshot();
      this.packStatusSnapshot = {
        ...localSnap,
        mountedPacks: Object.values(localSnap.packs)
          .filter((p) => p.status === "cached")
          .map((p) => p.packId),
      };
    }
  }

  private setState(patch: Partial<WasmRuntimeState>) {
    this.state = { ...this.state, ...patch };
    this.refreshPackStatusSnapshot();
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
        w.onmessage = (
          ev: MessageEvent<
            | WorkerPackStreamEvent
            | {
                id: number;
                ok: boolean;
                result?: unknown;
                buffer?: ArrayBuffer;
                reconciledCredits?: Record<string, WorkerIconCredit>;
                error?: string;
                code?: string;
              }
          >,
        ) => {
          const msg = ev.data;
          if ("event" in msg && msg.event === "pack_stream_update") {
            const prevMounted = this.state.mountedPacks.length;
            const prevHash = this.state.packHash;
            const nextHashes = msg.packHashes ?? this.state.packHashes;
            this.setState({
              loadedIcons: msg.loadedIcons,
              loadedPacks: msg.loadedPacks,
              cacheTier: msg.cacheTier,
              packHash: msg.packHash,
              packHashes: nextHashes,
              stage1Ready: msg.packStream.stage1Ready,
              totalIcons: msg.packStream.totalIcons,
              indexedIcons: msg.packStream.indexedIcons,
              mountedPacks: msg.mountedPacks,
              packStream: msg.packStream,
            });
            if (msg.mountedPacks.length > prevMounted || (msg.packHash && msg.packHash !== prevHash)) {
              onPackReady(msg.packHash, nextHashes);
            }
            return;
          }
          const rpcMsg = msg as {
            id: number;
            ok: boolean;
            result?: unknown;
            buffer?: ArrayBuffer;
            reconciledCredits?: Record<string, WorkerIconCredit>;
            error?: string;
            code?: string;
          };
          const slot = this.pending.get(rpcMsg.id);
          if (!slot) return;
          this.pending.delete(rpcMsg.id);
          if (rpcMsg.ok) {
            if (rpcMsg.reconciledCredits && Object.keys(rpcMsg.reconciledCredits).length > 0) {
              applyIconCredits(rpcMsg.reconciledCredits);
            }
            slot.resolve({
              result: rpcMsg.result,
              buffer: rpcMsg.buffer,
              reconciledCredits: rpcMsg.reconciledCredits,
            });
          } else {
            const err = new Error(rpcMsg.error || "WASM worker error") as Error & { code?: string };
            err.code = rpcMsg.code;
            slot.reject(err);
          }
        };
        w.onerror = (ev) => {
          this.setState({ status: "fallback", error: ev.message || "WASM worker error" });
        };
        this.worker = w;

        const baseUrl = new URL(import.meta.env.BASE_URL ?? "./", window.location.href).href;
        // Wait briefly for in-flight Stage-1 index hydration so the worker reuses the exact
        // `packs-manifest.json` payload without double-fetching (R15-MAJOR-6).
        if (!opfsPackStream.getManifestPayload()) {
          await hydrateV4SearchIndex(baseUrl).catch(() => 0);
        }
        // On Open Science Infra iOS/iPadOS, lazily load the full 56,934-icon pack from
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
        const manifestPayload = opfsPackStream.getManifestPayload() ?? undefined;
        const { result } = odrPackBytes
          ? await this.call<WorkerInitResult>(
              { op: "init", baseUrl, odrPackBytes, manifestPayload },
              [odrPackBytes.buffer],
            )
          : await this.call<WorkerInitResult>({ op: "init", baseUrl, manifestPayload });
        const initHashes = result.packHashes ?? {};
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
          packHashes: initHashes,
          stage1Ready: result.stage1Ready,
          totalIcons: result.totalIcons,
          indexedIcons: result.indexedIcons,
          mountedPacks: result.mountedPacks,
          packStream: result.packStream,
          error: null,
        });
        onPackReady(result.packHash, initHashes);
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

  /** Ensure a pack (`pack-core-hero` or lazy `pack-editorial-v3`) is hydrated via OPFS and mounted in WASM. */
  async ensurePackLoaded(packId: string): Promise<PackLoadResult> {
    await this.init();
    if (this.isReady()) {
      const { result } = await this.call<WorkerPackLoadResult>({
        op: "ensure_pack_loaded",
        packId,
      });
      const nextHashes = result.packHashes ?? { ...this.state.packHashes, [result.packId]: result.sha256 };
      this.setState({
        loadedIcons: result.loadedIcons,
        loadedPacks: result.loadedPacks,
        packHashes: nextHashes,
        stage1Ready: result.packStream.stage1Ready,
        totalIcons: result.packStream.totalIcons,
        indexedIcons: result.packStream.indexedIcons,
        mountedPacks: result.mountedPacks,
        packStream: result.packStream,
      });
      onPackReady(this.state.packHash ?? result.sha256.slice(0, 16), nextHashes);
      return result;
    }

    // Fallback (Node/Vitest or environments without Dedicated Web Worker): hydrate via shared opfsPackStream
    if (!opfsPackStream.getManifestEntry(packId) && typeof window !== "undefined" && typeof fetch !== "undefined") {
      const baseUrl = new URL(import.meta.env?.BASE_URL ?? "./", window.location.href).href;
      await opfsPackStream.bootStage1(baseUrl);
    }
    const hydrated = await opfsPackStream.ensurePackHydrated(packId);
    const snap = opfsPackStream.getSnapshot();
    const mounted = Object.values(snap.packs)
      .filter((p) => p.status === "cached")
      .map((p) => p.packId);
    const loadedIcons = Object.values(snap.packs)
      .filter((p) => p.status === "cached")
      .reduce((acc, p) => acc + p.iconCount, 0);
    this.refreshPackStatusSnapshot();
    this.listeners.forEach((l) => l());
    return {
      packId: hydrated.packId,
      sha256: hydrated.sha256,
      cacheTier: hydrated.cacheTier,
      fromCache: hydrated.fromCache,
      loadedIcons,
      loadedPacks: mounted.length,
      mountedPacks: mounted,
      packStream: snap,
    };
  }

  async ensurePackLoadedForIcon(iconId: string): Promise<PackLoadResult> {
    const packId = packIdForIcon(iconId);
    return this.ensurePackLoaded(packId);
  }

  private call<T>(
    payload: Record<string, unknown>,
    transfer: Transferable[] = [],
  ): Promise<{ result: T; buffer?: ArrayBuffer; reconciledCredits?: Record<string, WorkerIconCredit> }> {
    if (!this.worker) return Promise.reject(new Error("WASM worker unavailable"));
    const id = this.reqId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, {
        resolve: resolve as (v: {
          result: unknown;
          buffer?: ArrayBuffer;
          reconciledCredits?: Record<string, WorkerIconCredit>;
        }) => void,
        reject,
      });
      this.worker!.postMessage({ ...payload, id }, transfer);
    });
  }

  private buildPackHintsForIds(ids: readonly string[]): Record<string, string> {
    const hints: Record<string, string> = {};
    for (const id of ids) {
      if (id) hints[id] = packIdForIcon(id);
    }
    return hints;
  }

  private buildPackHintsForDoc(doc: FigSmithDocV1): Record<string, string> {
    const ids: string[] = [];
    for (const node of Object.values(doc.nodes)) {
      if (node.type === "icon" && node.iconId) ids.push(node.iconId);
    }
    for (const credit of Object.values(doc.attribution)) {
      if (credit.id) ids.push(credit.id);
    }
    return this.buildPackHintsForIds(ids);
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

  async getIconSvgsWithErrors(ids: string[]): Promise<WorkerIconSvgsResult> {
    if (!ids.length) return { svgs: {}, packErrors: {} };
    await this.init();
    if (!this.isReady()) return { svgs: {}, packErrors: { _transport: "WASM worker unavailable" } };
    try {
      const { result } = await this.call<WorkerIconSvgsResult | Record<string, string>>({
        op: "get_icon_svgs",
        ids,
        packHints: this.buildPackHintsForIds(ids),
      });
      if (result && typeof result === "object" && "svgs" in result) {
        return {
          svgs: (result as WorkerIconSvgsResult).svgs ?? {},
          packErrors: (result as WorkerIconSvgsResult).packErrors ?? {},
        };
      }
      return { svgs: (result as Record<string, string>) ?? {}, packErrors: {} };
    } catch (err) {
      return {
        svgs: {},
        packErrors: { _transport: err instanceof Error ? err.message : String(err) },
      };
    }
  }

  async getIconSvgs(ids: string[]): Promise<Record<string, string>> {
    const { svgs } = await this.getIconSvgsWithErrors(ids);
    return svgs;
  }

  async getIconCredits(ids: string[]): Promise<Record<string, HydratedIconCredit>> {
    if (!ids.length) return {};
    await this.init();
    if (!this.isReady()) return {};
    try {
      const { result } = await this.call<WorkerIconCreditsResult>({
        op: "get_icon_credits",
        ids,
        packHints: this.buildPackHintsForIds(ids),
      });
      const credits = result?.credits ?? {};
      if (Object.keys(credits).length > 0) {
        applyIconCredits(credits);
      }
      return credits;
    } catch {
      return {};
    }
  }

  async search(query: string, zeroOnly: boolean, limit: number): Promise<Hit[]> {
    // Main thread owns the single Stage-1 inverted search index across all 76,934 icons (P1-1).
    if (getV4SearchIndex()) {
      return searchIcons(query, { zeroOnly, limit }).map((s) => toHit(s.icon));
    }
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
    const reconciled = await reconcileDocumentAttribution(doc);
    const extraAssets = await this.collectExtraAssets(reconciled);
    const { result } = await this.call<Report>({
      op: "sync_and_audit",
      docJson: encodeCanonical(reconciled),
      docId: reconciled.documentId,
      target,
      extraAssets,
      packHints: this.buildPackHintsForDoc(reconciled),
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
    const reconciled = await reconcileDocumentAttribution(doc);
    const extraAssets = await this.collectExtraAssets(reconciled);
    const { result, buffer } = await this.call<Report>({
      op: "sync_and_export",
      docJson: encodeCanonical(reconciled),
      docId: reconciled.documentId,
      target,
      allowWarnings,
      extraAssets,
      packHints: this.buildPackHintsForDoc(reconciled),
    });
    if (!buffer) throw new Error("WASM export returned empty buffer");
    return { bytes: new Uint8Array(buffer), report: result };
  }

  async savePortable(doc: FigSmithDocV1): Promise<Uint8Array> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM portable save unavailable");
    const reconciled = await reconcileDocumentAttribution(doc);
    const docJson = encodeCanonical(reconciled);
    const extraAssets = await this.collectExtraAssets(reconciled);
    const { buffer } = await this.call<unknown>({
      op: "sync_and_save_portable",
      docJson,
      docId: reconciled.documentId,
      extraAssets,
      packHints: this.buildPackHintsForDoc(reconciled),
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
        packHints: this.buildPackHintsForDoc(doc),
      });
      return result;
    } catch {
      return null;
    }
  }

  /** Export pure-Rust EPSF-3.0 Level 2 bytes via `WasmSession.export_eps_bytes(cmyk)` (C1-F05). */
  async exportEps(doc: FigSmithDocV1, cmyk = false): Promise<Uint8Array> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM EPS export unavailable");
    const reconciled = await reconcileDocumentAttribution(doc);
    const extraAssets = await this.collectExtraAssets(reconciled);
    const { buffer } = await this.call<{ byteLength: number }>({
      op: "sync_and_export_eps",
      docJson: encodeCanonical(reconciled),
      docId: reconciled.documentId,
      cmyk,
      extraAssets,
      packHints: this.buildPackHintsForDoc(reconciled),
    });
    if (!buffer) throw new Error("WASM EPS export returned empty buffer");
    return new Uint8Array(buffer);
  }

  /** Export pure-Rust physical-mm SVG via `WasmSession.export_svg()`. */
  async exportWasmSvg(doc: FigSmithDocV1): Promise<string> {
    await this.init();
    if (!this.isReady()) throw new Error("WASM SVG export unavailable");
    const reconciled = await reconcileDocumentAttribution(doc);
    const extraAssets = await this.collectExtraAssets(reconciled);
    const { result } = await this.call<string>({
      op: "sync_and_export_svg",
      docJson: encodeCanonical(reconciled),
      docId: reconciled.documentId,
      extraAssets,
      packHints: this.buildPackHintsForDoc(reconciled),
    });
    return result;
  }

  /** Project a 3D PDB / mmCIF structure via pure-Rust `project_protein_json`. */
  async projectProtein(
    spec: Record<string, unknown>,
    wMm: number,
    hMm: number,
  ): Promise<{
    paths: ProjectedProteinPath[];
    ports: ProjectedResiduePort[];
    stats: Record<string, unknown>;
    svg: string;
  } | null> {
    await this.init();
    if (!this.isReady()) return null;
    const { result } = await this.call<{
      paths: ProjectedProteinPath[];
      ports: ProjectedResiduePort[];
      stats: Record<string, unknown>;
      svg: string;
    }>({
      op: "project_protein",
      specJson: JSON.stringify(spec),
      wMm,
      hMm,
    });
    return result;
  }

  /** Hydrate `proteinProjectionCache` for a `ParametricProteinNode` from Rust WASM so Canvas & connectors use exact 3D projection. */
  async hydrateProteinProjection(node: ParametricProteinNode): Promise<boolean> {
    const wMm = node.widthMm ?? DEFAULT_PROTEIN_SIZE_MM;
    const hMm = node.heightMm ?? wMm;
    try {
      const projected = await this.projectProtein(
        {
          pdbOrCif: node.pdbOrCif,
          renderStyle: node.renderStyle ?? "cartoon_ribbon",
          colorMode: node.colorMode ?? "secondary_structure",
          cameraQuat: node.cameraQuat ?? [1, 0, 0, 0],
          zoom: node.zoom ?? 1,
          pinnedResidues: node.pinnedResidues ?? [],
        },
        wMm,
        hMm,
      );
      if (!projected) return false;
      setProteinProjectionCache(node, {
        paths: projected.paths,
        ports: projected.ports,
      });
      return true;
    } catch {
      return false;
    }
  }

  /** Render a `DataBoundPlotNode` via pure-Rust `render_data_plot_svg_json`. */
  async renderDataPlotSvg(node: DataBoundPlotNode): Promise<string | null> {
    await this.init();
    if (!this.isReady()) return null;
    const { result } = await this.call<string>({
      op: "render_data_plot_svg",
      nodeJson: JSON.stringify(node),
    });
    return result;
  }

  /** Route connectors around obstacle AABBs via pure-Rust `route_connectors_json` (`rstar`). */
  async routeConnectors(req: Record<string, unknown>): Promise<{ routed: unknown[] } | null> {
    await this.init();
    if (!this.isReady()) return null;
    const { result } = await this.call<{ routed: unknown[] }>({
      op: "route_connectors",
      reqJson: JSON.stringify(req),
    });
    return result;
  }

  /** Perform curve-preserving 2D boolean ops via pure-Rust `boolean_op_svg_paths`. */
  async booleanOpPaths(
    paths: string[],
    op: "unite" | "subtract" | "intersect" | "exclude",
    fillRule?: "nonzero" | "evenodd",
  ): Promise<{ svgD: string; areaMm2: number } | null> {
    await this.init();
    if (!this.isReady()) return null;
    const payload = fillRule ? { paths, fillRule } : paths;
    const { result } = await this.call<{ svgD: string; areaMm2: number }>({
      op: "boolean_op_paths",
      pathsJson: JSON.stringify(payload),
      opStr: op,
    });
    return result;
  }

  /** Typeset biological nomenclature via pure-Rust `bio_typeset_json` with synchronous TS fallback. */
  async bioTypeset(
    text: string,
    species: SpeciesMode | string = "auto",
    context: "auto" | "gene" | "protein" = "auto",
  ): Promise<{ runs: Run[]; unicodeText: string }> {
    await this.init();
    if (this.isReady()) {
      try {
        const { result } = await this.call<{ runs: Run[]; unicodeText: string }>({
          op: "bio_typeset",
          text,
          species,
          context,
        });
        return result;
      } catch {
        // Fall through to synchronous TS bioTypesetRuns
      }
    }
    const runs = bioTypesetRuns(
      [{ text, bold: false, italic: false, baseline: "normal", ink: "stroke" }],
      species as SpeciesMode,
      context,
    );
    return { runs, unicodeText: runs.map((r) => r.text).join("") };
  }

  /** Compute 80/15/5 OKLab focal salience & 1-Click Spotlight Mechanism plan via pure-Rust `spotlight_salience_json`. */
  async spotlightSalience(doc: FigSmithDocV1, heroIds: string[] = []): Promise<unknown | null> {
    await this.init();
    if (!this.isReady()) return null;
    const docJson = heroIds.length > 0 ? JSON.stringify({ doc, heroIds }) : encodeCanonical(doc);
    const { result } = await this.call<unknown>({
      op: "spotlight_salience",
      docJson,
    });
    return result;
  }

  /** Produce Rust-authoritative canonical `.figsmith` JSON with synchronous TS fallback. */
  async canonicalJsonWasm(doc: FigSmithDocV1): Promise<string> {
    await this.init();
    if (this.isReady()) {
      const { result } = await this.call<string>({
        op: "canonical_json",
        docJson: encodeCanonical(doc),
      });
      return result;
    }
    return encodeCanonical(doc);
  }

  /** Validate a document against Rust `validate_doc_json` with synchronous TS fallback. */
  async validateDocWasm(doc: FigSmithDocV1): Promise<{ ok: boolean; error?: unknown }> {
    await this.init();
    if (this.isReady()) {
      const { result } = await this.call<{ ok: boolean; error?: unknown }>({
        op: "validate_doc",
        docJson: encodeCanonical(doc),
      });
      return result;
    }
    try {
      validateDoc(doc);
      return { ok: true };
    } catch (err) {
      return { ok: false, error: err instanceof Error ? err.message : String(err) };
    }
  }
}

export const wasmRuntime = new WasmWorkerClient();

export function useWasmStatus(): WasmRuntimeState {
  return useSyncExternalStore(wasmRuntime.subscribe, wasmRuntime.getState);
}

/** Hydrate a `.fspack` archive (`pack-core-hero` or lazy `pack-editorial-v3`) on demand and mount it in WASM. */
export function ensurePackLoaded(packId: string): Promise<PackLoadResult> {
  return wasmRuntime.ensurePackLoaded(packId);
}

/** Resolve an icon's owning pack (e.g. `fs_ed_*3_*` -> `pack-editorial-v3`) and hydrate it lazily on demand. */
export function ensurePackLoadedForIcon(iconId: string): Promise<PackLoadResult> {
  return wasmRuntime.ensurePackLoadedForIcon(iconId);
}

/** Live snapshot of Stage-1 index readiness and per-pack Stage-2 OPFS hydration status. */
export function getPackStreamStatus(): PackStreamStatus {
  return wasmRuntime.getPackStreamStatus();
}

export function usePackStreamStatus(): PackStreamStatus {
  return useSyncExternalStore(wasmRuntime.subscribe, wasmRuntime.getPackStreamStatus);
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
    stage1Ready: st.stage1Ready,
    totalIcons: st.totalIcons,
    mountedPacks: st.mountedPacks,
  };
}

export class TypeScriptEngine implements FigSmithEngine {
  readonly kind = "typescript" as const;
  async info(): Promise<EngineInfo> {
    const wasm = await probeWasm();
    return {
      engine: wasm.rpc ? "wasm" : "typescript",
      version: wasm.version ?? "0.4.0",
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
  (ids) => wasmRuntime.getIconSvgsWithErrors(ids),
  () => {
    const st = wasmRuntime.getState();
    return { status: st.status, packHash: st.packHash, packHashes: st.packHashes };
  },
);
registerPackCreditFetcher((ids) => wasmRuntime.getIconCredits(ids));

// Start Stage-1 search index + fonts + background pack-core-hero.fspack hydration on browser boot.
if (typeof window !== "undefined" && typeof Worker !== "undefined") {
  void wasmRuntime.init();
}
